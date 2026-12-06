from io import BytesIO
from typing import Protocol

from PIL import Image, ImageDraw


class InvalidJPEG(ValueError):
    """The camera response cannot be read as a JPEG."""


def jpeg_size(data: bytes) -> tuple[int, int]:
    try:
        with Image.open(BytesIO(data), formats=["JPEG"]) as image:
            image.load()
            return image.size
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise InvalidJPEG("Camera response is not a readable JPEG") from exc


class CameraSource(Protocol):
    async def get_snapshot(self) -> bytes: ...


class FixtureCamera:
    """An in-memory synthetic frame for simulator and camera-free tests."""

    def __init__(self) -> None:
        with Image.new("RGB", (640, 480), "#21344d") as image:
            draw = ImageDraw.Draw(image)
            draw.rectangle((48, 48, 591, 431), outline="#9bd3df", width=4)
            draw.text((64, 64), "SecureCam AI - Simulator", fill="white")
            with BytesIO() as buffer:
                image.save(buffer, format="JPEG", quality=80)
                self._jpeg = buffer.getvalue()

    async def get_snapshot(self) -> bytes:
        return self._jpeg
