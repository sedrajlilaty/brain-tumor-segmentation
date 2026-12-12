import os
from urllib.parse import urlsplit
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator


CALLBACK_PATH = "/api/v1/auth/callback"


class AuthSettings(BaseModel):
    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)

    issuer: str = Field(max_length=512)
    client_id: str = Field(min_length=1, max_length=255)
    client_secret: SecretStr = Field(min_length=1)
    origin: str
    allow_local_http: bool = False
    idle_seconds: int = Field(default=1800, ge=60, le=1800)
    lifetime_seconds: int = Field(default=43200, ge=60, le=43200)

    @model_validator(mode="after")
    def check_urls(self) -> Self:
        for value in (self.issuer, self.origin):
            if any(ord(char) <= 32 or ord(char) >= 127 for char in value) or "\\" in value:
                raise ValueError("Invalid authentication URL")
            url = urlsplit(value)
            if not url.hostname or url.username is not None or "?" in value or "#" in value:
                raise ValueError("Invalid authentication URL")
            _ = url.port
            if not value.startswith("https://") and not (
                value == self.origin and url.scheme == "http" and self.allow_local_http
                and url.hostname in {"localhost", "127.0.0.1", "::1"}
            ):
                raise ValueError("Authentication requires HTTPS")
        if urlsplit(self.origin).path or self.idle_seconds > self.lifetime_seconds:
            raise ValueError("Invalid origin or session duration")
        return self

    @property
    def callback(self) -> str:
        return self.origin + CALLBACK_PATH

    @property
    def secure(self) -> bool:
        return self.origin.startswith("https://")

    @classmethod
    def from_environment(cls, environment: str) -> Self | None:
        if os.getenv("NEUROVISION_AUTH_ENABLED", "0") == "0":
            return None
        if os.getenv("NEUROVISION_AUTH_ENABLED") != "1":
            raise ValueError("NEUROVISION_AUTH_ENABLED must be 0 or 1")
        # A reviewed production configuration will be introduced after the MFA gate.
        if environment == "production":
            raise ValueError("Production authentication is gated pending MFA approval")
        allow_http = os.getenv("NEUROVISION_AUTH_ALLOW_LOCAL_HTTP") == "1"
        if allow_http and (environment != "development" or os.getenv("NEUROVISION_ENV") != "development"):
            raise ValueError("Local HTTP cookies require explicitly setting NEUROVISION_ENV=development")
        return cls(
            issuer=os.environ["NEUROVISION_AUTH_ISSUER"],
            client_id=os.environ["NEUROVISION_AUTH_CLIENT_ID"],
            client_secret=SecretStr(os.environ["NEUROVISION_AUTH_CLIENT_SECRET"]),
            origin=os.environ["NEUROVISION_AUTH_ORIGIN"],
            allow_local_http=allow_http,
            idle_seconds=os.getenv("NEUROVISION_AUTH_IDLE_SECONDS", "1800"),
            lifetime_seconds=os.getenv("NEUROVISION_AUTH_LIFETIME_SECONDS", "43200"),
        )
