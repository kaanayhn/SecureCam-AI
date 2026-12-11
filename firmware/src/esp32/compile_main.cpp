#include <Arduino.h>
#include "esp32/network.h"

// The compile target deliberately has no physical bindings. Volatile entry
// points retain the adapter call graph in the linked size report.
securecam::DeviceIo* volatile compile_device = nullptr;
securecam::CameraSnapshots* volatile compile_camera = nullptr;
const securecam::esp32::NetworkConfig* volatile compile_configuration = nullptr;
auto (*volatile compile_uuid_source)() -> std::optional<securecam::ArmSessionId> =
    securecam::esp32::random_arm_session;

void setup() {
    auto* device = compile_device;
    auto* camera = compile_camera;
    const auto* configuration = compile_configuration;
    if (device && camera && configuration && compile_uuid_source) {
        securecam::esp32::start_network(*device, *camera, *configuration);
    }
}

void loop() {
    if (auto* device = compile_device) securecam::esp32::poll_local(*device);
    delay(10);
}
