#pragma once

#include <ams_mel/abi.h>

#include <atomic>
#include <cstdint>
#include <memory>
#include <mutex>
#include <vector>

namespace ams_mel::internal {
// Owns copied values only. Producers keep weak references and serialize
// publication under their existing state lock, never waiting for a reader.
template<class Event>
class ReleaseEvents {
public:
    explicit ReleaseEvents(std::size_t capacity) : events_(capacity) {}

    void publish(const Event& event) noexcept
    {
        std::unique_lock lock{mutex_, std::try_to_lock};
        if (lock && size_ < events_.size()) {
            events_[(head_ + size_) % events_.size()] = event;
            ++size_;
        } else {
            const auto lost = lost_.load(std::memory_order_relaxed);
            if (lost != UINT64_MAX) lost_.store(lost + 1U, std::memory_order_relaxed);
        }
    }

    ams_mel_status_t poll(Event& event, std::uint64_t& lost)
    {
        std::lock_guard lock{mutex_};
        lost = lost_.load(std::memory_order_relaxed);
        if (!size_) return AMS_MEL_TIMEOUT;
        event = events_[head_];
        head_ = (head_ + 1U) % events_.size();
        --size_;
        return AMS_MEL_OK;
    }

private:
    std::mutex mutex_;
    std::vector<Event> events_;
    std::size_t head_{}, size_{};
    std::atomic<std::uint64_t> lost_{};
};
} // namespace ams_mel::internal
