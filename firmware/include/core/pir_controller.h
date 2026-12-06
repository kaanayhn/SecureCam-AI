#pragma once

#include <cstdint>
#include <optional>

#include "core/device_config.h"

namespace securecam {

class PirController {
public:
    bool sample(bool high, bool can_start_alarm, std::uint64_t uptime_ms) {
        // Update the level even while disarmed, blocked by a timer, or in AI_ACTIVE.
        const bool rising = high && !high_;
        high_ = high;
        if (!rising || !can_start_alarm || uptime_ms < DeviceConfig::pir_warmup_ms ||
            (last_alarm_at_ && uptime_ms - *last_alarm_at_ < DeviceConfig::pir_cooldown_ms)) {
            return false;
        }
        last_alarm_at_ = uptime_ms;
        return true;
    }

    bool high() const { return high_; }

private:
    bool high_ = false;
    std::optional<std::uint64_t> last_alarm_at_;
};

}  // namespace securecam
