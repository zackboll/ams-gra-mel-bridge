/* IRMEL-ADA-011: conditionally required (@RequiredIfIRSTTrackTasking)
 * SchedulingChannel ownership/lifecycle foundation.
 *
 * Implemented: Open (attach + validation), explicit Enable, owned
 * ChannelCapability snapshots, Close (inherited disable + detach), and the
 * inherited common Channel view adapter. IRMEL-ADA-012 adds only the
 * lifecycle integration of the opt-in ExecuteTaskAck owner
 * (ir_scheduling_execute_task_ack.cpp): a one-shot claim and the stop / fail /
 * drain hooks below. IRMEL-ADA-013 adds the same, fully independent,
 * integration for the opt-in TaskExecutingRep owner
 * (ir_scheduling_task_executing.cpp).
 * IRMEL-ADA-022 adds exec(AbortTask) through the shared Return engine.
 * IRMEL-ADA-023 adds exec(IRSTStareTask) through that same engine.
 * IRMEL-ADA-024 adds exec(IRSTScanTask) through that same engine.
 * IRMEL-ADA-025 adds exec(IRSTTrackTask) through that same engine.
 * IRMEL-ADA-026 adds send(PrioritizedTrackListCmd) with a typed receipt.
 * IRMEL-ADA-027 integrates the independent SchedCreatedRep owner and
 * drains its admitted payload reads before physical teardown.
 * IRMEL-ADA-028 integrates the independent UpdateTrackListResponse owner.
 * IRMEL-ADA-029 integrates the independent optional TaskEvents owner.
 * IRMEL-ADA-030 integrates the independent optional ScanPerformanceReport owner.
 * IRMEL-ADA-031 adds non-terminal Disable through the inherited weak view.
 * IRMEL-ADA-032 integrates the shared inherited communications receiver. */
#include "internal/shutdown.hpp"
#include <ams_mel/abi.h>
#include "internal.hpp"
#include "internal/ir_channel.hpp"
#include "internal/ir_channel_return.hpp"
#include "internal/common_channel_requests.hpp"
#include "internal/channel_buffer_registration.hpp"
#include "internal/channel_disable.hpp"
#include "internal/channel_comms_metadata.hpp"
#include "internal/ir_detach_observation.hpp"
#include "internal/ir_scheduling_execute_task_ack.hpp"
#include "internal/ir_scheduling_task_executing.hpp"
#include "internal/ir_scheduling_schedule_created.hpp"
#include "internal/ir_scheduling_update_track_list.hpp"
#include "internal/ir_scheduling_task_events.hpp"
#include "internal/ir_scheduling_scan_performance.hpp"
#include "internal/ir_task_info.hpp"
#include "internal/ir_stare_task.hpp"
#include "internal/ir_scan_task.hpp"
#include "internal/ir_track_task.hpp"
#include "internal/ir_prioritized_track_list.hpp"

#include <irmel/library/scheduling/SchedulingChannel.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <mutex>
#include <new>
#include <string>
#include <string_view>
#include <system_error>
#include <utility>
#include <vector>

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

/* Pinned ChannelType::Scheduling is the fourth alternative; the C constant
 * reuses the existing published representation. */
static_assert(static_cast<std::uint32_t>(irmel::ChannelType::Scheduling) ==
              AMS_MEL_IR_CHANNEL_SCHEDULING);
static_assert(AMS_MEL_IR_CHANNEL_SCHEDULING == 3U);

enum class Lifecycle { Attached, Enabling, Enabled, Disabling, Failed, Closed };

/* Owns the complete Scheduling provider graph: the Session state (and thus
 * Control, manager and provider library), the attached generic Channel and its
 * SchedulingChannel view. `requests` counts admitted common and typed
 * commands and temporary Enable/Disable claims; it is never shared with
 * C2, Track, Health, Instrumentation or Image accounting. */
struct SchedulingState {
    std::mutex mutex;
    std::shared_ptr<SessionState> session;
    std::shared_ptr<irmel::Channel> channel;
    std::shared_ptr<irmel::SchedulingChannel> scheduling;
    Lifecycle lifecycle{Lifecycle::Attached};
    std::size_t requests{};
    ams_mel_common::BufferRegistrations application_buffers;
    bool disable_owed{};
    bool disable_failed{}; // standalone failure survives detach and retry
    bool cleanup_deferred{};
    bool cleanup_started{};
    bool claim_uncertain{};
    std::shared_ptr<void> deferred_detach; // Holds result data, not provider resources.
    /* IRMEL-ADA-012: the ExecuteTaskAck one shot (recorded for every attempt
     * that reaches provider registration) and its callback-accessible state.
     * The state has its own leaf mutex; it is only stopped, failed or drained
     * after this mutex has been released. */
    bool execute_task_ack_attempted{};
    std::shared_ptr<ExecuteTaskAckState> execute_task_ack;
    /* IRMEL-ADA-013: the independent TaskExecutingRep one shot and its own
     * callback-accessible state (own leaf mutex, own queue and counters).
     * Neither family's attempt or state affects the other. */
    bool task_executing_attempted{};
    std::shared_ptr<TaskExecutingState> task_executing;
    bool schedule_created_attempted{};
    std::shared_ptr<ScheduleCreatedState> schedule_created;
    bool update_track_list_attempted{};
    std::shared_ptr<UpdateTrackListState> update_track_list;
    bool task_events_attempted{};
    bool scan_performance_attempted{};
    std::shared_ptr<TaskEventsState> task_events;
    std::shared_ptr<ScanPerformanceReportState> scan_performance;
    bool comms_metadata_attempted{};
    std::shared_ptr<CommsMetadataState> comms_metadata;
    /* Allocation-free permanent retention root for graphs whose detach
     * ownership could not be proven. */
    std::shared_ptr<SchedulingState> emergency_self;
    SchedulingState *emergency_next{};
    std::atomic<bool> emergency_retained{};
};

