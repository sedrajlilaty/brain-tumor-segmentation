from collections.abc import Iterator

from fastapi import HTTPException, Request
from sqlalchemy import MetaData, create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError, TimeoutError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .settings import DatabaseSettings


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention={
        "pk": "pk_%(table_name)s",
        "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
        "uq": "uq_%(table_name)s_%(column_0_N_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    })


def create_database_engine(settings: DatabaseSettings) -> Engine:
    return create_engine(
        settings.url,
        connect_args={"connect_timeout": settings.connect_timeout},
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=0,
        pool_timeout=5,
        hide_parameters=True,
    )


class DatabaseUnavailable(RuntimeError):
    """The internal connectivity probe could not reach PostgreSQL."""


class Database:
    def __init__(self, settings: DatabaseSettings):
        self.engine = create_database_engine(settings)
        self.sessions = sessionmaker(self.engine, close_resets_only=False)

    def close(self) -> None:
        self.engine.dispose()

    def check_connection(self) -> None:
        try:
            with self.engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except (OperationalError, TimeoutError):
            raise DatabaseUnavailable("Database unavailable") from None


def get_session(request: Request) -> Iterator[Session]:
    database: Database | None = request.app.state.database
    if database is None:
        raise HTTPException(503, "Database unavailable")
    with database.sessions() as session:
        yield session
