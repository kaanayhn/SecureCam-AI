#pragma once

#include <cstddef>
#include <initializer_list>
#include <iostream>
#include <stdexcept>
#include <string>
#include <string_view>

#define CHECK(...) \
    do { if (!(__VA_ARGS__)) throw std::runtime_error( \
        std::to_string(__LINE__) + ": " #__VA_ARGS__); } while (false)

struct NativeTestCase {
    const char* name;
    void (*run)();
};

struct TestTotals {
    std::size_t passed;
    std::size_t failed;
};

inline TestTotals run_cases(std::initializer_list<NativeTestCase> cases) {
    std::size_t failures = 0;
    for (const auto& test : cases) {
        try {
            test.run();
            std::cout << "PASS " << test.name << '\n';
        } catch (const std::exception& error) {
            ++failures;
            std::cout << "FAIL " << test.name << ' ' << error.what() << '\n';
        }
    }
    return {cases.size() - failures, failures};
}

TestTotals run_integration_cases();
TestTotals run_telegram_cases();
TestTotals run_network_cases();
TestTotals run_camera_adapter_cases();
TestTotals run_buzzer_adapter_cases();
int emit_device_contract();
std::string_view native_test_jpeg();
