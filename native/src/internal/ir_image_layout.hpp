#pragma once

#include <irmel/library/irmel-types/CommonIR_MEL.h>

#include <cstddef>
#include <cstdint>
#include <limits>
#include <optional>
#include <utility>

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
        if (bits != 32 || report.bit_depth != 32 || agreement.alignment != Alignment::full)
            return std::nullopt;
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

// The explicit profile fixes sample interpretation, bpp and tight row policy.
// Do not require subframes to use the nominal capability's row pitch.
struct Acquisition {
    std::uint32_t depth{8};
    Order order{};
    Alignment alignment{};
    Sample sample{Sample::unsigned_integer};

    bool valid_u16() const noexcept
    {
        return sample == Sample::unsigned_integer && (order == Order::little || order == Order::big) &&
            (depth == 16 ? alignment == Alignment::full :
             (depth == 10 || depth == 12 || depth == 14) &&
             (alignment == Alignment::lsb || alignment == Alignment::msb));
    }

    bool valid_explicit() const noexcept
    {
        return valid_u16() || (sample == Sample::ieee_float && depth == 32 &&
            alignment == Alignment::full && (order == Order::little || order == Order::big));
    }

    std::uint32_t storage_bits() const noexcept
    {
        return sample == Sample::ieee_float ? 32U : depth == 8 ? 8U : 16U;
    }

    std::optional<Representation> admit(Report report) const noexcept
    {
        if (report.bit_depth != depth) return std::nullopt;
        if (depth == 8 && sample == Sample::unsigned_integer) return legacy_layout(report);
        const std::size_t width = report.width;
        const auto bytes = storage_bits() / 8;
        if (!valid_explicit() || width > std::numeric_limits<std::size_t>::max() / bytes)
            return std::nullopt;
        return checked_layout(report, {Storage::byte_aligned, sample,
            order, storage_bits(), width * bytes, alignment});
    }
};

struct HostRange {
    std::uintptr_t base;
    std::size_t size;
};

struct StorageBounds {
    std::uint64_t allocation_bytes, buffer_capacity_bytes;
    std::uint64_t buffer_offset_bytes, image_offset_bytes, image_bytes;
};

// Compare addresses numerically; never form a pointer beyond an allocation.
inline std::optional<StorageBounds> contains(
    HostRange registered, std::uintptr_t base, std::int64_t size,
    std::uintptr_t image, std::size_t bytes) noexcept
{
    if (!base || base != registered.base || size <= 0 || image < base || !bytes ||
        registered.size > std::numeric_limits<std::uintptr_t>::max() - base ||
        !std::in_range<std::uint64_t>(registered.size)) return std::nullopt;
    const auto capacity = static_cast<std::uint64_t>(size);
    const auto offset = image - registered.base;
    if (capacity > registered.size || bytes > capacity || offset > capacity - bytes)
        return std::nullopt;
    // The base match fixes Buffer offset at zero. Containment bounds both
    // the image offset and extent by the positive, uint64-representable capacity.
    return StorageBounds{static_cast<std::uint64_t>(registered.size), capacity, 0,
                         static_cast<std::uint64_t>(offset), static_cast<std::uint64_t>(bytes)};
}

} // namespace ams_mel::internal::image
