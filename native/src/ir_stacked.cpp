/* Required StackedImage channel details, with independent opt-in LOS3D and
 * stack-header delivery. No image buffers are created by this channel owner. */
#include "internal/shutdown.hpp"
#include "internal/ir_los3d.hpp"
#include <ams_mel/abi.h>
#include "internal.hpp"
#include "internal/ir_channel.hpp"
#include "internal/ir_channel_return.hpp"
#include "internal/common_channel_requests.hpp"
#include "internal/channel_disable.hpp"
#include "internal/channel_buffer_registration.hpp"
#include "internal/channel_comms_metadata.hpp"
#include "internal/ir_detach_observation.hpp"
#include "internal/release_observer.hpp"

#include <irmel/library/stacked-image/StackedImageChannel.h>
#include <irmel/library/stacked-image/StackedImageListener.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <mutex>
#include <new>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

struct ams_mel_ir_stack_header {
    ams_mel_ir_stack_header_v1 value{};
    std::string capability_label, activity_label;
};

namespace {
constexpr ams_mel_ir_detach_result_v1 pending_detach{
    AMS_MEL_IR_DETACH_OWNER_CONSUMED, AMS_MEL_IR_DETACH_PENDING, 0U,
    AMS_MEL_IR_DETACH_CLEANUP_PENDING, 0U};

// No link back to any provider, channel, Session, request or callback.
struct DetachSnapshot {
    std::mutex mutex;
    std::condition_variable changed;
    ams_mel_ir_detach_result_v1 result{pending_detach};

    void publish(const ams_mel_ir_detach_result_v1& value)
    {
        {
            std::lock_guard lock{mutex};
            result = value;
        }
        changed.notify_all();
    }
};
} // namespace

struct ams_mel_ir_detach_observation { std::shared_ptr<DetachSnapshot> snapshot; };

namespace {
using namespace ams::iface;

bool valid_utf8(std::string_view value) noexcept
{
    std::size_t index = 0;
    while (index < value.size()) {
        const auto lead = static_cast<unsigned char>(value[index]);
        if (lead == 0U) return false;
        if (lead <= 0x7fU) { ++index; continue; }
        std::size_t trailing{};
        std::uint32_t point{};
        if (lead >= 0xc2U && lead <= 0xdfU) { trailing = 1U; point = lead & 0x1fU; }
        else if (lead >= 0xe0U && lead <= 0xefU) { trailing = 2U; point = lead & 0x0fU; }
        else if (lead >= 0xf0U && lead <= 0xf4U) { trailing = 3U; point = lead & 0x07U; }
        else return false;
        if (index + trailing >= value.size()) return false;
        for (std::size_t offset = 1; offset <= trailing; ++offset) {
            const auto byte = static_cast<unsigned char>(value[index + offset]);
            if ((byte & 0xc0U) != 0x80U) return false;
            point = (point << 6U) | (byte & 0x3fU);
        }
        if ((trailing == 2U && point < 0x800U) ||
            (trailing == 3U && point < 0x10000U) || point > 0x10ffffU ||
            (point >= 0xd800U && point <= 0xdfffU)) return false;
        index += trailing + 1U;
    }
    return true;
}

void diagnostic(std::string_view text, char *out, std::size_t capacity,
                std::size_t *required) noexcept
{
    if (required) *required = text.size() + 1U;
    if (out && capacity) {
        std::size_t copied = std::min(text.size(), capacity - 1U);
        while (copied && !valid_utf8(text.substr(0U, copied))) --copied;
        std::memcpy(out, text.data(), copied);
        out[copied] = '\0';
    }
}

bool valid_view(const ams_mel_string_view_v1& value) noexcept
{ return value.data ? valid_utf8({value.data, value.size}) : value.size == 0U; }

std::string copy_view(const ams_mel_string_view_v1& value)
{ return value.size ? std::string{value.data, value.size} : std::string{}; }

mel::UCI_ID convert_id(const ams_mel_uci_id_v1& value)
{
    std::array<std::uint8_t, mel::UUID_SIZE> uuid{};
    std::copy(std::begin(value.uuid), std::end(value.uuid), uuid.begin());
    return {uuid, copy_view(value.descriptive_label)};
}

/* The required StackedImage channel is distinct from an acquisition service. */
static_assert(static_cast<std::uint32_t>(irmel::ChannelType::StackedImage) ==
              AMS_MEL_IR_CHANNEL_STACKED_IMAGE);
static_assert(AMS_MEL_IR_CHANNEL_STACKED_IMAGE == 6U);

enum class Lifecycle { Attached, Enabling, Enabled, Disabling, Failed, Closed };

constexpr std::size_t max_stack_headers = 64U;
using StackReleaseEvents = ams_mel::internal::ReleaseEvents<ams_mel_ir_stacked_release_event_v1>;
struct StackInbox {
    explicit StackInbox(std::size_t depth) : queue(depth) {}
    std::vector<std::unique_ptr<ams_mel_ir_stack_header>> queue;
    std::condition_variable changed;
    std::size_t head{}, size{};
    // Own the exact checkout before any provider release attempt. Reentrant or
    // concurrent deliveries transfer ownership to the running return executor.
    struct ReturnSlot {
        std::shared_ptr<irmel::Buffer> buffer;
        std::uint32_t reason{};
    };
    std::array<ReturnSlot, max_stack_headers> returns;
    std::size_t return_head{}, obligations{};
    bool uncertain{};
    std::weak_ptr<StackReleaseEvents> release_observer;

    // Caller holds the Stacked state mutex. No pointer enters the event.
    void observe(std::uint32_t reason, bool attempted, ams_mel_ir_release_result_v1 result) noexcept
    {
        if (const auto observer = release_observer.lock())
            observer->publish({reason, attempted ? 1U : 0U, result});
    }

