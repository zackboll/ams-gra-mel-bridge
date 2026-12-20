#include "internal/shutdown.hpp"
#include <ams_mel/abi.h>
#include "internal.hpp"
#include "internal/ir_channel.hpp"
#include "internal/ir_channel_return.hpp"
#include "internal/completion_probe.hpp"
#include "internal/channel_buffer_registration.hpp"
#include "internal/channel_disable.hpp"
#include "internal/channel_comms_metadata.hpp"
#include "internal/common_channel_requests.hpp"
#include "internal/ir_detach_observation.hpp"

#include <irmel/library/instrumentation/InstrumentationChannel.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <fstream>
#include <functional>
#include <memory>
#include <mutex>
#include <new>
#include <string>
#include <string_view>
#include <system_error>
#include <thread>
#include <utility>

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

void increment(std::uint64_t& value) noexcept { if (value != UINT64_MAX) ++value; }

ams_mel_error_code_t map_error(mel::ErrorCode code, bool& known) noexcept
{
    known = true;
    switch (code) {
    case mel::ErrorCode::None: return AMS_MEL_ERROR_NONE;
    case mel::ErrorCode::InvalidId: return AMS_MEL_ERROR_INVALID_ID;
    case mel::ErrorCode::InvalidState: return AMS_MEL_ERROR_INVALID_STATE;
    case mel::ErrorCode::InvalidParameters: return AMS_MEL_ERROR_INVALID_PARAMETERS;
    case mel::ErrorCode::InsufficientPermissions: return AMS_MEL_ERROR_INSUFFICIENT_PERMISSIONS;
    case mel::ErrorCode::InsufficientResources: return AMS_MEL_ERROR_INSUFFICIENT_RESOURCES;
    case mel::ErrorCode::InsufficientLocalResources: return AMS_MEL_ERROR_INSUFFICIENT_LOCAL_RESOURCES;
    case mel::ErrorCode::InsufficientRemoteResources: return AMS_MEL_ERROR_INSUFFICIENT_REMOTE_RESOURCES;
    case mel::ErrorCode::Unsupported: return AMS_MEL_ERROR_UNSUPPORTED;
    }
    known = false;
    return AMS_MEL_ERROR_NONE;
}

/* Upstream Priority defines exactly Normal=0 and Debug=1 and no MaxExclusive
 * value, so the façade rejects anything above Debug explicitly. */
bool convert_priority(ams_mel_ir_priority_t value, irmel::Priority& priority) noexcept
{
    if (value > AMS_MEL_IR_PRIORITY_DEBUG) return false;
    priority = static_cast<irmel::Priority>(value);
    return true;
}

bool copy_report(const irmel::InstrumentationReport& value,
                 ams_mel_ir_instrumentation_report_v1& report) noexcept
{
    const auto priority = static_cast<std::uint32_t>(value.getInstrumentationPriority());
    if (priority > AMS_MEL_IR_PRIORITY_DEBUG) return false;
    report.command_id = value.getCommandID();
    report.size = value.getSize();
    report.timestamp_ns = value.getTimestamp().count();
    report.priority = priority;
    return true;
}

struct EventData { ams_mel_ir_instrumentation_metadata_event_v1 view{}; };

enum class MetadataLifecycle { Active, Inactive, Stopped, Failed };

struct MetadataState {
    std::mutex mutex;
    std::condition_variable ready;
    std::deque<std::unique_ptr<EventData>> queue;
    std::size_t capacity{};
    ams_mel_ir_metadata_counters_v1 counters{};
    MetadataLifecycle lifecycle{MetadataLifecycle::Active};
    std::atomic<std::uint64_t> callbacks{};

    void deactivate()
    {
        std::lock_guard lock{mutex};
        // Acquiring this leaf lock completes any admitted scalar payload copy.
        if (lifecycle == MetadataLifecycle::Active) lifecycle = MetadataLifecycle::Inactive;
        ready.notify_all();
    }

    void fail() noexcept
    {
        try {
            std::lock_guard lock{mutex};
            lifecycle = MetadataLifecycle::Failed;
            ready.notify_all();
        } catch (...) {
            /* No exception may cross the provider callback boundary. */
        }
    }
};

struct CallbackGuard {
    std::shared_ptr<MetadataState> state;
    explicit CallbackGuard(std::shared_ptr<MetadataState> value) noexcept
        : state(std::move(value))
    { state->callbacks.fetch_add(1, std::memory_order_acq_rel); }
    ~CallbackGuard() noexcept
    {
        if (state->callbacks.fetch_sub(1, std::memory_order_acq_rel) == 1)
            state->callbacks.notify_all();
    }
};

#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
void metadata_test_barrier(const char *base)
{
    std::ofstream{std::string{base} + ".entered"} << "entered\n";
    while (!std::ifstream{std::string{base} + ".release"}.good())
        std::this_thread::yield();
}
#endif

/* Provider callback boundary: validates and copies the complete report into a
 * bounded owned queue. It never calls into Ada and never lets an exception
 * escape into provider code. A null payload is malformed. */
void metadata_callback(std::shared_ptr<MetadataState> state,
                       const irmel::InstrumentationReport *value) noexcept
{
    CallbackGuard guard{state};
    try {
        {
            std::lock_guard lock{state->mutex};
            increment(state->counters.events_received);
            if (state->lifecycle != MetadataLifecycle::Active) return;
        }
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
        if (const char *base = std::getenv("AMS_MEL_TEST_INSTRUMENTATION_CALLBACK_BARRIER")) {
            if (const char *log = std::getenv("AMS_MEL_TEST_LIFETIME_LOG"))
                std::ofstream{log, std::ios::app} << "instrumentation_callback_entered\n";
            metadata_test_barrier(base);
        }
#endif
        // A callback frame may have paused before payload admission. Recheck
        // under the same leaf lock that deactivation uses, and keep it through
        // the scalar copy. Do not wait for that frame at logical stop.
        std::lock_guard lock{state->mutex};
        if (state->lifecycle != MetadataLifecycle::Active) return;
        try {
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
            if (const char *failure =
                    std::getenv("AMS_MEL_TEST_INSTRUMENTATION_CALLBACK_FAILURE");
                failure && std::strcmp(failure, "allocation") == 0)
                throw std::bad_alloc{};
#endif
            std::unique_ptr<EventData> event;
            if (value) {
                auto owned = std::make_unique<EventData>();
                owned->view.kind = AMS_MEL_IR_INSTRUMENTATION_METADATA_REPORT;
                if (copy_report(*value, owned->view.report)) event = std::move(owned);
            }
            if (!event) { increment(state->counters.malformed_or_unsupported); return; }
            if (state->queue.size() >= state->capacity) {
                increment(state->counters.events_dropped_queue_full);
                return;
            }
            state->queue.push_back(std::move(event));
            state->ready.notify_one();
        } catch (...) {
            state->lifecycle = MetadataLifecycle::Failed;
            state->ready.notify_all();
        }
    } catch (...) { state->fail(); }
}

