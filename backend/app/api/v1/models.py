from fastapi import APIRouter, Request

from ...model_registry import ModelStatus

router = APIRouter()


@router.get("/models", tags=["models"])
async def models(request: Request) -> list[ModelStatus]:
    return request.app.state.model_registry.describe()
