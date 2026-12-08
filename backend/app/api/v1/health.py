from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter()


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


@router.get("/health", tags=["health"], summary="Check API liveness")
def health() -> HealthResponse:
    """Report that the API can respond to requests."""
    return HealthResponse()
