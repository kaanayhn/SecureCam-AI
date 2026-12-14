#include <atomic>
#include <chrono>
#include <future>
#include <limits>
#include <utility>
#include <vector>

#include "integration/telegram_commands.h"
#include "native_tests.h"

namespace {

using namespace securecam;
using namespace std::chrono_literals;
using Outcome = TelegramOutcome;

constexpr TelegramRecipient authorized{(std::int64_t{1} << 41) + 17, (std::int64_t{1} << 41) + 17};
constexpr std::int64_t boot_time = 1'000'000;
std::atomic<std::uint32_t> tick_ms{0};
std::atomic<std::int64_t> utc{boot_time};
unsigned char session_number = 0;

std::uint32_t ticks() { return tick_ms; }
std::optional<std::int64_t> clock_time() {
    const auto now = utc.load();
    return now > 0 ? std::make_optional(now) : std::nullopt;
}
std::optional<ArmSessionId> generate() {
    ArmSessionId id{};
    id[6] = 0x40;
    id[8] = 0x80;
    id.back() = ++session_number;
    return id;
}
std::optional<ArmSessionId> no_session() { return std::nullopt; }

struct FakePir final : PirInput {
    bool active = false;
    bool high() noexcept override { return active; }
};

struct FakeBuzzer final : BuzzerOutput {
    std::atomic<bool> active{false};
    void set_active(bool value) noexcept override { active = value; }
};

struct FakeCamera final : CameraSource {
    int captures = 0;
    int releases = 0;
    bool failure = false;
    bool releases_correct_frame = true;
    std::optional<CameraFrame> capture_jpeg() noexcept override {
        ++captures;
        if (failure) {
            return std::nullopt;
        }
        const auto data = native_test_jpeg();
        return CameraFrame{reinterpret_cast<const std::uint8_t*>(data.data()), data.size(), this};
    }
    void release(CameraFrame frame) noexcept override {
        ++releases;
        releases_correct_frame = releases_correct_frame && frame.handle == this;
    }
};

struct FakeTransport final : TelegramTransport {
    struct Delivery {
        std::int64_t chat;
        std::string text;
        std::string jpeg;
    };

    TelegramPollReply next{true};
    std::vector<std::int64_t> offsets;
    std::vector<Delivery> deliveries;
    bool send_ok = true;
    bool lose_clock_on_poll = false;
    std::promise<void>* photo_started = nullptr;
    std::shared_future<void> release_photo;

    TelegramPollReply get_updates(std::int64_t offset) noexcept override {
        offsets.push_back(offset);
        if (lose_clock_on_poll) {
            utc = 0;
        }
        return std::exchange(next, {true});
    }
    bool send_message(std::int64_t chat, std::string_view text) noexcept override {
        deliveries.push_back({chat, std::string(text), {}});
        return send_ok;
    }
    bool send_photo(std::int64_t chat, JpegLease jpeg, std::string_view caption) noexcept override {
        if (photo_started) {
            photo_started->set_value();
            release_photo.wait();
        }
        deliveries.push_back({chat, std::string(caption),
                              {reinterpret_cast<const char*>(jpeg.data()), jpeg.size()}});
        return send_ok;
    }
};

TelegramUpdate message(std::int64_t id, std::string_view text, std::int64_t date = boot_time + 1) {
    return {id, date, authorized.chat_id, authorized.user_id, TelegramChat::Private, text};
}

struct Fixture {
    static TickSource reset() {
        tick_ms = 0;
        utc = boot_time;
        session_number = 0;
        return ticks;
    }
    FakePir pir;
    FakeBuzzer buzzer;
    FakeCamera camera;
    CameraSnapshots photos{camera};
    FakeTransport transport;
    DeviceIo device;
    TelegramCommands telegram;

    explicit Fixture(TelegramRecipient recipient = authorized, TelegramCheckpoint checkpoint = {},
                     SessionGenerator sessions = generate)
        : device(reset(), sessions, pir, buzzer),
          telegram(device, photos, transport, recipient, clock_time, checkpoint) {}