void retain_failed(const std::shared_ptr<SchedulingState>& state) noexcept
{
    static std::atomic<SchedulingState *> head{};
    bool expected = false;
    if (!state->emergency_retained.compare_exchange_strong(
            expected, true, std::memory_order_acq_rel)) return;
    state->emergency_self = state;
    auto *current = head.load(std::memory_order_relaxed);
    do { state->emergency_next = current; }
    while (!head.compare_exchange_weak(current, state.get(),
        std::memory_order_release, std::memory_order_relaxed));
}

bool has_scheduling(const irmel::ChannelCapability& capability)
{
    const auto& types = capability.getChannelTypes();
    return std::find(types.begin(), types.end(), irmel::ChannelType::Scheduling) !=
           types.end();
}

/* Detach exactly once; any exception or non-Success leaves ownership
 * uncertain, which the caller handles by retaining the graph. */
bool detach(const std::shared_ptr<SchedulingState>& state,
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

void publish_detach(const std::shared_ptr<void>& cell,
                    const ams_mel_ir_detach_result_v1& result) noexcept
{
    if (cell) {
        try { ams_mel::internal::publish_detach(cell, result); } catch (...) {}
    }
}

void detach_uncertain(ams_mel_ir_detach_result_v1& result) noexcept
{
    if (result.detach_state == AMS_MEL_IR_DETACH_NO_ATTEMPT ||
        result.detach_state == AMS_MEL_IR_DETACH_PENDING ||
        result.detach_state == AMS_MEL_IR_DETACH_IN_PROGRESS)
        result.detach_state = AMS_MEL_IR_DETACH_UNCERTAIN;
    result.cleanup_state = AMS_MEL_IR_DETACH_CLEANUP_UNCERTAIN;
}

void retain_uncertain_claim(const std::shared_ptr<SchedulingState>& state) noexcept
{
    retain_failed(state);
    try {
        std::shared_ptr<void> cell;
        auto result = ams_mel::internal::detach_pending;
        {
            std::lock_guard lock{state->mutex};
            state->claim_uncertain = true;
            cell = std::move(state->deferred_detach);
            result.disable_failed = state->disable_failed;
        }
        detach_uncertain(result);
        publish_detach(cell, result);
    } catch (...) {} // Observation failure cannot interfere with retention.
}
/* Physical teardown. Returns false when the provider disable failed; leaves
 * state->channel non-null when detach could not be proven. Never runs while
 * an admitted command or lifecycle call still owns the graph. */
bool cleanup(const std::shared_ptr<SchedulingState>& state, bool retain_orphan,
             ams_mel_ir_detach_result_v1& result, const std::shared_ptr<void>& cell = {})
{
    std::shared_ptr<irmel::Channel> channel;
    std::shared_ptr<ExecuteTaskAckState> ack;
    std::shared_ptr<TaskExecutingState> executing;
    std::shared_ptr<ScheduleCreatedState> created;
    std::shared_ptr<UpdateTrackListState> update;
    std::shared_ptr<TaskEventsState> events;
    std::shared_ptr<ScanPerformanceReportState> performance;
    std::shared_ptr<CommsMetadataState> comms;
    bool disable = false;
    bool ok = true;
    {
        std::lock_guard lock{state->mutex};
        if (state->cleanup_started || state->requests != 0U) {
            detach_uncertain(result);
            publish_detach(cell, result);
            return !state->cleanup_started || !state->channel;
        }
        state->cleanup_started = true;
        channel = state->channel;
        ack = state->execute_task_ack;
        executing = state->task_executing;
        created = state->schedule_created;
        update = state->update_track_list;
        events = state->task_events;
        performance = state->scan_performance;
        comms = state->comms_metadata;
        disable = std::exchange(state->disable_owed, false);
        ok = !state->disable_failed;
        result.disable_failed = !ok;
        /* disable() is attempted at most once: a Close retried after an
         * unproven detach only retries the detach. */
    }
    /* No new SchedCreatedRep payload reads after stop. Finish admitted
     * copies before provider disable/detach can destroy their source. */
    ams_mel::internal::scheduling_schedule_created_drained(created);
    ams_mel::internal::scheduling_update_track_list_drained(update);
    ams_mel::internal::scheduling_task_events_drained(events);
    ams_mel::internal::scheduling_scan_performance_drained(performance);
    /* Communications payload copies already completed at logical stop.
     * Do not wait here for callback frames that never acquired admission. */
    /* Disable only the cycle whose obligation wasn't consumed by standalone
     * Disable, including a failed Enable attempt. */
    if (disable && channel) {
        try { if (channel->disable() != irmel::Return::Success) ok = false; }
        catch (...) { ok = false; }
    }
    result.disable_failed = !ok;
    /* A failed disable never proves ownership safety: detach regardless. */
    bool detached = !channel;
    if (channel) {
        result.detach_state = AMS_MEL_IR_DETACH_IN_PROGRESS;
        result.cleanup_state = AMS_MEL_IR_DETACH_CLEANUP_PENDING;
        publish_detach(cell, result);
        detached = detach(state, channel, &result);
        publish_detach(cell, result);
    }
    if (!detached) {
        {
            std::lock_guard lock{state->mutex};
            state->cleanup_started = false;
        }
        if (retain_orphan) retain_failed(state);
        /* IRMEL-ADA-012: the provider may still hold and invoke the retained
         * ExecuteTaskAck callback. Queued events still drain, then Receive
         * reports PROVIDER_FAILED. */
        ams_mel::internal::scheduling_execute_task_ack_failed(ack);
        /* IRMEL-ADA-013: likewise for the retained TaskExecutingRep callback. */
        ams_mel::internal::scheduling_task_executing_failed(executing);
        ams_mel::internal::scheduling_schedule_created_failed(created);
        ams_mel::internal::scheduling_update_track_list_failed(update);
        ams_mel::internal::scheduling_task_events_failed(events);
        ams_mel::internal::scheduling_scan_performance_failed(performance);
        if (comms) comms->deactivate(true);
        result.cleanup_state = AMS_MEL_IR_DETACH_CLEANUP_RETAINED;
        publish_detach(cell, result);
        return false;
    }
    {
        std::lock_guard lock{state->mutex};
        state->scheduling.reset();
        state->channel.reset();
        state->lifecycle = Lifecycle::Closed;
    }
    /* The provider channel is destroyed here while this state still holds the
     * Session graph, so provider code stays loaded until the graph is gone. */
    channel.reset();
    /* IRMEL-ADA-012: after channel destruction, and still before the Session
     * graph (provider library) can be released, wait for ExecuteTaskAck
     * callbacks already inside the bridge. A later callback stays memory-safe
     * through its own shared ExecuteTaskAckState and never enqueues. */
    ams_mel::internal::scheduling_execute_task_ack_drained(ack);
    /* IRMEL-ADA-013: the same drain, still before the graph is released, for
     * TaskExecutingRep callbacks already inside the bridge. Each family's
     * drain waits only on its own leaf state; no lock is held across both. */
    ams_mel::internal::scheduling_task_executing_drained(executing);
    if (comms) {
        if (!ok) comms->deactivate(true);
        comms->drain();
    }
    if (!ok) {
        ams_mel::internal::scheduling_execute_task_ack_failed(ack);
        ams_mel::internal::scheduling_task_executing_failed(executing);
        ams_mel::internal::scheduling_schedule_created_failed(created);
        ams_mel::internal::scheduling_update_track_list_failed(update);
        ams_mel::internal::scheduling_task_events_failed(events);
        ams_mel::internal::scheduling_scan_performance_failed(performance);
    }
    result.cleanup_state = ok ? AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED : AMS_MEL_IR_DETACH_CLEANUP_FAILED;
    publish_detach(cell, result);
    return ok;
}

/* Close hands teardown to the final claim only AFTER publishing all stream
 * stops. Until then a final release leaves cleanup to the closing caller. */
bool finish_request(const std::shared_ptr<SchedulingState>& state) noexcept
{
    std::shared_ptr<void> cell;
    auto result = ams_mel::internal::detach_pending;
    try {
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
        if (const char *failure = std::getenv("AMS_MEL_TEST_SCHEDULING_FINISH_FAILURE");
            failure && std::strcmp(failure, "exception") == 0)
            throw std::system_error{std::make_error_code(std::errc::resource_unavailable_try_again)};
#endif
        bool close;
        {
            std::lock_guard lock{state->mutex};
            close = --state->requests == 0U && state->cleanup_deferred;
            if (close) cell = std::move(state->deferred_detach);
        }
        return !close || cleanup(state, true, result, cell);
    } catch (...) {
        retain_uncertain_claim(state);
        detach_uncertain(result);
        publish_detach(cell, result);
        return false;
    }
}

/* The one Scheduling capability policy, shared by the typed export and the
 * common Channel adapter. */
ams_mel_status_t scheduling_capability(const std::shared_ptr<SchedulingState>& state,
    ams_mel_ir_channel_capability **output, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    try {
        std::lock_guard lock{state->mutex};
        if ((state->lifecycle != Lifecycle::Attached &&
             state->lifecycle != Lifecycle::Enabled) || !state->scheduling) {
            diagnostic("Scheduling channel is not attached", out, capacity, required);
            return AMS_MEL_PROVIDER_FAILED;
        }
        /* Reuses the one shared native ChannelCapability snapshot; all fields,
         * including TaskScheduleDepth, are copied verbatim. */
        return ams_mel::internal::snapshot_capability(
            *state->scheduling, output, out, capacity, required);
    } catch (...) {
        diagnostic("Scheduling capability query failed", out, capacity, required);
        return AMS_MEL_PROVIDER_EXCEPTION;
    }
}
} // namespace

