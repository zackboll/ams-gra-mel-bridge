# NATIVE-QA-002 — Intermittent Track completion/teardown sanitizer failure

## Outcome

- **Root cause:** **resolved.** The crash was a process-exit race. It was
  neither a sanitizer false positive nor a Track-specific defect.
- **Test correction:** **implemented.** A single shared, test-only mechanism
  applies to every compiled-C contract executable.
- **Production status:** **unsafe; defect open.** A conforming consumer can
  reach the same race through the public API alone, so production shutdown is
  **not** declared safe. That work is defined separately as
  [NATIVE-QA-003](tasks/native-qa-003-production-shutdown-quiescence.md).
- **Provider-code ordering:** no defect was demonstrated. No completion worker
  executes provider-owned code once provider unload begins; see
  `provider-code-retired` below.

## Root cause

The originally failing case, `channel_disable_track_comms-requests`
(`test_channel_disable_track comms-requests`), reproduced on independently
configured Clang 19 ASan builds of unmodified main:

- `de1cc45`: 12 of 1,200 runs, then 18 of 2,000 runs at 24-way parallelism.
- The sibling `requests` case failed 13 of 2,000 runs.

Every failure had the same signature: `SEGV in __cxa_finalize
(stdlib/cxa_finalize.c:55)` on a thread created by
`ams_mel_ir_track_submit_update`.

The retained core dumps show two threads:

- **Worker** (detached Track completion worker): `run_worker` -> `complete` ->
  `state->channel.reset()` -> the last `TrackState` reference is released ->
  `~SessionState` -> `SharedLibrary::~SharedLibrary` -> `dlclose` ->
  `__cxa_finalize(mock provider)`.
- **Main:** `exit()` -> `__run_exit_handlers` -> `_dl_fini`.

In glibc 2.41, `__cxa_finalize` releases `__exit_funcs_lock` while each
destructor runs and then resumes walking `funcs->next`. Concurrently,
`__run_exit_handlers` exhausts and `free()`s dynamically allocated
`exit_function_list` blocks. Each core shows the worker's `funcs` register
holding a freed block whose first word is ASan freed-memory filler (`0x23a`,
`0x236`). `__new_exitfn_called` was 123 in every core, so no new handlers
were registered.

**Observed location versus originating defect:** the crash appears inside
glibc, but the originating ordering is in the test fixture. The provider's
`library_unloaded` lifetime record is written by a static destructor
**inside** `dlclose`. It proves only that unload has *started*. The tests
waited for that record and then returned from `main`, while the worker was
still inside `dlclose`.

**Scope:** an instrumented audit recorded every provider `dlclose` thread in
the full native suite: 2,434 unloads on `main` and 194 on other threads.

- 153 unloads ran on detached adapter completion workers in these entry
  points:
  - `run_worker`
  - `run_return_worker`
  - `run_comms_worker`
  - `run_enum_worker`
  - `run_track_list_worker`
  - RF `run_create_worker`
- The remaining non-main unloads ran on joined test threads or RF threads.

Affected families include C2, Image/Navigation, Instrumentation, Track,
Scheduling, StackedImage, common Return/Comms requests, CameraCommand,
CameraProtect, Calibration, Erase and RF ProductRx/Job. Track
`comms-requests` was only the most visible case.

## Ownership and synchronization analysis

The Session's `SharedLibrary` is owned by `SessionState`. `SessionState` is
owned by channel states, and each request completion owns its channel state
until it finishes.

The completion worker performs the following steps:

1. Consumes the provider future (`future_consumed`).
2. Exits the provider-result scope.
3. Runs `finish_request`, which completes deferred detach and destroys the
   provider channel while the DSO is still loaded.
4. Releases the graph. The final `SessionState` reference falls on this thread,
   which then runs `dlclose`.

This ordering is correct for provider code: by step 4, no future, provider
object or callback is reachable from the worker. The defect lies only in
what other threads may assume. Neither `library_unloaded`, request
completion, nor any public operation establishes that the worker has
finished `dlclose` or retired.

## Corrective design (test-only)

1. `native/src/internal/unload_probe.hpp` and `native/src/unload_probe.cpp`
   are compiled only when `AMS_MEL_ENABLE_TEST_FAILPOINTS` is defined. The
   probe wraps `SharedLibrary::~SharedLibrary` and counts each `dlclose`
   entry and return. On a non-main thread, it registers a `thread_local`
   retirement guard. The guard's destructor runs from `__call_tls_dtors`
   after the thread function returns.
2. Probe synchronization uses placement-constructed static storage that is
   never destroyed, following the IR-CAMERA-CI-002 discipline.
