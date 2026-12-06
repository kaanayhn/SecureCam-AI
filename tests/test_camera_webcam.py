from unittest.mock import Mock

import numpy as np
import pytest

from app.camera.frames import CameraError, ImageCamera
from app.camera.source import jpeg_size
from app.camera.webcam import WebcamCamera

pytestmark = pytest.mark.anyio


@pytest.fixture
def capture(monkeypatch):
    capture = Mock()
    capture.isOpened.return_value = True
    capture.read.return_value = (True, np.zeros((48, 64, 3), dtype=np.uint8))
    factory = Mock(return_value=capture)
    monkeypatch.setattr("app.camera.webcam.cv2.VideoCapture", factory)
    return factory, capture


async def test_webcam_uses_configured_index_and_releases(capture):
    factory, device = capture
    camera = WebcamCamera(3)
    factory.assert_not_called()
    with camera:
        assert jpeg_size(await camera.get_snapshot()) == (64, 48)
    factory.assert_called_once_with(3)
    camera.close()
    device.release.assert_called_once()


async def test_webcam_open_failure_releases(capture):
    _, device = capture
    device.isOpened.return_value = False
    with pytest.raises(CameraError, match="Could not open webcam index 0"), WebcamCamera():
        pytest.fail("The camera should not open")
    device.release.assert_called_once()


async def test_webcam_read_failure_releases(capture):
    _, device = capture
    device.read.return_value = (False, None)
    with pytest.raises(CameraError, match="Could not read webcam index 0"), WebcamCamera() as camera:
        await camera.get_snapshot()
    device.release.assert_called_once()


async def test_webcam_requires_explicit_open(capture):
    factory, _ = capture
    with pytest.raises(CameraError, match="with block"):
        await WebcamCamera().get_snapshot()
    factory.assert_not_called()


async def test_image_source_rejects_bad_local_file(tmp_path):
    path = tmp_path / "bad.jpg"
    path.write_bytes(b"not image data")
    with pytest.raises(CameraError, match="could not be decoded"):
        ImageCamera(path)
