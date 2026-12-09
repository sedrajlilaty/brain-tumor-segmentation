import asyncio
from collections.abc import Callable
from contextlib import asynccontextmanager
import logging
from pathlib import Path
from typing import TYPE_CHECKING

from fastapi import FastAPI
from starlette.concurrency import run_in_threadpool

from .api.v1.router import router
from .baseline import BaselineAdapter, load_baseline
from .core.settings import Settings
from .model_registry import ModelRegistry

if TYPE_CHECKING:
    from predict import BrainTumorPredictor

logger = logging.getLogger(__name__)


def create_app(
    settings: Settings | None = None,
    *,
    model_loader: Callable[[Path, str], "BrainTumorPredictor"] = load_baseline,
) -> FastAPI:
    settings = settings if settings is not None else Settings.from_environment()

    adapter = BaselineAdapter(model_loader)
    registry = ModelRegistry()
    baseline = registry.register(adapter)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        checkpoint_path = settings.checkpoint_path
        if checkpoint_path is not None:
            try:
                baseline.instance = await run_in_threadpool(
                    adapter.load, checkpoint_path, settings.model_device
                )
            except Exception:
                logger.exception("Baseline model initialization failed")
        try:
            yield
        finally:
            baseline.instance = None

    application = FastAPI(
        title="NeuroVision AI",
        version="1.0.0",
        description="API for educational and research use.",
        lifespan=lifespan,
    )
    application.state.prediction_capacity = asyncio.Semaphore(settings.max_concurrent_predictions)
    application.state.settings = settings
    application.state.model_registry = registry
    application.include_router(router)
    return application


app = create_app()
