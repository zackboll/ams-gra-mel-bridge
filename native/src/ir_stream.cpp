#include "internal/shutdown.hpp"
#include <ams_mel/abi.h>
#include "internal.hpp"
#include "internal/release_observer.hpp"
#include "internal/ir_channel.hpp"
#include "internal/ir_channel_return.hpp"
#include "internal/ir_detach_observation.hpp"
#include "internal/ir_stream.hpp"
#include "internal/ir_image_layout.hpp"
#include "internal/common_channel_requests.hpp"
#include "internal/channel_disable.hpp"
#include "internal/channel_comms_metadata.hpp"

#include <irmel/library/image/ImageChannel.h>
#include <irmel/library/irmel-types/FrameHeader.h>
#include <irmel/library/irmel-types/ImageListener.h>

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
#include <limits>
#include <memory>
#include <mutex>
#include <new>
#include <string>
#include <string_view>
#include <thread>
#include <vector>

#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
/* Reuse the Navigation post-decrement stage for common Image completions. */
namespace ams_mel_common {
void common_image_post_decrement_barrier() noexcept
{
    const char *base = std::getenv("AMS_MEL_TEST_IMAGE_CLEANUP_BARRIER");
    if (!base) return;
    try {
        const std::string prefix = std::string{base} + ".post-decrement";
        if (!std::ifstream{prefix + ".arm"}.good()) return;
        { std::ofstream marker{prefix + ".reached"}; marker << "reached\n"; }
        const std::string release = prefix + ".release";
        for (unsigned attempt = 0; attempt < 15000U; ++attempt) {
            if (std::ifstream{release}.good()) return;
            std::this_thread::sleep_for(std::chrono::milliseconds{1});
        }
    } catch (...) {}
}
}
#endif

namespace {
using namespace ams::iface;
namespace layout = ams_mel::internal::image;

void diagnostic(std::string_view text, char *out, std::size_t capacity,
                std::size_t *required) noexcept
{
    if (required != nullptr) {
        *required = text.size() + 1U;
    }
    if (out != nullptr && capacity != 0U) {
        const std::size_t copied = std::min(text.size(), capacity - 1U);
        std::memcpy(out, text.data(), copied);
        out[copied] = '\0';
    }
}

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

bool valid_view(const ams_mel_string_view_v1& value) noexcept
{
    if (value.data == nullptr) return value.size == 0U;
    return valid_utf8({value.data, value.size});
}

std::string copy_view(const ams_mel_string_view_v1& value)
{
    return value.size == 0U ? std::string{} : std::string{value.data, value.size};
}

mel::UCI_ID convert_id(const ams_mel_uci_id_v1& value)
{
    std::array<std::uint8_t, mel::UUID_SIZE> uuid{};
    std::copy(std::begin(value.uuid), std::end(value.uuid), uuid.begin());
    return {uuid, copy_view(value.descriptive_label)};
}

void increment(std::uint64_t& value) noexcept
{
    if (value != std::numeric_limits<std::uint64_t>::max()) {
        ++value;
    }
}

/* Task 030B corrective (PR #42 second review): stream-owned, preallocated,
 * allocation-free emergency ownership for a provider Buffer whose release()
 * left ownership UNCERTAIN.
 *
 * Central rule, which every path below is built to guarantee:
 *
 *     the bridge never calls Buffer::release() unless it already owns a
 *     dedicated, preallocated retention slot for that exact Buffer.
 *
 * The slot lives in CallbackState::retention_slots, a vector sized from the
 * maximum combined pool and filled before attachment. In the sizing argument
 * below, buffer_count includes all eligible application buffers.
 * Moving the exact callback shared_ptr<Buffer> into an already-constructed
 * empty slot allocates nothing and cannot throw, so an uncertain release
 * always has a permanent owner and the exact callback wrapper can never be
 * destroyed. CallbackState is kept alive for process lifetime by
 * image_stream_retain_failed(), so the slot, the Buffer object, its vtable,
 * its registered host bytes, and therefore the provider library can never be
 * destroyed after an uncertain release.
 *
 * Bounding argument -- CORRECTED (provider-buffer release/reuse handoff).
 *
 * The superseded argument claimed that the physical buffer_count alone bounds
 * emergency ownership, because "slots in use == provider buffers currently
 * checked out". That was wrong, and it is exactly what this corrective task
 * fixes. A retention slot is keyed to a PER-CALLBACK Buffer WRAPPER, not to a
 * physical buffer, and the provider republishes the physical buffer the
 * instant release() succeeds -- pinned Squall does so INSIDE release(), before
 * the call returns. A healthy provider may therefore hand the bridge a NEW
 * wrapper for a physical buffer whose PREVIOUS wrapper's release has not yet
 * been reconciled, so two wrapper generations for one physical buffer are
 * legitimately live at once and buffer_count does not bound wrapper overlap.
 *
 * Ownership is therefore split across two disjoint preallocated pools, each
 * with its own bound:
 *
 *   retention_slots (HOLD), buffer_count entries
 *     occupied while the bridge holds a buffer it has not yet begun releasing
 *     -- a queued frame or a live snapshot. Each is a distinct physical
 *     checkout, so buffer_count genuinely bounds this.
 *
 *   active_release (ACTIVE), one entry
 *     occupied by the one provider release() call admitted for this stream,
 *     and permanently if that call is uncertain.
 *
 *   deferred_releases (DEFERRED), buffer_count entries
 *     occupied only when callback-side release reenters an active provider
 *     release. Such a callback must not wait for its enclosing call. Each
 *     deferred wrapper still owns a distinct physical checkout, so this pool is
 *     bounded by buffer_count. Non-callback callers instead wait while keeping
 *     their HOLD ownership; temporary saturation is backpressure, not failure.
 *
 * The handoff from hold to release ownership happens atomically under
 * CallbackState::mutex, strictly before the provider call, so the hold slot a
 * legitimate reuse needs is already free while the old release is still
 * running, and the old wrapper always already owns its permanent fallback.
 *
 * The process-global list below is only a publication/diagnostic record for
 * legacy fail-safe tests. No ordinary congestion path uses it. */
struct RetainedBufferNode {
    std::shared_ptr<irmel::Buffer> buffer;
    RetainedBufferNode *next{};
};

std::atomic<RetainedBufferNode *> retained_buffer_head{};
/* Observable only by tests and diagnostics; never used for a safety decision. */
std::atomic<std::size_t> retained_buffer_count{};

/* Index sentinel for "this frame owns no retention slot". */
constexpr std::size_t no_retention_slot = static_cast<std::size_t>(-1);

/* Statically allocated nodes used ONLY by the pre-release overflow branch,
 * i.e. when a non-conforming provider exhausted the stream's own slot pool and
 * the bridge consequently refuses to call release() at all. They exist for the
 * whole process before any provider call, so that branch allocates nothing
 * either. Correctness does not depend on this count: exhausting it merely
 * drops a wrapper whose release() was never attempted, which is the provider's
 * own ordinary first-release path. */
constexpr std::size_t retained_reserve_size = 64U;
struct RetainedReserveSlot {
    /* Intentionally never destroyed, including static destruction: provider
     * code may already be shutting down then. Construct once without allocation. */
    alignas(RetainedBufferNode) unsigned char storage[sizeof(RetainedBufferNode)];
    std::atomic<bool> claimed{};
};
RetainedReserveSlot retained_reserve[retained_reserve_size];

RetainedBufferNode *claim_reserved_node() noexcept
{
    for (auto& slot : retained_reserve) {
        bool expected = false;
        if (slot.claimed.compare_exchange_strong(expected, true,
                                                 std::memory_order_acq_rel))
            return ::new (static_cast<void *>(slot.storage)) RetainedBufferNode{};
    }
    return nullptr;
}

/* Test-only deterministic allocation failure at exactly the point where a
 * failed callback Buffer used to be parked by a potentially allocating
 * container insertion. Arming it proves that the corrected fail-safe path
 * does not depend on that insertion succeeding: the Buffer is already owned by
 * its preallocated retention slot before this can fire. Compiled out entirely
 * in a non-test build. */
void failed_buffer_park_allocation_failpoint()
{
#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
    if (const char *failure =
            std::getenv("AMS_MEL_TEST_FAILED_BUFFER_PARK_ALLOCATION");
        failure != nullptr && std::strcmp(failure, "fail") == 0) {
        throw std::bad_alloc{};
    }
#endif
}

/* Test-only deterministic allocation failure at exactly the enqueue-allocation
 * boundary, i.e. the std::deque::push_back that publishes an accepted frame to
 * the receive queue. push_back may allocate and therefore may throw, so the
 * callback Releaser must still be ARMED when it runs (PR #42 third-review
 * corrective). Arming this failpoint proves the handoff order is exception
 * safe: a failed insertion still performs exactly one bridge-controlled
 * release and never leaks the frame's retention slot. Compiled out entirely in
 * a non-test build. */
void enqueue_allocation_failpoint()
{
#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
    if (const char *failure = std::getenv("AMS_MEL_TEST_ENQUEUE_ALLOCATION");
        failure != nullptr && std::strcmp(failure, "fail") == 0) {
        throw std::bad_alloc{};
    }
#endif
}

/* Test-only NEGATIVE CONTROL for the post-callback-drain teardown recheck.
 * When armed, image_stream_cleanup() skips that recheck and therefore
 * reintroduces exactly the TOCTOU defect the corrective task forbids: host
 * storage and registered Buffers are freed although an in-flight callback
 * published an uncertain release after the initial gate. Compiled out in a
 * non-test build. */
bool skip_post_drain_recheck_failpoint() noexcept
{
#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
    const char *value = std::getenv("AMS_MEL_TEST_SKIP_POST_DRAIN_RECHECK");
    return value != nullptr && std::strcmp(value, "skip") == 0;
#else
    return false;
#endif
}

/* Test-only. Forces the stream's preallocated retention slot pool to report
 * exhaustion, so a regression can drive the non-conforming-provider branch in
 * which the bridge must refuse to call release() rather than risk an uncertain
 * result it cannot own. Compiled out entirely in a non-test build. */
bool exhaust_retention_slots_failpoint() noexcept
{
#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
    const char *value = std::getenv("AMS_MEL_TEST_RETENTION_SLOTS");
    return value != nullptr && std::strcmp(value, "exhaust") == 0;
#else
    return false;
#endif
}

/* Test-only. Forces the stream's preallocated RELEASE-ownership slot pool to
 * report exhaustion, so a regression can drive the admission-control branch in
 * which no dedicated permanent owner is available for an uncertain result and
 * the bridge must therefore refuse to call release() at all. This is a
 * different pool, and a different branch, from AMS_MEL_TEST_RETENTION_SLOTS.
 * Compiled out entirely in a non-test build. */
bool exhaust_release_slots_failpoint() noexcept
{
#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
    const char *value = std::getenv("AMS_MEL_TEST_RELEASE_SLOTS");
    return value != nullptr && std::strcmp(value, "exhaust") == 0;
#else
    return false;
#endif
}

/* Test-only NEGATIVE CONTROL for the corrective release/reuse handoff.
 *
 * When armed, admission reserves release ownership but deliberately does NOT
 * return the HOLD slot to the free list, which
 * reintroduces exactly the defect this corrective task fixes: the hold slot
 * stays occupied for the whole duration of a release the provider has already
 * made reusable, so a new callback for that same physical buffer observes a
 * falsely exhausted pool. Compiled out in a non-test build. */
bool skip_release_handoff_failpoint() noexcept
{
#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
    const char *value = std::getenv("AMS_MEL_TEST_SKIP_RELEASE_HANDOFF");
    return value != nullptr && std::strcmp(value, "skip") == 0;
#else
    return false;
#endif
}

/* Test-only NEGATIVE CONTROL. When armed, the fail-safe path deliberately
 * drops the exact callback wrapper after an uncertain release instead of
 * moving it into its retention slot. That reintroduces precisely the defect
 * the corrective task forbids, so the regressions can demonstrate they detect
 * it rather than passing vacuously. Compiled out in a non-test build. */
bool drop_failed_buffer_failpoint() noexcept
{
#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
    const char *value = std::getenv("AMS_MEL_TEST_DROP_FAILED_BUFFER");
    return value != nullptr && std::strcmp(value, "drop") == 0;
#else
    return false;
#endif
}

/* Test-only observation/barrier for release-executor transitions. The waiting
 * observation is nonblocking because it runs while CallbackState::mutex is
 * held. The post-failure barrier runs unlocked. */
void release_executor_wait_observed() noexcept
{
#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
    const char *base = std::getenv("AMS_MEL_TEST_RELEASE_EXECUTOR_BARRIER");
    if (!base) return;
    try { std::ofstream{std::string{base} + ".waiter.reached"} << "reached\n"; }
    catch (...) {}
#endif
}

void release_obligation_wait_observed() noexcept
{
#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
    const char *base = std::getenv("AMS_MEL_TEST_RELEASE_EXECUTOR_BARRIER");
    if (!base) return;
    try {
        std::ofstream{std::string{base} + ".close-obligation.reached"}
            << "reached\n";
    } catch (...) {}
#endif
}

void release_executor_failure_barrier() noexcept
{
#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
    const char *base = std::getenv("AMS_MEL_TEST_RELEASE_EXECUTOR_BARRIER");
    if (!base) return;
    try {
        const std::string prefix = std::string{base} + ".failure";
        if (!std::ifstream{prefix + ".arm"}.good()) return;
        std::ofstream{prefix + ".reached"} << "reached\n";
        for (unsigned attempt = 0; attempt < 15000U; ++attempt) {
            if (std::ifstream{prefix + ".release"}.good()) return;
            std::this_thread::sleep_for(std::chrono::milliseconds{1});
        }
    } catch (...) {}
#endif
}

bool surrender_release_executor_failpoint() noexcept
{
#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
    const char *value = std::getenv("AMS_MEL_TEST_SURRENDER_RELEASE_EXECUTOR");
    return value != nullptr && std::strcmp(value, "surrender") == 0;
#else
    return false;
#endif
}

bool omit_release_obligation_gate_failpoint() noexcept
{
#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
    const char *value = std::getenv("AMS_MEL_TEST_OMIT_RELEASE_OBLIGATION_GATE");
    return value != nullptr && std::strcmp(value, "omit") == 0;
#else
    return false;
#endif
}

bool premature_destruction_gate_failpoint() noexcept
{
#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
    const char *value = std::getenv("AMS_MEL_TEST_PREMATURE_DESTRUCTION_GATE");
    return value && std::strcmp(value, "premature") == 0;
#else
    return false;
#endif
}

bool suppress_discard_failure_failpoint() noexcept
{
#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
    const char *value = std::getenv("AMS_MEL_TEST_SUPPRESS_DISCARD_FAILURE");
    return value && std::strcmp(value, "suppress") == 0;
#else
    return false;
#endif
}

/* Publishes one permanent owner for a Buffer whose release() has NOT been
 * attempted and never will be, using the process-global preallocated reserve.
 * Allocation-free and noexcept. Returns false only when the reserve is
 * exhausted, in which case the caller drops a never-released wrapper, which is
 * safe: the provider's own wrapper destructor then performs its first and only
 * release. */
bool park_pre_release_buffer(const std::shared_ptr<irmel::Buffer>& buffer) noexcept
{
    if (!buffer) return true;
    RetainedBufferNode *parked = claim_reserved_node();
    if (parked == nullptr) return false;
    parked->buffer = buffer;
    RetainedBufferNode *head = retained_buffer_head.load(std::memory_order_relaxed);
    do { parked->next = head; }
    while (!retained_buffer_head.compare_exchange_weak(
        head, parked, std::memory_order_release, std::memory_order_relaxed));
    retained_buffer_count.fetch_add(1U, std::memory_order_acq_rel);
    return true;
}

/* Task 030B: the queued/snapshot representation owns the provider Buffer
 * itself instead of a payload-sized copy of its bytes.
 *
 *   metadata ownership        small Ada/C-shaped vectors and strings
 *   provider Buffer owner     buffer, checked out of the provider pool
 *   validated payload address payload, validated inside the callback
 *   validated payload size    payload_size, validated inside the callback
 *
 * There is deliberately no std::vector<std::uint8_t> pixels member: a
 * payload-sized byte vector whose purpose is to duplicate the provider image
 * is exactly what this task removes. The only vectors here are small metadata
 * vectors whose length is bounded by the FrameHeader, not by the image size.
 *
 * While buffer is non-null the frame counts as one retained provider-buffer
 * lease in ImageStreamState::retained_frames and the provider cannot reuse
 * the underlying registered host bytes. */
struct QueuedFrame {
    ams_mel_ir_frame_snapshot_v1 view{};
    ams_mel_ir_representation_v1 representation{};
    ams_mel_ir_frame_storage_bounds_v1 storage_bounds{};
    std::string location_key;
    std::string location_system_name;
    std::vector<std::uint32_t> flags;
    std::vector<ams_mel_ir_sensor_inertial_state_v1> inertial;
    std::vector<ams_mel_ir_sensor_nav_state_v1> nav;
    /* Retained provider buffer. Destroying this shared_ptr is NOT a release:
     * the published release() protocol must be invoked deliberately. */
    std::shared_ptr<irmel::Buffer> buffer;
    /* Index of this frame's dedicated retention slot in
     * CallbackState::retention_slots, acquired in the provider callback before
     * the frame was accepted and therefore before release() can ever be
     * attempted for it. Never no_retention_slot while buffer is non-null:
     * a frame with no slot is never accepted and never released. */
    std::size_t retention{no_retention_slot};
    const std::uint8_t *payload{};
    std::size_t payload_size{};

    void bind() noexcept
    {
        view.contributing_sensor.location.key = {location_key.data(), location_key.size()};
        view.contributing_sensor.location.system_name =
            {location_system_name.data(), location_system_name.size()};
        view.image_flags = {flags.data(), flags.size()};
        view.sensor_inertial_states = {inertial.data(), inertial.size()};
        view.sensor_nav_states = {nav.data(), nav.size()};
        /* Borrowed span directly over provider Buffer::getImageAddress(). */
        view.pixels = {payload, payload_size};
    }
};

ams_mel_ir_directional_v1 directional(const irmel::IR_Directional& value) noexcept
{ return {value.getX(), value.getY(), value.getZ()}; }
ams_mel_ir_quaternion_v1 quaternion(const irmel::Quaternion& value) noexcept
{ return {value.getQuaternionX(), value.getQuaternionY(), value.getQuaternionZ(), value.getQuaternionW()}; }
ams_mel_ir_nav_error_v1 nav_error(const irmel::NavError& value) noexcept
{ return {value.getX(), value.getY(), value.getZ(), value.getW()}; }
ams_mel_euler_v1 euler(const mel::Euler& value) noexcept
{ return {value.getRoll(), value.getPitch(), value.getYaw()}; }

template<typename EulerGetter, typename QuaternionGetter>
ams_mel_ir_orientation_v1 orientation(EulerGetter get_euler,
                                      QuaternionGetter get_quaternion)
{
    try {
        return {AMS_MEL_IR_ORIENTATION_EULER, euler(get_euler()), {}};
    } catch (const std::bad_variant_access&) {
        return {AMS_MEL_IR_ORIENTATION_QUATERNION, {}, quaternion(get_quaternion())};
    }
}

/* Converts only the small FrameHeader metadata. The bulk payload is recorded
 * as the already-validated provider address/length pair; nothing
 * payload-sized is allocated or copied. Task 030A's frame.pixels.assign() was
 * removed here. */
QueuedFrame snapshot_frame(const irmel::FrameHeader& header, const std::uint8_t *pixels,
                           const layout::Representation& representation)
{
#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
    if (const char *failure = std::getenv("AMS_MEL_TEST_FRAME_COPY_FAILURE");
        failure != nullptr && std::strcmp(failure, "allocation") == 0) {
        (void)unsetenv("AMS_MEL_TEST_FRAME_COPY_FAILURE");
        throw std::bad_alloc{};
    }
#endif
    QueuedFrame frame;
    const auto image_type = static_cast<std::uint32_t>(header.getImageType());
    const auto image_flip = static_cast<std::uint32_t>(header.getImageFlip());
    if (image_type > 2U || image_flip > 3U) throw std::runtime_error("invalid image enum");
    frame.view.system_time_ns = header.getSystemTime().count();
    frame.view.integration_time_ns = header.getIntegrationTime().count();
    const auto& reported = representation.reported;
    const auto& agreed = representation.agreed;
    const auto profile = agreed.sample == layout::Sample::ieee_float ? AMS_MEL_IR_TIGHT_F32 :
        agreed.storage_bits == 8 ? AMS_MEL_IR_TIGHT_U8 : AMS_MEL_IR_TIGHT_U16;
    frame.representation = {{profile,
        reported.bit_depth, static_cast<std::uint32_t>(agreed.order),
        static_cast<std::uint32_t>(agreed.alignment)}, agreed.row_pitch_bytes};
    frame.view.width = reported.width; frame.view.height = reported.height;
    frame.view.bits_per_pixel = reported.bits_per_pixel; frame.view.number_of_bands = reported.bands;
    frame.view.horizontal_fov_rad = header.getHorizontalFieldOfView();
    frame.view.vertical_fov_rad = header.getVerticalFieldOfView();
    const auto& sensor = header.getFace(); const auto& location = sensor.first;
    frame.view.contributing_sensor.location.offset_x_m = location.getOffsetX();
    frame.view.contributing_sensor.location.offset_y_m = location.getOffsetY();
    frame.view.contributing_sensor.location.offset_z_m = location.getOffsetZ();
    frame.location_key = location.getLocationId().getKey();
    frame.location_system_name = location.getLocationId().getSystemName();
    if (!valid_utf8(frame.location_key) || !valid_utf8(frame.location_system_name))
        throw std::runtime_error("invalid contributing sensor string");
    frame.view.contributing_sensor.sensor_id = sensor.second;
    frame.view.pixel_format = static_cast<std::uint32_t>(reported.format);
    frame.view.frame_id = header.getFrameID(); frame.view.subframe_id = header.getSubframeID();
    frame.view.subframe_total = header.getSubframeTotal(); frame.view.image_type = image_type;
    frame.view.image_flip = image_flip;
    for (const auto flag : header.getFlags()) {
        const auto value = static_cast<std::uint32_t>(flag);
        if (value > 3U) throw std::runtime_error("invalid image flag");
        frame.flags.push_back(value);
    }
    frame.view.dither_row = header.getDitherRow(); frame.view.dither_column = header.getDitherCol();
    frame.view.row_offset = header.getRowOffset(); frame.view.column_offset = header.getColumnOffset();
    for (const auto& state : header.getSensorInertialState()) {
        frame.inertial.push_back({state.getSystemTime().count(), quaternion(state.getQ_xyzw()),
            quaternion(state.getQECEF_xyzw()), directional(state.getSensorPosition()),
            directional(state.getSensorVelocity()), {state.getUncertainties().getSensorUncertainties(),
            state.getUncertainties().getPlatformUncertainties()}});
    }
    for (const auto& state : header.getSensorNavState()) {
        const auto coordinate = static_cast<std::uint32_t>(state.getCoordinateSystem());
        if (coordinate > 3U) throw std::runtime_error("invalid coordinate system");
        frame.nav.push_back({directional(state.getPosition()), nav_error(state.getPositionError()),
            directional(state.getVelocity()), nav_error(state.getVelocityError()),
            directional(state.getAccel()), nav_error(state.getAccelError()),
            orientation([&state]() -> const mel::Euler& { return state.getEulerOrientation(); },
                        [&state]() -> const irmel::Quaternion& { return state.getQuaternionOrientation(); }),
            nav_error(state.getOrientationError()),
            orientation([&state]() -> const mel::Euler& { return state.getEulerOrientationVel(); },
                        [&state]() -> const irmel::Quaternion& { return state.getQuaternionOrientationVel(); }),
            nav_error(state.getOrientationVelError()),
            orientation([&state]() -> const mel::Euler& { return state.getEulerOrientationAccel(); },
                        [&state]() -> const irmel::Quaternion& { return state.getQuaternionOrientationAccel(); }),
            nav_error(state.getOrientationAccelError()), coordinate});
    }
    frame.view.band_index = reported.band_index;
    /* Zero-copy: retain the validated provider image address and length. The
     * caller attaches the provider Buffer owner before enqueueing. */
    frame.payload = pixels;
    frame.payload_size = representation.payload_bytes;
    frame.bind();
    return frame;
}

} // namespace

