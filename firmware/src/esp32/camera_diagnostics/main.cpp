#include <Arduino.h>
#include <driver/gpio.h>
#include <esp_camera.h>
#include <esp_log.h>
#include <esp_memory_utils.h>
#include <esp_psram.h>
#include <esp_rom_crc.h>
#include <esp_system.h>
#include <esp_timer.h>

#include <algorithm>
#include <charconv>
#include <cstdarg>
#include <cstdio>
#include <string_view>

namespace {
// Experimental candidate from SC-006.3-C. KSTK-1351 PCB wiring is unverified.
constexpr camera_config_t kCameraConfig{
    .pin_pwdn = -1,
    .pin_reset = -1,
    .pin_xclk = GPIO_NUM_15,
    .pin_sccb_sda = GPIO_NUM_4,
    .pin_sccb_scl = GPIO_NUM_5,
    .pin_d7 = GPIO_NUM_16,
    .pin_d6 = GPIO_NUM_17,
    .pin_d5 = GPIO_NUM_18,
    .pin_d4 = GPIO_NUM_12,
    .pin_d3 = GPIO_NUM_10,
    .pin_d2 = GPIO_NUM_8,
    .pin_d1 = GPIO_NUM_9,
    .pin_d0 = GPIO_NUM_11,
    .pin_vsync = GPIO_NUM_6,
    .pin_href = GPIO_NUM_7,
    .pin_pclk = GPIO_NUM_13,
    .xclk_freq_hz = 20000000,
    .ledc_timer = LEDC_TIMER_0,
    .ledc_channel = LEDC_CHANNEL_0,
    .pixel_format = PIXFORMAT_JPEG,
    .frame_size = FRAMESIZE_VGA,
    .jpeg_quality = 12,
    .fb_count = 1,
    .fb_location = CAMERA_FB_IN_PSRAM,
    .grab_mode = CAMERA_GRAB_WHEN_EMPTY,
    .sccb_i2c_port = 0,
    .jpeg_buffer_size = 0,
};
constexpr size_t kMaxJpegBytes = 512 * 1024;
constexpr size_t kUsbChunkBytes = 256;
constexpr int64_t kTransferTimeoutUs = 12000000;
constexpr int64_t kAckTimeoutUs = 5000000;
constexpr uint32_t kStatusIntervalMs = 1000;

bool usbReady = false;
bool cameraInitialized = false;
bool hostReady = false;
bool quietFault = false;
const char* fault = nullptr;
esp_err_t faultCode = ESP_OK;
unsigned sensorPid = 0;
unsigned failedCaptures = 0;
unsigned returnedFrames = 0;
size_t queuedJpegBytes = 0;
uint32_t sequence = 1;
uint32_t expectedCrc = 0;
int64_t ackDeadline = 0;
uint32_t lastStatusMs = 0;
char command[64];
size_t commandSize = 0;

void stopCamera(const char* reason, esp_err_t code) {
    if (cameraInitialized) {
        esp_camera_deinit();
        cameraInitialized = false;
    }
    // Deinit can leave XCLK driven low. Release only the candidate output lines.
    for (gpio_num_t pin : {GPIO_NUM_15, GPIO_NUM_4, GPIO_NUM_5}) {
        gpio_reset_pin(pin);
        gpio_set_pull_mode(pin, GPIO_FLOATING);
    }
    hostReady = false;
    ackDeadline = 0;
    fault = reason;
    faultCode = code;
}

void statusLine(const char* format, ...) {
    char line[160];
    va_list args;
    va_start(args, format);
    const int size = std::vsnprintf(line, sizeof(line), format, args);
    va_end(args);
    if (size > 0 && static_cast<size_t>(size) < sizeof(line) && Serial.availableForWrite() >= size) {
        Serial.write(reinterpret_cast<const uint8_t*>(line), size);
    }
}

void reportStatus() {
    statusLine("SCAM1 INFO reset_reason=%u sensor_pid=0x%04X\n",
               static_cast<unsigned>(esp_reset_reason()), sensorPid);
    if (fault != nullptr) {
        statusLine("SCAM1 ERROR %s code=0x%X %s failed=%u returned=%u queued=%zu\n",
                   fault, static_cast<unsigned>(faultCode), esp_err_to_name(faultCode),
                   failedCaptures, returnedFrames, queuedJpegBytes);
    } else {
        statusLine("SCAM1 READY OV3660 3660\n");
    }
    lastStatusMs = millis();
}

size_t writeBytes(std::string_view bytes, int64_t deadline) {
    size_t offset = 0;
    while (offset < bytes.size() && esp_timer_get_time() < deadline) {
        // HWCDC can report a closed session while commands still arrive. Use capacity
        // for backpressure and the receiver's CRC acknowledgement for delivery.
        const int available = Serial.availableForWrite();
        if (available <= 0) {
            delay(1);
            continue;
        }
        const size_t chunk = std::min({bytes.size() - offset, kUsbChunkBytes, static_cast<size_t>(available)});
        const size_t written = Serial.write(reinterpret_cast<const uint8_t*>(bytes.data() + offset), chunk);
        if (written == 0) {
            delay(1);
        } else {
            offset += written;
        }
    }
    return offset;
}

bool sendLine(const char* line, int length, size_t capacity, int64_t deadline) {
    return length > 0 && static_cast<size_t>(length) < capacity &&
           writeBytes(std::string_view(line, length), deadline) == static_cast<size_t>(length);
}

void capture() {
    queuedJpegBytes = 0;
    const int64_t start = esp_timer_get_time();
    camera_fb_t* frame = esp_camera_fb_get();
    const auto captureUs = static_cast<unsigned long long>(esp_timer_get_time() - start);
    if (frame == nullptr) {
        ++failedCaptures;
        stopCamera("CAPTURE_TIMEOUT", ESP_ERR_TIMEOUT);
        return;
    }

    const bool valid = frame->len >= 4 && frame->len <= kMaxJpegBytes &&
                       frame->width == 640 && frame->height == 480 && frame->format == PIXFORMAT_JPEG &&
                       frame->buf != nullptr && esp_ptr_external_ram(frame->buf) &&
                       frame->buf[0] == 0xff && frame->buf[1] == 0xd8 &&
                       frame->buf[frame->len - 2] == 0xff && frame->buf[frame->len - 1] == 0xd9;
    const int64_t transferStart = esp_timer_get_time();
    const int64_t deadline = transferStart + kTransferTimeoutUs;
    bool sent = false;
    if (valid) {
        expectedCrc = esp_rom_crc32_le(0, frame->buf, frame->len);
        char header[64];
        const int length = std::snprintf(header, sizeof(header), "SCAM1 JPEG %lu %zu %08lX\n",
                                         static_cast<unsigned long>(sequence), frame->len,
                                         static_cast<unsigned long>(expectedCrc));
        if (sendLine(header, length, sizeof(header), deadline)) {
            const std::string_view jpeg(reinterpret_cast<const char*>(frame->buf), frame->len);
            queuedJpegBytes = writeBytes(jpeg, deadline);
            sent = queuedJpegBytes == jpeg.size();
        }
    }
    const auto usbQueueUs = static_cast<unsigned long long>(esp_timer_get_time() - transferStart);
    esp_camera_fb_return(frame);
    ++returnedFrames;
    if (!sent) {
        ++failedCaptures;
        // A partial binary frame cannot be followed by printable status on the same session.
        quietFault = valid;
        stopCamera(valid ? "USB_TRANSFER" : "INVALID_FRAME", valid ? ESP_ERR_TIMEOUT : ESP_ERR_INVALID_RESPONSE);
        return;
    }

    char trailer[160];
    const int length = std::snprintf(trailer, sizeof(trailer), "\nSCAM1 END %lu %llu %llu %lu %lu %u %llu %u\n",
                                     static_cast<unsigned long>(sequence), captureUs, usbQueueUs,
                                     static_cast<unsigned long>(ESP.getFreeHeap()),
                                     static_cast<unsigned long>(ESP.getFreePsram()), failedCaptures,
                                     static_cast<unsigned long long>(esp_timer_get_time() / 1000), returnedFrames);
    if (!sendLine(trailer, length, sizeof(trailer), deadline)) {
        ++failedCaptures;
        quietFault = true;
        stopCamera("USB_TRAILER", ESP_ERR_TIMEOUT);
        return;
    }
    ackDeadline = esp_timer_get_time() + kAckTimeoutUs;
}

bool readNumber(std::string_view value, uint32_t& number, int radix = 10) {
    const auto [end, error] = std::from_chars(value.data(), value.data() + value.size(), number, radix);
    return error == std::errc{} && end == value.data() + value.size();
}

void handleCommand(std::string_view line) {
    if (line == "SCAM1 HELLO" && ackDeadline == 0) {
        if (fault != nullptr) {
            quietFault = false;
            reportStatus();
        } else {
            hostReady = true;
            sequence = 1;
            statusLine("SCAM1 HOST_READY\n");
        }
        return;
    }
    if (!hostReady) {
        return;
    }
    constexpr std::string_view capturePrefix = "SCAM1 CAPTURE ";
    constexpr std::string_view ackPrefix = "SCAM1 ACK ";
    constexpr std::string_view nackPrefix = "SCAM1 NACK ";
    uint32_t requested = 0;
    if (ackDeadline == 0 && line.starts_with(capturePrefix) &&
        readNumber(line.substr(capturePrefix.size()), requested) && requested == sequence) {
        capture();
    } else if (ackDeadline != 0 && line.starts_with(ackPrefix)) {
        line.remove_prefix(ackPrefix.size());
        const size_t split = line.find(' ');
        uint32_t crc = 0;
        if (split != std::string_view::npos && readNumber(line.substr(0, split), requested) &&
            requested == sequence && line.size() - split == 9 &&
            readNumber(line.substr(split + 1), crc, 16) && crc == expectedCrc) {
            ackDeadline = 0;
            statusLine("SCAM1 ACKED %lu\n", static_cast<unsigned long>(sequence));
            ++sequence;
        }
    } else if (ackDeadline != 0 && line.starts_with(nackPrefix) &&
               readNumber(line.substr(nackPrefix.size()), requested) && requested == sequence) {
        ++failedCaptures;
        stopCamera("HOST_REJECTED", ESP_ERR_INVALID_RESPONSE);
    }
}

void readCommands() {
    for (size_t read = 0; read < 64 && Serial.available() > 0; ++read) {
        const int input = Serial.read();
        if (input < 0) {
            return;
        }
        if (input != '\n') {
            if (commandSize < sizeof(command)) {
                command[commandSize++] = static_cast<char>(input);
            }
            continue;
        }
        std::string_view line(command, commandSize);
        commandSize = 0;
        if (line.size() == sizeof(command)) {
            continue;
        }
        if (line.ends_with('\r')) {
            line.remove_suffix(1);
        }
        handleCommand(line);
    }
}
}  // namespace

