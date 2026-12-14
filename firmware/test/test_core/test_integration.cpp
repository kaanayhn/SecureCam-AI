#include <atomic>
#include <chrono>
#include <future>
#include <limits>
#include <utility>

#include "integration/device_api.h"
#include "integration/network_codec.h"
#include "integration/wifi_reconnect.h"
#include "native_tests.h"

namespace {

using namespace securecam;
using namespace std::chrono_literals;

constexpr std::string_view test_key = "fixture-device-key";
constexpr std::string_view first_session = "5028c7da-39a0-42ae-b16c-3cdb28dfa901";
constexpr std::string_view second_session = "5028c7da-39a0-42ae-b16c-3cdb28dfa902";
std::atomic<std::uint32_t> time_ms{0};
std::uint8_t issued = 0;

std::uint32_t ticks() { return time_ms.load(); }

std::optional<ArmSessionId> next_session() {
    return ArmSessionId{0x50, 0x28, 0xc7, 0xda, 0x39, 0xa0, 0x42, 0xae, 0xb1, 0x6c, 0x3c, 0xdb, 0x28, 0xdf, 0xa9, ++issued};
}

std::optional<ArmSessionId> no_session() { return std::nullopt; }

struct FakePir final : PirInput {
    bool active = false;
    bool high() noexcept override { return active; }
};

struct FakeBuzzer final : BuzzerOutput {
    std::atomic<bool> active{true};
    unsigned int writes = 0;
    void set_active(bool value) noexcept override {
        active = value;
        ++writes;
    }
};

// Pillow-generated 1 x 1 grayscale JPEG. The Python contract check decodes it.
constexpr std::uint8_t jpeg_bytes[] = {
    0xff, 0xd8, 0xff, 0xe0, 0x00, 0x10, 0x4a, 0x46, 0x49, 0x46, 0x00, 0x01,
    0x01, 0x00, 0x00, 0x01, 0x00, 0x01, 0x00, 0x00, 0xff, 0xdb, 0x00, 0x43,
    0x00, 0x08, 0x06, 0x06, 0x07, 0x06, 0x05, 0x08, 0x07, 0x07, 0x07, 0x09,
    0x09, 0x08, 0x0a, 0x0c, 0x14, 0x0d, 0x0c, 0x0b, 0x0b, 0x0c, 0x19, 0x12,
    0x13, 0x0f, 0x14, 0x1d, 0x1a, 0x1f, 0x1e, 0x1d, 0x1a, 0x1c, 0x1c, 0x20,
    0x24, 0x2e, 0x27, 0x20, 0x22, 0x2c, 0x23, 0x1c, 0x1c, 0x28, 0x37, 0x29,
    0x2c, 0x30, 0x31, 0x34, 0x34, 0x34, 0x1f, 0x27, 0x39, 0x3d, 0x38, 0x32,
    0x3c, 0x2e, 0x33, 0x34, 0x32, 0xff, 0xc0, 0x00, 0x0b, 0x08, 0x00, 0x01,
    0x00, 0x01, 0x01, 0x01, 0x11, 0x00, 0xff, 0xc4, 0x00, 0x14, 0x00, 0x01,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x01, 0xff, 0xc4, 0x00, 0x14, 0x10, 0x01, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0xff, 0xda, 0x00, 0x08, 0x01, 0x01, 0x00, 0x00, 0x3f, 0x00,
    0x1f, 0xff, 0xd9,
};

struct FakeCamera final : CameraSource {
    enum class Result { Jpeg, Unavailable, Corrupt, Empty };
    Result result = Result::Jpeg;
    std::atomic<unsigned int> captures{0};
    std::atomic<unsigned int> releases{0};
    std::atomic<bool> correct_handle{true};
    std::promise<void>* entered = nullptr;
    std::shared_future<void> resume;

