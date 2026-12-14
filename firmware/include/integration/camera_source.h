#pragma once

#include <atomic>
#include <cstddef>
#include <cstdint>
#include <optional>

namespace securecam {

struct CameraFrame {
    const std::uint8_t* data;
    std::size_t size;
    void* handle;
};

bool has_jpeg_envelope(const CameraFrame& frame) noexcept;

class CameraSource {
public:
    virtual ~CameraSource() = default;
    // A returned frame is borrowed and must be released, even if it is empty or invalid.
    virtual std::optional<CameraFrame> capture_jpeg() noexcept = 0;
    virtual void release(CameraFrame frame) noexcept = 0;
};

class CameraSnapshots;

class JpegLease {
public:
    JpegLease(JpegLease&& other) noexcept;
    JpegLease& operator=(JpegLease&& other) noexcept;
    ~JpegLease();

    const std::uint8_t* data() const { return frame_.data; }
    std::size_t size() const { return frame_.size; }
    void reset() noexcept;

private:
    friend class CameraSnapshots;
    JpegLease(CameraSnapshots& owner, CameraFrame frame) : owner_(&owner), frame_(frame) {}

    CameraSnapshots* owner_;
    CameraFrame frame_;
};

class CameraSnapshots {
public:
    explicit CameraSnapshots(CameraSource& source) : source_(source) {}

    // Keep one lease active through transport completion. Concurrent callers fail immediately.
    std::optional<JpegLease> try_capture() noexcept;

private:
    friend class JpegLease;
    void release(CameraFrame frame) noexcept;

    CameraSource& source_;
    std::atomic_flag busy_ = ATOMIC_FLAG_INIT;
};

}  // namespace securecam
