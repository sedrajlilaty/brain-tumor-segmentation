from collections.abc import Callable
from contextlib import asynccontextmanager
import logging
from pathlib import Path

from fastapi import FastAPI
from starlette.concurrency import run_in_threadpool

from .api.v1.router import router
from .baseline import load_baseline
from .core.settings import Settings

logger = logging.getLogger(__name__)


def create_app(
    settings: Settings | None = None,
    *,
    model_loader: Callable[[Path, str], object] = load_baseline,
) -> FastAPI:
    settings = settings if settings is not None else Settings.from_environment()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        checkpoint_path = settings.checkpoint_path
        if checkpoint_path is not None:
            try:
                application.state.baseline = await run_in_threadpool(
                    model_loader, checkpoint_path, settings.model_device
                )
            except Exception:
                logger.exception("Baseline model initialization failed")
        try:
            yield
        finally:
            application.state.baseline = None

    application = FastAPI(
        title="NeuroVision AI",
        version="1.0.0",
        description="API for educational and research use.",
        lifespan=lifespan,
    )
    application.state.settings = settings
    application.state.baseline = None
    application.include_router(router)
    return application


app = create_app()
