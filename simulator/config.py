from dataclasses import dataclass, field
from math import isfinite
from os import getenv


@dataclass(frozen=True)
class SimulatorSettings:
    api_key: str = field(repr=False)
    heartbeat_timeout: float = 15.0
    alarm_seconds: float = 5.0
    pir_warmup: float = 10.0
    cooldown: float = 30.0
    tick_interval: float = 0.05
    event_history_size: int = 1024

    def __post_init__(self) -> None:
        if not self.api_key or any(not 33 <= ord(char) <= 126 for char in self.api_key):
            raise ValueError("DEVICE_API_KEY must contain visible ASCII characters without spaces")
        durations = (self.heartbeat_timeout, self.alarm_seconds, self.tick_interval)
        if not all(isfinite(value) and value > 0 for value in durations):
            raise ValueError("Heartbeat, alarm and tick durations must be finite and positive")
        if not all(isfinite(value) and value >= 0 for value in (self.pir_warmup, self.cooldown)):
            raise ValueError("PIR warm-up and cooldown must be finite and nonnegative")
        if self.event_history_size < 1:
            raise ValueError("Event history size must be positive")

    @classmethod
    def from_env(cls) -> "SimulatorSettings":
        return cls(
            api_key=getenv("DEVICE_API_KEY", ""),
            heartbeat_timeout=float(getenv("HEARTBEAT_TIMEOUT", str(cls.heartbeat_timeout))),
            alarm_seconds=float(getenv("SIM_ALARM_SECONDS", str(cls.alarm_seconds))),
            pir_warmup=float(getenv("SIM_PIR_WARMUP_SECONDS", str(cls.pir_warmup))),
            cooldown=float(getenv("COOLDOWN_SECONDS", str(cls.cooldown))),
        )
