from pathlib import Path
from shutil import copytree
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from backend.app.core.settings import Settings


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("NEUROVISION_ENV", "test")
    monkeypatch.delenv("NEUROVISION_CHECKPOINT", raising=False)
    monkeypatch.delenv("NEUROVISION_MODEL_DEVICE", raising=False)
    from backend.app.main import create_app

    with TestClient(create_app(Settings(environment="test"))) as test_client:
        yield test_client


def test_health(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_openapi(client):
    assert client.get("/docs").status_code == 200
    response = client.get("/openapi.json")
    assert response.status_code == 200
    assert "get" in response.json()["paths"]["/api/v1/health"]


@pytest.mark.parametrize(
    ("method", "path", "status"),
    [("GET", "/api/v1/unknown", 404), ("POST", "/api/v1/health", 405)],
)
def test_http_errors(client, method, path, status):
    response = client.request(method, path)
    assert response.status_code == status
    assert response.json()["detail"]


def test_startup_without_ml(monkeypatch, tmp_path):
    # Stage only the application package to exclude local ML files and artifacts.
    backend = Path(__file__).resolve().parents[1]
    copytree(backend / "app", tmp_path / "backend" / "app")
    (tmp_path / "backend" / "__init__.py").touch()
    monkeypatch.setenv("NEUROVISION_ENV", "test")
    monkeypatch.delenv("NEUROVISION_CHECKPOINT", raising=False)
    monkeypatch.delenv("NEUROVISION_MODEL_DEVICE", raising=False)
    monkeypatch.delenv("PYTHONPATH", raising=False)
    subprocess.run(
        [sys.executable, "-B", "-c", """
import sys

class RejectMLImports:
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {
            'torch', 'cv2', 'segmentation_models_pytorch', 'config',
            'dataset', 'model', 'losses', 'metrics', 'train', 'evaluate', 'predict',
        }:
            raise ImportError(fullname)

sys.meta_path.insert(0, RejectMLImports())
from fastapi.testclient import TestClient
from backend.app.main import app

with TestClient(app) as client:
    response = client.get('/api/v1/health')
    assert response.status_code == 200
    assert response.json() == {'status': 'ok'}
"""],
        cwd=tmp_path,
        check=True,
        timeout=30,
    )
