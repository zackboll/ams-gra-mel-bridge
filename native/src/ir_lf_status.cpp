#include "internal/ir_lf_status.hpp"
#include "internal/shutdown.hpp"
#include <chrono>
#include <cstdlib>
#include <string>
#include <utility>

struct ams_mel_ir_lf_status_event {
    std::string aperture;
    ams_mel_ir_lf_status_v1 view{};
};

LfStatusState::LfStatusState(std::size_t depth) : queue(depth) {}
LfStatusState::~LfStatusState() = default;

namespace {
using namespace ams::iface;
using Message = irmel::LFStatus;
static_assert(static_cast<unsigned>(irmel::LFStatusEnum::Initializing) == AMS_MEL_IR_LF_INITIALIZING);
static_assert(static_cast<unsigned>(irmel::LFStatusEnum::Normal) == AMS_MEL_IR_LF_NORMAL);
static_assert(static_cast<unsigned>(irmel::LFStatusEnum::Degraded) == AMS_MEL_IR_LF_DEGRADED);
static_assert(static_cast<unsigned>(irmel::FaultEnum::None) == AMS_MEL_IR_LF_FAULT_NONE);
static_assert(static_cast<unsigned>(irmel::FaultEnum::Caution) == AMS_MEL_IR_LF_FAULT_CAUTION);
static_assert(static_cast<unsigned>(irmel::FaultEnum::Warning) == AMS_MEL_IR_LF_FAULT_WARNING);
static_assert(static_cast<unsigned>(irmel::FaultEnum::Failed) == AMS_MEL_IR_LF_FAULT_FAILED);

void increment(std::uint64_t& count) noexcept
{ if (count != UINT64_MAX) ++count; }

#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
std::atomic<void (*)(unsigned)> probe{};
void observe(unsigned point) { if (auto hook = probe.load()) hook(point); }
#else
void observe(unsigned) {}
#endif
} // namespace

#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
extern "C" __attribute__((visibility("default"))) void ams_mel_test_lf_status_probe(
    void (*hook)(unsigned)) noexcept
{ probe.store(hook); }
#endif

void LfStatusState::receive(const Message *value) noexcept
{
    entries.fetch_add(1);
    try {
        {
            std::lock_guard lock{mutex};
            increment(counters.events_received);
        }
        observe(0); // Entered but not admitted; cannot yet read provider storage.
        std::lock_guard serialize{producer};
        std::unique_lock lock{mutex};
        if (active) {
            // Never hold the leaf lock through a copy: terminal closure must
            // shut every gate before synchronizing with any admitted copy.
            const bool full = size == queue.size();
            copying = true;
            lock.unlock();
            std::unique_ptr<ams_mel_ir_lf_status_event> snapshot;
            bool valid = false, error = false;
            try {
                valid = value && value->getLFStatus() <= irmel::LFStatusEnum::Degraded &&
                        value->getFault() <= irmel::FaultEnum::Failed &&
                        value->getApertureConfigID().size() <= INT32_MAX;
                if (valid && !full) {
                    snapshot = std::make_unique<ams_mel_ir_lf_status_event>();
                    observe(1); // admitted, just before copying provider bytes
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
                    if (std::getenv("AMS_MEL_TEST_LF_COPY")) throw std::bad_alloc{};
#endif
                    auto& id = snapshot->aperture;
                    id = value->getApertureConfigID();
                    snapshot->view = {{id.empty() ? nullptr : id.data(), id.size()},
                                      value->getLFID(), static_cast<uint32_t>(value->getLFStatus()),
                                      static_cast<uint32_t>(value->getFault())};
                }
            } catch (...) { error = true; }
            lock.lock();
            copying = false;
            if (error) { active = false; failed = true; }
            else if (!valid) increment(counters.malformed_or_unsupported);
            else if (full) increment(counters.events_dropped_queue_full);
            else {
                queue[(head + size) % queue.size()] = std::move(snapshot);
                ++size;
            }
            ready.notify_all();
        }
    } catch (...) { stop(true); }
    entries.fetch_sub(1);
    entries.notify_all();
}

void LfStatusState::stop(bool failure) noexcept
{
    try {
        std::lock_guard lock{mutex};
        active = false;
        failed = failed || failure;
        ready.notify_all();
    } catch (...) {}
}

void LfStatusState::await_copy()
{
    std::unique_lock lock{mutex};
    if (copying) observe(2);
    ready.wait(lock, [this] { return !copying; });
}

void LfStatusState::drain(bool failure)
{
    stop(failure);
    for (auto n = entries.load(); n; n = entries.load()) {
        observe(3);
        entries.wait(n);
    }
}

extern "C" ams_mel_status_t ams_mel_ir_lf_status_receive(
    ams_mel_ir_lf_status_metadata *owner, std::uint32_t timeout_ms,
    ams_mel_ir_lf_status_event **report, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    if (required) *required = 1;
    if (out && capacity) *out = '\0';
    if (!owner || !owner->state || !report || *report || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    try {
        auto& state = *owner->state;
        std::unique_lock lock{state.mutex};
        if (!state.size && (state.active || state.copying) && timeout_ms)
            state.ready.wait_for(lock, std::chrono::milliseconds{timeout_ms}, [&] {
                return state.size || (!state.active && !state.copying);
            });
        if (state.size) {
            *report = state.queue[state.head].release();
            state.head = (state.head + 1) % state.queue.size();
            --state.size;
            return AMS_MEL_OK;
        }
        if (state.copying) return AMS_MEL_TIMEOUT;
        if (state.failed) return AMS_MEL_PROVIDER_FAILED;
        return state.active ? AMS_MEL_TIMEOUT : AMS_MEL_STREAM_STOPPED;
    } catch (...) { return AMS_MEL_INTERNAL_ERROR; }
}

extern "C" ams_mel_status_t ams_mel_ir_lf_status_get_counters(
    const ams_mel_ir_lf_status_metadata *owner,
    ams_mel_ir_metadata_counters_v1 *output, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    if (required) *required = 1;
    if (out && capacity) *out = '\0';
    if (!owner || !owner->state || !output || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    try {
        std::lock_guard lock{owner->state->mutex};
        *output = owner->state->counters;
        return AMS_MEL_OK;
    } catch (...) { return AMS_MEL_INTERNAL_ERROR; }
}

extern "C" ams_mel_status_t ams_mel_ir_lf_status_close(
    ams_mel_ir_lf_status_metadata **owner, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    if (required) *required = 1;
    if (out && capacity) *out = '\0';
    if (!owner || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    auto *value = std::exchange(*owner, nullptr);
    if (value) value->state->stop();
    delete value;
    return AMS_MEL_OK;
}

extern "C" ams_mel_status_t ams_mel_ir_lf_status_event_view(
    const ams_mel_ir_lf_status_event *event, const ams_mel_ir_lf_status_v1 **view,
    char *out, std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    if (required) *required = 1;
    if (out && capacity) *out = '\0';
    if (!event || !view || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    *view = &event->view;
    return AMS_MEL_OK;
}

extern "C" ams_mel_status_t ams_mel_ir_lf_status_event_close(
    ams_mel_ir_lf_status_event **event, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    if (required) *required = 1;
    if (out && capacity) *out = '\0';
    if (!event || (!out && capacity)) return AMS_MEL_INVALID_ARGUMENT;
    delete std::exchange(*event, nullptr);
    return AMS_MEL_OK;
}
