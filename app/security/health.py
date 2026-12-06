from dataclasses import dataclass


@dataclass
class FrameHealth:
    running: bool = False
    last_frame_at: float | None = None
    last_heartbeat_attempt_at: float | None = None
    last_heartbeat_at: float | None = None
    last_heartbeat_ok: bool | None = None

    def fresh(self, now: float, max_age: float) -> bool:
        return self.running and self.last_frame_at is not None and 0 <= now - self.last_frame_at <= max_age

    def due(self, now: float, interval: float) -> bool:
        return self.last_heartbeat_attempt_at is None or now - self.last_heartbeat_attempt_at >= interval
