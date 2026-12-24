/* Task 033B/033D/034B1A/034B1B1 deterministic mock RF MEL provider. It exports
 * createDataMEL, createAdminMEL and createC2MEL plus TEST-only observation/control functions, and is
 * deliberately separate from the IR mock provider.
 *
 * Task 033D adds a CONCRETE ProductRxEndpoint. Being concrete, it must define
 * the pure virtual getRDMAMemoryRegionParams(), whose return type the
 * consumer closure only forward-declares; that is the sole reason this file
 * includes rfmel/endpoints/RDMAMemoryRegionParams.h (test-provider
 * implementation support; never included by production). Production must
 * never call it: any call is recorded as rf_forbidden_call.
 *
 * The configuration string passed to createDataMEL selects the scenario. The
 * lifetime log (AMS_MEL_TEST_LIFETIME_LOG, opened without O_CREAT) records:
 *   rf_factory_called, rf_shutdown, rf_mfa_info_destroyed, rf_data_destroyed,
 *   library_unloaded, and rf_forbidden_call / rf_call_after_shutdown /
 *   rf_unknown_face for any out-of-scope or invalid provider use. */
#include <rfmel/data/DataMEL.h>
#include <rfmel/admin/AdminMEL.h>
#include <rfmel/admin/StatusControl.h>
#include <rfmel/c2/C2MEL.h>
#include <rfmel/c2/JobDetail.h>
#include <rfmel/data/ProductRxEndpoint.h>
#include <rfmel/endpoints/RDMAMemoryRegionParams.h>
#include <rfmel/factory/RFCreateFunctions.h>
#include <rfmel/mfa/RFMFAInfo.h>
#include <rfmel/mfa/PhysicalData.h>

#include <any>
#include <cmath>
#include <atomic>
#include <cerrno>
#include <chrono>
#include <array>
#include <condition_variable>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <functional>
#include <future>
#include <list>
#include <limits>
#include <map>
#include <memory>
#include <mutex>
#include <new>
#include <set>
#include <stdexcept>
#include <string>
#include <string_view>
#include <sys/mman.h>
#include <sys/uio.h>
#include <thread>
#include <unistd.h>
#include <variant>
#include <vector>

namespace {

namespace mel = ams::iface::mel;
namespace rfmel = ams::iface::rfmel;
using rfmel::FaceID;
using rfmel::FrequencyRange;
using rfmel::JobDataFormat;
using Femtoseconds = ams::util::math::Femtoseconds;

std::atomic<unsigned> shutdown_calls{};
std::atomic<unsigned> forbidden_calls{};
std::atomic<unsigned> getter_calls{};
std::atomic<unsigned> quantize_calls{};
std::atomic<unsigned> physical_calls{};
std::atomic<std::uint32_t> physical_face{};
std::atomic<unsigned> tx_collection_calls{}, tx_direct_calls{};
struct TxObservation {
    std::uint64_t group{}, weight{};
    std::uint32_t mode{}, instance{};
    double attenuation{}, frequency{}, u{}, v{};
};
// Same-VA operations are externally serialized, including test observations.
TxObservation tx_observed[4]{};
std::atomic<unsigned> tx_query_calls[4]{}, tx_generation{};
double tx_result(unsigned method, TxObservation value)
{
    tx_observed[method] = value;
    ++tx_query_calls[method];
    const char *failure = std::getenv("AMS_MEL_TEST_TX_EXCEPTION");
    if (failure) {
        if (std::strcmp(failure, "allocation") == 0) throw std::bad_alloc{};
        if (std::strcmp(failure, "unknown") == 0) throw 23;
        throw std::runtime_error("mock TX power query exception");
    }
    const char *special = std::getenv("AMS_MEL_TEST_TX_RESULT");
    if (special) {
        if (std::strcmp(special, "positive-zero") == 0) return 0.0;
        if (std::strcmp(special, "negative-zero") == 0) return -0.0;
        if (std::strcmp(special, "positive-infinity") == 0) return std::numeric_limits<double>::infinity();
        if (std::strcmp(special, "negative-infinity") == 0) return -std::numeric_limits<double>::infinity();
        if (std::strcmp(special, "nan") == 0) return std::numeric_limits<double>::quiet_NaN();
        throw std::runtime_error("unknown mock TX result selector");
    }
    constexpr double a[]{47.125, -3.5, 17.75, 63.25};
    constexpr double b[]{-28.625, 91.5, -6.25, 12.875};
    return tx_generation.load() ? b[method] : a[method];
}
std::atomic<std::uint32_t> tx_face{}, tx_requested_id{};

void record(const char *event) noexcept
{
    const char *path = std::getenv("AMS_MEL_TEST_LIFETIME_LOG");
    if (path == nullptr) return;
    const int fd = open(path, O_WRONLY | O_APPEND | O_CLOEXEC);
    if (fd < 0) return;
    char line[128];
    const std::size_t size = std::strlen(event);
    if (size + 1U <= sizeof line) {
        std::memcpy(line, event, size);
        line[size] = '\n';
        ssize_t written;
        do { written = write(fd, line, size + 1U); }
        while (written < 0 && errno == EINTR);
    }
    (void)close(fd);
}

[[noreturn]] void forbidden(const char *operation)
{
    forbidden_calls.fetch_add(1U);
    record("rf_forbidden_call");
    throw std::logic_error(std::string{"Task 033B must not call "} + operation);
}

/* Per-DataMEL scenario state, shared with its RFMFAInfo. */
struct Scenario {
    std::string name;
    bool shut_down{};
    bool mfa_throw_armed{};
};

/* A provider-defined JobDataFormat value that upstream does not publish yet.
 * JobDataFormat is a scoped enum with the fixed underlying type int, so every
 * int value is a valid enumerator value; C++20 integral conversion of
 * 0xF0000001 to int is modular (-268435455). */
constexpr JobDataFormat future_format =
    static_cast<JobDataFormat>(static_cast<int>(0xF0000001U));

class MockRFMFAInfo final : public rfmel::RFMFAInfo {
public:
    explicit MockRFMFAInfo(std::shared_ptr<Scenario> scenario)
        : scenario_{std::move(scenario)} {}
    ~MockRFMFAInfo() override { record("rf_mfa_info_destroyed"); }

    Femtoseconds getAGCProcessingTime(FaceID face) const override
    { return Femtoseconds{face_value(face, 1001, 0)}; }
    std::vector<FrequencyRange> getRxFrequencyRanges(FaceID face) const override
    {
        check_face(face);
        if (face == 7U)
            return {FrequencyRange{100250000.125, 200500000.5},
                    FrequencyRange{1500000000.25, 2750000000.75}};
        return {};
    }
    std::vector<FrequencyRange> getTxFrequencyRanges(FaceID face) const override
    {
        check_face(face);
        if (face == 42U) return {FrequencyRange{433125000.5, 434875000.25}};
        return {};
    }
    bool requiresEndpointAssociation(FaceID face) const override
    { check_face(face); return face == 7U; }
    bool containsOpenAdditions() const override { enter(); return true; }
    bool supportsTransmit(FaceID face) const override
    { check_face(face); return face == 42U; }
    bool supportsReceive(FaceID face) const override
    { check_face(face); return face == 7U; }
    std::size_t getNumFaces() const override
    {
        enter();
        return scenario_->name == "inconsistent-faces" ? 5U : 2U;
    }
    Femtoseconds schedulerResolution() const override
    { enter(); return Femtoseconds{scenario_->name == "quantize" ? 10 : 12345}; }
    Femtoseconds quantizeDuration(Femtoseconds input) const override
    {
        enter();
        quantize_calls.fetch_add(1U);
        if (scenario_->name == "quantize-throw")
            throw std::runtime_error{"mock RF quantize exception"};
        if (scenario_->name == "quantize-unknown") throw 42;
        if (scenario_->name == "quantize-alloc") throw std::bad_alloc{};
        // Provider-only rule: signed integer division truncates toward zero.
        return Femtoseconds{(input.count() / 10) * 10};
    }
    Femtoseconds minJobRequestLeadTime(FaceID face) const override
    { return Femtoseconds{face_value(face, 1002, 42001)}; }
    Femtoseconds maxJobRequestLeadTime(FaceID face) const override
    {
        return Femtoseconds{face_value(face, INT64_C(1003000000000000),
                                       std::numeric_limits<std::int64_t>::max())};
    }
    Femtoseconds minJobDetailLeadTime(FaceID face) const override
    { return Femtoseconds{face_value(face, 1004, 42003)}; }
    Femtoseconds txRxSwitchingTime(FaceID face) const override
    { return Femtoseconds{face_value(face, 1005, 42004)}; }
    Femtoseconds rxTxSwitchingTime(FaceID face) const override
    { return Femtoseconds{face_value(face, 1006, 42005)}; }
    Femtoseconds txTxSwitchingTime(FaceID face) const override
    { return Femtoseconds{face_value(face, 1007, 42006)}; }
    Femtoseconds rxRxSwitchingTime(FaceID face) const override
    { return Femtoseconds{face_value(face, 1008, -42007)}; }

    std::vector<FrequencyRange> getSampleFrequencyRange(FaceID face) const override
    {
        check_face(face);
        if (face == 42U && scenario_->mfa_throw_armed) {
            /* Thrown after face 7 was completely copied, so the bridge must
             * discard a partial snapshot. One-shot: a later snapshot on the
             * same DataMEL succeeds. */
            scenario_->mfa_throw_armed = false;
            if (scenario_->name == "mfa-throw-unknown-once") throw 42;
            throw std::runtime_error("mock RFMFAInfo exception");
        }
        if (face == 7U) return {FrequencyRange{1024000.5, 2048000.25}};
        /* Deliberately unordered and inverted: the bridge never normalizes. */
        return {FrequencyRange{3000000.75, 1000000.125}, FrequencyRange{0.5, 0.25}};
    }
    std::size_t getMaxNumUserDefinedContextBytes() const override
    { enter(); return 9876U; }
    std::set<JobDataFormat> getSupportedDataFormats() const override
    {
        enter();
        std::set<JobDataFormat> formats{JobDataFormat::LFType3, JobDataFormat::DirectINT8,
                                        JobDataFormat::AMSVitaLarge,
                                        JobDataFormat::ComplexINT16};
        if (scenario_->name == "future-format") formats.insert(future_format);
        return formats;
    }
    const rfmel::PhysicalData& getPhysicalData(FaceID face) const override
    {
        enter();
        physical_calls.fetch_add(1U);
        physical_face.store(face);
        const auto& name = scenario_->name;
        if (name == "physical-throw") throw std::runtime_error("mock PhysicalData exception");
        if (name == "physical-unknown") throw 42;
        if (name == "physical-alloc") throw std::bad_alloc{};
        const bool second = name == "physical-changing" && physical_generation_++ != 0U;
        std::string key = second ? "second-bay-µ-18" : "bay-µ-17";
        std::string system = second ? "second/β-installation" : "mock/β-installation";
        if (name == "physical-key-utf8") key = "\xff";
        if (name == "physical-key-nul") key = std::string{"a\0b", 3};
        if (name == "physical-system-utf8") system = "\xff";
        if (name == "physical-system-nul") system = std::string{"a\0b", 3};
        if (name == "physical-empty") { key.clear(); system.clear(); }
        const double delta = second ? 1.0 : 0.0;
        mel::ForeignKey id{key, system};
        physical_.setAntennaHeight(1.25 + delta);
        physical_.setAntennaWidth(2.5 + delta);
        physical_.setLatticeAngle(-0.375 + delta);
        physical_.setInstallationDetails(mel::InstallationDetails{
            mel::ComponentLocation{10.125 + delta, -20.25 + delta, 30.5 + delta, id},
            mel::Euler{0.125 + delta, -0.25 + delta, 0.5 + delta},
            mel::Euler{-0.75 + delta, 1.0 + delta, -1.25 + delta}});
        if (name == "physical-special") {
            physical_.setAntennaHeight(-0.0);
            physical_.setAntennaWidth(std::numeric_limits<double>::infinity());
            physical_.setLatticeAngle(std::numeric_limits<double>::quiet_NaN());
        }
        return physical_;
    }
    const std::vector<rfmel::TxPowerModeData>& getTxPowerModeCharacteristics(
        FaceID face) const override
    {
        enter();
        tx_collection_calls.fetch_add(1U);
        tx_face.store(face);
        tx_failure();
        modes_.clear();
        if (scenario_->name == "tx-empty") return modes_;
        const bool changed = scenario_->name == "tx-changing" && tx_generation_++ != 0U;
        modes_.push_back(make_mode(false, changed));
        modes_.push_back(make_mode(true, changed));
        return modes_;
    }
    const rfmel::TxPowerModeData& getTxPowerModeCharacteristics(
        rfmel::TxPowerModeID id, FaceID face) const override
    {
        enter();
        tx_direct_calls.fetch_add(1U);
        tx_face.store(face);
        tx_requested_id.store(id);
        tx_failure();
        direct_mode_ = make_mode(false, false);
        if (scenario_->name != "tx-mismatch") direct_mode_.setTxPowerModeID(id);
        return direct_mode_;
    }
    /* Non-contiguous, inserted out of order: std::set order is {7, 42}. */
    std::set<FaceID> getFaceIDs() const override
    { enter(); return {42U, 7U}; }

private:
    void tx_failure() const
    {
        if (scenario_->name == "tx-throw") throw std::runtime_error("mock TxPowerModeData exception");
        if (scenario_->name == "tx-unknown") throw 42;
        if (scenario_->name == "tx-alloc") throw std::bad_alloc{};
    }
    rfmel::TxPowerModeData make_mode(bool second, bool changed) const
    {
        rfmel::TxPowerModeData mode;
        mode.setTxPowerModeID(second ? UINT32_MAX : UINT32_C(0x80000001));
        mode.setIsLinearOperation(!second);
        mode.setTxPowerLevel(second ? 0U : UINT32_C(0xF0E1D2C3));
        const double delta = changed ? 10.0 : 0.0;
        if (!second) mode.setTxFrequencyRanges({
            FrequencyRange{1000000.25 + delta, 2000000.5 + delta},
            FrequencyRange{987654321.125 + delta, 987654322.875 + delta}});
        mode.setMaxTxDutyFactor((second ? 0.375 : 0.625) + delta);
        mode.setMaxTxPulseWidth(std::chrono::nanoseconds{second ? INT64_C(9876543210) : INT64_C(-123456789)});
        mode.setMaxTxAtten(second ? 12.25 : 63.5);
        mode.setTxAttenStepSize(second ? 0.5 : 0.125);
        if (scenario_->name == "tx-special") {
            mode.setMaxTxDutyFactor(-0.0);
            mode.setMaxTxAtten(std::numeric_limits<double>::infinity());
            mode.setTxAttenStepSize(std::numeric_limits<double>::quiet_NaN());
        }
        return mode;
    }
    void enter() const
    {
        getter_calls.fetch_add(1U);
        if (scenario_->shut_down) record("rf_call_after_shutdown");
    }
    void check_face(FaceID face) const
    {
        enter();
        if (face != 7U && face != 42U) {
            record("rf_unknown_face");
            throw std::out_of_range("mock RF face ID not reported by getFaceIDs");
        }
    }
    std::int64_t face_value(FaceID face, std::int64_t seven, std::int64_t forty_two) const
    {
        check_face(face);
        return face == 7U ? seven : forty_two;
    }

