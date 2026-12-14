#pragma once

#include "integration/device_io.h"
#include "integration/camera_source.h"
#include "integration/telegram_commands.h"

namespace securecam::esp32 {

struct NetworkConfig {
    const char* wifi_ssid = "";
    const char* wifi_password = "";
    const char* device_key = "";
    const char* bot_token = "";
    TelegramRecipient recipient{};
    bool enable_telegram = false;
};

struct SnapshotHttpMetrics {
    unsigned sends;
    unsigned send_errors;
    unsigned send_us;
};

SnapshotHttpMetrics snapshot_http_metrics() noexcept;

struct TelegramMetrics {
    bool running;
    unsigned polls;
    unsigned poll_errors;
    unsigned sent;
    unsigned send_errors;
    unsigned rejected;
};

TelegramMetrics telegram_metrics() noexcept;

// The real driver owner calls this once, before its local control loop. The
// bindings and configuration strings must remain valid for the firmware lifetime.
bool start_network(DeviceIo& device, CameraSnapshots& camera, NetworkConfig config);
bool poll_local(DeviceIo& device);
std::uint32_t device_ticks_ms();
std::optional<ArmSessionId> random_arm_session();

}  // namespace securecam::esp32
