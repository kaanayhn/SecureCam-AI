#pragma once

#include <esp_err.h>

#include "integration/camera_source.h"
#include "integration/device_io.h"

namespace securecam::esp32 {

enum class CameraOrientation { Native, Rotated180 };

struct CameraBufferCounts {
    unsigned acquired;
    unsigned returned;
    unsigned first_count;
    unsigned first_us;
    unsigned retry_count;
    unsigned retry_us;
};

class Ov3660Camera final : public CameraSource {
public:
    explicit Ov3660Camera(DeviceIo& device) noexcept : device_(device) {}
    ~Ov3660Camera() override;
    Ov3660Camera(const Ov3660Camera&) = delete;
    Ov3660Camera& operator=(const Ov3660Camera&) = delete;

    esp_err_t begin(CameraOrientation orientation) noexcept;
    // Only CameraSnapshots calls these, serializing the driver through lease release.
    std::optional<CameraFrame> capture_jpeg() noexcept override;
    void release(CameraFrame frame) noexcept override;
    CameraBufferCounts buffer_counts() const noexcept;

private:
    void stop() noexcept;

    DeviceIo& device_;
    std::atomic<unsigned> acquired_{0};
    std::atomic<unsigned> returned_{0};
    std::atomic<unsigned> first_count_{0};
    std::atomic<unsigned> first_us_{0};
    std::atomic<unsigned> retry_count_{0};
    std::atomic<unsigned> retry_us_{0};
    std::int64_t orientation_applied_us_ = 0;
    std::int64_t previous_frame_us_ = -1;
    unsigned consecutive_failures_ = 0;
    bool initialized_ = false;
};

}  // namespace securecam::esp32
