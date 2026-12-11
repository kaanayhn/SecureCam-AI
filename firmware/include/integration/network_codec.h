#pragma once

#include "integration/device_api.h"
#include "integration/telegram_transport.h"

namespace securecam {

enum class DeviceEndpoint { Health, Status, Snapshot, Heartbeat, Control };

constexpr std::size_t max_control_bytes = 4096;
constexpr std::size_t max_telegram_reply_bytes = 32768;

ApiResponse device_http_response(DeviceApi& api, DeviceEndpoint endpoint, std::string_view key,
                                 std::string_view body = {});

// Poll text is borrowed from storage, which belongs to the network worker.
TelegramPollReply decode_telegram_poll(int http_status, std::string_view body, std::string& storage);
bool telegram_delivery_confirmed(int http_status, std::string_view body);
std::optional<std::uint64_t> telegram_bot_id(std::string_view token);

}  // namespace securecam