enum class Lifecycle { Attached, Enabling, Enabled, Disabling, Failed, Closed };

struct ChannelState {
    std::mutex mutex;
    std::shared_ptr<SessionState> session;
    std::shared_ptr<irmel::Channel> channel;
    std::shared_ptr<irmel::InstrumentationChannel> instrumentation;
    std::shared_ptr<MetadataState> metadata;
    std::shared_ptr<CommsMetadataState> comms_metadata;
    Lifecycle lifecycle{Lifecycle::Attached};
    bool disable_owed{};
    bool disable_failed{}; // sticky standalone Disable failure
    bool close_disable_failed{}; // preserve earlier cleanup failure across detach retry
    bool metadata_attempted{};
    bool comms_metadata_attempted{};
    std::size_t requests{};
    ams_mel_common::BufferRegistrations application_buffers;
    bool cleanup_deferred{};
    bool cleanup_started{};
    bool claim_uncertain{};
    std::shared_ptr<void> deferred_detach; // Result cell only, taken by the final claim.
    std::shared_ptr<ChannelState> emergency_self;
    ChannelState *emergency_next{};
    std::atomic<bool> emergency_retained{};
};

/* A failed deferred detach cannot safely destroy its graph. Keep it for process
 * lifetime rather than unload provider code that may still own the channel.
 * The intrusive root and pre-existing shared_ptr cycle require no allocation. */
void retain_failed(const std::shared_ptr<ChannelState>& state) noexcept
{
    static std::atomic<ChannelState *> retained{};
    bool expected = false;
    if (!state->emergency_retained.compare_exchange_strong(
            expected, true, std::memory_order_acq_rel)) return;
    state->emergency_self = state;
    ChannelState *head = retained.load(std::memory_order_relaxed);
    do { state->emergency_next = head; }
    while (!retained.compare_exchange_weak(
        head, state.get(), std::memory_order_release, std::memory_order_relaxed));
}