    std::optional<CameraFrame> capture_jpeg() noexcept override {
        if (++captures == 1 && entered) {
            entered->set_value();
            resume.wait();
        }
        switch (result) {
            case Result::Jpeg: return CameraFrame{jpeg_bytes, sizeof(jpeg_bytes), this};
            case Result::Corrupt: return CameraFrame{jpeg_bytes, sizeof(jpeg_bytes) - 1, this};
            case Result::Empty: return CameraFrame{nullptr, 0, this};
            case Result::Unavailable: return std::nullopt;
        }
        return std::nullopt;
    }

    void release(CameraFrame frame) noexcept override {
        if (frame.handle != this) {
            correct_handle = false;
        }
        ++releases;
    }
};

struct Fixture {
    static TickSource reset_clock() {
        time_ms = 0;
        issued = 0;
        return ticks;
    }

    FakePir pir;
    FakeBuzzer buzzer;
    FakeCamera camera;
    CameraSnapshots snapshots{camera};
    DeviceIo device;
    DeviceApi api;

    explicit Fixture(std::string_view key = test_key, SessionGenerator generator = next_session)
        : device(reset_clock(), generator, pir, buzzer), api(device, snapshots, key) {}

    ApiResponse command(std::string_view name) { return api.control(test_key, ControlPayload{name}); }
    ApiResponse trigger(std::string_view event, std::string_view session = first_session) {
        return api.control(test_key, ControlPayload{"TRIGGER_ALARM", event, session});
    }
};

void all_endpoints_require_the_key_before_side_effects() {
    Fixture f;
    f.device.set_camera_ok(true);
    for (const auto key : {std::string_view{}, std::string_view("fixture-device-keX"),
                           std::string_view("fixture-device-key-extra"), std::string_view("fixture-device-ke")}) {
        CHECK(f.api.health(key).status_code == 401);
        CHECK(f.api.status(key).status_code == 401);
        CHECK(f.api.snapshot(key).status_code == 401);
        CHECK(f.api.heartbeat(key).status_code == 401);
        CHECK(f.api.control(key, ControlPayload{"ARM"}).status_code == 401);
        CHECK(f.api.control(key, std::nullopt).status_code == 401);
    }
    CHECK(f.camera.captures == 0);
    const auto state = f.device.status();
    CHECK(!state.armed && state.mode == Mode::Standalone);
}

void valid_key_is_accepted_and_empty_or_invalid_configuration_is_closed() {
    Fixture f;
    CHECK(f.api.health(test_key).status_code == 200);
    CHECK(f.api.status(test_key).status_code == 200);
    for (const auto configured : {std::string_view{}, std::string_view("key with spaces")}) {
        DeviceApi closed(f.device, f.snapshots, configured);
        CHECK(closed.health(configured).status_code == 401);
        CHECK(closed.control(test_key, ControlPayload{"ARM"}).status_code == 401);
    }
    CHECK(!f.device.status().armed);
}

void unauthorized_does_not_echo_supplied_or_configured_key() {
    Fixture f;
    const auto reply = f.api.control("incorrect-key", ControlPayload{"ARM"});
    CHECK(reply.status_code == 401 && reply.content_type() == "application/json");
    CHECK(reply.json.find("incorrect-key") == std::string::npos);
    CHECK(reply.json.find(test_key) == std::string::npos);
}

void control_returns_current_arm_silence_and_disarm_state() {
    Fixture f;
    const auto armed = f.command("ARM");
    CHECK(armed.status_code == 200 && armed.json.find(first_session) != std::string::npos);
    CHECK(f.command("ARM").json == armed.json);
    CHECK(f.api.heartbeat(test_key).status_code == 200);
    CHECK(f.trigger("event").status_code == 200 && f.buzzer.active);
    const auto silenced = f.command("SILENCE");
    CHECK(silenced.status_code == 200 && silenced.json.find(first_session) != std::string::npos);
    CHECK(!f.buzzer.active && f.device.status().armed);
    CHECK(f.trigger("second").status_code == 200 && f.buzzer.active);
    const auto disarmed = f.command("DISARM");
    CHECK(disarmed.status_code == 200 && disarmed.json.find(R"("arm_session_id":null)") != std::string::npos);
    CHECK(!f.buzzer.active && !f.device.status().armed);
}

void malformed_commands_return_422_without_echo() {
    Fixture f;
    const auto invalid = f.command("TRIGGER_ALARM\"\n");
    CHECK(invalid.status_code == 422 && invalid.json.find("TRIGGER_ALARM") == std::string::npos);
    CHECK(f.api.control(test_key, std::nullopt).status_code == 422);
    CHECK(f.api.control(test_key, ControlPayload{"TRIGGER_ALARM", std::nullopt, first_session}).status_code == 422);
    CHECK(f.api.control(test_key, ControlPayload{"TRIGGER_ALARM", "event"}).status_code == 422);
    CHECK(f.api.control(test_key, ControlPayload{"ARM", "event", "not-a-uuid"}).status_code == 422);
    CHECK(f.api.control(test_key, ControlPayload{"ARM", " \t"}).status_code == 422);
    CHECK(f.trigger("event", "5028c7da39a0-42ae-b16c-3cdb28dfa901").status_code == 422);
    CHECK(f.trigger("event", "{5028c7da39a042aeb16c3cdb28dfa901}").status_code == 422);
    CHECK(!f.device.status().armed);
}

void uuid_forms_and_event_whitespace_map_to_same_identity() {
    Fixture f;
    CHECK(f.command("ARM").status_code == 200);
    CHECK(f.api.heartbeat(test_key).status_code == 200);
    for (const auto uuid : {"5028C7DA-39A0-42AE-B16C-3CDB28DFA901", "5028c7da39a042aeb16c3cdb28dfa901",
                            "{5028c7da-39a0-42ae-b16c-3cdb28dfa901}", "urn:uuid:5028c7da-39a0-42ae-b16c-3cdb28dfa901"}) {
        CHECK(f.trigger("\xc2\xa0" "fixture" "\t", uuid).status_code == 200);
    }
    time_ms = 5000;
    CHECK(f.trigger("fixture", first_session).status_code == 200 && !f.buzzer.active);
}

void disarmed_and_stale_session_errors_are_distinct_from_standalone() {
    Fixture f;
    const auto disarmed = f.trigger("event");
    CHECK(disarmed.status_code == 409 && disarmed.json.find("arm_session_mismatch") != std::string::npos);
    CHECK(f.command("ARM").status_code == 200);
    const auto standalone = f.trigger("event");
    CHECK(standalone.status_code == 409 && standalone.json.find("arm_session_mismatch") == std::string::npos);
    CHECK(f.api.heartbeat(test_key).status_code == 200);
    CHECK(f.trigger("first-event").status_code == 200);
    CHECK(f.command("DISARM").status_code == 200 && f.command("ARM").status_code == 200);
    CHECK(f.trigger("fresh-event", first_session).json.find("arm_session_mismatch") != std::string::npos);
    CHECK(f.trigger("first-event", second_session).json.find("arm_session_mismatch") != std::string::npos);
    CHECK(!f.buzzer.active && f.trigger("fresh-event", second_session).status_code == 200);
}

void repeat_ai_event_keeps_original_buzzer_deadline() {
    Fixture f;
    CHECK(f.command("ARM").status_code == 200 && f.api.heartbeat(test_key).status_code == 200);
    CHECK(f.trigger("event").status_code == 200 && f.buzzer.active);
    time_ms = 4999;
    CHECK(f.trigger("event").status_code == 200 && f.buzzer.active);
    time_ms = 5000;
    CHECK(!f.device.poll() && !f.buzzer.active);
    CHECK(f.trigger("event").status_code == 200 && !f.buzzer.active);
    time_ms = 15000;
    const auto repeat = f.trigger("event");
    CHECK(repeat.status_code == 200 && repeat.json.find("STANDALONE") != std::string::npos && !f.buzzer.active);
}

void session_generation_failure_is_service_unavailable() {
    Fixture f(test_key, no_session);
    CHECK(f.command("ARM").status_code == 503);
    CHECK(!f.device.status().armed && !f.buzzer.active);
}

void invalid_or_unavailable_camera_returns_503_and_releases_borrowed_buffers() {
    Fixture f;
    CHECK(f.api.snapshot(test_key).status_code == 503 && f.camera.captures == 0);
    f.device.set_camera_ok(true);
    for (const auto outcome : {FakeCamera::Result::Unavailable, FakeCamera::Result::Corrupt, FakeCamera::Result::Empty}) {
        f.camera.result = outcome;
        const auto reply = f.api.snapshot(test_key);
        CHECK(reply.status_code == 503 && !reply.jpeg && reply.no_store && reply.content_type() == "application/json");
    }
    CHECK(f.camera.captures == 3 && f.camera.releases == 2 && f.camera.correct_handle);
    f.camera.result = FakeCamera::Result::Jpeg;
    CHECK(f.api.snapshot(test_key).status_code == 200);
    CHECK(f.camera.releases == 3);
}

void jpeg_lease_survives_move_and_blocks_second_snapshot_until_release() {
    Fixture f;
    f.device.set_camera_ok(true);
    {
        auto reply = f.api.snapshot(test_key);
        CHECK(reply.status_code == 200 && reply.content_type() == "image/jpeg" && reply.no_store);
        CHECK(reply.json.empty() && reply.jpeg->size() == sizeof(jpeg_bytes));
        auto lease = std::move(*reply.jpeg);
        CHECK(lease.data() == jpeg_bytes && lease.size() == sizeof(jpeg_bytes));
        CHECK(reply.jpeg->data() == nullptr && reply.jpeg->size() == 0);
        CHECK(f.api.snapshot(test_key).status_code == 503);
        CHECK(f.camera.captures == 1 && f.camera.releases == 0);
        lease.reset();
        CHECK(lease.data() == nullptr && lease.size() == 0 && f.camera.releases == 1);
        lease.reset();
        CHECK(f.camera.releases == 1);
    }
    CHECK(f.camera.releases == 1);
    CHECK(f.api.snapshot(test_key).status_code == 200);
    CHECK(f.camera.releases == 2 && f.camera.correct_handle);
}

void concurrent_capture_does_not_delay_alarm_expiry_or_start_a_second_capture() {
    Fixture f;
    f.device.set_camera_ok(true);
    CHECK(f.command("ARM").status_code == 200 && f.api.heartbeat(test_key).status_code == 200);
    CHECK(f.trigger("event").status_code == 200 && f.buzzer.active);

    std::promise<void> started;
    std::promise<void> resume;
    auto is_capturing = started.get_future();
    f.camera.entered = &started;
    f.camera.resume = resume.get_future().share();
    auto first = std::async(std::launch::async, [&] { return f.api.snapshot(test_key); });
    if (is_capturing.wait_for(2s) != std::future_status::ready) {
        resume.set_value();
        CHECK(false);
    }
    time_ms = 5000;
    auto busy = std::async(std::launch::async, [&] { return f.api.snapshot(test_key).status_code; });
    auto local = std::async(std::launch::async, [&] { f.device.poll(); return !f.buzzer.active; });
    const bool busy_finished = busy.wait_for(2s) == std::future_status::ready;
    const bool local_finished = local.wait_for(2s) == std::future_status::ready;
    resume.set_value();
    CHECK(busy_finished && busy.get() == 503);
    CHECK(local_finished && local.get());
    {
        auto response = first.get();
        CHECK(response.status_code == 200 && f.camera.captures == 1 && f.camera.releases == 0);
    }
    CHECK(f.camera.releases == 1);
}

void assigning_a_lease_releases_each_camera_frame_once() {
    FakeCamera first;
    FakeCamera second;
    CameraSnapshots first_snapshots(first);
    CameraSnapshots second_snapshots(second);
    {
        auto active = first_snapshots.try_capture();
        auto replacement = second_snapshots.try_capture();
        CHECK(active && replacement);
        active = std::move(replacement);
        CHECK(first.releases == 1 && second.releases == 0);
        CHECK(active->data() == jpeg_bytes && replacement->data() == nullptr);
    }
    CHECK(first.releases == 1 && second.releases == 1);
    CHECK(first.correct_handle && second.correct_handle);
}

void buzzer_starts_off_and_updates_once_per_alarm_transition() {
    Fixture f;
    CHECK(!f.buzzer.active && f.buzzer.writes == 1);
    CHECK(f.command("ARM").status_code == 200 && f.buzzer.writes == 1);
    time_ms = 10000;
    f.pir.active = true;
    CHECK(f.device.poll() && f.buzzer.active && f.buzzer.writes == 2);
    time_ms = 14999;
    CHECK(!f.device.poll() && f.buzzer.active && f.buzzer.writes == 2);
    time_ms = 15000;
    CHECK(!f.device.poll() && !f.buzzer.active && f.buzzer.writes == 3);
}

void physical_high_before_arm_is_consumed_without_triggering() {
    Fixture f;
    time_ms = 10000;
    f.pir.active = true;
    CHECK(f.command("ARM").status_code == 200);
    CHECK(!f.device.poll() && !f.buzzer.active && f.device.status().pir_state);
    f.pir.active = false;
    CHECK(!f.device.poll());
    f.pir.active = true;
    CHECK(f.device.poll() && f.buzzer.active);
}

void wifi_retry_interval_is_bounded_during_failure_and_link_flapping() {
    WifiReconnect wifi(0);
    CHECK(wifi.should_attempt(WifiLink::Disconnected, 0));
    CHECK(!wifi.should_attempt(WifiLink::Disconnected, 0));
    CHECK(!wifi.should_attempt(WifiLink::Disconnected, 4999));
    CHECK(wifi.should_attempt(WifiLink::Disconnected, 5000));
    CHECK(!wifi.should_attempt(WifiLink::Connected, 5001));
    CHECK(!wifi.should_attempt(WifiLink::Disconnected, 5002));
    CHECK(!wifi.should_attempt(WifiLink::Connecting, 10000));
    CHECK(wifi.should_attempt(WifiLink::Disconnected, 10001));
}

void wifi_retry_interval_survives_counter_wrap() {
    constexpr auto boot = std::numeric_limits<std::uint32_t>::max() - 999;
    WifiReconnect wifi(boot);
    CHECK(!wifi.should_attempt(WifiLink::Connected, boot));
    CHECK(wifi.should_attempt(WifiLink::Disconnected, boot));
    CHECK(!wifi.should_attempt(WifiLink::Disconnected, 3999));
    CHECK(wifi.should_attempt(WifiLink::Disconnected, 4000));
}

void wifi_outage_does_not_stop_local_pir_and_buzzer() {
    Fixture f;
    WifiReconnect wifi(0);
    CHECK(f.command("ARM").status_code == 200 && f.api.heartbeat(test_key).status_code == 200);
    CHECK(wifi.should_attempt(WifiLink::Disconnected, 0));
    time_ms = 15000;
    CHECK(wifi.should_attempt(WifiLink::Disconnected, ticks()));
    f.pir.active = true;
    CHECK(f.device.poll() && f.buzzer.active && f.device.status().mode == Mode::Standalone);
    time_ms = 19999;
    CHECK(!wifi.should_attempt(WifiLink::Disconnected, ticks()));
    CHECK(!f.device.poll() && f.buzzer.active);
    time_ms = 20000;
    CHECK(wifi.should_attempt(WifiLink::Disconnected, ticks()));
    CHECK(!f.device.poll() && !f.buzzer.active);
}

void print_json(std::string_view name, const ApiResponse& response) {
    std::cout << name << ' ' << response.status_code << ' ' << response.json << '\n';
}

}  // namespace

