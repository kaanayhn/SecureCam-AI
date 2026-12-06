#pragma once

#include <cstdint>
#include <optional>

#include "core/device_config.h"

namespace securecam {

class AlarmController {
public:
    void tick(std::uint64_t uptime_ms) {
        if (started_at_ && uptime_ms - *started_at_ >= DeviceConfig::alarm_duration_ms) {
            stop();
        }
    }

    void start(std::uint64_t uptime_ms) {
        if (!active()) {
            started_at_ = uptime_ms;
        }
    }

    void stop() { started_at_.reset(); }
    bool active() const { return started_at_.has_value(); }

private:
    std::optional<std::uint64_t> started_at_;
};

}  // namespace securecam
