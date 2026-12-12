#include <Arduino.h>
#include <WiFi.h>
#include <driver/gpio.h>
#include <esp_camera.h>
#include <esp_http_server.h>
#include <esp_memory_utils.h>
#include <esp_netif.h>
#include <esp_psram.h>
#include <esp_rom_crc.h>
#include <esp_system.h>
#include <esp_timer.h>
#include <lwip/sockets.h>
#include <net/if.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <cstdio>
#include <cstring>
#include <string_view>

#if defined(SECURECAM_HTTP_LOCAL_WIFI)
extern const char localWifiStart[] asm("_binary__pio_sc0063f_private_sc0063f_wifi_bin_start");
extern const char localWifiEnd[] asm("_binary__pio_sc0063f_private_sc0063f_wifi_bin_end");
#elif __has_include("secrets.h")
#include "secrets.h"
#else
#include "secrets.example.h"
#endif

namespace {
// Same experimental KSTK-1351 candidate as the SC-006.3-C diagnostic.
constexpr camera_config_t kCameraConfig{
    .pin_pwdn = -1, .pin_reset = -1, .pin_xclk = GPIO_NUM_15,
    .pin_sccb_sda = GPIO_NUM_4, .pin_sccb_scl = GPIO_NUM_5,
    .pin_d7 = GPIO_NUM_16, .pin_d6 = GPIO_NUM_17, .pin_d5 = GPIO_NUM_18, .pin_d4 = GPIO_NUM_12,
    .pin_d3 = GPIO_NUM_10, .pin_d2 = GPIO_NUM_8, .pin_d1 = GPIO_NUM_9, .pin_d0 = GPIO_NUM_11,
    .pin_vsync = GPIO_NUM_6, .pin_href = GPIO_NUM_7, .pin_pclk = GPIO_NUM_13,
    .xclk_freq_hz = 20000000, .ledc_timer = LEDC_TIMER_0, .ledc_channel = LEDC_CHANNEL_0,
    .pixel_format = PIXFORMAT_JPEG, .frame_size = FRAMESIZE_VGA, .jpeg_quality = 12,
    .fb_count = 1, .fb_location = CAMERA_FB_IN_PSRAM, .grab_mode = CAMERA_GRAB_WHEN_EMPTY,
    .sccb_i2c_port = 0, .jpeg_buffer_size = 0,
};
constexpr size_t kMaxJpegBytes = 512 * 1024;
constexpr uint32_t kWifiTimeoutMs = 15000;
constexpr uint16_t kHttpPort = 80;

httpd_handle_t server = nullptr;
esp_netif_t* station = nullptr;
ifreq stationInterface{};
// Keep the configured path linked even in a verification build with empty example values.
#if !defined(SECURECAM_HTTP_LOCAL_WIFI)
const char* volatile configuredSsid = securecam::secrets::WIFI_SSID;
const char* volatile configuredKey = securecam::secrets::DEVICE_API_KEY;
#endif
std::string_view deviceKey;
bool serving = false;
std::atomic<unsigned> wifiDisconnectReason{0};
std::atomic<bool> wifiAssociated{false};

struct NetworkConfig {
    const char* ssid;
    const char* password;
    std::string_view key;
};

NetworkConfig networkConfig() {
#if defined(SECURECAM_HTTP_LOCAL_WIFI)
    const auto bytes = reinterpret_cast<uintptr_t>(localWifiEnd) - reinterpret_cast<uintptr_t>(localWifiStart);
    if (bytes < 5 || bytes > 355 || localWifiStart[bytes - 1] != '\0') {
        return {"", "", {}};
    }
    const std::string_view fields(localWifiStart, bytes - 1);
    const size_t first = fields.find('\0');
    if (first == std::string_view::npos || first == 0 || first > 32) {
        return {"", "", {}};
    }
    const size_t second = fields.find('\0', first + 1);
    if (second == std::string_view::npos || second - first > 65) {
        return {"", "", {}};
    }
    return {fields.data(), fields.data() + first + 1, fields.substr(second + 1)};
#else
    return {configuredSsid, securecam::secrets::WIFI_PASSWORD, configuredKey};
#endif
}

// The HTTP server invokes all three synchronous handlers on one task.
struct SnapshotStats {
    unsigned attempts = 0;
    unsigned acquired = 0;
    unsigned returned = 0;
    unsigned sent = 0;
    unsigned failed = 0;
    size_t jpegBytes = 0;
    int64_t captureUs = 0;
    int64_t sendUs = 0;
} stats;

bool privateAddress(uint32_t address) {
    const uint32_t ip = ntohl(address);
    return (ip & 0xff000000u) == 0x0a000000u || (ip & 0xfff00000u) == 0xac100000u ||
           (ip & 0xffff0000u) == 0xc0a80000u;
}

esp_err_t allowLocalClient(httpd_handle_t, int socket) {
    sockaddr_storage peer{};
    socklen_t length = sizeof(peer);
    esp_netif_ip_info_t local{};
    if (getpeername(socket, reinterpret_cast<sockaddr*>(&peer), &length) != 0 ||
        esp_netif_get_ip_info(station, &local) != ESP_OK ||
        local.netmask.addr == 0 || !privateAddress(local.ip.addr)) {
        return ESP_FAIL;
    }
    uint32_t address = 0;
    if (peer.ss_family == AF_INET) {
        address = reinterpret_cast<const sockaddr_in*>(&peer)->sin_addr.s_addr;
#if CONFIG_LWIP_IPV6
    } else if (peer.ss_family == AF_INET6) {
        const auto& ipv6 = reinterpret_cast<const sockaddr_in6*>(&peer)->sin6_addr;
        if (IN6_IS_ADDR_V4MAPPED(&ipv6)) {
            std::memcpy(&address, ipv6.s6_addr + 12, sizeof(address));
        }
#endif
    }
    return privateAddress(address) && (address & local.netmask.addr) == (local.ip.addr & local.netmask.addr)
               ? ESP_OK : ESP_FAIL;
}

bool authorized(httpd_req_t* request) {
    // Same X-Device-Key and accumulated byte comparison as DeviceApi.
    std::array<char, 257> header{};
    const size_t size = httpd_req_get_hdr_value_len(request, "X-Device-Key");
    const bool present = size > 0 && size < header.size() &&
                         httpd_req_get_hdr_value_str(request, "X-Device-Key", header.data(), header.size()) == ESP_OK;
    const size_t length = present ? size : 0;
    volatile size_t mismatch = deviceKey.size() ^ length;
    for (size_t index = 0; index < deviceKey.size(); ++index) {
        const auto byte = index < length ? static_cast<unsigned char>(header[index]) : 0u;
        mismatch = mismatch | (static_cast<unsigned char>(deviceKey[index]) ^ byte);
    }
    return !deviceKey.empty() && mismatch == 0;
}

esp_err_t json(httpd_req_t* request, const char* status, const char* body) {
    if (httpd_resp_set_status(request, status) != ESP_OK ||
        httpd_resp_set_type(request, "application/json") != ESP_OK ||
        httpd_resp_set_hdr(request, "Cache-Control", "no-store") != ESP_OK) {
        return ESP_FAIL;
    }
    return httpd_resp_sendstr(request, body);
}

esp_err_t health(httpd_req_t* request) {
    return json(request, "200 OK", R"({"ok":true,"camera_ok":true})");
}

esp_err_t status(httpd_req_t* request) {
    char body[480];
    const int size = std::snprintf(body, sizeof(body),
        "{\"camera_pid\":%u,\"reset_reason\":%u,\"uptime_ms\":%llu,\"heap_free\":%lu,\"psram_free\":%lu,\"rssi_dbm\":%ld,"
        "\"attempts\":%u,\"acquired\":%u,\"returned\":%u,\"sent\":%u,\"failed\":%u,"
        "\"last_jpeg_bytes\":%zu,\"last_capture_us\":%lld,\"last_send_us\":%lld}",
        static_cast<unsigned>(OV3660_PID), static_cast<unsigned>(esp_reset_reason()),
        static_cast<unsigned long long>(esp_timer_get_time() / 1000),
        static_cast<unsigned long>(ESP.getFreeHeap()), static_cast<unsigned long>(ESP.getFreePsram()),
        static_cast<long>(WiFi.RSSI()),
        stats.attempts, stats.acquired, stats.returned, stats.sent, stats.failed, stats.jpegBytes,
        static_cast<long long>(stats.captureUs), static_cast<long long>(stats.sendUs));
    if (size <= 0 || static_cast<size_t>(size) >= sizeof(body)) {
        return ESP_FAIL;
    }
    return json(request, "200 OK", body);
}

esp_err_t snapshot(httpd_req_t* request) {
    ++stats.attempts;
    stats.jpegBytes = 0;
    stats.sendUs = 0;
    const int64_t started = esp_timer_get_time();
    camera_fb_t* frame = esp_camera_fb_get();
    stats.captureUs = esp_timer_get_time() - started;
    if (frame == nullptr) {
        ++stats.failed;
        return json(request, "503 Service Unavailable", R"({"error":"Camera capture failed"})");
    }
    ++stats.acquired;
    const bool valid = frame->buf != nullptr && esp_ptr_external_ram(frame->buf) &&
                       frame->format == PIXFORMAT_JPEG && frame->width == 640 && frame->height == 480 &&
                       frame->len >= 4 && frame->len <= kMaxJpegBytes &&
                       frame->buf[0] == 0xff && frame->buf[1] == 0xd8 &&
                       frame->buf[frame->len - 2] == 0xff && frame->buf[frame->len - 1] == 0xd9;
    esp_err_t result = ESP_FAIL;
    if (valid) {
        stats.jpegBytes = frame->len;
        char captureId[16], captureUs[24], crc[9];
        std::snprintf(captureId, sizeof(captureId), "%u", stats.attempts);
        std::snprintf(captureUs, sizeof(captureUs), "%lld", static_cast<long long>(stats.captureUs));
        std::snprintf(crc, sizeof(crc), "%08lX", static_cast<unsigned long>(esp_rom_crc32_le(0, frame->buf, frame->len)));
        if (httpd_resp_set_type(request, "image/jpeg") == ESP_OK &&
            httpd_resp_set_hdr(request, "Cache-Control", "no-store") == ESP_OK &&
            httpd_resp_set_hdr(request, "X-Capture-Id", captureId) == ESP_OK &&
            httpd_resp_set_hdr(request, "X-Capture-Us", captureUs) == ESP_OK &&
            httpd_resp_set_hdr(request, "X-JPEG-CRC32", crc) == ESP_OK) {
            const int64_t sendStarted = esp_timer_get_time();
            result = httpd_resp_send(request, reinterpret_cast<const char*>(frame->buf), frame->len);
            stats.sendUs = esp_timer_get_time() - sendStarted;
        }
    }
    esp_camera_fb_return(frame);
    ++stats.returned;
    if (result == ESP_OK) {
        ++stats.sent;
    } else {
        ++stats.failed;
    }
    if (!valid) {
        return json(request, "503 Service Unavailable", R"({"error":"Invalid camera JPEG"})");
    }
    return result;
}

template<esp_err_t (*Handler)(httpd_req_t*)>
esp_err_t protectedRoute(httpd_req_t* request) {
    if (!authorized(request)) {
        json(request, "401 Unauthorized", R"({"error":"Missing or invalid device key"})");
        return ESP_FAIL;
    }
    if (request->content_len != 0 || httpd_req_get_hdr_value_len(request, "Transfer-Encoding")) {
        json(request, "400 Bad Request", R"({"error":"GET request bodies are unsupported"})");
        return ESP_FAIL;
    }
    return Handler(request);
}

bool startServer() {
    httpd_config_t config = HTTPD_DEFAULT_CONFIG();
    config.server_port = kHttpPort;
    config.if_name = &stationInterface;
    config.open_fn = allowLocalClient;
    config.stack_size = 8192;
    config.max_uri_handlers = 3;
    config.max_open_sockets = 3;
    config.recv_wait_timeout = 2;
    config.send_wait_timeout = 2;
    config.lru_purge_enable = true;
    if (httpd_start(&server, &config) != ESP_OK) {
        return false;
    }
    const httpd_uri_t routes[] = {
        {.uri = "/health", .method = HTTP_GET, .handler = protectedRoute<health>, .user_ctx = nullptr},
        {.uri = "/status", .method = HTTP_GET, .handler = protectedRoute<status>, .user_ctx = nullptr},
        {.uri = "/snapshot", .method = HTTP_GET, .handler = protectedRoute<snapshot>, .user_ctx = nullptr},
    };
    for (const auto& route : routes) {
        if (httpd_register_uri_handler(server, &route) != ESP_OK) {
            return false;
        }
    }
    return true;
}

void releaseCameraOutputs() {
    for (gpio_num_t pin : {GPIO_NUM_15, GPIO_NUM_4, GPIO_NUM_5}) {
        gpio_reset_pin(pin);
        gpio_set_pull_mode(pin, GPIO_FLOATING);
    }
}

void shutdown() {
    serving = false;
    WiFi.mode(WIFI_OFF);
    if (server != nullptr && httpd_stop(server) != ESP_OK) {
        Serial.println("HTTP_DIAG error=server_stop");
        return;
    }
    server = nullptr;
    esp_camera_deinit();
    releaseCameraOutputs();
}
}  // namespace

