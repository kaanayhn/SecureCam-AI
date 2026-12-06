from dataclasses import dataclass
from datetime import datetime
from math import isfinite
from typing import Literal, Protocol
from uuid import UUID

from app.camera.frames import BGRFrame

ClassName = Literal["person", "cat", "dog"]
SUPPORTED_CLASSES = frozenset({"person", "cat", "dog"})


@dataclass(frozen=True)
class Detection:
    """Bounding-box edges in pixels, in the original frame's coordinates."""

    class_name: ClassName
    confidence: float
    x1: float
    y1: float
    x2: float
    y2: float

    def __post_init__(self) -> None:
        if self.class_name not in SUPPORTED_CLASSES:
            raise ValueError(f"Unsupported class: {self.class_name}")
        if not 0 <= self.confidence <= 1:
            raise ValueError("Detection confidence must be between 0 and 1")
        if not all(isfinite(value) for value in (self.x1, self.y1, self.x2, self.y2)):
            raise ValueError("Bounding-box coordinates must be finite")
        if not (0 <= self.x1 < self.x2 and 0 <= self.y1 < self.y2):
            raise ValueError("Bounding box must have ordered, nonnegative edges and positive area")

    @property
    def foot(self) -> tuple[float, float]:
        return ((self.x1 + self.x2) / 2, self.y2)


class Detector(Protocol):
    def detect(self, frame: BGRFrame) -> tuple[Detection, ...]: ...


@dataclass(frozen=True)
class ViolationEvent:
    event_id: UUID
    timestamp: datetime
    event_type: Literal["zone_violation"]
    person_count: int
    confidence: float
    zone_violated: bool
