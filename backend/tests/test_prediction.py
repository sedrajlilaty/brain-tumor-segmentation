import asyncio
from base64 import b64decode
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from uuid import UUID

import cv2
import httpx
import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.app.core.settings import Settings
from backend.app.main import create_app
from test_upload_validation import encode

URL = "/api/v1/segmentation/predict"


class FakePredictor:
    epoch = 14
    threshold = 0.5

    def __init__(self):
        self.mask = np.zeros((256, 256), dtype=np.uint8)
        self.scores = np.full(self.mask.shape, 0.25, dtype=np.float32)
        self.calls = 0
        self.failure = None
        self.started = Event()
        self.release = Event()
        self.release.set()

    def predict_array(self, image):
        self.calls += 1
        assert image[0, 0].tolist() == [10, 20, 30]
        self.started.set()
        if not self.release.wait(10):
            raise RuntimeError("Test did not release inference")
        if self.failure:
            raise self.failure
        return {"mask": self.mask, "probability_map": self.scores}

    def create_overlay(self, image, mask):
        overlay = cv2.cvtColor(image[:, :, 1], cv2.COLOR_GRAY2BGR)
        overlay[mask != 0] = [0, 0, 255]
        return overlay


@pytest.fixture
def predictor():
    return FakePredictor()


@pytest.fixture
def app(predictor):
    return create_app(
        Settings(checkpoint_path=Path("unused")),
        model_loader=lambda *args: predictor,
    )


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def files():
    return {"file": ("sample.tiff", encode()[0], "image/tiff")}


def decode_png(blob):
    assert blob["encoding"] == "base64"
    assert blob["media_type"] == "image/png"
    raw = b64decode(blob["data"], validate=True)
    assert raw.startswith(b"\x89PNG\r\n\x1a\n")
    return cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_UNCHANGED)


@pytest.mark.parametrize("positive", [False, True])
def test_success(client, files, predictor, positive):
    if positive:
        predictor.mask[0, 0] = 255
        predictor.scores[0, 0] = 0.75
    response = client.post(URL, files=files)
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    data = response.json()
    assert set(data) == {
        "request_id", "model_id", "model_version", "checkpoint_epoch", "threshold",
        "height", "width", "channels", "inference_time_ms", "binary_mask", "flair_image",
        "overlay_image", "probability_map_visualization", "quantitative_analysis",
        "research_use_disclaimer",
    }
    assert UUID(data["request_id"]).version == 4
    assert (data["height"], data["width"], data["channels"]) == (256, 256, 3)
    assert (data["model_id"], data["model_version"]) == ("lgg_segmentation", "baseline_resnet18_v1")
    assert (data["checkpoint_epoch"], data["threshold"]) == (14, 0.5)
    assert data["inference_time_ms"] >= 0
    assert "No clinical validation" in data["research_use_disclaimer"]
    np.testing.assert_array_equal(decode_png(data["binary_mask"]), predictor.mask)
    assert (decode_png(data["flair_image"]) == 20).all()
    np.testing.assert_array_equal(
        decode_png(data["overlay_image"]), predictor.create_overlay(encode()[1], predictor.mask)
    )
    scores = data["probability_map_visualization"]
    assert scores["scaling"] == "uint8_round_score_times_255"
    np.testing.assert_array_equal(decode_png(scores), np.rint(predictor.scores * 255).astype(np.uint8))
    analysis = data["quantitative_analysis"]
    assert analysis["positive_pixels"] == int(positive)
    assert analysis["mean_positive_model_score"] == (0.75 if positive else None)
    assert analysis["largest_component_pixels"] == (1 if positive else None)
    assert predictor.calls == 1
    schema = client.get("/openapi.json").json()["paths"][URL]["post"]
    assert "multipart/form-data" in schema["requestBody"]["content"]
    assert set(schema["responses"]) == {"200", "400", "413", "415", "422", "429", "500", "503"}


def test_unavailable(files):
    with TestClient(create_app(Settings())) as client:
        response = client.post(URL, files=files)
        assert response.status_code == 503
        assert response.json() == {"detail": "Baseline model unavailable"}
        assert client.get("/api/v1/health").status_code == 200


@pytest.mark.parametrize(("body", "status"), [(b"", 400), (b"plain text", 415), (b"x" * 525000, 413)])
def test_invalid_upload(client, predictor, body, status):
    assert client.post(URL, files={"file": ("sample.tiff", body)}).status_code == status
    assert predictor.calls == 0


@pytest.mark.parametrize("score", [np.nan, np.inf, -np.inf])
def test_nonfinite_outputs(client, predictor, files, score):
    predictor.scores[0, 0] = score
    response = client.post(URL, files=files)
    assert response.status_code == 500
    assert response.json() == {"detail": "Segmentation prediction failed"}
    predictor.scores[0, 0] = 0.25
    assert client.post(URL, files=files).status_code == 200


def test_capacity_and_recovery(client, predictor, files):
    predictor.failure = RuntimeError("private internal path")
    predictor.release.clear()
    with ThreadPoolExecutor(max_workers=1) as pool:
        first = pool.submit(client.post, URL, files=files)
        try:
            assert predictor.started.wait(5)
            busy = client.post(URL, files=files)
            assert busy.status_code == 429
            assert busy.headers["Retry-After"] == "1"
            assert client.get("/api/v1/health").status_code == 200
            assert predictor.calls == 1
        finally:
            predictor.release.set()
        failed = first.result(timeout=5)
    assert failed.status_code == 500
    assert failed.json() == {"detail": "Segmentation prediction failed"}
    predictor.failure = None
    assert client.post(URL, files=files).status_code == 200
    assert client.get("/api/v1/ready").status_code == 200


def test_cancellation_does_not_release_running_slot(app, predictor, files):
    async def scenario():
        async with app.router.lifespan_context(app), httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            first = asyncio.create_task(client.post(URL, files=files))
            try:
                assert await asyncio.to_thread(predictor.started.wait, 5)
                first.cancel()
                await asyncio.sleep(0)
                first.cancel()
                assert (await client.post(URL, files=files)).status_code == 429
            finally:
                predictor.release.set()
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(first, timeout=5)
            assert (await client.post(URL, files=files)).status_code == 200

    predictor.release.clear()
    asyncio.run(scenario())


def test_upload_is_closed_before_inference(client, monkeypatch, predictor):
    from starlette.datastructures import UploadFile

    closed = []
    seen_during_prediction = []
    original = UploadFile.close

    async def track_close(upload):
        await original(upload)
        closed.append(upload.file.closed)

    def fail_after_cleanup(image):
        seen_during_prediction.extend(closed)
        raise RuntimeError("Simulated inference failure")

    monkeypatch.setattr(UploadFile, "close", track_close)
    monkeypatch.setattr(predictor, "predict_array", fail_after_cleanup)
    file, _ = encode(compression=1)
    assert client.post(URL, files={"file": ("test.tiff", file)}).status_code == 500
    assert closed == [True]
    assert seen_during_prediction == [True]
