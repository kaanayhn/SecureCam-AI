import argparse
from pathlib import Path
from subprocess import run
from uuid import UUID

from app.camera.contracts import ControlRequest
from simulator.config import SimulatorSettings
from simulator.state import AlarmUnavailable, ArmSessionMismatch, DeviceState


SCENARIO = """\
0 status - 0
5000 high - 0
5000 arm - 0
5001 high - 0
9999 low - 0
9999 high - 0
10000 high - 0
10000 low - 0
10000 high - 0
14999 status - 0
15000 status - 0
39998 low - 0
39999 high - 0
40000 high - 0
40000 low - 0
40000 high - 0
40001 silence - 0
41000 heartbeat - 0
41000 arm - 0
41000 trigger first 1
44999 trigger first 1
45000 heartbeat - 0
45999 status - 0
46000 trigger first 1
46000 trigger second 1
46001 silence - 0
46002 disarm - 0
46002 trigger late 1
46003 arm - 0
46003 trigger late 1
46003 trigger first 2
46003 trigger new 2
46004 disarm - 0
46005 arm - 0
59999 status - 0
60000 status - 0
60000 trigger no-heartbeat 3
61000 heartbeat - 0
75000 low - 0
75000 high - 0
75999 status - 0
76000 high - 0
76001 low - 0
76002 high - 0
"""


def simulator_trace(scenario: str) -> list[str]:
    now_ms = 0
    device = DeviceState(SimulatorSettings("comparison-only"), lambda: now_ms / 1000)
    sessions: dict[int, UUID] = {}
    numbers: dict[UUID, int] = {}
    trace: list[str] = []
    for step in scenario.splitlines():
        timestamp, operation, event, session = step.split()
        now_ms = int(timestamp)
        code = "ok"
        try:
            match operation:
                case "heartbeat":
                    device.heartbeat()
                case "low" | "high":
                    device.set_pir(operation == "high")
                case "arm" | "disarm" | "silence":
                    device.control(ControlRequest(action=operation.upper()))
                case "trigger":
                    device.control(ControlRequest(action="TRIGGER_ALARM", event_id=event,
                                                  arm_session_id=sessions[int(session)]))
                case "status":
                    pass
                case _:
                    raise ValueError(f"Unknown scenario step {step!r}")
        except ArmSessionMismatch:
            code = "arm_session_mismatch"
        except AlarmUnavailable:
            code = "alarm_unavailable"
        status = device.status()
        if status.arm_session_id and status.arm_session_id not in numbers:
            number = len(numbers) + 1
            numbers[status.arm_session_id] = number
            sessions[number] = status.arm_session_id
        number = numbers[status.arm_session_id] if status.arm_session_id else 0
        trace.append(f"{code} {status.mode} {int(status.armed)} {int(status.alarm_active)} "
                     f"{int(status.pir_state)} {number}")
    return trace


def main() -> None:
    parser = argparse.ArgumentParser(description="Replay identical timed inputs in both device cores.")
    parser.add_argument("executable", type=Path)
    args = parser.parse_args()
    native = run([str(args.executable.resolve()), "--trace"], input=SCENARIO, text=True,
                 capture_output=True, check=True, timeout=10).stdout.splitlines()
    simulator = simulator_trace(SCENARIO)
    if len(native) != len(simulator):
        raise SystemExit(f"Expected {len(simulator)} trace rows, received {len(native)}.")
    for step, cpp, python in zip(SCENARIO.splitlines(), native, simulator, strict=True):
        if cpp != python:
            raise SystemExit(f"{step!r}: C++ returned {cpp!r}, simulator returned {python!r}.")
    print(f"Simulator and C++ matched on all {len(simulator)} timed inputs.")


if __name__ == "__main__":
    main()
