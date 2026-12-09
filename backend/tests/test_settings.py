import pytest
from pydantic import ValidationError

from backend.app.core.settings import Settings


def test_default_environment(monkeypatch):
    monkeypatch.delenv("NEUROVISION_ENV", raising=False)
    assert Settings.from_environment().environment == "development"


@pytest.mark.parametrize("environment", ["development", "test", "production"])
def test_environment_override(monkeypatch, environment):
    monkeypatch.setenv("NEUROVISION_ENV", environment)
    assert Settings.from_environment().environment == environment


@pytest.mark.parametrize("environment", ["", "staging"])
def test_invalid_environment(monkeypatch, environment):
    monkeypatch.setenv("NEUROVISION_ENV", environment)
    with pytest.raises(ValidationError, match="environment"):
        Settings.from_environment()


def test_invalid_model_device(monkeypatch):
    monkeypatch.setenv("NEUROVISION_ENV", "test")
    monkeypatch.setenv("NEUROVISION_MODEL_DEVICE", "gpu")
    with pytest.raises(ValidationError, match="model_device"):
        Settings.from_environment()


@pytest.mark.parametrize("value", ["0", "-1", "bad"])
def test_invalid_prediction_limit(monkeypatch, value):
    monkeypatch.setenv("NEUROVISION_MAX_CONCURRENT_PREDICTIONS", value)
    with pytest.raises(ValidationError, match="max_concurrent_predictions"):
        Settings.from_environment()


def test_prediction_limit_from_environment(monkeypatch):
    monkeypatch.delenv("NEUROVISION_MAX_CONCURRENT_PREDICTIONS", raising=False)
    assert Settings.from_environment().max_concurrent_predictions == 1
    monkeypatch.setenv("NEUROVISION_MAX_CONCURRENT_PREDICTIONS", "2")
    assert Settings.from_environment().max_concurrent_predictions == 2
