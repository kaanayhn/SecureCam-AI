#pragma once

#include <cstdint>
#include <optional>
#include <string_view>

#include "core/alarm_controller.h"
#include "core/clock.h"
#include "core/event_history.h"
#include "core/pir_controller.h"

namespace securecam {

enum class Mode { Standalone, AiActive };
enum class Action { Arm, Disarm, Silence, TriggerAlarm };
enum class ControlResult {
    Applied,
    Duplicate,
    InvalidAction,
    InvalidEventId,
    MissingArmSession,
    ArmSessionMismatch,
    AlarmUnavailable,
    SessionUnavailable,
};

struct ControlRequest {
    Action action;
    std::string_view event_id{};
    std::optional<ArmSessionId> arm_session_id{};
};

struct DeviceStatus {
    Mode mode;
    bool armed;
    bool alarm_active;
    bool camera_ok;
    bool pir_state;
    std::uint64_t uptime_ms;
    std::optional<ArmSessionId> arm_session_id;
};

// Return a fresh UUID as 16 bytes, including across boots, or nullopt on failure.
using SessionGenerator = std::optional<ArmSessionId> (*)();

class DeviceState {
public:
    DeviceState(std::uint32_t boot_ms, SessionGenerator session_generator);

    void tick(std::uint32_t now_ms);
    void heartbeat(std::uint32_t now_ms);
    ControlResult control(const ControlRequest& request, std::uint32_t now_ms);
    // True only when this sample starts a PIR alarm. The adapter owns external side effects.
    bool sample_pir(bool high, std::uint32_t now_ms);
    void set_camera_ok(bool healthy) { camera_ok_ = healthy; }
    DeviceStatus status(std::uint32_t now_ms);

private:
    ControlResult trigger(const ControlRequest& request);

    Clock clock_;
    SessionGenerator generate_session_;
    AlarmController alarm_;
    PirController pir_;
    EventHistory events_;
    std::optional<std::uint64_t> last_heartbeat_;
    std::optional<ArmSessionId> session_;
    std::optional<ArmSessionId> last_session_;
    bool camera_ok_ = false;
};

}  // namespace securecam