bool has_instrumentation(const irmel::ChannelCapability& capability)
{
    const auto& types = capability.getChannelTypes();
    return std::find(types.begin(), types.end(),
                     irmel::ChannelType::Instrumentation) != types.end();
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

/* A common claim whose bookkeeping failed remains outstanding by design.
 * Record that even if Close has not yet stopped both receivers. */
void retain_uncertain_claim(const std::shared_ptr<ChannelState>& state) noexcept
{
    retain_failed(state);
    try {
        std::shared_ptr<void> cell;
        auto result = ams_mel::internal::detach_pending;
        {
            std::lock_guard lock{state->mutex};
            state->claim_uncertain = true;
            cell = std::move(state->deferred_detach);
            result.disable_failed = state->disable_failed || state->close_disable_failed;
        }
        detach_uncertain(result);
        publish_detach(cell, result);
    } catch (...) {} // Result publication must not interfere with retention.
}

bool cleanup_recorded(const std::shared_ptr<ChannelState>& state, bool retain_if_orphaned,
                      ams_mel_ir_detach_result_v1& result, const std::shared_ptr<void>& cell)
{
    std::shared_ptr<irmel::Channel> channel;
    std::shared_ptr<MetadataState> metadata;
    std::shared_ptr<CommsMetadataState> comms;
    bool disable = false;
    bool ok = true;
    {
        std::lock_guard lock{state->mutex};
        if (state->cleanup_started || state->requests != 0U) {
            detach_uncertain(result);
            publish_detach(cell, result);
            return true;
        }
        state->cleanup_started = true;
        channel = state->channel;
        metadata = state->metadata;
        comms = state->comms_metadata;
        // Preserve the existing Close-only retry on unproven detach. Standalone
        // Disable, by contrast, consumes disable_owed before provider entry.
        disable = state->disable_owed;
        ok = !state->disable_failed && !state->close_disable_failed;
    }
    bool close_disable_failed = false;
    if (channel && disable) {
        try { close_disable_failed = channel->disable() != irmel::Return::Success; }
        catch (...) { close_disable_failed = true; }
    }
    ok = ok && !close_disable_failed;
    result.disable_failed = !ok;
    bool detached = !channel;
    if (channel) {
        result.detach_state = AMS_MEL_IR_DETACH_IN_PROGRESS;
        result.cleanup_state = AMS_MEL_IR_DETACH_CLEANUP_PENDING;
        publish_detach(cell, result);
        try {
            const auto returned = state->session->control->detachChannel(channel);
            detached = returned == irmel::Return::Success;
            result.detach_state = AMS_MEL_IR_DETACH_RETURNED;
            result.provider_return = static_cast<std::uint32_t>(returned);
        } catch (...) { result.detach_state = AMS_MEL_IR_DETACH_EXCEPTION; }
        publish_detach(cell, result);
    }
    if (!detached) {
        if (metadata) metadata->fail();
        if (comms) comms->deactivate(true);
        {
            std::lock_guard lock{state->mutex};
            state->close_disable_failed |= close_disable_failed;
            state->cleanup_started = false;
        }
        if (retain_if_orphaned) retain_failed(state);
        result.cleanup_state = AMS_MEL_IR_DETACH_CLEANUP_RETAINED;
        publish_detach(cell, result);
        return false;
    }
    {
        std::lock_guard lock{state->mutex};
        state->instrumentation.reset();
        state->channel.reset();
        state->disable_owed = false;
    }
    // Keep the Session graph through channel destruction and the remaining
    // bridge callbacks. Do not wait for unadmitted frames before detach.
    channel.reset();
    if (comms) {
        comms->drain();
        if (!ok) comms->deactivate(true);
    }
    if (metadata) {
        auto outstanding = metadata->callbacks.load(std::memory_order_acquire);
        while (outstanding != 0U) {
            metadata->callbacks.wait(outstanding, std::memory_order_acquire);
            outstanding = metadata->callbacks.load(std::memory_order_acquire);
        }
        std::lock_guard lock{metadata->mutex};
        if (!ok) metadata->lifecycle = MetadataLifecycle::Failed;
        else if (metadata->lifecycle != MetadataLifecycle::Failed)
            metadata->lifecycle = MetadataLifecycle::Stopped;
        metadata->ready.notify_all();
    }
    result.cleanup_state = ok ? AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED : AMS_MEL_IR_DETACH_CLEANUP_FAILED;
    publish_detach(cell, result);
    return ok;
}

bool cleanup(const std::shared_ptr<ChannelState>& state, bool retain_if_orphaned,
             ams_mel_ir_detach_result_v1& result, const std::shared_ptr<void>& cell = {})
{
    try {
        return cleanup_recorded(state, retain_if_orphaned, result, cell);
    } catch (...) {
        detach_uncertain(result);
        publish_detach(cell, result);
        throw; // Preserve the caller's existing failure/retention path.
    }
}

enum class CompletionKind {
    Pending, Success, Rejected, ProviderException, ProviderFailure, InternalError
};

/* Never retains a raw ams_mel_ir_instrumentation *; the channel state graph
 * keeps this request alive independently of the public owners. */
struct Completion {
    std::mutex mutex;
    std::condition_variable ready;
    CompletionKind kind{CompletionKind::Pending};
    ams_mel_ir_instrumentation_result_v1 result{};
    std::string message;
    std::shared_ptr<ChannelState> channel;
};

struct WorkerInput {
    AMS_MEL_PROBE_OWNER(Instrumentation)
    CompletionPermit admission;
    std::shared_ptr<Completion> completion;
    mel::RequestFor<irmel::InstrumentationReport> future;
    std::shared_ptr<WorkerInput> emergency_self;
    WorkerInput *emergency_next{};
    std::atomic<bool> emergency_retained{};
    std::atomic<unsigned> launch_state{};
};

void arm_worker(const std::shared_ptr<WorkerInput>& input) noexcept
{ input->emergency_self = input; }

void retain_worker(const std::shared_ptr<WorkerInput>& input) noexcept
{
    static std::atomic<WorkerInput *> retained{};
    bool expected = false;
    if (!input->emergency_retained.compare_exchange_strong(
            expected, true, std::memory_order_acq_rel)) return;
    WorkerInput *head = retained.load(std::memory_order_relaxed);
    do { input->emergency_next = head; }
    while (!retained.compare_exchange_weak(
        head, input.get(), std::memory_order_release, std::memory_order_relaxed));
}

/* The final claim can take over only after Close publishes metadata stop. */
bool finish_channel(const std::shared_ptr<ChannelState>& channel)
{
    bool close = false;
    std::shared_ptr<void> cell;
    {
        std::lock_guard lock{channel->mutex};
        if (channel->requests) --channel->requests;
        close = channel->requests == 0U && channel->cleanup_deferred;
        if (close) cell = std::move(channel->deferred_detach);
    }
    auto result = ams_mel::internal::detach_pending;
    return !close || cleanup(channel, true, result, cell);
}

void complete(const std::shared_ptr<Completion>& state,
              mel::RequestFor<irmel::InstrumentationReport>& future)
{
    CompletionKind kind = CompletionKind::ProviderException;
    ams_mel_ir_instrumentation_result_v1 result{};
    std::string message;
    try {
        auto outcome = AMS_MEL_PROBE_GET(Instrumentation, future.get());
        if (outcome) {
            const auto& value = outcome.get();
            if (!value) {
                kind = CompletionKind::ProviderFailure;
                message = "provider returned null successful InstrumentationReport";
            } else if (!copy_report(*value, result.report)) {
                kind = CompletionKind::ProviderFailure;
                message = "provider returned unknown Instrumentation Priority";
            } else {
                kind = CompletionKind::Success;
            }
        } else {
            const mel::Error& error = outcome.getError();
            bool known = false;
            result.error_code = map_error(error.getCode(), known);
            if (!known) {
                kind = CompletionKind::ProviderFailure;
                message = "provider returned unknown MEL error code";
            } else {
                kind = CompletionKind::Rejected;
                const std::string& description = error.getDescription();
                message = valid_utf8(description) ? description :
                    "provider rejection description was invalid UTF-8 or contained NUL";
            }
        }
    } catch (const std::bad_alloc&) {
        kind = CompletionKind::InternalError;
        message.clear();
    } catch (const std::exception& error) {
        kind = CompletionKind::ProviderException;
        const char *what = error.what();
        const std::string_view text = what ? std::string_view{what} : std::string_view{};
        try { message = !text.empty() && valid_utf8(text) ? text : "provider future exception"; }
        catch (...) { message.clear(); }
    } catch (...) {
        kind = CompletionKind::ProviderException;
        try { message = "unknown provider future exception"; } catch (...) {}
    }
    AMS_MEL_PROBE_BOUNDARY(Instrumentation);
    auto channel = state->channel;
    const bool cleanup_ok = finish_channel(channel);
    if (!cleanup_ok) {
        kind = CompletionKind::ProviderFailure;
        try { message = "deferred Instrumentation cleanup failed"; }
        catch (...) { message.clear(); }
    }
    {
        std::lock_guard lock{state->mutex};
        state->kind = kind;
        state->result = result;
        state->message = std::move(message);
        state->channel.reset();
        AMS_MEL_PROBE_GRAPH(Instrumentation, channel);
    }
    channel.reset();
    state->ready.notify_all();
}

void run_worker(const std::shared_ptr<WorkerInput>& input) noexcept
{
    while (input->launch_state.load(std::memory_order_acquire) == 0U)
        std::this_thread::yield();
    AMS_MEL_PROBE_WORKER(Instrumentation);
    try {
        complete(input->completion, input->future); AMS_MEL_PROBE_RETURN(Instrumentation);
    } catch (...) {
        /* A mutex/system failure must neither escape the completion thread nor
         * destroy an unaccounted future/provider graph. */
        arm_worker(input);
        retain_worker(input);
    }
}

#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
enum class SubmitFailpoint { None, Allocation, WorkerLaunch };

SubmitFailpoint submit_failpoint() noexcept
{
    const char *value = std::getenv("AMS_MEL_TEST_INSTRUMENTATION_POST_SEND_FAILURE");
    if (value && std::strcmp(value, "allocation") == 0) return SubmitFailpoint::Allocation;
    if (value && std::strcmp(value, "worker-launch") == 0) return SubmitFailpoint::WorkerLaunch;
    return SubmitFailpoint::None;
}
#endif
} // namespace

