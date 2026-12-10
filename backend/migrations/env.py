import os

from alembic import context
from sqlalchemy.engine import Connection

from backend.app.database import models
from backend.app.database.session import create_database_engine
from backend.app.database.settings import DatabaseSettings


def migrate(connection: Connection | None = None) -> None:
    if connection is None:
        context.configure(dialect_name="postgresql", target_metadata=models.Base.metadata, literal_binds=True)
    else:
        context.configure(connection=connection, target_metadata=models.Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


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
        with engine.connect() as connection:
            migrate(connection)
    finally:
        engine.dispose()
