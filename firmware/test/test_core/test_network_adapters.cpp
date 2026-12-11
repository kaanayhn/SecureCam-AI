#include <future>
#include <string>

#include "integration/network_codec.h"
#include "integration/network_state.h"
#include "native_tests.h"

namespace {

using namespace securecam;
constexpr std::string_view key = "test-device";
constexpr std::int64_t epoch = 1770000000;
std::uint32_t tick_ms = 0;
std::uint32_t ticks() { return tick_ms; }
std::optional<ArmSessionId> generate() { return uuid_v4({}); }

struct Pir final : PirInput {
    bool active = false;
    bool high() noexcept override { return active; }
};

struct Buzzer final : BuzzerOutput {
    bool active = false;
    void set_active(bool value) noexcept override { active = value; }
};

struct Camera final : CameraSource {
    int releases = 0;
    std::optional<CameraFrame> capture_jpeg() noexcept override {
        const auto jpeg = native_test_jpeg();
        return CameraFrame{reinterpret_cast<const std::uint8_t*>(jpeg.data()), jpeg.size(), this};
    }
    void release(CameraFrame) noexcept override { ++releases; }
};

struct Fixture {
    Pir pir;
    Buzzer buzzer;
    Camera source;
    CameraSnapshots camera{source};
    DeviceIo device;
    DeviceApi api;

    explicit Fixture(std::string_view api_key = key)
        : device(ticks, generate, pir, buzzer), api(device, camera, api_key) {}

    ApiResponse control(std::string_view body, std::string_view supplied = key) {
        return device_http_response(api, DeviceEndpoint::Control, supplied, body);
    }
};

void http_authorizes_before_json_and_routes_to_core() {
    Fixture f;
    CHECK(f.control(std::string(max_control_bytes + 1, 'x'), "bad").status_code == 401);
    CHECK(f.control(R"({"action":"ARM"})", "").status_code == 401);
    CHECK(!f.device.status().armed);
    CHECK(f.control(R"({"action":"ARM","event_id":null,"arm_session_id":null})").status_code == 200);
    CHECK(f.device.status().armed);
    CHECK(device_http_response(f.api, DeviceEndpoint::Heartbeat, key).status_code == 200);
    CHECK(f.device.status().mode == Mode::AiActive);
    CHECK(device_http_response(f.api, DeviceEndpoint::Health, key).status_code == 200);
    CHECK(device_http_response(f.api, DeviceEndpoint::Status, "bad").status_code == 401);
    CHECK(f.control(R"({"action":"DISARM"})").status_code == 200 && !f.device.status().armed);
}

void blank_example_configuration_fails_closed() {
    Fixture f("");
    CHECK(!f.api.configured());
    CHECK(f.control(R"({"action":"ARM"})", "").status_code == 401);
    CHECK(device_http_response(f.api, DeviceEndpoint::Heartbeat, key).status_code == 401);
    CHECK(!telegram_bot_id(""));
    CHECK(!f.device.status().armed && f.device.status().mode == Mode::Standalone);
}

void http_rejects_empty_malformed_and_oversized_json() {
    Fixture f;
    for (const auto body : {"", " ", "{", "[]", "null", "{action:\"ARM\"}", "{'action':'ARM'}",
                            "{\"action\":\"ARM\",}", "{\"action\":\"ARM\"} {}", "{\"action\":\"ARM\"}x"}) {
        CHECK(f.control(body).status_code == 422);
    }
    std::string hidden = R"({"action":"ARM"})";
    hidden.push_back('\0');
    hidden += "hidden";
    CHECK(f.control(hidden).status_code == 422);
    CHECK(f.control(std::string(max_control_bytes + 1, ' ')).status_code == 413);
    CHECK(!f.device.status().armed);
}

void http_keeps_pydantic_fields_types_and_trigger_requirements() {
    Fixture f;
    for (const auto body : {"{}", "{\"action\":null}", "{\"action\":42}", "{\"action\":\"arm\"}",
                            "{\"action\":\"ARM\",\"extra\":null}", "{\"action\":\"ARM\",\"event_id\":true}",
                            "{\"action\":\"ARM\",\"arm_session_id\":{}}",
                            "{\"action\":\"TRIGGER_ALARM\"}", "{\"action\":\"TRIGGER_ALARM\",\"event_id\":\"x\"}",
                            "{\"action\":\"TRIGGER_ALARM\",\"event_id\":\"x\",\"arm_session_id\":\"no\"}"}) {
        CHECK(f.control(body).status_code == 422);
    }
    const auto stale = f.control(R"({"action":"TRIGGER_ALARM","event_id":"x","arm_session_id":"00000000-0000-4000-8000-000000000001"})");
    CHECK(stale.status_code == 409 && stale.json.find("arm_session_mismatch") != std::string::npos);
}

void snapshot_transport_keeps_lifetime_and_no_store() {
    Fixture f;
    {
        const auto unavailable = device_http_response(f.api, DeviceEndpoint::Snapshot, key);
        CHECK(unavailable.status_code == 503 && unavailable.no_store);
        f.device.set_camera_ok(true);
        auto photo = device_http_response(f.api, DeviceEndpoint::Snapshot, key);
        CHECK(photo.status_code == 200 && photo.no_store && photo.content_type() == "image/jpeg");
        CHECK(f.source.releases == 0);
        CHECK(device_http_response(f.api, DeviceEndpoint::Snapshot, key).status_code == 503);
    }
    CHECK(f.source.releases == 1);
}

void telegram_requires_transport_http_boolean_and_message_id() {
    const auto success = R"({"ok":true,"result":{"message_id":15}})";
    CHECK(telegram_delivery_confirmed(200, success));
    CHECK(!telegram_delivery_confirmed(0, success));
    CHECK(!telegram_delivery_confirmed(403, success));
    CHECK(!telegram_delivery_confirmed(200, R"({"ok":false,"result":{"message_id":15}})"));
    CHECK(!telegram_delivery_confirmed(200, R"({"ok":1,"result":{"message_id":15}})"));
    CHECK(!telegram_delivery_confirmed(200, R"({"ok":true,"result":{"message_id":"15"}})"));
    CHECK(!telegram_delivery_confirmed(200, R"({"ok":true,"result":{"message_id":true}})"));
    CHECK(!telegram_delivery_confirmed(200, R"({"ok":true,"result":{"message_id":18446744073709551615}})"));
    CHECK(!telegram_delivery_confirmed(200, R"({"ok":true,"result":{}})"));
}

void telegram_decodes_only_bounded_updates_with_exact_64_bit_ids() {
    std::string text;
    const auto poll = decode_telegram_poll(200, R"({"ok":true,"result":[
       {"update_id":50,"message":{"date":1770000000,"chat":{"id":4294967301,"type":"private"},
         "from":{"id":4294967301,"is_bot":false},"text":"/foto"}}]})", text);
    CHECK(poll.ok && poll.update && poll.update->chat_type == TelegramChat::Private);
    CHECK(poll.update->chat_id == 4294967301LL && poll.update->user_id == 4294967301LL);
    CHECK(poll.update->message_date == epoch && poll.update->text == "/foto");
    CHECK(decode_telegram_poll(200, R"({"ok":true,"result":[]})", text).ok);
    CHECK(!decode_telegram_poll(0, "", text).ok);
    CHECK(!decode_telegram_poll(200, R"({"ok":true,"result":[{},{}]})", text).ok);
    CHECK(!decode_telegram_poll(200, std::string(max_telegram_reply_bytes + 1, ' '), text).ok);
}

