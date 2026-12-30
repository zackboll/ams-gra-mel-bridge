#include "internal/shutdown.hpp"
#include "internal/ir_scan_param.hpp"
#include <ams_mel/abi.h>
#include "internal.hpp"
#include "internal/ir_channel.hpp"
#include "internal/ir_channel_return.hpp"
#include "internal/common_channel_requests.hpp"
#include "internal/channel_disable.hpp"
#include "internal/channel_buffer_registration.hpp"
#include "internal/completion_probe.hpp"
#include "internal/ir_camera_command.hpp"
#include "internal/ir_erase.hpp"
#include "internal/ir_c2_system_response.hpp"
#include "internal/ir_camera_protect.hpp"
#include "internal/ir_calibration_configuration.hpp"
#include "internal/ir_calibration_status.hpp"
#include "internal/ir_nuc.hpp"
#include "internal/ir_detach_observation.hpp"

#include <irmel/library/c2/C2Channel.h>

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
#include <future>
#include <memory>
#include <mutex>
#include <new>
#include <string>
#include <string_view>
#include <system_error>
#include <thread>
#include <utility>
#include <vector>

namespace {
using namespace ams::iface;
using ams_mel_common::CommonRequestClaim;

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
{
    return value.data ? valid_utf8({value.data, value.size}) : value.size == 0U;
}

std::string copy_view(const ams_mel_string_view_v1& value)
{ return value.size ? std::string{value.data, value.size} : std::string{}; }

mel::UCI_ID convert_id(const ams_mel_uci_id_v1& value)
{
    std::array<std::uint8_t, mel::UUID_SIZE> uuid{};
    std::copy(std::begin(value.uuid), std::end(value.uuid), uuid.begin());
    return {uuid, copy_view(value.descriptive_label)};
}

bool has_c2(const irmel::ChannelCapability& capability)
{
    const auto& types = capability.getChannelTypes();
    return std::find(types.begin(), types.end(), irmel::ChannelType::CommandAndControl) !=
           types.end();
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

bool map_mode(irmel::MFA_Mode mode, ams_mel_ir_mfa_mode_t& value) noexcept
{
    switch (mode) {
    case irmel::MFA_Mode::Unused: value = AMS_MEL_IR_MFA_MODE_UNUSED; return true;
    case irmel::MFA_Mode::TaskSched: value = AMS_MEL_IR_MFA_MODE_TASK_SCHED; return true;
    case irmel::MFA_Mode::ScanVolumeSched: value = AMS_MEL_IR_MFA_MODE_SCAN_VOLUME_SCHED; return true;
    case irmel::MFA_Mode::ScanBarSched: value = AMS_MEL_IR_MFA_MODE_SCAN_BAR_SCHED; return true;
    }
    return false;
}

bool convert_state(ams_mel_ir_mfa_state_t value, mel::MFA_State& state) noexcept
{
    if (value >= AMS_MEL_IR_MFA_STATE_MAX_EXCLUSIVE) return false;
    state = static_cast<mel::MFA_State>(value);
    return true;
}

bool convert_mode(ams_mel_ir_mfa_mode_t value, irmel::MFA_Mode& mode) noexcept
{
    if (value > AMS_MEL_IR_MFA_MODE_SCAN_BAR_SCHED) return false;
    mode = static_cast<irmel::MFA_Mode>(value);
    return true;
}

using ams_mel::internal::valid_scan;
using ams_mel::internal::convert_scan;

bool valid_span(const ams_mel_u32_span_v1& span) noexcept
{ return span.data != nullptr || span.size == 0U; }

bool valid_span(const ams_mel_string_view_span_v1& span) noexcept
{
    if (!span.data && span.size != 0U) return false;
    for (std::size_t index = 0; index < span.size; ++index)
        if (!valid_view(span.data[index])) return false;
    return true;
}

void increment(std::uint64_t& value) noexcept
{ if (value != UINT64_MAX) ++value; }

struct OwnedID { std::array<std::uint8_t, 16> uuid{}; std::string label; };
struct OwnedBitType { OwnedID id; std::uint32_t interface{}; std::vector<std::string> names; std::vector<OwnedID> components; std::int64_t duration{}; };
struct OwnedActive { OwnedID id; std::int64_t completion{}; double percent{}; };
struct OwnedItem { std::string name; std::uint32_t result{}; std::string reason; };
struct OwnedCompleted { OwnedID id; std::int64_t time{}; std::uint32_t result{}; std::string reason; std::vector<OwnedItem> items; };
struct OwnedFaultData { std::string key, value, format, units; };
struct OwnedAmbiguity { std::vector<OwnedID> tests, components; };
struct OwnedFault { OwnedID id; std::uint32_t severity{}, state{}; std::vector<OwnedFaultData> data; std::int64_t time{}; std::string code, description; std::vector<OwnedID> components; std::vector<OwnedAmbiguity> groups; };

struct EventData {
    ams_mel_ir_c2_metadata_event_v1 view{};
    std::string command_description;
    std::vector<OwnedBitType> bit_types;
    std::vector<OwnedActive> active;
    std::vector<OwnedCompleted> completed;
    std::vector<OwnedFault> faults;
    std::vector<ams_mel_bit_type_v1> bit_type_views;
    std::vector<std::vector<ams_mel_string_view_v1>> name_views;
    std::vector<std::vector<ams_mel_uci_id_v1>> bit_component_views;
    std::vector<ams_mel_active_bit_v1> active_views;
    std::vector<ams_mel_completed_bit_v1> completed_views;
    std::vector<std::vector<ams_mel_completed_bit_item_v1>> item_views;
    std::vector<ams_mel_fault_v1> fault_views;
    std::vector<std::vector<ams_mel_fault_data_v1>> fault_data_views;
    std::vector<std::vector<ams_mel_uci_id_v1>> fault_component_views;
    std::vector<std::vector<ams_mel_fault_ambiguity_group_v1>> group_views;
    std::vector<std::vector<std::vector<ams_mel_uci_id_v1>>> group_test_views, group_component_views;
};

ams_mel_string_view_v1 string_view(const std::string& value) noexcept
{ return {value.empty() ? nullptr : value.data(), value.size()}; }
ams_mel_uci_id_v1 id_view(const OwnedID& id) noexcept
{
    ams_mel_uci_id_v1 result{};
    std::copy(id.uuid.begin(), id.uuid.end(), result.uuid);
    result.descriptive_label = string_view(id.label);
    return result;
}
bool copy_id(const mel::UCI_ID& input, OwnedID& output)
{
    if (!valid_utf8(input.getDescriptiveLabel())) return false;
    output.uuid = input.getUUID(); output.label = input.getDescriptiveLabel(); return true;
}

bool valid_result(mel::BIT_Result value) noexcept
{ return static_cast<std::uint32_t>(value) < static_cast<std::uint32_t>(mel::BIT_Result::MaxExclusive); }

void build_views(EventData& event)
{
    if (event.view.kind == AMS_MEL_IR_C2_METADATA_CHANNEL_COMMS_TEST) return;
    if (event.view.kind == AMS_MEL_IR_C2_METADATA_COMMAND_STATUS) {
        event.view.command_status.reason_description = string_view(event.command_description);
        return;
    }
    if (event.view.kind == AMS_MEL_IR_C2_METADATA_BIT_CONFIGURATION) {
        event.bit_type_views.resize(event.bit_types.size());
        event.name_views.resize(event.bit_types.size()); event.bit_component_views.resize(event.bit_types.size());
        for (std::size_t i=0; i<event.bit_types.size(); ++i) {
            const auto& source=event.bit_types[i]; auto& names=event.name_views[i]; auto& ids=event.bit_component_views[i];
            for (const auto& value:source.names) names.push_back(string_view(value));
            for (const auto& value:source.components) ids.push_back(id_view(value));
            event.bit_type_views[i]={id_view(source.id), source.interface, {names.data(),names.size()}, {ids.data(),ids.size()}, source.duration};
        }
        event.view.bit_configuration.bit_types={event.bit_type_views.data(),event.bit_type_views.size()}; return;
    }
    event.active_views.resize(event.active.size());
    for (std::size_t i=0;i<event.active.size();++i) event.active_views[i]={id_view(event.active[i].id),event.active[i].completion,event.active[i].percent};
    event.completed_views.resize(event.completed.size()); event.item_views.resize(event.completed.size());
    for (std::size_t i=0;i<event.completed.size();++i) {
        auto& items=event.item_views[i]; for(const auto& item:event.completed[i].items) items.push_back({string_view(item.name),item.result,string_view(item.reason)});
        const auto& source=event.completed[i]; event.completed_views[i]={id_view(source.id),source.time,source.result,string_view(source.reason),{items.data(),items.size()}};
    }
    event.fault_views.resize(event.faults.size()); event.fault_data_views.resize(event.faults.size()); event.fault_component_views.resize(event.faults.size());
    event.group_views.resize(event.faults.size()); event.group_test_views.resize(event.faults.size()); event.group_component_views.resize(event.faults.size());
    for(std::size_t i=0;i<event.faults.size();++i){ const auto& source=event.faults[i]; auto& data=event.fault_data_views[i];
        for(const auto& value:source.data)data.push_back({string_view(value.key),string_view(value.value),string_view(value.format),string_view(value.units)});
        auto& components=event.fault_component_views[i]; for(const auto& value:source.components)components.push_back(id_view(value));
        event.group_test_views[i].resize(source.groups.size()); event.group_component_views[i].resize(source.groups.size()); auto& groups=event.group_views[i];
        for(std::size_t j=0;j<source.groups.size();++j){for(const auto& value:source.groups[j].tests)event.group_test_views[i][j].push_back(id_view(value)); for(const auto& value:source.groups[j].components)event.group_component_views[i][j].push_back(id_view(value)); groups.push_back({{event.group_test_views[i][j].data(),event.group_test_views[i][j].size()},{event.group_component_views[i][j].data(),event.group_component_views[i][j].size()}});}
        event.fault_views[i]={id_view(source.id),source.severity,source.state,{data.data(),data.size()},source.time,string_view(source.code),string_view(source.description),{components.data(),components.size()},{groups.data(),groups.size()}};
    }
    event.view.bit_status={{event.active_views.data(),event.active_views.size()},{event.completed_views.data(),event.completed_views.size()},{event.fault_views.data(),event.fault_views.size()}};
}

std::unique_ptr<EventData> copy_comms_test(const irmel::ChannelCommsTestRep *value)
{
    if (!value) return {};
    auto event = std::make_unique<EventData>();
    event->view.kind = AMS_MEL_IR_C2_METADATA_CHANNEL_COMMS_TEST;
    event->view.channel_comms_test = {value->getCommandID(), value->getRequestID()};
    return event;
}

enum class MetadataLifecycle { Active, Inactive, Stopped, Failed };
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
/* NATIVE-QA-005 test-facade observation: live C2 MetadataState objects and
 * states destroyed while a metadata Close lock scope was still active. */
std::atomic<std::size_t> live_metadata_states{};
std::atomic<std::size_t> metadata_states_destroyed_locked{};
std::atomic<std::size_t> metadata_conversion_attempts{};

/* Counts one fully constructed MetadataState, or throws first when
 * AMS_MEL_TEST_C2_METADATA_STATE_FAILURE=allocation|system-error is set, to
 * exercise MetadataState construction failure. */
bool admit_metadata_state()
{
    if (const char *failure = std::getenv("AMS_MEL_TEST_C2_METADATA_STATE_FAILURE")) {
        if (std::strcmp(failure, "allocation") == 0) throw std::bad_alloc{};
        if (std::strcmp(failure, "system-error") == 0)
            throw std::system_error{std::make_error_code(std::errc::resource_unavailable_try_again),
                                    "C2 metadata state construction failed"};
    }
    live_metadata_states.fetch_add(1U, std::memory_order_acq_rel);
    return true;
}

/* Test-only lifetime probe. It is the LAST MetadataState member, so it is
 * constructed only after every other member succeeded (a failed construction
 * never counts as live, and the exception propagates unchanged) and it is
 * destroyed first, while the rest of the state still exists. It never touches
 * the mutex. close_scopes is an ordinary atomic raised by MetadataCloseScope
 * only inside ams_mel_ir_c2_metadata_close's lock scope, so the destructor's
 * observation is defined and independent of the mutex implementation. */
struct MetadataLifetimeProbe {
    std::atomic<std::size_t> close_scopes{};
    bool admitted{admit_metadata_state()};
    MetadataLifetimeProbe() = default;
    ~MetadataLifetimeProbe()
    {
        if (close_scopes.load(std::memory_order_acquire) != 0U)
            metadata_states_destroyed_locked.fetch_add(1U, std::memory_order_acq_rel);
        live_metadata_states.fetch_sub(1U, std::memory_order_acq_rel);
    }
    MetadataLifetimeProbe(const MetadataLifetimeProbe&) = delete;
    MetadataLifetimeProbe& operator=(const MetadataLifetimeProbe&) = delete;
};

/* Marks an active metadata Close lock scope. Declared after the lock guard,
 * so it ends before the mutex is released. */
class MetadataCloseScope {
public:
    explicit MetadataCloseScope(MetadataLifetimeProbe& probe) noexcept : probe_(probe)
    { probe_.close_scopes.fetch_add(1U, std::memory_order_acq_rel); }
    ~MetadataCloseScope() { probe_.close_scopes.fetch_sub(1U, std::memory_order_acq_rel); }
    MetadataCloseScope(const MetadataCloseScope&) = delete;
    MetadataCloseScope& operator=(const MetadataCloseScope&) = delete;
private:
    MetadataLifetimeProbe& probe_;
};
#endif
struct MetadataState {
    std::mutex mutex; std::condition_variable ready, callbacks_done;
    std::deque<std::unique_ptr<EventData>> queue; std::size_t capacity{};
    ams_mel_ir_c2_metadata_counters_v1 counters{}; MetadataLifecycle lifecycle{MetadataLifecycle::Active};
    std::atomic<std::uint64_t> callbacks{};
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
    MetadataLifetimeProbe lifetime; /* must remain the last member */
#endif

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

struct CallbackGuard { std::shared_ptr<MetadataState> state; explicit CallbackGuard(std::shared_ptr<MetadataState> value) noexcept:state(std::move(value)){state->callbacks.fetch_add(1,std::memory_order_acq_rel);} ~CallbackGuard() noexcept {if(state->callbacks.fetch_sub(1,std::memory_order_acq_rel)==1)state->callbacks_done.notify_all();} };

#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
void metadata_callback_test_barrier()
{
    const char *base = std::getenv("AMS_MEL_TEST_METADATA_CALLBACK_BARRIER");
    if (!base) return;
    const std::string entered = std::string{base} + ".entered";
    const std::string release = std::string{base} + ".release";
    { std::ofstream marker{entered}; marker << "entered\n"; }
    /* The provider-side test waits at most five seconds to observe entry. Keep
     * this watchdog longer so equal deadlines cannot race under heavy load. */
    for (unsigned attempt = 0; attempt < 15000U; ++attempt) {
        if (std::ifstream{release}.good()) return;
        std::this_thread::sleep_for(std::chrono::milliseconds{1});
    }
    throw std::runtime_error("metadata callback test barrier timed out");
}
#endif

template<class Build> void metadata_callback(const std::shared_ptr<MetadataState>& state, Build build) noexcept
{
    try {
        CallbackGuard guard{state};
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
        metadata_callback_test_barrier();
#endif
        { std::lock_guard lock{state->mutex}; increment(state->counters.events_received); if(state->lifecycle!=MetadataLifecycle::Active)return; }
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
        metadata_conversion_attempts.fetch_add(1U, std::memory_order_relaxed);
#endif
        auto event=build();
        std::lock_guard lock{state->mutex}; if(state->lifecycle!=MetadataLifecycle::Active)return;
        if(!event){increment(state->counters.malformed_or_unsupported);return;}
        if(state->queue.size()>=state->capacity){increment(state->counters.events_dropped_queue_full);return;}
        state->queue.push_back(std::move(event)); state->ready.notify_one();
    } catch (...) { state->fail(); }
}

std::unique_ptr<EventData> copy_command_status(const irmel::CommandStatus *input)
{
    if(!input)return {};
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
    if (const char *value = std::getenv("AMS_MEL_TEST_METADATA_CALLBACK_FAILURE");
        value && std::strcmp(value, "command-allocation") == 0)
        throw std::bad_alloc{};
#endif
    const auto state=static_cast<std::uint32_t>(input->getState()), reason=static_cast<std::uint32_t>(input->getReasonID());
    if(state>AMS_MEL_IR_COMMAND_CANCELLED || reason>AMS_MEL_IR_CANNOT_COMPLY_ALIGNMENT_MANEUVER || !valid_utf8(input->getReasonDescription()))return {};
    auto event=std::make_unique<EventData>(); event->view.kind=AMS_MEL_IR_C2_METADATA_COMMAND_STATUS;
    event->view.command_status={input->getCommandID(),state,reason,{}}; event->command_description=input->getReasonDescription(); build_views(*event); return event;
}
std::unique_ptr<EventData> copy_bit_configuration(const mel::BIT_Configuration *input)
{
    if (!input) return {};
    auto event = std::make_unique<EventData>();
    event->view.kind = AMS_MEL_IR_C2_METADATA_BIT_CONFIGURATION;
    for(const auto& source:input->getBit()){
        const auto interface=static_cast<std::uint32_t>(source.getAcceptedInterface()); if(interface>=static_cast<std::uint32_t>(mel::BIT_ControlInterface::MaxExclusive))return {};
        OwnedBitType value; if(!copy_id(source.getBitID(),value.id))return {}; value.interface=interface; value.duration=source.getExpectedDuration().count();
        for(const auto& text:source.getBitItemName()){if(!valid_utf8(text))return {};value.names.push_back(text);} for(const auto& id:source.getSubsystemComponentID()){OwnedID copied;if(!copy_id(id,copied))return {};value.components.push_back(std::move(copied));} event->bit_types.push_back(std::move(value));
    } build_views(*event); return event;
}
std::unique_ptr<EventData> copy_bit_status(const mel::BIT_Status *input)
{
    if (!input) return {};
    auto event = std::make_unique<EventData>();
    event->view.kind = AMS_MEL_IR_C2_METADATA_BIT_STATUS;
    for(const auto& source:input->getActiveBITs()){OwnedActive value;if(!copy_id(source.getBitID(),value.id))return {};value.completion=source.getEstimatedCompletionTime().count();value.percent=source.getEstimatedPercentComplete();event->active.push_back(std::move(value));}
    for(const auto& source:input->getCompletedBITs()){if(!valid_result(source.getResult())||!valid_utf8(source.getFailReason()))return {};OwnedCompleted value;if(!copy_id(source.getBitID(),value.id))return {};value.time=source.getTimeTag().count();value.result=static_cast<std::uint32_t>(source.getResult());value.reason=source.getFailReason();for(const auto& item:source.getBitItem()){if(!valid_result(item.getResult())||!valid_utf8(item.getBitItemName())||!valid_utf8(item.getFailReason()))return {};value.items.push_back({item.getBitItemName(),static_cast<std::uint32_t>(item.getResult()),item.getFailReason()});}event->completed.push_back(std::move(value));}
    for(const auto& source:input->getFaults()){
        const auto severity=static_cast<std::uint32_t>(source.getSeverity()), state=static_cast<std::uint32_t>(source.getState()); if(severity>=static_cast<std::uint32_t>(mel::FaultSeverity::MaxExclusive)||state>=static_cast<std::uint32_t>(mel::FaultState::MaxExclusive)||!valid_utf8(source.getFaultCode())||!valid_utf8(source.getFaultDescription()))return {};
        OwnedFault value;if(!copy_id(source.getFaultID(),value.id))return {};value.severity=severity;value.state=state;value.time=source.getDetectionTime().count();value.code=source.getFaultCode();value.description=source.getFaultDescription();
        for(const auto& data:source.getFaultData()){if(!valid_utf8(data.getKey())||!valid_utf8(data.getValue())||!valid_utf8(data.getFormat())||!valid_utf8(data.getUnits()))return {};value.data.push_back({data.getKey(),data.getValue(),data.getFormat(),data.getUnits()});}
        for(const auto& id:source.getComponentID()){OwnedID copied;if(!copy_id(id,copied))return {};value.components.push_back(std::move(copied));}
        for(const auto& group:source.getAmbiguityGroup()){OwnedAmbiguity copied;for(const auto& id:group.getDiagnosticTestID()){OwnedID item;if(!copy_id(id,item))return {};copied.tests.push_back(std::move(item));}for(const auto& id:group.getComponentID()){OwnedID item;if(!copy_id(id,item))return {};copied.components.push_back(std::move(item));}value.groups.push_back(std::move(copied));}event->faults.push_back(std::move(value));
    } build_views(*event); return event;
}

enum class C2Lifecycle { Attached, Enabling, Enabled, Disabling, Failed, Closed };

struct ChannelState {
    ams_mel_common::BufferRegistrations application_buffers;
    std::mutex mutex;
    std::shared_ptr<SessionState> session;
    std::shared_ptr<irmel::Channel> channel;
    std::shared_ptr<irmel::C2Channel> c2;
    C2Lifecycle lifecycle{C2Lifecycle::Attached};
    bool enabled{};
    bool enable_attempted{};
    bool disable_failed{};
    std::size_t requests{};
    bool cleanup_started{};
    std::shared_ptr<ChannelState> emergency_self;
    ChannelState *emergency_next{};
    std::atomic<bool> emergency_retained{};
    std::shared_ptr<struct MetadataState> metadata;
    bool metadata_attempted{};
    bool comms_metadata_attempted{};
    /* IRMEL-ADA-004 opt-in @RequiredIfCameraProtect CameraProtectCmdResp owner,
     * independent of the base metadata owner above. Guarded by mutex. */
    std::shared_ptr<CameraProtectState> camera_protect;
    bool camera_protect_attempted{};
    std::shared_ptr<CalibrationConfigurationState> calibration_configuration;
    bool calibration_configuration_attempted{};
    /* IRMEL-ADA-006 opt-in CalibrationStatus owner, independent of every other
     * owner and of CalibrationStatusCmd requests. Guarded by mutex. */
    std::shared_ptr<CalibrationStatusState> calibration_status;
    bool calibration_status_attempted{};
    /* IRMEL-ADA-056B result cell of the one typed Close that deferred cleanup.
     * Values only; protected by mutex until the final claim takes it. */
    std::shared_ptr<void> deferred_detach;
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

/* Unchanged teardown order; `result` only observes it. `deferred` receives the
 * cell taken by an orphaned final claim so the wrapper can publish failures. */
bool cleanup_unrecorded(const std::shared_ptr<ChannelState>& state, bool retain_if_orphaned,
                        ams_mel_ir_detach_result_v1& result,
                        std::shared_ptr<void>& deferred)
{
    const auto publish = [&](std::uint32_t cleanup_state) {
        result.cleanup_state = cleanup_state;
        if (deferred) ams_mel::internal::publish_detach(deferred, result);
    };
    std::shared_ptr<irmel::Channel> channel;
    std::shared_ptr<MetadataState> metadata;
    std::shared_ptr<CameraProtectState> protect;
    std::shared_ptr<CalibrationConfigurationState> calibration;
    std::shared_ptr<CalibrationStatusState> calibration_status;
    bool disable = false;
    {
        std::lock_guard lock{state->mutex};
        if (state->cleanup_started || state->requests != 0U) {
            /* Not this attempt's teardown: never report it as a detach. */
            if (state->cleanup_started && state->channel) {
                result.detach_state = AMS_MEL_IR_DETACH_UNCERTAIN;
                result.cleanup_state = AMS_MEL_IR_DETACH_CLEANUP_UNCERTAIN;
            }
            return true;
        }
        if (retain_if_orphaned) deferred = std::move(state->deferred_detach);
        result.detach_state = AMS_MEL_IR_DETACH_NO_ATTEMPT;
        result.disable_failed = state->disable_failed;
        state->cleanup_started = true;
        channel = state->channel;
        metadata = state->metadata;
        protect = state->camera_protect;
        calibration = state->calibration_configuration;
        calibration_status = state->calibration_status;
        disable = state->enable_attempted;
    }
    if (metadata) {
        std::lock_guard lock{metadata->mutex};
        if (metadata->lifecycle == MetadataLifecycle::Active)
            metadata->lifecycle = MetadataLifecycle::Inactive;
    }
    if (protect) protect->deactivate();
    if (calibration) calibration->deactivate();
    if (calibration_status) calibration_status->deactivate();
    bool ok = !state->disable_failed;
    if (channel && disable) {
        try { if (channel->disable() != irmel::Return::Success) ok = false; }
        catch (...) { ok = false; }
    }
    state->disable_failed = !ok;
    result.disable_failed = !ok;
    bool detached = !channel;
    if (channel) {
        result.detach_state = AMS_MEL_IR_DETACH_IN_PROGRESS;
        publish(AMS_MEL_IR_DETACH_CLEANUP_PENDING);
        try {
            const auto returned = state->session->control->detachChannel(channel);
            result.detach_state = AMS_MEL_IR_DETACH_RETURNED;
            result.provider_return = static_cast<std::uint32_t>(returned);
            detached = returned == irmel::Return::Success;
        } catch (...) {
            result.detach_state = AMS_MEL_IR_DETACH_EXCEPTION;
            detached = false;
        }
        publish(AMS_MEL_IR_DETACH_CLEANUP_PENDING);
    }
    if (!detached) {
        if (metadata) {
            std::lock_guard lock{metadata->mutex};
            metadata->lifecycle = MetadataLifecycle::Failed;
            metadata->ready.notify_all();
        }
        if (protect) protect->fail();
        if (calibration) calibration->fail();
        if (calibration_status) calibration_status->fail();
        {
            std::lock_guard lock{state->mutex};
            state->cleanup_started = false;
        }
        if (retain_if_orphaned) retain_failed(state);
        publish(AMS_MEL_IR_DETACH_CLEANUP_RETAINED);
        return false;
    }
    {
        std::lock_guard lock{state->mutex};
        state->c2.reset();
        state->channel.reset();
        state->enabled = false;
        state->enable_attempted = false;
        state->lifecycle = C2Lifecycle::Closed;
    }
    channel.reset();
    if (metadata) {
        std::unique_lock lock{metadata->mutex};
        metadata->callbacks_done.wait(lock, [&]{ return metadata->callbacks.load(std::memory_order_acquire) == 0U; });
        if (metadata->lifecycle != MetadataLifecycle::Failed) metadata->lifecycle = MetadataLifecycle::Stopped;
        metadata->ready.notify_all();
    }
    /* Same boundary as the base metadata owner: wait for in-flight bridge
     * CameraProtectCmdResp callbacks after the provider channel is released. */
    if (protect) protect->drain_and_stop();
    if (calibration) calibration->drain_and_stop();
    if (calibration_status) calibration_status->drain_and_stop();
    publish(ok ? AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED : AMS_MEL_IR_DETACH_CLEANUP_FAILED);
    return ok;
}

/* `immediate` (nullable) records the synchronous typed Close attempt. An
 * orphaned final claim instead publishes to the deferred cell, if any, that
 * the typed Close handed over. Recording never changes the teardown path. */
bool cleanup(const std::shared_ptr<ChannelState>& state, bool retain_if_orphaned,
             ams_mel_ir_detach_result_v1 *immediate = nullptr)
{
    std::shared_ptr<void> deferred;
    auto recorded = ams_mel::internal::detach_pending;
    auto& result = immediate ? *immediate : recorded;
    try {
        return cleanup_unrecorded(state, retain_if_orphaned, result, deferred);
    } catch (...) {
        if (result.detach_state == AMS_MEL_IR_DETACH_PENDING ||
            result.detach_state == AMS_MEL_IR_DETACH_IN_PROGRESS)
            result.detach_state = AMS_MEL_IR_DETACH_UNCERTAIN;
        result.cleanup_state = AMS_MEL_IR_DETACH_CLEANUP_UNCERTAIN;
        if (deferred) {
            try { ams_mel::internal::publish_detach(deferred, result); } catch (...) {}
        }
        throw;
    }
}

/* An internal failure around the final claim's cleanup leaves the graph
 * retained. Report uncertainty to a still-unclaimed cell instead of leaving it
 * pending forever; never runs provider code. */
void abandon_deferred(const std::shared_ptr<ChannelState>& state) noexcept
{
    try {
        std::shared_ptr<void> deferred;
        std::uint32_t disable_failed = 0U;
        {
            std::lock_guard lock{state->mutex};
            deferred = std::move(state->deferred_detach);
            disable_failed = state->disable_failed ? 1U : 0U;
        }
        if (deferred)
            ams_mel::internal::publish_detach(deferred, {AMS_MEL_IR_DETACH_OWNER_CONSUMED,
                AMS_MEL_IR_DETACH_UNCERTAIN, 0U, AMS_MEL_IR_DETACH_CLEANUP_UNCERTAIN,
                disable_failed});
    } catch (...) {
        /* The cell keeps its last published value. */
    }
}

enum class CompletionKind { Pending, Success, Rejected, ProviderException, ProviderFailure, InternalError };

struct Completion {
    std::mutex mutex;
    std::condition_variable ready;
    CompletionKind kind{CompletionKind::Pending};
    ams_mel_ir_mode_result_v1 result{};
    std::string message;
    std::shared_ptr<ChannelState> channel;
};

struct WorkerInput {
    AMS_MEL_PROBE_OWNER(Mode)
    CompletionPermit admission;
    std::shared_ptr<Completion> completion;
    mel::RequestFor<irmel::MFA_Mode> future;
    std::shared_ptr<WorkerInput> emergency_self;
    WorkerInput *emergency_next{};
    std::atomic<bool> emergency_retained{};
    std::atomic<unsigned> launch_state{};
};

void arm_worker(const std::shared_ptr<WorkerInput>& input) noexcept
{
    input->emergency_self = input;
}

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

enum class SubmissionRequirement { Enabled, AttachedOrEnabled };

/* The lifecycle lock linearizes Close against submission. A successful claim
 * reserves physical lifetime before unlocking: later Close defers cleanup.
 * If Close wins first, no provider call is made. Never hold this lock across
 * provider code, including synchronous metadata callbacks. */
bool claim_c2_submission(const std::shared_ptr<ChannelState>& state,
                         SubmissionRequirement requirement,
                         std::shared_ptr<irmel::C2Channel>& channel)
{
    std::lock_guard lock{state->mutex};
    if (state->lifecycle != C2Lifecycle::Enabled &&
        !(requirement == SubmissionRequirement::AttachedOrEnabled &&
          state->lifecycle == C2Lifecycle::Attached)) return false;
    channel = state->c2;
    ++state->requests;
    return true;
}

bool finish_channel(const std::shared_ptr<ChannelState>& channel)
{
    bool close = false;
    {
        std::lock_guard lock{channel->mutex};
        if (channel->requests) --channel->requests;
        close = channel->requests == 0U && channel->lifecycle == C2Lifecycle::Closed;
    }
    return !close || cleanup(channel, true);
}

/* The erased finish function is the only C2-specific part of the shared claim. */
bool finish_c2_request(const std::shared_ptr<void>& erased) noexcept
{
    auto state = std::static_pointer_cast<ChannelState>(erased);
    try {
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
        if (const char *failure = std::getenv("AMS_MEL_TEST_C2_FINISH_FAILURE");
            failure && std::strcmp(failure, "exception") == 0)
            throw std::system_error{std::make_error_code(std::errc::resource_unavailable_try_again)};
#endif
        return finish_channel(state);
    } catch (...) {
        /* The claim already relinquished its owner. Never drop the graph when
         * cleanup cannot be proven, even if its mutex or another internal step
         * threw before the normal cleanup retention path could run. */
        retain_failed(state);
        abandon_deferred(state);
        return false;
    }
}

bool finish_c2_operation(const std::shared_ptr<ChannelState>& state) noexcept
{
    try { return finish_channel(state); }
    catch (...) { retain_failed(state); abandon_deferred(state); return false; }
}

void complete(const std::shared_ptr<Completion>& state,
              mel::RequestFor<irmel::MFA_Mode>& future)
{
    CompletionKind kind = CompletionKind::ProviderException;
    ams_mel_ir_mode_result_v1 result{};
    std::string message;
    try {
        auto outcome = AMS_MEL_PROBE_GET(Mode, future.get());
        if (outcome) {
            const auto& value = outcome.get();
            if (!value) {
                kind = CompletionKind::ProviderFailure;
                message = "provider returned null successful mode result";
            } else if (!map_mode(*value, result.mode)) {
                kind = CompletionKind::ProviderFailure;
                message = "provider returned unknown MFA mode";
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
    AMS_MEL_PROBE_BOUNDARY(Mode);
    auto channel = state->channel;
    bool cleanup_ok = false;
    try { cleanup_ok = finish_channel(channel); }
    catch (...) { abandon_deferred(channel); throw; }
    if (!cleanup_ok) {
        kind = CompletionKind::ProviderFailure;
        try { message = "deferred C2 cleanup failed"; }
        catch (...) { message.clear(); }
    }
    {
        std::lock_guard lock{state->mutex};
        state->kind = kind;
        state->result = result;
        state->message = std::move(message);
        state->channel.reset();
        AMS_MEL_PROBE_GRAPH(Mode, channel);
    }
    channel.reset();
    state->ready.notify_all();
}

void run_worker(const std::shared_ptr<WorkerInput>& input) noexcept
{
    while (input->launch_state.load(std::memory_order_acquire) == 0U)
        std::this_thread::yield();
    AMS_MEL_PROBE_WORKER(Mode);
    try {
        complete(input->completion, input->future); AMS_MEL_PROBE_RETURN(Mode);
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
    const char *value = std::getenv("AMS_MEL_TEST_C2_POST_SEND_FAILURE");
    if (value && std::strcmp(value, "allocation") == 0)
        return SubmitFailpoint::Allocation;
    if (value && std::strcmp(value, "worker-launch") == 0)
        return SubmitFailpoint::WorkerLaunch;
    return SubmitFailpoint::None;
}
#endif
} // namespace

struct ams_mel_ir_c2 { std::shared_ptr<ChannelState> state; };

namespace {
/* The one C2 capability policy, shared by the typed export and the common
 * Channel adapter: Attached or Enabled, provider call under the C2 mutex. */
ams_mel_status_t c2_capability(const std::shared_ptr<ChannelState>& state,
    ams_mel_ir_channel_capability **output, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    try {
        std::lock_guard lock{state->mutex};
        if (state->lifecycle != C2Lifecycle::Attached &&
            state->lifecycle != C2Lifecycle::Enabled) {
            diagnostic("C2 channel is not available", out, capacity, required);
            return AMS_MEL_PROVIDER_FAILED;
        }
        return ams_mel::internal::snapshot_capability(
            *state->c2, output, out, capacity, required);
    } catch (const std::bad_alloc&) {
        diagnostic("capability snapshot allocation failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    } catch (const std::exception& error) {
        const char *what = error.what();
        const std::string_view text = what ? std::string_view{what} : std::string_view{};
        diagnostic(!text.empty() && valid_utf8(text) ? text : "provider capability exception",
                   out, capacity, required);
        return AMS_MEL_PROVIDER_EXCEPTION;
    } catch (...) {
        diagnostic("unknown provider capability exception", out, capacity, required);
        return AMS_MEL_PROVIDER_EXCEPTION;
    }
}
} // namespace

namespace {
bool reconcile_application_buffer(ams_mel_ir_buffer& buffer) noexcept
{
    auto state = std::static_pointer_cast<ChannelState>(buffer.channel_owner);
    return ams_mel_common::reconcile_buffer(buffer, state->mutex,
        state->application_buffers, [] { return true; });
}
} // namespace

namespace ams_mel_common {
using namespace ams::iface;
template<bool EnabledOnly>
CommonChannelAccess c2_common_access(const ams_mel_ir_c2 *owner)
{
    return {owner->state,
        [](const std::shared_ptr<void>& erased) noexcept {
            return std::static_pointer_cast<ChannelState>(erased)->session->admission;
        },
        [](const std::shared_ptr<void>& erased, std::shared_ptr<irmel::Channel>& channel,
           CommonRequestClaim& claim) {
            const auto state = std::static_pointer_cast<ChannelState>(erased);
            std::lock_guard lock{state->mutex};
            if constexpr (EnabledOnly) {
                if (state->lifecycle != C2Lifecycle::Enabled) return false;
            }
            if ((state->lifecycle != C2Lifecycle::Attached &&
                 state->lifecycle != C2Lifecycle::Enabled) || !state->c2) return false;
            channel = state->c2;
            ++state->requests;
            claim = CommonRequestClaim{state, finish_c2_request, "deferred C2 cleanup failed"};
            return true;
        },
        [](const std::shared_ptr<void>& erased, ams_mel_ir_channel_capability **output,
           char *out, std::size_t capacity, std::size_t *required) noexcept {
            return c2_capability(std::static_pointer_cast<ChannelState>(erased),
                                 output, out, capacity, required);
        }, nullptr,
        [](const std::shared_ptr<void>& erased, ams_mel_ir_return_t *result,
           char *out, std::size_t capacity, std::size_t *required) noexcept {
            auto state = std::static_pointer_cast<ChannelState>(erased);
            const auto status = disable_attached(state, state->mutex, state->lifecycle,
                C2Lifecycle::Attached, C2Lifecycle::Enabled, C2Lifecycle::Disabling,
                C2Lifecycle::Failed, true, state->enable_attempted, state->disable_failed,
                state->requests, state->channel, finish_c2_operation, retain_failed, result, &state->application_buffers.operation);
            diagnostic(status == AMS_MEL_OK ? "" : "C2 Disable failed or unavailable",
                       out, capacity, required);
            return status;
        },
        [](const std::shared_ptr<void>& erased, ams_mel_ir_buffer& buffer,
           bool removing, ams_mel_ir_return_t *result) noexcept {
            auto state = std::static_pointer_cast<ChannelState>(erased);
            return buffer_registration(state, state->mutex, state->lifecycle,
                C2Lifecycle::Attached, true, state->application_buffers, state->channel,
                buffer, removing, result, reconcile_application_buffer, [] { return true; });
        }};
}
CommonChannelAccess common_from_c2(const ams_mel_ir_c2 *owner)
{ return c2_common_access<false>(owner); }
} // namespace ams_mel_common
struct ams_mel_ir_mode_request { std::shared_ptr<Completion> state; };
struct ams_mel_ir_c2_metadata {
    std::shared_ptr<MetadataState> state;
    std::weak_ptr<ChannelState> channel;
};
struct ams_mel_ir_c2_metadata_event { std::unique_ptr<EventData> data; };

#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
/* Test-owned state observation survives public wrapper Close. It deliberately
 * keeps the Session alive until operation 2; it owns no extra C2Channel. */
extern "C" __attribute__((visibility("default"))) int ams_mel_test_c2_submission(
    ams_mel_ir_c2 *c2, unsigned operation, void **token, std::size_t *requests) noexcept
{
    try {
        if (operation == 0U) {
            *token = new std::shared_ptr<ChannelState>{c2->state};
            return 1;
        }
        auto *owner = static_cast<std::shared_ptr<ChannelState> *>(*token);
        if (operation == 2U) { delete owner; *token = nullptr; return 1; }
        if (operation != 1U || !owner) return 0;
        std::unique_lock lock{(*owner)->mutex, std::try_to_lock};
        if (!lock.owns_lock()) return 0;
        *requests = (*owner)->requests;
        return 1;
    } catch (...) { return 0; }
}
#endif

#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
extern "C" __attribute__((visibility("default"))) int ams_mel_test_c2_requests(
    const ams_mel_ir_c2 *owner, std::size_t *requests) noexcept
{
    try {
        if (!owner || !requests) return 0;
        std::lock_guard lock{owner->state->mutex};
        *requests = owner->state->requests;
        return 1;
    } catch (...) { return 0; }
}

extern "C" __attribute__((visibility("default"))) int ams_mel_test_c2_metadata_states(
    std::size_t *live, std::size_t *destroyed_locked) noexcept
{
    if (!live || !destroyed_locked) return 0;
    *live = live_metadata_states.load(std::memory_order_acquire);
    *destroyed_locked = metadata_states_destroyed_locked.load(std::memory_order_acquire);
    return 1;
}
extern "C" __attribute__((visibility("default"))) std::size_t
ams_mel_test_c2_metadata_conversions() noexcept
{
    return metadata_conversion_attempts.load(std::memory_order_relaxed);
}
#endif

namespace {
ams_mel_status_t submit_mode_command(
    ams_mel_ir_c2 *c2, irmel::ModeCmd command,
    ams_mel_ir_mode_request **out_request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const auto state = c2->state;
    std::shared_ptr<Completion> completion;
    std::shared_ptr<WorkerInput> input;
    std::unique_ptr<ams_mel_ir_mode_request> owner;
    try {
        completion = std::make_shared<Completion>();
        completion->channel = state;
        input = std::make_shared<WorkerInput>();
        input->completion = completion;
        owner = std::make_unique<ams_mel_ir_mode_request>();
        owner->state = completion;
    } catch (...) {
        diagnostic("allocation failed before provider send", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
    std::shared_ptr<irmel::C2Channel> channel;
    try {
        if (!acquire_completion_permit(state->session->admission, input->admission)) {
            diagnostic("async request limit reached", out, capacity, required);
            return AMS_MEL_RESOURCE_EXHAUSTED;
        }
        if (!claim_c2_submission(state, SubmissionRequirement::Enabled, channel)) {
            diagnostic("C2 channel is not enabled", out, capacity, required);
            return AMS_MEL_PROVIDER_FAILED;
        }
    } catch (...) {
        diagnostic("C2 submission lock failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
    try {
        try {
            input->future = channel->send(std::move(command));
            arm_worker(input);
        } catch (const std::exception& error) {
            channel.reset();
            (void)finish_channel(state);
            const char *what = error.what();
            const std::string_view text = what ? std::string_view{what} : std::string_view{};
            diagnostic(!text.empty() && valid_utf8(text) ? text : "provider send exception", out, capacity, required);
            return AMS_MEL_PROVIDER_EXCEPTION;
        } catch (...) {
            channel.reset();
            (void)finish_channel(state);
            diagnostic("unknown provider send exception", out, capacity, required);
            return AMS_MEL_PROVIDER_EXCEPTION;
        }
        /* Only the accounted graph may own the channel when cleanup runs. */
        channel.reset();
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
        const SubmitFailpoint failpoint = submit_failpoint();
        if (failpoint == SubmitFailpoint::Allocation) throw std::bad_alloc{};
        if (failpoint == SubmitFailpoint::WorkerLaunch)
            throw std::system_error{std::make_error_code(std::errc::resource_unavailable_try_again)};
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

template<typename Send>
ams_mel_status_t submit_return_operation(
    ams_mel_ir_c2 *c2, Send send, bool require_enabled,
    ams_mel_ir_return_request **out_request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const auto access = require_enabled ? ams_mel_common::c2_common_access<true>(c2) :
        ams_mel_common::common_from_c2(c2);
    return ams_mel_common::submit_return(access,
        [](irmel::Channel& channel, const void *context) {
            return (*static_cast<Send *>(const_cast<void *>(context)))(
                dynamic_cast<irmel::C2Channel&>(channel));
        }, &send, out_request, out, capacity, required);
}

template<typename Command>
ams_mel_status_t submit_return_command(
    ams_mel_ir_c2 *c2, Command command,
    ams_mel_ir_return_request **out_request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    return submit_return_operation(c2,
        [command = std::move(command)](irmel::C2Channel& channel) mutable {
            return channel.send(std::move(command));
        }, true, out_request, out, capacity, required);
}

ams_mel_status_t submit_comms_operation(
    ams_mel_ir_c2 *c2, irmel::ChannelCommsTestReq command,
    ams_mel_ir_channel_comms_request **out_request, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel_ir_channel_comms_test_request_v1 input{
        command.getCommandID(), command.getChannelID(), command.getRequestID()};
    return ams_mel_common::submit_common_comms(ams_mel_common::common_from_c2(c2),
        &input, out_request, out, capacity, required);
}
} // namespace

extern "C" ams_mel_status_t ams_mel_ir_c2_open(
    const ams_mel_session *session, const ams_mel_ir_c2_config_v1 *config,
    ams_mel_ir_c2 **out_c2, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!session || !session->state || !config || !out_c2 || *out_c2 ||
        (!out && capacity) ||
        config->channel_type != AMS_MEL_IR_CHANNEL_COMMAND_AND_CONTROL ||
        !valid_view(config->channel_id.descriptive_label) ||
        !valid_view(config->platform_id.descriptive_label) ||
        !valid_view(config->sensor_location.key) ||
        !valid_view(config->sensor_location.system_name)) {
        diagnostic("invalid C2 configuration", out, capacity, required);
        return AMS_MEL_INVALID_ARGUMENT;
    }
    std::shared_ptr<ChannelState> state;
    try {
        bool advertised = false;
        for (const auto& capability : session->state->control->getCapabilities())
            if (has_c2(capability)) { advertised = true; break; }
        if (!advertised) {
            diagnostic("provider does not advertise CommandAndControl", out, capacity, required);
            return AMS_MEL_INITIALIZATION_FAILED;
        }
        state = std::make_shared<ChannelState>();
        state->session = session->state;
        mel::ForeignKey key{copy_view(config->sensor_location.key),
                            copy_view(config->sensor_location.system_name)};
        mel::ComponentLocation location{config->sensor_location.offset_x_m,
            config->sensor_location.offset_y_m, config->sensor_location.offset_z_m,
            key};
        irmel::Config upstream{convert_id(config->channel_id),
            irmel::ChannelType::CommandAndControl, convert_id(config->platform_id),
            std::move(location), {}, false, false};
        state->channel = state->session->control->attachChannel(upstream);
        if (!state->channel) {
            diagnostic("attachChannel returned null", out, capacity, required);
            return AMS_MEL_FACTORY_FAILED;
        }
        state->c2 = std::dynamic_pointer_cast<irmel::C2Channel>(state->channel);
        bool compatible = state->c2 && has_c2(state->channel->getCapabilities());
        if (!compatible) {
            bool detached = false;
            try { detached = state->session->control->detachChannel(state->channel) == irmel::Return::Success; }
            catch (...) {}
            if (!detached) retain_failed(state);
            diagnostic(detached ? "attached channel is not compatible C2" :
                       "incompatible C2 channel and detach failed", out, capacity, required);
            return detached ? AMS_MEL_INITIALIZATION_FAILED : AMS_MEL_PROVIDER_FAILED;
        }
        auto owner = std::make_unique<ams_mel_ir_c2>();
        owner->state = std::move(state);
        *out_c2 = owner.release();
        return AMS_MEL_OK;
    } catch (const std::bad_alloc&) {
        if (state && state->channel) {
            bool detached = false;
            try { detached = state->session->control->detachChannel(state->channel) == irmel::Return::Success; }
            catch (...) {}
            if (!detached) retain_failed(state);
        }
        diagnostic("allocation failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    } catch (...) {
        if (state && state->channel) {
            bool detached = false;
            try { detached = state->session->control->detachChannel(state->channel) == irmel::Return::Success; }
            catch (...) {}
            if (!detached) {
                retain_failed(state);
                diagnostic("C2 open exception and detach failed", out, capacity, required);
                return AMS_MEL_PROVIDER_FAILED;
            }
        }
        diagnostic("provider exception during C2 open", out, capacity, required);
        return AMS_MEL_PROVIDER_EXCEPTION;
    }
}

extern "C" ams_mel_status_t ams_mel_ir_c2_enable(
    ams_mel_ir_c2 *c2, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!c2 || !c2->state || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    auto state = c2->state;
    try {
        std::shared_ptr<irmel::Channel> channel;
        {
            std::lock_guard lock{state->mutex};
            if (state->application_buffers.operation || state->application_buffers.uncertain)
                return AMS_MEL_PROVIDER_FAILED;
            if (state->lifecycle == C2Lifecycle::Enabled) return AMS_MEL_OK;
            if (state->lifecycle != C2Lifecycle::Attached) return AMS_MEL_PROVIDER_FAILED;
            state->enable_attempted = true;
            state->lifecycle = C2Lifecycle::Enabling;
            ++state->requests;
            channel = state->channel;
        }
        ams_mel_status_t status = AMS_MEL_OK;
        auto returned = irmel::Return::Success;
        try {
            returned = channel->enable();
            if (returned != irmel::Return::Success) status = AMS_MEL_PROVIDER_FAILED;
        } catch (...) { status = AMS_MEL_PROVIDER_EXCEPTION; }
        {
            std::lock_guard lock{state->mutex};
            if (state->lifecycle == C2Lifecycle::Enabling) {
                state->lifecycle = status == AMS_MEL_OK ? C2Lifecycle::Enabled : C2Lifecycle::Failed;
                state->enabled = status == AMS_MEL_OK;
            }
        }
        channel.reset();
        if (!finish_c2_operation(state) && status == AMS_MEL_OK) status = AMS_MEL_PROVIDER_FAILED;
        if (returned != irmel::Return::Success)
            ams_mel::internal::write_ir_channel_return("C2 enable failed; provider Return: ",
                                                      returned, out, capacity, required);
        else
            diagnostic(status == AMS_MEL_OK ? "" : "C2 enable failed", out, capacity, required);
        return status;
    } catch (...) {
        retain_failed(state);
        diagnostic("C2 enable lifecycle failure; graph retained", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
}

extern "C" ams_mel_status_t ams_mel_ir_c2_submit_operate(
    ams_mel_ir_c2 *c2, std::uint32_t command_id,
    ams_mel_ir_mode_request **out_request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!c2 || !c2->state || !out_request || *out_request || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    irmel::ModeCmd command;
    command.setCommandID(command_id);
    command.setState(mel::MFA_State::Operate);
    command.setMode(irmel::MFA_Mode::TaskSched);
    return submit_mode_command(c2, std::move(command), out_request, out, capacity, required);
}

extern "C" ams_mel_status_t ams_mel_ir_c2_submit_mode(
    ams_mel_ir_c2 *c2, const ams_mel_ir_mode_command_v1 *input,
    ams_mel_ir_mode_request **out_request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    mel::MFA_State state{};
    irmel::MFA_Mode mode{};
    if (!c2 || !c2->state || !input || !out_request || *out_request ||
        (!out && capacity) || !convert_state(input->state, state) ||
        !convert_mode(input->mode, mode) || !valid_scan(input->scan_parameters)) {
        diagnostic("invalid ModeCmd input", out, capacity, required);
        return AMS_MEL_INVALID_ARGUMENT;
    }
    try {
        irmel::ModeCmd command;
        command.setCommandID(input->command_id);
        command.setState(state);
        command.setMode(mode);
        command.setScanParameters(convert_scan(input->scan_parameters));
        return submit_mode_command(c2, std::move(command), out_request, out, capacity, required);
    } catch (...) {
        diagnostic("ModeCmd preparation failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
}

/* IRMEL-ADA-003: C2Channel::send(CameraCommand) through the shared camera
 * completion engine. Same lifecycle rule as ModeCmd (Enabled only), the same
 * lock-linearized claim and the same erased deferred-cleanup finish as the
 * other C2 requests; provider send runs unlocked. */
namespace {
const ams_mel_camera::CameraFamily c2_camera_family{
    [](const void *context) noexcept {
        return static_cast<const ams_mel_ir_c2 *>(context)->state->session->admission;
    },
    [](const void *context, std::shared_ptr<void>& channel, CommonRequestClaim& claim) {
        const auto& state = static_cast<const ams_mel_ir_c2 *>(context)->state;
        std::shared_ptr<irmel::C2Channel> c2;
        if (!claim_c2_submission(state, SubmissionRequirement::Enabled, c2)) return false;
        claim = CommonRequestClaim{state, finish_c2_request, "deferred C2 cleanup failed"};
        channel = std::move(c2);
        return true;
    },
    [](const std::shared_ptr<void>& channel, irmel::CameraCommand command) {
        /* C2Channel::send(CameraCommand); never routed through Image. */
        return std::static_pointer_cast<irmel::C2Channel>(channel)->send(std::move(command));
    },
    "C2 channel is not enabled"};
} // namespace

extern "C" ams_mel_status_t ams_mel_ir_c2_submit_camera_command(
    ams_mel_ir_c2 *c2, const ams_mel_ir_camera_command_v1 *command,
    ams_mel_ir_camera_command_request **out_request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!c2 || !c2->state) {
        diagnostic("invalid CameraCommand input", out, capacity, required);
        return AMS_MEL_INVALID_ARGUMENT;
    }
    return ams_mel_camera::submit(c2_camera_family, c2, command, out_request, out, capacity,
                                  required);
}

/* IRMEL-ADA-004: C2Channel::send(CameraProtectCmd). Same Enabled lifecycle
 * rule, lock-linearized claim and erased deferred-cleanup finish as the other
 * C2 requests; provider send runs unlocked. */
namespace {
const ams_mel_camera_protect::Family c2_camera_protect_family{
    [](const void *context) noexcept {
        return static_cast<const ams_mel_ir_c2 *>(context)->state->session->admission;
    },
    [](const void *context, std::shared_ptr<void>& channel, CommonRequestClaim& claim) {
        const auto& state = static_cast<const ams_mel_ir_c2 *>(context)->state;
        std::shared_ptr<irmel::C2Channel> c2;
        if (!claim_c2_submission(state, SubmissionRequirement::Enabled, c2)) return false;
        claim = CommonRequestClaim{state, finish_c2_request, "deferred C2 cleanup failed"};
        channel = std::move(c2);
        return true;
    },
    [](const std::shared_ptr<void>& channel, irmel::CameraProtectCmd command) {
        return std::static_pointer_cast<irmel::C2Channel>(channel)->send(std::move(command));
    },
    "C2 channel is not enabled"};
} // namespace

extern "C" ams_mel_status_t ams_mel_ir_c2_submit_camera_protect(
    ams_mel_ir_c2 *c2, const ams_mel_ir_camera_protect_command_v1 *command,
    ams_mel_ir_camera_protect_request **out_request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!c2 || !c2->state) {
        diagnostic("invalid CameraProtectCmd input", out, capacity, required);
        return AMS_MEL_INVALID_ARGUMENT;
    }
    return ams_mel_camera_protect::submit(c2_camera_protect_family, c2, command, out_request,
                                          out, capacity, required);
}

/* IRMEL-ADA-007: C2Channel::send(EraseCommand). Same Enabled lifecycle
 * rule, lock-linearized claim and erased deferred-cleanup finish as the other
 * C2 requests; provider send runs unlocked. */
namespace {
const ams_mel_erase::Family c2_erase_family{
    [](const void *context) noexcept {
        return static_cast<const ams_mel_ir_c2 *>(context)->state->session->admission;
    },
    [](const void *context, std::shared_ptr<void>& channel, CommonRequestClaim& claim) {
        const auto& state = static_cast<const ams_mel_ir_c2 *>(context)->state;
        std::shared_ptr<irmel::C2Channel> c2;
        if (!claim_c2_submission(state, SubmissionRequirement::Enabled, c2)) return false;
        claim = CommonRequestClaim{state, finish_c2_request, "deferred C2 cleanup failed"};
        channel = std::move(c2);
        return true;
    },
    [](const std::shared_ptr<void>& channel, irmel::EraseCommand command) {
        return std::static_pointer_cast<irmel::C2Channel>(channel)->send(std::move(command));
    },
    "C2 channel is not enabled"};
} // namespace

extern "C" ams_mel_status_t ams_mel_ir_c2_submit_erase(
    ams_mel_ir_c2 *c2, const ams_mel_ir_erase_command_v1 *command,
    ams_mel_ir_erase_request **out_request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!c2 || !c2->state) {
        diagnostic("invalid EraseCommand input", out, capacity, required);
        return AMS_MEL_INVALID_ARGUMENT;
    }
    return ams_mel_erase::submit(c2_erase_family, c2, command, out_request,
                                 out, capacity, required);
}

/* IRMEL-ADA-008: C2Channel::send(SystemTrackDataResponse). Same Enabled
 * lifecycle rule, lock-linearized claim_c2_submission and erased
 * finish_c2_request as the other C2 requests; provider send runs unlocked.
 * This is the C2 overload only: no Track handle, TrackState or Track request
 * count is reachable from here. */
namespace {
const ams_mel_c2_system_response::Family c2_system_response_family{
    [](const void *context) noexcept {
        return static_cast<const ams_mel_ir_c2 *>(context)->state->session->admission;
    },
    [](const void *context, std::shared_ptr<void>& channel, CommonRequestClaim& claim) {
        const auto& state = static_cast<const ams_mel_ir_c2 *>(context)->state;
        std::shared_ptr<irmel::C2Channel> c2;
        if (!claim_c2_submission(state, SubmissionRequirement::Enabled, c2)) return false;
        claim = CommonRequestClaim{state, finish_c2_request, "deferred C2 cleanup failed"};
        channel = std::move(c2);
        return true;
    },
    [](const std::shared_ptr<void>& channel, irmel::SystemTrackDataResponse response) {
        return std::static_pointer_cast<irmel::C2Channel>(channel)->send(std::move(response));
    },
    "C2 channel is not enabled"};
} // namespace

extern "C" ams_mel_status_t ams_mel_ir_c2_submit_system_track_data_response(
    ams_mel_ir_c2 *c2, const ams_mel_ir_system_track_data_response_v1 *response,
    ams_mel_ir_c2_system_response_request **out_request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!c2 || !c2->state) {
        diagnostic("invalid SystemTrackDataResponse input", out, capacity, required);
        return AMS_MEL_INVALID_ARGUMENT;
    }
    return ams_mel_c2_system_response::submit(c2_system_response_family, c2, response,
                                              out_request, out, capacity, required);
}

/* IRMEL-ADA-004: opt-in C2 CameraProtectCmdResp registration, independent of
 * ams_mel_ir_c2_metadata_open. The one-shot attempt and the state publication
 * happen under the C2 lock; registration itself runs with no bridge lock
 * held, so synchronous delivery during registration cannot deadlock. */
extern "C" ams_mel_status_t ams_mel_ir_c2_camera_protect_open(
    ams_mel_ir_c2 *c2, std::size_t queue_capacity,
    ams_mel_ir_camera_protect_metadata **output, ams_mel_ir_return_t *registration,
    char *out, std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!c2 || !c2->state || !queue_capacity || !output || *output || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    std::shared_ptr<CameraProtectState> state;
    std::function<void(irmel::Channel&, const irmel::CameraProtectCmdResp *const)> callback;
    std::unique_ptr<ams_mel_ir_camera_protect_metadata> owner;
    try {
        state = std::make_shared<CameraProtectState>();
        state->capacity = queue_capacity;
        callback = [state](irmel::Channel&, const irmel::CameraProtectCmdResp *const value) noexcept {
            state->receive(value);
        };
        owner = std::make_unique<ams_mel_ir_camera_protect_metadata>();
        owner->state = state;
    } catch (...) {
        diagnostic("CameraProtectCmdResp metadata allocation failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
    std::shared_ptr<irmel::C2Channel> channel;
    try {
        std::lock_guard lock{c2->state->mutex};
        if ((c2->state->lifecycle != C2Lifecycle::Attached &&
             c2->state->lifecycle != C2Lifecycle::Enabled) ||
            c2->state->camera_protect_attempted || !c2->state->c2) {
            diagnostic("C2 channel is not eligible or CameraProtectCmdResp was already attempted",
                       out, capacity, required);
            return AMS_MEL_INVALID_ARGUMENT;
        }
        c2->state->camera_protect_attempted = true;
        c2->state->camera_protect = state;
        channel = c2->state->c2;
    } catch (...) {
        diagnostic("C2 CameraProtectCmdResp lock failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
    irmel::Return result{};
    try {
        result = channel->registerMetadataCallback(std::move(callback));
    } catch (...) {
        state->deactivate();
        diagnostic("provider exception during CameraProtectCmdResp registration", out, capacity,
                   required);
        return AMS_MEL_PROVIDER_EXCEPTION;
    }
    channel.reset();
    ams_mel_ir_return_t mapped = AMS_MEL_IR_RETURN_FAIL;
    const bool known = ams_mel::internal::nuc_map_return(result, mapped);
    if (known && registration) *registration = mapped;
    if (!known || mapped != AMS_MEL_IR_RETURN_SUCCESS) {
        state->deactivate();
        diagnostic(known && mapped == AMS_MEL_IR_RETURN_NOT_SUPPORTED ?
                       "provider does not support camera self-protection CameraProtectCmdResp" :
                       "CameraProtectCmdResp callback registration failed",
                   out, capacity, required);
        return AMS_MEL_PROVIDER_FAILED;
    }
    *output = owner.release();
    return AMS_MEL_OK;
}

/* IRMEL-ADA-005: C2Channel::send(CalibrationConfigurationCmd). Same Enabled lifecycle
 * rule, lock-linearized claim and erased deferred-cleanup finish as the other
 * C2 requests; provider send runs unlocked. */
namespace {
const ams_mel_calibration_configuration::Family c2_calibration_configuration_family{
    [](const void *context) noexcept {
        return static_cast<const ams_mel_ir_c2 *>(context)->state->session->admission;
    },
    [](const void *context, std::shared_ptr<void>& channel, CommonRequestClaim& claim) {
        const auto& state = static_cast<const ams_mel_ir_c2 *>(context)->state;
        std::shared_ptr<irmel::C2Channel> c2;
        if (!claim_c2_submission(state, SubmissionRequirement::Enabled, c2)) return false;
        claim = CommonRequestClaim{state, finish_c2_request, "deferred C2 cleanup failed"};
        channel = std::move(c2);
        return true;
    },
    [](const std::shared_ptr<void>& channel, irmel::CalibrationConfigurationCmd command) {
        return std::static_pointer_cast<irmel::C2Channel>(channel)->send(std::move(command));
    },
    "C2 channel is not enabled"};
} // namespace

extern "C" ams_mel_status_t ams_mel_ir_c2_submit_calibration_configuration(
    ams_mel_ir_c2 *c2, const ams_mel_ir_calibration_configuration_command_v1 *command,
    ams_mel_ir_calibration_configuration_request **out_request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!c2 || !c2->state) {
        diagnostic("invalid CalibrationConfigurationCmd input", out, capacity, required);
        return AMS_MEL_INVALID_ARGUMENT;
    }
    return ams_mel_calibration_configuration::submit(c2_calibration_configuration_family, c2, command, out_request,
                                          out, capacity, required);
}

/* IRMEL-ADA-005: opt-in C2 CalibrationConfiguration registration, independent of
 * ams_mel_ir_c2_metadata_open. The one-shot attempt and the state publication
 * happen under the C2 lock; registration itself runs with no bridge lock
 * held, so synchronous delivery during registration cannot deadlock. */
extern "C" ams_mel_status_t ams_mel_ir_c2_calibration_configuration_open(
    ams_mel_ir_c2 *c2, std::size_t queue_capacity,
    ams_mel_ir_calibration_configuration_metadata **output, ams_mel_ir_return_t *registration,
    char *out, std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!c2 || !c2->state || !queue_capacity || !output || *output || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    std::shared_ptr<CalibrationConfigurationState> state;
    std::function<void(irmel::Channel&, const mel::CalibrationConfiguration *const)> callback;
    std::unique_ptr<ams_mel_ir_calibration_configuration_metadata> owner;
    try {
        state = std::make_shared<CalibrationConfigurationState>();
        state->capacity = queue_capacity;
        callback = [state](irmel::Channel&, const mel::CalibrationConfiguration *const value) noexcept {
            state->receive(value);
        };
        owner = std::make_unique<ams_mel_ir_calibration_configuration_metadata>();
        owner->state = state;
    } catch (...) {
        diagnostic("CalibrationConfiguration metadata allocation failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
    std::shared_ptr<irmel::C2Channel> channel;
    try {
        std::lock_guard lock{c2->state->mutex};
        if ((c2->state->lifecycle != C2Lifecycle::Attached &&
             c2->state->lifecycle != C2Lifecycle::Enabled) ||
            c2->state->calibration_configuration_attempted || !c2->state->c2) {
            diagnostic("C2 channel is not eligible or CalibrationConfiguration was already attempted",
                       out, capacity, required);
            return AMS_MEL_INVALID_ARGUMENT;
        }
        c2->state->calibration_configuration_attempted = true;
        c2->state->calibration_configuration = state;
        channel = c2->state->c2;
    } catch (...) {
        diagnostic("C2 CalibrationConfiguration lock failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
    irmel::Return result{};
    try {
        result = channel->registerMetadataCallback(std::move(callback));
    } catch (...) {
        state->deactivate();
        diagnostic("provider exception during CalibrationConfiguration registration", out, capacity,
                   required);
        return AMS_MEL_PROVIDER_EXCEPTION;
    }
    channel.reset();
    ams_mel_ir_return_t mapped = AMS_MEL_IR_RETURN_FAIL;
    const bool known = ams_mel::internal::nuc_map_return(result, mapped);
    if (known && registration) *registration = mapped;
    if (!known || mapped != AMS_MEL_IR_RETURN_SUCCESS) {
        state->deactivate();
        diagnostic(known && mapped == AMS_MEL_IR_RETURN_NOT_SUPPORTED ?
                       "provider does not support CalibrationConfiguration" :
                       "CalibrationConfiguration callback registration failed",
                   out, capacity, required);
        return AMS_MEL_PROVIDER_FAILED;
    }
    *output = owner.release();
    return AMS_MEL_OK;
}

/* IRMEL-ADA-006: C2Channel::send(CalibrationStatusCmd). Same Enabled lifecycle
 * rule, lock-linearized claim and erased deferred-cleanup finish as the other
 * C2 requests; provider send runs unlocked. */
namespace {
const ams_mel_calibration_status::Family c2_calibration_status_family{
    [](const void *context) noexcept {
        return static_cast<const ams_mel_ir_c2 *>(context)->state->session->admission;
    },
    [](const void *context, std::shared_ptr<void>& channel, CommonRequestClaim& claim) {
        const auto& state = static_cast<const ams_mel_ir_c2 *>(context)->state;
        std::shared_ptr<irmel::C2Channel> c2;
        if (!claim_c2_submission(state, SubmissionRequirement::Enabled, c2)) return false;
        claim = CommonRequestClaim{state, finish_c2_request, "deferred C2 cleanup failed"};
        channel = std::move(c2);
        return true;
    },
    [](const std::shared_ptr<void>& channel, irmel::CalibrationStatusCmd command) {
        return std::static_pointer_cast<irmel::C2Channel>(channel)->send(std::move(command));
    },
    "C2 channel is not enabled"};
} // namespace

extern "C" ams_mel_status_t ams_mel_ir_c2_submit_calibration_status(
    ams_mel_ir_c2 *c2, const ams_mel_ir_calibration_status_command_v1 *command,
    ams_mel_ir_calibration_status_request **out_request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!c2 || !c2->state) {
        diagnostic("invalid CalibrationStatusCmd input", out, capacity, required);
        return AMS_MEL_INVALID_ARGUMENT;
    }
    return ams_mel_calibration_status::submit(c2_calibration_status_family, c2, command, out_request,
                                          out, capacity, required);
}

/* IRMEL-ADA-006: opt-in C2 CalibrationStatus registration, independent of
 * ams_mel_ir_c2_metadata_open and of the CalibrationConfiguration owner. The one-shot attempt and the state publication
 * happen under the C2 lock; registration itself runs with no bridge lock
 * held, so synchronous delivery during registration cannot deadlock. */
extern "C" ams_mel_status_t ams_mel_ir_c2_calibration_status_open(
    ams_mel_ir_c2 *c2, std::size_t queue_capacity,
    ams_mel_ir_calibration_status_metadata **output, ams_mel_ir_return_t *registration,
    char *out, std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!c2 || !c2->state || !queue_capacity || !output || *output || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    std::shared_ptr<CalibrationStatusState> state;
    std::function<void(irmel::Channel&, const mel::CalibrationStatus *const)> callback;
    std::unique_ptr<ams_mel_ir_calibration_status_metadata> owner;
    try {
        state = std::make_shared<CalibrationStatusState>();
        state->capacity = queue_capacity;
        callback = [state](irmel::Channel&, const mel::CalibrationStatus *const value) noexcept {
            state->receive(value);
        };
        owner = std::make_unique<ams_mel_ir_calibration_status_metadata>();
        owner->state = state;
    } catch (...) {
        diagnostic("CalibrationStatus metadata allocation failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
    std::shared_ptr<irmel::C2Channel> channel;
    try {
        std::lock_guard lock{c2->state->mutex};
        if ((c2->state->lifecycle != C2Lifecycle::Attached &&
             c2->state->lifecycle != C2Lifecycle::Enabled) ||
            c2->state->calibration_status_attempted || !c2->state->c2) {
            diagnostic("C2 channel is not eligible or CalibrationStatus was already attempted",
                       out, capacity, required);
            return AMS_MEL_INVALID_ARGUMENT;
        }
        c2->state->calibration_status_attempted = true;
        c2->state->calibration_status = state;
        channel = c2->state->c2;
    } catch (...) {
        diagnostic("C2 CalibrationStatus lock failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
    irmel::Return result{};
    try {
        result = channel->registerMetadataCallback(std::move(callback));
    } catch (...) {
        state->deactivate();
        diagnostic("provider exception during CalibrationStatus registration", out, capacity,
                   required);
        return AMS_MEL_PROVIDER_EXCEPTION;
    }
    channel.reset();
    ams_mel_ir_return_t mapped = AMS_MEL_IR_RETURN_FAIL;
    const bool known = ams_mel::internal::nuc_map_return(result, mapped);
    if (known && registration) *registration = mapped;
    if (!known || mapped != AMS_MEL_IR_RETURN_SUCCESS) {
        state->deactivate();
        diagnostic(known && mapped == AMS_MEL_IR_RETURN_NOT_SUPPORTED ?
                       "provider does not support CalibrationStatus" :
                       "CalibrationStatus callback registration failed",
                   out, capacity, required);
        return AMS_MEL_PROVIDER_FAILED;
    }
    *output = owner.release();
    return AMS_MEL_OK;
}

extern "C" ams_mel_status_t ams_mel_ir_mode_request_wait(
    const ams_mel_ir_mode_request *request, std::uint32_t timeout_ms,
    ams_mel_ir_mode_result_v1 *result, char *out, std::size_t capacity,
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
        diagnostic("mode request wait failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
    return AMS_MEL_INTERNAL_ERROR;
}

extern "C" ams_mel_status_t ams_mel_ir_mode_request_close(
    ams_mel_ir_mode_request **request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!request || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    try { delete std::exchange(*request, nullptr); return AMS_MEL_OK; }
    catch (...) { diagnostic("request close failed", out, capacity, required); return AMS_MEL_INTERNAL_ERROR; }
}

extern "C" ams_mel_status_t ams_mel_ir_c2_submit_bit_noop(
    ams_mel_ir_c2 *c2, std::uint32_t command_id,
    ams_mel_ir_return_request **out_request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!c2 || !c2->state || !out_request || *out_request || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    irmel::BIT_Command command;
    command.setCommandID(command_id);
    return submit_return_command(c2, std::move(command), out_request, out, capacity, required);
}

extern "C" ams_mel_status_t ams_mel_ir_c2_submit_bit(
    ams_mel_ir_c2 *c2, const ams_mel_ir_bit_command_v1 *input,
    ams_mel_ir_return_request **out_request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!c2 || !c2->state || !input || !out_request || *out_request || (!out && capacity) ||
        !valid_span(input->initiate_bit_ids) || !valid_span(input->cancel_bit_ids) ||
        !valid_span(input->clear_fault_codes)) {
        diagnostic("invalid BIT command input", out, capacity, required);
        return AMS_MEL_INVALID_ARGUMENT;
    }
    try {
        std::vector<std::uint32_t> initiate;
        std::vector<std::uint32_t> cancel;
        if (input->initiate_bit_ids.size != 0U)
            initiate.assign(input->initiate_bit_ids.data,
                input->initiate_bit_ids.data + input->initiate_bit_ids.size);
        if (input->cancel_bit_ids.size != 0U)
            cancel.assign(input->cancel_bit_ids.data,
                input->cancel_bit_ids.data + input->cancel_bit_ids.size);
        std::vector<std::string> faults;
        faults.reserve(input->clear_fault_codes.size);
        for (std::size_t index = 0; index < input->clear_fault_codes.size; ++index)
            faults.push_back(copy_view(input->clear_fault_codes.data[index]));
        irmel::BIT_Command command{input->command_id, std::move(initiate),
                                   std::move(cancel), std::move(faults)};
        return submit_return_command(c2, std::move(command), out_request, out, capacity, required);
    } catch (...) {
        diagnostic("BIT command preparation failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
}

extern "C" ams_mel_status_t ams_mel_ir_c2_submit_config_set(
    ams_mel_ir_c2 *c2, const ams_mel_ir_config_set_command_v1 *input,
    ams_mel_ir_return_request **out_request, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!c2 || !c2->state || !input || !out_request || *out_request || (!out && capacity) ||
        !valid_view(input->config)) {
        diagnostic("invalid ConfigSet command input", out, capacity, required);
        return AMS_MEL_INVALID_ARGUMENT;
    }
    try {
        irmel::ConfigSetCommand command;
        command.setCommandID(input->command_id);
        command.setSystemTime(std::chrono::nanoseconds{input->system_time_ns});
        command.setConfig(copy_view(input->config));
        return submit_return_command(c2, std::move(command), out_request, out, capacity, required);
    } catch (...) {
        diagnostic("ConfigSet command preparation failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
}

extern "C" ams_mel_status_t ams_mel_ir_c2_send_keepalive(
    ams_mel_ir_c2 *c2, ams_mel_ir_return_request **out_request, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!c2 || !c2->state || !out_request || *out_request || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    return submit_return_operation(c2,
        [](irmel::C2Channel& channel) { return channel.sendKeepAliveRep(); },
        false, out_request, out, capacity, required);
}

extern "C" ams_mel_status_t ams_mel_ir_c2_submit_comms_test(
    ams_mel_ir_c2 *c2, const ams_mel_ir_channel_comms_test_request_v1 *request,
    ams_mel_ir_channel_comms_request **out_request, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!c2 || !c2->state || !request || !out_request || *out_request || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    try {
        irmel::ChannelCommsTestReq command;
        command.setCommandID(request->command_id);
        command.setChannelID(request->channel_id);
        command.setRequestID(request->request_id);
        return submit_comms_operation(c2, std::move(command), out_request,
                                      out, capacity, required);
    } catch (...) {
        diagnostic("CommsTest command preparation failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
}


extern "C" ams_mel_status_t ams_mel_ir_c2_get_capabilities(
    ams_mel_ir_c2 *c2, ams_mel_ir_channel_capability **output, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!c2 || !c2->state || !output || *output || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    return c2_capability(c2->state, output, out, capacity, required);
}

namespace {
constexpr std::uint32_t all_c2_metadata = AMS_MEL_IR_C2_SELECT_BIT_CONFIGURATION |
    AMS_MEL_IR_C2_SELECT_COMMAND_STATUS | AMS_MEL_IR_C2_SELECT_BIT_STATUS;

template<class Payload>
bool register_c2_metadata(irmel::C2Channel& provider, const std::shared_ptr<MetadataState>& state,
                          std::unique_ptr<EventData> (*copy)(const Payload *))
{
    std::function<void(irmel::Channel&, const Payload *const)> callback{
        [state, copy](irmel::Channel&, const Payload *value) noexcept {
            metadata_callback(state, [&] { return copy(value); });
        }};
    return provider.registerMetadataCallback(std::move(callback)) == irmel::Return::Success;
}

ams_mel_status_t open_c2_metadata(
    ams_mel_ir_c2 *c2, std::size_t queue_capacity, std::uint32_t selection,
    ams_mel_ir_c2_metadata **output, char *out, std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!c2 || !c2->state || !queue_capacity || !output || *output || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    if (!selection || (selection & ~all_c2_metadata)) {
        diagnostic("invalid C2 metadata selection", out, capacity, required);
        return AMS_MEL_INVALID_ARGUMENT;
    }

    /* Reentrant Close may destroy the public handle. Only use the local state
     * after admission, and keep the provider graph counted until it returns. */
    auto channel = c2->state;
    std::shared_ptr<MetadataState> state;
    CommonRequestClaim claim;
    std::shared_ptr<irmel::C2Channel> provider;
    const auto finish = [&] {
        provider.reset(); // before deferred detach, destruction and callback drain
        return claim.finish();
    };
    const auto fail = [&](ams_mel_status_t status, std::string_view message) noexcept {
        if (state) {
            if (status == AMS_MEL_INTERNAL_ERROR) {
                state->fail();
            } else {
                try {
                    std::lock_guard lock{state->mutex};
                    if (state->lifecycle == MetadataLifecycle::Active)
                        state->lifecycle = MetadataLifecycle::Inactive;
                    state->ready.notify_all();
                } catch (...) { state->fail(); }
            }
        }
        // Registration errors take precedence over a concurrent cleanup error.
        (void)finish();
        diagnostic(message, out, capacity, required);
        return status;
    };
    const auto open = [&] {
        return channel->lifecycle != C2Lifecycle::Closed && channel->c2;
    };
    try {
        {
            std::lock_guard lock{channel->mutex};
            if (channel->metadata_attempted || !open()) return AMS_MEL_INVALID_ARGUMENT;
            channel->metadata_attempted = true;
            state = std::make_shared<MetadataState>();
            state->capacity = queue_capacity;
            channel->metadata = state;
            provider = channel->c2;
            ++channel->requests;
            claim = CommonRequestClaim{channel, finish_c2_request, "deferred C2 cleanup failed"};
        }
        const auto closed = [&] {
            std::lock_guard lock{channel->mutex};
            return !open();
        };
        constexpr auto closed_message = "C2 closed during metadata registration";
        if (selection & AMS_MEL_IR_C2_SELECT_BIT_CONFIGURATION) {
            if (closed()) return fail(AMS_MEL_PROVIDER_FAILED, closed_message);
            if (!register_c2_metadata(*provider, state, copy_bit_configuration))
                return fail(AMS_MEL_PROVIDER_FAILED, "BIT_Configuration callback registration failed");
        }
        if (selection & AMS_MEL_IR_C2_SELECT_COMMAND_STATUS) {
            if (closed()) return fail(AMS_MEL_PROVIDER_FAILED, closed_message);
            if (!register_c2_metadata(*provider, state, copy_command_status))
                return fail(AMS_MEL_PROVIDER_FAILED, "CommandStatus callback registration failed");
        }
        if (selection & AMS_MEL_IR_C2_SELECT_BIT_STATUS) {
            if (closed()) return fail(AMS_MEL_PROVIDER_FAILED, closed_message);
            if (!register_c2_metadata(*provider, state, copy_bit_status))
                return fail(AMS_MEL_PROVIDER_FAILED, "BIT_Status callback registration failed");
        }
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
        if (std::getenv("AMS_MEL_TEST_C2_METADATA_OWNER_ALLOCATION_FAILURE")) throw std::bad_alloc{};
#endif
        auto owner = std::make_unique<ams_mel_ir_c2_metadata>();
        owner->state = state;
        owner->channel = channel;
        /* Linearize successful admission against Close under the lifecycle
         * lock. A later Close may stop the queue while this call finishes. */
        if (closed()) return fail(AMS_MEL_PROVIDER_FAILED, closed_message);
        if (!finish()) return fail(AMS_MEL_PROVIDER_FAILED, "deferred C2 cleanup failed");
        *output = owner.release();
        return AMS_MEL_OK;
    } catch (const std::bad_alloc&) {
        return fail(AMS_MEL_INTERNAL_ERROR, "metadata allocation failed");
    } catch (const std::exception& error) {
        return fail(AMS_MEL_PROVIDER_FAILED, error.what());
    } catch (...) {
        return fail(AMS_MEL_PROVIDER_EXCEPTION, "metadata registration failed");
    }
}
} // namespace

extern "C" ams_mel_status_t ams_mel_ir_c2_metadata_open(
    ams_mel_ir_c2 *c2, std::size_t queue_capacity, ams_mel_ir_c2_metadata **output,
    char *out, std::size_t capacity, std::size_t *required) noexcept
{
    return open_c2_metadata(c2, queue_capacity, all_c2_metadata, output, out, capacity, required);
}

extern "C" ams_mel_status_t ams_mel_ir_c2_metadata_open_v2(
    ams_mel_ir_c2 *c2, std::size_t queue_capacity, std::uint32_t selection,
    ams_mel_ir_c2_metadata **output, char *out, std::size_t capacity, std::size_t *required) noexcept
{
    return open_c2_metadata(c2, queue_capacity, selection, output, out, capacity, required);
}

extern "C" ams_mel_status_t ams_mel_ir_c2_metadata_register_comms_test(
    ams_mel_ir_c2_metadata *metadata, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!metadata || !metadata->state || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    auto channel = metadata->channel.lock();
    if (!channel) return AMS_MEL_PROVIDER_FAILED;
    CommonRequestClaim claim;
    std::shared_ptr<irmel::C2Channel> provider;
    try {
        /* Prepare the closure before consuming the one-shot. Provider entry
         * must be unlocked: registration can synchronously reenter Close. */
        auto state = metadata->state;
        std::function<void(irmel::Channel&, const irmel::ChannelCommsTestRep *const)> callback{
            [state](irmel::Channel&, const irmel::ChannelCommsTestRep *value) noexcept {
                metadata_callback(state, [&] { return copy_comms_test(value); });
            }};
        {
            std::lock_guard lock{channel->mutex};
            if (channel->comms_metadata_attempted) {
                diagnostic("CommsTest metadata registration already attempted", out, capacity, required);
                return AMS_MEL_INVALID_ARGUMENT;
            }
            if (channel->lifecycle != C2Lifecycle::Attached &&
                channel->lifecycle != C2Lifecycle::Enabled) return AMS_MEL_PROVIDER_FAILED;
            provider = channel->c2;
            channel->comms_metadata_attempted = true;
            ++channel->requests;
            claim = CommonRequestClaim{channel, finish_c2_request, "deferred C2 cleanup failed"};
        }
        const auto result = provider->registerMetadataCallback(std::move(callback));
        /* Drop the temporary provider reference before cleanup drains callbacks
         * and releases the graph. Keep the provider's original failure primary. */
        provider.reset();
        const bool cleaned = claim.finish();
        if (result != irmel::Return::Success) {
            diagnostic("ChannelCommsTest callback registration failed", out, capacity, required);
            return AMS_MEL_PROVIDER_FAILED;
        }
        if (!cleaned) {
            diagnostic("deferred C2 cleanup failed", out, capacity, required);
            return AMS_MEL_PROVIDER_FAILED;
        }
        return AMS_MEL_OK;
    } catch (const std::exception& error) {
        provider.reset();
        (void)claim.finish();
        const char *what = error.what();
        const std::string_view text = what ? std::string_view{what} : std::string_view{};
        diagnostic(!text.empty() && valid_utf8(text) ? text : "metadata registration exception",
                   out, capacity, required);
        return AMS_MEL_PROVIDER_EXCEPTION;
    } catch (...) {
        provider.reset();
        (void)claim.finish();
        diagnostic("unknown metadata registration exception", out, capacity, required);
        return AMS_MEL_PROVIDER_EXCEPTION;
    }
}

extern "C" ams_mel_status_t ams_mel_ir_c2_metadata_receive(ams_mel_ir_c2_metadata *metadata,std::uint32_t timeout_ms,ams_mel_ir_c2_metadata_event **output,char *out,std::size_t capacity,std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("",out,capacity,required);if(!metadata||!metadata->state||!output||*output||(!out&&capacity))return AMS_MEL_INVALID_ARGUMENT;
    try{std::unique_lock lock{metadata->state->mutex};if(metadata->state->queue.empty()&&metadata->state->lifecycle==MetadataLifecycle::Active&&!metadata->state->ready.wait_for(lock,std::chrono::milliseconds{timeout_ms},[&]{return !metadata->state->queue.empty()||metadata->state->lifecycle!=MetadataLifecycle::Active;}))return AMS_MEL_TIMEOUT;
        if(!metadata->state->queue.empty()){auto owner=std::make_unique<ams_mel_ir_c2_metadata_event>();owner->data=std::move(metadata->state->queue.front());metadata->state->queue.pop_front();*output=owner.release();return AMS_MEL_OK;}
        return metadata->state->lifecycle==MetadataLifecycle::Failed?AMS_MEL_PROVIDER_FAILED:(metadata->state->lifecycle==MetadataLifecycle::Active?AMS_MEL_TIMEOUT:AMS_MEL_STREAM_STOPPED);
    }catch(...){diagnostic("metadata receive failed",out,capacity,required);return AMS_MEL_INTERNAL_ERROR;}
}
extern "C" ams_mel_status_t ams_mel_ir_c2_metadata_get_counters(const ams_mel_ir_c2_metadata *metadata,ams_mel_ir_c2_metadata_counters_v1 *output,char *out,std::size_t capacity,std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;diagnostic("",out,capacity,required);if(!metadata||!metadata->state||!output||(!out&&capacity))return AMS_MEL_INVALID_ARGUMENT;try{std::lock_guard lock{metadata->state->mutex};*output=metadata->state->counters;return AMS_MEL_OK;}catch(...){return AMS_MEL_INTERNAL_ERROR;}}
extern "C" ams_mel_status_t ams_mel_ir_c2_metadata_close(
    ams_mel_ir_c2_metadata **metadata, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!metadata || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    try {
        auto *owner = std::exchange(*metadata, nullptr);
        if (owner) {
            /* After C2 teardown this receiver can be the last MetadataState
             * owner. Unlock before delete destroys the state and its mutex. */
            std::lock_guard lock{owner->state->mutex};
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
            const MetadataCloseScope close_scope{owner->state->lifetime};
#endif
            if (owner->state->lifecycle == MetadataLifecycle::Active)
                owner->state->lifecycle = MetadataLifecycle::Inactive;
            owner->state->ready.notify_all();
        }
        delete owner;
        return AMS_MEL_OK;
    } catch (...) {
        return AMS_MEL_INTERNAL_ERROR;
    }
}
extern "C" ams_mel_status_t ams_mel_ir_c2_metadata_event_view(const ams_mel_ir_c2_metadata_event *event,const ams_mel_ir_c2_metadata_event_v1 **output,char *out,std::size_t capacity,std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;diagnostic("",out,capacity,required);if(!event||!event->data||!output||(!out&&capacity))return AMS_MEL_INVALID_ARGUMENT;*output=&event->data->view;return AMS_MEL_OK;}
extern "C" ams_mel_status_t ams_mel_ir_c2_metadata_event_close(ams_mel_ir_c2_metadata_event **event,char *out,std::size_t capacity,std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;diagnostic("",out,capacity,required);if(!event||(!out&&capacity))return AMS_MEL_INVALID_ARGUMENT;try{delete std::exchange(*event,nullptr);return AMS_MEL_OK;}catch(...){return AMS_MEL_INTERNAL_ERROR;}}


namespace {
/* The one C2 Close policy. `observed` and `observation` are both null for the
 * legacy export; the typed export only records what this path already does. */
ams_mel_status_t close_c2(
    ams_mel_ir_c2 **c2, char *out, std::size_t capacity, std::size_t *required,
    ams_mel_ir_detach_result_v1 *observed = nullptr,
    ams_mel_ir_detach_observation **observation = nullptr) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!c2 || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    ams_mel_ir_c2 *owner = *c2;
    if (!owner) return AMS_MEL_OK;
    ams_mel_ir_detach_result_v1 ignored{};
    auto& result = observed ? *observed : ignored;
    result.owner_disposition = AMS_MEL_IR_DETACH_OWNER_REJECTED;
    ams_mel::internal::DetachObservationOwner ticket;
    try {
        auto state = owner->state;
        bool now = false;
        {
            std::lock_guard lock{state->mutex};
            if (state->application_buffers.count) return AMS_MEL_PROVIDER_FAILED;
            now = state->requests == 0U;
            std::shared_ptr<void> cell;
            /* Reserve before changing admission; the final claim cannot race
             * the handoff because it also takes this mutex. */
            if (!now && observation)
                ticket.reset(ams_mel::internal::reserve_detach_observation(cell));
            state->lifecycle = C2Lifecycle::Closed;
            result.owner_disposition = AMS_MEL_IR_DETACH_OWNER_RETAINED;
            if (ticket) state->deferred_detach = std::move(cell);
        }
        bool ok = !now || cleanup(state, false, observed);
        if (now && state->channel) {
            diagnostic("C2 detach failed; provider state retained", out, capacity, required);
            return AMS_MEL_PROVIDER_FAILED;
        }
        *c2 = nullptr;
        delete owner;
        result.owner_disposition = AMS_MEL_IR_DETACH_OWNER_CONSUMED;
        if (ticket) {
            result = ams_mel::internal::detach_pending;
            *observation = ticket.release();
        }
        if (!ok) {
            diagnostic("C2 disable failed", out, capacity, required);
            return AMS_MEL_PROVIDER_FAILED;
        }
        return AMS_MEL_OK;
    } catch (...) {
        diagnostic("C2 close failed", out, capacity, required);
        if (result.owner_disposition == AMS_MEL_IR_DETACH_OWNER_RETAINED)
            result.cleanup_state = AMS_MEL_IR_DETACH_CLEANUP_UNCERTAIN;
        return AMS_MEL_INTERNAL_ERROR;
    }
}
} // namespace

extern "C" ams_mel_status_t ams_mel_ir_c2_close(
    ams_mel_ir_c2 **c2, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    return close_c2(c2, out, capacity, required);
}

extern "C" ams_mel_status_t ams_mel_ir_c2_close_with_result_v1(
    ams_mel_ir_c2 **c2, ams_mel_ir_detach_result_v1 *result,
    ams_mel_ir_detach_observation **observation) noexcept
{
    if (!c2 || !result || !observation || *observation) return AMS_MEL_INVALID_ARGUMENT;
    ams_mel_ir_detach_result_v1 value{};
    const auto status = close_c2(c2, nullptr, 0, nullptr, &value, observation);
    if (status == AMS_MEL_INTERNAL_ERROR && value.owner_disposition == AMS_MEL_IR_DETACH_OWNER_REJECTED)
        return status; // No admission change; caller outputs remain untouched.
    *result = value;
    return AMS_MEL_OK;
}