using namespace ams::iface;

enum class Lifecycle {
    Attached,
    Starting,
    Running,
    Disabling,
    Stopping,
    Stopped,
    Failed
};

namespace {
/* Called with the teardown mutex held. Stop never consumes the public owner.
 * Close's distinct disposition is committed by the existing Close handoff. */
void publish_image_detach(ImageStreamState& state) noexcept
{
    auto value = state.detach_snapshot;
    value.disable_failed = state.disable_failed || state.cleanup_disable_failed;
    const auto publish = [&](std::shared_ptr<void>& cell, std::uint32_t disposition) {
        if (!cell) return;
        value.owner_disposition = disposition;
        try { ams_mel::internal::publish_detach(cell, value); }
        catch (...) {} // Observation must not interfere with cleanup or retention.
        if (value.cleanup_state != AMS_MEL_IR_DETACH_CLEANUP_PENDING) cell.reset();
    };
    publish(state.stop_detach_observer, AMS_MEL_IR_DETACH_OWNER_RETAINED);
    if (state.public_owner_closed)
        publish(state.detach_observer, AMS_MEL_IR_DETACH_OWNER_CONSUMED);
}

void image_detach_blocked(ImageStreamState& state, bool uncertain = false) noexcept
{
    /* An in-flight cleanup publishes its own exact provider outcome, including
     * any release uncertainty encountered at the post-drain recheck. */
    if ((!state.detach_observer && !state.stop_detach_observer) || state.cleanup_in_progress ||
        (state.detach_snapshot.cleanup_state != AMS_MEL_IR_DETACH_CLEANUP_PENDING &&
         state.detach_snapshot.cleanup_state != AMS_MEL_IR_DETACH_CLEANUP_NOT_OBSERVED)) return;
    if (uncertain) state.detach_snapshot.detach_state = AMS_MEL_IR_DETACH_UNCERTAIN;
    else state.detach_snapshot.detach_state = AMS_MEL_IR_DETACH_NO_ATTEMPT;
    state.detach_snapshot.cleanup_state = uncertain ? AMS_MEL_IR_DETACH_CLEANUP_UNCERTAIN
                                                    : AMS_MEL_IR_DETACH_CLEANUP_RETAINED;
    publish_image_detach(state);
}

/* Existing fail-closed paths whose request accounting can no longer prove a
 * cleanup owner. Keep retention independent of observer synchronization. */
void retain_image_with_uncertain_cleanup(const std::shared_ptr<ImageStreamState>& state) noexcept;
} // namespace

struct ImageReleaseEvents {
    explicit ImageReleaseEvents(std::size_t capacity) : queue(capacity) {}
    ams_mel::internal::ReleaseEvents<ams_mel_ir_image_release_event_v1> queue;
};

struct CallbackState {
    explicit CallbackState(layout::Acquisition profile = {}) : acquisition{profile} {}
    const layout::Acquisition acquisition;
    struct Checkout {
        std::shared_ptr<irmel::Buffer> buffer;
        std::size_t retention{no_retention_slot};
    };
    bool checkout_installed{}, checkout_open{}, checkout_started{};
    std::size_t checkout_head{}, checkout_size{};
    std::vector<Checkout> checkouts;
    ams_mel_ir_image_checkout_counters_v1 checkout_counters{};
    struct DeferredRelease {
        std::shared_ptr<irmel::Buffer> buffer;
        bool already_counted{};
        std::uint32_t reason{};
    };
    static constexpr std::size_t application_limit = 16U;
    std::mutex mutex;
    std::weak_ptr<ImageReleaseEvents> release_observer;

    // Caller holds mutex. Poll never acquires this mutex, and a publisher
    // never waits for Poll. The single producer critical section also
    // serializes saturating updates to the atomic loss count.
    void observe_release(std::uint32_t reason, bool attempted,
                         ams_mel_ir_release_result_v1 result) noexcept
    {
        if (!reason) return; // Explicit closes are not automatic returns.
        if (const auto observer = release_observer.lock())
            observer->queue.publish({reason, attempted ? 1U : 0U, result});
    }

    void observe_unattempted(std::uint32_t reason) noexcept
    {
        observe_release(reason, false, {AMS_MEL_IR_RELEASE_UNCERTAIN, 0, 0, 0});
    }
    std::condition_variable ready;
    std::deque<QueuedFrame> queue;
    std::size_t capacity{};
    bool accepting{false};
    std::uint64_t acquisition_epoch{}; // protected by mutex, never wraps
    bool control_only{false};
    Lifecycle lifecycle{Lifecycle::Attached};
    ams_mel_ir_stream_counters_v1 counters{};
    std::vector<layout::HostRange> registered_ranges;
    std::atomic<std::size_t> callbacks_in_flight{0U};
    /* Task 030B outstanding provider-buffer accounting. Counts provider
     * Buffer objects currently withheld from provider reuse by bridge logic:
     * queued frames plus live frame snapshots. It lives here, beside the
     * queue, because the provider callback increments it, but it is emphatically
     * NOT derived from queue.size(): a snapshot outlives its queue entry and
     * several snapshots may be outstanding at once. Guarded by mutex.
     *
     * Transitions:
     *
     *   accepted into the receive queue        +1
     *   queue-full rejection                    0  (released in the callback)
     *   malformed/unsupported rejection         0  (released in the callback)
     *   not-accepting rejection                 0  (released in the callback)
     *   queue -> snapshot handoff          unchanged
     *   legacy Receive copy + release          -1
     *   snapshot/lease close + release         -1
     *   queue discard during Close + release   -1
     *
     * Uncertain release, i.e. release() returned non-Success or threw, is the
     * corrective (PR #42 second review) transition and is documented exactly:
     *
     *   uncertain release of an ACCEPTED frame        unchanged (stays counted)
     *   uncertain release of a REJECTED frame              +1 (becomes counted)
     *
     * Both end in the same state -- the buffer is counted in retained_frames
     * forever and is never decremented -- so physical teardown for this graph
     * is permanently blocked either way. The asymmetry exists only because a
     * rejected frame was never counted in the first place: the callback
     * rejection paths release the buffer before queue acceptance, so an
     * uncertain result there must ADD the permanent obligation that the
     * accepted path already holds. This is not counter fudging: the
     * post-condition "an uncertain buffer contributes exactly one
     * never-removed unit to retained_frames" holds uniformly.
     *
     * Physical provider teardown is deferred while this is nonzero. */
    std::size_t retained_frames{};

    /* Task 030B corrective (PR #42 second review): stream-owned preallocated
     * emergency ownership for provider Buffers whose release() left ownership
     * uncertain.
     *
     * Sized from the maximum combined pool before attachment, so it is complete
     * before any provider callback can run. Each element is an empty
     * shared_ptr; moving a shared_ptr<Buffer> into an existing empty element
     * allocates nothing and cannot throw.
     *
     * free_retention_slots lists the indices currently available. acquire and
     * return are both O(1) and allocation-free (pop_back/push_back on a vector
     * whose capacity was reserved before attach). Guarded by mutex. */
    std::vector<std::shared_ptr<irmel::Buffer>> retention_slots;
    std::vector<std::size_t> free_retention_slots;

    /* CORRECTIVE (PR #43 review). Provider release execution is serialized.
     *
     * Why a second pool is required, and why buffer_count alone never bounded
     * the first one:
     *
     *   retention_slots is indexed by PER-CALLBACK Buffer WRAPPER generation,
     *   not by physical buffer. The provider's published contract makes the
     *   physical buffer reusable as soon as release() succeeds, and pinned
     *   Squall publishes it INSIDE release(), before that call returns and
     *   therefore before the bridge can possibly have finished any bookkeeping
     *   for it. So for one physical buffer there can legitimately be two live
     *   wrapper generations at once:
     *
     *       generation N   release() in progress, provider already republished
     *       generation N+1 a brand new callback for that same physical buffer
     *
     *   Holding generation N's slot across the provider call and returning it
     *   only afterwards therefore made a HEALTHY provider look non-conforming:
     *   with buffer_count slots all occupied, generation N+1 found an empty
     *   free list and the stream was poisoned. Physical buffer_count bounds
     *   simultaneous CHECKOUTS; it does not bound overlapping wrapper
     *   ownership.
     *
     * The corrected protocol keeps the two obligations in two disjoint pools:
     *
     *   retention_slots      HOLD ownership. Occupied exactly while the bridge
     *                        holds a buffer it has not yet started releasing:
     *                        queued frames and live snapshots. Bounded by
     *                        buffer_count, because each one is a distinct
     *                        physical checkout.
     *   operation owner      local exact wrapper for the admitted provider call,
     *                        paired with one reserved uncertain-owner slot.
     *   deferred_releases    callback-side obligations that reentered an active
     *                        release and therefore cannot wait for it. There are
     *                        buffer_count slots because each deferred obligation
     *                        still withholds one distinct physical checkout.
     *
     * Admission reserves one exact uncertain-owner slot and establishes the
     * independent executor permit before the provider call. It returns the hold
     * slot in the same critical section. Success recycles the uncertain slot and
     * destroys the local wrapper unlocked; failure leaves the exact wrapper in
     * its reserved slot permanently. */
    /* Execution ownership is deliberately independent of the current wrapper.
     * It remains true across result publication, unlocked wrapper destruction,
     * and every deferred-to-active handoff. */
    bool release_executor_owned{false};
    std::vector<std::shared_ptr<irmel::Buffer>> uncertain_slots;
    std::vector<std::size_t> free_uncertain_slots;
    std::vector<DeferredRelease> deferred_releases;
    std::vector<std::size_t> free_deferred_releases;
    std::vector<std::size_t> pending_deferred_releases;
    std::condition_variable release_ready;
    std::size_t release_obligations{};

    // Unpublished state only. Never rebuild free lists over live obligations.
    void prepare_slots(std::size_t slots)
    {
        retention_slots.resize(slots);
        uncertain_slots.resize(slots);
        deferred_releases.resize(slots);
        free_retention_slots.reserve(slots);
        free_uncertain_slots.reserve(slots);
        free_deferred_releases.reserve(slots);
        pending_deferred_releases.reserve(slots);
        for (std::size_t i = 0; i < slots; ++i) {
            free_retention_slots.push_back(i);
            free_uncertain_slots.push_back(i);
            free_deferred_releases.push_back(i);
        }
    }

    // Called with the lifecycle mutex held. One outstanding checkout anywhere
    // freezes membership: a wrapper need not share the original control block.
    bool pool_idle() const noexcept
    {
        return !callbacks_in_flight.load(std::memory_order_acquire) && !retained_frames &&
            !release_obligations && !release_executor_owned &&
            !uncertain_release.load(std::memory_order_acquire);
    }

    /* Acquires one dedicated retention (HOLD) slot, or no_retention_slot when
     * the pool is exhausted. Caller must hold mutex. Allocation-free. */
    std::size_t acquire_retention_slot() noexcept
    {
        // Reserve for growth without granting more checkouts than the live
        // pool. In particular, immediate reuse still requires the previous
        // generation to hand off its HOLD slot before calling release().
        if (!control_only && accepting &&
            retention_slots.size() - free_retention_slots.size() >= registered_ranges.size())
            return no_retention_slot;
        if (free_retention_slots.empty() || exhaust_retention_slots_failpoint())
            return no_retention_slot;
        const std::size_t index = free_retention_slots.back();
        free_retention_slots.pop_back();
        return index;
    }

    /* Returns a HOLD slot so it can serve the next callback. Caller must hold
     * mutex. Allocation-free because free_retention_slots never exceeds its
     * reserved capacity. */
    void return_retention_slot(std::size_t index) noexcept
    {
        if (index == no_retention_slot || index >= retention_slots.size()) return;
        retention_slots[index].reset();
        if (free_retention_slots.size() < free_retention_slots.capacity())
            free_retention_slots.push_back(index);
    }

    bool defer_release(const std::shared_ptr<irmel::Buffer>& buffer,
                       std::size_t hold_slot, bool already_counted, std::uint32_t reason) noexcept
    {
        if (free_deferred_releases.empty()) {
            observe_unattempted(reason);
            if (control_only) {
                park_buffer(buffer);
                uncertain_release.store(true, std::memory_order_release);
                if (!already_counted) ++retained_frames;
                increment(checkout_counters.releases_uncertain);
                lifecycle = Lifecycle::Failed;
                ready.notify_all();
                if (auto state = owner.lock()) {
                    image_stream_retain_failed(state);
                    image_detach_blocked(*state);
                }
            }
            return false;
        }
        const std::size_t index = free_deferred_releases.back();
        free_deferred_releases.pop_back();
        deferred_releases[index].buffer = buffer;
        deferred_releases[index].already_counted = already_counted;
        deferred_releases[index].reason = reason;
        pending_deferred_releases.push_back(index);
        ++release_obligations;
        if (!skip_release_handoff_failpoint()) return_retention_slot(hold_slot);
        return true;
    }

    bool park_buffer(const std::shared_ptr<irmel::Buffer>& buffer) noexcept
    {
        const bool parked = park_pre_release_buffer(buffer);
        /* No finite bridge can retain infinitely many hostile deliveries.
         * Fail-stop rather than destroy an unreturned opaque checkout when
         * the process-wide 64-owner emergency reserve is exhausted. Existing
         * Mono8 policy is intentionally unchanged. */
        if (control_only && !parked) std::abort();
        return parked;
    }

    bool release_buffer(std::shared_ptr<irmel::Buffer> buffer,
                        std::size_t hold_slot, bool already_counted,
                        bool callback_side,
                        ams_mel_ir_release_result_v1 *observation = nullptr,
                        std::uint32_t reason = 0) noexcept;

    /* Set as soon as any Buffer belonging to this stream reaches uncertain
     * ownership, from ANY path including a callback-side rejection. It is an
     * atomic rather than mutex-guarded state deliberately: publishing it
     * cannot fail, so physical teardown stays blocked even if every subsequent
     * lock acquisition or allocation on the fail-safe path fails. Physical
     * teardown requires requests == 0, retained_frames == 0,
     * release_obligations == 0, and !uncertain_release. */
    std::atomic<bool> uncertain_release{false};

    /* Weak back-pointer to the owning ImageStreamState, established during
     * stream construction, so a callback-side uncertain release can invoke the
     * same graph-retention policy as snapshot/lease release. Weak because
     * ImageStreamState owns this CallbackState; the strong retention that
     * actually keeps the graph alive is image_stream_retain_failed(). */
    std::weak_ptr<ImageStreamState> owner;

    /* THE single uncertain-ownership policy, shared by the callback rejection
     * paths and by the accepted-frame release paths.
     *
     * Ordering is deliberate and each step is strictly weaker than the last:
     *
     *   1. publish uncertain_release and move the exact callback shared_ptr
     *      into this frame's dedicated preallocated slot. Allocation-free,
     *      lock-free, and cannot throw: the slot was constructed before attach, is
     *      owned exclusively by this frame, and retention_slots is never
     *      resized or cleared again. This alone guarantees the wrapper is
     *      never destroyed, so no destructor-driven second release can occur,
     *      and it alone blocks physical teardown.
     *   2. retain the whole provider graph, so registered host storage,
     *      ImageStreamState, the provider channel and the provider library
     *      survive for process lifetime.
     *   3. best-effort bookkeeping: poison the lifecycle and publish the
     *      retained_frames transition. Failure here changes nothing about
     *      safety.
     *
     * already_counted is true for a frame that was accepted into the queue and
     * therefore already contributes one unit to retained_frames, and false for
     * a frame rejected in the callback before acceptance, which must now start
     * contributing one. release() is never retried on any path. */
    void retain_uncertain_buffer(std::shared_ptr<irmel::Buffer> buffer,
                                 std::size_t slot, bool already_counted) noexcept
    {
        uncertain_release.store(true, std::memory_order_release);
        /* CORRECTIVE: `slot` is now a RELEASE slot index, and the wrapper is
         * ALREADY stored there by admission, strictly before release()
         * was attempted. Permanent ownership therefore requires no action at
         * all here beyond NOT returning the slot -- it is simply never
         * recycled. The store below is redundant in the normal path and is
         * kept only so the negative control can still remove it.
         *
         * Emergency ownership is allocated BEFORE the release, never after it
         * failed, which is the property invariant B demands. */
        if (slot != no_retention_slot && slot < uncertain_slots.size()) {
            if (drop_failed_buffer_failpoint())
                uncertain_slots[slot].reset();
            else
                uncertain_slots[slot] = std::move(buffer);
        }
        if (auto state = owner.lock()) image_stream_retain_failed(state);
        try {
            std::lock_guard lock{mutex};
            if (!already_counted) ++retained_frames;
            if (control_only) increment(checkout_counters.releases_uncertain);
            lifecycle = Lifecycle::Failed;
            accepting = false;
            ready.notify_all();
            if (auto state = owner.lock()) image_detach_blocked(*state);
            /* Deterministically forces the historical allocating-park failure
             * at exactly the point where the old design could still lose the
             * wrapper. By now the wrapper is already owned by its slot. */
            failed_buffer_park_allocation_failpoint();
        } catch (...) {
            /* Safety is already established by steps 1 and 2. */
        }
    }

