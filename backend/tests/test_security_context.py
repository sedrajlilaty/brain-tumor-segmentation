from uuid import uuid4
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from sqlalchemy.exc import OperationalError

from backend.app.authorization.contracts import Principal
from backend.app.database.security_context import SecurityContextError, human_security_context
from backend.app.authorization.dependencies import authenticated_principal
from backend.app.authorization.errors import Unauthenticated
from backend.app.auth.store import Resolution
from starlette.requests import Request


def test_context_requires_verified_shape_and_explicit_transaction():
    engine = create_engine("sqlite://")
    with Session(engine) as db:
        with pytest.raises(SecurityContextError):
            with human_security_context(db, Principal(uuid4())):
                pass
        db.begin()
        with pytest.raises(SecurityContextError):
            with human_security_context(db, object()):
                pass
        db.rollback()
    engine.dispose()


@pytest.mark.anyio
async def test_client_identity_headers_cannot_choose_principal(monkeypatch):
    verified, spoofed = uuid4(), uuid4()
    store = Mock()
    store.resolve.return_value = Resolution("authenticated", verified)
    monkeypatch.setattr("backend.app.authorization.dependencies.services", lambda request:
                        SimpleNamespace(cookie=lambda purpose: "dev-neurovision-session", store=store))
    request = Request({"type": "http", "method": "GET", "path": "/", "headers": [
        (b"cookie", b"dev-neurovision-session=opaque"),
        (b"x-user-id", str(spoofed).encode()),
        (b"x-neurovision-actor-id", str(spoofed).encode()),
    ]})
    assert (await authenticated_principal(request)).user_id == verified
    store.resolve.assert_called_once_with("opaque")
    store.resolve.return_value = Resolution("unauthenticated")
    with pytest.raises(Unauthenticated):
        await authenticated_principal(request)


@pytest.fixture
def anyio_backend():
    return "asyncio"


def test_unavailable_transaction_fails_closed_without_replay():
    from backend.app.authorization.service import AuthorizationService
    from backend.app.authorization.errors import AuthorizationUnavailable

    class Sessions:
        attempts = 0

        def begin(self):
            self.attempts += 1
            raise OperationalError("connect", {}, RuntimeError("simulated refusal"))

    sessions = Sessions()
    service = AuthorizationService(SimpleNamespace(sessions=sessions))
    with pytest.raises(AuthorizationUnavailable):
        with service.transaction(Principal(uuid4())):
            pytest.fail("protected operation must not execute")
    assert sessions.attempts == 1
