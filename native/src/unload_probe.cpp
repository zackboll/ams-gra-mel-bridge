#include "internal/unload_probe.hpp"

#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
#include <chrono>

/* NATIVE-QA-002 test-only export (contract-test facade only; never in the
 * production export map).
 *   op 0: snapshot.
 *   op 1: bounded wait for completion tasks, dlclose returns and unloading
 *         threads' TLS milestones. Returns 0 on timeout.
 *   op 2: arm a one-shot park before the next unloading thread's TLS marker.
 *   op 3: bounded wait until that unload is parked.
 *   op 4: release the parked unload.
 *   op 5: bounded wait until some thread is blocked in op 1.
 *   op 6: seal; succeeds only if currently quiescent. Any later non-main
 *         unload aborts the process.
 *   op 7: arm a one-shot park BEFORE the next dlclose.
 *   op 8: bounded wait until that unload is parked before dlclose.
 *   op 9: release the pre-dlclose park.
 *   op 10: same wait as op 1 and seal under the same lock.
 * values, when non-null: started, returned, threads_live, threads_retired;
 * op 10 additionally writes the outstanding completion count. */
extern "C" __attribute__((visibility("default"))) int ams_mel_test_unload_quiescence(
    unsigned operation, unsigned timeout_ms, std::uint64_t *values) noexcept
{
    using namespace ams_mel_test_unload;
    if (operation > 10U) return 0;
    const auto deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds{timeout_ms};
    std::unique_lock lock{state.mutex};
    bool ok = true;
    const auto quiescent = [] {
        return state.completions == 0U && state.started == state.returned &&
               state.threads_live == 0U;
    };
    if (operation == 1U || operation == 10U) {
        ++state.waiters;
        state.changed.notify_all();
        ok = state.changed.wait_until(lock, deadline, quiescent);
        --state.waiters;
        if (ok && operation == 10U) state.sealed = true;
    } else if (operation == 2U) {
        ok = !state.hold_armed && !state.held;
        if (ok) state.hold_armed = true;
    } else if (operation == 3U) {
        ok = state.changed.wait_until(lock, deadline, [] { return state.held; });
    } else if (operation == 4U) {
        ok = state.held;
        state.held = false;
        state.changed.notify_all();
    } else if (operation == 5U) {
        ok = state.changed.wait_until(lock, deadline, [] { return state.waiters != 0U; });
    } else if (operation == 6U) {
        ok = quiescent();
        if (ok) state.sealed = true;
    } else if (operation == 7U) {
        ok = !state.pre_armed && !state.pre_held;
        if (ok) state.pre_armed = true;
    } else if (operation == 8U) {
        ok = state.changed.wait_until(lock, deadline, [] { return state.pre_held; });
    } else if (operation == 9U) {
        ok = state.pre_held;
        state.pre_held = false;
        state.changed.notify_all();
    }
    if (values) {
        values[0] = state.started;
        values[1] = state.returned;
        values[2] = state.threads_live;
        values[3] = state.threads_retired;
        if (operation == 10U) values[4] = state.completions;
    }
    return ok ? 1 : 0;
}
#endif
