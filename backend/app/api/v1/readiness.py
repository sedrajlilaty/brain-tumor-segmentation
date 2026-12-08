from typing import Literal

from fastapi import APIRouter, Request, Response, status
from pydantic import BaseModel

router = APIRouter()


class ReadinessResponse(BaseModel):
    status: Literal["ready", "not_ready"]


@router.get(
    "/ready",
    tags=["health"],
    responses={503: {"model": ReadinessResponse, "description": "Model unavailable"}},
)
async def readiness(request: Request, response: Response) -> ReadinessResponse:
    if request.app.state.baseline is None:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ReadinessResponse(status="not_ready")
    return ReadinessResponse(status="ready")
