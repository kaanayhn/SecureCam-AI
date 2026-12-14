#include <Arduino.h>

#include <array>
#include <cstdint>
#include <string_view>

#include "esp32/pwm_buzzer.h"

namespace {

constexpr std::uint32_t pulse_ms = 1000;
constexpr unsigned serial_read_budget = 32;

enum class Output { idle, steady, pwm };

securecam::esp32::PwmBuzzer buzzer;
Output output = Output::idle;
std::uint32_t pulse_started = 0;
std::array<char, 7> command{};
std::size_t command_size = 0;
bool overflow = false;

void stop_buzzer(const char* message) {
    buzzer.set_active(false);
    output = Output::idle;
    Serial.println(buzzer.ready() ? message : "PWM_ERROR");
}

void process_command(std::string_view line) {
    if (line == "STOP") {
        stop_buzzer("STOPPED");
    } else if (output == Output::idle && (line == "TEST" || line == "PWMTEST")) {
        const bool use_pwm = line == "PWMTEST";
        if (use_pwm) {
            buzzer.set_active(true);
        } else {
            buzzer.set_steady_for_test();
        }
        if (!buzzer.ready()) {
            Serial.println("PWM_ERROR");
            return;
        }
        pulse_started = millis();
        output = use_pwm ? Output::pwm : Output::steady;
    }
}

}  // namespace

void setup() {
    const bool ready = buzzer.begin();
    Serial.begin(115200);
    Serial.println(ready ? "READY GPIO14 ACTIVE_LOW: TEST, PWMTEST, STOP" : "PWM_INIT_ERROR");
}

void loop() {
    if (buzzer.ready()) {
        if (output != Output::idle && static_cast<std::uint32_t>(millis() - pulse_started) >= pulse_ms) {
            stop_buzzer(output == Output::pwm ? "PWM_DONE" : "DONE");
        }

        for (unsigned read = 0; buzzer.ready() && read < serial_read_budget && Serial.available() > 0; ++read) {
            const int byte = Serial.read();
            if (byte < 0) break;
            if (byte == '\r' || byte == '\n') {
                if (!overflow && command_size > 0) {
                    process_command({command.data(), command_size});
                }
                command_size = 0;
                overflow = false;
            } else if (command_size < command.size()) {
                command[command_size++] = static_cast<char>(byte);
            } else {
                overflow = true;
            }
        }
    }
    delay(1);
}
