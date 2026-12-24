// Drive the pinned companion's existing recording fixture. The linked provider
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
}

extern "C" std::shared_ptr<API_Manager> getAPI_Manager(const std::string& instance)
{
    if (recording || (instance != "image-profiles" && instance != "float-profiles" &&
                      instance != "missing-agreement" && instance != "wrong-agreement")) return {};
    recording = std::make_shared<rm::Recording>();
    // Mono12 is from topology(); the two Float32 routes and Mono16 are from
    // mixed_topology(). Use either whole topology as committed; do not add or
    // modify product descriptors, source bytes, offsets or agreement semantics.
    const bool integers = instance == "image-profiles";
    if (!integers) recording->declaration = rm::mixed_topology();
    std::vector<gige_mel::ImageRepresentationAgreement> agreements;
    if (instance == "float-profiles") agreements = {{{100}, b::float32}, {{200}, b::float32}};
    if (instance == "wrong-agreement") {
        auto wrong_order = b::float32;
        wrong_order.sample.byte_order = b::ByteOrder::big_endian;
        agreements = {{{100}, wrong_order}, {{200}, b::float32}};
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
        rm::deliver(recording, {product}, frame);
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

// Optional debugger marker for the real provider's Buffer getter call-count check.
// No bridge or provider API is called here.
extern "C" void ams_mel_image_profiles_bounds_probe(int) noexcept {}