    void image(const irmel::Channel& source, const irmel::FrameHeader& header,
               std::shared_ptr<irmel::Buffer> incoming) noexcept
    {
        /* Task 030B checked-out-buffer state machine. Exactly one of the
         * following happens to every Buffer the provider hands the bridge:
         *
         *   malformed / unsupported  -> release() here
         *   not accepting            -> release() here
         *   queue full               -> count DROP, release() here
         *   accepted                 -> retained; release() happens later, in
         *                               legacy Receive, snapshot close, or
         *                               Close-time queue discard
         *
         * The releaser below owns the "release here" arm only. When the frame
         * is accepted, ownership is disarmed by clearing release.value, so the
         * callback releaser and the later lease owner can never both release
         * the same accepted buffer.
         *
         * Corrective (PR #42 second review): the releaser carries this frame's
         * dedicated preallocated retention slot index, and on an uncertain
         * result it invokes retain_uncertain_buffer(), exactly the policy the
         * accepted-frame lease/Receive/discard paths use. That establishes,
         * atomically with respect to teardown:
         *
         *   - the exact callback wrapper is owned by the slot indefinitely, so
         *     no destructor-driven second release() can occur;
         *   - uncertain_release is published and retained_frames gains the
         *     permanent unit this rejected frame never had, so a later
         *     Stop/Close can no longer observe requests == 0 and
         *     retained_frames == 0 and tear the provider graph down;
         *   - image_stream_retain_failed() keeps ImageStreamState, the
         *     registered host storage, and the provider library alive.
         *
         * If no slot could be acquired at all -- only possible for a
         * non-conforming provider handing out more simultaneous buffers than
         * it registered -- release() is deliberately NOT attempted, because an
         * uncertain result could then not be owned. See the acquisition site
         * below. */
        struct Releaser {
            CallbackState& state;
            std::shared_ptr<irmel::Buffer> value;
            std::size_t retention{no_retention_slot};
            std::uint32_t reason{AMS_MEL_IR_IMAGE_RELEASE_CALLBACK_REJECTED};
            ~Releaser() noexcept
            {
                if (!value) return;
                (void)state.release_buffer(std::move(value), retention, false, true, nullptr, reason);
            }
        } release{*this, std::move(incoming), no_retention_slot};
        const auto& buffer = release.value;
        std::uint64_t epoch{};
        bool acquisition_admitted = false;

        try {
            if (control_only) {
                std::lock_guard lock{mutex};
                increment(checkout_counters.callbacks_received);
            }
            /* A null Buffer is rejected BEFORE any retention slot is acquired
             * (PR #42 third-review corrective).
             *
             * Emergency ownership only ever exists for an object that exists.
             * The Releaser destructor returns immediately when value is null,
             * so it can never recycle a slot it was given for a null Buffer;
             * acquiring one here would therefore consume a stream-sized,
             * never-recycled retention slot for every null callback, and a
             * provider emitting more than buffer_count of them would starve a
             * later valid frame out of the emergency ownership the corrective
             * design requires it to have. There is also nothing to own: no
             * release() is possible or owed for a Buffer that does not exist.
             *
             * This arm is a plain malformed/unsupported rejection. */
            if (!buffer) {
                std::lock_guard lock{mutex};
                observe_release(AMS_MEL_IR_IMAGE_RELEASE_MALFORMED, false, {});
                increment(counters.frames_received);
                increment(counters.malformed_or_unsupported_frames);
                if (control_only) increment(checkout_counters.callbacks_rejected);
                return;
            }
            {
                std::lock_guard lock{mutex};
                increment(counters.frames_received);
                /* Acquire this frame's dedicated retention slot while it is
                 * still in a normal-success state, strictly before any
                 * release() for this buffer can be attempted. Allocation-free:
                 * the slot objects and the free list were built before attach. */
                release.retention = acquire_retention_slot();
                epoch = acquisition_epoch;
                acquisition_admitted = accepting;
            }
            if (release.retention == no_retention_slot) {
                /* No slot: a non-conforming provider has more buffers
                 * simultaneously outstanding than it registered. Refuse to
                 * release, because an uncertain result could not be owned.
                 * Disarm the releaser and park the buffer instead. This runs
                 * BEFORE any release() for it, so even if the process-global
                 * reserve is also exhausted and the wrapper is dropped, the
                 * wrapper's own destructor performs its FIRST release rather
                 * than a forbidden retry -- never a retry after a failure.
                 *
                 * Ownership is then permanently withheld from the provider,
                 * which is exactly the same obligation an uncertain release
                 * creates, so it gets the same treatment: the graph is
                 * retained and physical teardown is permanently blocked, which
                 * keeps the registered host storage this buffer points at
                 * alive. */
                auto unattempted = std::move(release.value);
                (void)park_buffer(unattempted);
                {
                    std::lock_guard lock{mutex};
                    observe_unattempted(release.reason);
                    increment(counters.malformed_or_unsupported_frames);
                    if (control_only) increment(checkout_counters.callbacks_rejected);
                }
                retain_uncertain_buffer(std::move(unattempted), no_retention_slot, false);
                return;
            }
            /* Control and metadata do not establish a sample layout. Return an
             * unsolicited checkout through the same reentry-safe release engine,
             * without even querying its address or reading its FrameHeader.
             * Exhaustion/uncertain release retains the graph as for acquisition. */
            if (control_only) {
                std::lock_guard lock{mutex};
                const auto state = owner.lock();
                if (checkout_open && lifecycle == Lifecycle::Running && state &&
                    state->application_buffers.count && !state->application_buffers.operation &&
                    !state->application_buffers.uncertain && free_retention_slots.size() >= 2U) {
                    if (checkout_size < checkouts.size()) {
                        /* No allocation and no provider getter/header access. The
                         * releaser remains armed through the injected throw. */
                        enqueue_allocation_failpoint();
                        auto& item = checkouts[(checkout_head + checkout_size) % checkouts.size()];
                        item.retention = release.retention;
                        item.buffer = std::move(release.value);
                        release.retention = no_retention_slot;
                        ++checkout_size;
                        ++retained_frames;
                        increment(checkout_counters.checkouts_accepted);
                        ready.notify_all();
                        return;
                    }
                    release.reason = AMS_MEL_IR_IMAGE_RELEASE_QUEUE_OVERFLOW;
                    increment(checkout_counters.queue_overflow);
                } else if (checkout_open && lifecycle == Lifecycle::Running &&
                           free_retention_slots.size() < 2U) {
                    release.reason = AMS_MEL_IR_IMAGE_RELEASE_QUEUE_OVERFLOW;
                    increment(checkout_counters.queue_overflow);
                } else if (lifecycle != Lifecycle::Running || (checkout_installed && !checkout_open)) {
                    release.reason = AMS_MEL_IR_IMAGE_RELEASE_ADMISSION_STOPPED;
                }
                increment(checkout_counters.callbacks_rejected);
                increment(counters.malformed_or_unsupported_frames);
                return;
            }
            // No layout is required for disabled or registration-time reentry.
            // The armed releaser still returns the exact checkout once.
            if (!acquisition_admitted) {
                release.reason = AMS_MEL_IR_IMAGE_RELEASE_ADMISSION_STOPPED;
                return;
            }
            release.reason = AMS_MEL_IR_IMAGE_RELEASE_MALFORMED;
            // Open matched the capability depth; bpp comes only from this frame.
            const auto representation = acquisition.admit({header.getFormat(), acquisition.depth,
                header.getBitsPerPixel(), header.getWidth(), header.getHeight(),
                header.getNumBands(), header.getBandIndex()});
            if (!representation ||
                static_cast<std::uint32_t>(header.getImageType()) > 2U ||
                static_cast<std::uint32_t>(header.getImageFlip()) > 3U) {
                std::lock_guard lock{mutex};
                increment(counters.malformed_or_unsupported_frames);
                return;
            }
            void *const base_pointer = buffer->getBufferAddress();
            void *const image_pointer = buffer->getImageAddress();
            const std::int64_t signed_size = buffer->getSize();
            if (base_pointer == nullptr || image_pointer == nullptr || signed_size < 0) {
                std::lock_guard lock{mutex};
                increment(counters.malformed_or_unsupported_frames);
                return;
            }
            const auto base = reinterpret_cast<std::uintptr_t>(base_pointer);
            const auto image = reinterpret_cast<std::uintptr_t>(image_pointer);
            std::optional<layout::StorageBounds> bounds;
            {
                std::lock_guard lock{mutex};
                const auto graph = owner.lock();
                if (!graph || graph->channel.get() != &source) {
                    increment(counters.malformed_or_unsupported_frames);
                    return;
                }
                for (const auto& range : registered_ranges) {
                    bounds = layout::contains(range, base, signed_size, image,
                                              representation->payload_bytes);
                    if (bounds) break;
                }
                if (!bounds) {
                    increment(counters.malformed_or_unsupported_frames);
                    return;
                }
            }

            QueuedFrame frame = snapshot_frame(header,
                static_cast<const std::uint8_t *>(image_pointer), *representation);
            frame.storage_bounds = {bounds->allocation_bytes, bounds->buffer_capacity_bytes,
                                    bounds->buffer_offset_bytes, bounds->image_offset_bytes,
                                    bounds->image_bytes};

            std::lock_guard lock{mutex};
            /* Both rejection arms leave release.value armed, so the buffer is
             * handed straight back to the provider when this call returns. */
            // A callback crossing a complete Disable/Start must not enter the new queue epoch.
            if (!acquisition_admitted || !accepting || epoch != acquisition_epoch) {
                release.reason = AMS_MEL_IR_IMAGE_RELEASE_ADMISSION_STOPPED;
                return;
            }
            if (queue.size() >= capacity) {
                release.reason = AMS_MEL_IR_IMAGE_RELEASE_QUEUE_OVERFLOW;
                increment(counters.frames_dropped_queue_full);
                return;
            }
            /* Accepted. The bridge now owns a checked-out provider buffer.
             *
             * Exception-safety ordering (PR #42 third-review corrective).
             * std::deque::push_back MAY ALLOCATE AND THROW. The releaser must
             * therefore stay ARMED across the insertion, so a throwing enqueue
             * still funnels this buffer through the single bridge-controlled
             * release policy -- exactly one release(), and the uncertain-
             * ownership path with its dedicated retention slot if that release
             * fails -- instead of silently dropping an owned provider buffer.
             *
             *   1. prepare frame.retention, leaving frame.buffer empty;
             *   2. releaser stays armed (release.value / release.retention
             *      still describe this exact buffer and slot);
             *   3. queue.push_back(...)  <- the only throwing step;
             *   4. move the exact wrapper into the queue and disarm;
             *   5. publish retained_frames and notify the consumer.
             *
             * frame.retention is a COPY of release.retention until step 4, so
             * a throw leaves exactly one owner of the slot, the releaser, and
             * the discarded frame is destroyed without ever having released
             * anything. All of this happens under the mutex, so the queued
             * frame cannot be consumed between steps 3 and 4 and the two
             * owners can never both release. */
            frame.retention = release.retention;
            release.reason = AMS_MEL_IR_IMAGE_RELEASE_CALLBACK_REJECTED;
            enqueue_allocation_failpoint();
            queue.push_back(std::move(frame));
            queue.back().buffer = std::move(release.value);
            /* Insertion succeeded: the queue now owns the buffer and the slot.
             * Disarming is noexcept, so ownership transfer is complete. */
            release.retention = no_retention_slot;
            ++retained_frames;
            ready.notify_one();
        } catch (...) {
            std::lock_guard lock{mutex};
            increment(counters.malformed_or_unsupported_frames);
            if (control_only) increment(checkout_counters.callbacks_rejected);
        }
    }
};

bool CallbackState::release_buffer(std::shared_ptr<irmel::Buffer> buffer,
                                   std::size_t hold_slot, bool already_counted,
                                   bool callback_side,
                                   ams_mel_ir_release_result_v1 *observation,
                                   std::uint32_t reason) noexcept
{
    if (!buffer) return true;
    if (observation) observation->release_kind = AMS_MEL_IR_RELEASE_UNCERTAIN;
    bool original_result = true;
    bool original = true;
    bool attempted = false;
    try {
        std::unique_lock lock{mutex};
        if (exhaust_release_slots_failpoint()) {
            (void)park_buffer(buffer);
            observe_unattempted(reason);
            lock.unlock();
            retain_uncertain_buffer(std::move(buffer), no_retention_slot,
                                    already_counted);
            return false;
        }
        if (release_executor_owned) {
            if (callback_side) {
                /* A callback reentered from the executor's provider release.
                  * Waiting here would deadlock on its own enclosing call. The
                 * exact wrapper is instead transferred allocation-free into a
                 * preallocated deferred slot and the outer executor will drain
                 * it iteratively after returning from provider code. */
                return defer_release(buffer, hold_slot, already_counted, reason);
            }
            release_executor_wait_observed();
            release_ready.wait(lock, [this] { return !release_executor_owned; });
            if (uncertain_release.load(std::memory_order_acquire)) {
                /* An earlier release became uncertain. This call was never
                 * attempted; park its wrapper while the already-poisoned graph
                 * remains retained. This is not ordinary congestion. */
                (void)park_buffer(buffer);
                observe_unattempted(reason);
                return false;
            }
        }
        if (free_uncertain_slots.empty()) {
            (void)park_buffer(buffer);
            observe_unattempted(reason);
            return false;
        }
        const std::size_t first_slot = free_uncertain_slots.back();
        free_uncertain_slots.pop_back();
        uncertain_slots[first_slot] = buffer;
        release_executor_owned = true;
        ++release_obligations;
        if (!skip_release_handoff_failpoint()) return_retention_slot(hold_slot);
        std::shared_ptr<irmel::Buffer> operation = std::move(buffer);
        std::size_t operation_slot = first_slot;
        lock.unlock();

        for (;;) {
            bool ok = false;
            ams_mel_ir_release_result_v1 result{};
            attempted = true;
            try {
                const auto returned = operation->release();
                ok = returned == irmel::Return::Success;
                result = {ok ? AMS_MEL_IR_RELEASE_SUCCEEDED : AMS_MEL_IR_RELEASE_REFUSED,
                          1U, static_cast<std::uint32_t>(returned), 0U};
            } catch (...) {
                result.release_kind = AMS_MEL_IR_RELEASE_EXCEPTION;
            }
            if (original && observation) *observation = result;
            if (!ok) {
                if (original) original_result = false;
                lock.lock();
                const std::size_t failed_slot = operation_slot;
                std::shared_ptr<irmel::Buffer> failed_buffer =
                    uncertain_slots[failed_slot];
                /* Publish before dropping the final active-obligation count or
                 * releasing the teardown mutex. This closes the same
                 * post-callback-drain teardown window as every other uncertain
                 * release path. retain_uncertain_buffer repeats the store. */
                uncertain_release.store(true, std::memory_order_release);
                observe_release(std::exchange(reason, 0U), true, result);
                if (release_obligations != 0U) --release_obligations;
                if (surrender_release_executor_failpoint()) {
                    release_executor_owned = false;
                    release_ready.notify_all();
                }
                lock.unlock();
                release_executor_failure_barrier();
                retain_uncertain_buffer(std::move(failed_buffer), failed_slot,
                                        already_counted);
                operation.reset();
                lock.lock();
                if (pending_deferred_releases.empty()) {
                    release_executor_owned = false;
                    release_ready.notify_all();
                    lock.unlock();
                    return original_result;
                }
                const std::size_t index = pending_deferred_releases.back();
                pending_deferred_releases.pop_back();
                if (free_uncertain_slots.empty()) {
                    observe_unattempted(std::exchange(deferred_releases[index].reason, 0U));
                    if (park_buffer(deferred_releases[index].buffer)) {
                        deferred_releases[index].already_counted = false;
                        deferred_releases[index].buffer.reset();
                        free_deferred_releases.push_back(index);
                        if (release_obligations != 0U) --release_obligations;
                    }
                    release_executor_owned = false;
                    release_ready.notify_all();
                    lock.unlock();
                    return original_result;
                }
                operation = std::move(deferred_releases[index].buffer);
                operation_slot = free_uncertain_slots.back();
                free_uncertain_slots.pop_back();
                uncertain_slots[operation_slot] = operation;
                already_counted = deferred_releases[index].already_counted;
                reason = std::exchange(deferred_releases[index].reason, 0U);
                attempted = false;
                deferred_releases[index].already_counted = false;
                free_deferred_releases.push_back(index);
                original = false;
                lock.unlock();
                continue;
            }

            lock.lock();
            observe_release(std::exchange(reason, 0U), true, result);
            uncertain_slots[operation_slot].reset();
            free_uncertain_slots.push_back(operation_slot);
            if (premature_destruction_gate_failpoint()) {
                /* Negative control: expose the reviewed zero-count gap while
                 * retaining a separate local graph owner through destruction.
                 * The test observes premature cleanup; no dangling access is
                 * needed to demonstrate it. */
                if (already_counted && retained_frames != 0U) --retained_frames;
                if (release_obligations != 0U) --release_obligations;
                release_ready.notify_all();
            }
            lock.unlock();
            operation.reset();
            lock.lock();
            /* The executor and obligation protect the provider graph until
             * the last local wrapper reference has actually been destroyed.
             * A waiter can enter before notify_all, so its predicate must
             * not become true until after destruction. */
            if (!premature_destruction_gate_failpoint()) {
                if (already_counted && retained_frames != 0U) --retained_frames;
                if (release_obligations != 0U) --release_obligations;
            }
            if (control_only) increment(checkout_counters.releases_succeeded);
            release_ready.notify_all();
            if (pending_deferred_releases.empty()) {
                release_executor_owned = false;
                release_ready.notify_all();
                lock.unlock();
                return original_result;
            }

            /* Continue on this executor rather than recursively entering
             * release(). The deferred slot stays occupied until its exact
             * wrapper has moved into the local operation owner and reserved
             * uncertain slot. */
            const std::size_t index = pending_deferred_releases.back();
            pending_deferred_releases.pop_back();
            if (free_uncertain_slots.empty()) {
                observe_unattempted(std::exchange(deferred_releases[index].reason, 0U));
                if (park_buffer(deferred_releases[index].buffer)) {
                    deferred_releases[index].already_counted = false;
                    deferred_releases[index].buffer.reset();
                    free_deferred_releases.push_back(index);
                    if (release_obligations != 0U) --release_obligations;
                }
                release_executor_owned = false;
                release_ready.notify_all();
                lock.unlock();
                return original_result;
            }
            operation = std::move(deferred_releases[index].buffer);
            operation_slot = free_uncertain_slots.back();
            free_uncertain_slots.pop_back();
            uncertain_slots[operation_slot] = operation;
            already_counted = deferred_releases[index].already_counted;
            reason = std::exchange(deferred_releases[index].reason, 0U);
            attempted = false;
            deferred_releases[index].already_counted = false;
            free_deferred_releases.push_back(index);
            original = false;
            lock.unlock();
        }
    } catch (...) {
        (void)park_buffer(buffer);
        /* Defensive scope-exit repair. Provider exceptions are translated in
         * the inner call, and all normal bookkeeping is preallocated/noexcept;
         * nevertheless, never leave an admitted executor permanently claimed
         * if a mutex/library exception escapes an internal transition. Exact
         * operation/deferred wrappers remain in their reserved owners. */
        uncertain_release.store(true, std::memory_order_release);
        if (auto state = owner.lock()) image_stream_retain_failed(state);
        try {
            std::lock_guard lock{mutex};
            observe_release(reason, attempted, {AMS_MEL_IR_RELEASE_UNCERTAIN, 0, 0, 0});
            accepting = false;
            lifecycle = Lifecycle::Failed;
            release_executor_owned = false;
            ready.notify_all();
            release_ready.notify_all();
            if (auto state = owner.lock()) image_detach_blocked(*state);
        } catch (...) {}
        return false;
    }
}

bool claim_image_metadata(
    ImageStreamState& stream,
    const std::shared_ptr<ImageMetadataState>& state,
    std::shared_ptr<irmel::ImageChannel>& image_channel) noexcept
{
    std::lock_guard lock{stream.callback->mutex};
    if (!stream.image_channel || stream.callback->lifecycle == Lifecycle::Stopping ||
        stream.callback->lifecycle == Lifecycle::Stopped ||
        stream.callback->lifecycle == Lifecycle::Failed ||
        stream.image_metadata_attempted)
        return false;
    stream.image_metadata_attempted = true;
    stream.image_metadata = state;
    image_channel = stream.image_channel;
    return true;
}

bool claim_image_nuc(
    ImageStreamState& stream,
    const std::shared_ptr<NucState>& state,
    std::shared_ptr<irmel::ImageChannel>& image_channel) noexcept
{
    std::lock_guard lock{stream.callback->mutex};
    if (!stream.image_channel || stream.callback->lifecycle == Lifecycle::Stopping ||
        stream.callback->lifecycle == Lifecycle::Stopped ||
        stream.callback->lifecycle == Lifecycle::Failed ||
        stream.image_nuc_attempted)
        return false;
    stream.image_nuc_attempted = true;
    stream.image_nuc = state;
    image_channel = stream.image_channel;
    return true;
}

bool claim_image_camera_response(
    ImageStreamState& stream,
    const std::shared_ptr<CameraResponseState>& state,
    std::shared_ptr<irmel::ImageChannel>& image_channel) noexcept
{
    std::lock_guard lock{stream.callback->mutex};
    if (!stream.image_channel || stream.callback->lifecycle == Lifecycle::Stopping ||
        stream.callback->lifecycle == Lifecycle::Stopped ||
        stream.callback->lifecycle == Lifecycle::Failed ||
        stream.image_camera_response_attempted)
        return false;
    stream.image_camera_response_attempted = true;
    stream.image_camera_response = state;
    image_channel = stream.image_channel;
    return true;
}

