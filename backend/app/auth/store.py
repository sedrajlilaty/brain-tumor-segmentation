"""Database-backed authorization transactions and application sessions."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import delete, func, insert, select, text, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..database.models import AuthSession, AuthTransaction, ExternalIdentity, User
from ..database.session import Database
from .contracts import (
    Authorization, SessionStatus, StoreUnavailable, VerifiedIdentity,
    digest, random_token, valid_token,
)
from .settings import AuthSettings


def database_time(db: Session) -> datetime:
    return db.execute(select(func.clock_timestamp())).scalar_one()


@dataclass(frozen=True)
class Resolution:
    status: SessionStatus
    user_id: UUID | None = None
    expires_at: datetime | None = None


class AuthStore:
    def __init__(self, database: Database, settings: AuthSettings):
        self.database = database
        self.settings = settings

    @contextmanager
    def transaction(self) -> Iterator[Session]:
        try:
            with self.database.sessions.begin() as db:
                db.execute(text("SET LOCAL lock_timeout = '3s'"))
                db.execute(text("SET LOCAL statement_timeout = '5s'"))
                yield db
        except SQLAlchemyError:
            raise StoreUnavailable() from None

    def begin(self, flow: Authorization) -> None:
        with self.transaction() as db:
            now = database_time(db)
            expired = select(AuthTransaction.state_digest).where(
                AuthTransaction.expires_at <= now
            ).order_by(AuthTransaction.expires_at, AuthTransaction.state_digest).limit(64).with_for_update(
                skip_locked=True,
            )
            db.execute(delete(AuthTransaction).where(AuthTransaction.state_digest.in_(expired)))
            db.add(AuthTransaction(
                state_digest=digest(flow.state), browser_digest=digest(flow.browser),
                nonce=flow.nonce, verifier=flow.verifier,
                created_at=now, expires_at=now + timedelta(minutes=5),
            ))

    def consume(self, state: str, browser: str) -> tuple[str, str] | None:
        if not valid_token(state) or not valid_token(browser):
            return None
        with self.transaction() as db:
            result = db.execute(delete(AuthTransaction).where(
                AuthTransaction.state_digest == digest(state),
                AuthTransaction.browser_digest == digest(browser),
            ).returning(AuthTransaction.nonce, AuthTransaction.verifier, AuthTransaction.expires_at)).one_or_none()
            if result and result.expires_at > database_time(db):
                return result.nonce, result.verifier
            return None

    @staticmethod
    def _locked_session(db: Session, token: str) -> AuthSession | None:
        return db.scalar(select(AuthSession).where(
            AuthSession.digest == digest(token)
        ).with_for_update())

    def issue(
        self, identity: VerifiedIdentity, old_token: str | None,
    ) -> tuple[Resolution, str | None]:
        with self.transaction() as db:
            old = self._locked_session(db, old_token) if valid_token(old_token) else None
            row = db.execute(select(ExternalIdentity, User.state).join(
                User, User.id == ExternalIdentity.user_id,
            ).where(
                ExternalIdentity.issuer == identity.issuer,
                ExternalIdentity.subject == identity.subject,
            )).one_or_none()
            if row is None:
                return Resolution("unauthenticated"), None
            binding, status = row
            if status != "active":
                return Resolution("disabled"), None
            if binding.revoked_at is not None:
                return Resolution("revoked"), None
            now = database_time(db)
            if old is not None and old.revoked_at is None:
                old.revoked_at = now
                db.flush()
            expired = select(AuthSession.digest).where(
                AuthSession.expires_at <= now,
            ).order_by(AuthSession.expires_at, AuthSession.digest).limit(64).with_for_update(skip_locked=True)
            db.execute(delete(AuthSession).where(AuthSession.digest.in_(expired)))
            token = random_token()
            expires_at = now + timedelta(seconds=self.settings.lifetime_seconds)
            db.execute(insert(AuthSession).values(
                digest=digest(token), user_id=binding.user_id, identity_id=binding.id,
                created_at=now, last_activity_at=now, expires_at=expires_at,
            ))
            return Resolution("authenticated", binding.user_id, expires_at), token

    def resolve(self, token: str | None, *, revoke: bool = False) -> Resolution:
        if not valid_token(token):
            return Resolution("unauthenticated")
        with self.transaction() as db:
            if revoke:
                record = self._locked_session(db, token)
                if record is None:
                    return Resolution("unauthenticated")
                if record.revoked_at is None:
                    record.revoked_at = database_time(db)
                return Resolution("revoked")
            row = db.execute(select(
                AuthSession, User.state, ExternalIdentity.revoked_at, func.statement_timestamp(),
            ).join(User, User.id == AuthSession.user_id).join(
                ExternalIdentity, ExternalIdentity.id == AuthSession.identity_id,
            ).where(AuthSession.digest == digest(token))).one_or_none()
            if row is None:
                return Resolution("unauthenticated")
            record, account_state, binding_revoked_at, now = row
            if record.revoked_at is not None or binding_revoked_at is not None:
                return Resolution("revoked")
            if account_state != "active":
                return Resolution("disabled")
            idle_timeout = timedelta(seconds=self.settings.idle_seconds)
            idle = now - record.last_activity_at
            if now >= record.expires_at or idle >= idle_timeout:
                return Resolution("expired")
            # The snapshot is the authorization point. A concurrent logout or touch
            # must win against any attempted write from this snapshot.
            if idle >= timedelta(seconds=30):
                db.execute(update(AuthSession).where(
                    AuthSession.digest == record.digest,
                    AuthSession.revoked_at.is_(None),
                    AuthSession.last_activity_at == record.last_activity_at,
                    AuthSession.expires_at > func.clock_timestamp(),
                    AuthSession.last_activity_at > func.clock_timestamp() - idle_timeout,
                ).values(last_activity_at=now))
            return Resolution("authenticated", record.user_id, record.expires_at)
