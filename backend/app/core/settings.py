import os
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True)

    environment: Literal["development", "test", "production"] = "development"
    checkpoint_path: Path | None = None
    model_device: Literal["cpu", "cuda"] = "cpu"

    @classmethod
    def from_environment(cls) -> Self:
        return cls.model_validate(
            {
                "environment": os.environ.get("NEUROVISION_ENV", "development"),
                "checkpoint_path": os.environ.get("NEUROVISION_CHECKPOINT") or None,
                "model_device": os.environ.get("NEUROVISION_MODEL_DEVICE", "cpu"),
            }
        )
