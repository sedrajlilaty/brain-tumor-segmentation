"""Run explicitly with the local ML environment and trusted baseline artifacts."""

import csv
from pathlib import Path
from unittest.mock import patch
import weakref

import cv2
from fastapi.testclient import TestClient
import numpy as np
import pytest
import torch

from backend.app.baseline import BASELINE_METADATA, load_baseline
from backend.app.core.settings import Settings
from backend.app.main import create_app
from backend.app.mri_input import decode_mri_tiff
from config import EXPERIMENT_NAME, MANIFEST_PATH, MODELS_DIR, PROJECT_ROOT
from predict import BrainTumorPredictor

CHECKPOINT = MODELS_DIR / EXPERIMENT_NAME / "best_model.pth"
SAMPLES_PER_CLASS = 3
PROBABILITY_ATOL = 1e-6


@pytest.fixture(scope="module")
def validation_samples():
    with MANIFEST_PATH.open(encoding="utf-8", newline="") as manifest:
        rows = sorted(
            (row for row in csv.DictReader(manifest) if row["split"] == "val"),
            key=lambda row: (row["patient_id"], row["image_path"]),
        )

    groups: dict[bool, list[Path]] = {True: [], False: []}
    selected_patients: set[str] = set()
    for row in rows:
        patient = row["patient_id"]
        if patient in selected_patients:
            continue
        mask_path = PROJECT_ROOT / row["mask_path"]
        assert mask_path.is_file(), "A validation reference mask is missing"
        reference = cv2.imread(str(mask_path), cv2.IMREAD_UNCHANGED)
        assert reference is not None, "A validation reference mask is unreadable"
        positive = bool(np.any(reference == 255))
        if len(groups[positive]) == SAMPLES_PER_CLASS:
            continue
        groups[positive].append(PROJECT_ROOT / row["image_path"])
        selected_patients.add(patient)
        if len(selected_patients) == 2 * SAMPLES_PER_CLASS:
            break

    assert all(len(group) == SAMPLES_PER_CLASS for group in groups.values())
    return groups


def test_training_and_standalone_use_imagenet_by_default():
    import model
    import train

    assert train.build_model is model.build_model
    with patch.object(model.smp, "Unet", wraps=model.smp.Unet) as unet:
        training_model = train.build_model()
        assert unet.call_args.kwargs["encoder_weights"] == "imagenet"
        del training_model
        predictor = BrainTumorPredictor(CHECKPOINT, device="cpu")
        assert unet.call_args.kwargs["encoder_weights"] == "imagenet"
        assert predictor.threshold == 0.5


@pytest.mark.parametrize("device", ["cpu", "cuda"])
def test_prediction_parity_and_real_lifespan(device, validation_samples):
    if device == "cuda" and not torch.cuda.is_available():
        pytest.skip("CUDA is unavailable in the local ML runtime")

    import model

    standalone = BrainTumorPredictor(CHECKPOINT, device=device)
    loads = 0

    def offline_loader(path, target_device):
        nonlocal loads
        loads += 1
        with (
            patch("socket.socket.connect", side_effect=AssertionError("Network disabled")),
            patch("socket.socket.connect_ex", side_effect=AssertionError("Network disabled")),
            patch.object(model.smp, "Unet", wraps=model.smp.Unet) as unet,
        ):
            predictor = load_baseline(path, target_device)
            assert unet.call_args.kwargs["encoder_weights"] is None
            return predictor

    settings = Settings(environment="test", checkpoint_path=CHECKPOINT, model_device=device)
    app = create_app(settings, model_loader=offline_loader)
    entry = app.state.model_registry.get(BASELINE_METADATA.model_id)
    with TestClient(app) as client:
        for _ in range(3):
            response = client.get("/api/v1/ready")
            assert response.status_code == 200 and response.json() == {"status": "ready"}
        assert client.get("/api/v1/health").json() == {"status": "ok"}
        assert loads == 1
        backend = entry.instance
        metadata = client.get("/api/v1/models").json()[0]
        assert metadata["status"] == "ready"
        assert metadata["checkpoint_epoch"] == backend.epoch
        assert metadata["threshold"] == backend.threshold
        owned_model = weakref.ref(backend)
        assert backend.device == standalone.device
        assert backend.epoch == standalone.epoch == 14
        assert backend.threshold == standalone.threshold == 0.5
        for positive, paths in validation_samples.items():
            differences = []
            counts = []
            for path in paths:
                assert path.is_file(), "A validation image is missing"
                original, old_tensor = standalone.preprocess(path)
                uploaded = decode_mri_tiff(path.read_bytes(), settings.max_upload_bytes)
                np.testing.assert_array_equal(uploaded, original)
                _, new_tensor = backend.preprocess(path)
                torch.testing.assert_close(old_tensor, new_tensor, rtol=0, atol=0)
                old = standalone.predict(path)
                new = backend.predict(path)
                previous_scores = old["probability_map"]
                current_scores = new["probability_map"]
                differences.append(float(np.max(np.abs(previous_scores - current_scores))))
                assert np.isfinite(previous_scores).all() and np.isfinite(current_scores).all()
                np.testing.assert_allclose(current_scores, previous_scores, rtol=0, atol=PROBABILITY_ATOL)
                np.testing.assert_array_equal(new["mask"], old["mask"])
                assert new["positive_pixels"] == old["positive_pixels"]
                counts.append(new["positive_pixels"])
                np.testing.assert_array_equal(
                    backend.create_overlay(new["image"], new["mask"]),
                    standalone.create_overlay(old["image"], old["mask"]),
                )
            label = "reference-positive" if positive else "reference-negative"
            print(f"{device} {label}: max abs probability differences={differences}, positive pixels={counts}")
        del backend
    assert app.state.model_registry.get(BASELINE_METADATA.model_id).instance is None
    assert owned_model() is None
    assert loads == 1


def test_invalid_checkpoint_keeps_api_live(tmp_path):
    invalid_checkpoint = tmp_path / "invalid.pth"
    invalid_checkpoint.write_bytes(b"invalid checkpoint")
    app = create_app(Settings(environment="test", checkpoint_path=invalid_checkpoint))
    with TestClient(app) as client:
        response = client.get("/api/v1/ready")
        assert response.status_code == 503
        assert response.json() == {"status": "not_ready"}
        assert client.get("/api/v1/health").status_code == 200
    assert app.state.model_registry.get(BASELINE_METADATA.model_id).instance is None
