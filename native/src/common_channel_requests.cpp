#include "internal/shutdown.hpp"
#include "internal/common_channel_requests.hpp"
#include "internal/channel_comms_metadata.hpp"

#include <algorithm>
#include <chrono>
#include <cstdlib>
#include <cstring>
#include <new>
#include <system_error>
#include <string_view>
#include <utility>

namespace {
using namespace ams::iface;
using namespace ams_mel_common;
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

bool map_return(irmel::Return input, ams_mel_ir_return_t& value) noexcept
{
    switch (input) {
    case irmel::Return::Success: value = AMS_MEL_IR_RETURN_SUCCESS; return true;
    case irmel::Return::BadPointer: value = AMS_MEL_IR_RETURN_BAD_POINTER; return true;
    case irmel::Return::Fail: value = AMS_MEL_IR_RETURN_FAIL; return true;
    case irmel::Return::NotSupported: value = AMS_MEL_IR_RETURN_NOT_SUPPORTED; return true;
    case irmel::Return::NotImplemented: value = AMS_MEL_IR_RETURN_NOT_IMPLEMENTED; return true;
    }
    return false;
}

static_assert(static_cast<std::uint32_t>(irmel::TrackListResponse::None) == AMS_MEL_IR_TRACK_LIST_RESPONSE_NONE);
static_assert(static_cast<std::uint32_t>(irmel::TrackListResponse::Rejected) == AMS_MEL_IR_TRACK_LIST_RESPONSE_REJECTED);
static_assert(static_cast<std::uint32_t>(irmel::TrackListResponse::RejectedExpired) == AMS_MEL_IR_TRACK_LIST_RESPONSE_REJECTED_EXPIRED);
static_assert(static_cast<std::uint32_t>(irmel::TrackListResponse::Accepted) == AMS_MEL_IR_TRACK_LIST_RESPONSE_ACCEPTED);

bool map_track_list(irmel::TrackListResponse input, ams_mel_ir_track_list_response_t& value) noexcept
{
    const auto raw = static_cast<std::uint32_t>(input);
    if (raw > AMS_MEL_IR_TRACK_LIST_RESPONSE_ACCEPTED) return false;
    value = raw;
    return true;
}

struct TrackListCompletion {
    std::mutex mutex;
    std::condition_variable ready;
    CompletionKind kind{CompletionKind::Pending};
    ams_mel_ir_track_list_result_v1 result{};
    std::string message;
    CommonRequestClaim claim;
};

struct TrackListWorkerInput {
    AMS_MEL_PROBE_OWNER(TrackList)
    CompletionPermit admission;
    std::shared_ptr<TrackListCompletion> completion;
    mel::RequestFor<irmel::TrackListResponse> future;
    std::shared_ptr<TrackListWorkerInput> emergency_self;
    TrackListWorkerInput *emergency_next{};
    std::atomic<bool> emergency_retained{};
    std::atomic<unsigned> launch_state{};
};
void run_track_list_worker(const std::shared_ptr<TrackListWorkerInput>&) noexcept;

} // namespace

struct ams_mel_ir_track_list_request { std::shared_ptr<TrackListCompletion> state; };

#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
struct ams_mel_test_common_channel {
    explicit ams_mel_test_common_channel(CommonChannelAccess value) noexcept : access{std::move(value)} {}
    CommonChannelAccess access;
};
#endif