    std::shared_ptr<Scenario> scenario_;
    mutable rfmel::PhysicalData physical_;
    mutable unsigned physical_generation_{};
    mutable unsigned tx_generation_{};
    mutable std::vector<rfmel::TxPowerModeData> modes_;
    mutable rfmel::TxPowerModeData direct_mode_;
};

/* ---------------------------------------------------------------------------
 * Task 033D ProductRxEndpoint mock.
 *
 * createDataMEL configuration "rx:<create>[:<callback-mode>]" selects:
 *   create: ok, error-known, error-long, error-unknown-code, invalid-future,
 *     future-throw, sync-throw, delayed (released by mock_rf_rx_release),
 *     never, format-mismatch, null-endpoint, getter-throw
 *   callback-mode (how setDataReadyCallback retains the callback):
 *     copy (default); reference (a pointer to the EXACT lvalue only); move
 *     (move-from, leaving the caller's object empty); throw-before (throws,
 *     retaining nothing); throw-after (retains a REFERENCE, then throws);
 *     sync (copies, then invokes synchronously before returning).
 * -------------------------------------------------------------------------*/

using DataReadyCallback =
    std::function<void(std::shared_ptr<rfmel::ProductRxMetadata>, rfmel::JobDataPointer,
                       std::size_t)>;
using ComplexI16 = rfmel::MELComplex<std::int16_t>;
using ComplexI8 = rfmel::MELComplex<std::int8_t>;
constexpr std::int8_t direct_values_i8[] = {-128, 127, -1, 0, 7, -11, 23, 42};
constexpr std::int16_t direct_values_i16[] = {-32768, 32767, -1, 0, 12345, -23456, 17, -19};
using CreateResult = mel::ErrorOr<std::shared_ptr<rfmel::ProductRxEndpoint>>;

std::atomic<unsigned> rdma_calls{};
std::atomic<unsigned> registrations{};
std::atomic<unsigned> endpoints_destroyed{};
std::atomic<unsigned> creates{};
std::atomic<std::uint64_t> next_endpoint_id{UINT64_C(0x8000000000000011)};

std::atomic<unsigned> live_callback_holders{};

/* The endpoint and any admitted emitter share the holder. A late producer
 * can outlive the endpoint without keeping the endpoint or DataMEL alive. */
struct RetainedCallback {
    RetainedCallback() { ++live_callback_holders; }
    ~RetainedCallback() { --live_callback_holders; }
    DataReadyCallback copy;
    DataReadyCallback *reference{};
    JobDataFormat format{JobDataFormat::ComplexINT16};
};

std::shared_ptr<rfmel::ProductRxMetadata> rich_metadata()
{
    auto metadata = std::make_shared<rfmel::ProductRxMetadata>();
    metadata->setMelProtocolVersionID(UINT32_C(0xFEDCBA98));
    metadata->setVaDefinitionID(UINT32_C(0x80000001));
    metadata->setVaInstanceID(UINT32_C(0x7FFFFFFE));
    metadata->setJobDetailsID(UINT32_C(0xDEADBEEF));
    metadata->setJobIntervalID(UINT32_C(0x00010002));
    metadata->setLfTypeID(UINT32_C(0xFFFFFFFF));
    metadata->setLfInstanceID(UINT32_C(0x12345678));
    metadata->setPhaseCoherenceWithPrior(true);
    /* UTCTime's constructor normalizes; a negative integral with a positive
     * large fractional stays verbatim after normalization. */
    metadata->setFirstReceiveEventStart(ams::util::math::UTCTime{
        std::chrono::seconds{INT64_C(-4102444801)},
        Femtoseconds{INT64_C(987654321098765)}});
    /* Pinned upstream names the rxStreamIDs setter setReceiveEvents (an
     * overload taking std::vector<StreamID>). */
    metadata->setReceiveEvents(std::vector<rfmel::StreamID>{
        UINT32_C(0xFFFFFFFF), UINT32_C(0), UINT32_C(0x80000000), UINT32_C(42)});
    return metadata;
}

/* ENDPOINT-OWNED sample storage (modes "owned" and "throw-active"): one
 * mmap() page holding constructed MELComplex<int16_t> objects, owned by the
 * MockProductRxEndpoint. The destructor revokes it with PROT_NONE, so any
 * read after endpoint destruction faults deterministically (no reliance on
 * heap reuse). The mapping itself is intentionally never unmapped: the
 * tests are process-isolated. */
constexpr std::size_t owned_page_size = 4096U;
constexpr std::size_t owned_samples = 6U;

/* Ask the kernel to read exactly one byte from this process. A readable byte
 * would return 1; the guard must yield EFAULT. This does not generate a
 * userspace SIGSEGV for the sanitizer's signal handler to translate, and
 * leaves the actual callback reads and page protections unchanged. */
void require_inaccessible(const void *address)
{
    unsigned char byte{};
    const iovec local{&byte, 1U};
    const iovec remote{const_cast<void *>(address), 1U};
    ssize_t result;
    do { result = process_vm_readv(getpid(), &local, 1U, &remote, 1U, 0U); }
    while (result < 0 && errno == EINTR);
    if (result != -1 || errno != EFAULT) std::abort();
}

void fill_rich(ComplexI16 *samples) noexcept
{
    const std::int16_t values[owned_samples][2] = {{10, 20}, {30, 40}, {-5, 6},
        {INT16_MIN, INT16_MAX}, {INT16_MAX, INT16_MIN}, {-1, 0}};
    for (std::size_t index = 0; index < owned_samples; ++index)
        samples[index] = ComplexI16{values[index][0], values[index][1]};
}

template<class Packet = rfmel::DataPacketSmall>
Packet vita_packet(std::size_t payload_words, unsigned seed)
{
    Packet packet;
    for (auto& word : packet.words()) word = htonl(0xa5a5a5a5U);
    std::vector<std::uint32_t> payload(Packet::word_capacity - 8U);
    for (std::size_t i = 0; i < payload.size(); ++i)
        payload[i] = htonl(0x01020304U + static_cast<std::uint32_t>(i) * 0x070b0d11U + seed);
    auto builder = packet.builder();
    builder.setStreamId(0x12345600U + seed);
    builder.setPacketCount(static_cast<std::uint8_t>(seed));
    builder.setTimestampInt(0x23456700U + seed);
    builder.setTimestampFracHigh(0x34567800U + seed);
    builder.setTimestampFracLow(0x45678900U + seed);
    builder.setInfoClassType(ams::iface::vita::InfoClassCodeType::RxCommBaseSet);
    builder.setPayload({payload.data(), payload_words});
    ams::iface::vita::DataTrailerBuilder trailer;
    trailer.setSampleFrameIndicators(static_cast<std::uint8_t>(seed));
    builder.setTrailer(trailer);
    if (builder.finalize() != payload_words + 8U) std::abort();
    return packet;
}

void forget_endpoint(std::uint64_t id);

class MockProductRxEndpoint final : public rfmel::ProductRxEndpoint {
public:
    MockProductRxEndpoint(std::uint64_t id, JobDataFormat format, std::string mode)
        : id_{id}, format_{format}, mode_{std::move(mode)}
    {
        if (mode_ == "owned" || mode_ == "owned-exhaustive" || mode_ == "throw-active") {
            std::size_t mapping_size = owned_page_size;
            owned_extent_ = owned_page_size;
            if (format_ == JobDataFormat::AMSVitaLarge || format_ == JobDataFormat::AMSVitaExtraLarge) {
                const long native_page = sysconf(_SC_PAGESIZE);
                if (native_page <= 0) throw std::bad_alloc{};
                const auto page_size = static_cast<std::size_t>(native_page);
                const std::size_t object_size = format_ == JobDataFormat::AMSVitaLarge
                    ? sizeof(rfmel::DataPacketLarge) : sizeof(rfmel::DataPacketExtraLarge);
                if (object_size > SIZE_MAX / 3U) throw std::bad_alloc{};
                const std::size_t bytes = 3U * object_size;
                if (page_size > SIZE_MAX - bytes) throw std::bad_alloc{};
                owned_extent_ = ((bytes + page_size - 1U) / page_size) * page_size;
                if (owned_extent_ > SIZE_MAX - page_size) throw std::bad_alloc{};
                mapping_size = owned_extent_ + page_size;
            }
            void *const page = mmap(nullptr, mapping_size, PROT_READ | PROT_WRITE,
                                    MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
            if (page == MAP_FAILED) throw std::bad_alloc{};
            static_assert(owned_samples * sizeof(ComplexI16) <= owned_page_size);
            owned_ = page;
            if (format_ == JobDataFormat::AMSVitaExtraLarge) {
                const auto guard_size = mapping_size - owned_extent_;
                if (mprotect(static_cast<char *>(page) + owned_extent_, guard_size, PROT_NONE) != 0)
                    std::abort();
                require_inaccessible(static_cast<char *>(page) + owned_extent_);
                if (reinterpret_cast<std::uintptr_t>(page) % alignof(rfmel::DataPacketExtraLarge) != 0U)
                    std::abort();
                auto packets = static_cast<rfmel::DataPacketExtraLarge *>(page);
                for (std::size_t index = 0; index < 3U; ++index)
                    new (packets + index) rfmel::DataPacketExtraLarge{vita_packet<rfmel::DataPacketExtraLarge>(2041U, 2U)};
                record("rf_rx_extra_large_guarded_full_extent");
            } else if (format_ == JobDataFormat::AMSVitaLarge) {
                const auto guard_size = mapping_size - owned_extent_;
                if (mprotect(static_cast<char *>(page) + owned_extent_, guard_size, PROT_NONE) != 0)
                    std::abort();
                require_inaccessible(static_cast<char *>(page) + owned_extent_);
                if (reinterpret_cast<std::uintptr_t>(page) % alignof(rfmel::DataPacketLarge) != 0U)
                    std::abort();
                auto packets = static_cast<rfmel::DataPacketLarge *>(page);
                for (std::size_t index = 0; index < 3U; ++index)
                    new (packets + index) rfmel::DataPacketLarge{vita_packet<rfmel::DataPacketLarge>(249U, 2U)};
                record("rf_rx_large_guarded_24576_bytes");
            } else if (format_ == JobDataFormat::AMSVitaMedium) {
                constexpr std::size_t medium_count = 3U;
                static_assert(medium_count * sizeof(rfmel::DataPacketMedium) <= owned_page_size);
                if (reinterpret_cast<std::uintptr_t>(page) % alignof(rfmel::DataPacketMedium) != 0U)
                    std::abort();
                auto packets = static_cast<rfmel::DataPacketMedium *>(page);
                for (std::size_t index = 0; index < medium_count; ++index)
                    new (packets + index) rfmel::DataPacketMedium{
                        vita_packet<rfmel::DataPacketMedium>(121U, 122U)};
            } else if (format_ == JobDataFormat::AMSVitaSmall) {
                static_assert(owned_samples * sizeof(rfmel::DataPacketSmall) <= owned_page_size);
                auto packets = static_cast<rfmel::DataPacketSmall *>(page);
                for (std::size_t index = 0; index < owned_samples; ++index)
                    new (packets + index) rfmel::DataPacketSmall{vita_packet(9U, 10U)};
            } else if (format_ == JobDataFormat::ComplexINT8) {
                auto samples = static_cast<ComplexI8 *>(page);
                const std::int8_t values[6][2] = {{-128, 127}, {127, -128},
                    {-1, 0}, {0, -1}, {7, -11}, {23, 42}};
                for (std::size_t index = 0; index < owned_samples; ++index)
                    new (samples + index) ComplexI8{values[index][0], values[index][1]};
            } else if (format_ == JobDataFormat::DirectINT8) {
                auto samples = static_cast<std::int8_t *>(page);
                for (std::size_t index = 0; index < owned_samples; ++index)
                    new (samples + index) std::int8_t{direct_values_i8[index]};
            } else if (format_ == JobDataFormat::DirectINT16) {
                auto samples = static_cast<std::int16_t *>(page);
                for (std::size_t index = 0; index < owned_samples; ++index)
                    new (samples + index) std::int16_t{direct_values_i16[index]};
            } else {
                auto samples = static_cast<ComplexI16 *>(page);
                for (std::size_t index = 0; index < owned_samples; ++index)
                    new (samples + index) ComplexI16{};
                fill_rich(samples);
            }
        }
    }
    ~MockProductRxEndpoint() override
    {
        forget_endpoint(id_);
        endpoints_destroyed.fetch_add(1U);
        if (owned_ != nullptr) {
            /* Stale reads of endpoint-owned storage now fault. */
            if (mprotect(owned_, owned_extent_, PROT_NONE) != 0) std::abort();
            if (format_ == JobDataFormat::AMSVitaLarge) {
                const auto page_size = static_cast<std::size_t>(sysconf(_SC_PAGESIZE));
                for (std::size_t offset = 0; offset < owned_extent_; offset += page_size)
                    require_inaccessible(static_cast<char *>(owned_) + offset);
                require_inaccessible(static_cast<char *>(owned_) + owned_extent_);
                record("rf_rx_large_all_writable_pages_revoked_guard_preserved");
            }
            if (format_ == JobDataFormat::AMSVitaExtraLarge) {
                if (mode_ == "owned-exhaustive") {
                    const long native_page = sysconf(_SC_PAGESIZE);
                    if (native_page <= 0) std::abort();
                    const auto page_size = static_cast<std::size_t>(native_page);
                    for (std::size_t offset = 0; offset < owned_extent_; offset += page_size)
                        require_inaccessible(static_cast<char *>(owned_) + offset);
                    require_inaccessible(static_cast<char *>(owned_) + owned_extent_);
                    record("rf_rx_extra_large_all_writable_pages_revoked_guard_preserved");
                }
                record("rf_rx_extra_large_full_extent_revoked");
            }
            record("rf_rx_endpoint_buffer_revoked");
        }
        record("rf_rx_endpoint_destroyed");
    }

    /* Endpoint-owned samples (valid only while this endpoint lives). */
    void *owned_samples_page() const noexcept { return owned_; }

    rfmel::EndpointID getEndpointID() const override
    {
        if (mode_ == "getter-throw") throw std::runtime_error("mock getEndpointID exception");
        return id_;
    }
    JobDataFormat getAssignedDataFormat() const override { return format_; }
    std::uint64_t id() const noexcept { return id_; }
    rfmel::RDMAMemoryRegionParams getRDMAMemoryRegionParams() const override
    {
        rdma_calls.fetch_add(1U);
        forbidden("ProductRxEndpoint::getRDMAMemoryRegionParams");
    }

    void setDataReadyCallback(DataReadyCallback& callback) override;

    /* Invokes the retained callback on the calling thread (serialized per
     * endpoint only by the caller; the mock never serializes callbacks). */
    void invoke(std::shared_ptr<rfmel::ProductRxMetadata> metadata, rfmel::JobDataPointer data,
                std::size_t count)
    {
        std::shared_ptr<RetainedCallback> held;
        {
            std::lock_guard lock{mutex_};
            held = retained_;
        }
        if (!held) return;
        DataReadyCallback& target = held->reference ? *held->reference : held->copy;
        target(std::move(metadata), data, count);
    }

    std::shared_ptr<RetainedCallback> retained() const
    {
        std::lock_guard lock{mutex_};
        return retained_;
    }

private:
    std::uint64_t id_;
    JobDataFormat format_;
    std::string mode_;
    void *owned_{};
    std::size_t owned_extent_{};
    mutable std::mutex mutex_;
    std::shared_ptr<RetainedCallback> retained_;
};

/* Live endpoints by ID (weak) for the test emitters. */
std::mutex endpoints_mutex;
std::map<std::uint64_t, std::weak_ptr<MockProductRxEndpoint>> live_endpoints;

void forget_endpoint(std::uint64_t id)
{
    std::lock_guard lock{endpoints_mutex};
    live_endpoints.erase(id);
}

/* Only the registration-throw fixtures arm after endpoint destruction. Their
 * one-shot handoff holds a callback, not a graph or a loader reference. */
std::mutex retained_mutex;
std::map<std::uint64_t, std::shared_ptr<RetainedCallback>> late_handoffs;
std::atomic<std::uint64_t> last_endpoint_id{};


/* "throw-active" gate: setDataReadyCallback starts a provider callback
 * thread on the endpoint-owned page, then blocks reading one byte from
 * active_gate_fd before throwing. The thread writes 'K' to active_done_fd
 * after the callback returns. */
std::atomic<int> active_gate_fd{-1};
std::atomic<int> active_done_fd{-1};

void write_byte(int fd, char byte) noexcept;

void MockProductRxEndpoint::setDataReadyCallback(DataReadyCallback& callback)
{
    registrations.fetch_add(1U);
    record("rf_rx_set_callback");
    if (mode_ == "throw-before") throw std::runtime_error("mock registration exception");
    auto held = std::make_shared<RetainedCallback>();
    held->format = format_;
    if (mode_ == "reference" || mode_ == "throw-after") held->reference = &callback;
    else if (mode_ == "move") held->copy = std::move(callback);
    else held->copy = callback;
    {
        std::lock_guard lock{mutex_};
        retained_ = held;
    }
    if (mode_ == "throw-after" || mode_ == "throw-active") {
        std::lock_guard lock{retained_mutex};
        late_handoffs.emplace(id_, held);
    }
    if (mode_ == "throw-after")
        throw std::runtime_error("mock registration exception after retaining a reference");
    if (mode_ == "throw-active") {
        const int gate = active_gate_fd.exchange(-1);
        const int done = active_done_fd.exchange(-1);
        if (gate < 0 || done < 0) forbidden("throw-active without a configured gate");
        /* The provider thread holds ONLY the retained callback and a raw
         * pointer to endpoint-owned storage: never the endpoint itself. */
        void *const samples = owned_;
        const auto format = format_;
        std::thread{[held, samples, done, format]() mutable {
            DataReadyCallback& target = held->reference ? *held->reference : held->copy;
            if (format == JobDataFormat::AMSVitaExtraLarge)
                target(rich_metadata(), rfmel::JobDataPointer{static_cast<rfmel::DataPacketExtraLarge *>(samples)}, 3U);
            else if (format == JobDataFormat::AMSVitaLarge)
                target(rich_metadata(), rfmel::JobDataPointer{static_cast<rfmel::DataPacketLarge *>(samples)}, 3U);
            else if (format == JobDataFormat::AMSVitaMedium)
                target(rich_metadata(), rfmel::JobDataPointer{static_cast<rfmel::DataPacketMedium *>(samples)}, 3U);
            else if (format == JobDataFormat::AMSVitaSmall)
                target(rich_metadata(), rfmel::JobDataPointer{static_cast<rfmel::DataPacketSmall *>(samples)}, owned_samples);
            else if (format == JobDataFormat::ComplexINT8)
                target(rich_metadata(), rfmel::JobDataPointer{
                    static_cast<ComplexI8 *>(static_cast<void *>(samples))}, owned_samples);
            else if (format == JobDataFormat::DirectINT8)
                target(rich_metadata(), rfmel::JobDataPointer{static_cast<std::int8_t *>(samples)}, owned_samples);
            else if (format == JobDataFormat::DirectINT16)
                target(rich_metadata(), rfmel::JobDataPointer{static_cast<std::int16_t *>(samples)}, owned_samples);
            else target(rich_metadata(), rfmel::JobDataPointer{static_cast<ComplexI16 *>(samples)}, owned_samples);
            held.reset();
            write_byte(done, 'K');
        }}.detach();
        char byte;
        ssize_t result;
        do { result = read(gate, &byte, 1U); } while (result < 0 && errno == EINTR);
        throw std::runtime_error("mock registration exception with an active callback");
    }
    if (mode_ == "sync" || mode_ == "sync-associations" || mode_ == "sync-stabilization") {
        auto sync_metadata = rich_metadata();
        if (mode_ == "sync-stabilization")
            sync_metadata->addStabPoints(rfmel::FaceRelativePointing{AzEl{-12.5, 8.25}});
        if (mode_ == "sync-associations")
            sync_metadata->setReceiveEventAssociations(std::vector<rfmel::JobEventID>{17U, 17U});
        if (format_ == JobDataFormat::AMSVitaExtraLarge) {
            auto packets = std::make_unique<rfmel::DataPacketExtraLarge[]>(2U);
            packets[0] = vita_packet<rfmel::DataPacketExtraLarge>(0U, 1U);
            packets[1] = vita_packet<rfmel::DataPacketExtraLarge>(2041U, 2U);
            invoke(sync_metadata, rfmel::JobDataPointer{packets.get()}, 2U);
        } else if (format_ == JobDataFormat::AMSVitaLarge) {
            auto packets = std::make_unique<rfmel::DataPacketLarge[]>(2U);
            packets[0] = vita_packet<rfmel::DataPacketLarge>(0U, 1U);
            packets[1] = vita_packet<rfmel::DataPacketLarge>(249U, 2U);
            invoke(sync_metadata, rfmel::JobDataPointer{packets.get()}, 2U);
        } else if (format_ == JobDataFormat::AMSVitaMedium) {
            rfmel::DataPacketMedium packets[2] = {
                vita_packet<rfmel::DataPacketMedium>(0U, 1U),
                vita_packet<rfmel::DataPacketMedium>(121U, 122U)};
            invoke(sync_metadata, rfmel::JobDataPointer{packets}, 2U);
        } else if (format_ == JobDataFormat::AMSVitaSmall) {
            rfmel::DataPacketSmall packets[2] = {vita_packet(0U, 1U), vita_packet(9U, 10U)};
            invoke(sync_metadata, rfmel::JobDataPointer{packets}, 2U);
        } else if (format_ == JobDataFormat::DirectINT8) {
            std::int8_t samples[2] = {77, -1};
            invoke(sync_metadata, rfmel::JobDataPointer{samples}, 2U);
            samples[0] = 0;
        } else if (format_ == JobDataFormat::DirectINT16) {
            std::int16_t samples[2] = {77, -1};
            invoke(sync_metadata, rfmel::JobDataPointer{samples}, 2U);
            samples[0] = 0;
        } else if (format_ == JobDataFormat::ComplexINT8) {
            ComplexI8 samples[2] = {ComplexI8{77, -77}, ComplexI8{-1, 1}};
            invoke(sync_metadata, rfmel::JobDataPointer{samples}, 2U);
            samples[0] = ComplexI8{0, 0};
        } else {
            ComplexI16 samples[2] = {ComplexI16{77, -77}, ComplexI16{-1, 1}};
            invoke(sync_metadata, rfmel::JobDataPointer{samples}, 2U);
            samples[0] = ComplexI16{0, 0};
        }
    }
}

std::shared_ptr<rfmel::ProductRxEndpoint> make_endpoint(const std::string& mode,
                                                        JobDataFormat format)
{
    auto endpoint = std::make_shared<MockProductRxEndpoint>(
        next_endpoint_id.fetch_add(1U), format, mode);
    last_endpoint_id.store(endpoint->id());
    {
        std::lock_guard lock{endpoints_mutex};
        live_endpoints.emplace(endpoint->id(), endpoint);
    }
    return endpoint;
}

std::shared_ptr<MockProductRxEndpoint> find_endpoint(std::uint64_t id)
{
    std::lock_guard lock{endpoints_mutex};
    const auto found = live_endpoints.find(id);
    return found == live_endpoints.end() ? nullptr : found->second.lock();
}

/* Finite producers are owned by the release gate until publication. The
 * bridge child claim keeps their DataMEL and DSO alive independently of the
 * test's public handles. The never-ready producer never goes into this gate. */
struct Pending {
    std::promise<CreateResult> promise;
    std::string mode;
    JobDataFormat format;
};
std::mutex pending_mutex;
std::list<Pending> delayed_creates;
std::atomic<std::size_t> last_region_size{};

std::pair<std::string, std::string> split_rx(const std::string& name)
{
    const std::string rest = name.substr(3);
    const auto colon = rest.find(':');
    if (colon == std::string::npos) return {rest, "copy"};
    return {rest.substr(0, colon), rest.substr(colon + 1U)};
}

mel::RequestFor<rfmel::ProductRxEndpoint> rx_create(const std::string& name,
                                                    JobDataFormat format,
                                                    std::size_t region_size, char *region,
                                                    std::vector<std::promise<CreateResult>>& never_creates)
{
    creates.fetch_add(1U);
    record("rf_rx_create");
    if (name.rfind("rx:", 0) != 0) forbidden("DataMEL::createProductRxEndpoint");
    if ((format != JobDataFormat::ComplexINT16 && format != JobDataFormat::ComplexINT8 &&
         format != JobDataFormat::DirectINT8 && format != JobDataFormat::DirectINT16 &&
         format != JobDataFormat::AMSVitaSmall && format != JobDataFormat::AMSVitaMedium && format != JobDataFormat::AMSVitaLarge && format != JobDataFormat::AMSVitaExtraLarge) ||
        region != nullptr)
        forbidden("createProductRxEndpoint other than (ComplexINT16, size, nullptr)");
    last_region_size.store(region_size);
    const auto [create, mode] = split_rx(name);
    std::promise<CreateResult> promise;
    auto future = promise.get_future();
    if (create == "invalid-future") return {};
    if (create == "sync-throw") throw std::runtime_error("mock createProductRxEndpoint exception");
    if (create == "future-throw") {
        promise.set_exception(std::make_exception_ptr(
            std::runtime_error("mock ProductRx future exception")));
    } else if (create == "error-known") {
        promise.set_value(CreateResult{mel::Error{mel::ErrorCode::InsufficientResources,
                                                  "mock ProductRx resources exhausted"}});
    } else if (create == "error-long") {
        promise.set_value(CreateResult{mel::Error{
            mel::ErrorCode::Unsupported,
            std::string(600U, 'r') + "\xE2\x82\xAC" + std::string(3U, 'z')}});
    } else if (create == "error-unknown-code") {
        promise.set_value(CreateResult{
            mel::Error{static_cast<mel::ErrorCode>(77), "mock unknown code"}});
    } else if (create == "null-endpoint") {
        promise.set_value(CreateResult{std::shared_ptr<rfmel::ProductRxEndpoint>{}});
    } else if (create == "format-mismatch") {
        promise.set_value(CreateResult{make_endpoint(mode,
            format == JobDataFormat::DirectINT16 ? JobDataFormat::DirectINT8 :
                                                  JobDataFormat::DirectINT16)});
    } else if (create == "width-mismatch") {
        promise.set_value(CreateResult{make_endpoint(mode,
            static_cast<JobDataFormat>(static_cast<unsigned>(format) ^ 1U))});
    } else if (create == "representation-mismatch") {
        promise.set_value(CreateResult{make_endpoint(mode,
            static_cast<JobDataFormat>(static_cast<unsigned>(format) ^ 2U))});
    } else if (create == "getter-throw") {
        promise.set_value(CreateResult{make_endpoint("getter-throw", format)});
    } else if (create == "delayed") {
        std::lock_guard lock{pending_mutex};
        delayed_creates.push_back(Pending{std::move(promise), mode, format});
    } else if (create == "never") {
        // Its pending child keeps this particular DataMEL alive. Do not
        // destroy this producer at process exit and break the waiting future.
        std::lock_guard lock{pending_mutex};
        never_creates.push_back(std::move(promise));
    } else {
        promise.set_value(CreateResult{make_endpoint(mode, format)});
    }
    return future;
}
/* The provider-owned sample buffer reused by successive emissions. */
std::mutex buffer_mutex;
std::array<ComplexI16, 64U> reuse_buffer;

/* The production shutdown fixture invokes this after its fence, while its
 * observation pin is still live. Verify retirement; do not force cleanup. */
extern "C" __attribute__((visibility("default"))) void mock_rf_shutdown_fixture_cleanup()
{
    std::scoped_lock lock{pending_mutex, endpoints_mutex, retained_mutex};
    if (!delayed_creates.empty() || !live_endpoints.empty() || !late_handoffs.empty() ||
        live_callback_holders.load() != 0U)
        std::abort();
}

/* Invokes a provider-held callback WITHOUT holding the endpoint: like a real
 * provider receive thread, only the retained callback is kept alive. */
std::atomic<unsigned> empty_invocations{};

void invoke_held(const std::shared_ptr<RetainedCallback>& held,
                 std::shared_ptr<rfmel::ProductRxMetadata> metadata, rfmel::JobDataPointer data,
                 std::size_t count)
{
    DataReadyCallback& target = held->reference ? *held->reference : held->copy;
    /* Observed only under the destructive no-exact-lvalue negative control. */
    if (!target) { empty_invocations.fetch_add(1U); return; }
    target(metadata, data, count);
    if (metadata) metadata->setStabPoints({rfmel::BaselineRelativePointing{99.0}});
}

void write_byte(int fd, char byte) noexcept
{
    ssize_t result;
    do { result = write(fd, &byte, 1U); } while (result < 0 && errno == EINTR);
}


class MockDataMEL final : public rfmel::DataMEL {
public:
    explicit MockDataMEL(std::shared_ptr<Scenario> scenario)
        : scenario_{std::move(scenario)}, info_{scenario_}
    {
        scenario_->mfa_throw_armed = scenario_->name == "mfa-throw-once" ||
                                     scenario_->name == "mfa-throw-unknown-once";
    }
    /* info_ (a member) is destroyed after this body runs, so the log order is
     * rf_data_destroyed then rf_mfa_info_destroyed. */
    ~MockDataMEL() override { record("rf_data_destroyed"); }

    mel::RequestFor<rfmel::ProductRxEndpoint> createProductRxEndpoint(
        JobDataFormat format, std::size_t region_size, char *region) override
    {
        if (scenario_->shut_down) record("rf_call_after_shutdown");
        return rx_create(scenario_->name, format, region_size, region, never_creates_);
    }
    mel::RequestFor<rfmel::ExternalEndpoint> registerExternalRxEndpoint(
        JobDataFormat, const rfmel::RDMAExternalEndpointParams&) override
    { forbidden("DataMEL::registerExternalRxEndpoint"); }

