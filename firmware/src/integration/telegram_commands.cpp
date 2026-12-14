#include "integration/telegram_commands.h"

#include <limits>
#include <string>
#include <utility>

namespace securecam {
namespace {

// Telegram may choose a fresh random update_id after a week without updates.
// Six days exceeds its update retention window and clears the old sequence in time.
constexpr std::int64_t offset_idle_seconds = 6 * 24 * 60 * 60;
constexpr std::string_view whitespace = " \t\r\n";
constexpr std::string_view help =
    "/start — Karşılama\n/yardim — Komutlar\n/durum — Cihaz durumu\n"
    "/alarm_ac — Sistemi kur\n/alarm_kapat — Devre dışı bırak\n"
    "/sustur — Alarmı sustur\n/foto — Kameradan ham fotoğraf";

std::string_view trim(std::string_view text) {
    const auto first = text.find_first_not_of(whitespace);
    if (first == std::string_view::npos) {
        return {};
    }
    return text.substr(first, text.find_last_not_of(whitespace) - first + 1);
}

std::string status_message(const DeviceStatus& status) {
    std::string message = "Çalışma modu: ";
    message += status.mode == Mode::AiActive ? "AI_ACTIVE" : "STANDALONE";
    message += status.armed ? "\nSistem: Kurulu" : "\nSistem: Devre dışı";
    message += status.alarm_active ? "\nMantıksal alarm: Aktif" : "\nMantıksal alarm: Kapalı";
    message += status.camera_ok ? "\nKamera: Hazır" : "\nKamera: Kullanılamıyor";
    message += status.pir_state ? "\nPIR: HIGH" : "\nPIR: LOW";
    return message;
}

}  // namespace

TelegramCommands::TelegramCommands(DeviceIo& device, CameraSnapshots& camera, TelegramTransport& transport,
                                   TelegramRecipient recipient, TelegramClock clock, TelegramCheckpoint checkpoint)
    : device_(device), camera_(camera), transport_(transport), recipient_(recipient), clock_(clock),
      checkpoint_(checkpoint.next_offset > 0 && checkpoint.last_update_at > 0 ? checkpoint : TelegramCheckpoint{}) {}

std::optional<std::int64_t> TelegramCommands::trusted_now() {
    const auto now = clock_ ? clock_() : std::nullopt;
    if (!now || *now <= 0 || (last_time_ && *now < *last_time_)) {
        command_floor_.reset();
        return std::nullopt;
    }
    last_time_ = now;
    if (!command_floor_) {
        command_floor_ = now;
    }
    return now;
}

TelegramOutcome TelegramCommands::poll_once() {
    if (!recipient_.configured()) {
        return TelegramOutcome::NotConfigured;
    }
    const auto before = trusted_now();
    if (!before || *before < checkpoint_.last_update_at) {
        return TelegramOutcome::UntrustedTime;
    }
    if (checkpoint_.next_offset && *before - checkpoint_.last_update_at >= offset_idle_seconds) {
        checkpoint_ = {};
    }
    const auto response = transport_.get_updates(checkpoint_.next_offset);
    if (!response.ok) {
        return TelegramOutcome::PollFailed;
    }
    if (!response.update) {
        return TelegramOutcome::Idle;
    }
    const auto& update = *response.update;
    if (update.update_id <= 0 || update.update_id == std::numeric_limits<std::int64_t>::max()) {
        return TelegramOutcome::Ignored;
    }
    if (update.update_id < checkpoint_.next_offset) {
        return TelegramOutcome::Duplicate;
    }
    const auto now = trusted_now();
    if (!now) {
        return TelegramOutcome::UntrustedTime;
    }
    // Consume the update once, even when it is rejected or its response fails.
    checkpoint_ = {update.update_id + 1, *now};
    if (update.chat_type != TelegramChat::Private || update.chat_id != recipient_.chat_id ||
        update.user_id != recipient_.user_id) {
        return TelegramOutcome::Ignored;
    }
    if (update.message_date <= *command_floor_ || update.message_date > *now ||
        *now - update.message_date > max_command_age_seconds) {
        return TelegramOutcome::Expired;
    }
    return dispatch(update.text);
}

TelegramOutcome TelegramCommands::dispatch(std::string_view text) {
    if (text.size() > 128) {
        return reply(help);
    }
    text = trim(text);
    if (text.substr(0, text.find_first_of(whitespace)) == "/start") {
        std::string welcome = "SecureCam AI'a hoş geldiniz.\n";
        welcome += help;
        return reply(welcome);
    }
    if (text == "/yardim") {
        return reply(help);
    }
    if (text == "/durum") {
        return reply(status_message(device_.status()));
    }
    if (text == "/alarm_ac") {
        return control(Action::Arm, "Sistem kuruldu.");
    }
    if (text == "/alarm_kapat") {
        return control(Action::Disarm, "Sistem devre dışı bırakıldı.");
    }
    if (text == "/sustur") {
        return control(Action::Silence, "Mantıksal alarm kapatıldı. Kurulum durumu korundu.");
    }
    if (text == "/foto") {
        return send_photo("SecureCam AI · Kameradan ham fotoğraf", device_.status().camera_ok);
    }
    std::string message = "Komut tanınmadı.\n";
    message += help;
    return reply(message);
}

TelegramOutcome TelegramCommands::control(Action action, std::string_view success) {
    const auto result = device_.control({action});
    return result.result == ControlResult::Applied
        ? reply(success)
        : reply("Komut uygulanamadı.", TelegramOutcome::ControlRejected);
}

TelegramOutcome TelegramCommands::reply(std::string_view message, TelegramOutcome accepted) {
    return transport_.send_message(recipient_.chat_id, message) ? accepted : TelegramOutcome::SendFailed;
}

TelegramOutcome TelegramCommands::send_photo(std::string_view caption, bool camera_ok) {
    auto jpeg = camera_ok ? camera_.try_capture() : std::nullopt;
    if (!jpeg) {
        return reply("Kamera meşgul veya kullanılamıyor.", TelegramOutcome::CameraUnavailable);
    }
    return transport_.send_photo(recipient_.chat_id, std::move(*jpeg), caption)
        ? TelegramOutcome::Sent : TelegramOutcome::SendFailed;
}

bool TelegramCommands::poll_device() {
    const auto sample = device_.poll_with_status();
    if (sample.alarm_started && recipient_.configured() && sample.status.arm_session_id) {
        const std::lock_guard<std::mutex> lock(alert_lock_);
        pending_alert_ = PirAlert{sample.status.uptime_ms, *sample.status.arm_session_id};
    }
    return sample.alarm_started;
}

TelegramOutcome TelegramCommands::send_pending_pir_alert() {
    std::optional<PirAlert> alert;
    {
        const std::lock_guard<std::mutex> lock(alert_lock_);
        alert = std::exchange(pending_alert_, std::nullopt);
    }
    if (!alert) {
        return TelegramOutcome::Idle;
    }
    const auto status = device_.status();
    if (status.mode != Mode::Standalone || status.arm_session_id != alert->session ||
        status.uptime_ms - alert->started_ms > max_alert_age_ms) {
        return TelegramOutcome::Expired;
    }
    if (!trusted_now()) {
        return TelegramOutcome::UntrustedTime;
    }
    return send_photo("SecureCam AI · PIR hareket algıladı (STANDALONE) · Ham fotoğraf", status.camera_ok);
}

}  // namespace securecam
