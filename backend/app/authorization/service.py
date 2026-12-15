"""Transaction-aware authorization and membership mutation services."""

from contextlib import contextmanager
from datetime import datetime
from typing import Iterator
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..database.models import AuditEvent, ProjectMembership, ResearchProject, User
from ..database.session import Database
from ..database.security_context import human_security_context
from .contracts import Permission, Principal, ProjectAccess, Role
from .errors import AuthorizationDenied, AuthorizationUnavailable, HiddenResource, LastOwnerViolation
from .policies import require_permission


class AuthorizationService:
    def __init__(self, database: Database):
        self.database = database

    @contextmanager
    def transaction(self, principal: Principal | None = None) -> Iterator[Session]:
        try:
            with self.database.sessions.begin() as db:
                db.execute(text("SET LOCAL lock_timeout = '3s'"))
                db.execute(text("SET LOCAL statement_timeout = '5s'"))
                if principal is None:
                    yield db
                else:
                    with human_security_context(db, principal):
                        yield db
        except SQLAlchemyError:
            raise AuthorizationUnavailable() from None

    @staticmethod
    def resolve(db: Session, principal: Principal, project_id: UUID) -> ProjectAccess:
        row = db.execute(
            select(ProjectMembership.role, ResearchProject.state)
            .join(User, User.id == ProjectMembership.user_id)
            .join(ResearchProject, ResearchProject.id == ProjectMembership.project_id)
            .where(
                ProjectMembership.project_id == project_id,
                ProjectMembership.user_id == principal.user_id,
                ProjectMembership.revoked_at.is_(None),
                User.state == "active",
            )
        ).one_or_none()
        if row is None:
            raise HiddenResource()
        try:
            role = Role(row.role)
        except ValueError:
            raise HiddenResource() from None
        return ProjectAccess(principal, project_id, role, row.state == "archived")

    @staticmethod
    def authorize(
        db: Session, principal: Principal, project_id: UUID, permission: Permission,
    ) -> ProjectAccess:
        access = AuthorizationService.resolve(db, principal, project_id)
        require_permission(access, permission)
        return access


class MembershipService:
    """Membership writes use one transaction and a stable project advisory lock."""

    def __init__(self, authorization: AuthorizationService):
        self.authorization = authorization

    @staticmethod
    def _lock_project(db: Session, project_id: UUID) -> None:
        # A transaction advisory lock serializes all membership changes for a project.
        db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:id, 0))"), {"id": str(project_id)})

    @staticmethod
    def _active_owner_count(db: Session, project_id: UUID) -> int:
        return db.scalar(
            select(func.count()).select_from(ProjectMembership).join(User).where(
                ProjectMembership.project_id == project_id,
                ProjectMembership.role == Role.OWNER.value,
                ProjectMembership.revoked_at.is_(None),
                User.state == "active",
            )
        ) or 0

    @staticmethod
    def _audit(db: Session, principal: Principal, membership: ProjectMembership) -> None:
        db.add(AuditEvent(
            project_id=membership.project_id, actor_kind="human",
            actor_user_id=principal.user_id, event_type="membership_changed",
            subject_kind="membership", subject_id=membership.id,
        ))

    def change_role(
        self, principal: Principal, project_id: UUID, user_id: UUID, role: Role,
    ) -> None:
        with self.authorization.transaction(principal) as db:
            self._lock_project(db, project_id)
            access = self.authorization.authorize(db, principal, project_id, Permission.MEMBERSHIP_ADMIN)
            if access.project_archived:
                raise AuthorizationDenied()
            membership = db.scalar(select(ProjectMembership).where(
                ProjectMembership.project_id == project_id,
                ProjectMembership.user_id == user_id,
            ).with_for_update())
            if membership is None or membership.revoked_at is not None:
                raise HiddenResource()
            if membership.role == Role.OWNER.value and role is not Role.OWNER:
                if self._active_owner_count(db, project_id) <= 1:
                    raise LastOwnerViolation()
            membership.role = role.value
            self._audit(db, principal, membership)

    def revoke(self, principal: Principal, project_id: UUID, user_id: UUID) -> None:
        with self.authorization.transaction(principal) as db:
            self._lock_project(db, project_id)
            access = self.authorization.authorize(db, principal, project_id, Permission.MEMBERSHIP_ADMIN)
            if access.project_archived:
                raise AuthorizationDenied()
            membership = db.scalar(select(ProjectMembership).where(
                ProjectMembership.project_id == project_id,
                ProjectMembership.user_id == user_id,
            ).with_for_update())
            if membership is None or membership.revoked_at is not None:
                raise HiddenResource()
            if membership.role == Role.OWNER.value and self._active_owner_count(db, project_id) <= 1:
                raise LastOwnerViolation()
            membership.revoked_at = db.scalar(select(func.clock_timestamp()))
            self._audit(db, principal, membership)
