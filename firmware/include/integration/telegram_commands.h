#pragma once

#include <mutex>

#include "integration/device_io.h"
#include "integration/telegram_transport.h"

namespace securecam {

struct TelegramRecipient {
    std::int64_t chat_id = 0;
    std::int64_t user_id = 0;
    bool configured() const { return chat_id > 0 && user_id > 0; }
};

struct TelegramCheckpoint {
    std::int64_t next_offset = 0;
    std::int64_t last_update_at = 0;
};

// A Unix timestamp in seconds from a trusted clock, or nullopt while unsynced.
using TelegramClock = std::optional<std::int64_t> (*)();

enum class TelegramOutcome {
    Idle, Sent, Ignored, Duplicate, Expired, UntrustedTime, NotConfigured,
    PollFailed, SendFailed, ControlRejected, CameraUnavailable,
};

class TelegramCommands {
public:
    static constexpr std::int64_t max_command_age_seconds = 60;
    static constexpr std::uint64_t max_alert_age_ms = 10000;

    TelegramCommands(DeviceIo& device, CameraSnapshots& camera, TelegramTransport& transport,
                     TelegramRecipient recipient, TelegramClock clock, TelegramCheckpoint checkpoint = {});

    // Run on the local control task in place of DeviceIo::poll(). It never does network or camera I/O.
    bool poll_device();

    // Call these and checkpoint() only on the network worker.
    TelegramOutcome poll_once();
    TelegramOutcome send_pending_pir_alert();
    TelegramCheckpoint checkpoint() const { return checkpoint_; }

private:
    struct PirAlert {
        std::uint64_t started_ms;
        ArmSessionId session;
    };

    std::optional<std::int64_t> trusted_now();
    TelegramOutcome dispatch(std::string_view text);
    TelegramOutcome control(Action action, std::string_view success);
    TelegramOutcome send_photo(std::string_view caption, bool camera_ok);
    TelegramOutcome reply(std::string_view text, TelegramOutcome accepted = TelegramOutcome::Sent);

    DeviceIo& device_;
    CameraSnapshots& camera_;
    TelegramTransport& transport_;
    const TelegramRecipient recipient_;
    TelegramClock clock_;
    TelegramCheckpoint checkpoint_;
    std::optional<std::int64_t> last_time_;
    std::optional<std::int64_t> command_floor_;
    std::mutex alert_lock_;
    std::optional<PirAlert> pending_alert_;
};

}  // namespace securecam
