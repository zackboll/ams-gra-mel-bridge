#pragma once

#include "provider_common.hpp"

#include <irmel/library/irmel-types/CommonIR_MEL.h>

#include <algorithm>
#include <array>
#include <charconv>
#include <cstdint>
#include <limits>

namespace ams_mel::internal {

/* Keep the existing ABI status and separately report the exact unsigned
 * provider Return, including an unrecognized value. No allocation after entry
 * into the provider, no fabricated Return on exceptions or local rejection. */
template<std::size_t N>
void write_ir_channel_return(const char (&prefix)[N], ams::iface::irmel::Return result,
                             char *out, std::size_t capacity, std::size_t *required) noexcept
{
    constexpr auto digits = std::numeric_limits<std::uint32_t>::digits10 + 1;
    std::array<char, N - 1U + digits> message{};
    auto *number = std::copy_n(prefix, N - 1U, message.data());
    const auto converted = std::to_chars(number, message.data() + message.size(),
                                         static_cast<std::uint32_t>(result));
    write_diagnostic({message.data(), static_cast<std::size_t>(converted.ptr - message.data())},
                     out, capacity, required);
}

} // namespace ams_mel::internal
