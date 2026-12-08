import os
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True)

    environment: Literal["development", "test", "production"] = "development"

    @classmethod
    def from_environment(cls) -> Self:
        return cls.model_validate(
            {"environment": os.environ.get("NEUROVISION_ENV", "development")}
        )
