from pathlib import Path

import cv2
import numpy as np
from numpy.typing import NDArray

from app.camera.source import InvalidJPEG, jpeg_size

BGRFrame = NDArray[np.uint8]


class CameraError(RuntimeError):
    """Image acquisition or encoding failed."""


def decode_jpeg(jpeg: bytes) -> BGRFrame:
    # Pillow catches truncated JPEGs that some OpenCV decoders partially render.
    jpeg_size(jpeg)
    try:
        frame = cv2.imdecode(np.frombuffer(jpeg, dtype=np.uint8), cv2.IMREAD_COLOR)
    except cv2.error as exc:
        raise InvalidJPEG("OpenCV could not decode the JPEG") from exc
    if frame is None or frame.size == 0:
        raise InvalidJPEG("OpenCV decoded no image")
    return frame


def encode_jpeg(frame: BGRFrame) -> bytes:
    try:
        ok, encoded = cv2.imencode(".jpg", frame)
    except cv2.error as exc:
        raise CameraError("OpenCV could not encode the JPEG") from exc
    if not ok or encoded.size == 0:
        raise CameraError("OpenCV encoded no JPEG")
    return encoded.tobytes()


class ImageCamera:
    """A local image presented as a reusable JPEG snapshot."""

    def __init__(self, path: Path) -> None:
        try:
            data = path.read_bytes()
            if not data:
                raise CameraError(f"Image is empty: {path}")
            if data.startswith(b"\xff\xd8"):
                decode_jpeg(data)
                self._jpeg = data
                return
            frame = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
        except (OSError, cv2.error, InvalidJPEG) as exc:
            raise CameraError(f"Could not read image: {path}") from exc
        if frame is None or frame.size == 0:
            raise CameraError(f"Image could not be decoded: {path}")
        self._jpeg = encode_jpeg(frame)

    async def get_snapshot(self) -> bytes:
        return self._jpeg