bool claim_image_odm(
    ImageStreamState& stream,
    const std::shared_ptr<OdmState>& state,
    std::shared_ptr<irmel::ImageChannel>& image_channel) noexcept
{
    std::lock_guard lock{stream.callback->mutex};
    if (!stream.image_channel || stream.callback->lifecycle == Lifecycle::Stopping ||
        stream.callback->lifecycle == Lifecycle::Stopped ||
        stream.callback->lifecycle == Lifecycle::Failed ||
        stream.image_odm_attempted)
        return false;
    stream.image_odm_attempted = true;
    stream.image_odm = state;
    image_channel = stream.image_channel;
    return true;
}

extern "C" ams_mel_status_t ams_mel_ir_image_los3d_open(
    ams_mel_ir_stream *stream, std::size_t depth, ams_mel_ir_los3d **output,
    ams_mel_ir_return_t *registration, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    if (!stream || !stream->state) return AMS_MEL_INVALID_ARGUMENT;
    const auto state = stream->state;
    return open_los3d(state->los3d.advertised,
        [state](const auto& queue) -> std::shared_ptr<irmel::ImageChannel> {
            std::lock_guard lock{state->callback->mutex};
            const auto life = state->callback->lifecycle;
            if (!state->image_channel || state->los3d.queue ||
                (life != Lifecycle::Attached && life != Lifecycle::Running)) return {};
            state->los3d.queue = queue;
            ++state->requests;
            return state->image_channel;
        }, [state] { return finish_image_request(state); },
        depth, output, registration, out, capacity, required);
}

bool claim_image_candidates(ImageStreamState& stream, ImageCandidateSlot& slot,
    const std::shared_ptr<ams_mel_ir_track_metadata>& queue,
    std::shared_ptr<irmel::ImageChannel>& channel)
{
    std::lock_guard lock{stream.callback->mutex};
    const auto lifecycle = stream.callback->lifecycle;
    if (!stream.image_channel || slot.queue ||
        (lifecycle != Lifecycle::Attached && lifecycle != Lifecycle::Running)) return false;
    slot.queue = queue;
    channel = stream.image_channel;
    ++stream.requests;
    return true;
}

bool claim_image_los_quaternion(
    ImageStreamState& stream,
    const std::shared_ptr<LosQuaternionState>& state,
    std::shared_ptr<irmel::ImageChannel>& image_channel) noexcept
{
    std::lock_guard lock{stream.callback->mutex};
    if (!stream.image_channel || stream.callback->lifecycle == Lifecycle::Stopping ||
        stream.callback->lifecycle == Lifecycle::Stopped ||
        stream.callback->lifecycle == Lifecycle::Failed ||
        stream.image_los_quaternion_attempted)
        return false;
    stream.image_los_quaternion_attempted = true;
    stream.image_los_quaternion = state;
    image_channel = stream.image_channel;
    return true;
}

bool claim_navigation_submission(
    ImageStreamState& stream,
    std::shared_ptr<irmel::ImageChannel>& image_channel) noexcept
{
    std::lock_guard lock{stream.callback->mutex};
    const auto lifecycle = stream.callback->lifecycle;
    if (!stream.image_channel ||
        (lifecycle != Lifecycle::Attached && lifecycle != Lifecycle::Running))
        return false;
    image_channel = stream.image_channel;
    ++stream.requests;
    return true;
}

#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
extern "C" __attribute__((visibility("default"))) int ams_mel_test_navigation_requests(
    const ams_mel_ir_stream *owner, std::size_t *requests) noexcept
{
    try {
        if (!owner || !requests) return 0;
        std::lock_guard lock{owner->state->callback->mutex};
        *requests = owner->state->requests;
        return 1;
    } catch (...) { return 0; }
}
#endif

void release_navigation_submission(ImageStreamState& stream) noexcept
{
    std::lock_guard lock{stream.callback->mutex};
    if (stream.requests != 0U) --stream.requests;
}

bool finish_image_request(const std::shared_ptr<ImageStreamState>& stream,
                          void (*after_decrement)() noexcept) noexcept
{
    try {
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
        if (const char *failure = std::getenv("AMS_MEL_TEST_IMAGE_FINISH_FAILURE");
            failure && std::strcmp(failure, "exception") == 0)
            throw std::system_error{std::make_error_code(std::errc::resource_unavailable_try_again)};
#endif
        {
            std::lock_guard lock{stream->callback->mutex};
            if (stream->requests == 0U) throw std::logic_error{"Image request count underflow"};
            --stream->requests;
        }
        if (after_decrement) after_decrement();
        return finish_deferred_cleanup_from_external_owner(stream) != ImageCleanupOutcome::Failed;
    } catch (...) {
        retain_image_with_uncertain_cleanup(stream);
        return false;
    }
}

namespace {
bool discard_queued_frames(const std::shared_ptr<ImageStreamState>& state) noexcept;
void logical_stop(ImageStreamState& stream, bool failed) noexcept;

/* Close can run inside the provider operation (or on a thread it needs).
 * Transfer queue discard as well as teardown: neither a release nor a join
 * belongs on that Close stack. The operation's provider reference is already
 * gone, and its counted claim still protects storage during discard. */
bool finish_acquisition_transition(const std::shared_ptr<ImageStreamState>& state) noexcept
{
    try {
        bool discard;
        {
            std::lock_guard lock{state->callback->mutex};
            discard = state->public_owner_closed;
            state->acquisition_transition = false;
        }
        const bool discarded = !discard || discard_queued_frames(state);
        if (!discarded) image_stream_retain_failed(state);
        const bool finished = finish_image_request(state);
        return discarded && finished &&
            !state->callback->uncertain_release.load(std::memory_order_acquire);
    } catch (...) {
        retain_image_with_uncertain_cleanup(state);
        return false;
    }
}

/* The one Image capability policy, shared by the typed export and the common
 * Channel adapter: the provider image channel must exist and the lifecycle must
 * not be Stopping, Stopped, or Failed. The channel is copied under the callback
 * mutex and the provider is called unlocked, exactly as before. */
ams_mel_status_t image_capability(const std::shared_ptr<ImageStreamState>& state,
    ams_mel_ir_channel_capability **output, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    try {
        std::shared_ptr<irmel::ImageChannel> image_channel;
        {
            std::lock_guard lock{state->callback->mutex};
            if (!state->image_channel ||
                state->callback->lifecycle == Lifecycle::Stopping ||
                state->callback->lifecycle == Lifecycle::Stopped ||
                state->callback->lifecycle == Lifecycle::Failed)
                return AMS_MEL_PROVIDER_FAILED;
            image_channel = state->image_channel;
        }
        return ams_mel::internal::snapshot_capability(*image_channel, output,
                                                       out, capacity, required);
    } catch (...) {
        diagnostic("Image capability query failed", out, capacity, required);
        return AMS_MEL_PROVIDER_EXCEPTION;
    }
}
} // namespace

namespace ams_mel_common {
using namespace ams::iface;
CommonChannelAccess common_from_stream(const ams_mel_ir_stream *owner)
{
    return {owner->state,
        [](const std::shared_ptr<void>& erased) noexcept {
            return std::static_pointer_cast<ImageStreamState>(erased)->session->admission;
        },
        [](const std::shared_ptr<void>& erased, std::shared_ptr<irmel::Channel>& channel,
           CommonRequestClaim& claim) {
            const auto state = std::static_pointer_cast<ImageStreamState>(erased);
            std::lock_guard lock{state->callback->mutex};
            const auto lifecycle = state->callback->lifecycle;
            if (!state->image_channel ||
                (lifecycle != Lifecycle::Attached && lifecycle != Lifecycle::Running)) return false;
            channel = state->image_channel;
            ++state->requests;
            claim = CommonRequestClaim{state,
                [](const std::shared_ptr<void>& value) noexcept {
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
                    return finish_image_request(std::static_pointer_cast<ImageStreamState>(value),
                                                common_image_post_decrement_barrier);
#else
                    return finish_image_request(std::static_pointer_cast<ImageStreamState>(value));
#endif
                }, "deferred Image cleanup failed"};
            return true;
        },
        [](const std::shared_ptr<void>& erased, ams_mel_ir_channel_capability **output,
           char *out, std::size_t capacity, std::size_t *required) noexcept {
            return image_capability(std::static_pointer_cast<ImageStreamState>(erased),
                                    output, out, capacity, required);
        },
        [](const std::shared_ptr<void>& erased, const std::shared_ptr<CommsMetadataState>& queue) {
            auto state = std::static_pointer_cast<ImageStreamState>(erased);
            std::lock_guard lock{state->callback->mutex};
            const auto lifecycle = state->callback->lifecycle;
            if (state->comms_metadata_attempted ||
                (lifecycle != Lifecycle::Attached && lifecycle != Lifecycle::Running)) return false;
            state->comms_metadata_attempted = true;
            state->comms_metadata = queue;
            return true;
        },
        [](const std::shared_ptr<void>& erased, ams_mel_ir_return_t *result,
           char *out, std::size_t capacity, std::size_t *required) noexcept {
            auto state = std::static_pointer_cast<ImageStreamState>(erased);
            const bool acquisition = !state->control_only;
            const auto status = disable_attached(state, state->callback->mutex,
                state->callback->lifecycle, Lifecycle::Attached, Lifecycle::Running,
                Lifecycle::Disabling, Lifecycle::Failed, true,
                state->enable_attempted, state->disable_failed, state->requests, state->channel,
                [acquisition](const std::shared_ptr<ImageStreamState>& claimed) noexcept {
                    if (!acquisition) return finish_image_request(claimed);
                    claimed->callback->ready.notify_all();
                    return finish_acquisition_transition(claimed);
                }, retain_image_with_uncertain_cleanup, result,
                acquisition ? &state->acquisition_transition : &state->application_buffers.operation,
                acquisition, acquisition ? +[](ImageStreamState& claimed) noexcept {
                    claimed.acquisition_transition = true;
                    claimed.callback->accepting = false;
                } : nullptr);
            diagnostic(status == AMS_MEL_OK ? "" : "Image Disable failed or unavailable",
                       out, capacity, required);
            return status;
        } ,
        [](const std::shared_ptr<void>& erased, ams_mel_ir_buffer& buffer,
           bool removing, ams_mel_ir_return_t *result) noexcept {
            auto state = std::static_pointer_cast<ImageStreamState>(erased);
            return buffer_registration(state, state->callback->mutex, state->callback->lifecycle,
                Lifecycle::Attached, true, state->application_buffers, state->channel,
                buffer, removing, result,
                [](ams_mel_ir_buffer& object) noexcept {
                    auto owner = std::static_pointer_cast<ImageStreamState>(object.channel_owner);
                    return reconcile_buffer(object, owner->callback->mutex, owner->application_buffers,
                        [&] { return owner->callback->pool_idle(); });
                }, [&] {
                    return !state->acquisition_transition && state->callback->pool_idle() &&
                        (state->control_only || removing ||
                         (state->application_buffers.count < CallbackState::application_limit &&
                          buffer.storage.size() >= state->buffer_size));
                }, [](ImageStreamState& owner, const ams_mel_ir_buffer& object, bool remove) noexcept {
                    if (owner.control_only) return;
                    // Never use provider getters for allocation bounds. The
                    // public owner cannot close until reconciliation succeeds.
                    const auto base = reinterpret_cast<std::uintptr_t>(object.storage.data());
                    auto& ranges = owner.callback->registered_ranges;
                    if (remove) {
                        // A refused register may never have published a range.
                        std::erase_if(ranges, [base](const auto& r) { return r.base == base; });
                    } else {
                        ranges.push_back({base, object.storage.size()}); // reserved before attach
                    }
                });
        }};
}
} // namespace ams_mel_common

namespace {
/* Returns exactly one checked-out provider buffer to the provider and
 * publishes the resulting retained_frames transition.
 *
 * Locking discipline, per the updated single-lock invariant:
 *
 *   (caller already moved the Buffer owner out of the queue/snapshot)
 *   unlock: Buffer::release()       provider call, never under the mutex
 *   lock:   publish the count transition / fail-safe retention
 *
 * release() is called from the consumer/snapshot-close path, not necessarily
 * the original provider callback thread. The published irmel::Buffer
 * interface states no callback-thread affinity for release(), and pinned
 * Squall's RequeueBuffer::release() is an atomic one-shot guarded by a mutex,
 * so it is not callback-thread-affine there either. No stronger claim is made
 * for providers whose implementation has not been inspected.
 *
 * Failure semantics. A non-Success return or a thrown exception means the
 * hand-back of ownership is UNCERTAIN. The repository's fail-safe rule then
 * applies: the Buffer object, its registered host bytes, and the provider
 * library must not be destroyed, and retained_frames is deliberately NOT
 * decremented, which permanently defers physical teardown for this graph.
 * release() is never retried, because the published interface guarantees no
 * safe retry and pinned Squall makes release one-shot.
 *
 * Corrective (PR #42 second review). The authoritative owner of a failed
 * Buffer is this frame's dedicated retention slot in
 * CallbackState::retention_slots, which was constructed before attach, before any
 * provider callback and therefore long before this release() was attempted.
 * Moving the callback shared_ptr into that existing empty slot is
 * allocation-free and cannot throw, so the exact callback wrapper survives for
 * process lifetime even if every subsequent allocation and lock acquisition
 * fails. ImageStreamState::retained_failed_buffers is kept only as an
 * additional diagnostic record; safety never depends on it.
 *
 * `retention` must be a valid slot index whenever buffer is non-null. It
 * always is: a frame is only accepted, and therefore only ever reaches this
 * function, when its slot was acquired in the callback.
 *
 * Returns true when the provider accepted the release. */
bool release_retained_buffer(const std::shared_ptr<ImageStreamState>& state,
                             std::shared_ptr<irmel::Buffer> buffer,
                             std::size_t retention,
                             ams_mel_ir_release_result_v1 *observation,
                             std::uint32_t reason) noexcept
{
    /* Transfer the caller's owner, rather than keeping an outer copy that
     * could perform final destruction after release_buffer retires its permit.
     * Failed exact wrappers remain in their reserved uncertain slots. */
    return state->callback->release_buffer(
        std::move(buffer), retention, true, false, observation, reason);
}

/* Drains and releases every still-queued frame. Ownership is moved out under
 * the lock and every provider release() runs unlocked afterwards, so provider
 * code is never entered while the teardown mutex is held. */
bool discard_queued_frames(const std::shared_ptr<ImageStreamState>& state) noexcept
{
    std::deque<QueuedFrame> discarded;
    try {
        std::lock_guard lock{state->callback->mutex};
        discarded.swap(state->callback->queue);
    } catch (...) {
        return false;
    }
    bool ok = true;
    for (auto& frame : discarded)
        if (!release_retained_buffer(state, std::move(frame.buffer),
                                     frame.retention, nullptr, AMS_MEL_IR_IMAGE_RELEASE_QUEUE_DRAIN)) ok = false;
    return ok;
}

} // namespace

ImageCleanupOutcome finish_deferred_cleanup_from_external_owner(
    std::shared_ptr<ImageStreamState> state, bool close_public_owner, bool *deferred) noexcept
{
    if (!state) return ImageCleanupOutcome::NotRequired;
    try {
        for (;;) {
            auto& callback = *state->callback;
            {
                std::unique_lock lock{callback.mutex};
                state->cleanup_done.wait(lock, [&] { return !state->cleanup_in_progress; });
                if (state->application_buffers.count) return ImageCleanupOutcome::NotRequired;
                if (state->cleanup_complete)
                    return state->cleanup_ok ? ImageCleanupOutcome::Succeeded
                                             : ImageCleanupOutcome::Failed;
                if (state->disable_failed && !state->stop_requested &&
                    !state->public_owner_closed && !close_public_owner)
                    return ImageCleanupOutcome::NotRequired;
                const bool stopping = callback.lifecycle == Lifecycle::Stopping ||
                    callback.lifecycle == Lifecycle::Stopped ||
                    callback.lifecycle == Lifecycle::Failed || state->public_owner_closed;
                if (!stopping) return ImageCleanupOutcome::NotRequired;
                /* One independent-child predicate for snapshots and Navigation.
                 * Close publishes its transfer under this same lock: the last
                 * child's completion cannot fall between observation and handoff.
                 * Callback work is NEVER an independent cleanup owner. */
                if (state->requests != 0U || callback.retained_frames != 0U) {
                    if (deferred) *deferred = true;
                    if (close_public_owner) state->public_owner_closed = true;
                    return ImageCleanupOutcome::NotRequired;
                }
                if (callback.uncertain_release.load(std::memory_order_acquire)) {
                    image_detach_blocked(*state);
                    return ImageCleanupOutcome::Failed;
                }
                if (state->cleanup_failed) {
                    const bool retain = state->public_owner_closed;
                    lock.unlock();
                    if (retain) image_stream_retain_failed(state);
                    return ImageCleanupOutcome::Failed;
                }
                if (!state->channel) return ImageCleanupOutcome::NotRequired;
                /* Existing negative control deliberately abandons the join with
                 * the public handle retained. Never affects production. */
                if (omit_release_obligation_gate_failpoint())
                    return ImageCleanupOutcome::NotRequired;
                if (callback.release_obligations != 0U ||
                    (callback.release_executor_owned && !premature_destruction_gate_failpoint())) {
#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
                    if (const char *base = std::getenv("AMS_MEL_TEST_EXTERNAL_JOIN")) {
                        try { std::ofstream{std::string{base} + ".reached"} << "joining\n"; }
                        catch (...) {}
                    }
#endif
                    callback.release_ready.wait(lock, [&] {
                        return (callback.release_obligations == 0U &&
                                (!callback.release_executor_owned || premature_destruction_gate_failpoint())) ||
                               callback.uncertain_release.load(std::memory_order_acquire);
                    });
                    if (callback.uncertain_release.load(std::memory_order_acquire)) {
                        image_detach_blocked(*state);
                        return ImageCleanupOutcome::Failed;
                    }
                }
            }
            /* This is not a pre-detach callback-quiescence requirement. Entry can
             * still race admission. Cleanup retains listener, host storage, and
             * Session through channel destruction (the no-new-callback boundary),
             * then drains callbacks and rechecks ownership before freeing bytes. */
            const auto outcome = image_stream_cleanup(state, true);
            if (outcome == ImageCleanupOutcome::Failed) {
                bool retain;
                {
                    std::lock_guard lock{callback.mutex};
                    retain = state->public_owner_closed;
                }
                if (retain) image_stream_retain_failed(state);
            }
            if (outcome != ImageCleanupOutcome::NotRequired) return outcome;
            /* New callback work may have won cleanup admission. This owner is
             * still responsible: re-evaluate, never abandon it on a retry limit. */
        }
    } catch (...) {
        /* A failed synchronization operation cannot transfer responsibility
         * to a callback. Fail closed without another throwing mutex attempt;
         * this graph is permanently rooted, never retried as healthy work. */
        state->callback->uncertain_release.store(true, std::memory_order_release);
        retain_image_with_uncertain_cleanup(state);
        return ImageCleanupOutcome::Failed;
    }
}

#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
namespace {
/* Test observation ownership only. Access is ordered by joining the snapshot
 * close thread before inspection/rescue. Not a production child or retention
 * root; never changes the lifecycle being observed. One test at a time. */
std::shared_ptr<ImageStreamState> lost_cleanup_observer;
}

extern "C" __attribute__((visibility("default")))
int ams_mel_test_lost_cleanup_inspect() noexcept
{
    if (!lost_cleanup_observer) return 0;
    try {
        const auto& state = *lost_cleanup_observer;
        std::lock_guard lock{state.callback->mutex};
        /* The observer must be the ONLY graph owner after both application
         * and callback threads have joined. All real obligations are gone. */
        return lost_cleanup_observer.use_count() == 1 && state.public_owner_closed &&
            state.requests == 0U && state.callback->retained_frames == 0U &&
            state.callback->release_obligations == 0U &&
            !state.callback->release_executor_owned &&
            state.callback->callbacks_in_flight.load(std::memory_order_acquire) == 0U &&
            !state.callback->uncertain_release.load(std::memory_order_acquire) &&
            state.callback->lifecycle != Lifecycle::Failed &&
            !state.emergency_retained.load(std::memory_order_acquire) &&
            state.channel && !state.cleanup_complete && !state.cleanup_in_progress &&
            !state.cleanup_failed;
    } catch (...) { return 0; }
}

extern "C" __attribute__((visibility("default")))
int ams_mel_test_lost_cleanup_rescue() noexcept
{
    if (!lost_cleanup_observer) return 0;
    const auto outcome = finish_deferred_cleanup_from_external_owner(lost_cleanup_observer);
    if (outcome != ImageCleanupOutcome::Succeeded) return 0;
    lost_cleanup_observer.reset();
    return 1;
}
#endif

