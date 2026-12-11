#include "integration/network_codec.h"

#include <charconv>
#include <limits>

#include <nlohmann/json.hpp>

namespace securecam {
namespace {

using Json = nlohmann::json;

std::optional<Json> parse(std::string_view body, std::size_t limit, int max_depth) {
    if (body.empty() || body.size() > limit || body.find('\0') != std::string_view::npos) {
        return std::nullopt;
    }
    bool too_deep = false;
    auto result = Json::parse(body.begin(), body.end(), [&](int depth, Json::parse_event_t, Json&) {
        too_deep = too_deep || depth > max_depth;
        return !too_deep;
    }, false);
    if (too_deep || result.is_discarded() || !result.is_object()) {
        return std::nullopt;
    }
    return result;
}

const Json& field(const Json& object, const char* name) {
    static const Json missing;
    const auto found = object.find(name);
    return found == object.end() ? missing : *found;
}

std::optional<std::string_view> text(const Json& value) {
    if (!value.is_string()) {
        return std::nullopt;
    }
    return value.get_ref<const std::string&>();
}

std::int64_t integer(const Json& value) {
    if (value.is_number_unsigned()) {
        const auto number = value.get<std::uint64_t>();
        return number <= static_cast<std::uint64_t>(std::numeric_limits<std::int64_t>::max())
            ? static_cast<std::int64_t>(number) : 0;
    }
    return value.is_number_integer() ? value.get<std::int64_t>() : 0;
}

std::optional<Json> accepted_reply(int http_status, std::string_view body) {
    if (http_status != 200) {
        return std::nullopt;
    }
    auto reply = parse(body, max_telegram_reply_bytes, 12);
    if (!reply || field(*reply, "ok") != true) {
        return std::nullopt;
    }
    return reply;
}

}  // namespace

ApiResponse device_http_response(DeviceApi& api, DeviceEndpoint endpoint, std::string_view key,
                                 std::string_view body) {
    switch (endpoint) {
        case DeviceEndpoint::Health: return api.health(key);
        case DeviceEndpoint::Status: return api.status(key);
        case DeviceEndpoint::Snapshot: return api.snapshot(key);
        case DeviceEndpoint::Heartbeat: return api.heartbeat(key);
        case DeviceEndpoint::Control: break;
    }
    if (!api.authorized(key)) {
        return api.control(key, std::nullopt);
    }
    if (body.size() > max_control_bytes) {
        return {413, R"({"error":"Control body too large"})", true};
    }
    const auto object = parse(body, max_control_bytes, 4);
    if (object) {
        for (auto it = object->begin(); it != object->end(); ++it) {
            const auto& name = it.key();
            if (name != "action" && name != "event_id" && name != "arm_session_id") {
                return api.control(key, std::nullopt);
            }
        }
        const auto action = text(field(*object, "action"));
        const auto& event = field(*object, "event_id");
        const auto& session = field(*object, "arm_session_id");
        if (action && (event.is_string() || event.is_null()) && (session.is_string() || session.is_null())) {
            return api.control(key, ControlPayload{*action, text(event), text(session)});
        }
    }
    return api.control(key, std::nullopt);
}

TelegramPollReply decode_telegram_poll(int http_status, std::string_view body, std::string& storage) {
    storage.clear();
    const auto envelope = accepted_reply(http_status, body);
    if (!envelope) {
        return {};
    }
    const auto& result = field(*envelope, "result");
    if (!result.is_array() || result.size() > 1) {
        return {};
    }
    if (result.empty()) {
        return {true};
    }
    const auto& update = result.front();
    const auto id = integer(field(update, "update_id"));
    if (id <= 0 || id == std::numeric_limits<std::int64_t>::max()) {
        return {};
    }
    TelegramUpdate message;
    message.update_id = id;
    const auto& incoming = field(update, "message");
    const auto& chat = field(incoming, "chat");
    const auto& author = field(incoming, "from");
    const auto command = text(field(incoming, "text"));
    if (field(author, "is_bot") == false && field(incoming, "forward_origin").is_null() && command) {
        const auto type = text(field(chat, "type"));
        if (type == "private") message.chat_type = TelegramChat::Private;
        if (type == "group" || type == "supergroup") message.chat_type = TelegramChat::Group;
        if (type == "channel") message.chat_type = TelegramChat::Channel;
        message.message_date = integer(field(incoming, "date"));
        message.chat_id = integer(field(chat, "id"));
        message.user_id = integer(field(author, "id"));
        // Never reinterpret a truncated command as a valid shorter command.
        storage.assign(command->size() <= 128 ? *command : std::string_view{"?"});
        message.text = storage;
    }
    return {true, message};
}

bool telegram_delivery_confirmed(int http_status, std::string_view body) {
    const auto envelope = accepted_reply(http_status, body);
    return envelope && integer(field(field(*envelope, "result"), "message_id")) > 0;
}

std::optional<std::uint64_t> telegram_bot_id(std::string_view token) {
    const auto split = token.find(':');
    if (split == std::string_view::npos || split == 0 || split + 1 == token.size() || token.size() > 96) {
        return std::nullopt;
    }
    std::uint64_t id = 0;
    const auto end = token.data() + split;
    const auto result = std::from_chars(token.data(), end, id);
    if (result.ec != std::errc{} || result.ptr != end || id == 0) {
        return std::nullopt;
    }
    for (const char ch : token.substr(split + 1)) {
        if (!((ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z') ||
              (ch >= '0' && ch <= '9') || ch == '_' || ch == '-')) {
            return std::nullopt;
        }
    }
    return id;
}

}  // namespace securecam