void setup() {
    Serial.begin(115200);  // Arduino HWCDC owns USB. Binary frames use HTTP only.
    const auto reset = esp_reset_reason();
    Serial.printf("HTTP_DIAG reset_reason=%u\n", static_cast<unsigned>(reset));
    if (reset == ESP_RST_BROWNOUT || reset == ESP_RST_PANIC || reset == ESP_RST_INT_WDT ||
        reset == ESP_RST_TASK_WDT || reset == ESP_RST_WDT || reset == ESP_RST_PWR_GLITCH ||
        reset == ESP_RST_CPU_LOCKUP) {
        Serial.println("HTTP_DIAG error=previous_reset");
        return;
    }
    if (!psramFound() || esp_psram_get_size() != 8 * 1024 * 1024) {
        Serial.println("HTTP_DIAG error=psram");
        return;
    }
    const auto network = networkConfig();
    deviceKey = network.key;
    if (network.ssid[0] == '\0' || deviceKey.empty() || deviceKey.size() > 256 ||
        !std::all_of(deviceKey.begin(), deviceKey.end(), [](unsigned char c) { return c >= 33 && c <= 126; })) {
        Serial.println("HTTP_DIAG error=missing_or_invalid_local_configuration");
        return;
    }
    WiFi.persistent(false);
    WiFi.onEvent([](arduino_event_id_t, arduino_event_info_t info) {
        wifiDisconnectReason.store(info.wifi_sta_disconnected.reason, std::memory_order_relaxed);
    }, ARDUINO_EVENT_WIFI_STA_DISCONNECTED);
    WiFi.onEvent([](arduino_event_id_t) {
        wifiAssociated.store(true, std::memory_order_relaxed);
    }, ARDUINO_EVENT_WIFI_STA_CONNECTED);
    WiFi.mode(WIFI_STA);
    WiFi.setAutoReconnect(false);
    WiFi.begin(network.ssid, network.password);
    const uint32_t started = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - started < kWifiTimeoutMs) {
        delay(50);
    }
    if (WiFi.status() != WL_CONNECTED) {
        Serial.printf("HTTP_DIAG error=wifi_timeout status=%u associated=%u disconnect_reason=%u\n",
                      static_cast<unsigned>(WiFi.status()),
                      static_cast<unsigned>(wifiAssociated.load(std::memory_order_relaxed)),
                      wifiDisconnectReason.load(std::memory_order_relaxed));
        WiFi.mode(WIFI_OFF);
        return;
    }
    station = WiFi.STA.netif();
    esp_netif_ip_info_t local{};
    if (station == nullptr || esp_netif_get_ip_info(station, &local) != ESP_OK) {
        Serial.println("HTTP_DIAG error=wifi_netif_unavailable");
        WiFi.mode(WIFI_OFF);
        return;
    }
    if (local.netmask.addr == 0 || !privateAddress(local.ip.addr)) {
        Serial.printf("HTTP_DIAG error=wifi_ip_policy ip=" IPSTR "\n", IP2STR(&local.ip));
        WiFi.mode(WIFI_OFF);
        return;
    }
    if (esp_netif_get_netif_impl_name(station, stationInterface.ifr_name) != ESP_OK) {
        Serial.println("HTTP_DIAG error=wifi_interface_name");
        WiFi.mode(WIFI_OFF);
        return;
    }
    Serial.printf("HTTP_DIAG wifi_ok ip=" IPSTR " rssi_dbm=%ld channel=%ld\n",
                  IP2STR(&local.ip), static_cast<long>(WiFi.RSSI()), static_cast<long>(WiFi.channel()));
    const esp_err_t result = esp_camera_init(&kCameraConfig);
    if (result != ESP_OK) {
        releaseCameraOutputs();
        WiFi.mode(WIFI_OFF);
        Serial.printf("HTTP_DIAG error=camera_init code=0x%X\n", static_cast<unsigned>(result));
        return;
    }
    const sensor_t* sensor = esp_camera_sensor_get();
    if (sensor == nullptr || sensor->id.PID != OV3660_PID) {
        shutdown();
        Serial.println("HTTP_DIAG error=unexpected_sensor");
        return;
    }
    Serial.printf("HTTP_DIAG camera_ok OV3660 pid=0x3660 heap_free=%lu psram_free=%lu\n",
                  static_cast<unsigned long>(ESP.getFreeHeap()), static_cast<unsigned long>(ESP.getFreePsram()));
    if (!startServer()) {
        shutdown();
        Serial.println("HTTP_DIAG error=http_start");
        return;
    }
    serving = true;
    Serial.printf("HTTP_DIAG ready OV3660 pid=0x3660 ip=" IPSTR "\n", IP2STR(&local.ip));
}

void loop() {
    if (serving && WiFi.status() != WL_CONNECTED) {
        shutdown();
        Serial.println("HTTP_DIAG error=wifi_disconnected");
    }
    delay(100);
}
