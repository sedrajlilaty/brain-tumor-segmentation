from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import event, select, text, update
from sqlalchemy.exc import IntegrityError, OperationalError

from backend.app.auth.contracts import Authorization, StoreUnavailable, VerifiedIdentity, digest, random_token
from backend.app.auth.store import AuthStore, database_time
from backend.app.core.settings import Settings
from backend.app.database.models import AuthSession, AuthTransaction, ExternalIdentity, User
from backend.app.main import create_app
from backend.tests.test_auth_oidc import ISSUER, Issuer, auth_settings, signing_keys
from test_postgres import database, research_schema


@pytest.fixture
def store(database, research_schema):
    def set_schema(session, transaction, connection):
        connection.execute(text("SELECT set_config('search_path', :schema, true)"), {"schema": research_schema})

    event.listen(database.sessions, "after_begin", set_schema)
    try:
        yield AuthStore(database, auth_settings())
    finally:
        event.remove(database.sessions, "after_begin", set_schema)


@pytest.fixture
def bound_user(store):
    return provision(store, "synthetic-subject")


def provision(store, subject):
    with store.database.sessions.begin() as db:
        user = User()
        db.add(user)
        db.flush()
        db.add(ExternalIdentity(user_id=user.id, issuer=ISSUER, subject=subject))
        return user.id