    void observe_retained(std::uint32_t reason) noexcept
    {
        observe(reason, false, {AMS_MEL_IR_RELEASE_UNCERTAIN, 0U, 0U, 0U});
    }
};

/* Owns the complete Stacked provider graph: the Session state (and thus
 * Control, manager and provider library), the attached generic Channel and its
 * StackedImageChannel view. `requests` counts admitted inherited common
 * Channel requests and temporary registration/query operations; it is never shared with
 * C2, Track, Health, Instrumentation or Image accounting. */
struct StackedState {
    Los3dSlot los3d;
    ams_mel_common::BufferRegistrations application_buffers;
    std::shared_ptr<CommsMetadataState> comms_metadata;
    bool comms_metadata_attempted{};
    std::mutex mutex;
    std::shared_ptr<SessionState> session;
    std::shared_ptr<irmel::Channel> channel;
    std::shared_ptr<irmel::StackedImageChannel> stacked;
    std::unique_ptr<StackInbox> inbox;
    Lifecycle lifecycle{Lifecycle::Attached};
    std::size_t requests{};
    bool enable_attempted{};
    bool cleanup_started{};
    bool disable_failed{};
    std::shared_ptr<DetachSnapshot> deferred_detach; // protected by mutex until claimed
    /* Allocation-free permanent retention root for graphs whose detach
     * ownership could not be proven. */
    std::shared_ptr<StackedState> emergency_self;
    StackedState *emergency_next{};
    std::atomic<bool> emergency_retained{};
};

void retain_failed(const std::shared_ptr<StackedState>& state) noexcept
{
    static std::atomic<StackedState *> head{};
    bool expected = false;
    if (!state->emergency_retained.compare_exchange_strong(
            expected, true, std::memory_order_acq_rel)) return;
    state->emergency_self = state;
    auto *current = head.load(std::memory_order_relaxed);
    do { state->emergency_next = current; }
    while (!head.compare_exchange_weak(current, state.get(),
        std::memory_order_release, std::memory_order_relaxed));
}

bool stack_buffers_idle(const StackedState& state) noexcept
{
    return !state.inbox || (!state.inbox->obligations && !state.inbox->uncertain);
}

std::unique_ptr<ams_mel_ir_stack_header> copy_header(const irmel::StackFrameHeader& header)
{
    auto result = std::make_unique<ams_mel_ir_stack_header>();
    auto& fields = result->value;
    const auto capability = header.getCapabilityId();
    const auto activity = header.getActivityId();
    result->capability_label = capability.getDescriptiveLabel();
    result->activity_label = activity.getDescriptiveLabel();
    if (!valid_utf8(result->capability_label) || !valid_utf8(result->activity_label)) return {};
    std::copy_n(capability.getUUID().begin(), mel::UUID_SIZE, fields.capability_id.uuid);
    std::copy_n(activity.getUUID().begin(), mel::UUID_SIZE, fields.activity_id.uuid);
    fields.stack_id = header.getStackId();
    fields.packed_pixels_size = header.getPackedPixelsSize();
    fields.width = header.getWidth();
    fields.height = header.getHeight();
    fields.dead_pixel_mask = header.getDeadPixelMask();
    fields.platform_id = header.getplatformId();
    fields.stack_depth = header.getStackDepth();
    fields.txa_fom = header.getTxaFOM();
    fields.bit_depth = header.getBitDepth();
    fields.pixel_depth = header.getPixelDepth();
    return result;
}

class StackListener final : public irmel::StackedImageListener {
public:
    explicit StackListener(const std::shared_ptr<StackedState>& state) : state_{state} {}

