from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from backend.app.baseline import BASELINE_METADATA
from backend.app.core.settings import Settings


@pytest.fixture
def app_factory(monkeypatch):
    monkeypatch.setenv("NEUROVISION_ENV", "test")
    monkeypatch.delenv("NEUROVISION_CHECKPOINT", raising=False)
    monkeypatch.delenv("NEUROVISION_MODEL_DEVICE", raising=False)
    from backend.app.main import create_app

    return create_app


def test_disabled_model_leaves_api_live(app_factory):
    loader = Mock()
    with TestClient(app_factory(Settings(), model_loader=loader)) as client:
        response = client.get("/api/v1/ready")
        assert response.status_code == 503
        assert response.json() == {"status": "not_ready"}
        assert client.get("/api/v1/health").json() == {"status": "ok"}
    loader.assert_not_called()


def test_model_is_loaded_once_and_released(app_factory, tmp_path):
    checkpoint = tmp_path / "baseline.pth"
    loader = Mock(return_value=Mock(epoch=14, threshold=0.5))
    app = app_factory(Settings(checkpoint_path=checkpoint), model_loader=loader)
    with TestClient(app) as client:
        for _ in range(2):
            response = client.get("/api/v1/ready")
            assert response.status_code == 200
            assert response.json() == {"status": "ready"}
        assert app.state.model_registry.get(BASELINE_METADATA.model_id).instance is loader.return_value
    assert app.state.model_registry.get(BASELINE_METADATA.model_id).instance is None
    loader.assert_called_once_with(checkpoint, "cpu")


def test_load_failure_keeps_api_live_and_hides_details(app_factory, tmp_path):
    loader = Mock(side_effect=ValueError("private checkpoint details"))
    app = app_factory(
        Settings(checkpoint_path=tmp_path / "baseline.pth"), model_loader=loader
    )
    with TestClient(app) as client:
        response = client.get("/api/v1/ready")
        assert response.status_code == 503
        assert response.json() == {"status": "not_ready"}
        assert client.get("/api/v1/health").status_code == 200


def test_missing_checkpoint_with_real_loader(app_factory, tmp_path):
    app = app_factory(Settings(checkpoint_path=tmp_path / "missing.pth"))
    with TestClient(app) as client:
        assert client.get("/api/v1/ready").status_code == 503
