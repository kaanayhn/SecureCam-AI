#pragma once

#include <esp_err.h>

#include <cstdint>

enum ledc_mode_t { LEDC_LOW_SPEED_MODE };
using ledc_timer_t = int;
using ledc_channel_t = int;
enum ledc_timer_bit_t { LEDC_TIMER_8_BIT = 8 };
inline constexpr ledc_timer_t LEDC_TIMER_1 = 1;
inline constexpr ledc_channel_t LEDC_CHANNEL_1 = 1;
inline constexpr int LEDC_AUTO_CLK = 0;

struct ledc_timer_config_t {
    ledc_mode_t speed_mode;
    ledc_timer_bit_t duty_resolution;
    ledc_timer_t timer_num;
    std::uint32_t freq_hz;
    int clk_cfg;
};

struct ledc_channel_config_t {
    int gpio_num;
    ledc_mode_t speed_mode;
    ledc_channel_t channel;
    ledc_timer_t timer_sel;
    std::uint32_t duty;
};

esp_err_t ledc_timer_config(const ledc_timer_config_t* config);
std::uint32_t ledc_get_freq(ledc_mode_t mode, ledc_timer_t timer);
esp_err_t ledc_channel_config(const ledc_channel_config_t* config);
esp_err_t ledc_stop(ledc_mode_t mode, ledc_channel_t channel, std::uint32_t idle_level);
esp_err_t ledc_set_duty(ledc_mode_t mode, ledc_channel_t channel, std::uint32_t duty);
esp_err_t ledc_update_duty(ledc_mode_t mode, ledc_channel_t channel);
