import pytest

from app.detection.contracts import Detection
from app.detection.zone import Zone

SQUARE = ((0.25, 0.25), (0.75, 0.25), (0.75, 0.75), (0.25, 0.75))


def test_zone_accepts_valid_polygon():
    assert Zone(SQUARE).points == SQUARE


def test_zone_rejects_too_few_points():
    with pytest.raises(ValueError):
        Zone(SQUARE[:2])


@pytest.mark.parametrize("value", [-0.01, 1.01, float("nan"), float("inf"), -float("inf")])
def test_zone_rejects_coordinates_outside_normalized_range(value):
    with pytest.raises(ValueError, match="finite"):
        Zone((SQUARE[0], SQUARE[1], (value, 0.5)))


def test_zone_rejects_zero_area():
    with pytest.raises(ValueError):
        Zone(((0, 0), (0.5, 0.5), (1, 1)))


@pytest.mark.parametrize("points", [
    ((0, 0), (1, 1), (0, 1), (0.75, 0)),
    ((0, 0), (1, 0), (0.5, 0), (0.5, 1), (0, 1)),
])
def test_zone_rejects_crossing_or_overlapping_edges(points):
    with pytest.raises(ValueError):
        Zone(points)


def test_zone_contains_interior():
    assert Zone(SQUARE).contains((50, 50), 100, 100)


def test_zone_excludes_exterior():
    assert not Zone(SQUARE).contains((10, 50), 100, 100)


def test_zone_includes_boundary():
    assert Zone(SQUARE).contains((25, 50), 100, 100)


def test_detection_foot_is_bounding_box_bottom_center():
    assert Detection("person", 0.9, 10, 15, 30, 40).foot == (20, 40)


@pytest.mark.parametrize(("width", "height"), [(640, 480), (1920, 1080), (320, 640)])
def test_normalized_zone_at_different_resolutions(width, height):
    zone = Zone(SQUARE)
    assert zone.contains((0.5 * width, 0.5 * height), width, height)
    assert not zone.contains((0.8 * width, 0.5 * height), width, height)


@pytest.mark.parametrize("edges", [(0, 0, float("nan"), 2), (-1, 0, 2, 2), (2, 1, 2, 3), (0, 5, 1, 3)])
def test_detection_rejects_invalid_edges(edges):
    with pytest.raises(ValueError):
        Detection("person", 0.9, *edges)