struct ams_mel_ir_scheduling { std::shared_ptr<SchedulingState> state; };
namespace {
bool reconcile_application_buffer(ams_mel_ir_buffer& buffer) noexcept
{
    // Keep the concrete owner alive across the helper's association reset.
    const auto state = std::static_pointer_cast<SchedulingState>(buffer.channel_owner);
    return ams_mel_common::reconcile_buffer(buffer, state->mutex,
        state->application_buffers, [] { return true; });
}
}

namespace ams_mel_common {
template<bool EnabledOnly>
CommonChannelAccess scheduling_access(const ams_mel_ir_scheduling *owner)
{
    return {owner->state,
        [](const std::shared_ptr<void>& value) noexcept {
            return std::static_pointer_cast<SchedulingState>(value)->session->admission;
        },
        [](const std::shared_ptr<void>& value, std::shared_ptr<irmel::Channel>& channel,
           CommonRequestClaim& claim) {
            auto state = std::static_pointer_cast<SchedulingState>(value);
            std::lock_guard lock{state->mutex};
            if constexpr (EnabledOnly) {
                if (state->lifecycle != Lifecycle::Enabled) return false;
            }
            if ((state->lifecycle != Lifecycle::Attached &&
                 state->lifecycle != Lifecycle::Enabled) ||
                !state->channel || !state->scheduling) return false;
            channel = state->channel;
            /* Scheduling-only accounting domain. */
            ++state->requests;
            claim = CommonRequestClaim{state,
                [](const std::shared_ptr<void>& erased) noexcept {
                    return finish_request(std::static_pointer_cast<SchedulingState>(erased));
                }, "deferred Scheduling cleanup failed"};
            return true;
        },
        [](const std::shared_ptr<void>& erased, ams_mel_ir_channel_capability **output,
           char *out, std::size_t capacity, std::size_t *required) noexcept {
            return scheduling_capability(std::static_pointer_cast<SchedulingState>(erased),
                                         output, out, capacity, required);
        },
        [](const std::shared_ptr<void>& erased, const std::shared_ptr<CommsMetadataState>& queue) {
            const auto state = std::static_pointer_cast<SchedulingState>(erased);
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
            const auto state = std::static_pointer_cast<SchedulingState>(erased);
            const auto status = disable_attached(state, state->mutex, state->lifecycle,
                Lifecycle::Attached, Lifecycle::Enabled, Lifecycle::Disabling,
                Lifecycle::Failed, true, state->disable_owed, state->disable_failed,
                state->requests, state->channel, finish_request, retain_uncertain_claim, result,
                &state->application_buffers.operation);
            diagnostic(status == AMS_MEL_OK ? "" : "Scheduling Disable failed or unavailable",
                       out, capacity, required);
            return status;
        },
        [](const std::shared_ptr<void>& erased, ams_mel_ir_buffer& buffer,
           bool removing, ams_mel_ir_return_t *result) noexcept {
            const auto state = std::static_pointer_cast<SchedulingState>(erased);
            return buffer_registration(state, state->mutex, state->lifecycle,
                Lifecycle::Attached, true, state->application_buffers, state->channel,
                buffer, removing, result, reconcile_application_buffer, [] { return true; });
        }};
}
CommonChannelAccess common_from_scheduling(const ams_mel_ir_scheduling *owner)
{ return scheduling_access<false>(owner); }
} // namespace ams_mel_common

