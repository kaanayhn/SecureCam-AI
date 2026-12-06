#include "core/device_state.h"

#include "core/device_config.h"

namespace securecam {

DeviceState::DeviceState(std::uint32_t boot_ms, SessionGenerator session_generator)
    : clock_(boot_ms), generate_session_(session_generator) {}

void DeviceState::tick(std::uint32_t now_ms) {
    clock_.update(now_ms);
    const auto uptime = clock_.uptime_ms();
    if (last_heartbeat_ && uptime - *last_heartbeat_ >= DeviceConfig::heartbeat_timeout_ms) {
        last_heartbeat_.reset();
    }
    alarm_.tick(uptime);
}

void DeviceState::heartbeat(std::uint32_t now_ms) {
    tick(now_ms);
    last_heartbeat_ = clock_.uptime_ms();
}

ControlResult DeviceState::control(const ControlRequest& request, std::uint32_t now_ms) {
    tick(now_ms);
    switch (request.action) {
        case Action::Arm: {
            if (session_) {
                return ControlResult::Applied;
            }
            const auto candidate = generate_session_ ? generate_session_() : std::nullopt;
            if (!candidate || candidate == last_session_) {
                return ControlResult::SessionUnavailable;
            }
            session_ = last_session_ = candidate;
            return ControlResult::Applied;
        }
        case Action::Disarm:
            session_.reset();
            alarm_.stop();
            return ControlResult::Applied;
        case Action::Silence:
            alarm_.stop();
            return ControlResult::Applied;
        case Action::TriggerAlarm:
            return trigger(request);
    }
    return ControlResult::InvalidAction;
}

ControlResult DeviceState::trigger(const ControlRequest& request) {
    const auto id = normalize_event_id(request.event_id);
    if (!id) {
        return ControlResult::InvalidEventId;
    }
    if (!request.arm_session_id) {
        return ControlResult::MissingArmSession;
    }
    if (request.arm_session_id != session_) {
        return ControlResult::ArmSessionMismatch;
    }
    // A same-session retry is acknowledged even after heartbeat expires, as in the simulator.
    switch (events_.find(*id, *session_)) {
        case EventHistory::Match::CurrentSession:
            return ControlResult::Duplicate;
        case EventHistory::Match::PreviousSession:
            return ControlResult::ArmSessionMismatch;
        case EventHistory::Match::Missing:
            break;
    }
    if (!last_heartbeat_) {
        return ControlResult::AlarmUnavailable;
    }
    events_.remember(*id, *session_);
    alarm_.start(clock_.uptime_ms());
    return ControlResult::Applied;
}

bool DeviceState::sample_pir(bool high, std::uint32_t now_ms) {
    tick(now_ms);
    const auto uptime = clock_.uptime_ms();
    if (!pir_.sample(high, session_ && !last_heartbeat_ && !alarm_.active(), uptime)) {
        return false;
    }
    alarm_.start(uptime);
    return true;
}

DeviceStatus DeviceState::status(std::uint32_t now_ms) {
    tick(now_ms);
    return {last_heartbeat_ ? Mode::AiActive : Mode::Standalone, session_.has_value(),
            alarm_.active(), camera_ok_, pir_.high(), clock_.uptime_ms(), session_};
}

}  // namespace securecam
