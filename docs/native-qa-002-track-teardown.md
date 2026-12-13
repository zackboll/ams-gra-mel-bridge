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
- **R1 (hosted `unload_quiescence_retained` failure):** **corrected, test-only.**
  The first exit predicate counted only unloads that had already started. See
  the next section; it supersedes the earlier design and `retained` case.

## R1 — hosted retained regression

[Bootstrap 49036358327](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/49036358327)
on `194adbbca2707af8ed23f7b1ce3b5d176ce07ff2` (tree
`5f3186e206d379765496e2627663c35a9416ba5c`) passed 1,292/1,292 once
in both Ubuntu 24.04 GCC 13.3 jobs. Both failed `unload_quiescence_retained`
during `ctest --test-dir build/native --parallel 4 --repeat until-fail:50
--output-on-failure`. **The late-unload guard was right.** It aborted before
the worker entered `dlclose`; this was not another observed glibc crash.

The test abandoned a Track update, leaving a real worker in `future.get()`.
The mock's `held_request` stores the last promise owner in a closure in the
static `completion_gate_pending` deque. The old wrapper saw zero unloads and
sealed. During `exit`, destroying the deque destroys the unfulfilled promise,
making the future ready with `broken_promise`. The exception path in `complete`
still calls `finish_request` and drops the last channel/Session reference.
The guard fires if the worker gets that far before the process disappears.
In the reviewed Debug build, `gdb -batch -ex 'set breakpoint pending on'
-ex 'break std::__future_base::_State_baseV2::_M_break_promise' -ex 'run retained'
-ex 'thread apply all bt 36' --args test_unload_quiescence` showed main in
`__run_exit_handlers → ~deque → ~HeldCompletion → ~promise → _M_break_promise`
and the other thread in Track `complete → future.get`. Close did not cancel it.

Local GCC 14.2 Debug and Release on the reviewed source both passed the initial
suite and the full 50-repeat command. With two concurrent campaigns (one per
configuration), each running `test_unload_quiescence retained` 3,000 times via
`xargs -P4` and `taskset -c 0,1`, the **same diagnostic** occurred 16 times
in Debug and 17 in Release. These are local reproductions, not hosted counts.

### Exit invariant and boundaries

All 16 adapter completion launch sites (IR, shared requests and RF) use the
same test-only task wrapper. The submitter acquires a move-only ticket before
thread construction, including the not-yet-scheduled window. Construction
failure unwinds the ticket. Member destruction order releases the callable
and its captures **before** dropping the ticket. No mutex is held across
provider calls or graph destruction. In production the macro expands to the
original lambda. No request, ownership, cancellation or detach policy changes.

Once test submitters have stopped, the shared main wrapper waits up to 30 s
for zero outstanding tickets, balanced unload entry/return and zero pending
unloading-thread TLS markers. It seals under the same mutex. Timeout reports
all counts and fails without running concurrent exit handlers. Later non-main
unloads still abort. Zero active unloads alone says nothing about future work.
This is not a general admission barrier against new submissions, a join, or
proof of callback quiescence. **Retired** here means the guard reached its
counter update in `__call_tls_dtors` after worker return. The destructor need
not have returned; other TLS destructors, pthread key destructors and runtime
cleanup may still execute. The post-return park is now immediately before this
marker, after task destruction, so the ticket cannot mask a missing TLS check.

Permanently rooted graphs without a runnable teardown path (e.g. launch
failure or failed detach) are not tickets. The separate RF `rx:never` fixture
stores a promise in the never-destroyed `never_creates` vector, **not** the
releasable `delayed_creates` vector. Only this test explicitly marks its next
create with `ExpectNeverReady`. It runs the real worker and `get`, outside the
drain, and aborts on any settlement before teardown. No timeout, abandonment
or ordinary pending request is classified as permanent. NATIVE-QA-003 remains
open and unchanged.

### Deterministic controls

* `retained` waits for Track get entry, closes the observer with the promise
  held and verifies no consumption, detach, channel/manager destruction or
  unload. Both zero-time quiescence and sealing refuse. Explicit family-5
  release then proves a normal get, exactly one teardown, unload and TLS marker.
* `pending-exit` parks the real worker **after** get and **before** graph
  release. All unload counts are zero. Only a blocked exit-wrapper waiter
  permits the watcher to resume the worker. The parent checks the child's
  status and `main_returned < dlclose start < return < TLS marker` in the log.
  Linking the new C test against the reviewed wrapper and facade rejected
  both `retained` and `pending-exit` in Debug and Release (exit 1 each).
* Disposable GCC Debug relinks removing only `completions == 0` rejected
  `pending-exit` (missing ordered records) and `retained` (predicate assertion,
  followed by SIGSEGV on the failing path). Removing only `threads_live == 0`
  rejected `worker-unload` and `exit-ordering` (exit 1). `sealed-late-unload`
  now seals an idle child **before** launching fresh work and requires SIGABRT
  before `dlclose`, not a timeout. No sleep establishes any test ordering.

