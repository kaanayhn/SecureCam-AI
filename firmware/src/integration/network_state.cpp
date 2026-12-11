#include "integration/network_state.h"

namespace securecam {
namespace {

constexpr std::int64_t earliest_utc = 1577836800;
constexpr std::uint64_t sync_valid_ms = 24 * 60 * 60 * std::uint64_t{1000};

}  // namespace

void TrustedUtc::synchronized(std::int64_t unix_seconds, std::uint64_t monotonic_ms) {
    const std::lock_guard<std::mutex> lock(lock_);
    synced_seconds_ = unix_seconds >= earliest_utc ? unix_seconds : 0;
    synced_ms_ = monotonic_ms;
}

std::optional<std::int64_t> TrustedUtc::now(std::int64_t unix_seconds, std::uint64_t monotonic_ms) {
    const std::lock_guard<std::mutex> lock(lock_);
    if (!synced_seconds_ || unix_seconds < earliest_utc || monotonic_ms < synced_ms_ ||
        monotonic_ms - synced_ms_ > sync_valid_ms) {
        return std::nullopt;
    }
    const auto elapsed_seconds = static_cast<std::int64_t>((monotonic_ms - synced_ms_) / 1000);
    const auto wall_elapsed = unix_seconds - synced_seconds_;
    if (wall_elapsed < elapsed_seconds - 2 || wall_elapsed > elapsed_seconds + 2) {
        return std::nullopt;
    }
    return unix_seconds;
}

bool valid_checkpoint(TelegramCheckpoint checkpoint) {
    return (checkpoint.next_offset == 0 && checkpoint.last_update_at == 0) ||
           (checkpoint.next_offset > 0 && checkpoint.last_update_at > 0);
}

std::optional<TelegramCheckpoint> OffsetPersistence::restore() {
    TelegramCheckpoint checkpoint;
    switch (storage_.read(checkpoint)) {
        case OffsetRead::Missing: return persisted_ = TelegramCheckpoint{};
        case OffsetRead::Loaded:
            if (valid_checkpoint(checkpoint)) return persisted_ = checkpoint;
            break;
        case OffsetRead::Error: break;
    }
    persisted_.reset();
    return std::nullopt;
}

OffsetWrite OffsetPersistence::maintain(TelegramCheckpoint checkpoint, std::uint64_t now_ms) {
    if (!persisted_ || !valid_checkpoint(checkpoint)) {
        return OffsetWrite::Error;
    }
    if (checkpoint.next_offset == persisted_->next_offset && checkpoint.last_update_at == persisted_->last_update_at) {
        return OffsetWrite::Unchanged;
    }
    if (last_attempt_ms_ && (now_ms < *last_attempt_ms_ || now_ms - *last_attempt_ms_ < write_interval_ms)) {
        return OffsetWrite::Deferred;
    }
    last_attempt_ms_ = now_ms;
    if (!storage_.write(checkpoint)) {
        return OffsetWrite::Error;
    }
    persisted_ = checkpoint;
    return OffsetWrite::Saved;
}

ArmSessionId uuid_v4(ArmSessionId random_bytes) {
    random_bytes[6] = static_cast<std::uint8_t>((random_bytes[6] & 0x0f) | 0x40);
    random_bytes[8] = static_cast<std::uint8_t>((random_bytes[8] & 0x3f) | 0x80);
    return random_bytes;
}

bool is_uuid_v4(const ArmSessionId& uuid) {
    return (uuid[6] & 0xf0) == 0x40 && (uuid[8] & 0xc0) == 0x80;
}

}  // namespace securecam
