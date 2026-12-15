#pragma once

#include <irmel/library/irmel-types/CommonIR_MEL.h>

#include <cstddef>
#include <cstdint>
#include <limits>
#include <optional>

namespace ams_mel::internal::image {

using ams::iface::irmel::PixelFormat;

// FrameHeader fields, plus the dynamic range reported at stream admission.
struct Report {
    PixelFormat format;
    std::uint32_t bit_depth, bits_per_pixel, width, height, bands;
    std::uint8_t band_index;
};

enum class Storage { unspecified, byte_aligned, packed };
enum class Sample { unspecified, unsigned_integer, signed_integer, ieee_float };
enum class Order { unspecified = 0, little = 1, big = 2 };
enum class Alignment { full = 0, lsb = 1, msb = 2 };

// Independent agreement: one scalar per column, pitch between row starts,
// no padding after the last row. No default interpretation of MEL metadata.
struct Agreement {
    Storage storage{};
    Sample sample{};
    Order order{};
    std::uint32_t storage_bits{};
    std::size_t row_pitch_bytes{};
    Alignment alignment{};
};

struct Representation {
    Report reported;
    Agreement agreed;
    std::size_t payload_bytes;
};

inline std::optional<Representation> checked_layout(Report report, Agreement agreement) noexcept
{
    const auto bits = agreement.storage_bits;
    if (report.format != PixelFormat::Mono || report.bands != 1 ||
        !report.width || !report.height || !report.bit_depth || report.bit_depth > bits ||
        agreement.storage != Storage::byte_aligned || report.bits_per_pixel != bits ||
        (bits != 8 && bits != 16 && bits != 32)) return std::nullopt;

    switch (agreement.sample) {
    case Sample::unsigned_integer:
    case Sample::signed_integer:
        break;
    case Sample::ieee_float:
        if (bits != 32 || report.bit_depth != 32) return std::nullopt;
        break;
    default:
        return std::nullopt;
    }
    if (agreement.order != Order::little && agreement.order != Order::big &&
        !(bits == 8 && agreement.order == Order::unspecified)) return std::nullopt;

    constexpr auto limit = std::numeric_limits<std::size_t>::max();
    const std::size_t scalar = bits / 8;
    if (report.width > limit / scalar) return std::nullopt;
    const std::size_t row = report.width * scalar;
    const auto pitch = agreement.row_pitch_bytes;
    if (pitch < row || report.height - 1U > (limit - row) / pitch) return std::nullopt;
    return Representation{report, agreement, (report.height - 1U) * pitch + row};
}

// The legacy agreement. Open checks the capability, then each
// callback must independently satisfy the same format/depth/band restriction.
inline bool mono8(PixelFormat format, std::uint32_t depth, std::uint32_t bands) noexcept
{
    return format == PixelFormat::Mono && depth == 8 && bands == 1;
}

inline std::optional<Representation> legacy_layout(Report report) noexcept
{
    if (!mono8(report.format, report.bit_depth, report.bands)) return std::nullopt;
    return checked_layout(report, {Storage::byte_aligned, Sample::unsigned_integer,
                                   Order::unspecified, 8, report.width});
}

// The profile fixes bpp, unsigned interpretation and tight row policy.
// Do not require subframes to use the nominal capability's row pitch.
struct Acquisition {
    std::uint32_t depth{8};
    Order order{};
    Alignment alignment{};

    bool valid_u16() const noexcept
    {
        return (order == Order::little || order == Order::big) &&
            (depth == 16 ? alignment == Alignment::full :
             (depth == 10 || depth == 12 || depth == 14) &&
             (alignment == Alignment::lsb || alignment == Alignment::msb));
    }

    std::optional<Representation> admit(Report report) const noexcept
    {
        if (report.bit_depth != depth) return std::nullopt;
        if (depth == 8) return legacy_layout(report);
        const std::size_t width = report.width;
        if (!valid_u16() || width > std::numeric_limits<std::size_t>::max() / 2)
            return std::nullopt;
        return checked_layout(report, {Storage::byte_aligned, Sample::unsigned_integer,
            order, 16, std::size_t{report.width} * 2, alignment});
    }
};

struct HostRange {
    std::uintptr_t base;
    std::size_t size;
};

// Compare addresses numerically; never form a pointer beyond an allocation.
inline bool contains(HostRange registered, std::uintptr_t base, std::int64_t size,
                     std::uintptr_t image, std::size_t bytes) noexcept
{
    if (!base || base != registered.base || size <= 0 || image < base || !bytes ||
        registered.size > std::numeric_limits<std::uintptr_t>::max() - base) return false;
    const auto capacity = static_cast<std::uint64_t>(size);
    return capacity <= registered.size && bytes <= capacity && image - base <= capacity - bytes;
}

} // namespace ams_mel::internal::image
