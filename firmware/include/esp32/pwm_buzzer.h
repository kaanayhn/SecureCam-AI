#pragma once

#include <atomic>

#include "integration/device_io.h"

namespace securecam::esp32 {

class PwmBuzzer final : public BuzzerOutput {
public:
    bool begin() noexcept;
    bool ready() const noexcept { return ready_.load(); }
    void set_active(bool active) noexcept override;
    bool set_steady_for_test() noexcept;

private:
    bool apply_duty(std::uint32_t duty) noexcept;
    void fail_off() noexcept;

    std::atomic<bool> ready_{false};
};

}  // namespace securecam::esp32
