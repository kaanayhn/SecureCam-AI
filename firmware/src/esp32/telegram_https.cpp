#include "adapters.h"

#include <algorithm>
#include <array>
#include <cstring>
#include <memory>
#include <type_traits>

#include <esp_crt_bundle.h>
#include <esp_heap_caps.h>
#include <esp_http_client.h>
#include <esp_log.h>
#include <esp_random.h>
#include <nlohmann/json.hpp>
#include <sdkconfig.h>

namespace securecam::esp32 {
namespace {

constexpr std::size_t max_photo_bytes = 512 * 1024;

bool write_bytes(esp_http_client_handle_t client, std::string_view bytes, std::uint64_t deadline) {
    while (!bytes.empty()) {
        if (monotonic_ms() >= deadline) return false;
        const int count = esp_http_client_write(client, bytes.data(),
            static_cast<int>(std::min<std::size_t>(bytes.size(), 4096)));
        if (count <= 0) return false;
        bytes.remove_prefix(static_cast<std::size_t>(count));
    }
    return true;
}

std::string boundary() {
    std::array<std::uint8_t, 16> bytes{};
    esp_fill_random(bytes.data(), bytes.size());
    constexpr char hex[] = "0123456789abcdef";
    std::string value = "SecureCam-";
    for (const auto byte : bytes) {
        value += hex[byte >> 4];
        value += hex[byte & 15];
    }
    return value;
}

}  // namespace

int HttpsTelegram::request(const char* method, const char* content_type, std::string_view first,
                           std::string_view bytes, std::string_view last) {
    response_.clear();
    if (!configured() || !trusted_utc()) return 0;
#if !CONFIG_MBEDTLS_CERTIFICATE_BUNDLE
    (void)method;
    (void)content_type;
    (void)first;
    (void)bytes;
    (void)last;
    return 0;
#else
    const auto total = first.size() + bytes.size() + last.size();
    if (total > max_photo_bytes + 4096) return 0;
    const auto deadline = monotonic_ms() + 12000;
    const auto path = "/bot" + token_ + "/" + method;
    // Component debug logging may include request paths. This application never
    // emits the credential-bearing path or enables HTTP wire diagnostics.
    esp_log_level_set("HTTP_CLIENT", ESP_LOG_NONE);
    esp_http_client_config_t config{};
    config.host = "api.telegram.org";
    config.path = path.c_str();
    config.port = 443;
    config.transport_type = HTTP_TRANSPORT_OVER_SSL;
    config.crt_bundle_attach = esp_crt_bundle_attach;
    config.method = HTTP_METHOD_POST;
    config.timeout_ms = 3000;
    config.disable_auto_redirect = true;
    config.buffer_size = 1024;
    config.buffer_size_tx = 1024;
    using Client = std::remove_pointer_t<esp_http_client_handle_t>;
    const std::unique_ptr<Client, decltype(&esp_http_client_cleanup)> client(
        esp_http_client_init(&config), esp_http_client_cleanup);
    if (!client || esp_http_client_set_header(client.get(), "Content-Type", content_type) != ESP_OK ||
        esp_http_client_set_header(client.get(), "Accept-Encoding", "identity") != ESP_OK ||
        esp_http_client_open(client.get(), static_cast<int>(total)) != ESP_OK) return 0;
    if (esp_http_client_set_timeout_ms(client.get(), 2500) != ESP_OK ||
        !write_bytes(client.get(), first, deadline) || !write_bytes(client.get(), bytes, deadline) ||
        !write_bytes(client.get(), last, deadline) || monotonic_ms() >= deadline) return 0;
    const auto announced = esp_http_client_fetch_headers(client.get());
    if (announced < 0 || announced > static_cast<std::int64_t>(max_telegram_reply_bytes)) return 0;
    const int status = esp_http_client_get_status_code(client.get());
    if (status != 200) return status;
    std::array<char, 1024> chunk{};
    for (;;) {
        if (monotonic_ms() >= deadline) return 0;
        const int count = esp_http_client_read(client.get(), chunk.data(), static_cast<int>(chunk.size()));
        if (count < 0 || static_cast<std::size_t>(count) > max_telegram_reply_bytes - response_.size()) return 0;
        if (count == 0) break;
        response_.append(chunk.data(), static_cast<std::size_t>(count));
    }
    return monotonic_ms() < deadline && esp_http_client_is_complete_data_received(client.get()) ? status : 0;
#endif
}

TelegramPollReply HttpsTelegram::get_updates(std::int64_t offset) noexcept {
    const nlohmann::json body{{"offset", offset}, {"limit", 1}, {"timeout", 0}, {"allowed_updates", {"message"}}};
    const auto status = request("getUpdates", "application/json", body.dump());
    return decode_telegram_poll(status, response_, command_);
}

bool HttpsTelegram::send_message(std::int64_t chat_id, std::string_view text) noexcept {
    if (chat_id <= 0 || text.empty() || text.size() > 4096) return false;
    const nlohmann::json data{{"chat_id", chat_id}, {"text", text}};
    const auto status = request("sendMessage", "application/json", data.dump());
    return telegram_delivery_confirmed(status, response_);
}

bool HttpsTelegram::send_photo(std::int64_t chat_id, JpegLease jpeg, std::string_view caption) noexcept {
    const auto size = jpeg.size();
    if (chat_id <= 0 || !jpeg.data() || !size || size > max_photo_bytes || caption.size() > 1024 ||
        !configured() || !trusted_utc()) return false;
    const std::unique_ptr<char, decltype(&heap_caps_free)> photo(
        static_cast<char*>(heap_caps_malloc(size, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT)), heap_caps_free);
    if (!photo) return false;
    std::memcpy(photo.get(), jpeg.data(), size);
    jpeg.reset();
    const auto marker = boundary();
    const auto type = "multipart/form-data; boundary=" + marker;
    const auto prefix = "--" + marker + "\r\nContent-Disposition: form-data; name=\"chat_id\"\r\n\r\n" +
        std::to_string(chat_id) + "\r\n--" + marker + "\r\nContent-Disposition: form-data; name=\"caption\"\r\n\r\n" +
        std::string(caption) + "\r\n--" + marker +
        "\r\nContent-Disposition: form-data; name=\"photo\"; filename=\"capture.jpg\"\r\nContent-Type: image/jpeg\r\n\r\n";
    const auto suffix = "\r\n--" + marker + "--\r\n";
    const auto status = request("sendPhoto", type.c_str(), prefix, {photo.get(), size}, suffix);
    return telegram_delivery_confirmed(status, response_);
}

}  // namespace securecam::esp32