struct ams_mel_ir_instrumentation { std::shared_ptr<ChannelState> state; };
namespace {
bool reconcile_application_buffer(ams_mel_ir_buffer& buffer) noexcept
{
    // Association reset must not destroy the state (or its locked mutex).
    const auto state = std::static_pointer_cast<ChannelState>(buffer.channel_owner);
    return ams_mel_common::reconcile_buffer(buffer, state->mutex,
        state->application_buffers, [] { return true; });
}

/* The one Instrumentation capability policy, shared by the typed export and
 * the common Channel adapter: Attached or Enabled, provider call under the
 * family mutex. */
ams_mel_status_t instrumentation_capability(const std::shared_ptr<ChannelState>& state,
    ams_mel_ir_channel_capability **output, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    try {
        std::lock_guard lock{state->mutex};
        if (state->lifecycle != Lifecycle::Attached &&
            state->lifecycle != Lifecycle::Enabled)
            return AMS_MEL_PROVIDER_FAILED;
        /* Reuses the one shared native ChannelCapability snapshot. */
        return ams_mel::internal::snapshot_capability(
            *state->instrumentation, output, out, capacity, required);
    } catch (...) {
        diagnostic("Instrumentation capability query failed", out, capacity, required);
        return AMS_MEL_PROVIDER_EXCEPTION;
    }
}
} // namespace
namespace ams_mel_common {
CommonChannelAccess common_from_instrumentation(const ams_mel_ir_instrumentation *owner)
{
    return {owner->state,
        [](const std::shared_ptr<void>& value) noexcept {
            return std::static_pointer_cast<ChannelState>(value)->session->admission;
        },
        [](const std::shared_ptr<void>& value, std::shared_ptr<irmel::Channel>& channel,
           CommonRequestClaim& claim) {
            auto state = std::static_pointer_cast<ChannelState>(value);
            std::lock_guard lock{state->mutex};
            if ((state->lifecycle != Lifecycle::Attached && state->lifecycle != Lifecycle::Enabled)
                || !state->channel || !state->instrumentation) return false;
            channel = state->channel;
            ++state->requests;
            claim = CommonRequestClaim{state,
                [](const std::shared_ptr<void>& erased) noexcept {
                    auto claimed = std::static_pointer_cast<ChannelState>(erased);
                    try {
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
                        if (const char *failure = std::getenv("AMS_MEL_TEST_INSTRUMENTATION_COMMON_FINISH_FAILURE");
                            failure && std::strcmp(failure, "exception") == 0)
                            throw std::system_error{std::make_error_code(std::errc::resource_unavailable_try_again)};
#endif
                        return finish_channel(claimed);
                    } catch (...) { retain_uncertain_claim(claimed); return false; }
                }, "deferred Instrumentation cleanup failed"};
            return true;
        },
        [](const std::shared_ptr<void>& erased, ams_mel_ir_channel_capability **output,
           char *out, std::size_t capacity, std::size_t *required) noexcept {
            return instrumentation_capability(std::static_pointer_cast<ChannelState>(erased),
                                              output, out, capacity, required);
        },
        [](const std::shared_ptr<void>& erased, const std::shared_ptr<CommsMetadataState>& queue) {
            const auto state = std::static_pointer_cast<ChannelState>(erased);
            std::lock_guard lock{state->mutex};
            // The temporary claim protects the graph, not the lifecycle.
            // Publish the queue for typed Close before entering the provider.
            if (state->comms_metadata_attempted ||
                (state->lifecycle != Lifecycle::Attached && state->lifecycle != Lifecycle::Enabled))
                return false;
            state->comms_metadata_attempted = true;
            state->comms_metadata = queue;
            return true;
        },
        [](const std::shared_ptr<void>& erased, ams_mel_ir_return_t *result,
           char *out, std::size_t capacity, std::size_t *required) noexcept {
            auto state = std::static_pointer_cast<ChannelState>(erased);
            const auto status = disable_attached(state, state->mutex, state->lifecycle,
                Lifecycle::Attached, Lifecycle::Enabled, Lifecycle::Disabling,
                Lifecycle::Failed, true, state->disable_owed, state->disable_failed,
                state->requests, state->channel, finish_channel, retain_failed, result,
                &state->application_buffers.operation);
            if (status == AMS_MEL_OK) diagnostic("", out, capacity, required);
            else if (status == AMS_MEL_PROVIDER_EXCEPTION)
                diagnostic("provider exception during Instrumentation disable", out, capacity, required);
            else if (*result != UINT32_MAX)
                diagnostic("Instrumentation disable or deferred cleanup failed", out, capacity, required);
            return status;
        },
        [](const std::shared_ptr<void>& erased, ams_mel_ir_buffer& buffer,
           bool removing, ams_mel_ir_return_t *result) noexcept {
            const auto state = std::static_pointer_cast<ChannelState>(erased);
            return buffer_registration(state, state->mutex, state->lifecycle,
                Lifecycle::Attached, true, state->application_buffers, state->channel,
                buffer, removing, result, reconcile_application_buffer, [] { return true; });
        },
        [](const std::shared_ptr<void>& erased,
           std::unique_ptr<ams_mel_ir_channel_comms_metadata>& receiver,
           ams_mel_ir_channel_comms_metadata **output) {
            const auto state = std::static_pointer_cast<ChannelState>(erased);
            std::lock_guard lock{state->mutex};
            if (state->lifecycle == Lifecycle::Closed) return false;
            *output = receiver.release();
            return true;
        }};
}
} // namespace ams_mel_common
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
struct ams_mel_test_instrumentation_observer { std::weak_ptr<ChannelState> state; };
extern "C" __attribute__((visibility("default"))) int ams_mel_test_instrumentation_observer_from(
    const ams_mel_ir_instrumentation *owner, ams_mel_test_instrumentation_observer **output) noexcept
{
    if (!owner || !output || *output) return 0;
    try { *output = new ams_mel_test_instrumentation_observer{owner->state}; return 1; }
    catch (...) { return 0; }
}
extern "C" __attribute__((visibility("default"))) int ams_mel_test_instrumentation_observer_requests(
    const ams_mel_test_instrumentation_observer *observer, std::size_t *requests) noexcept
{
    if (!observer || !requests) return 0;
    try {
        auto state = observer->state.lock();
        if (!state) return 0;
        std::lock_guard lock{state->mutex};
        *requests = state->requests;
        return 1;
    } catch (...) { return 0; }
}
extern "C" __attribute__((visibility("default"))) void ams_mel_test_instrumentation_observer_close(
    ams_mel_test_instrumentation_observer **observer) noexcept
{ if (observer) { delete *observer; *observer = nullptr; } }
extern "C" __attribute__((visibility("default"))) int ams_mel_test_instrumentation_requests(
    const ams_mel_ir_instrumentation *owner, std::size_t *requests) noexcept
{
    try {
        if (!owner || !requests) return 0;
        std::lock_guard lock{owner->state->mutex};
        *requests = owner->state->requests;
        return 1;
    } catch (...) { return 0; }
}
#endif

