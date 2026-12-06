#pragma once

#include <cstdint>

namespace securecam {

class Clock {
public:
    explicit Clock(std::uint32_t boot_ms) : previous_ms_(boot_ms) {}

    void update(std::uint32_t now_ms) {
        // The unsigned delta also covers one wrap between successive samples.
        uptime_ms_ += static_cast<std::uint32_t>(now_ms - previous_ms_);
        previous_ms_ = now_ms;
    }

    std::uint64_t uptime_ms() const { return uptime_ms_; }

private:
    std::uint32_t previous_ms_;
    std::uint64_t uptime_ms_ = 0;
};

}  // namespace securecam
