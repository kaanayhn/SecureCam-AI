from secrets import token_urlsafe

import httpx

from app.camera.esp32 import Esp32Client
from app.config import DeviceSettings
from simulator.config import SimulatorSettings
from simulator.main import create_app


class WebcamSimulator:
    """Own a private simulator. Its clients have no network transport."""

    def __init__(self) -> None:
        self._key = token_urlsafe(32)
        self._app = create_app(SimulatorSettings(api_key=self._key))

    def lifespan(self):
        return self._app.router.lifespan_context(self._app)

    def client(self) -> Esp32Client:
        return WebcamSimulatorClient(self)


class WebcamSimulatorClient(Esp32Client):
    def __init__(self, simulator: WebcamSimulator) -> None:
        super().__init__(
            DeviceSettings(base_url="http://webcam-simulator.invalid", api_key=simulator._key),
            transport=httpx.ASGITransport(app=simulator._app),
        )