std::string_view native_test_jpeg() {
    return {reinterpret_cast<const char*>(jpeg_bytes), sizeof(jpeg_bytes)};
}

#define CASE(name) {#name, name}

TestTotals run_integration_cases() {
    return run_cases({
        CASE(all_endpoints_require_the_key_before_side_effects),
        CASE(valid_key_is_accepted_and_empty_or_invalid_configuration_is_closed),
        CASE(unauthorized_does_not_echo_supplied_or_configured_key),
        CASE(control_returns_current_arm_silence_and_disarm_state),
        CASE(malformed_commands_return_422_without_echo),
        CASE(uuid_forms_and_event_whitespace_map_to_same_identity),
        CASE(disarmed_and_stale_session_errors_are_distinct_from_standalone),
        CASE(repeat_ai_event_keeps_original_buzzer_deadline),
        CASE(session_generation_failure_is_service_unavailable),
        CASE(invalid_or_unavailable_camera_returns_503_and_releases_borrowed_buffers),
        CASE(jpeg_lease_survives_move_and_blocks_second_snapshot_until_release),
        CASE(concurrent_capture_does_not_delay_alarm_expiry_or_start_a_second_capture),
        CASE(assigning_a_lease_releases_each_camera_frame_once),
        CASE(buzzer_starts_off_and_updates_once_per_alarm_transition),
        CASE(physical_high_before_arm_is_consumed_without_triggering),
        CASE(wifi_retry_interval_is_bounded_during_failure_and_link_flapping),
        CASE(wifi_retry_interval_survives_counter_wrap),
        CASE(wifi_outage_does_not_stop_local_pir_and_buzzer),
    });
}