namespace {
using namespace ams::iface;
using namespace ams_mel_common;
enum class CommonFailure { None, Allocation, WorkerLaunch, AfterClaim, Detach };
CommonFailure common_failure(const char *name) noexcept
{
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
    const char *value = std::getenv(name);
    if (value && std::strcmp(value, "allocation") == 0) return CommonFailure::Allocation;
    if (value && std::strcmp(value, "worker-launch") == 0) return CommonFailure::WorkerLaunch;
    if (value && std::strcmp(value, "after-claim") == 0) return CommonFailure::AfterClaim;
    if (value && std::strcmp(value, "detach") == 0) return CommonFailure::Detach;
#else
    (void)name;
#endif
    return CommonFailure::None;
}

template<typename Completion, typename Input, typename Owner, typename Send,
         typename Run>
ams_mel_status_t submit_common(const CommonChannelAccess& access, Owner **output,
    Send send, Run run,
    char *out, std::size_t capacity, std::size_t *required) noexcept
{
    std::shared_ptr<Completion> completion;
    std::shared_ptr<Input> input;
    std::unique_ptr<Owner> owner;
    const auto failure = common_failure("AMS_MEL_TEST_COMMON_PRE_SEND_FAILURE");
    const bool publication_failure =
        common_failure("AMS_MEL_TEST_COMMON_POST_SEND_FAILURE") != CommonFailure::None ||
        common_failure("AMS_MEL_TEST_C2_POST_SEND_FAILURE") != CommonFailure::None;
    try {
        if (failure == CommonFailure::Allocation) throw std::bad_alloc{};
        completion = std::make_shared<Completion>();
        input = std::make_shared<Input>();
        input->completion = completion;
        owner = std::make_unique<Owner>();
        owner->state = completion;
    } catch (const std::bad_alloc&) {
        diagnostic("allocation failed before provider send", out, capacity, required);
        if constexpr (std::is_same_v<Completion, TrackListCompletion>)
            return AMS_MEL_RESOURCE_EXHAUSTED;
        return AMS_MEL_INTERNAL_ERROR;
    } catch (...) {
        diagnostic("allocation failed before provider send", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
    auto state = access.lock();
    if (!state) {
        diagnostic("common channel is no longer available", out, capacity, required);
        return AMS_MEL_PROVIDER_FAILED;
    }
    std::shared_ptr<irmel::Channel> channel;
    try {
        if (!acquire_completion_permit(access.admission(state), input->admission)) {
            diagnostic("async request limit reached", out, capacity, required);
            return AMS_MEL_RESOURCE_EXHAUSTED;
        }
        if (!access.claim(state, channel, completion->claim)) {
            diagnostic("common channel is not available", out, capacity, required);
            return AMS_MEL_PROVIDER_FAILED;
        }
        if (failure == CommonFailure::AfterClaim) throw std::bad_alloc{};
    } catch (const std::bad_alloc&) {
        channel.reset();
        (void)completion->claim.finish();
        diagnostic("common channel preparation failed before provider send", out, capacity, required);
        return std::is_same_v<Completion, TrackListCompletion> ? AMS_MEL_RESOURCE_EXHAUSTED : AMS_MEL_INTERNAL_ERROR;
    } catch (...) {
        channel.reset();
        (void)completion->claim.finish();
        diagnostic("common channel preparation failed before provider send", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }

    /* Worker establishment can fail before dispatch. The gate prevents the
     * prepared worker from inspecting the future/claim. The legacy detach
     * failpoint now refuses registration before a worker can be launched. */
    try {
        if (failure == CommonFailure::WorkerLaunch || failure == CommonFailure::Detach)
            throw std::system_error{std::make_error_code(std::errc::resource_unavailable_try_again)};
        ams_mel::internal::start_completion_worker(
            AMS_MEL_COMPLETION_TASK([input, run] { run(input); }));
    } catch (...) {
        input->launch_state.store(2U, std::memory_order_release);
        input->launch_state.notify_one();
        channel.reset();
        (void)completion->claim.finish();
        diagnostic("worker establishment failed before provider send", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }

    /* RequestFor is std::future: move assignment, valid(), atomic store/notify,
     * shared_ptr reset and unique_ptr release are noexcept. The destination
     * future is empty. No bridge allocation or worker establishment remains
     * after send returns. Family lifecycle locks were released by claim(). */
    static_assert(std::is_nothrow_move_assignable_v<decltype(input->future)>);
    static_assert(noexcept(input->future.valid()));
    try {
        input->future = send(*channel);
    } catch (const std::exception& error) {
        input->launch_state.store(2U, std::memory_order_release);
        input->launch_state.notify_one();
        channel.reset();
        (void)completion->claim.finish();
        input->admission = CompletionPermit{};
        const char *what = error.what();
        const std::string_view text = what ? std::string_view{what} : std::string_view{};
        diagnostic(!text.empty() && valid_utf8(text) ? text : "provider send exception",
                   out, capacity, required);
        return AMS_MEL_PROVIDER_EXCEPTION;
    } catch (...) {
        input->launch_state.store(2U, std::memory_order_release);
        input->launch_state.notify_one();
        channel.reset();
        (void)completion->claim.finish();
        input->admission = CompletionPermit{};
        diagnostic("unknown provider send exception", out, capacity, required);
        return AMS_MEL_PROVIDER_EXCEPTION;
    }
    channel.reset();
    if (!input->future.valid()) {
        input->launch_state.store(2U, std::memory_order_release);
        input->launch_state.notify_one();
        (void)completion->claim.finish();
        input->admission = CompletionPermit{};
        diagnostic("provider returned an invalid common request future", out, capacity, required);
        return AMS_MEL_PROVIDER_FAILED;
    }
    input->launch_state.store(1U, std::memory_order_release);
    input->launch_state.notify_one();
    /* Historical post-send injection now models a failed public publication,
     * NOT a worker/allocation failure: the valid future already has its worker.
     * Keep these negative controls to prove retirement without a public owner. */
    if (publication_failure) {
        diagnostic("injected publication failure; completion worker owns future", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
    *output = owner.release();
    return AMS_MEL_OK;
}
} // namespace

namespace ams_mel_common {
using namespace ams::iface;
ams_mel_status_t submit_return(const CommonChannelAccess& access, ReturnSend send,
    const void *context, ams_mel_ir_return_request **request, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    diagnostic("", out, capacity, required);
    if (!send || !request || *request || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    return submit_common<ReturnCompletion, ReturnWorkerInput>(access, request,
        [send, context](irmel::Channel& channel) { return send(channel, context); },
        run_return_worker, out, capacity, required);
}

ams_mel_status_t submit_common_keepalive(const CommonChannelAccess& access,
    ams_mel_ir_return_request **request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    diagnostic("", out, capacity, required);
    if (!request || *request || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    return submit_common<ReturnCompletion, ReturnWorkerInput>(access, request,
        [](irmel::Channel& channel) { return channel.sendKeepAliveRep(); },
        run_return_worker, out, capacity, required);
}

ams_mel_status_t submit_track_list(const CommonChannelAccess& access, TrackListSend send,
    void *context, ams_mel_ir_track_list_request **request, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    return submit_common<TrackListCompletion, TrackListWorkerInput>(access, request,
        [send, context](irmel::Channel& channel) { return send(channel, context); },
        run_track_list_worker, out, capacity, required);
}

ams_mel_status_t submit_common_comms(const CommonChannelAccess& access,
    const ams_mel_ir_channel_comms_test_request_v1 *command,
    ams_mel_ir_channel_comms_request **request, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    diagnostic("", out, capacity, required);
    if (!command || !request || *request || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    try {
        irmel::ChannelCommsTestReq upstream;
        upstream.setCommandID(command->command_id);
        upstream.setChannelID(command->channel_id);
        upstream.setRequestID(command->request_id);
        return submit_common<CommsCompletion, CommsWorkerInput>(access, request,
            [value = std::move(upstream)](irmel::Channel& channel) mutable {
                return channel.send(std::move(value));
            }, run_comms_worker, out, capacity, required);
    } catch (...) {
        diagnostic("CommsTest command preparation failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
}
} // namespace ams_mel_common

/* Task 032B1 public weak common Channel view. It owns exactly one
 * CommonChannelAccess: a weak family state plus static adapters. It never
 * strongly owns typed family state, the Session, the provider channel,
 * Control, or the provider library. */
struct ams_mel_ir_channel {
    explicit ams_mel_ir_channel(ams_mel_common::CommonChannelAccess value) noexcept
        : access{std::move(value)} {}
    ams_mel_common::CommonChannelAccess access;
};
static_assert(sizeof(ams_mel_ir_channel) == sizeof(ams_mel_common::CommonChannelAccess));

namespace {
ams_mel_status_t channel_buffer_operation(const ams_mel_ir_channel *view,
    ams_mel_ir_buffer *buffer, bool removing, ams_mel_ir_return_t *result,
    char *out, std::size_t capacity, std::size_t *required) noexcept
{
    diagnostic("Buffer registration unavailable or ownership unresolved", out, capacity, required);
    if (result) *result = UINT32_MAX;
    if (!view || !buffer || !result || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    const auto access = view->access;
    const auto state = access.lock();
    if (!state) return AMS_MEL_PROVIDER_FAILED;
    const auto status = access.buffer(state, *buffer, removing, result);
    if (status == AMS_MEL_OK) diagnostic("", out, capacity, required);
    return status;
}
}

extern "C" ams_mel_status_t ams_mel_ir_channel_register_buffer(
    const ams_mel_ir_channel *view, ams_mel_ir_buffer *buffer, ams_mel_ir_return_t *result,
    char *out, std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    return channel_buffer_operation(view, buffer, false, result, out, capacity, required);
}

extern "C" ams_mel_status_t ams_mel_ir_channel_unregister_buffer(
    const ams_mel_ir_channel *view, ams_mel_ir_buffer *buffer, ams_mel_ir_return_t *result,
    char *out, std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    return channel_buffer_operation(view, buffer, true, result, out, capacity, required);
}

extern "C" ams_mel_status_t ams_mel_ir_channel_disable(
    const ams_mel_ir_channel *view, ams_mel_ir_return_t *result,
    char *out, std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("channel is expired, ineligible, or standalone Disable is unsupported",
               out, capacity, required);
    if (result) *result = UINT32_MAX;
    if (!view || !result || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    // Copy before provider entry: reentrant Close may consume the weak wrapper.
    const auto access = view->access;
    const auto state = access.lock();
    if (!state) return AMS_MEL_PROVIDER_FAILED;
    return access.disable(state, result, out, capacity, required);
}

extern "C" ams_mel_status_t ams_mel_ir_channel_comms_metadata_open(
    const ams_mel_ir_channel *view, std::size_t queue_capacity,
    ams_mel_ir_channel_comms_metadata **output, ams_mel_ir_return_t *registration,
    char *out, std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!view || !queue_capacity || !output || *output || !registration || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    /* Copy the weak adapter before entering provider code: reentry may close
     * the public view. A temporary family claim prevents detach mid-register. */
    const auto access = view->access;
    ams_mel_common::CommonRequestClaim claim;
    std::shared_ptr<ams::iface::irmel::Channel> channel;
    std::shared_ptr<CommsMetadataState> queue;
    ams_mel_status_t status = AMS_MEL_OK;
    bool provider_entered = false;
    try {
        auto owner = std::make_unique<ams_mel_ir_channel_comms_metadata>();
        queue = std::make_shared<CommsMetadataState>(queue_capacity);
        owner->state = queue;
        // Type erasure may allocate. Prepare it before consuming the one-shot.
        std::function<void(ams::iface::irmel::Channel&,
            const ams::iface::irmel::ChannelCommsTestRep *const)> callback{
                [queue](auto&, const auto *report) noexcept { queue->receive(report); }};
        auto state = access.lock();
        if (!state || !access.claim(state, channel, claim) || !access.metadata(state, queue)) {
            diagnostic("common metadata registration unavailable, closed or already attempted",
                       out, capacity, required);
            status = AMS_MEL_PROVIDER_FAILED;
        } else {
            provider_entered = true;
            const auto result = channel->registerMetadataCallback(std::move(callback));
            if (!map_return(result, *registration) || result != ams::iface::irmel::Return::Success) {
                diagnostic(result == ams::iface::irmel::Return::NotSupported ?
                    "ChannelCommsTestRep registration NotSupported" :
                    "ChannelCommsTestRep registration refused", out, capacity, required);
                status = AMS_MEL_PROVIDER_FAILED;
            }
        }
        if (status == AMS_MEL_OK && !access.publish_metadata(state, owner, output)) {
            diagnostic("channel closed during ChannelCommsTestRep registration", out, capacity, required);
            status = AMS_MEL_PROVIDER_FAILED;
        }
    } catch (...) {
        diagnostic(provider_entered ? "provider exception during ChannelCommsTestRep registration" :
                   "ChannelCommsTestRep metadata preparation failed", out, capacity, required);
        status = provider_entered ? AMS_MEL_PROVIDER_EXCEPTION : AMS_MEL_INTERNAL_ERROR;
    }
    if (status != AMS_MEL_OK && queue) queue->deactivate(true);
    channel.reset();
    if (!claim.finish()) {
        ams_mel_ir_channel_comms_metadata_close(output, nullptr, 0, nullptr);
        diagnostic("deferred channel cleanup failed during metadata registration", out, capacity, required);
        status = AMS_MEL_PROVIDER_FAILED;
    }
    return status;
}

namespace {
bool view_allocation_failpoint() noexcept
{
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
    const char *value = std::getenv("AMS_MEL_TEST_CHANNEL_VIEW_FAILURE");
    return value && std::strcmp(value, "allocation") == 0;
#else
    return false;
#endif
}

/* Conversion is allocation plus a weak adapter only; no provider call, no
 * family lock, no Session admission, and no lifetime change. */
template<typename Source>
ams_mel_status_t channel_from(const Source *source,
    ams_mel_common::CommonChannelAccess (*convert)(const Source *),
    ams_mel_ir_channel **output, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    diagnostic("", out, capacity, required);
    if (!source || !output || *output || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    try {
        if (view_allocation_failpoint()) throw std::bad_alloc{};
        *output = new ams_mel_ir_channel{convert(source)};
        return AMS_MEL_OK;
    } catch (...) {
        diagnostic("Channel view allocation failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
}
} // namespace

extern "C" ams_mel_status_t ams_mel_ir_channel_from_c2(
    const ams_mel_ir_c2 *source, ams_mel_ir_channel **out_channel, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    return channel_from(source, ams_mel_common::common_from_c2, out_channel, out, capacity, required);
}

extern "C" ams_mel_status_t ams_mel_ir_channel_from_stream(
    const ams_mel_ir_stream *source, ams_mel_ir_channel **out_channel, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    return channel_from(source, ams_mel_common::common_from_stream, out_channel, out, capacity, required);
}

extern "C" ams_mel_status_t ams_mel_ir_channel_from_health(
    const ams_mel_ir_health *source, ams_mel_ir_channel **out_channel, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    return channel_from(source, ams_mel_common::common_from_health, out_channel, out, capacity, required);
}

extern "C" ams_mel_status_t ams_mel_ir_channel_from_instrumentation(
    const ams_mel_ir_instrumentation *source, ams_mel_ir_channel **out_channel, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    return channel_from(source, ams_mel_common::common_from_instrumentation,
                        out_channel, out, capacity, required);
}

extern "C" ams_mel_status_t ams_mel_ir_channel_from_track(
    const ams_mel_ir_track *source, ams_mel_ir_channel **out_channel, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    return channel_from(source, ams_mel_common::common_from_track, out_channel, out, capacity, required);
}

/* IRMEL-ADA-016: weak conversion only; common request engines are unchanged. */
extern "C" ams_mel_status_t ams_mel_ir_channel_from_stacked(
    const ams_mel_ir_stacked *source, ams_mel_ir_channel **out_channel, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    return channel_from(source, ams_mel_common::common_from_stacked,
                        out_channel, out, capacity, required);
}

/* IRMEL-ADA-011: the same generic weak-view conversion; no Scheduling-specific
 * request engine exists. */
extern "C" ams_mel_status_t ams_mel_ir_channel_from_scheduling(
    const ams_mel_ir_scheduling *source, ams_mel_ir_channel **out_channel, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    return channel_from(source, ams_mel_common::common_from_scheduling,
                        out_channel, out, capacity, required);
}

/* Delegates directly to the one 032A Return engine: preallocation, weak lock,
 * Session CompletionPermit, family claim, provider send, shared worker. */
extern "C" ams_mel_status_t ams_mel_ir_channel_send_keepalive(
    const ams_mel_ir_channel *channel, ams_mel_ir_return_request **out_request,
    char *out, std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!channel) return AMS_MEL_INVALID_ARGUMENT;
    return ams_mel_common::submit_common_keepalive(channel->access, out_request,
                                                   out, capacity, required);
}

/* Delegates directly to the one 032A Comms engine. */
extern "C" ams_mel_status_t ams_mel_ir_channel_submit_comms_test(
    const ams_mel_ir_channel *channel,
    const ams_mel_ir_channel_comms_test_request_v1 *request,
    ams_mel_ir_channel_comms_request **out_request, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!channel) return AMS_MEL_INVALID_ARGUMENT;
    return ams_mel_common::submit_common_comms(channel->access, request, out_request,
                                               out, capacity, required);
}

/* Temporarily strong-locks the weak family state only for the duration of the
 * family's own typed capability policy; the snapshot is independent. */
extern "C" ams_mel_status_t ams_mel_ir_channel_get_capabilities(
    const ams_mel_ir_channel *channel, ams_mel_ir_channel_capability **out_capability,
    char *out, std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!channel || !out_capability || *out_capability || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    const auto state = channel->access.lock();
    if (!state) {
        diagnostic("common channel is no longer available", out, capacity, required);
        return AMS_MEL_PROVIDER_FAILED;
    }
    return channel->access.capability(state, out_capability, out, capacity, required);
}

/* Deletes only the weak wrapper: no typed Close, no cancellation, no
 * enable/disable/detach, and no provider call. */
extern "C" ams_mel_status_t ams_mel_ir_channel_close(
    ams_mel_ir_channel **channel, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!channel || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    delete std::exchange(*channel, nullptr);
    return AMS_MEL_OK;
}

#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
using namespace ams_mel_common;
extern "C" __attribute__((visibility("default"))) ams_mel_status_t
ams_mel_test_common_from_c2(const ams_mel_ir_c2 *owner,
    ams_mel_test_common_channel **output) noexcept
{
    if (!owner || !output || *output) return AMS_MEL_INVALID_ARGUMENT;
    try { *output = new ams_mel_test_common_channel{common_from_c2(owner)}; return AMS_MEL_OK; }
    catch (...) { return AMS_MEL_INTERNAL_ERROR; }
}
extern "C" __attribute__((visibility("default"))) ams_mel_status_t
ams_mel_test_common_from_stream(const ams_mel_ir_stream *owner,
    ams_mel_test_common_channel **output) noexcept
{
    if (!owner || !output || *output) return AMS_MEL_INVALID_ARGUMENT;
    try { *output = new ams_mel_test_common_channel{common_from_stream(owner)}; return AMS_MEL_OK; }
    catch (...) { return AMS_MEL_INTERNAL_ERROR; }
}
extern "C" __attribute__((visibility("default"))) ams_mel_status_t
ams_mel_test_common_from_health(const ams_mel_ir_health *owner,
    ams_mel_test_common_channel **output) noexcept
{
    if (!owner || !output || *output) return AMS_MEL_INVALID_ARGUMENT;
    try { *output = new ams_mel_test_common_channel{common_from_health(owner)}; return AMS_MEL_OK; }
    catch (...) { return AMS_MEL_INTERNAL_ERROR; }
}
extern "C" __attribute__((visibility("default"))) ams_mel_status_t
ams_mel_test_common_from_instrumentation(const ams_mel_ir_instrumentation *owner,
    ams_mel_test_common_channel **output) noexcept
{
    if (!owner || !output || *output) return AMS_MEL_INVALID_ARGUMENT;
    try { *output = new ams_mel_test_common_channel{common_from_instrumentation(owner)}; return AMS_MEL_OK; }
    catch (...) { return AMS_MEL_INTERNAL_ERROR; }
}
extern "C" __attribute__((visibility("default"))) ams_mel_status_t
ams_mel_test_common_from_track(const ams_mel_ir_track *owner,
    ams_mel_test_common_channel **output) noexcept
{
    if (!owner || !output || *output) return AMS_MEL_INVALID_ARGUMENT;
    try { *output = new ams_mel_test_common_channel{common_from_track(owner)}; return AMS_MEL_OK; }
    catch (...) { return AMS_MEL_INTERNAL_ERROR; }
}
extern "C" __attribute__((visibility("default"))) ams_mel_status_t
ams_mel_test_common_send_keepalive(const ams_mel_test_common_channel *owner,
    ams_mel_ir_return_request **request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    if (!owner) return AMS_MEL_INVALID_ARGUMENT;
    return submit_common_keepalive(owner->access, request, out, capacity, required);
}
extern "C" __attribute__((visibility("default"))) ams_mel_status_t
ams_mel_test_common_submit_comms_test(const ams_mel_test_common_channel *owner,
    const ams_mel_ir_channel_comms_test_request_v1 *command,
    ams_mel_ir_channel_comms_request **request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    if (!owner) return AMS_MEL_INVALID_ARGUMENT;
    return submit_common_comms(owner->access, command, request, out, capacity, required);
}
extern "C" __attribute__((visibility("default"))) void
ams_mel_test_common_close(ams_mel_test_common_channel **owner) noexcept
{ if (owner) { delete *owner; *owner = nullptr; } }
#endif

namespace ams_mel_common {
template<class Input>
void retain_enum_worker(const std::shared_ptr<Input>& input) noexcept
{
    static std::atomic<Input *> retained{};
    bool expected = false;
    if (!input->emergency_retained.compare_exchange_strong(
            expected, true, std::memory_order_acq_rel)) return;
    input->emergency_self = input;
    Input *head = retained.load(std::memory_order_relaxed);
    do { input->emergency_next = head; }
    while (!retained.compare_exchange_weak(
        head, input.get(), std::memory_order_release, std::memory_order_relaxed));
}

template<bool IsTrackList, class Completion, class Payload, class Map>
void complete_enum(const std::shared_ptr<Completion>& state,
                   mel::RequestFor<Payload>& future, Map map)
{
    CompletionKind kind = CompletionKind::ProviderException;
    decltype(state->result) result{};
    std::string message;
    try {
        auto outcome = [&] {
            if constexpr (IsTrackList) return AMS_MEL_PROBE_GET(TrackList, future.get());
            else return AMS_MEL_PROBE_GET(Return, future.get());
        }();
        if (outcome) {
            const auto& value = outcome.get();
            if (!value || value.use_count() == 0) {
                kind = CompletionKind::ProviderFailure;
                message = IsTrackList ? "provider returned null or unowned successful TrackListResponse" :
                                        "provider returned null or unowned successful Return result";
            } else if (!map(*value, result.value)) {
                kind = CompletionKind::ProviderFailure;
                message = IsTrackList ? "provider returned unknown TrackListResponse value" :
                                        "provider returned unknown IR Return value";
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
                message = IsTrackList || valid_utf8(description) ? description :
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
    if constexpr (IsTrackList) { AMS_MEL_PROBE_BOUNDARY(TrackList); }
    else { AMS_MEL_PROBE_BOUNDARY(Return); }
    const char *failure = state->claim.failure_message();
    if (!state->claim.finish()) {
        kind = CompletionKind::ProviderFailure;
        try { message = failure; }
        catch (...) { message.clear(); }
    }
    {
        std::lock_guard lock{state->mutex};
        state->kind = kind;
        state->result = result;
        state->message = std::move(message);
        if constexpr (IsTrackList) { AMS_MEL_PROBE_GRAPH_EMPTY(TrackList, state->claim.empty()); }
        else { AMS_MEL_PROBE_GRAPH_EMPTY(Return, state->claim.empty()); }
    }
    state->ready.notify_all();
}

template<bool IsTrackList, class Input, class Map>
void run_enum_worker(const std::shared_ptr<Input>& input, Map map) noexcept
{
    unsigned launch;
    while ((launch = input->launch_state.load(std::memory_order_acquire)) == 0U)
        input->launch_state.wait(0U, std::memory_order_acquire);
    if (launch == 2U) return; // pre-send abort; never inspect an invalid future
    try {
        if constexpr (IsTrackList) {
            AMS_MEL_PROBE_WORKER(TrackList);
            complete_enum<true>(input->completion, input->future, map);
            AMS_MEL_PROBE_RETURN(TrackList);
        } else {
            AMS_MEL_PROBE_WORKER(Return);
            complete_enum<false>(input->completion, input->future, map);
            AMS_MEL_PROBE_RETURN(Return);
        }
    } catch (...) {
        retain_enum_worker(input);
    }
}

void run_return_worker(const std::shared_ptr<ReturnWorkerInput>& input) noexcept
{ run_enum_worker<false>(input, map_return); }

void arm_comms_worker(const std::shared_ptr<CommsWorkerInput>& input) noexcept
{ input->emergency_self = input; }
void retain_comms_worker(const std::shared_ptr<CommsWorkerInput>& input) noexcept
{
    static std::atomic<CommsWorkerInput *> retained{};
    bool expected = false;
    if (!input->emergency_retained.compare_exchange_strong(
            expected, true, std::memory_order_acq_rel)) return;
    CommsWorkerInput *head = retained.load(std::memory_order_relaxed);
    do { input->emergency_next = head; }
    while (!retained.compare_exchange_weak(
        head, input.get(), std::memory_order_release, std::memory_order_relaxed));
}
void complete_comms(const std::shared_ptr<CommsCompletion>& state,
                    mel::RequestFor<irmel::ChannelCommsTestRep>& future)
{
    CompletionKind kind = CompletionKind::ProviderException;
    ams_mel_ir_channel_comms_test_result_v1 result{};
    std::string message;
    try {
        auto outcome = AMS_MEL_PROBE_GET(Comms, future.get());
        if (outcome) {
            const auto& value = outcome.get();
            if (!value) {
                kind = CompletionKind::ProviderFailure;
                message = "provider returned null successful CommsTest result";
            } else {
                result.command_id = value->getCommandID();
                result.request_id = value->getRequestID();
                result.error_code = AMS_MEL_ERROR_NONE;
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
    AMS_MEL_PROBE_BOUNDARY(Comms);
    const char *failure = state->claim.failure_message();
    if (!state->claim.finish()) {
        kind = CompletionKind::ProviderFailure;
        try { message = failure; } catch (...) { message.clear(); }
    }
    {
        std::lock_guard lock{state->mutex};
        state->kind = kind; state->result = result;
        state->message = std::move(message);
        AMS_MEL_PROBE_GRAPH_EMPTY(Comms, state->claim.empty());
    }
    state->ready.notify_all();
}
void run_comms_worker(const std::shared_ptr<CommsWorkerInput>& input) noexcept
{
    unsigned launch;
    while ((launch = input->launch_state.load(std::memory_order_acquire)) == 0U)
        input->launch_state.wait(0U, std::memory_order_acquire);
    if (launch == 2U) return; // pre-send abort; never inspect an invalid future
    AMS_MEL_PROBE_WORKER(Comms);
    try { complete_comms(input->completion, input->future); AMS_MEL_PROBE_RETURN(Comms); }
    catch (...) { arm_comms_worker(input); retain_comms_worker(input); }
}
} // namespace ams_mel_common

namespace {
void run_track_list_worker(const std::shared_ptr<TrackListWorkerInput>& input) noexcept
{ run_enum_worker<true>(input, map_track_list); }

template<class Request, class Result>
ams_mel_status_t wait_common(const Request *request, std::uint32_t timeout_ms,
    Result *result, char *out, std::size_t capacity, std::size_t *required,
    const char *wait_failure) noexcept
{
    diagnostic("", out, capacity, required);
    if (!request || !request->state || !result || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    try {
        auto& state = *request->state;
        std::unique_lock lock{state.mutex};
        if (state.kind == CompletionKind::Pending &&
            !state.ready.wait_for(lock, std::chrono::milliseconds{timeout_ms},
                [&] { return state.kind != CompletionKind::Pending; }))
            return AMS_MEL_TIMEOUT;
        *result = state.result;
        if (std::is_same_v<Result, ams_mel_ir_track_list_result_v1> && state.kind == CompletionKind::Rejected) {
            if (required) *required = state.message.size() + 1U;
            if (out && capacity) {
                const auto copied = std::min(state.message.size(), capacity - 1U);
                std::memcpy(out, state.message.data(), copied);
                out[copied] = '\0';
            }
        } else diagnostic(state.message, out, capacity, required);
        switch (state.kind) {
        case CompletionKind::Success: return AMS_MEL_OK;
        case CompletionKind::Rejected: return AMS_MEL_COMMAND_REJECTED;
        case CompletionKind::ProviderException: return AMS_MEL_PROVIDER_EXCEPTION;
        case CompletionKind::ProviderFailure: return AMS_MEL_PROVIDER_FAILED;
        case CompletionKind::InternalError: return AMS_MEL_INTERNAL_ERROR;
        case CompletionKind::Pending: return AMS_MEL_TIMEOUT;
        }
    } catch (...) { diagnostic(wait_failure, out, capacity, required); }
    return AMS_MEL_INTERNAL_ERROR;
}
} // namespace

extern "C" ams_mel_status_t ams_mel_ir_track_list_request_wait(
    const ams_mel_ir_track_list_request *request, std::uint32_t timeout_ms,
    ams_mel_ir_track_list_result_v1 *result, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    return wait_common(request, timeout_ms, result, out, capacity, required, "TrackListResponse wait failed");
}

extern "C" ams_mel_status_t ams_mel_ir_track_list_request_close(
    ams_mel_ir_track_list_request **request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!request || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    delete std::exchange(*request, nullptr);
    return AMS_MEL_OK;
}

extern "C" ams_mel_status_t ams_mel_ir_channel_comms_request_wait(
    const ams_mel_ir_channel_comms_request *request, std::uint32_t timeout_ms,
    ams_mel_ir_channel_comms_test_result_v1 *result, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    return wait_common(request, timeout_ms, result, out, capacity, required, "CommsTest request wait failed");
}

extern "C" ams_mel_status_t ams_mel_ir_channel_comms_request_close(
    ams_mel_ir_channel_comms_request **request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!request || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    try { delete std::exchange(*request, nullptr); return AMS_MEL_OK; }
    catch (...) { return AMS_MEL_INTERNAL_ERROR; }
}
extern "C" ams_mel_status_t ams_mel_ir_return_request_wait(
    const ams_mel_ir_return_request *request, std::uint32_t timeout_ms,
    ams_mel_ir_return_result_v1 *result, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    return wait_common(request, timeout_ms, result, out, capacity, required, "return request wait failed");
}

extern "C" ams_mel_status_t ams_mel_ir_return_request_close(
    ams_mel_ir_return_request **request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!request || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    try { delete std::exchange(*request, nullptr); return AMS_MEL_OK; }
    catch (...) { diagnostic("request close failed", out, capacity, required); return AMS_MEL_INTERNAL_ERROR; }
}
