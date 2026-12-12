#include <Arduino.h>
#include <esp_heap_caps.h>
#include <esp_psram.h>
#include <esp_timer.h>

namespace {
constexpr size_t kTestBytes = 128 * 1024;
const char* psramTestResult = "SKIPPED";

const char* testPsram() {
    if (!psramFound()) {
        return "SKIPPED (PSRAM not initialized)";
    }

    auto* allocation = static_cast<uint32_t*>(
        heap_caps_malloc(kTestBytes, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
    if (allocation == nullptr) {
        return "FAIL (allocation)";
    }

    volatile uint32_t* words = allocation;
    constexpr size_t wordCount = kTestBytes / sizeof(*allocation);
    constexpr uint32_t patterns[] = {0xA5A5A5A5u, 0x5A5A5A5Au};
    bool matches = true;
    for (uint32_t pattern : patterns) {
        for (size_t index = 0; index < wordCount; ++index) {
            words[index] = pattern ^ static_cast<uint32_t>(index);
        }
        for (size_t index = 0; index < wordCount; ++index) {
            if (words[index] != (pattern ^ static_cast<uint32_t>(index))) {
                matches = false;
                break;
            }
        }
        if (!matches) {
            break;
        }
    }

    heap_caps_free(allocation);
    return matches ? "PASS" : "FAIL (readback mismatch)";
}
}  // namespace

void setup() {
    Serial.begin(115200);
    psramTestResult = testPsram();
}

void loop() {
    const auto revision = ESP.getChipRevision();
    Serial.println("SC-006.3-A hardware diagnostics");
    Serial.printf("chip_model=%s\n", ESP.getChipModel());
    Serial.printf("chip_revision=v%u.%u\n", revision / 100u, revision % 100u);
    Serial.printf("cpu_cores=%u\n", static_cast<unsigned>(ESP.getChipCores()));
    Serial.printf("cpu_frequency_mhz=%lu\n", static_cast<unsigned long>(ESP.getCpuFreqMHz()));
    Serial.printf("flash_bytes=%lu\n", static_cast<unsigned long>(ESP.getFlashChipSize()));
    Serial.printf("heap_total_bytes=%lu\n", static_cast<unsigned long>(ESP.getHeapSize()));
    Serial.printf("heap_free_bytes=%lu\n", static_cast<unsigned long>(ESP.getFreeHeap()));
    Serial.printf("psram_initialized=%s\n", psramFound() ? "yes" : "no");
    Serial.printf("psram_total_bytes=%zu\n", esp_psram_get_size());
    Serial.printf("psram_free_bytes=%lu\n", static_cast<unsigned long>(ESP.getFreePsram()));
    Serial.printf("psram_test_bytes=%zu\n", kTestBytes);
    Serial.printf("psram_test=%s\n", psramTestResult);
    Serial.printf("uptime_ms=%llu\n\n", static_cast<unsigned long long>(esp_timer_get_time() / 1000));
    delay(5000);
}
