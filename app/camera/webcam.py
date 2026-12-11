import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager, suppress
from typing import Self

import cv2

from app.camera.frames import CameraError, encode_jpeg


class WebcamCamera:
    """OpenCV webcam implementing the existing JPEG snapshot interface."""

    def __init__(self, index: int = 0) -> None:
        if index < 0:
            raise ValueError("Webcam index must be nonnegative")
        self._index = index
        self._capture: cv2.VideoCapture | None = None
        self._worker: ThreadPoolExecutor | None = None

    def __enter__(self) -> Self:
        if self._capture is not None:
            raise CameraError("Webcam is already open")
        try:
            self._capture = cv2.VideoCapture(self._index)
            if not self._capture.isOpened():
                raise CameraError(f"Could not open webcam index {self._index}")
        except (cv2.error, CameraError) as exc:
            self.close()
            raise CameraError(f"Could not open webcam index {self._index}") from exc
        return self

    def close(self) -> None:
        if self._capture is not None:
            capture, self._capture = self._capture, None
            capture.release()

    def __exit__(self, *_) -> None:
        self.close()

    async def get_snapshot(self) -> bytes:
        if self._worker is not None:
            return await self._call(self._read_jpeg)
        return self._read_jpeg()

    async def _call(self, operation):
        future = asyncio.get_running_loop().run_in_executor(self._worker, operation)
        try:
            return await asyncio.shield(future)
        except asyncio.CancelledError:
            with suppress(Exception):
                await future
            raise

    @asynccontextmanager
    async def running(self):
        if self._worker is not None or self._capture is not None:
            raise CameraError("Webcam is already open")
        with ThreadPoolExecutor(max_workers=1, thread_name_prefix="webcam") as worker:
            self._worker = worker
            try:
                await self._call(self.__enter__)
                yield self
            finally:
                try:
                    await self._call(self.close)
                finally:
                    self._worker = None

    def _read_jpeg(self) -> bytes:
        if self._capture is None:
            raise CameraError("Webcam must be opened in a with block")
        try:
            ok, frame = self._capture.read()
        except cv2.error as exc:
            raise CameraError(f"Could not read webcam index {self._index}") from exc
        if not ok or frame is None or frame.size == 0:
            raise CameraError(f"Could not read webcam index {self._index}")
        return encode_jpeg(frame)
