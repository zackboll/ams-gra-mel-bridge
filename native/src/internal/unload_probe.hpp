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
 * Count completion tasks before launch, not just unloads already in progress.
 * For non-main unloads, retirement means reaching this guard's TLS destructor
 * after the thread function returned. It is NOT a join: other TLS destructors,
 * pthread key destructors and runtime cleanup may still follow.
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
#include <utility>

namespace ams_mel_test_unload {
struct State {
    std::mutex mutex;
    std::condition_variable changed;
    std::uint64_t started{};      // dlclose entered
    std::uint64_t returned{};     // dlclose returned
    std::uint64_t threads_live{}; // non-main unloading threads not yet retired
    std::uint64_t threads_retired{};
    std::uint64_t completions{}; // launch through destruction of worker captures
    std::uint64_t waiters{};      // threads blocked in the quiescence wait
    /* Park just before the TLS marker, after even the task ticket has
     * dropped. This independently exercises the threads_live predicate. */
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

/* Construct on the submitter, before std::thread can run. Move exactly one
 * obligation into the thread. Construction failure unwinds it too. Declare it
 * FIRST so even a last release in the callable's captures precedes the drop.
 * This tracks executable work, not graphs retained after a launch failure or
 * a failed detach. The separate TLS guard still covers unloading threads. */
struct Ticket {
    bool owned{true};
    Ticket() noexcept
    {
        std::lock_guard lock{state.mutex};
        ++state.completions;
    }
    Ticket(Ticket&& other) noexcept : owned{std::exchange(other.owned, false)} {}
    ~Ticket()
    {
        if (!owned) return;
        std::lock_guard lock{state.mutex};
        --state.completions;
        state.changed.notify_all();
    }
};

template<class Function> struct CompletionTask {
    Ticket ticket;
    Function run;
    void operator()() noexcept { run(); }
};

template<class Function> auto observe(Function run) noexcept
{ return CompletionTask<Function>{{}, std::move(run)}; }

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
        std::unique_lock lock{state.mutex};
        if (state.hold_armed) {
            state.hold_armed = false;
            state.held = true;
            state.changed.notify_all();
            state.changed.wait(lock, [] { return !state.held; });
        }
        event("unloading_thread_retired");
        --state.threads_live;
        ++state.threads_retired;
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
    std::lock_guard lock{state.mutex};
    ++state.returned;
    state.changed.notify_all();
}
} // namespace ams_mel_test_unload
#define AMS_MEL_COMPLETION_TASK(...) ams_mel_test_unload::observe(__VA_ARGS__)
#else
#define AMS_MEL_COMPLETION_TASK(...) __VA_ARGS__
#endif
