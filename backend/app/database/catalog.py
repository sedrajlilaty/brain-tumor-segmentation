"""Catalog metadata for the registered baseline, independent of runtime availability."""

from hashlib import file_digest
from pathlib import Path

from ..baseline import BASELINE_METADATA
from .models import ModelVersion

BASELINE_INPUT_SPECIFICATION = "lgg_composite_tiff_v1"
BASELINE_PREPROCESSING_VERSION = "opencv_uint8_div255_chw_v1"
BASELINE_OUTPUT_SCHEMA_VERSION = "segmentation_metrics_v1"


def baseline_model_version(checkpoint: Path) -> ModelVersion:
    """Build an unsaved catalog record for a trusted, independently verified checkpoint."""
    with checkpoint.open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
    metadata = BASELINE_METADATA
    return ModelVersion(
        model_key=metadata.model_id,
        version=metadata.version,
        task_type=metadata.task,
        architecture=metadata.architecture,
        input_specification=BASELINE_INPUT_SPECIFICATION,
        preprocessing_version=BASELINE_PREPROCESSING_VERSION,
        output_schema_version=BASELINE_OUTPUT_SCHEMA_VERSION,
        checkpoint_sha256=digest,
        checkpoint_epoch=metadata.checkpoint_epoch,
        threshold=metadata.threshold,
    )
