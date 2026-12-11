#pragma once

#include <cstdint>
#include <optional>

#include "core/clock.h"

namespace securecam {

enum class WifiLink { Disconnected, Connecting, Connected };

class WifiReconnect {
public:
    static constexpr std::uint32_t retry_interval_ms = 5000;

    explicit WifiReconnect(std::uint32_t boot_ms) : clock_(boot_ms) {}

    // True asks the adapter to start one bounded, non-blocking attempt.
    bool should_attempt(WifiLink link, std::uint32_t now_ms) {
        clock_.update(now_ms);
        const auto now = clock_.uptime_ms();
        if (link != WifiLink::Disconnected || (last_attempt_ && now - *last_attempt_ < retry_interval_ms)) {
            return false;
        }
        last_attempt_ = now;
        return true;
    }

private:
    Clock clock_;
    std::optional<std::uint64_t> last_attempt_;
};

}  // namespace securecam
