#include <Arduino.h>
#include <esp_timer.h>

namespace {
constexpr uint8_t kPirPin = 1;
#if defined(SECURECAM_PIR_DIAGNOSTICS_PULLDOWN)
constexpr uint8_t kPirInputMode = INPUT_PULLDOWN;
#else
constexpr uint8_t kPirInputMode = INPUT;
#endif
constexpr uint32_t kSerialBaud = 115200;
constexpr int64_t kStabilizationMs = 60'000;
constexpr int64_t kStatusIntervalMs = 5'000;
constexpr uint32_t kSampleIntervalMs = 10;

int64_t startMs = 0;
int64_t lastStatusMs = 0;
uint32_t motionCount = 0;
bool stabilized = false;
bool previousHigh = false;

int64_t uptimeMs() {
    return esp_timer_get_time() / 1000;
}

void report(const char* event, int64_t nowMs) {
    Serial.printf("PIR_DIAG event=%s uptime_ms=%lld phase=%s gpio=%u level=%s motion_count=%lu\n",
                  event, static_cast<long long>(nowMs), stabilized ? "ready" : "stabilizing",
                  static_cast<unsigned>(kPirPin), previousHigh ? "HIGH" : "LOW",
                  static_cast<unsigned long>(motionCount));
}
}  // namespace

void setup() {
    pinMode(kPirPin, kPirInputMode);
    Serial.begin(kSerialBaud);
    startMs = uptimeMs();
    lastStatusMs = startMs;
    previousHigh = digitalRead(kPirPin) == HIGH;
    report("start", startMs);
    if constexpr (kPirInputMode == INPUT_PULLDOWN) {
        Serial.printf("PIR_CONFIG gpio=%u mode=INPUT_PULLDOWN\n", static_cast<unsigned>(kPirPin));
    }
}

void loop() {
    const int64_t nowMs = uptimeMs();
    const bool high = digitalRead(kPirPin) == HIGH;

    // The sample at the end of stabilization also establishes a baseline.
    if (high != previousHigh) {
        previousHigh = high;
        if (stabilized && high) {
            ++motionCount;
        }
        report("edge", nowMs);
    }

    if (!stabilized && nowMs - startMs >= kStabilizationMs) {
        stabilized = true;
        lastStatusMs = nowMs;
        report("ready", nowMs);
    } else if (nowMs - lastStatusMs >= kStatusIntervalMs) {
        lastStatusMs = nowMs;
        report("status", nowMs);
    }

    delay(kSampleIntervalMs);
}
