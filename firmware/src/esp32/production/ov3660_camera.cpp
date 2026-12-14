#include "esp32/ov3660_camera.h"

#include <initializer_list>

#include <driver/gpio.h>
#include <esp_camera.h>
#include <esp_memory_utils.h>
#include <esp_timer.h>

namespace securecam::esp32 {
namespace {

// Wiring verified with the OV3660 HTTP diagnostic. Only the camera owns these pins.
constexpr auto camera_config = [] {
    camera_config_t config{};
    config.pin_pwdn = -1;
    config.pin_reset = -1;
    config.pin_xclk = GPIO_NUM_15;
    config.pin_sccb_sda = GPIO_NUM_4;
    config.pin_sccb_scl = GPIO_NUM_5;
    config.pin_d0 = GPIO_NUM_11;
    config.pin_d1 = GPIO_NUM_9;
    config.pin_d2 = GPIO_NUM_8;
    config.pin_d3 = GPIO_NUM_10;
    config.pin_d4 = GPIO_NUM_12;
    config.pin_d5 = GPIO_NUM_18;
    config.pin_d6 = GPIO_NUM_17;
    config.pin_d7 = GPIO_NUM_16;
    config.pin_vsync = GPIO_NUM_6;
    config.pin_href = GPIO_NUM_7;
    config.pin_pclk = GPIO_NUM_13;
    config.xclk_freq_hz = 20'000'000;
    config.ledc_timer = LEDC_TIMER_0;
    config.ledc_channel = LEDC_CHANNEL_0;
    config.pixel_format = PIXFORMAT_JPEG;
    config.frame_size = FRAMESIZE_VGA;
    config.jpeg_quality = 12;
    // Two driver buffers keep one latest frame ready. Only one can be leased to HTTP.
    config.fb_count = 2;
    config.fb_location = CAMERA_FB_IN_PSRAM;
    config.grab_mode = CAMERA_GRAB_LATEST;
    config.sccb_i2c_port = 0;
    return config;
}();
constexpr std::size_t max_jpeg_bytes = 512 * 1024;
constexpr std::int64_t max_frame_age_us = 250'000;
constexpr std::int64_t stale_retry_window_us = 100'000;
constexpr unsigned max_capture_failures = 3;

void release_camera_pins() noexcept {
    for (const auto pin : {GPIO_NUM_15, GPIO_NUM_4, GPIO_NUM_5}) {
        gpio_reset_pin(pin);
        gpio_set_pull_mode(pin, GPIO_FLOATING);
    }
}

std::int64_t timestamp(const camera_fb_t& frame) noexcept {
    return static_cast<std::int64_t>(frame.timestamp.tv_sec) * 1'000'000 + frame.timestamp.tv_usec;
}

}  // namespace

Ov3660Camera::~Ov3660Camera() {
    if (initialized_) stop();
}

esp_err_t Ov3660Camera::begin(CameraOrientation orientation) noexcept {
    if (initialized_) return ESP_ERR_INVALID_STATE;
    const auto result = esp_camera_init(&camera_config);
    if (result != ESP_OK) {
        release_camera_pins();
        return result;
    }
    initialized_ = true;
    auto* sensor = esp_camera_sensor_get();
    if (!sensor || sensor->id.PID != OV3660_PID) {
        stop();
        return ESP_ERR_NOT_SUPPORTED;
    }
    orientation_applied_us_ = 0;
    if (orientation == CameraOrientation::Rotated180) {
        if (!sensor->set_hmirror || !sensor->set_vflip ||
            sensor->set_hmirror(sensor, !sensor->status.hmirror) != 0 ||
            sensor->set_vflip(sensor, !sensor->status.vflip) != 0) {
            stop();
            return ESP_FAIL;
        }
        orientation_applied_us_ = esp_timer_get_time();
    }
    consecutive_failures_ = 0;
    previous_frame_us_ = -1;
    device_.set_camera_ok(true);
    return ESP_OK;
}

std::optional<CameraFrame> Ov3660Camera::capture_jpeg() noexcept {
    if (!initialized_) return std::nullopt;

    const auto borrow = [this](std::atomic<unsigned>& count, std::atomic<unsigned>& time_us) {
        const auto started = esp_timer_get_time();
        auto* buffer = esp_camera_fb_get();
        time_us.fetch_add(static_cast<unsigned>(esp_timer_get_time() - started), std::memory_order_relaxed);
        count.fetch_add(1, std::memory_order_relaxed);
        if (buffer) acquired_.fetch_add(1, std::memory_order_relaxed);
        return buffer;
    };
    const auto fresh = [this](const camera_fb_t& frame) {
        const auto captured = timestamp(frame);
        const auto now = esp_timer_get_time();
        return captured > previous_frame_us_ && captured >= orientation_applied_us_ &&
               captured <= now && now - captured <= max_frame_age_us;
    };
    const auto started_us = esp_timer_get_time();
    auto* frame = borrow(first_count_, first_us_);
    if (frame && !fresh(*frame)) {
        // The latest queue can still contain a stale frame during startup or a stalled capture.
        release({frame->buf, frame->len, frame});
        frame = esp_timer_get_time() - started_us <= stale_retry_window_us ? borrow(retry_count_, retry_us_) : nullptr;
    }
    if (frame) {
        const CameraFrame borrowed{frame->buf, frame->len, frame};
        if (fresh(*frame) && frame->format == PIXFORMAT_JPEG &&
            frame->width == 640 && frame->height == 480 && frame->len <= max_jpeg_bytes &&
            has_jpeg_envelope(borrowed) && esp_ptr_external_ram(frame->buf)) {
            consecutive_failures_ = 0;
            previous_frame_us_ = timestamp(*frame);
            return borrowed;
        }
        release(borrowed);
    }
    if (++consecutive_failures_ == max_capture_failures) stop();
    return std::nullopt;
}

void Ov3660Camera::release(CameraFrame frame) noexcept {
    esp_camera_fb_return(static_cast<camera_fb_t*>(frame.handle));
    returned_.fetch_add(1, std::memory_order_release);
}

CameraBufferCounts Ov3660Camera::buffer_counts() const noexcept {
    const auto returned = returned_.load(std::memory_order_acquire);
    return {acquired_.load(std::memory_order_relaxed), returned,
            first_count_.load(std::memory_order_relaxed), first_us_.load(std::memory_order_relaxed),
            retry_count_.load(std::memory_order_relaxed), retry_us_.load(std::memory_order_relaxed)};
}

void Ov3660Camera::stop() noexcept {
    initialized_ = false;
    device_.set_camera_ok(false);
    esp_camera_deinit();
    release_camera_pins();
}

}  // namespace securecam::esp32