    // Inherit the pinned ordinary onImage no-op; do not synthesize stack events.
    irmel::Return onImageStack(irmel::Channel& source, const irmel::StackFrameHeader& header,
                               std::shared_ptr<irmel::Buffer> buffer) noexcept override
    {
        const ams_mel::internal::ProviderCallScope scope;
        auto state = state_.lock();
        if (!state) return irmel::Return::Fail;
        auto& inbox = *state->inbox;
        std::unique_lock lock{state->mutex};
        if (!buffer) {
            inbox.observe(AMS_MEL_IR_STACKED_RELEASE_NULL_BUFFER, false,
                          {AMS_MEL_IR_RELEASE_NO_OPERATION, 0U, 0U, 0U});
            return irmel::Return::Fail;
        }
        // The finite emergency storage cannot safely surrender an unreturned
        // checkout on overflow. Fail-stop, as in the opaque Image checkout path.
        if (inbox.obligations == inbox.returns.size()) std::abort();
        const auto index = (inbox.return_head + inbox.obligations) % inbox.returns.size();
        auto& delivery = inbox.returns[index];
        delivery = {std::move(buffer), AMS_MEL_IR_STACKED_RELEASE_DEFERRED};
        if (inbox.obligations++ || inbox.uncertain) {
            // An active executor may still get to this slot. Only an already
            // poisoned inbox establishes that no attempt will take place.
            if (inbox.uncertain) inbox.observe_retained(delivery.reason);
            return irmel::Return::Fail;
        }
        if (state->cleanup_started || state->application_buffers.operation ||
            !state->application_buffers.count) {
            // An out-of-contract checkout around attachment/unregistration
            // cannot be returned concurrently with provider teardown/storage changes.
            inbox.uncertain = true;
            retain_failed(state);
            delivery.reason = AMS_MEL_IR_STACKED_RELEASE_UNSAFE_ADMISSION;
            inbox.observe_retained(delivery.reason);
            inbox.changed.notify_all();
            return irmel::Return::Fail;
        }

        const auto admission = [&] {
            if ((state->lifecycle != Lifecycle::Enabling && state->lifecycle != Lifecycle::Enabled) ||
                state->channel.get() != &source || !state->application_buffers.count)
                return AMS_MEL_IR_STACKED_RELEASE_INACTIVE_OR_MISMATCHED;
            return inbox.size < inbox.queue.size() ? AMS_MEL_IR_STACKED_RELEASE_HEADER_ACCEPTED
                                                   : AMS_MEL_IR_STACKED_RELEASE_HEADER_QUEUE_FULL;
        };
        delivery.reason = admission();
        lock.unlock();
        std::unique_ptr<ams_mel_ir_stack_header> value;
        if (delivery.reason == AMS_MEL_IR_STACKED_RELEASE_HEADER_ACCEPTED) {
            try { value = copy_header(header); }
            catch (...) { /* Reject the entire header but still return the Buffer. */ }
            if (!value) delivery.reason = AMS_MEL_IR_STACKED_RELEASE_HEADER_COPY_REJECTED;
        }

        auto header_reason = delivery.reason;
        ams_mel_ir_release_result_v1 header_result{};
        auto slot = index;
        bool first = true;
        for (;;) {
            auto& obligation = inbox.returns[slot];
            ams_mel_ir_release_result_v1 result{AMS_MEL_IR_RELEASE_EXCEPTION, 0U, 0U, 0U};
            bool returned = false;
            try {
                const auto code = obligation.buffer->release();
                returned = code == irmel::Return::Success;
                result = {returned ? AMS_MEL_IR_RELEASE_SUCCEEDED : AMS_MEL_IR_RELEASE_REFUSED,
                          1U, static_cast<std::uint32_t>(code), 0U};
            } catch (...) { /* A throwing release is also ownership-uncertain. */ }
            // Neither provider release nor wrapper destruction runs under a lock.
            if (returned) obligation.buffer.reset();
            lock.lock();
            // The first result is known now, but whether its copied header is
            // accepted is not known until the executor has drained its slots.
            if (first) header_result = result;
            else inbox.observe(obligation.reason, true, result);
            if (!returned) {
                inbox.uncertain = true;
                retain_failed(state);
                if (value) header_reason = AMS_MEL_IR_STACKED_RELEASE_HEADER_NOT_PUBLISHED;
                inbox.observe(header_reason, true, header_result);
                for (std::size_t pending = 1U; pending < inbox.obligations; ++pending)
                    inbox.observe_retained(inbox.returns[(slot + pending) % inbox.returns.size()].reason);
                inbox.changed.notify_all();
                return irmel::Return::Fail;
            }
            inbox.return_head = (slot + 1U) % inbox.returns.size();
            if (!--inbox.obligations) break;
            first = false;
            slot = inbox.return_head;
            lock.unlock();
        }
        if (value) header_reason = admission();
        inbox.observe(header_reason, true, header_result);
        // A full queue drops only the incoming header. All checkout obligations
        // above succeeded; acknowledge the drop if admission is still active.
        // Do not reconsider queue capacity or turn shutdown into success.
        if (header_reason == AMS_MEL_IR_STACKED_RELEASE_HEADER_QUEUE_FULL)
            return admission() == AMS_MEL_IR_STACKED_RELEASE_INACTIVE_OR_MISMATCHED
                ? irmel::Return::Fail : irmel::Return::Success;
        if (!value || header_reason != AMS_MEL_IR_STACKED_RELEASE_HEADER_ACCEPTED)
            return irmel::Return::Fail;
        inbox.queue[(inbox.head + inbox.size) % inbox.queue.size()] = std::move(value);
        ++inbox.size;
        inbox.changed.notify_one();
        return irmel::Return::Success;
    }

private:
    std::weak_ptr<StackedState> state_;
};

bool has_stacked(const irmel::ChannelCapability& capability)
{
    const auto& types = capability.getChannelTypes();
    return std::find(types.begin(), types.end(), irmel::ChannelType::StackedImage) !=
           types.end();
}

/* Detach exactly once; any exception or non-Success leaves ownership
 * uncertain, which the caller handles by retaining the graph. */
bool detach(const std::shared_ptr<StackedState>& state,
            const std::shared_ptr<irmel::Channel>& channel,
            ams_mel_ir_detach_result_v1 *result = nullptr) noexcept
{
    try {
        const auto returned = state->session->control->detachChannel(channel);
        if (result) {
            result->detach_state = AMS_MEL_IR_DETACH_RETURNED;
            result->provider_return = static_cast<std::uint32_t>(returned);
        }
        return returned == irmel::Return::Success;
    } catch (...) {
        if (result) result->detach_state = AMS_MEL_IR_DETACH_EXCEPTION;
        return false;
    }
}
/* Physical teardown. Returns false when the provider disable failed; leaves
 * state->channel non-null when detach could not be proven. Never runs while
 * an admitted common request still owns the graph. */
bool cleanup(const std::shared_ptr<StackedState>& state, bool retain_orphan,
             ams_mel_ir_detach_result_v1 *immediate = nullptr)
{
    std::shared_ptr<DetachSnapshot> deferred;
    auto recorded = pending_detach;
    auto& result = immediate ? *immediate : recorded;
    const auto publish = [&](std::uint32_t cleanup_state) {
        result.cleanup_state = cleanup_state;
        if (deferred) deferred->publish(result);
    };
    std::shared_ptr<irmel::Channel> channel;
    bool disable = false;
    try {
        {
            std::lock_guard lock{state->mutex};
            if (state->cleanup_started) {
                if (state->channel) {
                    result.detach_state = AMS_MEL_IR_DETACH_UNCERTAIN;
                    publish(AMS_MEL_IR_DETACH_CLEANUP_UNCERTAIN);
                }
                return !state->channel;
            }
            if (state->requests != 0U) return true;
            if (retain_orphan) deferred = std::move(state->deferred_detach);
            result.detach_state = AMS_MEL_IR_DETACH_NO_ATTEMPT;
            result.disable_failed = state->disable_failed;
            if (!stack_buffers_idle(*state)) {
                if (retain_orphan) retain_failed(state);
                publish(AMS_MEL_IR_DETACH_CLEANUP_RETAINED);
                return false;
            }
            state->cleanup_started = true;
            channel = state->channel;
            disable = state->enable_attempted;
            /* disable() is attempted at most once: a Close retried after an
             * unproven detach only retries the detach. */
            state->enable_attempted = false;
        }
        bool ok = !state->disable_failed;
        if (state->los3d.queue) state->los3d.queue->await_copy();
        /* Only an outstanding enable cycle needs a cleanup Disable. */
        if (disable && channel) {
            try { if (channel->disable() != irmel::Return::Success) ok = false; }
            catch (...) { ok = false; }
        }
        state->disable_failed = !ok;
        result.disable_failed = !ok;
        if (channel) {
            result.detach_state = AMS_MEL_IR_DETACH_IN_PROGRESS;
            publish(AMS_MEL_IR_DETACH_CLEANUP_PENDING);
        }
        /* A failed disable never proves ownership safety: detach regardless. */
        const bool detached = !channel || detach(state, channel, &result);
        if (channel) publish(AMS_MEL_IR_DETACH_CLEANUP_PENDING);
        if (!detached) {
            if (state->los3d.queue) state->los3d.queue->stop(true);
            if (state->comms_metadata) state->comms_metadata->deactivate(true);
            {
                std::lock_guard lock{state->mutex};
                state->cleanup_started = false;
            }
            /* There is no public owner to retry deferred cleanup. Retain the
             * exact graph, including its deleters and library, rather than unload
             * provider code whose ownership has not been established. */
            if (retain_orphan) retain_failed(state);
            publish(AMS_MEL_IR_DETACH_CLEANUP_RETAINED);
            return false;
        }
        {
            std::lock_guard lock{state->mutex};
            if (!stack_buffers_idle(*state)) {
                publish(AMS_MEL_IR_DETACH_CLEANUP_RETAINED);
                return false;
            }
            state->stacked.reset();
            state->channel.reset();
            state->lifecycle = Lifecycle::Closed;
        }
        /* Release the channel reference while the Session still keeps provider
         * code loaded. The provider may separately retain the channel. */
        channel.reset();
        if (state->los3d.queue) state->los3d.queue->drain(!ok);
        if (state->comms_metadata) {
            if (!ok) state->comms_metadata->deactivate(true);
            state->comms_metadata->drain();
        }
        publish(ok ? AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED : AMS_MEL_IR_DETACH_CLEANUP_FAILED);
        return ok;
    } catch (...) {
        if (result.detach_state == AMS_MEL_IR_DETACH_PENDING ||
            result.detach_state == AMS_MEL_IR_DETACH_IN_PROGRESS)
            result.detach_state = AMS_MEL_IR_DETACH_UNCERTAIN;
        publish(AMS_MEL_IR_DETACH_CLEANUP_UNCERTAIN);
        throw;
    }
}

/* Called by the final admitted common request (never under the mutex). */
bool finish_request(const std::shared_ptr<StackedState>& state)
{
    bool close = false;
    {
        std::lock_guard lock{state->mutex};
        if (state->requests) --state->requests;
        close = state->requests == 0U && state->lifecycle == Lifecycle::Closed;
    }
    return !close || cleanup(state, true);
}

/* The one Stacked capability policy, shared by the typed export and the
 * common Channel adapter. */
ams_mel_status_t stacked_capability(const std::shared_ptr<StackedState>& state,
    ams_mel_ir_channel_capability **output, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    try {
        std::shared_ptr<irmel::StackedImageChannel> channel;
        {
            std::lock_guard lock{state->mutex};
            if ((state->lifecycle != Lifecycle::Attached &&
                 state->lifecycle != Lifecycle::Enabled) || !state->stacked) {
                diagnostic("Stacked channel is not attached", out, capacity, required);
                return AMS_MEL_PROVIDER_FAILED;
            }
            channel = state->stacked;
            ++state->requests;
        }
        /* Reuses the one shared native ChannelCapability snapshot; all fields,
         * including zero image layout and empty nested collections, are copied.
         * Provider code runs without the lifecycle mutex. The temporary claim
         * also prevents a reentrant Close from physically detaching mid-query. */
        auto status = ams_mel::internal::snapshot_capability(
            *channel, output, out, capacity, required);
        channel.reset();
        if (!finish_request(state)) {
            ams_mel_ir_channel_capability_close(output, nullptr, 0, nullptr);
            diagnostic("deferred Stacked cleanup failed", out, capacity, required);
            status = AMS_MEL_PROVIDER_FAILED;
        }
        return status;
    } catch (...) {
        diagnostic("Stacked capability query failed", out, capacity, required);
        return AMS_MEL_PROVIDER_EXCEPTION;
    }
}
} // namespace

