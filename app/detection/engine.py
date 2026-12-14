import asyncio
from contextlib import suppress
from dataclasses import dataclass
from time import perf_counter

from app.camera.frames import decode_jpeg, encode_jpeg
from app.camera.source import CameraSource
from app.config import AISettings
from app.detection.annotation import annotate
from app.detection.contracts import Detection, Detector, ViolationEvent
from app.detection.policy import ViolationPolicy
from app.detection.zone import Zone


class FrameError(RuntimeError):
    def __init__(self, stage: str, reason: str) -> None:
        self.stage = stage
        super().__init__(f"{stage}: {reason}")


@dataclass(frozen=True)
class FrameResult:
    width: int
    height: int
    detections: tuple[Detection, ...]
    zone_violated: bool
    event: ViolationEvent | None
    annotated_jpeg: bytes
    inference_seconds: float
    processing_seconds: float
    source_jpeg: bytes
    decode_seconds: float = 0.0


class AIEngine:
    def __init__(
        self,
        source: CameraSource,
        detector: Detector,
        zone: Zone,
        settings: AISettings,
        *,
        policy: ViolationPolicy | None = None,
        rotate_180: bool = False,
    ) -> None:
        self._source = source
        self._detector = detector
        self._zone = zone
        self._confidence = settings.confidence
        self._policy = policy if policy is not None else ViolationPolicy(settings)
        self._rotate_180 = rotate_180
        self._busy = False

    @property
    def source(self) -> CameraSource:
        return self._source

    def reset_event_tracking(self, *, preserve_cooldown: bool = False) -> None:
        if preserve_cooldown:
            self._policy.reset()
        else:
            self._policy.reset_session()

    def start_event_cooldown(self) -> None:
        self._policy.start_cooldown()

    def configure(self, settings: AISettings, zone: Zone) -> None:
        if self._busy:
            raise RuntimeError("AI configuration must be applied between frames")
        self._zone = zone
        self._confidence = settings.confidence
        self._policy.configure(settings)

    async def process_next(self, *, allow_events: bool = True, defer_cooldown: bool = False) -> FrameResult:
        if self._busy:
            raise FrameError("capture", "another frame is already being processed")
        self._busy = True
        started = perf_counter()
        try:
            try:
                jpeg = await self._source.get_snapshot()
            except Exception as exc:
                self._policy.reset()
                raise FrameError("capture", str(exc)) from exc
            worker = asyncio.create_task(asyncio.to_thread(
                self._process_jpeg, jpeg, allow_events, started, defer_cooldown,
            ))
            try:
                return await asyncio.shield(worker)
            except asyncio.CancelledError:
                with suppress(Exception):
                    await worker
                raise
        except asyncio.CancelledError:
            self._policy.reset()
            raise
        finally:
            self._busy = False

    def _process_jpeg(
        self, jpeg: bytes, allow_events: bool, started: float, defer_cooldown: bool,
    ) -> FrameResult:
        stage = "decode"
        try:
            decode_started = perf_counter()
            frame = decode_jpeg(jpeg)
            decode_seconds = perf_counter() - decode_started
            if self._rotate_180:
                frame = frame[::-1, ::-1].copy()
            height, width = frame.shape[:2]

            stage = "inference"
            inference_started = perf_counter()
            raw_detections = self._detector.detect(frame)
            inference_seconds = perf_counter() - inference_started

            stage = "detections"
            for detection in raw_detections:
                if detection.x2 > width or detection.y2 > height:
                    raise ValueError("Bounding box exceeds the frame dimensions")
            detections = tuple(d for d in raw_detections if d.confidence >= self._confidence)
            stage = "zone policy"
            people = self._policy.people_in_zone(detections, self._zone, width, height)
            event = self._policy.observe(people if allow_events else (), defer_cooldown=defer_cooldown)

            stage = "annotation"
            marked = encode_jpeg(annotate(frame, self._zone, detections, incident=event is not None))
            return FrameResult(
                width=width,
                height=height,
                detections=detections,
                zone_violated=bool(people),
                event=event,
                annotated_jpeg=marked,
                inference_seconds=inference_seconds,
                processing_seconds=perf_counter() - started,
                source_jpeg=jpeg,
                decode_seconds=decode_seconds,
            )
        except Exception as exc:
            self._policy.reset()
            raise FrameError(stage, str(exc)) from exc
