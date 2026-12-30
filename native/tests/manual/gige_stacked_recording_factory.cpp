// Test-only composition: qualify the unmodified GigE provider's delivery worker
// using its committed SDK-free recording backend, not the default factory.
#include <gige_mel/provider.hpp>
#include "recording_stack_backend.hpp"

#include <cstdio>

namespace {
std::shared_ptr<recording_stack::Recording> recording;
std::weak_ptr<API_Manager> active_manager;
unsigned delivered{};
}

// getControl and getBuffer are resolved from the linked provider DSO.
extern "C" std::shared_ptr<API_Manager> getAPI_Manager(const std::string& instance)
{
    if (instance != "synthetic" || recording) return {};
    recording = std::make_shared<recording_stack::Recording>();
    auto manager = gige_mel::make_api_manager({}, std::make_shared<recording_stack::Backend>(recording));
    active_manager = manager;
    return manager;
}

extern "C" int ams_mel_gige_witness_deliver(unsigned id) noexcept
{
    using namespace std::chrono_literals;
    try {
        const auto stream = recording->latest;
        if (!stream) return 0;
        stream->deliver(recording_stack::support(), id);
        bool continued;
        {
            std::unique_lock lock(stream->mutex);
            if (!stream->changed.wait_for(lock, 3s, [&] {
                    return stream->stopped || (!stream->pending && stream->delivery_receive != 0 &&
                                               stream->receives > stream->delivery_receive);
                })) {
                std::fprintf(stderr, "stack %u: recording barrier timed out\n", id);
                return 0;
            }
            continued = !stream->stopped;
        }
        const auto stats = gige_mel::provider_statistics(active_manager.lock());
        std::fprintf(stderr, "stack %u: continued=%d delivered=%llu callback_failures=%llu "
                     "no_buffer=%llu stream_failures=%llu diagnostic=%s\n", id, continued,
                     static_cast<unsigned long long>(stats.delivered_frames),
                     static_cast<unsigned long long>(stats.callback_failures),
                     static_cast<unsigned long long>(stats.dropped_no_buffer),
                     static_cast<unsigned long long>(stats.stream_failures), stats.last_error.c_str());
        return continued && stats.delivered_frames == ++delivered && !stats.callback_failures &&
               !stats.dropped_no_buffer && !stats.stream_failures && !stats.rejected_frames;
    } catch (const std::exception& e) {
        std::fprintf(stderr, "recording driver: %s\n", e.what());
        return 0;
    } catch (...) {
        return 0;
    }
}

extern "C" int ams_mel_gige_witness_stopped() noexcept
{
    const auto stream = recording->latest;
    if (!stream) return 0;
    std::lock_guard lock(stream->mutex);
    return stream->stopped && stream->destroyed == 1 && recording->opens == 1;
}