    void start() {
        CHECK(telegram.poll_once() == Outcome::Idle);
        utc = boot_time + 1;
    }
    Outcome command(TelegramUpdate update) {
        transport.next = {true, update};
        return telegram.poll_once();
    }
    Outcome command(std::int64_t id, std::string_view text) { return command(message(id, text)); }
    void start_pir_alarm() {
        CHECK(device.control({Action::Arm}).result == ControlResult::Applied);
        tick_ms = 10000;
        pir.active = true;
        CHECK(telegram.poll_device() && buzzer.active);
    }
};

void authorized_private_64_bit_identity_receives_response() {
    Fixture f;
    f.start();
    CHECK(f.command(500, "/durum") == Outcome::Sent);
    CHECK(f.transport.deliveries.size() == 1 && f.transport.deliveries[0].chat == authorized.chat_id);
    CHECK(f.telegram.checkpoint().next_offset == 501);
}

void wrong_user_never_controls_or_receives_photo() {
    Fixture f;
    f.start();
    auto update = message(1, "/alarm_ac");
    update.user_id ^= (std::int64_t{1} << 40);
    CHECK(f.command(update) == Outcome::Ignored);
    update.update_id = 2;
    update.text = "/foto";
    CHECK(f.command(update) == Outcome::Ignored);
    CHECK(!f.device.status().armed && f.transport.deliveries.empty() && f.camera.captures == 0);
}

void wrong_chat_never_receives_status_or_controls() {
    Fixture f;
    f.start();
    auto update = message(1, "/durum");
    update.chat_id ^= (std::int64_t{1} << 40);
    CHECK(f.command(update) == Outcome::Ignored);
    update.update_id = 2;
    update.text = "/alarm_ac";
    CHECK(f.command(update) == Outcome::Ignored);
    CHECK(f.transport.deliveries.empty() && !f.device.status().armed);
}

void groups_channels_and_updates_without_a_message_are_ignored() {
    Fixture f;
    f.start();
    std::int64_t id = 0;
    for (auto chat : {TelegramChat::Group, TelegramChat::Channel, TelegramChat::Unknown}) {
        auto update = message(++id, "/alarm_ac");
        update.chat_type = chat;
        CHECK(f.command(update) == Outcome::Ignored);
    }
    CHECK(f.transport.deliveries.empty() && !f.device.status().armed);
    CHECK(f.telegram.checkpoint().next_offset == 4);
}

void missing_identity_disables_transport_but_leaves_local_alarm() {
    for (const auto identity : {TelegramRecipient{authorized.chat_id, 0},
                               TelegramRecipient{0, authorized.user_id}}) {
        Fixture f(identity);
        CHECK(f.command(1, "/alarm_ac") == Outcome::NotConfigured);
        CHECK(!f.device.status().armed && f.transport.offsets.empty());
        f.start_pir_alarm();
        CHECK(f.telegram.send_pending_pir_alert() == Outcome::Idle);
        CHECK(f.transport.deliveries.empty() && f.buzzer.active);
    }
}

void start_and_help_list_all_commands_in_turkish() {
    Fixture f;
    f.start();
    CHECK(f.command(1, "/start launch-data") == Outcome::Sent);
    CHECK(f.transport.deliveries.back().text.find("hoş geldiniz") != std::string::npos);
    CHECK(f.transport.deliveries.back().text.find("launch-data") == std::string::npos);
    CHECK(f.command(2, " /yardim\n") == Outcome::Sent);
    for (const auto command : {"/start", "/yardim", "/durum", "/alarm_ac", "/alarm_kapat", "/sustur", "/foto"}) {
        CHECK(f.transport.deliveries.back().text.find(command) != std::string::npos);
    }
}

void status_uses_real_mode_arming_alarm_camera_and_pir() {
    Fixture f;
    f.start();
    CHECK(f.command(1, "/durum") == Outcome::Sent);
    const auto first = f.transport.deliveries.back().text;
    CHECK(first == "Çalışma modu: STANDALONE\nSistem: Devre dışı\nMantıksal alarm: Kapalı\nKamera: Kullanılamıyor\nPIR: LOW");
    f.start_pir_alarm();
    f.device.set_camera_ok(true);
    f.device.heartbeat();
    CHECK(f.command(2, "/durum") == Outcome::Sent);
    CHECK(f.transport.deliveries.back().text ==
          "Çalışma modu: AI_ACTIVE\nSistem: Kurulu\nMantıksal alarm: Aktif\nKamera: Hazır\nPIR: HIGH");
}

void arm_never_starts_buzzer_and_repeated_arm_keeps_session() {
    Fixture f;
    f.start();
    CHECK(f.command(1, "/alarm_ac") == Outcome::Sent);
    const auto session = f.device.status().arm_session_id;
    CHECK(session && !f.buzzer.active);
    CHECK(f.command(2, "/alarm_ac") == Outcome::Sent);
    CHECK(f.device.status().arm_session_id == session && !f.buzzer.active);
}

void disarm_closes_alarm_and_invalidates_arm_session() {
    Fixture f;
    f.start();
    f.start_pir_alarm();
    CHECK(f.command(1, "/alarm_kapat") == Outcome::Sent);
    CHECK(!f.device.status().armed && !f.device.status().arm_session_id && !f.buzzer.active);
    CHECK(f.telegram.send_pending_pir_alert() == Outcome::Expired);
}

void silence_closes_alarm_but_keeps_arm_session() {
    Fixture f;
    f.start();
    f.start_pir_alarm();
    const auto session = f.device.status().arm_session_id;
    CHECK(f.command(1, "/sustur") == Outcome::Sent);
    CHECK(f.device.status().armed && f.device.status().arm_session_id == session && !f.buzzer.active);
}

void unsuccessful_arm_reports_failure() {
    Fixture f(authorized, {}, no_session);
    f.start();
    CHECK(f.command(1, "/alarm_ac") == Outcome::ControlRejected);
    CHECK(!f.device.status().armed && f.transport.deliveries.back().text == "Komut uygulanamadı.");
}

void foto_sends_raw_jpeg_and_releases_frame_once() {
    Fixture f;
    f.start();
    f.device.set_camera_ok(true);
    CHECK(f.command(1, "/foto") == Outcome::Sent);
    CHECK(f.transport.deliveries.back().jpeg == native_test_jpeg());
    CHECK(f.transport.deliveries.back().text.find("ham fotoğraf") != std::string::npos);
    CHECK(f.camera.captures == 1 && f.camera.releases == 1 && f.camera.releases_correct_frame);
}

void busy_unhealthy_and_failed_cameras_report_unavailable() {
    Fixture f;
    f.start();
    CHECK(f.command(1, "/foto") == Outcome::CameraUnavailable && f.camera.captures == 0);
    f.device.set_camera_ok(true);
    {
        auto taken = f.photos.try_capture();
        CHECK(taken);
        CHECK(f.command(2, "/foto") == Outcome::CameraUnavailable && f.camera.captures == 1);
        CHECK(f.camera.releases == 0);
    }
    f.camera.failure = true;
    CHECK(f.command(3, "/foto") == Outcome::CameraUnavailable);
    CHECK(f.camera.releases == 1 && f.camera.captures == 2);
    for (const auto& response : f.transport.deliveries) {
        CHECK(response.text.find("Kamera meşgul veya kullanılamıyor") != std::string::npos);
        CHECK(response.jpeg.empty());
    }
}

void unsupported_commands_return_help_without_echo_or_state_change() {
    Fixture f;
    f.start();
    CHECK(f.command(1, "/alarm_ac external-argument") == Outcome::Sent);
    CHECK(f.command(2, "/token private-input") == Outcome::Sent);
    CHECK(f.command(3, std::string(129, 'x')) == Outcome::Sent);
    CHECK(!f.device.status().armed && f.camera.captures == 0);
    const auto reply = f.transport.deliveries[1].text;
    CHECK(reply.find("Komut tanınmadı") != std::string::npos && reply.find("private-input") == std::string::npos);
}

void duplicate_after_send_error_does_not_arm_again() {
    Fixture f;
    f.start();
    f.transport.send_ok = false;
    CHECK(f.command(5, "/alarm_ac") == Outcome::SendFailed);
    CHECK(f.device.status().armed && f.telegram.checkpoint().next_offset == 6);
    f.device.control({Action::Disarm});
    f.transport.send_ok = true;
    CHECK(f.command(5, "/alarm_ac") == Outcome::Duplicate);
    CHECK(f.command(4, "/alarm_ac") == Outcome::Duplicate);
    CHECK(!f.device.status().armed && f.transport.deliveries.size() == 1 && f.transport.offsets.back() == 6);
}

void expired_and_future_commands_are_rejected_at_correct_boundaries() {
    Fixture f;
    f.start();
    utc = boot_time + 100;
    CHECK(f.command(message(1, "/alarm_ac", boot_time + 39)) == Outcome::Expired);
    CHECK(f.command(message(2, "/alarm_ac", boot_time + 101)) == Outcome::Expired);
    CHECK(!f.device.status().armed);
    CHECK(f.command(message(3, "/alarm_ac", boot_time + 40)) == Outcome::Sent && f.device.status().armed);
    CHECK(f.transport.deliveries.size() == 1);
}

void restored_cursor_and_boot_cutoff_drop_queued_arm_and_disarm() {
    Fixture f(authorized, {10, boot_time - 4});
    // An update at or before the first trusted second cannot change boot state.
    CHECK(f.command(message(10, "/alarm_ac", boot_time)) == Outcome::Expired);
    CHECK(!f.device.status().armed && f.transport.offsets.front() == 10);
    CHECK(f.device.control({Action::Arm}).result == ControlResult::Applied);
    utc = boot_time + 1;
    CHECK(f.command(message(11, "/alarm_kapat", boot_time - 1)) == Outcome::Expired);
    CHECK(f.device.status().armed);
    CHECK(f.command(12, "/alarm_kapat") == Outcome::Sent && !f.device.status().armed);
}

void untrusted_or_rolled_back_clock_blocks_mutation_and_resets_cutoff() {
    Fixture f;
    utc = 0;
    CHECK(f.command(1, "/alarm_ac") == Outcome::UntrustedTime);
    CHECK(f.transport.offsets.empty() && !f.device.status().armed);
    utc = boot_time;
    CHECK(f.telegram.poll_once() == Outcome::Expired);
    CHECK(f.telegram.checkpoint().next_offset == 2 && !f.device.status().armed);
    utc = boot_time + 1;
    f.transport.lose_clock_on_poll = true;
    CHECK(f.command(2, "/alarm_ac") == Outcome::UntrustedTime);
    CHECK(f.telegram.checkpoint().next_offset == 2 && !f.device.status().armed);
    f.transport.lose_clock_on_poll = false;
    utc = boot_time;
    CHECK(f.command(2, "/alarm_ac") == Outcome::UntrustedTime);
    utc = boot_time + 2;
    CHECK(f.command(2, "/alarm_ac") == Outcome::Expired && !f.device.status().armed);
    CHECK(f.transport.deliveries.empty());
}

void poll_failure_does_not_advance_offset_and_later_poll_can_recover() {
    Fixture f;
    f.start();
    f.transport.next = {false, message(5, "/alarm_ac")};
    CHECK(f.telegram.poll_once() == Outcome::PollFailed);
    CHECK(f.telegram.checkpoint().next_offset == 0 && !f.device.status().armed);
    CHECK(f.command(5, "/alarm_ac") == Outcome::Sent && f.device.status().armed);
    const auto bad = std::numeric_limits<std::int64_t>::max();
    CHECK(f.command(bad, "/alarm_kapat") == Outcome::Ignored);
    CHECK(f.telegram.checkpoint().next_offset == 6 && f.device.status().armed);
}

void cursor_resets_before_random_update_sequence_after_long_idle() {
    constexpr auto six_days = 6 * 24 * 60 * 60;
    Fixture f(authorized, {900, boot_time - six_days + 1});
    CHECK(f.telegram.poll_once() == Outcome::Idle && f.transport.offsets.back() == 900);
    utc = boot_time + 1;
    CHECK(f.command(42, "/alarm_ac") == Outcome::Sent);
    CHECK(f.transport.offsets.back() == 0 && f.telegram.checkpoint().next_offset == 43);
}

void standalone_pir_creates_one_photo_job_without_network_in_local_poll() {
    Fixture f;
    f.start();
    f.device.set_camera_ok(true);
    f.start_pir_alarm();
    CHECK(f.camera.captures == 0 && f.transport.deliveries.empty());
    CHECK(!f.telegram.poll_device());
    CHECK(f.telegram.send_pending_pir_alert() == Outcome::Sent);
    CHECK(f.transport.deliveries.back().text.find("PIR hareket") != std::string::npos);
    CHECK(f.camera.captures == 1 && f.camera.releases == 1);
    tick_ms = 40000;
    CHECK(!f.telegram.poll_device());
    CHECK(f.telegram.send_pending_pir_alert() == Outcome::Idle && f.transport.deliveries.size() == 1);
}

void ai_active_pir_does_not_create_a_job_or_trigger_alarm() {
    Fixture f;
    f.start();
    CHECK(f.command(1, "/alarm_ac") == Outcome::Sent);
    f.device.heartbeat();
    tick_ms = 10000;
    f.pir.active = true;
    CHECK(!f.telegram.poll_device() && !f.buzzer.active);
    tick_ms = 15000;
    CHECK(!f.telegram.poll_device() && !f.buzzer.active);
    CHECK(f.telegram.send_pending_pir_alert() == Outcome::Idle && f.camera.captures == 0);
}

void standalone_transport_or_camera_failure_does_not_affect_local_alarm() {
    for (const auto camera_fails : {false, true}) {
        Fixture f;
        f.start();
        f.device.set_camera_ok(true);
        f.camera.failure = camera_fails;
        f.transport.send_ok = camera_fails;
        f.start_pir_alarm();
        CHECK(f.telegram.send_pending_pir_alert() ==
              (camera_fails ? Outcome::CameraUnavailable : Outcome::SendFailed));
        CHECK(f.buzzer.active && f.camera.releases == (camera_fails ? 0 : 1));
        CHECK(f.telegram.send_pending_pir_alert() == Outcome::Idle);
        tick_ms = 15000;
        CHECK(!f.telegram.poll_device() && !f.buzzer.active);
    }
}

void delayed_photo_does_not_hold_device_or_pir_queue_locks() {
    Fixture f;
    f.start();
    f.device.set_camera_ok(true);
    f.start_pir_alarm();
    std::promise<void> started;
    auto started_future = started.get_future();
    std::promise<void> finish;
    f.transport.photo_started = &started;
    f.transport.release_photo = finish.get_future().share();
    auto sender = std::async(std::launch::async, [&] { return f.telegram.send_pending_pir_alert(); });
    if (started_future.wait_for(2s) != std::future_status::ready) {
        finish.set_value();
        CHECK(false);
    }
    tick_ms = 15000;
    auto local = std::async(std::launch::async, [&] {
        f.telegram.poll_device();
        const bool timer_expired = !f.buzzer.active;
        tick_ms = 39999;
        f.pir.active = false;
        f.telegram.poll_device();
        tick_ms = 40000;
        f.pir.active = true;
        return f.telegram.poll_device() && timer_expired;
    });
    const bool local_finished = local.wait_for(2s) == std::future_status::ready;
    const bool camera_busy = !f.photos.try_capture();
    finish.set_value();
    CHECK(local_finished && local.get() && camera_busy);
    CHECK(sender.get() == Outcome::Sent && f.camera.releases == 1);
    f.transport.photo_started = nullptr;
    CHECK(f.telegram.send_pending_pir_alert() == Outcome::Sent && f.camera.releases == 2);
}

void stale_pir_job_and_rearmed_session_never_send_a_photo() {
    for (const auto rearm : {false, true}) {
        Fixture f;
        f.start();
        f.device.set_camera_ok(true);
        f.start_pir_alarm();
        if (rearm) {
            f.device.control({Action::Disarm});
            f.device.control({Action::Arm});
        } else {
            tick_ms = 20001;
        }
        CHECK(f.telegram.send_pending_pir_alert() == Outcome::Expired);
        CHECK(f.camera.captures == 0 && f.transport.deliveries.empty());
    }
}

}  // namespace

