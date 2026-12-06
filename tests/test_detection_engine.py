import asyncio

import pytest
from PIL import Image

from app.camera.source import FixtureCamera, InvalidJPEG, jpeg_size
from app.config import AISettings
from app.detection.contracts import Detection
from app.detection.engine import AIEngine, FrameError
from app.detection.zone import Zone

pytestmark = pytest.mark.anyio
PERSON = Detection("person", 0.9, 260, 150, 360, 350)


class Snapshot:
    def __init__(self, data):
        self.data = data

    async def get_snapshot(self):
        return self.data


class FakeDetector:
    def __init__(self, detections=(PERSON,)):
        self.detections = detections
        self.failure = None

    def detect(self, frame):
        assert frame.shape == (480, 640, 3)
        if self.failure is not None:
            raise self.failure
        return self.detections


async def test_fake_detector_runs_full_pipeline():
    engine = AIEngine(FixtureCamera(), FakeDetector(), Zone(), AISettings())
    assert (await engine.process_next()).event is None
    assert (await engine.process_next()).event is None
    result = await engine.process_next()
    assert (result.width, result.height) == (640, 480)
    assert result.detections == (PERSON,)
    assert result.zone_violated and result.event.person_count == 1
    assert 0 <= result.inference_seconds <= result.processing_seconds
    assert jpeg_size(result.annotated_jpeg) == (640, 480)


async def test_empty_detection_is_valid_result():
    engine = AIEngine(FixtureCamera(), FakeDetector(()), Zone(), AISettings())
    result = await engine.process_next()
    assert not result.detections and not result.zone_violated and result.event is None


@pytest.mark.parametrize("bad_jpeg", [b"", b"not a JPEG"])
async def test_empty_or_bad_jpeg_resets_streak(bad_jpeg):
    valid = await FixtureCamera().get_snapshot()
    source = Snapshot(valid)
    engine = AIEngine(source, FakeDetector(), Zone(), AISettings())
    await engine.process_next()
    await engine.process_next()
    source.data = bad_jpeg
    with pytest.raises(FrameError, match="decode") as exc:
        await engine.process_next()
    assert isinstance(exc.value.__cause__, InvalidJPEG)
    source.data = valid
    assert (await engine.process_next()).event is None
    assert (await engine.process_next()).event is None
    assert (await engine.process_next()).event is not None


async def test_jpeg_validation_is_independent_of_general_image_open_hooks(monkeypatch):
    def reject_open(*_args, **_kwargs):
        pytest.fail("JPEG validation called the general image opener")

    monkeypatch.setattr(Image, "open", reject_open)
    assert jpeg_size(await FixtureCamera().get_snapshot()) == (640, 480)
    with pytest.raises(InvalidJPEG):
        jpeg_size(b"\xff\xd8\xffmalformed")


async def test_inference_error_is_reported_and_resets_streak():
    detector = FakeDetector()
    engine = AIEngine(FixtureCamera(), detector, Zone(), AISettings())
    await engine.process_next()
    await engine.process_next()
    detector.failure = RuntimeError("detector failed")
    with pytest.raises(FrameError, match="inference: detector failed"):
        await engine.process_next()
    detector.failure = None
    assert (await engine.process_next()).event is None
    assert (await engine.process_next()).event is None
    assert (await engine.process_next()).event is not None


async def test_engine_filters_low_confidence():
    detector = FakeDetector((Detection("person", 0.59, 260, 150, 360, 350),))
    engine = AIEngine(FixtureCamera(), detector, Zone(), AISettings())
    assert (await engine.process_next()).detections == ()


async def test_engine_rejects_box_outside_frame():
    detector = FakeDetector((Detection("person", 0.95, 260, 150, 641, 350),))
    engine = AIEngine(FixtureCamera(), detector, Zone(), AISettings())
    with pytest.raises(FrameError, match="detections: Bounding box exceeds"):
        await engine.process_next()


async def test_engine_rejects_overlapping_capture_without_queueing():
    ready, release = asyncio.Event(), asyncio.Event()
    fixture = FixtureCamera()

    class PausedSource:
        async def get_snapshot(self):
            ready.set()
            await release.wait()
            return await fixture.get_snapshot()

    engine = AIEngine(PausedSource(), FakeDetector(), Zone(), AISettings())
    async with asyncio.TaskGroup() as tasks:
        first = tasks.create_task(engine.process_next())
        await ready.wait()
        try:
            with pytest.raises(FrameError, match="another frame"):
                await engine.process_next()
        finally:
            release.set()
    assert first.result().detections == (PERSON,)
