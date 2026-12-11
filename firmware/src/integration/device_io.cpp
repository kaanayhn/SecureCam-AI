#include "integration/device_io.h"

namespace securecam {

DeviceIo::DeviceIo(TickSource ticks, SessionGenerator sessions, PirInput& pir, BuzzerOutput& buzzer)
    : ticks_(ticks), state_(ticks(), sessions), pir_(pir), buzzer_(buzzer) {
    buzzer_.set_active(false);
}

bool DeviceIo::poll() {
    return poll_with_status().alarm_started;
}

PirPoll DeviceIo::poll_with_status() {
    const std::lock_guard<std::mutex> lock(state_lock_);
    const auto now = ticks_();
    const bool started = state_.sample_pir(pir_.high(), now);
    return {started, publish_status(now)};
}

DeviceStatus DeviceIo::status() {
    const std::lock_guard<std::mutex> lock(state_lock_);
    return publish_status(ticks_());
}

void DeviceIo::heartbeat() {
    const std::lock_guard<std::mutex> lock(state_lock_);
    const auto now = ticks_();
    state_.heartbeat(now);
    publish_status(now);
}

ControlOutcome DeviceIo::control(const ControlRequest& command) {
    const std::lock_guard<std::mutex> lock(state_lock_);
    const auto now = ticks_();
    if (command.action == Action::Arm && !state_.status(now).armed) {
        // Consume a physical HIGH before a fresh ARM can treat it as a new edge.
        state_.sample_pir(pir_.high(), now);
    }
    const auto result = state_.control(command, now);
    return {result, publish_status(now)};
}

void DeviceIo::set_camera_ok(bool healthy) {
    const std::lock_guard<std::mutex> lock(state_lock_);
    state_.set_camera_ok(healthy);
}

DeviceStatus DeviceIo::publish_status(std::uint32_t now) {
    const auto status = state_.status(now);
    if (status.alarm_active != buzzer_active_) {
        buzzer_active_ = status.alarm_active;
        buzzer_.set_active(buzzer_active_);
    }
    return status;
}

}  // namespace securecam