#define CASE(name) {#name, name}

TestTotals run_telegram_cases() {
    return run_cases({
        CASE(authorized_private_64_bit_identity_receives_response),
        CASE(wrong_user_never_controls_or_receives_photo),
        CASE(wrong_chat_never_receives_status_or_controls),
        CASE(groups_channels_and_updates_without_a_message_are_ignored),
        CASE(missing_identity_disables_transport_but_leaves_local_alarm),
        CASE(start_and_help_list_all_commands_in_turkish),
        CASE(status_uses_real_mode_arming_alarm_camera_and_pir),
        CASE(arm_never_starts_buzzer_and_repeated_arm_keeps_session),
        CASE(disarm_closes_alarm_and_invalidates_arm_session),
        CASE(silence_closes_alarm_but_keeps_arm_session),
        CASE(unsuccessful_arm_reports_failure),
        CASE(foto_sends_raw_jpeg_and_releases_frame_once),
        CASE(busy_unhealthy_and_failed_cameras_report_unavailable),
        CASE(unsupported_commands_return_help_without_echo_or_state_change),
        CASE(duplicate_after_send_error_does_not_arm_again),
        CASE(expired_and_future_commands_are_rejected_at_correct_boundaries),
        CASE(restored_cursor_and_boot_cutoff_drop_queued_arm_and_disarm),
        CASE(untrusted_or_rolled_back_clock_blocks_mutation_and_resets_cutoff),
        CASE(poll_failure_does_not_advance_offset_and_later_poll_can_recover),
        CASE(cursor_resets_before_random_update_sequence_after_long_idle),
        CASE(standalone_pir_creates_one_photo_job_without_network_in_local_poll),
        CASE(ai_active_pir_does_not_create_a_job_or_trigger_alarm),
        CASE(standalone_transport_or_camera_failure_does_not_affect_local_alarm),
        CASE(delayed_photo_does_not_hold_device_or_pir_queue_locks),
        CASE(stale_pir_job_and_rearmed_session_never_send_a_photo),
    });
}
