#pragma once

#include <cstdint>

namespace securecam {

struct DeviceConfig {
    static constexpr std::uint32_t heartbeat_timeout_ms = 15000;
    static constexpr std::uint32_t alarm_duration_ms = 5000;
    static constexpr std::uint32_t pir_warmup_ms = 10000;
    static constexpr std::uint32_t pir_cooldown_ms = 30000;
};

}  // namespace securecam
