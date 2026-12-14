#pragma once

#include "shutdown.hpp"
#include "ir_nuc.hpp"
#include <irmel/library/irmel-types/LOS3D_KinematicsType.h>
#include <atomic>
#include <condition_variable>
#include <cstdio>
#include <cstdlib>
#include <functional>
#include <memory>
#include <mutex>
#include <vector>

// The provider callback and consumer share only value storage, never a Session.
struct Los3dState {
    explicit Los3dState(std::size_t capacity) : queue(capacity) {}
    std::mutex mutex, producer;
    std::condition_variable ready;
    std::vector<ams_mel_ir_los3d_v1> queue;
    std::size_t head{}, size{};
    ams_mel_ir_metadata_counters_v1 counters{};
    bool active{true}, failed{}, copying{};
    std::atomic<std::size_t> entries{};

    void receive(const ams::iface::irmel::LOS3D_KinematicsType *) noexcept;
    void stop(bool failure = false) noexcept;
    void await_copy();
    void drain(bool failure);
};

struct Los3dSlot {
    bool advertised{};
    std::shared_ptr<Los3dState> queue;
};

struct ams_mel_ir_los3d { std::shared_ptr<Los3dState> state; };

// Claim publishes the retained one-shot and increments the family's request
// count atomically. Neither callable depends on a public owner after reentry.
template<class Claim, class Finish>
ams_mel_status_t open_los3d(bool advertised, Claim claim, Finish finish,
    std::size_t depth, ams_mel_ir_los3d **output, ams_mel_ir_return_t *registration,
    char *out, std::size_t capacity, std::size_t *required) noexcept
{
    using namespace ams::iface;
    using ams_mel::internal::nuc_diagnostic;
    nuc_diagnostic("", out, capacity, required);
    if (!depth || !output || *output || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    if (!advertised) {
        nuc_diagnostic("LOS3D not advertised", out, capacity, required);
        return AMS_MEL_INITIALIZATION_FAILED;
    }
    try {
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
        if (std::getenv("AMS_MEL_TEST_LOS3D_ALLOCATION")) throw std::bad_alloc{};
#endif
        auto queue = std::make_shared<Los3dState>(depth);
        auto owner = std::make_unique<ams_mel_ir_los3d>();
        owner->state = queue;
        using Message = irmel::LOS3D_KinematicsType;
        std::function<void(irmel::Channel&, const Message*)> callback =
            [queue](irmel::Channel&, const Message *value) noexcept { queue->receive(value); };
        auto channel = claim(queue);
        if (!channel) {
            nuc_diagnostic("LOS3D ineligible or already attempted", out, capacity, required);
            return AMS_MEL_INVALID_ARGUMENT;
        }
        ams_mel_status_t status = AMS_MEL_OK;
        try {
            const auto result = channel->registerMetadataCallback(callback);
            const auto code = static_cast<std::uint32_t>(result);
            if (registration) *registration = code;
            if (result != irmel::Return::Success) {
                char text[96];
                std::snprintf(text, sizeof text, "LOS3D registration refused: Return=%lu",
                              static_cast<unsigned long>(code));
                nuc_diagnostic(text, out, capacity, required);
                status = AMS_MEL_PROVIDER_FAILED;
            }
        } catch (...) {
            nuc_diagnostic("LOS3D registration threw", out, capacity, required);
            status = AMS_MEL_PROVIDER_EXCEPTION;
        }
        if (status != AMS_MEL_OK) queue->stop(true);
        channel.reset();
        if (!finish() && status == AMS_MEL_OK) {
            queue->stop(true);
            nuc_diagnostic("LOS3D deferred cleanup failed", out, capacity, required);
            return AMS_MEL_PROVIDER_FAILED;
        }
        if (status == AMS_MEL_OK) *output = owner.release();
        return status;
    } catch (...) {
        nuc_diagnostic("LOS3D preparation failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
}
