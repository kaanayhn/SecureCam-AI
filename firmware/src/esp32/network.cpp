#include <Arduino.h>
#include <WiFi.h>

#include "adapters.h"

#include <algorithm>
#include <array>
#include <atomic>
#include <ctime>
#include <limits>

#include <esp_random.h>
#include <esp_sntp.h>
#include <esp_timer.h>
#include <nvs.h>

namespace securecam::esp32 {
namespace {

TrustedUtc utc_state;
constexpr std::uint64_t checkpoint_format = 1;
constexpr char offset_namespace[] = "sc_telegram";
constexpr char offset_key[] = "offset";
std::atomic<bool> telegram_running{false};
std::atomic<unsigned> telegram_polls{0}, telegram_poll_errors{0}, telegram_sent{0}, telegram_send_errors{0}, telegram_rejected{0};

void on_clock_sync(struct timeval* time) {
    if (time) utc_state.synchronized(time->tv_sec, monotonic_ms());
}

class NetworkWorker {
public:
    NetworkWorker(DeviceIo& device, CameraSnapshots& camera, const NetworkConfig& config)
        : device_(device), camera_(camera), recipient_(config.recipient), want_telegram_(config.enable_telegram),
          station_(config), api_(device, camera, config.device_key ? config.device_key : ""), http_(api_),
          transport_(config.bot_token),
          nvs_(telegram_bot_id(config.bot_token ? config.bot_token : "").value_or(0)), persistence_(nvs_) {}

    bool start() {
        if (want_telegram_ && transport_.configured() && recipient_.configured()) {
            if (const auto checkpoint = persistence_.restore()) {
                telegram_.emplace(device_, camera_, transport_, recipient_, trusted_utc, *checkpoint);
            }
        }
        if (xTaskCreate(run, "securecam-net", 8192, this, tskIDLE_PRIORITY + 1, nullptr) != pdPASS) return false;
        if (telegram_ && xTaskCreate(run_telegram, "securecam-bot", 16384, this,
                                    tskIDLE_PRIORITY + 1, nullptr) != pdPASS) {
            telegram_.reset();
        }
        return true;
    }

    bool poll_local() {
        return telegram_ ? telegram_->poll_device() : device_.poll();
    }

private:
    static void run_telegram(void* context) {
        auto& worker = *static_cast<NetworkWorker*>(context);
        telegram_running.store(true, std::memory_order_relaxed);
        for (;;) {
            worker.step_telegram();
            vTaskDelay(pdMS_TO_TICKS(1000));
        }
    }

    static void run(void* context) {
        auto& worker = *static_cast<NetworkWorker*>(context);
        for (;;) {
            worker.step();
            vTaskDelay(pdMS_TO_TICKS(1000));
        }
    }

    void step() {
        const bool online = station_.poll();
        online_.store(online, std::memory_order_relaxed);
        const auto now = monotonic_ms();
        if (online && api_.configured() && !http_.running() && now >= next_http_start_) {
            next_http_start_ = now + WifiReconnect::retry_interval_ms;
            http_.start();
        } else if (!online && http_.running()) {
            http_.stop();
        }
    }

    void step_telegram() {
        if (online_.load(std::memory_order_relaxed)) {
            start_sntp();
            if (trusted_utc()) {
                telegram_->send_pending_pir_alert();
                if (monotonic_ms() >= next_telegram_poll_) {
                    const auto result = telegram_->poll_once();
                    telegram_polls.fetch_add(1, std::memory_order_relaxed);
                    if (result == TelegramOutcome::PollFailed) {
                        telegram_poll_errors.fetch_add(1, std::memory_order_relaxed);
                        poll_delay_ms_ = std::min<std::uint64_t>(60000, poll_delay_ms_ * 2);
                    } else {
                        poll_delay_ms_ = 1000;
                        if (result == TelegramOutcome::Sent) telegram_sent.fetch_add(1, std::memory_order_relaxed);
                        if (result == TelegramOutcome::SendFailed || result == TelegramOutcome::CameraUnavailable) {
                            telegram_send_errors.fetch_add(1, std::memory_order_relaxed);
                        }
                        if (result == TelegramOutcome::Ignored || result == TelegramOutcome::Expired ||
                            result == TelegramOutcome::Duplicate || result == TelegramOutcome::ControlRejected) {
                            telegram_rejected.fetch_add(1, std::memory_order_relaxed);
                        }
                    }
                    next_telegram_poll_ = monotonic_ms() + poll_delay_ms_;
                }
            }
        }
        persistence_.maintain(telegram_->checkpoint(), monotonic_ms());
    }

