from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from time import monotonic
from uuid import uuid4

from app.config import AISettings
from app.detection.contracts import Detection, ViolationEvent
from app.detection.zone import Zone


class ViolationPolicy:
    def __init__(self, settings: AISettings, *, clock: Callable[[], float] = monotonic) -> None:
        self._confidence = settings.confidence
        self._required_frames = settings.required_frames
        self._cooldown_seconds = settings.cooldown_seconds
        self._clock = clock
        self._consecutive = 0
        self._cooldown_until: float | None = None

    def reset(self) -> None:
        self._consecutive = 0

    def reset_session(self) -> None:
        self.reset()
        self._cooldown_until = None

    def configure(self, settings: AISettings) -> None:
        self._confidence = settings.confidence
        self._required_frames = settings.required_frames
        self._cooldown_seconds = settings.cooldown_seconds
        self.reset()

    def start_cooldown(self) -> None:
        self._cooldown_until = self._clock() + self._cooldown_seconds

    def people_in_zone(
        self, detections: Iterable[Detection], zone: Zone, width: int, height: int
    ) -> tuple[Detection, ...]:
        return tuple(
            detection for detection in detections
            if detection.class_name == "person" and detection.confidence >= self._confidence
            and zone.contains(detection.foot, width, height)
        )

    def observe(self, people: tuple[Detection, ...], *, defer_cooldown: bool = False) -> ViolationEvent | None:
        now = self._clock()
        if not people or (
            self._cooldown_until is not None and now < self._cooldown_until
        ):
            self.reset()
            return None

        self._consecutive += 1
        if self._consecutive < self._required_frames:
            return None

        if not defer_cooldown:
            self._cooldown_until = now + self._cooldown_seconds
        self.reset()
        return ViolationEvent(
            event_id=uuid4(),
            timestamp=datetime.now(UTC),
            event_type="zone_violation",
            person_count=len(people),
            confidence=max(person.confidence for person in people),
            zone_violated=True,
        )
