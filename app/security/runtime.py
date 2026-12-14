import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import AsyncExitStack, asynccontextmanager
from time import monotonic
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError

from app.camera.contracts import DeviceStatus
from app.camera.esp32 import DeviceError, Esp32Client
from app.camera.source import FixtureCamera
from app.camera.webcam import WebcamCamera
from app.config import AISettings, BackendSettings, DeviceSettings, TelegramSettings
from app.database.repository import Repository
from app.database.session import Database
from app.detection.contracts import Detector
from app.detection.engine import AIEngine, FrameError, FrameResult
from app.detection.yolo import YoloDetector
from app.detection.zone import Zone
from app.security.event_service import ArchiveError, Device, EventService, permits_event
from app.security.health import FrameHealth
from app.security.lease import runtime_lease
from app.security.storage import SnapshotStore
from app.telegram.sender import PhotoSender, TelegramSender
from simulator.webcam_demo import WebcamSimulator, WebcamSimulatorClient


class AIRuntime:
    def __init__(
        self, engine: AIEngine, settings: BackendSettings, ai: AISettings,
        *, device: Device | None = None, events: EventService | None = None,
        detector: Detector | None = None,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        if events is not None and (device is None or events.device is not device):
            raise ValueError("Event service must use the runtime device")
        self.engine = engine
        self.settings = settings
        self.events = events
        # An alternate camera may drive only a simulator that owns an ASGI-only client.
        self._device = device if device is engine.source or (
            settings.camera_source == "webcam" and isinstance(device, WebcamSimulatorClient)
        ) else None
        self._detector = detector
        self._clock = clock
        self._period = 1 / ai.capture_fps
        self.health = FrameHealth()
        self._stopping = asyncio.Event()
        self._task: asyncio.Task | None = None
        self._delivery: asyncio.Task | None = None
        self._generation = 0
        self._arm_session_id: UUID | None = None
        self._problem: str | None = None
        self._frame_failed = False
        self._configuration_suspended = False
        self._configuration: tuple[AISettings, Zone, BackendSettings, bool] | None = None
        self._latest_jpeg: bytes | None = None
        self._cached_status: tuple[float, DeviceStatus] | None = None
        self._status_revision = 0
        self._last_zone_violation = False

    def webcam_snapshot(self) -> bytes | None:
        if self.health.fresh(self._clock(), self.settings.frame_max_age):
            return self._latest_jpeg
        return None

    @property
    def sharing_device_frame(self) -> bool:
        return self.settings.camera_source == "esp32" and self._device is self.engine.source and self.health.running

    def device_snapshot(self) -> tuple[bytes, int] | None:
        now = self._clock()
        captured_at = self.health.last_frame_at
        # The device may deliver a frame already 250 ms old when the request begins.
        if captured_at is not None and self.health.fresh(now, min(2.0, self.settings.frame_max_age) - 0.25):
            if self._latest_jpeg is not None:
                return self._latest_jpeg, round((now - captured_at + 0.25) * 1000)
        return None

    def invalidate_device_status(self, *, offline: bool = False) -> None:
        self._cached_status = None
        self._status_revision += 1
        self._generation += 1
        if offline:
            self._latest_jpeg = None

    def suspend_configuration(self) -> None:
        self._generation += 1
        self._configuration_suspended = True

    def configure(self, ai: AISettings, zone: Zone, settings: BackendSettings, *, reset: bool) -> None:
        if reset:
            self._generation += 1
        pending_reset = self._configuration is not None and self._configuration[3]
        self._configuration = (ai, zone, settings, bool(reset or pending_reset))
        self._configuration_suspended = False

    def _apply_configuration(self) -> None:
        if self._configuration is None:
            return
        ai, zone, settings, reset = self._configuration
        self._configuration = None
        self.settings = settings
        self._period = 1 / ai.capture_fps
        if reset:
            self.engine.configure(ai, zone)
            if isinstance(self._detector, YoloDetector):
                self._detector.confidence = ai.confidence

    def panel_status(self) -> str:
        if self._frame_failed:
            return "error"
        if self.health.last_frame_at is None:
            return "starting"
        return "healthy" if self.health.fresh(self._clock(), self.settings.frame_max_age) else "stale"

    def start(self, *, max_frames: int | None = None) -> None:
        if self._task is not None and not self._task.done():
            raise RuntimeError("AI runtime is already running")
        if max_frames is not None and max_frames < 1:
            raise ValueError("Frame limit must be positive")
        self._stopping.clear()
        self.health = FrameHealth(running=True)
        self._latest_jpeg = None
        self._cached_status = None
        self._last_zone_violation = False
        self._frame_failed = False
        self._arm_session_id = None
        self.engine.reset_event_tracking()
        self._task = asyncio.create_task(self._run(max_frames))

    async def wait(self) -> None:
        if self._task is not None:
            await self._task

    async def stop(self) -> None:
        self._stopping.set()
        self.health.running = False
        self.health.last_frame_at = None
        await self.wait()

    async def _device_status(self) -> DeviceStatus | None:
        if self._device is None or self._stopping.is_set():
            return None
        try:
            return await self._device.get_status()
        except DeviceError:
            return None

    async def _refresh_device_status(self) -> DeviceStatus | None:
        revision = self._status_revision
        requested_at = self._clock()
        status = await self._device_status()
        if revision != self._status_revision:
            return None
        self._cached_status = (requested_at, status) if status is not None else None
        return status

    async def _cycle_status(self) -> DeviceStatus | None:
        if self._cached_status is not None and not self._last_zone_violation:
            requested_at, status = self._cached_status
            max_age = min(2.0, self.settings.heartbeat_interval, self.settings.frame_max_age)
            if (not status.armed or permits_event(status)) and 0 <= self._clock() - requested_at < max_age:
                return status
        return await self._refresh_device_status()

    def _observe_session(self, session_id: UUID | None) -> None:
        if session_id != self._arm_session_id:
            self._invalidate_arming()
            self._arm_session_id = session_id

    def _invalidate_arming(self) -> None:
        self._generation += 1
        self.engine.reset_event_tracking(preserve_cooldown=True)

    async def _issue(self, message: str) -> None:
        if self.events is not None and self._problem != message:
            await asyncio.to_thread(self.events.log, "WARNING", message)
        self._problem = message

    async def _heartbeat(self) -> None:
        now = self._clock()
        if (
            self._device is None or self._stopping.is_set()
            or not self.health.fresh(now, self.settings.frame_max_age)
            or not self.health.due(now, self.settings.heartbeat_interval)
        ):
            return
        self.health.last_heartbeat_attempt_at = now
        self.health.last_heartbeat_ok = False
        try:
            reply = await self._device.send_heartbeat()
        except DeviceError:
            self.invalidate_device_status(offline=True)
            await self._issue("AI heartbeat failed")
            return
        if reply.ok:
            self.health.last_heartbeat_at = now
            self.health.last_heartbeat_ok = True
            self._problem = None

    async def _deliver(self, result: FrameResult, generation: int, captured_at: float, session_id: UUID) -> None:
        assert result.event is not None and self.events is not None

        def current() -> bool:
            age = self._clock() - captured_at
            return (
                not self._stopping.is_set() and self._generation == generation
                and not self._configuration_suspended
                and 0 <= age <= self.settings.frame_max_age
            )

        try:
            await self.events.process(result.event, result.annotated_jpeg, arm_session_id=session_id, active=current)
            await asyncio.to_thread(self.events.cleanup, self.settings)
        except (ArchiveError, SQLAlchemyError):
            await self._issue("AI event archive unavailable")

    async def _cycle(self) -> None:
        self._apply_configuration()
        status = await self._cycle_status()
        session_id = (
            status.arm_session_id
            if status is not None and permits_event(status) and not self._configuration_suspended else None
        )
        if self._stopping.is_set():
            return
        self._observe_session(session_id)
        self._apply_configuration()
        generation = self._generation
        status_revision = self._status_revision
        captured_at = self._clock()
        try:
            result = await self.engine.process_next(
                allow_events=session_id is not None, defer_cooldown=self.events is not None,
            )
        except FrameError as exc:
            self._frame_failed = True
            self.health.last_frame_at = None
            self.invalidate_device_status(offline=True)
            await self._issue(f"AI frame failed at {exc.stage}")
            return
        if self._stopping.is_set():
            return
        self._frame_failed = False
        self._last_zone_violation = result.zone_violated
        self.health.last_frame_at = captured_at
        if self.settings.camera_source in {"webcam", "esp32"}:
            self._latest_jpeg = result.source_jpeg if status_revision == self._status_revision else None
        if not self.health.fresh(self._clock(), self.settings.frame_max_age):
            self._invalidate_arming()
            await self._issue("AI frame exceeded freshness limit")
            return

        if status is not None:
            await self._heartbeat()
        if status_revision != self._status_revision:
            self._invalidate_arming()
            return
        if session_id is None or not result.zone_violated:
            return
        # Every in-zone frame that could advance the streak is checked against
        # the current ARM session. The cached status only authorizes inference.
        current_status = await self._refresh_device_status()
        current_session = (
            current_status.arm_session_id
            if current_status is not None and permits_event(current_status) else None
        )
        self._observe_session(current_session)
        if session_id != current_session or generation != self._generation:
            self._cached_status = None
            return
        if result.event is not None and self.events is not None:
            # Keep one delivery in flight and re-evaluate later frames normally.
            # An occupied sender must not delay capture or heartbeat.
            if self._delivery is not None:
                if not self._delivery.done():
                    return
                await self._delivery
            if (
                generation == self._generation and not self._stopping.is_set()
                and self.health.fresh(self._clock(), self.settings.frame_max_age)
            ):
                self.engine.start_event_cooldown()
                self._delivery = asyncio.create_task(self._deliver(result, generation, captured_at, session_id))

    async def _run(self, max_frames: int | None) -> None:
        frames = 0
        try:
            while not self._stopping.is_set() and (max_frames is None or frames < max_frames):
                started = self._clock()
                await self._cycle()
                frames += 1
                remaining = self._period - (self._clock() - started)
                if remaining > 0 and (max_frames is None or frames < max_frames):
                    try:
                        await asyncio.wait_for(self._stopping.wait(), remaining)
                    except TimeoutError:
                        pass
        finally:
            self.health.running = False
            self.health.last_frame_at = None
            self._latest_jpeg = None
            if self._delivery is not None:
                await self._delivery
                self._delivery = None


@asynccontextmanager
async def open_runtime(
    settings: BackendSettings, *, ai: AISettings | None = None, detector: Detector | None = None,
    sender: PhotoSender | None = None, device_settings: DeviceSettings | None = None,
    webcam_simulator: WebcamSimulator | None = None,
    webcam_telegram: TelegramSettings | None = None,
) -> AsyncIterator[tuple[AIRuntime, Repository]]:
    if webcam_telegram is not None and (
        webcam_simulator is None or not webcam_telegram.valid_bot_token or not webcam_telegram.private_destination
    ):
        raise ValueError("Real webcam notifications require a private simulator and a valid private recipient")
    if webcam_simulator is not None and (
        settings.camera_source != "webcam" or device_settings is not None or sender is not None
    ):
        raise ValueError("Webcam demo requires its private simulator and managed sender")
    with runtime_lease(settings.storage_dir / ".ai-runtime.lock"):
        database = await asyncio.to_thread(Database, settings.database_url)
        async with AsyncExitStack() as resources:
            resources.callback(database.close)
            repository = Repository(database)
            options, zone = await asyncio.to_thread(repository.load_ai, ai if ai is not None else AISettings.from_env())
            settings = await asyncio.to_thread(repository.load_retention, settings)
            if webcam_simulator is not None:
                from app.telegram.sender import FakeTelegram

                device = await resources.enter_async_context(webcam_simulator.client())
                source = await resources.enter_async_context(WebcamCamera(options.webcam_index).running())
                if webcam_telegram is None:
                    sender = FakeTelegram()
                else:
                    telegram = TelegramSender(webcam_telegram)
                    resources.push_async_callback(telegram.aclose)
                    sender = telegram
            elif settings.camera_source == "esp32":
                target = device_settings if device_settings is not None else DeviceSettings.from_env()
                if not target.api_key:
                    raise ValueError("DEVICE_API_KEY is required for the ESP32 runtime")
                device = await resources.enter_async_context(Esp32Client(target))
                source = device
                if sender is None:
                    telegram = TelegramSender(TelegramSettings.from_env())
                    resources.push_async_callback(telegram.aclose)
                    sender = telegram
            else:
                device = None
                source = (
                    resources.enter_context(WebcamCamera(options.webcam_index))
                    if settings.camera_source == "webcam" else FixtureCamera()
                )
            events = None
            if device is not None:
                events = EventService(repository, SnapshotStore(settings.storage_dir), device, sender)
                await asyncio.to_thread(events.recover)
                await asyncio.to_thread(events.cleanup, settings)
            model = detector if detector is not None else await asyncio.to_thread(YoloDetector, options)
            runtime = AIRuntime(
                AIEngine(source, model, zone, options), settings, options, device=device, events=events, detector=model,
            )
            try:
                yield runtime, repository
            finally:
                await runtime.stop()
