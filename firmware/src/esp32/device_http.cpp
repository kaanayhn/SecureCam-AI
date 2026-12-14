#include "adapters.h"

#include <array>
#include <atomic>
#include <limits>
#include <net/if.h>
#include <string>

#include <esp_netif.h>
#include <esp_timer.h>

namespace securecam::esp32 {
namespace {

std::atomic<unsigned> jpeg_sends{0};
std::atomic<unsigned> jpeg_send_errors{0};
std::atomic<unsigned> jpeg_send_us{0};

const char* http_status(int status) {
    switch (status) {
        case 200: return "200 OK";
        case 401: return "401 Unauthorized";
        case 408: return "408 Request Timeout";
        case 409: return "409 Conflict";
        case 413: return "413 Content Too Large";
        case 422: return "422 Unprocessable Entity";
        case 503: return "503 Service Unavailable";
        default: return "500 Internal Server Error";
    }
}

esp_err_t send(httpd_req_t* request, ApiResponse response, bool close = false) {
    if (httpd_resp_set_status(request, http_status(response.status_code)) != ESP_OK ||
        httpd_resp_set_type(request, response.content_type().data()) != ESP_OK ||
        (response.no_store && httpd_resp_set_hdr(request, "Cache-Control", "no-store") != ESP_OK) ||
        (close && httpd_resp_set_hdr(request, "Connection", "close") != ESP_OK)) {
        return ESP_FAIL;
    }
    const auto size = response.jpeg ? response.jpeg->size() : response.json.size();
    if (size > static_cast<std::size_t>(std::numeric_limits<ssize_t>::max())) return ESP_FAIL;
    const auto* data = response.jpeg ? reinterpret_cast<const char*>(response.jpeg->data()) : response.json.data();
    // httpd_resp_send is synchronous. The response retains its framebuffer lease
    // until it returns, including when the socket fails.
    const auto started = response.jpeg ? esp_timer_get_time() : 0;
    const auto result = httpd_resp_send(request, data, static_cast<ssize_t>(size));
    if (response.jpeg) {
        jpeg_send_us.fetch_add(static_cast<unsigned>(esp_timer_get_time() - started), std::memory_order_relaxed);
        if (result != ESP_OK) jpeg_send_errors.fetch_add(1, std::memory_order_relaxed);
        jpeg_sends.fetch_add(1, std::memory_order_relaxed);
    }
    return close ? ESP_FAIL : result;
}

}  // namespace

SnapshotHttpMetrics snapshot_http_metrics() noexcept {
    return {jpeg_sends.load(std::memory_order_relaxed), jpeg_send_errors.load(std::memory_order_relaxed),
            jpeg_send_us.load(std::memory_order_relaxed)};
}

template<DeviceEndpoint endpoint>
esp_err_t HttpServer::serve(httpd_req_t* request) {
    auto& api = static_cast<HttpServer*>(request->user_ctx)->api_;
    std::array<char, 257> header{};
    const auto length = httpd_req_get_hdr_value_len(request, "X-Device-Key");
    std::string_view key;
    if (length && length < header.size() &&
        httpd_req_get_hdr_value_str(request, "X-Device-Key", header.data(), header.size()) == ESP_OK) {
        key = {header.data(), length};
    }
    if (!api.authorized(key)) {
        return send(request, device_http_response(api, endpoint, key), true);
    }
    if constexpr (endpoint != DeviceEndpoint::Control) {
        return send(request, device_http_response(api, endpoint, key), request->content_len != 0);
    } else {
        if (request->content_len > max_control_bytes) {
            return send(request, {413, R"({"error":"Control body too large"})", true}, true);
        }
        if (httpd_req_get_hdr_value_len(request, "Transfer-Encoding")) {
            return send(request, {422, R"({"error":"Unsupported body framing"})", true}, true);
        }
        std::string body(request->content_len, '\0');
        const auto deadline = monotonic_ms() + 3000;
        std::size_t read = 0;
        while (read < body.size()) {
            if (monotonic_ms() >= deadline) {
                return send(request, {408, R"({"error":"Request body timeout"})", true}, true);
            }
            const auto received = httpd_req_recv(request, body.data() + read, body.size() - read);
            if (received <= 0) {
                return send(request, {408, R"({"error":"Incomplete request body"})", true}, true);
            }
            read += static_cast<std::size_t>(received);
        }
        if (monotonic_ms() >= deadline) {
            return send(request, {408, R"({"error":"Request body timeout"})", true}, true);
        }
        return send(request, device_http_response(api, endpoint, key, body));
    }
}

bool HttpServer::start() {
    if (server_) return true;
    if (!api_.configured()) return false;
    auto* station = esp_netif_get_handle_from_ifkey("WIFI_STA_DEF");
    struct ifreq interface_name{};
    if (!station || esp_netif_get_netif_impl_name(station, interface_name.ifr_name) != ESP_OK) return false;

    httpd_config_t config = HTTPD_DEFAULT_CONFIG();
    config.if_name = &interface_name;
    config.stack_size = 8192;
    config.recv_wait_timeout = 2;
    config.send_wait_timeout = 2;
    config.max_open_sockets = 4;
    config.lru_purge_enable = true;
    if (httpd_start(&server_, &config) != ESP_OK) {
        server_ = nullptr;
        return false;
    }
    struct Route { const char* path; httpd_method_t method; esp_err_t (*handle)(httpd_req_t*); };
    const Route routes[] = {
        {"/health", HTTP_GET, serve<DeviceEndpoint::Health>},
        {"/status", HTTP_GET, serve<DeviceEndpoint::Status>},
        {"/snapshot", HTTP_GET, serve<DeviceEndpoint::Snapshot>},
        {"/heartbeat", HTTP_POST, serve<DeviceEndpoint::Heartbeat>},
        {"/control", HTTP_POST, serve<DeviceEndpoint::Control>},
    };
    for (const auto& route : routes) {
        httpd_uri_t handler{};
        handler.uri = route.path;
        handler.method = route.method;
        handler.handler = route.handle;
        handler.user_ctx = this;
        if (httpd_register_uri_handler(server_, &handler) != ESP_OK) {
            stop();
            return false;
        }
    }
    return true;
}

void HttpServer::stop() {
    if (server_ && httpd_stop(server_) == ESP_OK) server_ = nullptr;
}

}  // namespace securecam::esp32
