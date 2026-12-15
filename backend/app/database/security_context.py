"""Application-controlled, transaction-local identity metadata.

Custom PostgreSQL settings are not tamper-proof against arbitrary SQL executed
under the same database role. Callers must still enforce authorization.
"""

from contextlib import contextmanager
from enum import StrEnum
from typing import Iterator
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..authorization.contracts import Principal


class ExecutionScope(StrEnum):
    HUMAN = "human"
    WORKER = "worker"
    MAINTENANCE = "maintenance"


class SecurityContextError(ValueError):
    pass


@contextmanager
def human_security_context(db: Session, principal: Principal) -> Iterator[Session]:
    """Initialize once inside a caller-owned top-level transaction.

    The caller owns commit/rollback and must not use this with an arbitrary
    client-supplied Principal. Only the verified session dependency may supply it.
    """
    if not isinstance(principal, Principal) or not isinstance(principal.user_id, UUID):
        raise SecurityContextError("Verified principal required")
    if not db.in_transaction() or db.in_nested_transaction():
        raise SecurityContextError("Top-level transaction required")
    transaction = db.get_transaction()
    if db.info.get("security_context_transaction") is transaction:
        raise SecurityContextError("Security context already initialized")
    # SQLAlchemy's Session.begin() is lazy. Acquiring this connection starts the
    # real PostgreSQL transaction used by all following statements on this Session.
    connection = db.connection()
    if not connection.in_transaction():
        raise SecurityContextError("Database transaction required")
    existing = connection.execute(text(
        "SELECT current_setting('neurovision.actor_id', true), "
        "current_setting('neurovision.scope', true)"
    )).one()
    if any(existing):
        raise SecurityContextError("Conflicting security context")
    connection.execute(text("SELECT set_config('neurovision.actor_id', :actor, true)"),
                       {"actor": str(principal.user_id)})
    connection.execute(text("SELECT set_config('neurovision.scope', :scope, true)"),
                       {"scope": ExecutionScope.HUMAN.value})
    db.info["security_context_transaction"] = transaction
    yield db
