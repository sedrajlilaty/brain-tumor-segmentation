from unittest.mock import Mock

from fastapi.testclient import TestClient
import pytest

from backend.app.baseline import BASELINE_METADATA, BaselineAdapter
from backend.app.core.settings import Settings
from backend.app.main import create_app
from backend.app.model_registry import ModelRegistry, ModelStatus


def test_model_registration_and_lookup():
    registry = ModelRegistry()
    adapter = BaselineAdapter()
    entry = registry.register(adapter)
    assert registry.get("lgg_segmentation") is entry
    assert entry.adapter is adapter
    with pytest.raises(ValueError, match="Duplicate model identifier"):
        registry.register(adapter)
    with pytest.raises(KeyError, match="Unknown model identifier"):
        registry.get("unknown")


@pytest.mark.parametrize(
    ("epoch", "threshold", "expected"),
    [(14, 0.5, "ready"), (22, 0.5, "unavailable"), (14, 0.75, "unavailable")],
)
def test_models_schema_and_consistency(tmp_path, epoch, threshold, expected):
    checkpoint = tmp_path / "trusted-baseline.pth"
    loader = Mock(return_value=Mock(epoch=epoch, threshold=threshold))
    app = create_app(Settings(checkpoint_path=checkpoint), model_loader=loader)

    with TestClient(app) as client:
        response = client.get("/api/v1/models")
        assert response.status_code == 200
        metadata, = response.json()
        assert ModelStatus.model_validate(metadata).status == expected
        assert metadata == {
            "model_id": "lgg_segmentation",
            "display_name": "LGG MRI Segmentation",
            "task": "binary_segmentation",
            "version": "baseline_resnet18_v1",
            "architecture": "U-Net with ResNet18 encoder",
            "checkpoint_epoch": 14,
            "threshold": 0.5,
            "input_contract": {
                "file_format": "tiff",
                "shape": [256, 256, 3],
                "dtype": "uint8",
                "channel_order": ["post-contrast", "FLAIR", "pre-contrast"],
            },
            "research_use_limitation": BASELINE_METADATA.research_use_limitation,
            "status": expected,
        }
        assert client.get("/api/v1/ready").status_code == (200 if expected == "ready" else 503)
        schema = client.get("/openapi.json").json()
        response_type = schema["paths"]["/api/v1/models"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]
        assert response_type["items"]["$ref"] == "#/components/schemas/ModelStatus"
    loader.assert_called_once_with(checkpoint, "cpu")
    assert not app.state.model_registry.get("lgg_segmentation").ready


def test_models_list_when_checkpoint_is_unconfigured():
    with TestClient(create_app(Settings())) as client:
        assert client.get("/api/v1/models").json()[0]["status"] == "unavailable"