struct ams_mel_ir_instrumentation_request { std::shared_ptr<Completion> state; };
struct ams_mel_ir_instrumentation_metadata {
    std::shared_ptr<MetadataState> state;
    std::weak_ptr<ChannelState> channel;
};
struct ams_mel_ir_instrumentation_metadata_event { std::unique_ptr<EventData> data; };
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
extern "C" __attribute__((visibility("default"))) int ams_mel_test_instrumentation_callbacks(
    const ams_mel_ir_instrumentation_metadata *metadata, std::size_t *callbacks) noexcept
{
    if (!metadata || !callbacks) return 0;
    *callbacks = metadata->state->callbacks.load(std::memory_order_acquire);
    return 1;
}
#endif

extern "C" ams_mel_status_t ams_mel_ir_instrumentation_open(
    const ams_mel_session *session,
    const ams_mel_ir_instrumentation_config_v1 *config,
    ams_mel_ir_instrumentation **output, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!session || !session->state || !config || !output || *output ||
        (!out && capacity) ||
        config->channel_type != AMS_MEL_IR_CHANNEL_INSTRUMENTATION ||
        !valid_view(config->channel_id.descriptive_label) ||
        !valid_view(config->platform_id.descriptive_label) ||
        !valid_view(config->sensor_location.key) ||
        !valid_view(config->sensor_location.system_name)) {
        diagnostic("invalid Instrumentation configuration", out, capacity, required);
        return AMS_MEL_INVALID_ARGUMENT;
    }
    std::shared_ptr<ChannelState> state;
    try {
        state = std::make_shared<ChannelState>();
        state->session = session->state;
        mel::ForeignKey key{copy_view(config->sensor_location.key),
                            copy_view(config->sensor_location.system_name)};
        mel::ComponentLocation location{config->sensor_location.offset_x_m,
            config->sensor_location.offset_y_m, config->sensor_location.offset_z_m,
            key};
        irmel::Config upstream{convert_id(config->channel_id),
            irmel::ChannelType::Instrumentation, convert_id(config->platform_id),
            std::move(location), {}, false, false};
        state->channel = state->session->control->attachChannel(upstream);
        if (!state->channel) {
            diagnostic("attachChannel returned null", out, capacity, required);
            return AMS_MEL_FACTORY_FAILED;
        }
        state->instrumentation =
            std::dynamic_pointer_cast<irmel::InstrumentationChannel>(state->channel);
        if (!state->instrumentation ||
            !has_instrumentation(state->channel->getCapabilities())) {
            bool detached = false;
            try {
                detached = state->session->control->detachChannel(state->channel) ==
                           irmel::Return::Success;
            } catch (...) {}
            if (!detached) retain_failed(state);
            diagnostic(detached ? "attached channel is not compatible Instrumentation" :
                       "incompatible Instrumentation channel and detach failed",
                       out, capacity, required);
            return detached ? AMS_MEL_INITIALIZATION_FAILED : AMS_MEL_PROVIDER_FAILED;
        }
        auto owner = std::make_unique<ams_mel_ir_instrumentation>();
        owner->state = std::move(state);
        *output = owner.release();
        return AMS_MEL_OK;
    } catch (const std::bad_alloc&) {
        if (state && state->channel) retain_failed(state);
        diagnostic("allocation failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    } catch (...) {
        if (state && state->channel) retain_failed(state);
        diagnostic("provider exception during Instrumentation open",
                   out, capacity, required);
        return AMS_MEL_PROVIDER_EXCEPTION;
    }
}

