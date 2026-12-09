from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from ...mri_input import UploadError, decode_mri_tiff
from ...multipart import multipart_upload

router = APIRouter()


class ValidationResponse(BaseModel):
    status: Literal["valid"] = "valid"
    detected_format: Literal["tiff"] = "tiff"
    height: int
    width: int
    channels: int
    dtype: Literal["uint8"] = "uint8"
    compatible: Literal[True] = True


class ValidationErrorResponse(BaseModel):
    detail: str


UPLOAD_ERRORS = {
    code: {"model": ValidationErrorResponse, "description": description}
    for code, description in {
        400: "Malformed multipart or TIFF content",
        413: "File or multipart request too large",
        415: "Unsupported media type or TIFF layout",
        422: "Missing file or incompatible image properties",
    }.items()
}

UPLOAD_BODY = {
    "requestBody": {
        "required": True,
        "content": {
            "multipart/form-data": {
                "schema": {
                    "type": "object",
                    "required": ["file"],
                    "properties": {"file": {"type": "string", "format": "binary"}},
                },
            },
        },
    },
}


async def read_mri_upload(request: Request) -> bytes:
    limit = request.app.state.settings.max_upload_bytes
    try:
        async with multipart_upload(request, limit) as upload:
            if upload.size is not None and upload.size > limit:
                raise UploadError(413, "Upload exceeds the configured file size limit")
            data = await upload.read(limit + 1)
        return data
    except UploadError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None


@router.post(
    "/segmentation/validate",
    tags=["segmentation"],
    summary="Validate a TIFF against the structural input contract",
    description="Validates file structure and decoded properties for research use.",
    responses=UPLOAD_ERRORS,
    openapi_extra=UPLOAD_BODY,
)
async def validate_segmentation_input(request: Request) -> ValidationResponse:
    data = await read_mri_upload(request)
    try:
        image = await run_in_threadpool(
            decode_mri_tiff, data, request.app.state.settings.max_upload_bytes
        )
    except UploadError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    height, width, channels = image.shape
    return ValidationResponse(height=height, width=width, channels=channels)
