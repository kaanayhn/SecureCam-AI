import re
from dataclasses import dataclass, field
from math import isfinite
from os import getenv
from pathlib import Path
from typing import Literal

from dotenv import dotenv_values

DevicePreference = Literal["auto", "cpu", "cuda:0"]


def ai_enabled() -> bool:
    value = getenv("AI_ENABLED", "false").lower()
    if value not in ("true", "false"):
        raise ValueError("AI_ENABLED must be true or false")
    return value == "true"


@dataclass(frozen=True)
class BackendSettings:
    database_url: str = "sqlite:///./storage/securecam.db"
    storage_dir: Path = Path("storage")
    camera_source: Literal["esp32", "fixture", "webcam"] = "esp32"
    heartbeat_interval: float = 5.0
    heartbeat_timeout: float = 15.0
    frame_max_age: float = 5.0
    retention_days: int = 7
    max_events: int = 200
    receipt_retention_days: int = 30
    max_receipts: int = 10_000

    def __post_init__(self) -> None:
        if self.camera_source not in ("esp32", "fixture", "webcam"):
            raise ValueError("CAMERA_SOURCE must be esp32, fixture or webcam")
        for name, value in (
            ("HEARTBEAT_INTERVAL", self.heartbeat_interval),
            ("HEARTBEAT_TIMEOUT", self.heartbeat_timeout),
            ("AI_FRAME_MAX_AGE_SECONDS", self.frame_max_age),
        ):
            if not isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be finite and positive")
        if self.heartbeat_interval >= self.heartbeat_timeout:
            raise ValueError("HEARTBEAT_INTERVAL must be shorter than HEARTBEAT_TIMEOUT")
        if self.retention_days < 1 or self.max_events < 1:
            raise ValueError("EVENT_RETENTION_DAYS and EVENT_MAX_COUNT must be positive")
        if self.receipt_retention_days < 1 or self.max_receipts < 1:
            raise ValueError("EVENT_RECEIPT_RETENTION_DAYS and EVENT_RECEIPT_MAX_COUNT must be positive")

    @classmethod
    def from_env(cls) -> "BackendSettings":
        return cls(
            database_url=getenv("DATABASE_URL", cls.database_url),
            camera_source=getenv("CAMERA_SOURCE", cls.camera_source),
            heartbeat_interval=float(getenv("HEARTBEAT_INTERVAL", str(cls.heartbeat_interval))),
            heartbeat_timeout=float(getenv("HEARTBEAT_TIMEOUT", str(cls.heartbeat_timeout))),
            frame_max_age=float(getenv("AI_FRAME_MAX_AGE_SECONDS", str(cls.frame_max_age))),
            retention_days=int(getenv("EVENT_RETENTION_DAYS", str(cls.retention_days))),
            max_events=int(getenv("EVENT_MAX_COUNT", str(cls.max_events))),
            receipt_retention_days=int(getenv("EVENT_RECEIPT_RETENTION_DAYS", str(cls.receipt_retention_days))),
            max_receipts=int(getenv("EVENT_RECEIPT_MAX_COUNT", str(cls.max_receipts))),
        )


@dataclass(frozen=True)
class TelegramSettings:
    token: str = field(default="", repr=False)
    chat_id: str = field(default="", repr=False)
    user_id: str = field(default="", repr=False)

    @property
    def valid_bot_token(self) -> bool:
        return re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", self.token) is not None

    @property
    def private_destination(self) -> bool:
        chat = re.fullmatch(r"[1-9][0-9]{0,15}", self.chat_id)
        return bool(chat and self.chat_id == self.user_id and int(self.chat_id) < 2**52)

    @classmethod
    def from_file(cls, path: Path) -> "TelegramSettings":
        values = dotenv_values(path, interpolate=False, encoding="utf-8-sig")
        return cls(*(values.get(key) or "" for key in (
            "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "TELEGRAM_USER_ID",
        )))

    @classmethod
    def from_env(cls) -> "TelegramSettings":
        return cls(
            token=getenv("TELEGRAM_BOT_TOKEN", ""),
            chat_id=getenv("TELEGRAM_CHAT_ID", ""),
            user_id=getenv("TELEGRAM_USER_ID", ""),
        )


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