class Listener final : public irmel::ImageListener {
public:
    explicit Listener(std::shared_ptr<CallbackState> state) : state_{std::move(state)} {}
    void onImage(const irmel::Channel& source, const irmel::FrameHeader& header,
                 std::shared_ptr<irmel::Buffer> buffer) override
    {
        struct CallbackEntry {
            CallbackState& state;
            /* A late callback must own the complete graph, not merely the
             * listener's CallbackState. The external cleanup owner joins
             * callbacks before releasing storage; this local owner is never
             * a permanent cycle through the listener. */
            std::shared_ptr<ImageStreamState> graph;
            explicit CallbackEntry(CallbackState& value) noexcept : state{value}
            {
                state.callbacks_in_flight.fetch_add(1U, std::memory_order_acq_rel);
                graph = state.owner.lock();
            }
            ~CallbackEntry() noexcept
            {
                graph.reset();
                state.callbacks_in_flight.fetch_sub(1U, std::memory_order_acq_rel);
                state.callbacks_in_flight.notify_all();
            }
        } entry{*state_};
        /* No listener-stack Buffer owner may survive executor completion. */
        state_->image(source, header, std::move(buffer));
    }
private:
    std::shared_ptr<CallbackState> state_;
};

/* Task 030B: the opaque snapshot is now a provider-buffer lease.
 *
 *   frame   metadata + retained provider Buffer + borrowed payload span
 *   state   the whole Image provider graph
 *
 * Retaining the state is what keeps the four things a live borrowed span
 * needs alive: the registered host storage, the irmel::Buffer object, the
 * provider library that contains the virtual release() implementation, and
 * enough of the channel graph that release() is still valid. It is a strong
 * reference and that is deliberate and cycle-free: the queue lives inside
 * the state and holds no back-pointer, and a snapshot only exists after its
 * frame has been moved OUT of that queue, so ImageStreamState is never
 * reachable from anything the state itself owns.
 *
 * No public C type or export changed: the handle was already opaque and the
 * view already carried a pixel span. Only what that span points at changed,
 * from snapshot-owned copied bytes to retained MEL Buffer memory. */
struct ams_mel_ir_frame_snapshot {
    QueuedFrame frame;
    std::shared_ptr<ImageStreamState> state;
};

struct ams_mel_ir_image_release_observer {
    std::shared_ptr<ImageReleaseEvents> events;
};

extern "C" ams_mel_status_t ams_mel_ir_image_release_observer_open_v1(
    ams_mel_ir_stream *image, std::size_t capacity,
    ams_mel_ir_image_release_observer **output) noexcept
{
    if (!image || !output || *output || !capacity) return AMS_MEL_INVALID_ARGUMENT;
    try {
        auto observer = std::make_unique<ams_mel_ir_image_release_observer>();
        observer->events = std::make_shared<ImageReleaseEvents>(capacity);
        auto& callback = *image->state->callback;
        std::lock_guard lock{callback.mutex};
        if (!callback.release_observer.expired()) return AMS_MEL_INVALID_ARGUMENT;
        callback.release_observer = observer->events;
        *output = observer.release();
        return AMS_MEL_OK;
    } catch (...) {
        return AMS_MEL_INTERNAL_ERROR;
    }
}

extern "C" ams_mel_status_t ams_mel_ir_image_release_observer_poll_v1(
    ams_mel_ir_image_release_observer *observer, ams_mel_ir_image_release_event_v1 *event,
    std::uint64_t *lost) noexcept
{
    if (!observer || !event || !lost) return AMS_MEL_INVALID_ARGUMENT;
    try {
        return observer->events->queue.poll(*event, *lost);
    } catch (...) {
        return AMS_MEL_INTERNAL_ERROR;
    }
}

extern "C" ams_mel_status_t ams_mel_ir_image_release_observer_close_v1(
    ams_mel_ir_image_release_observer **observer) noexcept
{
    if (!observer) return AMS_MEL_INVALID_ARGUMENT;
    delete std::exchange(*observer, nullptr);
    return AMS_MEL_OK;
}

struct ams_mel_ir_image_checkout {
    std::shared_ptr<ImageStreamState> state;
};
struct ams_mel_ir_image_checkout_lease {
    std::shared_ptr<ImageStreamState> state;
    CallbackState::Checkout item;
};

