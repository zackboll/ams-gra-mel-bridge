// Only the camera backend is a recording. Control, channel, Buffer, and
// delivery all come from the linked SDK-free GigE provider.
#include <gige_mel/provider.hpp>
#include "recording_multistream_backend.hpp"

#include <cstdio>

namespace {
namespace rm = recording_multistream;
namespace b = gige_mel::backend;
std::shared_ptr<rm::Recording> recording;
std::weak_ptr<API_Manager> active_manager;
}

extern "C" std::shared_ptr<API_Manager> getAPI_Manager(const std::string& instance)
{
    const auto integers = rm::topology();
    const auto mixed = rm::mixed_topology();
    const auto& mono8 = integers.products.at(0); // 100 on source 0.
    const auto& mono16 = mixed.products.at(1);   // 300 on source 0.
    const auto& binary32 = mixed.products.at(2); // 200 on source 1.
    b::StreamTopology topology;
    if (instance == "mono8" || instance == "incompatible-acquisition")
        topology = {{integers.streams.at(0)}, {mono8}};
    else if (instance == "mono16") topology = {{mixed.streams.at(0)}, {mono16}};
    else if (instance == "mixed" || instance == "mixed-reversed")
        topology = {mixed.streams, {mono16, binary32}};
    else if (instance == "float32" || instance == "missing-agreement" || instance == "wrong-agreement")
        topology = {{mixed.streams.at(1)}, {binary32}};
    else return {};
    if (recording) return {};

    std::vector<gige_mel::ImageRepresentationAgreement> agreements;
    if (instance == "float32" || instance == "mixed" || instance == "mixed-reversed")
        agreements.push_back({binary32.id, b::float32});
    else if (instance == "wrong-agreement") {
        auto wrong = b::float32;
        wrong.sample.byte_order = b::ByteOrder::big_endian;
        agreements.push_back({binary32.id, wrong});
    }
    recording = std::make_shared<rm::Recording>();
    recording->declaration = std::move(topology);
    auto manager = gige_mel::make_api_manager({.instance = instance, .device_id = "recording"},
        std::make_shared<rm::Backend>(recording), std::move(agreements));
    active_manager = manager;
    return manager;
}

// Debugger-only marker after the worker has returned from the callback. It has
// no bridge/provider dispatch. The Ada caller does not use debugger state.
extern "C" void ams_mel_buffer_checkout_delivery_done() noexcept {}

extern "C" int ams_mel_buffer_checkout_deliver(unsigned product, unsigned frame, int expect_drop) noexcept
{
    using namespace std::chrono_literals;
    try {
        const auto manager = active_manager.lock();
        if (!manager || !recording || (expect_drop != 0 && expect_drop != 1)) return 0;
        const auto& products = recording->declaration.products;
        const auto p = std::ranges::find(products, b::ImageProductId{product}, &b::ImageProductDescriptor::id);
        if (p == products.end()) return 0;
        auto& source = recording->sources.at(p->source.value);
        const auto before = gige_mel::provider_statistics(manager);
        unsigned entered;
        {
            std::lock_guard lock(source.mutex);
            if (!source.live || !source.pending.empty()) return 0;
            entered = source.receives;
        }
        rm::deliver(recording, p->id, frame);
        {
            std::unique_lock lock(source.mutex);
            // The next receive entry after dequeue is after publication/drop
            // and source lease retirement, not merely after a queue pop.
            if (!source.changed.wait_for(lock, 3s, [&] {
                    return !source.live || (source.receives > entered && source.waiting != 0 &&
                        source.pending.empty() && source.held_leases == 0);
                }) || !source.live) return 0;
        }
        ams_mel_buffer_checkout_delivery_done();
        const auto after = gige_mel::provider_statistics(manager);
        const auto delivered = after.delivered_frames - before.delivered_frames;
        const auto dropped = after.dropped_no_buffer - before.dropped_no_buffer;
        std::fprintf(stderr, "product=%u frame=%u delivered=%llu dropped_no_buffer=%llu %s\n",
            product, frame, static_cast<unsigned long long>(delivered),
            static_cast<unsigned long long>(dropped), after.last_error.c_str());
        return delivered == static_cast<unsigned>(1 - expect_drop) &&
               dropped == static_cast<unsigned>(expect_drop) &&
               !after.rejected_frames && !after.callback_failures && !after.stream_failures;
    } catch (const std::exception& e) {
        std::fprintf(stderr, "checkout recording driver: %s\n", e.what());
        return 0;
    } catch (...) {
        return 0;
    }
}

extern "C" int ams_mel_buffer_checkout_retired(unsigned cycles) noexcept
{
    try {
        if (!recording || recording->opens != 1 || recording->closes != 1 || !active_manager.expired()) return 0;
        for (const auto& route : recording->declaration.streams) {
            auto& source = recording->sources.at(route.id.value);
            std::lock_guard lock(source.mutex);
            if (source.live || source.starts != cycles || source.retirements != cycles || source.waiting ||
                !source.pending.empty() || source.held_leases != 0) return 0;
        }
        return 1;
    } catch (...) {
        return 0;
    }
}