def start_login(client, issuer):
    response = client.get("/api/v1/auth/login", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["cache-control"] == "no-store"
    issuer.capture(response.headers["location"])
    return response, {"state": issuer.authorization["state"], "code": "synthetic-code"}


def test_browser_flow(store, bound_user, signing_keys):
    issuer = Issuer(signing_keys)
    app = create_app(Settings(environment="test"))
    with TestClient(app, base_url=store.settings.origin) as client:
        app.state.database = store.database
        app.state.oidc_provider = issuer.provider()
        response, params = start_login(client, issuer)
        login_cookie = response.headers["set-cookie"]
        assert login_cookie.startswith(f"__Host-neurovision-login-{params['state']}=")
        assert "Secure" in login_cookie and "HttpOnly" in login_cookie and "SameSite=lax" in login_cookie
        invalid = client.get("/api/v1/auth/callback", params={**params, "state": random_token()})
        assert invalid.status_code == 400
        assert not issuer.callback_tokens
        response = client.get("/api/v1/auth/callback", params={**params, "next": "//evil.invalid"}, follow_redirects=False)
        assert response.status_code == 303 and response.headers["location"] == "/"
        session_cookie = response.headers.get_list("set-cookie")[0]
        for attribute in ("__Host-neurovision-session=", "HttpOnly", "Secure", "Path=/", "SameSite=lax", "Max-Age=43200"):
            assert attribute in session_cookie
        assert "Domain=" not in session_cookie
        token = client.cookies.get("__Host-neurovision-session")
        assert client.get("/api/v1/auth/callback", params=params, follow_redirects=False).status_code == 400
        response = client.get("/api/v1/auth/session", headers={
            "x-user-id": str(uuid4()), "origin": "https://other.example.invalid",
        })
        assert response.headers["cache-control"] == "no-store"
        assert "access-control-allow-origin" not in response.headers
        assert response.json()["user_id"] == str(bound_user)
        assert token not in response.text
        assert all(value not in response.text for value in issuer.callback_tokens[-1].values() if value != "Bearer")
        csrf = response.json()["csrf_token"]
        for headers in ({}, {"origin": store.settings.origin}, {
            "origin": "https://evil.invalid", "x-csrf-token": csrf,
        }):
            assert client.post("/api/v1/auth/logout", headers=headers).status_code == 403
        assert client.get("/api/v1/auth/session").status_code == 200
        _, params = start_login(client, issuer)
        assert client.get("/api/v1/auth/callback", params=params, follow_redirects=False).status_code == 303
        assert client.cookies.get("__Host-neurovision-session") != token
        assert store.resolve(token).status == "revoked"
        assert client.post("/api/v1/auth/logout", headers={
            "origin": store.settings.origin, "x-csrf-token": csrf,
        }).status_code == 403
        csrf = client.get("/api/v1/auth/session").json()["csrf_token"]
        new_token = client.cookies.get("__Host-neurovision-session")
        response = client.post("/api/v1/auth/logout", headers={"origin": store.settings.origin, "x-csrf-token": csrf})
        assert response.json() == {"status": "unauthenticated"}
        assert "Max-Age=0" in response.headers["set-cookie"]
        assert store.resolve(new_token).status == "revoked"
        assert client.get("/api/v1/auth/session").status_code == 401


def test_local_cookie_and_distinct_subjects_with_same_email(store, bound_user, signing_keys):
    another = provision(store, "another-subject")
    issuer = Issuer(signing_keys)
    local = auth_settings(origin="http://127.0.0.1:8000", allow_local_http=True)
    app = create_app(Settings(environment="development"))
    with TestClient(app, base_url=local.origin, client=("127.0.0.1", 50000)) as client:
        app.state.database = store.database
        app.state.oidc_provider = issuer.provider(local)
        for subject, expected in (("synthetic-subject", bound_user), ("another-subject", another)):
            issuer.changes["sub"] = subject
            response, params = start_login(client, issuer)
            assert response.headers["set-cookie"].startswith(f"dev-neurovision-login-{params['state']}=")
            assert "; Secure" not in response.headers["set-cookie"]
            response = client.get("/api/v1/auth/callback", params=params, follow_redirects=False)
            assert response.status_code == 303
            assert client.get("/api/v1/auth/session").json()["user_id"] == str(expected)
        issuer.changes["sub"] = "unbound-subject"
        _, params = start_login(client, issuer)
        assert client.get("/api/v1/auth/callback", params=params).json() == {"status": "unauthenticated"}


def test_overlapping_login_and_failed_callback_are_isolated(store, bound_user, signing_keys):
    issuer = Issuer(signing_keys)
    app = create_app(Settings(environment="test"))
    with TestClient(app, base_url=store.settings.origin) as client:
        app.state.database = store.database
        app.state.oidc_provider = issuer.provider()
        _, first = start_login(client, issuer)
        _, second = start_login(client, issuer)
        callback = "/api/v1/auth/callback"
        for invalid in (
            [("state", second["state"]), ("state", second["state"])],
            {**second, "code": "x" * 8192},
        ):
            assert client.get(callback, params=invalid).status_code == 400
        response = client.get(callback, params={"state": first["state"], "error": "access_denied"})
        assert response.status_code == 400
        assert response.headers["set-cookie"].startswith(f"__Host-neurovision-login-{first['state']}=")
        assert "Max-Age=0" in response.headers["set-cookie"]
        response = client.get(callback, params=second, follow_redirects=False)
        assert response.status_code == 303
        assert client.get(callback, params=first).status_code == 400
        assert client.get("/api/v1/auth/session").json()["user_id"] == str(bound_user)


def test_expired_and_concurrent_authorization_transactions(store):
    flow = Authorization(*(random_token() for _ in range(4)))
    store.begin(flow)
    assert store.consume(flow.state, random_token()) is None
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: store.consume(flow.state, flow.browser), range(2)))
    assert results.count((flow.nonce, flow.verifier)) == 1
    assert results.count(None) == 1
    store.begin(flow)
    with store.database.sessions.begin() as db:
        now = database_time(db)
        db.execute(update(AuthTransaction).values(
            created_at=now - timedelta(minutes=6), expires_at=now - timedelta(minutes=1),
        ))
    assert store.consume(flow.state, flow.browser) is None
    with store.database.sessions() as db:
        assert db.get(AuthTransaction, digest(flow.state)) is None


def test_unique_binding_and_constraint_rollback(store, bound_user):
    with pytest.raises(IntegrityError):
        provision(store, "synthetic-subject")
    result, token = store.issue(VerifiedIdentity(ISSUER, "synthetic-subject"), None)
    assert result.user_id == bound_user
    with store.database.sessions() as db:
        assert db.scalars(select(AuthSession.digest)).all() == [digest(token)]
        assert db.get(AuthSession, token.encode()) is None
        assert len(db.scalars(select(User)).all()) == 1
    with pytest.raises(IntegrityError):
        with store.database.sessions.begin() as db:
            db.execute(update(AuthSession).values(expires_at=AuthSession.created_at))
    assert store.resolve(token).status == "authenticated"
    assert store.database.engine.pool.checkedout() == 0


