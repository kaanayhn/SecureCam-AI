#include <iostream>
#include <limits>
#include <string>

#include "core/device_state.h"
#include "native_tests.h"

namespace {

using namespace securecam;
using Result = ControlResult;

ArmSessionId session_id(std::uint8_t number) {
    ArmSessionId id{};
    id[6] = 0x40;
    id[8] = 0x80;
    id[15] = number;
    return id;
}

std::optional<ArmSessionId> next_session() {
    static std::uint8_t number = 0;
    return session_id(++number);
}

std::optional<ArmSessionId> repeated_session() { return session_id(1); }
std::optional<ArmSessionId> unavailable_session() { return std::nullopt; }

struct Fixture {
    DeviceState device{0, next_session};

    ArmSessionId arm(std::uint32_t now = 0) {
        CHECK(device.control({Action::Arm}, now) == Result::Applied);
        return device.status(now).arm_session_id.value();
    }

    Result trigger(std::uint32_t now, std::string_view event = "event-1") {
        return device.control({Action::TriggerAlarm, event, device.status(now).arm_session_id}, now);
    }
};

void boot_is_disarmed_and_standalone() {
    DeviceState device(1234, next_session);
    const auto status = device.status(1234);
    CHECK(status.mode == Mode::Standalone && !status.armed && !status.alarm_active);
    CHECK(!status.arm_session_id && !status.camera_ok && !status.pir_state && status.uptime_ms == 0);
    CHECK(device.status(1244).uptime_ms == 10);
}

void camera_health_is_supplied_by_the_adapter() {
    Fixture f;
    f.device.set_camera_ok(true);
    CHECK(f.device.status(0).camera_ok);
    f.device.set_camera_ok(false);
    CHECK(!f.device.status(0).camera_ok);
}

void heartbeat_enables_ai_and_expires_at_boundary() {
    Fixture f;
    f.device.heartbeat(100);
    CHECK(f.device.status(100).mode == Mode::AiActive);
    CHECK(f.device.status(15099).mode == Mode::AiActive);
    CHECK(f.device.status(15100).mode == Mode::Standalone);
    f.device.heartbeat(15101);
    CHECK(f.device.status(15101).mode == Mode::AiActive);
}

void heartbeat_renews_deadline_and_preserves_session() {
    Fixture f;
    const auto session = f.arm();
    f.device.heartbeat(1);
    f.device.heartbeat(15000);
    const auto before = f.device.status(29999);
    CHECK(before.mode == Mode::AiActive && before.armed && before.arm_session_id == session);
    const auto after = f.device.status(30000);
    CHECK(after.mode == Mode::Standalone && after.armed && after.arm_session_id == session);
}

void arm_disarm_and_silence_manage_session() {
    Fixture f;
    const auto first = f.arm();
    CHECK(f.arm(1) == first);
    CHECK(f.device.control({Action::Silence}, 2) == Result::Applied);
    CHECK(f.device.status(2).arm_session_id == first);
    CHECK(f.device.control({Action::Disarm}, 3) == Result::Applied);
    CHECK(!f.device.status(3).armed && !f.device.status(3).arm_session_id);
    CHECK(f.arm(4) != first);
}

void restart_uses_a_fresh_session() {
    Fixture f;
    const auto previous_boot = f.arm();
    Fixture reboot;
    CHECK(!reboot.device.status(0).arm_session_id);
    CHECK(reboot.arm() != previous_boot);
    reboot.device.heartbeat(0);
    CHECK(reboot.device.control({Action::TriggerAlarm, "stale", previous_boot}, 0) ==
          Result::ArmSessionMismatch);
}

void arm_fails_closed_if_id_generation_fails_or_repeats() {
    DeviceState unavailable(0, unavailable_session);
    CHECK(unavailable.control({Action::Arm}, 0) == Result::SessionUnavailable);
    CHECK(!unavailable.status(0).armed);
    DeviceState repeated(0, repeated_session);
    CHECK(repeated.control({Action::Arm}, 0) == Result::Applied);
    CHECK(repeated.control({Action::Disarm}, 1) == Result::Applied);
    CHECK(repeated.control({Action::Arm}, 2) == Result::SessionUnavailable);
    CHECK(!repeated.status(2).arm_session_id);
}

void stale_session_and_rewrapped_event_are_rejected() {
    Fixture f;
    const auto first = f.arm();
    f.device.heartbeat(0);
    CHECK(f.trigger(0, "old-event") == Result::Applied);
    CHECK(f.device.control({Action::Disarm}, 1) == Result::Applied);
    const auto second = f.arm(2);
    CHECK(second != first);
    CHECK(f.device.control({Action::TriggerAlarm, "fresh-event", first}, 2) ==
          Result::ArmSessionMismatch);
    CHECK(f.trigger(2, "old-event") == Result::ArmSessionMismatch);
    CHECK(!f.device.status(2).alarm_active);
    CHECK(f.trigger(2, "fresh-event") == Result::Applied);
}

void disarmed_and_standalone_reject_new_ai_alarm() {
    Fixture f;
    const auto session = f.arm();
    CHECK(f.trigger(0) == Result::AlarmUnavailable);
    CHECK(f.device.control({Action::Disarm}, 1) == Result::Applied);
    f.device.heartbeat(1);
    CHECK(f.device.control({Action::TriggerAlarm, "event", session}, 1) == Result::ArmSessionMismatch);
    CHECK(!f.device.status(1).alarm_active);
}

void ai_alarm_expires_at_five_seconds() {
    Fixture f;
    f.arm();
    f.device.heartbeat(0);
    CHECK(f.trigger(5) == Result::Applied && f.device.status(5).alarm_active);
    CHECK(f.device.status(5004).alarm_active);
    CHECK(!f.device.status(5005).alarm_active && f.device.status(5005).armed);
}

void silence_and_disarm_stop_active_alarm() {
    Fixture f;
    const auto session = f.arm();
    f.device.heartbeat(0);
    CHECK(f.trigger(1) == Result::Applied);
    CHECK(f.device.control({Action::Silence}, 2) == Result::Applied);
    CHECK(!f.device.status(2).alarm_active && f.device.status(2).arm_session_id == session);
    CHECK(f.trigger(3, "next") == Result::Applied && f.device.status(3).alarm_active);
    CHECK(f.device.control({Action::Disarm}, 4) == Result::Applied);
    CHECK(!f.device.status(4).alarm_active && !f.device.status(4).armed);
}

void duplicate_never_extends_or_restarts_alarm() {
    Fixture f;
    f.arm();
    f.device.heartbeat(0);
    CHECK(f.trigger(0) == Result::Applied);
    CHECK(f.trigger(4999, "  event-1\t") == Result::Duplicate && f.device.status(4999).alarm_active);
    CHECK(f.trigger(5000) == Result::Duplicate && !f.device.status(5000).alarm_active);
    CHECK(f.trigger(15000) == Result::Duplicate && !f.device.status(15000).alarm_active);
    CHECK(f.trigger(15000, "unknown") == Result::AlarmUnavailable);
}

void distinct_event_during_alarm_is_remembered_without_extending_it() {
    Fixture f;
    f.arm();
    f.device.heartbeat(0);
    CHECK(f.trigger(0) == Result::Applied);
    CHECK(f.trigger(4999, "second") == Result::Applied);
    CHECK(!f.device.status(5000).alarm_active);
    CHECK(f.trigger(5000, "second") == Result::Duplicate && !f.device.status(5000).alarm_active);
}

void invalid_commands_do_not_start_alarm() {
    Fixture f;
    f.arm();
    f.device.heartbeat(0);
    CHECK(f.trigger(0, "") == Result::InvalidEventId);
    CHECK(f.trigger(0, " \t") == Result::InvalidEventId);
    CHECK(f.trigger(0, std::string(129, 'x')) == Result::InvalidEventId);
    CHECK(f.device.control({Action::TriggerAlarm, "valid"}, 0) == Result::MissingArmSession);
    CHECK(f.device.control({static_cast<Action>(-1)}, 0) == Result::InvalidAction);
    CHECK(!f.device.status(0).alarm_active);
}

void event_validation_accepts_trimmed_unicode_and_full_byte_limit() {
    const std::string face = "\xf0\x9f\x98\x80";
    std::string max_id;
    for (std::size_t count = 0; count < EventHistory::max_codepoints; ++count) {
        max_id += face;
    }
    const auto padded = "\xc2\xa0" + max_id + "\xe3\x80\x80";
    CHECK(normalize_event_id(padded) == std::string_view(max_id));
    CHECK(!normalize_event_id(max_id + face));
    Fixture f;
    f.arm();
    f.device.heartbeat(0);
    CHECK(f.trigger(0, padded) == Result::Applied);
    CHECK(f.trigger(0, max_id) == Result::Duplicate);
}

void event_validation_rejects_malformed_utf8_and_counts_internal_spaces() {
    CHECK(!normalize_event_id("\xc0\xaf"));
    CHECK(!normalize_event_id("\xe2\x82"));
    CHECK(!normalize_event_id("\xef" "AB"));
    CHECK(!normalize_event_id("\xed\xa0\x80"));
    CHECK(!normalize_event_id("\xf4\x90\x80\x80"));
    CHECK(!normalize_event_id("a" + std::string(127, ' ') + "b"));
    CHECK(normalize_event_id(std::string_view("a\0b", 3)).value().size() == 3);
}

void history_is_bounded_and_evicts_in_insertion_order() {
    EventHistory entries;
    const auto first = session_id(1);
    const auto second = session_id(2);
    CHECK(entries.find("0", first) == EventHistory::Match::Missing);
    for (std::size_t index = 0; index < EventHistory::capacity; ++index) {
        entries.remember(std::to_string(index), first);
    }
    CHECK(entries.size() == EventHistory::capacity);
    CHECK(entries.find("0", first) == EventHistory::Match::CurrentSession);
    CHECK(entries.find("0", second) == EventHistory::Match::PreviousSession);
    entries.remember("new", second);
    CHECK(entries.size() == EventHistory::capacity);
    CHECK(entries.find("0", first) == EventHistory::Match::Missing);
    CHECK(entries.find("1", first) == EventHistory::Match::CurrentSession);
    CHECK(entries.find("new", second) == EventHistory::Match::CurrentSession);
    entries.remember("newer", second);
    CHECK(entries.find("1", first) == EventHistory::Match::Missing);
}

void pir_warmup_consumes_edges_and_exact_boundary_allows_a_new_edge() {
    Fixture f;
    f.arm();
    CHECK(!f.device.sample_pir(true, 9999));
    CHECK(!f.device.sample_pir(true, 10000));
    CHECK(f.device.status(10000).pir_state && !f.device.status(10000).alarm_active);
    CHECK(!f.device.sample_pir(false, 10000));
    CHECK(f.device.sample_pir(true, 10000));
    CHECK(f.device.status(10000).alarm_active);
}

void pir_held_high_never_repeats() {
    Fixture f;
    f.arm();
    CHECK(f.device.sample_pir(true, 10000));
    CHECK(!f.device.status(15000).alarm_active);
    CHECK(!f.device.sample_pir(true, 40000));
    CHECK(!f.device.status(40000).alarm_active);
}

void pir_cooldown_blocks_until_a_fresh_eligible_edge() {
    Fixture f;
    f.arm();
    CHECK(f.device.sample_pir(true, 10000));
    CHECK(!f.device.sample_pir(false, 39998));
    CHECK(!f.device.sample_pir(true, 39999));
    CHECK(!f.device.sample_pir(true, 40000));
    CHECK(!f.device.sample_pir(false, 40000));
    CHECK(f.device.sample_pir(true, 40000));
}

void pir_high_while_disarmed_is_not_replayed_after_arm() {
    Fixture f;
    CHECK(!f.device.sample_pir(true, 10000));
    f.arm(10001);
    CHECK(!f.device.sample_pir(true, 10001));
    CHECK(!f.device.sample_pir(false, 10002));
    CHECK(f.device.sample_pir(true, 10003));
}

void pir_high_in_ai_mode_is_not_replayed_at_fallback() {
    Fixture f;
    const auto session = f.arm();
    f.device.heartbeat(0);
    CHECK(!f.device.sample_pir(true, 10000));
    CHECK(!f.device.sample_pir(true, 15000));
    const auto state = f.device.status(15000);
    CHECK(state.mode == Mode::Standalone && state.arm_session_id == session && !state.alarm_active);
    CHECK(!f.device.sample_pir(false, 15001));
    CHECK(f.device.sample_pir(true, 15002));
}

void pir_cooldown_survives_silence_and_rearm() {
    Fixture f;
    f.arm();
    CHECK(f.device.sample_pir(true, 10000));
    CHECK(f.device.control({Action::Silence}, 10001) == Result::Applied);
    CHECK(f.device.control({Action::Disarm}, 10002) == Result::Applied);
    f.arm(10003);
    CHECK(!f.device.sample_pir(false, 10004));
    CHECK(!f.device.sample_pir(true, 10005));
    CHECK(!f.device.status(10005).alarm_active);
}

void clock_wrap_preserves_uptime_heartbeat_and_alarm() {
    constexpr std::uint32_t boot = std::numeric_limits<std::uint32_t>::max() - 99;
    DeviceState device(boot, next_session);
    CHECK(device.control({Action::Arm}, boot) == Result::Applied);
    device.heartbeat(boot);
    const auto session = device.status(boot).arm_session_id;
    CHECK(device.control({Action::TriggerAlarm, "rollover", session}, boot) == Result::Applied);
    CHECK(device.status(4899).uptime_ms == 4999 && device.status(4899).alarm_active);
    CHECK(!device.status(4900).alarm_active);
    CHECK(device.status(14899).mode == Mode::AiActive);
    const auto expired = device.status(14900);
    CHECK(expired.uptime_ms == 15000 && expired.mode == Mode::Standalone && expired.arm_session_id == session);
    device.tick(boot);
    CHECK(device.status(0).uptime_ms == (std::uint64_t{1} << 32) + 100);
}

void pir_cooldown_across_raw_clock_wrap() {
    constexpr std::uint32_t boot = std::numeric_limits<std::uint32_t>::max() - 19999;
    DeviceState device(boot, next_session);
    CHECK(device.control({Action::Arm}, boot) == Result::Applied);
    CHECK(device.sample_pir(true, boot + 10000));
    CHECK(!device.sample_pir(false, 19998));
    CHECK(!device.sample_pir(true, 19999));
    CHECK(!device.sample_pir(false, 20000));
    CHECK(device.sample_pir(true, 20000));
}

int trace() {
    Fixture f;
    std::uint32_t now;
    std::string operation;
    std::string event;
    unsigned int session;
    while (std::cin >> now >> operation >> event >> session) {
        Result result = Result::Applied;
        if (operation == "arm") {
            result = f.device.control({Action::Arm}, now);
        } else if (operation == "disarm") {
            result = f.device.control({Action::Disarm}, now);
        } else if (operation == "silence") {
            result = f.device.control({Action::Silence}, now);
        } else if (operation == "heartbeat") {
            f.device.heartbeat(now);
        } else if (operation == "high" || operation == "low") {
            f.device.sample_pir(operation == "high", now);
        } else if (operation == "trigger") {
            result = f.device.control({Action::TriggerAlarm, event, session_id(static_cast<std::uint8_t>(session))}, now);
        } else if (operation != "status") {
            return 2;
        }
        const auto status = f.device.status(now);
        const char* code = "ok";
        if (result == Result::ArmSessionMismatch) {
            code = "arm_session_mismatch";
        } else if (result == Result::AlarmUnavailable) {
            code = "alarm_unavailable";
        } else if (result != Result::Applied && result != Result::Duplicate) {
            return 2;
        }
        std::cout << code << ' ' << (status.mode == Mode::AiActive ? "AI_ACTIVE" : "STANDALONE")
                  << ' ' << status.armed << ' ' << status.alarm_active << ' ' << status.pir_state
                  << ' ' << (status.arm_session_id ? status.arm_session_id->back() : 0) << '\n';
    }
    return std::cin.eof() ? 0 : 2;
}

}  // namespace

