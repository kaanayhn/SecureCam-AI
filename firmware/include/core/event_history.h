#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <string_view>

namespace securecam {

using ArmSessionId = std::array<std::uint8_t, 16>;

// Equality is byte-exact after UTF-8 validation and Unicode whitespace trimming.
std::optional<std::string_view> normalize_event_id(std::string_view input);

class EventHistory {
public:
    static constexpr std::size_t capacity = 32;
    static constexpr std::size_t max_codepoints = 128;
    static constexpr std::size_t max_bytes = 4 * max_codepoints;

    enum class Match { Missing, CurrentSession, PreviousSession };

    Match find(std::string_view normalized_id, const ArmSessionId& session) const;
    // Insert only validated, missing IDs. The oldest insertion is overwritten when full.
    void remember(std::string_view normalized_id, const ArmSessionId& session);
    std::size_t size() const { return size_; }

private:
    struct Entry {
        std::array<char, max_bytes> id{};
        ArmSessionId session{};
        std::uint16_t length = 0;
    };

    std::array<Entry, capacity> entries_{};
    std::uint16_t next_ = 0;
    std::uint16_t size_ = 0;
};

}  // namespace securecam