### R1 source and qualification

| Source | Commit | Tree |
|---|---|---|
| Corrected source | `5c3d654740a19f7f8af146f2a3583444a93b8cd6` | `1106de099e1f8dfaf52ec29fa1586819864de9e4` |
| Main | `969b124ae6531b30b5b05cd4974fb7df720519dd` | `79320333c3da889c9a1516fa4f27793d0eac6626` |
| Hosted test merge | `b7136317a1390cdbb63d4aaa9c90e88394434e29` | `70aa20acd9a345f89aea9d002b08d0ed7cc3f76a` |
| PR #295 unchanged | `52e67c84c9cb080c7b6e6d400c2fe245241e8f19` | `d2c16fbe3c0c493b63f8822c04d00cc0d893a8d2` |
| Disposable combined tree | `git merge-tree --write-tree b713631 52e67c8` | `8f4d19e9227adef7eacfb715d8b6d402257c98ae` |

Corrected native subtree: `1e2acda7db3df500a657c9aed458b11efa69cd22`.
The full delivery HEAD (including this record) and its test merge are recorded
on PR #301 to avoid self-referential hashes. No PR or branch was merged.

Local configuration: Debian x86-64, GCC 14.2 and Clang 19.1.7, one directory
`$B` per configuration. `CC=gcc CXX=g++` or `CC=clang CXX=clang++`,
`cmake -S native -B "$B" -DAMS_MEL_BUILD_TESTS=ON -DCMAKE_BUILD_TYPE=$mode`,
`cmake --build "$B" -j6`. Sanitizer Debug builds set both C and C++ flags
to `-fsanitize=address` or `-fsanitize=address,undefined` plus
`-shared-libasan -fno-sanitize-recover=all -fno-omit-frame-pointer -g`;
`LD_LIBRARY_PATH=$(clang --print-resource-dir)/lib/linux`,
`UBSAN_OPTIONS=print_stacktrace=1`, `ASAN_OPTIONS=detect_leaks=0` except
the explicit `detect_leaks=1` campaigns. No suppressions.

| Campaign | R1 result |
|---|---|
| Same pinned retained campaigns as above, GCC Debug / Release | 3,000/3,000 each |
| ASan `seq 2000` distributed via `xargs -P24` for `test_unload_quiescence retained` and `test_channel_disable_track` with `requests` and `comms-requests` | 2,000/2,000 **each** |
| `ctest --test-dir "$B" -j10 --output-on-failure -R '^unload_quiescence_' --repeat until-fail:100` ASan; `:25` ASan/UBSan | All nine cases; 900/900 and 225/225 |
| Same command, `:20`, `-R '^(channel_disable_track_\|ir_track\|common_channel_instrumentation_track\|unload_quiescence_)'` | ASan 52/52; ASan/UBSan 51/52; confirming rerun `-E '^ir_track_metadata_contract$'` 51/51 |
| Leak-enabled `:20`, eight unload cases other than intentional abort, plus Track Disable `never`, `cycles`, `requests`, `comms-requests`, `update-ready`, `response-ready`, `handoff-fixed` | 15/15 each sanitizer build |
| Broad `ctest --test-dir "$B" -j10 --output-on-failure` | ASan 1,288/1,293; ASan/UBSan 1,287/1,293 |
| Combined #295 ASan build, same broad command | 1,301/1,306; only the five RF cases below |
| Combined `-R '^(channel_disable_\|ir_stream\|ir_image\|image_checkout)'`, then `-R '^(channel_disable_acquisition_\|unload_quiescence_)' --repeat until-fail:50` | 192/192; 22/22 ×50 |
| Combined leak-enabled `-R '^channel_disable_acquisition_' -E deferred-detach --repeat until-fail:20`; ASan `comms-requests` 24-way | 12/12 ×20; 2,000/2,000 |

