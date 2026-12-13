from io import StringIO
from pathlib import Path
import socket
from types import SimpleNamespace
from typing import Annotated

from alembic import command
from alembic.config import Config
from fastapi import Depends
from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest
from sqlalchemy.exc import InvalidRequestError
from sqlalchemy.orm import Session

from backend.app.core.settings import Settings
from backend.app.database.session import DatabaseUnavailable, get_session
from backend.app.database.settings import DatabaseSettings
from backend.app.main import create_app

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"
# Synthetic parsing fixture. The encoded password tests decoding and redaction.
DSN = "postgresql+psycopg://synthetic_user:test%40only@database.invalid:5432/synthetic"
LOOPBACK_DSN = "postgresql+psycopg://synthetic_user@127.0.0.1:5432/synthetic"


def test_valid_settings_from_environment(monkeypatch):
    monkeypatch.setenv("NEUROVISION_DATABASE_CONNECT_TIMEOUT", "4")
    settings = DatabaseSettings.from_environment(DSN)
    assert settings.url.password == "test@only"
    assert settings.url.database == "synthetic"
    assert settings.connect_timeout == 4
    assert "test@only" not in repr(settings)


@pytest.mark.parametrize("username", [
    "postgres",
    "neurovision_auth_owner",
    "neurovision_auth_migration",
    "neurovision_auth_migration_login",
])
def test_runtime_rejects_administrative_and_migration_identities(username):
    settings = DatabaseSettings(dsn=f"postgresql+psycopg://{username}@127.0.0.1/synthetic")
    with pytest.raises(ValueError, match="prohibited at runtime"):
        settings.validate_runtime_identity()


@pytest.mark.parametrize("username", [
    "neurovision_dev",
    "neurovision_test",
    "neurovision_auth_api_login",
    "neurovision_auth_worker_login",
    "neurovision_auth_maintenance_login",
])
def test_runtime_accepts_non_administrative_identities(username):
    settings = DatabaseSettings(dsn=f"postgresql+psycopg://{username}@127.0.0.1/synthetic")
    settings.validate_runtime_identity()


@pytest.mark.parametrize("dsn", [
    "sqlite:///:memory:", "postgresql://research@localhost/synthetic",
    "invalid-secret-string", "postgresql+psycopg://research@localhost",
    "postgresql+psycopg://localhost/synthetic", DSN.replace("5432", "65536"),
    DSN.replace("5432", "invalid"), DSN + "?host=elsewhere",
    DSN + "?sslmode=invalid", DSN + "?sslmode=disable&sslmode=require",
])
def test_invalid_dsn_hides_input(dsn):
    with pytest.raises(ValidationError) as exc:
        DatabaseSettings(dsn=dsn)
    assert dsn not in str(exc.value)


@pytest.mark.parametrize("timeout", ["0", "31", "invalid"])
def test_invalid_connect_timeout(monkeypatch, timeout):
    monkeypatch.setenv("NEUROVISION_DATABASE_CONNECT_TIMEOUT", timeout)
    with pytest.raises(ValidationError, match="connect_timeout"):
        DatabaseSettings.from_environment(DSN)


def test_offline_upgrade_and_downgrade_without_credentials(monkeypatch):
    monkeypatch.delenv("NEUROVISION_DATABASE_URL", raising=False)
    output = StringIO()
    config = Config(str(ALEMBIC_INI), output_buffer=output)
    command.upgrade(config, "head", sql=True)
    command.downgrade(config, "head:base", sql=True)
    sql = output.getvalue()
    assert "CREATE TABLE alembic_version" in sql
    assert "INSERT INTO alembic_version" in sql
    assert "0001_foundation" in sql
    assert "DELETE FROM alembic_version" in sql
    assert "0002_research_domain" in sql
    assert "0003_imaging_domain" in sql
    assert "0004_analysis_domain" in sql
    assert "0005_artifacts_notes_audit" in sql
    assert "0006_publication_integrity" in sql
    assert "0007_authentication_foundation" in sql
    assert sql.count("CREATE TABLE") == 19
    for table in (
        "users", "research_projects", "project_memberships", "research_participants",
        "cases", "mri_studies", "mri_series", "mri_slices",
        "model_versions", "analysis_runs", "analysis_results",
        "private_artifacts", "analysis_output_artifacts", "research_notes", "audit_events",
        "external_identities", "auth_sessions", "auth_transactions",
    ):
        assert f"CREATE TABLE {table} (" in sql
        assert f"DROP TABLE {table};" in sql
    with pytest.raises(RuntimeError, match="NEUROVISION_DATABASE_URL"):
        command.upgrade(config, "head")


def test_bad_database_configuration_fails_lifespan_without_credentials(monkeypatch):
    monkeypatch.setenv("NEUROVISION_DATABASE_URL", "invalid-secret-string")
    with pytest.raises(ValidationError) as exc:
        with TestClient(create_app(Settings())):
            pytest.fail("Invalid database configuration started the app")
    assert "invalid-secret-string" not in str(exc.value)


def test_lifespan_with_unavailable_postgres(monkeypatch):
    with socket.socket() as unused_listener:
        unused_listener.bind(("127.0.0.1", 0))
        port = unused_listener.getsockname()[1]
        monkeypatch.setenv("NEUROVISION_DATABASE_URL", LOOPBACK_DSN.replace(":5432/", f":{port}/"))
        monkeypatch.setenv("NEUROVISION_DATABASE_CONNECT_TIMEOUT", "1")
        predictor = SimpleNamespace(epoch=14, threshold=0.5)
        app = create_app(Settings(checkpoint_path=Path("unused")), model_loader=lambda *_: predictor)
        with TestClient(app) as client:
            database = app.state.database
            pool = database.engine.pool
            assert client.get("/api/v1/health").json() == {"status": "ok"}
            assert client.get("/api/v1/ready").json() == {"status": "ready"}
            with pytest.raises(DatabaseUnavailable, match="^Database unavailable$"):
                database.check_connection()
            assert pool.checkedout() == 0
        assert app.state.database is None
        assert database.engine.pool is not pool


@pytest.mark.parametrize("enabled", [True, False])
def test_fastapi_session_dependency_closes_session(monkeypatch, enabled):
    monkeypatch.delenv("NEUROVISION_DATABASE_URL", raising=False)
    if enabled:
        monkeypatch.setenv("NEUROVISION_DATABASE_URL", DSN)
    app = create_app(Settings())
    sessions = []

    @app.get("/verify-session", include_in_schema=False)
    def verify_session(session: Annotated[Session, Depends(get_session)]):
        sessions.append(session)
        return {"status": "ok"}

    with TestClient(app) as client:
        response = client.get("/verify-session")
        assert response.status_code == (200 if enabled else 503)
        if enabled:
            with pytest.raises(InvalidRequestError):
                sessions[0].begin()
        else:
            assert response.json() == {"detail": "Database unavailable"}
            assert sessions == []