namespace {
template<class Action>
ams_mel_status_t checkout_boundary(char *out, std::size_t capacity,
                                  std::size_t *required, Action action) noexcept
{
    diagnostic("", out, capacity, required);
    if (!out && capacity) return AMS_MEL_INVALID_ARGUMENT;
    try {
        const auto status = action();
        if (status != AMS_MEL_OK) diagnostic("Image checkout operation failed", out, capacity, required);
        return status;
    } catch (...) {
        diagnostic("Image checkout allocation/internal failure", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
}
}

extern "C" ams_mel_status_t ams_mel_ir_image_checkout_open(
    ams_mel_ir_stream *image, std::size_t capacity, std::size_t limit,
    ams_mel_ir_image_checkout **output, char *out, std::size_t bytes,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    return checkout_boundary(out, bytes, required, [&]() -> ams_mel_status_t {
        if (!image || !output || *output || !capacity || capacity > limit ||
            limit > std::numeric_limits<std::size_t>::max() - 2U) return AMS_MEL_INVALID_ARGUMENT;
        auto state = image->state;
        auto receiver = std::make_unique<ams_mel_ir_image_checkout>();
        receiver->state = state;
        /* Prepare all allocations privately, before publishing any installation.
         * The two extra slots handle rejection and synchronous reuse generations. */
        CallbackState prepared;
        prepared.checkouts.resize(capacity);
        const auto slots = limit + 2U;
        prepared.prepare_slots(slots);
        auto& callback = *state->callback;
        std::lock_guard lock{callback.mutex};
        if (!state->control_only || !state->image_channel || callback.checkout_installed ||
            callback.checkout_started || callback.lifecycle != Lifecycle::Attached ||
            state->application_buffers.operation || callback.retained_frames ||
            callback.callbacks_in_flight.load(std::memory_order_acquire) ||
            callback.release_obligations || callback.release_executor_owned ||
            callback.uncertain_release.load(std::memory_order_acquire)) return AMS_MEL_PROVIDER_FAILED;
        callback.checkouts.swap(prepared.checkouts);
        callback.retention_slots.swap(prepared.retention_slots);
        callback.uncertain_slots.swap(prepared.uncertain_slots);
        callback.deferred_releases.swap(prepared.deferred_releases);
        callback.free_retention_slots.swap(prepared.free_retention_slots);
        callback.free_uncertain_slots.swap(prepared.free_uncertain_slots);
        callback.free_deferred_releases.swap(prepared.free_deferred_releases);
        callback.pending_deferred_releases.swap(prepared.pending_deferred_releases);
        callback.checkout_installed = callback.checkout_open = true;
        *output = receiver.release();
        return AMS_MEL_OK;
    });
}

extern "C" ams_mel_status_t ams_mel_ir_image_checkout_receive(
    ams_mel_ir_image_checkout *receiver, std::uint32_t timeout,
    ams_mel_ir_image_checkout_lease **output, char *out, std::size_t bytes,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    return checkout_boundary(out, bytes, required, [&]() -> ams_mel_status_t {
        if (!receiver || !output || *output) return AMS_MEL_INVALID_ARGUMENT;
        auto state = receiver->state; // no subsequent access to the public handle
        auto& callback = *state->callback;
        std::unique_lock lock{callback.mutex};
#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
        if (const char *base = std::getenv("AMS_MEL_TEST_CHECKOUT_WAIT"))
            std::ofstream{base} << "entered\n";
#endif
        if (!callback.ready.wait_for(lock, std::chrono::milliseconds{timeout}, [&] {
                return callback.checkout_size || !callback.checkout_open ||
                    callback.lifecycle == Lifecycle::Failed || callback.lifecycle == Lifecycle::Stopping ||
                    callback.lifecycle == Lifecycle::Stopped;
            })) return AMS_MEL_TIMEOUT;
        if (!callback.checkout_open) return AMS_MEL_STREAM_STOPPED;
        if (!callback.checkout_size) return callback.lifecycle == Lifecycle::Failed ?
            AMS_MEL_PROVIDER_FAILED : AMS_MEL_STREAM_STOPPED;
        /* Allocation failure leaves the FIFO item and its obligation untouched. */
        auto lease = std::make_unique<ams_mel_ir_image_checkout_lease>();
        lease->state = state;
        lease->item = std::move(callback.checkouts[callback.checkout_head]);
        callback.checkout_head = (callback.checkout_head + 1U) % callback.checkouts.size();
        --callback.checkout_size;
        *output = lease.release();
        return AMS_MEL_OK;
    });
}

extern "C" ams_mel_status_t ams_mel_ir_image_checkout_get_counters(
    const ams_mel_ir_image_checkout *receiver, ams_mel_ir_image_checkout_counters_v1 *output,
    char *out, std::size_t bytes, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    return checkout_boundary(out, bytes, required, [&]() -> ams_mel_status_t {
        if (!receiver || !output) return AMS_MEL_INVALID_ARGUMENT;
        const auto state = receiver->state;
        std::lock_guard lock{state->callback->mutex};
        *output = state->callback->checkout_counters;
        return AMS_MEL_OK;
    });
}

namespace {
ams_mel_status_t close_checkout_lease(ams_mel_ir_image_checkout_lease **handle,
                                      ams_mel_ir_release_result_v1& observation,
                                      std::uint32_t reason = 0) noexcept
{
    if (!*handle) return AMS_MEL_OK;
    std::unique_ptr<ams_mel_ir_image_checkout_lease> lease{std::exchange(*handle, nullptr)};
    const bool ok = lease->state->callback->release_buffer(std::move(lease->item.buffer),
        lease->item.retention, true, false, &observation, reason);
    if (ok || observation.release_kind == AMS_MEL_IR_RELEASE_SUCCEEDED) return AMS_MEL_OK;
    return observation.release_kind == AMS_MEL_IR_RELEASE_EXCEPTION
        ? AMS_MEL_PROVIDER_EXCEPTION : AMS_MEL_PROVIDER_FAILED;
}
}

extern "C" ams_mel_status_t ams_mel_ir_image_checkout_lease_finalize_v1(
    ams_mel_ir_image_checkout_lease **lease) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    if (!lease) return AMS_MEL_INVALID_ARGUMENT;
    ams_mel_ir_release_result_v1 observation{};
    return close_checkout_lease(lease, observation, AMS_MEL_IR_IMAGE_RELEASE_LEASE_FINALIZED);
}

extern "C" ams_mel_status_t ams_mel_ir_image_checkout_lease_close(
    ams_mel_ir_image_checkout_lease **handle, std::uint32_t *result,
    char *out, std::size_t bytes, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    if (result) *result = UINT32_MAX;
    return checkout_boundary(out, bytes, required, [&]() -> ams_mel_status_t {
        if (!handle || !result) return AMS_MEL_INVALID_ARGUMENT;
        ams_mel_ir_release_result_v1 observation{};
        const auto status = close_checkout_lease(handle, observation);
        if (observation.has_provider_return) *result = observation.provider_return;
        return status;
    });
}

extern "C" ams_mel_status_t ams_mel_ir_image_checkout_lease_close_v1(
    ams_mel_ir_image_checkout_lease **handle, ams_mel_ir_release_result_v1 *result,
    char *out, std::size_t bytes, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    return checkout_boundary(out, bytes, required, [&]() -> ams_mel_status_t {
        if (!handle || !result) return AMS_MEL_INVALID_ARGUMENT;
        ams_mel_ir_release_result_v1 observation{};
        (void)close_checkout_lease(handle, observation);
        *result = observation;
        return AMS_MEL_OK;
    });
}

extern "C" ams_mel_status_t ams_mel_ir_image_checkout_close(
    ams_mel_ir_image_checkout **handle, char *out, std::size_t bytes,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    return checkout_boundary(out, bytes, required, [&]() -> ams_mel_status_t {
        if (!handle) return AMS_MEL_INVALID_ARGUMENT;
        if (!*handle) return AMS_MEL_OK;
        std::unique_ptr<ams_mel_ir_image_checkout> receiver{std::exchange(*handle, nullptr)};
        auto state = receiver->state;
        auto& callback = *state->callback;
        std::unique_lock lock{callback.mutex};
        callback.checkout_open = false;
        callback.ready.notify_all();
        bool ok = true;
        while (callback.checkout_size) {
            auto item = std::move(callback.checkouts[callback.checkout_head]);
            callback.checkout_head = (callback.checkout_head + 1U) % callback.checkouts.size();
            --callback.checkout_size;
            lock.unlock();
            if (!callback.release_buffer(std::move(item.buffer), item.retention, true, false,
                                         nullptr, AMS_MEL_IR_IMAGE_RELEASE_QUEUE_DRAIN)) ok = false;
            lock.lock();
        }
        return ok ? AMS_MEL_OK : AMS_MEL_PROVIDER_FAILED;
    });
}

namespace {
bool supported(const irmel::ChannelCapability& capability, layout::Acquisition profile,
               std::size_t capacity) noexcept
{
    if (profile.depth == 8)
        return layout::mono8(capability.getFormat(), capability.getBitDepth(),
                             capability.getNumberOfBands());
    const auto nominal = profile.admit({capability.getFormat(), capability.getBitDepth(), profile.storage_bits(),
        capability.getWidth(), capability.getHeight(), capability.getNumberOfBands(), 0});
    return nominal && capability.getRowPitch() == nominal->agreed.row_pitch_bytes &&
        nominal->payload_bytes <= capacity && capability.getBufferSize() <= capacity &&
        (!capability.getBufferSize() || capability.getBufferSize() >= nominal->payload_bytes) &&
        (!capability.getImageSize() || capability.getImageSize() == nominal->payload_bytes);
}

/* Stops acceptance and transitions frame lifecycle to Stopping/Failed, and
 * logically stops Image metadata. This runs unconditionally and immediately,
 * independent of pending Navigation requests: already queued frames and
 * metadata events still drain, and Receive reports STREAM_STOPPED once the
 * respective queue empties even while physical teardown remains deferred.
 * Later provider callbacks stay memory-safe but can no longer enqueue.
 *
 * Lock separation is mandatory: image_metadata_stream_stopped acquires the
 * metadata mutex and must never be called while CallbackState::mutex is
 * held. The metadata owner is therefore copied out under the frame mutex and
 * stopped after it is released. */
void logical_stop(ImageStreamState& stream, bool failed) noexcept
{
    std::shared_ptr<ImageMetadataState> metadata;
    std::shared_ptr<NucState> nuc;
    std::shared_ptr<CameraResponseState> camera;
    std::shared_ptr<OdmState> odm;
    std::shared_ptr<LosQuaternionState> los_quaternion;
    try {
        {
            std::lock_guard lock{stream.callback->mutex};
            if (stream.application_buffers.count) {
                // Start failure cannot roll back provider ownership. Refuse
                // restart without discarding accepted data or attempting detach.
                if (failed) {
                    stream.callback->accepting = false;
                    stream.callback->lifecycle = Lifecycle::Failed;
                    stream.callback->ready.notify_all();
                }
                return;
            }
            stream.callback->accepting = false;
            stream.stop_requested = true;
            if (stream.los3d.queue) stream.los3d.queue->stop();
            // Like comms, the queue never calls back into the lifecycle lock.
            for (const auto& slot : stream.image_candidates)
                if (slot.queue) stop_image_candidates(*slot.queue);
            if (stream.comms_metadata) stream.comms_metadata->deactivate(failed);
            if (stream.callback->lifecycle != Lifecycle::Failed)
                stream.callback->lifecycle = failed ? Lifecycle::Failed : Lifecycle::Stopping;
            stream.callback->ready.notify_all();
            metadata = stream.image_metadata;
            nuc = stream.image_nuc;
            camera = stream.image_camera_response;
            odm = stream.image_odm;
            los_quaternion = stream.image_los_quaternion;
        }
        image_metadata_stream_stopped(metadata);
        image_nuc_stream_stopped(nuc);
        image_camera_response_stream_stopped(camera);
        image_odm_stream_stopped(odm);
        image_los_quaternion_stream_stopped(los_quaternion);
    } catch (...) {
        /* Logical stop must remain noexcept. */
    }
}
} // namespace

namespace {
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
/* Test-only deterministic interleaving support for the Image teardown race.
 * Production behavior never depends on this: without the environment variable
 * the function returns immediately, and the whole body is compiled out of a
 * non-test build.
 *
 * A stage blocks only when the test has armed it by creating
 * "<base>.<stage>.arm" beforehand, so a regression controls exactly the
 * interleaving it needs and every other stage stays free-running. An armed
 * stage publishes "<base>.<stage>.reached" and then waits for
 * "<base>.<stage>.release". */
void image_cleanup_barrier(const char *stage) noexcept
{
    const char *base = std::getenv("AMS_MEL_TEST_IMAGE_CLEANUP_BARRIER");
    if (!base) return;
    try {
        const std::string prefix = std::string{base} + "." + stage;
        if (!std::ifstream{prefix + ".arm"}.good()) return;
        { std::ofstream marker{prefix + ".reached"}; marker << "reached\n"; }
        const std::string release = prefix + ".release";
        for (unsigned attempt = 0; attempt < 15000U; ++attempt) {
            if (std::ifstream{release}.good()) return;
            std::this_thread::sleep_for(std::chrono::milliseconds{1});
        }
    } catch (...) {
        /* A barrier failure must never change teardown behavior. */
    }
}
/* Test-only, strictly nonblocking observation point. Called with
 * CallbackState::mutex held, so it must never wait: it only records that a
 * public Stop/Close is about to block because a cleanup is already in
 * progress. This lets a regression prove real contention instead of assuming
 * it from elapsed time. */
void close_cleanup_wait_barrier(bool cleanup_in_progress) noexcept
{
    if (!cleanup_in_progress) return;
    const char *base = std::getenv("AMS_MEL_TEST_IMAGE_CLEANUP_BARRIER");
    if (!base) return;
    try {
        const std::string prefix = std::string{base} + ".close-waiting";
        if (!std::ifstream{prefix + ".arm"}.good()) return;
        std::ofstream marker{prefix + ".reached"};
        marker << "reached\n";
    } catch (...) {
        /* An observation failure must never change teardown behavior. */
    }
}
#else
void image_cleanup_barrier(const char *) noexcept {}
void close_cleanup_wait_barrier(bool) noexcept {}
#endif
} // namespace

/* A failed deferred detach cannot safely destroy its graph. Keep it for
 * process lifetime rather than unload provider code that may still own the
 * channel. Mirrors ChannelState::retain_failed in ir_c2.cpp exactly. */
void image_stream_retain_failed(const std::shared_ptr<ImageStreamState>& state) noexcept
{
    static std::atomic<ImageStreamState *> retained{};
    bool expected = false;
    if (!state->emergency_retained.compare_exchange_strong(
            expected, true, std::memory_order_acq_rel)) return;
    state->emergency_self = state;
    ImageStreamState *head = retained.load(std::memory_order_relaxed);
    do { state->emergency_next = head; }
    while (!retained.compare_exchange_weak(
        head, state.get(), std::memory_order_release, std::memory_order_relaxed));
}

namespace {
void retain_image_with_uncertain_cleanup(const std::shared_ptr<ImageStreamState>& state) noexcept
{
    image_stream_retain_failed(state);
    try {
        std::lock_guard lock{state->callback->mutex};
        image_detach_blocked(*state, !state->callback->uncertain_release.load(std::memory_order_acquire));
    } catch (...) {}
}
} // namespace

/* Physical provider teardown. Reports NotRequired while requests remain
 * outstanding; the final Navigation request completion performs it instead.
 * Never called with the frame callback mutex held.
 *
 * Synchronization (see the invariant in internal/ir_stream.hpp):
 *
 *   lock:   validate lifecycle, claim cleanup ownership, move the provider
 *           shared_ptrs into local owners so no other thread can observe or
 *           modify them mid-teardown.
 *   unlock: disable(), detachChannel(), provider channel destruction. These
 *           may call back synchronously or need callback progress, so they
 *           must never run under the frame callback mutex.
 *   lock:   publish cleanup_ok/cleanup_complete, release ownership, wake any
 *           Stop/Close waiting on cleanup_done.
 *
 * A caller that finds cleanup already owned by another thread blocks on
 * cleanup_done and adopts the published result; it never inspects channel
 * concurrently and never spins. */
ImageCleanupOutcome image_stream_cleanup(
    const std::shared_ptr<ImageStreamState>& state_ptr, bool deferred) noexcept
{
    auto& stream = *state_ptr;
    bool failed = false;
    /* Local owners. The provider graph stays alive here across the unlocked
     * provider phase while the shared state members are already cleared. */
    std::shared_ptr<irmel::Channel> channel;
    std::shared_ptr<irmel::ImageChannel> image_channel;
    std::shared_ptr<ImageMetadataState> metadata;
    std::shared_ptr<NucState> nuc;
    std::shared_ptr<CameraResponseState> camera;
    std::shared_ptr<OdmState> odm;
    std::shared_ptr<LosQuaternionState> los_quaternion;
    bool disable_needed = false;
    bool disable_failed = false;
    bool owner_closed = false;
    bool claimed = false;
    std::uint32_t detach_state = AMS_MEL_IR_DETACH_PENDING;
    std::uint32_t provider_return = 0;
    const auto record_detach = [&] {
        stream.cleanup_disable_failed |= disable_failed;
        stream.detach_snapshot.detach_state = detach_state;
        stream.detach_snapshot.provider_return = provider_return;
    };
    const auto publish_progress = [&]() noexcept {
        try {
            std::lock_guard lock{stream.callback->mutex};
            record_detach();
            publish_image_detach(stream);
        } catch (...) {} // The cleanup owner still records the terminal result.
    };
    try {
        {
            std::unique_lock lock{stream.callback->mutex};
            /* Synchronize with a cleanup already owned by another thread
             * rather than racing it on channel. */
            stream.cleanup_done.wait(lock,
                [&stream] { return !stream.cleanup_in_progress; });
            if (stream.requests != 0U || stream.application_buffers.count != 0U)
                return ImageCleanupOutcome::NotRequired;
            /* Task 030B: a queued frame or a live snapshot still holds a
             * provider Buffer checked out. Destroying the channel, the Buffer
             * objects, or the registered host storage now would invalidate a
             * live borrowed span and make the owed release() invalid, so
             * physical teardown is deferred exactly as it is for a pending
             * Navigation request. The final lease close performs it instead.
             *
             * uncertain_release is the corrective (PR #42 second review)
             * backstop. It is published lock-free the instant ANY release for
             * this stream is uncertain, including a callback-side rejection,
             * so physical teardown is blocked even if the retained_frames
             * publication under the lock could not be performed. */
            if (stream.callback->retained_frames != 0U ||
                stream.callback->release_obligations != 0U ||
                (stream.callback->release_executor_owned && !premature_destruction_gate_failpoint()) ||
                stream.callback->uncertain_release.load(std::memory_order_acquire))
                return ImageCleanupOutcome::NotRequired;
            if (stream.cleanup_complete)
                return stream.cleanup_ok ? ImageCleanupOutcome::Succeeded
                                         : ImageCleanupOutcome::Failed;
            /* A final Navigation request completion performs teardown only if
             * a logical Stop/Close already began. A completed request on a
             * still-Attached or Running stream must never detach the provider
             * channel the application is still using. */
            if (deferred) {
                if (stream.disable_failed && !stream.stop_requested && !stream.public_owner_closed)
                    return ImageCleanupOutcome::NotRequired;
                const bool stopping =
                    stream.callback->lifecycle == Lifecycle::Stopping ||
                    stream.callback->lifecycle == Lifecycle::Stopped ||
                    stream.callback->lifecycle == Lifecycle::Failed;
                if (!stopping && !stream.public_owner_closed)
                    return ImageCleanupOutcome::NotRequired;
            }
            if (!stream.channel) return ImageCleanupOutcome::NotRequired;
            stream.cleanup_in_progress = true;
            claimed = true;
            stream.detach_snapshot = ams_mel::internal::detach_pending;
            failed = stream.callback->lifecycle == Lifecycle::Failed || stream.disable_failed;
            owner_closed = stream.public_owner_closed;
            disable_needed = stream.enable_attempted;
            if (!stream.control_only) stream.enable_attempted = false;
            /* Move ownership out of the shared state under the lock so the
             * unlocked provider phase touches only local owners. */
            channel = std::move(stream.channel);
            image_channel = std::move(stream.image_channel);
            stream.channel.reset();
            stream.image_channel.reset();
            metadata = stream.image_metadata;
            nuc = stream.image_nuc;
            camera = stream.image_camera_response;
            odm = stream.image_odm;
            los_quaternion = stream.image_los_quaternion;
        }

        // Completion/lease cleanup can win the race with logical_stop. Close
        // all gates before waiting on any copy or making destructive calls.
        if (stream.los3d.queue) stream.los3d.queue->stop();
        for (const auto& slot : stream.image_candidates)
            if (slot.queue) stop_image_candidates(*slot.queue);
        for (const auto& slot : stream.image_candidates)
            if (slot.queue) await_image_candidate_copies(*slot.queue);
        if (stream.los3d.queue) stream.los3d.queue->await_copy();
        image_cleanup_barrier("before-detach");

        if (disable_needed) {
            try {
                disable_failed = channel->disable() != irmel::Return::Success;
            } catch (...) {
                disable_failed = true;
            }
            failed = failed || disable_failed;
        }

        detach_state = AMS_MEL_IR_DETACH_IN_PROGRESS;
        publish_progress();
        image_cleanup_barrier("detach-entered");
        bool detached = false;
        detach_state = AMS_MEL_IR_DETACH_EXCEPTION;
        try {
            const auto returned = stream.session->control->detachChannel(channel);
            detached = returned == irmel::Return::Success;
            provider_return = static_cast<std::uint32_t>(returned);
            detach_state = AMS_MEL_IR_DETACH_RETURNED;
        } catch (...) {
            failed = true;
        }
        publish_progress();
        image_cleanup_barrier(detached ? "detach-ok" : "detach-failed");
        if (!detached) {
            // The provider can still enter callbacks. Fail all queues without
            // draining entries, before releasing cleanup ownership to a retry.
            if (stream.los3d.queue) stream.los3d.queue->stop(true);
            for (const auto& slot : stream.image_candidates)
                if (slot.queue) fail_image_candidates(*slot.queue);
            /* Detach ownership is uncertain: the provider may still own the
             * channel. Restore the graph into the shared state under the lock
             * so a retry (public Close) can attempt detach again, and make the
             * failure visible to any waiter. cleanup_complete stays false
             * precisely because this is not a terminal outcome. */
            {
                std::lock_guard lock{stream.callback->mutex};
                stream.channel = std::move(channel);
                stream.image_channel = std::move(image_channel);
                stream.callback->lifecycle = Lifecycle::Failed;
                stream.callback->ready.notify_all();
                stream.cleanup_failed = true;
                record_detach();
                stream.detach_snapshot.cleanup_state = AMS_MEL_IR_DETACH_CLEANUP_RETAINED;
                publish_image_detach(stream);
                stream.cleanup_in_progress = false;
                stream.cleanup_done.notify_all();
            }
            /* Only a failure with no public owner left has nobody to retry;
             * retain the whole graph rather than unload provider code that may
             * still own the channel. */
            if (owner_closed) image_stream_retain_failed(state_ptr);
            /* IRMEL-ADA-009: the provider may still own the channel and its
             * registered ODM callback. The ODM state stays retained by both
             * the callback closure and the stream; queued events still drain,
             * then Receive reports PROVIDER_FAILED. */
            image_odm_stream_failed(odm);
            /* IRMEL-ADA-010: same fail-safe retention for the independent
             * LineOfSightQuaternion owner and its registered callback. */
            image_los_quaternion_stream_failed(los_quaternion);
            if (stream.comms_metadata) stream.comms_metadata->deactivate(true);
            return ImageCleanupOutcome::Failed;
        }

        /* disable() is not a quiescence boundary. Provider channel
         * destruction occurs while every callback-accessible object and
         * host byte remains retained by stream. */
        image_channel.reset();
        channel.reset();

        if (stream.comms_metadata) {
            if (failed) stream.comms_metadata->deactivate(true);
            stream.comms_metadata->drain();
        }

        image_metadata_stream_stopped(metadata);
        image_nuc_stream_stopped(nuc);
        image_camera_response_stream_stopped(camera);
        /* IRMEL-ADA-009: provider channel destruction has completed; wait for
         * OpticalDistortionMap bridge callbacks already in flight before the
         * stream graph (and through it the Session and provider library) can
         * be released. A late callback after this point is still memory-safe
         * through its own shared OdmState. */
        image_odm_stream_drained(odm);
        /* IRMEL-ADA-010: likewise wait for LineOfSightQuaternion bridge
         * callbacks already in flight; late callbacks stay memory-safe through
         * their own shared LosQuaternionState. */
        image_los_quaternion_stream_drained(los_quaternion);
        for (const auto& slot : stream.image_candidates)
            if (slot.queue) drain_image_candidates(*slot.queue, failed);
        if (stream.los3d.queue) stream.los3d.queue->drain(failed);

        std::size_t in_flight = stream.callback->callbacks_in_flight.load(
            std::memory_order_acquire);
        while (in_flight != 0U) {
            stream.callback->callbacks_in_flight.wait(
                in_flight, std::memory_order_acquire);
            in_flight = stream.callback->callbacks_in_flight.load(
                std::memory_order_acquire);
        }
        /* Post-drain teardown recheck (PR #42 third-review corrective).
         *
         * The initial gate above proved requests == 0, retained_frames == 0
         * and !uncertain_release at the instant cleanup ownership was claimed.
         * That is NOT sufficient: a callback that was ALREADY in flight when
         * the gate was passed can still fail a Buffer::release() and publish
         * its uncertainty afterwards. Freeing registered host storage on the
         * strength of the stale gate result would destroy the exact host bytes
         * and the exact Buffer objects an uncertain provider hand-back forbids
         * destroying.
         *
         * Visibility is established, not assumed. retain_uncertain_buffer()
         * publishes uncertain_release with release ordering and, for the
         * accepted-frame path, retained_frames under the mutex; both happen
         * strictly BEFORE the callback's callbacks_in_flight decrement, which
         * is a release (acq_rel) RMW. The drain loop above observes that count
         * reach zero with acquire ordering, so everything the callback
         * published is visible here. The mutex below additionally orders the
         * retained_frames read.
         *
         * Achievable guarantee, stated exactly. The provider channel has
         * already crossed its documented quiescence/destruction boundary by
         * this point -- disable(), detachChannel() and channel destruction all
         * ran above -- so this path deliberately does NOT claim the channel
         * remained attached. What it does guarantee is what an uncertain
         * hand-back actually requires: the registered host storage, the
         * registered Buffer objects, CallbackState, ImageStreamState, the
         * Session graph and therefore the provider library are retained for
         * process lifetime, no retained Buffer ownership is destroyed, the
         * uncertain release is never retried, and the failure is reported
         * truthfully. */
        bool late_uncertain = false;
        {
            std::lock_guard lock{stream.callback->mutex};
            failed = failed || stream.callback->lifecycle == Lifecycle::Failed;
            late_uncertain =
                (stream.callback->retained_frames != 0U ||
                 stream.callback->release_obligations != 0U ||
                 stream.callback->release_executor_owned ||
                 stream.callback->uncertain_release.load(
                     std::memory_order_acquire)) &&
                !skip_post_drain_recheck_failpoint();
            /* Registered ranges are part of the host-storage description an
             * uncertain buffer still points at, so they are cleared only when
             * the storage itself is about to be freed. */
            if (!late_uncertain) stream.callback->registered_ranges.clear();
        }
        if (late_uncertain) {
            image_stream_retain_failed(state_ptr);
            {
                std::lock_guard lock{stream.callback->mutex};
                stream.callback->accepting = false;
                stream.callback->lifecycle = Lifecycle::Failed;
                stream.callback->ready.notify_all();
                stream.enable_attempted = false;
                /* detachChannel() succeeded, so there is nothing to retry and
                 * this cleanup is terminal; it is simply terminal in FAILURE,
                 * because provider ownership of at least one Buffer is
                 * uncertain. */
                stream.cleanup_ok = false;
                stream.cleanup_complete = true;
                stream.cleanup_failed = true;
                record_detach();
                stream.detach_snapshot.cleanup_state = AMS_MEL_IR_DETACH_CLEANUP_RETAINED;
                publish_image_detach(stream);
                stream.cleanup_in_progress = false;
                stream.cleanup_done.notify_all();
            }
            return ImageCleanupOutcome::Failed;
        }
        /* Safe only because this point is reachable only when
         * callback->retained_frames == 0, release_obligations == 0, and
         * !uncertain_release, checked under
         * the teardown lock before cleanup ownership was claimed AND rechecked
         * above after the callback drain. That is the proof of the
         * Task 030B host-storage invariant:
         *
         *     a retained provider buffer exists
         *         => its registered host byte range exists unchanged
         *
         * A buffer whose release() failed is never counted down and its exact
         * callback shared_ptr is owned permanently by a preallocated
         * RetainedBufferNode, so uncertain ownership keeps both the Buffer
         * object and these bytes alive for process lifetime. */
        stream.buffers.clear();
        stream.storage.clear();
        {
            std::lock_guard lock{stream.callback->mutex};
            stream.enable_attempted = false;
            stream.callback->lifecycle = failed ? Lifecycle::Failed : Lifecycle::Stopped;
            stream.callback->ready.notify_all();
            /* detachChannel succeeded, so ownership safety is proven and this
             * is a terminal cleanup even when disable() failed. */
            stream.cleanup_ok = !failed;
            stream.cleanup_complete = true;
            record_detach();
            stream.detach_snapshot.cleanup_state = failed ? AMS_MEL_IR_DETACH_CLEANUP_FAILED
                                                          : AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED;
            publish_image_detach(stream);
            stream.cleanup_in_progress = false;
            stream.cleanup_done.notify_all();
        }
        return failed ? ImageCleanupOutcome::Failed : ImageCleanupOutcome::Succeeded;
    } catch (...) {
        try {
            std::lock_guard lock{stream.callback->mutex};
            /* Ownership is uncertain: restore anything not yet released so a
             * retry can run, and never leave cleanup ownership claimed. */
            if (channel && !stream.channel) stream.channel = std::move(channel);
            if (image_channel && !stream.image_channel)
                stream.image_channel = std::move(image_channel);
            stream.callback->accepting = false;
            stream.callback->lifecycle = Lifecycle::Failed;
            stream.callback->ready.notify_all();
            if (claimed) {
                if (detach_state == AMS_MEL_IR_DETACH_PENDING ||
                    detach_state == AMS_MEL_IR_DETACH_IN_PROGRESS)
                    detach_state = AMS_MEL_IR_DETACH_UNCERTAIN;
                record_detach();
                stream.detach_snapshot.cleanup_state = AMS_MEL_IR_DETACH_CLEANUP_UNCERTAIN;
                publish_image_detach(stream);
            }
            stream.cleanup_in_progress = false;
            stream.cleanup_done.notify_all();
        } catch (...) {}
        return ImageCleanupOutcome::Failed;
    }
}

namespace {
/* Performs logical Stop and, when no Navigation request is outstanding, the
 * physical teardown. The returned status reflects the cleanup actually
 * observed under the teardown lock, including a cleanup owned by the
 * Navigation completion thread that this call synchronized with. */
ams_mel_status_t teardown(const std::shared_ptr<ImageStreamState>& state_ptr, bool failed,
                          char *out, std::size_t capacity, std::size_t *required) noexcept
{
    auto& stream = *state_ptr;
    logical_stop(stream, failed);
    {
        std::unique_lock lock{stream.callback->mutex};
        /* The counted operation completes the join outside provider code.
         * Waiting for a callback-side release here can deadlock reentry. */
        if (stream.acquisition_transition)
            return stream.callback->lifecycle == Lifecycle::Failed || stream.disable_failed
                ? AMS_MEL_PROVIDER_FAILED : AMS_MEL_OK;
        /* Active and deferred callback-only releases are finite provider work,
         * not application-held leases. The external Stop/Close caller is the
         * safe joiner: a callback must never destroy and join its own channel. */
        if (stream.callback->release_obligations != 0U &&
            !omit_release_obligation_gate_failpoint())
            release_obligation_wait_observed();
        stream.callback->release_ready.wait(lock, [&stream] {
            return (stream.callback->release_obligations == 0U &&
                    (!stream.callback->release_executor_owned || premature_destruction_gate_failpoint())) ||
                   omit_release_obligation_gate_failpoint() ||
                   stream.callback->uncertain_release.load(
                       std::memory_order_acquire);
        });
        /* Task 030B: Stop is logical now, physical later. Stop never blocks
         * waiting for an application-held Frame_Lease, exactly as it already
         * never blocks on an outstanding Navigation request. Frames accepted
         * before the logical Stop stay consumable and live snapshots stay
         * valid; the last release performs the deferred physical teardown. */
        if (stream.requests != 0U || stream.callback->retained_frames != 0U ||
            ((stream.callback->release_obligations != 0U ||
              (stream.callback->release_executor_owned && !premature_destruction_gate_failpoint())) &&
             !omit_release_obligation_gate_failpoint()) ||
            stream.callback->uncertain_release.load(std::memory_order_acquire)) {
            /* Deferral is not success when the stream is already poisoned.
             * The common case, a live lease on a healthy stream, still
             * reports OK; but a graph whose provider release left ownership
             * uncertain is permanently un-teardownable, and Stop must say so
             * rather than imply a clean logical stop. */
            if (stream.callback->lifecycle == Lifecycle::Failed) {
                diagnostic("provider stream operation or cleanup failed", out,
                           capacity, required);
                return AMS_MEL_PROVIDER_FAILED;
            }
            return AMS_MEL_OK;
        }
    }
    const ImageCleanupOutcome outcome = image_stream_cleanup(state_ptr, false);
    if (outcome == ImageCleanupOutcome::Failed) {
        diagnostic("channel detach failed; callback resources retained", out,
                   capacity, required);
        return AMS_MEL_PROVIDER_FAILED;
    }
    bool poisoned;
    {
        std::lock_guard lock{stream.callback->mutex};
        poisoned = stream.callback->lifecycle == Lifecycle::Failed;
    }
    if (poisoned) {
        diagnostic("provider stream operation or cleanup failed", out,
                   capacity, required);
        return AMS_MEL_PROVIDER_FAILED;
    }
    return AMS_MEL_OK;
}
} // namespace

static ams_mel_status_t open_image(
    const ams_mel_session *session, const ams_mel_ir_stream_config_v1 *config,
    ams_mel_ir_stream **out_stream, char *out, std::size_t capacity,
    std::size_t *required, bool control_only, layout::Acquisition profile = {}) noexcept
{
    diagnostic("", out, capacity, required);
    if (!session || !session->state || !config || !out_stream || *out_stream ||
        (!out && capacity != 0U) ||
        config->channel_type != AMS_MEL_IR_CHANNEL_IRST_IMAGE ||
        (!control_only && (config->buffer_count == 0U || config->buffer_size == 0U ||
        config->queue_capacity == 0U)) ||
        config->buffer_size > static_cast<std::size_t>(
            std::numeric_limits<std::int64_t>::max()) ||
        (!control_only && config->buffer_count > std::numeric_limits<std::size_t>::max() -
            CallbackState::application_limit) ||
        (!control_only && config->buffer_count - 1U > static_cast<std::size_t>(
            std::numeric_limits<std::int64_t>::max())) ||
        !valid_view(config->channel_id.descriptive_label) ||
        !valid_view(config->platform_id.descriptive_label) ||
        !valid_view(config->sensor_location.key) ||
        !valid_view(config->sensor_location.system_name)) {
        diagnostic("invalid IR stream configuration", out, capacity, required);
        return AMS_MEL_INVALID_ARGUMENT;
    }
    try {
        auto stream = std::make_unique<ams_mel_ir_stream>();
        auto state = std::make_shared<ImageStreamState>();
        stream->state = state;
        state->session = session->state;
        state->callback = std::make_shared<CallbackState>(profile);
        state->control_only = control_only;
        state->callback->control_only = control_only;
        state->callback->capacity = config->queue_capacity;
        /* Corrective (PR #42 second review): established during stream
         * construction, before any provider callback can exist, so a
         * callback-side uncertain release can reach the same graph-retention
         * policy as snapshot/lease release. Weak, so it cannot create an
         * ownership cycle with the state that owns this CallbackState. */
        state->callback->owner = state;
        state->listener = std::make_shared<Listener>(state->callback);
        state->buffer_count = config->buffer_count;
        state->buffer_size = config->buffer_size;
        state->instance = state->session->instance;
        if (!control_only) {
            state->buffer_factory = state->session->library->symbol<BufferFactory>("getBuffer");
            // Registration itself can reenter onImage before Start. Allocate
            // ownership metadata (not the internal pixel pool) before attach.
            const auto slots = state->buffer_count + CallbackState::application_limit;
            state->callback->registered_ranges.reserve(slots);
            state->callback->prepare_slots(slots);
        } else {
            // Control-only: allow an unsolicited callback and release reentry.
            state->callback->prepare_slots(2U);
        }
        mel::ForeignKey key{copy_view(config->sensor_location.key),
                            copy_view(config->sensor_location.system_name)};
        mel::ComponentLocation location{config->sensor_location.offset_x_m,
            config->sensor_location.offset_y_m,
            config->sensor_location.offset_z_m, key};
        irmel::Config upstream{convert_id(config->channel_id),
            irmel::ChannelType::IRSTImage, convert_id(config->platform_id),
            std::move(location), state->listener, false, false};
        try {
            state->channel = state->session->control->attachChannel(upstream);
        } catch (...) {
            /* An exception cannot prove the provider discarded its listener.
             * Keep code and callback graph alive even without a channel handle. */
            if (control_only) image_stream_retain_failed(state);
            throw;
        }
        if (!state->channel) {
            if (control_only) image_stream_retain_failed(state);
            diagnostic("attachChannel returned null", out, capacity, required);
            return AMS_MEL_FACTORY_FAILED;
        }
        state->image_channel =
            std::dynamic_pointer_cast<irmel::ImageChannel>(state->channel);
        bool compatible = false;
        try {
            if (state->image_channel) {
                const auto capability = state->channel->getCapabilities();
                const auto& types = capability.getChannelMetadataCapabilities();
                state->los3d.advertised =
                    types.contains(irmel::ChannelMetadataCapabilityType::LOS3DKinematicsType);
                state->image_candidates[ImageStreamState::candidate].advertised =
                    types.contains(irmel::ChannelMetadataCapabilityType::CandidateObjectMessage);
                state->image_candidates[ImageStreamState::preproc].advertised =
                    types.contains(irmel::ChannelMetadataCapabilityType::CandidateObjectPreProcMessage);
                // Only the agreed product has binary32 semantics. Another channel
                // may report exactly the same Mono geometry for integer imagery.
                compatible = control_only ||
                    ((profile.sample != layout::Sample::ieee_float ||
                      capability.getChanID() == upstream.getChanID()) &&
                     supported(capability, profile, config->buffer_size));
            }
        } catch (...) {
            bool detached = false;
            try {
                detached = state->session->control->detachChannel(state->channel) ==
                           irmel::Return::Success;
            } catch (...) {}
            if (!detached) {
                diagnostic("capability query and detach failed", out, capacity, required);
                (void)stream.release();
                return AMS_MEL_PROVIDER_FAILED;
            }
            state->image_channel.reset();
            state->channel.reset();
            throw;
        }
        if (!compatible) {
            bool detached = false;
            try {
                detached = state->session->control->detachChannel(state->channel) ==
                           irmel::Return::Success;
            } catch (...) {}
            if (detached) {
            state->image_channel.reset();
            state->channel.reset();
            } else {
                /* No owner may be destroyed while provider access can remain. */
                (void)stream.release();
            }
            diagnostic(detached ? (profile.depth == 8 ?
                       "provider does not advertise Mono8 single-band capability" :
                       "incompatible monochrome channel, capability, pitch or buffer size") :
                       "incompatible channel and detach failed", out, capacity, required);
            return detached ? AMS_MEL_INITIALIZATION_FAILED : AMS_MEL_PROVIDER_FAILED;
        }
        stream->state = std::move(state);
        *out_stream = stream.release();
        return AMS_MEL_OK;
    } catch (const std::bad_alloc&) {
        diagnostic("allocation failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    } catch (...) {
        diagnostic("provider exception during stream open", out, capacity, required);
        return AMS_MEL_PROVIDER_EXCEPTION;
    }
}

extern "C" ams_mel_status_t ams_mel_ir_stream_open(
    const ams_mel_session *session, const ams_mel_ir_stream_config_v1 *config,
    ams_mel_ir_stream **output, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    return open_image(session, config, output, out, capacity, required, false);
}

extern "C" ams_mel_status_t ams_mel_ir_stream_open_v2(
    const ams_mel_session *session, const ams_mel_ir_stream_config_v1 *config,
    const ams_mel_ir_acquisition_v1 *agreement, ams_mel_ir_stream **output,
    char *out, std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    if (!agreement || (agreement->profile != AMS_MEL_IR_TIGHT_U16 &&
                       agreement->profile != AMS_MEL_IR_TIGHT_F32) ||
        agreement->byte_order > AMS_MEL_IR_ORDER_BIG || agreement->alignment > AMS_MEL_IR_ALIGN_MSB)
        return AMS_MEL_INVALID_ARGUMENT;
    const layout::Acquisition profile{agreement->bit_depth,
        static_cast<layout::Order>(agreement->byte_order),
        static_cast<layout::Alignment>(agreement->alignment),
        agreement->profile == AMS_MEL_IR_TIGHT_F32 ? layout::Sample::ieee_float :
                                                     layout::Sample::unsigned_integer};
    if (!profile.valid_explicit()) return AMS_MEL_INVALID_ARGUMENT;
    return open_image(session, config, output, out, capacity, required, false, profile);
}

extern "C" ams_mel_status_t ams_mel_ir_image_control_open(
    const ams_mel_session *session, const ams_mel_ir_image_control_config_v1 *config,
    ams_mel_ir_stream **output, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    if (!config) return open_image(session, nullptr, output, out, capacity, required, true);
    const ams_mel_ir_stream_config_v1 attachment{config->channel_type,
        config->channel_id, config->platform_id, config->sensor_location, 0U, 0U, 0U};
    return open_image(session, &attachment, output, out, capacity, required, true);
}

extern "C" ams_mel_status_t ams_mel_ir_stream_start(
    ams_mel_ir_stream *stream, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!stream || (!out && capacity != 0U)) return AMS_MEL_INVALID_ARGUMENT;
    if (stream->state->control_only) {
        // Control-only Start has no buffer work. Retain the graph exactly like
        // a common operation, and never refer to the public wrapper on reentry.
        auto state = stream->state;
        try {
            std::shared_ptr<irmel::Channel> channel;
            {
                std::lock_guard lock{state->callback->mutex};
                if (state->application_buffers.operation || state->application_buffers.uncertain)
                    return AMS_MEL_PROVIDER_FAILED;
                if (state->callback->lifecycle == Lifecycle::Running) return AMS_MEL_OK;
                if (state->callback->lifecycle == Lifecycle::Stopped ||
                    state->callback->lifecycle == Lifecycle::Stopping) return AMS_MEL_STREAM_STOPPED;
                if (state->callback->lifecycle != Lifecycle::Attached) return AMS_MEL_PROVIDER_FAILED;
                state->callback->checkout_started = true;
                state->callback->lifecycle = Lifecycle::Starting;
                state->enable_attempted = true;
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
                std::lock_guard lock{state->callback->mutex};
                if (state->callback->lifecycle == Lifecycle::Failed) status = AMS_MEL_PROVIDER_FAILED;
                if (state->callback->lifecycle == Lifecycle::Starting)
                    state->callback->lifecycle = status == AMS_MEL_OK ? Lifecycle::Running : Lifecycle::Failed;
            }
            channel.reset();
            if (!finish_image_request(state) && status == AMS_MEL_OK) status = AMS_MEL_PROVIDER_FAILED;
            if (returned != irmel::Return::Success)
                ams_mel::internal::write_ir_channel_return(
                    "control-only Image enable failed; provider Return: ", returned, out, capacity, required);
            else
                diagnostic(status == AMS_MEL_OK ? "" : "control-only Image enable failed", out, capacity, required);
            return status;
        } catch (...) {
            retain_image_with_uncertain_cleanup(state);
            diagnostic("Image enable lifecycle failure; graph retained", out, capacity, required);
            return AMS_MEL_INTERNAL_ERROR;
        }
    }
    const auto state_ptr = stream->state;
    auto& state = *state_ptr;
    std::shared_ptr<irmel::Channel> channel;
    bool prepare_buffers;
    try {
        {
            std::lock_guard lock{state.callback->mutex};
            if (state.acquisition_transition || state.application_buffers.operation ||
                state.application_buffers.uncertain ||
                state.callback->uncertain_release.load(std::memory_order_acquire))
                return AMS_MEL_PROVIDER_FAILED;
            switch (state.callback->lifecycle) {
            case Lifecycle::Running: return AMS_MEL_OK;
            case Lifecycle::Stopped: return AMS_MEL_STREAM_STOPPED;
            case Lifecycle::Failed: return AMS_MEL_PROVIDER_FAILED;
            /* A concurrent Start is genuinely a misuse. */
            case Lifecycle::Starting: return AMS_MEL_PROVIDER_FAILED;
            case Lifecycle::Disabling: return AMS_MEL_PROVIDER_FAILED;
            /* Stopping is a LOGICALLY STOPPED stream whose physical teardown
             * is merely deferred (PR #42 third-review corrective).
             *
             * Task 030B made Stop logical-now/physical-later: with a queued
             * frame or a live lease still holding a provider buffer, Stop
             * returns AMS_MEL_OK and the lifecycle stays Stopping until the
             * last release performs the deferred teardown and publishes
             * Stopped. Reporting AMS_MEL_PROVIDER_FAILED for a Start in that
             * window described a healthy deferral as a provider failure, and
             * did so nondeterministically -- whether a Start after a healthy
             * Stop saw Stopping or Stopped depended purely on whether the
             * provider's producer happened to leave a frame queued.
             *
             * STREAM_STOPPED is both the truthful answer and the one Receive
             * already gives for this same state, so Start and Receive now
             * agree. A genuinely poisoned stream is Failed, not Stopping, and
             * still reports AMS_MEL_PROVIDER_FAILED above. */
            case Lifecycle::Stopping: return AMS_MEL_STREAM_STOPPED;
            case Lifecycle::Attached: break;
            }
            if (!state.channel || state.callback->acquisition_epoch == UINT64_MAX)
                return AMS_MEL_PROVIDER_FAILED;
            prepare_buffers = state.buffers.empty();
            channel = state.channel;
            ++state.requests;
            ++state.callback->acquisition_epoch;
            state.acquisition_transition = true;
            state.callback->lifecycle = Lifecycle::Starting;
        }
    } catch (...) {
        diagnostic("stream state transition failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
    auto status = AMS_MEL_OK;
    auto returned = irmel::Return::Success;
    try {
        /* Register once. Re-enable can race an older callback or lease release:
         * never rebuild its slot arrays, byte ranges or registered buffers. */
        if (prepare_buffers) {
            state.storage.reserve(state.buffer_count);
            state.buffers.reserve(state.buffer_count);
            for (std::size_t i = 0; i < state.buffer_count; ++i) {
                auto buffer = state.buffer_factory(state.instance, state.session->manager);
                if (!buffer) throw std::runtime_error("getBuffer returned null");
                state.storage.emplace_back(state.buffer_size);
                if (buffer->init(state.storage.back().data(), state.buffer_size,
                                 static_cast<std::int64_t>(i)) != irmel::Return::Success ||
                    channel->registerBuffer(buffer) != irmel::Return::Success) {
                    throw std::runtime_error("buffer initialization or registration failed");
                }
                state.buffers.push_back(std::move(buffer));
            }
            {
                std::lock_guard lock{state.callback->mutex};
                // Application ranges already published before first Start survive.
                for (const auto& bytes : state.storage)
                    state.callback->registered_ranges.push_back(
                        {reinterpret_cast<std::uintptr_t>(bytes.data()), bytes.size()});
            }
        }
        bool enable;
        {
            std::lock_guard lock{state.callback->mutex};
            enable = state.callback->lifecycle == Lifecycle::Starting &&
                !state.callback->uncertain_release.load(std::memory_order_acquire);
            if (enable) {
                state.callback->accepting = true;
                /* An attempted Enable owes one cleanup Disable, even on failure. */
                state.enable_attempted = true;
            } else {
                status = (state.callback->lifecycle == Lifecycle::Failed ||
                          state.callback->lifecycle == Lifecycle::Starting)
                    ? AMS_MEL_PROVIDER_FAILED : AMS_MEL_STREAM_STOPPED;
            }
        }
        if (enable) {
            returned = channel->enable();
            if (returned != irmel::Return::Success) status = AMS_MEL_PROVIDER_FAILED;
        }
    } catch (const std::bad_alloc&) {
        status = AMS_MEL_INTERNAL_ERROR;
    } catch (...) {
        status = AMS_MEL_PROVIDER_FAILED;
    }
    channel.reset();
    try {
        {
            std::lock_guard lock{state.callback->mutex};
            if (status == AMS_MEL_OK) {
                switch (state.callback->lifecycle) {
                case Lifecycle::Starting: state.callback->lifecycle = Lifecycle::Running; break;
                case Lifecycle::Failed: status = AMS_MEL_PROVIDER_FAILED; break;
                default: status = AMS_MEL_STREAM_STOPPED; break;
                }
            }
        }
        if (status != AMS_MEL_OK && status != AMS_MEL_STREAM_STOPPED) logical_stop(state, true);
        if (!finish_acquisition_transition(state_ptr) &&
            (status == AMS_MEL_OK || status == AMS_MEL_STREAM_STOPPED))
            status = AMS_MEL_PROVIDER_FAILED;
        if (returned != irmel::Return::Success)
            ams_mel::internal::write_ir_channel_return(
                "acquisition Image enable failed; provider Return: ", returned, out, capacity, required);
        else
            diagnostic(status == AMS_MEL_OK ? "" : "acquisition Image Start failed or was stopped",
                       out, capacity, required);
        return status;
    } catch (...) {
        retain_image_with_uncertain_cleanup(state_ptr);
        return AMS_MEL_INTERNAL_ERROR;
    }
}

extern "C" ams_mel_status_t ams_mel_ir_stream_receive(
    ams_mel_ir_stream *stream, std::uint32_t timeout_ms,
    ams_mel_ir_frame_v1 *frame, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!stream || !frame || (!frame->pixels && frame->pixel_capacity != 0U) ||
        (!out && capacity != 0U)) return AMS_MEL_INVALID_ARGUMENT;
    if (stream->state->control_only) {
        diagnostic("image receive unavailable on control-only attachment", out, capacity, required);
        return AMS_MEL_INITIALIZATION_FAILED;
    }
    if (stream->state->callback->acquisition.depth != 8) {
        diagnostic("use stream_receive_snapshot_v2 for this profile", out, capacity, required);
        return AMS_MEL_INITIALIZATION_FAILED;
    }
    /* Owned-copy compatibility path, unchanged externally: the caller's bytes
     * are filled from the retained provider buffer and the provider buffer is
     * then released, so the returned frame keeps no provider dependency. The
     * copy happens under the lock because the queued frame is still owned by
     * the queue there; the provider release() afterwards is deliberately
     * outside the lock. */
    std::shared_ptr<irmel::Buffer> consumed;
    /* Travels with the consumed buffer so the release below already owns its
     * allocation-free emergency owner. */
    std::size_t consumed_retention = no_retention_slot;
    ams_mel_status_t status = AMS_MEL_INTERNAL_ERROR;
    try {
        const auto& state = *stream->state;
        std::unique_lock lock{state.callback->mutex};
        /* Stopping is terminal for waiting: a logical Stop/Close has already
         * happened, so no further frame can be queued even though physical
         * teardown may remain deferred behind a pending Navigation request or
         * a retained provider buffer. */
        const auto terminal = [&state] {
            return state.callback->lifecycle == Lifecycle::Stopping ||
                   state.callback->lifecycle == Lifecycle::Stopped ||
                   state.callback->lifecycle == Lifecycle::Failed;
        };
        if (state.callback->queue.empty() && !terminal()) {
            (void)state.callback->ready.wait_for(lock,
                std::chrono::milliseconds{timeout_ms}, [&] {
                    return !state.callback->queue.empty() || terminal();
                });
        }
        if (state.callback->queue.empty()) {
            if (state.callback->lifecycle == Lifecycle::Failed)
                return AMS_MEL_PROVIDER_FAILED;
            return terminal() ? AMS_MEL_STREAM_STOPPED : AMS_MEL_TIMEOUT;
        }
        QueuedFrame& queued = state.callback->queue.front();
        frame->pixel_required = queued.payload_size;
        if (!frame->pixels || frame->pixel_capacity < queued.payload_size) {
            /* The frame stays queued and the buffer stays retained. */
            return AMS_MEL_BUFFER_TOO_SMALL;
        }
        std::uint8_t *pixels = frame->pixels;
        const std::size_t pixel_capacity = frame->pixel_capacity;
        const auto& metadata = queued.view;
        frame->system_time_ns = metadata.system_time_ns;
        frame->integration_time_ns = metadata.integration_time_ns;
        frame->width = metadata.width; frame->height = metadata.height;
        frame->bits_per_pixel = metadata.bits_per_pixel;
        frame->number_of_bands = metadata.number_of_bands;
        frame->horizontal_fov_rad = metadata.horizontal_fov_rad;
        frame->vertical_fov_rad = metadata.vertical_fov_rad;
        frame->pixel_format = metadata.pixel_format;
        frame->frame_id = metadata.frame_id; frame->subframe_id = metadata.subframe_id;
        frame->subframe_total = metadata.subframe_total; frame->image_type = metadata.image_type;
        frame->image_flip = metadata.image_flip; frame->image_flags = 0U;
        for (const auto flag : queued.flags) frame->image_flags |= UINT32_C(1) << flag;
        frame->dither_row = metadata.dither_row; frame->dither_column = metadata.dither_column;
        frame->row_offset = metadata.row_offset; frame->column_offset = metadata.column_offset;
        frame->band_index = metadata.band_index;
        frame->pixels = pixels;
        frame->pixel_capacity = pixel_capacity;
        frame->pixel_required = queued.payload_size;
        if (queued.payload_size != 0U && queued.payload != nullptr)
            std::memcpy(pixels, queued.payload, queued.payload_size);
        /* Take the checked-out buffer out of the queue; the release below
         * returns it to the provider and decrements retained_frames. */
        consumed = std::move(queued.buffer);
        consumed_retention = queued.retention;
        queued.retention = no_retention_slot;
        state.callback->queue.pop_front();
        status = AMS_MEL_OK;
    } catch (...) {
        diagnostic("receive failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
    if (consumed && !release_retained_buffer(stream->state, std::move(consumed),
                                             consumed_retention, nullptr,
                                             AMS_MEL_IR_IMAGE_RELEASE_OWNED_COPY)) {
        diagnostic("provider buffer release failed; provider graph retained",
                   out, capacity, required);
        return AMS_MEL_PROVIDER_FAILED;
    }
    /* A lease release can be the last outstanding obligation. */
    (void)finish_deferred_cleanup_from_external_owner(stream->state);
    return status;
}

static ams_mel_status_t receive_snapshot(
    ams_mel_ir_stream *stream, std::uint32_t timeout_ms,
    ams_mel_ir_frame_snapshot **snapshot, ams_mel_ir_representation_v1 *representation,
    char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!stream || !snapshot || *snapshot || (!out && capacity != 0U))
        return AMS_MEL_INVALID_ARGUMENT;
    if (!representation && stream->state->callback->acquisition.depth != 8) {
        diagnostic("use stream_receive_snapshot_v2 for this profile", out, capacity, required);
        return AMS_MEL_INITIALIZATION_FAILED;
    }
    if (stream->state->control_only) {
        diagnostic("image receive unavailable on control-only attachment", out, capacity, required);
        return AMS_MEL_INITIALIZATION_FAILED;
    }
    try {
        const auto& state = *stream->state;
        std::unique_lock lock{state.callback->mutex};
        /* Identical terminal semantics to the legacy Receive: Stopping is a
         * logical stop and must not wait for deferred physical teardown. */
        const auto terminal = [&state] { return state.callback->lifecycle == Lifecycle::Stopping ||
            state.callback->lifecycle == Lifecycle::Stopped ||
            state.callback->lifecycle == Lifecycle::Failed; };
        if (state.callback->queue.empty() && !terminal()) {
            (void)state.callback->ready.wait_for(lock, std::chrono::milliseconds{timeout_ms}, [&] {
                return !state.callback->queue.empty() || terminal(); });
        }
        if (state.callback->queue.empty()) {
            if (state.callback->lifecycle == Lifecycle::Failed) return AMS_MEL_PROVIDER_FAILED;
            return terminal() ? AMS_MEL_STREAM_STOPPED : AMS_MEL_TIMEOUT;
        }
        auto owner = std::make_unique<ams_mel_ir_frame_snapshot>();
        /* Queue -> snapshot handoff. The retained provider Buffer moves with
         * the frame, so retained_frames is deliberately unchanged here: the
         * same buffer is still checked out, only its owner changed. The
         * snapshot also retains the provider graph so the borrowed span, the
         * Buffer object, and the provider release() implementation all stay
         * valid until snapshot_close. */
        owner->frame = std::move(state.callback->queue.front());
        state.callback->queue.pop_front();
        owner->state = stream->state;
        owner->frame.bind();
#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
        /* Test-only malformed-span injection. Real providers cannot produce
         * these spans through bind(), but every consumer binding must still
         * fail closed instead of dereferencing them, so the test facade can
         * publish exactly the three degenerate shapes. The variable is not
         * consumed, so a scenario stays armed for every frame it receives. */
        if (const char *span = std::getenv("AMS_MEL_TEST_SNAPSHOT_PIXEL_SPAN"); span != nullptr) {
            if (std::strcmp(span, "null-nonzero") == 0)
                owner->frame.view.pixels = {nullptr, owner->frame.payload_size};
            else if (std::strcmp(span, "oversize") == 0)
                owner->frame.view.pixels = {owner->frame.payload,
                                            std::numeric_limits<std::size_t>::max()};
            else if (std::strcmp(span, "empty") == 0)
                owner->frame.view.pixels = {nullptr, 0U};
        }
        /* Test-only zero-copy alias hook. Task 030B extends it to the fourth
         * field, the provider's own Buffer::getImageAddress(), so a consumer
         * binding can prove the full three-way identity
         *
         *     Buffer::getImageAddress() == snapshot pixels.data == Ada view
         *
         * rather than only the native-to-Ada half. It publishes no new export
         * and no new ABI type, writes only when the test explicitly names a
         * log, and records
         * "<frame_id> <pixel-data-address> <size> <provider-image-address>". */
        if (const char *log = std::getenv("AMS_MEL_TEST_SNAPSHOT_ADDRESS_LOG"); log != nullptr) {
            std::uintptr_t provider_address = 0U;
            if (owner->frame.buffer) {
                try {
                    provider_address = reinterpret_cast<std::uintptr_t>(
                        owner->frame.buffer->getImageAddress());
                } catch (...) {
                    provider_address = 0U;
                }
            }
            std::ofstream stream{log, std::ios::app};
            stream << owner->frame.view.frame_id << ' '
                   << reinterpret_cast<std::uintptr_t>(owner->frame.view.pixels.data) << ' '
                   << owner->frame.view.pixels.size << ' '
                   << provider_address << '\n';
        }
#endif
        if (representation) *representation = owner->frame.representation;
        *snapshot = owner.release();
        return AMS_MEL_OK;
    } catch (...) {
        diagnostic("snapshot receive failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
}

extern "C" ams_mel_status_t ams_mel_ir_stream_receive_snapshot(
    ams_mel_ir_stream *stream, std::uint32_t timeout_ms, ams_mel_ir_frame_snapshot **snapshot,
    char *out, std::size_t capacity, std::size_t *required) noexcept
{
    return receive_snapshot(stream, timeout_ms, snapshot, nullptr, out, capacity, required);
}

extern "C" ams_mel_status_t ams_mel_ir_stream_receive_snapshot_v2(
    ams_mel_ir_stream *stream, std::uint32_t timeout_ms, ams_mel_ir_frame_snapshot **snapshot,
    ams_mel_ir_representation_v1 *representation, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    if (!representation) return AMS_MEL_INVALID_ARGUMENT;
    return receive_snapshot(stream, timeout_ms, snapshot, representation, out, capacity, required);
}

extern "C" ams_mel_status_t ams_mel_ir_frame_snapshot_view(
    const ams_mel_ir_frame_snapshot *snapshot, const ams_mel_ir_frame_snapshot_v1 **view,
    char *out, std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!snapshot || !view || (!out && capacity != 0U)) return AMS_MEL_INVALID_ARGUMENT;
    *view = &snapshot->frame.view;
    return AMS_MEL_OK;
}

extern "C" ams_mel_status_t ams_mel_ir_frame_snapshot_storage_bounds_v1(
    const ams_mel_ir_frame_snapshot *snapshot, ams_mel_ir_frame_storage_bounds_v1 *out_bounds) noexcept
{
    if (!snapshot || !out_bounds) return AMS_MEL_INVALID_ARGUMENT;
    *out_bounds = snapshot->frame.storage_bounds;
    return AMS_MEL_OK;
}

namespace {
bool close_frame_snapshot(ams_mel_ir_frame_snapshot **snapshot,
                          ams_mel_ir_release_result_v1 *observation,
                          std::uint32_t reason = 0) noexcept
{
    /* Closing a null handle succeeds, so explicit Close stays idempotent. */
    if (!*snapshot) return true;
    /* Take ownership of the owner and of the checked-out provider buffer
     * before any provider call, so the snapshot cannot be closed twice and
     * release() cannot be invoked twice for the same buffer. */
    std::unique_ptr<ams_mel_ir_frame_snapshot> owner{*snapshot};
    *snapshot = nullptr;
    auto state = std::move(owner->state);
    auto buffer = std::move(owner->frame.buffer);
    /* Dedicated retention slot, acquired in the provider callback before any
     * release() for this buffer could be attempted. */
    const std::size_t retention = owner->frame.retention;
    owner->frame.retention = no_retention_slot;
    /* The borrowed span is dead as soon as the buffer goes back. */
    owner->frame.payload = nullptr;
    owner->frame.payload_size = 0U;
    owner->frame.view.pixels = {nullptr, 0U};
    owner.reset();
    if (!state) return true;
    /* Task 030B: closing a lease now performs a provider call and can fail.
     * A failed release leaves ownership uncertain, so the graph is retained
     * rather than freed and the caller is told the truth. */
    const bool released = release_retained_buffer(state, std::move(buffer),
                                                  retention, observation, reason);
    image_cleanup_barrier("snapshot-completion");
#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
    if (released && std::getenv("AMS_MEL_TEST_SKIP_FINAL_SNAPSHOT_CLEANUP")) {
        /* Mutate ONLY final external cleanup handoff, after successful release.
         * The pin prevents unsafe destruction while the test proves cleanup
         * is owed. Rescue on the application test thread uses the real helper. */
        lost_cleanup_observer = state;
        return true;
    }
#endif
    /* This may have been the final outstanding obligation. */
    bool deferred = false;
    const auto cleanup = finish_deferred_cleanup_from_external_owner(
        state, false, observation ? &deferred : nullptr);
    if (observation) {
        if (cleanup == ImageCleanupOutcome::Succeeded)
            observation->image_cleanup = AMS_MEL_IR_RELEASE_CLEANUP_SUCCEEDED;
        else if (cleanup == ImageCleanupOutcome::Failed)
            observation->image_cleanup = AMS_MEL_IR_RELEASE_CLEANUP_FAILED;
        else if (deferred)
            observation->image_cleanup = AMS_MEL_IR_RELEASE_CLEANUP_DEFERRED;
    }
    return released && cleanup != ImageCleanupOutcome::Failed;
}
}

extern "C" ams_mel_status_t ams_mel_ir_frame_snapshot_return_v1(
    ams_mel_ir_frame_snapshot **snapshot, std::uint32_t reason) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    if (!snapshot || (reason != AMS_MEL_IR_IMAGE_RELEASE_OWNED_COPY &&
                      reason != AMS_MEL_IR_IMAGE_RELEASE_SNAPSHOT_CLEANUP &&
                      reason != AMS_MEL_IR_IMAGE_RELEASE_LEASE_FINALIZED))
        return AMS_MEL_INVALID_ARGUMENT;
    return close_frame_snapshot(snapshot, nullptr, reason) ? AMS_MEL_OK : AMS_MEL_PROVIDER_FAILED;
}

extern "C" ams_mel_status_t ams_mel_ir_frame_snapshot_close(
    ams_mel_ir_frame_snapshot **snapshot, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!snapshot || (!out && capacity != 0U)) return AMS_MEL_INVALID_ARGUMENT;
    if (!close_frame_snapshot(snapshot, nullptr)) {
        diagnostic("provider buffer release failed; provider graph retained",
                   out, capacity, required);
        return AMS_MEL_PROVIDER_FAILED;
    }
    return AMS_MEL_OK;
}

extern "C" ams_mel_status_t ams_mel_ir_frame_snapshot_close_v1(
    ams_mel_ir_frame_snapshot **snapshot, ams_mel_ir_release_result_v1 *result,
    char *out, std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!snapshot || !result || (!out && capacity != 0U)) return AMS_MEL_INVALID_ARGUMENT;
    ams_mel_ir_release_result_v1 observation{};
    (void)close_frame_snapshot(snapshot, &observation);
    *result = observation;
    return AMS_MEL_OK;
}

extern "C" ams_mel_status_t ams_mel_ir_stream_get_counters(
    const ams_mel_ir_stream *stream, ams_mel_ir_stream_counters_v1 *counters,
    char *out, std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    try {
        if (!stream || !counters || (!out && capacity != 0U))
            return AMS_MEL_INVALID_ARGUMENT;
        std::lock_guard lock{stream->state->callback->mutex};
        *counters = stream->state->callback->counters;
        return AMS_MEL_OK;
    } catch (...) {
        diagnostic("counter query failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
}

extern "C" ams_mel_status_t ams_mel_ir_stream_get_capabilities(
    ams_mel_ir_stream *stream, ams_mel_ir_channel_capability **output, char *out,
    std::size_t capacity, std::size_t *required) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    if (!stream || !output || *output || (!out && capacity != 0U))
        return AMS_MEL_INVALID_ARGUMENT;
    return image_capability(stream->state, output, out, capacity, required);
}

namespace {
ams_mel_status_t stop_image_stream(
    ams_mel_ir_stream *stream, char *out, std::size_t capacity,
    std::size_t *required, ams_mel_ir_detach_result_v1 *result = nullptr,
    ams_mel_ir_detach_observation **observation = nullptr) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    try {
        if (!out && capacity != 0U) return AMS_MEL_INVALID_ARGUMENT;
        if (!stream) return result ? AMS_MEL_OK : AMS_MEL_INVALID_ARGUMENT;
        const auto state_ptr = stream->state;
        auto& state = *state_ptr;
        ams_mel::internal::DetachObservationOwner ticket;
        bool failed;
        {
            /* channel must be inspected under the teardown lock: the
             * Navigation completion thread may be resetting it concurrently. */
            std::unique_lock lock{state.callback->mutex};
            if (result) result->owner_disposition = AMS_MEL_IR_DETACH_OWNER_REJECTED;
            if (state.application_buffers.count) return AMS_MEL_PROVIDER_FAILED;
            close_cleanup_wait_barrier(state.cleanup_in_progress);
            state.cleanup_done.wait(lock, [&state] { return !state.cleanup_in_progress; });
            if (result) {
                result->owner_disposition = AMS_MEL_IR_DETACH_OWNER_RETAINED;
                result->disable_failed = state.disable_failed || state.cleanup_disable_failed;
                if (state.cleanup_complete)
                    result->cleanup_state = state.cleanup_ok ? AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED
                                                            : AMS_MEL_IR_DETACH_CLEANUP_FAILED;
            }
            if (state.callback->lifecycle == Lifecycle::Stopped)
                return state.callback->uncertain_release.load(std::memory_order_acquire)
                    ? AMS_MEL_PROVIDER_FAILED : AMS_MEL_OK;
            failed = state.callback->lifecycle == Lifecycle::Failed;
            if (!state.channel)
                return failed ? AMS_MEL_PROVIDER_FAILED : AMS_MEL_OK;
            if (result) {
                // Reserve before changing admission. Repeated Stop while the
                // same deferred obligation is pending gets another ticket.
                if (state.stop_detach_observer) {
                    ticket.reset(ams_mel::internal::share_detach_observation(state.stop_detach_observer));
                } else {
                    ticket.reset(ams_mel::internal::reserve_detach_observation(state.stop_detach_observer));
                    state.detach_snapshot = ams_mel::internal::detach_pending;
                    publish_image_detach(state);
                }
            }
            // Linearize terminal admission with the registration count check;
            // do not leave an Attached window before logical_stop().
            if (state.los3d.queue) state.los3d.queue->stop();
            for (const auto& slot : state.image_candidates)
                if (slot.queue) stop_image_candidates(*slot.queue);
            state.callback->accepting = false;
            state.callback->lifecycle = failed ? Lifecycle::Failed : Lifecycle::Stopping;
        }
        const auto status = teardown(state_ptr, failed, out, capacity, required);
        if (result) {
            {
                std::lock_guard lock{state.callback->mutex};
                if (state.callback->uncertain_release.load(std::memory_order_acquire))
                    image_detach_blocked(state);
                else if (state.stop_detach_observer) // Refresh any sticky Disable failure.
                    publish_image_detach(state);
            }
            const auto read = ams_mel_ir_detach_observation_read_v1(ticket.get(), 0, result);
            if (read != AMS_MEL_OK) return read;
            if (result->cleanup_state == AMS_MEL_IR_DETACH_CLEANUP_PENDING)
                *observation = ticket.release();
        }
        return status;
    } catch (const std::bad_alloc&) {
        diagnostic("allocation failed during stream stop", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    } catch (...) {
        diagnostic("stream stop failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
}

/* Fill the Close snapshot at the existing handle decision, with the mutex
 * held. In particular the acquisition transition cannot finish between
 * publication of public_owner_closed and publication of its ticket. */
void observe_image_close(ImageStreamState& state, ams_mel_status_t status, bool consumed,
                         ams_mel_ir_detach_result_v1& result) noexcept
{
    if (state.callback->uncertain_release.load(std::memory_order_acquire))
        image_detach_blocked(state);
    if (state.detach_snapshot.cleanup_state == AMS_MEL_IR_DETACH_CLEANUP_NOT_OBSERVED) {
        if (state.cleanup_complete) {
            state.detach_snapshot.cleanup_state = state.cleanup_ok
                ? AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED
                : AMS_MEL_IR_DETACH_CLEANUP_FAILED;
        } else if (consumed) {
            state.detach_snapshot = ams_mel::internal::detach_pending;
        } else {
            state.detach_snapshot.cleanup_state = AMS_MEL_IR_DETACH_CLEANUP_RETAINED;
        }
    }
    result = state.detach_snapshot;
    result.owner_disposition = consumed ? AMS_MEL_IR_DETACH_OWNER_CONSUMED
                                        : AMS_MEL_IR_DETACH_OWNER_RETAINED;
    result.disable_failed = state.disable_failed || state.cleanup_disable_failed;
    if (!consumed && result.cleanup_state == AMS_MEL_IR_DETACH_CLEANUP_PENDING) {
        result.cleanup_state = AMS_MEL_IR_DETACH_CLEANUP_UNCERTAIN;
        if (result.detach_state == AMS_MEL_IR_DETACH_PENDING ||
            result.detach_state == AMS_MEL_IR_DETACH_IN_PROGRESS)
            result.detach_state = AMS_MEL_IR_DETACH_UNCERTAIN;
    }
    if (status != AMS_MEL_OK && result.cleanup_state == AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED) {
        result.cleanup_state = AMS_MEL_IR_DETACH_CLEANUP_FAILED;
        state.detach_snapshot.cleanup_state = result.cleanup_state;
    }
    publish_image_detach(state);
}

ams_mel_status_t close_image_stream(
    ams_mel_ir_stream **stream, char *out, std::size_t capacity,
    std::size_t *required, ams_mel_ir_detach_result_v1 *result = nullptr,
    ams_mel_ir_detach_observation **observation = nullptr) noexcept
{
    const ams_mel::internal::ProviderCallScope provider_scope;
    diagnostic("", out, capacity, required);
    try {
        if (!stream || (!out && capacity != 0U)) return AMS_MEL_INVALID_ARGUMENT;
        ams_mel_ir_stream *owned = *stream;
        if (!owned) return AMS_MEL_OK;
        const auto state_ptr = owned->state;
        auto& state = *state_ptr;
        ams_mel::internal::DetachObservationOwner ticket;
        {
            std::lock_guard lock{state.callback->mutex};
            if (result) result->owner_disposition = AMS_MEL_IR_DETACH_OWNER_REJECTED;
            if (state.application_buffers.count) return AMS_MEL_PROVIDER_FAILED;
            if (result) {
                // Reserve before admission changes. Exclude any historical Stop
                // Return, but adopt an attempt already owned by a live claimant.
                ticket.reset(ams_mel::internal::reserve_detach_observation(state.detach_observer));
                if (!state.cleanup_in_progress && !state.stop_detach_observer)
                    state.detach_snapshot = {};
            }
        }
        auto status = stop_image_stream(owned, out, capacity, required);
        {
            std::lock_guard lock{state.callback->mutex};
            if (state.application_buffers.count) {
                if (result) state.detach_observer.reset();
                return AMS_MEL_PROVIDER_FAILED;
            }
            if (result) result->owner_disposition = AMS_MEL_IR_DETACH_OWNER_RETAINED;
            if (state.acquisition_transition) {
                state.public_owner_closed = true;
                if (result) {
                    observe_image_close(state, status, true, *result);
                    if (result->cleanup_state == AMS_MEL_IR_DETACH_CLEANUP_PENDING)
                        *observation = ticket.release();
                }
                *stream = nullptr;
                // The transition still owns the graph; never destroy it here.
                delete owned;
                return status;
            }
        }
        /* Task 030B Close policy. Close is not Stop: once the public stream
         * owner is gone, a frame that was queued but never acquired can never
         * be consumed by that caller, so leaving it queued would strand a
         * provider buffer in an unreachable queue. Discard those frames here
         * and hand their provider buffers back.
         *
         *   Close -> logical stop
         *         -> discard still-queued, not-yet-acquired frames
         *         -> release those provider buffers safely
         *         -> preserve already-dequeued live Frame_Lease objects
         *         -> defer final physical teardown until
         *              requests == 0 AND retained_frames == 0 AND
         *              release_obligations == 0 AND !uncertain_release
         *
         * Ownership is moved out under the lock and every provider release()
         * runs unlocked, so no provider code is entered while the teardown
         * mutex is held. */
        if (!discard_queued_frames(state_ptr) &&
            !suppress_discard_failure_failpoint())
            status = AMS_MEL_PROVIDER_FAILED;
        if (state.callback->uncertain_release.load(std::memory_order_acquire) &&
            !suppress_discard_failure_failpoint())
            status = AMS_MEL_PROVIDER_FAILED;
        /* Stop's join is not a quiescence guarantee while the channel is
         * attached: a callback may enter after Stop and even after discard. */
        /* Test-only: allows a regression to run the final Navigation
         * completion and its deferred cleanup exactly here, after the logical
         * Stop but before the owner-release decision is committed. */
        image_cleanup_barrier("close-decision");
        const auto cleanup = finish_deferred_cleanup_from_external_owner(state_ptr, true);
        if (cleanup == ImageCleanupOutcome::Failed && !suppress_discard_failure_failpoint())
            status = AMS_MEL_PROVIDER_FAILED;
        bool release_owner;
        {
            std::lock_guard lock{state.callback->mutex};
            /* The helper either transferred responsibility atomically to a
             * child, completed teardown, or failed. This is handle policy,
             * not another release-work join/cleanup admission algorithm. */
            release_owner = state.public_owner_closed || state.cleanup_complete ||
                state.callback->uncertain_release.load(std::memory_order_acquire);
            if (release_owner) state.public_owner_closed = true;
            if (state.cleanup_complete && !state.cleanup_ok)
                status = AMS_MEL_PROVIDER_FAILED;
            if (state.callback->uncertain_release.load(std::memory_order_acquire) &&
                !suppress_discard_failure_failpoint())
                status = AMS_MEL_PROVIDER_FAILED;
            if (result) {
                observe_image_close(state, status, release_owner, *result);
                if (result->cleanup_state == AMS_MEL_IR_DETACH_CLEANUP_PENDING)
                    *observation = ticket.release();
                else
                    state.detach_observer.reset();
            }
        }
        if (!release_owner) {
            if (status == AMS_MEL_OK && !omit_release_obligation_gate_failpoint())
                status = AMS_MEL_PROVIDER_FAILED;
            if (status == AMS_MEL_PROVIDER_FAILED)
                diagnostic("channel detach failed; callback resources retained",
                           out, capacity, required);
            return status;
        }
        *stream = nullptr;
        delete owned;
        return status;
    } catch (const std::bad_alloc&) {
        diagnostic("allocation failed during stream close", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    } catch (...) {
        diagnostic("stream close failed", out, capacity, required);
        return AMS_MEL_INTERNAL_ERROR;
    }
}
} // namespace

extern "C" ams_mel_status_t ams_mel_ir_stream_stop(
    ams_mel_ir_stream *stream, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    return stop_image_stream(stream, out, capacity, required);
}

extern "C" ams_mel_status_t ams_mel_ir_stream_stop_with_result_v1(
    ams_mel_ir_stream *stream, ams_mel_ir_detach_result_v1 *result,
    ams_mel_ir_detach_observation **observation) noexcept
{
    if (!result || !observation || *observation) return AMS_MEL_INVALID_ARGUMENT;
    ams_mel_ir_detach_result_v1 value{};
    const auto status = stop_image_stream(stream, nullptr, 0, nullptr, &value, observation);
    if (status == AMS_MEL_INTERNAL_ERROR) return status;
    *result = value;
    return AMS_MEL_OK;
}

extern "C" ams_mel_status_t ams_mel_ir_stream_close(
    ams_mel_ir_stream **stream, char *out, std::size_t capacity,
    std::size_t *required) noexcept
{
    return close_image_stream(stream, out, capacity, required);
}

extern "C" ams_mel_status_t ams_mel_ir_stream_close_with_result_v1(
    ams_mel_ir_stream **stream, ams_mel_ir_detach_result_v1 *result,
    ams_mel_ir_detach_observation **observation) noexcept
{
    if (!stream || !result || !observation || *observation) return AMS_MEL_INVALID_ARGUMENT;
    ams_mel_ir_detach_result_v1 value{};
    const auto status = close_image_stream(stream, nullptr, 0, nullptr, &value, observation);
    if (status == AMS_MEL_INTERNAL_ERROR) return status;
    *result = value;
    return AMS_MEL_OK;
}
