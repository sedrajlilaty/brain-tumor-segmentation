import os

from alembic import context
from sqlalchemy import text
from sqlalchemy.engine import Connection

from backend.app.database import models
from backend.app.database.session import create_database_engine
from backend.app.database.settings import DatabaseSettings


MIGRATION_LOGIN = "neurovision_auth_migration_login"
MIGRATION_OWNER = "neurovision_auth_owner"
MIGRATION_DATABASE = "neurovision_auth001d1_test"


def assume_migration_owner(connection: Connection) -> None:
    requested_role = os.environ.get("NEUROVISION_MIGRATION_ROLE")
    if requested_role is None:
        return
    if requested_role != MIGRATION_OWNER:
        raise RuntimeError("NEUROVISION_MIGRATION_ROLE is not the approved migration owner")
    database_name, session_user = connection.execute(
        text("SELECT current_database(), session_user")
    ).one()
    if database_name != MIGRATION_DATABASE:
        raise RuntimeError("Owner role may only be assumed in the approved isolated database")
    if session_user != MIGRATION_LOGIN:
        raise RuntimeError("Owner role may only be assumed by the approved migration login")
    connection.execute(text("SET ROLE neurovision_auth_owner"))
    if connection.scalar(text("SELECT current_user")) != MIGRATION_OWNER:
        raise RuntimeError("Failed to assume the approved migration owner role")
    print(
        "Alembic connection verified: "
        f"database={database_name} session_user={session_user} current_user={MIGRATION_OWNER}",
        flush=True,
    )


def verify_expected_revision(connection: Connection) -> None:
    expected_revision = os.environ.get("NEUROVISION_EXPECTED_MIGRATION_REVISION")
    if expected_revision is None:
        return
    actual_revision = connection.scalar(text("SELECT version_num FROM alembic_version"))
    if actual_revision != expected_revision:
        raise RuntimeError("Alembic did not reach the expected revision")
    print(f"Alembic revision verified: {actual_revision}", flush=True)


def migrate(connection: Connection | None = None) -> None:
    if connection is None:
        context.configure(dialect_name="postgresql", target_metadata=models.Base.metadata, literal_binds=True)
    else:
        assume_migration_owner(connection)
        context.configure(connection=connection, target_metadata=models.Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
    if connection is not None:
        verify_expected_revision(connection)


if context.is_offline_mode():
    migrate()
elif (connection := context.config.attributes.get("connection")) is not None:
    migrate(connection)
else:
    dsn = os.environ.get("NEUROVISION_DATABASE_URL")
    if not dsn:
        raise RuntimeError("Set NEUROVISION_DATABASE_URL before running online migrations")
    engine = create_database_engine(DatabaseSettings.from_environment(dsn))
    try:
        # The identity queries and SET ROLE intentionally start the transaction
        # that owns every migration statement. The outer context commits only
        # after migrations and revision verification both succeed.
        with engine.begin() as connection:
            migrate(connection)
    finally:
        engine.dispose()