3. One test-only export, `ams_mel_test_unload_quiescence`, appears only in
   the generated `test-exports.map`.
4. `tests/unload_quiescence.c` is linked into **all 106** compiled-C contract
   executables that link the facade through `-Wl,--wrap=main`. The wrapper
   runs the unchanged test, then waits up to 30 s until every started
   `dlclose` has returned **and** every non-main unloading thread has retired.
   It then seals exit; any later non-main unload aborts the process. A
   timeout fails the test with diagnostic counts.
5. **Unchanged:** existing tests, assertions, sanitizer options, production
   code paths and retention behavior. Intentional retention starts no
   `dlclose` and is immediately quiescent. There are no sleeps.

## Deterministic regression and negative controls

`test_unload_quiescence` contains seven CTest cases. Each uses real worker
unloads through held Track futures and explicit synchronization:

| Case | Proves |
|---|---|
| `worker-unload` | With the worker parked after `dlclose` but before retirement, `library_unloaded` is already present. This is the original exit trigger, but quiescence and sealing both refuse. Release, retirement and quiescence follow. |
| `main-unload` | A synchronous `session_close` unload is immediately quiescent. |
| `retained` | Closing the request is not cancellation: no unload occurs, and exit may proceed. |
| `repeated` | Eight provider load/unload cycles each reach quiescence. |
| `early-exit-detected` | A provably blocked waiter is satisfied only by worker retirement. |
| `exit-ordering` | In a child process, `main` returns while the worker is parked. The log order `dlclose returned < main_returned < unloading_thread_retired` is proved before exit. |
| `sealed-late-unload` | A worker unload after the exit seal aborts the process. |
| `provider-code-retired` | With the worker parked **before** `dlclose`, the future has been consumed, the result scope exited, the graph released and the channel detached and destroyed. `library_unloaded` is absent; afterward, the graph release precedes it. |

Mutations applied to disposable copies:

| Mutation | Result |
|---|---|
| `nowait`: the wrapper skips the wait, restoring the original ordering | `exit-ordering` fails (`returned && main_returned && retired`). Original `comms-requests` failed **21 of 2,000** with the same `__cxa_finalize` SEGV. |
| `returnonly`: the probe ignores retirement | `worker-unload`, `early-exit-detected` and `exit-ordering` fail. |

## Qualification

Clang 19.1.7, GCC 14.2, glibc 2.41, x86-64 Debian 13. Sanitizer builds use
`-fsanitize=address[,undefined] -shared-libasan -fno-sanitize-recover=all`
without suppressions. Load campaigns use 24-way parallelism. Each build
configuration has a separate build tree.

| Campaign | Unmodified main | Corrected |
|---|---|---|
| `comms-requests` ASan | 18/2,000 (+12/1,200) failed | **0/2,000** |
| `requests` ASan | 13/2,000 failed | **0/2,000** |
| New regression ASan (7 cases ×100, then 8 cases ×100) | n/a | **1,500/1,500** executions passed |
| New regression ASan/UBSan (8 cases ×25) | n/a | **200/200** |
| Focused Track + regression ×20, ASan | n/a | 51/51 |
| Focused Track + regression ×20, ASan/UBSan | n/a | 50/50 (`ir_track_metadata_contract` excluded; see below) |
| Leak-enabled successful-teardown ×20, ASan and ASan/UBSan | n/a | 13/13 each |
| Broad native ASan | 1,277/1,284 | 1,287/1,292 |
| Broad native ASan/UBSan | — | 1,286/1,292 |
| GCC/Clang Debug/Release native | — | 1,292/1,292 each; focused 46 tests ×20 each |

**Unrelated failures on unmodified main:** the five RF ProductRx guard-page
checks fail identically on unmodified main (`require_inaccessible`,
`mock_rf_provider.cpp:430`). `ir_track_metadata_contract` fails under UBSan
on unmodified main with the invalid `HotRegionTypeEnum` at vendored
`HotRegion.h:47`. These failures were also recorded in NATIVE-QA-001 and
IRMEL-ADA-040; they are not fixed or claimed here.

On unmodified main, `channel_disable_track_requests` and
`rf-product-rx-negative-no-library-pin` also failed once in the broad ASan
run. The first is this defect. The second passed 40/40 repeated runs on both
trees.

