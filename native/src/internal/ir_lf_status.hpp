#pragma once

#include <ams_mel/abi.h>
#include <irmel/library/health-status/LFStatus.h>
#include <atomic>
#include <condition_variable>
#include <memory>
#include <mutex>
#include <vector>

// Neither a receiver nor a queued event owns a provider reference.
struct LfStatusState {
    explicit LfStatusState(std::size_t depth);
    ~LfStatusState();
    std::mutex mutex, producer;
    std::condition_variable ready;
    std::vector<std::unique_ptr<ams_mel_ir_lf_status_event>> queue;
    std::size_t head{}, size{};
    ams_mel_ir_metadata_counters_v1 counters{};
    bool active{true}, failed{}, copying{};
    std::atomic<std::size_t> entries{};

    void receive(const ams::iface::irmel::LFStatus *) noexcept;
    void stop(bool failure = false) noexcept;
    void await_copy();
    void drain(bool failure);
};

struct ams_mel_ir_lf_status_metadata { std::shared_ptr<LfStatusState> state; };