struct ams_mel_ir_stacked { std::shared_ptr<StackedState> state; };
struct ams_mel_ir_stacked_release_observer { std::shared_ptr<StackReleaseEvents> queue; };
namespace {
bool reconcile_application_buffer(ams_mel_ir_buffer& buffer) noexcept
{
    auto state = std::static_pointer_cast<StackedState>(buffer.channel_owner);
    return ams_mel_common::reconcile_buffer(buffer, state->mutex,
        state->application_buffers, [&] { return stack_buffers_idle(*state); });
}
} // namespace

namespace ams_mel_common {
CommonChannelAccess common_from_stacked(const ams_mel_ir_stacked *owner)
{
    return {owner->state,
        [](const std::shared_ptr<void>& value) noexcept {
            return std::static_pointer_cast<StackedState>(value)->session->admission;
        },
        [](const std::shared_ptr<void>& value, std::shared_ptr<irmel::Channel>& channel,
           CommonRequestClaim& claim) {
            auto state = std::static_pointer_cast<StackedState>(value);
            std::lock_guard lock{state->mutex};
            if ((state->lifecycle != Lifecycle::Attached &&
                 state->lifecycle != Lifecycle::Enabled) ||
                !state->channel || !state->stacked) return false;
            channel = state->channel;
            /* Stacked-only accounting domain. */
            ++state->requests;
            claim = CommonRequestClaim{state,
                [](const std::shared_ptr<void>& erased) noexcept {
                    auto claimed = std::static_pointer_cast<StackedState>(erased);
                    try { return finish_request(claimed); }
                    catch (...) { retain_failed(claimed); return false; }
                }, "deferred Stacked cleanup failed"};
            return true;
        },
        [](const std::shared_ptr<void>& erased, ams_mel_ir_channel_capability **output,
           char *out, std::size_t capacity, std::size_t *required) noexcept {
            return stacked_capability(std::static_pointer_cast<StackedState>(erased),
                                         output, out, capacity, required);
        },
        [](const std::shared_ptr<void>& erased, const std::shared_ptr<CommsMetadataState>& queue) {
            auto state = std::static_pointer_cast<StackedState>(erased);
            std::lock_guard lock{state->mutex};
            if (state->comms_metadata_attempted ||
                (state->lifecycle != Lifecycle::Attached && state->lifecycle != Lifecycle::Enabled))
                return false;
            state->comms_metadata_attempted = true;
            state->comms_metadata = queue;
            return true;
        },
        [](const std::shared_ptr<void>& erased, ams_mel_ir_return_t *result,
           char *out, std::size_t capacity, std::size_t *required) noexcept {
            auto state = std::static_pointer_cast<StackedState>(erased);
            const auto status = disable_attached(state, state->mutex, state->lifecycle,
                Lifecycle::Attached, Lifecycle::Enabled, Lifecycle::Disabling,
                 Lifecycle::Failed, true, state->enable_attempted, state->disable_failed,
                state->requests, state->channel,
                [](const std::shared_ptr<StackedState>& claimed) noexcept {
                    try { return finish_request(claimed); }
                    catch (...) { retain_failed(claimed); return false; }
                }, retain_failed, result, &state->application_buffers.operation, false,
                [](StackedState& claimed) noexcept {
                    if (claimed.inbox) claimed.inbox->changed.notify_all();
                });
            diagnostic(status == AMS_MEL_OK ? "" : "Stacked Disable failed or unavailable",
                       out, capacity, required);
            return status;
        },
        [](const std::shared_ptr<void>& erased, ams_mel_ir_buffer& buffer,
           bool removing, ams_mel_ir_return_t *result) noexcept {
            auto state = std::static_pointer_cast<StackedState>(erased);
            return buffer_registration(state, state->mutex, state->lifecycle,
                Lifecycle::Attached, true, state->application_buffers, state->channel,
                buffer, removing, result, reconcile_application_buffer,
                [&] { return stack_buffers_idle(*state) &&
                    (removing || !state->inbox || state->application_buffers.count < max_stack_headers); });
        }};
}
} // namespace ams_mel_common

