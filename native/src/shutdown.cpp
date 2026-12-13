#include "internal/shutdown.hpp"
#include "internal/provider_common.hpp"

#include <pthread.h>

#include <cerrno>
#include <chrono>
#include <condition_variable>
#include <list>
#include <mutex>
#include <new>
#include <system_error>

namespace {
using Clock = std::chrono::steady_clock;

struct Worker {
    pthread_t thread{};
    bool joining{};
};

struct Lifecycle {
    std::mutex mutex;
    std::condition_variable changed;
    std::list<Worker> workers;
    std::size_t libraries{};
    bool closing{};
    bool sealed{};
    bool failed{};
};

/* Never run static destruction on a registry still reachable by a worker.
 * There is no exit handler, implicit join or synthetic provider pin. */
Lifecycle& lifecycle() noexcept
{
    alignas(Lifecycle) static unsigned char storage[sizeof(Lifecycle)];
    static auto* const value = ::new (static_cast<void*>(storage)) Lifecycle;
    return *value;
}

/* Trivial TLS intentionally remains set for the whole pthread lifetime,
 * including provider TLS and pthread-key destructors after the entry returns. */
thread_local bool completion_thread{};
thread_local unsigned provider_depth{};

void* run_completion(void* raw) noexcept
{
    completion_thread = true;
    const std::unique_ptr<ams_mel::internal::CompletionTask> task{
        static_cast<ams_mel::internal::CompletionTask*>(raw)};
    task->run();
    return nullptr;  // task captures are destroyed before pthread retirement
}

/* With the registry locked, tryjoin neither waits nor runs provider code.
 * Reap during ordinary operation too, not just at final shutdown. */
void reap_ready(Lifecycle& state) noexcept
{
    for (auto it = state.workers.begin(); it != state.workers.end();) {
        if (it->joining || pthread_equal(it->thread, pthread_self())) {
            ++it;
            continue;
        }
        const int status = pthread_tryjoin_np(it->thread, nullptr);
        if (status == 0) it = state.workers.erase(it);
        else {
            if (status != EBUSY) state.failed = true;
            ++it;
        }
    }
}

int join_until(pthread_t thread, Clock::time_point deadline) noexcept
{
    timespec limit{};
    if (clock_gettime(CLOCK_MONOTONIC, &limit) != 0) return errno;
    const auto left = deadline - Clock::now();
    if (left <= Clock::duration::zero()) return ETIMEDOUT;
    const auto seconds = std::chrono::duration_cast<std::chrono::seconds>(left);
    const auto nanos = std::chrono::duration_cast<std::chrono::nanoseconds>(left - seconds);
    limit.tv_sec += static_cast<time_t>(seconds.count());
    limit.tv_nsec += static_cast<long>(nanos.count());
    if (limit.tv_nsec >= 1'000'000'000L) {
        ++limit.tv_sec;
        limit.tv_nsec -= 1'000'000'000L;
    }
    return pthread_clockjoin_np(thread, nullptr, CLOCK_MONOTONIC, &limit);
}

} // namespace

namespace ams_mel::internal {

LibraryObligation::LibraryObligation()
{
    auto& state = lifecycle();
    std::lock_guard lock{state.mutex};
    if (state.closing) throw LoadAdmissionClosed{};
    ++state.libraries;
}

LibraryObligation::~LibraryObligation()
{
    auto& state = lifecycle();
    std::lock_guard lock{state.mutex};
    --state.libraries;
    state.changed.notify_all();
}

ProviderCallScope::ProviderCallScope() noexcept { ++provider_depth; }
ProviderCallScope::~ProviderCallScope() { --provider_depth; }

void record_unload_failure() noexcept
{
    auto& state = lifecycle();
    std::lock_guard lock{state.mutex};
    state.failed = true;
    state.changed.notify_all();
}

void launch_completion(std::unique_ptr<CompletionTask> task)
{
    auto& state = lifecycle();
    std::lock_guard lock{state.mutex};
    if (state.sealed) throw LoadAdmissionClosed{};
    reap_ready(state);
    /* Reserve the entry before the worker can run. Even a worker which has
     * not been scheduled belongs to the registry; failure rolls back both
     * allocations without running the callable. */
    auto& worker = state.workers.emplace_back();
    auto* const input = task.release();
    const int status = pthread_create(&worker.thread, nullptr, run_completion, input);
    if (status != 0) {
        state.workers.pop_back();
        task.reset(input);
        throw std::system_error{status, std::generic_category(), "completion worker launch"};
    }
}

} // namespace ams_mel::internal

extern "C" ams_mel_status_t ams_mel_shutdown(
    std::uint32_t timeout_ms, char* diagnostic, std::size_t capacity,
    std::size_t* required) noexcept
{
    using ams_mel::internal::clear_diagnostic;
    using ams_mel::internal::write_diagnostic;
    clear_diagnostic(diagnostic, capacity, required);
    if (!diagnostic && capacity != 0U) return AMS_MEL_INVALID_ARGUMENT;
    if (completion_thread || provider_depth != 0U) {
        write_diagnostic("shutdown cannot run on a completion worker or provider stack",
                         diagnostic, capacity, required);
        return AMS_MEL_INVALID_ARGUMENT;
    }
    try {
        const auto deadline = Clock::now() + std::chrono::milliseconds{timeout_ms};
        auto& state = lifecycle();
        std::unique_lock lock{state.mutex};
        state.closing = true;
        for (;;) {
            reap_ready(state);
            if (state.failed) break;
            if (state.libraries == 0 && state.workers.empty()) {
                state.sealed = true;
                return AMS_MEL_OK;
            }
            if (Clock::now() >= deadline) {
                write_diagnostic(state.libraries != 0
                        ? "provider loader references are still outstanding (possibly retained)"
                        : "completion workers have not retired",
                    diagnostic, capacity, required);
                return AMS_MEL_TIMEOUT;
            }
            if (state.libraries != 0 || state.workers.front().joining) {
                state.changed.wait_until(lock, deadline);
                continue;
            }
            // One waiter owns this join. Others keep their own deadlines.
            const auto worker = state.workers.begin();
            worker->joining = true;
            lock.unlock();
            const int status = join_until(worker->thread, deadline);
            lock.lock();
            if (status == 0) state.workers.erase(worker);
            else {
                worker->joining = false;
                if (status != ETIMEDOUT) state.failed = true;
            }
            state.changed.notify_all();
        }
    } catch (...) {
        // No exception crosses the C ABI.
    }
    write_diagnostic("provider unload or worker retirement could not be established",
                     diagnostic, capacity, required);
    return AMS_MEL_INTERNAL_ERROR;
}