extern "C" ams_mel_status_t ams_mel_ir_scheduling_exec_abort(
    ams_mel_ir_scheduling *owner, const ams_mel_ir_task_info_v1 *task,
    ams_mel_ir_return_request **request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!owner || !owner->state || !task || !request || *request || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    irmel::TaskInfo converted;
    if (!ams_mel::internal::convert_task_info(*task, converted)) {
        diagnostic("invalid Scheduling TaskInfo", out, capacity, required);
        return AMS_MEL_INVALID_ARGUMENT;
    }
    /* AbortTask has no getter. Verify TaskInfo through all published getters
     * above, then use the actual upstream constructor without rewriting action. */
    const irmel::AbortTask command{converted};
    return ams_mel_common::submit_return(
        ams_mel_common::scheduling_access<true>(owner),
        [](irmel::Channel& channel, const void *context) {
            /* Virtual inheritance requires dynamic_cast. The adapter has already
             * validated and retained this exact Scheduling provider graph. */
            return dynamic_cast<irmel::SchedulingChannel&>(channel).exec(
                *static_cast<const irmel::AbortTask *>(context));
        }, &command, request, out, capacity, required);
}

extern "C" ams_mel_status_t ams_mel_ir_scheduling_exec_stare(
    ams_mel_ir_scheduling *owner, const ams_mel_ir_stare_task_v1 *task,
    ams_mel_ir_return_request **request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!owner || !owner->state || !task || !request || *request || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    try {
        irmel::IRSTStareTask command;
        if (!ams_mel::internal::convert_stare(*task, command)) {
            diagnostic("invalid Scheduling StareTask", out, capacity, required);
            return AMS_MEL_INVALID_ARGUMENT;
        }
        return ams_mel_common::submit_return(
            ams_mel_common::scheduling_access<true>(owner),
            [](irmel::Channel& channel, const void *context) {
                return dynamic_cast<irmel::SchedulingChannel&>(channel).exec(
                    *static_cast<const irmel::IRSTStareTask *>(context));
            }, &command, request, out, capacity, required);
    } catch (...) {
        diagnostic("StareTask construction failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
}

extern "C" ams_mel_status_t ams_mel_ir_scheduling_exec_scan(
    ams_mel_ir_scheduling *owner, const ams_mel_ir_scan_task_v1 *task,
    ams_mel_ir_return_request **request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!owner || !owner->state || !task || !request || *request || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    try {
        irmel::IRSTScanTask command;
        if (!ams_mel::internal::convert_scan_task(*task, command)) {
            diagnostic("invalid Scheduling ScanTask", out, capacity, required);
            return AMS_MEL_INVALID_ARGUMENT;
        }
        return ams_mel_common::submit_return(
            ams_mel_common::scheduling_access<true>(owner),
            [](irmel::Channel& channel, const void *context) {
                return dynamic_cast<irmel::SchedulingChannel&>(channel).exec(
                    *static_cast<const irmel::IRSTScanTask *>(context));
            }, &command, request, out, capacity, required);
    } catch (...) {
        diagnostic("ScanTask construction failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
}

extern "C" ams_mel_status_t ams_mel_ir_scheduling_exec_track(
    ams_mel_ir_scheduling *owner, const ams_mel_ir_track_task_v1 *task,
    ams_mel_ir_return_request **request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!owner || !owner->state || !task || !request || *request || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    try {
        irmel::IRSTTrackTask command;
        if (!ams_mel::internal::convert_track_task(*task, command)) {
            diagnostic("invalid Scheduling TrackTask", out, capacity, required);
            return AMS_MEL_INVALID_ARGUMENT;
        }
        return ams_mel_common::submit_return(
            ams_mel_common::scheduling_access<true>(owner),
            [](irmel::Channel& channel, const void *context) {
                return dynamic_cast<irmel::SchedulingChannel&>(channel).exec(
                    *static_cast<const irmel::IRSTTrackTask *>(context));
            }, &command, request, out, capacity, required);
    } catch (...) {
        diagnostic("TrackTask construction failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
}

extern "C" ams_mel_status_t ams_mel_ir_scheduling_send_prioritized_tracks(
    ams_mel_ir_scheduling *owner, const ams_mel_ir_prioritized_track_list_cmd_v1 *input,
    ams_mel_ir_track_list_request **request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!owner || !owner->state || !input || !request || *request || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    try {
        bool fail_allocation = false;
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
        const char *failure = std::getenv("AMS_MEL_TEST_TRACK_LIST_CONVERSION_FAILURE");
        fail_allocation = failure && std::strcmp(failure, "allocation") == 0;
#endif
        irmel::PrioritizedTrackListCmd command;
        const auto status = ams_mel_prioritized_tracks::convert(*input, command, fail_allocation);
        if (status != AMS_MEL_OK) {
            diagnostic("invalid or unrepresentable PrioritizedTrackListCmd", out, capacity, required);
            return status;
        }
        return ams_mel_common::submit_track_list(ams_mel_common::scheduling_access<true>(owner),
            [](irmel::Channel& channel, void *context) {
                return dynamic_cast<irmel::SchedulingChannel&>(channel).send(
                    std::move(*static_cast<irmel::PrioritizedTrackListCmd *>(context)));
            }, &command, request, out, capacity, required);
    } catch (const std::bad_alloc&) {
        diagnostic("PrioritizedTrackListCmd allocation failed before send", out, capacity, required);
        return AMS_MEL_RESOURCE_EXHAUSTED;
    } catch (...) {
        diagnostic("PrioritizedTrackListCmd preparation failed before send", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
}

namespace ams_mel::internal {
bool claim_scheduling_execute_task_ack(
    ams_mel_ir_scheduling& owner, const std::shared_ptr<ExecuteTaskAckState>& state,
    std::shared_ptr<irmel::SchedulingChannel>& channel, std::shared_ptr<void>& graph) noexcept
{
    try {
        const auto& scheduling = owner.state;
        if (!scheduling) return false;
        std::lock_guard lock{scheduling->mutex};
        if ((scheduling->lifecycle != Lifecycle::Attached &&
             scheduling->lifecycle != Lifecycle::Enabled) ||
            !scheduling->scheduling || scheduling->execute_task_ack_attempted)
            return false;
        /* The one shot is consumed here, before the provider is entered, so a
         * failed, throwing or unknown-result registration also consumes it. */
        scheduling->execute_task_ack_attempted = true;
        scheduling->execute_task_ack = state;
        channel = scheduling->scheduling;
        graph = scheduling;
        return true;
    } catch (...) {
        return false;
    }
}

bool claim_scheduling_task_executing(
    ams_mel_ir_scheduling& owner, const std::shared_ptr<TaskExecutingState>& state,
    std::shared_ptr<irmel::SchedulingChannel>& channel, std::shared_ptr<void>& graph) noexcept
{
    try {
        const auto& scheduling = owner.state;
        if (!scheduling) return false;
        std::lock_guard lock{scheduling->mutex};
        /* Independent of execute_task_ack_attempted: either family may be
         * registered first, and neither registration implies the other. */
        if ((scheduling->lifecycle != Lifecycle::Attached &&
             scheduling->lifecycle != Lifecycle::Enabled) ||
            !scheduling->scheduling || scheduling->task_executing_attempted)
            return false;
        /* The one shot is consumed here, before the provider is entered, so a
         * failed, throwing or unknown-result registration also consumes it. */
        scheduling->task_executing_attempted = true;
        scheduling->task_executing = state;
        channel = scheduling->scheduling;
        graph = scheduling;
        return true;
    } catch (...) {
        return false;
    }
}

bool claim_scheduling_schedule_created(
    ams_mel_ir_scheduling& owner, const std::shared_ptr<ScheduleCreatedState>& state,
    std::shared_ptr<irmel::SchedulingChannel>& channel, std::shared_ptr<void>& graph) noexcept
{
    try {
        const auto& scheduling = owner.state;
        if (!scheduling) return false;
        std::lock_guard lock{scheduling->mutex};
        if ((scheduling->lifecycle != Lifecycle::Attached &&
             scheduling->lifecycle != Lifecycle::Enabled) ||
            !scheduling->scheduling || scheduling->schedule_created_attempted)
            return false;
        scheduling->schedule_created_attempted = true;
        scheduling->schedule_created = state;
        channel = scheduling->scheduling;
        graph = scheduling;
        return true;
    } catch (...) {
        return false;
    }
}

bool claim_scheduling_update_track_list(
    ams_mel_ir_scheduling& owner, const std::shared_ptr<UpdateTrackListState>& state,
    std::shared_ptr<irmel::SchedulingChannel>& channel, std::shared_ptr<void>& graph) noexcept
{
    try {
        const auto& scheduling = owner.state;
        if (!scheduling) return false;
        std::lock_guard lock{scheduling->mutex};
        if ((scheduling->lifecycle != Lifecycle::Attached &&
             scheduling->lifecycle != Lifecycle::Enabled) ||
            !scheduling->scheduling || scheduling->update_track_list_attempted)
            return false;
        scheduling->update_track_list_attempted = true;
        scheduling->update_track_list = state;
        channel = scheduling->scheduling;
        graph = scheduling;
        return true;
    } catch (...) {
        return false;
    }
}

bool claim_scheduling_task_events(
    ams_mel_ir_scheduling& owner, const std::shared_ptr<TaskEventsState>& state,
    std::shared_ptr<irmel::SchedulingChannel>& channel, std::shared_ptr<void>& graph) noexcept
{
    try {
        const auto& scheduling = owner.state;
        if (!scheduling) return false;
        std::lock_guard lock{scheduling->mutex};
        if ((scheduling->lifecycle != Lifecycle::Attached &&
             scheduling->lifecycle != Lifecycle::Enabled) ||
            !scheduling->scheduling || scheduling->task_events_attempted)
            return false;
        scheduling->task_events_attempted = true;
        scheduling->task_events = state;
        channel = scheduling->scheduling;
        graph = scheduling;
        return true;
    } catch (...) {
        return false;
    }
}
bool claim_scheduling_scan_performance(
    ams_mel_ir_scheduling& owner, const std::shared_ptr<ScanPerformanceReportState>& state,
    std::shared_ptr<irmel::SchedulingChannel>& channel, std::shared_ptr<void>& graph) noexcept
{
    try {
        const auto& scheduling = owner.state;
        if (!scheduling) return false;
        std::lock_guard lock{scheduling->mutex};
        if ((scheduling->lifecycle != Lifecycle::Attached &&
             scheduling->lifecycle != Lifecycle::Enabled) ||
            !scheduling->scheduling || scheduling->scan_performance_attempted)
            return false;
        scheduling->scan_performance_attempted = true;
        scheduling->scan_performance = state;
        channel = scheduling->scheduling;
        graph = scheduling;
        return true;
    } catch (...) {
        return false;
    }
}
} // namespace ams_mel::internal

#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
/* Test-facade-only observation of the Scheduling request accounting. The
 * observer holds only a weak reference, so it also proves that no hidden
 * strong owner (for example a weak Channel view) outlives cleanup. */
struct ams_mel_test_scheduling_observer { std::weak_ptr<SchedulingState> state; };
extern "C" __attribute__((visibility("default"))) int ams_mel_test_scheduling_requests(
    const ams_mel_ir_scheduling *owner, std::size_t *requests) noexcept
{
    try {
        if (!owner || !owner->state || !requests) return 0;
        std::lock_guard lock{owner->state->mutex};
        *requests = owner->state->requests;
        return 1;
    } catch (...) { return 0; }
}
extern "C" __attribute__((visibility("default"))) int ams_mel_test_scheduling_observer_from(
    const ams_mel_ir_scheduling *owner, ams_mel_test_scheduling_observer **output) noexcept
{
    if (!owner || !output || *output) return 0;
    try { *output = new ams_mel_test_scheduling_observer{owner->state}; return 1; }
    catch (...) { return 0; }
}
/* Returns 1 with *alive = 0/1 and, when alive, the Scheduling request count. */
extern "C" __attribute__((visibility("default"))) int ams_mel_test_scheduling_observer_state(
    const ams_mel_test_scheduling_observer *observer, int *alive, std::size_t *requests) noexcept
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
extern "C" __attribute__((visibility("default"))) void ams_mel_test_scheduling_observer_close(
    ams_mel_test_scheduling_observer **observer) noexcept
{ if (observer) { delete *observer; *observer = nullptr; } }
#endif
extern "C" ams_mel_status_t ams_mel_ir_scheduling_open(
    const ams_mel_session *session, const ams_mel_ir_scheduling_config_v1 *config,
    ams_mel_ir_scheduling **output, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!session || !session->state || !config || !output || *output ||
        (!out && capacity) ||
        config->channel_type != AMS_MEL_IR_CHANNEL_SCHEDULING ||
        !valid_view(config->channel_id.descriptive_label) ||
        !valid_view(config->platform_id.descriptive_label) ||
        !valid_view(config->sensor_location.key) ||
        !valid_view(config->sensor_location.system_name)) {
        diagnostic("invalid Scheduling configuration", out, capacity, required);
        return AMS_MEL_INVALID_ARGUMENT;
    }
    std::shared_ptr<SchedulingState> state;
    try {
        /* SchedulingChannel is conditional on provider tasking support. A
         * provider that does not publish it is an expected unsupported path,
         * reported before any attachment; the Session remains usable. */
        bool advertised = false;
        for (const auto& capability : session->state->control->getCapabilities())
            if (has_scheduling(capability)) { advertised = true; break; }
        if (!advertised) {
            diagnostic("provider does not advertise Scheduling", out, capacity, required);
            return AMS_MEL_INITIALIZATION_FAILED;
        }
        state = std::make_shared<SchedulingState>();
        state->session = session->state;
        mel::ForeignKey key{copy_view(config->sensor_location.key),
                            copy_view(config->sensor_location.system_name)};
        mel::ComponentLocation location{config->sensor_location.offset_x_m,
            config->sensor_location.offset_y_m, config->sensor_location.offset_z_m, key};
        irmel::Config upstream{convert_id(config->channel_id),
            irmel::ChannelType::Scheduling, convert_id(config->platform_id),
            std::move(location), {}, false, false};
        /* Exactly one attachment attempt. */
        state->channel = state->session->control->attachChannel(upstream);
        if (!state->channel) {
            diagnostic("attachChannel returned null", out, capacity, required);
            return AMS_MEL_FACTORY_FAILED;
        }
        state->scheduling =
            std::dynamic_pointer_cast<irmel::SchedulingChannel>(state->channel);
        bool compatible = static_cast<bool>(state->scheduling);
        const char *reason = "attached channel is not a SchedulingChannel";
        if (compatible) {
            compatible = has_scheduling(state->channel->getCapabilities());
            if (!compatible) reason = "Scheduling channel capability omits Scheduling";
        }
        if (!compatible) {
            const bool detached = detach(state, state->channel);
            if (!detached) retain_failed(state);
            diagnostic(detached ? reason : "incompatible Scheduling channel and detach failed",
                       out, capacity, required);
            return detached ? AMS_MEL_INITIALIZATION_FAILED : AMS_MEL_PROVIDER_FAILED;
        }
        /* Publish the owner only after every validation succeeded. */
        auto owner = std::make_unique<ams_mel_ir_scheduling>();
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
                diagnostic("provider exception during Scheduling open and detach failed",
                           out, capacity, required);
                return AMS_MEL_PROVIDER_FAILED;
            }
            diagnostic("provider exception during Scheduling open", out, capacity, required);
            return AMS_MEL_INITIALIZATION_FAILED;
        }
        diagnostic("provider exception during Scheduling open", out, capacity, required);
        return AMS_MEL_PROVIDER_EXCEPTION;
    }
}

extern "C" ams_mel_status_t ams_mel_ir_scheduling_enable(
    ams_mel_ir_scheduling *scheduling, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!scheduling || !scheduling->state || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    auto state = scheduling->state;
    try {
        std::shared_ptr<irmel::Channel> channel;
        {
            std::lock_guard lock{state->mutex};
            if (state->application_buffers.operation || state->application_buffers.uncertain) {
                diagnostic("Scheduling Buffer operation in flight or ownership unresolved",
                           out, capacity, required);
                return AMS_MEL_PROVIDER_FAILED;
            }
            if (state->lifecycle == Lifecycle::Enabled) return AMS_MEL_OK;
            if (state->lifecycle != Lifecycle::Attached || !state->channel) {
                diagnostic("Scheduling channel is not attached", out, capacity, required);
                return AMS_MEL_PROVIDER_FAILED;
            }
            channel = state->channel;
            state->disable_owed = true;
            state->lifecycle = Lifecycle::Enabling;
            ++state->requests;
        }
        ams_mel_status_t status = AMS_MEL_OK;
        auto returned = irmel::Return::Success;
        try {
            returned = channel->enable();
            if (returned != irmel::Return::Success) status = AMS_MEL_PROVIDER_FAILED;
        } catch (...) { status = AMS_MEL_PROVIDER_EXCEPTION; }
        {
            std::lock_guard lock{state->mutex};
            if (state->lifecycle == Lifecycle::Enabling)
                state->lifecycle = status == AMS_MEL_OK ? Lifecycle::Enabled : Lifecycle::Failed;
        }
        channel.reset();
        if (!finish_request(state) && status == AMS_MEL_OK) {
            diagnostic("deferred Scheduling cleanup failed", out, capacity, required);
            return AMS_MEL_PROVIDER_FAILED;
        }
        if (returned != irmel::Return::Success)
            ams_mel::internal::write_ir_channel_return("Scheduling enable failed; provider Return: ",
                                                      returned, out, capacity, required);
        else if (status != AMS_MEL_OK)
            diagnostic(status == AMS_MEL_PROVIDER_EXCEPTION ? "provider exception during Scheduling enable" :
                       "Scheduling enable failed", out, capacity, required);
        return status;
    } catch (...) {
        retain_uncertain_claim(state);
        diagnostic("Scheduling enable lifecycle failure; graph retained", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
}
extern "C" ams_mel_status_t ams_mel_ir_scheduling_get_capabilities(
    ams_mel_ir_scheduling *scheduling, ams_mel_ir_channel_capability **output, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!scheduling || !scheduling->state || !output || *output || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    return scheduling_capability(scheduling->state, output, out, capacity, required);
}

namespace {
ams_mel_status_t close_scheduling(
    ams_mel_ir_scheduling **scheduling, char *out, std::size_t capacity,
    std::size_t *required, ams_mel_ir_detach_result_v1& result,
    ams_mel_ir_detach_observation **observation = nullptr) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!scheduling || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    auto *owner = *scheduling;
    if (!owner) {
        result.owner_disposition = AMS_MEL_IR_DETACH_OWNER_ABSENT;
        return AMS_MEL_OK;
    }
    result.owner_disposition = AMS_MEL_IR_DETACH_OWNER_REJECTED;
    try {
        auto state = owner->state;
        ams_mel::internal::DetachObservationOwner ticket;
        std::shared_ptr<void> cell;
        std::shared_ptr<ExecuteTaskAckState> ack;
        std::shared_ptr<TaskExecutingState> executing;
        std::shared_ptr<ScheduleCreatedState> created;
        std::shared_ptr<UpdateTrackListState> update;
        std::shared_ptr<TaskEventsState> events;
        std::shared_ptr<ScanPerformanceReportState> performance;
        std::shared_ptr<CommsMetadataState> comms;
        {
            std::lock_guard lock{state->mutex};
            // Refusal must leave typed admission, metadata and cleanup intact.
            if (state->application_buffers.count || state->application_buffers.operation) {
                diagnostic("Scheduling Close requires explicit Buffer unregister and reconciliation",
                           out, capacity, required);
                return AMS_MEL_PROVIDER_FAILED;
            }
            // No new claims after this lock. Reserve before changing admission;
            // an admitted claim can finish while the receivers are stopped.
            if (observation && state->requests != 0U)
                ticket.reset(ams_mel::internal::reserve_detach_observation(cell));
            /* New common requests are refused from here on; admitted ones
             * keep their claim and own the graph until completion. */
            result.owner_disposition = AMS_MEL_IR_DETACH_OWNER_RETAINED;
            state->lifecycle = Lifecycle::Closed;
            ack = state->execute_task_ack;
            executing = state->task_executing;
            created = state->schedule_created;
            update = state->update_track_list;
            events = state->task_events;
            performance = state->scan_performance;
            comms = state->comms_metadata;
        }
        /* IRMEL-ADA-012: logical Close stops ExecuteTaskAck consumption and
         * wakes receivers immediately, even while admitted common requests
         * defer physical teardown; queued events still drain. */
        ams_mel::internal::scheduling_execute_task_ack_stopped(ack);
        /* IRMEL-ADA-013: and likewise, independently, TaskExecutingRep. */
        ams_mel::internal::scheduling_task_executing_stopped(executing);
        ams_mel::internal::scheduling_schedule_created_stopped(created);
        ams_mel::internal::scheduling_update_track_list_stopped(update);
        ams_mel::internal::scheduling_task_events_stopped(events);
        ams_mel::internal::scheduling_scan_performance_stopped(performance);
        if (comms) comms->deactivate();
        bool now;
        bool disable_failed;
        {
            std::lock_guard lock{state->mutex};
            now = state->requests == 0U;
            state->cleanup_deferred = !now;
            disable_failed = state->disable_failed;
            if (!now) {
                result = ams_mel::internal::detach_pending;
                result.disable_failed = disable_failed;
                if (state->claim_uncertain) detach_uncertain(result);
                publish_detach(cell, result);
                if (!state->claim_uncertain) state->deferred_detach = std::move(cell);
                if (observation) *observation = ticket.release();
            }
        }
        const bool ok = now ? cleanup(state, false, result) : !disable_failed;
        if (now && state->channel) {
            /* Detach could not be proven: the graph and the caller's owner are
             * retained so a later Close can retry. */
            diagnostic("Scheduling detach failed; provider state retained",
                       out, capacity, required);
            return AMS_MEL_PROVIDER_FAILED;
        }
        *scheduling = nullptr;
        delete owner;
        result.owner_disposition = AMS_MEL_IR_DETACH_OWNER_CONSUMED;
        if (!ok) {
            diagnostic("Scheduling disable failed", out, capacity, required);
            return AMS_MEL_PROVIDER_FAILED;
        }
        return AMS_MEL_OK;
    } catch (...) {
        diagnostic("Scheduling close failed", out, capacity, required);
        if (result.owner_disposition == AMS_MEL_IR_DETACH_OWNER_RETAINED)
            detach_uncertain(result);
        return AMS_MEL_INTERNAL_ERROR;
    }
}
} // namespace

extern "C" ams_mel_status_t ams_mel_ir_scheduling_close(
    ams_mel_ir_scheduling **scheduling, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    ams_mel_ir_detach_result_v1 ignored{};
    return close_scheduling(scheduling, out, capacity, required, ignored);
}

extern "C" ams_mel_status_t ams_mel_ir_scheduling_close_with_result_v1(
    ams_mel_ir_scheduling **scheduling, ams_mel_ir_detach_result_v1 *result,
    ams_mel_ir_detach_observation **observation) noexcept
{
    if (!scheduling || !result || !observation || *observation) return AMS_MEL_INVALID_ARGUMENT;
    ams_mel_ir_detach_result_v1 value{};
    const auto status = close_scheduling(scheduling, nullptr, 0, nullptr, value, observation);
    if (status == AMS_MEL_INTERNAL_ERROR && value.owner_disposition == AMS_MEL_IR_DETACH_OWNER_REJECTED)
        return status; // No change to admission or caller outputs.
    *result = value;
    return AMS_MEL_OK;
}
