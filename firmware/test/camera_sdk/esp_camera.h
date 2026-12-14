#pragma once

#include <cstddef>
#include <cstdint>
#include <esp_err.h>

enum { LEDC_TIMER_0, LEDC_CHANNEL_0 = 0, FRAMESIZE_VGA = 1, CAMERA_FB_IN_PSRAM = 1, CAMERA_GRAB_LATEST = 1 };
enum pixformat_t { PIXFORMAT_JPEG, PIXFORMAT_RGB565 };
inline constexpr unsigned OV3660_PID = 0x3660;

struct camera_config_t {
    int pin_pwdn, pin_reset, pin_xclk, pin_sccb_sda, pin_sccb_scl;
    int pin_d0, pin_d1, pin_d2, pin_d3, pin_d4, pin_d5, pin_d6, pin_d7, pin_vsync, pin_href, pin_pclk;
    int xclk_freq_hz, ledc_timer, ledc_channel;
    pixformat_t pixel_format;
    int frame_size, jpeg_quality;
    std::size_t fb_count;
    int fb_location, grab_mode, sccb_i2c_port;
    std::size_t jpeg_buffer_size;
};
struct camera_fb_t {
    std::uint8_t* buf;
    std::size_t len, width, height;
    pixformat_t format;
    struct { long tv_sec, tv_usec; } timestamp;
};
struct sensor_t {
    struct { unsigned PID; } id;
    struct { bool hmirror, vflip; } status;
    int (*set_hmirror)(sensor_t*, int);
    int (*set_vflip)(sensor_t*, int);
};

esp_err_t esp_camera_init(const camera_config_t* config);
esp_err_t esp_camera_deinit();
sensor_t* esp_camera_sensor_get();
camera_fb_t* esp_camera_fb_get();
void esp_camera_fb_return(camera_fb_t* frame);
