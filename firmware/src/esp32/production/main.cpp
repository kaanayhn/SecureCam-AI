#include <Arduino.h>
#include <WiFi.h>
#include <esp_netif.h>
#include <esp_psram.h>
#include <esp_system.h>
#include <esp_wifi.h>

#include <algorithm>
#include <charconv>
#include <string_view>

#include "esp32/network.h"
#include "esp32/ov3660_camera.h"
#include "esp32/pwm_buzzer.h"
#include "integration/disabled_peripherals.h"

#if __has_include("secrets.h")
#include "secrets.h"
#else
#include "secrets.example.h"
#endif

#ifndef SECURECAM_CAMERA_ROTATE_180
#define SECURECAM_CAMERA_ROTATE_180 0
#endif
#ifndef SECURECAM_ENABLE_TELEGRAM
#define SECURECAM_ENABLE_TELEGRAM 0
#endif
#ifndef SECURECAM_HAS_BUZZER
#define SECURECAM_HAS_BUZZER 0
#endif

namespace {
using namespace securecam;
using namespace securecam::esp32;

static_assert(SECURECAM_HAS_PIR == 0, "The PIR binding awaits pin verification");
static_assert(SECURECAM_HAS_BUZZER == 0 || SECURECAM_HAS_BUZZER == 1);
static_assert(SECURECAM_CAMERA_ROTATE_180 == 0 || SECURECAM_CAMERA_ROTATE_180 == 1);
constexpr auto orientation = SECURECAM_CAMERA_ROTATE_180 ? CameraOrientation::Rotated180
                                                        : CameraOrientation::Native;

#if SECURECAM_HAS_BUZZER
PwmBuzzer buzzer;
const char* buzzer_status() { return buzzer.ready() ? "ready" : "unavailable"; }
#else
DisabledBuzzer buzzer;
const char* buzzer_status() { return "disabled"; }
#endif

// Keep the real entry path linked when the ignored local header is absent.
const char* volatile wifi_ssid = secrets::WIFI_SSID;
const char* volatile wifi_password = secrets::WIFI_PASSWORD;
const char* volatile device_key = secrets::DEVICE_API_KEY;
#if SECURECAM_ENABLE_TELEGRAM
const char* volatile telegram_token = secrets::TELEGRAM_BOT_TOKEN;
const char* volatile telegram_chat = secrets::TELEGRAM_CHAT_ID;
const char* volatile telegram_user = secrets::TELEGRAM_USER_ID;

std::int64_t private_id(std::string_view value) {
    std::int64_t id = 0;
    const auto end = value.data() + value.size();
    const auto parsed = std::from_chars(value.data(), end, id);
    return parsed.ec == std::errc{} && parsed.ptr == end && id > 0 && id < (std::int64_t{1} << 52) ? id : 0;
}
#endif
DeviceIo* local_device = nullptr;
Ov3660Camera* local_camera = nullptr;
unsigned boot_reason = 0;

bool safe_camera_boot(esp_reset_reason_t reason) {
    switch (reason) {
        case ESP_RST_BROWNOUT:
        case ESP_RST_PANIC:
        case ESP_RST_INT_WDT:
        case ESP_RST_TASK_WDT:
        case ESP_RST_WDT:
        case ESP_RST_PWR_GLITCH:
        case ESP_RST_CPU_LOCKUP:
            return false;
        default:
            return true;
    }
}

}  // namespace

