import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

from app.config import AISettings
from app.detection.yolo import InferenceError, ModelError, YoloDetector, select_device


def test_auto_selects_available_cuda():
    assert select_device("auto", None) == "cuda:0"


def test_auto_falls_back_to_cpu():
    assert select_device("auto", "no compatible CUDA device") == "cpu"


def test_explicit_cpu_wins_even_when_cuda_is_available():
    assert select_device("cpu", None) == "cpu"


def test_explicit_unavailable_cuda_reports_reason():
    with pytest.raises(ModelError, match="cuda:0 unavailable: torch has no CUDA runtime"):
        select_device("cuda:0", "torch has no CUDA runtime")


def test_missing_weights_do_not_start_download(tmp_path):
    with pytest.raises(ModelError, match="Local YOLO weights not found"):
        YoloDetector(AISettings(model=str(tmp_path / "missing.pt")))


@pytest.fixture
def stub_model(tmp_path, monkeypatch):
    path = tmp_path / "fake.pt"
    path.touch()
    boxes = SimpleNamespace(
        cls=np.array([9, 2, 3, 4]),
        conf=np.array([0.90, 0.50, 0.88, 0.95]),
        xyxy=np.array([[5, 10, 25, 35]] * 4),
    )
    model = SimpleNamespace(
        names={9: "person", 2: "cat", 3: "dog", 4: "bicycle"},
        predict=Mock(return_value=[SimpleNamespace(boxes=boxes)]),
        predictor=SimpleNamespace(device="cpu"),
    )
    loader = Mock(return_value=model)
    monkeypatch.setitem(sys.modules, "ultralytics", SimpleNamespace(YOLO=loader))
    monkeypatch.setenv("YOLO_CONFIG_DIR", str(tmp_path))
    return AISettings(device="cpu", model=str(path)), model, loader


def test_adapter_loads_once_and_filters_using_model_class_names(stub_model):
    settings, model, loader = stub_model
    detector = YoloDetector(settings)
    frame = np.zeros((64, 64, 3), dtype=np.uint8)
    for _ in range(2):
        assert [item.class_name for item in detector.detect(frame)] == ["person", "dog"]
    loader.assert_called_once()
    assert model.predict.call_args.kwargs["classes"] == [9, 2, 3]
    assert detector.actual_device == "cpu"


def test_adapter_distinguishes_empty_prediction_from_failure(stub_model):
    settings, model, _ = stub_model
    detector = YoloDetector(settings)
    model.predict.return_value[0].boxes = SimpleNamespace(cls=np.array([]), conf=np.array([]), xyxy=np.array([]))
    frame = np.zeros((64, 64, 3), dtype=np.uint8)
    assert detector.detect(frame) == ()
    model.predict.side_effect = RuntimeError("runtime error")
    with pytest.raises(InferenceError, match="YOLO inference failed on cpu: runtime error"):
        detector.detect(frame)


def test_adapter_rejects_model_without_expected_coco_classes(stub_model):
    settings, model, _ = stub_model
    model.names = {0: "bicycle"}
    with pytest.raises(ModelError, match="COCO person, cat and dog"):
        YoloDetector(settings)


@pytest.mark.parametrize(("key", "value"), [
    ("AI_DEVICE", "gpu"), ("DETECTION_CONF", "nan"), ("CAPTURE_FPS", "0"),
    ("VIOLATION_REQUIRED_FRAMES", "0"), ("COOLDOWN_SECONDS", "inf"), ("WEBCAM_INDEX", "-1"),
])
def test_invalid_ai_settings_raise(monkeypatch, key, value):
    monkeypatch.setenv(key, value)
    with pytest.raises(ValueError, match=key):
        AISettings.from_env()


def test_pc_health_does_not_import_model_dependencies():
    subprocess.run([sys.executable, "-c", """
import asyncio
import sys
import httpx
from app.main import app

async def main():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        reply = await client.get("/api/health")
        assert reply.status_code == 200
        assert reply.json() == {"status": "ok", "service": "securecam-ai"}
    assert not {"torch", "ultralytics", "cv2"}.intersection(sys.modules)

asyncio.run(main())
"""], check=True)