void setup() {
    const size_t txSize = Serial.setTxBufferSize(4096);
    const size_t rxSize = Serial.setRxBufferSize(512);
    Serial.begin(115200);
    Serial.setTxTimeoutMs(1);
    if (txSize != 4096 || rxSize != 512) {
        Serial.println("SCAM1 ERROR USB_INIT code=0x101 ESP_ERR_NO_MEM");
        return;
    }
    usbReady = true;
    const auto reset = esp_reset_reason();
    if (reset == ESP_RST_BROWNOUT || reset == ESP_RST_PANIC || reset == ESP_RST_INT_WDT ||
        reset == ESP_RST_TASK_WDT || reset == ESP_RST_WDT) {
        fault = "PREVIOUS_RESET";
        faultCode = ESP_ERR_INVALID_STATE;
        return;
    }
    if (!psramFound() || esp_psram_get_size() != 8 * 1024 * 1024) {
        fault = "PSRAM_UNAVAILABLE";
        faultCode = ESP_ERR_INVALID_STATE;
        return;
    }

    const esp_err_t result = esp_camera_init(&kCameraConfig);
    // Keep SDK logs out of the endpoint once the diagnostic protocol can start.
    esp_log_level_set("*", ESP_LOG_NONE);
    esp_log_set_vprintf([](const char*, va_list) { return 0; });
    if (result != ESP_OK) {
        stopCamera("CAMERA_INIT", result);
        return;
    }
    cameraInitialized = true;
    const sensor_t* sensor = esp_camera_sensor_get();
    sensorPid = sensor != nullptr ? sensor->id.PID : 0;
    if (sensorPid != OV3660_PID) {
        stopCamera("UNEXPECTED_SENSOR", ESP_ERR_NOT_SUPPORTED);
    }
}

void loop() {
    if (usbReady) {
        if (ackDeadline != 0 && esp_timer_get_time() >= ackDeadline) {
            ++failedCaptures;
            stopCamera("ACK_TIMEOUT", ESP_ERR_TIMEOUT);
        }
        if (!hostReady && !quietFault && millis() - lastStatusMs >= kStatusIntervalMs) {
            reportStatus();
        }
        readCommands();
    }
    delay(1);
}