#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
/* Test-facade-only observation of the Stacked request accounting. The
 * observer holds only a weak reference, so it also proves that no hidden
 * strong owner (for example a weak Channel view) outlives cleanup. */
struct ams_mel_test_stacked_observer { std::weak_ptr<StackedState> state; };
extern "C" __attribute__((visibility("default"))) int ams_mel_test_stacked_requests(
    const ams_mel_ir_stacked *owner, std::size_t *requests) noexcept
{
    try {
        if (!owner || !owner->state || !requests) return 0;
        std::lock_guard lock{owner->state->mutex};
        *requests = owner->state->requests;
        return 1;
    } catch (...) { return 0; }
}
extern "C" __attribute__((visibility("default"))) int ams_mel_test_stacked_observer_from(
    const ams_mel_ir_stacked *owner, ams_mel_test_stacked_observer **output) noexcept
{
    if (!owner || !output || *output) return 0;
    try { *output = new ams_mel_test_stacked_observer{owner->state}; return 1; }
    catch (...) { return 0; }
}
/* Returns 1 with *alive = 0/1 and, when alive, the Stacked request count. */
extern "C" __attribute__((visibility("default"))) int ams_mel_test_stacked_observer_state(
    const ams_mel_test_stacked_observer *observer, int *alive, std::size_t *requests) noexcept
{
    if (!observer || !alive || !requests) return 0;
    try {
        auto state = observer->state.lock();
        *alive = state ? 1 : 0;
        *requests = 0U;
        if (state) {
            std::lock_guard lock{state->mutex};
            *requests = state->requests;
        }
        return 1;
    } catch (...) { return 0; }
}
extern "C" __attribute__((visibility("default"))) void ams_mel_test_stacked_observer_close(
    ams_mel_test_stacked_observer **observer) noexcept
{ if (observer) { delete *observer; *observer = nullptr; } }
#endif
namespace {
ams_mel_status_t open_stacked(
    const ams_mel_session *session, const ams_mel_ir_stacked_config_v1 *config, std::size_t depth,
    ams_mel_ir_stacked **output, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!session || !session->state || !config || !output || *output ||
        (!out && capacity) ||
         depth > max_stack_headers || config->channel_type != AMS_MEL_IR_CHANNEL_STACKED_IMAGE ||
        !valid_view(config->channel_id.descriptive_label) ||
        !valid_view(config->platform_id.descriptive_label) ||
        !valid_view(config->sensor_location.key) ||
        !valid_view(config->sensor_location.system_name)) {
        diagnostic("invalid Stacked configuration", out, capacity, required);
        return AMS_MEL_INVALID_ARGUMENT;
    }
    std::shared_ptr<StackedState> state;
    try {
        /* Required channel discovery and acquisition support are independent. A
         * provider that does not publish it is an expected unsupported path,
         * reported before any attachment; the Session remains usable. */
        bool advertised = false;
        for (const auto& capability : session->state->control->getCapabilities())
            if (has_stacked(capability)) { advertised = true; break; }
        if (!advertised) {
            diagnostic("provider does not advertise Stacked", out, capacity, required);
            return AMS_MEL_INITIALIZATION_FAILED;
        }
        state = std::make_shared<StackedState>();
        state->session = session->state;
        std::shared_ptr<StackListener> listener;
        if (depth) {
            state->inbox = std::make_unique<StackInbox>(depth);
            listener = std::make_shared<StackListener>(state);
        }
        mel::ForeignKey key{copy_view(config->sensor_location.key),
                            copy_view(config->sensor_location.system_name)};
        mel::ComponentLocation location{config->sensor_location.offset_x_m,
            config->sensor_location.offset_y_m, config->sensor_location.offset_z_m, key};
        irmel::Config upstream{convert_id(config->channel_id),
            irmel::ChannelType::StackedImage, convert_id(config->platform_id),
            std::move(location), std::move(listener), false, false};
        /* Exactly one attachment attempt. */
        state->channel = state->session->control->attachChannel(upstream);
        {
            std::lock_guard lock{state->mutex};
            if (!stack_buffers_idle(*state)) {
                diagnostic("unexpected Stacked checkout during attachment", out, capacity, required);
                return AMS_MEL_PROVIDER_FAILED;
            }
        }
        if (!state->channel) {
            diagnostic("attachChannel returned null", out, capacity, required);
            return AMS_MEL_FACTORY_FAILED;
        }
        state->stacked =
            std::dynamic_pointer_cast<irmel::StackedImageChannel>(state->channel);
        /* An ImageChannel can advertise the same category without implementing
         * StackedImageChannel. The dynamic cast is a separate mandatory gate. */
        bool compatible = static_cast<bool>(state->stacked);
        const char *reason = "attached channel is not a StackedImageChannel";
        if (compatible) {
            const auto capability = state->channel->getCapabilities();
            compatible = has_stacked(capability);
            state->los3d.advertised = capability.getChannelMetadataCapabilities().contains(
                irmel::ChannelMetadataCapabilityType::LOS3DKinematicsType);
            if (!compatible) reason = "Stacked channel capability omits Stacked";
        }
        if (!compatible) {
            const bool detached = detach(state, state->channel);
            if (!detached) retain_failed(state);
            diagnostic(detached ? reason : "incompatible Stacked channel and detach failed",
                       out, capacity, required);
            return detached ? AMS_MEL_INITIALIZATION_FAILED : AMS_MEL_PROVIDER_FAILED;
        }
        /* Publish the owner only after every validation succeeded. */
        auto owner = std::make_unique<ams_mel_ir_stacked>();
        owner->state = std::move(state);
        *output = owner.release();
        return AMS_MEL_OK;
    } catch (const std::bad_alloc&) {
        if (state && state->channel && !detach(state, state->channel)) retain_failed(state);
        diagnostic("allocation failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    } catch (...) {
        /* Includes a throwing attachChannel or getCapabilities. The graph is
         * never destroyed while detach ownership remains uncertain. */
        if (state && state->channel) {
            if (!detach(state, state->channel)) {
                retain_failed(state);
                diagnostic("provider exception during Stacked open and detach failed",
                           out, capacity, required);
                return AMS_MEL_PROVIDER_FAILED;
            }
            diagnostic("provider exception during Stacked open", out, capacity, required);
            return AMS_MEL_INITIALIZATION_FAILED;
        }
        diagnostic("provider exception during Stacked open", out, capacity, required);
        return AMS_MEL_PROVIDER_EXCEPTION;
    }
}
} // namespace

