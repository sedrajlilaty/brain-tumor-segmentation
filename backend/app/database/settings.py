import os

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError


PROHIBITED_RUNTIME_DATABASE_ROLES = frozenset({
    "postgres",
    "neurovision_auth_owner",
    "neurovision_auth_migration",
    "neurovision_auth_migration_login",
})


class DatabaseSettings(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True, frozen=True)

    dsn: SecretStr
    connect_timeout: int = Field(default=3, ge=1, le=30)

    @field_validator("dsn")
    @classmethod
    def validate_dsn(cls, value: SecretStr) -> SecretStr:
        try:
            url = make_url(value.get_secret_value())
        except (ArgumentError, ValueError):
            raise ValueError("Expected a PostgreSQL DSN using postgresql+psycopg") from None
        if (
            url.drivername != "postgresql+psycopg"
            or not all((url.username, url.host, url.database))
            or (url.port is not None and not 1 <= url.port <= 65535)
            or set(url.query) - {"sslmode"}
            or url.query.get("sslmode", "prefer") not in {"disable", "prefer", "require", "verify-ca", "verify-full"}
        ):
            raise ValueError("Expected a PostgreSQL DSN with host, user, database and optional sslmode")
        return value

    @property
    def url(self) -> URL:
        return make_url(self.dsn.get_secret_value())

    def validate_runtime_identity(self) -> None:
        if self.url.username in PROHIBITED_RUNTIME_DATABASE_ROLES:
            raise ValueError("Administrative or migration database identity is prohibited at runtime")

    @classmethod
    def from_environment(cls, dsn: str) -> "DatabaseSettings":
        return cls.model_validate({
            "dsn": dsn,
            "connect_timeout": os.environ.get("NEUROVISION_DATABASE_CONNECT_TIMEOUT", "3"),
        })
