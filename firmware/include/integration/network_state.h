#pragma once

#include "integration/telegram_commands.h"

namespace securecam {

class TrustedUtc {
public:
    void synchronized(std::int64_t unix_seconds, std::uint64_t monotonic_ms);
    std::optional<std::int64_t> now(std::int64_t unix_seconds, std::uint64_t monotonic_ms);

private:
    std::mutex lock_;
    std::int64_t synced_seconds_ = 0;
    std::uint64_t synced_ms_ = 0;
};

enum class OffsetRead { Missing, Loaded, Error };
enum class OffsetWrite { Unchanged, Deferred, Saved, Error };

class CheckpointStorage {
public:
    virtual ~CheckpointStorage() = default;
    virtual OffsetRead read(TelegramCheckpoint& checkpoint) noexcept = 0;
    virtual bool write(TelegramCheckpoint checkpoint) noexcept = 0;
};

// One worker owns the checkpoint; failures do not cause a tight flash retry loop.
class OffsetPersistence {
public:
    static constexpr std::uint64_t write_interval_ms = 30000;
    explicit OffsetPersistence(CheckpointStorage& storage) : storage_(storage) {}
    std::optional<TelegramCheckpoint> restore();
    OffsetWrite maintain(TelegramCheckpoint checkpoint, std::uint64_t now_ms);

private:
    CheckpointStorage& storage_;
    std::optional<TelegramCheckpoint> persisted_;
    std::optional<std::uint64_t> last_attempt_ms_;
};

bool valid_checkpoint(TelegramCheckpoint checkpoint);
ArmSessionId uuid_v4(ArmSessionId random_bytes);
bool is_uuid_v4(const ArmSessionId& uuid);

}  // namespace securecam
