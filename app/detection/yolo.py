from os import environ
from pathlib import Path
from typing import Literal, cast

from app.camera.frames import BGRFrame
from app.config import AISettings, DevicePreference
from app.detection.contracts import ClassName, Detection, SUPPORTED_CLASSES

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = PROJECT_ROOT / "storage" / "models"
Device = Literal["cpu", "cuda:0"]


class ModelError(RuntimeError):
    """Model setup or device selection failed."""


class InferenceError(RuntimeError):
    """The detector could not complete inference."""


def select_device(preference: DevicePreference, cuda_unavailable: str | None) -> Device:
    if preference == "cpu":
        return "cpu"
    if preference not in ("auto", "cuda:0"):
        raise ModelError(f"Unknown device: {preference}")
    if cuda_unavailable is None:
        return "cuda:0"
    if preference == "auto":
        return "cpu"
    raise ModelError(f"cuda:0 unavailable: {cuda_unavailable}")


def _cuda_unavailable_reason() -> str | None:
    import torch

    try:
        if not torch.cuda.is_available():
            if torch.version.cuda is None:
                return "the installed PyTorch build has no CUDA runtime"
            return f"PyTorch CUDA {torch.version.cuda} cannot access a CUDA GPU"
        torch.ones(1, device="cuda:0").item()
    except (RuntimeError, OSError) as exc:
        return f"CUDA tensor initialization failed: {exc}"
    return None


class YoloDetector:
    def __init__(self, settings: AISettings) -> None:
        path = Path(settings.model)
        self.path = (MODEL_DIR / path if path.name == settings.model else path).resolve()
        if self.path.suffix.lower() != ".pt" or not self.path.is_file():
            raise ModelError(f"Local YOLO weights not found: {self.path}. See the README download command.")
        self.confidence = settings.confidence
        self.actual_device: str | None = None
        self.fallback_reason = None

        try:
            cuda_unavailable = None if settings.device == "cpu" else _cuda_unavailable_reason()
            self.device = select_device(settings.device, cuda_unavailable)
            self.fallback_reason = cuda_unavailable
            environ.setdefault("YOLO_CONFIG_DIR", str(PROJECT_ROOT / "storage" / "ultralytics"))
            environ.setdefault("YOLO_OFFLINE", "true")
            environ.setdefault("YOLO_AUTOINSTALL", "false")
            from ultralytics import YOLO

            self._model = YOLO(str(self.path), task="detect")
            model_names = self._model.names
            labels = model_names.items() if isinstance(model_names, dict) else enumerate(model_names)
            self._classes = {
                int(index): cast(ClassName, name) for index, name in labels if name in SUPPORTED_CLASSES
            }
        except ModelError:
            raise
        except Exception as exc:
            raise ModelError(f"Could not initialize YOLO model {self.path.name}: {exc}") from exc
        if set(self._classes.values()) != SUPPORTED_CLASSES:
            raise ModelError("YOLO model must expose the COCO person, cat and dog classes")

    def detect(self, frame: BGRFrame) -> tuple[Detection, ...]:
        try:
            (result,) = self._model.predict(
                source=frame,
                device=self.device,
                imgsz=640,
                conf=self.confidence,
                classes=list(self._classes),
                verbose=False,
            )
            self.actual_device = str(self._model.predictor.device)
            boxes = result.boxes
            detections = []
            for class_id, confidence, edges in zip(
                boxes.cls.tolist(), boxes.conf.tolist(), boxes.xyxy.tolist(), strict=True
            ):
                if not float(class_id).is_integer():
                    raise ValueError("Non-integer class ID in detections")
                class_name = self._classes.get(int(class_id))
                if class_name is None:
                    continue
                detection = Detection(class_name, confidence, *edges)
                if detection.confidence >= self.confidence:
                    detections.append(detection)
            return tuple(detections)
        except Exception as exc:
            raise InferenceError(f"YOLO inference failed on {self.device}: {exc}") from exc