void telegram_unsupported_updates_advance_without_feeding_a_command() {
    std::string text;
    for (const auto body : {
        R"({"ok":true,"result":[{"update_id":4,"edited_message":{"text":"/alarm_ac"}}]})",
        R"({"ok":true,"result":[{"update_id":4,"message":{"text":"/alarm_ac","from":{"is_bot":true}}}]})",
        R"({"ok":true,"result":[{"update_id":4,"message":{"text":"/alarm_ac","from":{"is_bot":false},"forward_origin":{}}}]})",
    }) {
        const auto poll = decode_telegram_poll(200, body, text);
        CHECK(poll.ok && poll.update->update_id == 4 && poll.update->chat_type == TelegramChat::Unknown);
        CHECK(poll.update->text.empty());
    }
    CHECK(telegram_bot_id("123:fixture-token") == 123u);
    CHECK(!telegram_bot_id("123:fixture/token") && !telegram_bot_id("0:fixture-token"));
}

void time_waits_for_a_sync_and_expires_on_drift_or_age() {
    TrustedUtc clock;
    CHECK(!clock.now(epoch, 1000));
    clock.synchronized(10, 1000);
    CHECK(!clock.now(10, 1000));
    clock.synchronized(epoch, 2000);
    CHECK(clock.now(epoch + 1, 3000) == epoch + 1);
    CHECK(!clock.now(epoch + 10, 3000));
    CHECK(!clock.now(epoch, 1999));
    CHECK(!clock.now(epoch + 86401, 86403000));
    clock.synchronized(epoch + 86401, 86403000);
    CHECK(clock.now(epoch + 86401, 86403000) == epoch + 86401);
}

