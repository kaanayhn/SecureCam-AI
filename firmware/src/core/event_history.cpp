#include "core/event_history.h"

#include <algorithm>

namespace securecam {
namespace {

bool unicode_whitespace(std::uint32_t codepoint) {
    return (codepoint >= 0x09 && codepoint <= 0x0d) || codepoint == 0x20 ||
           codepoint == 0x85 || codepoint == 0xa0 || codepoint == 0x1680 ||
           (codepoint >= 0x2000 && codepoint <= 0x200a) || codepoint == 0x2028 ||
           codepoint == 0x2029 || codepoint == 0x202f || codepoint == 0x205f || codepoint == 0x3000;
}

// Read one Unicode scalar value. Reject overlong encodings, surrogates and invalid bytes.
bool read_utf8(std::string_view input, std::size_t& offset, std::uint32_t& codepoint) {
    const auto first = static_cast<std::uint8_t>(input[offset++]);
    if (first < 0x80) {
        codepoint = first;
        return true;
    }
    if (first < 0xc2 || first > 0xf4) {
        return false;
    }
    const std::size_t remaining = first < 0xe0 ? 1 : (first < 0xf0 ? 2 : 3);
    constexpr std::uint32_t minimum[] = {0, 0x80, 0x800, 0x10000};
    if (input.size() - offset < remaining) {
        return false;
    }
    codepoint = first & (0x7fu >> (remaining + 1));
    for (std::size_t index = 0; index < remaining; ++index) {
        const auto byte = static_cast<std::uint8_t>(input[offset++]);
        if ((byte & 0xc0u) != 0x80u) {
            return false;
        }
        codepoint = (codepoint << 6) | (byte & 0x3fu);
    }
    return codepoint >= minimum[remaining] && codepoint <= 0x10ffff &&
           (codepoint < 0xd800 || codepoint > 0xdfff);
}

}  // namespace

std::optional<std::string_view> normalize_event_id(std::string_view input) {
    auto first = std::string_view::npos;
    std::size_t last = 0;
    std::size_t count = 0;
    std::size_t offset = 0;
    while (offset < input.size()) {
        const auto start = offset;
        std::uint32_t codepoint = 0;
        if (!read_utf8(input, offset, codepoint)) {
            return std::nullopt;
        }
        if (!unicode_whitespace(codepoint)) {
            if (first == std::string_view::npos) {
                first = start;
            }
            last = offset;
            if (count >= EventHistory::max_codepoints) {
                return std::nullopt;
            }
        }
        if (first != std::string_view::npos) {
            ++count;
        }
    }
    if (first == std::string_view::npos) {
        return std::nullopt;
    }
    return input.substr(first, last - first);
}

EventHistory::Match EventHistory::find(std::string_view id, const ArmSessionId& session) const {
    for (std::size_t index = 0; index < size_; ++index) {
        const auto& entry = entries_[index];
        if (id == std::string_view(entry.id.data(), entry.length)) {
            return entry.session == session ? Match::CurrentSession : Match::PreviousSession;
        }
    }
    return Match::Missing;
}

void EventHistory::remember(std::string_view id, const ArmSessionId& session) {
    if (id.empty() || id.size() > max_bytes) {
        return;
    }
    auto& entry = entries_[next_];
    std::copy(id.begin(), id.end(), entry.id.begin());
    entry.session = session;
    entry.length = static_cast<std::uint16_t>(id.size());

    next_ = static_cast<std::uint16_t>((next_ + 1) % capacity);
    if (size_ < capacity) {
        ++size_;
    }
}

}  // namespace securecam
