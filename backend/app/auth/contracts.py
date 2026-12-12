from dataclasses import dataclass
from hashlib import sha256
import re
from secrets import token_urlsafe
from typing import Literal


SessionStatus = Literal["authenticated", "unauthenticated", "disabled", "expired", "revoked"]
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")


class StoreUnavailable(Exception):
    """Authentication persistence could not complete the operation."""


def random_token() -> str:
    return token_urlsafe(32)


def valid_token(token: str | None) -> bool:
    return token is not None and TOKEN_PATTERN.fullmatch(token) is not None


def digest(token: str) -> bytes:
    return sha256(token.encode("ascii")).digest()


def csrf_token(token: str) -> str:
    return sha256(b"neurovision-csrf-v1\0" + token.encode("ascii")).hexdigest()


@dataclass(frozen=True)
class Authorization:
    state: str
    browser: str
    nonce: str
    verifier: str


@dataclass(frozen=True)
class VerifiedIdentity:
    issuer: str
    subject: str


class RejectedLogin(Exception):
    """The authorization response could not be authenticated."""


class ProviderUnavailable(Exception):
    """The configured issuer could not be contacted or used."""
