from fastapi import APIRouter
from .auth import router as auth_router

from .health import router as health_router
from .models import router as models_router
from .prediction import router as prediction_router
from .readiness import router as readiness_router
from .validation import router as validation_router

router = APIRouter(prefix="/api/v1")
router.include_router(auth_router)
router.include_router(health_router)
router.include_router(readiness_router)
router.include_router(models_router)
router.include_router(validation_router)
router.include_router(prediction_router)
