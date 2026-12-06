from dataclasses import dataclass, field
from os import getenv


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
