#pragma once

#include <cstdint>
#include <optional>
#include <string_view>

#include "integration/camera_source.h"

namespace securecam {

enum class TelegramChat { Unknown, Private, Group, Channel };

struct TelegramUpdate {
    std::int64_t update_id = 0;
    std::int64_t message_date = 0;
    std::int64_t chat_id = 0;
    std::int64_t user_id = 0;
    TelegramChat chat_type = TelegramChat::Unknown;
    std::string_view text{};
};

struct TelegramPollReply {
    bool ok = false;
    std::optional<TelegramUpdate> update{};
};

// One network worker owns this interface. Calls must have bounded deadlines.
class TelegramTransport {
public:
    virtual ~TelegramTransport() = default;

    // Return at most one update in ascending order. Borrowed text is valid until
    // another transport call. A successful empty poll has ok=true, update=nullopt.
    virtual TelegramPollReply get_updates(std::int64_t offset) noexcept = 0;

    // True requires a confirmed API response. The transport must finish using
    // text and the borrowed JPEG before returning, including on failure.
    virtual bool send_message(std::int64_t chat_id, std::string_view text) noexcept = 0;
    virtual bool send_photo(std::int64_t chat_id, const JpegLease& jpeg, std::string_view caption) noexcept = 0;
};

}  // namespace securecam
