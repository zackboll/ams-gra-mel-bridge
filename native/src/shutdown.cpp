#include "internal/shutdown.hpp"
#include "internal/provider_common.hpp"

#include <fcntl.h>
#include <poll.h>
#include <pthread.h>
#include <sys/syscall.h>
#include <unistd.h>

#include <algorithm>
#include <cerrno>
#include <chrono>
#include <condition_variable>
#include <list>
#include <mutex>
#include <new>
#include <system_error>

namespace {
using Clock = std::chrono::steady_clock;

/* Linux 6.9 UAPI PIDFD_THREAD, spelled out because older kernel headers
 * (including the hosted CI image) lack it. An older kernel rejects the flag
 * with EINVAL, which selects the timed-join fallback. */
constexpr unsigned thread_pidfd_flag = O_EXCL;

/* NATIVE-QA-007. A record exists from before pthread_create until a
 * successful join; completion of the callable never removes it.
 *
 * `completed` is set by the worker after its callable (and the captures it
 * owns) has finished. It is not retirement: provider TLS, pthread-key
 * destructors and thread exit still follow. Only a successful join retires.
 *
 * `exit_fd` is a Linux thread pidfd (PIDFD_THREAD) which the still-running
 * worker opens for itself when it completes, so it cannot name a reused tid
 * and costs no descriptor while work is pending. The kernel reports it
 * readable only after the thread has exited and cleared its join tid. -1 means
 * unavailable (kernel older than 6.9, descriptor limit, sandbox); retirement
 * then keeps the NATIVE-QA-003 pthread_clockjoin_np wait. */
struct Worker {
    pthread_t thread{};
    ams_mel::internal::CompletionTask* task{};  // owned until the worker takes it
    int exit_fd{-1};
    bool completed{};
    bool joining{};
#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
    bool intentionally_pending{};
#endif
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

/* Raw syscall rather than glibc's pidfd_open wrapper, which would raise the
 * facade's GLIBC symbol-version requirement from 2.34 to 2.36. */
int open_exit_descriptor() noexcept
{
    const long fd = ::syscall(SYS_pidfd_open, ::gettid(), thread_pidfd_flag);
    return fd < 0 ? -1 : static_cast<int>(fd);
}

/* Erase only a successfully joined record, and release its descriptor. */
std::list<Worker>::iterator retire(Lifecycle& state, std::list<Worker>::iterator worker) noexcept
{
    if (worker->exit_fd >= 0) ::close(worker->exit_fd);
    return state.workers.erase(worker);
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
        if (status == 0) it = retire(state, it);
        else {
            if (status != EBUSY) state.failed = true;
            ++it;
        }
    }
}

void* run_completion(void* raw) noexcept
{
    completion_thread = true;
    auto& state = lifecycle();
    auto& self = *static_cast<Worker*>(raw);  // erased only after our join
    std::unique_ptr<ams_mel::internal::CompletionTask> task;
    {
        std::lock_guard lock{state.mutex};  // launch has published the record
        task.reset(std::exchange(self.task, nullptr));
    }
    task->run();
    task.reset();  // task captures are destroyed before completion is published
    const int exit_fd = open_exit_descriptor();
    std::lock_guard lock{state.mutex};
    self.exit_fd = exit_fd;
    self.completed = true;
    /* Reap siblings which have already exited (never this thread), so held
     * exit descriptors stay bounded by workers still exiting rather than by
     * every completion since the last launch. Non-blocking; no provider code. */
    reap_ready(state);
    state.changed.notify_all();
    return nullptr;
}

/* Wait, without the registry lock, until the worker's thread pidfd reports
 * kernel exit. Returns 0 when ready, ETIMEDOUT at the monotonic deadline, or
 * another errno (the caller then falls back to the timed join). ppoll measures
 * its relative timeout on CLOCK_MONOTONIC; it is recomputed from the single
 * steady_clock deadline after every interruption. */
int await_exit(int exit_fd, Clock::time_point deadline) noexcept
{
    for (;;) {
        const auto left = deadline - Clock::now();
        if (left <= Clock::duration::zero()) return ETIMEDOUT;
        const auto seconds = std::chrono::duration_cast<std::chrono::seconds>(left);
        const auto nanos = std::chrono::duration_cast<std::chrono::nanoseconds>(left - seconds);
        const timespec limit{static_cast<time_t>(seconds.count()), static_cast<long>(nanos.count())};
        pollfd watch{exit_fd, POLLIN, 0};
        const int ready = ::ppoll(&watch, 1, &limit, nullptr);
        if (ready > 0) return (watch.revents & POLLNVAL) != 0 ? EBADF : 0;
        if (ready < 0 && errno != EINTR) return errno;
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
#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
    worker.intentionally_pending = task->intentionally_pending;
#endif
    worker.task = task.release();
    /* The worker takes its task under this mutex, so it cannot observe the
     * record before pthread_create has stored the handle. */
    const int status = pthread_create(&worker.thread, nullptr, run_completion, &worker);
    if (status != 0) {
        task.reset(worker.task);
        state.workers.pop_back();
        throw std::system_error{status, std::generic_category(), "completion worker launch"};
    }
}

} // namespace ams_mel::internal

namespace {

constexpr char outstanding_loaders[] = "provider loader references are still outstanding (possibly retained)";

ams_mel_status_t shutdown_until(
    std::uint32_t timeout_ms, char* diagnostic, std::size_t capacity,
    std::size_t* required, bool wait_for_libraries) noexcept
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
            if (state.workers.empty()) {
                if (state.libraries == 0) {
                    state.sealed = true;
                    return AMS_MEL_OK;
                }
                if (!wait_for_libraries) {
                    write_diagnostic(outstanding_loaders, diagnostic, capacity, required);
                    return AMS_MEL_TIMEOUT;
                }
            }
#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
            if (!wait_for_libraries && state.libraries != 0 && !state.workers.empty() &&
                std::all_of(state.workers.begin(), state.workers.end(), [](const Worker& worker) {
                    return worker.intentionally_pending && !worker.completed;
                })) {
                write_diagnostic("provider loader references and deliberately pending test workers remain",
                                 diagnostic, capacity, required);
                return AMS_MEL_TIMEOUT;
            }
#endif
            if (Clock::now() >= deadline) {
                write_diagnostic(wait_for_libraries && state.libraries != 0
                        ? outstanding_loaders
                        : "completion workers have not retired",
                    diagnostic, capacity, required);
                return AMS_MEL_TIMEOUT;
            }
            /* Until its callable completes, a worker (even an unscheduled one)
             * has no exit descriptor; completion notifies this variable. */
            auto worker = state.workers.begin();
            while (worker != state.workers.end() && (worker->joining || !worker->completed))
                ++worker;
            /* A loader obligation still blocks success, not joining. The
             * retained graph owns its own reference, and a join does not
             * release it or run any provider cleanup. */
            if (worker == state.workers.end()) {
                state.changed.wait_until(lock, deadline);
                continue;
            }
            // One waiter owns this join. Others keep their own deadlines.
            worker->joining = true;
            const int exit_fd = worker->exit_fd;  // closed only by retire()
            lock.unlock();
            /* Prefer kernel exit readiness plus the non-blocking join, both of
             * which sanitizers model; fall back to the bounded timed join. */
            int status = exit_fd >= 0 ? await_exit(exit_fd, deadline) : EINVAL;
            if (status == 0) {
                status = pthread_tryjoin_np(worker->thread, nullptr);
                if (status == EBUSY) status = join_until(worker->thread, deadline);
            } else if (status != ETIMEDOUT) {
                status = join_until(worker->thread, deadline);
            }
            lock.lock();
            if (status == 0) retire(state, worker);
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

} // namespace

extern "C" ams_mel_status_t ams_mel_shutdown(
    std::uint32_t timeout_ms, char* diagnostic, std::size_t capacity,
    std::size_t* required) noexcept
{
    return shutdown_until(timeout_ms, diagnostic, capacity, required, true);
}

#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
/* For the shared test exit wrapper only: a retained graph does not block
 * joining, and a mock's deliberately unresolved future is not retirement.
 * Neither can establish a successful fence. */
extern "C" __attribute__((visibility("default"))) ams_mel_status_t ams_mel_test_shutdown_retained(
    std::uint32_t timeout_ms, char* diagnostic, std::size_t capacity,
    std::size_t* required) noexcept
{
    return shutdown_until(timeout_ms, diagnostic, capacity, required, false);
}
#endif
