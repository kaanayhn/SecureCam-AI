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


class AIEngine:
    def __init__(
        self,
        source: CameraSource,
        detector: Detector,
        zone: Zone,
        settings: AISettings,
        *,
        policy: ViolationPolicy | None = None,
    ) -> None:
        self._source = source
        self._detector = detector
        self._zone = zone
        self._confidence = settings.confidence
        self._policy = policy if policy is not None else ViolationPolicy(settings)
        self._busy = False

    async def process_next(self) -> FrameResult:
        if self._busy:
            raise FrameError("capture", "another frame is already being processed")
        self._busy = True
        started = perf_counter()
        stage = "capture"
        try:
            jpeg = await self._source.get_snapshot()
            stage = "decode"
            frame = decode_jpeg(jpeg)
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
            event = self._policy.observe(people)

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
            )
        except Exception as exc:
            self._policy.reset()
            raise FrameError(stage, str(exc)) from exc
        finally:
            self._busy = False