struct Disk final : CheckpointStorage {
    TelegramCheckpoint value{};
    OffsetRead mode = OffsetRead::Missing;
    bool writes_ok = true;
    int writes = 0;
    OffsetRead read(TelegramCheckpoint& restored) noexcept override { restored = value; return mode; }
    bool write(TelegramCheckpoint checkpoint) noexcept override {
        ++writes;
        if (!writes_ok) return false;
        value = checkpoint;
        mode = OffsetRead::Loaded;
        return true;
    }
};

void checkpoint_coalesces_writes_and_restores_latest_commit() {
    Disk storage;
    OffsetPersistence offset(storage);
    CHECK(offset.restore()->next_offset == 0);
    CHECK(offset.maintain({}, 0) == OffsetWrite::Unchanged);
    CHECK(offset.maintain({45, epoch}, 0) == OffsetWrite::Saved);
    CHECK(offset.maintain({46, epoch + 1}, 100) == OffsetWrite::Deferred);
    CHECK(offset.maintain({47, epoch + 2}, OffsetPersistence::write_interval_ms) == OffsetWrite::Saved);
    OffsetPersistence reboot(storage);
    CHECK(reboot.restore()->next_offset == 47 && storage.writes == 2);
}

void checkpoint_read_write_errors_fail_safely_and_retries_are_bounded() {
    Disk storage;
    storage.mode = OffsetRead::Error;
    OffsetPersistence offset(storage);
    CHECK(!offset.restore());
    CHECK(offset.maintain({7, epoch}, 0) == OffsetWrite::Error && storage.writes == 0);
    storage.mode = OffsetRead::Loaded;
    storage.value = {7, 0};
    CHECK(!offset.restore());
    storage.value = {7, epoch};
    CHECK(offset.restore()->next_offset == 7);
    storage.writes_ok = false;
    CHECK(offset.maintain({8, epoch}, 1) == OffsetWrite::Error && storage.writes == 1);
    CHECK(offset.maintain({9, epoch}, 2) == OffsetWrite::Deferred && storage.writes == 1);
    storage.writes_ok = true;
    CHECK(offset.maintain({9, epoch}, 1 + OffsetPersistence::write_interval_ms) == OffsetWrite::Saved);
    CHECK(storage.value.next_offset == 9);
}

void uuid_stamps_rfc_version_and_variant_without_overwriting_entropy_fields() {
    ArmSessionId input;
    input.fill(0xff);
    const auto result = uuid_v4(input);
    CHECK(is_uuid_v4(result) && !is_uuid_v4(input));
    for (std::size_t byte = 0; byte < result.size(); ++byte) {
        CHECK(result[byte] == (byte == 6 ? 0x4f : byte == 8 ? 0xbf : 0xff));
    }
}

void concurrent_http_control_and_local_alarm_keep_state_consistent() {
    tick_ms = 0;
    Fixture f;
    CHECK(f.control(R"({"action":"ARM"})").status_code == 200);
    tick_ms = 10000;
    f.pir.active = true;
    CHECK(f.device.poll() && f.buzzer.active);
    auto left = std::async(std::launch::async, [&] { return f.control(R"({"action":"DISARM"})").status_code; });
    auto right = std::async(std::launch::async, [&] { return f.control(R"({"action":"SILENCE"})").status_code; });
    CHECK(left.get() == 200 && right.get() == 200 && !f.buzzer.active);
    CHECK(!f.device.status().armed && !f.device.status().arm_session_id && !f.device.status().alarm_active);
}

}  // namespace

#define CASE(name) {#name, name}
TestTotals run_network_cases() {
    return run_cases({
        CASE(http_authorizes_before_json_and_routes_to_core),
        CASE(blank_example_configuration_fails_closed),
        CASE(http_rejects_empty_malformed_and_oversized_json),
        CASE(http_keeps_pydantic_fields_types_and_trigger_requirements),
        CASE(snapshot_transport_keeps_lifetime_and_no_store),
        CASE(telegram_requires_transport_http_boolean_and_message_id),
        CASE(telegram_decodes_only_bounded_updates_with_exact_64_bit_ids),
        CASE(telegram_unsupported_updates_advance_without_feeding_a_command),
        CASE(time_waits_for_a_sync_and_expires_on_drift_or_age),
        CASE(checkpoint_coalesces_writes_and_restores_latest_commit),
        CASE(checkpoint_read_write_errors_fail_safely_and_retries_are_bounded),
        CASE(uuid_stamps_rfc_version_and_variant_without_overwriting_entropy_fields),
        CASE(concurrent_http_control_and_local_alarm_keep_state_consistent),
    });
}