**Production parity:** separate `-DAMS_MEL_BUILD_TESTS=OFF` Release builds.
`readelf -W --dyn-syms` normalized by name/version, type, binding, visibility
and definition class; `readelf -Wd` and `-WV` dynamic identity and definitions
match the [ABI inventory](#abi-and-coverage) below. 362 exports, zero test
exports; `nm -C` found no unload probe. Even `objcopy --dump-section .text`
matches (SHA-256 `ef5d3d612de27615a2ece8c65c8c84e4e565b6645078fb0e531ad2acd83546ec`).
The main native source tree is identical before and after #299. No change to
headers, production map, vendored files, IR/RF APIs or coverage inventories.

**Native matrix (corrected source, one tree per configuration):** the hosted
sequence `ctest --test-dir "$B" --parallel 4 --output-on-failure` followed by
`ctest --test-dir "$B" --parallel 4 --repeat until-fail:50 --output-on-failure`.

| Configuration | Initial run | `--repeat until-fail:50` |
|---|---|---|
| GCC 14.2 Debug | 1,293/1,293 | 1,293/1,293, exit 0 |
| GCC 14.2 Release | 1,293/1,293 | 1,293/1,293, exit 0 |
| Clang 19.1.7 Debug | 1,293/1,293 | 1,293/1,293, exit 0 |
| Clang 19.1.7 Release | 1,293/1,293 | 1,293/1,293, exit 0 |

The hosted jobs use Ubuntu 24.04 GCC 13.3; the local GCC is 14.2. The local
runs are a comparable configuration, not the hosted toolchain.

**Unrelated sanitizer failures, reported separately and not counted as passes.**
Both reproduce on a fresh sanitizer build of unmodified main
`969b124ae6531b30b5b05cd4974fb7df720519dd` and are untouched by this change:

- **RF ProductRx guard pages (5 cases, ASan and ASan/UBSan):**
  `rf-product-rx-large-registration-throw-active`,
  `rf-product-rx-large-mid-callback-close`,
  `rf-product-rx-extra-large-registration-throw-active`,
  `rf-product-rx-extra-large-mid-callback-close` and
  `rf-product-rx-extra-large-pages` abort with a SEGV in
  `require_inaccessible` (`mock_rf_provider.cpp:430`). These are all five
  failures of the broad ASan run and of the combined #295 ASan run.
- **Track metadata (1 case, ASan/UBSan only):** `ir_track_metadata_contract`
  fails with `load of value 4, which is not a valid value for type
  'HotRegionTypeEnum'` at vendored `HotRegion.h:47`. It is the sixth broad
  ASan/UBSan failure and the single failure of the focused Track selection.

**Repository and language gates (corrected source, feature worktree):**

| Gate | Result |
|---|---|
| `make native` | exit 0 |
| `make test-native` | 1,293/1,293, exit 0 |
| `make test-ada` | exit 0 |
| `make test-python` | 1,115 tests, exit 0 |
| `make test-rust` | 995 passed, 17 ignored, exit 0 |
| `make test-policy` | 339 tests, exit 0 |
| `make check-ir-api-coverage` | exit 0; safe Ada 67, missing 7, partial 10, unchanged |
| `make check` | exit 0, including build-tree isolation and 1,293/1,293 native |
| `alr -n -C ada build`; `alr -n -C ada/tests run` | exit 0 each |
| `cargo fmt --check`; `cargo check --workspace`; `cargo clippy --workspace --all-targets -- -D warnings` | exit 0 each |
| `make check-ada-format` | exit 0 (no Ada source changed) |
| `scripts/check_doc_source_integrity.py`; `scripts/check_final_newlines.py` | 825 vendored files; pass |
| Strict `-std=c11 -pedantic-errors -Werror` (GCC, Clang) on the three changed C tests | pass |
| Strict `-std=c++20 -pedantic-errors -Werror` (GCC, Clang) on the probe, with and without failpoints | pass |

The Python and Rust totals are higher than the pre-R1 record because main
advanced (#299); this change adds no Python or Rust test.

**Hosted CI on the corrected source** `5c3d654`, test merge `b713631`:
[Bootstrap 49057836909](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/49057836909)
and documentation run 49057836849. Their conclusions, and those for the
final delivery HEAD that adds this record, are stated on PR #301 rather
than here, because this file is part of that HEAD.

**Not performed in R1:** ThreadSanitizer, real-provider or hardware
qualification, and a repeat of the conforming-consumer production campaign
(the production facade's compiled code is unchanged).

## Original Track crash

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

## Initial corrective design (before R1, superseded above)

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
5. This did not distinguish permanent retention from a pending worker that
   could still initiate teardown. See R1 for the corrected predicate.

## Original regression and negative controls

`test_unload_quiescence` originally contained eight CTest cases using real worker
unloads through held Track futures and explicit synchronization:

| Case | Proves |
|---|---|
| `worker-unload` | With the worker parked after `dlclose` but before retirement, `library_unloaded` is already present. This is the original exit trigger, but quiescence and sealing both refuse. Release, retirement and quiescence follow. |
| `main-unload` | A synchronous `session_close` unload is immediately quiescent. |
| `retained` | Originally checked only the absence of unload at observer Close. The exit inference was invalid; see R1. |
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

## Original qualification (pre-R1)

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

## Original PR #295 integration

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

These results predate R1.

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

## Original source identities

| Item | Commit | Tree |
|---|---|---|
| Reproduction baseline: main `de1cc45` | `de1cc45f21b0decc280101eb8fec02f8dc56c8b3` | `53fd21e07f527c4f677411bbc39f1d388fc18f9c` |
| Qualified code: main + correction | `02f14c2fb70500a74270845e7491835c2f45e35e` | `e98b4267933190f52caada3c001e67d42785d5ff` |

These identities describe the pre-R1 investigation only. See the R1 source
table above for the subsequent correction.

## Limitations

- The production race remains open in NATIVE-QA-003.
- Executables that do not link the facade, including Ada, Rust and Python
  harnesses, are not wrapped. Their consumers are subject to the production
  defect.
- No ThreadSanitizer, real-provider or hardware qualification was performed.