void setup() {
#if SECURECAM_HAS_BUZZER
    buzzer.begin();
#endif
    Serial.begin(115200);
    const auto reset = esp_reset_reason();
    boot_reason = static_cast<unsigned>(reset);
    Serial.printf("SECURECAM reset=%u pir=disabled buzzer=%s\n", static_cast<unsigned>(reset), buzzer_status());
    NetworkConfig config{.wifi_ssid = wifi_ssid, .wifi_password = wifi_password, .device_key = device_key};
#if SECURECAM_ENABLE_TELEGRAM
    config.bot_token = telegram_token;
    config.recipient = {private_id(telegram_chat), private_id(telegram_user)};
    config.enable_telegram = config.recipient.configured() && config.recipient.chat_id == config.recipient.user_id;
#endif
    const std::string_view key(config.device_key);
    if (!*config.wifi_ssid || !*config.wifi_password || key.empty() || key.size() > 256 ||
        !std::all_of(key.begin(), key.end(), [](unsigned char c) { return c >= 33 && c <= 126; })) {
        Serial.println("SECURECAM network=disabled reason=local_configuration");
        return;
    }

    static DisabledPir pir;
    static DeviceIo device(device_ticks_ms, random_arm_session, pir, buzzer);
    static Ov3660Camera camera(device);
    static CameraSnapshots snapshots(camera);
    local_device = &device;
    local_camera = &camera;
    WiFi.onEvent([](arduino_event_id_t, arduino_event_info_t event) {
        Serial.printf("SECURECAM station_ipv4=" IPSTR "\n", IP2STR(&event.got_ip.ip_info.ip));
    }, ARDUINO_EVENT_WIFI_STA_GOT_IP);
    if (!start_network(device, snapshots, config)) {
        Serial.println("SECURECAM network=unavailable");
        return;
    }

    if (!safe_camera_boot(reset)) {
        Serial.println("SECURECAM camera=disabled reason=previous_reset");
        return;
    }
    if (!psramFound() || esp_psram_get_size() != 8 * 1024 * 1024) {
        Serial.println("SECURECAM camera=disabled reason=psram");
        return;
    }
    const auto result = camera.begin(orientation);
    if (result != ESP_OK) {
        Serial.printf("SECURECAM camera=unavailable code=0x%X\n", static_cast<unsigned>(result));
        return;
    }
    Serial.printf("SECURECAM camera=OV3660 pid=0x3660 orientation=%u psram_free=%lu\n",
                  SECURECAM_CAMERA_ROTATE_180 ? 180u : 0u, static_cast<unsigned long>(ESP.getFreePsram()));
}

void loop() {
    if (local_device) {
        poll_local(*local_device);
        static std::uint32_t last_report = 0;
        const auto now = device_ticks_ms();
        if (now - last_report >= 5000) {
            last_report = now;
            const auto state = local_device->status();
            const auto buffers = local_camera->buffer_counts();
            const auto http = snapshot_http_metrics();
            const auto telegram = telegram_metrics();
            int rssi = 0;
            wifi_ps_type_t power_save{};
            const auto rssi_ok = esp_wifi_sta_get_rssi(&rssi) == ESP_OK;
            const auto power_save_ok = esp_wifi_get_ps(&power_save) == ESP_OK;
            Serial.printf("SECURECAM metrics uptime_ms=%llu reset=%u flash_bytes=%lu heap_free=%lu "
                          "psram_bytes=%lu psram_free=%lu camera_pid=0x%X orientation=%u "
                          "acquired=%u returned=%u first_count=%u first_us=%u retry_count=%u retry_us=%u "
                          "http_sends=%u http_errors=%u http_send_us=%u rssi_dbm=%d wifi_ps=%d "
                          "pir=disabled buzzer=%s telegram=%s tg_polls=%u tg_poll_errors=%u "
                          "tg_sent=%u tg_send_errors=%u tg_rejected=%u\n",
                          static_cast<unsigned long long>(state.uptime_ms), boot_reason,
                          static_cast<unsigned long>(ESP.getFlashChipSize()),
                          static_cast<unsigned long>(ESP.getFreeHeap()),
                          static_cast<unsigned long>(ESP.getPsramSize()),
                          static_cast<unsigned long>(ESP.getFreePsram()), state.camera_ok ? 0x3660u : 0u,
                          SECURECAM_CAMERA_ROTATE_180 ? 180u : 0u, buffers.acquired, buffers.returned,
                          buffers.first_count, buffers.first_us, buffers.retry_count, buffers.retry_us,
                          http.sends, http.send_errors, http.send_us, rssi_ok ? rssi : 0,
                          power_save_ok ? static_cast<int>(power_save) : -1,
                          buzzer_status(), telegram.running ? "running" : "disabled", telegram.polls, telegram.poll_errors,
                          telegram.sent, telegram.send_errors, telegram.rejected);
        }
    }
    delay(10);
}
