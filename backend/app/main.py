from fastapi import FastAPI

from .api.v1.router import router
from .core.settings import Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings if settings is not None else Settings.from_environment()
    application = FastAPI(
        title="NeuroVision AI",
        version="1.0.0",
        description="API for educational and research use.",
    )
    application.state.settings = settings
    application.include_router(router)
    return application


app = create_app()
