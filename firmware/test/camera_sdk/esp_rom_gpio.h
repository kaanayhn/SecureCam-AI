#pragma once

#include <cstdint>

void esp_rom_gpio_connect_out_signal(std::uint32_t pin, std::uint32_t signal, bool invert, bool enable_invert);
