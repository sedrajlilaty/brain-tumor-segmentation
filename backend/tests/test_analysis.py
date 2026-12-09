import numpy as np

from backend.app.analysis import MAX_REPORTED_COMPONENTS, analyze_mask


def test_empty_mask():
    mask = np.zeros((10, 10), np.uint8)
    result = analyze_mask(mask, np.full(mask.shape, 0.25))
    assert result.total_image_pixels == 100
    assert result.positive_pixels == result.positive_area_percentage == result.connected_component_count == 0
    assert result.components == []
    assert result.largest_component_pixels is None
    assert result.mean_positive_model_score is None
    assert result.maximum_model_score == 0.25
    assert not result.components_truncated


def test_components_include_single_pixels_borders_and_diagonal_neighbors():
    mask = np.zeros((5, 7), np.uint8)
    mask[0, 0:2] = mask[1, 2] = mask[4, 6] = 255
    original = mask.copy()
    scores = np.full(mask.shape, 0.5)
    scores[0, 0] = 1
    result = analyze_mask(mask, scores)
    np.testing.assert_array_equal(mask, original)
    assert result.total_image_pixels == 35
    assert result.positive_pixels == 4
    assert result.positive_area_percentage == 400 / 35
    assert result.connected_component_count == 2
    assert result.largest_component_pixels == 3
    assert result.maximum_model_score == 1
    assert result.mean_positive_model_score == 0.625
    assert [item.model_dump() for item in result.components] == [
        dict(x=0, y=0, width=3, height=2, centroid_x=1, centroid_y=1/3, area_pixels=3),
        dict(x=6, y=4, width=1, height=1, centroid_x=6, centroid_y=4, area_pixels=1),
    ]


def test_fragmented_mask_reports_totals_for_all_regions():
    mask = np.zeros((256, 256), np.uint8)
    mask[::2, ::2] = 255
    result = analyze_mask(mask, np.ones(mask.shape))
    assert result.connected_component_count == result.positive_pixels == 16384
    assert result.positive_area_percentage == 25
    assert result.largest_component_pixels == 1
    assert result.components_truncated
    assert len(result.components) == MAX_REPORTED_COMPONENTS
    assert [(c.x, c.y) for c in result.components] == [(2 * i, 0) for i in range(MAX_REPORTED_COMPONENTS)]