int main(int argc, char* argv[]) {
    if (argc == 2 && std::string_view(argv[1]) == "--trace") {
        return trace();
    }
    if (argc == 2 && std::string_view(argv[1]) == "--device-contract") {
        return emit_device_contract();
    }
    const auto core = run_cases({
        {"boot_is_disarmed_and_standalone", boot_is_disarmed_and_standalone},
        {"camera_health_is_supplied_by_the_adapter", camera_health_is_supplied_by_the_adapter},
        {"heartbeat_enables_ai_and_expires_at_boundary", heartbeat_enables_ai_and_expires_at_boundary},
        {"heartbeat_renews_deadline_and_preserves_session", heartbeat_renews_deadline_and_preserves_session},
        {"arm_disarm_and_silence_manage_session", arm_disarm_and_silence_manage_session},
        {"restart_uses_a_fresh_session", restart_uses_a_fresh_session},
        {"arm_fails_closed_if_id_generation_fails_or_repeats", arm_fails_closed_if_id_generation_fails_or_repeats},
        {"stale_session_and_rewrapped_event_are_rejected", stale_session_and_rewrapped_event_are_rejected},
        {"disarmed_and_standalone_reject_new_ai_alarm", disarmed_and_standalone_reject_new_ai_alarm},
        {"ai_alarm_expires_at_five_seconds", ai_alarm_expires_at_five_seconds},
        {"silence_and_disarm_stop_active_alarm", silence_and_disarm_stop_active_alarm},
        {"duplicate_never_extends_or_restarts_alarm", duplicate_never_extends_or_restarts_alarm},
        {"distinct_event_during_alarm_is_remembered_without_extending_it", distinct_event_during_alarm_is_remembered_without_extending_it},
        {"invalid_commands_do_not_start_alarm", invalid_commands_do_not_start_alarm},
        {"event_validation_accepts_trimmed_unicode_and_full_byte_limit", event_validation_accepts_trimmed_unicode_and_full_byte_limit},
        {"event_validation_rejects_malformed_utf8_and_counts_internal_spaces", event_validation_rejects_malformed_utf8_and_counts_internal_spaces},
        {"history_is_bounded_and_evicts_in_insertion_order", history_is_bounded_and_evicts_in_insertion_order},
        {"pir_warmup_consumes_edges_and_exact_boundary_allows_a_new_edge", pir_warmup_consumes_edges_and_exact_boundary_allows_a_new_edge},
        {"pir_held_high_never_repeats", pir_held_high_never_repeats},
        {"pir_cooldown_blocks_until_a_fresh_eligible_edge", pir_cooldown_blocks_until_a_fresh_eligible_edge},
        {"pir_high_while_disarmed_is_not_replayed_after_arm", pir_high_while_disarmed_is_not_replayed_after_arm},
        {"pir_high_in_ai_mode_is_not_replayed_at_fallback", pir_high_in_ai_mode_is_not_replayed_at_fallback},
        {"pir_cooldown_survives_silence_and_rearm", pir_cooldown_survives_silence_and_rearm},
        {"clock_wrap_preserves_uptime_heartbeat_and_alarm", clock_wrap_preserves_uptime_heartbeat_and_alarm},
        {"pir_cooldown_across_raw_clock_wrap", pir_cooldown_across_raw_clock_wrap},
    });
    const auto integration = run_integration_cases();
    const auto telegram = run_telegram_cases();
    const auto network = run_network_cases();
    const auto camera = run_camera_adapter_cases();
    const auto buzzer = run_buzzer_adapter_cases();
    const auto failures = core.failed + integration.failed + telegram.failed + network.failed + camera.failed + buzzer.failed;
    std::cout << core.passed + integration.passed + telegram.passed + network.passed + camera.passed + buzzer.passed << " passed, " << failures
              << " failed. EventHistory: " << sizeof(EventHistory) << " bytes.\n";
    return failures == 0 ? 0 : 1;
}