extern "C" ams_mel_status_t ams_mel_ir_stacked_open(
    const ams_mel_session *session, const ams_mel_ir_stacked_config_v1 *config,
    ams_mel_ir_stacked **output, char *out, std::size_t capacity, std::size_t *required) noexcept
{
    return open_stacked(session, config, 0U, output, out, capacity, required);
}

extern "C" ams_mel_status_t ams_mel_ir_stacked_open_listener(
    const ams_mel_session *session, const ams_mel_ir_stacked_config_v1 *config, std::size_t depth,
    ams_mel_ir_stacked **output, char *out, std::size_t capacity, std::size_t *required) noexcept
{
    if (!depth) {
        diagnostic("invalid Stacked configuration", out, capacity, required);
        return AMS_MEL_INVALID_ARGUMENT;
    }
    return open_stacked(session, config, depth, output, out, capacity, required);
}

extern "C" ams_mel_status_t ams_mel_ir_stacked_release_observer_open_v1(
    ams_mel_ir_stacked *stacked, std::size_t capacity, ams_mel_ir_stacked_release_observer **output,
    char *out, std::size_t out_capacity, std::size_t *required) noexcept
{
    diagnostic("", out, out_capacity, required);
    if (!stacked || !output || *output || !capacity || (!out && out_capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    auto& state = *stacked->state;
    if (!state.inbox) {
        diagnostic("Stacked release observation requires a stack listener", out, out_capacity, required);
        return AMS_MEL_INVALID_ARGUMENT;
    }
    try {
        auto observer = std::make_unique<ams_mel_ir_stacked_release_observer>();
        observer->queue = std::make_shared<StackReleaseEvents>(capacity);
        std::lock_guard lock{state.mutex};
        if (!state.inbox->release_observer.expired()) {
            diagnostic("Stacked release observer already open", out, out_capacity, required);
            return AMS_MEL_INVALID_ARGUMENT;
        }
        state.inbox->release_observer = observer->queue;
        *output = observer.release();
        return AMS_MEL_OK;
    } catch (...) { return AMS_MEL_INTERNAL_ERROR; }
}

extern "C" ams_mel_status_t ams_mel_ir_stacked_release_observer_poll_v1(
    ams_mel_ir_stacked_release_observer *observer, ams_mel_ir_stacked_release_event_v1 *event,
    std::uint64_t *lost) noexcept
{
    if (!observer || !event || !lost) return AMS_MEL_INVALID_ARGUMENT;
    try { return observer->queue->poll(*event, *lost); }
    catch (...) { return AMS_MEL_INTERNAL_ERROR; }
}

extern "C" ams_mel_status_t ams_mel_ir_stacked_release_observer_close_v1(
    ams_mel_ir_stacked_release_observer **observer) noexcept
{
    if (!observer) return AMS_MEL_INVALID_ARGUMENT;
    delete std::exchange(*observer, nullptr);
    return AMS_MEL_OK;
}

extern "C" ams_mel_status_t ams_mel_ir_stacked_enable(
    ams_mel_ir_stacked *stacked, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!stacked || !stacked->state || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    auto state = stacked->state;
    std::shared_ptr<irmel::Channel> channel;
    {
        std::lock_guard lock{state->mutex};
        if (state->application_buffers.operation || state->application_buffers.uncertain ||
            !stack_buffers_idle(*state))
                return AMS_MEL_PROVIDER_FAILED;
        if (state->lifecycle == Lifecycle::Enabled) return AMS_MEL_OK;
        if (state->lifecycle != Lifecycle::Attached ||
            (state->inbox && !state->application_buffers.count)) {
            diagnostic("Stacked channel is not attached", out, capacity, required);
            return AMS_MEL_PROVIDER_FAILED;
        }
        state->enable_attempted = true;
        state->lifecycle = Lifecycle::Enabling;
        ++state->requests;
        channel = state->channel;
    }
    /* Reserve an operation before leaving the lock: synchronous reentry may
     * logically close the owner, but cannot detach during this provider call. */
    ams_mel_status_t status = AMS_MEL_OK;
    auto returned = irmel::Return::Success;
    try {
        returned = channel->enable();
        if (returned != irmel::Return::Success) {
            status = AMS_MEL_PROVIDER_FAILED;
        }
    } catch (...) {
        diagnostic("provider exception during Stacked enable", out, capacity, required);
        status = AMS_MEL_PROVIDER_EXCEPTION;
    }
    {
        std::lock_guard lock{state->mutex};
        if (state->inbox && state->inbox->uncertain) status = AMS_MEL_PROVIDER_FAILED;
        if (state->lifecycle == Lifecycle::Enabling)
            state->lifecycle = status == AMS_MEL_OK ? Lifecycle::Enabled : Lifecycle::Failed;
        if (state->inbox) state->inbox->changed.notify_all();
    }
    channel.reset();
    if (!finish_request(state)) {
        if (returned != irmel::Return::Success)
            ams_mel::internal::write_ir_channel_return(
                "Stacked enable and deferred cleanup failed; provider Return: ",
                returned, out, capacity, required);
        else
            diagnostic("deferred Stacked cleanup failed", out, capacity, required);
        return AMS_MEL_PROVIDER_FAILED;
    }
    if (returned != irmel::Return::Success)
        ams_mel::internal::write_ir_channel_return("Stacked enable failed; provider Return: ",
                                                  returned, out, capacity, required);
    return status;
}
extern "C" ams_mel_status_t ams_mel_ir_stacked_get_capabilities(
    ams_mel_ir_stacked *stacked, ams_mel_ir_channel_capability **output, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!stacked || !stacked->state || !output || *output || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    /* A synchronous provider reentry can consume the public owner. Never lend
     * a reference to its shared_ptr member across that provider boundary. */
    auto state = stacked->state;
    return stacked_capability(state, output, out, capacity, required);
}

extern "C" ams_mel_status_t ams_mel_ir_stacked_receive_header(
    ams_mel_ir_stacked *stacked, std::uint32_t timeout, ams_mel_ir_stack_header **output,
    char *out, std::size_t capacity, std::size_t *required) noexcept
{
    diagnostic("", out, capacity, required);
    if (!stacked || !stacked->state->inbox || !output || *output || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    try {
        auto state = stacked->state;
        auto& inbox = *state->inbox;
        std::unique_lock lock{state->mutex};
        if (!inbox.changed.wait_for(lock, std::chrono::milliseconds{timeout}, [&] {
                return inbox.size || inbox.uncertain || state->lifecycle != Lifecycle::Enabled;
            })) return AMS_MEL_TIMEOUT;
        if (inbox.uncertain) {
            diagnostic("Stacked Buffer ownership uncertain", out, capacity, required);
            return AMS_MEL_PROVIDER_FAILED;
        }
        if (state->lifecycle == Lifecycle::Failed) return AMS_MEL_PROVIDER_FAILED;
        if (!inbox.size) return AMS_MEL_STREAM_STOPPED;
        *output = inbox.queue[inbox.head].release();
        inbox.head = (inbox.head + 1U) % inbox.queue.size();
        --inbox.size;
        return AMS_MEL_OK;
    } catch (...) { return AMS_MEL_INTERNAL_ERROR; }
}

extern "C" ams_mel_status_t ams_mel_ir_stack_header_view(
    const ams_mel_ir_stack_header *header, ams_mel_ir_stack_header_v1 *output) noexcept
{
    if (!header || !output) return AMS_MEL_INVALID_ARGUMENT;
    *output = header->value;
    output->capability_id.descriptive_label = {header->capability_label.data(), header->capability_label.size()};
    output->activity_id.descriptive_label = {header->activity_label.data(), header->activity_label.size()};
    return AMS_MEL_OK;
}

extern "C" ams_mel_status_t ams_mel_ir_stack_header_close(ams_mel_ir_stack_header **header) noexcept
{
    if (!header) return AMS_MEL_INVALID_ARGUMENT;
    delete std::exchange(*header, nullptr);
    return AMS_MEL_OK;
}

extern "C" ams_mel_status_t ams_mel_ir_stacked_los3d_open(
    ams_mel_ir_stacked *stacked, std::size_t depth, ams_mel_ir_los3d **output,
    ams_mel_ir_return_t *registration, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    if (!stacked || !stacked->state) return AMS_MEL_INVALID_ARGUMENT;
    const auto state = stacked->state;
    return open_los3d(state->los3d.advertised,
        [state](const auto& queue) -> std::shared_ptr<irmel::StackedImageChannel> {
            std::lock_guard lock{state->mutex};
            if (!state->stacked || state->los3d.queue ||
                (state->lifecycle != Lifecycle::Attached &&
                 state->lifecycle != Lifecycle::Enabled)) return {};
            state->los3d.queue = queue;
            ++state->requests;
            return state->stacked;
        }, [state] { return finish_request(state); },
        depth, output, registration, out, capacity, required);
}

namespace {
ams_mel_status_t close_stacked(
    ams_mel_ir_stacked **stacked, char *out, std::size_t capacity,
    std::size_t *required, ams_mel_ir_detach_result_v1 *observed = nullptr,
    ams_mel_ir_detach_observation **observation = nullptr) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!stacked || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    auto *owner = *stacked;
    if (!owner) return AMS_MEL_OK;
    ams_mel_ir_detach_result_v1 ignored{};
    auto& result = observed ? *observed : ignored;
    result.owner_disposition = AMS_MEL_IR_DETACH_OWNER_REJECTED;
    std::unique_ptr<ams_mel_ir_detach_observation> ticket;
    try {
        auto state = owner->state;
        bool now = false;
        {
            std::lock_guard lock{state->mutex};
            if (state->application_buffers.count || !stack_buffers_idle(*state))
                return AMS_MEL_PROVIDER_FAILED;
            now = state->requests == 0U;
            if (!now && observation) {
                // Reserve before changing admission; the final claim cannot race
                // the handoff because it also takes this mutex.
                ticket = std::make_unique<ams_mel_ir_detach_observation>();
                ticket->snapshot = std::make_shared<DetachSnapshot>();
            }
            /* New common requests are refused from here on; admitted ones
             * keep their claim and own the graph until completion. */
            state->lifecycle = Lifecycle::Closed;
            result.owner_disposition = AMS_MEL_IR_DETACH_OWNER_RETAINED;
            if (state->los3d.queue) state->los3d.queue->stop();
            if (state->comms_metadata) state->comms_metadata->deactivate();
            if (ticket) state->deferred_detach = ticket->snapshot;
        }

        const bool ok = !now || cleanup(state, false, observed);
        bool attached;
        { std::lock_guard lock{state->mutex}; attached = static_cast<bool>(state->channel); }
        if (now && attached) {
            /* Detach could not be proven: the graph and the caller's owner are
             * retained so a later Close can retry. */
            diagnostic("Stacked detach failed; provider state retained",
                       out, capacity, required);
            return AMS_MEL_PROVIDER_FAILED;
        }
        *stacked = nullptr;
        delete owner;
        result.owner_disposition = AMS_MEL_IR_DETACH_OWNER_CONSUMED;
        if (ticket) {
            result = pending_detach;
            *observation = ticket.release();
        }
        if (!ok) {
            diagnostic("Stacked disable failed", out, capacity, required);
            return AMS_MEL_PROVIDER_FAILED;
        }
        return AMS_MEL_OK;
    } catch (...) {
        diagnostic("Stacked close failed", out, capacity, required);
        if (result.owner_disposition == AMS_MEL_IR_DETACH_OWNER_RETAINED)
            result.cleanup_state = AMS_MEL_IR_DETACH_CLEANUP_UNCERTAIN;
        return AMS_MEL_INTERNAL_ERROR;
    }
}
} // namespace

extern "C" ams_mel_status_t ams_mel_ir_stacked_close(
    ams_mel_ir_stacked **stacked, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    return close_stacked(stacked, out, capacity, required);
}

extern "C" ams_mel_status_t ams_mel_ir_stacked_close_with_result_v1(
    ams_mel_ir_stacked **stacked, ams_mel_ir_detach_result_v1 *result,
    ams_mel_ir_detach_observation **observation) noexcept
{
    if (!stacked || !result || !observation || *observation) return AMS_MEL_INVALID_ARGUMENT;
    ams_mel_ir_detach_result_v1 value{};
    const auto status = close_stacked(stacked, nullptr, 0, nullptr, &value, observation);
    if (status == AMS_MEL_INTERNAL_ERROR && value.owner_disposition == AMS_MEL_IR_DETACH_OWNER_REJECTED)
        return status; // No admission change; caller outputs remain untouched.
    *result = value;
    return AMS_MEL_OK;
}

extern "C" ams_mel_status_t ams_mel_ir_detach_observation_read_v1(
    const ams_mel_ir_detach_observation *observation, std::uint32_t timeout_ms,
    ams_mel_ir_detach_result_v1 *result) noexcept
{
    if (!result) return AMS_MEL_INVALID_ARGUMENT;
    if (!observation) {
        *result = {AMS_MEL_IR_DETACH_OWNER_UNKNOWN, AMS_MEL_IR_DETACH_UNAVAILABLE, 0U,
                   AMS_MEL_IR_DETACH_CLEANUP_NOT_OBSERVED, 0U};
        return AMS_MEL_OK;
    }
    try {
        auto& snapshot = *observation->snapshot;
        std::unique_lock lock{snapshot.mutex};
        if (timeout_ms) snapshot.changed.wait_for(lock, std::chrono::milliseconds{timeout_ms}, [&] {
            return snapshot.result.cleanup_state != AMS_MEL_IR_DETACH_CLEANUP_PENDING;
        });
        *result = snapshot.result;
        return AMS_MEL_OK;
    } catch (...) { return AMS_MEL_INTERNAL_ERROR; }
}

extern "C" ams_mel_status_t ams_mel_ir_detach_observation_close_v1(
    ams_mel_ir_detach_observation **observation) noexcept
{
    if (!observation) return AMS_MEL_INVALID_ARGUMENT;
    delete std::exchange(*observation, nullptr);
    return AMS_MEL_OK;
}

/* IRMEL-ADA-056B: the same cell and observation for other typed families. */
namespace ams_mel::internal {
ams_mel_ir_detach_observation *reserve_detach_observation(std::shared_ptr<void>& cell)
{
    auto ticket = std::make_unique<ams_mel_ir_detach_observation>();
    ticket->snapshot = std::make_shared<DetachSnapshot>();
    cell = ticket->snapshot;
    return ticket.release();
}

ams_mel_ir_detach_observation *share_detach_observation(const std::shared_ptr<void>& cell)
{
    return new ams_mel_ir_detach_observation{std::static_pointer_cast<DetachSnapshot>(cell)};
}

void discard_detach_observation(ams_mel_ir_detach_observation *observation) noexcept
{
    delete observation;
}

void publish_detach(const std::shared_ptr<void>& cell, const ams_mel_ir_detach_result_v1& value)
{
    static_cast<DetachSnapshot *>(cell.get())->publish(value);
}
} // namespace ams_mel::internal