    const rfmel::RFMFAInfo& getRFMFAInfo() const override
    {
        if (scenario_->shut_down) record("rf_call_after_shutdown");
        if (scenario_->name == "mfa-reference-throw")
            throw std::runtime_error("mock getRFMFAInfo exception");
        return info_;
    }
    mel::VersionInfo getVersionInfo() const override
    {
        if (scenario_->shut_down) record("rf_call_after_shutdown");
        const std::string& name = scenario_->name;
        if (name == "version-throw") throw std::runtime_error("mock RF version exception");
        if (name == "version-throw-unknown") throw 7;
        if (name == "version-bad-alloc") throw std::bad_alloc{};
        if (name == "version-invalid-utf8")
            return {3, 4, std::string{"bad\xC3\x28", 5}, "unchanged"};
        if (name == "version-nul")
            return {3, 4, "vendor", std::string{"bad\0description", 15}};
        if (name == "version-long")
            return {UINT32_C(0xfedcba98), UINT32_C(0x01234567),
                    std::string(300U, 'v') + "\xE2\x82\xAC",
                    std::string(1000U, 'd') + "\xF0\x9F\x93\xA1"};
        return {UINT32_C(0x0000A5A5), UINT32_C(0x5A5A0000), "Mock RF \xC2\xB5Vendor",
                "Deterministic Task 033B RF DataMEL"};
    }
    void shutdown() override
    {
        shutdown_calls.fetch_add(1U);
        if (scenario_->shut_down) record("rf_shutdown_repeated");
        scenario_->shut_down = true;
        record("rf_shutdown");
        if (scenario_->name == "shutdown-throw" || scenario_->name == "rx:ok:shutdown-throw")
            throw std::runtime_error("mock RF shutdown exception");
        if (scenario_->name == "shutdown-throw-unknown") throw 99;
    }

private:
    std::shared_ptr<Scenario> scenario_;
    MockRFMFAInfo info_;
    std::vector<std::promise<CreateResult>> never_creates_;
};

struct UnloadRecorder {
    ~UnloadRecorder() noexcept
    {
        record("library_unloaded");
        /* Test-only, reference-neutral completion notification. No allocation or
         * new loader/file handle; malformed descriptors simply disable it. */
        const char *value=std::getenv("AMS_MEL_TEST_UNLOAD_FD");
        if (!value || !*value) return;
        int fd=0;
        for (const char *p=value; *p; ++p) {
            if (*p<'0' || *p>'9') return;
            const int digit=*p-'0';
            if (fd>(std::numeric_limits<int>::max()-digit)/10) return;
            fd=fd*10+digit;
        }
        const char marker='U';
        ssize_t written;
        do { written=write(fd,&marker,1); } while (written<0 && errno==EINTR);
    }
} unload_recorder;

class FactoryFailure final : public std::exception {
public:
    const char *what() const noexcept override { return "mock RF factory exception"; }
};

std::atomic<unsigned> admin_shutdown_calls{};
std::atomic<unsigned> admin_command_calls{};
std::atomic<std::uint32_t> admin_last_state{UINT32_MAX};

class MockStatusControl final : public rfmel::StatusControl {
public:
    explicit MockStatusControl(std::shared_ptr<Scenario> scenario) : scenario_{std::move(scenario)} {}
    bool commandState(mel::MFA_State state) override
    {
        admin_last_state.store(static_cast<std::uint32_t>(state));
        admin_command_calls.fetch_add(1U);
        record("rf_admin_command");
        if (state == mel::MFA_State::Standby) record("rf_admin_state_6");
        if (state == mel::MFA_State::OperateRxOnly) record("rf_admin_state_8");
        if (state == mel::MFA_State::Degraded) record("rf_admin_state_14");
        if (scenario_->name == "admin:command-throw")
            throw std::runtime_error("mock Admin command exception");
        return scenario_->name != "admin:reject";
    }
    bool commandErase() override { forbidden("StatusControl::commandErase"); }
    mel::MFA_Status getStatus() const override { forbidden("StatusBase::getStatus"); }
    void setCallback(std::function<void(const mel::MFA_Status &)>) override
    { forbidden("StatusBase::setCallback(MFA_Status)"); }
    mel::MFA_StatusDetailed getStatusDetailed() const override
    { forbidden("StatusBase::getStatusDetailed"); }
    void setCallback(std::function<void(const mel::MFA_StatusDetailed &)>) override
    { forbidden("StatusBase::setCallback(MFA_StatusDetailed)"); }
    rfmel::AntennaStatus getAntennaStatus() const override
    { forbidden("StatusBase::getAntennaStatus"); }
    void setCallback(std::function<void(const rfmel::AntennaStatus &)>) override
    { forbidden("StatusBase::setCallback(AntennaStatus)"); }
    mel::DiscreteStatus getDiscreteStatus() const override
    { forbidden("StatusBase::getDiscreteStatus"); }
    void setCallback(std::function<void(const mel::DiscreteStatus &)>) override
    { forbidden("StatusBase::setCallback(DiscreteStatus)"); }
    rfmel::SubsystemConfiguration getSubsystemConfiguration() const override
    { forbidden("StatusBase::getSubsystemConfiguration"); }
    void setCallback(std::function<void(const rfmel::SubsystemConfiguration &)>) override
    { forbidden("StatusBase::setCallback(SubsystemConfiguration)"); }
    mel::MFA_SecurityAuditRecord getSecurityAuditRecord() const override
    { forbidden("StatusBase::getSecurityAuditRecord"); }
    void setCallback(std::function<void(const mel::MFA_SecurityAuditRecord &)>) override
    { forbidden("StatusBase::setCallback(MFA_SecurityAuditRecord)"); }
private:
    std::shared_ptr<Scenario> scenario_;
};

class MockUCIControl final : public rfmel::UCI_Control {
public:
    explicit MockUCIControl(std::shared_ptr<Scenario> scenario) : scenario_{std::move(scenario)} {}
    std::shared_ptr<rfmel::StatusControl> getStatusControl() override
    {
        if (scenario_->name == "admin:no-status") return {};
        return std::make_shared<MockStatusControl>(scenario_);
    }
    std::shared_ptr<rfmel::BIT_Control> getBITControl() override { return {}; }
    std::shared_ptr<rfmel::CalibrationControl> getCalibrationControl() override { return {}; }
    std::shared_ptr<rfmel::SettingsControl> getSettingsControl() override { return {}; }
    std::shared_ptr<rfmel::PNT_Control> getPNTControl() override { return {}; }
    std::shared_ptr<rfmel::EMCON_Control> getEMCONControl() override { return {}; }
private:
    std::shared_ptr<Scenario> scenario_;
};

mel::VersionInfo owner_version(std::string_view scenario, const char *family,
                               unsigned& calls)
{
    if (scenario.ends_with(":version-throw")) throw std::runtime_error("mock RF version exception");
    if (scenario.ends_with(":version-unknown")) throw 42;
    if (scenario.ends_with(":version-alloc")) throw std::bad_alloc{};
    if (scenario.ends_with(":version-utf8")) return {3, 4, "bad\xC3\x28", family};
    if (scenario.ends_with(":version-nul")) return {3, 4, family, std::string{"a\0b", 3}};
    if (scenario.ends_with(":version-empty")) return {0, 0, "", ""};
    if (scenario.ends_with(":version-grow")) return {3, 4, std::string(++calls, 'v'), family};
    if (scenario.ends_with(":version-full"))
        return {UINT32_MAX, UINT32_C(0x89abcdef), "\xC2\xB5Vendor",
                std::string{family} + " \xF0\x9F\x93\xA1"};
    return {1, 1, "mock", family};
}

class MockAdminMEL final : public rfmel::AdminMEL {
public:
    explicit MockAdminMEL(std::shared_ptr<Scenario> scenario) : scenario_{std::move(scenario)} {}
    ~MockAdminMEL() override { record("rf_admin_destroyed"); }
    std::shared_ptr<rfmel::UCI_Control> getUCIControl() override
    {
        if (scenario_->name == "admin:no-uci") return {};
        return std::make_shared<MockUCIControl>(scenario_);
    }
    mel::RequestFor<rfmel::SubsystemConfiguration> requestSubsystemConfiguration() override
    { forbidden("AdminMEL::requestSubsystemConfiguration"); }
    mel::VersionInfo getVersionInfo() const override
    { return owner_version(scenario_->name, "Admin", version_calls_); }
    void shutdown() override
    {
        admin_shutdown_calls.fetch_add(1U);
        record("rf_admin_shutdown");
        if (scenario_->name == "admin:shutdown-throw")
            throw std::runtime_error("mock Admin shutdown exception");
    }
private:
    mutable unsigned version_calls_{};
    std::shared_ptr<Scenario> scenario_;
};

std::atomic<unsigned> c2_factory_calls{};
std::atomic<unsigned> c2_shutdown_calls{};
std::mutex va_gate_mutex;
std::vector<std::shared_ptr<std::promise<mel::ErrorOr<std::shared_ptr<rfmel::VirtualAperture>>>>> va_pending;
std::atomic<unsigned> va_get_calls{};
std::atomic<unsigned> va_query_calls[6]{};
std::atomic<unsigned> va_lf_calls[4]{}, va_lf_generation{};
std::atomic<std::uint32_t> va_lf_instance{}, va_lf_type{};
std::atomic<std::uint32_t> va_query_inputs[6]{};
// E3 method indices: top, label, mode, bandwidth, sample, data, duty,
// descriptor pipes, pipe label, endpoints. Getter counts are per occurrence.
std::atomic<unsigned> element_calls[10]{};
std::atomic<unsigned> element_live{}, pipe_live{}, element_generation{};
// E5 independent from every E3 descriptor/pipe counter.
std::atomic<unsigned> connection_calls[5]{}, connection_live{}, connection_generation{};
std::atomic<std::uint64_t> connection_single{}, connection_set[4]{};
std::atomic<unsigned> connection_set_size{};
bool connection_case(const char *value)
{
    const char *current = std::getenv("AMS_MEL_TEST_CONNECTION_CASE");
    return current && std::strcmp(current, value) == 0;
}
void connection_call(unsigned method)
{
    ++connection_calls[method];
    const char *target = std::getenv("AMS_MEL_TEST_CONNECTION_THROW_METHOD");
    if (!target || std::strtoul(target, nullptr, 10) != method) return;
    const char *kind = std::getenv("AMS_MEL_TEST_CONNECTION_THROW_KIND");
    if (kind && std::strcmp(kind, "allocation") == 0) throw std::bad_alloc{};
    if (kind && std::strcmp(kind, "unknown") == 0) throw 53;
    throw std::runtime_error("mock VA DataPipe exception");
}
std::string connection_string(std::string value, const char *category)
{
    const char *bad = std::getenv("AMS_MEL_TEST_CONNECTION_BAD_STRING");
    if (bad && std::strcmp(bad, category) == 0)
        return connection_case("nul") ? std::string{"a\0b", 3} : std::string{"\xc0\xaf", 2};
    return value;
}
class MockConnectionPipe final : public rfmel::DataPipe {
public:
    MockConnectionPipe(bool empty, unsigned generation) : empty_{empty}, generation_{generation}
    {
        ++connection_live;
        if (!empty) endpoints_ = generation ? std::set<rfmel::EndpointID>{7, UINT64_MAX} :
            std::set<rfmel::EndpointID>{0, UINT64_C(0x8000000000000000), UINT64_MAX};
    }
    ~MockConnectionPipe() override { --connection_live; record("rf_connection_pipe_destroyed"); }
    bool operator==(const rfmel::DataPipe&) const override { forbidden("E5 equality"); }
    bool operator==(const rfmel::DataPipe&&) const override { forbidden("E5 equality move"); }
    const rfmel::DataPipeLabel getLabel() const override
    {
        connection_call(1);
        return connection_string(generation_ ? "later-β" : empty_ ? "" :
            connection_case("long") ? std::string(100, 'P') + "µ" : "returned-µ", "label");
    }
    std::set<rfmel::EndpointID> getAssociatedEndpoints() const override
    { connection_call(2); return endpoints_; }
    bool associateEndpoint(rfmel::EndpointID endpoint) override
    {
        connection_call(3);
        connection_single.store(endpoint);
        if (connection_case("false")) return false;
        endpoints_.insert(endpoint);
        return true;
    }
    bool associateEndpoints(const std::set<rfmel::EndpointID>& endpoints) override
    {
        connection_call(4);
        connection_set_size.store(static_cast<unsigned>(endpoints.size()));
        unsigned i = 0;
        for (auto id : endpoints) { if (i < 4) connection_set[i].store(id); ++i; }
        if (connection_case("false")) return false;
        endpoints_.insert(endpoints.begin(), endpoints.end());
        return true;
    }
private:
    bool empty_;
    unsigned generation_;
    std::set<rfmel::EndpointID> endpoints_;
};
void element_get(unsigned method)
{
    ++element_calls[method];
    const char *target = std::getenv("AMS_MEL_TEST_ELEMENT_THROW_METHOD");
    if (!target || std::strtoul(target, nullptr, 10) != method) return;
    const char *kind = std::getenv("AMS_MEL_TEST_ELEMENT_THROW_KIND");
    if (kind && std::strcmp(kind, "allocation") == 0) throw std::bad_alloc{};
    if (kind && std::strcmp(kind, "unknown") == 0) throw 37;
    throw std::runtime_error("mock element getter exception");
}
bool element_case(const char *value)
{
    const char *current = std::getenv("AMS_MEL_TEST_ELEMENT_CASE");
    return current && std::strcmp(current, value) == 0;
}
std::string element_string(std::string value, const char *category)
{
    const char *bad = std::getenv("AMS_MEL_TEST_ELEMENT_BAD_STRING");
    if (bad && std::strcmp(bad, category) == 0)
        return element_case("nul") ? std::string{"a\0b", 3} : std::string{"\xc0\xaf", 2};
    return value;
}
class MockDescriptorPipe final : public rfmel::DataPipe {
public:
    MockDescriptorPipe(bool empty, unsigned generation) : empty_{empty}, generation_{generation}
    { ++pipe_live; }
    ~MockDescriptorPipe() override { --pipe_live; record("rf_descriptor_pipe_destroyed"); }
    bool operator==(const rfmel::DataPipe&) const override { forbidden("pipe equality"); }
    bool operator==(const rfmel::DataPipe&&) const override { forbidden("pipe equality move"); }
    bool associateEndpoint(rfmel::EndpointID) override { forbidden("pipe associateEndpoint"); }
    bool associateEndpoints(const std::set<rfmel::EndpointID>&) override { forbidden("pipe associateEndpoints"); }
    const rfmel::DataPipeLabel getLabel() const override
    {
        element_get(8);
        return element_string(element_case("long") ? std::string(100, 'P') + "µ" :
            generation_ ? "pipe-later-β" : empty_ ? "" : "pipe-returned-µ", "pipe-label");
    }
    std::set<rfmel::EndpointID> getAssociatedEndpoints() const override
    {
        element_get(9);
        if (empty_) return {};
        if (generation_) return {7, UINT64_MAX};
        return {0, UINT64_C(0x8000000000000000), UINT64_MAX};
    }
private:
    bool empty_;
    unsigned generation_;
};
class MockElementDescriptor final : public rfmel::ElementGroupDescriptor {
public:
    MockElementDescriptor(unsigned index, unsigned generation) : index_{index}, generation_{generation}
    { ++element_live; }
    ~MockElementDescriptor() override { --element_live; record("rf_element_descriptor_destroyed"); }
    rfmel::ElementGroupLabel getElementGroupLabel() const override
    {
        element_get(1);
        return element_string(element_case("long") ? std::string(120, 'D') + "β" :
            generation_ ? "descriptor-later-β" : index_ == 0 ? "returned-empty-key" :
            index_ == 1 ? "returned-z" : "returned-µ", "descriptor-label");
    }
    rfmel::Mode getMode() const override
    {
        element_get(2);
        if (element_case("mode")) return static_cast<rfmel::Mode>(2);
        return index_ == 1 ? rfmel::Mode::TX : rfmel::Mode::RX;
    }
    double getMaxRfBandwidth() const override
    { element_get(3); return element_case("numeric") ? -0.0 : generation_ ? 42.25 : 12345678.25; }
    double getMaxSampleRate() const override
    { element_get(4); return element_case("numeric") ? std::numeric_limits<double>::infinity() : 2500000.5; }
    double getMaxDataRate() const override
    { element_get(5); return element_case("numeric") ? std::numeric_limits<double>::quiet_NaN() : 987654321.125; }
    rfmel::DutyFactor getMaxDutyFactor() const override
    { element_get(6); return element_case("numeric") ? -0.625 : 0.625; }
    std::map<rfmel::DataPipeLabel, std::shared_ptr<rfmel::DataPipe>> getDataPipes() const override
    {
        element_get(7);
        if (element_case("forbidden-pipes")) throw std::runtime_error("conditional pipe getter forbidden");
        if (index_ == 1 || element_case("empty-pipes")) return {};
        std::map<rfmel::DataPipeLabel, std::shared_ptr<rfmel::DataPipe>> result;
        auto pipe = std::make_shared<MockDescriptorPipe>(false, generation_);
        result[element_string(element_case("long") ? std::string(90, 'K') : "a-pipe", "pipe-key")] =
            element_case("null-pipe") ? nullptr : pipe;
        result["µ-pipe"] = element_case("alias") ? pipe : std::make_shared<MockDescriptorPipe>(true, generation_);
        return result;
    }
private:
    unsigned index_, generation_;
};
std::mutex job_gate_mutex;
std::vector<std::shared_ptr<std::promise<mel::ErrorOr<std::shared_ptr<rfmel::JobDetail>>>>> job_pending;
std::atomic<unsigned> job_get_calls{};
std::atomic<unsigned> job_finalize_calls{};
std::atomic<unsigned> job_cancel_calls{};
std::atomic<unsigned> job_add_calls{}, job_flush_calls{}, job_remaining_calls{};
std::mutex interval_mutex;
std::vector<rfmel::JobInterval> latest_intervals;
std::vector<rfmel::WaveformBuffer> f15_retained;
std::weak_ptr<std::vector<rfmel::MELComplex<int8_t>>> f15_weak_i8;
std::weak_ptr<std::vector<rfmel::MELComplex<int16_t>>> f15_weak_i16;

std::mutex finalize_gate_mutex;
std::vector<std::shared_ptr<std::promise<rfmel::JobStatus>>> finalize_pending;
std::mutex job_cleanup_mutex;
std::condition_variable job_cleanup_changed;
unsigned job_cleanup_shutdowns{};
unsigned job_cleanup_destructions{};
/* Test-only identity survives object destruction without retaining the graph. */
struct C2OwnerObservation { unsigned shutdowns{}, destructions{}; };
struct C2OwnerObservations {
    std::vector<C2OwnerObservation> entries;

