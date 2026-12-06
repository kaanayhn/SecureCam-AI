import numpy as np

from app.camera.frames import encode_jpeg
from app.camera.source import jpeg_size
from app.detection.annotation import annotate
from app.detection.contracts import Detection
from app.detection.zone import Zone

INSIDE = Detection("person", 0.9, 40, 30, 60, 65)
OUTSIDE = Detection("person", 0.9, 5, 30, 15, 65)
ANIMAL = Detection("cat", 0.9, 64, 50, 78, 70)


def test_annotation_preserves_original():
    frame = np.zeros((100, 120, 3), dtype=np.uint8)
    before = frame.copy()
    marked = annotate(frame, Zone(), (INSIDE, OUTSIDE, ANIMAL), incident=True)
    assert np.array_equal(frame, before)
    assert not np.shares_memory(frame, marked)
    assert np.any(marked)


def test_annotated_output_is_valid_jpeg():
    frame = np.zeros((100, 120, 3), dtype=np.uint8)
    marked = annotate(frame, Zone(), (INSIDE, OUTSIDE, ANIMAL), incident=True)
    assert jpeg_size(encode_jpeg(marked)) == (120, 100)


def test_annotation_distinguishes_humans_and_animals():
    frame = np.zeros((100, 120, 3), dtype=np.uint8)
    marked = annotate(frame, Zone(), (INSIDE, OUTSIDE, ANIMAL), incident=False)
    assert tuple(marked[65, 50]) == (0, 110, 255)
    assert tuple(marked[65, 10]) == (0, 210, 60)
    assert tuple(marked[70, 64]) == (210, 165, 90)
