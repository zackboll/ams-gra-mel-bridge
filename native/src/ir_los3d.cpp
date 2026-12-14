#include "internal/ir_los3d.hpp"

#include <chrono>
#include <cstdlib>
#include <limits>
#include <type_traits>

namespace {
using namespace ams::iface;
using Frame = irmel::ReferenceFrame;
using Message = irmel::LOS3D_KinematicsType;
static_assert(static_cast<unsigned>(Frame::Body) == AMS_MEL_IR_LOS3D_BODY);
static_assert(static_cast<unsigned>(Frame::MFA) == AMS_MEL_IR_LOS3D_MFA);
static_assert(static_cast<unsigned>(Frame::NED) == AMS_MEL_IR_LOS3D_NED);
static_assert(std::is_same_v<decltype(Message{}.getTimestamp()), std::chrono::nanoseconds>);
static_assert(std::numeric_limits<std::chrono::nanoseconds::rep>::digits == 63);
static_assert(sizeof(double) == 8 && std::numeric_limits<double>::is_iec559);
static_assert(offsetof(ams_mel_ir_los3d_v1, reference_frame) == 144);

void increment(std::uint64_t& count) noexcept
{ if (count != UINT64_MAX) ++count; }

bool copy(const Message *input, ams_mel_ir_los3d_v1& result)
{
    if (!input) return false;
    const auto frame = input->getReferenceFrame();
    if (frame != Frame::Body && frame != Frame::MFA && frame != Frame::NED) return false;
    const auto& range = input->getRelativeSlantRangeLOS3D();
    const auto& cov = input->getLOS3D_OrientationCovariance();
    const auto& angles = input->getAzElAnglePair();
    const auto& uncertainty = input->getAzElUncertainty();
    const auto point = input->getAbsoluteReferencePoint();
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
    if (std::getenv("AMS_MEL_TEST_LOS3D_COPY")) throw std::bad_alloc{};
#endif
    result = {input->getTimestamp().count(), range.getSlantRange(), range.getSlantRangeError(),
              range.getSlantRangeRate(), range.getSlantRangeRateError(), cov.getRvRv(),
              cov.getRvRh(), cov.getRhRh(), cov.getPsRv(), cov.getPsRh(), cov.getPsPs(),
              angles.first, angles.second, uncertainty.first, uncertainty.second,
              point.getLatitude(), point.getLongitude(), point.getAltitude(),
              static_cast<std::uint32_t>(frame)};
    return true;
}

#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
std::atomic<void (*)(unsigned)> probe{};
void observe(unsigned point) { if (auto hook = probe.load()) hook(point); }
#else
void observe(unsigned) {}
#endif
} // namespace

#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
extern "C" __attribute__((visibility("default"))) void ams_mel_test_los3d_probe(
    void (*hook)(unsigned)) noexcept
{ probe.store(hook); }
#endif

void Los3dState::receive(const Message *value) noexcept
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
            copying = true;
            lock.unlock();
            ams_mel_ir_los3d_v1 snapshot{};
            bool valid = false, error = false;
            try {
                observe(1);
                valid = copy(value, snapshot);
            } catch (...) { error = true; }
            lock.lock();
            copying = false;
            if (error) { active = false; failed = true; }
            else if (!valid) increment(counters.malformed_or_unsupported);
            else if (size == queue.size()) increment(counters.events_dropped_queue_full);
            else {
                queue[(head + size) % queue.size()] = snapshot;
                ++size;
            }
            ready.notify_all();
        }
    } catch (...) { stop(true); }
    entries.fetch_sub(1);
    entries.notify_all();
}

void Los3dState::stop(bool failure) noexcept
{
    try {
        std::lock_guard lock{mutex};
        active = false;
        failed = failed || failure;
        ready.notify_all();
    } catch (...) {}
}

void Los3dState::await_copy()
{
    std::unique_lock lock{mutex};
    if (copying) observe(2);
    ready.wait(lock, [this] { return !copying; });
}

void Los3dState::drain(bool failure)
{
    stop(failure);
    for (auto n = entries.load(); n; n = entries.load()) {
        observe(3);
        entries.wait(n);
    }
}

extern "C" ams_mel_status_t ams_mel_ir_los3d_receive(
    const ams_mel_ir_los3d *owner, std::uint32_t timeout_ms,
    ams_mel_ir_los3d_v1 *report, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    if (required) *required = 1;
    if (out && capacity) *out = '\0';
    if (!owner || !owner->state || !report || (!out && capacity))
        return AMS_MEL_INVALID_ARGUMENT;
    try {
        auto& state = *owner->state;
        std::unique_lock lock{state.mutex};
        if (!state.size && (state.active || state.copying) && timeout_ms)
            state.ready.wait_for(lock, std::chrono::milliseconds{timeout_ms}, [&] {
                return state.size || (!state.active && !state.copying);
            });
        if (state.size) {
            *report = state.queue[state.head];
            state.head = (state.head + 1) % state.queue.size();
            --state.size;
            return AMS_MEL_OK;
        }
        if (state.copying) return AMS_MEL_TIMEOUT;
        if (state.failed) return AMS_MEL_PROVIDER_FAILED;
        return state.active ? AMS_MEL_TIMEOUT : AMS_MEL_STREAM_STOPPED;
    } catch (...) { return AMS_MEL_INTERNAL_ERROR; }
}

extern "C" ams_mel_status_t ams_mel_ir_los3d_get_counters(
    const ams_mel_ir_los3d *owner,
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

extern "C" ams_mel_status_t ams_mel_ir_los3d_close(
    ams_mel_ir_los3d **owner, char *out,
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
