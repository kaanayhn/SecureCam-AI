import argparse
import json
from io import BytesIO
from pathlib import Path
from subprocess import run

from PIL import Image

from app.camera.contracts import DeviceHealth, DeviceStatus, HeartbeatAck


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate the native API responses with the PC device contracts.")
    parser.add_argument("executable", type=Path)
    args = parser.parse_args()
    result = run([str(args.executable.resolve()), "--device-contract"], text=True,
                 capture_output=True, check=True, timeout=10)
    responses = {}
    for row in result.stdout.splitlines():
        label, status, body = row.split(" ", maxsplit=2)
        assert label not in responses, label
        responses[label] = (int(status), body)

    def response(label, expected_status):
        actual_status, body = responses.pop(label)
        assert actual_status == expected_status, (label, actual_status)
        return body

    def model(label, schema):
        body = response(label, 200)
        assert set(json.loads(body)) == set(schema.model_fields), label
        return schema.model_validate_json(body)

    assert model("health", DeviceHealth) == DeviceHealth(ok=True, camera_ok=False, uptime_ms=0)
    assert model("heartbeat", HeartbeatAck).ok is True
    initial = model("status", DeviceStatus)
    assert initial.mode == "STANDALONE" and not initial.armed and initial.arm_session_id is None
    assert not initial.alarm_active and not initial.pir_state and not initial.camera_ok
    armed = model("arm", DeviceStatus)
    assert armed.armed and armed.mode == "STANDALONE" and armed.arm_session_id is not None
    triggered = model("trigger", DeviceStatus)
    assert triggered.arm_session_id == armed.arm_session_id
    assert triggered.mode == "AI_ACTIVE" and triggered.alarm_active
    duplicate = model("duplicate", DeviceStatus)
    assert duplicate.arm_session_id == armed.arm_session_id and duplicate.uptime_ms == 5000
    assert not duplicate.alarm_active
    disarmed = model("disarm", DeviceStatus)
    assert not disarmed.armed and not disarmed.alarm_active and disarmed.arm_session_id is None

    for label, status in [("unauthorized", 401), ("invalid_command", 422), ("stale", 409),
                          ("standalone_rejected", 409), ("unavailable", 503)]:
        error = json.loads(response(label, status))
        assert isinstance(error["error"], str) and error["error"], label
        expected = {"error", "code"} if label == "stale" else {"error"}
        assert set(error) == expected, label
        if label == "stale":
            assert error["code"] == "arm_session_mismatch"

    photo = json.loads(response("snapshot", 200))
    assert photo["content_type"] == "image/jpeg" and photo["no_store"] is True
    with Image.open(BytesIO(bytes.fromhex(photo["jpeg_hex"]))) as image:
        image.load()
        assert image.format == "JPEG" and image.size == (1, 1)
    assert not responses, sorted(responses)
    print("C++ device API passed 13 response checks with Pydantic, JSON errors and JPEG decoding.")


if __name__ == "__main__":
    main()
