#include <driver/gpio.h>
#include <driver/ledc.h>
#include <esp_rom_gpio.h>
#include <soc/gpio_sig_map.h>

#include "esp32/pwm_buzzer.h"
#include "integration/disabled_peripherals.h"
#include "native_tests.h"

namespace {

using namespace securecam;
using securecam::esp32::PwmBuzzer;

struct FakeOutput {
    bool gpio_high = false;
    bool high_before_output = false;
    bool pwm_routed = false;
    bool pwm_running = false;
    bool timer_failure = false;
    bool update_failure = false;
    bool stop_failure = false;
    int timer = -1;
    int channel = -1;
    std::uint32_t frequency = 0;
    std::uint32_t pending_duty = 0;
    std::uint32_t duty = 0;
    std::uint32_t idle_level = 0;
    std::uint32_t now = 0;

    bool idle_high() const { return pwm_routed ? !pwm_running && idle_level == 1 : gpio_high; }
} fake;

std::uint32_t ticks() { return fake.now; }

std::optional<ArmSessionId> new_session() {
    static std::uint8_t next = 0;
    ArmSessionId id{};
    id[6] = 0x40;
    id[8] = 0x80;
    id[15] = ++next;
    return id;
}

void production_pwm_follows_alarm_deadline_silence_and_disarm() {
    fake = {};
    PwmBuzzer buzzer;
    CHECK(buzzer.begin());
    CHECK(fake.high_before_output && fake.idle_high());
    CHECK(fake.frequency == 2000 && fake.timer == LEDC_TIMER_1 && fake.channel == LEDC_CHANNEL_1);
    DisabledPir pir;
    DeviceIo device(ticks, new_session, pir, buzzer);
    device.heartbeat();
    auto arm = device.control({Action::Arm});
    CHECK(arm.result == ControlResult::Applied && fake.idle_high());
    auto trigger = [&](std::string_view event) {
        CHECK(device.control({Action::TriggerAlarm, event, arm.status.arm_session_id}).result == ControlResult::Applied);
        CHECK(fake.pwm_running && fake.duty == 128);
    };
    trigger("expiry");
    fake.now = 4999;
    CHECK(device.status().alarm_active && fake.pwm_running);
    fake.now = 5000;
    CHECK(!device.poll() && !device.status().alarm_active && fake.idle_high());
    trigger("silence");
    CHECK(device.control({Action::Silence}).status.armed && fake.idle_high());
    trigger("disarm");
    CHECK(!device.control({Action::Disarm}).status.armed && fake.idle_high());
}

void ledc_errors_leave_gpio_high_and_disable_the_adapter() {
    for (unsigned stage = 0; stage != 3; ++stage) {
        fake = {};
        PwmBuzzer buzzer;
        fake.timer_failure = stage == 0;
        CHECK(buzzer.begin() == (stage != 0));
        if (stage == 1) {
            fake.update_failure = true;
            buzzer.set_active(true);
        } else if (stage == 2) {
            buzzer.set_active(true);
            CHECK(fake.pwm_running);
            fake.stop_failure = true;
            buzzer.set_active(false);
        }
        CHECK(!buzzer.ready() && !fake.pwm_routed && fake.idle_high());
        buzzer.set_active(true);
        CHECK(!fake.pwm_running && fake.idle_high());
    }
}

}  // namespace

esp_err_t gpio_config(const gpio_config_t* config) {
    fake.high_before_output = fake.gpio_high && config->pin_bit_mask == (1ULL << GPIO_NUM_14) &&
                              config->mode == GPIO_MODE_OUTPUT;
    return ESP_OK;
}
esp_err_t gpio_set_level(gpio_num_t pin, std::uint32_t level) {
    if (pin != GPIO_NUM_14) return ESP_FAIL;
    fake.gpio_high = level == 1;
    return ESP_OK;
}
esp_err_t gpio_set_direction(gpio_num_t pin, gpio_mode_t mode) {
    return pin == GPIO_NUM_14 && mode == GPIO_MODE_OUTPUT ? ESP_OK : ESP_FAIL;
}
void esp_rom_gpio_connect_out_signal(std::uint32_t pin, std::uint32_t signal, bool invert, bool enable_invert) {
    if (pin == GPIO_NUM_14 && signal == SIG_GPIO_OUT_IDX && !invert && !enable_invert) {
        fake.pwm_routed = false;
        fake.pwm_running = false;
    }
}
esp_err_t ledc_timer_config(const ledc_timer_config_t* config) {
    fake.timer = config->timer_num;
    fake.frequency = config->freq_hz;
    return fake.timer_failure || config->duty_resolution != LEDC_TIMER_8_BIT ? ESP_FAIL : ESP_OK;
}
std::uint32_t ledc_get_freq(ledc_mode_t, ledc_timer_t) { return fake.frequency; }
esp_err_t ledc_channel_config(const ledc_channel_config_t* config) {
    if (config->gpio_num != GPIO_NUM_14 || config->timer_sel != fake.timer || config->duty != 256) return ESP_FAIL;
    fake.channel = config->channel;
    fake.pwm_routed = true;
    return ESP_OK;
}
esp_err_t ledc_stop(ledc_mode_t, ledc_channel_t channel, std::uint32_t idle_level) {
    if (fake.stop_failure || fake.channel != channel) return ESP_FAIL;
    fake.idle_level = idle_level;
    fake.pwm_running = false;
    return ESP_OK;
}
esp_err_t ledc_set_duty(ledc_mode_t, ledc_channel_t channel, std::uint32_t duty) {
    if (fake.channel != channel) return ESP_FAIL;
    fake.pending_duty = duty;
    return ESP_OK;
}
esp_err_t ledc_update_duty(ledc_mode_t, ledc_channel_t channel) {
    if (fake.update_failure || fake.channel != channel) return ESP_FAIL;
    fake.duty = fake.pending_duty;
    fake.pwm_running = true;
    return ESP_OK;
}

TestTotals run_buzzer_adapter_cases() {
    return run_cases({
        {"production_pwm_follows_alarm_deadline_silence_and_disarm", production_pwm_follows_alarm_deadline_silence_and_disarm},
        {"ledc_errors_leave_gpio_high_and_disable_the_adapter", ledc_errors_leave_gpio_high_and_disable_the_adapter},
    });
}
