from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar

from .model_registry import InputContract, ModelMetadata

if TYPE_CHECKING:
    from predict import BrainTumorPredictor


BASELINE_METADATA = ModelMetadata(
    model_id="lgg_segmentation",
    display_name="LGG MRI Segmentation",
    task="binary_segmentation",
    version="baseline_resnet18_v1",
    architecture="U-Net with ResNet18 encoder",
    checkpoint_epoch=14,
    input_contract=InputContract(
        file_format="tiff",
        shape=(256, 256, 3),
        dtype="uint8",
        channel_order=("post-contrast", "FLAIR", "pre-contrast"),
    ),
    threshold=0.5,
    research_use_limitation="Educational and research use only. No clinical validation.",
)


def load_baseline(checkpoint_path: Path, device: str) -> "BrainTumorPredictor":
    if not checkpoint_path.is_file():
        raise FileNotFoundError("Baseline checkpoint is unavailable")

    from config import EXPERIMENT_NAME, IMAGE_HEIGHT, IMAGE_WIDTH, IN_CHANNELS, THRESHOLD
    from model import build_model
    from predict import BrainTumorPredictor

    if (
        (IMAGE_HEIGHT, IMAGE_WIDTH, IN_CHANNELS) != BASELINE_METADATA.input_contract.shape
        or THRESHOLD != BASELINE_METADATA.threshold
        or EXPERIMENT_NAME != BASELINE_METADATA.version
    ):
        raise ValueError("Baseline configuration does not match registered metadata")

    # The checkpoint supplies every model weight, including the encoder.
    return BrainTumorPredictor(
        checkpoint_path,
        device=device,
        model_factory=partial(build_model, encoder_weights=None),
    )


@dataclass(frozen=True)
class BaselineAdapter:
    loader: Callable[[Path, str], "BrainTumorPredictor"] = load_baseline
    metadata: ClassVar[ModelMetadata] = BASELINE_METADATA

    def load(self, checkpoint_path: Path, device: str) -> "BrainTumorPredictor":
        predictor = self.loader(checkpoint_path, device)
        if (
            predictor.epoch != self.metadata.checkpoint_epoch
            or predictor.threshold != self.metadata.threshold
        ):
            raise ValueError("Baseline checkpoint does not match registered metadata")
        return predictor
