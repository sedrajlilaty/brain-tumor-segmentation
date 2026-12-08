from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict


class InputContract(BaseModel):
    model_config = ConfigDict(frozen=True)

    file_format: str
    shape: tuple[int, int, int]
    dtype: str
    channel_order: tuple[str, ...]


class ModelMetadata(BaseModel):
    model_config = ConfigDict(frozen=True)

    model_id: str
    display_name: str
    task: str
    version: str
    architecture: str
    checkpoint_epoch: int | None = None
    input_contract: InputContract
    threshold: float | None = None
    research_use_limitation: str


class ModelStatus(ModelMetadata):
    status: Literal["ready", "unavailable"]


class ModelAdapter(Protocol):
    @property
    def metadata(self) -> ModelMetadata: ...

    def load(self, checkpoint_path: Path, device: str) -> object: ...


@dataclass
class RegisteredModel:
    adapter: ModelAdapter
    instance: object | None = None

    @property
    def ready(self) -> bool:
        return self.instance is not None

    def describe(self) -> ModelStatus:
        return ModelStatus(
            **self.adapter.metadata.model_dump(),
            status="ready" if self.ready else "unavailable",
        )


class ModelRegistry:
    def __init__(self) -> None:
        self._models: dict[str, RegisteredModel] = {}

    def register(self, adapter: ModelAdapter) -> RegisteredModel:
        model_id = adapter.metadata.model_id
        if model_id in self._models:
            raise ValueError(f"Duplicate model identifier: {model_id}")
        entry = RegisteredModel(adapter)
        self._models[model_id] = entry
        return entry

    def get(self, model_id: str) -> RegisteredModel:
        try:
            return self._models[model_id]
        except KeyError:
            raise KeyError(f"Unknown model identifier: {model_id}") from None

    def describe(self) -> list[ModelStatus]:
        return [entry.describe() for entry in self._models.values()]
