"""Isolated HTTP boundary exercising production dependencies and transaction code."""

from types import SimpleNamespace
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event, text

from backend.app.auth.store import Resolution
from backend.app.authorization.contracts import Principal
from backend.app.authorization.dependencies import authenticated_principal
from backend.app.authorization.errors import HiddenResource, Unauthenticated
from backend.app.authorization.service import AuthorizationService
from backend.app.database.models import ProjectMembership, ResearchProject, User
from test_postgres import database, research_schema


def test_http_session_to_transaction_and_denials(database, research_schema, monkeypatch):
    verified, spoofed = uuid4(), uuid4()
    outcome = Resolution("authenticated", verified)
    tokens = []

    def set_schema(session, transaction, connection):
        connection.execute(
            text("SELECT set_config('search_path', :schema, true)"),
            {"schema": research_schema},
        )

    event.listen(database.sessions, "after_begin", set_schema)
    try:
        class Store:
            def resolve(self, token):
                tokens.append(token)
                return outcome if token == "server-session" else Resolution("unauthenticated")

        store = Store()
        monkeypatch.setattr(
            "backend.app.authorization.dependencies.services",
            lambda request: SimpleNamespace(cookie=lambda purpose: "session", store=store),
        )
        service = AuthorizationService(database)
        with database.sessions.begin() as db:
            user = User(id=verified)
            project = ResearchProject(code=uuid4().hex, label="Synthetic HTTP provenance")
            db.add_all([user, project])
            db.flush()
            db.add(ProjectMembership(project_id=project.id, user_id=user.id, role="owner"))
            owned = project.id
        foreign = uuid4()

        app = FastAPI()

        @app.get("/protected")
        def protected(project_id: UUID, principal: Principal = Depends(authenticated_principal)):
            try:
                with service.transaction(principal) as db:
                    actor, scope = db.execute(text(
                        "SELECT current_setting('neurovision.actor_id', true), "
                        "current_setting('neurovision.scope', true)"
                    )).one()
                    service.resolve(db, principal, project_id)
            except HiddenResource:
                return {"actor": actor, "scope": scope, "authorized": False}
            return {"actor": actor, "scope": scope, "authorized": True}

        @app.exception_handler(Unauthenticated)
        def unauthenticated(request, error):
            from fastapi.responses import JSONResponse
            return JSONResponse({"detail": "unauthenticated"}, 401)

        with TestClient(app) as client:
            headers = {"x-user-id": str(spoofed), "x-neurovision-actor-id": str(spoofed)}
            denied_path = f"/protected?project_id={foreign}"
            owned_path = f"/protected?project_id={owned}"
            assert client.get(denied_path, headers=headers).status_code == 401
            client.cookies.set("session", "server-session")
            denied = client.get(denied_path, headers=headers)
            allowed = client.get(owned_path, headers=headers)
            assert denied.status_code == 200
            assert denied.json() == {"actor": str(verified), "scope": "human", "authorized": False}
            assert allowed.status_code == 200
            assert allowed.json() == {"actor": str(verified), "scope": "human", "authorized": True}
            for status in ("expired", "revoked", "disabled", "unauthenticated"):
                outcome = Resolution(status)
                assert client.get(owned_path, headers=headers).status_code == 401
        assert tokens[0] is None
        assert tokens[1] == "server-session"
        assert tokens[2] == "server-session"
    finally:
        event.remove(database.sessions, "after_begin", set_schema)
