from collections import OrderedDict
from collections.abc import Callable
from typing import Literal
from uuid import UUID, uuid4

from app.camera.contracts import ControlRequest, DeviceHealth, DeviceStatus, Mode
from simulator.config import SimulatorSettings

CameraFault = Literal["normal", "unavailable", "invalid_jpeg"]


class AlarmUnavailable(Exception):
    pass


class ArmSessionMismatch(AlarmUnavailable):
    pass


class DeviceState:
    """Mutations never await and are confined to the server event loop."""

    def __init__(self, settings: SimulatorSettings, clock: Callable[[], float]) -> None:
        self._settings = settings
        self._clock = clock
        self._started = clock()
        self.mode: Mode = "STANDALONE"
        self.arm_session_id: UUID | None = None
        self.pir_state = False
        self.camera_fault: CameraFault = "normal"
        self.delay_seconds = 0.0
        self._last_heartbeat: float | None = None
        self._alarm_started: float | None = None
        self._last_pir_alarm: float | None = None
        self._event_ids: OrderedDict[str, UUID] = OrderedDict()

    @property
    def armed(self) -> bool:
        return self.arm_session_id is not None

    @property
    def camera_ok(self) -> bool:
        return self.camera_fault != "unavailable"

    @property
    def alarm_active(self) -> bool:
        return self._alarm_started is not None

    def _uptime_ms(self) -> int:
        return int((self._clock() - self._started) * 1000)

    def tick(self) -> None:
        now = self._clock()
        if (
            self._last_heartbeat is not None
            and now - self._last_heartbeat >= self._settings.heartbeat_timeout
        ):
            self.mode = "STANDALONE"
            self._last_heartbeat = None
        if self._alarm_started is not None and now - self._alarm_started >= self._settings.alarm_seconds:
            self._alarm_started = None

    def health(self) -> DeviceHealth:
        return DeviceHealth(ok=True, camera_ok=self.camera_ok, uptime_ms=self._uptime_ms())

    def status(self) -> DeviceStatus:
        self.tick()
        return DeviceStatus(
            mode=self.mode,
            armed=self.armed,
            alarm_active=self.alarm_active,
            camera_ok=self.camera_ok,
            pir_state=self.pir_state,
            uptime_ms=self._uptime_ms(),
            arm_session_id=self.arm_session_id,
        )

    def heartbeat(self) -> None:
        self.tick()
        self.mode = "AI_ACTIVE"
        self._last_heartbeat = self._clock()

    def control(self, command: ControlRequest) -> DeviceStatus:
        self.tick()
        match command.action:
            case "ARM":
                if not self.armed:
                    self.arm_session_id = uuid4()
            case "DISARM":
                self.arm_session_id = None
                self._alarm_started = None
            case "SILENCE":
                self._alarm_started = None
            case "TRIGGER_ALARM":
                self._trigger(command.event_id, command.arm_session_id)
        return self.status()

    def _trigger(self, event_id: str | None, session_id: UUID | None) -> None:
        assert event_id is not None and session_id is not None  # Validated by ControlRequest.
        if session_id != self.arm_session_id:
            raise ArmSessionMismatch("TRIGGER_ALARM requires the current ARM session")
        previous_session = self._event_ids.get(event_id)
        if previous_session is not None:
            if previous_session != session_id:
                raise ArmSessionMismatch("event_id belongs to a previous ARM session")
            return
        if self.mode != "AI_ACTIVE":
            raise AlarmUnavailable("TRIGGER_ALARM requires armed and AI_ACTIVE")
        self._event_ids[event_id] = session_id
        if len(self._event_ids) > self._settings.event_history_size:
            self._event_ids.popitem(last=False)
        if self._alarm_started is None:
            self._alarm_started = self._clock()

    def set_pir(self, value: bool) -> None:
        self.tick()
        rising = value and not self.pir_state
        self.pir_state = value
        now = self._clock()
        if (
            rising
            and self.armed
            and self.mode == "STANDALONE"
            and self._alarm_started is None
            and now - self._started >= self._settings.pir_warmup
            and (self._last_pir_alarm is None or now - self._last_pir_alarm >= self._settings.cooldown)
        ):
            self._alarm_started = self._last_pir_alarm = now