    ~C2OwnerObservations()
    {
        // Release the observed elements under the same mutex as their final
        // writes. The loader keeps the DSO live but is not the observation lock.
        std::lock_guard lock{job_cleanup_mutex};
        std::vector<C2OwnerObservation>{}.swap(entries);
    }
} c2_owner_observations;

bool f1_case(const char *value)
{
    const char *selected = std::getenv("AMS_MEL_TEST_F1_CASE");
    return selected && std::strcmp(selected, value) == 0;
}
bool f1_failure(unsigned group, const char *stage)
{
    const char *selected = std::getenv("AMS_MEL_TEST_F1_FAILURE");
    return selected && std::string{selected} == std::to_string(group) + ":" + stage;
}
bool f2_enabled() { return std::getenv("AMS_MEL_TEST_F2_CASE") != nullptr; }
bool f3_enabled() { return std::getenv("AMS_MEL_TEST_F3_CASE") != nullptr; }
bool f3_case(const char *value)
{
    const char *selected = std::getenv("AMS_MEL_TEST_F3_CASE");
    return selected && std::strcmp(selected, value) == 0;
}
void f3_throw(unsigned group, const char *stage)
{
    const char *failure = std::getenv("AMS_MEL_TEST_F3_FAILURE");
    if (!failure) return;
    const auto prefix = std::to_string(group) + ":" + stage;
    if (failure == prefix + "-std") throw std::runtime_error("F3 command exception");
    if (failure == prefix + "-unknown") throw 17;
    if (failure == prefix + "-alloc") throw std::bad_alloc{};
}
bool f3_failure(unsigned group, const char *stage)
{
    const char *failure = std::getenv("AMS_MEL_TEST_F3_FAILURE");
    return failure && failure == std::to_string(group) + ":" + stage;
}
class MockRxCommand final : public rfmel::ElementGroupCommand {
public:
    explicit MockRxCommand(std::string label, bool tx, bool throws, unsigned f1 = 0)
        : label_{std::move(label)}, tx_{tx}, throws_{throws}, f1_{f1} {}
    ~MockRxCommand() override { record("rf_job_command_destroyed"); }
    rfmel::ElementGroupLabel getElementGroupLabel() const override { return label_; }
    rfmel::Mode getMode() const override
    {
        record("rf_job_mode_checked"); ++mode_calls;
        operations.push_back('m');
        if (f3_enabled()) {
            f3_throw(f1_, "mode");
            if (f3_failure(f1_, "mismatch")) return tx_ ? rfmel::Mode::RX : rfmel::Mode::TX;
        }
        if (f1_failure(f1_, "mode")) throw std::runtime_error("F1 mode exception");
        return tx_ || f1_failure(f1_, "tx") ? rfmel::Mode::TX : rfmel::Mode::RX;
    }
    std::vector<rfmel::FrequencyRange> getExpectedCenterFrequencies() const override { return frequencies_; }
    std::vector<rfmel::FrequencyRange>& getRefExpectedCenterFrequencies() override { return frequencies_; }
    rfmel::TxPowerLevel getTxPower() const override
    { if (!f3_enabled()) forbidden("Job::getTxPower"); return power_; }
    rfmel::DutyFactor getDesiredDutyFactor() const override { return duty_; }
    rfmel::DataPipeConnections getEndpointIDs() const override { return connections_; }
    rfmel::DataPipeConnections& getRefEndpointIDs() override { return connections_; }
    void addExpectedCenterFrequencies(rfmel::FrequencyRange range) override
    {
        ++frequency_calls;
        operations.push_back('f');
        if (f3_enabled()) f3_throw(f1_, "frequency");
        if (f1_failure(f1_, "frequency")) throw std::runtime_error("F1 frequency exception");
        frequencies_.push_back(range);
        record("rf_job_frequency_added");
    }
    void setTxPower(rfmel::TxPowerLevel power) override
    {
        if (!f3_enabled() || !tx_) forbidden("Job::setTxPower");
        ++tx_power_calls;
        operations.push_back('t');
        f3_throw(f1_, "power");
        power_ = power;
        record("rf_job_tx_power_set");
    }
    void setDesiredDutyFactor(rfmel::DutyFactor duty) override
    {
        ++duty_calls;
        operations.push_back('d');
        if (f3_enabled()) f3_throw(f1_, "duty");
        if (throws_ || f1_failure(f1_, "duty")) throw std::runtime_error("mock Job setter exception");
        duty_ = duty;
        record("rf_job_duty_set");
    }
    void addEndpointIDs(const std::set<rfmel::EndpointID>& ids, rfmel::DataPipeLabel pipe) override
    {
        if (f3_enabled() && tx_) forbidden("TX::addEndpointIDs");
        ++endpoint_calls;
        operations.push_back('e');
        if (f1_failure(f1_, "endpoint")) throw std::runtime_error("F1 endpoint exception");
        endpoint_entries.emplace_back(pipe, ids);
        connections_.insert_or_assign(pipe, ids);
        record("rf_job_endpoint_added");
    }
    std::vector<rfmel::PointingType> getExpectedPointingAngles() override { return pointing_; }
    void addExpectedPointingAngle(const rfmel::PointingType& value) override
    {
        if ((!f2_enabled() && !f3_enabled()) || (f3_enabled() && tx_)) forbidden("Job::addPointing");
        ++pointing_calls;
        operations.push_back('p');
        record("rf_job_pointing_added");
        const auto stage = std::string{"point-"} + std::to_string(pointing_calls);
        if (f1_failure(f1_, (stage + "-std").c_str())) throw std::runtime_error("F2 pointing exception");
        if (f1_failure(f1_, (stage + "-unknown").c_str())) throw 17;
        if (f1_failure(f1_, (stage + "-alloc").c_str())) throw std::bad_alloc{};
        pointing_.push_back(value);
    }
    std::vector<rfmel::PointingType>& getRefExpectedPointingAngles() override { return pointing_; }
    mutable unsigned mode_calls{};
    mutable std::vector<char> operations;
    unsigned duty_calls{}, frequency_calls{}, endpoint_calls{}, pointing_calls{}, tx_power_calls{};
    bool transmit() const noexcept { return tx_; }
    std::vector<std::pair<std::string, std::set<rfmel::EndpointID>>> endpoint_entries;
private:
    std::string label_;
    bool tx_, throws_;
    unsigned f1_{};
    double duty_{1.0};
    rfmel::TxPowerLevel power_{};
    std::vector<rfmel::FrequencyRange> frequencies_;
    rfmel::DataPipeConnections connections_;
    std::vector<rfmel::PointingType> pointing_;
};

void check_job_defaults(const rfmel::JobRequest& request, bool v1)
{
    const auto *context = std::any_cast<std::nullptr_t>(&request.getCallbackContext());
    const rfmel::JobRequest defaults;
    const auto& point = request.getEstimatedStabPoint();
    // Pinned default is ECEF. Boost c_vector's default constructor leaves its
    // component storage uninitialized: do NOT read those indeterminate doubles.
    if (request.getSendNextJIBatchCallback() || request.getNumJIBs() != 0 ||
        request.getRequestRejectedCallback() || !context || *context != nullptr)
        throw std::runtime_error("Job deferred defaults changed");
    const char *f2 = std::getenv("AMS_MEL_TEST_F2_CASE");
    if ((!f2 || std::strcmp(f2, "clear") == 0) && !f3_enabled()) {
    if (point.index() != defaults.getEstimatedStabPoint().index())
        throw std::runtime_error("Job default variant changed");
    const auto& ecef = std::get<rfmel::ECEFPointing>(point);
    const auto& zero = std::get<rfmel::ECEFPointing>(defaults.getEstimatedStabPoint());
    if (ecef.getLocation().size() != 3 || ecef.getVelocity().size() != 3 ||
        !(ecef.getTimeOfValidity() == zero.getTimeOfValidity()))
        throw std::runtime_error("Job default pointing changed");
    }
    if (v1 && (!(request.getMinStartTime() == defaults.getMinStartTime()) ||
               !(request.getMaxCompleteTime() == defaults.getMaxCompleteTime())))
        throw std::runtime_error("v1 UTC defaults changed");
    record(v1 ? "rf_job_v1_defaults_verified" : "rf_job_v2_deferred_defaults_verified");
}
void check_f1_request(const rfmel::JobRequest& request)
{
    check_job_defaults(request, false);
    const auto& groups = request.getElementGroups();
    const bool repeated = f1_case("repeated");
    if (groups.size() != 3) throw std::runtime_error("F1 group count");
    const std::string labels[]{"rx/α", repeated ? "rx/α" : "", "rx/γ"};
    const double duties[]{0.625, 0.5, 1.0};
    for (unsigned i = 0; i < 3; ++i) {
        const auto command = std::dynamic_pointer_cast<MockRxCommand>(groups[i]);
        if (!command || command->getElementGroupLabel() != labels[i] ||
            command->getDesiredDutyFactor() != duties[i] || command->mode_calls != 1 ||
            command->duty_calls != 1 || command->frequency_calls != (i == 0 ? 2U : i == 1 ? 0U : 1U) ||
            command->endpoint_calls != (i == 0 ? repeated ? 3U : 2U : i == 1 ? 1U : 0U) ||
            (!f2_enabled() && !command->getRefExpectedPointingAngles().empty()))
            throw std::runtime_error("F1 group order/call counts/pointing");
        const auto ranges = command->getExpectedCenterFrequencies();
        if (i == 0 && (ranges[0].getMinFrequency() != 1000000.25 || ranges[0].getMaxFrequency() != 2000000.5 ||
                       ranges[1].getMinFrequency() != 987654321.125 || ranges[1].getMaxFrequency() != 987654322.875))
            throw std::runtime_error("F1 first frequencies");
        if (i == 2 && (ranges[0].getMinFrequency() != -1.25 || ranges[0].getMaxFrequency() != 3.5))
            throw std::runtime_error("F1 final frequency");
        std::vector<std::pair<std::string, std::set<rfmel::EndpointID>>> entries;
        if (i == 0) {
            entries = {{"products/β", {0, UINT64_C(0x8000000000000000), UINT64_MAX}}, {"secondary", {7, 42}}};
            if (repeated) entries.emplace_back("products/β", std::set<rfmel::EndpointID>{9});
        } else if (i == 1) entries = {{"default", {9}}};
        if (command->endpoint_entries != entries) throw std::runtime_error("F1 endpoint call order/sets");
    }
    record("rf_job_v2_groups_verified");
}
void check_f1_common(const rfmel::JobRequest& request)
{
    check_job_defaults(request, false);
    std::vector<uint32_t> instances{42, 0, 42, UINT32_MAX};
    std::vector<uint8_t> capability{0, 0xff, 0x80, 0, 7}, activity{0xde, 0xad, 0, 0xbe, 0xef};
    std::set<uint32_t> modes{7, 0x80000000U, UINT32_MAX};
    std::int64_t min_sec = -5, min_fs = 123456789012345, max_sec = 42, max_fs = 999999999999999;
    std::int64_t duration = -123456789012345, lookahead = INT64_MAX;
    if (f1_case("boundaries")) {
        min_sec = INT64_MIN; min_fs = 0; max_sec = INT64_MAX; duration = INT64_MIN; lookahead = INT64_MIN;
        instances = {UINT32_MAX, 7, UINT32_MAX, 0}; modes = {0, 9, 0x80000000U, UINT32_MAX};
    } else if (f1_case("empty")) {
        capability.clear(); activity.clear(); modes.clear(); duration = 0; lookahead = 0;
        // Deliberately reversed scheduling relationship: only representation is validated.
        min_sec = INT64_MAX; max_sec = INT64_MIN;
    } else if (f1_case("zero")) {
        capability = {0}; activity = {0}; duration = INT64_MAX;
    } else if (f1_case("binary")) {
        capability.resize(257); activity.resize(257);
        for (unsigned i = 0; i < 257; ++i) { capability[i] = static_cast<uint8_t>(i); activity[i] = static_cast<uint8_t>(256 - i); }
    }
    if (request.getRequestId() != 0xFEDCBA98U || request.getPriority() != 0x80000001U ||
        request.getPrecedenceWithinPriority() != 0x7FFFFFFEU || !request.getIsInterruptable() ||
        request.getInstanceSelection() != instances || request.getCapabilityId() != capability ||
        request.getActivityId() != activity || request.getTxPowerModeIDs() != modes ||
        request.getMinStartTime().getIntegralSeconds().count() != min_sec ||
        request.getMinStartTime().getFractionalFemtoseconds().count() != min_fs ||
        request.getMaxCompleteTime().getIntegralSeconds().count() != max_sec ||
        request.getMaxCompleteTime().getFractionalFemtoseconds().count() != max_fs ||
        request.getDuration().count() != duration || request.getLookAheadTime().count() != lookahead)
        throw std::runtime_error("F1 scheduling/identity fields");
    record("rf_job_v2_fidelity_verified");
}

void check_f2_point(const rfmel::PointingType& point, unsigned kind, bool estimated = false)
{
    if (point.index() != kind) throw std::runtime_error("F2 exact variant/order");
    const char *selected = std::getenv("AMS_MEL_TEST_F2_CASE");
    const char *spatial = std::getenv("AMS_MEL_TEST_F4_CASE");
    const bool spatial_special = spatial && std::strcmp(spatial, "special") == 0;
    const bool special = ((selected && std::strcmp(selected, "special") == 0) ||
                         spatial_special) && !estimated;
    auto same = [](double actual, double expected) {
        return std::isnan(expected) ? std::isnan(actual) : actual == expected &&
            (expected != 0.0 || std::signbit(actual) == std::signbit(expected));
    };
    auto require = [&](double actual, double expected) {
        if (!same(actual, expected)) throw std::runtime_error("F2 numeric fidelity");
    };
    if (kind == 0) {
        const auto& p = std::get<rfmel::ECEFPointing>(point);
        const double location[]{special ? INFINITY : 1.25, -2.5, 3.75};
        const double velocity[]{-4.5, 5.625, special ? -INFINITY : -6.75};
        for (unsigned i = 0; i < 3; ++i) {
            require(p.getLocation()[i], location[i]); require(p.getVelocity()[i], velocity[i]);
        }
        if (p.getTimeOfValidity().getIntegralSeconds().count() != -7 ||
            p.getTimeOfValidity().getFractionalFemtoseconds().count() != 123456789012345)
            throw std::runtime_error("F2 ECEF UTC");
    } else if (kind == 1) {
        const auto& p = std::get<rfmel::LLAPointing>(point);
        require(p.getLocation().getLatitude(), estimated ? -8.125 : spatial_special ? -0.0 : 0.125);
        require(p.getLocation().getLongitude(), estimated ? 9.25 : spatial_special ? INFINITY : -1.25);
        require(p.getLocation().getAltitude(), estimated ? -999.5 : spatial_special ? -INFINITY : 12345.5);
        const double velocity[]{estimated ? -21.25 : spatial_special ? NAN : 11.25,
            estimated ? 22.5 : -12.5, estimated ? -23.75 : 13.75};
        for (unsigned i = 0; i < 3; ++i) require(p.getVelocity()[i], velocity[i]);
        if (p.getTimeOfValidity().getIntegralSeconds().count() != (estimated ? INT64_MIN : 42) ||
            p.getTimeOfValidity().getFractionalFemtoseconds().count() != (estimated ? 0 : 999999999999999))
            throw std::runtime_error("F2 LLA UTC");
    } else if (kind == 2) {
        const auto& p = std::get<rfmel::PlatformRelativePointing>(point).getLocation();
        require(p.az, spatial_special ? -INFINITY : -0.75); require(p.el, spatial_special ? INFINITY : 0.25);
    } else if (kind == 3) {
        const auto& p = std::get<rfmel::FaceRelativePointing>(point).getLocation();
        require(p.az, special ? NAN : 1.5); require(p.el, special ? -0.0 : -0.5);
    } else require(std::get<rfmel::BaselineRelativePointing>(point).getLocation(), spatial_special ? -0.0 : -2.25);
}
void check_f2_request(const rfmel::JobRequest& request)
{
    const char *selected = std::getenv("AMS_MEL_TEST_F2_CASE");
    if (std::strcmp(selected, "clear") != 0) {
        unsigned kind = 1;
        if (std::strcmp(selected, "estimated-ecef") == 0) kind = 0;
        if (std::strcmp(selected, "estimated-platform") == 0) kind = 2;
        if (std::strcmp(selected, "estimated-face") == 0) kind = 3;
        if (std::strcmp(selected, "estimated-baseline") == 0) kind = 4;
        check_f2_point(request.getEstimatedStabPoint(), kind, kind == 1);
        record("rf_job_estimated_point_verified");
    }
    const std::vector<unsigned> kinds[]{{0, 2}, {1, 3, 3}, {4}};
    const auto& groups = request.getElementGroups();
    for (unsigned i = 0; i < 3; ++i) {
        auto command = std::dynamic_pointer_cast<MockRxCommand>(groups[i]);
        const auto points = command->getExpectedPointingAngles();
        if (points.size() != kinds[i].size() || command->pointing_calls != points.size())
            throw std::runtime_error("F2 pointing call count/duplicates");
        std::vector<char> operations{'m', 'd'};
        operations.insert(operations.end(), command->frequency_calls, 'f');
        operations.insert(operations.end(), command->endpoint_calls, 'e');
        operations.insert(operations.end(), points.size(), 'p');
        if (command->operations != operations) throw std::runtime_error("F2 provider setter ordering");
        for (unsigned p = 0; p < points.size(); ++p) check_f2_point(points[p], kinds[i][p]);
    }
    record("rf_job_v3_pointing_verified");
}

void check_f3_request(const rfmel::JobRequest& request)
{
    const auto& groups = request.getElementGroups();
    const bool repeated = f3_case("repeated");
    const bool tx_only = f3_case("tx-only");
    const bool rx_only = f3_case("rx-only");
    const std::vector<std::string> labels = repeated ? std::vector<std::string>{"same", "same", "same"} :
        tx_only ? std::vector<std::string>{"tx/a"} : rx_only ? std::vector<std::string>{"rx/a"} :
        std::vector<std::string>{"rx/a", "tx/a", "rx/b", "tx/b"};
    if (groups.size() != labels.size()) throw std::runtime_error("F3 global group count");
    std::vector<std::shared_ptr<rfmel::ElementGroupCommand>> rx, tx;
    for (unsigned i = 0; i < groups.size(); ++i) {
        auto command = std::dynamic_pointer_cast<MockRxCommand>(groups[i]);
        const bool transmit = repeated ? i != 1 : tx_only || (!rx_only && i % 2 == 1);
        if (!command || command->getElementGroupLabel() != labels[i] ||
            command->transmit() != transmit || command->mode_calls != 1 || command->duty_calls != 1 ||
            command->tx_power_calls != (transmit ? 1U : 0U))
            throw std::runtime_error("F3 global order/mode/exact calls");
        (transmit ? tx : rx).push_back(command);
        std::vector<char> operations{'m', 'd'};
        if (transmit) operations.push_back('t');
        operations.insert(operations.end(), command->frequency_calls, 'f');
        operations.insert(operations.end(), command->endpoint_calls, 'e');
        operations.insert(operations.end(), command->pointing_calls, 'p');
        if (command->operations != operations) throw std::runtime_error("F3 command ordering");
        const auto frequencies = command->getExpectedCenterFrequencies();
        if (transmit) {
            if (command->endpoint_calls || command->pointing_calls ||
                command->getEndpointIDs().size() != 0 || !command->getExpectedPointingAngles().empty())
                throw std::runtime_error("F3 TX receive setters");
            const bool last = !tx_only && (repeated ? i == 2 : i == 3);
            std::uint32_t power = last ? UINT32_MAX : UINT32_C(0xDEADBEEF);
            if (const char *selected = std::getenv("AMS_MEL_TEST_F3_POWER"))
                power = static_cast<std::uint32_t>(std::stoull(selected));
            if (command->getTxPower() != power || command->getDesiredDutyFactor() != (last ? 1.0 : 0.375) ||
                frequencies.size() != (last ? 1U : 2U) || command->frequency_calls != frequencies.size())
                throw std::runtime_error("F3 exact TX power/duty/ranges");
            if (last) {
                if (frequencies[0].getMinFrequency() != -1.25 || frequencies[0].getMaxFrequency() != 3.5)
                    throw std::runtime_error("F3 final TX range");
            } else if (frequencies[0].getMinFrequency() != 100000000.25 ||
                frequencies[0].getMaxFrequency() != 100000001.5 ||
                frequencies[1].getMinFrequency() != 915000000.0 || frequencies[1].getMaxFrequency() != 915000000.0)
                throw std::runtime_error("F3 ordered TX double fidelity");
        } else {
            if (command->getDesiredDutyFactor() != 0.625 || frequencies.size() != 2 ||
                command->frequency_calls != 2 || command->endpoint_calls != 2 || command->pointing_calls != 2 ||
                frequencies[0].getMinFrequency() != 1000000.25 || frequencies[0].getMaxFrequency() != 2000000.5 ||
                frequencies[1].getMinFrequency() != 987654321.125 || frequencies[1].getMaxFrequency() != 987654322.875 ||
                command->endpoint_entries != std::vector<std::pair<std::string, std::set<rfmel::EndpointID>>>{
                    {"products/β", {0, UINT64_C(0x8000000000000000), UINT64_MAX}}, {"secondary", {7, 42}}})
                throw std::runtime_error("F3 retained RX ranges/endpoints");
            const auto points = command->getExpectedPointingAngles();
            check_f2_point(points[0], 0); check_f2_point(points[1], 2);
        }
    }
    // Upstream filtering calls getMode again; exact bridge count checked above.
    const auto rx_groups = request.getRxElementGroups(), tx_groups = request.getTxElementGroups();
    if (rx_groups.size() != rx.size() || tx_groups.size() != tx.size())
        throw std::runtime_error("F3 filtered counts");
    for (unsigned i = 0; i < rx.size(); ++i)
        if (rx_groups[i] != rx[i]) throw std::runtime_error("F3 RX relative order");
    for (unsigned i = 0; i < tx.size(); ++i)
        if (tx_groups[i] != tx[i]) throw std::runtime_error("F3 TX relative order");
    check_f2_point(request.getEstimatedStabPoint(), 1, true);
    record("rf_job_v4_mixed_verified");
}

using IntervalCallback = std::function<void(rfmel::JobIntervalStatus)>;
std::mutex status_mutex;
IntervalCallback saved_status_copy;
const IntervalCallback *saved_status_reference{};
std::atomic<unsigned> status_registrations{};
struct ExtensionAttempt {
    std::uint32_t interval, event;
    std::int64_t duration;
};
std::mutex extension_mutex;
std::condition_variable extension_changed;
std::vector<ExtensionAttempt> extension_attempts;
bool extension_hold{}, extension_callback_returned{};
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_extension_count(void)
{
    std::lock_guard lock{extension_mutex};
    return static_cast<unsigned>(extension_attempts.size());
}
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_extension_at(
    unsigned index, std::uint32_t *interval, std::uint32_t *event, std::int64_t *duration)
{
    std::lock_guard lock{extension_mutex};
    if (index >= extension_attempts.size() || !interval || !event || !duration) return 0;
    const auto& value = extension_attempts[index];
    *interval = value.interval; *event = value.event; *duration = value.duration;
    return 1;
}
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_extension_hold(unsigned hold)
{
    std::lock_guard lock{extension_mutex};
    extension_hold = hold != 0;
    extension_callback_returned = false;
    extension_changed.notify_all();
    return 1;
}
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_extension_wait(void)
{
    std::unique_lock lock{extension_mutex};
    return extension_changed.wait_for(lock, std::chrono::seconds{3},
        [] { return extension_callback_returned; }) ? 1U : 0U;
}
rfmel::JobIntervalStatus status_payload(unsigned completion, unsigned trigger, unsigned kind, unsigned id)
{
    rfmel::JobIntervalStatus payload;
    payload.setJobIntervalID(id);
    payload.setJobIntervalCompletionStatus(static_cast<rfmel::JobIntervalCompletionStatus>(completion));
    if (kind == 1) return payload;
    const std::uint32_t ids[]{UINT32_MAX, 0, 17};
    for (unsigned i = 0; i < (kind == 2 ? 4U : 3U); ++i) {
        rfmel::JobEventLogInfo value;
        value.setJobEventLogTrigger(static_cast<rfmel::JobEventLogTriggerType>(i == 0 ? trigger : i));
        if (kind == 4) {
            /* The duration constructor retains negative fractional counts.
             * Exercise that published representation without private layout access. */
            value.setJobEventLogTime(ams::util::math::UTCTime{Femtoseconds{-111 - static_cast<int>(i)}});
        } else value.setJobEventLogTime({std::chrono::seconds{-123 - static_cast<int>(i)},
                                        Femtoseconds{111 + static_cast<int>(i)}});
        payload.addJobEventLog(i < 3 ? ids[i] : 18U, value);
    }
    std::vector<std::uint8_t> bytes(kind == 3 ? 38 : 37);
    for (std::size_t i = 0; i < bytes.size(); ++i) bytes[i] = static_cast<std::uint8_t>(i);
    bytes[0] = 0; bytes[1] = 0x80; bytes[2] = 0xff;
    payload.setActivityId(bytes);
    return payload;
}
class MockJobDetail final : public rfmel::JobDetail {
public:
    explicit MockJobDetail(bool throws, std::string scenario = {})
        : throws_{throws}, scenario_{std::move(scenario)} {}
    ~MockJobDetail() override { record("rf_job_destroyed"); }
    ams::util::math::UTCTime actualStartTime() const override
    {
        job_get_calls.fetch_add(1U);
        if (throws_) throw std::runtime_error("mock Job getter exception");
        return {std::chrono::seconds{-123456789}, Femtoseconds{999999999999999}};
    }
    const std::function<void(rfmel::JobIntervalStatus)>& getJobIntervalStatusCallback() const override
    { forbidden("Job::getJobIntervalStatusCallback"); }
    Femtoseconds totalJobDuration() const override { return Femtoseconds{7654321098765LL}; }
    rfmel::VirtualApertureInstanceID getVAInstanceID() const override { return 42; }
    rfmel::VirtualApertureDefinitionID getVADefinitionID() const override { return 0xABCDEF01U; }
    uint32_t getJobDetailsID() const override { return 0x10203040U; }
    std::future<rfmel::JobStatus> finalize() override
    {
        job_finalize_calls.fetch_add(1U);
        record("rf_job_finalize");
        if (scenario_ == "c2:finalize-throw") throw std::runtime_error("mock finalize exception");
        if (scenario_ == "c2:finalize-unknown-throw") throw 17;
        if (scenario_ == "c2:finalize-invalid") return {};
        auto gate = std::make_shared<std::promise<rfmel::JobStatus>>();
        auto future = gate->get_future();
        if (scenario_ == "c2:finalize-delayed" || scenario_ == "c2:finalize-cancel" ||
            scenario_ == "c2:finalize-abandon" || scenario_ == "c2:finalize-shutdown-throw" ||
            scenario_ == "c2:extension-feedback" || scenario_ == "c2:extension-reference") {
            std::lock_guard lock{finalize_gate_mutex};
            finalize_pending.push_back(std::move(gate));
        } else if (scenario_ == "c2:finalize-future-throw")
            gate->set_exception(std::make_exception_ptr(std::runtime_error("mock finalize future exception")));
        else if (scenario_ == "c2:finalize-future-unknown")
            gate->set_exception(std::make_exception_ptr(17));
        else if (scenario_ == "c2:finalize-unknown")
            gate->set_value(static_cast<rfmel::JobStatus>(77));
        else if (scenario_ == "c2:finalize-none") gate->set_value(rfmel::JobStatus::None);
        else if (scenario_ == "c2:finalize-progress") gate->set_value(rfmel::JobStatus::InProgress);
        else if (scenario_ == "c2:finalize-invalid-id") gate->set_value(rfmel::JobStatus::FailedInvalidID);
        else if (scenario_ == "c2:finalize-interrupted") gate->set_value(rfmel::JobStatus::FailedInterrupted);
        else if (scenario_ == "c2:finalize-invalid-state") gate->set_value(rfmel::JobStatus::FailedInvalidState);
        else gate->set_value(rfmel::JobStatus::Complete);
        return future;
    }
    void interval_failure(const char *operation)
    {
        // Task-owned injection permits explicit recovery on the SAME Job.
        if (std::strcmp(operation, "add") == 0) {
            const char *failure = std::getenv("AMS_MEL_TEST_F4_ADD_FAILURE");
            if (failure && std::strcmp(failure, "std") == 0) throw std::runtime_error("F4 Add exception");
            if (failure && std::strcmp(failure, "unknown") == 0) throw 42;
            if (failure && std::strcmp(failure, "alloc") == 0) throw std::bad_alloc{};
        }
        const auto prefix = std::string{"c2:"} + operation;
        if (scenario_ == prefix + "-throw") throw std::runtime_error(std::string(900, 'x') + " µ end");
        if (scenario_ == prefix + "-unknown") throw 42;
        if (scenario_ == prefix + "-alloc") throw std::bad_alloc{};
    }
    void flush() override
    { ++job_flush_calls; record("rf_job_flush"); interval_failure("flush"); }
    void registerJobIntervalStatusCallback(const IntervalCallback& callback) override
    {
        ++status_registrations;
        record("rf_job_register_status");
        {
            std::lock_guard lock{status_mutex};
            saved_status_reference = scenario_ == "c2:status-reference" ? &callback : nullptr;
            saved_status_copy = saved_status_reference ? IntervalCallback{} : callback;
            extension_reference_ = scenario_ == "c2:extension-reference" ? &callback : nullptr;
            extension_callback_ = extension_reference_ ? IntervalCallback{} : callback;
        }
        if (scenario_ == "c2:status-sync" || scenario_ == "c2:status-throw")
            callback(status_payload(2, 7, 0, 0xfedcba98U));
        if (scenario_ == "c2:status-throw") throw std::runtime_error("mock status registration stored then threw");
    }
    void addJobIntervals(const std::vector<rfmel::JobInterval>& intervals) override
    {
        ++job_add_calls; record("rf_job_add_intervals");
        { std::lock_guard lock{interval_mutex}; latest_intervals = intervals; }
        if (scenario_ == "c2:extension-feedback" || scenario_ == "c2:extension-reference") {
            if (intervals.size() != 1 || intervals[0].getIntervalID() != 0xfedcba98U ||
                intervals[0].getJobIntervalStatusEnable() != rfmel::JobIntervalStatusEnable::Always ||
                intervals[0].getSequence().getRxEvents().size() != 1)
                throw std::runtime_error("mock extension interval fixture mismatch");
            const auto& rx = intervals[0].getSequence().getRxEvents()[0];
            if (rx.getEventID() != 0x80000001U || rx.getMaxExtensionDuration().count() != 500000000 ||
                rx.getDuration().count() != 1000000000)
                throw std::runtime_error("mock extension allowance/event fixture mismatch");
        }
        interval_failure("add");
    }
    void cancelRemainingJobIntervals() override
    { ++job_remaining_calls; record("rf_job_cancel_remaining"); interval_failure("remaining"); }
    rfmel::CancelStatus cancelJob() override
    {
        job_cancel_calls.fetch_add(1U);
        record("rf_job_cancel");
        if (scenario_ == "c2:cancel-throw") throw std::runtime_error("mock cancel exception");
        if (scenario_ == "c2:cancel-unknown-throw") throw 17;
        if (scenario_ == "c2:cancel-unknown")
            return rfmel::CancelStatus{static_cast<rfmel::CancelError>(77)};
        if (scenario_ == "c2:finalize-cancel" || scenario_ == "c2:finalize-shutdown-throw" ||
            scenario_ == "c2:extension-feedback" || scenario_ == "c2:extension-reference") {
            std::shared_ptr<std::promise<rfmel::JobStatus>> gate;
            {
                std::lock_guard lock{finalize_gate_mutex};
                if (!finalize_pending.empty()) {
                    gate = std::move(finalize_pending.back());
                    finalize_pending.pop_back();
                }
            }
            if (gate) gate->set_value(rfmel::JobStatus::Complete);
        }
        if (scenario_ == "c2:cancel-false") return rfmel::CancelStatus{rfmel::CancelError::None};
        return {};
    }
    void extendJobEvent(uint32_t interval, rfmel::JobEventID event, Femtoseconds duration) override
    {
        {
            std::lock_guard lock{extension_mutex};
            extension_attempts.push_back({interval, event, duration.count()});
        }
        record("rf_job_extend_event");
        if (scenario_ == "c2:extend-standard") throw std::runtime_error("mock extension attempted then threw");
        if (scenario_ == "c2:extend-throw") {
            std::string message;
            for (unsigned i = 0; i < 600; ++i) message += "µ";
            throw std::runtime_error(message + " end");
        }
        interval_failure("extend");
        if (scenario_ != "c2:extension-feedback" && scenario_ != "c2:extension-reference") return;
        IntervalCallback copy;
        const IntervalCallback *reference;
        {
            std::lock_guard lock{status_mutex};
            copy = extension_callback_; reference = extension_reference_;
        }
        const auto& target = reference ? *reference : copy;
        if (!target) return; // Normal command return does not require a callback.
        rfmel::JobIntervalStatus payload;
        payload.setJobIntervalID(interval);
        payload.setJobIntervalCompletionStatus(rfmel::JobIntervalCompletionStatus::Started);
        rfmel::JobEventLogInfo log;
        log.setJobEventLogTrigger(rfmel::JobEventLogTriggerType::eventExtended);
        ++extension_notifications_;
        log.setJobEventLogTime({std::chrono::seconds{1234567890 + extension_notifications_},
                               Femtoseconds{987654321000 + extension_notifications_}});
        payload.addJobEventLog(event, log);
        target(payload); // Provider behavior, outside all mock bookkeeping locks.
        std::unique_lock lock{extension_mutex};
        extension_callback_returned = true;
        extension_changed.notify_all();
        extension_changed.wait(lock, [] { return !extension_hold; });
    }
    std::vector<rfmel::StreamID> getRxStreamIDs(size_t group) const override
    { if (group != 0) forbidden("Job::getRxStreamIDs(nonzero)"); return {0, 3, UINT32_MAX}; }
    uint32_t getJobRequestId() const override { return 0xFEDCBA98U; }
    Femtoseconds getLookAheadTime() const override { return Femtoseconds{-12345}; }
private:
    bool throws_;
    std::string scenario_;
    IntervalCallback extension_callback_;
    const IntervalCallback *extension_reference_{};
    std::int64_t extension_notifications_{};
};

using VaCallback = std::function<void(rfmel::BaseVirtualAperture&)>;
struct MockVaRegistration {
    std::mutex status_mutex;
    rfmel::BaseVirtualAperture *live{};
    std::map<std::size_t, VaCallback> callbacks;
    VaCallback saved;
    const VaCallback *reference{};
    std::size_t returned{}, removed{};
    unsigned registrations{}, removals{}, other_invocations{};
    std::atomic<unsigned> invocations{};
    rfmel::VirtualApertureStatus status{rfmel::VirtualApertureStatus::Operational};
};
std::mutex va_registration_mutex;
std::atomic<int> va_remove_notify{-1}, va_remove_release{-1};
std::atomic<bool> va_remove_hold{};
std::vector<std::shared_ptr<MockVaRegistration>> va_registrations;
std::shared_ptr<MockVaRegistration> va_registration(unsigned index)
{
    std::lock_guard lock{va_registration_mutex};
    return index < va_registrations.size() ? va_registrations[index] : nullptr;
}
class MockVirtualAperture final : public rfmel::VirtualAperture {
public:
    explicit MockVirtualAperture(bool fail_getter, std::string scenario = {})
        : fail_getter_{fail_getter}, scenario_{std::move(scenario)}
    {
        if (scenario_.starts_with("c2:va-notify-")) {
            notifications_ = std::make_shared<MockVaRegistration>();
            notifications_->live = this;
            std::lock_guard lock{va_registration_mutex};
            va_registrations.push_back(notifications_);
        }
    }
    ~MockVirtualAperture() override
    {
        if (notifications_) notifications_->live = nullptr;
        record(scenario_ == "late-argument" ? "rf_va_argument_destroyed" : "rf_va_destroyed");
    }
    rfmel::VirtualApertureDefinitionID getID() const override
    { query(0); return 0x87654321U; }
    std::size_t addStatusCallback(const VaCallback& callback) override
    {
        if (!notifications_) forbidden("VA::addStatusCallback");
        auto& n = *notifications_;
        ++n.registrations;
        record("rf_va_callback_added");
        n.returned = scenario_.find("zero") != std::string::npos ? 0 :
            scenario_.find("max") != std::string::npos ? SIZE_MAX : 0x12345678U;
        // A separate provider-owned registration must survive bridge removal.
        n.callbacks.emplace(77, [state = notifications_.get()](rfmel::BaseVirtualAperture&) {
            ++state->other_invocations;
        });
        if (scenario_.find("reference") != std::string::npos) n.reference = &callback;
        else { n.saved = callback; n.callbacks.emplace(n.returned, callback); }
        if (scenario_.find("sync") != std::string::npos) {
            std::lock_guard lock{n.status_mutex};
            ++n.invocations;
            callback(*this); // Getter reentrancy would deadlock on this mutex.
        }
        if (scenario_.find("stored-throw") != std::string::npos) throw std::runtime_error("mock stored VA callback registration exception");
        return n.returned;
    }
    void removeStatusCallback(std::size_t key) override
    {
        if (!notifications_) forbidden("VA::removeStatusCallback");
        auto& n = *notifications_;
        ++n.removals; n.removed = key;
        record("rf_va_callback_removed");
        if (va_remove_hold.exchange(false)) {
            char byte = 'h';
            if (write(va_remove_notify.load(), &byte, 1) != 1 ||
                read(va_remove_release.load(), &byte, 1) != 1)
                throw std::runtime_error("mock removal gate failed");
        }
        if (key != n.returned) throw std::runtime_error("wrong VA callback key");
        if (scenario_.find("remove-callback") != std::string::npos) {
            std::lock_guard lock{n.status_mutex};
            ++n.invocations;
            (n.reference ? *n.reference : n.saved)(*this);
        }
        const char *failure = std::getenv("AMS_MEL_TEST_VA_REMOVE_EXCEPTION");
        if (failure) {
            if (std::strcmp(failure, "allocation") == 0) throw std::bad_alloc{};
            if (std::strcmp(failure, "unknown") == 0) throw 19;
            if (std::strcmp(failure, "long") == 0) throw std::runtime_error(std::string(800, 'R'));
            throw std::runtime_error("mock VA removal exception");
        }
        n.callbacks.erase(key); // Only this exact registration, never clear().
    }
    rfmel::VirtualApertureStatus getStatus() const override
    {
        query(1);
        if (notifications_) {
            std::lock_guard lock{notifications_->status_mutex};
            return notifications_->status;
        }
        if (std::getenv("AMS_MEL_TEST_VA_UNKNOWN_STATUS")) return static_cast<rfmel::VirtualApertureStatus>(99);
        return static_cast<rfmel::VirtualApertureStatus>((status_sequence_++) % 4);
    }
    rfmel::VirtualApertureStatus getInstanceStatus(rfmel::VirtualApertureInstanceID id) const override
    {
        query(2, id);
        if (std::getenv("AMS_MEL_TEST_VA_UNKNOWN_STATUS")) return static_cast<rfmel::VirtualApertureStatus>(99);
        return rfmel::VirtualApertureStatus::Failed; // Deliberately differs from report.
    }
    std::vector<rfmel::VirtualApertureInstanceID> getAllInstances() const override
    {
        query(3);
        if (scenario_ == "c2:va-query-changing" && all_sequence_++ > 0) return {2, 42};
        return {UINT32_MAX, 7, 0, 7};
    }
    std::vector<rfmel::VirtualApertureInstanceID> getInstances(rfmel::FaceID face) const override
    { query(4, face); return face == 0xFEDCBA98U ? std::vector<std::uint32_t>{42, 2, 42} : std::vector<std::uint32_t>{}; }
    rfmel::VirtualApertureInstanceStatusReport getInstanceStatusReport(rfmel::VirtualApertureInstanceID id) const override
    {
        query(5, id);
        rfmel::VirtualApertureInstanceStatusReport report;
        report.setVAInstanceID(42);
        report.setStatus(scenario_ == "c2:va-query-changing" && report_sequence_++ > 0 ?
            rfmel::VirtualApertureStatus::Operational : rfmel::VirtualApertureStatus::Degraded);
        if (notifications_) {
            std::lock_guard lock{notifications_->status_mutex};
            report.setStatus(notifications_->status);
        }
        using S = rfmel::VirtualApertureStatus;
        std::map<rfmel::LocalFunctionTypeID, std::vector<S>> functions;
        functions.emplace(UINT32_MAX, std::vector<S>{S::Operational, S::Operational, S::Failed});
        functions.emplace(0, std::vector<S>{S::Failed, S::None, S::Degraded, S::Operational});
        functions.emplace(0x80000001U, std::vector<S>{});
        if (std::getenv("AMS_MEL_TEST_VA_UNKNOWN_STATUS")) report.setStatus(static_cast<S>(99));
        if (std::getenv("AMS_MEL_TEST_VA_BAD_REPORT")) functions[UINT32_MAX].push_back(static_cast<S>(99));
        report.setLFStatus(functions);
        return report;
    }
    std::set<rfmel::VirtualApertureInstanceID> getVAInstanceIDs() const override
    {
        va_get_calls.fetch_add(1U);
        record("rf_va_get_ids");
        if (fail_getter_) throw std::runtime_error("mock VA getter exception");
        return {9, 0, 3};
    }
    mel::RequestFor<rfmel::JobDetail> requestJob(rfmel::JobRequest& request) override
    {
        f3_command_index_ = 0;
        record("rf_job_requested");
        if (scenario_ == "c2:job-submit-throw") throw std::runtime_error("mock Job submit exception");
        if (scenario_ == "c2:f1") {
            if (f1_case("submit-std")) throw std::runtime_error("F1 requestJob exception");
            if (f1_case("submit-unknown")) throw 17;
            if (f1_case("submit-alloc")) throw std::bad_alloc{};
            if (f3_enabled()) check_f3_request(request);
            else {
                check_f1_request(request);
                if (f2_enabled()) check_f2_request(request);
            }
            check_f1_common(request);
        } else {
        check_job_defaults(request, true);
        const auto& groups = request.getElementGroups();
        if (groups.size() != 1 || groups[0]->getMode() != rfmel::Mode::RX ||
            groups[0]->getElementGroupLabel() != "rx/µ-main" ||
            groups[0]->getDesiredDutyFactor() != 0.625 ||
            request.getRequestId() != 0xFEDCBA98U || request.getPriority() != 0x80000001U ||
            request.getPrecedenceWithinPriority() != 0x7FFFFFFEU ||
            !request.getIsInterruptable() ||
            request.getInstanceSelection() != std::vector<uint32_t>{0, 42, UINT32_MAX} ||
            request.getTxPowerModeIDs() != std::set<rfmel::TxPowerModeID>{0} ||
            request.getCapabilityId() != std::vector<uint8_t>{0} ||
            request.getActivityId() != std::vector<uint8_t>{0} ||
            request.getDuration().count() != 0 || request.getLookAheadTime().count() != 0 ||
            request.getNumJIBs() != 0 || request.getSendNextJIBatchCallback() ||
            request.getRequestRejectedCallback())
            throw std::runtime_error("Job request fields mismatched");
        const auto frequencies = groups[0]->getExpectedCenterFrequencies();
        if (frequencies.size() != 2 ||
            frequencies[0].getMinFrequency() != 1000000.25 ||
            frequencies[0].getMaxFrequency() != 2000000.5 ||
            frequencies[1].getMinFrequency() != 987654321.125 ||
            frequencies[1].getMaxFrequency() != 987654322.875)
            throw std::runtime_error("Job frequencies mismatched");
        const auto pipes = groups[0]->getEndpointIDs();
        auto it = pipes.begin();
        if (pipes.size() != 1 || it->first != "products/β" ||
            it->second != std::set<rfmel::EndpointID>{0, UINT64_C(0x8000000000000000), UINT64_MAX})
            throw std::runtime_error("Job endpoint association mismatched");
        }
        if (scenario_ == "c2:job-invalid-future" || f1_case("invalid-future")) return {};
        auto gate = std::make_shared<std::promise<mel::ErrorOr<std::shared_ptr<rfmel::JobDetail>>>>();
        auto future = gate->get_future();
        if (scenario_ == "c2:job-delayed" || scenario_ == "c2:job-shutdown-throw" || f1_case("delayed")) {
            std::lock_guard lock{job_gate_mutex};
            job_pending.push_back(std::move(gate));
        } else if (scenario_ == "c2:job-future-throw" || f1_case("future-std"))
            gate->set_exception(std::make_exception_ptr(std::runtime_error("mock Job future exception")));
        else if (scenario_ == "c2:job-future-unknown" || f1_case("future-unknown"))
            gate->set_exception(std::make_exception_ptr(17));
        else if (f1_case("future-alloc"))
            gate->set_exception(std::make_exception_ptr(std::bad_alloc{}));
        else if (scenario_ == "c2:job-failure" || scenario_ == "c2:job-long-failure" ||
                 scenario_ == "c2:job-unknown-error" || f1_case("rejected"))
            gate->set_value(mel::ErrorOr<std::shared_ptr<rfmel::JobDetail>>{
                mel::Error{scenario_ == "c2:job-unknown-error" ? static_cast<mel::ErrorCode>(99) :
                    mel::ErrorCode::InvalidParameters, scenario_ == "c2:job-long-failure" ?
                    std::string(800, 'X') + "µ end" : "mock Job rejected"}});
        else gate->set_value(mel::ErrorOr<std::shared_ptr<rfmel::JobDetail>>{
            scenario_ == "c2:job-null" || f1_case("null-job") ? std::shared_ptr<rfmel::JobDetail>{} :
            std::make_shared<MockJobDetail>(scenario_ == "c2:job-getter-throw", scenario_)});
        return future;
    }
    rfmel::ElementGroupDescriptorLookupMap getElementGroups() const override
    {
        if (!scenario_.starts_with("c2:element-") && !scenario_.starts_with("c2:va-notify-")) forbidden("VA::getElementGroups");
        element_get(0);
        rfmel::ElementGroupDescriptorLookupMap result;
        if (element_case("empty")) return result;
        const unsigned generation = element_generation.load();
        auto descriptor = std::make_shared<MockElementDescriptor>(0, generation);
        result["µ-map"] = element_case("alias") ? descriptor : std::make_shared<MockElementDescriptor>(2, generation);
        result["z-map"] = std::make_shared<MockElementDescriptor>(1, generation);
        result[element_string(element_case("long") ? std::string(110, 'A') : "", "outer-key")] =
            element_case("null-descriptor") ? nullptr : descriptor;
        return result;
    }
    std::vector<rfmel::ElementGroupLabel> getElementGroupLabels() const override
    { record("rf_va_get_labels"); return {"group/β", "", "0"}; }
    rfmel::ElementGroupConnections getDataPipes() override
    {
        std::unique_lock<std::mutex> status_lock;
        if (notifications_) status_lock = std::unique_lock{notifications_->status_mutex};
        connection_call(0);
        rfmel::ElementGroupConnections result;
        if (connection_case("empty")) return result;
        const unsigned generation = connection_generation.load();
        auto pipe = connection_case("persistent") ? persistent_pipe_ : nullptr;
        if (!pipe) {
            pipe = std::make_shared<MockConnectionPipe>(false, generation);
            if (connection_case("persistent")) persistent_pipe_ = pipe;
        }
        if (connection_case("empty-groups")) {
            result["µ-group"] = {}; result[""] = {}; result["rx/main"] = {};
            return result;
        }
        // Noncanonical insertion. Aliases preserve both occurrences, no identity API.
        result["µ-group"] = {};
        result[connection_string(generation ? "later/group" : "", "outer")] = {
            {connection_string(generation ? "later/pipe" : connection_case("long") ? std::string(90, 'K') : "a", "inner"),
                connection_case("null") ? nullptr : pipe},
            {"default", std::make_shared<MockConnectionPipe>(true, generation)}};
        result["rx/main"] = {{"default", pipe}, {"z", std::make_shared<MockConnectionPipe>(true, generation)}};
        return result;
    }
    std::shared_ptr<rfmel::ElementGroupCommand> createElementGroupCommand(
        std::shared_ptr<rfmel::ElementGroupDescriptor>) override
    { forbidden("VA::createElementGroupCommand(descriptor)"); }
    std::shared_ptr<rfmel::ElementGroupCommand> createElementGroupCommand(rfmel::ElementGroupLabel label) override
    {
        record("rf_job_command_created");
        unsigned f1 = 0;
        if (f3_enabled()) {
            f1 = f3_case("repeated") ? ++f3_command_index_ :
                label == "rx/a" ? 1U : label == "tx/a" ? (f3_case("tx-only") ? 1U : 2U) :
                label == "rx/b" ? 3U : 4U;
            f3_throw(f1, "create");
            if (f3_failure(f1, "null")) return {};
            bool tx = label.starts_with("tx/") || label.empty();
            if (f3_case("repeated")) tx = f1 != 2;
            return std::make_shared<MockRxCommand>(std::move(label), tx, false, f1);
        }
        if (scenario_ == "c2:f1") {
            f1 = label == "rx/α" ? 1U : label.empty() ? 2U : 3U;
            if (f1_failure(f1, "create-std")) throw std::runtime_error("F1 create exception");
            if (f1_failure(f1, "create-unknown")) throw 17;
            if (f1_failure(f1, "create-alloc")) throw std::bad_alloc{};
            if (f1_failure(f1, "null")) return {};
        }
        if (scenario_ == "c2:job-command-throw") throw std::runtime_error("mock Job command exception");
        if (scenario_ == "c2:job-command-null") return {};
        return std::make_shared<MockRxCommand>(std::move(label), scenario_ == "c2:job-command-tx",
                                               scenario_ == "c2:job-setter-throw", f1);
    }
    bool isCachedWaveformSupported() const override
    { lf_query(0); return va_lf_generation.load() == 0; }
    std::shared_ptr<rfmel::Weights> getStaticWeights(const std::string&) const override
    { forbidden("VA::getStaticWeights"); }
    bool dynamicWeightsSupported() const override
    { lf_query(1); return va_lf_generation.load() != 0; }
    std::shared_ptr<rfmel::Weights> createWeights(const std::string&, rfmel::WeightType) override
    { forbidden("VA::createWeights"); }
    bool isSingleGroup() const override { record("rf_va_is_single"); return true; }
    double getTxRadiatedPower(std::size_t group, rfmel::TxPowerModeID mode, double attenuation,
        rfmel::WeightType weight, double frequency, rfmel::AnglePair uv,
        rfmel::VirtualApertureInstanceID instance) const override
    { return tx_result(0, {group, weight, mode, instance, attenuation, frequency, uv.first, uv.second}); }
    double getTxPeakRadiatedPower(std::size_t group, rfmel::TxPowerModeID mode, double attenuation,
        double frequency, rfmel::VirtualApertureInstanceID instance) const override
    { return tx_result(1, {group, 0, mode, instance, attenuation, frequency, 0, 0}); }
    double getTxApertureGain(std::size_t group, rfmel::TxPowerModeID mode, rfmel::WeightType weight,
        double frequency, rfmel::AnglePair uv, rfmel::VirtualApertureInstanceID instance) const override
    { return tx_result(2, {group, weight, mode, instance, 0, frequency, uv.first, uv.second}); }
    double getMaxTxAttenuation(std::size_t group, rfmel::TxPowerModeID mode,
        rfmel::VirtualApertureInstanceID instance) const override
    { return tx_result(3, {group, 0, mode, instance, 0, 0, 0, 0}); }
    std::map<rfmel::LocalFunctionTypeID, std::size_t> getLocalFunctions() const override
    {
        lf_query(2);
        if (va_lf_generation.load() == 2) return {};
        if (va_lf_generation.load() == 1) return {{42, 4}};
        if (va_lf_generation.load() == 3) return {{7, SIZE_MAX}};
        return {{UINT32_MAX, 0}, {7, 3}, {0x80000001U, 1}, {0, 2}};
    }
    std::vector<rfmel::VirtualApertureStatus> getLocalFunctionStatus(
        rfmel::VirtualApertureInstanceID instance, rfmel::LocalFunctionTypeID type) const override
    {
        va_lf_instance.store(instance); va_lf_type.store(type);
        lf_query(3);
        using S = rfmel::VirtualApertureStatus;
        if (std::getenv("AMS_MEL_TEST_LF_UNKNOWN_STATUS"))
            return {S::Operational, S::None, static_cast<S>(99), S::Failed};
        if (va_lf_generation.load() == 2) return {};
        if (va_lf_generation.load() == 1) return {S::Degraded, S::None, S::Degraded};
        return {S::Failed, S::None, S::Operational, S::Degraded, S::Failed};
    }
private:
    void lf_query(unsigned method) const
    {
        ++va_lf_calls[method];
        std::unique_lock<std::mutex> status_lock;
        if (notifications_) status_lock = std::unique_lock{notifications_->status_mutex};
        const char *failure = std::getenv("AMS_MEL_TEST_LF_EXCEPTION");
        if (!failure) return;
        if (std::strcmp(failure, "allocation") == 0) throw std::bad_alloc{};
        if (std::strcmp(failure, "unknown") == 0) throw 23;
        throw std::runtime_error("mock LF live query exception");
    }
    void query(unsigned method, std::uint32_t input = 0) const
    {
        va_query_calls[method].fetch_add(1U);
        va_query_inputs[method].store(input);
        // All E1 getters would block reentrantly under notification emission.
        std::unique_lock<std::mutex> status_lock;
        if (notifications_) status_lock = std::unique_lock{notifications_->status_mutex};
        const char *failure = std::getenv("AMS_MEL_TEST_VA_QUERY_EXCEPTION");
        if (!failure) return;
        if (std::strcmp(failure, "allocation") == 0) throw std::bad_alloc{};
        if (std::strcmp(failure, "unknown") == 0) throw 17;
        if (std::strcmp(failure, "standard") == 0) throw std::runtime_error("mock VA live query exception");
        if (std::strcmp(failure, "long") == 0) throw std::runtime_error(std::string(800, 'Q'));
    }
    mutable unsigned status_sequence_{}, all_sequence_{}, report_sequence_{};
    unsigned f3_command_index_{};
    bool fail_getter_{};
    std::string scenario_;
    std::shared_ptr<MockVaRegistration> notifications_;
    std::shared_ptr<MockConnectionPipe> persistent_pipe_;
};

class MockC2MEL final : public rfmel::C2MEL {
public:
    explicit MockC2MEL(std::string configuration) : configuration_{std::move(configuration)}
    {
        std::lock_guard lock{job_cleanup_mutex};
        c2_owner_observations.entries.emplace_back();
        owner_ = c2_owner_observations.entries.size();
    }
    ~MockC2MEL() override
    {
        record("rf_c2_destroyed");
        std::lock_guard lock{job_cleanup_mutex};
        ++job_cleanup_destructions;
        ++c2_owner_observations.entries[owner_ - 1].destructions;
        job_cleanup_changed.notify_all();
    }
    mel::RequestFor<rfmel::VirtualAperture> requestVirtualAperture(
        rfmel::VirtualApertureDefinitionID id, rfmel::Priority priority,
        const std::vector<std::string>& local, const std::string& file,
        const std::vector<mel::UCI_ID>& capabilities) override
    {
        record("rf_va_requested");
        if (id != 0xFEDCBA98U || priority != 0x80000001U ||
            local != std::vector<std::string>{"alpha", "µ-local", ""} ||
            file != "definition/β.json" || capabilities.size() != 3U)
            throw std::runtime_error("VA input mismatch");
        std::array<std::uint8_t, mel::UUID_SIZE> first_expected{};
        std::array<std::uint8_t, mel::UUID_SIZE> second_expected{};
        std::array<std::uint8_t, mel::UUID_SIZE> third_expected{};
        first_expected[1] = 0x80U;
        first_expected[2] = 0xffU;
        second_expected[0] = 0xffU;
        third_expected[15] = 0x80U;
        if (capabilities[0].getUUID() != first_expected ||
            capabilities[1].getUUID() != second_expected ||
            capabilities[2].getUUID() != third_expected ||
            capabilities[0].getDescriptiveLabel() != "first" ||
            capabilities[1].getDescriptiveLabel() != "" ||
            capabilities[2].getDescriptiveLabel() != "µ-third")
            throw std::runtime_error("VA capability mismatch");
        if (configuration_ == "c2:va-invalid-future") return {};
        if (configuration_ == "c2:va-delayed") {
            auto gate = std::make_shared<std::promise<mel::ErrorOr<std::shared_ptr<rfmel::VirtualAperture>>>>();
            auto future = gate->get_future();
            std::lock_guard lock{va_gate_mutex};
            va_pending.push_back(std::move(gate));
            return future;
        }
        if (configuration_ == "c2:va-submit-throw") throw std::runtime_error("mock VA submit exception");
        std::promise<mel::ErrorOr<std::shared_ptr<rfmel::VirtualAperture>>> promise;
        auto future = promise.get_future();
        if (configuration_ == "c2:va-failure" || configuration_ == "c2:va-long-failure" ||
            configuration_ == "c2:va-unknown-error")
            promise.set_value(mel::ErrorOr<std::shared_ptr<rfmel::VirtualAperture>>{
                mel::Error{configuration_ == "c2:va-unknown-error" ?
                    static_cast<mel::ErrorCode>(99) : mel::ErrorCode::InvalidParameters,
                    configuration_ == "c2:va-long-failure" ?
                    std::string(800, 'X') + "µ end" : "mock VA rejected"}});
        else if (configuration_ == "c2:va-null")
            promise.set_value(mel::ErrorOr<std::shared_ptr<rfmel::VirtualAperture>>{
                std::shared_ptr<rfmel::VirtualAperture>{}});
        else if (configuration_ == "c2:va-future-throw")
            promise.set_exception(std::make_exception_ptr(std::runtime_error("mock VA future exception")));
        else if (configuration_ == "c2:va-future-unknown")
            promise.set_exception(std::make_exception_ptr(17));
        else
            promise.set_value(mel::ErrorOr<std::shared_ptr<rfmel::VirtualAperture>>{
                std::make_shared<MockVirtualAperture>(configuration_ == "c2:va-getter-throw", configuration_)});
        return future;
    }
    mel::RequestFor<rfmel::CachedWaveform> requestCachedWaveform(
        rfmel::Priority, const std::vector<std::complex<double>>&, rfmel::Frequency) override
    { forbidden("C2MEL::requestCachedWaveform"); }
    mel::RequestFor<rfmel::WaveformTxEndpoint> createWaveformTxEndpoint(
        rfmel::JobDataFormat, std::size_t, char *) override
    { forbidden("C2MEL::createWaveformTxEndpoint"); }
    mel::RequestFor<rfmel::ExternalEndpoint> registerExternalTxEndpoint(
        rfmel::JobDataFormat, const rfmel::RDMAExternalEndpointParams&) override
    { forbidden("C2MEL::registerExternalTxEndpoint"); }
    const rfmel::RFMFAInfo& getRFMFAInfo() const override
    { forbidden("C2MEL::getRFMFAInfo"); }
    mel::VersionInfo getVersionInfo() const override
    { return owner_version(configuration_, "C2", version_calls_); }
    void shutdown() override
    {
        c2_shutdown_calls.fetch_add(1U);
        record("rf_c2_shutdown");
        {
            std::lock_guard lock{job_cleanup_mutex};
            ++job_cleanup_shutdowns;
            ++c2_owner_observations.entries[owner_ - 1].shutdowns;
        }
        job_cleanup_changed.notify_all();
        if (configuration_ == "c2:shutdown-throw" || configuration_ == "c2:va-shutdown-throw" ||
            configuration_ == "c2:job-shutdown-throw" ||
            configuration_ == "c2:finalize-shutdown-throw" ||
            configuration_ == "c2:va-notify-shutdown-throw")
            throw std::runtime_error("mock C2 shutdown exception");
    }
private:
    mutable unsigned version_calls_{};
    std::string configuration_;
    std::size_t owner_{};
};

} // namespace

/* The one production RF symbol: C linkage, C++ signature (rfmel::fnDataMEL).
 * That shape IS the pinned provider contract, so Clang's
 * -Wreturn-type-c-linkage is inherent to it. Pinned RF MEL publishes only the
 * fnDataMEL pointer type, not a createDataMEL declaration, so this scoped
 * pragma mirrors exactly how pinned upstream IR MEL declares its own
 * C-linkage factories (CommonIR_MEL.h getAPI_Manager, Control.h getControl).
 * It covers this one declaration only. */
#if defined(__clang__)
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wreturn-type-c-linkage"
#endif
extern "C" __attribute__((visibility("default")))
std::shared_ptr<ams::iface::rfmel::DataMEL> createDataMEL(std::string_view configuration);
#if defined(__clang__)
#pragma clang diagnostic pop
#endif

std::shared_ptr<ams::iface::rfmel::DataMEL> createDataMEL(std::string_view configuration)
{
    record("rf_factory_called");
    if (configuration == "factory-null") return {};
    if (configuration == "factory-throw") throw FactoryFailure{};
    if (configuration == "factory-throw-unknown") throw 5;
    if (configuration == "factory-bad-alloc") throw std::bad_alloc{};
    auto scenario = std::make_shared<Scenario>();
    scenario->name = std::string{configuration};
    return std::make_shared<MockDataMEL>(std::move(scenario));
}

static_assert(std::is_same_v<decltype(&createDataMEL), ams::iface::rfmel::fnDataMEL>);

#if defined(__clang__)
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wreturn-type-c-linkage"
#endif
extern "C" __attribute__((visibility("default")))
std::shared_ptr<ams::iface::rfmel::AdminMEL> createAdminMEL(std::string_view configuration);
#if defined(__clang__)
#pragma clang diagnostic pop
#endif
std::shared_ptr<ams::iface::rfmel::AdminMEL> createAdminMEL(std::string_view configuration)
{
    record("rf_admin_factory_called");
    if (configuration == "admin:factory-null") return {};
    if (configuration == "admin:factory-throw") throw FactoryFailure{};
    if (configuration == "admin:factory-throw-unknown") throw 5;
    auto scenario = std::make_shared<Scenario>();
    scenario->name = std::string{configuration};
    return std::make_shared<MockAdminMEL>(std::move(scenario));
}
static_assert(std::is_same_v<decltype(&createAdminMEL), rfmel::fnAdminMEL>);

#if defined(__clang__)
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wreturn-type-c-linkage"
#endif
extern "C" __attribute__((visibility("default")))
std::shared_ptr<ams::iface::rfmel::C2MEL> createC2MEL(std::string_view configuration);
#if defined(__clang__)
#pragma clang diagnostic pop
#endif
std::shared_ptr<ams::iface::rfmel::C2MEL> createC2MEL(std::string_view configuration)
{
    c2_factory_calls.fetch_add(1U);
    record("rf_c2_factory_called");
    if (configuration == "c2:factory-null") return {};
    if (configuration == "c2:factory-throw") throw FactoryFailure{};
    if (configuration == "c2:factory-throw-unknown") throw 5;
    if (configuration != "c2:f1" && configuration != "c2:ok" && configuration != "c2:shutdown-throw" &&
        configuration != "c2:va-lf" && configuration != "c2:va-ok" && configuration != "c2:va-query-changing" && configuration != "c2:va-failure" &&
        configuration != "c2:version-full" && configuration != "c2:version-empty" &&
        configuration != "c2:version-utf8" && configuration != "c2:version-nul" &&
        configuration != "c2:version-grow" && configuration != "c2:version-throw" &&
        configuration != "c2:version-unknown" && configuration != "c2:version-alloc" &&
        !configuration.starts_with("c2:va-notify-") &&
        !configuration.starts_with("c2:element-") &&
        configuration != "c2:va-null" && configuration != "c2:va-future-throw" &&
        configuration != "c2:va-future-unknown" && configuration != "c2:va-submit-throw" &&
        configuration != "c2:va-delayed" && configuration != "c2:va-long-failure" &&
        configuration != "c2:va-unknown-error" &&
        configuration != "c2:va-invalid-future" && configuration != "c2:va-getter-throw" &&
        configuration != "c2:va-shutdown-throw" &&
        configuration != "c2:job-ok" && configuration != "c2:job-delayed" &&
        configuration.substr(0, 12) != "c2:finalize-" &&
        configuration.substr(0, 10) != "c2:cancel-" &&
        configuration.substr(0, 7) != "c2:add-" &&
        configuration.substr(0, 9) != "c2:flush-" &&
        configuration.substr(0, 13) != "c2:remaining-" &&
        configuration.substr(0, 10) != "c2:status-" &&
        configuration.substr(0, 10) != "c2:extend-" &&
        configuration != "c2:extension-feedback" && configuration != "c2:extension-reference" &&
        configuration != "c2:job-shutdown-throw" && configuration != "c2:job-failure" &&
        configuration != "c2:job-long-failure" && configuration != "c2:job-unknown-error" &&
        configuration != "c2:job-future-throw" && configuration != "c2:job-future-unknown" &&
        configuration != "c2:job-invalid-future" && configuration != "c2:job-null" &&
        configuration != "c2:job-getter-throw" && configuration != "c2:job-command-null" &&
        configuration != "c2:job-command-throw" && configuration != "c2:job-command-tx" &&
        configuration != "c2:job-setter-throw" && configuration != "c2:job-submit-throw")
        throw std::invalid_argument("mock C2 received unexpected configuration");
    return std::make_shared<MockC2MEL>(std::string{configuration});
}
static_assert(std::is_same_v<decltype(&createC2MEL), rfmel::fnC2MEL>);

extern "C" __attribute__((visibility("default"))) unsigned mock_rf_va_notification_last(void)
{ std::lock_guard lock{va_registration_mutex}; return static_cast<unsigned>(va_registrations.size() - 1); }
extern "C" __attribute__((visibility("default"))) void mock_rf_va_notification_hold_removal(int notify, int release)
{ va_remove_notify.store(notify); va_remove_release.store(release); va_remove_hold.store(true); }
extern "C" __attribute__((visibility("default"))) std::size_t mock_rf_va_notification_value(unsigned index, unsigned field)
{
    auto n = va_registration(index);
    if (!n) return 0;
    switch (field) {
    case 0: return n->registrations;
    case 1: return n->removals;
    case 2: return n->returned;
    case 3: return n->removed;
    case 4: return n->invocations.load();
    case 5: return n->callbacks.count(77);
    case 6: return n->other_invocations;
    case 7: return n->live ? 1 : 0;
    default: return 0;
    }
}
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_va_notification_emit(unsigned index, unsigned count, unsigned late)
{
    auto n = va_registration(index);
    if (!n || (!late && !n->live)) return 0;
    // Late invocations use a DIFFERENT, still-live object; never dangling C++ references.
    MockVirtualAperture other{false, "late-argument"};
    std::unique_lock lock{n->status_mutex, std::defer_lock};
    if (late < 2) lock.lock();
    if (!late) n->status = rfmel::VirtualApertureStatus::Degraded;
    auto& argument = late ? static_cast<rfmel::BaseVirtualAperture&>(other) : *n->live;
    for (unsigned i = 0; i < count; ++i) {
        if (n->reference) (*n->reference)(argument);
        else if (n->saved) n->saved(argument);
        else return 0;
        ++n->invocations;
    }
    return 1;
}
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_va_notification_other(unsigned index)
{
    auto n = va_registration(index);
    if (!n || !n->live) return 0;
    n->callbacks.at(77)(*n->live);
    return n->other_invocations;
}

extern "C" __attribute__((visibility("default"))) unsigned mock_rf_va_release_one(void)
{
    std::shared_ptr<std::promise<mel::ErrorOr<std::shared_ptr<rfmel::VirtualAperture>>>> gate;
    {
        std::lock_guard lock{va_gate_mutex};
        if (va_pending.empty()) return 0;
        gate = std::move(va_pending.back());
        va_pending.pop_back();
    }
    gate->set_value(mel::ErrorOr<std::shared_ptr<rfmel::VirtualAperture>>{
        std::make_shared<MockVirtualAperture>(false)});
    return 1;
}
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_va_get_calls(void)
{ return va_get_calls.load(); }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_job_release_one(void)
{
    std::shared_ptr<std::promise<mel::ErrorOr<std::shared_ptr<rfmel::JobDetail>>>> gate;
    {
        std::lock_guard lock{job_gate_mutex};
        if (job_pending.empty()) return 0;
        gate = std::move(job_pending.back());
        job_pending.pop_back();
    }
    gate->set_value(mel::ErrorOr<std::shared_ptr<rfmel::JobDetail>>{
        std::make_shared<MockJobDetail>(false)});
    return 1;
}
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_va_query_calls(unsigned method)
{ return method < 6 ? va_query_calls[method].load() : 0; }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_va_lf_calls(unsigned method)
{ return method < 4 ? va_lf_calls[method].load() : 0; }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_tx_query_calls(unsigned method)
{ return method < 4 ? tx_query_calls[method].load() : 0; }
extern "C" __attribute__((visibility("default"))) void mock_rf_tx_query_change(unsigned generation)
{ tx_generation.store(generation); }
extern "C" __attribute__((visibility("default"))) std::uint64_t mock_rf_tx_query_id(unsigned method, unsigned field)
{
    if (method >= 4) return 0;
    const auto& v = tx_observed[method];
    return field == 0 ? v.group : field == 1 ? v.weight : field == 2 ? v.mode : v.instance;
}
extern "C" __attribute__((visibility("default"))) double mock_rf_tx_query_double(unsigned method, unsigned field)
{
    if (method >= 4) return 0;
    const auto& v = tx_observed[method];
    return field == 0 ? v.attenuation : field == 1 ? v.frequency : field == 2 ? v.u : v.v;
}
extern "C" __attribute__((visibility("default"))) std::uint64_t mock_rf_tx_size_max(void)
{ return SIZE_MAX; }
extern "C" __attribute__((visibility("default"))) void mock_rf_va_lf_change(unsigned generation)
{ va_lf_generation.store(generation); }
extern "C" __attribute__((visibility("default"))) std::uint32_t mock_rf_va_lf_input(unsigned which)
{ return which == 0 ? va_lf_instance.load() : va_lf_type.load(); }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_element_calls(unsigned method)
{ return method < 10 ? element_calls[method].load() : 0; }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_connection_calls(unsigned method)
{ return method < 5 ? connection_calls[method].load() : 0; }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_connection_live(void)
{ return connection_live.load(); }
extern "C" __attribute__((visibility("default"))) void mock_rf_connection_change(unsigned generation)
{ connection_generation.store(generation); }
extern "C" __attribute__((visibility("default"))) std::uint64_t mock_rf_connection_input(unsigned index)
{ return index == 0 ? connection_single.load() : index < 5 ? connection_set[index-1].load() : connection_set_size.load(); }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_element_live(unsigned kind)
{ return kind ? pipe_live.load() : element_live.load(); }
extern "C" __attribute__((visibility("default"))) void mock_rf_element_change(unsigned generation)
{ element_generation.store(generation); }
extern "C" __attribute__((visibility("default"))) std::uint32_t mock_rf_va_query_input(unsigned method)
{ return method < 6 ? va_query_inputs[method].load() : 0; }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_job_get_calls(void)
{ return job_get_calls.load(); }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_job_finalize_calls(void)
{ return job_finalize_calls.load(); }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_job_cancel_calls(void)
{ return job_cancel_calls.load(); }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_job_resolve_finalize(void)
{
    std::shared_ptr<std::promise<rfmel::JobStatus>> gate;
    {
        std::lock_guard lock{finalize_gate_mutex};
        if (finalize_pending.empty()) return 0;
        gate = std::move(finalize_pending.back());
        finalize_pending.pop_back();
    }
    gate->set_value(rfmel::JobStatus::Complete);
    return 1;
}
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_job_shutdown_count(void)
{
    std::lock_guard lock{job_cleanup_mutex};
    return job_cleanup_shutdowns;
}
extern "C" __attribute__((visibility("default"))) std::size_t mock_rf_c2_last_owner(void)
{
    std::lock_guard lock{job_cleanup_mutex};
    return c2_owner_observations.entries.size();
}
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_c2_owner_count(
    std::size_t owner, unsigned destruction)
{
    std::lock_guard lock{job_cleanup_mutex};
    if (!owner || owner > c2_owner_observations.entries.size()) return std::numeric_limits<unsigned>::max();
    const auto& value = c2_owner_observations.entries[owner - 1];
    return destruction ? value.destructions : value.shutdowns;
}
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_job_wait_shutdown_after(unsigned baseline)
{
    std::unique_lock lock{job_cleanup_mutex};
    return job_cleanup_changed.wait_for(lock, std::chrono::seconds{3},
        [&] { return job_cleanup_shutdowns > baseline; }) ? 1U : 0U;
}
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_extension_destructions(void)
{
    std::lock_guard lock{job_cleanup_mutex};
    return job_cleanup_destructions;
}
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_extension_wait_destroy(unsigned baseline)
{
    std::unique_lock lock{job_cleanup_mutex};
    return job_cleanup_changed.wait_for(lock, std::chrono::seconds{3},
        [&] { return job_cleanup_destructions > baseline; }) ? 1U : 0U;
}

extern "C" __attribute__((visibility("default"))) unsigned mock_rf_c2_factory_calls(void)
{ return c2_factory_calls.load(); }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_c2_shutdown_calls(void)
{ return c2_shutdown_calls.load(); }

extern "C" __attribute__((visibility("default"))) unsigned mock_rf_admin_shutdown_calls(void)
{ return admin_shutdown_calls.load(); }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_admin_command_calls(void)
{ return admin_command_calls.load(); }
extern "C" __attribute__((visibility("default"))) std::uint32_t mock_rf_admin_last_state(void)
{ return admin_last_state.load(); }

/* TEST-only observations; not part of any MEL interface. */
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_shutdown_calls(void)
{ return shutdown_calls.load(); }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_forbidden_calls(void)
{ return forbidden_calls.load(); }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_getter_calls(void)
{ return getter_calls.load(); }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_quantize_calls(void)
{ return quantize_calls.load(); }

/* ---------------------------------------------------------------------------
 * Task 033D TEST-only mock controls. Not part of any MEL interface.
 * -------------------------------------------------------------------------*/
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_rx_rdma_calls(void)
{ return rdma_calls.load(); }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_rx_registrations(void)
{ return registrations.load(); }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_rx_endpoints_destroyed(void)
{ return endpoints_destroyed.load(); }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_rx_creates(void)
{ return creates.load(); }
extern "C" __attribute__((visibility("default"))) std::size_t mock_rf_rx_last_region_size(void)
{ return last_region_size.load(); }
extern "C" __attribute__((visibility("default"))) std::uint64_t mock_rf_rx_last_endpoint_id(void)
{ return last_endpoint_id.load(); }

/* An observer, not a pin or a reclamation operation. Tests snapshot it only
 * after the relevant producer/endpoint has reached its observed boundary. */
extern "C" __attribute__((visibility("default"))) std::size_t mock_rf_rx_live_index_size(void)
{
    std::lock_guard lock{endpoints_mutex};
    return live_endpoints.size();
}
extern "C" __attribute__((visibility("default"))) std::size_t mock_rf_rx_pending_releases(void)
{
    std::lock_guard lock{pending_mutex};
    return delayed_creates.size();
}
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_rx_live_callback_holders(void)
{ return live_callback_holders.load(); }

extern "C" __attribute__((visibility("default"))) unsigned mock_rf_rx_empty_invocations(void)
{ return empty_invocations.load(); }

/* Completes each finite promise with its requested format. The caller pins
 * the DSO through return, including destruction of the consumed producer. */
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_rx_release(void)
{
    std::lock_guard lock{pending_mutex};
    unsigned released = 0;
    while (!delayed_creates.empty()) {
        auto& item = delayed_creates.front();
        item.promise.set_value(CreateResult{make_endpoint(item.mode, item.format)});
        delayed_creates.pop_front();
        ++released;
    }
    return released;
}

/* Emission kinds (all invoked synchronously on the calling thread). */
enum : int {
    EmitRich = 0, EmitNullMetadata = 1, EmitWrongVariant = 2, EmitNullPointer = 3,
    EmitCount = 4, EmitZeroNull = 5, EmitUserData = 6, EmitStabPoints = 7,
    EmitReceiveEvents = 8, EmitAssociations = 9, EmitEmptyAssociations = 10,
    EmitSparse = 11, EmitRichAlternate = 12
};

/* Returns 1 if the endpoint's retained callback was invoked. */
extern "C" __attribute__((visibility("default"))) int mock_rf_rx_emit(
    std::uint64_t id, int kind, std::size_t count)
{
    std::shared_ptr<RetainedCallback> held;
    JobDataFormat format;
    {
        const auto endpoint = find_endpoint(id);
        if (!endpoint || !(held = endpoint->retained())) return 0;
        format = endpoint->getAssignedDataFormat();
    }
    /* F25 fixtures initialize every active native component. The vector is
     * metadata, independent of packet count and of commanded Job pointings. */
    const int stabilization_scenario = kind >= 50 && kind <= 63 ? kind : -1;
    std::vector<rfmel::PointingType> stabilization_fixture;
    if (stabilization_scenario >= 0) {
        EcefPoint location; EcefVelocity velocity;
        location[0] = -0.0; location[1] = 123.5; location[2] = -456.25;
        velocity[0] = 1.25; velocity[1] = -2.5; velocity[2] = 3.75;
        rfmel::ECEFPointing ecef;
        ecef.setLocation(location); ecef.setVelocity(velocity);
        ecef.setTimeOfValidity(ams::util::math::UTCTime{
            std::chrono::seconds{-17}, ams::util::math::Femtoseconds{999999999999999LL}});
        NedVelocity ned; ned[0] = -4.5; ned[1] = 5.25; ned[2] = -6.75;
        rfmel::LLAPointing lla;
        lla.setLocation(LLAPoint{12.5, -18.25, -37.5}); lla.setVelocity(ned);
        lla.setTimeOfValidity(ams::util::math::UTCTime{
            std::chrono::seconds{23}, ams::util::math::Femtoseconds{0}});
        std::vector<rfmel::PointingType> all{ecef, lla,
            rfmel::PlatformRelativePointing{AzEl{-12.5, 8.25}},
            rfmel::FaceRelativePointing{AzEl{18.5, -9.75}},
            rfmel::BaselineRelativePointing{-15.5}};
        if (stabilization_scenario >= 51 && stabilization_scenario <= 55)
            stabilization_fixture.push_back(all[static_cast<std::size_t>(stabilization_scenario - 51)]);
        else if (stabilization_scenario == 56 || stabilization_scenario >= 59) {
            stabilization_fixture = all;
            stabilization_fixture.push_back(all[3]);
            stabilization_fixture.push_back(all[0]);
        } else if (stabilization_scenario == 57) {
            const auto infinity = std::numeric_limits<double>::infinity();
            const auto nan = std::numeric_limits<double>::quiet_NaN();
            location[0] = -0.0; location[1] = infinity; location[2] = nan;
            velocity[0] = -infinity; velocity[1] = 0.0; velocity[2] = -0.0;
            ecef.setLocation(location); ecef.setVelocity(velocity);
            lla.setLocation(LLAPoint{nan, infinity, -infinity});
            ned[0] = -0.0; ned[1] = infinity; ned[2] = nan; lla.setVelocity(ned);
            stabilization_fixture = {ecef, lla,
                rfmel::PlatformRelativePointing{AzEl{-0.0, infinity}},
                rfmel::FaceRelativePointing{AzEl{nan, -infinity}},
                rfmel::BaselineRelativePointing{nan}};
        } else if (stabilization_scenario == 58) {
            /* Duration constructor deliberately does not normalize -1fs. */
            ecef.setTimeOfValidity(ams::util::math::UTCTime{ams::util::math::Femtoseconds{-1}});
            stabilization_fixture = {all[3], ecef};
        }
        kind = EmitCount;
    }
    /* F24 scenarios use the pinned optional setter. Numeric fidelity only:
     * no full ReceiveEvent referents are invented. Reuse unchanged packet builders. */
    std::optional<std::vector<rfmel::JobEventID>> association_fixture;
    bool association_scenario = kind >= 40 && kind <= 47;
    if (association_scenario) {
        const int scenario = kind;
        if (scenario == 41) association_fixture = std::vector<rfmel::JobEventID>{};
        else if (scenario == 42) association_fixture = std::vector<rfmel::JobEventID>{UINT32_MAX};
        else if (scenario == 43) association_fixture = std::vector<rfmel::JobEventID>{17U, 17U, 23U};
        else if (scenario == 44) association_fixture = std::vector<rfmel::JobEventID>{0U, UINT32_MAX, 0x81234567U};
        else if (scenario == 45) association_fixture = std::vector<rfmel::JobEventID>{17U, 23U};
        else if (scenario == 46) association_fixture = std::vector<rfmel::JobEventID>{17U, 17U, 23U, 42U};
        else if (scenario == 47) association_fixture = std::vector<rfmel::JobEventID>{0U};
        kind = EmitCount;
    }
    auto metadata = rich_metadata();
    if (stabilization_scenario >= 0) {
        metadata->setStabPoints(stabilization_fixture);
        if (stabilization_scenario == 59 && format >= JobDataFormat::AMSVitaSmall)
            metadata->setReceiveEventAssociations(std::vector<rfmel::JobEventID>(count, 17U));
        else if (stabilization_scenario == 60)
            metadata->setReceiveEventAssociations(std::vector<rfmel::JobEventID>{17U, 17U});
        else if (stabilization_scenario == 61)
            metadata->setReceiveEventAssociations(std::vector<rfmel::JobEventID>{17U, 17U, 23U, 42U});
        else if (stabilization_scenario == 62) metadata->addReceiveEvents(rfmel::ReceiveEvent{});
        else if (stabilization_scenario == 63) metadata->setUserDefinedData(std::any{42});
    }
    if (association_scenario || kind == EmitEmptyAssociations)
        metadata->setReceiveEventAssociations(association_scenario ? association_fixture :
            std::optional<std::vector<rfmel::JobEventID>>{std::vector<rfmel::JobEventID>{}});

    if (format == JobDataFormat::AMSVitaExtraLarge) {
        auto storage = std::make_unique<rfmel::DataPacketExtraLarge[]>(3U);
        auto *packets = storage.get();
        packets[0] = vita_packet<rfmel::DataPacketExtraLarge>(0U, 1U);
        packets[1] = vita_packet<rfmel::DataPacketExtraLarge>(2041U, 2U);
        packets[2] = vita_packet<rfmel::DataPacketExtraLarge>(8184U, 3U);
        metadata->setJobIntervalID(23U);
        metadata->setReceiveEvents(std::vector<rfmel::StreamID>{23U, 0U, 42U});
        if (kind == EmitNullMetadata) metadata.reset();
        else if (kind == EmitUserData) metadata->setUserDefinedData(std::any{42});
        else if (kind == EmitStabPoints) metadata->addStabPoints(rfmel::PointingType{rfmel::FaceRelativePointing{}});
        else if (kind == EmitReceiveEvents) metadata->addReceiveEvents(rfmel::ReceiveEvent{});
        else if (kind == EmitAssociations) metadata->setReceiveEventAssociations(std::vector<rfmel::JobEventID>{9U});
        const auto n = kind == EmitCount ? count : (kind == EmitZeroNull ? 0U : 3U);
        if (kind == EmitWrongVariant || kind == 13 || kind == 33 || kind == 34 || kind == 35 || kind == 36) {
            rfmel::DataPacketSmall wrong = vita_packet(0U, 1U);
            if (kind == 35 || kind == 36) {
                auto wrong_large = std::make_unique<rfmel::DataPacketLarge>();
                *wrong_large = vita_packet<rfmel::DataPacketLarge>(0U, 1U);
                invoke_held(held, metadata, rfmel::JobDataPointer{wrong_large.get()}, kind == 36 ? 0U : n);
            } else if (kind == 33 || kind == 34) {
                rfmel::DataPacketMedium wrong_medium = vita_packet<rfmel::DataPacketMedium>(0U, 1U);
                invoke_held(held, metadata, rfmel::JobDataPointer{&wrong_medium}, kind == 34 ? 0U : n);
            } else invoke_held(held, metadata, rfmel::JobDataPointer{&wrong}, kind == 13 ? 0U : n);
        } else {
            auto& bad = packets[1];
            using namespace ams::iface::vita;
            std::uint32_t word = ntohl(bad.words()[0]);
            if (kind >= 20 && kind <= 24) {
                const std::uint32_t masks[] = {masks::PKT_TYPE_MASK, masks::CBIT_MASK,
                    masks::TSI_MASK, masks::TSF_MASK, masks::DATA_TRAILER_MASK};
                word &= ~masks[kind - 20];
            } else if (kind == 25) bad.words()[2] = htonl(0xffffffffU);
            else if (kind == 26) bad.words()[3] = htonl(0xffffffffU);
            else if (kind == 27) bad.words()[2048] = htonl(0xffffffffU);
            else if (kind == 28 || kind == 29)
                word = (word & ~masks::PKT_SIZE_MASK) | (kind == 28 ? 7U : 8193U);
            else if (kind == 30) word |= masks::ND0_MASK;
            else if (kind == 31) word |= masks::SBIT_MASK;
            bad.words()[0] = htonl(word);
            invoke_held(held, metadata, rfmel::JobDataPointer{
                kind == EmitNullPointer || kind == EmitZeroNull ? nullptr :
                kind == 32 ? reinterpret_cast<rfmel::DataPacketExtraLarge *>(
                    reinterpret_cast<char *>(packets) + 1) : packets}, n);
        }
        for (std::size_t i = 0; i < 3U; ++i) for (auto& word : packets[i].words()) word = 0U;
        if (metadata) {
            metadata->setReceiveEvents(std::vector<rfmel::StreamID>{7U});
            metadata->setReceiveEventAssociations(std::vector<rfmel::JobEventID>{99U});
            metadata->setStabPoints({rfmel::BaselineRelativePointing{99.0}});
        }
        return 1;
    }
    if (format == JobDataFormat::AMSVitaLarge) {
        auto storage = std::make_unique<rfmel::DataPacketLarge[]>(3U);
        auto *packets = storage.get();
        packets[0] = vita_packet<rfmel::DataPacketLarge>(0U, 1U);
        packets[1] = vita_packet<rfmel::DataPacketLarge>(249U, 2U);
        packets[2] = vita_packet<rfmel::DataPacketLarge>(2040U, 3U);
        metadata->setJobIntervalID(23U);
        metadata->setReceiveEvents(std::vector<rfmel::StreamID>{23U, 0U, 42U});
        if (kind == EmitNullMetadata) metadata.reset();
        else if (kind == EmitUserData) metadata->setUserDefinedData(std::any{42});
        else if (kind == EmitStabPoints) metadata->addStabPoints(rfmel::PointingType{rfmel::FaceRelativePointing{}});
        else if (kind == EmitReceiveEvents) metadata->addReceiveEvents(rfmel::ReceiveEvent{});
        else if (kind == EmitAssociations) metadata->setReceiveEventAssociations(std::vector<rfmel::JobEventID>{9U});
        const auto n = kind == EmitCount ? count : (kind == EmitZeroNull ? 0U : 3U);
        if (kind == EmitWrongVariant || kind == 13 || kind == 33 || kind == 34) {
            rfmel::DataPacketSmall wrong = vita_packet(0U, 1U);
            if (kind == 33 || kind == 34) {
                rfmel::DataPacketMedium wrong_medium = vita_packet<rfmel::DataPacketMedium>(0U, 1U);
                invoke_held(held, metadata, rfmel::JobDataPointer{&wrong_medium}, kind == 34 ? 0U : n);
            } else invoke_held(held, metadata, rfmel::JobDataPointer{&wrong}, kind == 13 ? 0U : n);
        } else {
            auto& bad = packets[1];
            using namespace ams::iface::vita;
            std::uint32_t word = ntohl(bad.words()[0]);
            if (kind >= 20 && kind <= 24) {
                const std::uint32_t masks[] = {masks::PKT_TYPE_MASK, masks::CBIT_MASK,
                    masks::TSI_MASK, masks::TSF_MASK, masks::DATA_TRAILER_MASK};
                word &= ~masks[kind - 20];
            } else if (kind == 25) bad.words()[2] = htonl(0xffffffffU);
            else if (kind == 26) bad.words()[3] = htonl(0xffffffffU);
            else if (kind == 27) bad.words()[256] = htonl(0xffffffffU);
            else if (kind == 28 || kind == 29)
                word = (word & ~masks::PKT_SIZE_MASK) | (kind == 28 ? 7U : 2049U);
            else if (kind == 30) word |= masks::ND0_MASK;
            else if (kind == 31) word |= masks::SBIT_MASK;
            bad.words()[0] = htonl(word);
            invoke_held(held, metadata, rfmel::JobDataPointer{
                kind == EmitNullPointer || kind == EmitZeroNull ? nullptr :
                kind == 32 ? reinterpret_cast<rfmel::DataPacketLarge *>(
                    reinterpret_cast<char *>(packets) + 1) : packets}, n);
        }
        for (std::size_t i = 0; i < 3U; ++i) for (auto& word : packets[i].words()) word = 0U;
        if (metadata) {
            metadata->setReceiveEvents(std::vector<rfmel::StreamID>{7U});
            metadata->setReceiveEventAssociations(std::vector<rfmel::JobEventID>{99U});
            metadata->setStabPoints({rfmel::BaselineRelativePointing{99.0}});
        }
        return 1;
    }
    if (format == JobDataFormat::AMSVitaMedium) {
        rfmel::DataPacketMedium packets[3] = {
            vita_packet<rfmel::DataPacketMedium>(0U, 1U), vita_packet<rfmel::DataPacketMedium>(121U, 122U), vita_packet<rfmel::DataPacketMedium>(248U, 249U)};
        metadata->setJobIntervalID(22U);
        metadata->setReceiveEvents(std::vector<rfmel::StreamID>{22U, 0U, 42U});
        if (kind == EmitNullMetadata) metadata.reset();
        else if (kind == EmitUserData) metadata->setUserDefinedData(std::any{42});
        else if (kind == EmitStabPoints) metadata->addStabPoints(rfmel::PointingType{rfmel::FaceRelativePointing{}});
        else if (kind == EmitReceiveEvents) metadata->addReceiveEvents(rfmel::ReceiveEvent{});
        else if (kind == EmitAssociations) metadata->setReceiveEventAssociations(std::vector<rfmel::JobEventID>{9U});
        const auto n = kind == EmitCount ? count : (kind == EmitZeroNull ? 0U : 3U);
        if (kind == EmitWrongVariant || kind == 13) {
            rfmel::DataPacketSmall wrong = vita_packet(0U, 1U);
            invoke_held(held, metadata, rfmel::JobDataPointer{&wrong}, kind == 13 ? 0U : n);
        } else {
            auto& bad = packets[1];
            using namespace ams::iface::vita;
            std::uint32_t word = ntohl(bad.words()[0]);
            if (kind >= 20 && kind <= 24) {
                const std::uint32_t masks[] = {masks::PKT_TYPE_MASK, masks::CBIT_MASK,
                    masks::TSI_MASK, masks::TSF_MASK, masks::DATA_TRAILER_MASK};
                word &= ~masks[kind - 20];
            } else if (kind == 25) bad.words()[2] = htonl(0xffffffffU);
            else if (kind == 26) bad.words()[3] = htonl(0xffffffffU);
            else if (kind == 27) bad.words()[128] = htonl(0xffffffffU);
            else if (kind == 28 || kind == 29)
                word = (word & ~masks::PKT_SIZE_MASK) | (kind == 28 ? 7U : 257U);
            else if (kind == 30) word |= masks::ND0_MASK;
            else if (kind == 31) word |= masks::SBIT_MASK;
            bad.words()[0] = htonl(word);
            invoke_held(held, metadata, rfmel::JobDataPointer{
                kind == EmitNullPointer || kind == EmitZeroNull ? nullptr :
                kind == 32 ? reinterpret_cast<rfmel::DataPacketMedium *>(
                    reinterpret_cast<char *>(packets) + 1) : packets}, n);
        }
        for (auto& packet : packets) for (auto& word : packet.words()) word = 0U;
        if (metadata) {
            metadata->setReceiveEvents(std::vector<rfmel::StreamID>{7U});
            metadata->setReceiveEventAssociations(std::vector<rfmel::JobEventID>{99U});
            metadata->setStabPoints({rfmel::BaselineRelativePointing{99.0}});
        }
        return 1;
    }
    if (format == JobDataFormat::AMSVitaSmall) {
        rfmel::DataPacketSmall packets[3] = {
            vita_packet(0U, 1U), vita_packet(9U, 10U), vita_packet(120U, 121U)};
        metadata->setJobIntervalID(21U);
        metadata->setReceiveEvents(std::vector<rfmel::StreamID>{21U, 0U, 42U});
        if (kind == EmitNullMetadata) metadata.reset();
        else if (kind == EmitUserData) metadata->setUserDefinedData(std::any{42});
        else if (kind == EmitStabPoints) metadata->addStabPoints(rfmel::PointingType{rfmel::FaceRelativePointing{}});
        else if (kind == EmitReceiveEvents) metadata->addReceiveEvents(rfmel::ReceiveEvent{});
        else if (kind == EmitAssociations) metadata->setReceiveEventAssociations(std::vector<rfmel::JobEventID>{9U});
        const auto n = kind == EmitCount ? count : (kind == EmitZeroNull ? 0U : 3U);
        if (kind == EmitWrongVariant || kind == 13) {
            std::int8_t wrong = 1;
            invoke_held(held, metadata, rfmel::JobDataPointer{&wrong}, kind == 13 ? 0U : n);
        } else {
            auto& bad = packets[1];
            using namespace ams::iface::vita;
            std::uint32_t word = ntohl(bad.words()[0]);
            if (kind >= 20 && kind <= 24) {
                const std::uint32_t masks[] = {masks::PKT_TYPE_MASK, masks::CBIT_MASK,
                    masks::TSI_MASK, masks::TSF_MASK, masks::DATA_TRAILER_MASK};
                word &= ~masks[kind - 20];
            } else if (kind == 25) bad.words()[2] = htonl(0xffffffffU);
            else if (kind == 26) bad.words()[3] = htonl(0xffffffffU);
            else if (kind == 27) bad.words()[16] = htonl(0xffffffffU);
            else if (kind == 28 || kind == 29)
                word = (word & ~masks::PKT_SIZE_MASK) | (kind == 28 ? 7U : 129U);
            else if (kind == 30) word |= masks::ND0_MASK;
            else if (kind == 31) word |= masks::SBIT_MASK;
            bad.words()[0] = htonl(word);
            invoke_held(held, metadata, rfmel::JobDataPointer{
                kind == EmitNullPointer || kind == EmitZeroNull ? nullptr : packets}, n);
        }
        for (auto& packet : packets) for (auto& word : packet.words()) word = 0U;
        if (metadata) {
            metadata->setReceiveEvents(std::vector<rfmel::StreamID>{7U});
            metadata->setReceiveEventAssociations(std::vector<rfmel::JobEventID>{99U});
            metadata->setStabPoints({rfmel::BaselineRelativePointing{99.0}});
        }
        return 1;
    }
    if (format == JobDataFormat::DirectINT8 || format == JobDataFormat::DirectINT16) {
        std::int8_t samples_i8[8];
        std::int16_t samples_i16[8];
        std::copy(std::begin(direct_values_i8), std::end(direct_values_i8), samples_i8);
        std::copy(std::begin(direct_values_i16), std::end(direct_values_i16), samples_i16);
        metadata->setJobIntervalID(format == JobDataFormat::DirectINT8 ? 19U : 20U);
        metadata->setReceiveEvents(std::vector<rfmel::StreamID>{
            format == JobDataFormat::DirectINT8 ? 19U : 20U, 0U, 42U});
        if (kind == EmitNullMetadata) metadata.reset();
        else if (kind == EmitUserData) metadata->setUserDefinedData(std::any{42});
        else if (kind == EmitStabPoints)
            metadata->addStabPoints(rfmel::PointingType{rfmel::FaceRelativePointing{}});
        else if (kind == EmitReceiveEvents) metadata->addReceiveEvents(rfmel::ReceiveEvent{});
        else if (kind == EmitAssociations)
            metadata->setReceiveEventAssociations(std::vector<rfmel::JobEventID>{9U});
        else if (kind == EmitSparse) metadata = std::make_shared<rfmel::ProductRxMetadata>();
        const auto n = kind == EmitCount ? count : (kind == EmitZeroNull ? 0U : 8U);
        if (kind == EmitWrongVariant || kind == 13) {
            ComplexI8 wrong{1, 2};
            invoke_held(held, metadata, rfmel::JobDataPointer{&wrong}, kind == 13 ? 0U : n);
        } else if (kind == 14) {
            invoke_held(held, metadata,
                rfmel::JobDataPointer{static_cast<rfmel::DataPacketSmall *>(nullptr)}, 0U);
        } else if (format == JobDataFormat::DirectINT8) {
            invoke_held(held, metadata, rfmel::JobDataPointer{
                kind == EmitNullPointer || kind == EmitZeroNull ? nullptr : samples_i8}, n);
        } else {
            invoke_held(held, metadata, rfmel::JobDataPointer{
                kind == EmitNullPointer || kind == EmitZeroNull ? nullptr : samples_i16}, n);
        }
        std::fill(std::begin(samples_i8), std::end(samples_i8), 0);
        std::fill(std::begin(samples_i16), std::end(samples_i16), 0);
        if (metadata) {
            metadata->setReceiveEvents(std::vector<rfmel::StreamID>{7U});
            metadata->setReceiveEventAssociations(std::vector<rfmel::JobEventID>{99U});
            metadata->setStabPoints({rfmel::BaselineRelativePointing{99.0}});
        }
        return 1;
    }
    if (format == JobDataFormat::ComplexINT8) {
        metadata->setJobIntervalID(18U);
        metadata->setReceiveEvents(std::vector<rfmel::StreamID>{18U, 0U, 18U});
        ComplexI8 samples[6] = {ComplexI8{-128, 127}, ComplexI8{127, -128},
            ComplexI8{-1, 0}, ComplexI8{0, -1}, ComplexI8{7, -11}, ComplexI8{23, 42}};
        ComplexI16 wrong{1, 2};
        if (kind == 13) {
            invoke_held(held, metadata,
                rfmel::JobDataPointer{static_cast<std::int8_t *>(nullptr)}, 0U);
        } else if (kind == EmitWrongVariant) {
            invoke_held(held, metadata, rfmel::JobDataPointer{&wrong}, count);
        } else if (kind == EmitNullPointer || kind == EmitZeroNull) {
            invoke_held(held, metadata, rfmel::JobDataPointer{static_cast<ComplexI8 *>(nullptr)},
                        kind == EmitZeroNull ? 0U : (count == 0U ? 1U : count));
        } else {
            if (kind == EmitNullMetadata) metadata.reset();
            else if (kind == EmitUserData) metadata->setUserDefinedData(std::any{42});
            else if (kind == EmitStabPoints)
                metadata->addStabPoints(rfmel::PointingType{rfmel::FaceRelativePointing{}});
            else if (kind == EmitReceiveEvents) metadata->addReceiveEvents(rfmel::ReceiveEvent{});
            else if (kind == EmitAssociations)
                metadata->setReceiveEventAssociations(std::vector<rfmel::JobEventID>{9U});
            else if (kind == EmitEmptyAssociations)
                metadata->setReceiveEventAssociations(std::vector<rfmel::JobEventID>{});
            else if (kind == EmitSparse) metadata = std::make_shared<rfmel::ProductRxMetadata>();
            else if (kind != EmitRich && kind != EmitCount && kind != EmitRichAlternate) return 0;
            invoke_held(held, metadata, rfmel::JobDataPointer{samples},
                        kind == EmitCount ? count : 6U);
        }
        for (auto& sample : samples) sample = ComplexI8{0, 0};
        if (metadata) {
            metadata->setReceiveEvents(std::vector<rfmel::StreamID>{7U});
            metadata->setReceiveEventAssociations(std::vector<rfmel::JobEventID>{99U});
            metadata->setStabPoints({rfmel::BaselineRelativePointing{99.0}});
        }
        return 1;
    }
    switch (kind) {
    case EmitRich:
    case EmitRichAlternate: {
        std::lock_guard lock{buffer_mutex};
        auto& buffer = reuse_buffer;
        if (kind == EmitRich) {
            const std::int16_t values[6][2] = {{10, 20}, {30, 40}, {-5, 6},
                {INT16_MIN, INT16_MAX}, {INT16_MAX, INT16_MIN}, {-1, 0}};
            for (std::size_t index = 0; index < 6U; ++index)
                buffer[index] = ComplexI16{values[index][0], values[index][1]};
            invoke_held(held, metadata, rfmel::JobDataPointer{buffer.data()}, 6U);
        } else {
            for (std::size_t index = 0; index < 3U; ++index)
                buffer[index] = ComplexI16{static_cast<std::int16_t>(1000 + index),
                                           static_cast<std::int16_t>(-1000 - index)};
            metadata->setPhaseCoherenceWithPrior(false);
            invoke_held(held, metadata, rfmel::JobDataPointer{buffer.data()}, 3U);
        }
        /* The provider overwrites its storage immediately after return. */
        for (auto& sample : buffer) sample = ComplexI16{0x5A5A, -0x5A5B};
        metadata->setMelProtocolVersionID(0U);
        metadata->setReceiveEvents(std::vector<rfmel::StreamID>{7U});
        return 1;
    }
    case EmitNullMetadata: {
        ComplexI16 sample{1, 2};
        invoke_held(held, nullptr, rfmel::JobDataPointer{&sample}, 1U);
        return 1;
    }
    case EmitWrongVariant: {
        std::int16_t direct[2] = {1, 2};
        invoke_held(held, metadata, rfmel::JobDataPointer{direct}, 2U);
        return 1;
    }
    case EmitNullPointer:
        invoke_held(held, metadata, rfmel::JobDataPointer{static_cast<ComplexI16 *>(nullptr)},
                         count == 0U ? 1U : count);
        return 1;
    case EmitCount: {
        std::vector<ComplexI16> samples(count);
        for (std::size_t index = 0; index < count; ++index)
            samples[index] = ComplexI16{static_cast<std::int16_t>(index),
                                        static_cast<std::int16_t>(-static_cast<int>(index))};
        invoke_held(held, metadata, rfmel::JobDataPointer{samples.data()}, count);
        return 1;
    }
    case EmitZeroNull:
        invoke_held(held, metadata, rfmel::JobDataPointer{static_cast<ComplexI16 *>(nullptr)}, 0U);
        return 1;
    default: break;
    }
    ComplexI16 sample{3, 4};
    if (kind == EmitUserData) metadata->setUserDefinedData(std::any{42});
    else if (kind == EmitStabPoints) metadata->addStabPoints(rfmel::PointingType{rfmel::FaceRelativePointing{}});
    else if (kind == EmitReceiveEvents) metadata->addReceiveEvents(rfmel::ReceiveEvent{});
    else if (kind == EmitAssociations)
        metadata->setReceiveEventAssociations(std::vector<rfmel::JobEventID>{9U});
    else if (kind == EmitEmptyAssociations)
        metadata->setReceiveEventAssociations(std::vector<rfmel::JobEventID>{});
    else if (kind == EmitSparse) metadata = std::make_shared<rfmel::ProductRxMetadata>();
    else return 0;
    invoke_held(held, metadata, rfmel::JobDataPointer{&sample}, 1U);
    return 1;
}

/* Arms one provider-owned late callback for endpoint `id`: a detached
 * PROVIDER thread (its code lives in this DSO) that keeps the retained
 * callback, blocks on gate_fd, then invokes it with metadata == NULL and a
 * PROT_NONE sample page (count 1024). It writes to done_fd: 'K' invoked, 'E'
 * the retained callback object is empty, 'X' the invocation threw. */
extern "C" __attribute__((visibility("default"))) int mock_rf_rx_arm_late(
    std::uint64_t id, int gate_fd, int done_fd)
{
    std::shared_ptr<RetainedCallback> held;
    if (const auto endpoint = find_endpoint(id)) held = endpoint->retained();
    std::unique_lock handoff{retained_mutex, std::defer_lock};
    decltype(late_handoffs)::iterator saved;
    if (!held) {
        handoff.lock();
        saved = late_handoffs.find(id);
        if (saved == late_handoffs.end()) return 0;
        held = saved->second;
    }
    void *const page = mmap(nullptr, 4096U, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (page == MAP_FAILED) return 0;
    const auto unmap = [](void *p) { if (munmap(p, 4096U) != 0) std::abort(); };
    std::unique_ptr<void, decltype(unmap)> samples{page};
    /* Handshake: arm returns only after the provider thread is running, so
     * the late thread is parked inside read() before the test may drop its
     * pin (and, under the no-library-pin negative control, before the DSO
     * can be unmapped under a thread that has not started yet). */
    const auto format = held->format;
    std::promise<void> started;
    std::future<void> running = started.get_future();
    try {
        std::thread{[held, gate_fd, done_fd, samples = std::move(samples), format,
                     started = std::move(started)]() mutable {
            char byte;
            ssize_t result;
            started.set_value();
            do { result = read(gate_fd, &byte, 1U); } while (result < 0 && errno == EINTR);
            DataReadyCallback& target = held->reference ? *held->reference : held->copy;
            char outcome = 'E';
            if (target) try {
                void *const address = samples.get();
                if (format == JobDataFormat::AMSVitaExtraLarge)
                    target(nullptr, rfmel::JobDataPointer{static_cast<rfmel::DataPacketExtraLarge *>(address)}, 1024U);
                else if (format == JobDataFormat::AMSVitaLarge)
                    target(nullptr, rfmel::JobDataPointer{static_cast<rfmel::DataPacketLarge *>(address)}, 1024U);
                else if (format == JobDataFormat::AMSVitaMedium)
                    target(nullptr, rfmel::JobDataPointer{static_cast<rfmel::DataPacketMedium *>(address)}, 1024U);
                else if (format == JobDataFormat::AMSVitaSmall)
                    target(nullptr, rfmel::JobDataPointer{static_cast<rfmel::DataPacketSmall *>(address)}, 1024U);
                else if (format == JobDataFormat::ComplexINT8)
                    target(nullptr, rfmel::JobDataPointer{static_cast<ComplexI8 *>(address)}, 1024U);
                else if (format == JobDataFormat::DirectINT8)
                    target(nullptr, rfmel::JobDataPointer{static_cast<std::int8_t *>(address)}, 1024U);
                else if (format == JobDataFormat::DirectINT16)
                    target(nullptr, rfmel::JobDataPointer{static_cast<std::int16_t *>(address)}, 1024U);
                else target(nullptr, rfmel::JobDataPointer{static_cast<ComplexI16 *>(address)}, 1024U);
                outcome = 'K';
            } catch (...) {
                outcome = 'X';
            }
            held.reset();
            samples.reset();
            write_byte(done_fd, outcome);
        }}.detach();
        running.wait();
    } catch (...) {
        return 0;
    }
    if (handoff.owns_lock()) late_handoffs.erase(saved);
    return 1;
}

/* Invokes endpoint `id`'s retained callback with its ENDPOINT-OWNED sample
 * page. The temporary endpoint shared_ptr is dropped BEFORE the invocation,
 * so during the callback the bridge endpoint owner is the only thing keeping
 * the endpoint, and therefore the page, alive. */
extern "C" __attribute__((visibility("default"))) int mock_rf_rx_emit_owned(std::uint64_t id)
{
    std::shared_ptr<RetainedCallback> held;
    void *samples = nullptr;
    JobDataFormat format;
    {
        auto endpoint = find_endpoint(id);
        if (!endpoint || !(held = endpoint->retained())) return 0;
        samples = endpoint->owned_samples_page();
        format = endpoint->getAssignedDataFormat();
        endpoint.reset();
    }
    if (samples == nullptr) return 0;
    if (format == JobDataFormat::AMSVitaExtraLarge)
        invoke_held(held, rich_metadata(), rfmel::JobDataPointer{static_cast<rfmel::DataPacketExtraLarge *>(samples)}, 3U);
    else if (format == JobDataFormat::AMSVitaLarge)
        invoke_held(held, rich_metadata(), rfmel::JobDataPointer{static_cast<rfmel::DataPacketLarge *>(samples)}, 3U);
    else if (format == JobDataFormat::AMSVitaMedium)
        invoke_held(held, rich_metadata(), rfmel::JobDataPointer{static_cast<rfmel::DataPacketMedium *>(samples)}, 3U);
    else if (format == JobDataFormat::AMSVitaSmall)
        invoke_held(held, rich_metadata(), rfmel::JobDataPointer{static_cast<rfmel::DataPacketSmall *>(samples)}, owned_samples);
    else if (format == JobDataFormat::ComplexINT8)
        invoke_held(held, rich_metadata(), rfmel::JobDataPointer{
            static_cast<ComplexI8 *>(static_cast<void *>(samples))}, owned_samples);
    else if (format == JobDataFormat::DirectINT8)
        invoke_held(held, rich_metadata(), rfmel::JobDataPointer{static_cast<std::int8_t *>(samples)}, owned_samples);
    else if (format == JobDataFormat::DirectINT16)
        invoke_held(held, rich_metadata(), rfmel::JobDataPointer{static_cast<std::int16_t *>(samples)}, owned_samples);
    else invoke_held(held, rich_metadata(), rfmel::JobDataPointer{static_cast<ComplexI16 *>(samples)}, owned_samples);
    return 1;
}

/* Configures the next "throw-active" registration's gate and done pipes. */
extern "C" __attribute__((visibility("default"))) void mock_rf_rx_set_active_throw(
    int gate_fd, int done_fd)
{
    active_done_fd.store(done_fd);
    active_gate_fd.store(gate_fd);
}

extern "C" __attribute__((visibility("default"))) unsigned mock_rf_physical_calls(void)
{ return physical_calls.load(); }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_tx_collection_calls(void)
{ return tx_collection_calls.load(); }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_tx_direct_calls(void)
{ return tx_direct_calls.load(); }
extern "C" __attribute__((visibility("default"))) std::uint32_t mock_rf_tx_face(void)
{ return tx_face.load(); }
extern "C" __attribute__((visibility("default"))) std::uint32_t mock_rf_tx_requested_id(void)
{ return tx_requested_id.load(); }
extern "C" __attribute__((visibility("default"))) std::uint32_t mock_rf_physical_face(void)
{ return physical_face.load(); }

extern "C" __attribute__((visibility("default"))) unsigned mock_rf_job_add_calls(void)
{ return job_add_calls.load(); }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_job_flush_calls(void)
{ return job_flush_calls.load(); }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_job_remaining_calls(void)
{ return job_remaining_calls.load(); }
static bool pulse_defaults(const rfmel::ReceiveEvent& event)
{
    const auto& s = event.getPulseDetectionSettings();
    return s.getReference() == rfmel::PulseDetectionThresholdReference::DBQ &&
        s.getLeadingEdgeMofN().getm() == 0 && s.getLeadingEdgeMofN().getn() == 0 &&
        s.getTrailingEdgeMofN().getm() == 0 && s.getTrailingEdgeMofN().getn() == 0 &&
        s.getMinPulseWidth().count() == 0 &&
        s.getTimetagAmplitudeThreshold() == rfmel::PulseDetectionTimeTagAmplitudeThreshold::TIMETAG_50_PERCENT &&
        s.getThresholds().empty();
}
static unsigned interval_fidelity(bool enabled)
{
    std::lock_guard lock{interval_mutex};
    if (latest_intervals.size() != 2) return 0;
    const auto& a = latest_intervals[0];
    const auto& b = latest_intervals[1];
    const auto& seq = a.getSequence();
    if (a.getIntervalStart().count() != 0 || a.getIntervalID() != 0x10203040U ||
        a.getIntervalStartingGap().count() != -111 || seq.getDuration().count() != 9876543210123LL ||
        a.getSequenceRepeatCount() != 0x100000003ULL || a.getCalDuration().count() != 222 ||
        a.getIntervalEndingGap().count() != -333 || !a.getPhaseCoherenceWithPrior() ||
        a.getIterationsPerSignal() != 0x100000005ULL || a.getMaxDataRateBps() != 123456789.25 ||
        a.getMaxSampleRateHZ() != 2500000.5 || a.getJobDetailsID() != 0xABCDEF01U ||
        seq.getRxEvents().size() != 2 || !seq.getTxEvents().empty()) return 0;
    const auto& x = seq.getRxEvents()[0];
    const auto& y = seq.getRxEvents()[1];
    if (x.getEventID() != 0x80000001U || x.getElementGroupLabel() != "rx/µ-main" ||
        x.getStart().count() != -123 || x.getDuration().count() != 456789 ||
        x.getCenterFrequency() != 987654321.125 || x.getSampleFrequency() != 2000000.5 ||
        x.getNumIterationProcessingAGC() != 0x100000007ULL || x.getNumIterationIgnoredPostAGC() != 3 ||
        x.getMaxExtensionDuration().count() != -999) return 0;
    if (y.getEventID() != UINT32_MAX || y.getElementGroupLabel() != "β-secondary" ||
        y.getStart().count() != 777 || y.getDuration().count() != -888 ||
        y.getCenterFrequency() != 0 || !std::signbit(y.getCenterFrequency()) ||
        !std::isinf(y.getSampleFrequency()) || std::signbit(y.getSampleFrequency()) ||
        y.getNumIterationProcessingAGC() != 0 || y.getNumIterationIgnoredPostAGC() != 0x100000009ULL ||
        y.getMaxExtensionDuration().count() != INT64_MAX - 1) return 0;
    if (b.getIntervalStart().count() != -1 || b.getIntervalID() != 42 ||
        b.getIntervalStartingGap().count() != 12 || b.getSequence().getDuration().count() != -13 ||
        b.getSequenceRepeatCount() != 2 || b.getCalDuration().count() != -14 ||
        b.getIntervalEndingGap().count() != 15 || b.getPhaseCoherenceWithPrior() ||
        b.getIterationsPerSignal() != 3 || !std::isnan(b.getMaxDataRateBps()) ||
        !std::isinf(b.getMaxSampleRateHZ()) || b.getJobDetailsID() != 43 ||
        !b.getSequence().getRxEvents().empty()) return 0;
    for (const auto& interval : latest_intervals) {
        if (interval.getApplicableElementGroups().size() != 0 || interval.getEndpoints().size() != 0 ||
            !interval.getStabPoints().empty() || !interval.getLfCommands().empty() ||
            interval.getJobIntervalStatusEnable() != (enabled ? (&interval == &a ?
                rfmel::JobIntervalStatusEnable::Always : rfmel::JobIntervalStatusEnable::OnException) :
                rfmel::JobIntervalStatusEnable::Never) ||
            !interval.getActivityId().empty() || interval.getTxPowerModeID() != 0 ||
            interval.getExecutionType() != rfmel::ExecutionType::Normal ||
            !interval.getModulations().empty() || !interval.getSequence().getTxEvents().empty()) return 0;
        for (const auto& event : interval.getSequence().getRxEvents()) {
            if (!pulse_defaults(event) || event.getDirection() != rfmel::JobEvent::Direction::Receive ||
                !event.getPolarization().empty() || event.getPolarizationBeemSteerCorrection() ||
                event.getPhaseOffset() != 0 || event.getStabPointIndex() != 0 || !event.getWeights().empty() ||
                event.getExecutionType() != rfmel::ExecutionType::Normal ||
                event.getEventTerminationType() != rfmel::JobEvent::EventTerminationType::InhibitEvent ||
                event.getAllowDelayStart() || event.getIterationHoldCount() != 0 ||
                event.getIterationTerminationCount() != 0 || event.getChannelizationEnabled() ||
                !event.getApplicableRxElementGroups().empty()) return 0;
        }
    }
    return 1;
}
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_job_interval_fidelity(void)
{ return interval_fidelity(false); }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_job_interval_fidelity_v2(void)
{ return interval_fidelity(true); }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_job_interval_fidelity_v3(void)
{
    std::lock_guard lock{interval_mutex};
    if (latest_intervals.size() != 2) return 0;
    const auto& a = latest_intervals[0];
    const auto& b = latest_intervals[1];
    const auto& events = a.getSequence().getRxEvents();
    if (a.getIntervalID() != 0x10203040U || a.getIntervalStart().count() != 0 ||
        a.getIntervalStartingGap().count() != -111 || a.getSequence().getDuration().count() != 9876543210123LL ||
        a.getSequenceRepeatCount() != 0x100000003ULL || a.getCalDuration().count() != 222 ||
        a.getIntervalEndingGap().count() != -333 || !a.getPhaseCoherenceWithPrior() ||
        a.getIterationsPerSignal() != 0x100000005ULL || a.getMaxDataRateBps() != 123456789.25 ||
        a.getMaxSampleRateHZ() != 2500000.5 || a.getJobDetailsID() != 0xabcdef01U ||
        a.getStabPoints().size() != 4 || b.getStabPoints().size() != 2 || events.size() != 2 ||
        !b.getSequence().getRxEvents().empty()) return 0;
    try {
        const unsigned kinds[]{0, 2, 3, 3};
        for (unsigned i = 0; i < 4; ++i) check_f2_point(a.getStabPoints()[i], kinds[i]);
        check_f2_point(b.getStabPoints()[0], 1);
        check_f2_point(b.getStabPoints()[1], 4);
    } catch (...) { return 0; }
    const auto& x = events[0]; const auto& y = events[1];
    if (x.getEventID() != 0x80000001U || x.getElementGroupLabel() != "rx/µ-main" ||
        x.getStart().count() != -123 || x.getDuration().count() != 456789 ||
        x.getCenterFrequency() != 987654321.125 || x.getSampleFrequency() != 2000000.5 ||
        x.getNumIterationProcessingAGC() != 0x100000007ULL || x.getNumIterationIgnoredPostAGC() != 3 ||
        x.getMaxExtensionDuration().count() != -999 || x.getStabPointIndex() != 1 ||
        x.getApplicableRxElementGroups() != std::vector<size_t>{2, 0, 2} ||
        y.getEventID() != UINT32_MAX || y.getElementGroupLabel() != "β-secondary" ||
        y.getStart().count() != 777 || y.getDuration().count() != -888 ||
        y.getCenterFrequency() != 0 || !std::signbit(y.getCenterFrequency()) ||
        !std::isinf(y.getSampleFrequency()) || std::signbit(y.getSampleFrequency()) ||
        y.getNumIterationProcessingAGC() != 0 || y.getNumIterationIgnoredPostAGC() != 0x100000009ULL ||
        y.getMaxExtensionDuration().count() != INT64_MAX - 1 || y.getStabPointIndex() != 999 ||
        y.getApplicableRxElementGroups() != std::vector<size_t>{7, 7, 1}) return 0;
    if (b.getIntervalStart().count() != -1 || b.getIntervalID() != 42 ||
        b.getIntervalStartingGap().count() != 12 || b.getSequence().getDuration().count() != -13 ||
        b.getSequenceRepeatCount() != 2 || b.getCalDuration().count() != -14 ||
        b.getIntervalEndingGap().count() != 15 || b.getPhaseCoherenceWithPrior() ||
        b.getIterationsPerSignal() != 3 || !std::isnan(b.getMaxDataRateBps()) ||
        !std::isinf(b.getMaxSampleRateHZ()) || b.getJobDetailsID() != 43) return 0;
    const char *mode = std::getenv("AMS_MEL_TEST_F4_STATUS");
    const bool enabled = mode && std::strcmp(mode, "enabled") == 0;
    for (const auto& interval : latest_intervals) {
        if (interval.getJobIntervalStatusEnable() != (enabled ? (&interval == &a ?
            rfmel::JobIntervalStatusEnable::Always : rfmel::JobIntervalStatusEnable::OnException) :
            rfmel::JobIntervalStatusEnable::Never) || interval.getApplicableElementGroups().size() != 0 ||
            interval.getEndpoints().size() != 0 || !interval.getLfCommands().empty() ||
            !interval.getActivityId().empty() || interval.getTxPowerModeID() != 0 ||
            !interval.getModulations().empty() || !interval.getSequence().getTxEvents().empty()) return 0;
    }
    for (const auto& interval : latest_intervals) {
        if (interval.getExecutionType() != rfmel::ExecutionType::Normal) return 0;
        for (const auto& event : interval.getSequence().getRxEvents()) {
            if (!event.getPolarization().empty() || event.getPolarizationBeemSteerCorrection() ||
                event.getPhaseOffset() != 0 || !event.getWeights().empty() ||
                event.getExecutionType() != rfmel::ExecutionType::Normal ||
                event.getEventTerminationType() != rfmel::JobEvent::EventTerminationType::InhibitEvent ||
                event.getAllowDelayStart() || event.getIterationHoldCount() != 0 ||
                event.getIterationTerminationCount() != 0 || event.getChannelizationEnabled()) return 0;
        }
    }
    return 1;
}
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_job_spatial_boundary(void)
{
    std::lock_guard lock{interval_mutex};
    if (latest_intervals.size() != 1 || !latest_intervals[0].getLfCommands().empty() || !latest_intervals[0].getStabPoints().empty() ||
        latest_intervals[0].getSequence().getRxEvents().size() != 1) return 0;
    const auto& event = latest_intervals[0].getSequence().getRxEvents()[0];
    return event.getStabPointIndex() == SIZE_MAX &&
        event.getApplicableRxElementGroups() == std::vector<size_t>{SIZE_MAX, 0, SIZE_MAX};
}
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_job_spatial_safe_defaults(void)
{
    std::lock_guard lock{interval_mutex};
    if (latest_intervals.size() != 1 || !latest_intervals[0].getLfCommands().empty() || !latest_intervals[0].getStabPoints().empty() ||
        latest_intervals[0].getSequence().getRxEvents().size() != 1) return 0;
    const auto& interval = latest_intervals[0];
    const auto& event = interval.getSequence().getRxEvents()[0];
    return interval.getIntervalID() == 1 && interval.getSequence().getDuration().count() == 2 &&
        interval.getJobIntervalStatusEnable() == rfmel::JobIntervalStatusEnable::Never &&
        event.getStabPointIndex() == 0 && event.getApplicableRxElementGroups().empty();
}
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_job_start_boundary(void)
{
    std::lock_guard lock{interval_mutex};
    if (latest_intervals.size() != 4) return 0;
    const std::int64_t starts[]{0, 1, -1, INT64_MAX};
    for (std::size_t i = 0; i < 4; ++i)
        if (latest_intervals[i].getIntervalStart().count() != starts[i]) return 0;
    return 1;
}
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_status_registrations(void)
{ return status_registrations.load(); }
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_status_emit(
    unsigned completion, unsigned trigger, unsigned kind, unsigned id)
{
    IntervalCallback copy;
    const IntervalCallback *reference;
    {
        std::lock_guard lock{status_mutex};
        copy = saved_status_copy; reference = saved_status_reference;
    }
    const auto& target = reference ? *reference : copy;
    if (!target) return 0;
    auto payload = status_payload(completion, trigger, kind, id);
    target(payload);
    payload.clearJobEventLog(); payload.setActivityId({}); payload.setJobIntervalID(0);
    return 1;
}
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_status_mode(unsigned index)
{
    std::lock_guard lock{interval_mutex};
    return index < latest_intervals.size() ?
        static_cast<unsigned>(latest_intervals[index].getJobIntervalStatusEnable()) : 99U;
}

/* F5 test-only independent observations of the copied provider payload. */
extern "C" __attribute__((visibility("default"))) uint64_t mock_rf_f5_scalar(unsigned interval, unsigned event, unsigned field)
{
    std::lock_guard lock{interval_mutex};
    const auto& i = latest_intervals.at(interval);
    if (field == 0) return i.getTxPowerModeID();
    if (field == 1) return static_cast<unsigned>(i.getExecutionType());
    if (field == 2) return i.getActivityId().size();
    if (field == 3) return i.getStabPoints().size();
    const auto& e = i.getSequence().getRxEvents().at(event);
    switch (field) {
    case 4: return e.getPolarization().size();
    case 5: return e.getPolarizationBeemSteerCorrection();
    case 6: return static_cast<unsigned>(e.getExecutionType());
    case 7: return static_cast<unsigned>(e.getEventTerminationType());
    case 8: return e.getAllowDelayStart();
    case 9: return e.getIterationHoldCount();
    case 10: return e.getIterationTerminationCount();
    case 11: return e.getChannelizationEnabled();
    case 12: return e.getStabPointIndex();
    case 13: return e.getApplicableRxElementGroups().size();
    case 14: return e.getWeights().empty();
    default: return UINT64_MAX;
    }
}
extern "C" __attribute__((visibility("default"))) double mock_rf_f5_double(unsigned interval, unsigned event, unsigned vector, unsigned component)
{
    std::lock_guard lock{interval_mutex};
    const auto& e = latest_intervals.at(interval).getSequence().getRxEvents().at(event);
    return component == 4 ? e.getPhaseOffset() : e.getPolarization().at(vector).at(component);
}
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_f5_byte(unsigned interval, unsigned index)
{
    std::lock_guard lock{interval_mutex};
    return latest_intervals.at(interval).getActivityId().at(index);
}

extern "C" __attribute__((visibility("default"))) unsigned mock_rf_f5_safe_fidelity(void)
{
    std::lock_guard lock{interval_mutex};
    const char *value = std::getenv("AMS_MEL_TEST_F5_POLARIZATIONS");
    if (!value || latest_intervals.size() != 1) return 0;
    const unsigned count = static_cast<unsigned>(std::strtoul(value, nullptr, 10));
    const auto& i = latest_intervals[0];
    if (i.getSequence().getRxEvents().size() != 1) return 0;
    const auto& e = i.getSequence().getRxEvents()[0];
    if (e.getPolarization().size() != count || !e.getWeights().empty() ||
        !i.getModulations().empty() || !i.getLfCommands().empty() || i.getEndpoints().size() != 0) return 0;
    if (!count) return i.getTxPowerModeID() == 0 && i.getActivityId().empty() &&
        i.getExecutionType() == rfmel::ExecutionType::Normal && i.getStabPoints().empty() &&
        !e.getPolarizationBeemSteerCorrection() && e.getPhaseOffset() == 0 &&
        e.getExecutionType() == rfmel::ExecutionType::Normal &&
        e.getEventTerminationType() == rfmel::JobEvent::EventTerminationType::InhibitEvent &&
        !e.getAllowDelayStart() && !e.getIterationHoldCount() && !e.getIterationTerminationCount() &&
        !e.getChannelizationEnabled();
    for (unsigned p = 0; p < count; ++p) {
        const auto& v = e.getPolarization()[p];
        if (v[0] != p + 1 || v[1] != 0 || !std::signbit(v[1]) || v[2] != 2.25 || v[3] != -3.5) return 0;
    }
    return i.getTxPowerModeID() == 0xdeadbeefU &&
        i.getActivityId() == std::vector<uint8_t>{0, 0xff, 0x80, 0, 0x7f} &&
        i.getExecutionType() == rfmel::ExecutionType::Conditional && i.getStabPoints().size() == 1 &&
        e.getPolarizationBeemSteerCorrection() && e.getPhaseOffset() == 0 && std::signbit(e.getPhaseOffset()) &&
        e.getExecutionType() == rfmel::ExecutionType::Conditional &&
        e.getEventTerminationType() == rfmel::JobEvent::EventTerminationType::CancelEvent &&
        e.getAllowDelayStart() && e.getIterationHoldCount() == SIZE_MAX &&
        e.getIterationTerminationCount() == 0x8000000000000000ULL && e.getChannelizationEnabled() &&
        e.getStabPointIndex() == 999 && e.getApplicableRxElementGroups() == std::vector<size_t>{2, 0, 2};
}

/* F6 observations use only copied provider values and their published getters. */
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_lf_defaults(void)
{
    std::lock_guard lock{interval_mutex};
    for (const auto& interval : latest_intervals)
        if (!interval.getLfCommands().empty()) return 0;
    return 1;
}
extern "C" __attribute__((visibility("default"))) int64_t mock_rf_f6_scalar(unsigned i, unsigned e, unsigned field)
{
    std::lock_guard lock{interval_mutex};
    const auto& s = latest_intervals.at(i).getSequence().getRxEvents().at(e).getPulseDetectionSettings();
    switch (field) {
    case 0: return static_cast<unsigned>(s.getReference());
    case 1: return s.getLeadingEdgeMofN().getm();
    case 2: return s.getLeadingEdgeMofN().getn();
    case 3: return s.getTrailingEdgeMofN().getm();
    case 4: return s.getTrailingEdgeMofN().getn();
    case 5: return s.getMinPulseWidth().count();
    case 6: return static_cast<unsigned>(s.getTimetagAmplitudeThreshold());
    case 7: return static_cast<int64_t>(s.getThresholds().size());
    default: return -1;
    }
}
extern "C" __attribute__((visibility("default"))) double mock_rf_f6_double(unsigned i, unsigned e, unsigned t, unsigned edge)
{
    std::lock_guard lock{interval_mutex};
    static unsigned revision = std::numeric_limits<unsigned>::max(), cached_i = std::numeric_limits<unsigned>::max(), cached_e = std::numeric_limits<unsigned>::max();
    static std::vector<rfmel::PulseDetectionThreshold> values;
    if (revision != job_add_calls.load() || cached_i != i || cached_e != e) {
        values = latest_intervals.at(i).getSequence().getRxEvents().at(e).getPulseDetectionSettings().getThresholds();
        revision = job_add_calls.load(); cached_i = i; cached_e = e;
    }
    return edge ? values.at(t).getTrailingEdgeDb() : values.at(t).getleadingEdgeDb();
}
extern "C" __attribute__((visibility("default"))) unsigned mock_rf_f6_defaults(void)
{
    std::lock_guard lock{interval_mutex};
    for (const auto& i : latest_intervals) if (!i.getLfCommands().empty()) return 0;
    for (const auto& i : latest_intervals) for (const auto& e : i.getSequence().getRxEvents()) {
        const auto& s = e.getPulseDetectionSettings();
        if (s.getReference() != rfmel::PulseDetectionThresholdReference::DBQ ||
            s.getLeadingEdgeMofN().getm() || s.getLeadingEdgeMofN().getn() ||
            s.getTrailingEdgeMofN().getm() || s.getTrailingEdgeMofN().getn() ||
            s.getMinPulseWidth().count() ||
            s.getTimetagAmplitudeThreshold() != rfmel::PulseDetectionTimeTagAmplitudeThreshold::TIMETAG_50_PERCENT ||
            !s.getThresholds().empty()) return 0;
    }
    return 1;
}

extern "C" __attribute__((visibility("default"))) uint64_t mock_rf_f7_value(
    unsigned i, unsigned c, unsigned w, unsigned field)
{
    std::lock_guard lock{interval_mutex};
    const auto& commands = latest_intervals.at(i).getLfCommands();
    if (field == 0) return commands.size();
    const auto& command = commands.at(c);
    if (field == 1) return command.getLfType();
    if (field == 2) return command.getLfInstance();
    const auto& writes = command.getLfAddrValues();
    if (field == 3) return writes.size();
    if (field == 4) return writes.at(w).getLfAddress();
    return writes.at(w).getLfValue();
}

extern "C" __attribute__((visibility("default"))) uint64_t mock_rf_f8_value(
    unsigned i, unsigned index, unsigned field)
{
    std::lock_guard lock{interval_mutex};
    const auto& interval = latest_intervals.at(i);
    const auto& params = interval.getEndpointParameters();
    if (field == 0) return params.getApplicableRxElementGroups().size();
    if (field == 1) return params.getEndpoints().size();
    if (field == 2) return params.getApplicableRxElementGroups().at(index);
    if (field == 6) return interval.getEndpoints().size();
    if (field == 7) return interval.getApplicableElementGroups().size();
    const auto& endpoint = params.getEndpoints().at(index);
    if (field == 3) return endpoint.getEndpointID();
    if (field == 4) return endpoint.getStartAddress();
    return endpoint.getMaxBytes();
}

extern "C" __attribute__((visibility("default"))) int64_t mock_rf_f12_value(
    unsigned i, unsigned m, unsigned field, unsigned n)
{
    std::lock_guard lock{interval_mutex};
    const auto& interval = latest_intervals.at(i);
    if (field == 0) return static_cast<int64_t>(interval.getModulations().size());
    if (field == 5) return static_cast<int64_t>(interval.getSequence().getTxEvents().at(m).getModIndex().size());
    if (field == 6) return interval.getSequence().getTxEvents().at(m).getModIndex().at(n);
    const auto& modulation = interval.getModulations().at(m);
    if (field == 1) return std::holds_alternative<rfmel::CommonModulations>(modulation);
    const auto& common = std::get<rfmel::CommonModulations>(modulation);
    if (field == 2) {
        if (std::holds_alternative<rfmel::Tone>(common)) return 0;
        if (std::holds_alternative<rfmel::PhaseCode>(common)) return 1;
        if (std::holds_alternative<rfmel::LinearFrequencyModulation>(common)) return 2;
        return -1;
    }
    const auto& phase = std::get<rfmel::PhaseCode>(common);
    if (field == 3) return phase.getChipDuration().count();
    return static_cast<int64_t>(phase.getPhaseChipData().size());
}
extern "C" __attribute__((visibility("default"))) double mock_rf_f12_double(
    unsigned i, unsigned m, unsigned n)
{
    std::lock_guard lock{interval_mutex};
    const auto& common = std::get<rfmel::CommonModulations>(latest_intervals.at(i).getModulations().at(m));
    if (std::holds_alternative<rfmel::PhaseCode>(common))
        return std::get<rfmel::PhaseCode>(common).getPhaseChipData().at(n);
    return std::get<rfmel::LinearFrequencyModulation>(common).getFrequencyExtent();
}

extern "C" __attribute__((visibility("default"))) int64_t mock_rf_f13_value(
    unsigned i, unsigned m, unsigned field, unsigned n)
{
    std::lock_guard lock{interval_mutex};
    const auto& interval = latest_intervals.at(i);
    if (field == 0) return static_cast<int64_t>(interval.getModulations().size());
    if (field == 5) return static_cast<int64_t>(interval.getSequence().getTxEvents().at(m).getModIndex().size());
    if (field == 6) return interval.getSequence().getTxEvents().at(m).getModIndex().at(n);
    const auto& modulation = interval.getModulations().at(m);
    if (field == 1) return std::holds_alternative<rfmel::CommonModulations>(modulation);
    const auto& common = std::get<rfmel::CommonModulations>(modulation);
    if (field == 2) {
        if (std::holds_alternative<rfmel::Tone>(common)) return 0;
        if (std::holds_alternative<rfmel::PhaseCode>(common)) return 1;
        if (std::holds_alternative<rfmel::LinearFrequencyModulation>(common)) return 2;
        if (std::holds_alternative<rfmel::OnOffKeying>(common)) return 3;
        if (std::holds_alternative<rfmel::CpfskPulse>(common)) return 4;
        return -1;
    }
    if (std::holds_alternative<rfmel::OnOffKeying>(common)) {
        const auto& bits = std::get<rfmel::OnOffKeying>(common).getPulseEnabled();
        if (field == 4) return static_cast<int64_t>(bits.size());
        return bits.at(n) ? 1 : 0;
    }
    // Pinned getters are non-const. Observe an independent mutable copy.
    auto cpfsk = std::get<rfmel::CpfskPulse>(common);
    if (field == 3) return cpfsk.getChipDuration().count();
    if (field == 7) return cpfsk.getPulseDuration().count();
    if (field == 4) return static_cast<int64_t>(cpfsk.getChipData().size());
    return cpfsk.getChipData().at(n) ? 1 : 0;
}
extern "C" __attribute__((visibility("default"))) double mock_rf_f13_double(unsigned i, unsigned m)
{
    std::lock_guard lock{interval_mutex};
    auto cpfsk = std::get<rfmel::CpfskPulse>(std::get<rfmel::CommonModulations>(
        latest_intervals.at(i).getModulations().at(m)));
    return cpfsk.getFrequencyOffset();
}
extern "C" __attribute__((visibility("default"))) uint64_t mock_rf_f16_value(
    unsigned i, unsigned m, unsigned field)
{
    std::lock_guard lock{interval_mutex};
    if (field >= 7) {
        const auto& interval = latest_intervals.at(i);
        if (field == 7) return interval.getSequence().getTxEvents().at(m).getModIndex().size();
        if (field >= 8) return static_cast<uint64_t>(interval.getSequence().getTxEvents().at(m).getModIndex().at(field - 8));
    }
    const auto& outer = latest_intervals.at(i).getModulations().at(m);
    if (field == 0) return std::holds_alternative<rfmel::WaveformStream>(outer);
    const auto& value = std::get<rfmel::WaveformStream>(outer);
    switch (field) {
    case 1: return value.getEndpointID();
    case 2: return value.getStartAddress();
    case 3: return value.getNumBytes();
    case 4: return static_cast<uint64_t>(value.getSampleFormat());
    case 5: return static_cast<uint64_t>(value.getItemFormat());
    case 6: return static_cast<uint64_t>(value.getRepeatMode());
    default: return 0;
    }
}
/* Typed observation only for fixtures that definitively supplied Bytes.
 * Presence/absence is qualified separately by adapter setter traces. */
extern "C" __attribute__((visibility("default"))) int64_t mock_rf_f17_value(
    unsigned i, unsigned operation, unsigned n)
{
    if (operation == 10) return job_add_calls.load();
    std::lock_guard lock{interval_mutex};
    using Bytes = std::vector<std::uint8_t>;
    const auto& interval = latest_intervals.at(i);
    if (operation == 2) return static_cast<int64_t>(interval.getActivityId().size());
    if (operation == 3) return interval.getActivityId().at(n);
    if (operation == 5) return interval.getIntervalID();
    if (operation == 6) return static_cast<int64_t>(interval.getSequence().getRxEvents().size());
    if (operation == 7) return static_cast<int64_t>(interval.getSequence().getTxEvents().size());
    if (operation == 20) {
        const auto& buffer = std::get<rfmel::WaveformBuffer>(std::get<rfmel::CommonModulations>(
            interval.getModulations().at(n)));
        const auto& owner = std::get<rfmel::ComplexI8VecPtr>(buffer.getTxSamples());
        return owner && buffer.getFormat() == rfmel::DataSampleFormat::ComplexCartesian &&
            owner->size() == 1 && owner->at(0).real() == 1 && owner->at(0).imag() == -2;
    }
    if (operation == 21) {
        const auto& waveform = std::get<rfmel::CustomWaveform>(std::get<rfmel::CommonModulations>(
            interval.getModulations().at(n)));
        auto profile = waveform.getWaveformProfiles().at(0);
        return waveform.getWaveformProfiles().size() == 1 &&
            profile.getChipDuration().count() == 37 && profile.getPhaseDeg() == -23.5 &&
            profile.getUpdatePhase();
    }
    if (operation == 22) {
        const auto& phase = std::get<rfmel::PhaseCode>(std::get<rfmel::CommonModulations>(
            interval.getModulations().at(n)));
        return phase.getChipDuration().count() == -37;
    }
    if (operation == 23 || operation == 24) {
        const auto& event = operation == 23 ?
            static_cast<const rfmel::JobEvent&>(interval.getSequence().getRxEvents().at(n)) :
            static_cast<const rfmel::JobEvent&>(interval.getSequence().getTxEvents().at(n));
        return event.getPhaseOffset() == (operation == 23 ? 3.25 : -0.75) &&
            event.getPolarization().size() == 1 && event.getPolarization().at(0).at(0) == 1 &&
            event.getPolarization().at(0).at(1) == -2 && event.getPolarization().at(0).at(2) == 3 &&
            event.getPolarization().at(0).at(3) == -4;
    }
    const auto& bytes = interval.getUserDefinedContextData<Bytes>()->get();
    if (operation == 0) return static_cast<int64_t>(bytes.size());
    if (operation == 1) return bytes.at(n);
    if (operation == 8) {
        latest_intervals.at(i).getUserDefinedContextData<Bytes>()->get().at(0) ^= 0xff;
        return 1;
    }
    if (operation == 9) {
        const auto& other = latest_intervals.at(n).getUserDefinedContextData<Bytes>()->get();
        return bytes.data() != other.data();
    }
    auto copy = interval;
    auto& copied_bytes = copy.getUserDefinedContextData<Bytes>()->get();
    if (!copied_bytes.empty()) copied_bytes.at(0) ^= 0xff;
    return copy.getUserDefinedContextData<Bytes>()->get() != bytes;
}
extern "C" __attribute__((visibility("default"))) int64_t mock_rf_f15_owner(
    unsigned operation, unsigned i, unsigned m, unsigned s, int value)
{
    std::lock_guard lock{interval_mutex};
    if (operation == 0) {
        const auto& buffer = std::get<rfmel::WaveformBuffer>(std::get<rfmel::CommonModulations>(
            latest_intervals.at(i).getModulations().at(m)));
        f15_retained.push_back(buffer);
        std::visit([](const auto& owner) {
            using Pointer = std::decay_t<decltype(owner)>;
            if constexpr (std::is_same_v<Pointer, rfmel::ComplexI8VecPtr>) f15_weak_i8 = owner;
            else f15_weak_i16 = owner;
        }, buffer.getTxSamples());
        return 1;
    }
    if (operation == 1) {
        std::visit([&](const auto& owner) {
            using Component = decltype(owner->at(s).real());
            owner->at(s).real(static_cast<Component>(value));
        }, f15_retained.at(m).getTxSamples());
        return 1;
    }
    if (operation == 2) return std::visit([&](const auto& owner) -> int64_t {
        return owner->at(s).real();
    }, f15_retained.at(m).getTxSamples());
    if (operation == 3) { latest_intervals.clear(); return 1; }
    if (operation == 4) { f15_retained.clear(); return 1; }
    if (operation == 5) return f15_weak_i8.expired();
    if (operation == 6) return f15_weak_i16.expired();
    throw std::out_of_range{"F15 ownership operation"};
}
extern "C" __attribute__((visibility("default"))) int64_t mock_rf_f15_value(
    unsigned i, unsigned m, unsigned s, unsigned field)
{
    std::lock_guard lock{interval_mutex};
    const auto& interval = latest_intervals.at(i);
    if (field == 8) return static_cast<int64_t>(interval.getSequence().getTxEvents().at(m).getModIndex().size());
    if (field == 9) return interval.getSequence().getTxEvents().at(m).getModIndex().at(s);
    if (field == 10) return interval.getSequence().getTxEvents().at(m).getEventID();
    if (field == 11) return std::holds_alternative<rfmel::CustomWaveform>(
        std::get<rfmel::CommonModulations>(interval.getModulations().at(m)));
    if (field == 12) return std::get<rfmel::PhaseCode>(
        std::get<rfmel::CommonModulations>(interval.getModulations().at(m))).getChipDuration().count();
    if (field == 13) {
        const auto& tx = interval.getSequence().getTxEvents().at(m);
        return tx.getPhaseOffset() == -0.75 && tx.getPolarization().size() == 1 &&
            tx.getPolarization().at(0).at(0) == 1 && tx.getPolarization().at(0).at(1) == -2 &&
            tx.getPolarization().at(0).at(2) == 3 && tx.getPolarization().at(0).at(3) == -4;
    }
    if (field == 14) {
        const auto& rx = interval.getSequence().getRxEvents().at(m);
        return rx.getPhaseOffset() == 3.25 && rx.getPolarization().size() == 1 &&
            rx.getPolarization().at(0).at(0) == 1 && rx.getPolarization().at(0).at(1) == -2 &&
            rx.getPolarization().at(0).at(2) == 3 && rx.getPolarization().at(0).at(3) == -4;
    }
    const auto& outer = latest_intervals.at(i).getModulations().at(m);
    if (field == 0) return std::holds_alternative<rfmel::CommonModulations>(outer);
    const auto& inner = std::get<rfmel::CommonModulations>(outer);
    if (field == 1) return std::holds_alternative<rfmel::WaveformBuffer>(inner);
    const auto& buffer = std::get<rfmel::WaveformBuffer>(inner);
    if (field == 2) return static_cast<int64_t>(buffer.getFormat());
    if (field == 3) return std::holds_alternative<rfmel::ComplexI8VecPtr>(buffer.getTxSamples()) ? 8 : 16;
    return std::visit([&](const auto& owner) -> int64_t {
        if (field == 4) return !!owner;
        if (field == 5) return static_cast<int64_t>(owner->size());
        if (field == 6) return owner->at(s).real();
        if (field == 7) return owner->at(s).imag();
        throw std::out_of_range{"F15 observer field"};
    }, buffer.getTxSamples());
}
extern "C" __attribute__((visibility("default"))) int64_t mock_rf_f14_value(
    unsigned i, unsigned m, unsigned p, unsigned s, unsigned field)
{
    std::lock_guard lock{interval_mutex};
    const auto& outer = latest_intervals.at(i).getModulations().at(m);
    if (field == 0) return std::holds_alternative<rfmel::CommonModulations>(outer);
    const auto& inner = std::get<rfmel::CommonModulations>(outer);
    if (field == 1) return std::holds_alternative<rfmel::CustomWaveform>(inner);
    const auto& waveform = std::get<rfmel::CustomWaveform>(inner);
    if (field == 2) return static_cast<int64_t>(waveform.getWaveformProfiles().size());
    if (field == 3) return static_cast<int64_t>(waveform.getEventWaveformProfilePattern().size());
    if (field == 4) return static_cast<int64_t>(waveform.getEventWaveformProfilePattern().at(p).getWaveformProfilePattern().size());
    if (field == 5 || field == 6) {
        const auto& step = waveform.getEventWaveformProfilePattern().at(p).getWaveformProfilePattern().at(s);
        return field == 5 ? step.getNumChipIterations() : step.getWaveformProfileIndex();
    }
    auto profile = waveform.getWaveformProfiles().at(p);
    switch (field) {
        case 7: return profile.getChipDuration().count();
        case 8: return profile.getUpdatePhase();
        case 9: return profile.getUpdateDeltaPhase();
        case 10: return profile.getUpdateFrequencyOffset();
        case 11: return profile.getUpdateDeltaFrequency();
        case 12: return profile.getUpdateFrequencySlope();
        case 13: return profile.getUpdateAmplitudeFactor();
        default: throw std::out_of_range{"F14 observer field"};
    }
}
extern "C" __attribute__((visibility("default"))) double mock_rf_f14_double(
    unsigned i, unsigned m, unsigned p, unsigned field)
{
    std::lock_guard lock{interval_mutex};
    auto profile = std::get<rfmel::CustomWaveform>(std::get<rfmel::CommonModulations>(
        latest_intervals.at(i).getModulations().at(m))).getWaveformProfiles().at(p);
    switch (field) {
        case 0: return profile.getPhaseDeg();
        case 1: return profile.getDeltaPhaseDeg();
        case 2: return profile.getFrequencyOffsetHz();
        case 3: return profile.getDeltaFrequencyHz();
        case 4: return profile.getFrequencySlopeHzSec();
        case 5: return profile.getAmplitudeFactor();
        default: throw std::out_of_range{"F14 observer field"};
    }
}

extern "C" __attribute__((visibility("default"))) uint64_t mock_rf_f10_value(
    unsigned i, unsigned e, unsigned field, unsigned g)
{
    std::lock_guard lock{interval_mutex};
    const auto& sequence = latest_intervals.at(i).getSequence();
    const auto& events = sequence.getTxEvents();
    if (field == 0) return events.size();
    if (field == 1) return sequence.getRxEvents().size();
    if (field == 14) return sequence.getRxEvents().at(e).getEventID();
    if (field == 15) return latest_intervals.at(i).getIntervalID();
    if (field == 16) return static_cast<uint64_t>(latest_intervals.at(i).getIntervalStart().count());
    const auto& event = events.at(e);
    if (field == 2) return event.getEventID();
    if (field == 3) return event.getStabPointIndex();
    if (field == 4) return event.getApplicableTxElementGroups().size();
    if (field == 5) return event.getApplicableTxElementGroups().at(g);
    if (field == 6) return static_cast<uint64_t>(event.getStart().count());
    if (field == 7) return static_cast<uint64_t>(event.getDuration().count());
    if (field == 8) return static_cast<uint64_t>(event.getRiseDuration().count());
    if (field == 9) return static_cast<uint64_t>(event.getFallDuration().count());
    if (field == 10) return event.getModIndex() == std::vector<int>{-1};
    if (field == 11) return event.getWeights().empty();
    if (field == 12) return event.getElementGroupLabel().size();
    return static_cast<unsigned char>(event.getElementGroupLabel().at(g));
}
extern "C" __attribute__((visibility("default"))) double mock_rf_f10_double(
    unsigned i, unsigned e, unsigned field)
{
    std::lock_guard lock{interval_mutex};
    const auto& event = latest_intervals.at(i).getSequence().getTxEvents().at(e);
    return field == 0 ? event.getCenterFrequency() : event.getTxAtten_dB();
}
extern "C" __attribute__((visibility("default"))) uint64_t mock_rf_f11_value(
    unsigned i, unsigned e, unsigned field)
{
    std::lock_guard lock{interval_mutex};
    const auto& event = latest_intervals.at(i).getSequence().getTxEvents().at(e);
    switch (field) {
    case 0: return event.getPolarization().size();
    case 1: return event.getPolarizationBeemSteerCorrection();
    case 2: return static_cast<uint64_t>(event.getExecutionType());
    case 3: return static_cast<uint64_t>(event.getEventTerminationType());
    case 4: return event.getAllowDelayStart();
    case 5: return event.getIterationHoldCount();
    case 6: return event.getIterationTerminationCount();
    case 7: return event.getChannelizationEnabled();
    case 9: {
        const auto& pd = event.getPulseDetectionSettings();
        return pd.getReference() == rfmel::PulseDetectionSettings{}.getReference() &&
            pd.getLeadingEdgeMofN().getm() == 0 && pd.getLeadingEdgeMofN().getn() == 0 &&
            pd.getTrailingEdgeMofN().getm() == 0 && pd.getTrailingEdgeMofN().getn() == 0 &&
            pd.getMinPulseWidth().count() == 0 &&
            pd.getTimetagAmplitudeThreshold() == rfmel::PulseDetectionSettings{}.getTimetagAmplitudeThreshold() &&
            pd.getThresholds().empty();
    }
    default: return event.getDirection() == rfmel::JobEvent::Direction::Transmit;
    }
}
extern "C" __attribute__((visibility("default"))) double mock_rf_f11_double(
    unsigned i, unsigned e, unsigned vector, unsigned component)
{
    std::lock_guard lock{interval_mutex};
    const auto& event = latest_intervals.at(i).getSequence().getTxEvents().at(e);
    if (component == 4) return event.getPhaseOffset();
    const auto& stokes = event.getPolarization().at(vector);
    return stokes.at(component);
}
/* F9 observes getEndpoints(), never treats the broken applicable-label getter
 * as a vector. Test-only lookups have no production export or header. */
extern "C" __attribute__((visibility("default"))) uint64_t mock_rf_f9_value(
    unsigned i, const char *group, const char *pipe, unsigned field)
{
    std::lock_guard lock{interval_mutex};
    const auto& map = latest_intervals.at(i).getEndpoints();
    if (field == 0) return map.size();
    for (const auto& entry : map) {
        if (entry.first == group) {
            if (field == 1) return entry.second.size();
            const auto found = entry.second.find(pipe);
            if (field == 2) return found != entry.second.end();
            return found == entry.second.end() ? 0 : found->second;
        }
    }
    return 0;
}
