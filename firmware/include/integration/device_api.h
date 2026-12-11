#pragma once

#include <optional>
#include <string>
#include <string_view>

#include "integration/camera_source.h"
#include "integration/device_io.h"

namespace securecam {

// The transport is responsible for decoding JSON, rejecting unknown fields,
// and passing only strings or null. nullopt as a payload denotes malformed input.
struct ControlPayload {
    std::string_view action;
    std::optional<std::string_view> event_id{};
    std::optional<std::string_view> arm_session_id{};
};

struct ApiResponse {
    int status_code;
    std::string json;
    bool no_store = false;
    std::optional<JpegLease> jpeg{};

    std::string_view content_type() const { return jpeg ? "image/jpeg" : "application/json"; }
};

// Raw keys and payload fields are never included in output. The camera owner
// and source must outlive all responses that hold a JPEG lease.
class DeviceApi {
public:
    DeviceApi(DeviceIo& device, CameraSnapshots& snapshots, std::string_view configured_key);
    bool authorized(std::string_view supplied) const;
    bool configured() const { return !key_.empty(); }

    ApiResponse health(std::string_view key);
    ApiResponse status(std::string_view key);
    ApiResponse snapshot(std::string_view key);
    ApiResponse heartbeat(std::string_view key);
    ApiResponse control(std::string_view key, std::optional<ControlPayload> payload);

private:
    DeviceIo& device_;
    CameraSnapshots& snapshots_;
    const std::string key_;
};

}  // namespace securecam
