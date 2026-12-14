#include "esp32/pwm_buzzer.h"

#include <driver/gpio.h>
#include <driver/ledc.h>
#include <esp_rom_gpio.h>
#include <soc/gpio_sig_map.h>

namespace securecam::esp32 {
namespace {

constexpr gpio_num_t buzzer_pin = GPIO_NUM_14;
constexpr std::uint32_t pwm_hz = 2000;
constexpr ledc_mode_t pwm_mode = LEDC_LOW_SPEED_MODE;
// Leave timer 0 and channel 0 for the camera XCLK configuration.
constexpr ledc_timer_t pwm_timer = LEDC_TIMER_1;
constexpr ledc_channel_t pwm_channel = LEDC_CHANNEL_1;
constexpr ledc_timer_bit_t pwm_resolution = LEDC_TIMER_8_BIT;
constexpr std::uint32_t high_duty = 1U << pwm_resolution;

}  // namespace

bool PwmBuzzer::begin() noexcept {
    gpio_config_t gpio{};
    gpio.pin_bit_mask = 1ULL << buzzer_pin;
    gpio.mode = GPIO_MODE_OUTPUT;
    gpio.pull_up_en = GPIO_PULLUP_DISABLE;
    gpio.pull_down_en = GPIO_PULLDOWN_DISABLE;
    gpio.intr_type = GPIO_INTR_DISABLE;
    if (gpio_set_level(buzzer_pin, 1) != ESP_OK || gpio_config(&gpio) != ESP_OK) {
        fail_off();
        return false;
    }

    ledc_timer_config_t timer{};
    timer.speed_mode = pwm_mode;
    timer.duty_resolution = pwm_resolution;
    timer.timer_num = pwm_timer;
    timer.freq_hz = pwm_hz;
    timer.clk_cfg = LEDC_AUTO_CLK;
    if (ledc_timer_config(&timer) != ESP_OK || ledc_get_freq(pwm_mode, pwm_timer) != pwm_hz) {
        fail_off();
        return false;
    }

    ledc_channel_config_t channel{};
    channel.gpio_num = buzzer_pin;
    channel.speed_mode = pwm_mode;
    channel.channel = pwm_channel;
    channel.timer_sel = pwm_timer;
    channel.duty = high_duty;
    if (ledc_channel_config(&channel) != ESP_OK || ledc_stop(pwm_mode, pwm_channel, 1) != ESP_OK) {
        fail_off();
        return false;
    }
    ready_.store(true);
    return true;
}

void PwmBuzzer::set_active(bool active) noexcept {
    if (active) {
        apply_duty(high_duty / 2);
    } else if (ready() && ledc_stop(pwm_mode, pwm_channel, 1) != ESP_OK) {
        fail_off();
    }
}

bool PwmBuzzer::set_steady_for_test() noexcept {
    return apply_duty(0);
}

bool PwmBuzzer::apply_duty(std::uint32_t duty) noexcept {
    if (!ready()) return false;
    // DeviceIo serializes production calls. The diagnostic has a single caller.
    if (ledc_set_duty(pwm_mode, pwm_channel, duty) != ESP_OK ||
        ledc_update_duty(pwm_mode, pwm_channel) != ESP_OK) {
        fail_off();
        return false;
    }
    return true;
}

void PwmBuzzer::fail_off() noexcept {
    gpio_set_level(buzzer_pin, 1);
    esp_rom_gpio_connect_out_signal(buzzer_pin, SIG_GPIO_OUT_IDX, false, false);
    gpio_set_direction(buzzer_pin, GPIO_MODE_OUTPUT);
    ready_.store(false);
}

}  // namespace securecam::esp32
