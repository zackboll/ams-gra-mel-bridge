// Drive the pinned companion's recording fixture. The linked provider
// supplies getControl/getBuffer, routing, HostBuffer and callback delivery.
#include <gige_mel/provider.hpp>
#include "recording_multistream_backend.hpp"

#include <cstdio>

namespace {
namespace rm = recording_multistream;
namespace b = gige_mel::backend;
std::shared_ptr<rm::Recording> recording;
std::weak_ptr<API_Manager> active_manager;
std::uint64_t deliveries{};

constexpr b::ImageProductDescriptor mono_peer{
    {301}, {1}, b::mono16, {7, 5, 11, 12, 11, std::chrono::milliseconds{4}}, 18, 86};

// The companion's Mono16 vector is specific to product 300. Supply source
// bytes only for the second Mono16 product, using the same recording receiver.
void deliver_mono_peer(const b::ImageProductDescriptor& product, std::uint32_t frame)
{
    struct Pixels {
        std::shared_ptr<rm::Recording> owner;
        rm::Source& source;
        std::vector<std::byte> data;
        Pixels(const std::shared_ptr<rm::Recording>& r, rm::Source& s, std::size_t size)
            : owner(r), source(s), data(size, std::byte{0xa7}) {
            ++source.held_leases;
        }
        ~Pixels() { --source.held_leases; }
    };
    auto& source = recording->sources.at(product.source.value);
    std::lock_guard lock(source.mutex);
    if (!source.live || !source.pending.empty()) throw std::runtime_error("Mono16 peer not ready");
    const auto& c = product.configuration;
    const auto pitch = *product.row_stride_bytes;
    auto pixels = std::make_shared<Pixels>(recording, source, *product.span_bytes);
    constexpr std::uint16_t words[]{0xfedc, 0x1234, 0x8001, 0x0abc, 0xffff, 0x4000, 0x0102, 0x1001};
    for (std::size_t y = 0; y < c.height; ++y) for (std::size_t x = 0; x < c.width; ++x) {
        const auto word = words[(x + 5 * y + frame) % std::size(words)];
        pixels->data[y * pitch + 2 * x] = static_cast<std::byte>(word & 0xffu);
        pixels->data[y * pitch + 2 * x + 1] = static_cast<std::byte>(word >> 8);
    }
    b::FrameDescriptor d;
    d.source = product.source;
    d.product = product.id;
    d.configuration = c;
    d.width = c.width;
    d.height = c.height;
    d.row_stride_bytes = pitch;
    d.representation = product.representation;
    d.native_frame_id = (1ULL << 43) | frame;
    d.stream_generation = source.generation;
    d.configuration_generation = source.token;
    d.timestamp = {std::chrono::nanoseconds{product.id.value * 1000 + frame}, b::ClockDomain::host_monotonic,
                   b::TimestampEvent::integration_start, true, product.id.value};
    source.pending.emplace_back(d, std::span(pixels->data), pixels);
    source.changed.notify_all();
}
}

