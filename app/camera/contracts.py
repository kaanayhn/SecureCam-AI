from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Mode = Literal["STANDALONE", "AI_ACTIVE"]
Action = Literal["ARM", "DISARM", "SILENCE", "TRIGGER_ALARM"]
EventId = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
ArmSessionId = Annotated[UUID, Field(strict=False)]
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
    arm_session_id: ArmSessionId | None

    @model_validator(mode="after")
    def validate_arm_session(self) -> "DeviceStatus":
        if self.armed != (self.arm_session_id is not None):
            raise ValueError("arm_session_id must be present exactly when armed")
        return self


class ControlRequest(DeviceMessage):
    model_config = ConfigDict(extra="forbid")

    action: Action
    event_id: EventId | None = None
    arm_session_id: ArmSessionId | None = None

    @model_validator(mode="after")
    def require_trigger_ids(self) -> "ControlRequest":
        if self.action == "TRIGGER_ALARM" and self.event_id is None:
            raise ValueError("event_id is required for TRIGGER_ALARM")
        if self.action == "TRIGGER_ALARM" and self.arm_session_id is None:
            raise ValueError("arm_session_id is required for TRIGGER_ALARM")
        return self