Repository gates: see [Repository gates](#repository-gates).

## Conforming-consumer investigation (requirement 4)

`native/tests/manual/native_qa_002_conforming_consumer.c` is not built by
CMake. It uses only public API calls and was linked against an
ASan-instrumented, **test-disabled production facade** (362 exports, zero
test exports). It performs these steps:

1. Submits an Instrumentation level request to a provider that completes it
   on its own thread.
2. Closes the channel and Session; the request remains valid, as documented.
3. Polls with timeout 0, as documented.
4. Closes the request and returns from `main`.

| Mode | Crashes |
|---|---:|
| Zero-timeout polling | **337/1,500** |
| Blocking `wait(10000)` | 0/1,500 |
| Abandon after close | 0/1,500 |

Every crash had the same `__cxa_finalize` signature, with `~SessionState`
running on a detached Instrumentation completion worker. The zero results
reflect timing, not a contract guarantee. **This is a production lifecycle
defect.** It is recorded in NATIVE-QA-003 and remains unresolved by this
task.

## ABI and coverage

Independently built test-disabled Release facades of `origin/main` and this
head are ABI-identical:

- Exports: **362 → 362**, with identical names, versions, symbol types,
  binding and visibility.
- No `ams_mel_test_*` exports.
- SONAME: `libams_mel_c.so.0`.
- Version definition: `AMS_MEL_0.1`.
- Normalized symbol-inventory SHA-256:
  `f329ba069da68c0c11333de263c9f52bd6943b6dca69ea30154c62bf09ee4ee0`.

The DSO bytes differ only in `.symtab`/`.strtab`, which gain local symbols
from the new translation unit. The probe code is compiled out of production
builds.

No changes were made to public headers, `exports.map` or vendor sources, and
there is no IR or RF coverage change.

## PR #295 integration

A disposable merge of the following was built:

- Current main `b35670987045cbb95c66083474835dbfce0e2b4e`.
- This branch.
- The exact PR #295 head `52e67c84c9cb080c7b6e6d400c2fe245241e8f19`.

Integration commit `357f99f8ac8cc7ef1e66c45bf2608c0886cb569f`, tree
`17290844acd92981565d6323293169211379d931`, merged cleanly.

| Integration campaign | Result |
|---|---|
| Broad ASan | 1,300/1,305; only the five RF guard-page failures on main |
| Former IRMEL-ADA-041 selection | **192/192** |
| Acquisition Image + regression ×50 | 21/21 |
| Leak-enabled acquisition ×20 | 12/12 |
| `comms-requests` | **0/2,000** |

PR #295 was not modified, and no PR was merged.

## Repository gates

Run in the feature worktree, with each build in its own tree:

| Gate | Result |
|---|---|
| `make native` | Passed (exit 0) |
| `make test-native` | **1,292/1,292** (exit 0) |
| `make test-ada` | Passed (exit 0) |
| `make test-python` | **1,087** tests (exit 0) |
| `make test-rust` | **973** passed, 17 ignored (exit 0) |
| `make test-policy` | **339** tests (exit 0) |
| `make check-ir-api-coverage` | Passed (exit 0); safe Ada **67**, unchanged |
| `alr -n -C ada build` | Passed (exit 0) |
| `alr -n -C ada/tests run` | Passed (exit 0) |
| `cargo fmt --check` | Passed (exit 0) |
| `cargo clippy --workspace --all-targets -D warnings` | Passed (exit 0) |
| `make check-ada-format` | Passed (exit 0) |
| Vendor integrity | 825 files (exit 0) |
| Final newlines | Passed (exit 0) |
| `git diff --check` | Passed (exit 0) |
| Strict C11 checks, GCC 14 and Clang 19 | `-std=c11 -pedantic-errors -Werror`; new C sources pass |
| Strict C++20 checks, GCC 14 and Clang 19 | `-std=c++20 -pedantic-errors -Werror`; probe passes with and without test failpoints |
| `make check` | Exit 0, including build-tree isolation and **1,292/1,292** native tests. The first run failed only on missing final newlines in the two new documents; after the fix, the run passed. |

## Source identities

| Item | Commit | Tree |
|---|---|---|
| Reproduction baseline: main `de1cc45` | `de1cc45f21b0decc280101eb8fec02f8dc56c8b3` | `53fd21e07f527c4f677411bbc39f1d388fc18f9c` |
| Qualified code: main + correction | `02f14c2fb70500a74270845e7491835c2f45e35e` | `e98b4267933190f52caada3c001e67d42785d5ff` |

Commits after the qualified code commit change only documentation and
final-newline formatting. The PR description identifies the exact head and
the expected integration tree.

## Limitations

- The production race remains open in NATIVE-QA-003.
- Executables that do not link the facade, including Ada, Rust and Python
  harnesses, are not wrapped. Their consumers are subject to the production
  defect.
- No ThreadSanitizer, real-provider or hardware qualification was performed.
