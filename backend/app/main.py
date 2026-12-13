import asyncio
from collections.abc import Callable
from contextlib import asynccontextmanager
import logging
import os
from pathlib import Path
from typing import TYPE_CHECKING

from fastapi import FastAPI
from starlette.concurrency import run_in_threadpool

from .api.v1.router import router
from .api.v1.auth import RedactCallbackQuery
from .auth.settings import AuthSettings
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
    auth_settings: AuthSettings | None = None,
) -> FastAPI:
    settings = settings if settings is not None else Settings.from_environment()

    adapter = BaselineAdapter(model_loader)
    registry = ModelRegistry()
    baseline = registry.register(adapter)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configured_auth = auth_settings or AuthSettings.from_environment(settings.environment)
        if configured_auth is not None:
            if settings.environment == "production" or (
                not configured_auth.secure and settings.environment != "development"
            ):
                raise ValueError("Authentication configuration is prohibited in this environment")
            from .auth.oidc import OIDCProvider

            app.state.oidc_provider = OIDCProvider(configured_auth)
        dsn = os.environ.get("NEUROVISION_DATABASE_URL")
        if dsn:
            from .database.session import Database
            from .database.settings import DatabaseSettings

            database_settings = DatabaseSettings.from_environment(dsn)
            database_settings.validate_runtime_identity()
            app.state.database = Database(database_settings)
        checkpoint_path = settings.checkpoint_path
        try:
            if checkpoint_path is not None:
                try:
                    baseline.instance = await run_in_threadpool(
                        adapter.load, checkpoint_path, settings.model_device
                    )
                except Exception:
                    logger.exception("Baseline model initialization failed")
            yield
        finally:
            app.state.oidc_provider = None
            baseline.instance = None
            if app.state.database is not None:
                database, app.state.database = app.state.database, None
                await run_in_threadpool(database.close)

    application = FastAPI(
        title="NeuroVision AI",
        version="1.0.0",
        description="API for educational and research use.",
        lifespan=lifespan,
    )
    application.state.prediction_capacity = asyncio.Semaphore(settings.max_concurrent_predictions)
    application.state.database = None
    application.state.oidc_provider = None
    application.state.settings = settings
    application.state.model_registry = registry
    application.include_router(router)
    application.add_middleware(RedactCallbackQuery)
    return application


app = create_app()
