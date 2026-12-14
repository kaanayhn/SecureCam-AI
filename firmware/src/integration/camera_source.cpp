#include "integration/camera_source.h"

#include <utility>

namespace securecam {

bool has_jpeg_envelope(const CameraFrame& frame) noexcept {
    return frame.data && frame.size >= 4 && frame.data[0] == 0xff && frame.data[1] == 0xd8 &&
           frame.data[frame.size - 2] == 0xff && frame.data[frame.size - 1] == 0xd9;
}

JpegLease::JpegLease(JpegLease&& other) noexcept
    : owner_(std::exchange(other.owner_, nullptr)), frame_(std::exchange(other.frame_, {})) {}

JpegLease& JpegLease::operator=(JpegLease&& other) noexcept {
    if (this != &other) {
        reset();
        owner_ = std::exchange(other.owner_, nullptr);
        frame_ = std::exchange(other.frame_, {});
    }
    return *this;
}

JpegLease::~JpegLease() {
    reset();
}

void JpegLease::reset() noexcept {
    if (owner_) {
        owner_->release(frame_);
        owner_ = nullptr;
        frame_ = {};
    }
}

std::optional<JpegLease> CameraSnapshots::try_capture() noexcept {
    if (busy_.test_and_set(std::memory_order_acquire)) {
        return std::nullopt;
    }
    const auto frame = source_.capture_jpeg();
    if (!frame) {
        busy_.clear(std::memory_order_release);
        return std::nullopt;
    }
    // The adapter must supply a real JPEG. Check the envelope before handing it to HTTP.
    if (!has_jpeg_envelope(*frame)) {
        release(*frame);
        return std::nullopt;
    }
    return JpegLease(*this, *frame);
}

void CameraSnapshots::release(CameraFrame frame) noexcept {
    source_.release(frame);
    busy_.clear(std::memory_order_release);
}

}  // namespace securecam
