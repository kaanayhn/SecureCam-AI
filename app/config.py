from dataclasses import dataclass, field
from math import isfinite
from os import getenv
from typing import Literal

DevicePreference = Literal["auto", "cpu", "cuda:0"]


@dataclass(frozen=True)
class DeviceSettings:
    base_url: str = "http://127.0.0.1:8001"
    api_key: str = field(default="", repr=False)
    connect_timeout: float = 3.0
    read_timeout: float = 5.0

    @classmethod
    def from_env(cls) -> "DeviceSettings":
        return cls(
            base_url=getenv("DEVICE_BASE_URL", cls.base_url),
            api_key=getenv("DEVICE_API_KEY", ""),
        )


@dataclass(frozen=True)
class AISettings:
    model: str = "yolo11n.pt"
    device: DevicePreference = "auto"
    confidence: float = 0.60
    capture_fps: float = 2.0
    required_frames: int = 3
    cooldown_seconds: float = 30.0
    webcam_index: int = 0

    def __post_init__(self) -> None:
        if not self.model.strip():
            raise ValueError("YOLO_MODEL must name a local .pt model")
        if self.device not in ("auto", "cpu", "cuda:0"):
            raise ValueError("AI_DEVICE must be auto, cpu or cuda:0")
        if not 0 <= self.confidence <= 1:
            raise ValueError("DETECTION_CONF must be between 0 and 1")
        if not isfinite(self.capture_fps) or self.capture_fps <= 0:
            raise ValueError("CAPTURE_FPS must be finite and positive")
        if self.required_frames < 1:
            raise ValueError("VIOLATION_REQUIRED_FRAMES must be positive")
        if not isfinite(self.cooldown_seconds) or self.cooldown_seconds < 0:
            raise ValueError("COOLDOWN_SECONDS must be finite and nonnegative")
        if self.webcam_index < 0:
            raise ValueError("WEBCAM_INDEX must be nonnegative")

    @classmethod
    def from_env(cls) -> "AISettings":
        return cls(
            model=getenv("YOLO_MODEL", cls.model),
            device=getenv("AI_DEVICE", cls.device),
            confidence=float(getenv("DETECTION_CONF", str(cls.confidence))),
            capture_fps=float(getenv("CAPTURE_FPS", str(cls.capture_fps))),
            required_frames=int(getenv("VIOLATION_REQUIRED_FRAMES", str(cls.required_frames))),
            cooldown_seconds=float(getenv("COOLDOWN_SECONDS", str(cls.cooldown_seconds))),
            webcam_index=int(getenv("WEBCAM_INDEX", str(cls.webcam_index))),
        )
