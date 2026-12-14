#pragma once

#include "integration/device_io.h"

namespace securecam {

class DisabledPir final : public PirInput {
public:
    bool high() noexcept override { return false; }
};

class DisabledBuzzer final : public BuzzerOutput {
public:
    void set_active(bool) noexcept override {}
};

}  // namespace securecam
