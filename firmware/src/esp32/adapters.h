#pragma once

#include <esp_http_server.h>

#include "esp32/network.h"
#include "integration/network_codec.h"
#include "integration/network_state.h"
#include "integration/wifi_reconnect.h"

namespace securecam::esp32 {

std::uint64_t monotonic_ms();
std::optional<std::int64_t> trusted_utc();
void start_sntp();

class Station {
public:
    explicit Station(const NetworkConfig& config);
    bool poll();

private:
    const char* ssid_;
    const char* password_;
    bool initialized_ = false;
    WifiReconnect retries_;
};

class HttpServer {
public:
    explicit HttpServer(DeviceApi& api) : api_(api) {}
    bool start();
    void stop();
    bool running() const { return server_ != nullptr; }

private:
    template<DeviceEndpoint endpoint>
    static esp_err_t serve(httpd_req_t* request);
    DeviceApi& api_;
    httpd_handle_t server_ = nullptr;
};

class NvsCheckpoint final : public CheckpointStorage {
public:
    explicit NvsCheckpoint(std::uint64_t bot_id) : bot_id_(bot_id) {}
    OffsetRead read(TelegramCheckpoint& checkpoint) noexcept override;
    bool write(TelegramCheckpoint checkpoint) noexcept override;

private:
    std::uint64_t bot_id_;
};

class HttpsTelegram final : public TelegramTransport {
public:
    explicit HttpsTelegram(const char* token) : token_(token ? token : "") {}
    bool configured() const { return telegram_bot_id(token_).has_value(); }
    TelegramPollReply get_updates(std::int64_t offset) noexcept override;
    bool send_message(std::int64_t chat_id, std::string_view text) noexcept override;
    bool send_photo(std::int64_t chat_id, const JpegLease& jpeg, std::string_view caption) noexcept override;

private:
    int request(const char* method, const char* content_type, std::string_view first,
                std::string_view bytes = {}, std::string_view last = {});
    std::string token_;
    std::string response_;
    std::string command_;
};

}  // namespace securecam::esp32