extern "C" std::shared_ptr<API_Manager> getAPI_Manager(const std::string& instance)
{
    const bool integers = instance == "image-profiles";
    const bool float_pair = instance == "float-profiles" || instance == "missing-agreement" ||
                            instance == "wrong-agreement" || instance == "wrong-peer-agreement";
    const bool mono_pair = instance == "mono-pair";
    const bool mixed = instance == "mixed" || instance == "mixed-wrong-agreement";
    const bool single = instance == "mono-control";
    if (recording || !(integers || float_pair || mono_pair || mixed || single)) return {};
    recording = std::make_shared<rm::Recording>();
    if (!integers) {
        const auto base = rm::mixed_topology();
        const auto& mono = base.products.at(1); // Product 300, receiver 0.
        auto float_peer = base.products.at(2); // Product 200, receiver 1.
        // Fixed source metadata, not a rate-control operation or a claim about
        // real arrival cadence. Keep the companion binary32 payload generator.
        float_peer.configuration = {11, 4, 13, 14, 17, std::chrono::milliseconds{3}};
        float_peer.row_stride_bytes = 49;
        float_peer.span_bytes = 191;
        if (float_pair) recording->declaration = {base.streams, {base.products.at(0), float_peer}};
        if (mono_pair) recording->declaration = {base.streams, {mono, mono_peer}};
        if (mixed) recording->declaration = {base.streams, {mono, float_peer}};
        if (single) recording->declaration = {{base.streams.at(0)}, {mono}};
    }
    std::vector<gige_mel::ImageRepresentationAgreement> agreements;
    if (instance == "float-profiles") agreements = {{{100}, b::float32}, {{200}, b::float32}};
    if (instance == "mixed") agreements = {{{200}, b::float32}};
    if (instance == "missing-agreement") agreements = {{{100}, b::float32}};
    if (instance == "wrong-agreement" || instance == "wrong-peer-agreement" ||
        instance == "mixed-wrong-agreement") {
        auto wrong_order = b::float32;
        wrong_order.sample.byte_order = b::ByteOrder::big_endian;
        if (!mixed) agreements.push_back({{100}, instance == "wrong-agreement" ? wrong_order : b::float32});
        agreements.push_back({{200}, instance == "wrong-agreement" ? b::float32 : wrong_order});
    }
    auto manager = gige_mel::make_api_manager({.instance = instance, .device_id = "recording"},
        std::make_shared<rm::Backend>(recording), std::move(agreements));
    active_manager = manager;
    return manager;
}

extern "C" int ams_mel_image_profiles_deliver(unsigned product, unsigned frame) noexcept
{
    using namespace std::chrono_literals;
    try {
        const auto manager = active_manager.lock();
        if (!manager || !recording) return 0;
        const auto& products = recording->declaration.products;
        const auto p = std::ranges::find(products, b::ImageProductId{product}, &b::ImageProductDescriptor::id);
        if (p == products.end()) return 0;
        auto& source = recording->sources.at(p->source.value);
        if (p->id == mono_peer.id) deliver_mono_peer(*p, frame);
        else rm::deliver(recording, {product}, frame);
        {
            std::unique_lock lock(source.mutex);
            // A receive after this delivery is stronger than a counter tick:
            // the callback has returned and the worker can consume another input.
            if (!source.changed.wait_for(lock, 3s, [&] {
                    return !source.live || (source.pending.empty() && source.waiting != 0);
                }) || !source.live) return 0;
        }
        const auto stats = gige_mel::provider_statistics(manager);
        std::fprintf(stderr, "product=%u frame=%u delivered=%llu no_buffer=%llu rejected=%llu callback=%llu worker=%llu %s\n",
            product, frame, static_cast<unsigned long long>(stats.delivered_frames),
            static_cast<unsigned long long>(stats.dropped_no_buffer),
            static_cast<unsigned long long>(stats.rejected_frames),
            static_cast<unsigned long long>(stats.callback_failures),
            static_cast<unsigned long long>(stats.stream_failures), stats.last_error.c_str());
        return stats.delivered_frames == ++deliveries && !stats.dropped_no_buffer &&
               !stats.rejected_frames && !stats.callback_failures && !stats.stream_failures;
    } catch (const std::exception& e) {
        std::fprintf(stderr, "image recording driver: %s\n", e.what());
        return 0;
    } catch (...) {
        return 0;
    }
}

extern "C" int ams_mel_image_profiles_retired() noexcept
{
    try {
        if (!recording || recording->opens != 1 || recording->closes != 1) return 0;
        for (const auto& route : recording->declaration.streams) {
            auto& source = recording->sources.at(route.id.value);
            std::lock_guard lock(source.mutex);
            if (source.live || source.starts != 1 || source.retirements != 1 || source.waiting ||
                !source.pending.empty() || source.held_leases != 0) return 0;
        }
        return 1;
    } catch (...) {
        return 0;
    }
}

// Optional debugger marker for the real provider's Buffer getter call-count check.
// No bridge or provider API is called here.
extern "C" void ams_mel_image_profiles_bounds_probe(int) noexcept {}
