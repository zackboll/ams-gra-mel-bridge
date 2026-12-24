#include "internal/ir_image_layout.hpp"

#include <array>
#include <cstdio>

#define CHECK(condition) do { if (!(condition)) { \
    std::fprintf(stderr, "layout failure at %d: %s\n", __LINE__, #condition); return 1; \
} } while (false)

int main()
{
    using namespace ams_mel::internal::image;
    constexpr Report mono{PixelFormat::Mono, 8, 8, 4, 3, 1, 31};
    const auto frame = legacy_layout(mono);
    CHECK(frame && frame->payload_bytes == 12 && frame->reported.band_index == 31);
    CHECK(frame->agreed.row_pitch_bytes == 4 && frame->agreed.storage_bits == 8 &&
          frame->agreed.sample == Sample::unsigned_integer);
    auto report = mono;
    report.width = 0;
    CHECK(!legacy_layout(report));
    report = mono;
    report.height = 0;
    CHECK(!legacy_layout(report));
    report = mono;
    report.width = report.height = UINT32_MAX;
    constexpr auto maximum = std::uint64_t{UINT32_MAX} * UINT32_MAX;
    const auto huge = legacy_layout(report);
    if constexpr (SIZE_MAX >= maximum) {
        CHECK(huge && huge->payload_bytes == maximum);
    } else {
        CHECK(!huge);
    }
    report.bit_depth = report.bits_per_pixel = 32;
    CHECK(!checked_layout(report, {Storage::byte_aligned, Sample::ieee_float,
                                   Order::big, 32, SIZE_MAX}));

    auto agreement = frame->agreed;
    CHECK(!checked_layout(mono, {}));
    agreement.row_pitch_bytes = 0;
    CHECK(!checked_layout(mono, agreement));
    agreement.row_pitch_bytes = 3;
    CHECK(!checked_layout(mono, agreement));
    agreement.row_pitch_bytes = SIZE_MAX / 2;
    CHECK(!checked_layout(mono, agreement)); // final row addition would wrap
    agreement.row_pitch_bytes = 6;
    const auto padded = checked_layout(mono, agreement);
    CHECK(padded && padded->payload_bytes == 16); // no final-row padding
    agreement.sample = Sample::unspecified;
    CHECK(!checked_layout(mono, agreement));
    agreement = frame->agreed;
    agreement.storage = Storage::unspecified;
    CHECK(!checked_layout(mono, agreement));
    for (const auto format : {PixelFormat::Bayer, PixelFormat::RGB, static_cast<PixelFormat>(9)}) {
        report = mono;
        report.format = format;
        CHECK(!checked_layout(report, frame->agreed) && !legacy_layout(report));
    }
    report = mono;
    report.bands = 2;
    CHECK(!checked_layout(report, frame->agreed) && !legacy_layout(report));
    report = mono;
    report.bit_depth = 12;
    CHECK(!legacy_layout(report) && !checked_layout(report, frame->agreed));
    report.bits_per_pixel = 12;
    CHECK(!checked_layout(report, {Storage::packed, Sample::unsigned_integer, Order::little, 12, 6}));
    agreement = {Storage::byte_aligned, Sample::unsigned_integer, Order::little, 16, 8};
    CHECK(!checked_layout(report, agreement));
    report.bits_per_pixel = 16;
    const auto unpacked = checked_layout(report, agreement);
    CHECK(unpacked && unpacked->payload_bytes == 24 && !legacy_layout(report));
    agreement.sample = Sample::signed_integer;
    CHECK(checked_layout(report, agreement));
    agreement.order = Order::unspecified;
    CHECK(!checked_layout(report, agreement));
    report.bit_depth = report.bits_per_pixel = 32;
    CHECK(!legacy_layout(report) && !checked_layout(report, {}));
    agreement = {Storage::byte_aligned, Sample::unspecified, Order::big, 32, 16};
    CHECK(!checked_layout(report, agreement));
    agreement.sample = Sample::ieee_float;
    const auto floating = checked_layout(report, agreement);
    CHECK(floating && floating->payload_bytes == 48);
    const Acquisition binary32{32, Order::big, Alignment::full, Sample::ieee_float};
    CHECK(binary32.admit(report) && !binary32.valid_u16());
    CHECK(!Acquisition{}.admit(report));
    const Acquisition integer{32, Order::big, Alignment::full};
    CHECK(!integer.admit(report));
    auto huge_float = report;
    huge_float.width = huge_float.height = UINT32_MAX;
    CHECK(!binary32.admit(huge_float));
    agreement.row_pitch_bytes = 19;
    const auto pitched = checked_layout(report, agreement);
    CHECK(pitched && pitched->payload_bytes == 54);
    agreement.row_pitch_bytes = 15;
    CHECK(!checked_layout(report, agreement));
    agreement.row_pitch_bytes = 16;
    agreement.sample = Sample::unsigned_integer;
    CHECK(checked_layout(report, agreement)); // same bytes, different interpretation

    std::array<std::uint8_t, 16> storage{};
    const auto base = reinterpret_cast<std::uintptr_t>(storage.data());
    const HostRange host{base, storage.size()};
    const auto distinct = contains(host, base, 16, base + 4, frame->payload_bytes);
    CHECK(distinct && distinct->image_offset_bytes == 4);
    const auto equal = contains(host, base, 12, base, frame->payload_bytes);
    CHECK(equal && equal->image_offset_bytes == 0);
    CHECK(!contains(host, base, 15, base + 4, frame->payload_bytes));
    CHECK(!contains(host, base, 16, base + 5, frame->payload_bytes));
    CHECK(!contains(host, base, 17, base, 12));
    CHECK(!contains(host, base + 1, 15, base + 1, 12));
    CHECK(!contains(host, base, -1, base, 12));
    CHECK(!contains(host, base, 16, base - 1, 12));
    CHECK(!contains(host, base, 16, base + 16, 1));
    CHECK(!contains(host, base, 16, base, SIZE_MAX));
    CHECK(!contains({UINTPTR_MAX - 3, 4}, UINTPTR_MAX - 3, 4, UINTPTR_MAX - 3, 1));
}
