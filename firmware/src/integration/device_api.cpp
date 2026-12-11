#include "integration/device_api.h"

#include <algorithm>
#include <utility>

namespace securecam {
namespace {

std::optional<Action> parse_action(std::string_view text) {
    if (text == "ARM") return Action::Arm;
    if (text == "DISARM") return Action::Disarm;
    if (text == "SILENCE") return Action::Silence;
    if (text == "TRIGGER_ALARM") return Action::TriggerAlarm;
    return std::nullopt;
}

constexpr char hex_digits[] = "0123456789abcdef";

int hex_digit(char digit) {
    if (digit >= '0' && digit <= '9') return digit - '0';
    if (digit >= 'a' && digit <= 'f') return digit - 'a' + 10;
    if (digit >= 'A' && digit <= 'F') return digit - 'A' + 10;
    return -1;
}

std::optional<ArmSessionId> parse_uuid(std::string_view text) {
    if (text.size() == 38 && text.front() == '{' && text.back() == '}') {
        text = text.substr(1, 36);
    } else if (text.size() == 45 && text.substr(0, 9) == "urn:uuid:") {
        text.remove_prefix(9);
    }
    const bool hyphenated = text.size() == 36;
    if (!hyphenated && text.size() != 32) {
        return std::nullopt;
    }
    ArmSessionId uuid{};
    std::size_t offset = 0;
    for (std::size_t byte = 0; byte < uuid.size(); ++byte) {
        if (hyphenated && (byte == 4 || byte == 6 || byte == 8 || byte == 10) && text[offset++] != '-') {
            return std::nullopt;
        }
        const int high = hex_digit(text[offset++]);
        const int low = hex_digit(text[offset++]);
        if (high < 0 || low < 0) {
            return std::nullopt;
        }
        uuid[byte] = static_cast<std::uint8_t>(high * 16 + low);
    }
    return uuid;
}

std::string uuid_json(const std::optional<ArmSessionId>& uuid) {
    if (!uuid) {
        return "null";
    }
    std::string out = "\"";
    for (std::size_t byte = 0; byte < uuid->size(); ++byte) {
        if (byte == 4 || byte == 6 || byte == 8 || byte == 10) {
            out += '-';
        }
        out += hex_digits[(*uuid)[byte] >> 4];
        out += hex_digits[(*uuid)[byte] & 0x0f];
    }
    out += '"';
    return out;
}

const char* json_bool(bool value) { return value ? "true" : "false"; }

std::string status_json(const DeviceStatus& status) {
    std::string response = "{\"mode\":\"";
    response += status.mode == Mode::AiActive ? "AI_ACTIVE" : "STANDALONE";
    response += "\",\"armed\":";
    response += json_bool(status.armed);
    response += ",\"alarm_active\":";
    response += json_bool(status.alarm_active);
    response += ",\"camera_ok\":";
    response += json_bool(status.camera_ok);
    response += ",\"pir_state\":";
    response += json_bool(status.pir_state);
    response += ",\"uptime_ms\":";
    response += std::to_string(status.uptime_ms);
    response += ",\"arm_session_id\":";
    response += uuid_json(status.arm_session_id);
    response += '}';
    return response;
}

ApiResponse unauthorized() { return {401, R"({"error":"Missing or invalid device key"})"}; }

ApiResponse control_response(const ControlOutcome& outcome) {
    switch (outcome.result) {
        case ControlResult::Applied:
        case ControlResult::Duplicate:
            return {200, status_json(outcome.status)};
        case ControlResult::InvalidAction:
            return {422, R"({"error":"Invalid control action"})"};
        case ControlResult::InvalidEventId:
            return {422, R"({"error":"A valid event_id is required for TRIGGER_ALARM"})"};
        case ControlResult::MissingArmSession:
            return {422, R"({"error":"arm_session_id is required for TRIGGER_ALARM"})"};
        case ControlResult::ArmSessionMismatch:
            return {409, R"({"error":"TRIGGER_ALARM requires the current ARM session","code":"arm_session_mismatch"})"};
        case ControlResult::AlarmUnavailable:
            return {409, R"({"error":"TRIGGER_ALARM requires armed and AI_ACTIVE"})"};
        case ControlResult::SessionUnavailable:
            return {503, R"({"error":"Could not create a new ARM session"})"};
    }
    return {500, R"({"error":"Unhandled control result"})"};
}

}  // namespace

DeviceApi::DeviceApi(DeviceIo& device, CameraSnapshots& snapshots, std::string_view configured_key)
    : device_(device), snapshots_(snapshots),
      key_(std::all_of(configured_key.begin(), configured_key.end(), [](unsigned char byte) {
          return byte >= 33 && byte <= 126;
      }) ? configured_key : std::string_view{}) {}

bool DeviceApi::authorized(std::string_view supplied) const {
    // Accumulate all byte differences. Branches depend only on configuration
    // and the supplied length, never on matching prefix bytes.
    volatile std::size_t mismatch = key_.size() ^ supplied.size();
    for (std::size_t index = 0; index < key_.size(); ++index) {
        const auto candidate = index < supplied.size() ? static_cast<unsigned char>(supplied[index]) : 0u;
        mismatch = mismatch | (static_cast<unsigned char>(key_[index]) ^ candidate);
    }
    return !key_.empty() && mismatch == 0;
}

ApiResponse DeviceApi::health(std::string_view key) {
    if (!authorized(key)) return unauthorized();
    const auto status = device_.status();
    std::string body = "{\"ok\":true,\"camera_ok\":";
    body += json_bool(status.camera_ok);
    body += ",\"uptime_ms\":";
    body += std::to_string(status.uptime_ms);
    body += '}';
    return {200, std::move(body)};
}

ApiResponse DeviceApi::status(std::string_view key) {
    if (!authorized(key)) return unauthorized();
    return {200, status_json(device_.status())};
}

ApiResponse DeviceApi::snapshot(std::string_view key) {
    if (!authorized(key)) return unauthorized();
    if (device_.status().camera_ok) {
        auto frame = snapshots_.try_capture();
        if (frame) {
            return {200, {}, true, std::move(frame)};
        }
    }
    return {503, R"({"error":"Camera unavailable"})", true};
}

ApiResponse DeviceApi::heartbeat(std::string_view key) {
    if (!authorized(key)) return unauthorized();
    device_.heartbeat();
    return {200, R"({"ok":true})"};
}

ApiResponse DeviceApi::control(std::string_view key, std::optional<ControlPayload> payload) {
    if (!authorized(key)) return unauthorized();
    if (!payload) {
        return {422, R"({"error":"Invalid control JSON"})"};
    }
    const auto action = parse_action(payload->action);
    if (!action) {
        return {422, R"({"error":"Invalid control action"})"};
    }
    std::string_view event;
    if (payload->event_id) {
        const auto normalized = normalize_event_id(*payload->event_id);
        if (!normalized) {
            return {422, R"({"error":"Invalid event_id"})"};
        }
        event = *normalized;
    }
    std::optional<ArmSessionId> session;
    if (payload->arm_session_id) {
        session = parse_uuid(*payload->arm_session_id);
        if (!session) {
            return {422, R"({"error":"Invalid arm_session_id"})"};
        }
    }
    return control_response(device_.control({*action, event, session}));
}

}  // namespace securecam
