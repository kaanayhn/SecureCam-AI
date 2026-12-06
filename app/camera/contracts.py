from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Mode = Literal["STANDALONE", "AI_ACTIVE"]
Action = Literal["ARM", "DISARM", "SILENCE", "TRIGGER_ALARM"]
EventId = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
Uptime = Annotated[int, Field(ge=0)]


class DeviceMessage(BaseModel):
    model_config = ConfigDict(strict=True)


class HeartbeatAck(DeviceMessage):
    ok: Literal[True]


class DeviceHealth(DeviceMessage):
    ok: bool
    camera_ok: bool
    uptime_ms: Uptime


class DeviceStatus(DeviceMessage):
    mode: Mode
    armed: bool
    alarm_active: bool
    camera_ok: bool
    pir_state: bool
    uptime_ms: Uptime


class ControlRequest(DeviceMessage):
    model_config = ConfigDict(extra="forbid")

    action: Action
    event_id: EventId | None = None

    @model_validator(mode="after")
    def require_trigger_id(self) -> "ControlRequest":
        if self.action == "TRIGGER_ALARM" and self.event_id is None:
            raise ValueError("event_id is required for TRIGGER_ALARM")
        return self
