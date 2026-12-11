#pragma once

#include <cstdint>
#include <mutex>

#include "core/device_state.h"

namespace securecam {

class PirInput {
public:
    virtual ~PirInput() = default;
    virtual bool high() noexcept = 0;
};

class BuzzerOutput {
public:
    virtual ~BuzzerOutput() = default;
    virtual void set_active(bool active) noexcept = 0;
};

using TickSource = std::uint32_t (*)();

struct ControlOutcome {
    ControlResult result;
    DeviceStatus status;
};

struct PirPoll {
    bool alarm_started;
    DeviceStatus status;
};

class DeviceIo {
public:
    DeviceIo(TickSource ticks, SessionGenerator sessions, PirInput& pir, BuzzerOutput& buzzer);

    // Poll regularly from the local control loop. True means a new PIR alarm started.
    bool poll();
    PirPoll poll_with_status();
    DeviceStatus status();
    void heartbeat();
    ControlOutcome control(const ControlRequest& command);
    void set_camera_ok(bool healthy);

private:
    DeviceStatus publish_status(std::uint32_t now);

    std::mutex state_lock_;
    TickSource ticks_;
    DeviceState state_;
    PirInput& pir_;
    BuzzerOutput& buzzer_;
    bool buzzer_active_ = false;
};

}  // namespace securecam
