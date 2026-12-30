#include <ams_mel/abi.h> // Test-only getter oracle; no facade linkage.
#include "scan_performance_fixture.h"
#include "scheduling_rep_mock.h"
#include <irmel/library/image/ImageChannel.h>
#include "lifecycle_timeline.hpp"
#include "mock_retirement.h"
#include <irmel/library/c2/C2Channel.h>
#include <irmel/library/health-status/HealthStatusChannel.h>
#include <irmel/library/instrumentation/InstrumentationChannel.h>
#include <irmel/library/track/TrackChannel.h>
#include <irmel/library/scheduling/SchedulingChannel.h>
#include <irmel/library/stacked-image/StackedImageChannel.h>
#include <irmel/library/stacked-image/StackedImageListener.h>
#include <irmel/library/irmel-types/FrameHeader.h>
#include <irmel/library/irmel-types/ImageListener.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <bit>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <functional>
#include <future>
#include <fcntl.h>
#include <limits>
#include <map>
#include <memory>
#include <mutex>
#include <new>
#include <optional>
#include <utility>
#include <variant>
#include <set>
#include <stdexcept>
#include <string>
#include <string_view>
#include <deque>
#include <thread>
#include <type_traits>
#include <vector>
#include <sys/mman.h>
#include <unistd.h>

namespace {
using namespace ams::iface;
using irmel::Return;
std::atomic<std::uint64_t> callback_buffers{};
std::atomic<std::uint64_t> buffer_releases{};
/* Buffers handed to a listener for which no release() has been attempted yet.
 * Incremented at checkout and decremented on the single release attempt,
 * whether that attempt succeeds, fails, or throws. A nonzero residual value at
 * Control destruction means the bridge is deliberately still holding those
 * buffers, which the corrected no-retention-slot path does on purpose. */
std::atomic<std::uint64_t> buffers_outstanding{};

/* One-shot, per-engine send-entry barrier. Only explicitly armed tests enter
 * it; no timing or sleep is used to decide whether a send has begun. */
struct C2SendBarrier {
    bool armed{}, entered{}, released{}, throws{};
};
/* Families 6 and 7 are the IRMEL-ADA-003 C2 and Image CameraCommand sends;
 * family 8 is the IRMEL-ADA-004 C2 CameraProtectCmd send, family 9 is the
 * IRMEL-ADA-005 CalibrationConfigurationCmd send, and family 10 is the
 * IRMEL-ADA-006 CalibrationStatusCmd send. IRMEL-ADA-007 appends EraseCommand (11).
 * IRMEL-ADA-008 appends C2 SystemTrackDataResponse (12). */
C2SendBarrier c2_send_barriers[20];
unsigned send_entries[20]{};
std::mutex c2_send_mutex;
std::condition_variable c2_send_ready;

extern "C" __attribute__((visibility("default"))) int mock_c2_send_barrier(
    unsigned family, unsigned operation, unsigned throws)
{
    if (family >= std::size(c2_send_barriers) || operation > 3U) return 0;
    std::unique_lock lock{c2_send_mutex};
    if (operation == 3U) return static_cast<int>(send_entries[family]);
    auto& barrier = c2_send_barriers[family];
    if (operation == 0U) barrier = {true, false, false, throws != 0U};
    if (operation == 1U)
        return c2_send_ready.wait_for(lock, std::chrono::seconds{15},
                                     [&] { return barrier.entered; });
    if (operation == 2U) { barrier.released = true; c2_send_ready.notify_all(); }
    return 1;
}

void c2_send_boundary(unsigned family)
{
    std::unique_lock lock{c2_send_mutex};
    ++send_entries[family];
    auto& barrier = c2_send_barriers[family];
    if (!barrier.armed) return;
    barrier.entered = true;
    c2_send_ready.notify_all();
    if (!c2_send_ready.wait_for(lock, std::chrono::seconds{15},
                              [&] { return barrier.released; })) std::abort();
    barrier.armed = false;
    if (barrier.throws) throw std::runtime_error{"barrier send exception"};
}

/* Test-only provider promise gate: sends return real RequestFor futures. No
 * producer thread is needed; release removes promises under the mutex and
 * fulfils them outside it. The gate is shared across channels in a process. */
std::mutex completion_gate_mutex;
std::condition_variable completion_gate_ready;
struct HeldCompletion {
    unsigned family;
    std::function<void()> complete;
};
std::deque<HeldCompletion> completion_gate_pending;
std::uint64_t completion_gate_submitted{};
std::uint64_t completion_gate_released{};
bool completion_gate_exception{};
unsigned completion_gate_rejected_families{};
std::vector<std::pair<unsigned, std::weak_ptr<void>>> completion_results;

extern "C" __attribute__((visibility("default"))) unsigned mock_completion_live_results(
    unsigned family)
{
    std::lock_guard lock{completion_gate_mutex};
    unsigned live = 0;
    for (const auto& entry : completion_results)
        if (entry.first == family && !entry.second.expired()) ++live;
    return live;
}

template<class T>
mel::RequestFor<T> held_request(std::shared_ptr<T> result, unsigned family)
{
    auto promise = std::make_shared<std::promise<mel::ErrorOr<std::shared_ptr<T>>>>();
    auto future = promise->get_future();
    {
        std::lock_guard lock{completion_gate_mutex};
        completion_results.emplace_back(family, result);
        const bool exceptional = completion_gate_exception;
        const bool rejected = (completion_gate_rejected_families & (1U << family)) != 0U;
        completion_gate_pending.push_back({family, [promise, exceptional, rejected, result = std::move(result)] () mutable {
            if (exceptional) {
                result.reset();
                promise->set_exception(std::make_exception_ptr(std::runtime_error{"held future exception"}));
            } else if (rejected) {
                result.reset();
                promise->set_value(mel::ErrorOr<std::shared_ptr<T>>{mel::Error{
                    mel::ErrorCode::InsufficientResources, "provider resource rejection"}});
            } else promise->set_value(mel::ErrorOr<std::shared_ptr<T>>{std::move(result)});
        }});
        ++completion_gate_submitted;
    }
    completion_gate_ready.notify_all();
    return future;
}

/* Task 032B2 test-only ready common futures for the safe Ada Channel tests
 * ("health-ada-common", "instr-ada-common", "track-ada-common"). These
 * complete immediately so the Ada suite needs no dlsym provider gate. */
template<class T>
mel::RequestFor<T> ready_request(std::shared_ptr<T> result)
{
    std::promise<mel::ErrorOr<std::shared_ptr<T>>> promise;
    auto future = promise.get_future();
    promise.set_value(mel::ErrorOr<std::shared_ptr<T>>{std::move(result)});
    return future;
}

bool ada_common_scenario(const std::string& scenario)
{
    return scenario == "health-ada-common" || scenario == "instr-ada-common" ||
        scenario == "track-ada-common";
}

void require_ada_common_high_ids(const std::string& scenario,
                                 const irmel::ChannelCommsTestReq& request)
{
    if (ada_common_scenario(scenario) &&
        (request.getCommandID() != 0x80000001U || request.getChannelID() != 0xf0000002U ||
         request.getRequestID() != 0xe0000003U))
        throw std::runtime_error("Ada common CommsTest request conversion mismatch");
}

extern "C" __attribute__((visibility("default"))) int mock_completion_gate(
    unsigned operation, std::uint64_t amount, std::uint64_t *submitted,
    std::uint64_t *released)
{
    if (operation > 4U) return 0;
    if (operation == 3U) {
        std::lock_guard lock{completion_gate_mutex};
        completion_gate_exception = true;
    }
    if (operation == 4U) {
        // Legacy zero selects Mode; an explicit mask can select the two
        // inherited request families without changing the promise gate.
        std::lock_guard lock{completion_gate_mutex};
        completion_gate_rejected_families = amount == 0 ? 1U : static_cast<unsigned>(amount);
    }
    if (operation == 1U) {
        std::unique_lock lock{completion_gate_mutex};
        if (!completion_gate_ready.wait_for(lock, std::chrono::seconds{15},
                [=] { return completion_gate_submitted >= amount; })) return 0;
    }
    if (operation == 2U) {
        for (std::uint64_t index = 0; index < amount; ++index) {
            std::function<void()> complete;
            {
                std::lock_guard lock{completion_gate_mutex};
                if (completion_gate_pending.empty()) return 0;
                complete = std::move(completion_gate_pending.front().complete);
                completion_gate_pending.pop_front();
                ++completion_gate_released;
            }
            complete();
        }
    }
    std::lock_guard lock{completion_gate_mutex};
    if (submitted) *submitted = completion_gate_submitted;
    if (released) *released = completion_gate_released;
    return 1;
}

/* Release a specified worker family in a controlled wave, without depending
 * on the order in which channels were submitted. 0..5 match the test probe;
 * 6/7 are the mock C2/Image CameraCommand sends (both probe family Camera);
 * 8 is the mock C2 CameraProtectCmd send (probe family CameraProtect);
 * 9 is CalibrationConfigurationCmd (probe family CalibrationConfiguration);
 * 10 is CalibrationStatusCmd (probe family CalibrationStatus);
 * 11 is EraseCommand (probe family Erase); 12 is the C2
 * SystemTrackDataResponse send (probe family C2SystemResponse). Track Disable
 * qualification uses 5 for updates and 19 for system responses (both Track). */
extern "C" __attribute__((visibility("default"))) int mock_completion_release_family(
    unsigned family, unsigned amount)
{
    if (family >= std::size(c2_send_barriers)) return 0;
    for (unsigned index = 0; index < amount; ++index) {
        std::function<void()> complete;
        {
            std::lock_guard lock{completion_gate_mutex};
            const auto it = std::find_if(completion_gate_pending.begin(),
                completion_gate_pending.end(), [family](const HeldCompletion& entry) {
                    return entry.family == family;
                });
            if (it == completion_gate_pending.end()) return 0;
            complete = std::move(it->complete);
            completion_gate_pending.erase(it);
            ++completion_gate_released;
        }
        complete();
    }
    return 1;
}

/* Task 030B corrective instrumentation (PR #42 review).
 *
 * These observe exactly one thing: what happens to the callback Buffer wrapper
 * after a release() that the provider deliberately failed. They are test-only
 * provider state and are not part of the MEL provider interface or the public
 * C ABI.
 *
 * failed_release_buffer is WEAK on purpose. If the bridge dropped the last
 * reference to the callback wrapper after an uncertain release, this weak_ptr
 * would expire and the regression would fail; holding it strongly here would
 * mask exactly the defect being tested. */
std::mutex failed_release_mutex;
std::weak_ptr<irmel::Buffer> failed_release_buffer;
std::atomic<std::uint64_t> failed_release_attempts{};
std::atomic<std::uint64_t> failed_buffers_destroyed{};
std::atomic<std::uint64_t> image_channels_destroyed{};
std::atomic<std::uint64_t> controls_destroyed{};
/* Registered host byte range of the buffer whose release failed, plus a copy
 * of its contents at that moment, so the test can prove the provider's
 * registered host storage was neither freed nor reused. */
const unsigned char *failed_release_address{};
std::size_t failed_release_size{};
unsigned char failed_release_bytes[12]{};
bool failed_release_recorded{};
const irmel::Buffer *failed_release_raw{};
/* Every wrapper that ever had a failed release, for the whole process. This
 * is deliberately never cleared by the per-test reset: "the failed wrapper is
 * never destroyed" is a process-lifetime invariant, so a destructor running
 * long after its own regression finished must still be detected. */
std::set<const irmel::Buffer *> all_failed_release_raw;

/* Task 030B corrective (PR #42 second review) instrumentation.
 *
 * last_callback_wrapper is WEAK and is set for every per-callback wrapper the
 * mock hands to the listener, whether or not release() is ever attempted. It
 * lets the retention-slot-exhaustion regression prove the wrapper survives on
 * a path where release() is deliberately never called, so the failed-release
 * bookkeeping above never fires.
 *
 * destructor_driven_releases counts RequeueBuffer destructors that had to
 * perform the requeue themselves because release() had not completed. For a
 * wrapper whose release already FAILED this is exactly the forbidden second
 * release; the negative control asserts it becomes nonzero only when the
 * bridge is deliberately told to drop the wrapper. */
std::weak_ptr<irmel::Buffer> last_callback_wrapper;
std::atomic<std::uint64_t> destructor_driven_releases{};

/* Task 030B corrective (PR #42 third review): the REGISTERED buffer underneath
 * the failed per-callback wrapper, held weakly.
 *
 * The registered MockBuffer objects live in ImageStreamState::buffers and their
 * host bytes live in ImageStreamState::storage; physical teardown clears both
 * in the same step. Observing this weak_ptr therefore tells a regression
 * directly whether cleanup freed the registered host storage an uncertain
 * provider hand-back forbids freeing. */
std::weak_ptr<irmel::Buffer> failed_release_registered;

/* Every registered MockBuffer destruction, for the whole process. Physical
 * teardown clearing ImageStreamState::buffers/storage is exactly what makes
 * this rise, so the post-drain teardown-recheck regression and its negative
 * mutation can distinguish "host storage kept" from "host storage freed". */
std::atomic<std::uint64_t> registered_buffers_destroyed{};

/* Destructions of a failed wrapper that the NEGATIVE CONTROL deliberately
 * provoked. They are counted apart from failed_buffers_destroyed so the
 * deliberate defect cannot mask a genuine one in any other regression. */
std::atomic<std::uint64_t> expected_failed_buffers_destroyed{};

/* True while the negative control has armed the bridge to drop a failed
 * wrapper, i.e. exactly when such a destruction is the expected outcome. */
bool expect_failed_buffer_drop() noexcept
{
    const char *value = std::getenv("AMS_MEL_TEST_DROP_FAILED_BUFFER");
    return value != nullptr && std::strcmp(value, "drop") == 0;
}

std::string long_rejection_description()
{
    return std::string(510U, 'x') + "\xE2\x82\xAC" + std::string(100U, 'y');
}

mel::UCI_ID metadata_id(std::uint8_t seed, std::string label)
{
    std::array<std::uint8_t, mel::UUID_SIZE> uuid{};
    for (std::size_t index = 0; index < uuid.size(); ++index)
        uuid[index] = static_cast<std::uint8_t>(seed + index * 7U);
    return {uuid, std::move(label)};
}

irmel::FrameHeader rich_frame_header()
{
    mel::ForeignKey key{"face-\xCE\xB1", "system-\xE2\x82\xAC"};
    mel::ComponentLocation location{1.25, -2.5, 3.75, key};
    irmel::SensorInertialState first;
    first.setSystemTime(std::chrono::nanoseconds{-101});
    first.setQ_xyzw(irmel::Quaternion{1.0, 2.0, 3.0, 4.0});
    first.setQECEF_xyzw(irmel::Quaternion{5.0, 6.0, 7.0, 8.0});
    first.setSensorPosition(irmel::IR_Directional{9.0, 10.0, 11.0});
    first.setSensorVelocity(irmel::IR_Directional{12.0, 13.0, 14.0});
    first.setUncertainties(irmel::Uncertainty{0x81234567U, 0xfedcba98U});
    irmel::SensorInertialState second;
    second.setSystemTime(std::chrono::nanoseconds{202});
    second.setQ_xyzw(irmel::Quaternion{15.0, 16.0, 17.0, 18.0});
    second.setQECEF_xyzw(irmel::Quaternion{19.0, 20.0, 21.0, 22.0});
    second.setSensorPosition(irmel::IR_Directional{23.0, 24.0, 25.0});
    second.setSensorVelocity(irmel::IR_Directional{26.0, 27.0, 28.0});
    second.setUncertainties(irmel::Uncertainty{29U, 30U});
    irmel::SensorNavState nav;
    nav.setPosition(irmel::IR_Directional{31.0, 32.0, 33.0}); nav.setPositionError({34,35,36,37});
    nav.setVelocity(irmel::IR_Directional{38.0,39.0,40.0}); nav.setVelocityError({41,42,43,44});
    nav.setAccel(irmel::IR_Directional{45.0,46.0,47.0}); nav.setAccelError({48,49,50,51});
    nav.setEulerOrientation(mel::Euler{52,53,54}); nav.setOrientationError({55,56,57,58});
    nav.setQuaternionOrientationVel(irmel::Quaternion{59,60,61,62}); nav.setOrientationVelError({63,64,65,66});
    nav.setEulerOrientationAccel(mel::Euler{67,68,69}); nav.setOrientationAccelError({70,71,72,73});
    nav.setCoordinateSystem(irmel::CoordinateSystemType::NED_PLATFORM);
    irmel::SensorNavState nav2;
    nav2.setPosition(irmel::IR_Directional{74,75,76}); nav2.setPositionError({77,78,79,80});
    nav2.setVelocity(irmel::IR_Directional{81,82,83}); nav2.setVelocityError({84,85,86,87});
    nav2.setAccel(irmel::IR_Directional{88,89,90}); nav2.setAccelError({91,92,93,94});
    nav2.setQuaternionOrientation(irmel::Quaternion{95,96,97,98}); nav2.setOrientationError({99,100,101,102});
    nav2.setEulerOrientationVel(mel::Euler{103,104,105}); nav2.setOrientationVelError({106,107,108,109});
    nav2.setQuaternionOrientationAccel(irmel::Quaternion{110,111,112,113}); nav2.setOrientationAccelError({114,115,116,117});
    nav2.setCoordinateSystem(irmel::CoordinateSystemType::NED_SENSOR);
    return {std::chrono::nanoseconds{-123456789}, std::chrono::nanoseconds{987654321},
        4U, 3U, 8U, 1U, 1.25, 2.5, {location, 0xf1234567U}, irmel::PixelFormat::Mono,
        0xfedcba98U, 17U, 19U, irmel::ImageType::Reserved13, irmel::ImageFlip::Both,
        {irmel::ImageFlag::StareSnapshot, irmel::ImageFlag::ScanFirst,
         irmel::ImageFlag::StareSnapshot, irmel::ImageFlag::ScanLast},
        -0.75, 0.625, 23U, 29U, {first, second}, {nav, nav2}, 31U};
}

mel::BIT_Configuration rich_bit_configuration()
{
    return mel::BIT_Configuration{{
        mel::BIT_Type{metadata_id(0x80U, "BIT-\xCE\xB1"),
            mel::BIT_ControlInterface::SubsystemBITCommand,
            {"sensor", "optical-\xE2\x82\xAC"},
            {metadata_id(0x90U, "component one"), metadata_id(0xa0U, "component-\xCE\xB2")},
            std::chrono::nanoseconds{123456789}},
        mel::BIT_Type{metadata_id(0xf0U, "startup"),
            mel::BIT_ControlInterface::SubsystemInitiated, {}, {},
            std::chrono::nanoseconds{0}}}};
}

mel::BIT_Status rich_bit_status()
{
    std::vector<mel::ActiveBIT> active{
        {metadata_id(0x81U, "active negative"), std::chrono::nanoseconds{-5}, 1.25},
        {metadata_id(0x82U, "active zero"), std::chrono::nanoseconds{0}, 0.0},
        {metadata_id(0x83U, "active positive"), std::chrono::nanoseconds{987654321}, 0.5}};
    std::vector<mel::CompletedBIT> completed{
        {metadata_id(0x91U, "completed pass"), std::chrono::nanoseconds{42},
         mel::BIT_Result::Pass, "", {{"item pass", mel::BIT_Result::Pass, ""},
          {"item-\xCE\xB3", mel::BIT_Result::Fail, "item reason"}}},
        {metadata_id(0x92U, "completed fail"), std::chrono::nanoseconds{-99},
         mel::BIT_Result::Fail, "failure-\xE2\x82\xAC", {}}};
    std::vector<mel::FaultData> data{{"temperature", "101", "integer", "\xC2\xB0" "C"},
                                     {"phase-\xCE\xB4", "bad", "text", ""}};
    std::vector<mel::FaultAmbiguityGroup> groups{
        {{metadata_id(0xb1U, "diagnostic one"), metadata_id(0xb2U, "diagnostic two")},
         {metadata_id(0xc1U, "ambiguous one"), metadata_id(0xc2U, "ambiguous two")}},
        {{metadata_id(0xb3U, "diagnostic three")}, {metadata_id(0xc3U, "ambiguous three")}}};
    std::vector<mel::Fault> faults{{metadata_id(0xd0U, "fault-\xCE\xB6"),
        mel::FaultSeverity::Warning, mel::FaultState::Set, data,
        std::chrono::nanoseconds{-1234567}, "F-42", "overheat-\xE2\x82\xAC",
        {metadata_id(0xe1U, "fault component one"), metadata_id(0xe2U, "fault component two")},
        groups}};
    return {std::move(active), std::move(completed), std::move(faults)};
}

irmel::ChannelCapability rich_channel_capability()
{
    irmel::ChannelCapability value;
    value.setChanID(metadata_id(0x11U, "channel-\xCE\xB1"));
    value.setHeight(1080U); value.setWidth(1920U); value.setBitDepth(12U);
    value.setRowPitch(4096U); value.setBufferSize(8'388'608U);
    value.setImageSize(4'147'200U); value.setNumberOfBands(3U);
    value.setFormat(irmel::PixelFormat::RGB);
    value.setSensorTypes({irmel::SensorType::GIMBAL_HORIZONTAL,
                           irmel::SensorType::STEPSTARE});
    value.setPlatform(metadata_id(0x31U, "platform-\xE2\x82\xAC"));
    mel::ForeignKey key{"sensor-key", "system-\xCE\xB2"};
    value.setSensorLocation(mel::ComponentLocation{1.25, -2.5, 3.75, key});
    value.setChannelTypes({irmel::ChannelType::CommandAndControl,
                            irmel::ChannelType::Instrumentation,
                            irmel::ChannelType::Reserved2});
    value.setTaskScheduleDepth(17U); value.setOdmAvail(true); value.setNucAvail(true);
    value.setChannelMetadataCapabilities({
        irmel::ChannelMetadataCapabilityType::BadPixelList,
        irmel::ChannelMetadataCapabilityType::CommandStatus,
        irmel::ChannelMetadataCapabilityType::ChannelCommsTestRep,
        irmel::ChannelMetadataCapabilityType::Reserved10});
    value.setImageBands({
        {2U, {{irmel::BandType::IR_Longwave, 8.0e-6, 12.0e-6},
              {irmel::BandType::IR_Midwave, 3.0e-6, 5.0e-6}}},
        {9U, {{irmel::BandType::Visible_Red, 620.0e-9, 750.0e-9}}}});
    value.setNavFrames({irmel::CoordinateSystemType::NED_SENSOR,
                        irmel::CoordinateSystemType::ECEF});
    return value;
}

irmel::ChannelCapability control_image_capability()
{
    auto value = rich_channel_capability();
    value.setChannelTypes({irmel::ChannelType::IRSTImage});
    value.setHeight(0U); value.setWidth(0U); value.setBitDepth(0U);
    value.setRowPitch(0U); value.setBufferSize(0U); value.setImageSize(0U);
    value.setNumberOfBands(0U); value.setFormat(static_cast<irmel::PixelFormat>(0));
    return value;
}

irmel::BadPixelList rich_bad_pixels(std::uint32_t base = 0U)
{
    std::vector<irmel::BadPixel> pixels;
    pixels.emplace_back(1U + base, UINT32_C(0x80000001), irmel::BadPixelReason::Unknown);
    pixels.emplace_back(UINT32_C(0xf0000002), 17U + base, irmel::BadPixelReason::Unknown);
    pixels.emplace_back(123U + base, 456U, irmel::BadPixelReason::Unknown);
    return {UINT32_C(0xa5a50001), UINT32_C(0x5a5a0003), pixels};
}

irmel::LineOfSightReport rich_line_of_sight_report()
{
    irmel::LineOfSightReport value;
    value.setSystemTime(std::chrono::nanoseconds{-123456789});
    value.setPointingAngle({1.25, -2.5});
    value.setPointingAngleRates({0.125, -0.25});
    value.setAtSpeed(true); value.setInTolerance(false);
    value.setPlatformAttitude(mel::Euler{0.5, -0.75, 1.0});
    value.setValidityFlagBitfield(UINT32_C(0xa5a50003)); value.setImageRotation(-1.5);
    return value;
}

irmel::LineOfSightEuler rich_line_of_sight_euler()
{
    irmel::LineOfSightEuler value;
    value.setSystemTime(std::chrono::nanoseconds{987654321});
    value.setAttitude(mel::Euler{-0.5, 1.25, -2.0});
    value.setAttitudeRates(mel::Euler{0.25, -0.125, 0.0625});
    return value;
}

irmel::NavigationReportResp rich_navigation_response()
{
    irmel::NavigationReportResp value;
    value.setSystemTime(std::chrono::nanoseconds{-8765432109LL});
    value.setCommandID(0xf1234567U);
    value.setReqId(0x89abcdefU);
    return value;
}

bool navigation_report_matches(const mel::NavigationReport& value)
{
    const auto& rate = value.getAttitudeRate();
    const auto& attitude = value.getAttitude();
    const auto& speed = value.getSpeed();
    const auto& acceleration = value.getAcceleration();
    const auto& covariance = value.getPositionVelocityCovarianceUncertainty();
    return value.getSystemTime().count() == -123456789012LL &&
           value.getState() == mel::PositionSolutionState::Blended &&
           value.getLatitude() == 0.523598 && value.getLongitude() == -1.308997 &&
           value.getAltitude() == 987.5 &&
           attitude.getRoll() == 0.1 && attitude.getPitch() == 0.2 && attitude.getYaw() == 0.3 &&
           rate.getAttitudeRate().getRoll() == 0.11 && rate.getAttitudeRate().getPitch() == -0.22 &&
           rate.getAttitudeRate().getYaw() == 0.33 &&
           rate.getAttitudeRateTime().count() == -424242 &&
           speed.getNorth() == 10.0 && speed.getEast() == -20.0 && speed.getDown() == 30.0 &&
           acceleration.getNorth() == -1.0 && acceleration.getEast() == 2.0 &&
           acceleration.getDown() == -3.0 &&
           value.getWanderAngle() == 0.05 && value.getMagneticHeading() == 12.5 &&
           value.getAltitudeMSL() == 1000.25 &&
           covariance.getPositionPositionPnPn() == 1.5 &&
           covariance.getPositionPositionPnPe() == 2.5 &&
           covariance.getPositionPositionPnPd() == 3.5 &&
           covariance.getPositionPositionPePe() == 4.5 &&
           covariance.getPositionPositionPePd() == 5.5 &&
           covariance.getPositionPositionPdPd() == 6.5 &&
           covariance.getPositionVelocityPnVn() == 7.5 &&
           covariance.getPositionVelocityPnVe() == 8.5 &&
           covariance.getPositionVelocityPnVd() == 9.5 &&
           covariance.getPositionVelocityPeVe() == 10.5 &&
           covariance.getPositionVelocityPeVd() == 11.5 &&
           covariance.getPositionVelocityPdVd() == 12.5 &&
           covariance.getVelocityVelocityVnVn() == 13.5 &&
           covariance.getVelocityVelocityVnVe() == 14.5 &&
           covariance.getVelocityVelocityVnVd() == 15.5 &&
           covariance.getVelocityVelocityVeVe() == 16.5 &&
           covariance.getVelocityVelocityVeVd() == 17.5 &&
           covariance.getVelocityVelocityVdVd() == 18.5;
}

struct CallbackBarrier {
    std::mutex mutex;
    std::condition_variable ready;
    bool callback_inside{false};
    bool disable_called{false};
    bool capability_called{false};
    bool callback_returned{false};
};

/* Task 030B corrective (PR #42 third review). 1 while a provider image
 * callback is blocked INSIDE the bridge's listener, i.e. while
 * CallbackState::callbacks_in_flight is nonzero for that callback. Lets the
 * teardown-race regression wait for a real in-flight callback instead of
 * sleeping. Test-only. */
std::atomic<int> callback_blocked_inside{0};

/* Set by the teardown-race regression to let that blocked callback proceed.
 * The callback then returns a null image address, so the bridge rejects the
 * frame and performs its callback-side release, which the wrapper fails. */
std::atomic<bool> callback_release_hold{true};

/* CORRECTIVE (provider-buffer release/reuse handoff) coordination.
 *
 * These model exactly what pinned Squall's RequeueBuffer::release() does: it
 * republishes the physical buffer into the channel's available pool WHILE the
 * release call is still executing, with the pool mutex released before it
 * returns. The bridge therefore cannot assume it has finished any bookkeeping
 * for the old wrapper before a new callback for that same physical buffer can
 * legitimately arrive.
 *
 * Two deterministic windows are provided, selected per scenario:
 *
 *   "handoff-pause-after"   release() republishes the buffer, then BLOCKS
 *                           inside the provider call until the test releases
 *                           it. The forced window is therefore "successfully
 *                           published, bridge bookkeeping not yet reconciled".
 *   "handoff-reuse-inside"  release() republishes the buffer and then, still
 *                           inside the release call and with the pool mutex
 *                           released, drives one complete new callback for
 *                           that same physical buffer before returning. This
 *                           proves the fix does not depend on an unsupported
 *                           return-before-reuse assumption.
 *
 * All waiting is condition-variable driven; nothing here sleeps to create the
 * interleaving, and each flag records that the window was actually reached so
 * a regression can assert it rather than assume it. */
std::mutex handoff_mutex;
std::condition_variable handoff_ready;
/* Set by the provider the instant a release has republished its physical
 * buffer and entered the forced window. Proves the window was reached. */
bool handoff_window_reached{false};
/* Set by the test to let a paused release call return. */
bool handoff_window_released{false};
/* Counted variant used by the repeated-generation saturation regression. Each
 * successful release gets its own ordinal after republishing its physical
 * buffer, and waits until that exact ordinal has been released by the test. */
unsigned long handoff_windows_reached{0U};
unsigned long handoff_windows_released{0U};
/* Counts complete new callbacks the provider drove from INSIDE a still-
 * executing release call. Proves reuse-before-return was actually exercised. */
std::atomic<unsigned long> handoff_reentrant_callbacks{0U};
/* Armed by the test so only the intended release enters the window; the
 * scenario's other releases behave completely normally. */
std::atomic<bool> handoff_armed{false};
std::atomic<unsigned long> reentry_budget{0U};
std::atomic<unsigned long> reentry_callbacks{0U};
std::atomic<unsigned long> release_depth{0U};
std::atomic<unsigned long> max_release_depth{0U};

/* PR #43 executor-race controls. Counts RequeueBuffer provider calls (without
 * double-counting the underlying registered buffer call), pauses C (ordinal 2)
 * in the mutation run, and lets the test observe exact provider concurrency. */
std::mutex executor_race_mutex;
std::condition_variable executor_race_ready;
bool executor_race_c_entered{false};
bool executor_race_c_released{false};
std::atomic<unsigned long> executor_race_active{0U};
std::atomic<unsigned long> executor_race_max_active{0U};
std::atomic<unsigned long> reentrant_wrapper_destructions{0U};
std::atomic<unsigned long> destruction_callbacks_returned{0U};

/* Number of leading null-Buffer callbacks the "null-buffer-callbacks" scenario
 * emits before its first valid frame. Deliberately far more than any
 * buffer_count the regression configures, so a bridge that consumed one
 * never-recycled retention slot per null callback would have exhausted the
 * pool long before the valid frame arrives. */
constexpr unsigned null_buffer_callbacks = 40U;
std::shared_ptr<CallbackBarrier> callback_barrier = std::make_shared<CallbackBarrier>();

void record(const char *event)
{
    ams_mel_test_timeline::record(event);
    ams_mel_test_timeline::lifetime(event);
}

// Only the finite producers used by retained-graph witnesses are published
// here. Their channel still owns the thread. An explicit fixture checkpoint
// joins a producer independently of provider graph destruction. Normal (and
// failed) teardown never uses this registry as a substitute for the facade fence.
class RetirableProducer {
    struct State {
        std::mutex mutex;
        std::condition_variable ready;
        bool finished{};
        std::thread thread;
    };
    std::shared_ptr<State> state_;
    static inline std::mutex registry_mutex_;
    static inline std::array<std::weak_ptr<State>, MOCK_PRODUCER_KIND_COUNT> registry_;

    static bool retire(const std::shared_ptr<State>& state, bool bounded)
    {
        std::unique_lock lock{state->mutex};
        if (bounded && !state->ready.wait_for(lock, std::chrono::seconds{10},
                                               [&] { return state->finished; })) return false;
        if (!state->thread.joinable()) return false;
        auto worker = std::move(state->thread);
        lock.unlock();
        worker.join();
        return true;
    }
public:
    ~RetirableProducer() { join(); }
    bool joinable() const
    {
        if (!state_) return false;
        std::lock_guard lock{state_->mutex};
        return state_->thread.joinable();
    }
    void join() { if (state_) (void)retire(state_, false); }
    template<class F> void start(unsigned kind, F task)
    {
        if (joinable()) std::abort();
        auto state = std::make_shared<State>();
        state->thread = std::thread{[state, work = std::optional<F>{std::move(task)}]() mutable {
            (*work)();
            work.reset();
            {
                std::lock_guard lock{state->mutex};
                state->finished = true;
            }
            state->ready.notify_all();
        }};
        state_ = state;
        if (kind < registry_.size()) {
            std::lock_guard lock{registry_mutex_};
            registry_[kind] = state;
        }
    }
    template<class F> void start(F task) { start(registry_.size(), std::move(task)); }
    static bool retire_fixture(unsigned kind)
    {
        std::shared_ptr<State> state;
        {
            std::lock_guard lock{registry_mutex_};
            if (kind >= registry_.size()) return false;
            state = registry_[kind].lock();
        }
        return state && retire(state, true);
    }
};

extern "C" __attribute__((visibility("default"))) int mock_retire_producer(unsigned kind)
{ return RetirableProducer::retire_fixture(kind); }

bool channel_lifecycle_fixture(std::string_view scenario)
{ return scenario.starts_with("lifecycle051:"); }

Return lifecycle_enable(std::string_view scenario)
{
    const auto mode = scenario.substr(scenario.rfind(':') + 1U);
    if (mode == "bad-pointer") return Return::BadPointer;
    if (mode == "fail") return Return::Fail;
    if (mode == "unsupported") return Return::NotSupported;
    if (mode == "unimplemented") return Return::NotImplemented;
    if (mode == "unknown") return static_cast<Return>(UINT32_MAX);
    if (mode == "throw") throw std::runtime_error("mock lifecycle Enable exception");
    return Return::Success;
}

bool file_exists(const std::string& path)
{
    return std::ifstream{path}.good();
}

void wait_for_file(const std::string& path)
{
    for (unsigned attempt = 0; attempt < 5000U; ++attempt) {
        if (file_exists(path)) return;
        std::this_thread::sleep_for(std::chrono::milliseconds{1});
    }
    throw std::runtime_error("mock metadata callback barrier timed out");
}

void create_file(const std::string& path)
{
    std::ofstream marker{path};
    marker << "release\n";
}

class DiagnosticAllocationFailure final : public std::exception {
public:
    ~DiagnosticAllocationFailure() override { (void)unsetenv("AMS_MEL_TEST_FAIL_ALLOCATION"); }
    const char *what() const noexcept override
    { return "provider exception text intentionally longer than small-string optimization"; }
};
class InvalidDiagnostic final : public std::exception {
public:
    const char *what() const noexcept override { return "invalid \xC3\x28 diagnostic"; }
};
class MockManager final : public API_Manager {
public:
    explicit MockManager(std::string name) : instance{std::move(name)} {}
    std::string instance;
    std::shared_ptr<irmel::Buffer> retained_buffer;
    ~MockManager() override { record("manager_destroyed"); }
};

/* Standalone scenarios do not use MockBuffer or any acquisition pool counter.
 * Destruction reads every initialized byte while storage must still be alive. */
class FoundationBuffer final : public irmel::Buffer {
public:
    explicit FoundationBuffer(std::string scenario) : scenario_{std::move(scenario)} {}
    ~FoundationBuffer() override
    {
        if (address_) {
            volatile std::uint8_t observed{};
            for (std::size_t i = 0; i < size_; ++i) observed = address_[i];
            (void)observed;
        }
        record("foundation_buffer_destroyed_with_storage");
    }
    Return init(void *address, std::size_t size, std::int64_t context) override
    {
        if (address_ || !address || !size) std::abort();
        address_ = static_cast<std::uint8_t *>(address);
        size_ = size;
        context_ = context;
        record("foundation_buffer_initialized");
        record_address("storage", address_);
        if (scenario_ == "foundation-init-throw") throw std::runtime_error{"init exception"};
        if (scenario_ == "foundation-init-refuse") return Return::NotSupported;
        return Return::Success;
    }
    void *getBufferAddress() const override
    {
        if (scenario_ == "foundation-info-throw") throw std::runtime_error{"getter exception"};
        void *start = address_;
        if (scenario_ == "foundation-address-mismatch" || scenario_ == "foundation-address052-null")
            start = nullptr;
        if (scenario_ == "foundation-address052-interior") start = address_ + 2;
        if (scenario_ == "foundation-address052-boundary") start = address_ + size_;
        record_address("buffer", start);
        return start;
    }
    void *getImageAddress() const override
    {
        if (scenario_ == "foundation-address052-throw") throw std::runtime_error{"image getter exception"};
        if (scenario_.starts_with("foundation-address052-")) {
            void *start = address_;
            if (scenario_ == "foundation-address052-interior") start = address_ + 7;
            if (scenario_ == "foundation-address052-last") start = address_ + size_ - 1;
            if (scenario_ == "foundation-address052-null") start = nullptr;
            if (scenario_ == "foundation-address052-boundary") start = address_ + size_;
            if (scenario_ == "foundation-address052-outside") start = &outside_;
            record_address("image", start);
            return start;
        }
        if (scenario_ == "foundation-image-null") return nullptr;
        if (scenario_ == "foundation-image-outside")
            return reinterpret_cast<void *>(reinterpret_cast<std::uintptr_t>(address_) - 1U);
        return address_ + size_ - 1U;
    }
    std::int64_t getSize() const override
    {
        if (scenario_ == "foundation-address052-interior") return -42;
        if (scenario_ == "foundation-address052-boundary") return INT64_MAX;
        return scenario_ == "foundation-properties" ? -42 : static_cast<std::int64_t>(size_);
    }
    std::int64_t getContext() const override
    {
        if (scenario_ == "foundation-address052-interior") return INT64_MIN;
        if (scenario_ == "foundation-address052-boundary") return INT64_MAX;
        return scenario_ == "foundation-properties" ? INT64_MIN : context_;
    }
    Return release() override { std::abort(); }
    Return getFlags(std::vector<irmel::BufferFlag>& values) const override
    {
        if (scenario_ == "foundation-get-throw") throw std::runtime_error{"getFlags exception"};
        if (scenario_ == "foundation-get-refuse") return Return::NotImplemented;
        values = flags_;
        if (scenario_ == "foundation-unknown-flag")
            values.push_back(static_cast<irmel::BufferFlag>(3U));
        return Return::Success;
    }
    void addFlag(irmel::BufferFlag flag) override
    {
        if (scenario_ == "foundation-add-throw") throw std::runtime_error{"addFlag exception"};
        flags_.push_back(flag);
    }
    void setFlags(const std::vector<irmel::BufferFlag>& values) override
    {
        if (scenario_ == "foundation-set-throw") throw std::runtime_error{"setFlags exception"};
        flags_ = values;
    }
private:
    void record_address(const char *kind, const void *start) const
    {
        if (!scenario_.starts_with("foundation-address052-")) return;
        if (const char *path = std::getenv("AMS_MEL_TEST_BUFFER_ADDRESS_LOG")) {
            std::ofstream stream(path, std::ios::app);
            stream << kind << ' ' << std::hex << (start ? reinterpret_cast<std::uintptr_t>(start) : 0U) << '\n';
        }
    }

    std::string scenario_;
    mutable std::uint8_t outside_{};
    std::uint8_t *address_{};
    std::size_t size_{};
    std::int64_t context_{};
    std::vector<irmel::BufferFlag> flags_;
};

/* Deterministic provider-side buffer pool, modelled directly on pinned Squall
 * b1015728f904c799fa0c07489fce48e78f67845f
 * interfaces/squall-ir-mel-impl/src/SquallImageChannel.cc:
 *
 *   - the callback removes a registered buffer from available_buffers before
 *     generating the image callback, and drops the frame when the pool is
 *     empty;
 *   - a successful release() pushes the registered buffer back onto
 *     available_buffers, making it reusable;
 *   - the pool is protected by a mutex;
 *   - release is one-shot per checkout;
 *   - channel destruction sets accepting_releases = false and release fails.
 *
 * This is what makes Task 030B backpressure observable without sleeping: the
 * test can assert exactly how many buffers are back in the pool and can gate
 * each production cycle on an explicit condition variable. */
struct BufferPool {
    std::mutex mutex;
    std::condition_variable ready;
    std::deque<std::shared_ptr<irmel::Buffer>> available;
    bool accepting_releases{true};
    /* Test-visible history. */
    unsigned produced{};   /* frames actually handed to the listener */
    unsigned starved{};    /* production cycles that found an empty pool */
    unsigned requested{};  /* production cycles the test asked for */
    unsigned completed{};  /* production cycles finished */
    /* Corrective (PR #42 second review): per-pool release accounting.
     *
     * The process-global buffer_releases/callback_buffers counters are no
     * longer safe to difference across tests. Now that an uncertain release
     * permanently blocks physical teardown, an earlier poisoned stream's
     * provider channel is deliberately never destroyed, so its producer
     * thread is never joined and can still touch those globals while a later
     * test is capturing its baseline. These per-pool counters belong to
     * exactly one channel, so a test observes only its own stream. */
    std::atomic<unsigned long> releases{0U};
    std::atomic<unsigned long> callbacks{0U};
};

/* The most recently created pooled channel, so the deterministic backpressure
 * test can observe and drive the provider directly. Test-only. */
std::mutex active_pool_mutex;
/* Weak, so observing the pool from a test never extends provider-side buffer
 * or channel lifetime and cannot mask a genuine teardown-ordering defect. */
std::weak_ptr<BufferPool> active_pool;

class MockBuffer final : public irmel::Buffer {
public:
    MockBuffer(std::string scenario, std::shared_ptr<CallbackBarrier> barrier)
        : scenario_{std::move(scenario)}, barrier_{std::move(barrier)} {}
    ~MockBuffer() override
    {
        /* A registered buffer left checked out by a failed release is expected
         * and must never be destroyed; the abort below is the ordinary
         * still-outstanding check for the healthy scenarios. */
        if (outstanding_ && !uncertain_) std::abort();
        {
            std::lock_guard lock{failed_release_mutex};
            if (all_failed_release_raw.count(this) != 0U) {
                /* Same split as the wrapper destructor above. */
                if (expect_failed_buffer_drop())
                    ++expected_failed_buffers_destroyed;
                else
                    ++failed_buffers_destroyed;
                record("failed_buffer_destroyed");
            }
        }
        ++registered_buffers_destroyed;
        record("buffer_destroyed");
    }
    /* Marks this registered buffer as left checked out by an uncertain
     * release performed through its per-callback RequeueBuffer wrapper. */
    void mark_uncertain() noexcept { uncertain_ = true; }
    Return init(void *address, std::size_t size, std::int64_t context) override
    {
        record("buffer_initialized");
        address_ = address; size_ = size; context_ = context;
        return address && size ? Return::Success : Return::BadPointer;
    }
    void *getBufferAddress() const override { return address_; }
    void *getImageAddress() const override
    {
        if (scenario_ == "null-image") return nullptr;
        if (scenario_ == "image-disable041-inflight" && context_ == 0) {
            std::unique_lock lock{barrier_->mutex};
            barrier_->callback_inside = true;
            barrier_->ready.notify_all();
            barrier_->ready.wait(lock, [this] { return barrier_->disable_called; });
        }
        /* Task 030B corrective (PR #42 third review) teardown-race scenario.
         *
         * This runs on the provider callback thread while the bridge's
         * CallbackState::callbacks_in_flight is already incremented, i.e. the
         * callback is genuinely IN FLIGHT. Publishing callback_blocked_inside
         * and then waiting lets the regression establish, with no sleeping:
         *
         *   cleanup has already passed its initial retained_frames /
         *   uncertain_release gate   AND   this callback is still in flight.
         *
         * Returning nullptr afterwards makes the bridge reject the frame and
         * perform its callback-side release, which the per-callback
         * RequeueBuffer wrapper then fails -- so the uncertainty is published
         * strictly AFTER cleanup passed its gate, which is exactly the
         * interleaving the corrective task requires to be safe. */
        if (scenario_ == "teardown-race-late-uncertain") {
            callback_blocked_inside.store(1);
            while (callback_release_hold.load())
                std::this_thread::sleep_for(std::chrono::milliseconds{1});
            callback_blocked_inside.store(0);
            return nullptr;
        }
        if (scenario_ == "nonquiescing-disable" ||
            scenario_ == "release-fail-blocked") {
            std::unique_lock lock{barrier_->mutex};
            barrier_->callback_inside = true;
            barrier_->ready.notify_all();
            barrier_->ready.wait(lock, [this] { return barrier_->disable_called; });
            if (scenario_ == "release-fail-blocked") return nullptr;
        }
        const auto numeric = reinterpret_cast<std::uintptr_t>(address_);
        if (scenario_ == "image-before")
            return reinterpret_cast<void *>(numeric - 1U);
        if (scenario_ == "image-after") {
            if (size_ >= std::numeric_limits<std::uintptr_t>::max() - numeric)
                return reinterpret_cast<void *>(numeric - 1U);
            return reinterpret_cast<void *>(numeric + size_ + 1U);
        }
        return address_;
    }
    std::int64_t getSize() const override { return static_cast<std::int64_t>(size_); }
    std::int64_t getContext() const override { return context_; }
    /* Squall-shaped release: one-shot per checkout, and on success the buffer
     * goes back into the channel's available pool so it can be reused. A
     * failed release deliberately does NOT requeue, exactly as pinned Squall's
     * RequeueBuffer::release() does not requeue when it returns Fail. */
    Return release() override
    {
        struct DepthGuard {
            unsigned long depth;
            DepthGuard() : depth{release_depth.fetch_add(1U) + 1U}
            {
                unsigned long observed = max_release_depth.load();
                while (observed < depth &&
                       !max_release_depth.compare_exchange_weak(observed, depth)) {}
            }
            ~DepthGuard() { release_depth.fetch_sub(1U); }
        } depth_guard;
        if (!outstanding_.exchange(false)) std::abort();
        ++buffer_releases;
        --buffers_outstanding;
        if (auto pool = pool_.lock()) ++pool->releases;
        record("buffer_released");
        /* The corrective release-failure scenarios fail inside the
         * per-callback RequeueBuffer wrapper instead, because that wrapper,
         * not this registered buffer, is the object whose survival the
         * corrective task is about. */
        if (scenario_ == "release-fail" || scenario_ == "release-fail-blocked")
            return Return::Fail;
        if (scenario_ == "release-throw")
            throw std::runtime_error("mock release exception");
        if (auto pool = pool_.lock()) {
            {
                std::lock_guard lock{pool->mutex};
                if (!pool->accepting_releases) {
                    record("release_after_channel_destroyed");
                    return Return::Fail;
                }
                pool->available.push_back(self_.lock());
                record("buffer_requeued");
                pool->ready.notify_all();
            }
            /* CORRECTIVE release/reuse handoff window. The physical buffer is
             * now genuinely reusable and the POOL MUTEX IS RELEASED, exactly
             * as pinned Squall leaves it, yet this release call has not
             * returned, so the bridge cannot have reconciled its bookkeeping
             * for this wrapper. Everything below is condition-variable driven
             * and records that the window was actually reached. */
            if (scenario_ == "handoff-reentry-chain") {
                unsigned long remaining = reentry_budget.load();
                while (remaining != 0U &&
                       !reentry_budget.compare_exchange_weak(remaining,
                                                             remaining - 1U)) {}
                if (remaining != 0U && reentrant_producer_) {
                    reentrant_producer_();
                    ++reentry_callbacks;
                }
            } else if (scenario_ == "handoff-repeat-saturation" ||
                       scenario_ == "handoff-concurrent" ||
                       scenario_ == "handoff-close-discard") {
                std::unique_lock lock{handoff_mutex};
                const unsigned long ordinal = ++handoff_windows_reached;
                handoff_ready.notify_all();
                handoff_ready.wait(lock, [ordinal] {
                    return handoff_windows_released >= ordinal;
                });
            } else if (handoff_armed.load()) {
                if (scenario_ == "handoff-pause-after") {
                    std::unique_lock lock{handoff_mutex};
                    handoff_window_reached = true;
                    handoff_ready.notify_all();
                    handoff_ready.wait(lock, [] { return handoff_window_released; });
                } else if (scenario_ == "handoff-reuse-inside" ||
                           scenario_ == "handoff-ada-reuse") {
                    /* Reuse BEFORE this release returns: drive one complete
                     * new callback for this same physical buffer from inside
                     * the still-executing release call. */
                    {
                        std::lock_guard lock{handoff_mutex};
                        handoff_window_reached = true;
                    }
                    handoff_ready.notify_all();
                    /* One-shot, so the reentrant callback's own release cannot
                     * recurse. Bounded by construction, never unbounded. */
                    handoff_armed.store(false);
                    if (reentrant_producer_) {
                        reentrant_producer_();
                        ++handoff_reentrant_callbacks;
                    }
                }
            }
        }
        return Return::Success;
    }

    /* Installed by the channel so this buffer's release can drive exactly one
     * further production cycle from inside itself. Test-only. */
    void set_reentrant_producer(std::function<void()> producer)
    { reentrant_producer_ = std::move(producer); }
    /* Records a release against this buffer's owning pool for a release that
     * was performed through the per-callback wrapper and therefore never
     * reached MockBuffer::release(). */
    void note_pool_release() noexcept
    {
        if (auto pool = pool_.lock()) ++pool->releases;
    }
    void attach_pool(const std::shared_ptr<BufferPool>& pool,
                     const std::shared_ptr<irmel::Buffer>& self)
    { pool_ = pool; self_ = self; }
    Return getFlags(std::vector<irmel::BufferFlag>& out) const override
    { out = flags_; return Return::Success; }
    void addFlag(irmel::BufferFlag flag) override { flags_.push_back(flag); }
    void setFlags(const std::vector<irmel::BufferFlag>& flags) override { flags_ = flags; }
    unsigned char *data() const { return static_cast<unsigned char *>(address_); }
    std::size_t size() const { return size_; }
    void begin_callback()
    {
        if (outstanding_.exchange(true)) std::abort();
    }
private:
    std::string scenario_;
    std::shared_ptr<CallbackBarrier> barrier_;
    void *address_{};
    std::size_t size_{};
    std::int64_t context_{};
    std::vector<irmel::BufferFlag> flags_;
    std::atomic<bool> outstanding_{false};
    std::atomic<bool> uncertain_{false};
    /* Weak so the pool and the buffer cannot form an ownership cycle. */
    std::weak_ptr<BufferPool> pool_;
    std::weak_ptr<irmel::Buffer> self_;
    /* Test-only reentrant production hook; see set_reentrant_producer. */
    std::function<void()> reentrant_producer_;
};

/* Models pinned Squall b1015728f904c799fa0c07489fce48e78f67845f
 * interfaces/squall-ir-mel-impl/src/SquallImageChannel.cc RequeueBuffer.
 *
 * The critical structural property, and the reason PR #42's review finding is
 * a real defect rather than a theoretical one, is that the object handed to
 * ImageListener::onImage is a PER-CALLBACK wrapper whose only owner is that
 * shared_ptr. The registered buffer underneath it outlives the callback; the
 * wrapper does not. Its destructor requeues (i.e. releases) if release() has
 * not already completed.
 *
 * Consequences this models faithfully:
 *
 *   - if the bridge drops the last reference to the wrapper after an
 *     uncertain release, the destructor runs and release() happens a SECOND
 *     time, violating the no-retry invariant;
 *   - a weak_ptr to the wrapper therefore expires exactly when the bridge
 *     loses it, which is what the corrective regressions observe.
 *
 * A second release is recorded rather than aborted, so the regression can
 * report it as a clean assertion failure. */
class RequeueBuffer final : public irmel::Buffer {
public:
    /* force_fail lets the producer decide per FRAME whether this particular
     * checkout's release is uncertain, which the corrective (PR #42 second
     * review) callback-rejection regressions need: they accept and lease one
     * frame normally and must fail the release of a different, rejected
     * frame. */
    RequeueBuffer(std::shared_ptr<MockBuffer> underlying, std::string scenario,
                  bool force_fail = false, unsigned ordinal = 0U)
        : underlying_{std::move(underlying)}, scenario_{std::move(scenario)},
          force_fail_{force_fail}, ordinal_{ordinal} {}
    ~RequeueBuffer() override
    {
        {
            std::lock_guard lock{failed_release_mutex};
            if (all_failed_release_raw.count(this) != 0U) {
                /* The negative-control regression deliberately makes the
                 * bridge drop a failed wrapper, so its destruction is EXPECTED
                 * and is counted separately. Everything else is counted in
                 * failed_buffers_destroyed, which is never reset because
                 * "a failed wrapper is never destroyed" is a process-lifetime
                 * invariant that must keep holding for every earlier
                 * regression's buffer. */
                if (expect_failed_buffer_drop())
                    ++expected_failed_buffers_destroyed;
                else
                    ++failed_buffers_destroyed;
                record("failed_buffer_destroyed");
            }
        }
        record("requeue_wrapper_destroyed");
        if (scenario_ == "destructor-close-gap" && ordinal_ == 2U && released_) {
            if (const char *base = std::getenv("AMS_MEL_TEST_DESTRUCTOR_BARRIER")) {
                create_file(std::string{base} + ".entered");
                wait_for_file(std::string{base} + ".release");
            }
            ++reentrant_wrapper_destructions;
            if (reentrant_producer_) reentrant_producer_();
            ++destruction_callbacks_returned;
            record("destructor_callback_returned");
        }
        if (scenario_ == "destructor-reentry" && ordinal_ == 2U && released_ &&
            reentrant_producer_) {
            ++reentrant_wrapper_destructions;
            reentrant_producer_();
            ++destruction_callbacks_returned;
        }
        /* Squall-shaped: the wrapper requeues on destruction unless release()
         * already completed. After a FAILED release this is precisely the
         * unintended second release() the corrective task forbids. */
        if (!released_) {
            ++destructor_driven_releases;
            record("destructor_driven_second_release");
            (void)release();
        }
    }
    Return init(void *address, std::size_t size, std::int64_t context) override
    { return underlying_->init(address, size, context); }
    void *getBufferAddress() const override { return underlying_->getBufferAddress(); }
    void *getImageAddress() const override { return underlying_->getImageAddress(); }
    std::int64_t getSize() const override { return underlying_->getSize(); }
    std::int64_t getContext() const override { return underlying_->getContext(); }
    Return release() override
    {
        if ((scenario_ == "late-callback-close" ||
             scenario_ == "destructor-close-gap") && ordinal_ == 2U) {
            /* The provider transfers its callback owner. Only the bridge's
             * active operation and pre-reserved uncertain fallback may remain. */
            record(self_.use_count() == 2 ? "release_exact_bridge_owners"
                                          : "release_extra_bridge_owner");
        }
        struct ExecutorRaceGuard {
            bool armed;
            explicit ExecutorRaceGuard(bool value) : armed{value}
            {
                if (!armed) return;
                const unsigned long active = executor_race_active.fetch_add(1U) + 1U;
                unsigned long observed = executor_race_max_active.load();
                while (observed < active &&
                       !executor_race_max_active.compare_exchange_weak(observed, active)) {}
                executor_race_ready.notify_all();
            }
            ~ExecutorRaceGuard()
            {
                if (armed) executor_race_active.fetch_sub(1U);
            }
        } race_guard{scenario_ == "executor-race-fail" ||
                     scenario_ == "executor-race-throw" ||
                     scenario_ == "late-callback-close"};
        if (race_guard.armed && scenario_ != "late-callback-close" && ordinal_ == 2U) {
            std::unique_lock lock{executor_race_mutex};
            executor_race_c_entered = true;
            executor_race_ready.notify_all();
            executor_race_ready.wait(lock, [] { return executor_race_c_released; });
        }
        if (scenario_ == "callback-close-obligation" ||
            (scenario_ == "late-callback-close" && ordinal_ == 2U)) {
            if (const char *base = std::getenv("AMS_MEL_TEST_PROVIDER_RELEASE_BARRIER")) {
                create_file(std::string{base} + ".entered");
                wait_for_file(std::string{base} + ".release");
            } else {
                std::unique_lock lock{executor_race_mutex};
                executor_race_c_entered = true;
                executor_race_ready.notify_all();
                executor_race_ready.wait(lock, [] { return executor_race_c_released; });
            }
        }
        /* Attribute the failed release to the wrapper, which is the object
         * whose survival the corrective task is about. */
        const bool executor_race = ordinal_ == 1U &&
            (scenario_ == "executor-race-fail" ||
             scenario_ == "executor-race-throw");
        if (executor_race && reentrant_producer_) reentrant_producer_();
        if ((scenario_ == "destructor-reentry" ||
             scenario_ == "destructor-close-gap") && ordinal_ == 1U &&
            reentrant_producer_) reentrant_producer_();
        const bool fails = force_fail_ ||
                           scenario_ == "release053-frame-unknown" ||
                           (scenario_ == "executor-race-fail" && ordinal_ == 1U) ||
                           scenario_ == "release-fail-park-alloc" ||
                           scenario_ == "release-fail-observed" ||
                           scenario_ == "close-discard-fail" ||
                           scenario_ == "ada-close-discard-fail";
        const bool throws = scenario_ == "release-throw-park-alloc" ||
                            scenario_ == "release053-frame-throw" ||
                            scenario_ == "close-discard-throw" ||
                            scenario_ == "ada-close-discard-throw" ||
                            (scenario_ == "executor-race-throw" && ordinal_ == 1U);
        /* Squall-shaped, and the reason the corrective task's no-retry rule
         * has teeth: the wrapper records the requeue as DONE only when the
         * hand-back actually succeeded. After a failed or throwing release it
         * stays "not requeued", so if anything ever drops the last reference
         * the destructor below performs a SECOND release() -- exactly the
         * forbidden retry. Marking released_ unconditionally would have hidden
         * that, making the guarantee untestable. */
        released_ = !fails && !throws;
        if (!fails && !throws) return underlying_->release();
        /* The underlying registered buffer is deliberately NOT released: a
         * failed hand-back leaves it checked out, exactly as pinned Squall's
         * RequeueBuffer does not requeue when release returns Fail. */
        underlying_->mark_uncertain();
        note_failed();
        if (throws) {
            record("release_threw_uncertain_ownership");
            throw std::runtime_error("mock release exception");
        }
        record("release_failed_uncertain_ownership");
        if (scenario_ == "release053-frame-unknown") return static_cast<Return>(UINT32_MAX);
        return Return::Fail;
    }
    Return getFlags(std::vector<irmel::BufferFlag>& out) const override
    { return underlying_->getFlags(out); }
    void addFlag(irmel::BufferFlag flag) override { underlying_->addFlag(flag); }
    void setFlags(const std::vector<irmel::BufferFlag>& flags) override
    { underlying_->setFlags(flags); }
    void bind_self(const std::shared_ptr<irmel::Buffer>& self) { self_ = self; }
    void set_reentrant_producer(std::function<void()> producer)
    { reentrant_producer_ = std::move(producer); }
private:
    void note_failed()
    {
        ++buffer_releases;
        --buffers_outstanding;
        underlying_->note_pool_release();
        record("buffer_released");
        ++failed_release_attempts;
        std::lock_guard lock{failed_release_mutex};
        all_failed_release_raw.insert(this);
        if (failed_release_recorded) return;
        failed_release_recorded = true;
        failed_release_raw = this;
        failed_release_buffer = self_;
        /* Weak handle on the REGISTERED buffer under this wrapper, so a
           regression can observe whether physical teardown freed the
           registered host storage after an uncertain release. */
        failed_release_registered = underlying_;
        failed_release_address =
            static_cast<const unsigned char *>(underlying_->getBufferAddress());
        failed_release_size = underlying_->size();
        if (failed_release_address != nullptr &&
            failed_release_size >= sizeof failed_release_bytes)
            std::memcpy(failed_release_bytes, failed_release_address,
                        sizeof failed_release_bytes);
    }
    std::shared_ptr<MockBuffer> underlying_;
    std::string scenario_;
    bool force_fail_{};
    bool released_{};
    unsigned ordinal_{};
    std::function<void()> reentrant_producer_;
    std::weak_ptr<irmel::Buffer> self_;
};

/* IRMEL-ADA-002 deterministic @Optional NUC_TempData fixture, shared by the
 * Image and Health mock channels. Any scenario not named "nuc-*" models a
 * provider without NUC support and answers NotSupported. */
using NucCallback = std::function<void(irmel::Channel&, const irmel::NUC_TempData *const)>;

irmel::TempPoint temp_point(std::int64_t ns, irmel::BandType band, double min, double max,
                            irmel::TempPoint::PixelValue pixel, double kelvin,
                            std::optional<double> error, irmel::TempPointType type)
{
    return irmel::TempPoint{std::chrono::nanoseconds{ns}, irmel::BandInfo{band, min, max},
                            pixel, kelvin, error, type};
}

irmel::NUC_TempData single_nuc(std::int64_t ns)
{
    return irmel::NUC_TempData{{temp_point(
        ns, irmel::BandType::IR_Shortwave, 1.0e-6, 2.5e-6,
        irmel::TempPoint::PixelValue{std::in_place_index<1>, std::uint16_t{1234}}, 273.15,
        std::nullopt, irmel::TempPointType::NUC_Point)}};
}

/* Empty, one-point and three-point messages; every PixelValue alternative at
 * its maximum, all TempPointType alternatives, signed timestamp extremes. The
 * private tempError is set on some points and must have no observable effect. */
std::vector<irmel::NUC_TempData> rich_nuc_messages()
{
    using PV = irmel::TempPoint::PixelValue;
    std::vector<irmel::NUC_TempData> messages;
    messages.emplace_back();
    messages.emplace_back(std::vector<irmel::TempPoint>{temp_point(
        std::numeric_limits<std::int64_t>::min(), irmel::BandType::IR_Midwave, 3.0e-6, 5.0e-6,
        PV{std::in_place_index<0>, std::uint8_t{0xffU}}, 300.25, 0.5,
        irmel::TempPointType::NUC_Point)});
    messages.emplace_back(std::vector<irmel::TempPoint>{
        temp_point(-1, irmel::BandType::IR_Longwave, 8.0e-6, 1.2e-5,
                   PV{std::in_place_index<1>, std::uint16_t{0xffffU}}, 0.0, std::nullopt,
                   irmel::TempPointType::MFA_Estimate),
        temp_point(std::numeric_limits<std::int64_t>::max(), irmel::BandType::UV_Vacuum, 1.0e-8,
                   2.0e-7, PV{std::in_place_index<2>, std::uint32_t{0xffffffffU}}, 1.0e6, -1.0,
                   irmel::TempPointType::Other),
        temp_point(42, irmel::BandType::Invalid, -1.0, 0.0,
                   PV{std::in_place_index<0>, std::uint8_t{0U}}, -5.5, std::nullopt,
                   irmel::TempPointType::NUC_Point)});
    return messages;
}

class MockNuc {
public:
    Return register_callback(const std::string& scenario, irmel::Channel& channel,
                             NucCallback callback)
    {
        if (scenario.rfind("nuc-", 0U) != 0U) return Return::NotSupported;
        record("nuc_registration_attempted");
        callback_ = std::move(callback);
        if (scenario == "nuc-register-throw") throw std::runtime_error("NUC registration exception");
        if (scenario == "nuc-register-fail") {
            auto value = single_nuc(7); callback_(channel, &value);
            return Return::Fail;
        }
        if (scenario == "nuc-rich" || scenario == "nuc-late") {
            for (const auto& value : rich_nuc_messages()) callback_(channel, &value);
        } else if (scenario == "nuc-malformed") {
            callback_(channel, nullptr);
            auto band = single_nuc(1);
            band.addTempPoint(temp_point(2, static_cast<irmel::BandType>(99U), 0.0, 0.0,
                irmel::TempPoint::PixelValue{std::in_place_index<0>, std::uint8_t{1U}}, 1.0,
                std::nullopt, irmel::TempPointType::Other));
            callback_(channel, &band);
            auto type = single_nuc(3);
            type.addTempPoint(temp_point(4, irmel::BandType::IR_Far, 0.0, 0.0,
                irmel::TempPoint::PixelValue{std::in_place_index<2>, std::uint32_t{1U}}, 1.0,
                std::nullopt, static_cast<irmel::TempPointType>(7U)));
            callback_(channel, &type);
            auto valid = single_nuc(5); callback_(channel, &valid);
        } else if (scenario == "nuc-overflow") {
            for (std::int64_t i = 0; i < 5; ++i) { auto value = single_nuc(i); callback_(channel, &value); }
        } else if (scenario == "nuc-allocation") {
            auto failed = single_nuc(1); callback_(channel, &failed);
            auto valid = single_nuc(2); callback_(channel, &valid);
        } else if (scenario == "nuc-nonquiescing") {
            producer_ = std::thread{[this, &channel] {
                const char *base = std::getenv("AMS_MEL_TEST_NUC_CALLBACK_BARRIER");
                if (!base) std::abort();
                wait_for_file(std::string{base} + ".start");
                record("nuc_callback_entered");
                create_file(std::string{base} + ".entered");
                wait_for_file(std::string{base} + ".release");
                auto value = single_nuc(9); callback_(channel, &value);
                record("nuc_callback_returned");
            }};
        }
        return Return::Success;
    }
    /* Called from the owning channel destructor, i.e. after the bridge has
     * closed its public owners: late callbacks must remain memory-safe. */
    void finish(irmel::Channel& channel, const std::string& scenario)
    {
        if ((scenario == "nuc-register-fail" || scenario == "nuc-late") && callback_) {
            record("late_nuc_callback_invoked");
            auto value = single_nuc(11); callback_(channel, &value);
            record("late_nuc_callback_returned");
        }
        if (scenario == "nuc-nonquiescing") {
            const char *base = std::getenv("AMS_MEL_TEST_NUC_CALLBACK_BARRIER");
            if (!base) std::abort();
            create_file(std::string{base} + ".release");
        }
        if (producer_.joinable()) producer_.join();
    }
private:
    NucCallback callback_;
    std::thread producer_;
};

/* IRMEL-ADA-003 deterministic CameraCommand / CameraCommandResp fixture shared
 * by the C2 (send family 6) and Image (send family 7) mock channels. Scenarios
 * not named "camera-*" model a provider without programmable camera control:
 * send completes with MEL Unsupported and the Image callback answers
 * NotSupported. Every delivered command is recorded per family so tests can
 * prove complete field fidelity and correct overload routing. */
using CameraCallback = std::function<void(irmel::Channel&, const irmel::CameraCommandResp *const)>;
std::mutex camera_mutex;
std::uint64_t camera_last[2][11]{};
bool camera_seen[2]{};
unsigned camera_sends[2]{};

extern "C" __attribute__((visibility("default"))) int mock_camera_last_command(
    unsigned family, std::uint64_t *values, unsigned *sends)
{
    if (family < 6U || family > 7U) return 0;
    std::lock_guard lock{camera_mutex};
    if (sends) *sends = camera_sends[family - 6U];
    if (!camera_seen[family - 6U]) return 0;
    if (values) std::copy(std::begin(camera_last[family - 6U]),
                          std::end(camera_last[family - 6U]), values);
    return 1;
}

irmel::CameraCommandResp camera_response(std::uint32_t id, std::uint32_t size, std::int64_t ns,
                                         bool success)
{
    irmel::CameraCommandResp value;
    value.setCommandID(id); value.setSize(size);
    value.setTimestamp(std::chrono::nanoseconds{ns}); value.setCommandSuccess(success);
    return value;
}

class MockCamera {
public:
    mel::RequestFor<irmel::CameraCommandResp> send(const std::string& scenario, unsigned family,
                                                   irmel::Channel& channel,
                                                   const irmel::CameraCommand& command)
    {
        c2_send_boundary(family);
        record(family == 6U ? "c2_camera_command_sent" : "image_camera_command_sent");
        {
            std::lock_guard lock{camera_mutex};
            auto& last = camera_last[family - 6U];
            last[0] = command.getCommandID();
            last[1] = static_cast<std::uint64_t>(command.getSystemTime().count());
            last[2] = static_cast<std::uint32_t>(command.getImageType());
            last[3] = command.getWidth(); last[4] = command.getHeight();
            last[5] = command.getFrameRate();
            last[6] = static_cast<std::uint64_t>(command.getIntegrationTime().count());
            last[7] = command.getRowOffset(); last[8] = command.getColumnOffset();
            last[9] = static_cast<std::uint32_t>(command.getDirection());
            last[10] = command.getNumberOfStages();
            camera_seen[family - 6U] = true;
            ++camera_sends[family - 6U];
        }
        using Result = mel::ErrorOr<std::shared_ptr<irmel::CameraCommandResp>>;
        std::promise<Result> promise;
        auto future = promise.get_future();
        if (scenario.rfind("camera-", 0U) != 0U) {
            promise.set_value(Result{mel::Error{mel::ErrorCode::Unsupported}});
            return future;
        }
        if (scenario == "camera-send-throw") throw std::runtime_error("mock camera send exception");
        if (scenario == "camera-invalid-future") return {};
        /* Echo: commandID, size = width, timestamp = systemTime. */
        auto value = std::make_shared<irmel::CameraCommandResp>(camera_response(
            command.getCommandID(), command.getWidth(), command.getSystemTime().count(),
            scenario != "camera-unsatisfied"));
        if (scenario == "camera-held") return held_request(std::move(value), family);
        if (scenario == "camera-sync" && callback_) {
            /* Synchronous metadata delivery from inside send, before return. */
            record("camera_sync_callback_entered");
            auto event = camera_response(command.getCommandID(), 77U, -77, true);
            callback_(channel, &event);
            record("camera_sync_callback_returned");
        }
        if (scenario == "camera-reject")
            promise.set_value(Result{mel::Error{mel::ErrorCode::InvalidParameters,
                                                "camera command rejected"}});
        else if (scenario == "camera-reject-long")
            promise.set_value(Result{mel::Error{mel::ErrorCode::InsufficientResources,
                                                long_rejection_description()}});
        else if (scenario == "camera-unknown-error")
            promise.set_value(Result{mel::Error{static_cast<mel::ErrorCode>(99)}});
        else if (scenario == "camera-null")
            promise.set_value(Result{std::shared_ptr<irmel::CameraCommandResp>{}});
        else if (scenario == "camera-future-throw")
            promise.set_exception(std::make_exception_ptr(
                std::runtime_error{"mock camera future exception"}));
        else promise.set_value(Result{std::move(value)});
        return future;
    }

    Return register_callback(const std::string& scenario, irmel::Channel& channel,
                             CameraCallback callback)
    {
        if (scenario.rfind("camera-", 0U) != 0U) return Return::NotSupported;
        record("camera_registration_attempted");
        callback_ = std::move(callback);
        if (scenario == "camera-register-throw")
            throw std::runtime_error("CameraCommandResp registration exception");
        if (scenario == "camera-register-fail") {
            auto value = camera_response(5U, 5U, 5, true); callback_(channel, &value);
            return Return::Fail;
        }
        if (scenario == "camera-callback-rich" || scenario == "camera-late") {
            auto first = camera_response(1U, 0U, std::numeric_limits<std::int64_t>::min(), true);
            auto second = camera_response(0xffffffffU, 0xffffffffU,
                                          std::numeric_limits<std::int64_t>::max(), false);
            auto third = camera_response(0U, 7U, -1, true);
            callback_(channel, &first); callback_(channel, &second); callback_(channel, &third);
        } else if (scenario == "camera-callback-malformed") {
            callback_(channel, nullptr);
            auto valid = camera_response(9U, 9U, 9, true); callback_(channel, &valid);
        } else if (scenario == "camera-callback-overflow") {
            for (std::uint32_t i = 0; i < 5U; ++i) {
                auto value = camera_response(i, i, i, (i % 2U) == 0U); callback_(channel, &value);
            }
        } else if (scenario == "camera-callback-allocation") {
            auto failed = camera_response(1U, 1U, 1, true); callback_(channel, &failed);
            auto valid = camera_response(2U, 2U, 2, true); callback_(channel, &valid);
        }
        return Return::Success;
    }

    /* From the owning channel destructor: after the bridge owners are closed. */
    void finish(irmel::Channel& channel, const std::string& scenario)
    {
        if ((scenario == "camera-late" || scenario == "camera-register-fail") && callback_) {
            record("late_camera_callback_invoked");
            auto value = camera_response(11U, 11U, 11, true); callback_(channel, &value);
            record("late_camera_callback_returned");
        }
    }

private:
    CameraCallback callback_;
};

/* IRMEL-ADA-009 deterministic @Optional OpticalDistortionMap fixture for the
 * Image mock channel. Scenarios not named "odm-*" model a provider without ODM
 * support and answer NotSupported. Every registration attempt is counted, so a
 * test can prove that no other owner registers this overload. Maps are built
 * only through the upstream setters. */
using OdmCallback = std::function<void(irmel::Channel&, const irmel::OpticalDistortionMap *const)>;

irmel::OpticalDistortionMap odm_map(std::uint32_t width, std::uint32_t height, std::uint32_t right,
                                    std::uint32_t down, std::uint32_t pixels,
                                    const std::array<double, 4>& extrema)
{
    irmel::OpticalDistortionMap value;
    value.setWidth(width); value.setHeight(height);
    value.setRightSize(right); value.setDownSize(down); value.setPixelsPerOdm(pixels);
    value.setRightMin(extrema[0]); value.setRightMax(extrema[1]);
    value.setDownMin(extrema[2]); value.setDownMax(extrema[3]);
    return value;
}

/* 0 empty; 1 rich (4 FRD incl. duplicate, 3 RowCol, uint32 0/max, signed zero
 * and double extremes); 2 FRD-only; 3 RowCol-only; 4 non-finite; 5 one FRD and
 * four RowCol; 6 tagged single element pair. tag identifies events in order. */
irmel::OpticalDistortionMap odm_fixture(unsigned fixture, std::uint32_t tag)
{
    constexpr double inf = std::numeric_limits<double>::infinity();
    constexpr double nan = std::numeric_limits<double>::quiet_NaN();
    constexpr double big = std::numeric_limits<double>::max();
    switch (fixture) {
    case 1U: {
        auto value = odm_map(0xffffffffU, 0U, 0x80000001U, 1U, 0x7fffffffU,
                             {-0.0, big, -big, std::numeric_limits<double>::denorm_min()});
        value.addForwardRightDown(irmel::ForwardRightDown{1.0, 0.0, 0.0});
        value.addForwardRightDown(irmel::ForwardRightDown{0.5, -0.25, 0.125});
        value.addForwardRightDown(irmel::ForwardRightDown{0.5, -0.25, 0.125});
        value.addForwardRightDown(irmel::ForwardRightDown{-0.75, 1.0e-300, -2.5});
        value.addRowCol(irmel::RowCol{0.0, 639.5});
        value.addRowCol(irmel::RowCol{479.25, -0.0});
        value.addRowCol(irmel::RowCol{1.0e300, -1.0e-300});
        return value;
    }
    case 2U: {
        auto value = odm_map(640U, 480U, 33U, 25U, 20U, {-0.5, 0.5, -0.375, 0.375});
        value.addForwardRightDown(irmel::ForwardRightDown{0.25, 0.5, 0.75});
        return value;
    }
    case 3U: {
        auto value = odm_map(1U, 2U, 3U, 4U, 5U, {1.0, 2.0, 3.0, 4.0});
        value.addRowCol(irmel::RowCol{12.5, 7.25});
        return value;
    }
    case 4U: {
        auto value = odm_map(0U, 0U, 0U, 0U, 0U, {inf, -inf, nan, -0.0});
        value.addForwardRightDown(irmel::ForwardRightDown{nan, inf, -inf});
        value.addRowCol(irmel::RowCol{-inf, nan});
        value.addRowCol(irmel::RowCol{0.0, -0.0});
        return value;
    }
    case 5U: {
        auto value = odm_map(5U, 5U, 5U, 5U, tag, {-1.0, 1.0, -2.0, 2.0});
        value.addForwardRightDown(irmel::ForwardRightDown{static_cast<double>(tag), 0.0, 0.0});
        for (double r = 1.0; r < 8.0; r += 2.0) value.addRowCol(irmel::RowCol{r, r + 1.0});
        return value;
    }
    case 6U: {
        auto value = odm_map(tag, 6U, 6U, 6U, 6U, {-6.0, 6.0, -6.5, 6.5});
        value.addForwardRightDown(irmel::ForwardRightDown{static_cast<double>(tag), 1.0, 2.0});
        value.addRowCol(irmel::RowCol{static_cast<double>(tag), 3.0});
        return value;
    }
    default:
        return irmel::OpticalDistortionMap{};
    }
}

/* The registered callback of the current ODM-capable channel, for on-demand
 * delivery from the test thread (no timing involved). */
std::mutex odm_registry_mutex;
OdmCallback odm_active_callback;
irmel::Channel *odm_active_channel{};
unsigned odm_registrations{};
/* A non-quiescing provider thread for "odm-in-flight": deliberately NOT joined
 * by channel destruction, only at provider-library unload (see the joiner
 * defined after unload_recorder, so it is destroyed, and joins, first). */
std::thread odm_detached_producer;

class MockOdm {
public:
    Return register_callback(const std::string& scenario, irmel::Channel& channel,
                             OdmCallback callback)
    {
        {
            std::lock_guard lock{odm_registry_mutex};
            ++odm_registrations;
        }
        record("odm_registration_attempted");
        if (scenario.rfind("odm-", 0U) != 0U) return Return::NotSupported;
        callback_ = std::move(callback);
        if (scenario == "odm-register-throw") throw std::runtime_error("ODM registration exception");
        if (scenario == "odm-register-unknown") return static_cast<Return>(77U);
        if (scenario == "odm-register-not-implemented") return Return::NotImplemented;
        if (scenario == "odm-register-fail") {
            auto value = odm_fixture(1U, 0U); callback_(channel, &value);
            return Return::Fail;
        }
        if (scenario == "odm-sync" || scenario == "odm-late" || scenario == "odm-late-closed") {
            /* Synchronous delivery from inside registration, before return. */
            for (unsigned fixture = 0U; fixture < 4U; ++fixture) {
                auto value = odm_fixture(fixture, 0U); callback_(channel, &value);
            }
            record("odm_sync_delivered");
        } else if (scenario == "odm-detach-fail") {
            auto first = odm_fixture(1U, 0U); callback_(channel, &first);
            auto second = odm_fixture(2U, 0U); callback_(channel, &second);
        } else if (scenario == "odm-in-flight") {
            auto copy = callback_;
            auto *target = &channel;
            odm_detached_producer = std::thread{[copy, target] {
                auto value = odm_fixture(1U, 0U);
                record("odm_in_flight_callback_entered");
                copy(*target, &value);
                record("odm_in_flight_callback_returned");
            }};
        }
        std::lock_guard lock{odm_registry_mutex};
        odm_active_callback = callback_;
        odm_active_channel = &channel;
        return Return::Success;
    }

    /* From the owning channel destructor: after the bridge closed its owners. */
    void finish(irmel::Channel& channel, const std::string& scenario)
    {
        {
            std::lock_guard lock{odm_registry_mutex};
            if (odm_active_channel == &channel) {
                odm_active_callback = nullptr;
                odm_active_channel = nullptr;
            }
        }
        if ((scenario == "odm-late" || scenario == "odm-late-closed" ||
             scenario == "odm-register-fail") && callback_) {
            record("late_odm_callback_invoked");
            auto value = odm_fixture(6U, 11U); callback_(channel, &value);
            record("late_odm_callback_returned");
        }
    }

private:
    OdmCallback callback_;
};

/* IRMEL-ADA-009 test-only hooks (mock provider, never the bridge).
 * mock_odm_deliver invokes the active registered callback on the CALLING
 * thread: mode 0 delivers odm_fixture(fixture, tag), mode 1 a null payload.
 * Returns 1 when a callback was invoked, 0 when none is registered.
 * mock_odm_registrations returns the cumulative number of ODM registration
 * attempts made by any bridge owner. */
extern "C" __attribute__((visibility("default"))) int mock_odm_deliver(
    unsigned fixture, std::uint32_t tag, unsigned mode)
{
    OdmCallback callback;
    irmel::Channel *channel{};
    {
        std::lock_guard lock{odm_registry_mutex};
        callback = odm_active_callback;
        channel = odm_active_channel;
    }
    if (!callback || !channel) return 0;
    if (mode == 1U) { callback(*channel, nullptr); return 1; }
    auto value = odm_fixture(fixture, tag);
    callback(*channel, &value);
    return 1;
}

extern "C" __attribute__((visibility("default"))) unsigned mock_odm_registrations()
{
    std::lock_guard lock{odm_registry_mutex};
    return odm_registrations;
}

/* IRMEL-ADA-010 deterministic @RequiredIfLOSQuaternion LineOfSightQuaternion
 * fixture for the Image mock channel. Scenarios not named "losq-*" model a
 * provider without quaternion LOS and answer NotSupported. Every registration
 * attempt is counted, so a test can prove that no other owner registers this
 * overload. Values are built only through the upstream setters; every
 * component is distinct so a field swap is detectable. */
using LosQuaternionCallback =
    std::function<void(irmel::Channel&, const irmel::LineOfSightQuaternion *const)>;

irmel::LineOfSightQuaternion losq_value(std::int64_t time, double x, double y, double z, double w,
                                        double forward, double right, double down)
{
    irmel::LineOfSightQuaternion value;
    value.setSystemTime(std::chrono::nanoseconds{time});
    value.setQ_xyzw(irmel::Quaternion{x, y, z, w});
    value.setPqr_rps(irmel::ForwardRightDown{forward, right, down});
    return value;
}

/* 0 default (all zero); 1 asymmetric near-unit quaternion, INT64_MIN time,
 * small and negative rates; 2 the opposite-sign representation of 1, time -1;
 * 3 non-unit quaternion, time 0, large rates; 4 signed zero in x and down
 * only, time 1; 5 non-finite in every slot class, time INT64_MAX;
 * 6 subnormal/extreme, time = tag; 7 tagged, time = tag. */
irmel::LineOfSightQuaternion losq_fixture(unsigned fixture, std::uint32_t tag)
{
    constexpr double inf = std::numeric_limits<double>::infinity();
    constexpr double nan = std::numeric_limits<double>::quiet_NaN();
    constexpr double big = std::numeric_limits<double>::max();
    constexpr double tiny = std::numeric_limits<double>::denorm_min();
    constexpr auto min64 = std::numeric_limits<std::int64_t>::min();
    constexpr auto max64 = std::numeric_limits<std::int64_t>::max();
    switch (fixture) {
    case 1U: return losq_value(min64, 0.125, -0.25, 0.5, 0.8227241335952167,
                               1.0e-9, -2.5e-3, 0.0625);
    case 2U: return losq_value(-1, -0.125, 0.25, -0.5, -0.8227241335952167,
                               -1.0e-9, 2.5e-3, -0.0625);
    case 3U: return losq_value(0, 3.0, -7.0, 11.0, -13.0, 6283.185307179586, -1.5e6, 42.0);
    case 4U: return losq_value(1, -0.0, 0.375, -0.625, 0.75, 0.875, -1.125, -0.0);
    case 5U: return losq_value(max64, nan, inf, -inf, 0.5, -inf, nan, inf);
    case 6U: return losq_value(static_cast<std::int64_t>(tag), tiny, -tiny, big, -big,
                               -tiny, big, -big);
    case 7U: return losq_value(static_cast<std::int64_t>(tag), static_cast<double>(tag),
                               0.5, -0.5, 0.25, -4.0, 8.0, -16.0);
    default: return irmel::LineOfSightQuaternion{};
    }
}

std::mutex losq_registry_mutex;
LosQuaternionCallback losq_active_callback;
irmel::Channel *losq_active_channel{};
unsigned losq_registrations{};
/* A non-quiescing provider thread for "losq-in-flight": deliberately NOT
 * joined by channel destruction, only at provider-library unload. */
std::thread losq_detached_producer;
class MockLosQuaternion {
public:
    Return register_callback(const std::string& scenario, irmel::Channel& channel,
                             LosQuaternionCallback callback)
    {
        {
            std::lock_guard lock{losq_registry_mutex};
            ++losq_registrations;
        }
        record("losq_registration_attempted");
        if (scenario.rfind("losq-", 0U) != 0U) return Return::NotSupported;
        callback_ = std::move(callback);
        if (scenario == "losq-register-throw")
            throw std::runtime_error("LineOfSightQuaternion registration exception");
        if (scenario == "losq-register-unknown") return static_cast<Return>(77U);
        if (scenario == "losq-register-not-implemented") return Return::NotImplemented;
        if (scenario == "losq-register-fail") {
            auto value = losq_fixture(1U, 0U); callback_(channel, &value);
            return Return::Fail;
        }
        if (scenario == "losq-sync" || scenario == "losq-late" || scenario == "losq-late-closed") {
            /* Synchronous delivery from inside registration, before return. */
            for (unsigned fixture = 0U; fixture < 4U; ++fixture) {
                auto value = losq_fixture(fixture, 0U); callback_(channel, &value);
            }
            record("losq_sync_delivered");
        } else if (scenario == "losq-detach-fail") {
            auto first = losq_fixture(1U, 0U); callback_(channel, &first);
            auto second = losq_fixture(3U, 0U); callback_(channel, &second);
        } else if (scenario == "losq-in-flight") {
            auto copy = callback_;
            auto *target = &channel;
            losq_detached_producer = std::thread{[copy, target] {
                auto value = losq_fixture(1U, 0U);
                record("losq_in_flight_callback_entered");
                copy(*target, &value);
                record("losq_in_flight_callback_returned");
            }};
        }
        std::lock_guard lock{losq_registry_mutex};
        losq_active_callback = callback_;
        losq_active_channel = &channel;
        return Return::Success;
    }

    /* From the owning channel destructor: after the bridge closed its owners. */
    void finish(irmel::Channel& channel, const std::string& scenario)
    {
        {
            std::lock_guard lock{losq_registry_mutex};
            if (losq_active_channel == &channel) {
                losq_active_callback = nullptr;
                losq_active_channel = nullptr;
            }
        }
        if ((scenario == "losq-late" || scenario == "losq-late-closed" ||
             scenario == "losq-register-fail") && callback_) {
            record("late_losq_callback_invoked");
            auto value = losq_fixture(7U, 11U); callback_(channel, &value);
            record("late_losq_callback_returned");
        }
    }

private:
    LosQuaternionCallback callback_;
};

/* IRMEL-ADA-010 test-only hooks (mock provider, never the bridge).
 * mock_losq_deliver invokes the active registered callback on the CALLING
 * thread: mode 0 delivers losq_fixture(fixture, tag), mode 1 a null payload.
 * After the callback returns, the provider payload is overwritten with
 * unrelated values and then destroyed, so a snapshot that retained it would be
 * observed as corrupt. Returns 1 when a callback was invoked, 0 when none is
 * registered. mock_losq_registrations returns the cumulative number of
 * quaternion registration attempts made by any bridge owner. */
extern "C" __attribute__((visibility("default"))) int mock_losq_deliver(
    unsigned fixture, std::uint32_t tag, unsigned mode)
{
    LosQuaternionCallback callback;
    irmel::Channel *channel{};
    {
        std::lock_guard lock{losq_registry_mutex};
        callback = losq_active_callback;
        channel = losq_active_channel;
    }
    if (!callback || !channel) return 0;
    if (mode == 1U) { callback(*channel, nullptr); return 1; }
    auto value = std::make_unique<irmel::LineOfSightQuaternion>(losq_fixture(fixture, tag));
    callback(*channel, value.get());
    *value = losq_value(0x5a5a5a5a, 99.0, 99.0, 99.0, 99.0, 99.0, 99.0, 99.0);
    value.reset();
    return 1;
}

extern "C" __attribute__((visibility("default"))) unsigned mock_losq_registrations()
{
    std::lock_guard lock{losq_registry_mutex};
    return losq_registrations;
}

/* IRMEL-ADA-007: test mock only. No erase calls go to any real provider. */
std::mutex erase_mutex;
std::uint64_t erase_last[2]{};
bool erase_seen{};
unsigned erase_sends{};
extern "C" __attribute__((visibility("default"))) int mock_erase_last_command(
    std::uint64_t *values, unsigned *sends)
{
    std::lock_guard lock{erase_mutex};
    if (sends) *sends = erase_sends;
    if (!erase_seen) return 0;
    if (values) std::copy(std::begin(erase_last), std::end(erase_last), values);
    return 1;
}

/* IRMEL-ADA-008: test mock only. Exact observation of the last
 * C2Channel::send(SystemTrackDataResponse) argument: every published getter is
 * read once and doubles are recorded as raw IEEE-754 bit patterns so signed
 * zero, infinities and NaN classification are observable without any
 * floating-point comparison. Index order: systemTime, commandID, requestId,
 * trackId, range, rangeRate, rangeError, rangeRateError, AzElValid,
 * rangeValid, inertialAzEl.az, inertialAzEl.el, AzElError.az, AzElError.el. */
std::mutex c2_system_response_mutex;
std::uint64_t c2_system_response_last[14]{};
bool c2_system_response_seen{};
unsigned c2_system_response_sends{};
std::uint64_t double_bits(double value)
{
    std::uint64_t bits = 0;
    static_assert(sizeof bits == sizeof value);
    std::memcpy(&bits, &value, sizeof bits);
    return bits;
}
void record_c2_system_response(const irmel::SystemTrackDataResponse& value)
{
    const AzEl inertial = value.getInertialAzEl();
    const AzEl error = value.getAzElError();
    std::lock_guard lock{c2_system_response_mutex};
    ++c2_system_response_sends;
    c2_system_response_seen = true;
    c2_system_response_last[0] = static_cast<std::uint64_t>(value.getSystemTime().count());
    c2_system_response_last[1] = value.getCommandID();
    c2_system_response_last[2] = value.getRequestId();
    c2_system_response_last[3] = value.getTrackId();
    c2_system_response_last[4] = double_bits(value.getRange());
    c2_system_response_last[5] = double_bits(value.getRangeRate());
    c2_system_response_last[6] = double_bits(value.getRangeError());
    c2_system_response_last[7] = double_bits(value.getRangeRateError());
    c2_system_response_last[8] = value.getAzElValid() ? 1U : 0U;
    c2_system_response_last[9] = value.getRangeValid() ? 1U : 0U;
    c2_system_response_last[10] = double_bits(inertial.az);
    c2_system_response_last[11] = double_bits(inertial.el);
    c2_system_response_last[12] = double_bits(error.az);
    c2_system_response_last[13] = double_bits(error.el);
}
extern "C" __attribute__((visibility("default"))) int mock_c2_system_response_last(
    std::uint64_t *values, unsigned *sends)
{
    std::lock_guard lock{c2_system_response_mutex};
    if (sends) *sends = c2_system_response_sends;
    if (!c2_system_response_seen) return 0;
    if (values) std::copy(std::begin(c2_system_response_last), std::end(c2_system_response_last), values);
    return 1;
}

/* IRMEL-ADA-004 deterministic C2 CameraProtectCmd / CameraProtectCmdResp
 * fixture (send family 8). Scenarios not named "protect-*" model a provider
 * without camera self-protection: send completes with MEL Unsupported and the
 * C2 callback answers NotSupported, exactly as before this task. Every
 * delivered command is recorded so tests can prove complete field fidelity. */
using ProtectCallback =
    std::function<void(irmel::Channel&, const irmel::CameraProtectCmdResp *const)>;
std::mutex protect_mutex;
std::uint64_t protect_last[3]{};
bool protect_seen{};
unsigned protect_sends{};

extern "C" __attribute__((visibility("default"))) int mock_camera_protect_last_command(
    std::uint64_t *values, unsigned *sends)
{
    std::lock_guard lock{protect_mutex};
    if (sends) *sends = protect_sends;
    if (!protect_seen) return 0;
    if (values) std::copy(std::begin(protect_last), std::end(protect_last), values);
    return 1;
}

irmel::CameraProtectCmdResp protect_response(std::uint32_t id, std::int64_t ns,
                                             std::uint32_t response)
{
    irmel::CameraProtectCmdResp value;
    value.setCommandID(id);
    value.setResponseTime(std::chrono::nanoseconds{ns});
    value.setCommandResponse(static_cast<irmel::CmdResp>(response));
    return value;
}

class MockCameraProtect {
public:
    mel::RequestFor<irmel::CameraProtectCmdResp> send(const std::string& scenario,
                                                      irmel::Channel& channel,
                                                      const irmel::CameraProtectCmd& command)
    {
        c2_send_boundary(8U);
        record("c2_camera_protect_sent");
        {
            std::lock_guard lock{protect_mutex};
            protect_last[0] = command.getCommandID();
            protect_last[1] = static_cast<std::uint64_t>(command.getResponseTime().count());
            protect_last[2] = command.getProtectFlag() ? 1U : 0U;
            protect_seen = true;
            ++protect_sends;
        }
        using Result = mel::ErrorOr<std::shared_ptr<irmel::CameraProtectCmdResp>>;
        std::promise<Result> promise;
        auto future = promise.get_future();
        if (scenario.rfind("protect-", 0U) != 0U) {
            promise.set_value(Result{mel::Error{mel::ErrorCode::Unsupported}});
            return future;
        }
        if (scenario == "protect-send-throw") throw std::runtime_error("mock camera protect send exception");
        if (scenario == "protect-invalid-future") return {};
        /* Echo commandID and responseTime; CmdResp selected by the scenario. */
        std::uint32_t response = 0U;
        if (scenario == "protect-unavailable") response = 1U;
        else if (scenario == "protect-unsupported") response = 2U;
        else if (scenario == "protect-unknown-response") response = 3U;
        auto value = std::make_shared<irmel::CameraProtectCmdResp>(protect_response(
            command.getCommandID(), command.getResponseTime().count(), response));
        if (scenario == "protect-held") return held_request(std::move(value), 8U);
        if (scenario == "protect-sync" && callback_) {
            /* Synchronous metadata delivery from inside send, before return. */
            record("protect_sync_callback_entered");
            auto event = protect_response(command.getCommandID(), -77, 1U);
            callback_(channel, &event);
            record("protect_sync_callback_returned");
        }
        if (scenario == "protect-reject")
            promise.set_value(Result{mel::Error{mel::ErrorCode::InvalidParameters,
                                                "camera protect rejected"}});
        else if (scenario == "protect-reject-long")
            promise.set_value(Result{mel::Error{mel::ErrorCode::InsufficientResources,
                                                long_rejection_description()}});
        else if (scenario == "protect-unknown-error")
            promise.set_value(Result{mel::Error{static_cast<mel::ErrorCode>(99)}});
        else if (scenario == "protect-null")
            promise.set_value(Result{std::shared_ptr<irmel::CameraProtectCmdResp>{}});
        else if (scenario == "protect-future-throw")
            promise.set_exception(std::make_exception_ptr(
                std::runtime_error{"mock camera protect future exception"}));
        else promise.set_value(Result{std::move(value)});
        return future;
    }
    Return register_callback(const std::string& scenario, irmel::Channel& channel,
                             ProtectCallback callback)
    {
        if (scenario.rfind("protect-", 0U) != 0U) return Return::NotSupported;
        record("protect_registration_attempted");
        callback_ = std::move(callback);
        if (scenario == "protect-register-throw")
            throw std::runtime_error("CameraProtectCmdResp registration exception");
        if (scenario == "protect-register-fail") {
            auto value = protect_response(5U, 5, 0U); callback_(channel, &value);
            return Return::Fail;
        }
        if (scenario == "protect-callback-rich" || scenario == "protect-late") {
            /* All three alternatives, unsigned/signed boundaries, arrival order. */
            auto first = protect_response(1U, std::numeric_limits<std::int64_t>::min(), 0U);
            auto second = protect_response(0xffffffffU, std::numeric_limits<std::int64_t>::max(), 1U);
            auto third = protect_response(0U, -1, 2U);
            callback_(channel, &first); callback_(channel, &second); callback_(channel, &third);
        } else if (scenario == "protect-callback-malformed") {
            callback_(channel, nullptr);
            auto unknown = protect_response(8U, 8, 3U); callback_(channel, &unknown);
            auto maximum = protect_response(8U, 8, 0xffffffffU); callback_(channel, &maximum);
            auto valid = protect_response(9U, 9, 2U); callback_(channel, &valid);
        } else if (scenario == "protect-callback-overflow") {
            for (std::uint32_t i = 0; i < 5U; ++i) {
                auto value = protect_response(i, i, i % 3U); callback_(channel, &value);
            }
        } else if (scenario == "protect-callback-allocation") {
            auto failed = protect_response(1U, 1, 0U); callback_(channel, &failed);
            auto valid = protect_response(2U, 2, 1U); callback_(channel, &valid);
        } else if (scenario == "protect-in-flight") {
            producer_ = std::thread{[this, &channel] {
                const char *base = std::getenv("AMS_MEL_TEST_CAMERA_PROTECT_CALLBACK_BARRIER");
                if (!base) std::abort();
                wait_for_file(std::string{base} + ".start");
                record("protect_callback_entered");
                create_file(std::string{base} + ".entered");
                wait_for_file(std::string{base} + ".release");
                auto value = protect_response(12U, 12, 1U); callback_(channel, &value);
                record("protect_callback_returned");
            }};
        }
        return Return::Success;
    }

    /* From the owning C2 channel destructor: after the bridge owners closed. */
    void finish(irmel::Channel& channel, const std::string& scenario)
    {
        if ((scenario == "protect-late" || scenario == "protect-register-fail") && callback_) {
            record("late_protect_callback_invoked");
            auto value = protect_response(11U, 11, 2U); callback_(channel, &value);
            record("late_protect_callback_returned");
        }
        if (scenario == "protect-in-flight") {
            const char *base = std::getenv("AMS_MEL_TEST_CAMERA_PROTECT_CALLBACK_BARRIER");
            if (!base) std::abort();
            create_file(std::string{base} + ".release");
        }
        if (producer_.joinable()) producer_.join();
    }

private:
    ProtectCallback callback_;
    std::thread producer_;
};

#define UNSUPPORTED_CALLBACK(Type) \
    Return registerMetadataCallback(std::function<void(irmel::Channel&, const Type *const)>) override \
    { return Return::NotSupported; }

/* An unsolicited checkout has no registered storage. Any sample/flags query is
 * a test failure; release may synchronously deliver another checkout. */
class ControlUnexpectedBuffer final : public irmel::Buffer {
public:
    explicit ControlUnexpectedBuffer(std::function<void()> reenter, bool fail = false,
                                     bool throws = false)
        : reenter_{std::move(reenter)}, fail_{fail}, throws_{throws} {}
    ~ControlUnexpectedBuffer() override { record("control_buffer_destroyed"); }
    Return init(void *, std::size_t, std::int64_t) override { std::abort(); }
    void *getBufferAddress() const override { std::abort(); }
    void *getImageAddress() const override { std::abort(); }
    std::int64_t getSize() const override { std::abort(); }
    std::int64_t getContext() const override { std::abort(); }
    Return getFlags(std::vector<irmel::BufferFlag>&) const override { std::abort(); }
    void addFlag(irmel::BufferFlag) override { std::abort(); }
    void setFlags(const std::vector<irmel::BufferFlag>&) override { std::abort(); }
    Return release() override
    {
        if (released_) std::abort();
        released_ = true;
        record("control_buffer_released");
        if (reenter_) reenter_();
        if (throws_) throw std::runtime_error("unsolicited buffer release exception");
        return fail_ ? Return::Fail : Return::Success;
    }
private:
    std::function<void()> reenter_;
    bool fail_, throws_, released_{false};
};

/* Each Control owns its routes. Take strong snapshots of the destination and
 * callback, then invoke without the registry lock (callbacks can reenter). */
using CommonCommsCallback = std::function<void(irmel::Channel&, const irmel::ChannelCommsTestRep *const)>;
class CommonCommsRoutes {
    struct Route {
        std::weak_ptr<irmel::Channel> channel;
        std::weak_ptr<const CommonCommsCallback> callback;
    };
    std::mutex mutex_;
    std::map<unsigned, Route> routes_;
public:
    void install(unsigned family, std::weak_ptr<irmel::Channel> channel,
                 const std::shared_ptr<const CommonCommsCallback>& callback)
    {
        std::lock_guard lock{mutex_};
        routes_[family] = {std::move(channel), callback};
    }
    bool publish(unsigned family, const irmel::ChannelCommsTestRep& report)
    {
        Route route;
        {
            std::lock_guard lock{mutex_};
            const auto found = routes_.find(family);
            if (found == routes_.end()) return false;
            route = found->second;
        }
        if (auto target = route.channel.lock())
            if (auto callback = route.callback.lock()) {
                (*callback)(*target, &report);
                return true;
            }
        return false;
    }
    void broadcast(const irmel::ChannelCommsTestRep& report)
    {
        std::vector<unsigned> destinations;
        {
            std::lock_guard lock{mutex_};
            for (const auto& route : routes_) destinations.push_back(route.first);
        }
        for (unsigned family : destinations) publish(family, report);
    }
};
struct MockRouteOwner {
    virtual ~MockRouteOwner() = default;
    std::shared_ptr<CommonCommsRoutes> routes;
    std::weak_ptr<irmel::Channel> self;
};
using MockHook = std::atomic<void (*)()>;
MockHook common_comms_reentry{}, disable_reentry{}, enable_reentry{};
extern "C" __attribute__((visibility("default"))) void mock_disable_reentry(void (*hook)())
{ disable_reentry = hook; }
extern "C" __attribute__((visibility("default"))) void mock_enable_reentry(void (*hook)())
{ enable_reentry = hook; }
void standalone_enable_hook()
{
    auto hook = enable_reentry.exchange(nullptr);
    if (hook) hook();
}
bool standalone_disable_scenario(const std::string& scenario)
{ return scenario.rfind("common-meta-disable019-", 0U) == 0U; }
extern "C" __attribute__((visibility("default"))) void mock_image_disable_callback_gate(bool release)
{
    std::unique_lock lock{callback_barrier->mutex};
    callback_barrier->ready.wait(lock, [] { return callback_barrier->callback_inside; });
    if (release) {
        callback_barrier->disable_called = true;
        callback_barrier->ready.notify_all();
        callback_barrier->ready.wait(lock, [] { return callback_barrier->callback_returned; });
    }
}
Return standalone_disable(const std::string& scenario, unsigned family, CommonCommsRoutes& routes)
{
    record("standalone_disable_entered");
    if (routes.publish(family, irmel::ChannelCommsTestRep{91U, 92U})) {
        record("standalone_disable_callback_returned");
    }
    auto hook = disable_reentry.exchange(nullptr);
    if (hook) hook();
    record("standalone_disable_returning");
    if (scenario == "common-meta-disable019-ada")
        (void)mock_completion_release_family(family == 6U ? 13U : 1U, 1U);
    if (scenario == "common-meta-disable019-throw") throw std::runtime_error("mock Disable exception");
    if (scenario == "common-meta-disable019-fail" || scenario == "common-meta-disable019-failed-detach" ||
        scenario == "common-meta-disable019-failed-stop") return Return::Fail;
    if (scenario == "common-meta-disable019-refuse") return Return::NotSupported;
    return Return::Success;
}
extern "C" __attribute__((visibility("default"))) void mock_comms_reentry(void (*hook)())
{ common_comms_reentry = hook; }
bool track_buffer_metadata(const std::string& scenario)
{
    return scenario == "registration020-track-metadata" ||
           scenario == "registration020-unregister-fail-track-metadata";
}
bool common_metadata_scenario(const std::string& scenario)
{
    return scenario == "health-selective-independent" || scenario == "registration020-lf46-buffer" || scenario == "registration020-los45-buffer" || scenario.rfind("common-meta-", 0) == 0 || scenario == "registration020-ada" ||
           scenario == "registration020-scheduling-complete" ||
           track_buffer_metadata(scenario) || scenario == "stack-listener:rich";
}
void route_common_comms(CommonCommsRoutes& routes, unsigned destination,
                        const irmel::ChannelCommsTestRep& report)
{
    if (!routes.publish(destination, report)) throw std::runtime_error("missing mock comms destination");
}
class MockCommonComms {
public:
    explicit MockCommonComms(unsigned family) : family_{family} {}
    ~MockCommonComms()
    {
        join_producer();
        if (partial_) {
            publish_inaccessible(*channel_);
            record("common_comms_partial_callback_at_destruction");
        }
    }
    void join_producer() { if (producer_.joinable()) producer_.join(); }
    Return install(const std::string& scenario, irmel::Channel& channel, CommonCommsCallback callback)
    {
        record("common_comms_registration");
        if (!common_metadata_scenario(scenario)) return Return::NotSupported;
        if (scenario == "common-meta-refuse") return Return::NotSupported;
        if (scenario == "common-meta-fail") return Return::Fail;
        if (scenario == "common-meta-not-implemented") return Return::NotImplemented;
        if (scenario == "common-meta-bad-pointer") return Return::BadPointer;
        if (scenario == "common-meta-unknown") return static_cast<Return>(77U);
        auto installed = std::make_shared<const CommonCommsCallback>(std::move(callback));
        std::shared_ptr<const CommonCommsCallback> empty;
        if (!callback_.compare_exchange_strong(empty, installed)) return Return::Fail;
        auto& owner = dynamic_cast<MockRouteOwner&>(channel);
        owner.routes->install(family_, owner.self, installed);
        partial_ = scenario == "common-meta-partial" || scenario == "common-meta-throw";
        if (partial_) channel_ = &channel;
        if (scenario == "common-meta-register-reentry") {
            auto hook = common_comms_reentry.exchange(nullptr);
            if (!hook) std::abort();
            hook();
            if (family_ == static_cast<unsigned>(irmel::ChannelType::Instrumentation) ||
                family_ == static_cast<unsigned>(irmel::ChannelType::IRSTTrack))
                publish_inaccessible(channel); // reentry closed this owner
            else publish(channel, 0xabcdef01U, 0xfedcba98U);
            record("common_comms_registration_callback_returned");
        }
        if (scenario == "health-selective-independent" || scenario == "registration020-lf46-buffer" || scenario == "registration020-los45-buffer" || scenario == "common-meta-sync" || scenario == "common-meta-partial" || scenario == "stack-listener:rich" ||
            scenario == "common-meta-throw") {
            irmel::ChannelCommsTestRep report{0xabcdef01U, 0xfedcba98U};
            (*installed)(channel, &report);
        }
        if (scenario == "common-meta-partial") return Return::Fail;
        if (scenario == "common-meta-throw") throw std::runtime_error("partially installed comms callback");
        if (scenario == "common-meta-null") (*installed)(channel, nullptr);
        if (scenario == "common-meta-overflow") {
            for (unsigned i = 0; i < 6; ++i) {
                irmel::ChannelCommsTestRep report{0x80000000U + i, 0xf0000000U + i};
                (*installed)(channel, &report);
            }
        }
        const bool guarded = scenario == "common-meta-guarded" || scenario == "common-meta-guarded-typed";
        if (scenario == "common-meta-track-handoff") {
            retire_on_detach_ = std::make_unique<irmel::ChannelCommsTestRep>(0xabcdef01U, 0xfedcba98U);
            producer_ = std::thread{[installed, &channel, report = retire_on_detach_.get()] {
                const char *base = std::getenv("AMS_MEL_TEST_COMMS_BARRIER");
                if (!base) std::abort();
                wait_for_file(std::string{base} + ".start");
                (*installed)(channel, report);
                record("common_comms_callback_returned");
            }};
        } else if (guarded || scenario == "common-meta-async" || scenario == "common-meta-async-typed") {
            producer_ = std::thread{[this, &channel, guarded] {
                const char *base = std::getenv("AMS_MEL_TEST_COMMS_BARRIER");
                if (!base) std::abort();
                wait_for_file(std::string{base} + ".start");
                if (!guarded) {
                    publish(channel, 0xabcdef01U, 0xfedcba98U);
                    record("common_comms_callback_returned");
                    return;
                }
                // This valid object has inaccessible backing storage. The
                // consumer's entry hook pauses before payload admission;
                // both race tests stop admission before releasing that hook.
                publish_inaccessible(channel);
                (*callback_.load())(channel, nullptr);
                record("common_comms_callback_returned");
            }};
        }
        return Return::Success;
    }
    void publish(irmel::Channel& channel, std::uint32_t command, std::uint32_t request)
    {
        auto callback = callback_.load();
        if (!callback) return;
        const irmel::ChannelCommsTestRep report{command, request};
        (*callback)(channel, &report);
    }
    mel::RequestFor<irmel::ChannelCommsTestRep> send(
        const std::string& scenario, irmel::Channel& channel, const irmel::ChannelCommsTestReq& request)
    {
        auto report = std::make_shared<irmel::ChannelCommsTestRep>(request.getCommandID(), request.getRequestID());
        auto callback = callback_.load();
        if (scenario == "common-meta-saturation" && callback) {
            (*callback)(channel, nullptr);
            (*callback)(channel, nullptr);
        }
        if (scenario != "common-meta-future-only" && scenario != "registration020-scheduling-complete" && callback)
            (*callback)(channel, report.get());
        if (scenario == "common-meta-held" || scenario == "common-meta-disable019-pending" ||
            scenario == "common-meta-scheduling-deferred-detach" ||
            scenario == "common-meta-scheduling-pending" ||
            scenario == "common-meta-instrumentation-pending" ||
            scenario == "common-meta-instrumentation-deferred-detach" ||
            scenario == "common-meta-track-requests" || scenario == "common-meta-track-deferred-detach" ||
            track_buffer_metadata(scenario))
            return held_request(std::move(report), family_ == 6 ? 14 : 2);
        return ready_request(std::move(report));
    }
    void retire_detach_payload()
    {
        if (!retire_on_detach_) return;
        retire_on_detach_.reset();
        record("common_comms_payload_retired");
    }
private:
    // Neither getter can run on this non-null, deliberately inaccessible object.
    void publish_inaccessible(irmel::Channel& channel)
    {
        const long page_size = sysconf(_SC_PAGESIZE);
        if (page_size <= 0) std::abort();
        const auto size = static_cast<std::size_t>(page_size);
        void *page = mmap(nullptr, size, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
        if (page == MAP_FAILED) std::abort();
        auto *report = new (page) irmel::ChannelCommsTestRep{0xabcdef01U, 0xfedcba98U};
        if (mprotect(page, size, PROT_NONE) != 0) std::abort();
        (*callback_.load())(channel, report);
        if (munmap(page, size) != 0) std::abort();
    }
    unsigned family_;
    irmel::Channel *channel_{};
    std::atomic<std::shared_ptr<const CommonCommsCallback>> callback_;
    std::thread producer_;
    std::unique_ptr<irmel::ChannelCommsTestRep> retire_on_detach_;
    bool partial_{};
};

/* IRMEL-ADA-020 isolated application-buffer fixture. Existing acquisition
 * registration behavior is unchanged outside this explicit scenario prefix. */
bool application_registration(const std::string& scenario)
{ return scenario.starts_with("registration020-") || scenario.starts_with("checkout021-"); }
using CheckoutDelivery = std::function<void(unsigned, bool)>;
// External C fixture hook targets the last installed channel. Provider calls
// use their own attachment, even if a previous request retires concurrently.
std::atomic<std::weak_ptr<CheckoutDelivery>> checkout_delivery;
void (*checkout_release_hook)(){};
extern "C" __attribute__((visibility("default"))) void mock_checkout_deliver(unsigned count, int null_buffer)
{
    auto delivery = checkout_delivery.load().lock();
    if (!delivery) std::abort();
    (*delivery)(count, null_buffer != 0);
}
extern "C" __attribute__((visibility("default"))) void mock_checkout_release_hook(void (*hook)())
{ checkout_release_hook = hook; }
MockHook registration_reentry{};
std::shared_ptr<irmel::Buffer> application_retained;
extern "C" __attribute__((visibility("default"))) void mock_registration_reentry(void (*hook)())
{ registration_reentry = hook; }
extern "C" __attribute__((visibility("default"))) void mock_registration_drop_retained()
{ application_retained.reset(); }
class ApplicationRegistration {
    struct Association {
        std::shared_ptr<irmel::Buffer> retained;
        std::weak_ptr<irmel::Buffer> original;
        void *address;
    };
    std::map<irmel::Buffer *, Association> registrations_;
    bool register_failed_{}, unregister_failed_{};
public:
    std::shared_ptr<irmel::Buffer> original() const
    { return registrations_.size() == 1 ? registrations_.begin()->second.retained : nullptr; }
    Return call(const std::string& scenario, std::shared_ptr<irmel::Buffer> buffer, bool removing,
                CommonCommsRoutes *routes = nullptr)
    {
        record(removing ? "application_unregister_entered" : "application_register_entered");
        const auto expected_size = scenario.starts_with("registration020-pixel-bounds-") ? 32 :
            scenario == "registration020-pixel-binary32" || scenario == "registration020-pixel-big" ? 49 : 16;
        if (!buffer || buffer->getSize() != expected_size || buffer->getContext() != -20)
            throw std::runtime_error("application Buffer descriptor changed");
        auto entry = registrations_.find(buffer.get());
        if (removing) {
            if (entry == registrations_.end() || entry->second.original.lock() != buffer ||
                buffer->getBufferAddress() != entry->second.address)
                throw std::runtime_error("application Buffer identity/storage changed");
            record("application_identity_verified");
        } else {
            if (entry != registrations_.end()) throw std::runtime_error("duplicate reached provider");
            entry = registrations_.emplace(buffer.get(),
                Association{buffer, buffer, buffer->getBufferAddress()}).first;
        }
        auto hook = registration_reentry.exchange(nullptr);
        if (hook) hook();
        if (scenario == "registration020-ada") {
            const irmel::ChannelCommsTestRep report{20U, removing ? 2U : 1U};
            if (!routes) std::abort();
            routes->broadcast(report);
            record("application_metadata_reentry_returned");
        }
        record(removing ? "application_unregister_returning" : "application_register_returning");
        bool& failed = removing ? unregister_failed_ : register_failed_;
        const std::string prefix = removing ? "registration020-unregister-" : "registration020-register-";
        if (!failed && scenario.starts_with(prefix)) {
            failed = true;
            const auto mode = scenario.substr(prefix.size());
            if (mode == "fail-no-retain") { entry->second.retained.reset(); return Return::Fail; }
            if (mode == "throw") throw std::runtime_error("application registration exception");
            if (mode == "bad-pointer") return Return::BadPointer;
            if (mode == "fail" || mode == "retained" || mode == "fail-metadata" ||
                mode == "fail-track-metadata") return Return::Fail;
            if (mode == "unsupported") return Return::NotSupported;
            if (mode == "unimplemented") return Return::NotImplemented;
            if (mode == "unknown") return static_cast<Return>(77U);
        }
        if (removing) {
            if (scenario == "registration020-retain-unregistered" ||
                scenario == "registration020-scheduling-ada-reconcile" ||
                scenario == "registration020-instrumentation-ada-reconcile" ||
                scenario == "registration020-track-ada-reconcile")
                application_retained = entry->second.retained;
            registrations_.erase(entry);
        }
        return Return::Success;
    }
};

/* A real delivered checkout wrapper owns the original application Buffer.
 * Queries are forbidden: control-only callbacks have no acquisition layout. */
class ApplicationCheckout final : public irmel::Buffer {
    std::shared_ptr<irmel::Buffer> original_;
    Return release_result_;
    bool released_{}, throws_{};
    unsigned identity_{};
public:
    ApplicationCheckout(std::shared_ptr<irmel::Buffer> original, Return release_result = Return::Success,
                        bool throws = false, unsigned identity = 0)
        : original_{std::move(original)}, release_result_{release_result}, throws_{throws}, identity_{identity} {}
    ~ApplicationCheckout() override
    {
        if (identity_ && !released_) std::abort();
        record("application_checkout_destroyed");
        record(("checkout_destroyed_" + std::to_string(identity_)).c_str());
    }
    Return init(void *, std::size_t, std::int64_t) override { std::abort(); }
    void *getBufferAddress() const override { std::abort(); }
    void *getImageAddress() const override { std::abort(); }
    std::int64_t getSize() const override { std::abort(); }
    std::int64_t getContext() const override { std::abort(); }
    Return getFlags(std::vector<irmel::BufferFlag>&) const override { std::abort(); }
    void addFlag(irmel::BufferFlag) override { std::abort(); }
    void setFlags(const std::vector<irmel::BufferFlag>&) override { std::abort(); }
    Return release() override
    {
        if (released_) std::abort();
        released_ = true;
        record("application_checkout_released");
        record(("checkout_released_" + std::to_string(identity_)).c_str());
        auto hook = std::exchange(checkout_release_hook, nullptr);
        if (hook) hook();
        if (throws_ && original_) throw std::runtime_error("application checkout release exception");
        return original_ ? release_result_ : Return::Success;
    }
};

// Different object and control block from the registered Buffer. A checkout
// pins its original, but storage identity (not pointer equality) admits pixels.
class PixelCheckout final : public irmel::Buffer {
    std::shared_ptr<irmel::Buffer> original_;
    std::string mode_;
    void *stale_address_;
    bool released_{};
public:
    PixelCheckout(std::shared_ptr<irmel::Buffer> original, std::string mode, void *stale = nullptr)
        : original_{std::move(original)}, mode_{std::move(mode)}, stale_address_{stale} {}
    ~PixelCheckout() override { if (!released_) std::abort(); }
    Return init(void *, std::size_t, std::int64_t) override { std::abort(); }
    void *getBufferAddress() const override
    {
        auto *base = static_cast<std::uint8_t *>(stale_address_ ? stale_address_ : original_->getBufferAddress());
        if (mode_.starts_with("bounds-")) record("bounds_get_buffer_address");
        return mode_ == "bad-base" || mode_ == "bounds-bad-base" ? base + 1 : base;
    }
    void *getImageAddress() const override
    {
        if (mode_ == "inflight") {
            std::unique_lock lock{callback_barrier->mutex};
            callback_barrier->callback_inside = true;
            callback_barrier->ready.notify_all();
            callback_barrier->ready.wait(lock, [] { return callback_barrier->disable_called; });
        }
        auto *base = static_cast<std::uint8_t *>(stale_address_ ? stale_address_ : original_->getBufferAddress());
        if (mode_.starts_with("bounds-")) {
            record("bounds_get_image_address");
            if (mode_ == "bounds-equal") return base;
            // One past the real 32-byte allocation is representable, but not readable.
            return base + (mode_ == "bounds-offset" ? 32 : 5);
        }
        if (mode_ == "exact") return base;
        if (mode_ == "binary32" || mode_ == "truncated32") return base + 1;
        return mode_ == "null" ? nullptr : base + (mode_ == "span" ? 5 : 4);
    }
    std::int64_t getSize() const override
    {
        if (mode_.starts_with("bounds-")) {
            record("bounds_get_size");
            if (mode_ == "bounds-equal") return original_->getSize();
            if (mode_ == "bounds-capacity") return original_->getSize() + 1;
            if (mode_ == "bounds-zero-capacity") return 0;
            if (mode_ == "bounds-short") return 16;
            return 17;
        }
        if (mode_ == "negative") return -1;
        if (mode_ == "short") return 15;
        if (mode_ == "truncated32") return 48;
        return original_->getSize() + (mode_ == "oversize" ? 1 : 0);
    }
    std::int64_t getContext() const override { std::abort(); }
    Return getFlags(std::vector<irmel::BufferFlag>&) const override { std::abort(); }
    void addFlag(irmel::BufferFlag) override { std::abort(); }
    void setFlags(const std::vector<irmel::BufferFlag>&) override { std::abort(); }
    Return release() override
    {
        if (std::exchange(released_, true)) std::abort();
        record("pixel_released");
        if (auto hook = std::exchange(checkout_release_hook, nullptr)) hook();
        if (mode_ == "release-throw" || mode_ == "bounds-release-throw")
            throw std::runtime_error("pixel release");
        return mode_ == "release-fail" || mode_ == "bounds-release-fail" ? Return::Fail : Return::Success;
    }
};

irmel::CandidateObjectMessage rich_candidate_object_message();
irmel::CandidateObjectPreProcMessage rich_candidate_preproc_message();
std::vector<irmel::HotRegion> hot_region_domain();
using ImagePreProcCallback =
    std::function<void(irmel::Channel&, const irmel::CandidateObjectPreProcMessage*)>;
using ImageCandidateCallback =
    std::function<void(irmel::Channel&, const irmel::CandidateObjectMessage*)>;

// Only the single-channel race fixtures use this hook. They keep the graph
// or Session alive until the caller has returned into the test executable.
std::function<void()> emit_image_candidate;
std::function<void()> emit_image_preproc;
extern "C" __attribute__((visibility("default"))) void mock_emit_image_preproc()
{
    auto emit = emit_image_preproc;
    emit();
}
extern "C" __attribute__((visibility("default"))) void mock_emit_image_candidate()
{
    auto emit = emit_image_candidate;
    emit();
}

using LosCallback = std::function<void(irmel::Channel&, const irmel::LOS3D_KinematicsType*)>;
std::function<void()> emit_los3d;
extern "C" __attribute__((visibility("default"))) void mock_emit_los3d()
{
    auto emit = emit_los3d;
    emit();
}

struct MockLos3d {
    LosCallback callback;
    bool routed{};
    unsigned restarts{};
    ~MockLos3d() { if (routed) emit_los3d = {}; }

    void publish(irmel::Channel& channel, unsigned frame) const
    {
        irmel::LOS3D_KinematicsType message{
            {1.0000000000000002, -2.5, 3.25, -4.75}, {5, -6, 7, -8, 9, -10},
            static_cast<irmel::ReferenceFrame>(frame), {15, -16, 17.125},
            std::chrono::nanoseconds{-9007199254740993LL}};
        message.setAzElAnglePair({11, -12});
        message.setAzElUncertainty({13, -14});
        callback(channel, &message);
    }

    void enabled(irmel::Channel& channel, const std::string& scenario)
    {
        if (callback && scenario == "registration020-los45-buffer") publish(channel, ++restarts);
    }

    Return install(irmel::Channel& channel, const std::string& scenario, const LosCallback& cb)
    {
        if (callback || scenario.ends_with("los45-absent")) std::abort();
        callback = cb;
        publish(channel, 0);
        if (scenario.ends_with("los45-unsupported")) return Return::NotSupported;
        if (scenario.ends_with("los45-fail")) return Return::Fail;
        if (scenario.ends_with("los45-unknown")) return static_cast<Return>(77U);
        if (scenario.ends_with("los45-throw")) throw std::runtime_error("LOS3D registration");
        if (scenario.ends_with("los45-reentry")) {
            auto hook = registration_reentry.exchange(nullptr);
            if (!hook) std::abort();
            hook();
            publish(channel, 1);
        } else if (scenario.ends_with("los45-drain") || scenario.ends_with("los45-refusal") ||
                   scenario.ends_with("los45-copy")) {
            routed = true;
            emit_los3d = [&channel, deliver = cb] {
                irmel::LOS3D_KinematicsType message;
                message.setReferenceFrame(irmel::ReferenceFrame::NED);
                deliver(channel, &message);
            };
        } else {
            publish(channel, 1);
            publish(channel, 2);
            publish(channel, 0);
            callback(channel, nullptr);
            publish(channel, UINT32_MAX);
        }
        return Return::Success;
    }
};

void advertise_los3d(irmel::ChannelCapability& capability, const std::string& scenario)
{
    if ((scenario.find("los45-") != std::string::npos && !scenario.ends_with("absent")) ||
        scenario == "registration020-acquisition-pixel-cycles" ||
        scenario == "registration020-acquisition-u12-pixel-cycles") {
        auto types = capability.getChannelMetadataCapabilities();
        types.insert(irmel::ChannelMetadataCapabilityType::LOS3DKinematicsType);
        capability.setChannelMetadataCapabilities(types);
    }
}

class MockImageChannel final : public irmel::ImageChannel, public MockRouteOwner {
    mel::UCI_ID channel_id_;
    MockLos3d los3d_;
    ImageCandidateCallback candidate_;
    ImagePreProcCallback preproc_;
ApplicationRegistration application_registration_;
    std::shared_ptr<CheckoutDelivery> checkout_delivery_;
    bool acquisition_test() const { return scenario_.starts_with("registration020-acquisition-"); }
    bool unpacked() const { return scenario_.starts_with("registration020-acquisition-u1"); }
    bool binary32() const { return scenario_.starts_with("registration020-acquisition-f32"); }
    std::string mode() const
    {
        return scenario_.substr(sizeof("registration020-acquisition-") - 1 + (unpacked() || binary32() ? 4 : 0));
    }
    std::vector<std::shared_ptr<irmel::Buffer>> applications_;
    std::map<irmel::Buffer *, std::weak_ptr<PixelCheckout>> busy_;
    unsigned cycle_{};
    void *stale_address_{};
    void deliver(const std::shared_ptr<irmel::Buffer>& original, unsigned id, const std::string& fault)
    {
        if (!busy_[original.get()].expired()) return; // still queued or leased
        auto *bytes = static_cast<std::uint8_t *>(original->getBufferAddress());
        const auto offset = binary32() ? 1U : mode() == "pixel-exact" || fault == "bounds-equal" ? 0U :
            fault.starts_with("bounds-") ? 5U : 4U;
        if (binary32()) {
            if (original->getSize() < 49) std::abort();
            constexpr std::uint32_t words[] = {0x3fc00000, 0xc0100000, 0, 0x80000000,
                1, 0x807fffff, 0x7f7fffff, 0xff7fffff, 0x7f800000, 0xff800000,
                0x7fc12345, 0xffc54321};
            for (unsigned i = 0; i < 48; ++i) {
                const auto shift = 8 * (mode() == "pixel-big" ? 3 - i % 4 : i % 4);
                bytes[offset + i] = static_cast<std::uint8_t>(words[i / 4] >> shift);
            }
        } else {
            if (original->getSize() < offset + 12U) std::abort();
            for (unsigned i = 0; i < 12; ++i) bytes[offset + i] = static_cast<std::uint8_t>(id + i);
        }
        // A stale descriptor reports a removed address without touching its bytes.
        const auto checkout_mode = binary32() ? (fault == "short" ? "truncated32" : "binary32") :
            offset || fault == "bounds-equal" ? fault : "exact";
        auto checkout = std::make_shared<PixelCheckout>(original, checkout_mode,
            std::exchange(stale_address_, nullptr));
        busy_[original.get()] = checkout;
        auto width = unpacked() ? 3U : 4U, height = unpacked() ? 2U : 3U;
        auto bpp = binary32() ? 32U : unpacked() ? 16U : 8U;
        if (fault == "integer") bpp = 16;
        if (fault == "packed") bpp = 12;
        if (fault == "float") bpp = 32;
        if (fault == "octet") bpp = 8;
        if (fault == "zero" || fault == "bounds-dimensions") width = 0;
        if (fault == "overflow") width = height = UINT32_MAX;
        if (mode() == "pixel-subframe" || fault == "bounds-subframe") width = 2;
        irmel::FrameHeader header{std::chrono::nanoseconds{1}, std::chrono::nanoseconds{2},
            width, height, bpp, fault == "bands" ? 2U : 1U, 0.25, 0.125, {},
            fault == "rgb" ? irmel::PixelFormat::RGB : irmel::PixelFormat::Mono, id, 2U, 4U,
            irmel::ImageType::Staring, irmel::ImageFlip::Horizontal, {}, 0.5, -0.25, 7U, 9U, {}, {}, 3U};
        record("pixel_delivered");
        listener_->onImage(*this, header, std::move(checkout));
    }
public:
    bool delivered_cycle() const { return cycle_ != 0; }
    MockImageChannel(std::string scenario, std::shared_ptr<irmel::ImageListener> listener,
                     mel::UCI_ID channel_id = {})
        : channel_id_{std::move(channel_id)}, scenario_{std::move(scenario)}, listener_{std::move(listener)},
          barrier_{callback_barrier}
    {
        if (scenario_.starts_with("checkout021-")) {
            auto release_result = Return::Success;
            if (scenario_ == "checkout021-fail" || scenario_ == "checkout021-drain-provider-fail")
                release_result = Return::Fail;
            else if (scenario_ == "checkout021-not-supported" || scenario_ == "checkout021-result-refusal")
                release_result = Return::NotSupported;
            else if (scenario_ == "checkout021-result-unknown")
                release_result = static_cast<Return>(UINT32_MAX);
            checkout_delivery_ = std::make_shared<CheckoutDelivery>([this, release_result](unsigned count, bool null_buffer) {
                for (unsigned i = 0; i < count; ++i) {
                    irmel::FrameHeader header; // deliberately unconfigured; never inspected
                    std::shared_ptr<irmel::Buffer> checkout;
                    if (!null_buffer) checkout = std::make_shared<ApplicationCheckout>(
                        application_registration_.original(), release_result,
                        scenario_ == "checkout021-throw" || scenario_ == "checkout021-result-throw",
                        ++checkout_identity_);
                    record("application_checkout_delivered");
                    listener_->onImage(*this, header, std::move(checkout));
                    record("application_checkout_returned");
                }
            });
            checkout_delivery.store(checkout_delivery_);
        }
        std::lock_guard lock{active_pool_mutex};
        active_pool = pool_;
    }
    ~MockImageChannel() override
    {
        if (los3d_.callback) los3d_.publish(*this, 1); // also after partial registration
        if (scenario_ == "checkout021-destruction-reentry") (*checkout_delivery_)(1U, false);
        stopping_ = true;
        if (scenario_.rfind("image-control-", 0U) == 0U && navigation_response_callback_) {
            /* Public metadata/channel owners may already be closed. Channel
             * destruction is the boundary, not disable or observer Close. */
            auto bad = rich_bad_pixels(); bad_pixel_callback_(*this, &bad);
            auto los = rich_line_of_sight_report(); line_of_sight_report_callback_(*this, &los);
            auto euler = rich_line_of_sight_euler(); line_of_sight_euler_callback_(*this, &euler);
            auto nav = rich_navigation_response(); navigation_response_callback_(*this, &nav);
            record("control_shutdown_callbacks_returned");
        }
        nuc_.finish(*this, scenario_);
        camera_.finish(*this, scenario_);
        odm_.finish(*this, scenario_);
        los_quaternion_.finish(*this, scenario_);
        if (preproc_) {
            preproc_(*this, nullptr);
            if (scenario_ == "candidate43-race" || scenario_ == "candidate43-detach-fail")
                emit_image_preproc = {};
        }
        if (candidate_) {
            candidate_(*this, nullptr); // retained even after refusal/exception
            if (scenario_ == "candidate43-race" || scenario_ == "candidate43-detach-fail")
                emit_image_candidate = {};
        }
        if (scenario_ == "image-metadata-navigation-register-fail" ||
            scenario_ == "image-metadata-navigation-register-throw") {
            if (!bad_pixel_callback_) std::abort();
            record("retained_callback_invoked");
            auto value = rich_bad_pixels();
            bad_pixel_callback_(*this, &value);
            record("retained_callback_returned");
        }
        if (scenario_ == "image-metadata-nonquiescing") {
            const char *base = std::getenv("AMS_MEL_TEST_IMAGE_METADATA_CALLBACK_BARRIER");
            if (!base) std::abort();
            create_file(std::string{base} + ".release");
        }
        {
            std::lock_guard lock{barrier_->mutex};
            barrier_->disable_called = true;
            barrier_->ready.notify_all();
        }
        {
            std::lock_guard lock{mutex_};
            release_ = true;
        }
        ready_.notify_all();
        pool_->ready.notify_all();
        if (producer_.joinable()) producer_.join();
        if (metadata_producer_.joinable()) metadata_producer_.join();
        if (navigation_producer_.joinable()) navigation_producer_.join();
        record("callbacks_quiesced_by_channel_destruction");
        /* Pinned Squall's ~SquallImageChannel stops accepting releases here;
         * mirroring that is what makes "release after channel destruction
         * fails" a reproducible mock behavior rather than an assumption. */
        {
            std::lock_guard lock{pool_->mutex};
            pool_->accepting_releases = false;
            /* Drop the pool's Buffer references here so channel destruction
             * remains the point at which provider-side buffer ownership ends,
             * exactly as before Task 030B. */
            pool_->available.clear();
            pool_->ready.notify_all();
        }
        buffers_.clear();
        ++image_channels_destroyed;
        record("channel_destroyed");
    }
    mel::RequestFor<Return> sendKeepAliveRep() override
    {
        if (scenario_.starts_with("checkout021-")) (*checkout_delivery_)(1U, false);
        c2_send_boundary(1);
        record("keepalive_sent");
        if (scenario_ == "keepalive-send-throw") throw std::runtime_error("mock keepalive send exception");
        if (scenario_ == "completion-scale" || scenario_ == "common-meta-disable019-pending" || scenario_ == "common-meta-disable019-ada") return held_request(std::make_shared<Return>(Return::Success), 1);
        std::promise<mel::ErrorOr<std::shared_ptr<Return>>> promise;
        auto future = promise.get_future();
        promise.set_value(mel::ErrorOr<std::shared_ptr<Return>>{std::make_shared<Return>(Return::Success)});
        return future;
    }
    mel::RequestFor<irmel::ChannelCommsTestRep> send(irmel::ChannelCommsTestReq request) override
    {
        if (common_metadata_scenario(scenario_)) return common_comms_.send(scenario_, *this, request);
        c2_send_boundary(2);
        record("comms_sent");
        if (scenario_ == "comms-send-throw") throw std::runtime_error("mock comms send exception");
        if ((scenario_ == "comms-high" || scenario_ == "comms-high-held") &&
            (request.getCommandID() != 0x80000001U ||
            request.getChannelID() != 0xf0000002U || request.getRequestID() != 0xe0000003U))
            throw std::runtime_error("CommsTest request conversion mismatch");
        auto result = std::make_shared<irmel::ChannelCommsTestRep>(request.getCommandID(), request.getRequestID());
        if (scenario_ == "completion-scale" || scenario_ == "comms-high-held")
            return held_request(std::move(result), 2);
        std::promise<mel::ErrorOr<std::shared_ptr<irmel::ChannelCommsTestRep>>> promise;
        auto future = promise.get_future();
        promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::ChannelCommsTestRep>>{std::move(result)});
        return future;
    }
    mel::RequestFor<irmel::CameraCommandResp> send(irmel::CameraCommand command) override
    { return camera_.send(scenario_, 7U, *this, command); }
    mel::RequestFor<irmel::NavigationReportResp> send(mel::NavigationReport report) override
    {
        c2_send_boundary(3);
        record("navigation_sent");
        if (scenario_ == "navigation-fidelity" && !navigation_report_matches(report))
            throw std::runtime_error("NavigationReport conversion mismatch");
        if (scenario_ == "navigation-send-throw") throw std::runtime_error("mock navigation send exception");
        std::promise<mel::ErrorOr<std::shared_ptr<irmel::NavigationReportResp>>> promise;
        auto future = promise.get_future();
        if (scenario_ == "completion-scale")
            return held_request(std::make_shared<irmel::NavigationReportResp>(rich_navigation_response()), 3);
        if (scenario_ == "image-control-pending" || scenario_ == "image-detach056g-request-refuse")
            return held_request(std::make_shared<irmel::NavigationReportResp>(rich_navigation_response()), 3);
        if (scenario_.rfind("image-control-", 0U) == 0U) {
            if (navigation_response_callback_) {
                auto response = rich_navigation_response();
                navigation_response_callback_(*this, &response);
                record("control_navigation_callback_returned");
            }
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::NavigationReportResp>>{
                mel::Error{mel::ErrorCode::InvalidState, "no navigation hardware"}});
        } else if (scenario_ == "navigation-reject") {
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::NavigationReportResp>>{
                mel::Error{mel::ErrorCode::InvalidParameters, "invalid navigation report"}});
        } else if (scenario_ == "navigation-reject-long") {
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::NavigationReportResp>>{
                mel::Error{mel::ErrorCode::InvalidParameters, long_rejection_description()}});
        } else if (scenario_ == "navigation-null-result") {
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::NavigationReportResp>>{
                std::shared_ptr<irmel::NavigationReportResp>{}});
        } else if (scenario_ == "navigation-future-throw") {
            promise.set_exception(std::make_exception_ptr(
                std::runtime_error{"mock navigation future exception"}));
        } else if (scenario_ == "navigation-sync" || scenario_ == "navigation-sync-two") {
            auto value = rich_navigation_response();
            if (navigation_response_callback_) navigation_response_callback_(*this, &value);
            record("navigation_completed");
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::NavigationReportResp>>{
                std::make_shared<irmel::NavigationReportResp>(value)});
        } else if ((scenario_ == "navigation-hold" ||
                    scenario_ == "late-callback-close" ||
                    scenario_ == "image-detach056g-both" ||
                    scenario_ == "navigation-hold-detach-fail") &&
                   !navigation_producer_.joinable()) {
            /* Deterministic barrier-driven request. The request stays pending
               until the test explicitly releases it, so logical-stop behavior
               is observable while physical teardown is still deferred. If a
               NavigationReportResp metadata callback is registered it is
               invoked after the release barrier, i.e. after the test has
               performed a logical Stop, proving post-Stop provider callbacks
               remain safe but cannot enqueue. */
            navigation_producer_.start([this, promise = std::move(promise)]() mutable {
                const char *base = std::getenv("AMS_MEL_TEST_IMAGE_NAVIGATION_HOLD_BARRIER");
                if (!base) std::abort();
                const std::string prefix{base};
                wait_for_file(prefix + ".release");
                if (navigation_response_callback_) {
                    record("post_stop_metadata_callback_entered");
                    auto value = rich_navigation_response();
                    navigation_response_callback_(*this, &value);
                    record("post_stop_metadata_callback_returned");
                }
                create_file(prefix + ".callback-done");
                wait_for_file(prefix + ".complete");
                record("navigation_completed");
                promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::NavigationReportResp>>{
                    std::make_shared<irmel::NavigationReportResp>(rich_navigation_response())});
            });
        } else if ((scenario_ == "navigation-delayed" || scenario_ == "navigation-lifetime" ||
                    scenario_ == "navigation-pending-close") && !navigation_producer_.joinable()) {
            navigation_producer_.start(MOCK_NAVIGATION_PRODUCER, [this, promise = std::move(promise)]() mutable {
                std::unique_lock lock{mutex_};
                (void)ready_.wait_for(lock, std::chrono::milliseconds{40},
                                      [this] { return release_; });
                lock.unlock();
                record("navigation_completed");
                promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::NavigationReportResp>>{
                    std::make_shared<irmel::NavigationReportResp>(rich_navigation_response())});
            });
        } else {
            record("navigation_completed");
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::NavigationReportResp>>{
                std::make_shared<irmel::NavigationReportResp>(rich_navigation_response())});
        }
        return future;
    }
    Return registerBuffer(std::shared_ptr<irmel::Buffer> buffer) override
    {
        if (acquisition_test()) {
            if (buffer->getContext() >= 0) {
                if (!buffers_.empty()) std::abort(); // exactly one internal in these fixtures
                buffers_.push_back(buffer);
                record("internal_registered");
                return Return::Success;
            }
            const auto result = application_registration_.call("registration020-" + mode(), buffer, false);
            if (result == Return::Success) applications_.push_back(buffer);
            if (mode() == "callback") {
                irmel::FrameHeader header{};
                listener_->onImage(*this, header, std::make_shared<ApplicationCheckout>(buffer));
            }
            return result;
        }
        if (application_registration(scenario_)) {
            const auto result = application_registration_.call(scenario_, buffer, false, routes.get());
            if (scenario_ == "registration020-callback" || scenario_ == "registration020-callback-fail") {
                irmel::FrameHeader header;
                listener_->onImage(*this, header,
                    std::make_shared<ApplicationCheckout>(buffer,
                        scenario_ == "registration020-callback-fail" ? Return::Fail : Return::Success));
                record("application_checkout_returned");
            }
            return result;
        }
        record("buffer_registered");
        if (scenario_ == "register-fail") return Return::Fail;
        /* Squall-shaped: every registered buffer starts in the available
         * pool, and a buffer handed to the listener leaves the pool until it
         * is released. */
        if (auto mock = std::dynamic_pointer_cast<MockBuffer>(buffer)) {
            mock->attach_pool(pool_, buffer);
            /* CORRECTIVE: let this buffer's own release drive exactly one new
             * callback generation from inside itself, for the
             * "handoff-reuse-inside" window. Raw `this` is safe because the
             * hook only ever runs from a release performed while the channel
             * is alive, and the channel joins its producer before destruction. */
            if (scenario_ == "handoff-reuse-inside" ||
                scenario_ == "handoff-ada-reuse" ||
                scenario_ == "handoff-reentry-chain")
                mock->set_reentrant_producer([this] { (void)drive_one_callback(); });
        }
        {
            std::lock_guard lock{pool_->mutex};
            pool_->available.push_back(buffer);
        }
        buffers_.push_back(std::move(buffer)); return Return::Success;
    }
    Return unregisterBuffer(std::shared_ptr<irmel::Buffer> buffer) override
    {
        if (acquisition_test()) {
            const auto result = application_registration_.call("registration020-" + mode(), buffer, true);
            if (result == Return::Success) {
                std::erase(applications_, buffer);
                if (mode() == "pixel-stale") stale_address_ = buffer->getBufferAddress();
            }
            return result;
        }
        if (application_registration(scenario_)) {
            const auto result = application_registration_.call(scenario_, buffer, true, routes.get());
            if (scenario_ == "registration020-unregister-callback") {
                irmel::FrameHeader header;
                listener_->onImage(*this, header, std::make_shared<ApplicationCheckout>(buffer));
                record("application_checkout_returned");
            }
            return result;
        }
        if (producer_.joinable()) std::abort();
        record("buffer_unregistered");
        const auto it = std::find(buffers_.begin(), buffers_.end(), buffer);
        if (it == buffers_.end()) return Return::BadPointer;
        buffers_.erase(it); return Return::Success;
    }
    Return enable() override
    {
        record("channel_enabled");
        if (channel_lifecycle_fixture(scenario_)) return lifecycle_enable(scenario_);
        los3d_.enabled(*this, scenario_);
        standalone_enable_hook();
        if (acquisition_test()) {
            if (preproc_) {
                auto message = rich_candidate_preproc_message();
                preproc_(*this, &message);
            }
            if (candidate_) {
                auto message = rich_candidate_object_message();
                candidate_(*this, &message);
            }
            if (mode() == "enable-failed") return Return::Fail;
            if (acquisition_enabled_ || buffers_.size() != 1U) std::abort();
            acquisition_enabled_ = true;
            // Failure after taking ownership still requires exactly one Disable.
            if (mode() == "partial-enable") return Return::Fail;
            ++cycle_;
            if (mode() == "pixel-inflight") {
                // The wrong-attachment fixture has already destroyed its own
                // channel and signalled the shared test barrier. Re-arm here.
                std::lock_guard arm{barrier_->mutex};
                barrier_->disable_called = false;
                barrier_->callback_inside = false;
                barrier_->callback_returned = false;
                producer_.start([this] {
                    deliver(applications_.front(), 33, "inflight");
                    std::lock_guard lock{barrier_->mutex};
                    barrier_->callback_returned = true;
                    barrier_->ready.notify_all();
                });
            } else if (mode().starts_with("pixel-")) {
                unsigned id = cycle_ * 32;
                for (const auto& app : applications_) deliver(app, ++id, mode().substr(6));
                const auto selected = mode();
                deliver(buffers_.front(), cycle_ * 32,
                    binary32() || selected.starts_with("pixel-bounds-release-") ? selected.substr(6) :
                    selected.starts_with("pixel-bounds-") ? "bounds-equal" : "");
                if (bad_pixel_callback_) {
                    auto value = rich_bad_pixels();
                    bad_pixel_callback_(*this, &value);
                }
            }
            return Return::Success;
        }
        if (scenario_.starts_with("image-disable041-")) {
            if (acquisition_enabled_ || buffers_.size() != 3U) std::abort();
            acquisition_enabled_ = true;
            if (scenario_ == "image-disable041-inflight" && !producer_.joinable()) {
                producer_.start([this] {
                    if (!drive_one_callback()) std::abort();
                    std::lock_guard lock{barrier_->mutex};
                    barrier_->callback_returned = true;
                    barrier_->ready.notify_all();
                });
            } else if (!drive_one_callback()) std::abort();
            if (bad_pixel_callback_) {
                auto value = rich_bad_pixels();
                bad_pixel_callback_(*this, &value);
            }
            return Return::Success;
        }
        if (scenario_ == "image-metadata-selective-bad-only") {
            if (!drive_one_callback()) std::abort();
            return Return::Success;
        }
        if (scenario_ == "checkout021-enable-callback") (*checkout_delivery_)(1U, false);
        if (application_registration(scenario_) || common_metadata_scenario(scenario_)) return Return::Success;
        if (scenario_ == "image-control-unexpected" ||
            scenario_ == "image-control-release-fail" ||
            scenario_ == "image-control-release-throw") {
            auto buffer = std::make_shared<ControlUnexpectedBuffer>([this] {
                auto nested = std::make_shared<ControlUnexpectedBuffer>(nullptr);
                irmel::FrameHeader header;
                listener_->onImage(*this, header, nested);
                record("control_reentry_returned");
            }, scenario_ == "image-control-release-fail",
               scenario_ == "image-control-release-throw");
            irmel::FrameHeader header;
            listener_->onImage(*this, header, buffer);
            record("control_unexpected_returned");
        }
        if (scenario_ == "enable-fail") return Return::Fail;
        stopping_ = false;
        if (scenario_.starts_with("release053-frame-") || scenario_ == "image-detach056g-both") {
            // Deliver a fixed batch on the enabling thread. Retention tests
            // must not strand a test-producer thread on intentional failure.
            const unsigned count = scenario_ == "release053-frame-deferred" ? 2U : 1U;
            for (unsigned i = 0; i < count; ++i)
                if (!drive_one_callback()) std::abort();
            return Return::Success;
        }
        if (scenario_ == "release-throw") producer_.start(MOCK_IMAGE_PRODUCER, [this] { produce(); });
        else producer_.start([this] { produce(); });
        if (scenario_ == "callback-close-obligation" &&
            std::getenv("AMS_MEL_TEST_PROVIDER_RELEASE_BARRIER") != nullptr) {
            std::lock_guard lock{pool_->mutex};
            ++pool_->requested;
            pool_->ready.notify_all();
        }
        if (scenario_ == "nonquiescing-disable" ||
            scenario_ == "release-fail-blocked") {
            std::unique_lock lock{barrier_->mutex};
            barrier_->ready.wait(lock, [this] { return barrier_->callback_inside; });
        }
        return Return::Success;
    }
    Return disable() override
    {
        if (channel_lifecycle_fixture(scenario_)) {
            record("channel_disabled");
            return Return::Success;
        }
        if (acquisition_test()) {
            if (!std::exchange(acquisition_enabled_, false)) std::abort();
            record("channel_disabled");
            if (auto hook = disable_reentry.exchange(nullptr)) hook();
            return mode() == "disable-failed" ? Return::Fail : Return::Success;
        }
        if (scenario_.starts_with("image-disable041-")) {
            if (!acquisition_enabled_) std::abort();
            record("channel_disabled");
            // Exercise a real listener callback (and release) on the provider stack.
            if (!drive_one_callback()) std::abort();
            auto hook = disable_reentry.exchange(nullptr);
            if (hook) hook();
            record("image_disable_returning");
            if (scenario_ == "image-disable041-fail") return Return::Fail;
            if (scenario_ == "image-disable041-refuse") return Return::NotSupported;
            if (scenario_ == "image-disable041-unknown") return static_cast<Return>(77U);
            if (scenario_ == "image-disable041-throw") throw std::runtime_error("mock Image Disable exception");
            acquisition_enabled_ = false;
            return Return::Success;
        }
        if (scenario_ == "checkout021-disable-reentry") (*checkout_delivery_)(1U, false);
        if (application_registration(scenario_)) return Return::Success;
        if (standalone_disable_scenario(scenario_)) {
            record("channel_disabled");
            return standalone_disable(scenario_, 1U, *routes);
        }
        if (scenario_ == "common-meta-disable-fail") return Return::Fail;
        if (!producer_.joinable()) return Return::Success;
        record("channel_disabled"); stopping_ = true;
        pool_->ready.notify_all();
        if (scenario_ == "nonquiescing-disable" ||
            scenario_ == "release-fail-blocked") {
            std::unique_lock lock{barrier_->mutex};
            barrier_->ready.wait(lock, [this] { return barrier_->callback_inside; });
            barrier_->disable_called = true;
            barrier_->ready.notify_all();
            record("disable_returned_with_callback_active");
            return Return::Success;
        }
        if (scenario_ == "disable-fail") return Return::Fail;
        producer_.join();
        record("callbacks_quiesced"); return Return::Success;
    }
    irmel::ChannelCapability getCapabilities() const override
    {
        if (scenario_ == "candidate43-control") {
            auto value = control_image_capability();
            value.setChannelMetadataCapabilities({irmel::ChannelMetadataCapabilityType::CandidateObjectMessage,
                                                  irmel::ChannelMetadataCapabilityType::CandidateObjectPreProcMessage});
            return value;
        }
        if ((application_registration(scenario_) && !acquisition_test()) || standalone_disable_scenario(scenario_) || scenario_ == "common-meta-zero" || scenario_.rfind("image-control-", 0U) == 0U) {
            auto control = control_image_capability();
            advertise_los3d(control, scenario_);
            return control;
        }
        if (scenario_ == "capability-inflight" && capability_calls_++ != 0U) {
            std::unique_lock lock{barrier_->mutex};
            barrier_->capability_called = true;
            barrier_->ready.notify_all();
            barrier_->ready.wait(lock, [this] { return barrier_->callback_returned; });
        }
        if (scenario_ == "capability-throw")
            throw std::runtime_error("mock capability exception");
        if (scenario_ == "image-capability-rich") {
            irmel::ChannelCapability capability;
            capability.setHeight(200U); capability.setWidth(320U); capability.setBitDepth(8U);
            capability.setNumberOfBands(1U); capability.setFormat(irmel::PixelFormat::Mono);
            capability.setChannelTypes({irmel::ChannelType::IRSTImage});
            capability.setChannelMetadataCapabilities(
                {irmel::ChannelMetadataCapabilityType::BadPixelList,
                 irmel::ChannelMetadataCapabilityType::LineOfSightReport,
                 irmel::ChannelMetadataCapabilityType::LineOfSightEuler,
                 irmel::ChannelMetadataCapabilityType::NavigationReportResp});
            return capability;
        }
        irmel::ChannelCapability capability;
        capability.setFormat(scenario_ == "capability-format" ?
                             irmel::PixelFormat::RGB : irmel::PixelFormat::Mono);
        capability.setBitDepth(scenario_ == "capability-depth" ? 16U : 8U);
        capability.setNumberOfBands(scenario_ == "capability-bands" ? 2U : 1U);
        if (channel_lifecycle_fixture(scenario_)) {
            capability.setChannelTypes({irmel::ChannelType::IRSTImage});
            capability.setChanID(channel_id_);
        }
        if (acquisition_test() && mode().starts_with("pixel-bounds-")) {
            capability.setWidth(4);
            capability.setHeight(3);
            capability.setRowPitch(4);
            capability.setImageSize(12);
            capability.setBufferSize(32);
        } else if (binary32()) {
            capability.setChanID(mode() == "pixel-wrong-id" ? metadata_id(9, "other") : channel_id_);
            capability.setBitDepth(32);
            capability.setWidth(4);
            capability.setHeight(3);
            capability.setRowPitch(mode() == "pixel-padded" ? 17 : mode() == "pixel-narrow" ? 15 : 16);
            capability.setImageSize(48);
            capability.setBufferSize(48);
            if (mode() == "pixel-cap-bands") capability.setNumberOfBands(2);
        } else if (unpacked()) {
            capability.setBitDepth(static_cast<std::uint32_t>(std::stoul(
                scenario_.substr(sizeof("registration020-acquisition-u") - 1, 2))));
            capability.setWidth(mode() == "pixel-cap-zero" ? 0 : 3);
            capability.setHeight(2);
            capability.setRowPitch(mode() == "pixel-padded" ? 8 : mode() == "pixel-narrow" ? 5 : 6);
            capability.setImageSize(12);
            capability.setBufferSize(mode() == "pixel-exact" ? 12 : 16);
            if (mode() == "pixel-cap-bands") capability.setNumberOfBands(2);
            if (mode() == "pixel-cap-rgb") capability.setFormat(irmel::PixelFormat::RGB);
        }
        if (scenario_ == "candidate43-race" || scenario_ == "candidate43-detach-fail" ||
            scenario_ == "registration020-acquisition-pixel-cycles" ||
            scenario_ == "registration020-acquisition-u12-pixel-cycles" ||
            (scenario_.starts_with("preproc44-") && scenario_ != "preproc44-absent"))
            capability.setChannelMetadataCapabilities({irmel::ChannelMetadataCapabilityType::CandidateObjectMessage,
                                                       irmel::ChannelMetadataCapabilityType::CandidateObjectPreProcMessage});
        else if (scenario_ == "candidate43-absent")
            capability.setChannelMetadataCapabilities({irmel::ChannelMetadataCapabilityType::CandidateObjectPreProcMessage});
        else if (scenario_.starts_with("candidate43-") || scenario_ == "preproc44-absent")
            capability.setChannelMetadataCapabilities({irmel::ChannelMetadataCapabilityType::CandidateObjectMessage});
        advertise_los3d(capability, scenario_);
        return capability;
    }
    Return registerMetadataCallback(CommonCommsCallback callback) override
    { return common_comms_.install(scenario_, *this, std::move(callback)); }
    Return registerMetadataCallback(
        std::function<void(irmel::Channel&, const irmel::BadPixelList *const)> callback) override
    {
        ++bad_pixel_registration_count_;
        record("bad_pixel_registration_attempted");
        bad_pixel_callback_ = std::move(callback);
        if (scenario_ == "image-metadata-register-blocked") {
            const char *base = std::getenv("AMS_MEL_TEST_IMAGE_METADATA_REGISTER_BARRIER");
            if (!base) std::abort();
            create_file(std::string{base} + ".entered");
            wait_for_file(std::string{base} + ".release");
        }
        if (scenario_ == "image-metadata-register-fail") return Return::Fail;
        if (scenario_ == "image-metadata-register-not-supported") return Return::NotSupported;
        if (scenario_ == "image-metadata-register-throw")
            throw std::runtime_error("BadPixel registration exception");
        if (scenario_ == "image-metadata-selective-empty") {
            std::vector<irmel::BadPixel> empty;
            const irmel::BadPixelList value{0U, 0U, empty};
            bad_pixel_callback_(*this, &value);
            return Return::Success;
        }
        if (scenario_ == "image-metadata-sync" || scenario_ == "image-metadata-rich" ||
            scenario_ == "image-metadata-selective" || scenario_ == "image-metadata-selective-bad-only" ||
            scenario_ == "image-metadata-los-mixed" || scenario_ == "image-metadata-four-mixed") {
            auto value = rich_bad_pixels(); bad_pixel_callback_(*this, &value);
        } else if (scenario_ == "image-metadata-malformed") {
            std::vector<irmel::BadPixel> invalid;
            invalid.emplace_back(1U, 2U, static_cast<irmel::BadPixelReason>(99U));
            irmel::BadPixelList bad{1U, 1U, invalid}; bad_pixel_callback_(*this, &bad);
            auto valid = rich_bad_pixels(); bad_pixel_callback_(*this, &valid);
        } else if (scenario_ == "image-metadata-overflow") {
            for (std::uint32_t i = 0; i < 5U; ++i) {
                auto value = rich_bad_pixels(i); bad_pixel_callback_(*this, &value);
            }
        } else if (scenario_ == "image-metadata-allocation") {
            auto failed = rich_bad_pixels(); bad_pixel_callback_(*this, &failed);
            auto valid = rich_bad_pixels(9U); bad_pixel_callback_(*this, &valid);
        } else if (scenario_ == "image-metadata-nonquiescing") {
            metadata_producer_ = std::thread{[this] {
                const char *base = std::getenv("AMS_MEL_TEST_IMAGE_METADATA_CALLBACK_BARRIER");
                if (!base) std::abort();
                wait_for_file(std::string{base} + ".start");
                record("image_metadata_callback_entered");
                create_file(std::string{base} + ".entered");
                wait_for_file(std::string{base} + ".release");
                auto value = rich_bad_pixels();
                bad_pixel_callback_(*this, &value);
                record("image_metadata_callback_returned");
            }};
        }
        return Return::Success;
    }
    /* IRMEL-ADA-009: the @Optional OpticalDistortionMap overload. */
    Return registerMetadataCallback(OdmCallback callback) override
    { return odm_.register_callback(scenario_ == "candidate43-all" ? "odm-sync" : scenario_,
                                    *this, std::move(callback)); }
    Return registerMetadataCallback(
        std::function<void(irmel::Channel&, const irmel::LineOfSightReport *const)> callback) override
    {
        record("line_of_sight_report_registration_attempted");
        line_of_sight_report_callback_ = std::move(callback);
        if (scenario_ == "image-metadata-selective-bad-only") return Return::NotSupported;
        if (scenario_ == "image-metadata-report-register-fail") {
            auto value = rich_bad_pixels(); bad_pixel_callback_(*this, &value);
            return Return::Fail;
        }
        if (scenario_ == "image-metadata-report-register-throw")
            throw std::runtime_error("LineOfSightReport registration exception");
        if (scenario_ == "image-metadata-los-rich" || scenario_ == "image-metadata-los-mixed" ||
            scenario_ == "image-metadata-selective" ||
            scenario_ == "image-metadata-four-mixed") {
            auto value = rich_line_of_sight_report(); line_of_sight_report_callback_(*this, &value);
        } else if (scenario_ == "image-metadata-los-report-null") {
            line_of_sight_report_callback_(*this, nullptr);
            auto value = rich_line_of_sight_report(); line_of_sight_report_callback_(*this, &value);
        } else if (scenario_ == "image-metadata-los-report-allocation") {
            auto failed = rich_line_of_sight_report(); line_of_sight_report_callback_(*this, &failed);
            auto valid = rich_line_of_sight_report(); line_of_sight_report_callback_(*this, &valid);
        }
        return Return::Success;
    }
    /* IRMEL-ADA-010: the @RequiredIfLOSQuaternion LineOfSightQuaternion overload. */
    Return registerMetadataCallback(LosQuaternionCallback callback) override
    { return los_quaternion_.register_callback(scenario_ == "candidate43-all" ? "losq-sync" : scenario_,
                                               *this, std::move(callback)); }
    Return registerMetadataCallback(
        std::function<void(irmel::Channel&, const irmel::LineOfSightEuler *const)> callback) override
    {
        record("line_of_sight_euler_registration_attempted");
        line_of_sight_euler_callback_ = std::move(callback);
        if (scenario_ == "image-metadata-selective-bad-only") return Return::NotSupported;
        if (scenario_ == "image-metadata-euler-register-fail") {
            auto value = rich_line_of_sight_report(); line_of_sight_report_callback_(*this, &value);
            return Return::Fail;
        }
        if (scenario_ == "image-metadata-euler-register-throw")
            throw std::runtime_error("LineOfSightEuler registration exception");
        if (scenario_ == "image-metadata-los-rich" || scenario_ == "image-metadata-selective") {
            auto value = rich_line_of_sight_euler(); line_of_sight_euler_callback_(*this, &value);
        } else if (scenario_ == "image-metadata-los-euler-null") {
            line_of_sight_euler_callback_(*this, nullptr);
            auto value = rich_line_of_sight_euler(); line_of_sight_euler_callback_(*this, &value);
        } else if (scenario_ == "image-metadata-los-mixed") {
            auto euler = rich_line_of_sight_euler(); line_of_sight_euler_callback_(*this, &euler);
            auto bad = rich_bad_pixels(1U); bad_pixel_callback_(*this, &bad);
            auto report = rich_line_of_sight_report(); line_of_sight_report_callback_(*this, &report);
        } else if (scenario_ == "image-metadata-four-mixed") {
            auto value = rich_line_of_sight_euler(); line_of_sight_euler_callback_(*this, &value);
        }
        return Return::Success;
    }
    Return registerMetadataCallback(
        std::function<void(irmel::Channel&, const irmel::CameraCommandResp *const)> callback) override
    { return camera_.register_callback(scenario_ == "candidate43-all" ? "camera-callback-rich" : scenario_,
                                       *this, std::move(callback)); }
    Return registerMetadataCallback(
        std::function<void(irmel::Channel&, const irmel::NavigationReportResp *const)> callback) override
    {
        record("navigation_response_registration_attempted");
        navigation_response_callback_ = std::move(callback);
        if (scenario_ == "image-metadata-selective-bad-only") return Return::NotSupported;
        if (scenario_ == "image-metadata-navigation-register-fail") {
            auto value = rich_bad_pixels(); bad_pixel_callback_(*this, &value);
            record("navigation_registration_failed");
            return Return::Fail;
        }
        if (scenario_ == "image-metadata-navigation-register-throw") {
            auto value = rich_bad_pixels(); bad_pixel_callback_(*this, &value);
            record("navigation_registration_failed");
            throw std::runtime_error("NavigationReportResp registration exception");
        }
        if (scenario_.rfind("image-control-", 0U) == 0U) {
            auto bad = rich_bad_pixels(); bad_pixel_callback_(*this, &bad);
            auto los = rich_line_of_sight_report(); line_of_sight_report_callback_(*this, &los);
            auto euler = rich_line_of_sight_euler(); line_of_sight_euler_callback_(*this, &euler);
            auto nav = rich_navigation_response(); navigation_response_callback_(*this, &nav);
            record("control_registration_callbacks_returned");
        }
        if (scenario_ == "image-metadata-navigation-sync" || scenario_ == "image-metadata-navigation-rich" ||
            scenario_ == "image-metadata-selective") {
            auto value = rich_navigation_response(); navigation_response_callback_(*this, &value);
        } else if (scenario_ == "navigation-hold") {
            /* Two registration-time events: the deferred-stop test drains one
               before submitting and keeps the other queued across a logical
               Stop to prove already-queued events still drain. */
            auto value = rich_navigation_response();
            navigation_response_callback_(*this, &value);
            navigation_response_callback_(*this, &value);
        } else if (scenario_ == "image-metadata-navigation-null") {
            navigation_response_callback_(*this, nullptr);
            auto value = rich_navigation_response(); navigation_response_callback_(*this, &value);
        } else if (scenario_ == "image-metadata-navigation-allocation") {
            auto failed = rich_navigation_response(); navigation_response_callback_(*this, &failed);
            auto valid = rich_navigation_response(); navigation_response_callback_(*this, &valid);
        } else if (scenario_ == "image-metadata-four-mixed") {
            auto value = rich_navigation_response(); navigation_response_callback_(*this, &value);
            auto bad = rich_bad_pixels(1U); bad_pixel_callback_(*this, &bad);
            navigation_response_callback_(*this, &value);
        }
        return Return::Success;
    }
    Return registerMetadataCallback(const LosCallback& callback) override
    { return los3d_.install(*this, scenario_, callback); }
    Return registerMetadataCallback(ImageCandidateCallback callback) override
    {
        if (scenario_ == "candidate43-absent" || candidate_) std::abort();
        candidate_ = std::move(callback);
        if (scenario_ == "candidate43-race" || scenario_ == "candidate43-detach-fail") {
            emit_image_candidate = [this, deliver = candidate_] {
                auto message = rich_candidate_object_message();
                deliver(*this, &message);
            };
            return Return::Success;
        }
        auto message = rich_candidate_object_message();
        candidate_(*this, &message);
        message = {};
        if (scenario_ == "candidate43-reentry") {
            auto hook = registration_reentry.exchange(nullptr);
            if (!hook) std::abort();
            hook();
            candidate_(*this, &message); // terminal admission must already be closed
        }
        if (scenario_ == "candidate43-bad-pointer") return Return::BadPointer;
        if (scenario_ == "candidate43-unimplemented") return Return::NotImplemented;
        if (scenario_ == "candidate43-fail") return Return::Fail;
        if (scenario_ == "candidate43-unsupported") return Return::NotSupported;
        if (scenario_ == "candidate43-unknown") return static_cast<Return>(77U);
        if (scenario_ == "candidate43-throw") throw std::runtime_error("registration");
        if (scenario_ == "candidate43-boundaries") {
            candidate_(*this, nullptr);
            candidate_(*this, &message);
            auto header = message.getHeader();
            header.setNumberOfCOs(901U);
            message.setHeader(header);
            candidate_(*this, &message);
            header.setNumberOfCOs(900U);
            message.setHeader(header);
            auto objects = message.getCandidateObjects();
            objects.back().setSensorIndex(UINT32_MAX);
            message.setCandidateObjects(objects);
            candidate_(*this, &message);
            message = {};
            candidate_(*this, &message); // distinct incoming value, dropped on overflow
        }
        return Return::Success;
    }
    Return registerMetadataCallback(ImagePreProcCallback callback) override
    {
        if (scenario_ == "preproc44-absent" || preproc_) std::abort();
        preproc_ = std::move(callback);
        if (scenario_ == "candidate43-race" || scenario_ == "candidate43-detach-fail") {
            emit_image_preproc = [this, deliver = preproc_] {
                auto message = rich_candidate_preproc_message();
                deliver(*this, &message);
            };
            return Return::Success;
        }
        auto message = rich_candidate_preproc_message();
        preproc_(*this, &message);
        if (scenario_ == "preproc44-reentry") {
            auto hook = registration_reentry.exchange(nullptr);
            if (!hook) std::abort();
            hook();
            preproc_(*this, &message);
        }
        if (scenario_ == "preproc44-fail") return Return::Fail;
        if (scenario_ == "preproc44-unsupported") return Return::NotSupported;
        if (scenario_ == "preproc44-unknown") return static_cast<Return>(77U);
        if (scenario_ == "preproc44-throw") throw std::runtime_error("registration");
        if (scenario_ == "preproc44-boundaries") {
            preproc_(*this, nullptr);
            auto entries = message.getCandidateObjectPreProcs();
            message.setCandidateObjectPreProcs({});
            preproc_(*this, &message);
            const auto repeated = entries.front();
            entries.resize(901, repeated);
            message.setCandidateObjectPreProcs(std::move(entries));
            preproc_(*this, &message);
            message.setCandidateObjectPreProcs({});
            preproc_(*this, &message); // overflow: must not replace the first message
        }
        if (scenario_ == "preproc44-hot-region-domain") {
            /* Every well-defined HotRegionTypeEnum value, after the rich
             * message; see hot_region_domain. */
            auto header = message.getCandidateObjectHeader();
            header.setHotRegions(hot_region_domain());
            message.setCandidateObjectHeader(header);
            preproc_(*this, &message);
        }
        return Return::Success;
    }
    Return registerMetadataCallback(NucCallback callback) override
    { return nuc_.register_callback(scenario_ == "candidate43-all" ? "nuc-rich" : scenario_,
                                    *this, std::move(callback)); }
private:
    unsigned checkout_identity_{};
    MockCommonComms common_comms_{1U};
    /* Deterministic backpressure scenarios drive production explicitly from
     * the test instead of free-running, so buffer reuse can be asserted with
     * counters and condition variables rather than sleeps. */
    bool pooled() const
    {
        /* The corrective release-failure regressions are pool-driven too, so
         * exactly one frame is produced on demand and the release failure is
         * reached deterministically from the test thread rather than from a
         * free-running producer. */
        return scenario_.rfind("lease-pool", 0U) == 0U ||
               scenario_ == "null-buffer-callbacks" ||
               handoff_scenario() || requeue_wrapped();
    }

    /* CORRECTIVE release/reuse handoff scenarios. Pooled and on-demand, so the
     * exact interleaving is driven from the test thread, never from timing. */
    bool handoff_scenario() const
    {
        return scenario_ == "handoff-pause-after" ||
               scenario_ == "handoff-repeat-saturation" ||
               scenario_ == "handoff-reentry-chain" ||
               scenario_ == "handoff-reuse-inside" ||
               scenario_ == "handoff-ada-reuse" ||
               scenario_ == "handoff-concurrent" ||
               scenario_ == "handoff-close-discard" ||
               scenario_ == "destructor-close-gap" ||
               scenario_ == "late-callback-close";
    }

    /* Scenarios that model pinned Squall's per-callback RequeueBuffer. */
    bool requeue_wrapped() const
    {
        /* The handoff scenarios model pinned Squall faithfully, so they hand
         * the listener a PER-CALLBACK wrapper too. That is essential here:
         * the defect is precisely that retention slots are keyed to wrapper
         * generations rather than to physical buffers. */
        return handoff_scenario() ||
               scenario_ == "callback-close-obligation" ||
               scenario_ == "destructor-reentry" ||
               scenario_ == "destructor-close-gap" ||
               scenario_ == "executor-race-fail" ||
               scenario_ == "executor-race-throw" ||
               scenario_ == "release-fail-observed" ||
               scenario_.starts_with("release053-frame-") ||
               scenario_ == "close-discard-fail" ||
               scenario_ == "close-discard-throw" ||
               scenario_ == "release-fail-park-alloc" ||
               scenario_ == "release-throw-park-alloc" ||
               scenario_ == "teardown-race-late-uncertain" ||
               scenario_ == "enqueue-alloc-fail" ||
               scenario_ == "enqueue-alloc-fail-release-fail" ||
               callback_rejected();
    }

    /* Corrective (PR #42 second review) scenarios. The frame is deliberately
     * REJECTED by the bridge before queue acceptance -- malformed header,
     * queue-full, or a late/not-accepting callback -- and the provider then
     * fails the release the bridge performs in the callback. This is the
     * uncertain-release path that previously never reached
     * image_stream_retain_failed() and never counted in retained_frames, so
     * Stop/Close could still tear the graph down.
     *
     * "slot-exhaustion" is different: release never fails, but the bridge's
     * retention slot pool is forced empty so it must refuse to release at
     * all. */
    bool callback_rejected() const
    {
        return scenario_ == "callback-reject-malformed" ||
               scenario_ == "callback-reject-queue-full" ||
               scenario_ == "callback-reject-not-accepting" ||
               scenario_ == "callback-reject-negative-control" ||
               scenario_ == "callback-reject-slot-exhaustion";
    }

    /* CORRECTIVE: one complete, synchronous, Squall-shaped production cycle
     * for the handoff scenarios. Checks a buffer out of the pool, wraps it in
     * a fresh per-callback RequeueBuffer generation, and delivers onImage,
     * all on the CALLING thread.
     *
     * Used both by the ordinary on-demand producer and, for
     * "handoff-reuse-inside", from inside a still-executing release() call, so
     * a new wrapper generation for a just-republished physical buffer reaches
     * the bridge before the old generation's release has returned. Returns
     * false when no buffer is available.
     *
     * Deliberately NOT recursive: the reentrant hook is one-shot (handoff_armed
     * is cleared before this runs), so the callback this delivers performs an
     * ordinary release and no further reentry occurs. */
    bool drive_one_callback()
    {
        std::shared_ptr<irmel::Buffer> underlying;
        unsigned id = 0U;
        {
            std::lock_guard lock{pool_->mutex};
            if (pool_->available.empty()) return false;
            underlying = pool_->available.front();
            pool_->available.pop_front();
            id = ++pool_->produced;
        }
        auto mock = std::dynamic_pointer_cast<MockBuffer>(underlying);
        if (mock && mock->size() >= 12U)
            for (std::size_t i = 0; i < 12U; ++i)
                mock->data()[i] = static_cast<unsigned char>(id * 16U + i);
        irmel::FrameHeader header{std::chrono::nanoseconds{1'000'000 + id},
            std::chrono::nanoseconds{20'000 + id}, 4U, 3U, 8U, 1U, 0.25, 0.125, {},
            irmel::PixelFormat::Mono, id, 2U, 4U, irmel::ImageType::Staring,
            irmel::ImageFlip::Horizontal, {irmel::ImageFlag::StareSnapshot},
            0.5, -0.25, 7U, 9U, {}, {}, 3U};
        record("callback_entered");
        if (mock) mock->begin_callback();
        ++callback_buffers;
        ++buffers_outstanding;
        ++pool_->callbacks;
        /* A brand new per-callback wrapper generation over the same physical
         * buffer, which is exactly what the corrective task is about. */
        if (((scenario_ == "executor-race-fail" ||
             scenario_ == "executor-race-throw") && id == 3U)
            || (scenario_ == "callback-close-obligation" && id == 1U)
            || ((scenario_ == "destructor-reentry" ||
                 scenario_ == "destructor-close-gap") && id == 2U))
            header = irmel::FrameHeader{std::chrono::nanoseconds{1'000'000 + id},
                std::chrono::nanoseconds{20'000 + id}, 99U, 3U, 8U, 1U, 0.25,
                0.125, {}, irmel::PixelFormat::Mono, id, 2U, 4U,
                irmel::ImageType::Staring, irmel::ImageFlip::Horizontal,
                {irmel::ImageFlag::StareSnapshot}, 0.5, -0.25, 7U, 9U, {}, {}, 3U};
        auto wrapper = std::make_shared<RequeueBuffer>(mock, scenario_, false, id);
        wrapper->bind_self(wrapper);
        if ((scenario_ == "executor-race-fail" ||
             scenario_ == "executor-race-throw") && id == 1U)
            wrapper->set_reentrant_producer([this] { (void)drive_one_callback(); });
        if ((scenario_ == "destructor-reentry" ||
             scenario_ == "destructor-close-gap") && id == 1U)
            wrapper->set_reentrant_producer([this] { (void)drive_one_callback(); });
        if ((scenario_ == "destructor-reentry" ||
             scenario_ == "destructor-close-gap") && id == 2U)
            wrapper->set_reentrant_producer([this] {
                const irmel::FrameHeader header{};
                listener_->onImage(*this, header, nullptr);
            });
        {
            std::lock_guard lock{failed_release_mutex};
            last_callback_wrapper = wrapper;
        }
        listener_->onImage(*this, header, std::move(wrapper));
        record("callback_returned");
        return true;
    }

    /* Squall-shaped production cycle: check a buffer out of the pool, or
     * record starvation and drop the frame when the pool is empty. */
    void produce_pooled()
    {
        for (;;) {
            std::unique_lock lock{pool_->mutex};
            /* Timed rather than indefinite: stopping_ is an atomic set outside
             * this mutex, so a purely notification-driven wait could miss the
             * transition and stall producer_.join() during teardown. */
            (void)pool_->ready.wait_for(lock, std::chrono::milliseconds{10}, [this] {
                return stopping_.load() || pool_->requested > pool_->completed;
            });
            if (stopping_.load() && pool_->requested <= pool_->completed) return;
            if (pool_->requested <= pool_->completed) continue;
            if (handoff_scenario() || scenario_ == "callback-close-obligation" ||
                scenario_ == "destructor-reentry" ||
                scenario_ == "executor-race-fail" ||
                scenario_ == "executor-race-throw") {
                /* One complete Squall-shaped cycle per requested production,
                 * delivered by the shared helper so the ordinary path and the
                 * reuse-inside-release path exercise identical machinery. */
                lock.unlock();
                const bool produced = drive_one_callback();
                std::lock_guard done{pool_->mutex};
                if (!produced) {
                    ++pool_->starved;
                    record("provider_dropped_frame_no_buffer");
                }
                ++pool_->completed;
                pool_->ready.notify_all();
                continue;
            }
            std::shared_ptr<irmel::Buffer> underlying;
            if (pool_->available.empty()) {
                /* Provider-level backpressure: no reusable buffer exists, so
                 * the provider drops the frame. This is deliberately NOT
                 * reported to the bridge as a callback, so it must never be
                 * counted as a bridge queue-full drop. */
                ++pool_->starved;
                record("provider_dropped_frame_no_buffer");
                ++pool_->completed;
                pool_->ready.notify_all();
                continue;
            }
            underlying = pool_->available.front();
            pool_->available.pop_front();
            const unsigned id = ++pool_->produced;
            lock.unlock();

            auto mock = std::dynamic_pointer_cast<MockBuffer>(underlying);
            if (mock && mock->size() >= 12U)
                for (std::size_t i = 0; i < 12U; ++i)
                    mock->data()[i] = static_cast<unsigned char>(id * 16U + i);
            irmel::FrameHeader header{std::chrono::nanoseconds{1'000'000 + id},
                std::chrono::nanoseconds{20'000 + id}, 4U, 3U, 8U, 1U, 0.25, 0.125, {},
                irmel::PixelFormat::Mono, id, 2U, 4U, irmel::ImageType::Staring,
                irmel::ImageFlip::Horizontal, {irmel::ImageFlag::StareSnapshot},
                0.5, -0.25, 7U, 9U, {}, {}, 3U};
            /* Corrective (PR #42 second review): drive a bridge-side REJECTION
             * deterministically, on the SECOND produced frame only, so the
             * regression can first accept and lease a healthy frame and then
             * observe a rejected frame whose callback-side release fails.
             *
             * Rejection shapes, matching the three bridge rejection arms:
             *
             *   malformed        out-of-range ImageType
             *   queue-full       the test fills the queue first; the header is
             *                    healthy and the bridge rejects on capacity
             *   not-accepting    the test performs a logical Stop first, so
             *                    accepting == false when this callback runs
             *
             * All three release inside the callback, before queue acceptance.
             *
             * The queue-full arm needs one extra healthy frame first, to
             * occupy the single queue slot, so its rejected frame is the
             * third rather than the second. */
            const unsigned reject_from =
                scenario_ == "callback-reject-queue-full" ? 3U : 2U;
            const bool reject_now = callback_rejected() && id >= reject_from;
            /* Corrective (PR #42 third review). These scenarios drive their
             * release failure from the wrapper on EVERY produced frame:
             *
             *   teardown-race-late-uncertain    the frame is rejected because
             *                                   getImageAddress() returns null
             *                                   after the barrier, and the
             *                                   callback-side release fails,
             *                                   publishing uncertainty late;
             *   enqueue-alloc-fail-release-fail the frame is ACCEPTED, but the
             *                                   enqueue failpoint throws and
             *                                   the still-armed releaser's
             *                                   release then fails. */
            const bool force_release_failure =
                scenario_ == "teardown-race-late-uncertain" ||
                scenario_ == "enqueue-alloc-fail-release-fail";
            if (reject_now && (scenario_ == "callback-reject-malformed" ||
                               scenario_ == "callback-reject-negative-control"))
                header.setImageType(static_cast<irmel::ImageType>(99U));
            /* Corrective (PR #42 third review): NULL-Buffer callbacks.
             *
             * A non-conforming provider may invoke onImage with a null Buffer.
             * The bridge must reject it WITHOUT acquiring a retention slot,
             * because the Releaser destructor returns immediately for a null
             * value and could never recycle such a slot. This scenario emits
             * substantially more null-buffer callbacks than buffer_count and
             * then a valid frame, so the regression can prove the valid frame
             * still gets a slot and completes normally.
             *
             * The checked-out registered buffer is returned to the pool here,
             * since no callback ever takes ownership of it. */
            if (scenario_ == "null-buffer-callbacks" &&
                id <= null_buffer_callbacks) {
                record("null_buffer_callback");
                listener_->onImage(*this, header,
                                   std::shared_ptr<irmel::Buffer>{});
                {
                    std::lock_guard back{pool_->mutex};
                    pool_->available.push_back(underlying);
                    ++pool_->completed;
                    pool_->ready.notify_all();
                }
                continue;
            }
            record("callback_entered");
            if (mock) mock->begin_callback();
            ++callback_buffers;
            ++buffers_outstanding;
            ++pool_->callbacks;
            if (requeue_wrapped()) {
                /* Squall-shaped: hand the listener a per-callback wrapper,
                 * not the registered buffer itself. The bridge's shared_ptr is
                 * then the ONLY owner of that wrapper. */
                auto wrapper = std::make_shared<RequeueBuffer>(
                    mock, scenario_,
                    force_release_failure ||
                    (reject_now &&
                     scenario_ != "callback-reject-slot-exhaustion"));
                wrapper->bind_self(wrapper);
                {
                    std::lock_guard lock{failed_release_mutex};
                    last_callback_wrapper = wrapper;
                }
                listener_->onImage(*this, header, wrapper);
            } else {
                listener_->onImage(*this, header, underlying);
            }
            record("callback_returned");

            std::lock_guard done{pool_->mutex};
            ++pool_->completed;
            pool_->ready.notify_all();
        }
    }

    /* CORRECTIVE: free-running variant of the reuse-inside window, for
     * consumers that cannot drive the on-demand pool control surface -- the
     * Ada regression uses only the public safe Ada API. The window is armed
     * here rather than by the test, and the same MockBuffer::release() hook
     * performs the reuse, so this exercises identical bridge machinery. */
    void produce_handoff_ada()
    {
        handoff_armed.store(true);
        for (unsigned frame = 0; frame < 3U; ++frame) {
            if (stopping_.load()) break;
            if (!drive_one_callback()) break;
        }
        /* No free-running producer after A/B/C. The selected lease's release
         * hook alone delivers generation 4, making the critical window fully
         * deterministic for Ada. */
    }

    void produce()
    {
        if (scenario_ == "handoff-ada-reuse") { produce_handoff_ada(); return; }
        if (pooled()) { produce_pooled(); return; }
        const unsigned count = (scenario_ == "idle" ||
            (scenario_.rfind("c2-", 0U) == 0U && scenario_ != "c2-coexist")) ? 0U :
            (scenario_ == "overflow" ? 20U :
             (scenario_.rfind("ada-close-discard-", 0U) == 0U ? 1U : 3U));
        for (unsigned id = 1; id <= count; ++id) {
            if (stopping_ && scenario_ != "shutdown-callback") break;
            if (buffers_.empty()) break;
            /* Task 030B: buffers are genuinely checked out now, so a producer
             * can no longer round-robin a buffer that a lease still holds.
             * Wait for a reusable buffer, exactly as a real pooled provider
             * would, and give up if teardown starts first. */
            std::shared_ptr<irmel::Buffer> checked_out;
            {
                /* Bounded in short slices rather than one long wait, so a
                 * concurrent disable()/destructor that sets stopping_ is
                 * observed promptly and producer_.join() cannot stall behind
                 * a single long timeout on a loaded machine. */
                std::unique_lock lock{pool_->mutex};
                for (unsigned slice = 0; slice < 500U; ++slice) {
                    if (!pool_->available.empty()) break;
                    if (stopping_.load() && scenario_ != "shutdown-callback") break;
                    (void)pool_->ready.wait_for(lock, std::chrono::milliseconds{10}, [this] {
                        return !pool_->available.empty() ||
                               (stopping_.load() && scenario_ != "shutdown-callback");
                    });
                }
                if (pool_->available.empty()) break;
                checked_out = pool_->available.front();
                pool_->available.pop_front();
            }
            auto buffer = std::dynamic_pointer_cast<MockBuffer>(checked_out);
            if (!buffer || buffer->size() < 12U) break;
            for (std::size_t i = 0; i < 12U; ++i)
                buffer->data()[i] = static_cast<unsigned char>(id * 16U + i);
            if (scenario_ == "full-frame-rich")
                for (std::size_t i = 0; i < 12U; ++i) buffer->data()[i] = static_cast<unsigned char>(0xa0U + i);
            std::uint32_t width = 4U, height = 3U, bpp = 8U, bands = 1U;
            auto format = irmel::PixelFormat::Mono;
            if (scenario_ == "invalid-dimensions") width = 0U;
            if (scenario_ == "release-throw") width = 0U;
            if (scenario_ == "overflow-dimensions") { width = UINT32_MAX; height = UINT32_MAX; }
            if (scenario_ == "unsupported-bpp") bpp = 16U;
            if (scenario_ == "ambiguous-mono12") bpp = 12U;
            if (scenario_ == "ambiguous-mono32") bpp = 32U;
            if (scenario_ == "unsupported-bayer") format = irmel::PixelFormat::Bayer;
            if (scenario_ == "unsupported-bands") bands = 2U;
            if (scenario_ == "unsupported-format") format = irmel::PixelFormat::RGB;
            // Construct the flag vector once. Replacing it via setFlags's
            // vector copy triggers GCC 14's -O1 TSan overread diagnostic.
            const auto image_flag = id == 1U && scenario_ == "malformed-image-flag"
                ? static_cast<irmel::ImageFlag>(99U) : irmel::ImageFlag::StareSnapshot;
            irmel::FrameHeader header{std::chrono::nanoseconds{1'000'000 + id},
                std::chrono::nanoseconds{20'000 + id}, width, height, bpp, bands,
                0.25, 0.125, {}, format, id, 2U, 4U, irmel::ImageType::Staring,
                irmel::ImageFlip::Horizontal, {image_flag},
                0.5, -0.25, 7U, 9U, {}, {}, 3U};
            if (scenario_ == "full-frame-rich") header = rich_frame_header();
            if (id == 1U && scenario_ == "malformed-image-type")
                header.setImageType(static_cast<irmel::ImageType>(99U));
            if (id == 1U && scenario_ == "malformed-image-flip")
                header.setImageFlip(static_cast<irmel::ImageFlip>(99U));
            if (id == 1U && scenario_ == "malformed-coordinate") {
                irmel::SensorNavState bad;
                bad.setCoordinateSystem(static_cast<irmel::CoordinateSystemType>(99U));
                header.setSensorNavState({bad});
            }
            if (id == 1U && scenario_ == "frame-copy-allocation")
                (void)setenv("AMS_MEL_TEST_FRAME_COPY_FAILURE", "allocation", 1);
            record("callback_entered");
            if (scenario_ == "capability-inflight") {
                std::unique_lock lock{barrier_->mutex};
                barrier_->ready.wait(lock, [this] { return barrier_->capability_called; });
            }
            if (scenario_ == "shutdown-callback")
                std::this_thread::sleep_for(std::chrono::milliseconds{20});
            if (scenario_ == "null-buffer") {
                listener_->onImage(*this, header, {});
                /* No Buffer was handed over, so nothing will ever release it;
                 * return it to the pool directly. */
                std::lock_guard lock{pool_->mutex};
                pool_->available.push_back(checked_out);
                pool_->ready.notify_all();
            } else {
                buffer->begin_callback();
                ++callback_buffers;
                ++buffers_outstanding;
                if (scenario_.rfind("ada-close-discard-", 0U) == 0U) {
                    auto wrapper = std::make_shared<RequeueBuffer>(
                        buffer, scenario_, false, id);
                    wrapper->bind_self(wrapper);
                    listener_->onImage(*this, header, wrapper);
                } else {
                    listener_->onImage(*this, header, buffer);
                }
            }
            record("callback_returned");
            if (scenario_ == "capability-inflight") {
                std::lock_guard lock{barrier_->mutex};
                barrier_->callback_returned = true;
                barrier_->ready.notify_all();
            }
            if (scenario_ == "shutdown-callback" && stopping_) break;
            if (scenario_ != "overflow") {
                std::this_thread::sleep_for(std::chrono::milliseconds{2});
            }
        }
    }
    std::string scenario_;
    std::shared_ptr<irmel::ImageListener> listener_;
    std::vector<std::shared_ptr<irmel::Buffer>> buffers_;
    std::atomic<bool> stopping_{false};
    bool acquisition_enabled_{}; // IRMEL-ADA-041 synchronous lifecycle scenarios
    RetirableProducer producer_;
    std::thread metadata_producer_;
    RetirableProducer navigation_producer_;
    std::mutex mutex_;
    std::condition_variable ready_;
    bool release_{};
    std::shared_ptr<CallbackBarrier> barrier_;
    std::shared_ptr<BufferPool> pool_{std::make_shared<BufferPool>()};
    mutable unsigned capability_calls_{};
    unsigned bad_pixel_registration_count_{};
    std::function<void(irmel::Channel&, const irmel::BadPixelList *const)> bad_pixel_callback_;
    std::function<void(irmel::Channel&, const irmel::LineOfSightReport *const)> line_of_sight_report_callback_;
    std::function<void(irmel::Channel&, const irmel::LineOfSightEuler *const)> line_of_sight_euler_callback_;
    std::function<void(irmel::Channel&, const irmel::NavigationReportResp *const)> navigation_response_callback_;
    MockNuc nuc_;
    MockCamera camera_;
    MockOdm odm_;
    MockLosQuaternion los_quaternion_;
};
#undef UNSUPPORTED_CALLBACK

#define C2_UNSUPPORTED_CALLBACK(Type) \
    Return registerMetadataCallback(std::function<void(irmel::Channel&, const Type *const)>) override \
    { return Return::NotSupported; }

template<typename T>
mel::RequestFor<T> unsupported_request()
{
    std::promise<mel::ErrorOr<std::shared_ptr<T>>> promise;
    promise.set_value(mel::ErrorOr<std::shared_ptr<T>>{
        mel::Error{mel::ErrorCode::Unsupported}});
    return promise.get_future();
}


/* IRMEL-ADA-005 independent optional calibration fixture. Send family 9;
 * promises and admission observations are controlled by the test, never sleeps. */
using CalibrationCallback = std::function<void(irmel::Channel&, const mel::CalibrationConfiguration *const)>;
std::mutex calibration_mutex;
std::uint32_t calibration_last[2]{};
unsigned calibration_sends{};
extern "C" __attribute__((visibility("default"))) int mock_calibration_last_command(
    std::uint32_t *values, unsigned *sends)
{
    std::lock_guard lock{calibration_mutex};
    if (values) std::copy(std::begin(calibration_last), std::end(calibration_last), values);
    if (sends) *sends = calibration_sends;
    return calibration_sends != 0U;
}
mel::UCI_ID calibration_id(std::uint32_t seed, const std::string& label)
{
    mel::UCI_ID id;
    std::array<std::uint8_t, 16> bytes{};
    for (unsigned i = 0; i < 16U; ++i) bytes[i] = static_cast<std::uint8_t>(seed + i);
    id.setUUID(bytes); id.setDescriptiveLabel(label);
    return id;
}
mel::CalibrationConfiguration calibration_values(std::uint32_t seed)
{
    mel::CalibrationConfiguration result;
    for (unsigned i = 0; i < 3U; ++i) {
        mel::SubsystemCalibration entry;
        entry.setCalibrationID(calibration_id(seed + i, i == 0U ? "" : "calibration-" + std::to_string(i)));
        entry.setAcceptedInterface(static_cast<mel::SubsystemCalibrationControlInterfaces>(i));
        if (i == 1U) {
            entry.setCalibrationItemName({"", "one", std::string(700U, 'z')});
            entry.setSubsystemComponentID({calibration_id(32U, "component")});
            entry.setCapabilityID({calibration_id(64U, "capability-a"), calibration_id(96U, "")});
        } else if (i == 2U) {
            entry.setCalibrationItemName({"last"});
            entry.setSubsystemComponentID({calibration_id(128U, ""), calibration_id(160U, "component-b")});
        }
        result.push_back(std::move(entry));
    }
    return result;
}
class MockCalibrationConfiguration {
    CalibrationCallback callback_;
    std::thread producer_;
public:
    mel::RequestFor<mel::CalibrationConfiguration> send(const std::string& scenario,
        irmel::Channel& channel, const irmel::CalibrationConfigurationCmd& command)
    {
        c2_send_boundary(9U);
        {
            std::lock_guard lock{calibration_mutex};
            calibration_last[0] = command.getCommandID();
            calibration_last[1] = command.getRequestID();
            ++calibration_sends;
        }
        using Result = mel::ErrorOr<std::shared_ptr<mel::CalibrationConfiguration>>;
        std::promise<Result> promise;
        auto future = promise.get_future();
        if (scenario.rfind("calibration-", 0U) != 0U) {
            promise.set_value(Result{mel::Error{mel::ErrorCode::Unsupported}}); return future;
        }
        if (scenario == "calibration-send-throw") throw std::runtime_error("mock calibration send exception");
        if (scenario == "calibration-invalid-future") return {};
        auto value = std::make_shared<mel::CalibrationConfiguration>(calibration_values(command.getCommandID()));
        if (scenario == "calibration-empty") value->clear();
        if (scenario == "calibration-one") value->resize(1U);
        if (scenario == "calibration-sentinel" || scenario == "calibration-unknown")
            (*value)[0].setAcceptedInterface(static_cast<mel::SubsystemCalibrationControlInterfaces>(
                scenario == "calibration-sentinel" ? 3U : 0xffffffffU));
        if (scenario == "calibration-nul") (*value)[1].setCalibrationItemName({std::string{"bad\0name", 8U}});
        if (scenario == "calibration-utf8") (*value)[1].setCapabilityID({calibration_id(1U, "\xff")});
        if (scenario == "calibration-held" || scenario == "calibration-sync-held") {
            if (callback_) { auto event = calibration_values(77U); callback_(channel, &event); }
            return held_request(std::move(value), 9U);
        }
        if (scenario == "calibration-sync" && callback_) {
            auto event = calibration_values(77U); callback_(channel, &event);
            /* Destroy/overwrite provider data before the bridge consumer runs. */
            event.clear(); event.shrink_to_fit();
        }
        if (scenario == "calibration-reject" || scenario == "calibration-reject-long")
            promise.set_value(Result{mel::Error{mel::ErrorCode::InvalidParameters,
                scenario == "calibration-reject-long" ? std::string(700U, 'r') : "calibration rejected"}});
        else if (scenario == "calibration-unknown-error")
            promise.set_value(Result{mel::Error{static_cast<mel::ErrorCode>(99)}});
        else if (scenario == "calibration-null") promise.set_value(Result{std::shared_ptr<mel::CalibrationConfiguration>{}});
        else if (scenario == "calibration-future-throw")
            promise.set_exception(std::make_exception_ptr(std::runtime_error{"mock calibration future exception"}));
        else promise.set_value(Result{std::move(value)});
        return future;
    }
    Return register_callback(const std::string& scenario, irmel::Channel& channel, CalibrationCallback callback)
    {
        if (scenario.rfind("calibration-", 0U) != 0U) return Return::NotSupported;
        callback_ = std::move(callback);
        if (scenario == "calibration-register-throw") throw std::runtime_error("mock calibration registration exception");
        if (scenario == "calibration-register-fail") {
            auto value = calibration_values(1U); callback_(channel, &value); return Return::Fail;
        }
        if (scenario == "calibration-callback-rich" || scenario == "calibration-late") {
            auto value = calibration_values(10U); callback_(channel, &value);
            value.clear(); callback_(channel, &value);
            value = calibration_values(20U); callback_(channel, &value);
        } else if (scenario == "calibration-callback-overflow") {
            for (unsigned i = 0; i < 5U; ++i) { auto value = calibration_values(i); callback_(channel, &value); }
        } else if (scenario == "calibration-callback-malformed") {
            callback_(channel, nullptr);
            auto value = calibration_values(1U);
            value[0].setAcceptedInterface(static_cast<mel::SubsystemCalibrationControlInterfaces>(3U)); callback_(channel, &value);
            value[0].setAcceptedInterface(static_cast<mel::SubsystemCalibrationControlInterfaces>(99U)); callback_(channel, &value);
            value = calibration_values(1U); value[1].setCalibrationItemName({"\xff"}); callback_(channel, &value);
            value = calibration_values(1U); value[1].setCapabilityID({calibration_id(1U, std::string{"a\0b",3U})}); callback_(channel, &value);
            value = calibration_values(10U); callback_(channel, &value);
        } else if (scenario == "calibration-callback-allocation") {
            auto value = calibration_values(1U); callback_(channel, &value); callback_(channel, &value);
        }
        if (scenario == "calibration-in-flight") {
            producer_ = std::thread{[this, &channel] {
                auto value = calibration_values(12U);
                callback_(channel, &value);
                record("calibration_callback_returned");
            }};
        }
        return Return::Success;
    }
    void finish(irmel::Channel& channel, const std::string& scenario)
    {
        if (producer_.joinable()) producer_.join();
        if ((scenario == "calibration-late" || scenario == "calibration-register-fail") && callback_) {
            auto value = calibration_values(99U); callback_(channel, &value);
            record("late_calibration_callback_returned");
        }
    }
};

/* IRMEL-ADA-006 independent optional CalibrationStatus fixture ("calstatus-"
 * scenarios). Send family 10; promises are released by the test, never sleeps.
 * Deterministic rich data: three active IDs (with a duplicate) and five
 * completed calibrations, so the two collections differ in length and have no
 * correspondence. Overall and item results each cover all five meaningful
 * values; time tags cover 0, -1, INT64_MIN, INT64_MAX and a positive value. */
using CalibrationStatusCallback = std::function<void(irmel::Channel&, const mel::CalibrationStatus *const)>;
std::mutex calibration_status_mutex;
std::uint32_t calibration_status_last[2]{};
unsigned calibration_status_sends{};
unsigned calibration_status_registrations{};
extern "C" __attribute__((visibility("default"))) int mock_calibration_status_observe(
    std::uint32_t *values, unsigned *sends, unsigned *registrations)
{
    std::lock_guard lock{calibration_status_mutex};
    if (values) std::copy(std::begin(calibration_status_last), std::end(calibration_status_last), values);
    if (sends) *sends = calibration_status_sends;
    if (registrations) *registrations = calibration_status_registrations;
    return calibration_status_sends != 0U;
}
mel::SubsystemCompletedCalibrationItemType status_item(
    const std::string& name, mel::SubsystemCalibrationResult result, const std::string& why)
{
    mel::SubsystemCompletedCalibrationItemType item{name, why};
    item.setResult(result);
    return item;
}
mel::CalibrationStatus status_values(std::uint32_t seed)
{
    using R = mel::SubsystemCalibrationResult;
    mel::CalibrationStatus result;
    result.addActiveCalibrationID(calibration_id(seed, ""));
    result.addActiveCalibrationID(calibration_id(seed + 40U, "active-b"));
    result.addActiveCalibrationID(calibration_id(seed, "")); // duplicate kept in order
    const std::int64_t times[5] = {0, -1, std::numeric_limits<std::int64_t>::min(),
                                   std::numeric_limits<std::int64_t>::max(), 1700000000123456789LL};
    const std::string reasons[5] = {"", "", std::string(700U, 'f'), "interrupted by operator",
                                    "\xc3\xbcnicode not calibrated"};
    for (unsigned i = 0; i < 5U; ++i) {
        mel::SubsystemCompletedCalibration entry;
        entry.setCalibrationID(calibration_id(seed + 100U + i, i == 0U ? "" : "completed-" + std::to_string(i)));
        entry.setTimeTag(std::chrono::nanoseconds{times[i]});
        entry.setResult(static_cast<R>(i));
        entry.setFailReason(reasons[i]);
        if (i == 1U) entry.addCalibrationItem(status_item("alpha", R::Completed, ""));
        if (i == 2U) {
            entry.addCalibrationItem(status_item("", R::Failed, "item failure"));
            entry.addCalibrationItem(status_item("beta", R::Interrupted, std::string(600U, 'q')));
            entry.addCalibrationItem(status_item("gamma", R::NotSet, ""));
        }
        if (i == 3U) {
            entry.addCalibrationItem(status_item("delta", R::NotCalibrated, "not calibrated"));
            entry.addCalibrationItem(status_item("delta", R::NotCalibrated, "not calibrated"));
        }
        result.addCompletedCalibration(entry);
    }
    return result;
}
/* Shape variants for zero/one/multiple and unequal collection lengths. */
void status_shape(const std::string& scenario, mel::CalibrationStatus& value)
{
    if (scenario == "calstatus-empty") value = mel::CalibrationStatus{};
    if (scenario == "calstatus-active-only") value.setCompletedCalibrations({});
    if (scenario == "calstatus-completed-only") value.setActiveCalibrationIDs({});
    if (scenario == "calstatus-one") {
        value.setActiveCalibrationIDs({value.getActiveCalibrationIDs()[1]});
        value.setCompletedCalibrations({value.getCompletedCalibrations()[2]});
    }
}
/* Exactly one malformed field per scenario; never remapped by the bridge. */
void status_corrupt(const std::string& scenario, mel::CalibrationStatus& value)
{
    using R = mel::SubsystemCalibrationResult;
    auto completed = value.getCompletedCalibrations();
    auto active = value.getActiveCalibrationIDs();
    if (scenario == "calstatus-sentinel") completed[0].setResult(R::MaxExclusive);
    else if (scenario == "calstatus-unknown") completed[1].setResult(static_cast<R>(0xffffffffU));
    else if (scenario == "calstatus-item-sentinel") {
        auto items = completed[2].getCalibrationItems(); items[0].setResult(R::MaxExclusive);
        completed[2].setCalibrationItems(items);
    } else if (scenario == "calstatus-item-unknown") {
        auto items = completed[3].getCalibrationItems(); items[1].setResult(static_cast<R>(99U));
        completed[3].setCalibrationItems(items);
    } else if (scenario == "calstatus-nul") completed[3].setFailReason(std::string{"bad\0reason", 10U});
    else if (scenario == "calstatus-item-nul") {
        auto items = completed[2].getCalibrationItems(); items[1].setItemName(std::string{"be\0ta", 5U});
        completed[2].setCalibrationItems(items);
    } else if (scenario == "calstatus-utf8") active[1] = calibration_id(1U, "\xff");
    else if (scenario == "calstatus-item-utf8") {
        auto items = completed[1].getCalibrationItems(); items[0].setFailReason("\xc0\x80");
        completed[1].setCalibrationItems(items);
    } else if (scenario == "calstatus-completed-utf8")
        completed[4].setCalibrationID(calibration_id(3U, "\xed\xa0\x80"));
    else return;
    value.setCompletedCalibrations(completed);
    value.setActiveCalibrationIDs(active);
}
const char *const status_corruptions[] = {
    "calstatus-sentinel", "calstatus-unknown", "calstatus-item-sentinel", "calstatus-item-unknown",
    "calstatus-nul", "calstatus-item-nul", "calstatus-utf8", "calstatus-item-utf8",
    "calstatus-completed-utf8"};
class MockCalibrationStatus {
    CalibrationStatusCallback callback_;
    std::thread producer_;
public:
    mel::RequestFor<mel::CalibrationStatus> send(const std::string& scenario,
        irmel::Channel& channel, const irmel::CalibrationStatusCmd& command)
    {
        c2_send_boundary(10U);
        {
            std::lock_guard lock{calibration_status_mutex};
            calibration_status_last[0] = command.getCommandID();
            calibration_status_last[1] = command.getRequestID();
            ++calibration_status_sends;
        }
        using Result = mel::ErrorOr<std::shared_ptr<mel::CalibrationStatus>>;
        std::promise<Result> promise;
        auto future = promise.get_future();
        if (scenario.rfind("calstatus-", 0U) != 0U) {
            promise.set_value(Result{mel::Error{mel::ErrorCode::Unsupported}}); return future;
        }
        if (scenario == "calstatus-callback-capacity") {
            /* Test-driven synchronous callbacks, with no background timing or new
             * facade hook. Reject the request so its completion cannot consume the
             * snapshot-copy failpoint used to observe callback allocation. */
            auto value = status_values(command.getCommandID());
            const auto mode = command.getRequestID();
            if (mode > 0U && mode <= std::size(status_corruptions))
                status_corrupt(status_corruptions[mode - 1U], value);
            callback_(channel, mode == std::size(status_corruptions) + 1U ? nullptr : &value);
            promise.set_value(Result{mel::Error{mel::ErrorCode::Unsupported}});
            return future;
        }
        if (scenario == "calstatus-send-throw") throw std::runtime_error("mock calibration status send exception");
        if (scenario == "calstatus-invalid-future") return {};
        auto value = std::make_shared<mel::CalibrationStatus>(status_values(command.getCommandID()));
        status_shape(scenario, *value);
        status_corrupt(scenario, *value);
        if (scenario == "calstatus-held" || scenario == "calstatus-sync-held") {
            if (callback_) { auto event = status_values(77U); callback_(channel, &event); }
            return held_request(std::move(value), 10U);
        }
        if (scenario == "calstatus-reject" || scenario == "calstatus-reject-long")
            promise.set_value(Result{mel::Error{mel::ErrorCode::InvalidState,
                scenario == "calstatus-reject-long" ? std::string(700U, 'r') : "calibration status rejected"}});
        else if (scenario == "calstatus-unknown-error")
            promise.set_value(Result{mel::Error{static_cast<mel::ErrorCode>(99)}});
        else if (scenario == "calstatus-null") promise.set_value(Result{std::shared_ptr<mel::CalibrationStatus>{}});
        else if (scenario == "calstatus-future-throw")
            promise.set_exception(std::make_exception_ptr(std::runtime_error{"mock calibration status future exception"}));
        else promise.set_value(Result{std::move(value)});
        return future;
    }
    Return register_callback(const std::string& scenario, irmel::Channel& channel,
                             CalibrationStatusCallback callback)
    {
        {
            std::lock_guard lock{calibration_status_mutex};
            ++calibration_status_registrations;
        }
        if (scenario.rfind("calstatus-", 0U) != 0U) return Return::NotSupported;
        callback_ = std::move(callback);
        if (scenario == "calstatus-register-throw")
            throw std::runtime_error("mock calibration status registration exception");
        if (scenario == "calstatus-register-fail") {
            auto value = status_values(1U); callback_(channel, &value); return Return::Fail;
        }
        if (scenario == "calstatus-callback-rich" || scenario == "calstatus-late") {
            auto value = status_values(10U); callback_(channel, &value);
            value = mel::CalibrationStatus{}; callback_(channel, &value);
            value = status_values(20U); callback_(channel, &value);
        } else if (scenario == "calstatus-callback-overflow") {
            for (unsigned i = 0; i < 5U; ++i) { auto value = status_values(i); callback_(channel, &value); }
        } else if (scenario == "calstatus-callback-malformed") {
            callback_(channel, nullptr);
            for (const char *corruption : status_corruptions) {
                auto value = status_values(1U); status_corrupt(corruption, value); callback_(channel, &value);
            }
            auto value = status_values(10U); callback_(channel, &value);
        } else if (scenario == "calstatus-callback-allocation") {
            auto value = status_values(1U); callback_(channel, &value); callback_(channel, &value);
        } else if (scenario == "calstatus-callback-shapes") {
            for (const char *shape : {"calstatus-empty", "calstatus-active-only", "calstatus-completed-only",
                                      "calstatus-one"}) {
                auto value = status_values(30U); status_shape(shape, value); callback_(channel, &value);
            }
        }
        if (scenario == "calstatus-in-flight") {
            producer_ = std::thread{[this, &channel] {
                auto value = status_values(12U);
                callback_(channel, &value);
                record("calibration_status_callback_returned");
            }};
        }
        return Return::Success;
    }
    void finish(irmel::Channel& channel, const std::string& scenario)
    {
        if (producer_.joinable()) producer_.join();
        if ((scenario == "calstatus-late" || scenario == "calstatus-register-fail") && callback_) {
            auto value = status_values(99U); callback_(channel, &value);
            record("late_calibration_status_callback_returned");
        }
    }
};

std::atomic<void (*)(unsigned)> c2_metadata_hook{};

extern "C" __attribute__((visibility("default"))) void mock_c2_metadata_hook(void (*hook)(unsigned))
{ c2_metadata_hook = hook; }

class MockC2Channel final : public irmel::C2Channel, public MockRouteOwner {
ApplicationRegistration application_registration_;
public:
    explicit MockC2Channel(std::string scenario) : scenario_{std::move(scenario)} {}
    ~MockC2Channel() override
    {
        // IRMEL-ADA-056B: detach returned, deferred cleanup not yet published.
        if (scenario_ == "c2-detach056b-boundaries") c2_send_boundary(13U);
        protect_.finish(*this, scenario_);
        calibration_.finish(*this, scenario_);
        calibration_status_.finish(*this, scenario_);
        const auto callback = comms_callback_.load();
        if (scenario_.rfind("c2-comms-r1-", 0U) == 0U && callback) {
            irmel::ChannelCommsTestRep report{0xffffffffU, 0xffffffffU};
            (*callback)(*this, &report);
            record("c2_comms_r1_late_callback");
        }
        if (scenario_ == "comms-register-retain-fail" && callback) {
            irmel::ChannelCommsTestRep report{91U, 92U};
            record("retained_comms_callback_invoked");
            (*callback)(*this, &report);
        }
        if (selective_fixture()) emit_retained_metadata();
        if (scenario_ == "metadata-nonquiescing-disable") {
            const char *base = std::getenv("AMS_MEL_TEST_METADATA_CALLBACK_BARRIER");
            if (!base) std::abort();
            create_file(std::string{base} + ".release");
        }
        {
            std::lock_guard lock{mutex_};
            release_ = true;
        }
        ready_.notify_all();
        if (producer_.joinable()) producer_.join();
        record("c2_channel_destroyed");
    }
    mel::RequestFor<Return> sendKeepAliveRep() override
    {
        c2_send_boundary(1);
        record("keepalive_sent");
        if (scenario_ == "completion-scale" || scenario_ == "common-meta-disable019-pending" || scenario_ == "common-meta-disable019-ada")
            return held_request(std::make_shared<Return>(Return::Success), 1);
        if (scenario_.starts_with("c2-detach056b-held") || scenario_ == "c2-detach056b-boundaries" ||
            scenario_ == "c2-detach056b-example")
            return held_request(std::make_shared<Return>(Return::Success), 1);
        if (scenario_ == "keepalive-send-throw") throw std::runtime_error("mock keepalive send exception");
        std::promise<mel::ErrorOr<std::shared_ptr<Return>>> promise;
        auto future = promise.get_future();
        if (scenario_ == "keepalive-fail") promise.set_value(
            mel::ErrorOr<std::shared_ptr<Return>>{std::make_shared<Return>(Return::Fail)});
        else if (scenario_ == "keepalive-reject") promise.set_value(
            mel::ErrorOr<std::shared_ptr<Return>>{mel::Error{mel::ErrorCode::InvalidState,
                long_rejection_description()}});
        else if (scenario_ == "keepalive-null") promise.set_value(
            mel::ErrorOr<std::shared_ptr<Return>>{std::shared_ptr<Return>{}});
        else if (scenario_ == "keepalive-future-throw") promise.set_exception(std::make_exception_ptr(std::runtime_error{"mock keepalive future exception"}));
        else if (scenario_ == "keepalive-delayed" || scenario_ == "keepalive-lifetime") {
            producer_.start([this, promise = std::move(promise)]() mutable {
                std::unique_lock lock{mutex_};
                (void)ready_.wait_for(lock, std::chrono::milliseconds{40}, [this] { return release_; });
                lock.unlock(); record("keepalive_completed");
                promise.set_value(mel::ErrorOr<std::shared_ptr<Return>>{
                    std::make_shared<Return>(Return::Success)});
            });
        } else promise.set_value(mel::ErrorOr<std::shared_ptr<Return>>{
            std::make_shared<Return>(Return::Success)});
        return future;
    }
    mel::RequestFor<irmel::ChannelCommsTestRep> send(irmel::ChannelCommsTestReq request) override
    {
        c2_send_boundary(2);
        record("comms_sent");
        if (scenario_ == "comms-send-throw") throw std::runtime_error("mock comms send exception");
        if ((scenario_ == "comms-high" || scenario_ == "comms-high-held") &&
            (request.getCommandID() != 0x80000001U ||
            request.getChannelID() != 0xf0000002U || request.getRequestID() != 0xe0000003U))
            throw std::runtime_error("CommsTest request conversion mismatch");
        auto response = std::make_shared<irmel::ChannelCommsTestRep>(
            request.getCommandID(), request.getRequestID());
        if (scenario_ == "completion-scale" || scenario_ == "comms-high-held" || scenario_ == "common-meta-disable019-pending")
            return held_request(std::move(response), 2);
        if (common_metadata_scenario(scenario_)) {
            if (scenario_ != "common-meta-future-only") route_common_comms(*routes, request.getChannelID(), *response);
            if (scenario_ == "common-meta-scheduling-pending") return held_request(std::move(response), 2);
        }
        else if (auto callback = comms_callback_.load()) (*callback)(*this, response.get());
        std::promise<mel::ErrorOr<std::shared_ptr<irmel::ChannelCommsTestRep>>> promise;
        auto future = promise.get_future();
        if (scenario_ == "comms-reject") promise.set_value(
            mel::ErrorOr<std::shared_ptr<irmel::ChannelCommsTestRep>>{
                mel::Error{mel::ErrorCode::InvalidParameters, long_rejection_description()}});
        else if (scenario_ == "comms-null") promise.set_value(
            mel::ErrorOr<std::shared_ptr<irmel::ChannelCommsTestRep>>{
                std::shared_ptr<irmel::ChannelCommsTestRep>{}});
        else if (scenario_ == "comms-future-throw") promise.set_exception(std::make_exception_ptr(std::runtime_error{"mock comms future exception"}));
        else if (scenario_ == "comms-delayed" || scenario_ == "comms-lifetime") {
            producer_.start([this, promise = std::move(promise), response]() mutable {
                std::unique_lock lock{mutex_};
                (void)ready_.wait_for(lock, std::chrono::milliseconds{40}, [this] { return release_; });
                lock.unlock(); record("comms_completed");
                promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::ChannelCommsTestRep>>{response});
            });
        } else promise.set_value(
            mel::ErrorOr<std::shared_ptr<irmel::ChannelCommsTestRep>>{response});
        return future;
    }
    mel::RequestFor<Return> send(irmel::BIT_Command command) override
    {
        record("bit_sent");
        if (!enabled_) throw std::logic_error("BIT sent before enable");
        if (scenario_ == "bit-full") {
            const std::vector<std::uint32_t> initiate{1U, 0x80000001U, 0xffffffffU};
            const std::vector<std::uint32_t> cancel{7U, 9U};
            const std::vector<std::string> faults{"fault-alpha", "fault-\xE2\x82\xAC"};
            if (command.getCommandID() != 0xfedcba98U ||
                command.getInitiateBIT_ID() != initiate ||
                command.getCancelBIT_ID() != cancel ||
                command.getClearFaultCode() != faults)
                throw std::runtime_error("full BIT conversion mismatch");
        }
        if (scenario_ != "bit-full" && scenario_ != "bit-ada" &&
            (!command.getInitiateBIT_ID().empty() ||
            !command.getCancelBIT_ID().empty() ||
            !command.getClearFaultCode().empty()))
            throw std::runtime_error("unexpected payload-bearing BIT profile");
        if (scenario_ == "bit-send-throw") throw std::runtime_error("mock BIT send exception");
        if (scenario_ == "bit-command-id" && command.getCommandID() != UINT32_C(0x89abcdef))
            throw std::runtime_error("BIT command ID conversion mismatch");
        emit_status(command.getCommandID(), irmel::CommandState::Accepted,
                    irmel::CannotComply::NotSet, "");
        std::promise<mel::ErrorOr<std::shared_ptr<Return>>> promise;
        auto future = promise.get_future();
        if (scenario_ == "completion-scale")
            return held_request(std::make_shared<Return>(Return::Success), 1);
        if (scenario_ == "bit-fail") {
            promise.set_value(mel::ErrorOr<std::shared_ptr<Return>>{
                std::make_shared<Return>(Return::Fail)});
        } else if (scenario_ == "bit-unknown-return") {
            promise.set_value(mel::ErrorOr<std::shared_ptr<Return>>{
                std::make_shared<Return>(static_cast<Return>(99U))});
        } else if (scenario_ == "bit-reject") {
            promise.set_value(mel::ErrorOr<std::shared_ptr<Return>>{
                mel::Error{mel::ErrorCode::InvalidParameters, "invalid BIT command"}});
        } else if (scenario_ == "bit-reject-long") {
            promise.set_value(mel::ErrorOr<std::shared_ptr<Return>>{
                mel::Error{mel::ErrorCode::InvalidParameters, long_rejection_description()}});
        } else if (scenario_ == "bit-null-result") {
            promise.set_value(mel::ErrorOr<std::shared_ptr<Return>>{std::shared_ptr<Return>{}});
        } else if (scenario_ == "bit-future-throw") {
            promise.set_exception(std::make_exception_ptr(
                std::runtime_error{"mock BIT future exception"}));
        } else if (scenario_ == "bit-delayed" || scenario_ == "bit-lifetime") {
            if (producer_.joinable()) throw std::logic_error("only one delayed request supported");
            producer_.start([this, promise = std::move(promise)]() mutable {
                std::unique_lock lock{mutex_};
                (void)ready_.wait_for(lock, std::chrono::milliseconds{40},
                                      [this] { return release_; });
                lock.unlock();
                record("bit_completed");
                promise.set_value(mel::ErrorOr<std::shared_ptr<Return>>{
                    std::make_shared<Return>(Return::Success)});
            });
        } else {
            promise.set_value(mel::ErrorOr<std::shared_ptr<Return>>{
                std::make_shared<Return>(Return::Success)});
        }
        return future;
    }
    mel::RequestFor<mel::CalibrationConfiguration> send(irmel::CalibrationConfigurationCmd command) override
    { return calibration_.send(scenario_, *this, command); }
    mel::RequestFor<mel::CalibrationStatus> send(irmel::CalibrationStatusCmd command) override
    {
        if (!enabled_ && scenario_.rfind("calstatus-", 0U) == 0U)
            throw std::logic_error("CalibrationStatusCmd sent before C2 enable");
        return calibration_status_.send(scenario_, *this, command);
    }
    mel::RequestFor<irmel::CameraCommandResp> send(irmel::CameraCommand command) override
    {
        if (!enabled_ && scenario_.rfind("camera-", 0U) == 0U)
            throw std::logic_error("CameraCommand sent before C2 enable");
        return camera_.send(scenario_, 6U, *this, command);
    }
    mel::RequestFor<irmel::CameraProtectCmdResp> send(irmel::CameraProtectCmd command) override
    {
        if (!enabled_ && scenario_.rfind("protect-", 0U) == 0U)
            throw std::logic_error("CameraProtectCmd sent before C2 enable");
        return protect_.send(scenario_, *this, command);
    }
    mel::RequestFor<irmel::EraseCommandType> send(irmel::EraseCommand command) override
    {
        c2_send_boundary(11U);
        {
            std::lock_guard lock{erase_mutex};
            ++erase_sends;
            erase_seen = true;
            erase_last[0] = command.getCommandID();
            erase_last[1] = static_cast<std::uint32_t>(command.getEraseCommandType());
        }
        record("c2_erase_sent");
        if (scenario_ == "erase-send-throw") throw std::runtime_error{"mock erase send exception"};
        if (scenario_ == "erase-invalid-future") return {};
        auto response = command.getEraseCommandType();
        if (scenario_.rfind("erase-response-", 0U) == 0U)
            response = static_cast<irmel::EraseCommandType>(std::stoul(scenario_.substr(15U)));
        auto value = std::make_shared<irmel::EraseCommandType>(response);
        if (scenario_ == "erase-held") return held_request(std::move(value), 11U);
        using Result = mel::ErrorOr<std::shared_ptr<irmel::EraseCommandType>>;
        std::promise<Result> promise;
        auto future = promise.get_future();
        if (scenario_ == "erase-reject")
            promise.set_value(Result{mel::Error{mel::ErrorCode::InvalidParameters, "erase rejected"}});
        else if (scenario_ == "erase-reject-nul")
            promise.set_value(Result{mel::Error{mel::ErrorCode::InvalidParameters, std::string{"a\0b", 3U}}});
        else if (scenario_ == "erase-reject-utf8")
            promise.set_value(Result{mel::Error{mel::ErrorCode::InvalidParameters, std::string{"\xff"}}});
        else if (scenario_ == "erase-reject-long")
            promise.set_value(Result{mel::Error{mel::ErrorCode::InsufficientResources, long_rejection_description()}});
        else if (scenario_ == "erase-unknown-error")
            promise.set_value(Result{mel::Error{static_cast<mel::ErrorCode>(99)}});
        else if (scenario_ == "erase-null")
            promise.set_value(Result{std::shared_ptr<irmel::EraseCommandType>{}});
        else if (scenario_ == "erase-future-throw")
            promise.set_exception(std::make_exception_ptr(std::runtime_error{"mock erase future exception"}));
        else if (scenario_.rfind("erase-", 0U) != 0U)
            promise.set_value(Result{mel::Error{mel::ErrorCode::Unsupported}});
        else promise.set_value(Result{std::move(value)});
        return future;
    }
    /* IRMEL-ADA-008 deterministic C2 SystemTrackDataResponse fixture (send
     * family 12). Scenarios not named "c2-sys-*" keep the pre-existing
     * Unsupported behavior. "c2-sys-derived" derives CommandState from the
     * input requestId and CannotComply from trackId (raw, including unknown
     * values) and selects the reason text from the range code. */
    mel::RequestFor<irmel::CommandStatus> send(irmel::SystemTrackDataResponse response) override
    {
        c2_send_boundary(12U);
        record_c2_system_response(response);
        record("c2_system_track_data_response_sent");
        const bool owned = scenario_.rfind("c2-sys-", 0U) == 0U;
        if (!owned) return unsupported_request<irmel::CommandStatus>();
        if (!enabled_) throw std::logic_error("C2 SystemTrackDataResponse sent before C2 enable");
        if (scenario_ == "c2-sys-send-throw")
            throw std::runtime_error{"mock C2 system response send exception"};
        if (scenario_ == "c2-sys-invalid-future") return {};
        auto status = std::make_shared<irmel::CommandStatus>();
        status->setCommandID(response.getCommandID());
        status->setState(irmel::CommandState::Accepted);
        status->setReasonID(irmel::CannotComply::NotSet);
        status->setReasonDescription("C2 system response accepted \xC2\xB5");
        if (scenario_ == "c2-sys-derived") {
            status->setState(static_cast<irmel::CommandState>(response.getRequestId()));
            status->setReasonID(static_cast<irmel::CannotComply>(response.getTrackId()));
            const double code = response.getRange();
            if (code == 1.0) status->setReasonDescription(long_rejection_description());
            else if (code == 2.0) status->setReasonDescription(std::string{"bad\xC3\x28"});
            else if (code == 3.0) status->setReasonDescription(std::string{"a\0b", 3U});
            else if (code == 4.0) status->setReasonDescription(std::string{});
            else status->setReasonDescription("C2 derived \xC2\xB5");
        }
        if (scenario_ == "c2-sys-held" || scenario_ == "c2-sys-mixed")
            return held_request(std::move(status), 12U);
        using Result = mel::ErrorOr<std::shared_ptr<irmel::CommandStatus>>;
        std::promise<Result> promise;
        auto future = promise.get_future();
        if (scenario_ == "c2-sys-reject")
            promise.set_value(Result{mel::Error{mel::ErrorCode::InvalidParameters,
                                                "C2 system response rejected \xC2\xB5"}});
        else if (scenario_ == "c2-sys-reject-long")
            promise.set_value(Result{mel::Error{mel::ErrorCode::InsufficientResources,
                                                long_rejection_description()}});
        else if (scenario_ == "c2-sys-reject-utf8")
            promise.set_value(Result{mel::Error{mel::ErrorCode::InvalidParameters, std::string{"\xff"}}});
        else if (scenario_ == "c2-sys-reject-nul")
            promise.set_value(Result{mel::Error{mel::ErrorCode::InvalidParameters, std::string{"a\0b", 3U}}});
        else if (scenario_ == "c2-sys-unknown-error")
            promise.set_value(Result{mel::Error{static_cast<mel::ErrorCode>(99)}});
        else if (scenario_ == "c2-sys-null")
            promise.set_value(Result{std::shared_ptr<irmel::CommandStatus>{}});
        else if (scenario_ == "c2-sys-future-throw")
            promise.set_exception(std::make_exception_ptr(
                std::runtime_error{"mock C2 system response future exception"}));
        else promise.set_value(Result{std::move(status)});
        return future;
    }
    mel::RequestFor<Return> send(irmel::ConfigSetCommand command) override
    {
        record("config_set_sent");
        if (!enabled_) throw std::logic_error("ConfigSet sent before enable");
        if (scenario_ == "config-full" &&
            (command.getCommandID() != 0xfedcba98U ||
             command.getSystemTime() != std::chrono::nanoseconds{-1234567890123LL} ||
             command.getConfig() != "configuration-\xE2\x82\xAC"))
            throw std::runtime_error("ConfigSet conversion mismatch");
        if (scenario_ == "config-empty" &&
            (command.getCommandID() != 0U || command.getSystemTime().count() != 0 ||
             !command.getConfig().empty()))
            throw std::runtime_error("empty ConfigSet conversion mismatch");
        if (scenario_ == "config-positive" &&
            (command.getCommandID() != 0x80000000U ||
             command.getSystemTime() != std::chrono::nanoseconds{9876543210LL} ||
             command.getConfig() != "positive"))
            throw std::runtime_error("positive ConfigSet conversion mismatch");
        if (scenario_ == "config-fail")
            emit_status(command.getCommandID(), irmel::CommandState::Rejected,
                        irmel::CannotComply::InvalidInputParameter,
                        "invalid configuration payload");
        else
            emit_status(command.getCommandID(), irmel::CommandState::Accepted,
                        irmel::CannotComply::NotSet, "");
        std::promise<mel::ErrorOr<std::shared_ptr<Return>>> promise;
        if (scenario_ == "config-fail")
            promise.set_value(mel::ErrorOr<std::shared_ptr<Return>>{
                std::make_shared<Return>(Return::Fail)});
        else if (scenario_ == "config-reject")
            promise.set_value(mel::ErrorOr<std::shared_ptr<Return>>{
                mel::Error{mel::ErrorCode::InvalidParameters, "invalid configuration"}});
        else
            promise.set_value(mel::ErrorOr<std::shared_ptr<Return>>{
                std::make_shared<Return>(Return::Success)});
        if (scenario_ == "completion-scale")
            return held_request(std::make_shared<Return>(Return::Success), 1);
        return promise.get_future();
    }
    mel::RequestFor<irmel::MFA_Mode> send(irmel::ModeCmd command) override
    {
        c2_send_boundary(0);
        record("mode_sent");
        if (!enabled_) throw std::logic_error("mode sent before enable");
        if (scenario_ == "mode-full") {
            const auto& scan = command.getScanParameters();
            const auto center = scan.getCenter();
            const auto& type = scan.getScanType();
            if (command.getCommandID() != 0x89abcdefU ||
                command.getState() != mel::MFA_State::Operate ||
                command.getMode() != irmel::MFA_Mode::ScanVolumeSched ||
                !scan.getIsDefinedWithRangeAndAltitude() || center.az != 0.25 ||
                center.el != -0.5 || scan.getCentFrameRefEl() != irmel::CoordFrameRef::Aircraft ||
                scan.getCentFrameRefAz() != irmel::CoordFrameRef::Inertial ||
                scan.getScanWidth() != 1.25 || scan.getScanHeight() != 0.75 ||
                type.getContinuousScan() != 1U || type.getReturning() != 2U ||
                type.getAgileScan() != 3U || scan.getScanId() != 0x89abcdefU ||
                scan.getScanRate() != -0.125 || scan.getPreferredRevisitInterval() != 2.5 ||
                scan.getRequiredRevisitInterval() != 3.5 ||
                scan.getMaxRangeOfInterest() != 123456U || scan.getMinRangeOfInterest() != 42U ||
                scan.getElevationScanCenterAltitude() != 7000U ||
                scan.getElevationScanCenterRange() != 9000U ||
                scan.getDegredationType() != irmel::DegradationMethod::REVISIT_DEGRADATION)
                throw std::runtime_error("full ModeCmd conversion mismatch");
        }
        if (scenario_ == "c2-send-throw") throw std::runtime_error("mock send exception");
        if (scenario_ != "mode-full" && scenario_ != "mode-general" &&
            (command.getState() != mel::MFA_State::Operate ||
            command.getMode() != irmel::MFA_Mode::TaskSched ||
            command.getScanParameters().getScanType().getContinuousScan() != 0U ||
            command.getScanParameters().getScanType().getReturning() != 0U ||
            command.getScanParameters().getScanType().getAgileScan() != 0U ||
            command.getScanParameters().getScanId() != 0U))
            throw std::runtime_error("unexpected ModeCmd profile");
        if (scenario_ == "c2-command-id" && command.getCommandID() != UINT32_C(0x89abcdef))
            throw std::runtime_error("command ID conversion mismatch");
        if (scenario_ == "metadata-command-status") {
            emit_status(command.getCommandID(), irmel::CommandState::Rejected,
                        irmel::CannotComply::InvalidInputParameter,
                        long_rejection_description());
        } else {
            emit_status(command.getCommandID(), irmel::CommandState::Received,
                        irmel::CannotComply::NotSet, "");
        }
        std::promise<mel::ErrorOr<std::shared_ptr<irmel::MFA_Mode>>> promise;
        auto future = promise.get_future();
        if (scenario_ == "completion-scale" || scenario_ == "health-common" ||
            scenario_ == "c2-detach056b-held-mode")
            return held_request(std::make_shared<irmel::MFA_Mode>(irmel::MFA_Mode::TaskSched), 0);
        if (scenario_ == "c2-reject") {
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::MFA_Mode>>{
                mel::Error{mel::ErrorCode::InvalidParameters, "invalid task schedule"}});
        } else if (scenario_ == "c2-reject-long") {
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::MFA_Mode>>{
                mel::Error{mel::ErrorCode::InvalidParameters,
                           long_rejection_description()}});
        } else if (scenario_ == "c2-reject-empty") {
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::MFA_Mode>>{
                mel::Error{mel::ErrorCode::InvalidParameters}});
        } else if (scenario_ == "c2-reject-invalid-utf8") {
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::MFA_Mode>>{
                mel::Error{mel::ErrorCode::InvalidParameters, std::string{"bad\xC3\x28", 5}}});
        } else if (scenario_ == "c2-null-result") {
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::MFA_Mode>>{
                std::shared_ptr<irmel::MFA_Mode>{}});
        } else if (scenario_ == "c2-future-throw") {
            promise.set_exception(std::make_exception_ptr(
                std::runtime_error{"mock future exception"}));
        } else if (scenario_ == "c2-delayed" || scenario_ == "c2-lifetime" ||
                   scenario_ == "c2-coexist") {
            if (producer_.joinable()) throw std::logic_error("only one delayed request supported");
            producer_.start(MOCK_C2_MODE_PRODUCER, [this, promise = std::move(promise)]() mutable {
                std::unique_lock lock{mutex_};
                (void)ready_.wait_for(lock, std::chrono::milliseconds{40},
                                      [this] { return release_; });
                lock.unlock();
                record("mode_completed");
                promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::MFA_Mode>>{
                    std::make_shared<irmel::MFA_Mode>(irmel::MFA_Mode::TaskSched)});
            });
        } else if (scenario_ == "mode-full" || scenario_ == "mode-general") {
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::MFA_Mode>>{
                std::make_shared<irmel::MFA_Mode>(command.getMode())});
        } else {
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::MFA_Mode>>{
                std::make_shared<irmel::MFA_Mode>(irmel::MFA_Mode::TaskSched)});
        }
        return future;
    }
    Return registerBuffer(std::shared_ptr<irmel::Buffer> buffer) override
    {
        if (application_registration(scenario_)) return application_registration_.call(scenario_, buffer, false, routes.get());
        return Return::NotSupported; }
    Return unregisterBuffer(std::shared_ptr<irmel::Buffer> buffer) override
    {
        if (application_registration(scenario_)) return application_registration_.call(scenario_, buffer, true, routes.get());
        return Return::NotSupported; }
    Return enable() override
    {
        record("c2_enabled");
        if (selective_fixture()) emit_retained_metadata();
        // IRMEL-ADA-056B public Ada example: a second C2 owner's Enable
        // completes the held KeepAlive without a test-only symbol or sleep.
        if (scenario_ == "c2-detach056b-example")
            (void)mock_completion_release_family(1U, 1U);
        if (channel_lifecycle_fixture(scenario_)) return lifecycle_enable(scenario_);
        standalone_enable_hook();
        if (scenario_ == "c2-enable-fail") return Return::Fail;
        enabled_ = true;
        return Return::Success;
    }
    Return disable() override
    {
        record("c2_disabled");
        enabled_ = false;
        if (standalone_disable_scenario(scenario_)) return standalone_disable(scenario_, 2U, *routes);
        if (scenario_ == "metadata-nonquiescing-disable") {
            const char *base = std::getenv("AMS_MEL_TEST_METADATA_CALLBACK_BARRIER");
            if (!base) throw std::runtime_error("metadata callback barrier is not configured");
            wait_for_file(std::string{base} + ".entered");
            record("metadata_callback_entered");
            record("disable_returned_with_metadata_callback_active");
        }
        {
            std::lock_guard lock{mutex_};
            release_ = true;
        }
        ready_.notify_all();
        if (scenario_ == "c2-disable-fail" || scenario_ == "c2-detach056b-held-disable-fail")
            return Return::Fail;
        return Return::Success;
    }
    irmel::ChannelCapability getCapabilities() const override
    {
        if (scenario_ == "capability-throw" && capability_calls_++ != 0U)
            throw std::runtime_error("mock capability exception");
        if (scenario_.rfind("capability-", 0U) == 0U) {
            auto capability = rich_channel_capability();
            if (scenario_ == "capability-bad-pixel") capability.setFormat(static_cast<irmel::PixelFormat>(99U));
            else if (scenario_ == "capability-bad-sensor") capability.setSensorTypes({irmel::SensorType::MAXEXCLUSIVE});
            else if (scenario_ == "capability-bad-channel") capability.setChannelTypes(
                {irmel::ChannelType::CommandAndControl, static_cast<irmel::ChannelType>(99U)});
            else if (scenario_ == "capability-bad-metadata") capability.setChannelMetadataCapabilities({static_cast<irmel::ChannelMetadataCapabilityType>(99U)});
            else if (scenario_ == "capability-bad-band") capability.setImageBands({{1U, {{static_cast<irmel::BandType>(99U), 1.0, 2.0}}}});
            else if (scenario_ == "capability-bad-nav") capability.setNavFrames({static_cast<irmel::CoordinateSystemType>(99U)});
            else if (scenario_ == "capability-bad-utf8") capability.setChanID(metadata_id(1U, std::string{"bad\xC3\x28", 5}));
            return capability;
        }
        irmel::ChannelCapability capability;
        if (scenario_ != "c2-channel-capability-wrong")
            capability.setChannelTypes({irmel::ChannelType::CommandAndControl});
        return capability;
    }
    Return registerMetadataCallback(std::function<void(irmel::Channel&, const irmel::ChannelCommsTestRep *const)> callback) override
    {
        auto installed = std::make_shared<const CommonCommsCallback>(std::move(callback));
        comms_callback_.store(installed);
        if (selective_fixture()) {
            record("c2_select_comms");
            const irmel::ChannelCommsTestRep report{91U, 92U};
            (*installed)(*this, &report);
        }
        if (scenario_.rfind("c2-comms-r1-", 0U) == 0U) {
            record("c2_comms_r1_registration");
            irmel::ChannelCommsTestRep first{0x80000001U, 0xffffffffU};
            (*installed)(*this, &first);
            auto hook = common_comms_reentry.exchange(nullptr);
            if (!hook) std::abort();
            hook();
            irmel::ChannelCommsTestRep second{0xffffffffU, 0x80000000U};
            (*installed)(*this, &second);
            record("c2_comms_r1_registration_returning");
            if (scenario_.find("unknown-throw") != std::string::npos) throw 17;
            if (scenario_.find("throw") != std::string::npos)
                throw std::runtime_error("C2 comms registration exception");
            if (scenario_.find("refuse") != std::string::npos) return Return::NotSupported;
            if (scenario_.find("fail") != std::string::npos) return Return::Fail;
        }
        if (common_metadata_scenario(scenario_)) routes->install(2U, self, installed);
        if (scenario_ == "comms-register-retain-fail") return Return::Fail;
        return Return::Success;
    }
    Return registerMetadataCallback(std::function<void(irmel::Channel&, const mel::BIT_Configuration *const)> callback) override
    {
        bit_configuration_callback_ = std::move(callback);
        if (selective_fixture()) {
            return selective_metadata_registration(1U, rich_bit_configuration(), bit_configuration_callback_);
        }
        if (scenario_ == "metadata-rich" || scenario_ == "metadata-overflow") {
            auto value = rich_bit_configuration(); bit_configuration_callback_(*this, &value);
        } else if (scenario_ == "metadata-malformed") {
            auto value = rich_bit_configuration();
            value.addBIT_Type(mel::BIT_Type{metadata_id(1U, std::string{"bad\xC3\x28", 5}),
                mel::BIT_ControlInterface::NotSet, {}, {}, std::chrono::nanoseconds{0}});
            bit_configuration_callback_(*this, &value);
        }
        return Return::Success;
    }
    Return registerMetadataCallback(std::function<void(irmel::Channel&, const irmel::CommandStatus *const)> callback) override
    {
        command_status_callback_ = std::move(callback);
        if (selective_fixture()) {
            irmel::CommandStatus value;
            value.setCommandID(71U);
            value.setState(irmel::CommandState::Accepted);
            value.setReasonDescription("selected command status");
            return selective_metadata_registration(2U, value, command_status_callback_);
        }
        if (scenario_ == "metadata-register-fail") {
            irmel::CommandStatus value; value.setCommandID(77U); value.setState(irmel::CommandState::Accepted);
            record("retained_metadata_callback_invoked");
            if (bit_configuration_callback_) bit_configuration_callback_(*this, nullptr);
            return Return::Fail;
        }
        if (scenario_ == "metadata-overflow") {
            emit_status(1U, irmel::CommandState::Accepted, irmel::CannotComply::NotSet, "");
            emit_status(2U, irmel::CommandState::Cancelled, irmel::CannotComply::Cancelled, "cancelled");
        }
        if (scenario_ == "metadata-command-states") {
            emit_status(0x80000001U, irmel::CommandState::Accepted,
                        irmel::CannotComply::NotSet, "");
            emit_status(0x80000002U, irmel::CommandState::Rejected,
                        irmel::CannotComply::InvalidInputParameter,
                        long_rejection_description());
            emit_status(0x80000003U, irmel::CommandState::Cancelled,
                        irmel::CannotComply::Cancelled, "cancelled");
            emit_status(0x80000004U, irmel::CommandState::Received,
                        irmel::CannotComply::NotSet, "");
        }
        if (scenario_ == "metadata-malformed") {
            emit_status(3U, static_cast<irmel::CommandState>(99U), irmel::CannotComply::NotSet, "");
            emit_status(4U, irmel::CommandState::Accepted, irmel::CannotComply::NotSet, std::string{"bad\xC3\x28",5});
            emit_status(5U, irmel::CommandState::Cancelled, irmel::CannotComply::Cancelled, "valid");
        }
        return Return::Success;
    }
    Return registerMetadataCallback(CalibrationCallback callback) override
    {
        if (selective_fixture()) {
            record("c2_select_calibration_configuration");
            return calibration_.register_callback("calibration-callback-rich", *this, std::move(callback));
        }
        return calibration_.register_callback(scenario_, *this, std::move(callback));
    }
    Return registerMetadataCallback(
        std::function<void(irmel::Channel&, const irmel::CameraProtectCmdResp *const)> callback) override
    {
        if (selective_fixture()) {
            record("c2_select_protect");
            return protect_.register_callback("protect-callback-rich", *this, std::move(callback));
        }
        return protect_.register_callback(scenario_, *this, std::move(callback));
    }
    Return registerMetadataCallback(CalibrationStatusCallback callback) override
    {
        if (selective_fixture()) {
            record("c2_select_calibration_status");
            return calibration_status_.register_callback("calstatus-callback-rich", *this, std::move(callback));
        }
        return calibration_status_.register_callback(scenario_, *this, std::move(callback));
    }
    Return registerMetadataCallback(std::function<void(irmel::Channel&, const mel::BIT_Status *const)> callback) override
    {
        bit_status_callback_ = std::move(callback);
        if (selective_fixture()) {
            return selective_metadata_registration(4U, rich_bit_status(), bit_status_callback_);
        }
        if (scenario_ == "metadata-rich") { auto value=rich_bit_status(); bit_status_callback_(*this,&value); }
        if (scenario_ == "metadata-malformed") {
            mel::CompletedBIT bad{metadata_id(1U,"bad result"),std::chrono::nanoseconds{0},static_cast<mel::BIT_Result>(99U),"",{}};
            mel::BIT_Status invalid{{},{bad},{}}; bit_status_callback_(*this,&invalid);
            auto valid=rich_bit_status(); bit_status_callback_(*this,&valid);
        }
        if (scenario_ == "metadata-nonquiescing-disable") {
            producer_.start([this] {
                irmel::CommandStatus value;
                value.setCommandID(88U);
                value.setState(irmel::CommandState::Accepted);
                command_status_callback_(*this, &value);
                record("metadata_callback_returned");
            });
        }
        return Return::Success;
    }
private:
    bool selective_fixture() const noexcept { return scenario_.starts_with("c2-metadata-select"); }

    template<class Value, class Callback>
    Return selective_metadata_registration(unsigned family, const Value& value, const Callback& callback)
    {
        const auto number = std::to_string(family);
        record(("c2_select_register_" + number).c_str());
        callback(*this, &value);
        if ((family == 2U) && scenario_ == "c2-metadata-select-overflow") {
            auto second = value;
            if constexpr (std::is_same_v<Value, irmel::CommandStatus>) second.setCommandID(72U);
            callback(*this, &second);
            callback(*this, nullptr);
        }
        if (const auto hook = c2_metadata_hook.exchange(nullptr)) hook(family);
        record(("c2_select_return_" + number).c_str());
        const auto suffix = "-" + number;
        if (scenario_ == "c2-metadata-select-fail" + suffix) return Return::NotSupported;
        if (scenario_ == "c2-metadata-select-throw" + suffix)
            throw std::runtime_error{"C2 selected registration exception"};
        if (scenario_ == "c2-metadata-select-unknown" + suffix) throw family;
        if (scenario_ == "c2-metadata-select-allocation" + suffix) throw std::bad_alloc{};
        return Return::Success;
    }

    void emit_retained_metadata()
    {
        if (bit_configuration_callback_) {
            const auto value = rich_bit_configuration();
            bit_configuration_callback_(*this, &value);
            record("c2_select_late_1");
        }
        if (command_status_callback_) {
            emit_status(99U, irmel::CommandState::Accepted, irmel::CannotComply::NotSet, "late");
            record("c2_select_late_2");
        }
        if (bit_status_callback_) {
            const auto value = rich_bit_status();
            bit_status_callback_(*this, &value);
            record("c2_select_late_4");
        }
    }

    void emit_status(std::uint32_t id, irmel::CommandState state,
                     irmel::CannotComply reason, std::string description)
    {
        if (!command_status_callback_) return;
        irmel::CommandStatus value; value.setCommandID(id); value.setState(state);
        value.setReasonID(reason); value.setReasonDescription(description);
        command_status_callback_(*this, &value);
    }
    std::string scenario_;
    bool enabled_{};
    std::mutex mutex_;
    std::condition_variable ready_;
    bool release_{};
    RetirableProducer producer_;
    std::function<void(irmel::Channel&, const mel::BIT_Configuration *const)> bit_configuration_callback_;
    std::function<void(irmel::Channel&, const irmel::CommandStatus *const)> command_status_callback_;
    std::function<void(irmel::Channel&, const mel::BIT_Status *const)> bit_status_callback_;
    std::atomic<std::shared_ptr<const CommonCommsCallback>> comms_callback_;
    mutable unsigned capability_calls_{};
    /* No C2 CameraCommandResp callback exists upstream; never fabricated. */
    MockCamera camera_;
    MockCameraProtect protect_;
    MockCalibrationConfiguration calibration_;
    MockCalibrationStatus calibration_status_;
};
#undef C2_UNSUPPORTED_CALLBACK

mel::MFA_Status rich_mfa_status()
{
    mel::MFA_Status value;
    value.setMFAState(mel::MFA_State::Maintenance);
    value.setMFAStateDescription("healthy-\xCE\xB1");
    value.setMFAModeDescription("mode-\xE2\x82\xAC");
    value.setStateTransitionStatus(mel::StateTransitionStatus::Transitioning);
    value.setAbout(mel::About{"model", "serial", "software", "boot", "hardware"});
    mel::ForeignKey location_id{"rack-\xCE\xB2", "aircraft"};
    mel::ForeignKey physical_id{"bay", "platform-\xE2\x82\xAC"};
    mel::ComponentLocation location{1.5, -2.5, 3.5, physical_id};
    mel::Euler orientation; orientation.SetAllAxis(0.1, 0.2, 0.3);
    mel::Euler boresight; boresight.SetAllAxis(-0.4, 0.5, -0.6);
    value.setMFAComponents({
        mel::MFA_Component{metadata_id(0x91U, "component-\xCE\xB3"),
            mel::ComponentState::Operational,
            mel::TemperatureStatus{42.25, mel::TemperatureState::Normal},
            location_id, mel::InstallationDetails{location, orientation, boresight}},
        mel::MFA_Component{metadata_id(0xa1U, "component two"),
            mel::ComponentState::Degraded,
            mel::TemperatureStatus{-12.5, mel::TemperatureState::UnderTemp},
            location_id, mel::InstallationDetails{location, boresight, orientation}}});
    return value;
}

irmel::SubsystemStatusResp rich_subsystem_status()
{
    irmel::SubsystemStatusResp value;
    value.setSubsystemId(0x80000001U); value.setCriticality(7U);
    value.setStatusSeqNum(0xf0000002U); value.setFailureLevel(irmel::Failure::Major);
    value.setSubsystemCount(99U);
    irmel::SubsystemDepInfo one; one.setSubsystemId(0x80000003U);
    one.setCriticality(8U); one.setFailureLevel(irmel::Failure::Critical);
    irmel::SubsystemDepInfo two; two.setSubsystemId(4U);
    two.setCriticality(9U); two.setFailureLevel(irmel::Failure::Available);
    value.setSubsystems({one, two}); value.setCsciCount(88U);
    irmel::SubsystemCSCIInfo first; first.setCsci("flight-\xCE\xB4");
    first.setMode(irmel::CSCIMode::Operational); first.setVersion({1U,2U,3U,4U});
    first.setCriticality(10U); first.setFailureLevel(irmel::Failure::Parametric);
    first.setBIT_report(0x80000005U); first.setConnectionEstablished(true);
    irmel::SubsystemCSCIInfo second; second.setCsci("maintenance");
    second.setMode(irmel::CSCIMode::Maintenance); second.setVersion({5U,6U,7U,8U});
    second.setCriticality(11U); second.setFailureLevel(irmel::Failure::Informational);
    second.setBIT_report(6U); second.setConnectionEstablished(false);
    value.setCSCI({first, second}); return value;
}

mel::MFA_SecurityAuditRecord security_record(unsigned alternative)
{
    mel::MFA_SecurityAuditRecord value;
    value.setSecurityEventID(metadata_id(0xd1U, "event-\xCE\xB5"));
    value.setEventTimestamp(std::chrono::nanoseconds{-987654321});
    value.setSubsystemID(metadata_id(0xe1U, "security subsystem"));
    value.setSecurityArtifacts({
        {metadata_id(0xf1U, "artifact one"), metadata_id(0x81U, "associated one")},
        {metadata_id(0x82U, "artifact two"), metadata_id(0x83U, "associated two")}});
    value.setOutcome(mel::MFA_SecurityAuditRecord::OutcomeEnum::Failure);
    value.setSeverity(mel::MFA_SecurityAuditRecord::SeverityEnum::Warning);
    switch (alternative) {
    case 0: value.setEventType(std::monostate{}); break;
    case 1: { mel::SecurityAuthenticationType event;
        event.setCategory(mel::SecurityAuthenticationType::SecurityAuthenticationEnum::MDF_Authentication);
        event.setDetails("auth-\xCE\xB6"); event.setSubsystemID(metadata_id(1U,"auth subsystem"));
        event.setServiceID(metadata_id(2U,"auth service")); event.setMDF_ID(metadata_id(3U,"auth mdf"));
        value.setEventType(event); break; }
    case 2: value.setEventType(mel::SecurityIntegrityType{
        mel::SecurityIntegrityType::SecurityIntegrityEnum::OtherIntegrityCheck,
        metadata_id(4U,"integrity mdf"), "integrity-\xCE\xB7"}); break;
    case 3: value.setEventType(mel::SecurityFileManagementType{"file-\xCE\xB8",
        mel::SecurityFileManagementType::SecurityFileManagementEnum::OtherFileUpdate,
        metadata_id(5U,"file mdf")}); break;
    case 4: value.setEventType(mel::SecurityKeyManagementType{"key-\xCE\xB9",
        mel::SecurityKeyManagementType::SecurityKeyManagementEnum::CertificateDeletion}); break;
    case 5: value.setEventType(mel::SecuritySystemType{"system-\xCE\xBA",
        mel::SecuritySystemType::SecuritySystemEnum::Fault}); break;
    default: value.setEventType(mel::SecuritySanitizationType{"sanitize-\xCE\xBB",
        mel::SecuritySanitizationType::SecuritySanitizationEnum::ClassifiedDataErase}); break;
    }
    return value;
}

std::function<void()> emit_lf;
extern "C" __attribute__((visibility("default"))) void mock_emit_lf()
{
    auto deliver = emit_lf;
    deliver();
}

class MockHealthStatusChannel final : public irmel::HealthStatusChannel, public MockRouteOwner {
ApplicationRegistration application_registration_;
public:
    explicit MockHealthStatusChannel(std::string scenario) : scenario_{std::move(scenario)} {}
    ~MockHealthStatusChannel() override
    {
        if (scenario_ == "health-detach056c-boundaries") c2_send_boundary(13U);
        if (lf_routed_) emit_lf = {};
        if (lf_) lf_(*this, nullptr); // retained even after refusal or throw
        nuc_.finish(*this, scenario_);
        if (scenario_ == "health-register-partial" && mfa_callback_) {
            auto value=rich_mfa_status(); record("retained_health_callback_invoked");
            mfa_callback_(*this,&value);
        }
        if (scenario_ == "health-metadata-nonquiescing-disable") {
            const char* base=std::getenv("AMS_MEL_TEST_HEALTH_CALLBACK_BARRIER");
            if(!base)std::abort();
            create_file(std::string{base}+".release");
        }
        if(producer_.joinable())producer_.join();
        record("health_channel_destroyed");
    }
    mel::RequestFor<Return> sendKeepAliveRep() override
    {
        c2_send_boundary(1);
        record("keepalive_sent");
        if (scenario_ == "health-keepalive-throw") throw std::runtime_error("Health KeepAlive send failed");
        if (scenario_ == "health-ada-common") return ready_request(std::make_shared<Return>(Return::Success));
        return held_request(std::make_shared<Return>(Return::Success), 1);
    }
    mel::RequestFor<irmel::ChannelCommsTestRep> send(irmel::ChannelCommsTestReq request) override
    {
        if (common_metadata_scenario(scenario_)) return common_comms_.send(scenario_, *this, request);
        c2_send_boundary(2);
        record("comms_sent");
        if (scenario_ == "health-comms-throw") throw std::runtime_error("Health Comms send failed");
        if (request.getCommandID() != 0x80000001U || request.getChannelID() != 0xf0000002U ||
            request.getRequestID() != 0xe0000003U)
            throw std::runtime_error("Health Comms IDs changed");
        if (scenario_ == "health-ada-common")
            return ready_request(std::make_shared<irmel::ChannelCommsTestRep>(
                request.getCommandID(), request.getRequestID()));
        return held_request(std::make_shared<irmel::ChannelCommsTestRep>(
            request.getCommandID(), request.getRequestID()), 2);
    }
    Return registerBuffer(std::shared_ptr<irmel::Buffer> buffer) override {
        if (application_registration(scenario_)) return application_registration_.call(scenario_, buffer, false, routes.get());
        return Return::NotSupported; }
    Return unregisterBuffer(std::shared_ptr<irmel::Buffer> buffer) override {
        if (application_registration(scenario_)) return application_registration_.call(scenario_, buffer, true, routes.get());
        return Return::NotSupported; }
    Return enable() override { enabled_=true;record("health_enabled");if(channel_lifecycle_fixture(scenario_))return lifecycle_enable(scenario_);standalone_enable_hook();if(lf_)publish_lf(++lf_enables_);if(scenario_=="health-detach056c-example") (void)mock_completion_release_family(1U, 1U);if (scenario_.starts_with("health-selective-")) deliver_retained_metadata();return scenario_=="health-enable-fail"?Return::Fail:Return::Success; }
    Return disable() override { enabled_=false;record("health_disabled");if(standalone_disable_scenario(scenario_))return standalone_disable(scenario_,4U,*routes);if(scenario_=="health-metadata-nonquiescing-disable"){const char* base=std::getenv("AMS_MEL_TEST_HEALTH_CALLBACK_BARRIER");if(!base)std::abort();wait_for_file(std::string{base}+".entered");record("disable_returned_with_health_callback_active");}return scenario_ == "common-meta-disable-fail" ? Return::Fail : Return::Success; }
    irmel::ChannelCapability getCapabilities() const override
    {
        auto value = rich_channel_capability();
        value.setChannelTypes({irmel::ChannelType::HealthAndStatus});
        using Type = irmel::ChannelMetadataCapabilityType;
        std::set<Type> types{Type::MFAStatus, Type::BITStatus, Type::SubsystemStatusResp, Type::MFAStatusDetailed};
        if (scenario_.find("lf46-") != std::string::npos && scenario_ != "lf46-absent")
            types.insert(Type::LFStatus);
        value.setChannelMetadataCapabilities(types);
        return value;
    }
    Return registerMetadataCallback(CommonCommsCallback callback) override { return common_comms_.install(scenario_, *this, std::move(callback)); }
    using LFCallback = std::function<void(irmel::Channel&, const irmel::LFStatus*)>;
    LFCallback lf_;
    bool lf_routed_{};
    unsigned lf_enables_{};
    void publish_lf(unsigned index)
    {
        irmel::LFStatus value;
        value.setApertureConfigID(index == 0 ? std::string{"A\0B", 3} :
                                  index == 1 ? "" : index == 2 ? std::string(8192, 'z') : "scope");
        value.setLFID(index == 1 ? UINT32_MAX : index);
        value.setLFStatus(static_cast<irmel::LFStatusEnum>(index == 4 ? 3 : index % 3));
        value.setFault(static_cast<irmel::FaultEnum>(index == 5 ? UINT32_MAX : (index + 2) % 4));
        lf_(*this, &value);
        value.setApertureConfigID("changed");
    }
    Return registerMetadataCallback(LFCallback callback) override
    {
        if (lf_ || scenario_ == "lf46-absent") std::abort();
        if (scenario_.find("lf46-") == std::string::npos) return Return::NotSupported;
        lf_ = std::move(callback);
        publish_lf(0);
        if (scenario_ == "lf46-unsupported") return Return::NotSupported;
        if (scenario_ == "lf46-fail") return Return::Fail;
        if (scenario_ == "lf46-unknown") return static_cast<Return>(77U);
        if (scenario_ == "lf46-throw") throw std::runtime_error("LFStatus registration");
        if (scenario_ == "lf46-reentry") {
            auto hook = registration_reentry.exchange(nullptr);
            if (!hook) std::abort();
            hook();
            publish_lf(1);
        } else if (scenario_ == "lf46-copy" || scenario_ == "lf46-drain" || scenario_ == "lf46-refusal") {
            lf_routed_ = true;
            emit_lf = [this, deliver = lf_] {
                irmel::LFStatus message;
                message.setApertureConfigID(std::string(8192, 'z'));
                deliver(*this, &message);
            };
        } else {
            for (unsigned i = 1; i <= 5; ++i) publish_lf(i);
            lf_(*this, nullptr);
        }
        return Return::Success;
    }
    Return registerMetadataCallback(std::function<void(irmel::Channel&,const mel::MFA_Status*const)> cb) override{mfa_callback_=std::move(cb);if(rich()){auto value=rich_mfa_status();mfa_callback_(*this,&value);}if(scenario_=="health-allocation"){auto value=rich_mfa_status();mfa_callback_(*this,&value);}if(scenario_=="health-malformed"){auto bad=rich_mfa_status();bad.setMFAStateDescription(std::string{"bad\xC3\x28",5});mfa_callback_(*this,&bad);auto good=rich_mfa_status();mfa_callback_(*this,&good);}return selective_registration(1);}
    Return registerMetadataCallback(std::function<void(irmel::Channel&,const mel::BIT_Status*const)> cb) override{bit_callback_=std::move(cb);if(rich()){auto value=rich_bit_status();bit_callback_(*this,&value);}if(scenario_=="health-allocation"){(void)setenv("AMS_MEL_TEST_HEALTH_CALLBACK_FAILURE","allocation",1);auto value=rich_bit_status();bit_callback_(*this,&value);(void)unsetenv("AMS_MEL_TEST_HEALTH_CALLBACK_FAILURE");}return selective_registration(2);}
    Return registerMetadataCallback(std::function<void(irmel::Channel&,const irmel::SubsystemStatusResp*const)> cb) override{subsystem_callback_=std::move(cb);if(scenario_=="health-register-partial")return Return::Fail;if(rich()){auto value=rich_subsystem_status();subsystem_callback_(*this,&value);}return selective_registration(3);}
    Return registerMetadataCallback(std::function<void(irmel::Channel&,const mel::DiscreteStatus*const)> cb) override{discrete_callback_=std::move(cb);if(rich()){std::vector<mel::NameValuePair> pairs{{"duplicate","one"},{"duplicate",""},{"utf8","\xE2\x82\xAC"}};mel::DiscreteStatus value{pairs};discrete_callback_(*this,&value);}return selective_registration(4);}
    Return registerMetadataCallback(std::function<void(irmel::Channel&,const mel::MFA_SecurityAuditRecord*const)> cb) override{security_callback_=std::move(cb);if(rich())for(unsigned i=0;i<7U;++i){auto value=security_record(i);security_callback_(*this,&value);}return selective_registration(5);}
    Return registerMetadataCallback(std::function<void(irmel::Channel&,const mel::MFA_StatusDetailed*const)> cb) override{detailed_callback_=std::move(cb);if(rich()){std::vector<mel::NameValuePair> pairs{{"load","23"},{"load",""},{"label","\xCE\xBC"}};mel::MFA_StatusDetailed value{pairs};detailed_callback_(*this,&value);}if(scenario_=="health-metadata-nonquiescing-disable")producer_=std::thread{[this]{const char* base=std::getenv("AMS_MEL_TEST_HEALTH_CALLBACK_BARRIER");if(!base)std::abort();wait_for_file(std::string{base}+".start");auto value=rich_mfa_status();mfa_callback_(*this,&value);record("health_callback_returned");}};return selective_registration(6);}
    Return registerMetadataCallback(NucCallback cb) override{return nuc_.register_callback(scenario_ == "registration020-lf46-buffer" || scenario_ == "health-selective-independent" ? "nuc-rich" : scenario_,*this,std::move(cb));}
private:
    MockCommonComms common_comms_{4U};
    bool rich()const{return scenario_=="registration020-lf46-buffer"||scenario_=="health-rich"||scenario_=="health-overflow"||scenario_.starts_with("health-selective-");}
    Return selective_registration(unsigned family)
    {
        if (!scenario_.starts_with("health-selective-")) return Return::Success;
        const auto suffix = std::to_string(family);
        record(("health_register_" + suffix).c_str());
        if (family == 1U && scenario_ == "health-selective-concurrent") {
            const char *base = std::getenv("AMS_MEL_TEST_LIFETIME_LOG");
            if (!base) std::abort();
            create_file(std::string{base} + ".entered");
            wait_for_file(std::string{base} + ".release");
        }
        if (scenario_ == "health-selective-refuse-" + suffix) return Return::NotSupported;
        if (scenario_ == "health-selective-throw-" + suffix) throw std::runtime_error("Health registration");
        if (scenario_ == "health-selective-alloc-" + suffix) throw std::bad_alloc{};
        return Return::Success;
    }
    void deliver_retained_metadata()
    {
        const auto deliver = [this](const auto& cb, unsigned family) {
            if (!cb) return;
            record(("health_late_" + std::to_string(family)).c_str());
            cb(*this, nullptr);
        };
        deliver(mfa_callback_, 1);
        deliver(bit_callback_, 2);
        deliver(subsystem_callback_, 3);
        deliver(discrete_callback_, 4);
        deliver(security_callback_, 5);
        deliver(detailed_callback_, 6);
    }
    std::string scenario_;bool enabled_{};std::thread producer_;MockNuc nuc_;
    std::function<void(irmel::Channel&,const mel::MFA_Status*const)> mfa_callback_;
    std::function<void(irmel::Channel&,const mel::BIT_Status*const)> bit_callback_;
    std::function<void(irmel::Channel&,const irmel::SubsystemStatusResp*const)> subsystem_callback_;
    std::function<void(irmel::Channel&,const mel::DiscreteStatus*const)> discrete_callback_;
    std::function<void(irmel::Channel&,const mel::MFA_SecurityAuditRecord*const)> security_callback_;
    std::function<void(irmel::Channel&,const mel::MFA_StatusDetailed*const)> detailed_callback_;
};

irmel::InstrumentationReport rich_instrumentation_report()
{
    irmel::InstrumentationReport value;
    value.setCommandID(0xf1234567U);
    value.setSize(0x89abcdefU);
    value.setTimestamp(std::chrono::nanoseconds{-8765432109LL});
    value.setInstrumentationPriority(irmel::Priority::Debug);
    return value;
}

class MockInstrumentationChannel final : public irmel::InstrumentationChannel, public MockRouteOwner {
public:
    explicit MockInstrumentationChannel(std::string scenario)
        : scenario_{std::move(scenario)} {}
    ~MockInstrumentationChannel() override
    {
        if (scenario_ == "instr-detach056d-boundaries") c2_send_boundary(13U);
        /* The held scenario is released only by its external test controller,
         * never by destruction or by the legacy delayed-scenario condition. */
        if (scenario_ == "instr-lifetime-held" && producer_.joinable() &&
            !held_released_.load(std::memory_order_acquire)) std::abort();
        {
            std::lock_guard lock{mutex_};
            release_ = true;
        }
        ready_.notify_all();
        if (producer_.joinable()) producer_.join();
        record("instrumentation_channel_destroyed");
    }
    mel::RequestFor<Return> sendKeepAliveRep() override
    {
        c2_send_boundary(1);
        record("keepalive_sent");
        if (scenario_ == "keepalive-send-throw") throw std::runtime_error("mock keepalive send exception");
        if (scenario_ == "instr-ada-common" || scenario_ == "common-meta-instrumentation-ada" ||
            (common_metadata_scenario(scenario_) &&
                !comms_lifecycle() && scenario_ != "common-meta-instrumentation-handoff"))
            return ready_request(std::make_shared<Return>(Return::Success));
        return held_request(std::make_shared<Return>(Return::Success), 1);
    }
    mel::RequestFor<irmel::ChannelCommsTestRep> send(irmel::ChannelCommsTestReq request) override
    {
        c2_send_boundary(2);
        record("comms_sent");
        if (common_metadata_scenario(scenario_)) return common_comms_.send(scenario_, *this, request);
        if (scenario_ == "comms-send-throw") throw std::runtime_error("mock comms send exception");
        if (scenario_ == "comms-high-held" &&
            (request.getCommandID() != 0x80000001U ||
             request.getChannelID() != 0xf0000002U ||
             request.getRequestID() != 0xe0000003U))
            throw std::runtime_error("CommsTest request conversion mismatch");
        require_ada_common_high_ids(scenario_, request);
        if (scenario_ == "instr-ada-common")
            return ready_request(std::make_shared<irmel::ChannelCommsTestRep>(
                request.getCommandID(), request.getRequestID()));
        return held_request(std::make_shared<irmel::ChannelCommsTestRep>(
            request.getCommandID(), request.getRequestID()), 2);
    }
    Return registerBuffer(std::shared_ptr<irmel::Buffer> buffer) override
    { return application_buffer(std::move(buffer), false); }
    Return unregisterBuffer(std::shared_ptr<irmel::Buffer> buffer) override
    { return application_buffer(std::move(buffer), true); }
    Return enable() override
    {
        record("instrumentation_enabled");
        if (channel_lifecycle_fixture(scenario_)) return lifecycle_enable(scenario_);
        if (scenario_ == "registration020-enable-failed") return Return::Fail;
        if (scenario_ == "registration020-transient") standalone_enable_hook();
        if (scenario_ == "instr-enable-throw" || scenario_ == "instr-disable035-enable-throw-before")
            throw std::runtime_error("mock Instrumentation enable exception");
        if (scenario_ == "instr-enable-fail") return Return::Fail;
        enabled_ = true;
        if (scenario_ == "instr-detach056d-example") (void)mock_completion_release_family(1U, 1U);
        if (comms_lifecycle()) {
            lifecycle_report(0xe1234567U);
            common_comms_.publish(*this, UINT32_MAX, 0x80000000U);
            standalone_enable_hook();
        }
        if (scenario_ == "common-meta-instrumentation-transient") standalone_enable_hook();
        if (disable035()) {
            lifecycle_report(0xe1234567U);
            standalone_enable_hook();
            record("instrumentation_enable_leaving");
            if (scenario_ == "instr-disable035-enable-throw-after")
                throw std::runtime_error("mock Instrumentation enable exception after effect");
        }
        return Return::Success;
    }
    Return disable() override
    {
        record("instrumentation_disabled");
        if (scenario_ == "registration020-disable-failed") return Return::Fail;
        if (scenario_ == "registration020-transient")
            if (auto hook = disable_reentry.exchange(nullptr)) hook();
        if (scenario_ == "common-meta-instrumentation-sticky" || scenario_ == "common-meta-disable-fail")
            return Return::Fail;
        if (scenario_ == "instr-disable035-throw-before")
            throw std::runtime_error("mock Instrumentation disable exception before effect");
        if (scenario_ == "instr-disable035-fail" || scenario_ == "instr-disable035-sticky-detach" ||
            (scenario_ == "instr-disable035-close-retry" && ++close_disables_ == 1U))
            return Return::Fail;
        if (scenario_ == "instr-disable035-refuse") return Return::NotSupported;
        if (scenario_ == "instr-disable035-not-implemented") return Return::NotImplemented;
        if (scenario_ == "instr-disable035-bad-pointer") return Return::BadPointer;
        if (scenario_ == "instr-disable035-unknown") return static_cast<Return>(77U);
        enabled_ = false;
        if (comms_lifecycle()) {
            lifecycle_report(0xe1234568U);
            common_comms_.publish(*this, 0U, UINT32_MAX);
        }
        if (scenario_ == "common-meta-instrumentation-transient")
            if (auto hook = disable_reentry.exchange(nullptr)) hook();
        if (disable035()) {
            lifecycle_report(0xe1234568U);
            if (auto hook = disable_reentry.exchange(nullptr)) hook();
            record("instrumentation_disable_leaving");
            if (scenario_ == "instr-disable035-throw-after")
                throw std::runtime_error("mock Instrumentation disable exception after effect");
        }
        return Return::Success;
    }
    irmel::ChannelCapability getCapabilities() const override
    {
        if (scenario_ == "registration020-instrumentation-ada-reconcile") application_retained.reset();
        auto value = rich_channel_capability();
        value.setChannelTypes(scenario_ == "instr-capability-wrong" ?
            std::vector<irmel::ChannelType>{irmel::ChannelType::HealthAndStatus} :
            std::vector<irmel::ChannelType>{irmel::ChannelType::Instrumentation});
        value.setChannelMetadataCapabilities(
            {irmel::ChannelMetadataCapabilityType::InstrumentationReport,
             irmel::ChannelMetadataCapabilityType::ChannelCommsTestRep});
        if (common_metadata_scenario(scenario_) || scenario_.starts_with("registration020-"))
            value.setChannelMetadataCapabilities({});
        return value;
    }
    Return registerMetadataCallback(CommonCommsCallback callback) override
    {
        if (!common_metadata_scenario(scenario_) && !buffer_metadata()) return Return::NotSupported;
        return common_comms_.install(scenario_ == "common-meta-instrumentation-handoff" ?
            "common-meta-guarded-typed" : buffer_metadata() ? "common-meta-instrumentation-buffer" : scenario_,
            *this, std::move(callback));
    }
    Return registerMetadataCallback(
        std::function<void(irmel::Channel&,
                           const irmel::InstrumentationReport *const)> cb) override
    {
        if (scenario_ == "instr-register-fail" || scenario_ == "common-meta-instrumentation-report-fail")
            return Return::Fail;
        report_callback_ = std::move(cb);
        record("instrumentation_callback_registered");
        if (scenario_ == "instr-common-metadata" || scenario_ == "instr-disable035-handoff" ||
            scenario_ == "common-meta-instrumentation-handoff") {
            const irmel::InstrumentationReport *borrowed = nullptr;
            if (scenario_ != "instr-common-metadata") {
                detach_payload_ = std::make_unique<irmel::InstrumentationReport>(
                    rich_instrumentation_report());
                borrowed = detach_payload_.get();
            }
            producer_.start([this, borrowed] {
                const char *base = std::getenv("AMS_MEL_TEST_INSTRUMENTATION_CALLBACK_BARRIER");
                if (!base) std::abort();
                wait_for_file(std::string{base} + ".start");
                auto report = rich_instrumentation_report();
                report_callback_(*this, borrowed ? borrowed : &report);
                record("instrumentation_callback_returned");
            });
        }
        /* Synchronous emission from inside registration. */
        if (scenario_ == "instr-rich" || scenario_ == "instr-lifetime" ||
            scenario_ == "instr-lifetime-held") {
            auto value = rich_instrumentation_report();
            report_callback_(*this, &value);
            record("instrumentation_registration_callback_returned");
        }
        if (scenario_ == "instr-overflow")
            for (unsigned index = 0; index < 6U; ++index) {
                auto value = rich_instrumentation_report();
                value.setCommandID(index);
                report_callback_(*this, &value);
            }
        if (scenario_ == "instr-callback-null") report_callback_(*this, nullptr);
        if (scenario_ == "instr-callback-invalid-priority") {
            irmel::InstrumentationReport value;
            value.setInstrumentationPriority(static_cast<irmel::Priority>(7U));
            report_callback_(*this, &value);
        }
        if (scenario_ == "instr-callback-allocation") {
            (void)setenv("AMS_MEL_TEST_INSTRUMENTATION_CALLBACK_FAILURE", "allocation", 1);
            auto value = rich_instrumentation_report();
            report_callback_(*this, &value);
            (void)unsetenv("AMS_MEL_TEST_INSTRUMENTATION_CALLBACK_FAILURE");
        }
        return Return::Success;
    }
    mel::RequestFor<irmel::InstrumentationReport> send(
        irmel::InstrumentationLevelCmd command) override
    {
        record("instrumentation_level_sent");
        if (!enabled_) throw std::logic_error("InstrumentationLevelCmd sent before enable");
        if (scenario_ == "instr-rich" || scenario_ == "instr-lifetime" ||
            scenario_ == "instr-lifetime-held" ||
            scenario_ == "instr-failpoint") {
            /* Rich command fidelity is verified through upstream getters. */
            if (command.getCommandID() != 0xe1234567U ||
                command.getInstrumentationPriority() != irmel::Priority::Debug)
                throw std::runtime_error("InstrumentationLevelCmd conversion mismatch");
        }
        if (scenario_ == "instr-normal-priority" &&
            (command.getCommandID() != 7U ||
             command.getInstrumentationPriority() != irmel::Priority::Normal))
            throw std::runtime_error("Normal InstrumentationLevelCmd conversion mismatch");
        c2_send_boundary(4);
        if (scenario_ == "instr-send-throw")
            throw std::runtime_error("mock Instrumentation send exception");

        auto response = std::make_shared<irmel::InstrumentationReport>(
            rich_instrumentation_report());
        if (scenario_ == "common-meta-instrumentation-pending" ||
            scenario_ == "common-meta-instrumentation-deferred-detach")
            return held_request(std::move(response), 3);
        /* A provider is permitted to invoke metadata callbacks synchronously
         * from inside send(); prove the adapter does not deadlock. */
        if (report_callback_ && (scenario_ == "instr-rich" || scenario_ == "instr-lifetime" ||
                                 scenario_ == "instr-lifetime-held")) {
            auto value = rich_instrumentation_report();
            report_callback_(*this, &value);
            record("instrumentation_send_callback_returned");
        }
        std::promise<mel::ErrorOr<std::shared_ptr<irmel::InstrumentationReport>>> promise;
        auto future = promise.get_future();
        if (scenario_ == "completion-scale" || scenario_ == "instr-disable035-requests" || buffer_metadata())
            return held_request(response, 4);
        if (scenario_ == "instr-reject")
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::InstrumentationReport>>{
                mel::Error{mel::ErrorCode::InvalidState, long_rejection_description()}});
        else if (scenario_ == "instr-unknown-error")
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::InstrumentationReport>>{
                mel::Error{static_cast<mel::ErrorCode>(99U), "unknown"}});
        else if (scenario_ == "instr-null")
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::InstrumentationReport>>{
                std::shared_ptr<irmel::InstrumentationReport>{}});
        else if (scenario_ == "instr-invalid-priority") {
            auto bad = std::make_shared<irmel::InstrumentationReport>();
            bad->setInstrumentationPriority(static_cast<irmel::Priority>(5U));
            promise.set_value(
                mel::ErrorOr<std::shared_ptr<irmel::InstrumentationReport>>{bad});
        } else if (scenario_ == "instr-future-throw")
            promise.set_exception(std::make_exception_ptr(
                std::runtime_error{"mock Instrumentation future exception"}));
        else if (scenario_ == "instr-lifetime-held") {
            const char *setting = std::getenv("AMS_MEL_TEST_INSTRUMENTATION_HOLD");
            if (!setting || !*setting)
                throw std::runtime_error("missing Instrumentation hold controller");
            const std::string base{setting};
            /* Capture the unique path before launching. No observer owns this
             * channel/DSO; only the real future and bridge worker retain it. */
            if (file_exists(base + "/entered") || file_exists(base + "/release") ||
                file_exists(base + "/closed"))
                throw std::runtime_error("stale Instrumentation hold markers");
            producer_.start([this, base, promise = std::move(promise), response]() mutable {
                const int entered = ::open((base + "/entered").c_str(),
                                           O_WRONLY | O_CREAT | O_EXCL, 0600);
                if (entered < 0 || ::close(entered) != 0) std::abort();
                const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds{10};
                while (!file_exists(base + "/release")) {
                    if (std::chrono::steady_clock::now() >= deadline) {
                        std::fputs("Instrumentation hold watchdog: no controller release\n", stderr);
                        std::abort(); // Watchdog failure must never publish success.
                    }
                    std::this_thread::sleep_for(std::chrono::milliseconds{1});
                }
                if (!file_exists(base + "/closed")) {
                    std::fputs("Instrumentation released before public closes\n", stderr);
                    std::abort();
                }
                held_released_.store(true, std::memory_order_release);
                record("instrumentation_completed");
                promise.set_value(
                    mel::ErrorOr<std::shared_ptr<irmel::InstrumentationReport>>{response});
            });
        }
        else if (scenario_ == "instr-lifetime" || scenario_ == "instr-delayed") {
            producer_.start(MOCK_INSTRUMENTATION_PRODUCER, [this, promise = std::move(promise), response]() mutable {
                std::unique_lock lock{mutex_};
                (void)ready_.wait_for(lock, std::chrono::milliseconds{40},
                                      [this] { return release_; });
                lock.unlock();
                record("instrumentation_completed");
                promise.set_value(
                    mel::ErrorOr<std::shared_ptr<irmel::InstrumentationReport>>{response});
            });
        } else promise.set_value(
            mel::ErrorOr<std::shared_ptr<irmel::InstrumentationReport>>{response});
        return future;
    }
    // Handoff fixture only: the controller proves the callback has not yet
    // acquired payload admission. ASan catches a read after detach retires it.
    void retire_detach_payload() { detach_payload_.reset(); }
private:
    bool buffer_metadata() const
    {
        return scenario_ == "registration020-instrumentation-complete" ||
               scenario_ == "registration020-unregister-fail-metadata";
    }
    Return application_buffer(std::shared_ptr<irmel::Buffer> buffer, bool removing)
    {
        if (!scenario_.starts_with("registration020-")) return Return::NotSupported;
        if (enabled_) throw std::logic_error("Instrumentation Buffer operation while Enabled");
        const auto status = application_.call(scenario_, std::move(buffer), removing, routes.get());
        if (buffer_metadata()) {
            lifecycle_report(removing ? 22U : 21U);
            common_comms_.publish(*this, 20U, removing ? 2U : 1U);
        }
        return status;
    }
    bool disable035() const { return scenario_.starts_with("instr-disable035-"); }
    bool comms_lifecycle() const
    {
        return scenario_ == "common-meta-instrumentation-ada" ||
               scenario_ == "common-meta-instrumentation-pending" ||
               scenario_ == "common-meta-instrumentation-deferred-detach" ||
               scenario_ == "common-meta-instrumentation-sticky";
    }
    void lifecycle_report(std::uint32_t command_id)
    {
        if (!report_callback_ || scenario_ == "instr-disable035-handoff") return;
        auto report = rich_instrumentation_report();
        report.setCommandID(command_id);
        report_callback_(*this, &report);
        record("instrumentation_lifecycle_callback_returned");
    }
    std::string scenario_;
    ApplicationRegistration application_;
    std::atomic<bool> enabled_{};
    unsigned close_disables_{};
    bool release_{};
    std::atomic<bool> held_released_{};
    std::mutex mutex_;
    std::condition_variable ready_;
    RetirableProducer producer_;
    std::unique_ptr<irmel::InstrumentationReport> detach_payload_;
    std::function<void(irmel::Channel&, const irmel::InstrumentationReport *const)>
        report_callback_;
    // The fixture's routing table uses pinned ChannelType ordinals, not UUIDs.
    MockCommonComms common_comms_{static_cast<unsigned>(irmel::ChannelType::Instrumentation)};
};

/* Task 029B2 positively implements the @RequiredIfTrack IRSTTrackReport
 * registration, Task 029C adds the @RequiredIfTrackUpdate
 * send(TrackDataUpdate), Task 029D adds the @Optional
 * send(SystemTrackDataResponse), Task 029E adds the @Optional
 * RequestSystemTrackData callback, Task 029F adds the
 * @RequiredIfDetectCandidateObjects CandidateObjectMessage callback, and Task
 * 029G adds the @Optional CandidateObjectPreProcMessage callback.
 *
 * Every published TrackChannel-specific surface is now positively implemented,
 * so there is NO deferred Track surface left and no deferred-call counter.
 * A default Track scenario may still answer Return::NotSupported to the
 * @Optional PreProc registration: that is a legitimate optional refusal, not a
 * violation. */

/* The exact distinctive TrackDataUpdate the Track update tests submit. Every
 * field, including all 21 covariance terms, carries a value that cannot be
 * confused with a default, an adjacent term, or a sign/scale mistake. */
void verify_rich_track_update(const irmel::TrackDataUpdate& value)
{
    const auto fail = [](const char *what) { throw std::runtime_error(what); };
    if (value.getPlatformId() != 0xf1234567U) fail("TrackDataUpdate platformId mismatch");
    if (value.getTrackId() != 0xe2345678U) fail("TrackDataUpdate trackId mismatch");
    if (value.getTrackStatus() != irmel::TrackStatus::Predict)
        fail("TrackDataUpdate trackStatus mismatch");
    if (value.getTimeOfValidity() != -12345.25)
        fail("TrackDataUpdate timeOfValidity mismatch");
    if (value.getTimeOfLastUpdate() != 1700000000.875)
        fail("TrackDataUpdate timeOfLastUpdate mismatch");

    const auto check_id = [&](const mel::UCI_ID& id, std::uint8_t seed,
                              const char *label, const char *what) {
        for (std::size_t index = 0; index < mel::UUID_SIZE; ++index)
            if (id.getUUID()[index] !=
                static_cast<std::uint8_t>(seed + index * 3U)) fail(what);
        if (id.getDescriptiveLabel() != label) fail(what);
    };
    check_id(value.getCapabilityUUID(), 0x10U, "capability-\xCE\xB1",
             "TrackDataUpdate capabilityUUID mismatch");
    check_id(value.getActivityUUID(), 0x40U, "activity-\xCE\xB2",
             "TrackDataUpdate activityUUID mismatch");
    check_id(value.getEntityUUID(), 0x70U, "entity-\xE2\x82\xAC",
             "TrackDataUpdate entityUUID mismatch");

    const auto& position = value.getTrackPosition();
    if (position.getxAxis() != -1.25 || position.getyAxis() != 2.5 ||
        position.getzAxis() != -3.75) fail("TrackDataUpdate trackPosition mismatch");
    const auto& velocity = value.getTrackVelocity();
    if (velocity.getxAxis() != 4.125 || velocity.getyAxis() != -5.25 ||
        velocity.getzAxis() != 6.5) fail("TrackDataUpdate trackVelocity mismatch");

    /* All 21 covariance terms individually, so any swapped pair is caught. */
    if (value.getTrackCovarianceXX() != 1.01) fail("covariance XX mismatch");
    if (value.getTrackCovarianceXY() != 2.02) fail("covariance XY mismatch");
    if (value.getTrackCovarianceXZ() != 3.03) fail("covariance XZ mismatch");
    if (value.getTrackCovarianceXVx() != 4.04) fail("covariance XVx mismatch");
    if (value.getTrackCovarianceXVy() != 5.05) fail("covariance XVy mismatch");
    if (value.getTrackCovarianceXVz() != 6.06) fail("covariance XVz mismatch");
    if (value.getTrackCovarianceYY() != 7.07) fail("covariance YY mismatch");
    if (value.getTrackCovarianceYZ() != 8.08) fail("covariance YZ mismatch");
    if (value.getTrackCovarianceYVx() != 9.09) fail("covariance YVx mismatch");
    if (value.getTrackCovarianceYVy() != 10.10) fail("covariance YVy mismatch");
    if (value.getTrackCovarianceYVz() != 11.11) fail("covariance YVz mismatch");
    if (value.getTrackCovarianceZZ() != 12.12) fail("covariance ZZ mismatch");
    if (value.getTrackCovarianceZVx() != 13.13) fail("covariance ZVx mismatch");
    if (value.getTrackCovarianceZVy() != 14.14) fail("covariance ZVy mismatch");
    if (value.getTrackCovarianceZVz() != 15.15) fail("covariance ZVz mismatch");
    if (value.getTrackCovarianceVxVx() != 16.16) fail("covariance VxVx mismatch");
    if (value.getTrackCovarianceVxVy() != 17.17) fail("covariance VxVy mismatch");
    if (value.getTrackCovarianceVxVz() != 18.18) fail("covariance VxVz mismatch");
    if (value.getTrackCovarianceVyVy() != 19.19) fail("covariance VyVy mismatch");
    if (value.getTrackCovarianceVyVz() != 20.20) fail("covariance VyVz mismatch");
    if (value.getTrackCovarianceVzVz() != 21.21) fail("covariance VzVz mismatch");

    if (value.getManeuverProbability() != 0.625)
        fail("TrackDataUpdate maneuverProbability mismatch");
    if (value.getTrackQuality() != 12.75) fail("TrackDataUpdate trackQuality mismatch");
}

/* The exact distinctive SystemTrackDataResponse the Track response tests
 * submit. Every field, including both AzEl pairs and both published bool
 * values, carries a value that cannot be confused with a default, an adjacent
 * field, or a sign/scale mistake. Every published getter is read exactly once.
 * The az_el_valid/range_valid pair is supplied by the scenario so the
 * false/false combination can be verified with the same distinctive numbers. */
void verify_rich_track_response(const irmel::SystemTrackDataResponse& value,
                                bool az_el_valid, bool range_valid)
{
    const auto fail = [](const char *what) { throw std::runtime_error(what); };
    if (value.getSystemTime() != std::chrono::nanoseconds{-8765432109876LL})
        fail("SystemTrackDataResponse systemTime mismatch");
    if (value.getCommandID() != 0xf1234567U)
        fail("SystemTrackDataResponse commandID mismatch");
    if (value.getRequestId() != 0xe2345678U)
        fail("SystemTrackDataResponse requestId mismatch");
    if (value.getTrackId() != 0xd3456789U)
        fail("SystemTrackDataResponse trackId mismatch");

    if (value.getRange() != 123456.75) fail("SystemTrackDataResponse range mismatch");
    if (value.getRangeRate() != -456.125)
        fail("SystemTrackDataResponse rangeRate mismatch");
    if (value.getRangeError() != 12.5)
        fail("SystemTrackDataResponse rangeError mismatch");
    if (value.getRangeRateError() != -0.875)
        fail("SystemTrackDataResponse rangeRateError mismatch");

    if (value.getAzElValid() != az_el_valid)
        fail("SystemTrackDataResponse AzElValid mismatch");
    if (value.getRangeValid() != range_valid)
        fail("SystemTrackDataResponse rangeValid mismatch");

    /* Both angle pairs individually, so a swapped az/el or a swapped pair is
     * caught. All four values are radians. */
    const AzEl inertial = value.getInertialAzEl();
    if (inertial.az != -1.25 || inertial.el != 0.625)
        fail("SystemTrackDataResponse inertialAzEl mismatch");
    const AzEl error = value.getAzElError();
    if (error.az != 0.03125 || error.el != -0.015625)
        fail("SystemTrackDataResponse AzElError mismatch");
}

/* Distinctive successful provider CommandStatus for SystemTrackDataResponse.
 * It is deliberately different from the TrackDataUpdate status so the two
 * request families can never be confused in a test. */
std::shared_ptr<irmel::CommandStatus> rich_track_response_command_status()
{
    auto status = std::make_shared<irmel::CommandStatus>();
    status->setCommandID(0xa1b2c3d4U);
    status->setState(irmel::CommandState::Accepted);
    status->setReasonID(irmel::CannotComply::NotSet);
    status->setReasonDescription("Track system response accepted \xC2\xB5");
    return status;
}

/* Distinctive successful provider CommandStatus for TrackDataUpdate. */
std::shared_ptr<irmel::CommandStatus> rich_track_command_status()
{
    auto status = std::make_shared<irmel::CommandStatus>();
    status->setCommandID(0xf0e1d2c3U);
    status->setState(irmel::CommandState::Accepted);
    status->setReasonID(irmel::CannotComply::NotSet);
    status->setReasonDescription("Track update accepted \xC2\xB5");
    return status;
}

/* Distinctive rich IRSTTrackReport. Every field carries a value that cannot be
 * confused with a default, an adjacent field, or a sign/scale mistake. */
irmel::IRSTTrackReport rich_track_report()
{
    irmel::IRSTTrackReport report;
    report.setSystemTime(std::chrono::nanoseconds{-1234567890123LL});
    report.setActivityId(0xF1234567U);
    report.setMeasuredNed(mel::NorthEastDown{-1.25, 2.5, -3.75});
    report.setMeasuredIntensity(4.125);
    report.setMeasuredSnr(-5.25);
    report.setFilteredNed(mel::NorthEastDown{6.5, -7.75, 8.875});
    report.setFilteredIntensity(-9.125);
    report.setFilteredSnr(10.25);
    report.setRange(123456.75);
    report.setRangeError(654.5);
    report.setSpatialExtent(0.0125);
    report.setTrackQuality(0.875);
    report.setClutter(-0.5);
    report.setAge(std::chrono::nanoseconds{9876543210LL});
    report.setState(irmel::IrstTrackState::Coast);
    report.setMode(irmel::IrstTrackMode::Stare);
    return report;
}

/* Distinctive rich RequestSystemTrackData. The system time is deliberately
 * negative so a signed/unsigned mistake in the nanosecond carrier cannot pass,
 * and each identifier has its high bit set so a 32-bit narrowing or a
 * field-order swap is detectable. */
irmel::RequestSystemTrackData rich_request_system_track_data()
{
    irmel::RequestSystemTrackData request;
    request.setSystemTime(std::chrono::nanoseconds{-8765432109876LL});
    request.setCommandID(0xC1234567U);
    request.setRequestId(0xD2345678U);
    request.setTrackId(0xE3456789U);
    return request;
}

/* NATIVE-QA-006. The pinned HotRegionTypeEnum is an unscoped enumeration
 * WITHOUT a fixed underlying type. Its values are therefore exactly the
 * smallest bit-field range holding its enumerators, 0..3 ([dcl.enum]/8), and a
 * static_cast of any integer outside that range is undefined behavior
 * ([expr.static.cast]/10). A well-defined provider cannot deliver a fifth
 * value, so no fixture may construct one. These assertions fail to compile if
 * the pinned type ever gains a fixed underlying type or different values, at
 * which point an out-of-domain fixture would become well-defined again. */
template <typename Enum>
concept fixed_underlying_type = requires { Enum{std::underlying_type_t<Enum>{}}; };
static_assert(std::is_enum_v<irmel::HotRegionTypeEnum> &&
              !fixed_underlying_type<irmel::HotRegionTypeEnum>);
static_assert(irmel::HOTREGIONTYPE_INVALID == 0 && irmel::HOTREGIONTYPE_FLARE == 1 &&
              irmel::HOTREGIONTYPE_SOLAR == 2 && irmel::HOTREGIONTYPE_MASK == 3);

/* Every published HotRegionTypeEnum alternative, INVALID included, in
 * declaration order. Each type is written through the published setType
 * setter. Entry i carries geometry 0xF000 + 0x100 * i + 1 .. + 5 (size, top,
 * left, right, bottom): all distinct and above INT16_MAX, so a type/position
 * mix-up, a field swap or a signed 16-bit narrowing cannot pass. */
std::vector<irmel::HotRegion> hot_region_domain()
{
    constexpr std::array kinds{irmel::HOTREGIONTYPE_INVALID, irmel::HOTREGIONTYPE_FLARE,
                               irmel::HOTREGIONTYPE_SOLAR, irmel::HOTREGIONTYPE_MASK};
    std::vector<irmel::HotRegion> regions;
    for (std::size_t index = 0; index < kinds.size(); ++index) {
        const auto base = static_cast<std::uint16_t>(0xF000U + 0x100U * index);
        irmel::HotRegion region;
        region.setType(kinds[index]);
        region.setSize(static_cast<std::uint16_t>(base + 1U));
        region.setTop(static_cast<std::uint16_t>(base + 2U));
        region.setLeft(static_cast<std::uint16_t>(base + 3U));
        region.setRight(static_cast<std::uint16_t>(base + 4U));
        region.setBottom(static_cast<std::uint16_t>(base + 5U));
        regions.push_back(region);
    }
    return regions;
}

/* Distinctive rich CandidateObjectMessage, built through published setters
 * only. Every scalar is unique so a swapped field, a narrowed width, a lost
 * sign, or a float/double confusion cannot pass.
 *
 * numberOfCOs is 3 while the upstream array has 900 slots. Slot 3 carries a
 * recognizable sentinel that the tests assert is NEVER exposed, proving only
 * the meaningful prefix is copied. */
irmel::CandidateObjectMessage rich_candidate_object_message()
{
    irmel::CandidateObjectHeader header;
    header.setNumberOfCOs(3U);
    header.setStackFrameIndex(0xBEEFU);
    /* Exactly representable in binary32, and distinguishable from any double
     * rounding of the same decimal. */
    header.setCFAR(1.5309e-7F);
    header.setValidityFlagBitField(0xA5C3U);
    header.setTOVutcNanoseconds(std::chrono::nanoseconds{-4433221100998877LL});
    header.addHotRegion(irmel::HotRegion{irmel::HOTREGIONTYPE_FLARE,
                                         1111U, 2222U, 3333U, 4444U, 5555U});
    header.addHotRegion(irmel::HotRegion{irmel::HOTREGIONTYPE_SOLAR,
                                         6666U, 7777U, 8888U, 9999U, 10111U});
    header.addHotRegion(irmel::HotRegion{irmel::HOTREGIONTYPE_MASK,
                                         12222U, 13333U, 14444U, 15555U, 16666U});

    irmel::SensorInertialState inertial;
    inertial.setSystemTime(std::chrono::nanoseconds{-1122334455667788LL});
    inertial.setQ_xyzw(irmel::Quaternion{0.125, -0.25, 0.375, -0.5});
    inertial.setQECEF_xyzw(irmel::Quaternion{-0.625, 0.75, -0.875, 1.125});
    inertial.setSensorPosition(irmel::IR_Directional{1234567.25, -2345678.5, 3456789.75});
    inertial.setSensorVelocity(irmel::IR_Directional{-11.125, 22.25, -33.375});
    inertial.setUncertainties(irmel::Uncertainty{0xC0FFEE01U, 0xDEADBE02U});

    std::array<irmel::CandidateObject, irmel::MAX_CANDIDATE_OBJECTS> objects{};
    for (std::uint32_t index = 0; index < 3U; ++index) {
        irmel::CandidateObject object;
        object.setSystemTime(std::chrono::nanoseconds{
            -1000000000000LL - static_cast<std::int64_t>(index) * 7LL});
        object.setDetectionCategory(0x11110000U + index);
        object.setSensorIndex(0x22220000U + index);
        object.setSubpixel(irmel::RowCol{100.5 + index, 200.25 + index});
        object.setIntensity(3000.125 + index);
        object.setSenRelUnit(irmel::IR_Directional{
            0.1 + index, -0.2 - index, 0.3 + index});
        object.setSignalToInterferenceRatio(40.5 + index);
        object.setSignalToNoiseRatio(-50.75 - index);
        objects[index] = object;
    }
    /* Sentinel beyond the meaningful prefix: never exposed when numberOfCOs
     * is 3. Its values are unmistakable. */
    irmel::CandidateObject sentinel;
    sentinel.setSystemTime(std::chrono::nanoseconds{0x7FFFFFFFFFFFFFFFLL});
    sentinel.setDetectionCategory(0xFFFFFFFFU);
    sentinel.setSensorIndex(0xFFFFFFFFU);
    sentinel.setSubpixel(irmel::RowCol{-99999.5, -88888.5});
    sentinel.setIntensity(-77777.5);
    sentinel.setSenRelUnit(irmel::IR_Directional{-66666.5, -55555.5, -44444.5});
    sentinel.setSignalToInterferenceRatio(-33333.5);
    sentinel.setSignalToNoiseRatio(-22222.5);
    objects[3] = sentinel;

    irmel::CandidateObjectMessage message;
    message.setHeader(header);
    message.setInertialState(inertial);
    message.setCandidateObjects(objects);
    return message;
}

/* Distinctive rich CandidateObjectPreProcMessage, built through published
 * setters only. Every scalar is unique so a swapped field, a narrowed width, a
 * lost sign, a float/double confusion, or a row/column transposition cannot
 * pass.
 *
 * The header's numberOfCOs is deliberately 3 while the PreProc VECTOR holds 2
 * entries. The pinned headers publish no invariant tying the two together, so
 * the adapter must preserve both verbatim: the header must still report 3 and
 * the span must still expose exactly 2. A truncating or rejecting adapter
 * fails on this fixture.
 *
 * The two entries deliberately cover edge=false and edge=true. */
irmel::CandidateObjectPreProcMessage rich_candidate_preproc_message()
{
    irmel::CandidateObjectHeader header;
    /* Deliberately NOT equal to the PreProc vector size of 2. */
    header.setNumberOfCOs(3U);
    header.setStackFrameIndex(0xC0DEU);
    /* Exactly representable in binary32 and distinct from the 029F value. */
    header.setCFAR(2.7183e-6F);
    header.setValidityFlagBitField(0x5A3CU);
    header.setTOVutcNanoseconds(std::chrono::nanoseconds{-9988776655443322LL});
    header.addHotRegion(irmel::HotRegion{irmel::HOTREGIONTYPE_SOLAR,
                                         2001U, 2002U, 2003U, 2004U, 2005U});
    header.addHotRegion(irmel::HotRegion{irmel::HOTREGIONTYPE_MASK,
                                         3001U, 3002U, 3003U, 3004U, 3005U});

    /* Top-level message inertial state, distinct from every nested one. */
    irmel::SensorInertialState inertial;
    inertial.setSystemTime(std::chrono::nanoseconds{-5544332211009988LL});
    inertial.setQ_xyzw(irmel::Quaternion{0.0625, -0.125, 0.1875, -0.25});
    inertial.setQECEF_xyzw(irmel::Quaternion{-0.3125, 0.375, -0.4375, 0.5});
    inertial.setSensorPosition(irmel::IR_Directional{7654321.5, -8765432.25, 9876543.125});
    inertial.setSensorVelocity(irmel::IR_Directional{-44.625, 55.75, -66.875});
    inertial.setUncertainties(irmel::Uncertainty{0xBADF00D1U, 0xFEEDBEE2U});

    std::vector<irmel::CandidateObjectPreProc> preprocs;
    for (std::uint32_t index = 0; index < 2U; ++index) {
        const auto step = static_cast<double>(index);
        irmel::CandidateObjectPreProc preproc;
        preproc.setSystemTime(std::chrono::nanoseconds{
            -2000000000000LL - static_cast<std::int64_t>(index) * 13LL});
        preproc.setDetectionCategory(0x33330000U + index);
        preproc.setSensorIndex(0x44440000U + index);
        /* Row and column differ by far more than the per-entry step, so a
         * transposition is unmistakable. */
        preproc.setSubpixel(irmel::RowCol{400.5 + step, 900.25 + step});
        preproc.setIntensity(5000.125 + step);
        preproc.setSenRelUnit(irmel::IR_Directional{
            0.4 + step, -0.5 - step, 0.6 + step});
        preproc.setSignalToInterferenceRatio(60.5 + step);
        preproc.setSignalToNoiseRatio(-70.75 - step);

        /* All nine background samples unique across both entries, with mixed
         * signs and values beyond int8 range, so a width error, a sign loss,
         * or a row/column transposition is caught. Entry 0 uses
         * 1000,-1001,1002 / -1003,1004,-1005 / 1006,-1007,1008 and entry 1
         * offsets every element by 100. */
        std::array<std::array<std::int16_t, 3>, 3> background{};
        for (std::size_t row = 0; row < 3U; ++row)
            for (std::size_t column = 0; column < 3U; ++column) {
                const auto ordinal = static_cast<std::int16_t>(row * 3U + column);
                const auto magnitude = static_cast<std::int16_t>(
                    1000 + ordinal + static_cast<std::int16_t>(index) * 100);
                background[row][column] = (ordinal % 2 == 0)
                    ? magnitude : static_cast<std::int16_t>(-magnitude);
            }
        preproc.setCandidateObjectWithBackground(background);

        preproc.setClutter(-80.375 - step);
        /* Deliberately OUTSIDE the documented 0..1 range: the published setter
         * enforces nothing, so the adapter must not clamp. */
        preproc.setCandidateObjectQuality(1.5 + step);
        preproc.setSirDelta(-90.625 - step);

        /* The PreProc's OWN nested inertial state, distinct from the
         * message-level one and from the other entry's. */
        irmel::SensorInertialState nested;
        nested.setSystemTime(std::chrono::nanoseconds{
            -3344556677889900LL - static_cast<std::int64_t>(index)});
        nested.setQ_xyzw(irmel::Quaternion{
            0.75 + step, -0.8125 - step, 0.875 + step, -0.9375 - step});
        nested.setQECEF_xyzw(irmel::Quaternion{
            -1.0625 - step, 1.125 + step, -1.1875 - step, 1.25 + step});
        nested.setSensorPosition(irmel::IR_Directional{
            111111.5 + step, -222222.25 - step, 333333.125 + step});
        nested.setSensorVelocity(irmel::IR_Directional{
            -77.125 - step, 88.25 + step, -99.375 - step});
        nested.setUncertainties(irmel::Uncertainty{0xA1B2C300U + index,
                                                   0xD4E5F600U + index});
        preproc.setInertialState(nested);

        /* Boolean coverage across the two entries: entry 0 false, entry 1
         * true. */
        preproc.setEdge(index == 1U);
        preproc.setAzSigma(0.03125 + step);
        preproc.setElSigma(-0.015625 - step);
        preproc.setBackgroundNormalizer(123.4375 + step);
        preprocs.push_back(preproc);
    }

    irmel::CandidateObjectPreProcMessage message;
    message.setCandidateObjectHeader(header);
    message.setSensorInertialState(inertial);
    message.setCandidateObjectPreProcs(preprocs);
    return message;
}

class MockTrackChannel final : public irmel::TrackChannel, public MockRouteOwner {
public:
    explicit MockTrackChannel(std::string scenario) : scenario_{std::move(scenario)}
    {}
    ~MockTrackChannel() override
    {
        /* The pending-update producer must be joined before this channel dies;
         * the adapter guarantees this destructor runs only after the request
         * that owns the future has completed. */
        if (update_producer_.joinable()) update_producer_.join();
        if (response_producer_.joinable()) response_producer_.join();
        /* The asynchronous metadata producer must also be quiescent before the
         * channel dies: it is the callback-quiescence boundary for the
         * @Optional RequestSystemTrackData exactly as for the report. */
        if (request_producer_.joinable()) request_producer_.join();
        /* The candidate producer is likewise joined before destruction, so
         * this destructor remains the callback-quiescence boundary for the
         * @RequiredIfDetectCandidateObjects kind too. */
        if (candidate_producer_.joinable()) candidate_producer_.join();
        /* The PreProc producer is joined on the same basis, so this destructor
         * remains the callback-quiescence boundary for the @Optional
         * CandidateObjectPreProcMessage kind too. */
        if (preproc_producer_.joinable()) preproc_producer_.join();
        common_comms_.join_producer();
        record("track_channel_destroyed");
    }
    mel::RequestFor<Return> sendKeepAliveRep() override
    {
        c2_send_boundary(1);
        record("keepalive_sent");
        if (held_typed() && !enabled_) lifecycle_metadata(3U);
        if (scenario_ == "keepalive-send-throw") throw std::runtime_error("mock keepalive send exception");
        if (scenario_ == "track-ada-common" || scenario_ == "common-meta-track-ada")
            return ready_request(std::make_shared<Return>(Return::Success));
        return held_request(std::make_shared<Return>(Return::Success), 1);
    }
    mel::RequestFor<irmel::ChannelCommsTestRep> send(irmel::ChannelCommsTestReq request) override
    {
        c2_send_boundary(2);
        record("comms_sent");
        if (scenario_ == "comms-send-throw") throw std::runtime_error("mock comms send exception");
        if (scenario_ == "comms-high-held" &&
            (request.getCommandID() != 0x80000001U ||
             request.getChannelID() != 0xf0000002U ||
             request.getRequestID() != 0xe0000003U))
            throw std::runtime_error("CommsTest request conversion mismatch");
        require_ada_common_high_ids(scenario_, request);
        if (common_metadata_scenario(scenario_)) return common_comms_.send(scenario_, *this, request);
        if (scenario_ == "track-ada-common")
            return ready_request(std::make_shared<irmel::ChannelCommsTestRep>(
                request.getCommandID(), request.getRequestID()));
        return held_request(std::make_shared<irmel::ChannelCommsTestRep>(
            request.getCommandID(), request.getRequestID()), 2);
    }
    Return registerBuffer(std::shared_ptr<irmel::Buffer> buffer) override
    { return application_buffer(std::move(buffer), false); }
    Return unregisterBuffer(std::shared_ptr<irmel::Buffer> buffer) override
    { return application_buffer(std::move(buffer), true); }
    Return enable() override
    {
        record("track_enabled");
        if (scenario_ == "track-detach056f-example") (void)mock_completion_release_family(1U, 1U);
        if (channel_lifecycle_fixture(scenario_)) return lifecycle_enable(scenario_);
        if (scenario_ == "track-enable-throw" || scenario_ == "track-disable038-enable-throw-before")
            throw std::runtime_error("mock Track enable exception");
        if (scenario_ == "track-enable-fail" || scenario_ == "track-disable038-enable-fail" ||
            scenario_ == "registration020-enable-failed") return Return::Fail;
        enabled_ = true;
        if (track_lifecycle_fixture()) {
            lifecycle_metadata(1U);
            standalone_enable_hook();
            record("track_enable_leaving");
            if (scenario_ == "track-disable038-enable-throw-after")
                throw std::runtime_error("mock Track enable exception after effect");
        }
        return Return::Success;
    }
    Return disable() override
    {
        record("track_disabled");
        if (scenario_ == "common-meta-disable-fail" || scenario_ == "registration020-disable-failed")
            return Return::Fail;
        if (track_lifecycle_fixture()) {
            if (scenario_ == "track-disable038-fail" || scenario_ == "track-disable038-sticky-detach" ||
                scenario_ == "track-disable038-deferred-sticky" ||
                (scenario_ == "track-disable038-close-retry" && ++close_disables_ == 1U))
                return Return::Fail;
            if (scenario_ == "track-disable038-refuse") return Return::NotSupported;
            if (scenario_ == "track-disable038-not-implemented") return Return::NotImplemented;
            if (scenario_ == "track-disable038-bad-pointer") return Return::BadPointer;
            if (scenario_ == "track-disable038-unknown") return static_cast<Return>(77U);
            if (scenario_ == "track-disable038-throw-before")
                throw std::runtime_error("mock Track disable exception before effect");
            enabled_ = false;
            lifecycle_metadata(2U);
            if (auto hook = disable_reentry.exchange(nullptr)) hook();
            record("track_disable_leaving");
            if (scenario_ == "track-disable038-throw-after")
                throw std::runtime_error("mock Track disable exception after effect");
            return Return::Success;
        }
        enabled_ = false;
        /* Deterministic late-callback lifetime coverage: the retained
         * IRSTTrackReport callback is invoked during teardown, after the public
         * metadata owner was closed. The ordered log proves the callback
         * returned before this channel was destroyed. */
        if (scenario_ == "track-report-late" && report_callback_) {
            const auto report = rich_track_report();
            record("track_late_callback_entered");
            report_callback_(*this, &report);
            record("track_late_callback_returned");
        }
        /* The same deterministic late-callback proof for the
         * @RequiredIfDetectCandidateObjects kind: the retained candidate
         * callback is invoked during teardown, after the public metadata owner
         * was closed. The ordered log proves the callback entered and returned
         * strictly before this channel was destroyed. */
        if (scenario_ == "track-candidate-late" && candidate_callback_) {
            const auto message = rich_candidate_object_message();
            record("track_candidate_late_callback_entered");
            candidate_callback_(*this, &message);
            record("track_candidate_late_callback_returned");
        }
        /* The same deterministic late-callback proof for the @Optional
         * CandidateObjectPreProcMessage kind: the retained PreProc callback is
         * invoked during teardown, after the public metadata owner was closed.
         * The ordered log proves the callback entered and returned strictly
         * before this channel was destroyed. */
        if (scenario_ == "track-preproc-late" && preproc_callback_) {
            const auto message = rich_candidate_preproc_message();
            record("track_preproc_late_callback_entered");
            preproc_callback_(*this, &message);
            record("track_preproc_late_callback_returned");
        }
        if (scenario_ == "track-disable-fail") return Return::Fail;
        return scenario_ == "track-disable-fail" ? Return::Fail : Return::Success;
    }
    irmel::ChannelCapability getCapabilities() const override
    {
        if (scenario_ == "track-capability-throw")
            throw std::runtime_error("mock Track capability exception");
        if (scenario_ == "registration020-track-ada-reconcile") application_retained.reset();
        auto value = rich_channel_capability();
        value.setChannelTypes(scenario_ == "track-capability-wrong" ?
            std::vector<irmel::ChannelType>{irmel::ChannelType::HealthAndStatus} :
            std::vector<irmel::ChannelType>{irmel::ChannelType::IRSTTrack});
        /* The advertised metadata set is assembled from one common base plus
         * the two conditionally supported kinds, so the reported capabilities
         * and the registerMetadataCallback answers always agree. Pinned
         * ChannelCapability: channelMetadataCapabilities is "the set of
         * Metadata types that are supported by a channel", and a registration
         * for a kind with no corresponding entry is expected to return
         * Return::NotSupported.
         *
         * - Default / non-PreProc scenarios omit CandidateObjectPreProcMessage
         *   and therefore answer NotSupported when the adapter attempts that
         *   @Optional registration; that refusal must stay non-fatal.
         * - The explicit PreProc scenarios advertise the capability and
         *   positively implement the callback, including the deliberate
         *   conflict/error/exception registration scenarios, which model a
         *   provider that claims the kind and then fails to register it.
         * - CandidateObjectMessage stays separately controlled by its own
         *   advertisement rule, so every pre-existing scenario keeps its exact
         *   previous candidate behavior. */
        std::set<irmel::ChannelMetadataCapabilityType> metadata{
            irmel::ChannelMetadataCapabilityType::IRSTTrackReport,
            irmel::ChannelMetadataCapabilityType::ChannelCommsTestRep};
        if (advertises_candidate_objects())
            metadata.insert(
                irmel::ChannelMetadataCapabilityType::CandidateObjectMessage);
        if (exercises_preproc())
            metadata.insert(
                irmel::ChannelMetadataCapabilityType::CandidateObjectPreProcMessage);
        // The parity fixture also proves common registration does not depend
        // on a ChannelCommsTestRep advertisement.
        if (scenario_ == "common-meta-parity")
            metadata.erase(irmel::ChannelMetadataCapabilityType::ChannelCommsTestRep);
        value.setChannelMetadataCapabilities(metadata);
        return value;
    }
    Return registerMetadataCallback(CommonCommsCallback callback) override
    {
        if (!common_metadata_scenario(scenario_)) return Return::NotSupported;
        return common_comms_.install(scenario_, *this, std::move(callback));
    }

    /* The one positively implemented @Optional Track send. */
    mel::RequestFor<irmel::CommandStatus> send(
        irmel::SystemTrackDataResponse response) override
    {
        if (track_lifecycle_fixture()) c2_send_boundary(19U);
        record("track_system_track_data_response_sent");
        if (!enabled_)
            throw std::logic_error("SystemTrackDataResponse sent before enable");
        if (track_lifecycle_fixture()) {
            auto result = rich_track_response_command_status();
            if (held_typed()) return held_request(std::move(result), 19U);
            return ready_request(std::move(result));
        }
        /* Boolean coverage: the false/false scenario carries exactly the same
           distinctive numbers, so only the two bool values differ. */
        if (scenario_ == "track-response-flags-false")
            verify_rich_track_response(response, false, false);
        else if (scenario_ != "track-response-any" && scenario_ != "completion-scale")
            verify_rich_track_response(response, true, true);
        if (scenario_ == "track-response-send-throw")
            throw std::runtime_error("mock Track response send exception");

        /* A provider may invoke a registered metadata callback synchronously
         * from inside send(); prove the adapter does not deadlock. */
        if (report_callback_ && scenario_ == "track-response-reentrant") {
            const auto report = rich_track_report();
            record("track_response_send_callback_entered");
            report_callback_(*this, &report);
            record("track_response_send_callback_returned");
        }

        std::promise<mel::ErrorOr<std::shared_ptr<irmel::CommandStatus>>> promise;
        auto future = promise.get_future();
        /* IRMEL-ADA-008 mixed C2/Track accounting fixture: the Track overload is
         * held on its own family 5 gate, independently of C2 family 12. */
        if (scenario_ == "completion-scale" || scenario_ == "c2-sys-mixed")
            return held_request(rich_track_response_command_status(), 5);
        if (scenario_ == "track-response-reject")
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::CommandStatus>>{
                mel::Error{mel::ErrorCode::InvalidParameters,
                           std::string(510U, 'x') + "\xE2\x82\xAC" +
                           " Track system response rejected \xC2\xB5"}});
        else if (scenario_ == "track-response-unknown-error")
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::CommandStatus>>{
                mel::Error{static_cast<mel::ErrorCode>(99U), "unknown"}});
        else if (scenario_ == "track-response-null-status")
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::CommandStatus>>{
                std::shared_ptr<irmel::CommandStatus>{}});
        else if (scenario_ == "track-response-bad-state") {
            auto bad = rich_track_response_command_status();
            /* One past Cancelled: upstream declares no MaxExclusive value. */
            bad->setState(static_cast<irmel::CommandState>(5U));
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::CommandStatus>>{bad});
        } else if (scenario_ == "track-response-bad-reason") {
            auto bad = rich_track_response_command_status();
            /* One past Alignment_Maneuver. */
            bad->setReasonID(static_cast<irmel::CannotComply>(47U));
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::CommandStatus>>{bad});
        } else if (scenario_ == "track-response-bad-description") {
            auto bad = rich_track_response_command_status();
            bad->setReasonDescription(std::string{"bad\xC3\x28 utf8"});
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::CommandStatus>>{bad});
        } else if (scenario_ == "track-response-status-rejected") {
            /* A successful future whose CommandStatus state is Rejected. This
             * is NOT an ErrorOr rejection and must stay AMS_MEL_OK. */
            auto rejected = std::make_shared<irmel::CommandStatus>();
            rejected->setCommandID(0xa1b2c3d4U);
            rejected->setState(irmel::CommandState::Rejected);
            rejected->setReasonID(irmel::CannotComply::InvalidInputParameter);
            rejected->setReasonDescription("Track system response rejected \xC2\xB5");
            promise.set_value(
                mel::ErrorOr<std::shared_ptr<irmel::CommandStatus>>{rejected});
        } else if (scenario_ == "track-response-future-throw")
            promise.set_exception(std::make_exception_ptr(
                std::runtime_error{"mock Track response future exception"}));
        else if (scenario_ == "track-response-pending" ||
                 scenario_ == "track-response-detach-fail" ||
                 scenario_ == "track-mixed-requests") {
            /* Deterministic pending completion: the background thread waits on
             * its own test-controlled barrier file rather than on a sleep. The
             * mixed-request scenario uses a separate barrier from the
             * TrackDataUpdate one so each future is released independently. */
            const char *barrier = std::getenv("AMS_MEL_TEST_TRACK_RESPONSE_BARRIER");
            const std::string path = barrier ? barrier : std::string{};
            auto status = rich_track_response_command_status();
            response_producer_.start(MOCK_TRACK_RESPONSE_PRODUCER,
                [path, promise = std::move(promise), status]() mutable {
                    if (!path.empty()) wait_for_file(path);
                    record("track_response_completed");
                    promise.set_value(
                        mel::ErrorOr<std::shared_ptr<irmel::CommandStatus>>{status});
                });
        } else promise.set_value(
            mel::ErrorOr<std::shared_ptr<irmel::CommandStatus>>{
                rich_track_response_command_status()});
        return future;
    }

    /* The one positively implemented @RequiredIfTrackUpdate Track send. */
    mel::RequestFor<irmel::CommandStatus> send(irmel::TrackDataUpdate update) override
    {
        c2_send_boundary(5);
        record("track_data_update_sent");
        if (!enabled_) throw std::logic_error("TrackDataUpdate sent before enable");
        if (track_lifecycle_fixture()) {
            auto result = rich_track_command_status();
            if (held_typed()) return held_request(std::move(result), 5U);
            return ready_request(std::move(result));
        }
        if (scenario_ != "track-update-any" && scenario_ != "track-mixed-requests" &&
            scenario_ != "completion-scale")
            verify_rich_track_update(update);
        if (scenario_ == "track-update-send-throw")
            throw std::runtime_error("mock Track update send exception");

        /* A provider may invoke a registered metadata callback synchronously
         * from inside send(); prove the adapter does not deadlock. */
        if (report_callback_ && scenario_ == "track-update-reentrant") {
            const auto report = rich_track_report();
            record("track_update_send_callback_entered");
            report_callback_(*this, &report);
            record("track_update_send_callback_returned");
        }

        std::promise<mel::ErrorOr<std::shared_ptr<irmel::CommandStatus>>> promise;
        auto future = promise.get_future();
        if (scenario_ == "completion-scale")
            return held_request(rich_track_command_status(), 5);
        if (scenario_ == "track-update-reject")
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::CommandStatus>>{
                mel::Error{mel::ErrorCode::InvalidParameters,
                           std::string(510U, 'x') + "\xE2\x82\xAC" +
                           " Track update rejected \xC2\xB5"}});
        else if (scenario_ == "track-update-unknown-error")
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::CommandStatus>>{
                mel::Error{static_cast<mel::ErrorCode>(99U), "unknown"}});
        else if (scenario_ == "track-update-null-status")
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::CommandStatus>>{
                std::shared_ptr<irmel::CommandStatus>{}});
        else if (scenario_ == "track-update-bad-state") {
            auto bad = rich_track_command_status();
            /* One past Cancelled: upstream declares no MaxExclusive value. */
            bad->setState(static_cast<irmel::CommandState>(5U));
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::CommandStatus>>{bad});
        } else if (scenario_ == "track-update-bad-reason") {
            auto bad = rich_track_command_status();
            /* One past Alignment_Maneuver. */
            bad->setReasonID(static_cast<irmel::CannotComply>(47U));
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::CommandStatus>>{bad});
        } else if (scenario_ == "track-update-bad-description") {
            auto bad = rich_track_command_status();
            bad->setReasonDescription(std::string{"bad\xC3\x28 utf8"});
            promise.set_value(mel::ErrorOr<std::shared_ptr<irmel::CommandStatus>>{bad});
        } else if (scenario_ == "track-update-status-rejected") {
            /* A successful future whose CommandStatus state is Rejected. This
             * is NOT an ErrorOr rejection and must stay AMS_MEL_OK. */
            auto rejected = std::make_shared<irmel::CommandStatus>();
            rejected->setCommandID(0xf0e1d2c3U);
            rejected->setState(irmel::CommandState::Rejected);
            rejected->setReasonID(irmel::CannotComply::InvalidInputParameter);
            rejected->setReasonDescription("Track update parameters rejected \xC2\xB5");
            promise.set_value(
                mel::ErrorOr<std::shared_ptr<irmel::CommandStatus>>{rejected});
        } else if (scenario_ == "track-update-future-throw")
            promise.set_exception(std::make_exception_ptr(
                std::runtime_error{"mock Track update future exception"}));
        else if (scenario_ == "track-update-pending" ||
                 scenario_ == "track-update-detach-fail" ||
                 scenario_ == "track-mixed-requests") {
            /* Deterministic pending completion: the background thread waits on
             * a test-controlled barrier file rather than on a sleep. */
            const char *barrier = std::getenv("AMS_MEL_TEST_TRACK_UPDATE_BARRIER");
            const std::string path = barrier ? barrier : std::string{};
            auto status = rich_track_command_status();
            update_producer_ = std::thread{
                [path, promise = std::move(promise), status]() mutable {
                    if (!path.empty()) wait_for_file(path);
                    record("track_update_completed");
                    promise.set_value(
                        mel::ErrorOr<std::shared_ptr<irmel::CommandStatus>>{status});
                }};
        } else promise.set_value(
            mel::ErrorOr<std::shared_ptr<irmel::CommandStatus>>{
                rich_track_command_status()});
        return future;
    }
    /* The @RequiredIfDetectCandidateObjects CandidateObjectMessage callback is
     * now POSITIVELY implemented, so it is deliberately NOT counted as a
     * deferred-operation violation. The adapter only reaches this override when
     * the scenario advertised the capability. */
    Return registerMetadataCallback(
        std::function<void(irmel::Channel&,
                           const irmel::CandidateObjectMessage *const)> callback)
        override
    {
        record("track_candidate_object_registered");
        if (scenario_ == "track-candidate-register-throw")
            throw std::runtime_error("mock CandidateObjectMessage registration exception");
        /* Advertised-but-refusing providers: the adapter must fail closed on
         * each of these, because the advertisement promised the type. */
        if (scenario_ == "track-candidate-register-not-supported")
            return Return::NotSupported;
        if (scenario_ == "track-candidate-register-fail") return Return::Fail;
        if (scenario_ == "track-candidate-register-unknown")
            return static_cast<Return>(99U);
        if (!callback) return Return::Fail;
        candidate_callback_ = std::move(callback);
        emit_synchronous_candidates();
        return Return::Success;
    }
    /* The @RequiredIfTrack Track report callback. The report is emitted
     * synchronously from inside registration, which is the hardest ordering the
     * facade must survive. */
    Return registerMetadataCallback(
        std::function<void(irmel::Channel&, const irmel::IRSTTrackReport *const)> callback)
        override
    {
        record("track_report_registered");
        if (scenario_ == "track-report-register-throw")
            throw std::runtime_error("mock Track report registration exception");
        if (scenario_ == "track-report-register-fail" || scenario_ == "common-meta-track-report-fail")
            return Return::Fail;
        if (!callback) return Return::Fail;
        report_callback_ = std::move(callback);
        if (scenario_ == "track-common-metadata") {
            request_producer_ = std::thread{[this] {
                const char *base = std::getenv("AMS_MEL_TEST_TRACK_CALLBACK_BARRIER");
                if (!base) std::abort();
                wait_for_file(std::string{base} + ".start");
                const auto report = rich_track_report();
                report_callback_(*this, &report);
                record("track_callback_returned");
            }};
        } else if (!track_lifecycle_fixture()) emit_synchronous_reports();
        return Return::Success;
    }
    /* The @Optional RequestSystemTrackData callback, positively implemented so
     * the inbound request has real positive evidence even though pinned Squall
     * cannot attach a Track channel at all. Like the report callback, the
     * emission happens synchronously from inside registration. */
    Return registerMetadataCallback(
        std::function<void(irmel::Channel&,
                           const irmel::RequestSystemTrackData *const)> callback)
        override
    {
        record("track_request_system_track_data_registered");
        if (scenario_ == "track-request-register-throw")
            throw std::runtime_error("mock RequestSystemTrackData registration exception");
        /* Proves an optional-callback refusal never breaks the required one. */
        if (scenario_ == "track-request-register-not-supported")
            return Return::NotSupported;
        if (scenario_ == "track-request-register-fail") return Return::Fail;
        if (!callback) return Return::Fail;
        request_callback_ = std::move(callback);
        emit_synchronous_requests();
        return Return::Success;
    }
    /* The @Optional CandidateObjectPreProcMessage callback, positively
     * implemented as of task 029G. It is NOT gated on the advertised
     * capability set: the callback's own annotation is @Optional, so the
     * adapter always attempts registration and a NotSupported answer is a
     * legitimate refusal rather than a violation. Every pre-029G scenario
     * reaches the default branch below and answers NotSupported, which must
     * leave Metadata Open succeeding. */
    Return registerMetadataCallback(
        std::function<void(irmel::Channel&,
                           const irmel::CandidateObjectPreProcMessage *const)> callback)
        override
    {
        record("track_candidate_object_preproc_registered");
        if (scenario_ == "track-preproc-register-throw")
            throw std::runtime_error(
                "mock CandidateObjectPreProcMessage registration exception");
        if (scenario_ == "track-preproc-register-fail") return Return::Fail;
        if (scenario_ == "track-preproc-register-unknown")
            return static_cast<Return>(99U);
        /* Every scenario that does not positively exercise this @Optional kind
         * refuses it, exactly as a provider without CandidateObjectPreProc
         * support does. This must stay non-fatal. */
        if (!exercises_preproc() && !track_lifecycle_fixture()) return Return::NotSupported;
        if (!callback) return Return::Fail;
        preproc_callback_ = std::move(callback);
        if (track_lifecycle_fixture()) {
            if (payload_race()) start_payload_race();
            else lifecycle_metadata(0U);
            return Return::Success;
        }
        emit_synchronous_preprocs();
        return Return::Success;
    }
    void retire_detach_payload()
    {
        race_report_.reset();
        race_candidate_.reset();
        record("track_payload_retired");
        common_comms_.retire_detach_payload();
    }

    bool held_typed() const
    { return scenario_ == "track-disable038-requests" || scenario_ == "common-meta-track-requests" || track_buffer_metadata(scenario_); }

    Return application_buffer(std::shared_ptr<irmel::Buffer> buffer, bool removing)
    {
        if (!scenario_.starts_with("registration020-")) return Return::NotSupported;
        if (enabled_) throw std::logic_error("Track Buffer operation while Enabled");
        const auto status = application_.call(scenario_, std::move(buffer), removing, routes.get());
        if (track_buffer_metadata(scenario_)) lifecycle_metadata(removing ? 22U : 21U);
        return status;
    }

    bool track_lifecycle_fixture() const
    {
        return scenario_.starts_with("track-disable038-") || scenario_.starts_with("registration020-") ||
               scenario_ == "common-meta-track-requests" ||
               scenario_ == "common-meta-track-ada" || scenario_ == "common-meta-track-handoff" ||
               scenario_ == "common-meta-track-admitted-copy" || scenario_ == "common-meta-track-deferred-detach" ||
               scenario_ == "common-meta-track-report-fail";
    }
    bool payload_race() const
    {
        return scenario_.starts_with("track-disable038-handoff-") ||
               scenario_ == "track-disable038-admitted-copy" ||
               scenario_ == "common-meta-track-handoff" || scenario_ == "common-meta-track-admitted-copy";
    }

    void start_payload_race()
    {
        const bool fixed = scenario_ == "track-disable038-handoff-fixed";
        if (fixed) race_report_ = std::make_unique<irmel::IRSTTrackReport>(rich_track_report());
        else race_candidate_ = std::make_unique<irmel::CandidateObjectMessage>(rich_candidate_object_message());
        request_producer_ = std::thread{[this, report = race_report_.get(), candidate = race_candidate_.get()] {
            if (report) report_callback_(*this, report);
            else candidate_callback_(*this, candidate);
            record("track_callback_returned");
        }};
    }

    void lifecycle_metadata(std::uint32_t phase)
    {
        if (phase != 0U && track_lifecycle_fixture() && !payload_race())
            common_comms_.publish(*this, UINT32_MAX - phase, 0x80000000U + phase);
        if (!preproc_callback_ || payload_race()) return;
        auto report = rich_track_report();
        report.setActivityId(phase);
        report_callback_(*this, &report);
        const auto candidate = rich_candidate_object_message();
        candidate_callback_(*this, &candidate);
        const auto request = rich_request_system_track_data();
        request_callback_(*this, &request);
        const auto preproc = rich_candidate_preproc_message();
        preproc_callback_(*this, &preproc);
    }

    MockCommonComms common_comms_{static_cast<unsigned>(irmel::ChannelType::IRSTTrack)};
    ApplicationRegistration application_;
    unsigned close_disables_{};
    std::unique_ptr<irmel::IRSTTrackReport> race_report_;
    std::unique_ptr<irmel::CandidateObjectMessage> race_candidate_;
    /* Deterministic scenario-selected synchronous emission from inside
     * registerMetadataCallback. No thread and no sleep is involved. */
    void emit_synchronous_reports()
    {
        if (scenario_ == "track-report-null") {
            record("track_report_emitted_null");
            report_callback_(*this, nullptr);
            return;
        }
        if (scenario_ == "track-report-bad-state") {
            auto report = rich_track_report();
            /* One past Dropped: upstream declares no MaxExclusive value. */
            report.setState(static_cast<irmel::IrstTrackState>(4U));
            record("track_report_emitted_bad_state");
            report_callback_(*this, &report);
            return;
        }
        if (scenario_ == "track-report-bad-mode") {
            auto report = rich_track_report();
            /* One past Stare. */
            report.setMode(static_cast<irmel::IrstTrackMode>(3U));
            record("track_report_emitted_bad_mode");
            report_callback_(*this, &report);
            return;
        }
        if (scenario_ == "track-report-overflow") {
            /* Six reports into a capacity-2 queue proves DROP-INCOMING and
             * FIFO retention of the first two. activity_id counts the arrival
             * order so the retained pair is identifiable. */
            for (std::uint32_t index = 0; index < 6U; ++index) {
                auto report = rich_track_report();
                report.setActivityId(index);
                report_callback_(*this, &report);
            }
            record("track_report_emitted_six");
            return;
        }
        if (scenario_ == "track-report-none") return;
        /* First kind of the deterministic FOUR-kind FIFO scenario. The adapter
         * registers this callback first, so the report is queued first. */
        if (scenario_ == "track-preproc-mixed") {
            const auto report = rich_track_report();
            record("track_preproc_mixed_report_emitted");
            report_callback_(*this, &report);
            return;
        }
        /* Every other 029G PreProc scenario drives its own emission ordering
         * from the PreProc callback, which the adapter registers last, so the
         * shared counters and the shared queue isolate the optional kind
         * exactly. */
        if (exercises_preproc()) return;
        /* The 029E scenarios that exercise the @Optional RequestSystemTrackData
         * payload emit no report, so the shared counters and the shared queue
         * isolate the optional kind exactly. The register-refusal scenarios are
         * deliberately NOT listed: they must still deliver the required report
         * to prove an optional refusal leaves it working. The mixed scenario is
         * listed because its interleave is driven from the request callback,
         * which the adapter registers second. */
        if (scenario_ == "track-request-rich" || scenario_ == "track-request-zero" ||
            scenario_ == "track-request-null" ||
            scenario_ == "track-request-overflow" ||
            scenario_ == "track-request-async" ||
            scenario_ == "track-mixed-requests" ||
            scenario_ == "track-metadata-mixed") return;
        /* Every 029F candidate scenario drives its own emission ordering from
         * the candidate/request callbacks, which the adapter registers after
         * the report callback, so no report is emitted from here. */
        if (advertises_candidate_objects()) return;
        const auto report = rich_track_report();
        record("track_report_emitted_rich");
        report_callback_(*this, &report);
    }

    /* Deterministic scenario-selected synchronous emission of the @Optional
     * RequestSystemTrackData from inside registerMetadataCallback. */
    void emit_synchronous_requests()
    {
        if (scenario_ == "track-request-null") {
            record("track_request_emitted_null");
            request_callback_(*this, nullptr);
            return;
        }
        if (scenario_ == "track-request-overflow") {
            /* Six requests into a capacity-2 queue proves the optional kind
             * obeys the same DROP-INCOMING policy and shares the one queue.
             * requestId counts the arrival order. */
            for (std::uint32_t index = 0; index < 6U; ++index) {
                auto request = rich_request_system_track_data();
                request.setRequestId(index);
                request_callback_(*this, &request);
            }
            record("track_request_emitted_six");
            return;
        }
        if (scenario_ == "track-request-zero") {
            /* A default-constructed request is well formed: upstream declares
             * no field as optional and no value as invalid. */
            const irmel::RequestSystemTrackData request;
            record("track_request_emitted_zero");
            request_callback_(*this, &request);
            return;
        }
        /* The mixed scenario interleaves the required report kind and the
         * optional request kind through the one shared queue, proving both the
         * FIFO order across kinds and that each event carries only its own
         * payload. The report callback is registered first by the adapter. */
        if (scenario_ == "track-metadata-mixed") {
            const auto request = rich_request_system_track_data();
            request_callback_(*this, &request);
            if (report_callback_) {
                const auto report = rich_track_report();
                report_callback_(*this, &report);
            }
            request_callback_(*this, &request);
            record("track_request_emitted_mixed");
            return;
        }
        if (scenario_ == "track-request-rich") {
            const auto request = rich_request_system_track_data();
            record("track_request_emitted_rich");
            request_callback_(*this, &request);
            return;
        }
        /* Third and last kind of the deterministic three-kind FIFO scenario.
         * The report and candidate were already emitted from the earlier
         * registrations, so the resulting queue order is exactly
         * report, candidate, request. */
        if (scenario_ == "track-candidate-mixed") {
            const auto request = rich_request_system_track_data();
            request_callback_(*this, &request);
            record("track_candidate_mixed_request_emitted");
            return;
        }
        /* Third kind of the deterministic FOUR-kind FIFO scenario. The report
         * and the candidate message were already emitted from the earlier
         * registrations, and the PreProc message follows from the last one, so
         * the resulting queue order is exactly
         * report, candidate, request, preproc. */
        if (scenario_ == "track-preproc-mixed") {
            const auto request = rich_request_system_track_data();
            request_callback_(*this, &request);
            record("track_preproc_mixed_request_emitted");
            return;
        }
        /* The cross-mechanism scenario delivers BOTH metadata kinds while two
         * RequestFor futures are outstanding, so a test can prove that inbound
         * metadata never perturbs async request accounting. */
        if (scenario_ == "track-mixed-requests") {
            const auto request = rich_request_system_track_data();
            request_callback_(*this, &request);
            if (report_callback_) {
                const auto report = rich_track_report();
                report_callback_(*this, &report);
            }
            record("track_mixed_metadata_emitted");
            return;
        }
        /* Asynchronous delivery: the request arrives on a separate provider
         * thread strictly AFTER registerMetadataCallback has returned, which is
         * the ordering a real provider uses. The test releases the barrier, so
         * no sleep is involved and the ordering is deterministic. */
        if (scenario_ == "track-request-async") {
            const char *barrier = std::getenv("AMS_MEL_TEST_TRACK_REQUEST_BARRIER");
            const std::string path = barrier ? barrier : std::string{};
            auto callback = request_callback_;
            request_producer_ = std::thread{[this, path, callback]() {
                if (!path.empty()) wait_for_file(path);
                const auto request = rich_request_system_track_data();
                record("track_request_emitted_async");
                callback(*this, &request);
                record("track_request_async_returned");
            }};
            return;
        }
        /* Unlike the required report callback, the optional request emits
         * nothing by default. Every pre-029E scenario must keep observing
         * exactly the events it already expected, so this kind only ever
         * appears when a test explicitly selects it. */
    }

    /* Every scenario that positively exercises the
     * @RequiredIfDetectCandidateObjects callback, including the
     * advertised-but-refusing ones. Anything else keeps its historical
     * advertised set exactly. */
    bool advertises_candidate_objects() const
    {
        /* The four-kind FIFO scenario additionally needs the
         * @RequiredIfDetectCandidateObjects callback registered, so it
         * advertises the capability too. */
        return track_lifecycle_fixture() || scenario_.rfind("track-candidate", 0U) == 0U ||
               scenario_ == "track-preproc-mixed";
    }

    /* Deterministic scenario-selected synchronous emission of
     * CandidateObjectMessage from inside registerMetadataCallback. */
    void emit_synchronous_candidates()
    {
        if (scenario_ == "track-candidate-null") {
            record("track_candidate_emitted_null");
            candidate_callback_(*this, nullptr);
            return;
        }
        if (scenario_ == "track-candidate-too-many") {
            /* One past MAX_CANDIDATE_OBJECTS: the count cannot describe a
             * prefix of the published 900-entry array. */
            auto message = rich_candidate_object_message();
            auto header = message.getHeader();
            header.setNumberOfCOs(901U);
            message.setHeader(header);
            record("track_candidate_emitted_too_many");
            candidate_callback_(*this, &message);
            return;
        }
        if (scenario_ == "track-candidate-hot-region-domain") {
            /* Every well-defined HotRegionTypeEnum value; see
             * hot_region_domain. */
            auto message = rich_candidate_object_message();
            auto header = message.getHeader();
            header.setHotRegions(hot_region_domain());
            message.setHeader(header);
            record("track_candidate_emitted_hot_region_domain");
            candidate_callback_(*this, &message);
            return;
        }
        if (scenario_ == "track-candidate-overflow") {
            /* Six messages into a capacity-2 queue proves this kind obeys the
             * same DROP-INCOMING policy on the same shared queue.
             * stackFrameIndex counts arrival order. */
            for (std::uint16_t index = 0; index < 6U; ++index) {
                auto message = rich_candidate_object_message();
                auto header = message.getHeader();
                header.setStackFrameIndex(index);
                message.setHeader(header);
                candidate_callback_(*this, &message);
            }
            record("track_candidate_emitted_six");
            return;
        }
        if (scenario_ == "track-candidate-mixed") {
            /* Deterministic three-kind FIFO: report, candidate, request. The
             * report callback is registered first and the request callback
             * last, so this ordering is driven from here and from
             * emit_synchronous_requests. */
            if (report_callback_) {
                const auto report = rich_track_report();
                report_callback_(*this, &report);
            }
            const auto message = rich_candidate_object_message();
            candidate_callback_(*this, &message);
            record("track_candidate_emitted_mixed");
            return;
        }
        /* Asynchronous delivery strictly AFTER registerMetadataCallback has
         * returned, on a separate provider thread, which is the ordering a real
         * provider uses. The test releases a barrier file, so no sleep is
         * involved and the ordering stays deterministic. */
        if (scenario_ == "track-candidate-async") {
            const char *barrier = std::getenv("AMS_MEL_TEST_TRACK_CANDIDATE_BARRIER");
            const std::string path = barrier ? barrier : std::string{};
            auto callback = candidate_callback_;
            candidate_producer_ = std::thread{[this, path, callback]() {
                if (!path.empty()) wait_for_file(path);
                const auto message = rich_candidate_object_message();
                record("track_candidate_emitted_async");
                callback(*this, &message);
                record("track_candidate_async_returned");
            }};
            return;
        }
        /* The late-callback and event-lifetime scenarios emit from disable(),
         * after the public metadata owner has been closed. */
        if (scenario_ == "track-candidate-late") return;
        if (scenario_ == "track-candidate-lifetime") {
            const auto message = rich_candidate_object_message();
            record("track_candidate_emitted_lifetime");
            candidate_callback_(*this, &message);
            return;
        }
        if (scenario_ == "track-candidate-rich") {
            const auto message = rich_candidate_object_message();
            record("track_candidate_emitted_rich");
            candidate_callback_(*this, &message);
            return;
        }
        /* Second kind of the deterministic FOUR-kind FIFO scenario. */
        if (scenario_ == "track-preproc-mixed") {
            const auto message = rich_candidate_object_message();
            record("track_preproc_mixed_candidate_emitted");
            candidate_callback_(*this, &message);
            return;
        }
    }

    /* Every scenario that positively exercises the @Optional
     * CandidateObjectPreProcMessage callback. Anything else refuses it with
     * NotSupported, which must remain non-fatal. The register-failure
     * scenarios are handled before this check, so they are deliberately not
     * listed. */
    bool exercises_preproc() const
    { return scenario_.rfind("track-preproc", 0U) == 0U; }

    /* Deterministic scenario-selected synchronous emission of
     * CandidateObjectPreProcMessage from inside registerMetadataCallback. No
     * thread and no sleep is involved. */
    void emit_synchronous_preprocs()
    {
        if (scenario_ == "track-preproc-null") {
            record("track_preproc_emitted_null");
            preproc_callback_(*this, nullptr);
            return;
        }
        if (scenario_ == "track-preproc-hot-region-domain") {
            /* Every well-defined HotRegionTypeEnum value; see
             * hot_region_domain. */
            auto message = rich_candidate_preproc_message();
            auto header = message.getCandidateObjectHeader();
            header.setHotRegions(hot_region_domain());
            message.setCandidateObjectHeader(header);
            record("track_preproc_emitted_hot_region_domain");
            preproc_callback_(*this, &message);
            return;
        }
        if (scenario_ == "track-preproc-overflow") {
            /* Six messages into a capacity-2 queue proves this kind obeys the
             * same DROP-INCOMING policy on the same shared queue.
             * stackFrameIndex counts arrival order. */
            for (std::uint16_t index = 0; index < 6U; ++index) {
                auto message = rich_candidate_preproc_message();
                auto header = message.getCandidateObjectHeader();
                header.setStackFrameIndex(index);
                message.setCandidateObjectHeader(header);
                preproc_callback_(*this, &message);
            }
            record("track_preproc_emitted_six");
            return;
        }
        if (scenario_ == "track-preproc-mixed") {
            /* Deterministic FOUR-kind FIFO: report, candidate, request,
             * preproc. The adapter registers report first, then candidate,
             * then request, then preproc, so the first three were already
             * emitted from their own registrations and this is the last. */
            const auto message = rich_candidate_preproc_message();
            preproc_callback_(*this, &message);
            record("track_preproc_emitted_mixed");
            return;
        }
        /* Asynchronous delivery strictly AFTER registerMetadataCallback has
         * returned, on a separate provider thread, which is the ordering a
         * real provider uses. The test releases a barrier file, so no sleep is
         * involved and the ordering stays deterministic. */
        if (scenario_ == "track-preproc-async") {
            const char *barrier = std::getenv("AMS_MEL_TEST_TRACK_PREPROC_BARRIER");
            const std::string path = barrier ? barrier : std::string{};
            auto callback = preproc_callback_;
            preproc_producer_ = std::thread{[this, path, callback]() {
                if (!path.empty()) wait_for_file(path);
                const auto message = rich_candidate_preproc_message();
                record("track_preproc_emitted_async");
                callback(*this, &message);
                record("track_preproc_async_returned");
            }};
            return;
        }
        /* The late-callback scenario emits from disable(), after the public
         * metadata owner has been closed. */
        if (scenario_ == "track-preproc-late") return;
        if (scenario_ == "track-preproc-lifetime") {
            const auto message = rich_candidate_preproc_message();
            record("track_preproc_emitted_lifetime");
            preproc_callback_(*this, &message);
            return;
        }
        if (scenario_ == "track-preproc-rich") {
            const auto message = rich_candidate_preproc_message();
            record("track_preproc_emitted_rich");
            preproc_callback_(*this, &message);
            return;
        }
    }

    std::string scenario_;
    bool enabled_{};
    std::thread update_producer_;
    RetirableProducer response_producer_;
    std::thread request_producer_;
    std::function<void(irmel::Channel&, const irmel::IRSTTrackReport *const)>
        report_callback_;
    std::function<void(irmel::Channel&, const irmel::RequestSystemTrackData *const)>
        request_callback_;
    std::thread candidate_producer_;
    std::function<void(irmel::Channel&, const irmel::CandidateObjectMessage *const)>
        candidate_callback_;
    std::thread preproc_producer_;
    std::function<void(irmel::Channel&,
                       const irmel::CandidateObjectPreProcMessage *const)>
        preproc_callback_;
};

/* IRMEL-ADA-012 deterministic @RequiredIfIRSTTrackTasking ExecuteTaskAck
 * fixture for the Scheduling mock channel. Scenarios not named "sched-ack-*"
 * model a provider without the conditional callback and answer NotSupported.
 * Every registration attempt is counted separately from the ten remaining
 * unimplemented Scheduling-specific methods, so a test can prove both that the
 * foundation never registers ExecuteTaskAck implicitly and that no exec/send
 * or other Scheduling registration is ever reached. Values are built only
 * through the upstream constructor/setters. */
using ExecuteTaskAckCallback =
    std::function<void(irmel::Channel&, const irmel::ExecuteTaskAck *const)>;

std::mutex ack_registry_mutex;
ExecuteTaskAckCallback ack_active_callback;
irmel::Channel *ack_active_channel{};
unsigned ack_registrations{};
/* A non-quiescing provider thread for "sched-ack-in-flight": deliberately NOT
 * joined by channel destruction, only at provider-library unload. */
std::thread ack_detached_producer;

class MockExecuteTaskAck {
public:
    Return register_callback(const std::string& scenario, irmel::Channel& channel,
                             ExecuteTaskAckCallback callback)
    {
        {
            std::lock_guard lock{ack_registry_mutex};
            ++ack_registrations;
        }
        record("scheduling_execute_task_ack_registration_attempted");
        /* IRMEL-ADA-013: "sched-both-*" also offers ExecuteTaskAck, so both
         * families can be active on one Scheduling channel. */
        if (scenario.rfind("sched-ack-", 0U) != 0U && scenario.rfind("sched-both-", 0U) != 0U &&
            scenario != "sched-abort-delayed" && scenario != "sched-stare-delayed" && scenario != "sched-scan-delayed" && scenario != "sched-track-delayed")
            return Return::NotSupported;
        callback_ = std::move(callback);
        if (scenario == "sched-ack-register-throw")
            throw std::runtime_error("ExecuteTaskAck registration exception");
        if (scenario == "sched-ack-register-unknown") return static_cast<Return>(77U);
        if (scenario == "sched-ack-register-not-implemented") return Return::NotImplemented;
        if (scenario == "sched-ack-register-not-supported") return Return::NotSupported;
        if (scenario == "sched-ack-register-fail") {
            /* A failed registration that still delivers: never queued. */
            irmel::ExecuteTaskAck value{1U, 2U}; callback_(channel, &value);
            return Return::Fail;
        }
        if (scenario == "sched-ack-sync" || scenario == "sched-ack-late" ||
            scenario == "sched-ack-late-closed" || scenario == "sched-both-sync" || scenario == "sched-both-all-events" ||
            scenario == "sched-both-late") {
            /* Synchronous delivery from inside registration, before return:
             * default (both zero), both UINT32_MAX, high bits, then unequal. */
            irmel::ExecuteTaskAck first; callback_(channel, &first);
            irmel::ExecuteTaskAck all{UINT32_MAX, UINT32_MAX}; callback_(channel, &all);
            irmel::ExecuteTaskAck high{0x80000000U, 0x80000001U}; callback_(channel, &high);
            irmel::ExecuteTaskAck unequal{0x00000007U, 0xfffffff0U}; callback_(channel, &unequal);
            record("scheduling_execute_task_ack_sync_delivered");
        } else if (scenario == "sched-ack-detach-fail") {
            irmel::ExecuteTaskAck first{0x11111111U, 0x22222222U}; callback_(channel, &first);
            irmel::ExecuteTaskAck second{0x33333333U, 0x44444444U}; callback_(channel, &second);
        } else if (scenario == "sched-ack-in-flight" || scenario == "sched-both-in-flight") {
            auto copy = callback_;
            auto *target = &channel;
            ack_detached_producer = std::thread{[copy, target] {
                irmel::ExecuteTaskAck value{0xa5a5a5a5U, 0x5a5a5a5aU};
                record("ack_in_flight_callback_entered");
                copy(*target, &value);
                record("ack_in_flight_callback_returned");
            }};
        }
        std::lock_guard lock{ack_registry_mutex};
        ack_active_callback = callback_;
        ack_active_channel = &channel;
        return Return::Success;
    }

    /* From the owning channel destructor: after the bridge closed its owners. */
    void finish(irmel::Channel& channel, const std::string& scenario)
    {
        {
            std::lock_guard lock{ack_registry_mutex};
            if (ack_active_channel == &channel) {
                ack_active_callback = nullptr;
                ack_active_channel = nullptr;
            }
        }
        if ((scenario == "sched-ack-late" || scenario == "sched-ack-late-closed" ||
             scenario == "sched-ack-register-fail" || scenario == "sched-both-late") &&
            callback_) {
            record("late_ack_callback_invoked");
            irmel::ExecuteTaskAck value{0x0badf00dU, 0xfeedfaceU}; callback_(channel, &value);
            record("late_ack_callback_returned");
        }
    }

private:
    ExecuteTaskAckCallback callback_;
};

/* IRMEL-ADA-012 test-only hooks (mock provider, never the bridge).
 * mock_scheduling_ack_deliver invokes the active registered callback on the
 * CALLING thread: mode 0 delivers ExecuteTaskAck{command_id, request_id},
 * mode 1 a null payload. After the callback returns, the provider payload is
 * overwritten with unrelated values and then destroyed, so a snapshot that
 * retained it would be observed as corrupt. Returns 1 when a callback was
 * invoked, 0 when none is registered. mock_scheduling_ack_registrations
 * returns the cumulative number of ExecuteTaskAck registration attempts made
 * by any bridge owner in this process. */
extern "C" __attribute__((visibility("default"))) int mock_scheduling_ack_deliver(
    std::uint32_t command_id, std::uint32_t request_id, unsigned mode)
{
    ExecuteTaskAckCallback callback;
    irmel::Channel *channel{};
    {
        std::lock_guard lock{ack_registry_mutex};
        callback = ack_active_callback;
        channel = ack_active_channel;
    }
    if (!callback || !channel) return 0;
    if (mode == 1U) { callback(*channel, nullptr); return 1; }
    auto value = std::make_unique<irmel::ExecuteTaskAck>(command_id, request_id);
    callback(*channel, value.get());
    value->setCommandID(0x5a5a5a5aU);
    value->setReqId(0xa5a5a5a5U);
    value.reset();
    return 1;
}

extern "C" __attribute__((visibility("default"))) unsigned mock_scheduling_ack_registrations()
{
    std::lock_guard lock{ack_registry_mutex};
    return ack_registrations;
}

/* IRMEL-ADA-013 deterministic @RequiredIfIRSTTrackTasking TaskExecutingRep
 * fixture, fully independent of the ExecuteTaskAck fixture above (own
 * registry, own counter, own detached producer). Scenarios named
 * "sched-rep-*" or "sched-both-*" offer the callback; every other scenario
 * answers NotSupported. Reports are built only through the pinned upstream
 * setters, including deliberately out-of-domain enum values. */
using TaskExecutingCallback =
    std::function<void(irmel::Channel&, const irmel::TaskExecutingRep *const)>;

/* Match the C test's exact dlsym hook type, not just its record layout. */
using MockRep = ams_mel_ir_task_executing_rep_v1;

irmel::TaskExecutingRep build_rep(const MockRep& value)
{
    irmel::TaskExecutingRep rep;
    rep.setCommandID(value.command_id);
    rep.setActivityId(value.activity_id);
    rep.setReqId(value.request_id);
    rep.setTask(static_cast<irmel::Task>(value.task));
    rep.setEstimatedDuration(std::chrono::nanoseconds{value.estimated_duration_ns});
    rep.setTrackId(value.track_id);
    rep.setPrevActivityId(value.previous_activity_id);
    rep.setPrevReqId(value.previous_request_id);
    rep.setPrevTask(static_cast<irmel::Task>(value.previous_task));
    rep.setPrevTaskStatus(static_cast<irmel::TaskCompStatus>(value.previous_task_status));
    return rep;
}

/* Synchronous registration delivery: a default-constructed report, then
 * distinct extremes. Mirrored exactly by the C and Ada tests. */
const MockRep rep_sync[] = {
    {0U, 0U, 0U, 0U, 0, 0, 0U, 0U, 0U, 0U},
    {UINT32_MAX, 0x80000000U, 0x7fffffffU, 10U, INT64_MAX, INT32_MAX, 0xfffffffeU, 0x80000001U,
     16U, 4U},
    {0x80000001U, 0xfffffffeU, 0U, 6U, INT64_MIN, INT32_MIN, 1U, UINT32_MAX, 11U, 1U},
    {7U, 8U, 9U, 3U, -1, -1, 10U, 11U, 2U, 3U}};

std::mutex rep_registry_mutex;
TaskExecutingCallback rep_active_callback;
irmel::Channel *rep_active_channel{};
unsigned rep_registrations{};
/* A non-quiescing provider thread for "sched-rep-in-flight": deliberately NOT
 * joined by channel destruction, only at provider-library unload. */
std::thread rep_detached_producer;

bool rep_scenario(const std::string& scenario)
{
    return scenario.rfind("sched-rep-", 0U) == 0U || scenario.rfind("sched-both-", 0U) == 0U ||
        scenario == "sched-abort-delayed" || scenario == "sched-stare-delayed" || scenario == "sched-scan-delayed" || scenario == "sched-track-delayed";
}

bool rep_sync_scenario(const std::string& scenario)
{
    return scenario == "sched-rep-sync" || scenario == "sched-rep-late" ||
           scenario == "sched-rep-late-closed" || scenario == "sched-both-sync" || scenario == "sched-both-all-events" ||
           scenario == "sched-both-late";
}

class MockTaskExecuting {
public:
    Return register_callback(const std::string& scenario, irmel::Channel& channel,
                             TaskExecutingCallback callback)
    {
        {
            std::lock_guard lock{rep_registry_mutex};
            ++rep_registrations;
        }
        record("scheduling_task_executing_registration_attempted");
        if (!rep_scenario(scenario)) return Return::NotSupported;
        callback_ = std::move(callback);
        if (scenario == "sched-rep-register-throw")
            throw std::runtime_error("TaskExecutingRep registration exception");
        if (scenario == "sched-rep-register-unknown") return static_cast<Return>(77U);
        if (scenario == "sched-rep-register-not-implemented") return Return::NotImplemented;
        if (scenario == "sched-rep-register-not-supported") return Return::NotSupported;
        if (scenario == "sched-rep-register-fail") {
            /* A failed registration that still delivers: never queued. */
            const auto value = build_rep({1U, 2U, 3U, 5U, 4, 5, 6U, 7U, 8U, 1U});
            callback_(channel, &value);
            return Return::Fail;
        }
        if (rep_sync_scenario(scenario)) {
            /* Synchronous delivery from inside registration, before return. */
            for (const auto& value : rep_sync) {
                const auto rep = build_rep(value);
                callback_(channel, &rep);
            }
            record("scheduling_task_executing_sync_delivered");
        } else if (scenario == "sched-rep-detach-fail") {
            const auto first = build_rep({0x11111111U, 1U, 2U, 1U, 3, 4, 5U, 6U, 7U, 2U});
            const auto second = build_rep({0x33333333U, 8U, 9U, 2U, 10, 11, 12U, 13U, 14U, 3U});
            callback_(channel, &first);
            callback_(channel, &second);
        } else if (scenario == "sched-rep-in-flight" || scenario == "sched-both-in-flight") {
            auto copy = callback_;
            auto *target = &channel;
            rep_detached_producer = std::thread{[copy, target] {
                const auto value = build_rep({0xa5a5a5a5U, 1U, 2U, 9U, 3, 4, 5U, 6U, 8U, 1U});
                record("rep_in_flight_callback_entered");
                copy(*target, &value);
                record("rep_in_flight_callback_returned");
            }};
        }
        std::lock_guard lock{rep_registry_mutex};
        rep_active_callback = callback_;
        rep_active_channel = &channel;
        return Return::Success;
    }

    /* From the owning channel destructor: after the bridge closed its owners. */
    void finish(irmel::Channel& channel, const std::string& scenario)
    {
        {
            std::lock_guard lock{rep_registry_mutex};
            if (rep_active_channel == &channel) {
                rep_active_callback = nullptr;
                rep_active_channel = nullptr;
            }
        }
        if ((scenario == "sched-rep-late" || scenario == "sched-rep-late-closed" ||
             scenario == "sched-rep-register-fail" || scenario == "sched-both-late") &&
            callback_) {
            record("late_rep_callback_invoked");
            const auto value = build_rep({0x0badf00dU, 1U, 2U, 3U, 4, 5, 6U, 7U, 8U, 4U});
            callback_(channel, &value);
            record("late_rep_callback_returned");
        }
    }

private:
    TaskExecutingCallback callback_;
};

/* IRMEL-ADA-013 test-only hooks (mock provider, never the bridge).
 * mock_scheduling_rep_deliver invokes the active registered TaskExecutingRep
 * callback on the CALLING thread: mode 0 delivers a report built through the
 * upstream setters from *value (any enum value, including invalid ones),
 * mode 1 a null payload. After the callback returns, every field of the
 * provider payload is overwritten with unrelated values and the payload is
 * destroyed, so a bridge that retained it would observe corruption. Returns 1
 * when a callback was invoked, 0 when none is registered or the argument is
 * null. mock_scheduling_rep_registrations returns the cumulative number of
 * TaskExecutingRep registration attempts in this process, independent of
 * mock_scheduling_ack_registrations. */
extern "C" __attribute__((visibility("default"))) int mock_scheduling_rep_deliver(
    const MockRep *value, unsigned mode)
{
    TaskExecutingCallback callback;
    irmel::Channel *channel{};
    {
        std::lock_guard lock{rep_registry_mutex};
        callback = rep_active_callback;
        channel = rep_active_channel;
    }
    if (!callback || !channel) return 0;
    if (mode == 1U) { callback(*channel, nullptr); return 1; }
    if (!value) return 0;
    auto rep = std::make_unique<irmel::TaskExecutingRep>(build_rep(*value));
    callback(*channel, rep.get());
    *rep = build_rep({0x5a5a5a5aU, 0xa5a5a5a5U, 0x5a5a5a5aU, 99U, 0x5a5a5a5a5a5a5a5aLL,
                      0x5a5a5a5a, 0xa5a5a5a5U, 0x5a5a5a5aU, 99U, 99U});
    rep.reset();
    return 1;
}

extern "C" __attribute__((visibility("default"))) unsigned mock_scheduling_rep_registrations()
{
    std::lock_guard lock{rep_registry_mutex};
    return rep_registrations;
}

/* IRMEL-ADA-011: concrete mock derived from the pinned SchedulingChannel.
 *
 * Every pure virtual is defined so the class is instantiable. Only the
 * inherited Channel surface the foundation needs (enable, disable,
 * getCapabilities, KeepAlive, CommsTest) has scenario behavior. IRMEL-ADA-012
 * implements exactly the ExecuteTaskAck registration (MockExecuteTaskAck
 * above, counted on its own) and IRMEL-ADA-013 exactly the TaskExecutingRep
 * registration (MockTaskExecuting, counted on its own). The nine remaining
 * Scheduling-specific methods
 * are deliberately UNIMPLEMENTED for consumer purposes: each increments a
 * process-wide counter, records a distinct lifetime event, and answers
 * Return::NotSupported (registrations) or a ready ErrorCode::Unsupported
 * rejection (exec/send). Answering Unsupported is not an implementation of any
 * upstream operation; the native tests prove the bridge never reaches any of
 * them. */
std::atomic<unsigned> scheduling_specific_calls{};
std::atomic<unsigned> scheduling_stare_calls{};
void (*scheduling_stare_reentry)(){};
std::array<std::uint64_t, 11> scheduling_stare_values{};
extern "C" __attribute__((visibility("default"))) unsigned mock_scheduling_stare_calls(void)
{ return scheduling_stare_calls.load(); }
extern "C" __attribute__((visibility("default"))) void mock_scheduling_stare_reentry(void (*callback)())
{ scheduling_stare_reentry = callback; }
extern "C" __attribute__((visibility("default"))) void mock_scheduling_stare_values(std::uint64_t *output)
{ std::copy(scheduling_stare_values.begin(), scheduling_stare_values.end(), output); }
std::atomic<unsigned> scheduling_scan_calls{};
void (*scheduling_scan_reentry)(){};
std::array<std::uint64_t, 26> scheduling_scan_values{};
extern "C" __attribute__((visibility("default"))) unsigned mock_scheduling_scan_calls(void)
{ return scheduling_scan_calls.load(); }
extern "C" __attribute__((visibility("default"))) void mock_scheduling_scan_reentry(void (*callback)())
{ scheduling_scan_reentry = callback; }
extern "C" __attribute__((visibility("default"))) void mock_scheduling_scan_values(std::uint64_t *output)
{ std::copy(scheduling_scan_values.begin(), scheduling_scan_values.end(), output); }
std::atomic<unsigned> scheduling_track_calls{};
void (*scheduling_track_reentry)(){};
std::array<std::uint64_t, 1283> scheduling_track_values{};
std::atomic<unsigned> prioritized_calls{};
void (*prioritized_reentry)(){};
// The malformed alias has a non-null pointer and no control block. Its fixed
// enum backing needs neither heap ownership nor a DSO destructor. The provider
// stays resident while the bridge inspects a future result.
constinit Return malformed_task_value = Return::Success;
constinit irmel::TrackListResponse malformed_prioritized_receipt = irmel::TrackListResponse::Accepted;
std::mutex prioritized_values_mutex;
std::vector<std::uint64_t> prioritized_values;

extern "C" __attribute__((visibility("default"))) unsigned mock_prioritized_calls()
{ return prioritized_calls.load(); }
extern "C" __attribute__((visibility("default"))) void mock_prioritized_reentry(void (*callback)())
{ prioritized_reentry = callback; }
extern "C" __attribute__((visibility("default"))) std::size_t mock_prioritized_values(
    std::uint64_t *out, std::size_t capacity)
{
    std::lock_guard lock{prioritized_values_mutex};
    if (out && capacity >= prioritized_values.size())
        std::copy(prioritized_values.begin(), prioritized_values.end(), out);
    return prioritized_values.size();
}
extern "C" __attribute__((visibility("default"))) unsigned mock_scheduling_track_calls(void)
{ return scheduling_track_calls.load(); }
extern "C" __attribute__((visibility("default"))) void mock_scheduling_track_reentry(void (*callback)())
{ scheduling_track_reentry = callback; }
extern "C" __attribute__((visibility("default"))) void mock_scheduling_track_values(std::uint64_t *output)
{ std::copy(scheduling_track_values.begin(), scheduling_track_values.end(), output); }
std::atomic<unsigned> scheduling_abort_calls{};
void (*scheduling_abort_reentry)(){};
extern "C" __attribute__((visibility("default"))) unsigned mock_scheduling_abort_calls(void)
{ return scheduling_abort_calls.load(); }
extern "C" __attribute__((visibility("default"))) void mock_scheduling_abort_reentry(void (*callback)())
{ scheduling_abort_reentry = callback; }

using ScheduleCreatedCallback = std::function<void(irmel::Channel&, const irmel::SchedCreatedRep*)>;
std::mutex created_registry_mutex;
ScheduleCreatedCallback active_created;
irmel::Channel *active_created_channel{};
void (*created_reentry)(){};

extern "C" __attribute__((visibility("default"))) void
mock_scheduling_created_reentry(void (*callback)())
{ created_reentry = callback; }

irmel::SchedCreatedRep build_created(unsigned fixture)
{
    irmel::SchedCreatedRep value;
    value.setCommandID(fixture == 0U ? 0U : fixture == 1U ? 0x80000001U : UINT32_MAX);
    value.setScanId(fixture == 0U ? UINT32_MAX : fixture == 1U ? 0U : 0x80000002U);
    value.setEstDuration(std::chrono::nanoseconds{fixture == 0U ? INT64_MAX :
                                                fixture == 1U ? -1 : INT64_MIN});
    value.setActivityCount(fixture == 0U ? UINT32_MAX : fixture == 1U ? 7U : 0U);
    constexpr std::uint64_t bits[] = {0x8000000000000000ULL, 0x7ff0000000000000ULL,
        0xfff0000000000000ULL, 0x7ff8000000000abcULL, 0x7ff0000000000defULL,
        0x0000000000000001ULL, 0x3ff0000000000001ULL, 0x0000000000000000ULL};
    const unsigned length = fixture == 0U ? 0U : fixture == 1U ? 1U : 300U;
    for (unsigned i = 0; i < length; ++i) {
        const auto task = i == length - 1U && fixture >= 3U
            ? (fixture == 3U ? 17U : UINT32_MAX) : i % 17U;
        const RangeAzEl pos{std::bit_cast<double>(bits[i % 8U]),
            std::bit_cast<double>(bits[(i + 1U) % 8U]),
            std::bit_cast<double>(bits[(i + 2U) % 8U]),
            std::bit_cast<double>(bits[(i + 3U) % 8U])};
        value.addActivityRecord({i % 3U == 0U ? UINT32_MAX : i % 3U == 1U ? 0U : 0x80000004U,
            static_cast<irmel::Task>(task), i % 2U == 0U ? INT32_MIN : INT32_MAX, pos,
            std::chrono::nanoseconds{i % 2U == 0U ? INT64_MIN : INT64_MAX}});
    }
    return value;
}

extern "C" __attribute__((visibility("default"))) int mock_scheduling_created_deliver(unsigned fixture)
{
    ScheduleCreatedCallback callback;
    irmel::Channel *channel;
    {
        std::lock_guard lock{created_registry_mutex};
        callback = active_created;
        channel = active_created_channel;
    }
    if (!callback || !channel) return 0;
    auto value = build_created(fixture);
    callback(*channel, fixture == 5U ? nullptr : &value);
    // Provider-owned vector and payload cease to exist before returning.
    return 1;
}

/* Independent oracle for the C consumer: compare to the actual pinned getters,
 * not to a second invocation of the production conversion. */
extern "C" __attribute__((visibility("default"))) int mock_scheduling_created_matches(
    unsigned fixture, const ams_mel_ir_sched_created_rep_v1 *view)
{
    const auto source = build_created(fixture);
    const auto& activities = source.getActivity();
    if (!view || view->command_id != source.getCommandID() || view->scan_id != source.getScanId() ||
        view->estimated_duration_ns != source.getEstDuration().count() ||
        view->activity_count != source.getActivityCount() || view->activities.size != activities.size() ||
        (view->activities.data == nullptr) != activities.empty()) return 0;
    for (std::size_t n = 0; n < activities.size(); ++n) {
        const auto& a = activities[n];
        const auto& b = view->activities.data[n];
        const auto pos = a.getPosition();
        const auto bits = [](const double& v) { return std::bit_cast<std::uint64_t>(v); };
        if (a.getActivityId() != b.activity_id || static_cast<unsigned>(a.getTaskId()) != b.task_id ||
            a.getTrackId() != b.track_id || a.getDuration().count() != b.duration_ns ||
            bits(pos.range) != bits(b.position.range_m) || bits(pos.az) != bits(b.position.azimuth_rad) ||
            bits(pos.el) != bits(b.position.elevation_rad) || bits(pos.rangerate) != bits(b.position.range_rate_mps))
            return 0;
    }
    return 1;
}

using UpdateTrackListCallback =
    std::function<void(irmel::Channel&, const irmel::UpdateTrackListResponse *const)>;
std::mutex update_registry_mutex;
UpdateTrackListCallback active_update;
irmel::Channel *active_update_channel{};
void (*update_reentry)(){};

void deliver_update(const UpdateTrackListCallback& callback, irmel::Channel& channel,
                    std::uint32_t id, std::uint32_t receipt, bool null_payload = false)
{
    irmel::UpdateTrackListResponse value;
    value.setCommandID(id);
    value.setTrackListResponse(static_cast<irmel::TrackListResponse>(receipt));
    callback(channel, null_payload ? nullptr : &value);
    // The payload (including the reference returned by getTrackListResponse) expires here.
}

extern "C" __attribute__((visibility("default"))) int mock_scheduling_update_deliver(
    std::uint32_t id, std::uint32_t receipt, int null_payload)
{
    UpdateTrackListCallback callback;
    irmel::Channel *channel;
    {
        std::lock_guard lock{update_registry_mutex};
        callback = active_update;
        channel = active_update_channel;
    }
    if (!callback || !channel) return 0;
    deliver_update(callback, *channel, id, receipt, null_payload != 0);
    return 1;
}

extern "C" __attribute__((visibility("default"))) void mock_scheduling_update_reentry(void (*callback)())
{ update_reentry = callback; }

using TaskEventsCallback = std::function<void(irmel::Channel&, const irmel::TaskEvents *const)>;
std::mutex events_registry_mutex;
TaskEventsCallback active_events;
irmel::Channel *active_events_channel{};
void (*events_reentry)(){};

void deliver_task_event(const TaskEventsCallback& callback, irmel::Channel& channel,
                        std::uint32_t type, std::uint32_t bar, std::uint32_t stop,
                        std::int64_t time, std::uint32_t track, bool null_payload = false)
{
    auto value = std::make_unique<irmel::TaskEvents>();
    value->setEventType(static_cast<irmel::EventType>(type));
    value->setScanBar(bar);
    value->setStopNumber(stop);
    value->setSystemTime(std::chrono::nanoseconds{time});
    value->setTrackId(track);
    callback(channel, null_payload ? nullptr : value.get());
    *value = {};
    // Actual upstream object and its EventType reference expire here.
}

extern "C" __attribute__((visibility("default"))) int mock_scheduling_events_deliver(
    std::uint32_t type, std::uint32_t bar, std::uint32_t stop, std::int64_t time,
    std::uint32_t track, int null_payload)
{
    TaskEventsCallback callback;
    irmel::Channel *channel;
    {
        std::lock_guard lock{events_registry_mutex};
        callback = active_events;
        channel = active_events_channel;
    }
    if (!callback || !channel) return 0;
    deliver_task_event(callback, *channel, type, bar, stop, time, track, null_payload != 0);
    return 1;
}

extern "C" __attribute__((visibility("default"))) void mock_scheduling_events_reentry(void (*callback)())
{ events_reentry = callback; }

extern "C" __attribute__((visibility("default"))) int mock_scheduling_events_republish_rep()
{ return mock_scheduling_rep_deliver(&rep_sync[1], 0); }

using ScanPerformanceCallback = std::function<void(irmel::Channel&, const irmel::ScanPerformanceReport *const)>;
std::mutex performance_registry_mutex;
ScanPerformanceCallback active_performance;
irmel::Channel *active_performance_channel{};
void (*performance_reentry)(){};

irmel::ScanParam make_performance_param(const ams_mel_ir_scan_param_v1& input)
{
    irmel::ScanType type;
    type.setContinuousScan(input.scan_type.continuous_scan);
    type.setReturning(input.scan_type.returning);
    type.setAgileScan(input.scan_type.agile_scan);
    irmel::ScanParam value;
    value.setIsDefinedWithRangeAndAltitude(input.elevation_defined_with_range_and_altitude != 0);
    value.setCenter({input.center_az_rad, input.center_el_rad});
    value.setCentFrameRefEl(static_cast<irmel::CoordFrameRef>(input.center_frame_ref_el));
    value.setCentFrameRefAz(static_cast<irmel::CoordFrameRef>(input.center_frame_ref_az));
    value.setScanWidth(input.scan_width_rad);
    value.setScanHeight(input.scan_height_rad);
    value.setScanType(type);
    value.setScanId(input.scan_id);
    value.setScanRate(input.scan_rate_rad_per_second);
    value.setPreferredRevisitInterval(input.preferred_revisit_interval_seconds);
    value.setRequiredRevisitInterval(input.required_revisit_interval_seconds);
    value.setMaxRangeOfInterest(input.max_range_of_interest_m);
    value.setMinRangeOfInterest(input.min_range_of_interest_m);
    value.setElevationScanCenterAltitude(input.elevation_scan_center_altitude_m);
    value.setElevationScanCenterRange(input.elevation_scan_center_range_m);
    value.setDegredationType(static_cast<irmel::DegradationMethod>(input.degradation_method));
    return value;
}

void deliver_performance(const ScanPerformanceCallback& callback, irmel::Channel& channel,
                         unsigned fixture, unsigned malformed = 0)
{
    if (malformed == 7U) { callback(channel, nullptr); return; }
    auto commanded = performance_param(fixture, 0);
    auto achieved = performance_param(fixture, 1);
    if (malformed) {
        auto& scan = malformed <= 3U ? commanded : achieved;
        switch ((malformed - 1U) % 3U) {
        case 0: scan.center_frame_ref_el = 2U; break;
        case 1: scan.center_frame_ref_az = UINT32_MAX; break;
        case 2: scan.degradation_method = 4U; break;
        }
    }
    const irmel::ScanPerformanceReport report{make_performance_param(commanded),
                                              make_performance_param(achieved)};
    callback(channel, &report);
}

extern "C" __attribute__((visibility("default"))) int mock_scheduling_performance_deliver(
    unsigned fixture, unsigned malformed)
{
    ScanPerformanceCallback callback;
    irmel::Channel *channel;
    {
        std::lock_guard lock{performance_registry_mutex};
        callback = active_performance;
        channel = active_performance_channel;
    }
    if (!callback || !channel) return 0;
    deliver_performance(callback, *channel, fixture, malformed);
    return 1;
}

extern "C" __attribute__((visibility("default"))) void mock_scheduling_performance_reentry(void (*callback)())
{ performance_reentry = callback; }

class MockSchedulingChannel final : public irmel::SchedulingChannel, public MockRouteOwner {
public:
    explicit MockSchedulingChannel(std::string scenario) : scenario_{std::move(scenario)} {}
    ~MockSchedulingChannel() override
    {
        if (scenario_ == "sched-detach056e-boundaries") c2_send_boundary(13U);
        if (performance_producer_.joinable()) performance_producer_.join();
        {
            std::lock_guard lock{performance_registry_mutex};
            if (active_performance_channel == this) {
                active_performance = nullptr;
                active_performance_channel = nullptr;
            }
        }
        if (performance_) {
            record("late_scan_performance_callback_invoked");
            deliver_performance(performance_, *this, 12);
        }
        if (events_producer_.joinable()) events_producer_.join();
        {
            std::lock_guard lock{events_registry_mutex};
            if (active_events_channel == this) {
                active_events = nullptr;
                active_events_channel = nullptr;
            }
        }
        if (events_) {
            record("late_task_events_callback_invoked");
            deliver_task_event(events_, *this, 7, 91, 60, -21, 45);
        }
        if (update_producer_.joinable()) update_producer_.join();
        {
            std::lock_guard lock{update_registry_mutex};
            if (active_update_channel == this) {
                active_update = nullptr;
                active_update_channel = nullptr;
            }
        }
        if (update_) {
            record("late_update_callback_invoked");
            deliver_update(update_, *this, 17U, 2U);
        }
        if (created_producer_.joinable()) created_producer_.join();
        /* IRMEL-ADA-012: deactivate the hook and, for the late-callback
         * scenarios, invoke the retained ExecuteTaskAck callback during
         * channel destruction (after the bridge closed its owners). */
        execute_task_ack_.finish(*this, scenario_);
        /* IRMEL-ADA-013: likewise, independently, for TaskExecutingRep. */
        task_executing_.finish(*this, scenario_);
        {
            std::lock_guard lock{created_registry_mutex};
            if (active_created_channel == this) {
                active_created = nullptr;
                active_created_channel = nullptr;
            }
        }
        if (created_) {
            record("late_created_callback_invoked");
            const auto value = build_created(1U);
            created_(*this, &value);
        }
        record("scheduling_channel_destroyed");
    }
    mel::RequestFor<Return> sendKeepAliveRep() override
    {
        c2_send_boundary(1);
        record("keepalive_sent");
        if (scenario_ == "sched-stare-return-invalid-future" || scenario_ == "sched-scan-return-invalid-future" || scenario_ == "sched-track-return-invalid-future") return {};
        if (scenario_ == "sched-keepalive-throw")
            throw std::runtime_error("mock Scheduling keepalive send exception");
        if (registration_metadata()) return held_request(std::make_shared<Return>(Return::Success), 1);
        if (common_metadata_scenario(scenario_) || scenario_ == "sched-ada-common" || scenario_ == "sched-events-not-supported" ||
            scenario_ == "sched-performance-not-supported")
            return ready_request(std::make_shared<Return>(Return::Success));
        return held_request(std::make_shared<Return>(Return::Success), 1);
    }
    mel::RequestFor<irmel::ChannelCommsTestRep> send(irmel::ChannelCommsTestReq request) override
    {
        c2_send_boundary(2);
        record("comms_sent");
        if (common_metadata_scenario(scenario_)) return common_comms_.send(scenario_, *this, request);
        if (scenario_ == "sched-stare-comms-invalid-future" || scenario_ == "sched-scan-comms-invalid-future" || scenario_ == "sched-track-comms-invalid-future") return {};
        if (request.getCommandID() != 0x80000001U || request.getChannelID() != 0xf0000002U ||
            request.getRequestID() != 0xe0000003U)
            throw std::runtime_error("Scheduling CommsTest IDs changed");
        if (scenario_ == "sched-ada-common")
            return ready_request(std::make_shared<irmel::ChannelCommsTestRep>(
                request.getCommandID(), request.getRequestID()));
        return held_request(std::make_shared<irmel::ChannelCommsTestRep>(
            request.getCommandID(), request.getRequestID()), 2);
    }
    Return registerBuffer(std::shared_ptr<irmel::Buffer> buffer) override
    { return application_buffer(std::move(buffer), false); }
    Return unregisterBuffer(std::shared_ptr<irmel::Buffer> buffer) override
    { return application_buffer(std::move(buffer), true); }
    Return enable() override
    {
        record("scheduling_enabled");
        if (scenario_ == "sched-detach056e-example") (void)mock_completion_release_family(1U, 1U);
        if (channel_lifecycle_fixture(scenario_)) return lifecycle_enable(scenario_);
        if (complete_consumer()) complete_metadata();
        if (scenario_.starts_with("registration020-")) {
            if (registration_metadata()) lifecycle_metadata(71U, 1U);
            standalone_enable_hook();
            if (scenario_ == "registration020-enable-failed") return Return::Fail;
        }
        if (scenario_ == "common-meta-scheduling-lifecycle" || scenario_ == "common-meta-scheduling-pending")
            common_comms_.publish(*this, UINT32_MAX, 0x80000000U);
        if (scenario_.starts_with("common-meta-scheduling-seven")) lifecycle_metadata(71U, 1U);
        if (scenario_.starts_with("sched-disable031-")) {
            lifecycle_metadata(71U, 1U);
            standalone_enable_hook();
            record("scheduling_enable_returning");
        }
        if (scenario_ == "sched-enable-throw")
            throw std::runtime_error("mock Scheduling enable exception");
        if (scenario_ == "sched-enable-fail") return Return::Fail;
        return Return::Success;
    }
    Return disable() override
    {
        record("scheduling_disabled");
        if (complete_consumer()) complete_metadata();
        if (scenario_.starts_with("registration020-")) {
            if (registration_metadata()) lifecycle_metadata(72U, 2U);
            if (auto hook = disable_reentry.exchange(nullptr)) hook();
            if (scenario_ == "registration020-disable-failed") return Return::Fail;
        }
        if (scenario_ == "common-meta-scheduling-lifecycle" || scenario_ == "common-meta-scheduling-pending")
            common_comms_.publish(*this, 0U, UINT32_MAX);
        if (scenario_.starts_with("common-meta-scheduling-seven")) lifecycle_metadata(72U, 2U);
        if (scenario_ == "common-meta-disable-fail") return Return::Fail;
        if (scenario_ == "common-meta-scheduling-sticky-disable") return Return::Fail;
        if (scenario_.starts_with("sched-disable031-")) {
            struct ExitMarker {
                ~ExitMarker() { record("scheduling_disable_leaving"); }
            } marker;
            lifecycle_metadata(72U, 2U);
            if (scenario_ == "sched-disable031-throw")
                throw std::runtime_error("mock Scheduling standalone Disable exception");
            if (scenario_ == "sched-disable031-not-implemented") return Return::NotImplemented;
            if (scenario_ == "sched-disable031-bad-pointer") return Return::BadPointer;
            if (scenario_ == "sched-disable031-unknown") return static_cast<Return>(77U);
            if (scenario_ == "sched-disable031-ada-fail" || scenario_ == "sched-disable031-pending-failed-detach")
                return Return::Fail;
            return standalone_disable("common-meta-disable019-" +
                scenario_.substr(sizeof("sched-disable031-") - 1), 3U, *routes);
        }
        if (scenario_ == "sched-disable-throw")
            throw std::runtime_error("mock Scheduling disable exception");
        return scenario_ == "sched-disable-fail" || scenario_ == "sched-detach056e-return-fail"
            ? Return::Fail : Return::Success;
    }
    irmel::ChannelCapability getCapabilities() const override
    {
        if (scenario_.rfind("sched-capability-throw", 0) == 0)
            throw std::runtime_error("mock Scheduling capability exception");
        // Public-only Ada fixture: a deterministic provider-side release, not a bridge cleanup call.
        if (scenario_ == "registration020-scheduling-ada-reconcile") application_retained.reset();
        auto value = rich_channel_capability();
        if (scenario_ == "sched-capability-wrong")
            value.setChannelTypes({irmel::ChannelType::IRSTTrack});
        else
            value.setChannelTypes({irmel::ChannelType::Scheduling,
                                   irmel::ChannelType::Reserved1});
        /* TaskScheduleDepth 0 is a valid application-managed priority mode. */
        value.setTaskScheduleDepth(scenario_ == "sched-depth-zero" ? 0U :
                                   scenario_ == "sched-depth-max" ? UINT32_MAX : 23U);
        value.setChannelMetadataCapabilities({
            irmel::ChannelMetadataCapabilityType::TaskExecutingRep,
            irmel::ChannelMetadataCapabilityType::ExecuteTaskAck,
            irmel::ChannelMetadataCapabilityType::SchedCreatedRep,
            irmel::ChannelMetadataCapabilityType::ChannelCommsTestRep,
            irmel::ChannelMetadataCapabilityType::UpdateTrackListResponse,
            irmel::ChannelMetadataCapabilityType::TaskEvents,
            irmel::ChannelMetadataCapabilityType::ScanPerformanceReport});
        if (scenario_ == "common-meta-enabled" || scenario_ == "registration020-normal")
            value.setChannelMetadataCapabilities({});
        return value;
    }
    Return registerMetadataCallback(CommonCommsCallback callback) override
    {
        return common_comms_.install(registration_metadata() ? "common-meta-scheduling-seven" : scenario_,
                                     *this, std::move(callback));
    }
    /* IRMEL-ADA-012: the one implemented Scheduling-specific method. It is
     * counted by mock_scheduling_ack_registrations, never by
     * scheduling_specific_calls. */
    Return registerMetadataCallback(ExecuteTaskAckCallback callback) override
    { return execute_task_ack_.register_callback(metadata_scenario(), *this, std::move(callback)); }
    /* IRMEL-ADA-013: the second implemented Scheduling-specific method,
     * counted by mock_scheduling_rep_registrations only, never by
     * scheduling_specific_calls or mock_scheduling_ack_registrations. */
    Return registerMetadataCallback(TaskExecutingCallback callback) override
    { return task_executing_.register_callback(metadata_scenario(), *this, std::move(callback)); }
    mel::RequestFor<irmel::TrackListResponse> send(irmel::PrioritizedTrackListCmd command) override
    {
        using Receipt = irmel::TrackListResponse;
        if (!scenario_.starts_with("sched-prioritized-") && !holds_all_scheduling_commands() && !complete_consumer())
            return unsupported<Receipt>("scheduling_prioritized_track_list_sent");
        ++prioritized_calls;
        record("scheduling_prioritized_track_list_sent");
        const auto& tracks = command.getTrackData();
        std::vector<std::uint64_t> values{
            static_cast<std::uint64_t>(command.getScheduleTime().count()),
            static_cast<std::uint64_t>(command.getTimeToLive().count()),
            command.getCommandID(), command.getTrackCount(), tracks.size()};
        for (const auto& track : tracks) {
            const auto p = track.getPosition();
            const auto v = track.getVelocity();
            const std::uint64_t fields[]{
                static_cast<std::uint64_t>(track.getTimestamp().count()),
                static_cast<std::uint64_t>(track.getTrackId()), track.getIrstPriority(),
                track.getReservedPriority(), track.getIrstPrecedence(), track.getReservedPrecedence(),
                track.getIsSkippable(), track.getMaintainOutsideFOS(), static_cast<std::uint64_t>(track.getIrstTrackId()),
                std::bit_cast<std::uint64_t>(p.range), std::bit_cast<std::uint64_t>(p.az),
                std::bit_cast<std::uint64_t>(p.el), std::bit_cast<std::uint64_t>(p.rangerate),
                std::bit_cast<std::uint64_t>(v.range), std::bit_cast<std::uint64_t>(v.az),
                std::bit_cast<std::uint64_t>(v.el), std::bit_cast<std::uint64_t>(v.rangerate),
                static_cast<std::uint64_t>(track.getTask()), track.getCommandID()};
            values.insert(values.end(), std::begin(fields), std::end(fields));
        }
        {
            std::lock_guard lock{prioritized_values_mutex};
            prioritized_values = std::move(values);
        }
        if (prioritized_reentry) prioritized_reentry();
        c2_send_boundary(19);
        if (scenario_ == "sched-prioritized-send-throw") throw std::runtime_error("mock prioritized send exception");
        if (scenario_ == "sched-prioritized-invalid-future") return {};
        if (scenario_ == "sched-prioritized-null") return ready_request<Receipt>(nullptr);
        if (scenario_ == "sched-prioritized-unowned") {
            return ready_request(std::shared_ptr<Receipt>{std::shared_ptr<Receipt>{}, &malformed_prioritized_receipt});
        }
        if (holds_all_scheduling_commands() || scenario_ == "sched-prioritized-delayed" || scenario_ == "sched-prioritized-detach-fail")
            return held_request(std::make_shared<Receipt>(Receipt::Accepted), 19);
        if (scenario_ == "sched-prioritized-update-independent")
            return held_request(std::make_shared<Receipt>(Receipt::Rejected), 19);
        if (scenario_ == "sched-prioritized-mel-error" || scenario_ == "sched-prioritized-future-throw") {
            std::promise<mel::ErrorOr<std::shared_ptr<Receipt>>> promise;
            auto future = promise.get_future();
            if (scenario_.ends_with("future-throw")) {
                promise.set_exception(std::make_exception_ptr(std::runtime_error("mock prioritized future exception")));
            } else {
                const char bytes[]{'e', 'r', 'r', '\0', static_cast<char>(0xff)};
                promise.set_value(mel::ErrorOr<std::shared_ptr<Receipt>>{mel::Error{
                    mel::ErrorCode::InvalidState, std::string(bytes, sizeof bytes) + std::string(1024, 'x')}});
            }
            return future;
        }
        const auto receipt = scenario_.ends_with("-none") ? Receipt::None :
            scenario_.ends_with("-rejected") ? Receipt::Rejected :
            scenario_.ends_with("-expired") ? Receipt::RejectedExpired :
            scenario_.ends_with("-bad-enum") ? static_cast<Receipt>(UINT32_MAX) : Receipt::Accepted;
        return ready_request(std::make_shared<Receipt>(receipt));
    }
    Return registerMetadataCallback(
        ScheduleCreatedCallback callback) override
    {
        if (!complete_consumer() && scenario_.rfind("sched-created-", 0U) != 0U && scenario_ != "sched-both-sync" &&
            metadata_scenario() != "sched-both-all-events" && scenario_ != "sched-both-events-drain")
            return unsupported_registration("scheduling_sched_created_registered");
        record("scheduling_sched_created_registered");
        created_ = std::move(callback);
        if (created_reentry) created_reentry();
        if (scenario_ == "sched-created-throw") throw std::runtime_error("mock created registration");
        if (scenario_ == "sched-created-unknown") return static_cast<Return>(77U);
        if (scenario_ == "sched-created-not-supported") return Return::NotSupported;
        if (scenario_ == "sched-created-not-implemented") return Return::NotImplemented;
        if (scenario_ == "sched-created-bad-pointer") return Return::BadPointer;
        if (scenario_ == "sched-created-fail") {
            const auto value = build_created(2U);
            created_(*this, &value);
            return Return::Fail;
        }
        if (scenario_ == "sched-created-sync" || scenario_ == "sched-both-sync" || metadata_scenario() == "sched-both-all-events" ||
            scenario_ == "sched-created-detach-fail") {
            for (unsigned i = 0; i < 3U; ++i) {
                const auto value = build_created(i);
                created_(*this, &value);
            }
        }
        if (scenario_ == "sched-created-unpin" || scenario_ == "sched-both-events-drain") {
            created_producer_ = std::thread{[this, producer = created_] {
                const auto value = build_created(2U);
                producer(*this, &value);
                record("created_producer_returned");
            }};
        }
        if (scenario_ == "sched-created-malformed") {
            for (unsigned i = 1; i <= 5U; ++i) {
                const auto value = build_created(i);
                created_(*this, i == 5U ? nullptr : &value);
            }
        }
        std::lock_guard lock{created_registry_mutex};
        active_created = created_;
        active_created_channel = this;
        return Return::Success;
    }
    Return registerMetadataCallback(
        UpdateTrackListCallback callback) override
    {
        if (!complete_consumer() && !scenario_.starts_with("sched-update-") && scenario_ != "sched-both-sync" &&
            metadata_scenario() != "sched-both-all-events" && scenario_ != "sched-both-events-drain" &&
            scenario_ != "sched-prioritized-update-independent")
            return unsupported_registration("scheduling_update_track_list_registered");
        record("scheduling_update_track_list_registered");
        update_ = std::move(callback);
        {
            std::lock_guard lock{update_registry_mutex};
            active_update = update_;
            active_update_channel = this;
        }
        if (update_reentry) update_reentry();
        if (scenario_ == "sched-update-sync" || scenario_ == "sched-both-sync" || metadata_scenario() == "sched-both-all-events" ||
            scenario_ == "sched-update-detach-fail" || scenario_ == "sched-update-fail") {
            deliver_update(update_, *this, 0U, 0U);
            deliver_update(update_, *this, UINT32_MAX, 1U);
            deliver_update(update_, *this, 0x80000001U, 2U);
            deliver_update(update_, *this, UINT32_MAX, 3U);
        }
        if (scenario_ == "sched-update-malformed") {
            deliver_update(update_, *this, 0U, 4U);
            deliver_update(update_, *this, 0U, UINT32_MAX);
            deliver_update(update_, *this, 0U, 0U, true);
        }
        if (scenario_ == "sched-update-unpin" || scenario_ == "sched-update-close-copy" ||
            scenario_ == "sched-update-overlap") {
            update_producer_ = std::thread{[this, producer = update_] {
                deliver_update(producer, *this, 0x80000001U, 2U);
                record("update_producer_returned");
            }};
        }
        if (scenario_ == "sched-update-throw") throw std::runtime_error("mock update registration");
        if (scenario_ == "sched-update-unknown") return static_cast<Return>(77U);
        if (scenario_ == "sched-update-not-supported") return Return::NotSupported;
        if (scenario_ == "sched-update-not-implemented") return Return::NotImplemented;
        if (scenario_ == "sched-update-bad-pointer") return Return::BadPointer;
        if (scenario_ == "sched-update-fail") return Return::Fail;
        return Return::Success;
    }
    Return registerMetadataCallback(TaskEventsCallback callback) override
    {
        if (!complete_consumer() && !scenario_.starts_with("sched-events-") && scenario_ != "sched-performance-not-supported" &&
            metadata_scenario() != "sched-both-all-events" &&
            scenario_ != "sched-both-events-drain")
            return unsupported_registration("scheduling_task_events_registered");
        record("scheduling_task_events_registered");
        events_ = std::move(callback);
        {
            std::lock_guard lock{events_registry_mutex};
            active_events = events_;
            active_events_channel = this;
        }
        if (events_reentry) events_reentry();
        if (scenario_ == "sched-events-sync" || metadata_scenario() == "sched-both-all-events" ||
            scenario_ == "sched-events-detach-fail" || scenario_ == "sched-events-fail") {
            for (std::uint32_t i = 0; i < 8; ++i)
                deliver_task_event(events_, *this, i, i == 1 ? UINT32_MAX : 19 * i,
                                   i == 2 ? UINT32_MAX : 7 * i,
                                   i == 0 ? INT64_MIN : i == 1 ? INT64_MAX : -3 * std::int64_t{i},
                                   i % 2 == 0 ? 0 : UINT32_MAX);
            if (scenario_ == "sched-events-sync") {
                deliver_task_event(events_, *this, 8, 0, 0, 0, 0);
                deliver_task_event(events_, *this, UINT32_MAX, 0, 0, 0, 0);
                deliver_task_event(events_, *this, 0, 0, 0, 0, 0, true);
            }
        }
        if (scenario_ == "sched-events-unpin" || scenario_ == "sched-events-close-copy" ||
            scenario_ == "sched-events-overlap" || scenario_ == "sched-both-events-drain") {
            events_producer_ = std::thread{[this, producer = events_] {
                deliver_task_event(producer, *this, 4, 13, 27, -19, UINT32_MAX);
                record("task_events_producer_returned");
            }};
        }
        if (scenario_ == "sched-events-throw") throw std::runtime_error("mock TaskEvents registration");
        if (scenario_ == "sched-events-unknown") return static_cast<Return>(77U);
        if (scenario_ == "sched-events-not-supported") return Return::NotSupported;
        if (scenario_ == "sched-events-not-implemented") return Return::NotImplemented;
        if (scenario_ == "sched-events-bad-pointer") return Return::BadPointer;
        if (scenario_ == "sched-events-fail") return Return::Fail;
        return Return::Success;
    }
    Return registerMetadataCallback(ScanPerformanceCallback callback) override
    {
        if (!complete_consumer() && !scenario_.starts_with("sched-performance-") && metadata_scenario() != "sched-both-all-events" &&
            scenario_ != "sched-both-events-drain")
            return unsupported_registration("scheduling_scan_performance_registered");
        record("scheduling_scan_performance_registered");
        performance_ = std::move(callback);
        {
            std::lock_guard lock{performance_registry_mutex};
            active_performance = performance_;
            active_performance_channel = this;
        }
        if (performance_reentry) performance_reentry();
        if (scenario_ == "sched-performance-sync") {
            for (unsigned i = 0; i < 14; ++i) deliver_performance(performance_, *this, i);
            for (unsigned i = 1; i <= 7; ++i) deliver_performance(performance_, *this, 0, i);
        }
        if (metadata_scenario() == "sched-both-all-events" || scenario_ == "sched-performance-detach-fail" ||
            scenario_ == "sched-performance-fail") {
            deliver_performance(performance_, *this, 0);
            deliver_performance(performance_, *this, 1);
        }
        if (scenario_ == "sched-performance-unpin" || scenario_ == "sched-performance-close-copy" ||
            scenario_ == "sched-performance-overlap" || scenario_ == "sched-both-events-drain") {
            performance_producer_ = std::thread{[this, producer = performance_] {
                deliver_performance(producer, *this, 6);
                record("scan_performance_producer_returned");
            }};
        }
        if (scenario_ == "sched-performance-throw") throw std::runtime_error("mock ScanPerformanceReport registration");
        if (scenario_ == "sched-performance-unknown") return static_cast<Return>(77U);
        if (scenario_ == "sched-performance-not-supported") return Return::NotSupported;
        if (scenario_ == "sched-performance-not-implemented") return Return::NotImplemented;
        if (scenario_ == "sched-performance-bad-pointer") return Return::BadPointer;
        if (scenario_ == "sched-performance-fail") return Return::Fail;
        return Return::Success;
    }
    mel::RequestFor<Return> exec(irmel::AbortTask) override
    {
        if (scenario_.rfind("sched-abort-", 0) != 0 && !holds_all_scheduling_commands() &&
            scenario_ != "sched-disable031-ada" && !complete_consumer())
            return unsupported<Return>("scheduling_abort_task_exec");
        ++scheduling_abort_calls;
        record("scheduling_abort_task_exec");
        if (auto callback = std::exchange(scheduling_abort_reentry, nullptr)) callback();
        c2_send_boundary(15);
        if (scenario_ == "sched-abort-exec-throw")
            throw std::runtime_error("mock AbortTask exec exception");
        if (holds_all_scheduling_commands() || scenario_ == "sched-abort-delayed")
            return held_request(std::make_shared<Return>(Return::Success), 15);
        if (scenario_ == "sched-abort-unsupported" || scenario_ == "sched-abort-invalid-state") {
            std::promise<mel::ErrorOr<std::shared_ptr<Return>>> promise;
            auto future = promise.get_future();
            promise.set_value(mel::ErrorOr<std::shared_ptr<Return>>{mel::Error{
                scenario_ == "sched-abort-unsupported" ? mel::ErrorCode::Unsupported :
                    mel::ErrorCode::InvalidState,
                "AbortTask rejection: " + std::string(1024, 'x')}});
            return future;
        }
        if (scenario_ == "sched-abort-future-throw") {
            std::promise<mel::ErrorOr<std::shared_ptr<Return>>> promise;
            auto future = promise.get_future();
            promise.set_exception(std::make_exception_ptr(std::runtime_error("mock AbortTask future exception")));
            return future;
        }
        if (scenario_ == "sched-abort-null") return ready_request<Return>(nullptr);
        const auto value = scenario_ == "sched-abort-fail" ? Return::Fail :
            scenario_ == "sched-abort-not-supported" ? Return::NotSupported :
            scenario_ == "sched-abort-not-implemented" ? Return::NotImplemented :
            scenario_ == "sched-abort-invalid-return" ? static_cast<Return>(UINT32_MAX) : Return::Success;
        return ready_request(std::make_shared<Return>(value));
    }
    mel::RequestFor<Return> exec(irmel::IRSTScanTask task) override
    {
        if (scenario_.rfind("sched-scan-", 0) != 0 && !holds_all_scheduling_commands() && !complete_consumer())
            return unsupported<Return>("scheduling_scan_task_exec");
        const auto params = task.getParams();
        const auto center = params.getCenter();
        const auto info = task.getTaskInfo();
        const auto& type = params.getScanType();
        scheduling_scan_values = {task.getCommandID(),
            static_cast<std::uint64_t>(params.getIsDefinedWithRangeAndAltitude()),
            std::bit_cast<std::uint64_t>(center.az), std::bit_cast<std::uint64_t>(center.el),
            static_cast<std::uint64_t>(params.getCentFrameRefEl()),
            static_cast<std::uint64_t>(params.getCentFrameRefAz()),
            std::bit_cast<std::uint64_t>(params.getScanWidth()),
            std::bit_cast<std::uint64_t>(params.getScanHeight()),
            type.getContinuousScan(), type.getReturning(), type.getAgileScan(), params.getScanId(),
            std::bit_cast<std::uint64_t>(params.getScanRate()),
            std::bit_cast<std::uint64_t>(params.getPreferredRevisitInterval()),
            std::bit_cast<std::uint64_t>(params.getRequiredRevisitInterval()),
            params.getMaxRangeOfInterest(), params.getMinRangeOfInterest(),
            params.getElevationScanCenterAltitude(), params.getElevationScanCenterRange(),
            static_cast<std::uint64_t>(params.getDegredationType()),
            static_cast<std::uint64_t>(info.getSystemTime().count()), info.getReqId(),
            static_cast<std::uint64_t>(info.getAction()), info.getPrecedenceWithinPriority(),
            info.getPriority(), 0U};
        ++scheduling_scan_calls;
        record("scheduling_scan_task_exec");
        if (auto callback = std::exchange(scheduling_scan_reentry, nullptr)) callback();
        c2_send_boundary(17);
        if (scenario_ == "sched-scan-exec-throw")
            throw std::runtime_error("mock ScanTask exec exception");
        if (holds_all_scheduling_commands() || scenario_ == "sched-scan-delayed" || scenario_ == "sched-scan-detach-fail")
            return held_request(std::make_shared<Return>(Return::Success), 17);
        if (scenario_ == "sched-scan-unsupported" || scenario_ == "sched-scan-invalid-state") {
            std::promise<mel::ErrorOr<std::shared_ptr<Return>>> promise;
            auto future = promise.get_future();
            promise.set_value(mel::ErrorOr<std::shared_ptr<Return>>{mel::Error{
                scenario_ == "sched-scan-unsupported" ? mel::ErrorCode::Unsupported :
                    mel::ErrorCode::InvalidState,
                "ScanTask rejection: " + std::string(1024, 'x')}});
            return future;
        }
        if (scenario_ == "sched-scan-future-throw") {
            std::promise<mel::ErrorOr<std::shared_ptr<Return>>> promise;
            auto future = promise.get_future();
            promise.set_exception(std::make_exception_ptr(std::runtime_error("mock ScanTask future exception")));
            return future;
        }
        if (scenario_ == "sched-scan-invalid-future") return {};
        if (scenario_ == "sched-scan-malformed") {
            return ready_request(std::shared_ptr<Return>{std::shared_ptr<Return>{}, &malformed_task_value});
        }
        if (scenario_ == "sched-scan-null") return ready_request<Return>(nullptr);
        const auto value = scenario_ == "sched-scan-fail" ? Return::Fail :
            scenario_ == "sched-scan-not-supported" ? Return::NotSupported :
            scenario_ == "sched-scan-not-implemented" ? Return::NotImplemented :
            scenario_ == "sched-scan-invalid-return" ? static_cast<Return>(UINT32_MAX) : Return::Success;
        return ready_request(std::make_shared<Return>(value));
    }
    mel::RequestFor<Return> exec(irmel::IRSTStareTask task) override
    {
        if (scenario_.rfind("sched-stare-", 0) != 0 && !holds_all_scheduling_commands() && !complete_consumer())
            return unsupported<Return>("scheduling_stare_task_exec");
        const auto params = task.getParams();
        const auto center = params.getCenter();
        const auto info = task.getTaskInfo();
        scheduling_stare_values = {task.getCommandID(), std::bit_cast<std::uint64_t>(center.az),
            std::bit_cast<std::uint64_t>(center.el),
            static_cast<std::uint64_t>(params.getCentFrameRefEl()),
            static_cast<std::uint64_t>(params.getCentFrameRefAz()),
            static_cast<std::uint64_t>(params.getDurationNanoseconds().count()),
            static_cast<std::uint64_t>(info.getSystemTime().count()), info.getReqId(),
            static_cast<std::uint64_t>(info.getAction()), info.getPrecedenceWithinPriority(),
            info.getPriority()};
        ++scheduling_stare_calls;
        record("scheduling_stare_task_exec");
        if (auto callback = std::exchange(scheduling_stare_reentry, nullptr)) callback();
        c2_send_boundary(16);
        if (scenario_ == "sched-stare-exec-throw")
            throw std::runtime_error("mock StareTask exec exception");
        if (holds_all_scheduling_commands() || scenario_ == "sched-stare-delayed" || scenario_ == "sched-stare-detach-fail")
            return held_request(std::make_shared<Return>(Return::Success), 16);
        if (scenario_ == "sched-stare-unsupported" || scenario_ == "sched-stare-invalid-state") {
            std::promise<mel::ErrorOr<std::shared_ptr<Return>>> promise;
            auto future = promise.get_future();
            promise.set_value(mel::ErrorOr<std::shared_ptr<Return>>{mel::Error{
                scenario_ == "sched-stare-unsupported" ? mel::ErrorCode::Unsupported :
                    mel::ErrorCode::InvalidState,
                "StareTask rejection: " + std::string(1024, 'x')}});
            return future;
        }
        if (scenario_ == "sched-stare-future-throw") {
            std::promise<mel::ErrorOr<std::shared_ptr<Return>>> promise;
            auto future = promise.get_future();
            promise.set_exception(std::make_exception_ptr(std::runtime_error("mock StareTask future exception")));
            return future;
        }
        if (scenario_ == "sched-stare-invalid-future") return {};
        if (scenario_ == "sched-stare-malformed") {
            return ready_request(std::shared_ptr<Return>{std::shared_ptr<Return>{}, &malformed_task_value});
        }
        if (scenario_ == "sched-stare-null") return ready_request<Return>(nullptr);
        const auto value = scenario_ == "sched-stare-fail" ? Return::Fail :
            scenario_ == "sched-stare-not-supported" ? Return::NotSupported :
            scenario_ == "sched-stare-not-implemented" ? Return::NotImplemented :
            scenario_ == "sched-stare-invalid-return" ? static_cast<Return>(UINT32_MAX) : Return::Success;
        return ready_request(std::make_shared<Return>(value));
    }
    mel::RequestFor<Return> exec(irmel::IRSTTrackTask task) override
    {
        if (scenario_.rfind("sched-track-", 0) != 0 && !holds_all_scheduling_commands() && !complete_consumer())
            return unsupported<Return>("scheduling_track_task_exec");
        const auto params = task.getParams();
        const auto info = task.getTaskInfo();
        scheduling_track_values[0] = task.getCommandID();
        scheduling_track_values[1] = static_cast<std::uint64_t>(params.getDurationNanoseconds().count());
        scheduling_track_values[2] = params.getCount();
        scheduling_track_values[3] = static_cast<std::uint64_t>(info.getSystemTime().count());
        scheduling_track_values[4] = info.getReqId();
        scheduling_track_values[5] = static_cast<std::uint64_t>(info.getAction());
        scheduling_track_values[6] = info.getPrecedenceWithinPriority();
        scheduling_track_values[7] = info.getPriority();
        for (std::size_t i = 0; i < params.getTargetData().size(); ++i) {
            const auto& target = params.getTargetData()[i];
            const auto location = target.getTargetLocation();
            const auto rate = target.getTargetRate();
            scheduling_track_values[8 + 5*i] = static_cast<std::uint64_t>(target.getTargetID());
            scheduling_track_values[9 + 5*i] = std::bit_cast<std::uint64_t>(location.az);
            scheduling_track_values[10 + 5*i] = std::bit_cast<std::uint64_t>(location.el);
            scheduling_track_values[11 + 5*i] = std::bit_cast<std::uint64_t>(rate.az);
            scheduling_track_values[12 + 5*i] = std::bit_cast<std::uint64_t>(rate.el);
        }
        ++scheduling_track_calls;
        record("scheduling_track_task_exec");
        if (auto callback = std::exchange(scheduling_track_reentry, nullptr)) callback();
        c2_send_boundary(18);
        if (scenario_ == "sched-track-exec-throw")
            throw std::runtime_error("mock TrackTask exec exception");
        if (holds_all_scheduling_commands() || scenario_ == "sched-track-delayed" || scenario_ == "sched-track-detach-fail")
            return held_request(std::make_shared<Return>(Return::Success), 18);
        if (scenario_ == "sched-track-unsupported" || scenario_ == "sched-track-invalid-state") {
            std::promise<mel::ErrorOr<std::shared_ptr<Return>>> promise;
            auto future = promise.get_future();
            promise.set_value(mel::ErrorOr<std::shared_ptr<Return>>{mel::Error{
                scenario_ == "sched-track-unsupported" ? mel::ErrorCode::Unsupported :
                    mel::ErrorCode::InvalidState,
                "TrackTask rejection: " + std::string(1024, 'x')}});
            return future;
        }
        if (scenario_ == "sched-track-future-throw") {
            std::promise<mel::ErrorOr<std::shared_ptr<Return>>> promise;
            auto future = promise.get_future();
            promise.set_exception(std::make_exception_ptr(std::runtime_error("mock TrackTask future exception")));
            return future;
        }
        if (scenario_ == "sched-track-invalid-future") return {};
        if (scenario_ == "sched-track-malformed") {
            return ready_request(std::shared_ptr<Return>{std::shared_ptr<Return>{}, &malformed_task_value});
        }
        if (scenario_ == "sched-track-null") return ready_request<Return>(nullptr);
        const auto value = scenario_ == "sched-track-fail" ? Return::Fail :
            scenario_ == "sched-track-not-supported" ? Return::NotSupported :
            scenario_ == "sched-track-not-implemented" ? Return::NotImplemented :
            scenario_ == "sched-track-invalid-return" ? static_cast<Return>(UINT32_MAX) : Return::Success;
        return ready_request(std::make_shared<Return>(value));
    }
private:
    bool complete_consumer() const { return scenario_ == "registration020-scheduling-complete"; }
    void complete_metadata()
    {
        // Delivery is a synchronous provider lifecycle fixture, never a consequence
        // of sending or consuming a future. Reuse the qualified payload builders.
        const auto step = ++complete_metadata_step_;
        (void)mock_scheduling_ack_deliver(step, 100U + step, 0U);
        auto executing = rep_sync[1];
        executing.command_id = step;
        (void)mock_scheduling_rep_deliver(&executing, 0);
        if (created_) {
            auto report = build_created(1U);
            report.setCommandID(step);
            created_(*this, &report);
        }
        if (update_) deliver_update(update_, *this, step, 2U);
        if (events_) deliver_task_event(events_, *this, 4U, step, 200U + step, -17, 8U);
        if (performance_) deliver_performance(performance_, *this, step - 1U);
        common_comms_.publish(*this, step, 300U + step);
    }
    bool registration_metadata() const
    {
        return scenario_ == "registration020-scheduling-metadata" ||
               scenario_ == "registration020-unregister-fail-metadata";
    }
    Return application_buffer(std::shared_ptr<irmel::Buffer> buffer, bool removing)
    {
        if (!scenario_.starts_with("registration020-")) return Return::NotSupported;
        if (registration_metadata()) lifecycle_metadata(removing ? 82U : 81U, 2U);
        return application_registration_.call(scenario_, std::move(buffer), removing, routes.get());
    }
    const std::string& metadata_scenario() const
    {
        static const std::string all{"sched-both-all-events"};
        static const std::string complete{"sched-both-034"};
        if (complete_consumer()) return complete;
        return registration_metadata() || scenario_.starts_with("sched-disable031-") ||
            scenario_.starts_with("common-meta-scheduling-seven")
            ? all : scenario_;
    }
    bool holds_all_scheduling_commands() const
    {
        return scenario_ == "sched-events-commands" || scenario_ == "sched-performance-commands" ||
               scenario_ == "sched-disable031-metadata" || registration_metadata() ||
               scenario_.starts_with("common-meta-scheduling-seven");
    }
    void lifecycle_metadata(std::uint32_t id, unsigned fixture)
    {
        (void)mock_scheduling_ack_deliver(id, id + 1U, 0U);
        (void)mock_scheduling_events_republish_rep();
        (void)mock_scheduling_created_deliver(fixture);
        (void)mock_scheduling_update_deliver(id, fixture, 0);
        (void)mock_scheduling_events_deliver(fixture, id, id + 1U, -17, 8U, 0);
        (void)mock_scheduling_performance_deliver(fixture, 0U);
        if (registration_metadata() || scenario_.starts_with("common-meta-scheduling-seven"))
            common_comms_.publish(*this, id, id + 1U);
    }
    static Return unsupported_registration(const char *event)
    {
        ++scheduling_specific_calls;
        record(event);
        return Return::NotSupported;
    }
    template<class T>
    static mel::RequestFor<T> unsupported(const char *event)
    {
        ++scheduling_specific_calls;
        record(event);
        std::promise<mel::ErrorOr<std::shared_ptr<T>>> promise;
        auto future = promise.get_future();
        promise.set_value(mel::ErrorOr<std::shared_ptr<T>>{mel::Error{
            mel::ErrorCode::Unsupported, "mock Scheduling operation is not implemented"}});
        return future;
    }
    MockCommonComms common_comms_{3U};
    ApplicationRegistration application_registration_;
    std::string scenario_;
    std::uint32_t complete_metadata_step_{};
    MockExecuteTaskAck execute_task_ack_;
    MockTaskExecuting task_executing_;
    ScheduleCreatedCallback created_;
    std::thread created_producer_;
    UpdateTrackListCallback update_;
    std::thread update_producer_;
    TaskEventsCallback events_;
    std::thread events_producer_;
    ScanPerformanceCallback performance_;
    std::thread performance_producer_;
};

/* Test-only negative control: count Scheduling-specific calls that reached
 * the mock's unsupported fallback, not calls handled by a dedicated scenario.
 * ExecuteTaskAck and TaskExecutingRep have separate registration probes. */
extern "C" __attribute__((visibility("default"))) unsigned mock_scheduling_specific_calls(void)
{ return scheduling_specific_calls.load(); }

irmel::ChannelCapability stacked_capability(const std::string& scenario)
{
    auto value = rich_channel_capability();
    value.setChannelTypes({irmel::ChannelType::StackedImage, irmel::ChannelType::Reserved1});
    value.setTaskScheduleDepth(scenario == "stacked-depth-zero" ? 0U :
                               scenario == "stacked-depth-max" ? UINT32_MAX : 23U);
    value.setChannelMetadataCapabilities({irmel::ChannelMetadataCapabilityType::ChannelCommsTestRep});
    if (scenario == "stacked-zero") {
        value.setHeight(0); value.setWidth(0); value.setBitDepth(0);
        value.setRowPitch(0); value.setBufferSize(0); value.setImageSize(0);
        value.setNumberOfBands(0); value.setImageBands({}); value.setNavFrames({});
    }
    return value;
}

/* Test-only synchronous reentry hook; never part of the production ABI.
 * The hook is consumed before invocation so recursive queries do not loop. */
unsigned stacked_reentry_operation{};
void (*stacked_reentry_callback)(){};
extern "C" __attribute__((visibility("default"))) void mock_stacked_reentry(
    unsigned operation, void (*callback)())
{ stacked_reentry_operation = operation; stacked_reentry_callback = callback; }
void stacked_reenter(unsigned operation)
{
    if (stacked_reentry_operation != operation) return;
    auto callback = std::exchange(stacked_reentry_callback, nullptr);
    if (callback) callback();
}

class MockStackedImageChannel final : public irmel::StackedImageChannel, public MockRouteOwner {
    MockLos3d los3d_;
ApplicationRegistration application_registration_;
public:
    explicit MockStackedImageChannel(std::string scenario,
        const std::shared_ptr<irmel::ImageListener>& listener)
        : scenario_{std::move(scenario)},
          listener_{std::dynamic_pointer_cast<irmel::StackedImageListener>(listener)}
    {
        if (listener && !listener_) throw std::runtime_error("expected StackedImageListener");
    }
    ~MockStackedImageChannel() override
    {
        if (scenario_ == "stacked-detach056-boundaries") c2_send_boundary(13U);
        if (los3d_.callback) los3d_.publish(*this, 1); // also after partial registration
        record("stacked_channel_destroyed");
    }
    mel::RequestFor<Return> sendKeepAliveRep() override
    {
        c2_send_boundary(13);
        record("keepalive_sent");
        if (scenario_ == "stack-listener:interop")
            return ready_request(std::make_shared<Return>(publish_interop_batch()));
        if (scenario_ == "stacked-keepalive-throw")
            throw std::runtime_error("mock Stacked keepalive send exception");
        if (scenario_ == "stacked-ada-common")
            return ready_request(std::make_shared<Return>(scenario_ == "stacked-return-fail" ? Return::Fail : Return::Success));
        return held_request(std::make_shared<Return>(scenario_ == "stacked-return-fail" ? Return::Fail : Return::Success), 13);
    }
    mel::RequestFor<irmel::ChannelCommsTestRep> send(irmel::ChannelCommsTestReq request) override
    {
        if (common_metadata_scenario(scenario_)) return common_comms_.send(scenario_, *this, request);
        c2_send_boundary(14);
        record("comms_sent");
        if (request.getCommandID() != 0x80000001U || request.getChannelID() != 0xf0000002U ||
            request.getRequestID() != 0xe0000003U)
            throw std::runtime_error("Stacked CommsTest IDs changed");
        if (scenario_ == "stacked-ada-common")
            return ready_request(std::make_shared<irmel::ChannelCommsTestRep>(
                request.getCommandID(), request.getRequestID()));
        return held_request(std::make_shared<irmel::ChannelCommsTestRep>(
            request.getCommandID(), request.getRequestID()), 14);
    }
    Return registerBuffer(std::shared_ptr<irmel::Buffer> buffer) override {
        if (listener_) {
            auto host = std::dynamic_pointer_cast<MockBuffer>(buffer);
            if (!host || std::find(stack_buffers_.begin(), stack_buffers_.end(), host) != stack_buffers_.end())
                return Return::Fail;
            stack_buffers_.push_back(std::move(host));
            return Return::Success;
        }
        if (application_registration(scenario_)) return application_registration_.call(scenario_, buffer, false, routes.get());
        record("stacked_forbidden_registration"); return Return::NotSupported; }
    Return unregisterBuffer(std::shared_ptr<irmel::Buffer> buffer) override {
        if (listener_) {
            const auto found = std::find(stack_buffers_.begin(), stack_buffers_.end(), buffer);
            if (found == stack_buffers_.end()) return Return::Fail;
            if (scenario_ == "stack-listener:observe-unsafe")
                publish_observed_stack(*found, true);
            stack_buffers_.erase(found);
            return Return::Success;
        }
        if (application_registration(scenario_)) return application_registration_.call(scenario_, buffer, true, routes.get());
        record("stacked_forbidden_registration"); return Return::NotSupported; }
    Return enable() override
    {
        record("stacked_enabled");
        if (scenario_ == "stacked-detach056-example")
            (void)mock_completion_release_family(13U, 1U);
        if (channel_lifecycle_fixture(scenario_)) return lifecycle_enable(scenario_);
        los3d_.enabled(*this, scenario_);
        if (listener_) {
            if (scenario_.starts_with("stack-listener:interop")) {
                return publish_interop_batch();
            } else if (scenario_ == "stack-listener:observe-wrap") {
                publish_stack();
            } else if (scenario_ == "stack-listener:observe-saturated") {
                std::thread producer{[this] { publish_observed_stack(stack_buffers_.at(0)); }};
                producer.join();
            } else if (scenario_.starts_with("stack-listener:observe-")) {
                if (scenario_ != "stack-listener:observe-unsafe")
                    publish_observed_stack(stack_buffers_.at(0));
            } else if (scenario_.starts_with("stack-listener-thread")) {
                std::thread producer{[this] { publish_stack(); }};
                producer.join();
            } else publish_stack();
        }
        standalone_enable_hook();
        stacked_reenter(1U);
        if (scenario_ == "stacked-enable-throw")
            throw std::runtime_error("mock Stacked enable exception");
        if (scenario_ == "stacked-enable-fail") return Return::Fail;
        return Return::Success;
    }
    Return disable() override
    {
        record("stacked_disabled");
        if (scenario_ == "stack-listener:interop" && !stack_buffers_.empty()) {
            // Deliver while the bridge is Disabling, even if the FIFO is full.
            if (publish_interop_stack(stack_buffers_.front(), Return::Success) != Return::Fail)
                std::abort();
        }
        if (scenario_ == "stack-listener:observe-inactive")
            publish_observed_stack(stack_buffers_.at(0), true);
        if (standalone_disable_scenario(scenario_)) return standalone_disable(scenario_, 6U, *routes);
        if (scenario_ == "common-meta-disable-fail") return Return::Fail;
        if (scenario_ == "stacked-disable-throw")
            throw std::runtime_error("mock Stacked disable exception");
        return scenario_ == "stacked-disable-fail" ? Return::Fail : Return::Success;
    }
    irmel::ChannelCapability getCapabilities() const override
    {
        stacked_reenter(2U);
        if (scenario_.rfind("stacked-capability-throw", 0) == 0)
            throw std::runtime_error("mock Stacked capability exception");
        auto value = stacked_capability(scenario_);
        advertise_los3d(value, scenario_);
        if (scenario_ == "stacked-capability-wrong")
            value.setChannelTypes({irmel::ChannelType::IRSTImage});
        return value;
    }
    Return registerMetadataCallback(
        CommonCommsCallback callback) override
    { return common_comms_.install(scenario_, *this, std::move(callback)); }
    Return registerMetadataCallback(const LosCallback& callback) override
    {
        if (scenario_.find("los45-") == std::string::npos) {
            record("stacked_forbidden_registration");
            return Return::NotSupported;
        }
        return los3d_.install(*this, scenario_, callback);
    }
private:
    Return publish_interop_batch()
    {
        if (!listener_ || stack_buffers_.size() < 2U) return Return::Fail;
        // Model a provider that stops a batch on the first non-success. The
        // fixture's keep-alive drives a further batch without a lifecycle reset.
        for (std::size_t i = 0; i < stack_buffers_.size(); ++i) {
            auto code = Return::Success;
            if (i + 1U == stack_buffers_.size()) {
                if (scenario_.ends_with("-refusal")) code = static_cast<Return>(UINT32_MAX);
                if (scenario_.ends_with("-throw")) code = Return::Fail;
            }
            const auto callback = publish_interop_stack(stack_buffers_[i], code);
            if (callback != Return::Success) return callback;
        }
        return Return::Success;
    }

    Return publish_interop_stack(const std::shared_ptr<MockBuffer>& host, Return code)
    {
        // Unique header IDs across batches, but the same registered Buffers
        // are genuinely checked out again after each successful release.
        irmel::StackFrameHeader header{0xfedcU, 9U, 0xabcdU,
            mel::UCI_ID{{0x80, 0x7f}, "cap-\xce\xbc"}, mel::UCI_ID{{0, 0xff}, ""},
            ++interop_id_, 0xfedcba98U, 0x8000U, 0xffffU, 24U, 17U, 0x80000001U};
        host->begin_callback();
        ++callback_buffers;
        ++buffers_outstanding;
        auto checkout = std::make_shared<StackReturnBuffer>(host, [host, code] {
            record("stack_interop_release_attempt");
            if (code == Return::Success && host->release() != Return::Success) std::abort();
            if (code == Return::Fail) throw std::runtime_error{"mock overflow release exception"};
        }, code);
        const auto result = listener_->onImageStack(*this, header, checkout);
        if (code == Return::Success && checkout.use_count() != 1) std::abort();
        if (result != Return::Success) record("stack_interop_callback_fail");
        return result;
    }

    void publish_observed_stack(const std::shared_ptr<MockBuffer>& host, bool inactive = false)
    {
        irmel::StackFrameHeader header{0, 0, 0, mel::UCI_ID{}, mel::UCI_ID{},
                                      57U, 0, 0, 0, 0, 0, 0};
        const bool unsafe = scenario_.ends_with("-unsafe");
        const bool deferred_failure = scenario_.ends_with("-deferred");
        const bool refused = scenario_.ends_with("-max") || scenario_.ends_with("-refusal");
        const bool throws = scenario_.ends_with("-throw");
        const bool malformed = scenario_.ends_with("-malformed");
        const bool mismatched = scenario_.ends_with("-mismatched");
        if (malformed) header.setActivityId(mel::UCI_ID{{}, std::string{"a\0b", 3}});
        if (!inactive && listener_->onImageStack(*this, header, {}) != Return::Fail) std::abort();
        auto first = std::make_shared<StackReturnBuffer>(host, [this, host, header, unsafe, deferred_failure, throws] {
            if (unsafe) std::abort();
            record("stack_observed_first_release");
            if (deferred_failure) {
                auto second = std::make_shared<StackReturnBuffer>(host, [] {
                    record("stack_observed_second_release");
                }, static_cast<Return>(UINT32_MAX));
                auto third = std::make_shared<StackReturnBuffer>(host, [] { std::abort(); });
                if (listener_->onImageStack(*this, header, second) != Return::Fail ||
                    listener_->onImageStack(*this, header, third) != Return::Fail) std::abort();
            }
            stacked_reenter(3U);
            if (throws) throw std::runtime_error{"mock stack release exception"};
        }, refused ? static_cast<Return>(scenario_.ends_with("-max") ? UINT32_MAX : 0x80000002U)
                   : Return::Success);
        const auto expected = inactive || mismatched || refused || throws || malformed || deferred_failure
                            ? Return::Fail : Return::Success;
        if (mismatched) {
            MockStackedImageChannel other{"stacked-basic", {}};
            if (listener_->onImageStack(other, header, first) != expected) std::abort();
        } else if (listener_->onImageStack(*this, header, first) != expected) std::abort();
        if (scenario_.ends_with("-overflow") || scenario_.ends_with("-saturated")) {
            auto second = std::make_shared<StackReturnBuffer>(host, [] {
                record("stack_observed_second_release");
            });
            if (listener_->onImageStack(*this, header, second) != Return::Success) std::abort();
        }
    }

    void publish_stack()
    {
        if (stack_buffers_.empty()) std::abort();
        for (std::size_t i = 0; i < stack_buffers_.size(); ++i)
            publish_stack_buffer(stack_buffers_[i], i);
    }

    void publish_stack_buffer(const std::shared_ptr<MockBuffer>& host, std::size_t ordinal)
    {
        const auto id = static_cast<std::uint32_t>(host->getContext());
        const auto previous = buffer_releases.load();
        listener_->onImage(*this, irmel::FrameHeader{}, host);
        if (buffer_releases.load() != previous) std::abort();
        irmel::StackFrameHeader header{0xfedcU, 9U, 0xabcdU,
            mel::UCI_ID{{0x80, 0x7f}, "cap-\xce\xbc"}, mel::UCI_ID{{0, 0xff}, ""},
            id, 0xfedcba98U, 0x8000U, 0xffffU, 24U, 17U, 0x80000001U};
        if (scenario_ == "stack-listener:rich") {
            // Distinct UTF-8 labels and mixed zero/high values, independent of
            // the host allocation. The pinned width/height backing is uint16.
            header.setActivityId(mel::UCI_ID{{0, 0xff}, "activity-\xe9\x9b\xaa-\xf0\x9f\x8c\x8d"});
            header.setPackedPixelsSize(UINT32_MAX);
            header.setDeadPixelMask(UINT32_MAX);
            header.setplatformId(UINT16_MAX);
            header.setStackDepth(UINT16_MAX);
            header.setTxaFOM(UINT8_MAX);
            header.setBitDepth(UINT8_MAX);
            header.setPixelDepth(0);
            if (ordinal != 0U) {
                header = irmel::StackFrameHeader{0, 0, 0,
                    mel::UCI_ID{{0x81, 0x7e}, "cap-\xce\xb2"},
                    mel::UCI_ID{{1, 0xfe}, "activity-\xc3\xa9"},
                    id, 0, UINT16_MAX, 0, 0, UINT8_MAX, 0};
            }
        }
        if (listener_->onImageStack(*this, header, {}) != Return::Fail) std::abort();
        const bool failing = scenario_.ends_with(":fail") || scenario_.ends_with(":throw");
        if (scenario_.ends_with(":malformed"))
            header.setActivityId(mel::UCI_ID{{}, std::string{"a\0b", 3}});
        if (scenario_.ends_with(":reentrant") || scenario_ == "stack-listener:observe-wrap") {
            // Each release reenters once, moving the exact next wrapper to
            // the executor. Total delivery exceeds its bounded live reserve.
            auto publish = [&](auto&& next, unsigned left) -> void {
                auto buffer = std::make_shared<StackReturnBuffer>(host,
                    left ? std::function<void()>{[&, left] { next(next, left - 1U); }} : nullptr);
                const auto result = listener_->onImageStack(*this, header, buffer);
                if (result != (left == 70U ? Return::Success : Return::Fail)) std::abort();
            };
            host->data()[0] = 0xa5;
            stack_returns_ = 0U;
            publish(publish, 70U);
            if (stack_returns_.exchange(0U) != 71U) std::abort();
            return;
        }
        host->data()[0] = static_cast<unsigned char>(0xa5U + ordinal);
        host->begin_callback();
        ++callback_buffers;
        ++buffers_outstanding;
        const auto received = listener_->onImageStack(*this, header, host);
        if (received != (failing || scenario_.ends_with(":malformed") ? Return::Fail : Return::Success) ||
            buffer_releases.load() != previous + 1U) std::abort();
        if (failing || scenario_.ends_with(":malformed")) return;
        // Capacity one in the overflow fixture: the second event still returns
        // its Buffer, but cannot replace the first header.
        if (scenario_.ends_with(":overflow")) {
            header.setStackId(0U);
            host->begin_callback();
            ++callback_buffers;
            ++buffers_outstanding;
            if (listener_->onImageStack(*this, header, host) != Return::Success ||
                buffer_releases.load() != previous + 2U) std::abort();
        }
    }
    inline static std::atomic<unsigned> stack_returns_{};

    class StackReturnBuffer final : public irmel::Buffer {
    public:
        StackReturnBuffer(std::shared_ptr<MockBuffer> original, std::function<void()> callback)
            : StackReturnBuffer{std::move(original), std::move(callback), Return::Success} {}
        StackReturnBuffer(std::shared_ptr<MockBuffer> original, std::function<void()> callback, Return code)
            : original_{std::move(original)}, callback_{std::move(callback)}, code_{code} {}
        ~StackReturnBuffer() override { if (!returned_) std::abort(); }
        Return init(void *, std::size_t, std::int64_t) override { std::abort(); }
        void *getBufferAddress() const override { std::abort(); }
        void *getImageAddress() const override { std::abort(); }
        std::int64_t getSize() const override { std::abort(); }
        std::int64_t getContext() const override { std::abort(); }
        Return getFlags(std::vector<irmel::BufferFlag>&) const override { std::abort(); }
        void addFlag(irmel::BufferFlag) override { std::abort(); }
        void setFlags(const std::vector<irmel::BufferFlag>&) override { std::abort(); }
        Return release() override
        {
            if (std::exchange(returned_, true)) std::abort();
            ++stack_returns_;
            if (callback_) callback_();
            return code_;
        }
    private:
        std::shared_ptr<MockBuffer> original_;
        std::function<void()> callback_;
        Return code_;
        bool returned_{};
    };
    MockCommonComms common_comms_{6U};
    std::string scenario_;
    std::uint32_t interop_id_{};
    std::shared_ptr<irmel::StackedImageListener> listener_;
    std::vector<std::shared_ptr<MockBuffer>> stack_buffers_;
};

class MockControl final : public irmel::Control {
public:
    explicit MockControl(std::string instance) : instance_{std::move(instance)}
    {
        if (channel_lifecycle_fixture(instance_)) {
            auto capability = rich_channel_capability();
            capability.setChannelTypes({irmel::ChannelType::IRSTTrack, irmel::ChannelType::IRSTImage,
                irmel::ChannelType::CommandAndControl, irmel::ChannelType::Scheduling,
                irmel::ChannelType::HealthAndStatus, irmel::ChannelType::Instrumentation,
                irmel::ChannelType::StackedImage});
            capabilities_.push_back(std::move(capability));
            return;
        }
        if (application_registration(instance_) || common_metadata_scenario(instance_)) {
            for (auto type : {irmel::ChannelType::CommandAndControl, irmel::ChannelType::HealthAndStatus, irmel::ChannelType::IRSTImage, irmel::ChannelType::StackedImage}) {
                irmel::ChannelCapability value; value.setChannelTypes({type}); capabilities_.push_back(std::move(value));
            }
            if (common_metadata_scenario(instance_) || instance_.starts_with("registration020-")) {
                irmel::ChannelCapability value;
                value.setChannelTypes({irmel::ChannelType::Scheduling});
                capabilities_.push_back(std::move(value));
            }
            if (common_metadata_scenario(instance_) || instance_.starts_with("registration020-")) {
                irmel::ChannelCapability value;
                value.setChannelTypes({irmel::ChannelType::Instrumentation});
                capabilities_.push_back(std::move(value));
            }
            if (common_metadata_scenario(instance_) || instance_.starts_with("registration020-")) {
                irmel::ChannelCapability value;
                value.setChannelTypes({irmel::ChannelType::IRSTTrack});
                capabilities_.push_back(std::move(value));
            }
            return;
        }
        if (instance_.starts_with("stacked-") || instance_.starts_with("stack-listener")) {
            if (instance_ != "stacked-empty") {
                auto capability = stacked_capability(instance_);
                if (instance_ == "stacked-not-advertised")
                    capability.setChannelTypes({irmel::ChannelType::CommandAndControl});
                capabilities_.push_back(std::move(capability));
            }
            irmel::ChannelCapability c2;
            c2.setChannelTypes({irmel::ChannelType::CommandAndControl});
            if (instance_ != "stacked-empty") capabilities_.push_back(std::move(c2));
            return;
        }
        if (instance_.rfind("image-control-", 0U) == 0U) {
            capabilities_.push_back(control_image_capability());
            return;
        }
        if (instance_.rfind("discovery-", 0U) == 0U) {
            if (instance_ == "discovery-empty") return;
            const std::array types{irmel::ChannelType::CommandAndControl,
                irmel::ChannelType::HealthAndStatus, irmel::ChannelType::IRSTImage,
                irmel::ChannelType::StackedImage};
            for (std::size_t i = 0; i < types.size(); ++i) {
                // Four required detector identities with unconfigured images.
                // Rich mode additionally exercises every nested collection.
                auto value = instance_ == "discovery-rich" ?
                    rich_channel_capability() : irmel::ChannelCapability{};
                value.setChanID(metadata_id(static_cast<std::uint8_t>(0x10U + i),
                    "discovery-" + std::to_string(i) + "-\xCE\xB1"));
                value.setChannelTypes(instance_ == "discovery-rich" ?
                    std::vector<irmel::ChannelType>{types[i],
                        irmel::ChannelType::Instrumentation, irmel::ChannelType::Reserved2} :
                    std::vector<irmel::ChannelType>{types[i]});
                capabilities_.push_back(std::move(value));
            }
            if (instance_ == "discovery-malformed")
                capabilities_.back().setChannelMetadataCapabilities(
                    {static_cast<irmel::ChannelMetadataCapabilityType>(99U)});
            if (instance_ == "discovery-bad-label")
                capabilities_.back().setChanID(metadata_id(1U, std::string{"bad\0label", 9}));
            return;
        }
        irmel::ChannelCapability capability;
        if (instance_.rfind("health-",0)==0)
            capability.setChannelTypes({irmel::ChannelType::HealthAndStatus});
        else if (instance_.rfind("instr-",0)==0)
            capability.setChannelTypes({irmel::ChannelType::Instrumentation});
        else if (instance_.rfind("track-",0)==0)
            capability.setChannelTypes({irmel::ChannelType::IRSTTrack});
        /* IRMEL-ADA-011: "sched-" providers publish Scheduling alongside C2;
         * "sched-not-advertised" is the conditional-absence negative control. */
        else if ((instance_.rfind("sched-",0)==0 && instance_ != "sched-not-advertised") ||
                 /* The shared public common-Channel scenario; only C2 reads
                    Control capabilities and it still finds CommandAndControl. */
                 instance_ == "completion-scale")
            capability.setChannelTypes({irmel::ChannelType::CommandAndControl,
                                        irmel::ChannelType::Scheduling});
        else if (instance_ != "c2-control-capability-wrong")
            capability.setChannelTypes({irmel::ChannelType::CommandAndControl});
        capabilities_.push_back(std::move(capability));
        if (instance_ == "health-common") {
            irmel::ChannelCapability c2_capability;
            c2_capability.setChannelTypes({irmel::ChannelType::CommandAndControl});
            capabilities_.push_back(std::move(c2_capability));
        }
    }
    ~MockControl() override
    {
        /* Every buffer handed to a listener must have had exactly one release
         * attempt, or still be legitimately checked out by the bridge. A
         * failed release still counts as that one attempt: the bridge must
         * never retry it, and must never let a destructor retry it either.
         *
         * Corrective (PR #42 second review): the accounting is now stated as
         *
         *     callbacks == release attempts + still checked out
         *
         * rather than callbacks == release attempts. The corrected bridge has
         * one path that deliberately never calls release() at all: when it
         * cannot obtain a dedicated retention slot for a buffer, it keeps the
         * buffer permanently rather than risk an uncertain result it could not
         * own. Such a buffer is still checked out, so it belongs in the third
         * term. This is strictly stronger than deleting the check: an
         * unexplained missing release still aborts, because it would have to
         * show up as neither released nor outstanding. */
        if (callback_buffers.load() !=
            buffer_releases.load() + buffers_outstanding.load()) std::abort();
        ++controls_destroyed;
        record("control_destroyed");
    }
    Return init(const std::string& aperture) override
    {
        record("init_called");
        if (instance_ == "bad-alloc-init") throw std::bad_alloc{};
        if (instance_ == "throw-init") throw std::runtime_error("mock init exception");
        if (instance_ == "init-fail" || aperture == "reject") return Return::Fail;
        initialized_ = true; return Return::Success;
    }
    const std::vector<irmel::ChannelCapability>& getCapabilities() const override
    {
        if (instance_.rfind("discovery-", 0U) == 0U) {
            if (!initialized_) throw std::logic_error("discovery before init");
            if (instance_ == "discovery-throw") throw std::runtime_error("mock discovery exception");
            if (instance_ == "discovery-unknown-throw") throw 42;
            if (instance_ == "discovery-bad-alloc") throw std::bad_alloc{};
            record("discovery_called");
        }
        if (instance_ == "stacked-discovery-throw")
            throw std::runtime_error("mock Stacked discovery exception");
        return capabilities_;
    }
    mel::VersionInfo getVersionInfo() const override
    {
        if (!initialized_) throw std::logic_error("mock not initialized");
        if (instance_ == "throw-version") throw std::runtime_error("mock version exception");
        if (instance_ == "throw-version-utf8") throw std::runtime_error("mock \xC2\xB5 exception");
        if (instance_ == "throw-version-oversized")
            throw std::runtime_error(std::string(5000U, 'x') + "\xC2\xB5");
        if (instance_ == "bad-alloc-version") throw std::bad_alloc{};
        if (instance_ == "invalid-utf8-version") return {1, 2, std::string{"bad\xC3\x28", 5}, "unchanged"};
        if (instance_ == "nul-version") return {1, 2, std::string{"bad\0vendor", 10}, "unchanged"};
        return {UINT32_C(0x12345678), UINT32_C(0x90abcdef),
                "Mock IR Provider \xC2\xB5", "Deterministic task 001 provider"};
    }
    std::shared_ptr<irmel::Channel> attachChannel(const irmel::Config& config) override
    {
        if (!channel_lifecycle_fixture(instance_)) return attach_with_routes(config);
        if (!lifecycle_channel_.expired()) std::abort();
        constexpr std::string_view prefix = "lifecycle051:";
        const auto profile = std::string_view{instance_}.substr(prefix.size(),
            instance_.find(':', prefix.size()) - prefix.size());
        using Type = irmel::ChannelType;
        const auto expected = profile == "track" ? Type::IRSTTrack :
            profile == "image" || profile == "image-control" ? Type::IRSTImage :
            profile == "c2" ? Type::CommandAndControl : profile == "scheduling" ? Type::Scheduling :
            profile == "health" ? Type::HealthAndStatus : profile == "instrumentation" ? Type::Instrumentation :
            profile == "stacked" || profile == "stacked-listener" ? Type::StackedImage : Type::Reserved1;
        const auto& id = config.getChanID();
        const auto& platform = config.getPlatform();
        const auto& location = config.getSensorLocation();
        const auto& listener = config.getImgLstnr();
        if (expected == Type::Reserved1 || config.getChannelType() != expected ||
            id.getDescriptiveLabel() != "consumer channel" || platform.getDescriptiveLabel() != "consumer platform" ||
            location.getOffsetX() != 1.25 || location.getOffsetY() != -2.5 || location.getOffsetZ() != 3.75 ||
            location.getLocationId().getKey() != "station" || location.getLocationId().getSystemName() != "platform" ||
            static_cast<bool>(listener) != (expected == Type::IRSTImage || profile == "stacked-listener") ||
            static_cast<bool>(std::dynamic_pointer_cast<irmel::StackedImageListener>(listener)) !=
                (profile == "stacked-listener") ||
            config.getSupportsSystemTrackData() || config.getSupportsTrackDataUpdates()) std::abort();
        for (std::size_t i = 0; i < mel::UUID_SIZE; ++i)
            if (id.getUUID()[i] != 0xa0U + i || platform.getUUID()[i] != 0xf0U + i) std::abort();
        record("lifecycle_config_verified");
        auto channel = attach_with_routes(config);
        lifecycle_channel_ = channel;
        return channel;
    }

private:
    std::shared_ptr<irmel::Channel> attach_with_routes(const irmel::Config& config)
    {
        auto channel = attach(config);
        if (auto *owner = dynamic_cast<MockRouteOwner*>(channel.get())) {
            owner->routes = routes_;
            owner->self = channel;
        }
        return channel;
    }
    std::shared_ptr<irmel::Channel> attach(const irmel::Config& config)
    {
        // Discovery scenarios must never mutate channel or callback state.
        if (instance_.rfind("discovery-", 0U) == 0U) std::abort();
        record("channel_attached");
        if (instance_ == "attach-throw") throw std::runtime_error("mock attach exception");
        if (instance_ == "image-disable041-wrong-concrete" &&
            config.getChannelType() == irmel::ChannelType::IRSTImage)
            return std::make_shared<MockHealthStatusChannel>(instance_);
        if (instance_ == "attach-null" || instance_ == "c2-attach-null") return {};
        if (config.getChannelType() == irmel::ChannelType::IRSTTrack) {
            if (instance_ == "track-attach-null") return {};
            if (instance_ == "track-wrong-concrete" ||
                instance_ == "track-open-detach-fail")
                return std::make_shared<MockHealthStatusChannel>(instance_);
            if (instance_ == "track-config") {
                const auto& channel_id = config.getChanID();
                const auto& platform = config.getPlatform();
                const auto& location = config.getSensorLocation();
                for (std::size_t i = 0; i < mel::UUID_SIZE; ++i)
                    if (channel_id.getUUID()[i] != i ||
                        platform.getUUID()[i] != static_cast<std::uint8_t>(0xf0U + i))
                        throw std::runtime_error("mock Track ID conversion mismatch");
                if (channel_id.getDescriptiveLabel() != "IR track channel" ||
                    platform.getDescriptiveLabel() != "test platform" ||
                    location.getOffsetX() != 1.25 || location.getOffsetY() != -2.5 ||
                    location.getOffsetZ() != 3.75 ||
                    location.getLocationId().getKey() != "station-1" ||
                    location.getLocationId().getSystemName() != "mock-aircraft" ||
                    config.getImgLstnr())
                    throw std::runtime_error("mock Track configuration conversion mismatch");
            }
            return std::make_shared<MockTrackChannel>(instance_);
        }
        if (config.getChannelType() == irmel::ChannelType::StackedImage) {
            record("stacked_attach_requested");
            if (instance_ == "stacked-attach-throw")
                throw std::runtime_error("mock Stacked attach exception");
            if (instance_ == "stacked-attach-null") return {};
            if (instance_ == "stacked-wrong-concrete" || instance_ == "stacked-open-detach-fail")
                return std::make_shared<MockImageChannel>(instance_, config.getImgLstnr());
            if (instance_ == "stacked-config") {
                const auto& channel_id = config.getChanID();
                const auto& platform = config.getPlatform();
                const auto& location = config.getSensorLocation();
                for (std::size_t i = 0; i < mel::UUID_SIZE; ++i)
                    if (channel_id.getUUID()[i] != static_cast<std::uint8_t>(0xa0U + i) ||
                        platform.getUUID()[i] != static_cast<std::uint8_t>(0xf0U + i))
                        throw std::runtime_error("mock Stacked ID conversion mismatch");
                if (channel_id.getDescriptiveLabel() != "IR stacked \xCE\xBC channel" ||
                    platform.getDescriptiveLabel() != "test platform" ||
                    location.getOffsetX() != 1.25 || location.getOffsetY() != -2.5 ||
                    location.getOffsetZ() != 3.75 ||
                    location.getLocationId().getKey() != "station-1" ||
                    location.getLocationId().getSystemName() != "mock-aircraft" ||
                    static_cast<std::uint32_t>(config.getChannelType()) != 6U ||
                    config.getImgLstnr() || config.getSupportsSystemTrackData() ||
                    config.getSupportsTrackDataUpdates())
                    throw std::runtime_error("mock Stacked configuration conversion mismatch");
                record("stacked_config_verified");
            }
            if (instance_ == "stack-listener-refused" && config.getImgLstnr()) return {};
            return std::make_shared<MockStackedImageChannel>(instance_, config.getImgLstnr());
        }
        if (config.getChannelType() == irmel::ChannelType::Scheduling) {
            record("scheduling_attach_requested");
            if (instance_ == "sched-attach-throw")
                throw std::runtime_error("mock Scheduling attach exception");
            if (instance_ == "sched-attach-null") return {};
            if (instance_ == "sched-wrong-concrete" || instance_ == "sched-open-detach-fail")
                return std::make_shared<MockHealthStatusChannel>(instance_);
            if (instance_ == "sched-config") {
                const auto& channel_id = config.getChanID();
                const auto& platform = config.getPlatform();
                const auto& location = config.getSensorLocation();
                for (std::size_t i = 0; i < mel::UUID_SIZE; ++i)
                    if (channel_id.getUUID()[i] != static_cast<std::uint8_t>(0xa0U + i) ||
                        platform.getUUID()[i] != static_cast<std::uint8_t>(0xf0U + i))
                        throw std::runtime_error("mock Scheduling ID conversion mismatch");
                if (channel_id.getDescriptiveLabel() != "IR scheduling \xCE\xBC channel" ||
                    platform.getDescriptiveLabel() != "test platform" ||
                    location.getOffsetX() != 1.25 || location.getOffsetY() != -2.5 ||
                    location.getOffsetZ() != 3.75 ||
                    location.getLocationId().getKey() != "station-1" ||
                    location.getLocationId().getSystemName() != "mock-aircraft" ||
                    static_cast<std::uint32_t>(config.getChannelType()) != 3U ||
                    config.getImgLstnr() || config.getSupportsSystemTrackData() ||
                    config.getSupportsTrackDataUpdates())
                    throw std::runtime_error("mock Scheduling configuration conversion mismatch");
                record("scheduling_config_verified");
            }
            return std::make_shared<MockSchedulingChannel>(instance_);
        }
        if (config.getChannelType() == irmel::ChannelType::Instrumentation) {
            if (instance_ == "instr-attach-null") return {};
            if (instance_ == "instr-wrong-type" || instance_ == "instr-open-detach-fail")
                return std::make_shared<MockHealthStatusChannel>(instance_);
            if (instance_ == "instr-config") {
                const auto& channel_id = config.getChanID();
                const auto& platform = config.getPlatform();
                const auto& location = config.getSensorLocation();
                for (std::size_t i = 0; i < mel::UUID_SIZE; ++i)
                    if (channel_id.getUUID()[i] != i ||
                        platform.getUUID()[i] != static_cast<std::uint8_t>(0xf0U + i))
                        throw std::runtime_error("mock Instrumentation ID conversion mismatch");
                if (channel_id.getDescriptiveLabel() != "IR instrumentation channel" ||
                    platform.getDescriptiveLabel() != "test platform" ||
                    location.getOffsetX() != 1.25 || location.getOffsetY() != -2.5 ||
                    location.getOffsetZ() != 3.75 ||
                    location.getLocationId().getKey() != "station-1" ||
                    location.getLocationId().getSystemName() != "mock-aircraft" ||
                    config.getImgLstnr())
                    throw std::runtime_error(
                        "mock Instrumentation configuration conversion mismatch");
            }
            return std::make_shared<MockInstrumentationChannel>(instance_);
        }
        if (config.getChannelType() == irmel::ChannelType::HealthAndStatus)
            return std::make_shared<MockHealthStatusChannel>(instance_);
        if (config.getChannelType() == irmel::ChannelType::CommandAndControl) {
            if (instance_ == "c2-wrong-type")
                return std::make_shared<MockImageChannel>(instance_, config.getImgLstnr());
            if (instance_ == "c2-config") {
                const auto& channel_id = config.getChanID();
                const auto& platform = config.getPlatform();
                const auto& location = config.getSensorLocation();
                for (std::size_t i = 0; i < mel::UUID_SIZE; ++i)
                    if (channel_id.getUUID()[i] != i ||
                        platform.getUUID()[i] != static_cast<std::uint8_t>(0xf0U + i))
                        throw std::runtime_error("mock C2 ID conversion mismatch");
                if (channel_id.getDescriptiveLabel() != "IR C2 channel" ||
                    platform.getDescriptiveLabel() != "test platform" ||
                    location.getOffsetX() != 1.25 || location.getOffsetY() != -2.5 ||
                    location.getOffsetZ() != 3.75 ||
                    location.getLocationId().getKey() != "station-1" ||
                    location.getLocationId().getSystemName() != "mock-aircraft" ||
                    config.getImgLstnr())
                    throw std::runtime_error("mock C2 configuration conversion mismatch");
            }
            return std::make_shared<MockC2Channel>(instance_);
        }
        if (config.getChannelType() != irmel::ChannelType::IRSTImage) return {};
        if (instance_ == "image-control-wrong-type" ||
            instance_ == "image-control-open-detach-fail")
            return std::make_shared<MockHealthStatusChannel>(instance_);
        if (instance_ == "success") {
            const auto& channel_id = config.getChanID();
            const auto& platform = config.getPlatform();
            const auto& location = config.getSensorLocation();
            for (std::size_t i = 0; i < mel::UUID_SIZE; ++i) {
                if (channel_id.getUUID()[i] != i ||
                    platform.getUUID()[i] != static_cast<std::uint8_t>(0xf0U + i))
                    throw std::runtime_error("mock ID conversion mismatch");
            }
            if (channel_id.getDescriptiveLabel() != "IR image channel" ||
                platform.getDescriptiveLabel() != "test platform" ||
                location.getOffsetX() != 1.25 || location.getOffsetY() != -2.5 ||
                location.getOffsetZ() != 3.75 || location.getLocationId().getKey() != "station-1" ||
                location.getLocationId().getSystemName() != "mock-aircraft")
                throw std::runtime_error("mock configuration conversion mismatch");
        }
        {
            std::lock_guard lock{callback_barrier->mutex};
            callback_barrier->callback_inside = false;
            callback_barrier->disable_called = false;
            if (instance_ == "image-disable041-inflight") callback_barrier->callback_returned = false;
        }
        auto scenario = instance_;
        if (scenario == "mixed-float32") {
            switch (config.getChanID().getUUID()[0]) {
            case 1: scenario = "registration020-acquisition-f32-pixel-binary32"; break;
            case 2: scenario = "registration020-acquisition-f32-pixel-big"; break;
            case 3: scenario = "registration020-acquisition-u16-pixel-cycles"; break;
            default: return {};
            }
        }
        auto image = std::make_shared<MockImageChannel>(scenario, config.getImgLstnr(), config.getChanID());
        if (instance_ == "image-control-attach-reentry" ||
            instance_ == "image-control-attach-reentry-throw") {
            auto buffer = std::make_shared<ControlUnexpectedBuffer>(nullptr);
            irmel::FrameHeader header;
            config.getImgLstnr()->onImage(*image, header, buffer);
            record("control_attach_callback_returned");
            if (instance_ == "image-control-attach-reentry-throw")
                throw std::runtime_error("attach exception after listener exposure");
        }
        return image;
    }
public:
    Return detachChannel(std::shared_ptr<irmel::Channel> channel) override
    {
        if (!detach_failed_ && instance_.starts_with("image-detach056g-return-")) {
            if (!std::dynamic_pointer_cast<MockImageChannel>(channel)) std::abort();
            detach_failed_ = true;
            record("channel_detach_failed");
            if (instance_.ends_with("throw")) throw std::runtime_error("mock Image detach exception");
            if (instance_.ends_with("bad-pointer")) return Return::BadPointer;
            if (instance_.ends_with("not-supported")) return Return::NotSupported;
            if (instance_.ends_with("not-implemented")) return Return::NotImplemented;
            if (instance_.ends_with("high-bit")) return static_cast<Return>(0x80000051U);
            if (instance_.ends_with("max")) return static_cast<Return>(UINT32_MAX);
            std::abort();
        }
        if (instance_ == "stacked-detach056-boundaries" || instance_ == "c2-detach056b-boundaries" ||
            instance_ == "health-detach056c-boundaries" || instance_ == "instr-detach056d-boundaries" ||
            instance_ == "sched-detach056e-boundaries" || instance_ == "track-detach056f-return-max")
            c2_send_boundary(14U);
        if (!detach_failed_ && (instance_.starts_with("track-detach056f-return-") ||
                               instance_ == "track-detach056f-throw")) {
            if (!std::dynamic_pointer_cast<MockTrackChannel>(channel)) std::abort();
            detach_failed_ = true;
            record("channel_detach_failed");
            if (instance_.ends_with("throw")) throw std::runtime_error("mock Track detach exception");
            if (instance_.ends_with("bad-pointer")) return Return::BadPointer;
            if (instance_.ends_with("not-supported")) return Return::NotSupported;
            if (instance_.ends_with("not-implemented")) return Return::NotImplemented;
            if (instance_.ends_with("unknown")) return static_cast<Return>(0x80000051U);
            if (instance_.ends_with("max")) return static_cast<Return>(UINT32_MAX);
            std::abort();
        }
        if (!detach_failed_ && (instance_.starts_with("sched-detach056e-return-") ||
                               instance_ == "sched-detach056e-throw")) {
            if (!std::dynamic_pointer_cast<MockSchedulingChannel>(channel)) std::abort();
            detach_failed_ = true;
            record("channel_detach_failed");
            if (instance_.ends_with("throw")) throw std::runtime_error("mock Scheduling detach exception");
            if (instance_.ends_with("fail")) return Return::Fail;
            if (instance_.ends_with("bad-pointer")) return Return::BadPointer;
            if (instance_.ends_with("not-supported")) return Return::NotSupported;
            if (instance_.ends_with("not-implemented")) return Return::NotImplemented;
            if (instance_.ends_with("unknown")) return static_cast<Return>(0x80000051U);
            if (instance_.ends_with("max")) return static_cast<Return>(UINT32_MAX);
            std::abort();
        }
        if (!detach_failed_ && (instance_.starts_with("instr-detach056d-return-") ||
                               instance_ == "instr-detach056d-throw")) {
            if (!std::dynamic_pointer_cast<MockInstrumentationChannel>(channel)) std::abort();
            detach_failed_ = true;
            record("channel_detach_failed");
            if (instance_.ends_with("throw")) throw std::runtime_error("mock Instrumentation detach exception");
            if (instance_.ends_with("fail")) return Return::Fail;
            if (instance_.ends_with("bad-pointer")) return Return::BadPointer;
            if (instance_.ends_with("not-supported")) return Return::NotSupported;
            if (instance_.ends_with("not-implemented")) return Return::NotImplemented;
            if (instance_.ends_with("unknown")) return static_cast<Return>(0x80000051U);
            if (instance_.ends_with("max")) return static_cast<Return>(UINT32_MAX);
            std::abort();
        }
        if (!detach_failed_ && (instance_.starts_with("health-detach056c-return-") ||
                                instance_ == "health-detach056c-throw")) {
            if (!std::dynamic_pointer_cast<MockHealthStatusChannel>(channel)) std::abort();
            detach_failed_ = true;
            record("channel_detach_failed");
            if (instance_.ends_with("throw")) throw std::runtime_error("mock Health detach exception");
            if (instance_.ends_with("bad-pointer")) return Return::BadPointer;
            if (instance_.ends_with("not-supported")) return Return::NotSupported;
            if (instance_.ends_with("not-implemented")) return Return::NotImplemented;
            if (instance_.ends_with("unknown")) return static_cast<Return>(0x80000051U);
            if (instance_.ends_with("max")) return static_cast<Return>(UINT32_MAX);
            std::abort();
        }
        if (channel_lifecycle_fixture(instance_)) {
            const auto attached = lifecycle_channel_.lock();
            if (!attached || attached != channel || attached.owner_before(channel) ||
                channel.owner_before(attached)) std::abort();
        }
        if (instance_ == "instr-disable035-handoff" || instance_ == "common-meta-instrumentation-handoff")
            std::dynamic_pointer_cast<MockInstrumentationChannel>(channel)->retire_detach_payload();
        if (instance_.starts_with("track-disable038-handoff-") || instance_ == "track-disable038-admitted-copy" ||
            instance_ == "common-meta-track-handoff" || instance_ == "common-meta-track-admitted-copy")
            std::dynamic_pointer_cast<MockTrackChannel>(channel)->retire_detach_payload();
        if (!std::dynamic_pointer_cast<MockImageChannel>(channel) &&
            !std::dynamic_pointer_cast<MockC2Channel>(channel) &&
            !std::dynamic_pointer_cast<MockHealthStatusChannel>(channel) &&
            !std::dynamic_pointer_cast<MockInstrumentationChannel>(channel) &&
            !std::dynamic_pointer_cast<MockTrackChannel>(channel) &&
            !std::dynamic_pointer_cast<MockSchedulingChannel>(channel) &&
            !std::dynamic_pointer_cast<MockStackedImageChannel>(channel)) std::abort();
        if (instance_ == "candidate43-detach-fail" || instance_ == "preproc44-detach-fail" ||
            instance_.ends_with("los45-refusal") || instance_ == "lf46-refusal") {
            if (!detach_failed_) {
                retained_image_ = channel;
                detach_failed_ = true;
                record("channel_detach_failed");
                return Return::Fail;
            }
            if (retained_image_ != channel) std::abort();
            retained_image_.reset();
        }
        if (instance_.starts_with("stacked-detach056-return-") && !detach_failed_) {
            if (!std::dynamic_pointer_cast<MockStackedImageChannel>(channel)) std::abort();
            retained_image_ = channel;
            detach_failed_ = true;
            record("channel_detach_failed");
            if (instance_.ends_with("bad-pointer")) return Return::BadPointer;
            if (instance_.ends_with("not-supported")) return Return::NotSupported;
            if (instance_.ends_with("not-implemented")) return Return::NotImplemented;
            if (instance_.ends_with("unknown")) return static_cast<Return>(UINT32_MAX);
            std::abort();
        }
        if (instance_.starts_with("stacked-detach056-return-")) {
            if (retained_image_ != channel) std::abort();
            retained_image_.reset();
        }
        if (instance_ == "stacked-detach-throw" && !detach_failed_) {
            detach_failed_ = true;
            record("channel_detach_failed");
            throw std::runtime_error("mock detach exception");
        }
        /* IRMEL-ADA-056B: exactly one refused or throwing C2 detach; a later
         * explicit Close retry detaches successfully. */
        if (instance_ == "c2-metadata-select-close-detach-fail") {
            record("channel_detach_failed");
            return Return::Fail;
        }
        if ((instance_.starts_with("c2-detach056b-return-") || instance_ == "c2-detach056b-throw" ||
             instance_ == "c2-detach056b-held-fail") && !detach_failed_) {
            if (!std::dynamic_pointer_cast<MockC2Channel>(channel)) std::abort();
            detach_failed_ = true;
            record("channel_detach_failed");
            if (instance_ == "c2-detach056b-throw") throw std::runtime_error("mock C2 detach exception");
            if (instance_.ends_with("bad-pointer")) return Return::BadPointer;
            if (instance_.ends_with("not-supported")) return Return::NotSupported;
            if (instance_.ends_with("not-implemented")) return Return::NotImplemented;
            if (instance_.ends_with("unknown")) return static_cast<Return>(UINT32_MAX);
            if (instance_ == "c2-detach056b-held-fail") return Return::Fail;
            std::abort();
        }
        if ((instance_ == "common-meta-disable019-detach-fail" ||
             instance_ == "common-meta-disable019-failed-detach" ||
             instance_ == "sched-disable031-detach-fail" ||
             instance_ == "sched-disable031-failed-detach" ||
             instance_ == "sched-disable031-pending-failed-detach" ||
             instance_.rfind("c2-comms-r1-close-detach", 0U) == 0U ||
             instance_ == "common-meta-detach-fail" ||
             instance_ == "common-meta-scheduling-deferred-detach" ||
             instance_ == "common-meta-instrumentation-deferred-detach" ||
             instance_ == "common-meta-track-deferred-detach" ||
             instance_ == "stacked-detach-fail" ||
             instance_ == "stacked-enabled-detach-fail" ||
             instance_ == "stacked-open-detach-fail" ||
             instance_ == "stacked-capability-throw-detach-fail" ||
             instance_ == "stacked-deferred-detach-fail" ||
             instance_ == "detach-fail" || instance_ == "release053-frame-detach" ||
             instance_ == "image-disable041-deferred-detach" ||
             (instance_ == "registration020-acquisition-pixel-detach" &&
              std::dynamic_pointer_cast<MockImageChannel>(channel)->delivered_cycle()) ||
             instance_ == "image-control-detach-fail" ||
             instance_ == "image-control-open-detach-fail" ||
             /* Deterministic Image Navigation completion-vs-Close corrective
                regression: the first detach fails exactly once, a later Close
                retry detaches successfully. */
             instance_ == "navigation-hold-detach-fail" || instance_ == "image-detach056g-request-refuse" ||
             instance_ == "c2-detach-fail" ||
             instance_ == "health-detach-fail" ||
             instance_ == "instr-detach-fail" ||
             instance_ == "instr-open-detach-fail" ||
             instance_ == "instr-disable035-detach-fail" ||
             instance_ == "instr-disable035-sticky-detach" ||
             instance_ == "instr-disable035-close-retry" ||
             instance_ == "instr-disable035-deferred-detach" ||
             instance_ == "track-disable038-detach-fail" ||
             instance_ == "track-disable038-sticky-detach" ||
             instance_ == "track-disable038-close-retry" ||
             instance_ == "track-disable038-deferred-detach" ||
             instance_ == "track-detach-fail" ||
             instance_ == "track-update-detach-fail" ||
             instance_ == "track-response-detach-fail" ||
             instance_ == "track-open-detach-fail" ||
             /* IRMEL-ADA-009: Image ODM owner under a failed provider detach. */
             instance_ == "odm-detach-fail" ||
             /* IRMEL-ADA-010: Image LineOfSightQuaternion owner under a failed
                provider detach. */
             instance_ == "losq-detach-fail" ||
             /* IRMEL-ADA-011: Scheduling owner and open-time rollback detach
                failures. */
             instance_ == "sched-stare-detach-fail" ||
             instance_ == "sched-scan-detach-fail" ||
             instance_ == "sched-track-detach-fail" ||
             instance_ == "sched-prioritized-detach-fail" ||
             instance_ == "sched-detach-fail" ||
             instance_ == "sched-enabled-detach-fail" ||
             instance_ == "sched-open-detach-fail" ||
             instance_ == "sched-capability-throw-detach-fail" ||
             /* IRMEL-ADA-012: ExecuteTaskAck owner under a failed detach. */
             instance_ == "sched-ack-detach-fail" ||
             instance_ == "sched-ack-deferred-detach-fail" ||
             /* IRMEL-ADA-013: TaskExecutingRep (alone or with ExecuteTaskAck)
                under a failed detach. */
             instance_ == "sched-rep-detach-fail" ||
             instance_ == "sched-rep-deferred-detach-fail" ||
             instance_ == "sched-both-detach-fail" ||
             instance_ == "sched-created-detach-fail" ||
             instance_ == "sched-update-detach-fail" ||
             instance_ == "sched-events-detach-fail" ||
             instance_ == "sched-performance-detach-fail") && !detach_failed_) {
            detach_failed_ = true;
            record("channel_detach_failed");
            return Return::Fail;
        }
        record("channel_detached"); return Return::Success;
    }
private:
    std::shared_ptr<CommonCommsRoutes> routes_ = std::make_shared<CommonCommsRoutes>();
    std::string instance_;
    bool initialized_{};
    bool detach_failed_{};
    std::shared_ptr<irmel::Channel> retained_image_;
    std::weak_ptr<irmel::Channel> lifecycle_channel_;
    std::vector<irmel::ChannelCapability> capabilities_;
};
struct UnloadRecorder {
    ~UnloadRecorder()
    {
        // Intentionally retained graphs can leave this DSO loaded until process
        // exit, after the fixture has checked and removed its temporary log
        // directory. A live sink still records the event, and other I/O errors
        // (including a failed write) must not be hidden.
        ams_mel_test_timeline::record("library_unloaded");
        ams_mel_test_timeline::lifetime("library_unloaded", -1,
            ams_mel_test_timeline::MissingLifetimeSink::AllowAtUnload);
        /* Test-only fixture. Its destructor calls back into executable code
         * while the facade's last dlclose is still on the stack. */
        if (auto hook = shutdown_unload_hook.load()) hook();
    }
    MockHook shutdown_unload_hook{};
} unload_recorder;

extern "C" __attribute__((visibility("default"))) void mock_shutdown_unload_hook(void (*hook)())
{
    unload_recorder.shutdown_unload_hook = hook;
}
/* IRMEL-ADA-009: constructed after unload_recorder, therefore destroyed before
 * it: the non-quiescing ODM producer is joined before "library_unloaded". */
struct OdmProducerJoiner {
    ~OdmProducerJoiner() { if (odm_detached_producer.joinable()) odm_detached_producer.join(); }
} odm_producer_joiner;
/* IRMEL-ADA-010: likewise for the non-quiescing LineOfSightQuaternion
 * producer; joined before "library_unloaded" is recorded. */
struct LosQuaternionProducerJoiner {
    ~LosQuaternionProducerJoiner()
    { if (losq_detached_producer.joinable()) losq_detached_producer.join(); }
} losq_producer_joiner;
/* IRMEL-ADA-012: likewise for the non-quiescing ExecuteTaskAck producer;
 * joined before "library_unloaded" is recorded. */
struct ExecuteTaskAckProducerJoiner {
    ~ExecuteTaskAckProducerJoiner()
    { if (ack_detached_producer.joinable()) ack_detached_producer.join(); }
} ack_producer_joiner;
/* IRMEL-ADA-013: likewise for the non-quiescing TaskExecutingRep producer;
 * joined before "library_unloaded" is recorded. */
struct TaskExecutingProducerJoiner {
    ~TaskExecutingProducerJoiner()
    { if (rep_detached_producer.joinable()) rep_detached_producer.join(); }
} rep_producer_joiner;
} // namespace

/* Test-only deterministic backpressure control surface. These are NOT part of
 * the MEL provider interface and are not used by the production facade; they
 * exist so the Task 030B backpressure test can assert real provider buffer
 * reuse with explicit state instead of sleeping. */
extern "C" __attribute__((visibility("default")))
unsigned long ams_mel_mock_pool_available(void)
{
    std::shared_ptr<BufferPool> pool;
    { std::lock_guard lock{active_pool_mutex}; pool = active_pool.lock(); }
    if (!pool) return 0UL;
    std::lock_guard held{pool->mutex};
    return static_cast<unsigned long>(pool->available.size());
}

extern "C" __attribute__((visibility("default")))
unsigned long ams_mel_mock_pool_produced(void)
{
    std::shared_ptr<BufferPool> pool;
    { std::lock_guard lock{active_pool_mutex}; pool = active_pool.lock(); }
    if (!pool) return 0UL;
    std::lock_guard held{pool->mutex};
    return pool->produced;
}

/* Corrective (PR #42 second review). Per-CHANNEL release and callback counts.
 *
 * The process-global equivalents are no longer safe to difference across
 * tests: an uncertain release now permanently blocks physical teardown, so a
 * poisoned stream's channel is deliberately never destroyed and its producer
 * thread is never joined, leaving it free to touch the globals while a later
 * test captures its baseline. These belong to exactly one channel. */
extern "C" __attribute__((visibility("default")))
unsigned long ams_mel_mock_pool_releases(void)
{
    std::shared_ptr<BufferPool> pool;
    { std::lock_guard lock{active_pool_mutex}; pool = active_pool.lock(); }
    if (!pool) return 0UL;
    return pool->releases.load();
}

extern "C" __attribute__((visibility("default")))
unsigned long ams_mel_mock_pool_callbacks(void)
{
    std::shared_ptr<BufferPool> pool;
    { std::lock_guard lock{active_pool_mutex}; pool = active_pool.lock(); }
    if (!pool) return 0UL;
    return pool->callbacks.load();
}

extern "C" __attribute__((visibility("default")))
unsigned long ams_mel_mock_pool_starved(void)
{
    std::shared_ptr<BufferPool> pool;
    { std::lock_guard lock{active_pool_mutex}; pool = active_pool.lock(); }
    if (!pool) return 0UL;
    std::lock_guard held{pool->mutex};
    return pool->starved;
}

/* Requests exactly one production cycle and blocks until the provider has
 * finished it, whether it produced a frame or starved. No sleeping. */
extern "C" __attribute__((visibility("default")))
int ams_mel_mock_pool_produce_once(void)
{
    std::shared_ptr<BufferPool> pool;
    {
        std::lock_guard lock{active_pool_mutex};
        pool = active_pool.lock();
    }
    if (!pool) return 0;
    unsigned target = 0U;
    {
        std::lock_guard lock{pool->mutex};
        target = ++pool->requested;
    }
    pool->ready.notify_all();
    std::unique_lock lock{pool->mutex};
    /* Bounded so a test can never hang if the channel is torn down mid-cycle;
     * the wait is still driven by explicit provider state, never by sleeping
     * for a fixed duration and hoping. */
    const bool finished = pool->ready.wait_for(lock, std::chrono::seconds{10},
                                               [&] { return pool->completed >= target; });
    return finished ? 1 : 0;
}

extern "C" __attribute__((visibility("default")))
void ams_mel_mock_pool_reset(void)
{
    std::lock_guard lock{active_pool_mutex};
    active_pool.reset();
}

/* CORRECTIVE release/reuse handoff control surface. Test-only; not part of the
 * MEL provider interface and not part of the public C ABI. These let a
 * regression force the exact interleaving with explicit coordination rather
 * than a scheduling sleep, and prove the forced window was actually reached. */

extern "C" __attribute__((visibility("default")))
void ams_mel_mock_handoff_arm(void)
{
    {
        std::lock_guard lock{handoff_mutex};
        handoff_window_reached = false;
        handoff_window_released = false;
        handoff_windows_reached = 0U;
        handoff_windows_released = 0U;
    }
    handoff_reentrant_callbacks.store(0U);
    handoff_armed.store(true);
}

extern "C" __attribute__((visibility("default")))
void ams_mel_mock_executor_race_reset(void)
{
    std::lock_guard lock{executor_race_mutex};
    executor_race_c_entered = false;
    executor_race_c_released = false;
    executor_race_active.store(0U);
    executor_race_max_active.store(0U);
}

extern "C" __attribute__((visibility("default")))
void ams_mel_mock_destruction_reentry_reset(void)
{
    reentrant_wrapper_destructions.store(0U);
    destruction_callbacks_returned.store(0U);
    max_release_depth.store(0U);
}

extern "C" __attribute__((visibility("default")))
unsigned long ams_mel_mock_reentrant_wrapper_destructions(void)
{ return reentrant_wrapper_destructions.load(); }

extern "C" __attribute__((visibility("default")))
unsigned long ams_mel_mock_destruction_callbacks_returned(void)
{ return destruction_callbacks_returned.load(); }

extern "C" __attribute__((visibility("default")))
int ams_mel_mock_executor_race_wait_c(void)
{
    std::unique_lock lock{executor_race_mutex};
    return executor_race_ready.wait_for(lock, std::chrono::seconds{10}, [] {
        return executor_race_c_entered;
    }) ? 1 : 0;
}

extern "C" __attribute__((visibility("default")))
int ams_mel_mock_executor_race_wait_overlap(void)
{
    std::unique_lock lock{executor_race_mutex};
    return executor_race_ready.wait_for(lock, std::chrono::seconds{10}, [] {
        return executor_race_max_active.load() >= 2U;
    }) ? 1 : 0;
}

extern "C" __attribute__((visibility("default")))
void ams_mel_mock_executor_race_release_c(void)
{
    {
        std::lock_guard lock{executor_race_mutex};
        executor_race_c_released = true;
    }
    executor_race_ready.notify_all();
}

extern "C" __attribute__((visibility("default")))
unsigned long ams_mel_mock_executor_race_max_active(void)
{
    return executor_race_max_active.load();
}

extern "C" __attribute__((visibility("default")))
int ams_mel_mock_handoff_wait_count(unsigned long target)
{
    std::unique_lock lock{handoff_mutex};
    return handoff_ready.wait_for(lock, std::chrono::seconds{10}, [target] {
        return handoff_windows_reached >= target;
    }) ? 1 : 0;
}

extern "C" __attribute__((visibility("default")))
unsigned long ams_mel_mock_handoff_reached_count(void)
{
    std::lock_guard lock{handoff_mutex};
    return handoff_windows_reached;
}

extern "C" __attribute__((visibility("default")))
void ams_mel_mock_handoff_release_count(unsigned long target)
{
    {
        std::lock_guard lock{handoff_mutex};
        if (handoff_windows_released < target)
            handoff_windows_released = target;
    }
    handoff_ready.notify_all();
}

/* Blocks until a release has republished its physical buffer and entered the
 * forced window. Returns 1 when the window was genuinely reached. */
extern "C" __attribute__((visibility("default")))
int ams_mel_mock_handoff_wait_window(void)
{
    std::unique_lock lock{handoff_mutex};
    return handoff_ready.wait_for(lock, std::chrono::seconds{10},
                                  [] { return handoff_window_reached; }) ? 1 : 0;
}

/* Lets a paused release call return. */
extern "C" __attribute__((visibility("default")))
void ams_mel_mock_handoff_release_window(void)
{
    {
        std::lock_guard lock{handoff_mutex};
        handoff_window_released = true;
    }
    handoff_ready.notify_all();
}

extern "C" __attribute__((visibility("default")))
int ams_mel_mock_handoff_window_reached(void)
{
    std::lock_guard lock{handoff_mutex};
    return handoff_window_reached ? 1 : 0;
}

extern "C" __attribute__((visibility("default")))
unsigned long ams_mel_mock_handoff_reentrant_callbacks(void)
{
    return handoff_reentrant_callbacks.load();
}

extern "C" __attribute__((visibility("default")))
void ams_mel_mock_reentry_configure(unsigned long budget)
{
    reentry_budget.store(budget);
    reentry_callbacks.store(0U);
    release_depth.store(0U);
    max_release_depth.store(0U);
}

extern "C" __attribute__((visibility("default")))
unsigned long ams_mel_mock_reentry_callbacks(void)
{
    return reentry_callbacks.load();
}

extern "C" __attribute__((visibility("default")))
unsigned long ams_mel_mock_max_release_depth(void)
{
    return max_release_depth.load();
}

extern "C" __attribute__((visibility("default")))
void ams_mel_mock_handoff_disarm(void)
{
    handoff_armed.store(false);
    {
        std::lock_guard lock{handoff_mutex};
        handoff_window_released = true;
        handoff_windows_released = std::numeric_limits<unsigned long>::max();
    }
    handoff_ready.notify_all();
}

/* Task 030B corrective observation surface (PR #42 review). Test-only; not
 * part of the MEL provider interface and not part of the public C ABI. */

/* Clears only the "current" failed-release observation so each corrective
 * regression observes its own buffer. It deliberately does NOT clear
 * all_failed_release_raw or failed_buffers_destroyed: "a failed wrapper is
 * never destroyed" must keep holding for every earlier regression's buffer
 * too, for the rest of the process. */
extern "C" __attribute__((visibility("default")))
void ams_mel_mock_failed_release_reset(void)
{
    std::lock_guard lock{failed_release_mutex};
    failed_release_recorded = false;
    failed_release_raw = nullptr;
    failed_release_buffer.reset();
    failed_release_address = nullptr;
    failed_release_size = 0U;
    failed_release_attempts.store(0U);
    last_callback_wrapper.reset();
}

/* Corrective (PR #42 second review) observation surface. Test-only. */

/* 1 while the most recent per-callback wrapper handed to the listener is still
 * alive. The provider holds it only weakly, so this is 0 the moment the bridge
 * drops the last reference. Used by the retention-slot-exhaustion regression,
 * where release() is deliberately never attempted and the failed-release
 * bookkeeping therefore never fires. */
extern "C" __attribute__((visibility("default")))
int ams_mel_mock_last_callback_wrapper_alive(void)
{
    std::lock_guard lock{failed_release_mutex};
    return last_callback_wrapper.expired() ? 0 : 1;
}

/* Number of RequeueBuffer destructors that had to perform the requeue
 * themselves because release() had not completed. For a wrapper whose release
 * already FAILED this is the forbidden destructor-driven second release. */
/* Destructions of a failed wrapper that the negative control deliberately
 * provoked, counted apart from the process-lifetime never-destroyed evidence
 * so the deliberate defect cannot mask a genuine one elsewhere. */
extern "C" __attribute__((visibility("default")))
unsigned long ams_mel_mock_expected_failed_buffer_destroyed(void)
{ return static_cast<unsigned long>(expected_failed_buffers_destroyed.load()); }

extern "C" __attribute__((visibility("default")))
unsigned long ams_mel_mock_destructor_driven_releases(void)
{ return static_cast<unsigned long>(destructor_driven_releases.load()); }

/* 1 once the provider has deliberately failed or thrown from release(). */
extern "C" __attribute__((visibility("default")))
int ams_mel_mock_failed_release_recorded(void)
{
    std::lock_guard lock{failed_release_mutex};
    return failed_release_recorded ? 1 : 0;
}

/* Total release() attempts that the provider answered with failure or an
 * exception. Must be exactly 1 for a single failed frame: any bridge retry or
 * destructor-driven second release would make this 2 or more. */
extern "C" __attribute__((visibility("default")))
unsigned long ams_mel_mock_failed_release_attempts(void)
{ return static_cast<unsigned long>(failed_release_attempts.load()); }

/* Total release() calls of any outcome, for the same one-shot proof. */
extern "C" __attribute__((visibility("default")))
unsigned long ams_mel_mock_release_calls(void)
{ return static_cast<unsigned long>(buffer_releases.load()); }

extern "C" __attribute__((visibility("default")))
unsigned long ams_mel_mock_callback_buffers(void)
{ return static_cast<unsigned long>(callback_buffers.load()); }

/* 1 while the exact callback Buffer wrapper whose release failed is still
 * alive. The provider holds it only weakly, so this is 0 the moment the
 * bridge drops the last reference. */
extern "C" __attribute__((visibility("default")))
int ams_mel_mock_failed_buffer_alive(void)
{
    std::lock_guard lock{failed_release_mutex};
    return failed_release_buffer.expired() ? 0 : 1;
}

/* Number of times the failed wrapper's destructor ran. Must remain 0. */
extern "C" __attribute__((visibility("default")))
unsigned long ams_mel_mock_failed_buffer_destroyed(void)
{ return static_cast<unsigned long>(failed_buffers_destroyed.load()); }

/* 1 while the failed buffer's registered host byte range is still intact and
 * still holds the contents it had at the failed release. Proves the provider's
 * host backing storage was neither freed nor reused. */
extern "C" __attribute__((visibility("default")))
int ams_mel_mock_failed_buffer_storage_intact(void)
{
    std::lock_guard lock{failed_release_mutex};
    if (!failed_release_recorded || failed_release_address == nullptr) return 0;
    if (failed_release_size < sizeof failed_release_bytes) return 0;
    return std::memcmp(failed_release_address, failed_release_bytes,
                       sizeof failed_release_bytes) == 0 ? 1 : 0;
}

/* Corrective (PR #42 third review) observation surface for the post-callback-
   drain teardown recheck. Test-only. */

/* 1 while a provider image callback is blocked inside the bridge listener, so
   the teardown-race regression can establish "callback still in flight"
   without sleeping. */
extern "C" __attribute__((visibility("default")))
int ams_mel_mock_callback_blocked_inside(void)
{ return callback_blocked_inside.load(); }

/* Releases that blocked callback, which then rejects the frame and performs
   the callback-side release the wrapper fails. */
extern "C" __attribute__((visibility("default")))
void ams_mel_mock_release_blocked_callback(void)
{ callback_release_hold.store(false); }

extern "C" __attribute__((visibility("default")))
void ams_mel_mock_arm_blocked_callback(void)
{ callback_release_hold.store(true); callback_blocked_inside.store(0); }

/* 1 while the REGISTERED buffer under the failed wrapper is still alive.
   Physical teardown clears ImageStreamState::buffers and ::storage together,
   so this going to 0 is direct evidence that cleanup freed the registered host
   storage an uncertain release forbids freeing. */
extern "C" __attribute__((visibility("default")))
int ams_mel_mock_failed_registered_buffer_alive(void)
{
    std::lock_guard lock{failed_release_mutex};
    return failed_release_registered.expired() ? 0 : 1;
}

/* Total registered MockBuffer destructions, for the same host-storage
   evidence expressed as a monotone count. */
extern "C" __attribute__((visibility("default")))
unsigned long ams_mel_mock_registered_buffers_destroyed(void)
{ return static_cast<unsigned long>(registered_buffers_destroyed.load()); }

extern "C" __attribute__((visibility("default")))
unsigned long ams_mel_mock_image_channels_destroyed(void)
{ return static_cast<unsigned long>(image_channels_destroyed.load()); }

extern "C" __attribute__((visibility("default")))
unsigned long ams_mel_mock_controls_destroyed(void)
{ return static_cast<unsigned long>(controls_destroyed.load()); }

extern "C" __attribute__((visibility("default")))
std::shared_ptr<API_Manager> getAPI_Manager(const std::string& instance)
{
    record("manager_factory_called");
    if (instance == "fail-diagnostic-allocation") { (void)setenv("AMS_MEL_TEST_FAIL_ALLOCATION", "1", 1); throw DiagnosticAllocationFailure{}; }
    if (instance == "invalid-diagnostic") throw InvalidDiagnostic{};
    if (instance == "bad-alloc-manager") throw std::bad_alloc{};
    if (instance == "throw-manager") throw std::runtime_error("mock manager exception");
    if (instance == "null-manager") return {};
    return std::make_shared<MockManager>(instance);
}
extern "C" __attribute__((visibility("default")))
std::shared_ptr<ams::iface::irmel::Control> getControl(
    std::string_view instance, std::shared_ptr<API_Manager>)
{
    record("control_factory_called");
    if (instance == "bad-alloc-control") throw std::bad_alloc{};
    if (instance == "throw-control") throw std::runtime_error("mock control exception");
    if (instance == "null-control") return {};
    return std::make_shared<MockControl>(std::string{instance});
}
extern "C" __attribute__((visibility("default")))
std::shared_ptr<ams::iface::irmel::Buffer> getBuffer(
    std::string_view instance, std::shared_ptr<API_Manager> manager)
{
    record("buffer_factory_called");
    if (instance.starts_with("stack-listener") && instance.ends_with(":fail"))
        return std::make_shared<MockBuffer>("release-fail", callback_barrier);
    if (instance.starts_with("stack-listener") && instance.ends_with(":throw"))
        return std::make_shared<MockBuffer>("release-throw", callback_barrier);
    if (instance.starts_with("foundation-") || application_registration(std::string{instance})) {
        const auto actual = std::dynamic_pointer_cast<MockManager>(manager);
        if (!actual || actual->instance != instance) std::abort();
        record("foundation_instance_manager_verified");
        if (instance == "foundation-factory-null") return {};
        if (instance == "foundation-factory-throw") throw std::runtime_error{"factory exception"};
        if (instance == "foundation-factory-allocation") throw std::bad_alloc{};
        auto buffer = std::make_shared<FoundationBuffer>(std::string{instance});
        if (instance == "foundation-retained") actual->retained_buffer = buffer;
        if (instance == "foundation-address052-retained") application_retained = buffer;
        return buffer;
    }
    if (instance == "buffer-factory-null") return {};
    if (instance == "buffer-factory-bad-alloc") throw std::bad_alloc{};
    return std::make_shared<MockBuffer>(std::string{instance}, callback_barrier);
}
