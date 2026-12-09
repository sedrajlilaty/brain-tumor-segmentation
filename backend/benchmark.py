"""Benchmark one device per process with the trusted local Baseline V1 checkpoint."""

import argparse
from collections.abc import Callable
import json
import os
from pathlib import Path
import platform
from time import perf_counter
from unittest.mock import patch

import cv2
import fastapi
from fastapi import routing
from fastapi.testclient import TestClient
import numpy as np
import psutil
import torch

from backend.app import segmentation
from backend.app.baseline import load_baseline
from backend.app.core.settings import Settings
from backend.app.main import create_app

MIB = 1024**2


def milliseconds(started: float) -> float:
    return (perf_counter() - started) * 1000


def summary(values: list[float]) -> dict[str, float]:
    return {
        "median": round(float(np.median(values)), 3),
        "p95": round(float(np.percentile(values, 95)), 3),
    }


def sample_tiff() -> bytes:
    rng = np.random.default_rng(42)
    image = rng.integers(0, 256, size=(256, 256, 3), dtype=np.uint8)
    ok, encoded = cv2.imencode(".tiff", image, [cv2.IMWRITE_TIFF_COMPRESSION, 1])
    if not ok:
        raise RuntimeError("Synthetic TIFF encoding failed")
    return encoded.tobytes()


def benchmark(checkpoint: Path, device: str, warmups: int, repeats: int, data: bytes) -> dict:
    is_cuda = device == "cuda"
    synchronize: Callable[[], None] = torch.cuda.synchronize if is_cuda else lambda: None
    process = psutil.Process()
    samples: dict[str, list[float]] = {
        "tiff_preflight_decode_ms": [],
        "response_serialization_ms": [],
    }
    cold_start_ms = 0.0

    def timed_loader(path, target_device):
        nonlocal cold_start_ms
        started = perf_counter()
        model = load_baseline(path, target_device)
        synchronize()
        cold_start_ms = milliseconds(started)
        return model

    def timed_decode(*args, **kwargs):
        started = perf_counter()
        image = decode(*args, **kwargs)
        samples["tiff_preflight_decode_ms"].append(milliseconds(started))
        return image

    async def timed_serialize(*args, **kwargs):
        started = perf_counter()
        encoded = await serialize(*args, **kwargs)
        samples["response_serialization_ms"].append(milliseconds(started))
        return encoded

    def request(client: TestClient) -> tuple[float, float, int]:
        synchronize()
        started = perf_counter()
        response = client.post(
            "/api/v1/segmentation/predict",
            files={"file": ("benchmark.tiff", data, "image/tiff")},
        )
        synchronize()
        elapsed = milliseconds(started)
        response.raise_for_status()
        return elapsed, response.json()["inference_time_ms"], len(response.content)

    decode = segmentation.decode_mri_tiff
    serialize = routing.serialize_response
    settings = Settings(checkpoint_path=checkpoint, model_device=device)
    app = create_app(settings, model_loader=timed_loader)
    rss_before = process.memory_info().rss
    # A new process starts its CUDA allocator counters at zero.
    with (
        patch.object(segmentation, "decode_mri_tiff", timed_decode),
        patch.object(routing, "serialize_response", timed_serialize),
        TestClient(app) as client,
    ):
        rss_loaded = process.memory_info().rss
        first_request, first_inference, first_bytes = request(client)
        for _ in range(warmups):
            request(client)
        for values in samples.values():
            values.clear()
        measurements = []
        working_rss = []
        for _ in range(repeats):
            measurements.append(request(client))
            working_rss.append(process.memory_info().rss)
        if any(len(values) != repeats for values in samples.values()):
            raise RuntimeError("Expected one decode and one serialization per request")

    e2e, inference, sizes = zip(*measurements)
    return {
        "device": device,
        "accelerator": torch.cuda.get_device_name() if is_cuda else None,
        "cpu": platform.processor(),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "pytorch": torch.__version__,
        "fastapi": fastapi.__version__,
        "opencv": cv2.__version__,
        "numpy": np.__version__,
        "psutil": psutil.__version__,
        "cuda_runtime": torch.version.cuda,
        "torch_threads": torch.get_num_threads(),
        "omp_num_threads": os.environ.get("OMP_NUM_THREADS"),
        "warmup_requests_excluding_first": warmups,
        "measured_warm_requests": repeats,
        "input_bytes": len(data),
        "model_cold_start_ms": round(cold_start_ms, 3),
        "first_inference_ms": round(first_inference, 3),
        "first_request_ms": round(first_request, 3),
        "first_response_bytes": first_bytes,
        "warm_inference_ms": summary(list(inference)),
        "warm_request_ms": summary(list(e2e)),
        **{name: summary(values) for name, values in samples.items()},
        "warm_response_bytes": {"min": min(sizes), "max": max(sizes)},
        "rss_mib": {
            "before_model_load": round(rss_before / MIB, 2),
            "loaded": round(rss_loaded / MIB, 2),
            "max_sampled_after_warm_requests": round(max(working_rss) / MIB, 2),
        },
        "cuda_peak_mib": {
            "allocated": round(torch.cuda.max_memory_allocated() / MIB, 2),
            "reserved": round(torch.cuda.max_memory_reserved() / MIB, 2),
        } if is_cuda else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", required=True, type=Path)
    parser.add_argument("--device", required=True, choices=("cpu", "cuda"))
    parser.add_argument("--warmups", type=int, default=5)
    parser.add_argument("--repeats", type=int, default=50)
    parser.add_argument("--image", type=Path, help="Optional local dataset-compatible TIFF")
    args = parser.parse_args()
    if args.warmups < 1 or args.repeats < 20:
        parser.error("Use at least one warm-up and 20 measured requests")
    if args.device == "cuda" and not torch.cuda.is_available():
        parser.error("CUDA is unavailable in this runtime")
    data = args.image.read_bytes() if args.image else sample_tiff()
    report = benchmark(args.checkpoint, args.device, args.warmups, args.repeats, data)
    report["input"] = "local TIFF" if args.image else "seeded synthetic TIFF"
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
