#pragma once

#include <esp_err.h>

#include <cstdint>

enum gpio_num_t {
    GPIO_NUM_4 = 4, GPIO_NUM_5, GPIO_NUM_6, GPIO_NUM_7, GPIO_NUM_8, GPIO_NUM_9,
    GPIO_NUM_10, GPIO_NUM_11, GPIO_NUM_12, GPIO_NUM_13, GPIO_NUM_14, GPIO_NUM_15,
    GPIO_NUM_16, GPIO_NUM_17, GPIO_NUM_18,
};
enum gpio_pull_mode_t { GPIO_FLOATING };
enum gpio_mode_t { GPIO_MODE_OUTPUT = 2 };
inline constexpr int GPIO_PULLUP_DISABLE = 0;
inline constexpr int GPIO_PULLDOWN_DISABLE = 0;
inline constexpr int GPIO_INTR_DISABLE = 0;

struct gpio_config_t {
    std::uint64_t pin_bit_mask;
    gpio_mode_t mode;
    int pull_up_en;
    int pull_down_en;
    int intr_type;
};

esp_err_t gpio_config(const gpio_config_t* config);
esp_err_t gpio_set_level(gpio_num_t pin, std::uint32_t level);
esp_err_t gpio_set_direction(gpio_num_t pin, gpio_mode_t mode);
esp_err_t gpio_reset_pin(gpio_num_t pin);
esp_err_t gpio_set_pull_mode(gpio_num_t pin, gpio_pull_mode_t mode);
