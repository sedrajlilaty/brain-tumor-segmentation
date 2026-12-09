from typing import TYPE_CHECKING

from pydantic import BaseModel

if TYPE_CHECKING:
    from numpy import ndarray

MAX_REPORTED_COMPONENTS = 64


class Component(BaseModel):
    x: int
    y: int
    width: int
    height: int
    centroid_x: float
    centroid_y: float
    area_pixels: int


class QuantitativeAnalysis(BaseModel):
    total_image_pixels: int
    positive_pixels: int
    positive_area_percentage: float
    connected_component_count: int
    largest_component_pixels: int | None
    components: list[Component]
    components_truncated: bool
    maximum_model_score: float
    mean_positive_model_score: float | None


def analyze_mask(mask: "ndarray", scores: "ndarray") -> QuantitativeAnalysis:
    import cv2
    import numpy as np

    positive = mask != 0
    positive_pixels = int(np.count_nonzero(positive))
    count, _, stats, centroids = cv2.connectedComponentsWithStats(
        positive.astype(np.uint8), connectivity=8
    )
    areas = stats[1:, cv2.CC_STAT_AREA]
    # Primary sort by descending area, then top edge, left edge, and label.
    order = np.lexsort((np.arange(count - 1), stats[1:, 0], stats[1:, 1], -areas))
    components = []
    for index in order[:MAX_REPORTED_COMPONENTS]:
        x, y, width, height, area = stats[index + 1]
        centroid_x, centroid_y = centroids[index + 1]
        components.append(Component(
            x=int(x), y=int(y), width=int(width), height=int(height),
            centroid_x=float(centroid_x), centroid_y=float(centroid_y), area_pixels=int(area),
        ))

    return QuantitativeAnalysis(
        total_image_pixels=mask.size,
        positive_pixels=positive_pixels,
        positive_area_percentage=100 * positive_pixels / mask.size,
        connected_component_count=count - 1,
        largest_component_pixels=components[0].area_pixels if components else None,
        components=components,
        components_truncated=count - 1 > MAX_REPORTED_COMPONENTS,
        maximum_model_score=float(scores.max()),
        mean_positive_model_score=float(scores[positive].mean(dtype=np.float64)) if positive_pixels else None,
    )
