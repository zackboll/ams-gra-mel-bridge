#pragma once

/* NATIVE-QA-002 test-only provider-unload observation. Compiled only into the
 * contract-test facade (AMS_MEL_ENABLE_TEST_FAILPOINTS); the production facade
 * contains none of this.
 *
 * The final release of a Session can run on any thread, including a detached
 * completion worker, and the provider DSO is unloaded there (dlclose). A
 * provider-recorded marker such as "library_unloaded" is written from inside
 * dlclose, so it proves only that unload STARTED, not that dlclose returned or
 * that the unloading thread stopped running. A test that exits on that marker
 * lets exit() run __run_exit_handlers concurrently with the worker's
 * __cxa_finalize and free the exit-function list the worker is still walking.
 *
 * This probe counts unload entry/return and, for a non-main unloading thread,
 * the thread's retirement. Retirement is observed by a thread_local guard whose
 * destructor runs from __call_tls_dtors after the thread function returned:
 * past that point the thread executes only libc thread teardown.
 *
 * All synchronization lives in placement-constructed static storage that is
 * never destroyed (same discipline as the IR-CAMERA-CI-002 completion probe):
 * a retiring thread can never reach a destroyed mutex or condition variable. */
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
#include <condition_variable>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <mutex>
#include <new>
#include <sys/syscall.h>
#include <unistd.h>

namespace ams_mel_test_unload {
struct State {
    std::mutex mutex;
    std::condition_variable changed;
    std::uint64_t started{};      // dlclose entered
    std::uint64_t returned{};     // dlclose returned
    std::uint64_t threads_live{}; // non-main unloading threads not yet retired
    std::uint64_t threads_retired{};
    std::uint64_t waiters{};      // threads blocked in the quiescence wait
    /* Deterministic regression control: when armed, the next unload parks
     * after dlclose returned and before its thread can retire. */
    bool hold_armed{};
    bool held{};
    /* Deterministic control BEFORE dlclose, so a test can drop its own loader
     * pin first and make the parked thread the one that actually unloads. */
    bool pre_armed{};
    bool pre_held{};
    /* Set by the test main wrapper once exit-time quiescence was proven. A
     * later unload on a non-main thread would race exit(): fail loudly. */
    bool sealed{};
};
alignas(State) inline unsigned char storage[sizeof(State)];
inline State& state = *::new (static_cast<void *>(storage)) State;

inline bool main_thread() noexcept
{ return static_cast<pid_t>(::syscall(SYS_gettid)) == ::getpid(); }

/* Appends one line to AMS_MEL_TEST_UNLOAD_LOG when set. Deliberately a
 * separate sink: existing lifetime-log assertions are unchanged. */
inline void event(const char *name) noexcept
{
    if (const char *path = std::getenv("AMS_MEL_TEST_UNLOAD_LOG")) {
        if (FILE *file = std::fopen(path, "a")) {
            std::fprintf(file, "%s\n", name);
            std::fclose(file);
        }
    }
}

struct Retirement {
    Retirement() noexcept
    {
        std::lock_guard lock{state.mutex};
        ++state.threads_live;
    }
    ~Retirement()
    {
        event("unloading_thread_retired");
        {
            std::lock_guard lock{state.mutex};
            --state.threads_live;
            ++state.threads_retired;
        }
        state.changed.notify_all();
    }
};

inline void begin() noexcept
{
    const bool worker = !main_thread();
    if (worker) {
        /* First use on this thread constructs the guard (counted live) and
         * registers its destructor for thread exit. */
        thread_local Retirement retirement;
        (void)retirement;
    }
    bool late = false;
    {
        std::unique_lock lock{state.mutex};
        ++state.started;
        late = worker && state.sealed;
        if (!late && state.pre_armed) {
            state.pre_armed = false;
            state.pre_held = true;
            state.changed.notify_all();
            state.changed.wait(lock, [] { return !state.pre_held; });
        }
    }
    if (late) {
        std::fputs("NATIVE-QA-002: provider unload started on a non-main thread after "
                   "exit-time quiescence was proven\n", stderr);
        std::abort();
    }
    event("provider_dlclose_started");
}

inline void end() noexcept
{
    event("provider_dlclose_returned");
    std::unique_lock lock{state.mutex};
    ++state.returned;
    if (state.hold_armed) {
        state.hold_armed = false;
        state.held = true;
        state.changed.notify_all();
        state.changed.wait(lock, [] { return !state.held; });
    }
    lock.unlock();
    state.changed.notify_all();
}
} // namespace ams_mel_test_unload
#endif
