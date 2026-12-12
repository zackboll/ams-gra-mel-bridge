# NATIVE-QA-003 — Production shutdown and deferred-teardown quiescence

**Status: defined, not implemented.** Raised by NATIVE-QA-002
(`docs/native-qa-002-track-teardown.md`). This is a production lifecycle
defect. NATIVE-QA-002 corrects only the test synchronization; it does not make
production shutdown safe.

## Demonstrated defect

The final release of a Session can occur on a detached adapter completion
worker. When it does, `SessionState` destruction calls `dlclose` for the
provider on that worker. If the process concurrently returns from `main`,
`exit` runs `__run_exit_handlers` while the worker's `dlclose` runs
`__cxa_finalize`. Both walk glibc's exit-function list. `__cxa_finalize`
releases `__exit_funcs_lock` while each destructor runs. Meanwhile,
`__run_exit_handlers` can free a dynamically allocated `exit_function_list`
block. `__cxa_finalize` then dereferences the freed block, causing a
`SEGV in __cxa_finalize`, as observed under ASan with glibc 2.41.

A conforming consumer can reach this state with only the public C API:

1. Open a Session and channel, then submit an asynchronous request.
2. Close the channel and Session. `abi.h` documents that the request remains
   valid.
3. Poll the request with timeout 0 until it is terminal, as documented
   ("A zero timeout polls"). Then close the request and return from `main`.

The poll can observe the terminal result before the worker finishes deferred
teardown and provider unload. No public API lets the consumer wait for that
teardown. The NATIVE-QA-002 probe crashed **337 of 1,500** runs against an
ASan-instrumented, test-disabled production facade with no test exports. A
blocking `wait(10000)` crashed **0 of 1,500** runs, and abandonment by request
Close crashed **0 of 1,500** runs. Those clean runs show that timing can mask
the race, not that the contract prevents it.

An Ada consumer, or another language binding, could reach the same state
through equivalent public operations.

## Non-goals and constraints

- Do not unload provider code while any worker, deleter, request, or callback
  can still execute it. NATIVE-QA-002 verified this ordering for the Track
  path; any violation remains a merge blocker.
- Preserve deferred teardown, intentional retention after failed detach, and
  eventual unload.
- Do not commit in advance to a process-wide unloader thread, an `atexit`
  handler, or permanent pinning of provider DSOs.
- Do not add ABI exports without an explicit C-ABI review.

## Options to evaluate (shared, family-independent)

1. **Explicit shutdown synchronization:** add a public, documented quiescence
   operation or a quiescent `session_close` variant. Callers would use it to
   wait until deferred teardown and unload have returned and the unloading
   thread has retired. Define its semantics for retained graphs.
2. **Joinable completion workers:** replace detached workers with owned,
   joinable workers retired by a family-independent owner. This must not join
   from the worker itself or from a provider callback.
3. **Unload coordination:** move the final `dlclose` off arbitrary worker
   threads into a context whose lifetime is coordinated with process exit.
   Evaluate its behavior when `exit` is called while work is pending.
4. **Contract-only option:** document that exit with outstanding work is
   undefined. Evaluate whether any conforming sequence remains unsafe; the
   probe above shows that the current contract is insufficient.

Each option must cover every channel family (C2, Image/Navigation,
Instrumentation, Track, Scheduling, StackedImage, common requests) and the RF
families, which hold `SharedLibrary` through separate owners.

## Required evidence

- A deterministic production-API regression built from the NATIVE-QA-002
  conforming-consumer probe, with no test-only exports.
- Repeated qualification at least as strong as NATIVE-QA-002's, plus
  ThreadSanitizer if available.
- An ABI review if any export changes.
