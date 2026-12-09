from base64 import b64encode
from time import perf_counter
from typing import TYPE_CHECKING, Literal, Protocol
from uuid import UUID

from pydantic import BaseModel

from .analysis import QuantitativeAnalysis, analyze_mask
from .model_registry import ModelMetadata
from .mri_input import decode_mri_tiff

if TYPE_CHECKING:
    from numpy import ndarray


class SegmentationPredictor(Protocol):
    def predict_array(self, image: "ndarray") -> dict: ...

    def create_overlay(self, image: "ndarray", mask: "ndarray") -> "ndarray": ...


class PNGImage(BaseModel):
    encoding: Literal["base64"] = "base64"
    media_type: Literal["image/png"] = "image/png"
    data: str


class ProbabilityVisualization(PNGImage):
    scaling: Literal["uint8_round_score_times_255"] = "uint8_round_score_times_255"


class PredictionResponse(BaseModel):
    request_id: UUID
    model_id: str
    model_version: str
    checkpoint_epoch: int
    threshold: float
    height: int
    width: int
    channels: int
    inference_time_ms: float
    binary_mask: PNGImage
    flair_image: PNGImage
    overlay_image: PNGImage
    probability_map_visualization: ProbabilityVisualization
    quantitative_analysis: QuantitativeAnalysis
    research_use_disclaimer: str


def encode_png(image: "ndarray") -> str:
    import cv2

    ok, encoded = cv2.imencode(".png", image)
    if not ok:
        raise RuntimeError("PNG encoding failed")
    return b64encode(encoded).decode("ascii")


def segment_upload(
    data: bytes,
    limit: int,
    predictor: SegmentationPredictor,
    metadata: ModelMetadata,
    request_id: UUID,
) -> PredictionResponse:
    import numpy as np

    image = decode_mri_tiff(data, limit)
    height, width, channels = image.shape
    started = perf_counter()
    result = predictor.predict_array(image)
    inference_time_ms = (perf_counter() - started) * 1000

    mask = result["mask"]
    scores = result["probability_map"]
    if (
        mask.shape != (height, width)
        or mask.dtype != np.uint8
        or not ((mask == 0) | (mask == 255)).all()
        or scores.shape != mask.shape
        or not np.isfinite(scores).all()
        or scores.min() < 0
        or scores.max() > 1
    ):
        raise RuntimeError("Invalid segmentation output")

    overlay = predictor.create_overlay(image, mask)
    if overlay.shape != image.shape or overlay.dtype != np.uint8:
        raise RuntimeError("Invalid overlay output")
    visualization = np.rint(scores.astype(np.float64) * 255).astype(np.uint8)

    return PredictionResponse(
        request_id=request_id,
        model_id=metadata.model_id,
        model_version=metadata.version,
        checkpoint_epoch=metadata.checkpoint_epoch,
        threshold=metadata.threshold,
        height=height,
        width=width,
        channels=channels,
        inference_time_ms=inference_time_ms,
        binary_mask=PNGImage(data=encode_png(mask)),
        flair_image=PNGImage(data=encode_png(image[:, :, 1])),
        overlay_image=PNGImage(data=encode_png(overlay)),
        probability_map_visualization=ProbabilityVisualization(data=encode_png(visualization)),
        quantitative_analysis=analyze_mask(mask, scores),
        research_use_disclaimer=(
            f"{metadata.research_use_limitation} "
            "Model scores are uncalibrated. An empty mask does not establish absence of disease."
        ),
    )