extern "C" ams_mel_status_t ams_mel_ir_instrumentation_enable(
    ams_mel_ir_instrumentation *instrumentation, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!instrumentation || !instrumentation->state || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    auto state = instrumentation->state;
    try {
        std::shared_ptr<irmel::Channel> channel;
        {
            std::lock_guard lock{state->mutex};
            if (state->application_buffers.operation || state->application_buffers.uncertain) {
                diagnostic("Instrumentation Buffer ownership unresolved", out, capacity, required);
                return AMS_MEL_PROVIDER_FAILED;
            }
            if (state->lifecycle == Lifecycle::Enabled) return AMS_MEL_OK;
            if (state->lifecycle != Lifecycle::Attached || !state->channel) {
                diagnostic("Instrumentation channel is not attachable", out, capacity, required);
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
        } catch (const std::bad_alloc&) { status = AMS_MEL_INTERNAL_ERROR; }
        catch (...) { status = AMS_MEL_PROVIDER_EXCEPTION; }
        {
            std::lock_guard lock{state->mutex};
            if (state->lifecycle == Lifecycle::Enabling)
                state->lifecycle = status == AMS_MEL_OK ? Lifecycle::Enabled : Lifecycle::Failed;
        }
        channel.reset();
        if (!finish_channel(state) && status == AMS_MEL_OK) {
            diagnostic("deferred Instrumentation cleanup failed", out, capacity, required);
            return AMS_MEL_PROVIDER_FAILED;
        }
        if (returned != irmel::Return::Success)
            ams_mel::internal::write_ir_channel_return("Instrumentation enable failed; provider Return: ",
                                                      returned, out, capacity, required);
        else if (status == AMS_MEL_PROVIDER_FAILED)
            diagnostic("Instrumentation enable failed", out, capacity, required);
        else if (status == AMS_MEL_PROVIDER_EXCEPTION)
            diagnostic("provider exception during Instrumentation enable", out, capacity, required);
        else if (status == AMS_MEL_INTERNAL_ERROR)
            diagnostic("allocation failed", out, capacity, required);
        return status;
    } catch (...) {
        retain_failed(state);
        diagnostic("Instrumentation enable lifecycle failure; graph retained", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
}

extern "C" ams_mel_status_t ams_mel_ir_instrumentation_get_capabilities(
    ams_mel_ir_instrumentation *instrumentation,
    ams_mel_ir_channel_capability **output, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!instrumentation || !instrumentation->state || !output || *output ||
        (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    return instrumentation_capability(instrumentation->state, output, out, capacity, required);
}

extern "C" ams_mel_status_t ams_mel_ir_instrumentation_submit_level(
    ams_mel_ir_instrumentation *instrumentation,
    const ams_mel_ir_instrumentation_level_command_v1 *command,
    ams_mel_ir_instrumentation_request **out_request, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    irmel::Priority priority{};
    if (!instrumentation || !instrumentation->state || !command || !out_request ||
        *out_request || (!out && capacity) ||
        !convert_priority(command->priority, priority)) {
        diagnostic("invalid InstrumentationLevelCmd input", out, capacity, required);
        return AMS_MEL_INVALID_ARGUMENT;
    }

    /* Everything the request needs is allocated before provider send(). */
    std::shared_ptr<Completion> completion;
    std::shared_ptr<WorkerInput> input;
    std::unique_ptr<ams_mel_ir_instrumentation_request> owner;
    try {
        completion = std::make_shared<Completion>();
        completion->channel = instrumentation->state;
        input = std::make_shared<WorkerInput>();
        input->completion = completion;
        owner = std::make_unique<ams_mel_ir_instrumentation_request>();
        owner->state = completion;
    } catch (...) {
        diagnostic("allocation failed before provider send", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }

    irmel::InstrumentationLevelCmd upstream;
    try {
        upstream.setCommandID(command->command_id);
        upstream.setInstrumentationPriority(priority);
    } catch (...) {
        diagnostic("InstrumentationLevelCmd preparation failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }

    if (!acquire_completion_permit(instrumentation->state->session->admission,
                                   input->admission)) {
        diagnostic("async request limit reached", out, capacity, required);
        return AMS_MEL_RESOURCE_EXHAUSTED;
    }

    /* Account the request and copy the shared InstrumentationChannel locally
     * under the lifecycle mutex, then release it: provider send() may
     * synchronously invoke the InstrumentationReport metadata callback, which
     * independently locks the metadata mutex. */
    std::shared_ptr<irmel::InstrumentationChannel> channel;
    try {
        std::lock_guard lock{instrumentation->state->mutex};
        if (instrumentation->state->lifecycle != Lifecycle::Enabled) {
            diagnostic("Instrumentation channel is not enabled", out, capacity, required);
            return AMS_MEL_PROVIDER_FAILED;
        }
        channel = instrumentation->state->instrumentation;
        ++instrumentation->state->requests;
    } catch (...) {
        diagnostic("Instrumentation submission lock failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }

    auto state = instrumentation->state;
    try {
        try {
            input->future = channel->send(std::move(upstream));
            arm_worker(input);
        } catch (const std::exception& error) {
            (void)finish_channel(state);
            const char *what = error.what();
            const std::string_view text = what ? std::string_view{what} : std::string_view{};
            diagnostic(!text.empty() && valid_utf8(text) ? text : "provider send exception",
                       out, capacity, required);
            return AMS_MEL_PROVIDER_EXCEPTION;
        } catch (...) {
            (void)finish_channel(state);
            diagnostic("unknown provider send exception", out, capacity, required);
            return AMS_MEL_PROVIDER_EXCEPTION;
        }
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
        const SubmitFailpoint failpoint = submit_failpoint();
        if (failpoint == SubmitFailpoint::Allocation) throw std::bad_alloc{};
        if (failpoint == SubmitFailpoint::WorkerLaunch)
            throw std::system_error{
                std::make_error_code(std::errc::resource_unavailable_try_again)};
#endif
        ams_mel::internal::start_completion_worker(AMS_MEL_COMPLETION_TASK([input] { run_worker(input); }));
        input->emergency_self.reset();
        input->launch_state.store(1U, std::memory_order_release);
        *out_request = owner.release();
        return AMS_MEL_OK;
    } catch (const std::bad_alloc&) {
        retain_worker(input);
        diagnostic("facade allocation failed after provider send", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    } catch (...) {
        retain_worker(input);
        input->launch_state.store(2U, std::memory_order_release);
        diagnostic("facade worker launch failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
}

extern "C" ams_mel_status_t ams_mel_ir_instrumentation_request_wait(
    const ams_mel_ir_instrumentation_request *request, std::uint32_t timeout_ms,
    ams_mel_ir_instrumentation_result_v1 *result, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!request || !request->state || !result || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    try {
        std::unique_lock lock{request->state->mutex};
        if (request->state->kind == CompletionKind::Pending &&
            !request->state->ready.wait_for(lock, std::chrono::milliseconds{timeout_ms},
                [&] { return request->state->kind != CompletionKind::Pending; }))
            return AMS_MEL_TIMEOUT;
        *result = request->state->result;
        diagnostic(request->state->message, out, capacity, required);
        switch (request->state->kind) {
        case CompletionKind::Success: return AMS_MEL_OK;
        case CompletionKind::Rejected: return AMS_MEL_COMMAND_REJECTED;
        case CompletionKind::ProviderException: return AMS_MEL_PROVIDER_EXCEPTION;
        case CompletionKind::ProviderFailure: return AMS_MEL_PROVIDER_FAILED;
        case CompletionKind::InternalError: return AMS_MEL_INTERNAL_ERROR;
        case CompletionKind::Pending: return AMS_MEL_TIMEOUT;
        }
    } catch (...) {
        diagnostic("Instrumentation request wait failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
    return AMS_MEL_INTERNAL_ERROR;
}

extern "C" ams_mel_status_t ams_mel_ir_instrumentation_request_close(
    ams_mel_ir_instrumentation_request **request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!request || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    try { delete std::exchange(*request, nullptr); return AMS_MEL_OK; }
    catch (...) {
        diagnostic("request close failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
}

extern "C" ams_mel_status_t ams_mel_ir_instrumentation_metadata_open(
    ams_mel_ir_instrumentation *instrumentation, std::size_t queue_capacity,
    ams_mel_ir_instrumentation_metadata **output, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!instrumentation || !instrumentation->state || !queue_capacity || !output ||
        *output || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    std::shared_ptr<MetadataState> state;
    std::shared_ptr<irmel::InstrumentationChannel> channel;
    try {
        /* Publish and retain the callback state first, then release the
         * lifecycle lock, then register: the provider may invoke the callback
         * synchronously from inside registerMetadataCallback. */
        {
            std::lock_guard lock{instrumentation->state->mutex};
            if (instrumentation->state->metadata_attempted ||
                (instrumentation->state->lifecycle != Lifecycle::Attached &&
                 instrumentation->state->lifecycle != Lifecycle::Enabled))
                return AMS_MEL_INVALID_ARGUMENT;
            instrumentation->state->metadata_attempted = true;
            state = std::make_shared<MetadataState>();
            state->capacity = queue_capacity;
            instrumentation->state->metadata = state;
            channel = instrumentation->state->instrumentation;
        }
        auto owner = std::make_unique<ams_mel_ir_instrumentation_metadata>();
        owner->state = state;
        owner->channel = instrumentation->state;
        const auto result = channel->registerMetadataCallback(
            std::function<void(irmel::Channel&, const irmel::InstrumentationReport *const)>{
                [state](irmel::Channel&,
                        const irmel::InstrumentationReport *value) noexcept {
                    metadata_callback(state, value);
                }});
        if (result != irmel::Return::Success) {
            std::lock_guard lock{state->mutex};
            state->lifecycle = MetadataLifecycle::Inactive;
            state->ready.notify_all();
            diagnostic("InstrumentationReport callback registration failed",
                       out, capacity, required);
            return AMS_MEL_PROVIDER_FAILED;
        }
        *output = owner.release();
        return AMS_MEL_OK;
    } catch (const std::bad_alloc&) {
        if (state) {
            std::lock_guard lock{state->mutex};
            state->lifecycle = MetadataLifecycle::Failed;
            state->ready.notify_all();
        }
        diagnostic("Instrumentation metadata allocation failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    } catch (...) {
        if (state) {
            std::lock_guard lock{state->mutex};
            state->lifecycle = MetadataLifecycle::Inactive;
            state->ready.notify_all();
        }
        diagnostic("provider exception during Instrumentation metadata registration",
                   out, capacity, required);
        return AMS_MEL_PROVIDER_EXCEPTION;
    }
}

extern "C" ams_mel_status_t ams_mel_ir_instrumentation_metadata_receive(
    ams_mel_ir_instrumentation_metadata *metadata, std::uint32_t timeout_ms,
    ams_mel_ir_instrumentation_metadata_event **output, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!metadata || !metadata->state || !output || *output || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    try {
        std::unique_lock lock{metadata->state->mutex};
        if (metadata->state->queue.empty() &&
            metadata->state->lifecycle == MetadataLifecycle::Active && timeout_ms)
            metadata->state->ready.wait_for(lock, std::chrono::milliseconds{timeout_ms},
                [&] { return !metadata->state->queue.empty() ||
                             metadata->state->lifecycle != MetadataLifecycle::Active; });
        if (!metadata->state->queue.empty()) {
            auto owner = std::make_unique<ams_mel_ir_instrumentation_metadata_event>();
            owner->data = std::move(metadata->state->queue.front());
            metadata->state->queue.pop_front();
            *output = owner.release();
            return AMS_MEL_OK;
        }
        if (metadata->state->lifecycle == MetadataLifecycle::Failed)
            return AMS_MEL_PROVIDER_FAILED;
        if (metadata->state->lifecycle != MetadataLifecycle::Active)
            return AMS_MEL_STREAM_STOPPED;
        return AMS_MEL_TIMEOUT;
    } catch (...) {
        diagnostic("Instrumentation metadata receive failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
}

extern "C" ams_mel_status_t ams_mel_ir_instrumentation_metadata_get_counters(
    const ams_mel_ir_instrumentation_metadata *metadata,
    ams_mel_ir_metadata_counters_v1 *output, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!metadata || !metadata->state || !output || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    try {
        std::lock_guard lock{metadata->state->mutex};
        *output = metadata->state->counters;
        return AMS_MEL_OK;
    } catch (...) { return AMS_MEL_INTERNAL_ERROR; }
}

extern "C" ams_mel_status_t ams_mel_ir_instrumentation_metadata_close(
    ams_mel_ir_instrumentation_metadata **metadata, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!metadata || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    try {
        auto *owner = std::exchange(*metadata, nullptr);
        if (owner) {
            owner->state->deactivate();
            delete owner;
        }
        return AMS_MEL_OK;
    } catch (...) { return AMS_MEL_INTERNAL_ERROR; }
}

extern "C" ams_mel_status_t ams_mel_ir_instrumentation_metadata_event_view(
    const ams_mel_ir_instrumentation_metadata_event *event,
    const ams_mel_ir_instrumentation_metadata_event_v1 **output, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!event || !event->data || !output || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    *output = &event->data->view;
    return AMS_MEL_OK;
}

extern "C" ams_mel_status_t ams_mel_ir_instrumentation_metadata_event_close(
    ams_mel_ir_instrumentation_metadata_event **event, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!event || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    try { delete std::exchange(*event, nullptr); return AMS_MEL_OK; }
    catch (...) { return AMS_MEL_INTERNAL_ERROR; }
}

namespace {
ams_mel_status_t close_instrumentation(
    ams_mel_ir_instrumentation **instrumentation, char *out, std::size_t capacity,
    std::size_t *required, ams_mel_ir_detach_result_v1& result,
    ams_mel_ir_detach_observation **observation = nullptr) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!instrumentation || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    auto *owner = *instrumentation;
    if (!owner) return AMS_MEL_OK;
    result.owner_disposition = AMS_MEL_IR_DETACH_OWNER_REJECTED;
    ams_mel::internal::DetachObservationOwner ticket;
    std::shared_ptr<void> cell;
    try {
        auto state = owner->state;
        std::shared_ptr<MetadataState> metadata;
        std::shared_ptr<CommsMetadataState> comms;
        {
            std::lock_guard lock{state->mutex};
            if (state->application_buffers.count || state->application_buffers.operation) {
                diagnostic("Instrumentation Buffer registrations outstanding", out, capacity, required);
                return AMS_MEL_PROVIDER_FAILED;
            }
            // No new claims are admitted after this lock changes lifecycle.
            if (state->requests != 0U && observation)
                ticket.reset(ams_mel::internal::reserve_detach_observation(cell));
            state->lifecycle = Lifecycle::Closed;
            result.owner_disposition = AMS_MEL_IR_DETACH_OWNER_RETAINED;
            metadata = state->metadata;
            comms = state->comms_metadata;
        }
        // Stop admission and finish admitted payload reads before handing
        // teardown to a concurrent completion. Queued reports still drain.
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
        if (const char *base = std::getenv("AMS_MEL_TEST_INSTRUMENTATION_CLOSE_BARRIER"))
            metadata_test_barrier(base);
#endif
        if (metadata) metadata->deactivate();
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
        if (const char *base = std::getenv("AMS_MEL_TEST_INSTRUMENTATION_COMMS_STOP_BARRIER"))
            metadata_test_barrier(base);
#endif
        if (comms) comms->deactivate();
        bool now;
        bool disable_failed;
        {
            std::lock_guard lock{state->mutex};
            now = state->requests == 0U;
            state->cleanup_deferred = !now;
            disable_failed = state->disable_failed;
            if (!now && ticket) {
                result = ams_mel::internal::detach_pending;
                result.disable_failed = disable_failed || state->close_disable_failed;
                if (state->claim_uncertain) detach_uncertain(result);
                publish_detach(cell, result);
                if (!state->claim_uncertain) state->deferred_detach = std::move(cell);
            }
        }
        const bool ok = now ? cleanup(state, false, result) : !disable_failed;
        if (now && state->channel) {
            diagnostic("Instrumentation detach failed; provider state retained",
                       out, capacity, required);
            return AMS_MEL_PROVIDER_FAILED;
        }
        *instrumentation = nullptr;
        delete owner;
        result.owner_disposition = AMS_MEL_IR_DETACH_OWNER_CONSUMED;
        if (!now && ticket) *observation = ticket.release();
        if (!ok) {
            diagnostic("Instrumentation disable failed", out, capacity, required);
            return AMS_MEL_PROVIDER_FAILED;
        }
        return AMS_MEL_OK;
    } catch (...) {
        diagnostic("Instrumentation close failed", out, capacity, required);
        if (result.owner_disposition == AMS_MEL_IR_DETACH_OWNER_RETAINED)
            detach_uncertain(result);
        return AMS_MEL_INTERNAL_ERROR;
    }
}
} // namespace

extern "C" ams_mel_status_t ams_mel_ir_instrumentation_close(
    ams_mel_ir_instrumentation **instrumentation, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    ams_mel_ir_detach_result_v1 ignored{};
    return close_instrumentation(instrumentation, out, capacity, required, ignored);
}

extern "C" ams_mel_status_t ams_mel_ir_instrumentation_close_with_result_v1(
    ams_mel_ir_instrumentation **instrumentation, ams_mel_ir_detach_result_v1 *result,
    ams_mel_ir_detach_observation **observation) noexcept
{
    if (!instrumentation || !result || !observation || *observation) return AMS_MEL_INVALID_ARGUMENT;
    ams_mel_ir_detach_result_v1 value{};
    const auto status = close_instrumentation(instrumentation, nullptr, 0, nullptr, value, observation);
    if (status == AMS_MEL_INTERNAL_ERROR && value.owner_disposition == AMS_MEL_IR_DETACH_OWNER_REJECTED)
        return status; // No admission change or output writes.
    *result = value;
    return AMS_MEL_OK;
}
