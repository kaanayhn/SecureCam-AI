#include <array>
#include <vector>

#include <driver/gpio.h>
#include <esp_camera.h>
#include <esp_memory_utils.h>
#include <esp_timer.h>

#include "esp32/ov3660_camera.h"
#include "integration/device_api.h"
#include "integration/disabled_peripherals.h"
#include "native_tests.h"

namespace {
using namespace securecam;
using namespace securecam::esp32;

struct Acquisition {
    camera_fb_t* frame;
    std::int64_t wait_us = 0;
};

struct Sdk {
    std::int64_t now_us = 1'000'000;
    camera_config_t config{};
    sensor_t sensor{};
    std::vector<Acquisition> input;
    std::vector<camera_fb_t*> returned;
    std::vector<gpio_num_t> reset_pins;
    std::vector<gpio_num_t> floated_pins;
    std::size_t calls = 0;
    esp_err_t init_result = ESP_OK;
    unsigned deinit_calls = 0;
    bool sensor_present = true;
    bool psram = true;
    bool reject_flip = false;
    int mirror_value = -1;
    int flip_value = -1;
};
Sdk sdk;
constexpr std::string_view key = "camera-fixture-key";
std::uint8_t jpeg[] = {0xff, 0xd8, 1, 2, 3, 0xff, 0xd9};
std::uint8_t incomplete[] = {0xff, 0xd8, 0, 0};

std::uint32_t ticks() { return static_cast<std::uint32_t>(sdk.now_us / 1000); }
std::optional<ArmSessionId> session() {
    return ArmSessionId{0x50, 0x28, 0xc7, 0xda, 0x39, 0xa0, 0x42, 0xae,
                        0xb1, 0x6c, 0x3c, 0xdb, 0x28, 0xdf, 0xa9, 0x01};
}
int mirror(sensor_t*, int value) {
    sdk.mirror_value = value;
    return 0;
}
int flip(sensor_t*, int value) {
    sdk.flip_value = value;
    return sdk.reject_flip ? -1 : 0;
}
TickSource reset_sdk() {
    sdk = Sdk{};
    sdk.sensor = {{OV3660_PID}, {true, false}, mirror, flip};
    return ticks;
}

struct Fixture {
    DisabledPir pir;
    DisabledBuzzer buzzer;
    DeviceIo device{reset_sdk(), session, pir, buzzer};
    Ov3660Camera camera{device};
    CameraSnapshots snapshots{camera};
    DeviceApi api{device, snapshots, key};
    camera_fb_t fresh{jpeg, sizeof(jpeg), 640, 480, PIXFORMAT_JPEG, {1, 0}};
    camera_fb_t expired{jpeg, sizeof(jpeg), 640, 480, PIXFORMAT_JPEG, {0, 500'000}};
};

void expected_cleanup_pins() {
    const std::vector<gpio_num_t> expected{GPIO_NUM_15, GPIO_NUM_4, GPIO_NUM_5};
    CHECK(sdk.reset_pins == expected && sdk.floated_pins == expected);
}

void ov3660_uses_approved_wiring_and_borrows_until_http_finishes() {
    Fixture f;
    CHECK(f.camera.begin(CameraOrientation::Native) == ESP_OK);
    const auto& c = sdk.config;
    CHECK(c.pin_pwdn == -1 && c.pin_reset == -1 && c.pin_xclk == 15);
    CHECK(c.pin_sccb_sda == 4 && c.pin_sccb_scl == 5);
    CHECK(c.pin_vsync == 6 && c.pin_href == 7 && c.pin_pclk == 13);
    const std::array<int, 8> pins{c.pin_d0, c.pin_d1, c.pin_d2, c.pin_d3, c.pin_d4, c.pin_d5, c.pin_d6, c.pin_d7};
    CHECK(pins == std::array<int, 8>{11, 9, 8, 10, 12, 18, 17, 16});
    CHECK(c.xclk_freq_hz == 20'000'000 && c.pixel_format == PIXFORMAT_JPEG && c.frame_size == FRAMESIZE_VGA);
    CHECK(c.jpeg_quality == 12 && c.fb_count == 2 && c.fb_location == CAMERA_FB_IN_PSRAM);
    CHECK(c.grab_mode == CAMERA_GRAB_LATEST && sdk.mirror_value == -1 && sdk.flip_value == -1);
    sdk.input = {{&f.fresh}, {&f.fresh}};
    {
        auto response = f.api.snapshot(key);
        CHECK(response.status_code == 200 && response.no_store && response.jpeg);
        CHECK(response.jpeg->data() == f.fresh.buf && response.jpeg->size() == f.fresh.len);
        CHECK(f.api.snapshot(key).status_code == 503 && sdk.calls == 1);
        CHECK(sdk.returned.empty());
        CHECK(f.camera.buffer_counts().acquired == 1 && f.camera.buffer_counts().returned == 0);
        // A discarded HTTP response exercises the same lease destruction as a failed synchronous send.
    }
    CHECK(sdk.returned == std::vector<camera_fb_t*>{&f.fresh});
    ++f.fresh.timestamp.tv_usec;
    ++sdk.now_us;
    CHECK(f.api.snapshot(key).status_code == 200);
    CHECK(sdk.returned == std::vector<camera_fb_t*>{&f.fresh, &f.fresh});
    CHECK(f.camera.buffer_counts().acquired == 2 && f.camera.buffer_counts().returned == 2);
}

void ov3660_bounds_stale_frame_retry() {
    Fixture f;
    CHECK(f.camera.begin(CameraOrientation::Native) == ESP_OK);
    sdk.input = {{&f.expired, 50}, {&f.fresh, 100}, {&f.expired, 100'001}, {&f.fresh}};
    CHECK(f.api.snapshot(key).status_code == 200);
    CHECK(sdk.calls == 2 && sdk.returned == std::vector<camera_fb_t*>{&f.expired, &f.fresh});
    CHECK(f.camera.buffer_counts().acquired == 2 && f.camera.buffer_counts().returned == 2);
    CHECK(f.camera.buffer_counts().first_count == 1 && f.camera.buffer_counts().first_us == 50);
    CHECK(f.camera.buffer_counts().retry_count == 1 && f.camera.buffer_counts().retry_us == 100);
    CHECK(f.api.snapshot(key).status_code == 503);
    CHECK(sdk.calls == 3 && sdk.returned.back() == &f.expired);
    ++f.fresh.timestamp.tv_usec;
    CHECK(f.api.snapshot(key).status_code == 200 && sdk.calls == 4);
}

void ov3660_does_not_serve_the_same_jpeg_capture_twice() {
    Fixture f;
    CHECK(f.camera.begin(CameraOrientation::Native) == ESP_OK);
    sdk.input = {{&f.fresh}, {&f.fresh}, {&f.fresh}};
    CHECK(f.api.snapshot(key).status_code == 200);
    CHECK(f.api.snapshot(key).status_code == 503);
    CHECK(sdk.calls == 3 && sdk.returned.size() == 3);
}

void ov3660_rejects_bad_buffers_and_releases_each_once() {
    Fixture f;
    CHECK(f.camera.begin(CameraOrientation::Native) == ESP_OK);
    auto malformed = f.fresh;
    malformed.buf = incomplete;
    malformed.len = sizeof(incomplete);
    auto wrong_size = f.fresh;
    wrong_size.width = 320;
    auto wrong_format = f.fresh;
    wrong_format.format = PIXFORMAT_RGB565;
    auto excessive = f.fresh;
    excessive.len = 512 * 1024 + 1;
    auto empty = f.fresh;
    empty.buf = nullptr;
    for (auto* frame : {&malformed, &wrong_size, &wrong_format, &excessive, &empty}) {
        frame->timestamp.tv_usec = ++f.fresh.timestamp.tv_usec;
        ++sdk.now_us;
        sdk.input.push_back({frame});
        sdk.input.push_back({&f.fresh});
        const auto returned = sdk.returned.size();
        CHECK(f.api.snapshot(key).status_code == 503);
        CHECK(sdk.returned.size() == returned + 1 && sdk.returned.back() == frame);
        ++f.fresh.timestamp.tv_usec;
        ++sdk.now_us;
        CHECK(f.api.snapshot(key).status_code == 200);
    }
    sdk.psram = false;
    ++f.fresh.timestamp.tv_usec;
    ++sdk.now_us;
    sdk.input.push_back({&f.fresh});
    CHECK(f.api.snapshot(key).status_code == 503 && sdk.returned.size() == 11);
    CHECK(f.device.status().camera_ok);
}

void ov3660_persistent_failure_stops_camera_but_keeps_state_api() {
    Fixture f;
    CHECK(f.camera.begin(CameraOrientation::Native) == ESP_OK);
    sdk.input = {{&f.expired}, {&f.expired}, {nullptr}, {nullptr}};
    for (int index = 0; index < 3; ++index) CHECK(f.api.snapshot(key).status_code == 503);
    CHECK(sdk.calls == 4 && sdk.returned == std::vector<camera_fb_t*>{&f.expired, &f.expired});
    CHECK(sdk.deinit_calls == 1);
    expected_cleanup_pins();
    CHECK(f.api.health(key).json.find(R"("camera_ok":false)") != std::string::npos);
    CHECK(f.api.snapshot(key).status_code == 503 && sdk.calls == 4);
    CHECK(f.api.heartbeat(key).status_code == 200 && f.device.status().mode == Mode::AiActive);
}

void ov3660_startup_failure_cleans_camera_pins_only() {
    {
        Fixture f;
        sdk.init_result = ESP_FAIL;
        CHECK(f.camera.begin(CameraOrientation::Native) == ESP_FAIL);
        CHECK(sdk.deinit_calls == 0);
        expected_cleanup_pins();
        CHECK(f.api.snapshot(key).status_code == 503 && sdk.calls == 0);
    }
    for (const bool sensor_present : {false, true}) {
        Fixture f;
        sdk.sensor_present = sensor_present;
        sdk.sensor.id.PID = 0x2640;
        CHECK(f.camera.begin(CameraOrientation::Native) == ESP_ERR_NOT_SUPPORTED);
        CHECK(sdk.deinit_calls == 1 && !f.device.status().camera_ok);
        expected_cleanup_pins();
    }
}

void ov3660_orientation_uses_sensor_and_fails_closed() {
    {
        Fixture f;
        CHECK(f.camera.begin(CameraOrientation::Rotated180) == ESP_OK);
        CHECK(sdk.mirror_value == 0 && sdk.flip_value == 1 && f.device.status().camera_ok);
        CHECK(f.camera.begin(CameraOrientation::Native) == ESP_ERR_INVALID_STATE);
        auto before_rotation = f.fresh;
        before_rotation.timestamp = {0, 990'000};
        sdk.input = {{&before_rotation}, {&f.fresh}};
        CHECK(f.api.snapshot(key).status_code == 200);
        CHECK(sdk.returned == std::vector<camera_fb_t*>{&before_rotation, &f.fresh});
    }
    {
        Fixture f;
        sdk.reject_flip = true;
        CHECK(f.camera.begin(CameraOrientation::Rotated180) == ESP_FAIL);
        CHECK(sdk.deinit_calls == 1 && !f.device.status().camera_ok);
        expected_cleanup_pins();
    }
}

void disabled_peripherals_keep_logical_arm_and_alarm_policy() {
    Fixture f;
    CHECK(!f.pir.high() && !f.device.status().pir_state);
    CHECK(f.device.control({Action::Arm}).result == ControlResult::Applied);
    CHECK(!f.device.poll() && !f.device.status().alarm_active);
    CHECK(f.api.heartbeat(key).status_code == 200);
    CHECK(f.device.control({Action::TriggerAlarm, "event", session()}).result == ControlResult::Applied);
    CHECK(f.device.status().alarm_active);
    CHECK(f.device.control({Action::Silence}).result == ControlResult::Applied && !f.device.status().alarm_active);
    sdk.now_us += 15'000'000;
    CHECK(!f.device.poll() && f.device.status().mode == Mode::Standalone);
    CHECK(f.device.control({Action::Disarm}).result == ControlResult::Applied && !f.device.status().armed);
    CHECK(sdk.reset_pins.empty() && sdk.floated_pins.empty());
}

}  // namespace

esp_err_t esp_camera_init(const camera_config_t* config) {
    sdk.config = *config;
    return sdk.init_result;
}
esp_err_t esp_camera_deinit() {
    ++sdk.deinit_calls;
    return ESP_OK;
}
sensor_t* esp_camera_sensor_get() { return sdk.sensor_present ? &sdk.sensor : nullptr; }
camera_fb_t* esp_camera_fb_get() {
    const auto index = sdk.calls++;
    if (index >= sdk.input.size()) return nullptr;
    sdk.now_us += sdk.input[index].wait_us;
    return sdk.input[index].frame;
}
void esp_camera_fb_return(camera_fb_t* frame) { sdk.returned.push_back(frame); }
std::int64_t esp_timer_get_time() { return sdk.now_us; }
bool esp_ptr_external_ram(const void*) { return sdk.psram; }
esp_err_t gpio_reset_pin(gpio_num_t pin) {
    sdk.reset_pins.push_back(pin);
    return ESP_OK;
}
esp_err_t gpio_set_pull_mode(gpio_num_t pin, gpio_pull_mode_t) {
    sdk.floated_pins.push_back(pin);
    return ESP_OK;
}

TestTotals run_camera_adapter_cases() {
#define CASE(name) {#name, name}
    return run_cases({
        CASE(ov3660_uses_approved_wiring_and_borrows_until_http_finishes),
        CASE(ov3660_bounds_stale_frame_retry),
        CASE(ov3660_does_not_serve_the_same_jpeg_capture_twice),
        CASE(ov3660_rejects_bad_buffers_and_releases_each_once),
        CASE(ov3660_persistent_failure_stops_camera_but_keeps_state_api),
        CASE(ov3660_startup_failure_cleans_camera_pins_only),
        CASE(ov3660_orientation_uses_sensor_and_fails_closed),
        CASE(disabled_peripherals_keep_logical_arm_and_alarm_policy),
    });
#undef CASE
}