int emit_device_contract() {
    Fixture f;
    const auto handle = [&](DeviceEndpoint endpoint, std::string_view body = {}) {
        return device_http_response(f.api, endpoint, test_key, body);
    };
    const std::string trigger = R"({"action":"TRIGGER_ALARM","event_id":"fixture","arm_session_id":")" +
        std::string(first_session) + R"("})";
    print_json("unauthorized", device_http_response(f.api, DeviceEndpoint::Health, {}));
    print_json("health", handle(DeviceEndpoint::Health));
    print_json("status", handle(DeviceEndpoint::Status));
    print_json("unavailable", handle(DeviceEndpoint::Snapshot));
    print_json("arm", handle(DeviceEndpoint::Control, R"({"action":"ARM"})"));
    print_json("standalone_rejected", handle(DeviceEndpoint::Control, trigger));
    print_json("invalid_command", handle(DeviceEndpoint::Control, R"({"action":"unknown"})"));
    print_json("heartbeat", handle(DeviceEndpoint::Heartbeat));
    print_json("trigger", handle(DeviceEndpoint::Control, trigger));
    time_ms = 5000;
    print_json("duplicate", handle(DeviceEndpoint::Control, trigger));
    print_json("disarm", handle(DeviceEndpoint::Control, R"({"action":"DISARM"})"));
    print_json("stale", handle(DeviceEndpoint::Control, trigger));
    f.device.set_camera_ok(true);
    const auto photo = handle(DeviceEndpoint::Snapshot);
    if (!photo.jpeg) return 1;
    std::cout << "snapshot " << photo.status_code << " {\"content_type\":\"" << photo.content_type()
              << "\",\"no_store\":" << (photo.no_store ? "true" : "false") << ",\"jpeg_hex\":\"";
    constexpr char digits[] = "0123456789abcdef";
    for (std::size_t index = 0; index < photo.jpeg->size(); ++index) {
        const auto byte = photo.jpeg->data()[index];
        std::cout << digits[byte >> 4] << digits[byte & 0xf];
    }
    std::cout << "\"}\n";
    return 0;
}
