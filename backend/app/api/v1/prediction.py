import asyncio
import logging
from typing import cast
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool

from ...baseline import BASELINE_METADATA
from ...model_registry import ModelMetadata
from ...mri_input import UploadError
from ...segmentation import PredictionResponse, SegmentationPredictor, segment_upload
from .validation import UPLOAD_BODY, UPLOAD_ERRORS, ValidationErrorResponse, read_mri_upload

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post(
    "/segmentation/predict",
    tags=["segmentation"],
    summary="Run baseline segmentation on a dataset-compatible TIFF",
    responses={
        **UPLOAD_ERRORS,
        429: {
            "model": ValidationErrorResponse,
            "description": "This worker is at prediction capacity",
            "headers": {"Retry-After": {"schema": {"type": "integer"}}},
        },
        500: {"model": ValidationErrorResponse, "description": "Prediction failed"},
        503: {"model": ValidationErrorResponse, "description": "Baseline model unavailable"},
    },
    openapi_extra=UPLOAD_BODY,
)
async def predict_segmentation(request: Request, response: Response) -> PredictionResponse:
    entry = request.app.state.model_registry.get(BASELINE_METADATA.model_id)
    predictor = cast(SegmentationPredictor | None, entry.instance)
    if predictor is None:
        raise HTTPException(503, "Baseline model unavailable")

    capacity: asyncio.Semaphore = request.app.state.prediction_capacity
    if capacity.locked():
        raise HTTPException(429, "Prediction capacity exhausted", headers={"Retry-After": "1"})
    # The immediate acquire has no suspension point when a permit is available.
    await capacity.acquire()
    try:
        data = await read_mri_upload(request)
        response.headers["Cache-Control"] = "no-store"
        return await _predict(request, data, predictor, entry.adapter.metadata)
    finally:
        capacity.release()


async def _predict(
    request: Request, data: bytes, predictor: SegmentationPredictor, metadata: ModelMetadata
) -> PredictionResponse:
    request_id = uuid4()
    try:
        job = asyncio.create_task(run_in_threadpool(
            segment_upload, data, request.app.state.settings.max_upload_bytes,
            predictor, metadata, request_id,
        ))
        try:
            return await asyncio.shield(job)
        except asyncio.CancelledError:
            # Repeated cancellation must not free the permit before the native work exits.
            while not job.done():
                try:
                    await asyncio.wait({job})
                except asyncio.CancelledError:
                    continue
            if not job.cancelled():
                job.exception()
            raise
    except UploadError as exc:
        raise HTTPException(exc.status_code, exc.detail) from None
    except Exception:
        logger.exception("Prediction failed for request %s", request_id)
        raise HTTPException(500, "Segmentation prediction failed") from None