@pytest.mark.parametrize("absolute", [True, False])
def test_session_expiration(store, bound_user, absolute):
    _, token = store.issue(VerifiedIdentity(ISSUER, "synthetic-subject"), None)
    with store.database.sessions.begin() as db:
        now = database_time(db)
        db.execute(update(AuthSession).values(
            created_at=now - timedelta(hours=13),
            last_activity_at=now - (timedelta(seconds=2) if absolute else timedelta(hours=2)),
            expires_at=now - timedelta(seconds=1) if absolute else now + timedelta(hours=1),
        ))
    assert store.resolve(token).status == "expired"


def test_disabled_and_concurrent_revocation(store, bound_user):
    identity = VerifiedIdentity(ISSUER, "synthetic-subject")
    _, token = store.issue(identity, None)
    with store.database.sessions.begin() as db:
        old_activity = database_time(db) - timedelta(minutes=2)
        db.execute(update(AuthSession).values(created_at=old_activity, last_activity_at=old_activity))
    with ThreadPoolExecutor(max_workers=2) as pool:
        resolution = pool.submit(store.resolve, token)
        revocation = pool.submit(store.resolve, token, revoke=True)
        assert revocation.result().status == "revoked"
        assert resolution.result().status in {"authenticated", "revoked"}
    assert store.resolve(token).status == "revoked"
    _, second_token = store.issue(identity, None)
    with store.database.sessions.begin() as db:
        db.execute(update(User).values(state="disabled", deactivated_at=database_time(db)))
    assert store.resolve(second_token).status == "disabled"
    assert store.issue(identity, None)[0].status == "disabled"
    for malformed in (None, "bad-cookie", "é" * 43, "%" * 43):
        assert store.resolve(malformed).status == "unauthenticated"


def test_sampled_activity_and_binding_revocation(store, bound_user):
    identity = VerifiedIdentity(ISSUER, "synthetic-subject")
    _, token = store.issue(identity, None)
    with store.database.sessions.begin() as db:
        old_activity = database_time(db) - timedelta(minutes=2)
        db.execute(update(AuthSession).values(
            created_at=old_activity, last_activity_at=old_activity,
        ))
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert all(result.status == "authenticated" for result in pool.map(store.resolve, [token, token]))
    with store.database.sessions() as db:
        activity = db.get(AuthSession, digest(token)).last_activity_at
        assert activity > old_activity
    assert store.resolve(token).status == "authenticated"
    with store.database.sessions.begin() as db:
        assert db.get(AuthSession, digest(token)).last_activity_at == activity
        db.execute(update(ExternalIdentity).values(revoked_at=database_time(db)))
    assert store.resolve(token).status == "revoked"
    assert store.issue(identity, None)[0].status == "revoked"


def test_store_failure_and_rollback(store, bound_user, monkeypatch):
    identity = VerifiedIdentity(ISSUER, "synthetic-subject")
    _, previous = store.issue(identity, None)
    # Force a uniqueness failure after the existing session has been marked revoked.
    with monkeypatch.context() as patch:
        patch.setattr("backend.app.auth.store.random_token", lambda: previous)
        with pytest.raises(StoreUnavailable):
            store.issue(identity, previous)
    assert store.resolve(previous).status == "authenticated"
    assert store.database.engine.pool.checkedout() == 0

    def refuse(connection, cursor, statement, parameters, context, executemany):
        raise OperationalError("synthetic failure", None, Exception("synthetic unavailable"))

    event.listen(store.database.engine, "before_cursor_execute", refuse)
    try:
        with pytest.raises(StoreUnavailable):
            store.resolve(previous)
        app = create_app(Settings(environment="test"))
        with TestClient(app, base_url=store.settings.origin) as client:
            app.state.database = store.database
            app.state.oidc_provider = Issuer([]).provider()
            client.cookies.set("__Host-neurovision-session", previous)
            result = client.get("/api/v1/auth/session")
            assert result.status_code == 503
            assert result.json() == {"status": "unavailable"}
    finally:
        event.remove(store.database.engine, "before_cursor_execute", refuse)
    assert store.database.engine.pool.checkedout() == 0
