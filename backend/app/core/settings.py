import os
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field


DEFAULT_MAX_UPLOAD_BYTES = 512 * 1024


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True)

    environment: Literal["development", "test", "production"] = "development"
    checkpoint_path: Path | None = None
    max_upload_bytes: int = Field(default=DEFAULT_MAX_UPLOAD_BYTES, gt=0)
    max_concurrent_predictions: int = Field(default=1, gt=0)
    model_device: Literal["cpu", "cuda"] = "cpu"

    @classmethod
    def from_environment(cls) -> Self:
        return cls.model_validate(
            {
                "environment": os.environ.get("NEUROVISION_ENV", "development"),
                "checkpoint_path": os.environ.get("NEUROVISION_CHECKPOINT") or None,
                "max_upload_bytes": os.environ.get("NEUROVISION_MAX_UPLOAD_BYTES", DEFAULT_MAX_UPLOAD_BYTES),
                "max_concurrent_predictions": os.environ.get(
                    "NEUROVISION_MAX_CONCURRENT_PREDICTIONS", 1
                ),
                "model_device": os.environ.get("NEUROVISION_MODEL_DEVICE", "cpu"),
            }
        )