    DeviceIo& device_;
    CameraSnapshots& camera_;
    TelegramRecipient recipient_;
    bool want_telegram_;
    Station station_;
    DeviceApi api_;
    HttpServer http_;
    std::atomic<bool> online_{false};
    std::uint64_t next_http_start_ = 0;
    std::uint64_t next_telegram_poll_ = 0;
    std::uint64_t poll_delay_ms_ = 1000;
    HttpsTelegram transport_;
    NvsCheckpoint nvs_;
    OffsetPersistence persistence_;
    std::optional<TelegramCommands> telegram_;
};

std::optional<NetworkWorker> network;

}  // namespace

TelegramMetrics telegram_metrics() noexcept {
    return {telegram_running.load(std::memory_order_relaxed), telegram_polls.load(std::memory_order_relaxed),
            telegram_poll_errors.load(std::memory_order_relaxed), telegram_sent.load(std::memory_order_relaxed),
            telegram_send_errors.load(std::memory_order_relaxed), telegram_rejected.load(std::memory_order_relaxed)};
}

std::uint64_t monotonic_ms() { return static_cast<std::uint64_t>(esp_timer_get_time()) / 1000; }
std::uint32_t device_ticks_ms() { return static_cast<std::uint32_t>(monotonic_ms()); }

std::optional<std::int64_t> trusted_utc() {
    return utc_state.now(std::time(nullptr), monotonic_ms());
}

void start_sntp() {
    static bool started = false;
    if (!started) {
        esp_sntp_set_time_sync_notification_cb(on_clock_sync);
        configTime(0, 0, "pool.ntp.org", "time.cloudflare.com");
        started = true;
    }
}

std::optional<ArmSessionId> random_arm_session() {
    // Espressif requires an active entropy source. The station stays started
    // across association failures, but we fail closed while the radio is off.
    if (!WiFi.STA.started()) return std::nullopt;
    ArmSessionId bytes{};
    esp_fill_random(bytes.data(), bytes.size());
    const auto session = uuid_v4(bytes);
    return is_uuid_v4(session) ? std::optional<ArmSessionId>{session} : std::nullopt;
}

Station::Station(const NetworkConfig& config)
    : ssid_(config.wifi_ssid), password_(config.wifi_password), retries_(device_ticks_ms()) {}

bool Station::poll() {
    if (!ssid_ || !*ssid_ || !password_ || !*password_) return false;
    const auto now = device_ticks_ms();
    if (initialized_ && WiFi.status() == WL_CONNECTED) {
        retries_.should_attempt(WifiLink::Connected, now);
        return true;
    }
    if (!retries_.should_attempt(WifiLink::Disconnected, now)) return false;
    if (!initialized_) {
        WiFi.persistent(false);
        initialized_ = WiFi.mode(WIFI_STA);
        if (!initialized_) return false;
        WiFi.setAutoReconnect(false);
    }
    WiFi.disconnect(false, false);
    WiFi.begin(ssid_, password_);
    return false;
}

OffsetRead NvsCheckpoint::read(TelegramCheckpoint& checkpoint) noexcept {
    nvs_handle_t handle;
    const auto opened = nvs_open(offset_namespace, NVS_READONLY, &handle);
    if (opened == ESP_ERR_NVS_NOT_FOUND) return OffsetRead::Missing;
    if (opened != ESP_OK || !bot_id_) {
        if (opened == ESP_OK) nvs_close(handle);
        return OffsetRead::Error;
    }
    std::array<std::uint64_t, 4> record{};
    auto size = sizeof(record);
    const auto result = nvs_get_blob(handle, offset_key, record.data(), &size);
    nvs_close(handle);
    if (result == ESP_ERR_NVS_NOT_FOUND) return OffsetRead::Missing;
    constexpr auto signed_max = static_cast<std::uint64_t>(std::numeric_limits<std::int64_t>::max());
    if (result != ESP_OK || size != sizeof(record) || record[0] != checkpoint_format ||
        record[2] > signed_max || record[3] > signed_max) return OffsetRead::Error;
    if (record[1] != bot_id_) return OffsetRead::Missing;
    checkpoint = {static_cast<std::int64_t>(record[2]), static_cast<std::int64_t>(record[3])};
    return valid_checkpoint(checkpoint) ? OffsetRead::Loaded : OffsetRead::Error;
}

bool NvsCheckpoint::write(TelegramCheckpoint checkpoint) noexcept {
    if (!bot_id_ || !valid_checkpoint(checkpoint)) return false;
    nvs_handle_t handle;
    if (nvs_open(offset_namespace, NVS_READWRITE, &handle) != ESP_OK) return false;
    const std::array<std::uint64_t, 4> record{checkpoint_format, bot_id_,
        static_cast<std::uint64_t>(checkpoint.next_offset), static_cast<std::uint64_t>(checkpoint.last_update_at)};
    const bool saved = nvs_set_blob(handle, offset_key, record.data(), sizeof(record)) == ESP_OK &&
                       nvs_commit(handle) == ESP_OK;
    nvs_close(handle);
    return saved;
}

bool start_network(DeviceIo& device, CameraSnapshots& camera, NetworkConfig config) {
    if (network || !config.wifi_ssid || !*config.wifi_ssid || !config.wifi_password || !*config.wifi_password) {
        return false;
    }
    network.emplace(device, camera, config);
    if (network->start()) return true;
    network.reset();
    return false;
}

bool poll_local(DeviceIo& device) {
    return network ? network->poll_local() : device.poll();
}

}  // namespace securecam::esp32
