# NATIVE-QA-005 — C2 metadata Close lifetime correction

First task of the native sanitizer qualification campaign that is meant to
support eventual qualification of IRMEL-ADA-049 (PR #333). It corrects finding
**F2** from [NATIVE-QA-004](native-qa-004-tsan-c11-threads.md). The other
NATIVE-QA-004 findings are unchanged and remain separate campaign items
(NATIVE-QA-006 through NATIVE-QA-011). **This is not complete repository-wide
TSan qualification, and PR #333 is not unblocked by it.**

> **R1 status.** Independent review of `90d7769` found two blocking P2
> defects in the *test-only* instrumentation. Both are corrected in R1; see
> [R1 — review corrections](#r1--review-corrections), which is the current
> qualification. The production correction is byte-for-byte unchanged.
> Sections marked *(R0)* record the original delivery and are kept as
> history, not as current evidence.
>
> **R2 status.** Independent review of `a16661f` asked for two corrections
> in the *test infrastructure* only. Both are made in R2; see
> [R2 — final test-infrastructure correction](#r2--final-test-infrastructure-correction).
> The production correction and both P2 fixes are unchanged.

## Outcome

- **Root cause (production defect, confirmed).** `ams_mel_ir_c2_metadata_close`
  (`native/src/ir_c2.cpp`) ran `delete owner` while a `std::lock_guard` on
  `owner->state->mutex` was still in scope. After C2 physical teardown, the
  public receiver can hold the last `shared_ptr<MetadataState>`. Deleting it
  destroyed the `MetadataState`, and the guard's destructor then unlocked a
  mutex in freed memory. This is single-threaded undefined behaviour, not a
  race. It was hidden in ordinary and ASan builds because the unlock happens
  inside glibc's uninstrumented `pthread_mutex_unlock`. Only TSan intercepts
  that call.
- **Correction (production, minimal).** The guard now ends at the end of the
  `if (owner)` block, and `delete owner` runs after it. That is the existing
  ordering in `ams_mel_ir_image_metadata_close` and
  `ams_mel_ir_track_metadata_close`. Nothing else changes in production:
  the null/argument checks, the Active→Inactive transition, the
  `ready.notify_all()` wake-up, idempotence, the nonblocking contract, the
  `AMS_MEL_INTERNAL_ERROR` catch and the diagnostics are all the same.
- **Regression.** A new compiled-C11 test, `test_c2_metadata_lifetime` (15
  CTest cases since R1; same 15 in R2), and a private test-facade lifetime
  probe. The probe
  counts fully constructed `MetadataState` objects and states destroyed
  during an active metadata Close lock scope, without touching the mutex.
  The defect fails deterministically in ordinary Debug/Release, ASan, UBSan
  and TSan builds alike.
- **ABI preserved.** At each base the candidate exports exactly the same
  `AMS_MEL_0.1` symbols as `origin/main`, byte-identically, in Debug and
  Release: 380 at R0 and the first R1 integration, 384 at the R1/R2
  integrations, 385 at R3. SONAME is `libams_mel_c.so.0`. This PR changes no public
  header, export map, Ada, Python or Rust file.
- **Delivery status: BLOCKED_PENDING_INDEPENDENT_REVIEW.** F-R1-1, F-R1-2,
  F-R1-3 and the unattributed TSan thread-leak (exit 66) reports remain open.
  None is counted as a pass, suppressed or waived. The independent review
  decides whether more corrective work is needed in this PR.
  *(R2: still blocked pending independent re-review. R2 removes this test's
  own `setenv` and isolates `concurrent-graphs` from provider unloading.
  It does not establish the root cause of F-R1-1 or F-R1-2, and F-R1-3
  (`ir_c2_contract`, not this test) is unchanged. The delivered candidate is
  integrated with `origin/main` `88f98fe`; main has since advanced, with a
  change to `ir_c2.cpp`. See R2 identities.)*
  *(R3: the R2 review passed. R3 integrates `origin/main` `6bbbfe0`,
  including the #347 `ir_c2.cpp` change, and reconciles the coverage
  checkpoints. It changes no production or test source. The outstanding
  findings remain open, now including the pre-existing full-ASan leak
  reports surfaced with `detect_leaks=1`. See R3.)*
  *(R5: hosted policy CI rejected R3 with `wrong integration parents`.
  R5 merges `origin/main` `86e630d` and joins IRMEL-ADA-053's
  `CMakeLists.txt` checkpoint. No production or test source changes. See R5.)*

## Ownership and synchronization invariants

`MetadataState` (one per C2 channel) is shared by three kinds of owner:

| Owner | Reference | Released by |
|---|---|---|
| `ChannelState::metadata` (C2 graph) | `shared_ptr` | Destruction of the C2 `ChannelState` after successful physical cleanup, or never if the graph is emergency-retained after a failed detach |
| Public `ams_mel_ir_c2_metadata` receiver | `shared_ptr` (`state`) and `weak_ptr` to the channel | `ams_mel_ir_c2_metadata_close` |
| Provider-retained callback closures (BIT_Configuration, CommandStatus, BIT_Status, ChannelCommsTestRep) | `shared_ptr` captured by value | Provider channel destruction |

The corrected Close establishes these invariants:

1. **I1 — no destruction under its own lock.** No code path releases what
   may be the last `MetadataState` reference while holding
   `MetadataState::mutex`. Close publishes its lifecycle transition under the
   lock, ends the lock scope and only then deletes the receiver.
2. **I2 — lifetime independent of Close order.** C2 Close first, metadata
   Close first and concurrent C2/metadata Close on distinct handles all
   release the state exactly once. The last owner, whichever it is, frees it.
3. **I3 — callback retirement unchanged.** Provider callbacks still hold
   their own reference. `cleanup()` still waits for `callbacks == 0` only
   after the provider channel reference is released, then moves Active or
   Inactive to Stopped (Failed is kept). Metadata Close never waits for
   callbacks or unregisters them.
4. **I4 — request retirement unchanged.** C2 Close remains deferred while
   admitted requests are pending. The final `finish_c2_request` on a
   completion worker performs cleanup and may now release the channel's
   reference. After that, the public receiver can be the last owner.
5. **I5 — failed detach unchanged.** A failed detach marks the state Failed
   and keeps the graph for a Close retry. Receive keeps returning
   `AMS_MEL_PROVIDER_FAILED`.
6. **I6 — bounded teardown unchanged.** The correction adds no wait, loop or
   provider call. Close remains nonblocking.

The ABI comment "Close must not race another call using this public metadata
handle" is unchanged. Concurrent Close of the C2 owner and of the metadata
receiver involves distinct handles and is permitted. It is now tested.

## Neighboring cleanup audit (separate findings, not changed here)

Every first-party `native/src/*.cpp` was scanned for a `delete` reached while
a `lock_guard`/`unique_lock`/`scoped_lock` from an enclosing scope was alive,
and each IR/RF metadata Close was read by hand:

- Image, Track, Health, Instrumentation, Channel comms, NUC, CameraCommand,
  CameraProtect, CalibrationConfiguration, CalibrationStatus, ODM, LOS
  quaternion, LF status, LOS3D, Scheduling (ExecuteTaskAck, TaskExecuting,
  ScheduleCreated, UpdateTrackList, TaskEvents, ScanPerformance) and RF VA
  status / Job interval status: lock released (or `deactivate()`/`stop_*()`
  returns) **before** the owner is deleted. No equivalent defect.
- `ams_mel_ir_stream_close` (`ir_stream.cpp`, acquisition-transition branch)
  is the only other `delete` under a live lock. It is **not** the same
  defect. The lock is `state->callback->mutex`, and `state` (a
  `shared_ptr<ImageStreamState>`) is still owned by the in-progress
  acquisition transition. `finish_acquisition_transition` holds
  `state_ptr`, a copy taken before the transition was published. So the
  deleted wrapper is never the last owner on that path. This is recorded as
  an observation only. Future streamlining belongs in a separate review.

## R1 — review corrections

### Findings and corrections

**P2-1 — `try_lock` is not a reliable lifetime observation.** In R0 the
test-only `~MetadataState()` called `mutex.try_lock()` to detect destruction
while Close still held the lock. `std::mutex::try_lock` may fail spuriously
even on an unlocked mutex. In the defective case it is called by a thread
that already owns the mutex, which violates its precondition. Its result was
therefore implementation-specific, not a defined observation.

*Correction.* R1 removes both the user-declared destructor and every mutex
access from the instrumentation:

- `MetadataLifetimeProbe` holds an atomic `close_scopes` counter.
- `MetadataCloseScope` raises `close_scopes` for the duration of the
  metadata Close lock scope only. It is declared after the `lock_guard`, so
  it ends before the mutex is released.
- `~MetadataLifetimeProbe()` reads the atomic. A non-zero value means the
  state is being destroyed while a Close lock scope is still active, and the
  probe increments `metadata_states_destroyed_locked`.

Every operation is a defined `std::atomic` operation on live memory in the
corrected program. No mutex is acquired during destruction, and nothing
depends on mutex implementation behaviour.

**P2-2 — `noexcept` constructor changed construction-failure semantics.**
R0 declared `MetadataState() noexcept`. `MetadataState` contains a
`std::deque` and two `std::condition_variable`s. If any member initializer
threw, the `noexcept` constructor would call `std::terminate` instead of
letting `ams_mel_ir_c2_metadata_open` map the exception to its status.

*Correction.* R1 declares no `MetadataState` constructor, so the implicit
constructor has the original exception specification:

- `MetadataLifetimeProbe` is the **last** member. Its initializer
  (`admit_metadata_state()`) runs only after every other member has been
  constructed, so a state is counted live only once its construction can no
  longer fail.
- If any earlier member throws, the probe is never constructed and nothing
  is counted.
- If the probe itself throws (the test failpoint), it throws *before*
  incrementing. Already-built members are destroyed, and the exception
  propagates unchanged to `metadata_open`'s existing handlers.

A test-only failpoint, `AMS_MEL_TEST_C2_METADATA_STATE_FAILURE=allocation|system-error`,
makes that last-member initializer throw `std::bad_alloc` or
`std::system_error`. This exercises a genuine `MetadataState`
construction failure.

### R1 code delta

- `native/src/ir_c2.cpp`, test-facade only (`AMS_MEL_ENABLE_TEST_FAILPOINTS`):
  - `admit_metadata_state()`, `MetadataLifetimeProbe` and
    `MetadataCloseScope` replace the R0 constructor/destructor pair.
  - `MetadataState` gains `lifetime` as its last member and loses its
    explicit constructor, destructor and deleted copy operations.
  - `ams_mel_ir_c2_metadata_close` declares `MetadataCloseScope` inside its
    existing lock scope.
- With failpoints disabled, the production `MetadataState` and
  `ams_mel_ir_c2_metadata_close` preprocess exactly as in R0. The production
  lock-scope correction (`delete owner` after the lock scope) is unchanged.
  This was measured, not inferred. `ir_c2.cpp` from `90d7769` and from R1
  were preprocessed (`-E -P`) with the exact production `ams_mel_c` compile
  flags from the tests-OFF Release tree. The two outputs are byte-identical
  (106,337 lines), and neither contains any probe identifier. The probe
  appears only when `AMS_MEL_ENABLE_TEST_FAILPOINTS` is defined.
- `native/tests/test_c2_metadata_lifetime.c`: the 13 original cases are
  unchanged. Two cases were added: `construction-allocation-failure` and
  `construction-system-error`.
- `native/CMakeLists.txt`: registers the two new cases.
- `docs/coverage/changes/native/ir/native-qa-005.json`: refreshed source
  fingerprints and reason (see [Coverage evidence](#coverage-evidence)).

### Construction-failure regression

| Case | Failpoint | Contract asserted |
|---|---|---|
| `construction-allocation-failure` | `allocation` (`std::bad_alloc`), Attached C2 | `AMS_MEL_INTERNAL_ERROR`, diagnostic `metadata allocation failed`, no receiver published, live states stay 0, one-shot retry returns `AMS_MEL_INVALID_ARGUMENT`, C2 and Session Close succeed |
| `construction-system-error` | `system-error` (`std::system_error`), Enabled C2 | `AMS_MEL_PROVIDER_FAILED`, diagnostic begins with the exception text `C2 metadata state construction failed`, then the same publication, accounting, one-shot and Close checks |

The asserted statuses and diagnostics are exactly those of `metadata_open`'s
pre-existing `catch (const std::bad_alloc&)` and
`catch (const std::exception&)` handlers. With the failpoint, `state` is
still null in those handlers, as for any `make_shared` failure.

### R1 mutation controls

Each mutant is a copy of the R1 tree with exactly one change (built under
`build/qa005/mutant-src` or `build/qa005/mutant2-src`).

**Mutant 1 — the original main Close ordering restored.** The `delete owner`
is moved back inside the lock scope; the probe is identical.

| Build | Result |
|---|---|
| GCC Debug | **9/15 cases fail** at `locked == 0U`: the same 9 as R0. The 6 passing cases are those where the receiver is never the last owner (`close-before-c2`, `registration-failure`, `detach-retry`, `pending-request`) and the 2 construction-failure cases. |
| GCC ASan (`detect_leaks=1`) | `close-after-c2` and `detach-retry-metadata-last`: **`heap-use-after-free`** (WRITE in `~MetadataCloseScope` ← `ams_mel_ir_c2_metadata_close`, freed by the receiver's `delete`). R1's probe now also makes ASan detect the defect directly. |
| GCC TSan | `close-after-c2` and `detach-retry-metadata-last`: **`heap-use-after-free`**. `close-before-c2` exits 0. |

**Mutant 2 — the R0 `noexcept` constructor reintroduced.** Only
`MetadataState() noexcept {}` is added.

| Build | Result |
|---|---|
| GCC Debug | `construction-allocation-failure` and `construction-system-error` **abort** (`terminate called after throwing…`, exit 134); `close-after-c2` still passes |

So the two new cases detect P2-2 directly, and the 13 original cases keep
their sensitivity to the production defect.

### R1 focused qualification

The affected C2 suite is now **58 CTest cases** (R0's 56 plus the two
construction cases). The options, flags and runtime settings are those
listed under [Qualification results (R0)](#qualification-results-r0).

`ctest -j8 --timeout 600 --repeat until-fail:20`:

| Tree | Result |
|---|---|
| GCC 14.2 Debug / Release | **58/58 ×20** each |
| Clang 19.1.7 Debug / Release | **58/58 ×20** each |
| GCC ASan / Clang ASan (`detect_leaks=1`) | **58/58 ×20** each |
| GCC UBSan / Clang UBSan | **58/58 ×20** each |

Focused TSan, five independent processes per case:

| | GCC 14.2 | Clang 19.1.7 |
|---|---|---|
| Cases (processes) | 58 (290) | 58 (290) |
| Exit 0 | **225** | **224** |
| `heap-use-after-free` / lifetime report | **0** | **0** |
| `thread leak`, exit 66 | 65 | 65 |
| `data race`, exit 66 | 0 | **1** (`concurrent-graphs`, see below) |
| Construction-failure cases exit 0 | 10/10 | 10/10 |

**Exit-66 results are unresolved and are not counted as passes.**

- *Thread leaks (65 per compiler).* They occur in the same 13 test names as
  R0. Each of these runs printed its contract `PASS` line before the
  exit-time report. The creation sites are:
  - `native/src/shutdown.cpp:132`, the `launch_completion` worker
    (60 per compiler);
  - the `ir_c2_contract` mock producer thread in `mock_provider.cpp`
    (5 per compiler).

  NATIVE-QA-004 attributes this pattern to its F1 runtime limitation. Per
  the review, that attribution is treated as **unresolved until
  independently established** for these tests. They are neither suppressed
  nor counted.
- *Clang data race in `concurrent-graphs`.* The report concerns
  `malformed_prioritized_receipt`, a function-local-static `unique_ptr`
  global in the mock provider. Two threads ran that mock DSO's static
  destructor callbacks (`cxa_at_exit_callback_installed_at`) from
  `SharedLibrary::~SharedLibrary()` → `dlclose`, both inside concurrent
  `ams_mel_session_close` calls. No frame is in C2 or metadata code. The
  attribution evidence is in the next table.

Attribution evidence for the `concurrent-graphs` race (one process per run,
`TSAN_OPTIONS=halt_on_error=1`):

| Program | Runs | Races | Race location |
|---|---|---|---|
| R1 `concurrent-graphs`, Clang TSan | 100 | 4 | all `malformed_prioritized_receipt` static destructor |
| R1 `concurrent-graphs`, GCC TSan | 100 | 0 | — |
| **R0** (`90d7769`) `concurrent-graphs`, Clang TSan | 100 | **11** | all the same static destructor |
| Session-only probe, Clang TSan | 200 | **57** | all the same static destructor |
| Session-only probe, GCC TSan | 200 | **8** | all the same static destructor |

The session-only probe was used for attribution only and is not committed.
It runs four threads, each doing 16 serialized `ams_mel_session_open` plus
concurrent `ams_mel_session_close` on the mock provider, with **no C2 or
metadata calls**. It reproduces the identical report on both compilers.

The race is therefore pre-existing:

- it is present in R0 at a similar rate;
- it is independent of C2, metadata, the production correction and the R1
  instrumentation;
- it involves concurrent provider-DSO unload of the test mock, not the
  object lifetime this task corrects.

The R0 runs above simply did not sample it. It is recorded here as a **new,
separate finding (NATIVE-QA-005 F-R1-1)**, not fixed, suppressed or waived.
Whether the defect lies in the mock's static teardown or in concurrent
`dlclose` of a shared provider handle has not been established. That belongs
to a later campaign item.

### R1 after integrating `origin/main` (`45e9052`)

`origin/main` advanced to `51e8755` (PR #342) during R1 and was merged
normally into the branch (merge `45e9052`, no conflicts). The merge brings
image/stream changes only. Relative to `ece0471` it touches none of
`ir_c2.cpp`, `test_ir_c2.c`, `completion_probe.hpp`, `shutdown.cpp` or the
C2 parts of the mock. Every lane below was rebuilt and rerun on the merged
tree.

Focused non-TSan suite, 58 cases, `ctest -j8 --timeout 600 --repeat until-fail:20`:

| Tree | Result |
|---|---|
| GCC / Clang Debug and Release, Clang ASan, GCC / Clang UBSan | **58/58 ×20** each |
| GCC ASan (`detect_leaks=1`) | **57/58**: `c2_metadata_lifetime_concurrent-graphs` ended with `SEGFAULT` in one repetition. |

The GCC ASan `SEGFAULT` is **unresolved (F-R1-2)**:

- CTest captured no ASan report, no `DEADLYSIGNAL` line and no test
  output, and no core was kept. The fault location is therefore unknown.
  The run's per-test `LastTest.log` was later overwritten by the full GCC
  ASan run, and the kernel log is not readable here, so no further evidence
  can be recovered. The only surviving record is
  `build/qa005/log/r1m/focused-gcc-asan.log`. It shows exit
  `***Exception: SegFault` after 0.02 s, in one of 12 starts of the case;
  the other 11 passed before CTest stopped on the failure.
- I did not reproduce it:
  - five further sessions of the identical CTest invocation (×20 each, cores
    enabled) had 0 failures;
  - a load test ran 480 standalone `concurrent-graphs` processes, 8 at a
    time, under the same `ASAN_OPTIONS`, with 0 non-zero exits and 0 cores.
  These later successes say nothing about the cause. They show only that
  the failure is rare. They do not show that it is environmental, that it
  lies outside this PR's test, or that it is fixed.
- A 0.02 s segfault without an ASan report is consistent with a fault early
  in the process, before or outside ASan's signal handling, but that is not
  established. One candidate is the case's own concurrent Session Close,
  which unloads the shared mock DSO concurrently (the F-R1-1 mechanism).
  That remains a hypothesis, not an attribution.
- It is not counted as a pass, not attributed to a runtime limitation and not
  waived. The same case already shows the pre-existing provider-unload race
  F-R1-1 under TSan, but no link between the two has been established.

Focused TSan, five processes per case (58 cases, 290 processes per compiler):

| | GCC 14.2 | Clang 19.1.7 |
|---|---|---|
| Exit 0 | **224** | **225** |
| Exit 66 | 66 | 65 |
| `heap-use-after-free` / lifetime report | **0** | **0** |
| `thread leak` | 64 | 61 |
| `data race` | 2: one `setenv`/`getenv` in `ir_c2_contract` (F-R1-3), and one F-R1-1 static-destructor race in `concurrent-graphs` (`TrackListResponse`, `mock_provider.cpp:7857`, two threads inside `SharedLibrary::~SharedLibrary`) | 4: all `setenv`/`getenv` in `ir_c2_contract` (F-R1-3) |
| Construction-failure cases exit 0 | 10/10 | 10/10 |

The thread leaks come from the same 13 test names as before. Across both
compilers, 125 point at `native/src/shutdown.cpp:132` (`launch_completion`)
and 5 at the mock producer threads (`mock_provider.cpp:4540/4548`). All
remain **unresolved and uncounted**.

**F-R1-3 — `ir_c2_contract` environment race (new, unresolved).**

- *What TSan reports.* `test_ir_c2.c` `main` calls `setenv`/`unsetenv`
  (for example lines 1045, 1409 and 1410) while a completion worker kept
  alive by an earlier case is still running. That worker is in
  `ams_mel_test_completion::event()` (`completion_probe.hpp:71`, test-facade
  only), which calls `getenv("AMS_MEL_TEST_LIFETIME_LOG")` and `fopen`.
  Concurrent `setenv` and `getenv` is not thread-safe in POSIX.
- *This PR did not change any code involved.* The test, the probe header and
  the worker are byte-identical to `origin/main` and to R0.
- *Unmodified main cannot show it under GCC TSan.* With
  `halt_on_error=1`, every run stops first at the F2 `heap-use-after-free`
  (30/30). With `halt_on_error=0`, all 30 runs report the F2 use-after-free,
  an `unlock of an unlocked mutex` and a thread leak, and no race. Each run
  ends at a `CHECK` failure (`test_ir_c2.c:255`) before reaching the later
  `setenv` calls.
- *Neither tree ever exits 0.* `test_ir_c2` has no arguments, one process per
  run, `TSAN_OPTIONS=halt_on_error=1`, GCC 14.2:

| Tree | Runs | Exit 0 | `setenv` data race | `thread leak` only | UAF |
|---|---|---|---|---|---|
| R1 before merge (`ece0471`) | 60 | **0** | **9** | **51** | **0** |
| R1 merged (`45e9052`) | 60 | **0** | 43 | 17 | 0 |
| R1 merged, earlier sample | 30 | 0 | 3 | 27 | 0 |
| R1 working tree before commit, earlier sample | 30 | 0 | 18 | 12 | 0 |

No other data race occurred in any of these runs.

- *Variation between samples.* The `setenv`-race share ranges from 10% to
  72% between samples of the same code (`ece0471` and `45e9052` do not differ
  in any involved file). That fits a timing-dependent race in the test, not a
  change of behaviour. I did not establish the cause of the spread.
- *Not resolved here.* The race is in test-facade/test-harness code, not in
  the C2 metadata lifetime. It is recorded rather than fixed: fixing it means
  changing `test_ir_c2.c` environment handling or the shared completion
  probe, which is outside this correction. It is neither suppressed nor
  counted, and its attribution is unresolved until reviewed independently.

### R1 native, ABI and repository gates

All rows are for the merged tree (`45e9052`).

| Gate | Result |
|---|---|
| Full native, GCC 14.2 Debug / Release, Clang 19.1.7 Debug / Release | **1,412/1,412** each (main's 1,397 + 15) |
| Production shutdown (`AMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON`), Debug / Release | **22/22** each |
| Full GCC ASan / Clang ASan | **1,407/1,412** each: the 5 pre-existing F5 RF ProductRx guard-page cases |
| Full GCC UBSan | **1,410/1,412**: the 2 pre-existing vendored `HotRegion.h` cases |
| Full Clang UBSan | **1,405/1,412**: the same 5 + 2 pre-existing cases. No C2 test fails in any full-sanitizer tree. |
| ABI vs `origin/main` `51e8755`, tests OFF, GCC Debug and Release | **380 → 380 identical** (`cmp` of the sorted export lists and SONAMEs), SHA-256 `4d88c7a3da57df16e34b7723f7171432e5b7d1401bf2d4ca8699add866344b48`; SONAME `libams_mel_c.so.0`; 0 `ams_mel_test_*` |
| `make check-mel-api-coverage` | pass: IR audit **103**, MEL regression controls **86**, validator |
| `make generate-mel-api-coverage` | pass |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta` | pass: regressions, denominator, exclusion, unverified-promotion, qualification and limitation changes all **0** |
| `make test-policy` | pass |
| `make check` | pass: native **1,412/1,412**, production shutdown **22/22**, Ada format, Ada suite, final newlines, `git diff --check` |
| `make test-python` | **1,392** tests OK |
| `make test-rust` | **1,163 passed, 0 failed, 19 ignored** |
| `alr -C ada build` / `alr -C ada/tests run` | pass / pass (58 `PASS` lines; the only "fail" text is inside a test name) |
| Pinned documentation build (`docs_ci.py build` under `alr -C docs/toolchain exec`: GNAT 16.1.0, GNATdoc 26.0.0, enhancer 0.1.8, rustdoc 1.98.1) | pass at `45e9052`: 3,428 files, coverage 5,665/5,677, 125 GNATdoc warnings, Rustdoc 1,986 HTML, Python reference 349 HTML, `manifest.json` SHA-256 `a10bf0f221cf9380837a0766c4b6607e8a191ed56deef78cca135949b2d09a7e` |
| `make test-documentation-source` | **no result at `45e9052`** (attempt 3 hit its own 600 s `timeout`; see below) |

Two documentation attempts failed because of how I invoked them, not
because of the code; both logs are kept under `build/qa005/log/r1m/`.

- Attempt 1:
  - `docs_ci.py` refused to build (`source qualification: working tree
    differs: docs/native-qa-005-c2-metadata-lifetime.md`), because the
    uncommitted ledger edits were present. The edits were stashed and the
    build rerun on the clean commit.
  - `make test-documentation-source` ran without `GNATDOC_PREFIX` and stopped
    with a `KeyError`.
- Attempt 2: the gate was run with `GNATDOC_PREFIX` but outside the pinned
  Alire toolchain, so `source_epoch.toolchain()` rejected the host GNAT
  (`unqualified GNAT`; 0 tests ran).
- Attempt 3: run as CI runs it, under `alr -C docs/toolchain exec` with
  `GNATDOC_PREFIX` set. It printed 4 `... ok` lines and was then killed by
  my 600 s `timeout`. The host was shared with other agents' GNATdoc
  matrices, and no `Ran`/`OK`/`FAILED` line was written. It is a timeout,
  not a pass or a failure. Log:
  `log/r1m/docs-source.attempt3-timeout600.log`.

### R1 after the second `origin/main` integration (delivered tree)

`origin/main` then advanced to `9835060dcab054c7edcb59c7207b10ae4b9d350c`
(PR #345, RUST-IR-047, and the IRMEL-ADA-050 Stacked Image listener). I
merged it normally once, with no conflicts, giving
`0d466100deebaa88d8442a364f5a5d9a762608f4`, tree
`67be6d1005dd44a342c609f889875851d97c401b`.

What the merge brings in:

- native changes only in `ir_stacked.cpp`, `exports.map` (+4 exports),
  `abi.h`, the vendored stacked-image headers, and the stack-listener tests
  and mock;
- Ada, Python and Rust changes, plus coverage records for other tasks.

`native/src/ir_c2.cpp`, `native/src/internal/` and
`test_c2_metadata_lifetime.c` are byte-identical to `45e9052`, so the R1
sanitizer, mutation and TSan evidence above applies to the delivered C2
code unchanged. The integration gates below were rerun on `0d46610`. They
are the ones affected by the merge: native builds, the ABI, cross-language
suites, coverage and documentation. The sanitizer campaigns were **not**
repeated, because no file they qualify changed.

| Gate (on `0d46610`) | Result |
|---|---|
| GCC 14.2 / Clang 19.1.7 Debug and Release builds (`-Werror`) | 0 errors, 0 warnings each |
| Full native, all four trees | **1,419/1,419** each |
| `c2_metadata_lifetime_*`, GCC Release, `--repeat until-fail:20` | **15/15** (300 runs) |
| Production shutdown, Debug / Release | **22/22** each |
| ABI vs `origin/main` `9835060`, tests OFF, GCC Debug and Release | **384 → 384 identical**, SHA-256 `f784a454e6db5bbbbea29ae730d6dd9ac295095a8a5386f68c2a54edb5397487`; SONAME `libams_mel_c.so.0`; 0 `ams_mel_test_*` |
| `make check-mel-api-coverage`, `make generate-mel-api-coverage` | pass; no tracked file changed |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta` | pass; regressions, denominator, exclusion, unverified-promotion, qualification and limitation changes all **0** |
| `make test-policy`, `make check` | pass |
| `make test-python` | **1,393 tests OK** |
| `make test-rust` | **1,170 passed, 0 failed, 19 ignored** |
| `alr -n -C ada build`; `alr -n -C ada/tests run` | pass; 58 `PASS` lines, 0 failures |
| Pinned documentation build (`docs_ci.py build` under `alr -C docs/toolchain exec`) | pass: 3,435 files, coverage 5,688/5,700, 125 GNATdoc warnings (informational), Rustdoc 1,992 HTML, Python reference 349 HTML; `manifest.json` SHA-256 `da11a17c8243b4d1f05fb4d9ac29202e289965c4e47f93d2e7a1971bd87bfc5b` |
| `make test-documentation-source` (under `alr -C docs/toolchain exec`, `GNATDOC_PREFIX` set, no timeout) | **Ran 11 tests in 1025.078s, OK** |

Logs are in `build/qa005/log/r2/` (ignored).

The earlier R1 measurements before the merge (`ece0471`) were 1,411/1,411
native, 21/21 shutdown and the same sanitizer and ABI outcomes. They are
superseded by the table above.

## Regression coverage

`native/tests/test_c2_metadata_lifetime.c` is compiled as C11 and uses only
the existing mock provider and `tests/test_thread.h` (public pthreads, no C11
threads). Every case asserts that no `MetadataState` was destroyed while
locked and that exactly zero remain live at the end:

| CTest case | Contract exercised |
|---|---|
| `close-after-c2`, `-enabled`, `-comms` | Attached / Enabled / CommsTest-registered C2 closed first. The receiver alone keeps the state, Receive reports STREAM_STOPPED, and the state is freed by metadata Close |
| `close-before-c2` | Metadata Close first, so the channel keeps the state until C2 Close |
| `queued-events` | Queued events drain after C2 and Session Close, and event views outlive the receiver |
| `registration-failure` | A failed Open publishes no receiver, and the provider-retained callback state is freed only at C2 teardown |
| `detach-retry`, `detach-retry-metadata-last` | A failed detach keeps the state (PROVIDER_FAILED), and the Close retry releases it in either order |
| `pending-request`, `pending-request-metadata-last` | Deferred C2 cleanup runs on KeepAlive completion. The receiver stays Active until retirement and is then STOPPED |
| `repeated` | 32 attach/teardown cycles over Attached/Enabled, CommsTest on/off and both Close orders |
| `concurrent-close` | 64 cycles of C2 Close racing metadata Close on two pthreads behind a barrier |
| `concurrent-graphs` | Four threads, each with 16 independent graphs closed in alternating order. Setup is serialized because the mock's re-entry hooks are documented as unsynchronized. *(R2)* An anchor Session held by `main` keeps the provider DSO loaded until every worker has joined |
| `construction-allocation-failure`, `construction-system-error` | *(R1)* A throwing `MetadataState` construction keeps the original Open status mapping and diagnostics, publishes nothing, is never counted as live, keeps the one-shot attempt and leaves Close unaffected |

The probe `ams_mel_test_c2_metadata_states(size_t *live, size_t *destroyed_locked)`
exists only when `AMS_MEL_BUILD_TESTS=ON` (`AMS_MEL_ENABLE_TEST_FAILPOINTS`)
and is added only to the test-facade export map. It is absent from the
production library (0 `ams_mel_test_*` symbols measured). Since R1 its
second output counts destruction during an active metadata Close lock scope,
observed through an atomic marker rather than the mutex.

**Mutation control (R0).** The original Close was restored in a copy of the tree
(`build/qa005/mutant-src`). That copy's test source predates only the
serialized setup in `concurrent-graphs`; every other case is identical. It
gave these results:

- GCC Debug: 9/13 cases fail at `locked == 0U`. The four passing cases are
  those where the receiver is not the last owner (`close-before-c2`,
  `registration-failure`, `detach-retry`, `pending-request`).
- GCC ASan (`detect_leaks=1`): the same deterministic `locked == 0U` failure.
  ASan itself reports nothing, which matches the hidden-in-glibc analysis.
- GCC TSan: `heap-use-after-free` in `pthread_mutex_unlock` ←
  `~lock_guard` ← `ams_mel_ir_c2_metadata_close` for `close-after-c2` and
  `detach-retry-metadata-last`.

## Qualification results (R0)

*Historical. These results qualified `ea75a1b`/`90d7769` with the R0
instrumentation. The current results are under [R1](#r1--review-corrections).*

All results are local measurements. Nothing was inferred from hosted CI.
Options used throughout:

- ASan: `-O1 -g -fno-omit-frame-pointer -fno-sanitize-recover=all -fsanitize=address`.
- UBSan: the same with `-fsanitize=undefined`.
- TSan: `-g1 -fno-omit-frame-pointer -fno-sanitize-recover=all -fsanitize=thread`
  at `-O0` for GCC (F7, `stringop-overread` at `-O1`) and `-O1` for Clang.
- Clang sanitizer links: `-DCMAKE_EXE_LINKER_FLAGS=--driver-mode=g++`.
- Runtime options: `ASAN_OPTIONS=detect_leaks=1:halt_on_error=1` (focused),
  `UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1`,
  `TSAN_OPTIONS=halt_on_error=1`.

There are no suppressions and no instrumentation changes, and no test,
assertion or timeout was weakened.

**Affected C2 suite (56 CTest cases):** the 13 new cases plus
`ir_c2_contract`, all 13 `channel_disable_c2_*`, all 17
`c2_comms_registration_*`, `c2_submission*`, `c2_finish_exception_*` and
`ir_c2_system_response_*`.

### Focused, non-TSan

`ctest -j8 --timeout 600 --repeat until-fail:20` over the 56 cases:

| Tree | Result |
|---|---|
| GCC 14.2 Debug / Release | **56/56 ×20** each |
| Clang 19.1.7 Debug / Release | **56/56 ×20** each |
| GCC ASan, leak detection on | **56/56 ×20** |
| Clang ASan, leak detection on | **56/56 ×20** |
| GCC UBSan / Clang UBSan | **56/56 ×20** each |

### Focused TSan

Five independent processes per case (one CTest invocation each), classified
from the first report:

| | Unmodified main (GCC) | Candidate GCC 14.2 | Candidate Clang 19.1.7 |
|---|---|---|---|
| Cases run (processes) | 43 pre-existing (215) | 56 (280) | 56 (280) |
| Exit 0 | 75 | **215** | **215** |
| `heap-use-after-free` (F2) | **95**, all at `ams_mel_ir_c2_metadata_close`, in exactly the 19 NATIVE-QA-004 F2 tests | **0** | **0** |
| Data race / other application report | 0 | **0** | **0** |
| `thread leak` (F1 runtime limitation) | 45 | 65 | 65 |
| Of the 43 pre-existing cases, exit 0 | 75/215 | 160/215 | 160/215 |

- **F2 is resolved.** 17 of the 19 F2 tests now exit 0 in 5/5 runs on both
  compilers.
- **The remaining two F2 tests are F1, not F2.** `channel_disable_c2_pending`
  and `ir_c2_contract` (along with `c2_submission*`,
  `c2_finish_exception_*`, `ir_c2_system_response_*` and the two new
  `pending-request` cases) exit 66 only because of the exit-time
  `ThreadSanitizer: thread leak`. These tests are F1 because:
  - every contract assertion passed first. Each `ir_c2_contract` log has its
    `PASS: C IR C2 …` line, and each `pending-request` log has its
    `PASS: NATIVE-QA-005 …` line;
  - 60 of the 65 leak reports per compiler point at the production completion
    worker created in `launch_completion` (`native/src/shutdown.cpp:132`),
    joined by `pthread_clockjoin_np`;
  - the other 5 per compiler point at the mock `std::thread` producer in
    `ir_c2_contract` (`mock_provider.cpp`, `c2-delayed`/`c2-coexist`). That
    is the same mock thread class NATIVE-QA-004 attributed to F1's follow-up.
  - The mechanism is the confirmed, standalone-reproduced F1
    `pthread_clockjoin_np` interception limitation. It is not counted as a
    pass and not suppressed.

### Full native matrix

`ctest -j8 --timeout 600 --output-on-failure`, tests enabled:

| Tree | Result |
|---|---|
| GCC 14.2 Debug | **1,409/1,409** (main's 1,396 + 13) |
| GCC 14.2 Release | **1,409/1,409** |
| Clang 19.1.7 Debug | **1,409/1,409** |
| Clang 19.1.7 Release | **1,409/1,409** |
| Production shutdown (tests OFF, `-DAMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON`, GCC Debug mocks) | **21/21** Debug, **21/21** Release |

Full sanitizer matrix (`ASAN_OPTIONS=detect_leaks=0:halt_on_error=1`, as in
NATIVE-QA-004; leak detection was on for the focused runs above):

| Tree | Result | Failures, all pre-existing |
|---|---|---|
| GCC ASan | **1,404/1,409** | the 5 F5 RF ProductRx guard-page cases |
| Clang ASan | **1,404/1,409** | the same 5 F5 cases |
| GCC UBSan | **1,407/1,409** | `ir_image_candidate_preproc-malformed`, `ir_track_metadata_contract`: vendored `HotRegion.h:43/47` load of invalid `HotRegionTypeEnum` value 4 (recorded by NATIVE-QA-002) |
| Clang UBSan | **1,402/1,409** | the 5 F5 cases plus the same two vendored `HotRegion.h` cases |

No C2 test fails in any full-sanitizer tree. Unmodified main, built from
`git archive origin/main native` with the same Clang UBSan flags, fails
exactly the same 7 tests (7/7 reproduced).

### ABI and exported symbols

For each of `git archive origin/main native` (base) and the candidate, a
tests-OFF GCC production build was made in Debug and Release. Exports were
taken from `readelf --dyn-syms --wide` (defined `ams_mel_*`: type, binding,
visibility, versioned name, sorted), and SONAME from `readelf -d`:

| | Base | Candidate |
|---|---|---|
| Defined `ams_mel_*` | 380 | 380 |
| SHA-256 of sorted list (Debug and Release) | `4d88c7a3da57df16e34b7723f7171432e5b7d1401bf2d4ca8699add866344b48` | identical |
| `ams_mel_test_*` in production library | 0 | 0 |
| SONAME | `libams_mel_c.so.0` | `libams_mel_c.so.0` |

`git diff --stat origin/main -- native/include native/src/exports.map ada python rust`
is empty.

### Repository and language gates

Run serially on the committed candidate (`ea75a1b…`, identical native, test
and coverage content to the delivered HEAD). The shared `native/build*`
trees were used by one command at a time:

| Gate | Result |
|---|---|
| `make check-mel-api-coverage` | pass: IR audit **103** tests, MEL regression controls **86** tests, validator |
| `make generate-mel-api-coverage` | pass |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta` | pass: regressions, denominator, exclusion, unverified-promotion, qualification and limitation changes all **0**; one task record |
| `make test-policy` | pass |
| `make check` | pass: build-tree isolation, native **1,409/1,409**, production shutdown **21/21**, Ada format check, Ada suite, final newlines, `git diff --check` |
| `make test-python` | **1,392** tests OK, plus `compileall` |
| `make test-rust` | **1,146 passed, 0 failed, 18 ignored** |
| `alr -C ada build` / `alr -C ada/tests run` | pass / pass (58 `PASS` lines, no failure) |
| Pinned documentation build (`docs/tools/install_docs_toolchain.sh`, then `docs_ci.py build` under `alr -C docs/toolchain exec`: GNAT 16.1.0, GNATdoc 26.0.0, enhancer 0.1.8, rustdoc 1.98.1) | pass; verified local-not-deployable bundle: 3,418 files, 5,636/5,648 documented, 125 warnings, manifest `9e5bf438fd6849e45dc5a5426ed00ab813332705d3c6493a5f02d2b37ab522d9` |
| `make test-documentation-source` (pinned interpreter, `GNATDOC_PREFIX` set as in CI) | pass: **11/11** OK |

An earlier `make check-mel-api-coverage` attempt on the uncommitted tree
correctly failed. One control copies only tracked files into a temporary
repository, which did not yet include the new task record, so the changed
`ir_c2.cpp` units were unreviewed there. It passed once the record was
committed. The first `make test-documentation-source` invocation omitted
`GNATDOC_PREFIX` (`KeyError` in `setUpClass`, 0 tests run). That is an
invocation error, not a result; the gate was rerun with the variable set.

## Coverage evidence

`docs/coverage/changes/native/ir/native-qa-005.json` is a source-only
revalidation (`changes: []`) of the two changed `native/src/ir_c2.cpp`
units: `@context` (MetadataState and test probe) and
`ams_mel_ir_c2_metadata_close`. Their predecessor is `baseline` because no
earlier task checkpointed those units. The affected IDs are the three C2
`registerMetadataCallback` overloads served by the base C2 metadata owner
(CommandStatus, BIT_Configuration, BIT_Status) and the C2 family exposure of
`Channel::registerMetadataCallback(ChannelCommsTestRep)`. No status,
qualification, denominator, exclusion or historical evidence changes.

R1 refreshed the record in place, because the record is task-owned and not
yet merged:

| Unit | R0 fingerprint | R1 fingerprint |
|---|---|---|
| `@context` | `0cff859a…900d` | `c21adcc0053aa18329e59a2565d9e94c55be5b9bbedc3e4903d90021acfd41c7` |
| `ams_mel_ir_c2_metadata_close` | `7c47ddff…d3fb` | `5960aea10710d87a2d9d7cd1548a971b0661cfdb7def44c453e45c3fffd7d575` |

The `reason` and `qualification` texts now describe the R1 probe and its
construction-failure failpoint. Predecessors (`baseline`), affected IDs and
`changes: []` are unchanged.

The scope splitter keeps the new test-only helpers as their own unchecked
units (`namespace.admit_metadata_state` and
`namespace.class MetadataCloseScope.MetadataCloseScope`); no reviewed unit
was replaced. An intermediate R1 draft initialised the probe in a
constructor body that `scripts/mel_scopes.py` rejects as an unsupported
macro declaration. That would silently have fallen back to whole-file
scoping, so the probe was restructured (a default member initializer and a
named helper) until the splitter again produced per-declaration units.

## Environment

- Debian 13.8 (trixie), Linux `6.12.122+deb13-amd64` x86-64, glibc
  `2.41-12+deb13u6`, CMake 3.31.6, Ninja 1.12.1, Python 3.13.5.
- GCC `14.2.0 (Debian 14.2.0-19)`. Runtimes: `libasan8`, `libubsan1` and
  `libtsan2`, all `14.2.0-19`.
- Clang `19.1.7 (3+b1)`. Runtime: `libclang-rt-19-dev 1:19.1.7-3+b1` (static
  `libclang_rt.{asan,ubsan_standalone,tsan}-x86_64.a`).
- Rust 1.98.1 (stable toolchain), GNAT 14.2.0, GPRbuild Pro 18.0w.
- Build trees: `build/qa005/<compiler>-<config|sanitizer>`, one per compiler,
  configuration and sanitizer. Each was built and tested serially.

## Remaining sanitizer limitations (not changed here)

- **F1:** the `pthread_clockjoin_np` TSan thread-leak runtime limitation. It
  still makes TSan exit 66 for any test that completes a production
  completion worker. *(R1: attribution for this PR's C2 tests is treated as
  unresolved until independently established; the exit-66 results are not
  counted as passes.)*
- **F3/F4:** mock and other data races in non-C2 families.
- **F-R1-1 (new, recorded in R1):** a pre-existing TSan data race on the mock
  provider's `malformed_prioritized_receipt` static destructor during
  concurrent `ams_mel_session_close`/`dlclose`. It reproduces with no C2 or
  metadata calls and is unresolved.
  *(Merged run: the same mechanism also showed up once on GCC, on the
  `TrackListResponse` static.)*
- **F-R1-2 (new, unresolved):** a single GCC ASan `SEGFAULT` in
  `c2_metadata_lifetime_concurrent-graphs` with no captured report. It did
  not reproduce in 100 further CTest repetitions or 480 standalone
  concurrent processes. Those successful reruns are not evidence of its
  cause, which is unknown and unclassified.
- **F-R1-3 (new, unresolved):** the `ir_c2_contract` `setenv`/`getenv`
  TSan race between the test's `main` and a retained completion worker in
  the test-facade completion probe. Code that this PR does not change.
- **F5:** RF ProductRx guard-page probes under sanitizers.
- **F6:** Clang full-tree TSan link failure in
  `test_ir_buffer_allocation.cpp`. Focused Clang TSan builds only the C2
  targets.
- **F7:** GCC `-O1` TSan `stringop-overread`. GCC TSan uses `-O0`.
- **F8:** `rf-job-interval-event-controls` TSan out of memory.

These belong to NATIVE-QA-006 through NATIVE-QA-011 (F-R1-1 to F-R1-3 to be assigned)
and are not started here.

## R2 — final test-infrastructure correction

### Review findings and corrections

Independent review of `a16661f9041c12bb54ef348087294d669b2377c9` found two
problems, both in this PR's own test infrastructure. The production Close
correction, the P2-1 probe (atomic Close-scope marker, no mutex access during
destruction) and the P2-2 construction semantics (no user-declared
constructor, probe as last member) are **unchanged**:
`native/src/ir_c2.cpp` is byte-identical to R1 (`sha256`
`93e9bfa6dafb…`), so the task-owned coverage fingerprints are unchanged.

1. **Construction-failure failpoint environment.** R1's
   `case_construction_failure` called `setenv` after Session, C2 and (for
   the system-error case) Enable had started, and `unsetenv` after Open. The
   library reads the failpoint with `getenv` from the opening thread, while
   provider/completion threads may already exist. That is the same unsafe
   `setenv`/`getenv` pattern as F-R1-3.

   *Correction:* the test no longer calls `setenv` or `unsetenv`. CTest
   provides `AMS_MEL_TEST_C2_METADATA_STATE_FAILURE` through the test's
   `ENVIRONMENT` property, so it is in the process environment before `main`
   runs and stays the same for the whole process. Before any library call,
   `main` checks that the variable equals the selected case's value
   (`allocation` or `system-error`). It must be absent for the other 13
   cases, and a mismatch exits with a diagnostic. A failpoint that is
   missing or left set by mistake therefore cannot turn into a silent pass
   or a misattributed failure.
2. **`concurrent-graphs` coupled to provider-library unloading.** Each
   worker's `ams_mel_session_close` could release the last loader reference
   and `dlclose`/re-`dlopen` the mock DSO while other workers were running.
   That is the F-R1-1 mechanism and the leading (unproven) hypothesis for
   F-R1-2, neither of which is under test here.

   *Correction:* `main` opens an anchor Session on the same mock before
   starting the workers and closes it only after all four have joined and
   `live_states() == 0`. Worker Session Close then only drops a reference,
   so the DSO stays loaded throughout. Everything under test still runs
   concurrently on four threads: C2 Close, metadata Close in both orders,
   Session Close and the ownership assertions. Setup stays serialized as
   before.

The 15 case names, their CTest registration and all assertions are
otherwise unchanged; no case was removed, weakened or skipped.

### What R2 does not establish

- **F-R1-1** (mock static-destructor race during concurrent provider
  unload) is *avoided* in `concurrent-graphs`, not fixed. It stays open for
  the sanitizer campaign.
- **F-R1-2** (the single GCC ASan `SEGFAULT`, no report, no core) is
  unchanged as a record. Its root cause is **not** established. That R2
  removes concurrent unloading from that case is not evidence that unloading
  caused it, and R2 runs without the failure are not counted as a
  resolution.
- **F-R1-3** (`ir_c2_contract`'s `setenv`/`getenv`) is in `test_ir_c2.c`,
  which R2 does not change.
- Unattributed TSan exit-66 thread-leak reports are not counted as passes.

### R2 integration

`origin/main` advanced to `88f98fe88ea63c55827cad5ff1d185506cf9e25d`
(RUST-IR-048) and was merged normally once: merge
`e8ffdc4c7d0e955f1602c4aab8e56e97d3547bbd`, tree
`039de917098f3644a4ff67e7d77e0e5fdb599117`, no conflicts. It brings Rust
sources, tests and the task's coverage record and document only. No native,
Ada or Python file changed relative to `0d46610`.

### Reused evidence

Reused unchanged, because neither their sources nor their dependencies
changed (production `native/src/**`, `native/include/**`, `exports.map`,
`mock_provider.cpp`, Ada and Python are byte-identical to `0d46610`; the
R2 `CMakeLists.txt` edit is inside `if(AMS_MEL_BUILD_TESTS)`):

- the production ABI comparison: 384 → 384 identical, SHA-256
  `f784a454…7487`, SONAME `libams_mel_c.so.0`, 0 `ams_mel_test_*`;
- `make test-python` (1,393 OK) and `alr -n -C ada/tests run`;
- the R1 sanitizer evidence for every C2 test other than
  `test_c2_metadata_lifetime`.

### R2 qualification

All rows are for R2 commit `067ee5dff640347b2661d1da7e100b6483715c28`,
tree `b711f6675817adc28248b9c1fa5ed3c32f1d1007`. Logs are in
`build/qa005/log/r3/` (ignored).

**Focused `test_c2_metadata_lifetime` (15 cases).**

| Lane | Result |
|---|---|
| Builds: GCC/Clang Debug, Release, ASan, UBSan, TSan, and the 3 mutant trees | 14 builds, exit 0, **0 warnings** (`-Werror`) |
| Environment guard: `construction-system-error` with the variable unset | exits **1** with a diagnostic before any library call (expected) |
| Environment guard: `repeated` with `…=allocation` left set | exits **1** with a diagnostic (expected) |
| GCC/Clang Debug and Release, `--repeat until-fail:20` | **15/15** each |
| GCC/Clang ASan (`detect_leaks=1:halt_on_error=1`), ×20 | **15/15** each |
| GCC/Clang UBSan (`halt_on_error=1`), ×20 | **15/15** each |
| `concurrent-graphs`, GCC ASan, `--repeat until-fail:200` | **200/200** passed (the R1 case for F-R1-2; see the caveat below) |

**Focused TSan** (`halt_on_error=1`), one process per run, 5 runs per case
(75 per compiler):

| | GCC 14.2 | Clang 19.1.7 |
|---|---|---|
| Exit 0 | **65** | **65** |
| Exit 66 | 10 | 10 |
| `heap-use-after-free` | **0** | **0** |
| `data race` | **0** | **0** |
| `thread leak` | 10 | 10 |

All 10 non-zero exits per compiler are `pending-request` and
`pending-request-metadata-last` (5 each). Each printed its `PASS:` line and
was then reported as a `thread leak` at exit (exit 66). That is the
completion-worker pattern of F1, but for these cases the attribution is
**not** independently established. They are **not counted as passes**.

In R1, the GCC and Clang TSan data races in `concurrent-graphs` (F-R1-1)
came from concurrent provider unloading. That case had 0 races here, as
expected once unloading is excluded. It is an isolation result, not a fix
of F-R1-1.

**Mutation controls** (copies of the R2 tree, each with exactly one
change, under `build/qa005/mutant-src` and `mutant2-src`):

| Mutant | Build | Result |
|---|---|---|
| 1: main's Close ordering (`delete owner` back inside the lock scope) | GCC Debug | **8/15 fail** at `locked == 0U`: `close-after-c2`, `-enabled`, `-comms`, `queued-events`, `detach-retry-metadata-last`, `pending-request-metadata-last`, `repeated`, `concurrent-graphs` |
| 1 | GCC ASan | `close-after-c2`: **`heap-use-after-free`** in `~MetadataCloseScope` ← `ams_mel_ir_c2_metadata_close` (exit 8) |
| 1 | GCC TSan | `close-after-c2`: **`heap-use-after-free`** (2 reports, same frames; exit 8) |
| 2: R0 `MetadataState() noexcept {}` reintroduced | GCC Debug | **2/15 fail**: exactly `construction-allocation-failure` and `construction-system-error` |

*(R3 classification check of the GCC ASan row.)* The R2 aggregate line in
`log/r3/run.out` reads `mutant asan close-after-c2 exit=8 uaf=0`. The `uaf`
count there is **a logging artifact, not the classification**. That
`ctest` call ran without `--output-on-failure`, so the console log it
counted (`log/r3/mutant-asan.log`, 695 bytes) contains only CTest's
`***Failed` summary and no sanitizer text. The raw test output is in the
same run's `mutant-gcc-asan/Testing/Temporary/LastTest.log`. It was
preserved before any later run as `log/r3/mutant-asan-LastTest.log`
(SHA-256 `e6e1f33f76d6a2b67aec7584766c1cc0e7cc5f7abe3223a2d8630811ea13ea5a`).
It contains exactly one
`ERROR: AddressSanitizer: heap-use-after-free`:
- **Access:** `#0 std::__atomic_base<unsigned long>::fetch_sub`,
  `#1 ~MetadataCloseScope` (`ir_c2.cpp:308`), `#2
  ams_mel_ir_c2_metadata_close` (`ir_c2.cpp:1878`),
  `#3 close_metadata`, `#4 case_close_after_c2`.
- **Memory:** freed by T0 via the `MetadataState` `shared_ptr` control
  block, and previously allocated by T0 in `__allocate_guarded<…MetadataState…>`.
- **Summary line:** `SUMMARY: AddressSanitizer: heap-use-after-free`.

The row above is therefore correct: an actual use-after-free of the
`MetadataState`, detected by ASan. The R3 script runs this step with
`--output-on-failure` and reports both the console and raw counts.

R1's mutant 1 failed 9/15; R2's failed 8/15 in this run. The difference is
`concurrent-close`. When C2 Close wins the race, metadata Close is not the
last owner and the defect does not occur, so that case is timing-dependent
under the mutant. Its test source is byte-identical between R1 and R2.
As a check, I ran that case directly 20 more times against the same
mutant binary: **7/20 failed** at `locked == 0U` (diagnostic only; no
qualification campaign was repeated). The deterministic cases all still
detect the defect, including `concurrent-graphs` with the anchor Session in
place.

**F-R1-2 caveat.** The 200 passing GCC ASan runs of `concurrent-graphs`
(and the R1 reruns) show only that the failure is not observed in the
isolated configuration. They do not establish what caused the original
R1 `SEGFAULT`, which remains unclassified.

**Native, repository and documentation gates on `067ee5d`:**

| Gate | Result |
|---|---|
| Full native, GCC/Clang Debug and Release | **1,419/1,419** each |
| Production shutdown (`AMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON`), Debug / Release | **22/22** each |
| `make check-mel-api-coverage` | pass |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta` | pass; regressions, denominator, exclusion, unverified-promotion, qualification and limitation changes all **0** |
| `make test-policy`, `make check` | pass |
| `make test-rust` (re-run because RUST-IR-048 was merged) | **1,176 passed, 0 failed, 19 ignored** |
| Pinned documentation build (`docs_ci.py build` under `alr -C docs/toolchain exec`) | pass: 3,435 files, coverage 5,688/5,700; `manifest.json` SHA-256 `6c191b6768426707af7c38fc4d370e4d83fd792b232e0584f9ff34121dbb4280` |
| `make test-documentation-source` (same environment, `GNATDOC_PREFIX` set) | **Ran 11 tests in 2621.314s, OK** |
| Working tree after all gates | clean (0 changed files) |

Python, the Alire tests and the production ABI comparison were reused
from `0d46610` under the conditions listed in *Reused evidence*. The R1
sanitizer evidence for the other C2 tests (`ir_c2_contract`,
`channel_disable_c2_*`, `c2_comms_registration_*`, `c2_submission*`,
`c2_finish*`, `ir_c2_system_response`) was not re-run: neither those tests
nor the code they exercise changed.

## R3 — final integration qualification

The R2 independent technical review of
`41247e547f4bd62fa55e104486574e7ea960c948` passed with no further
implementation corrections requested. R3 integrates current `origin/main`,
reconciles the coverage checkpoints and requalifies the merged tree. The
production Close correction, both P2 corrections, the R2 test
infrastructure and all 15 regression scenarios are unchanged.
`native/tests/test_c2_metadata_lifetime.c` and
`ams_mel_ir_c2_metadata_close` are byte-identical to R2.

### R3 integration

- Normal merge of `origin/main` `6bbbfe030344ed1af2f07c4d4864215df4c84881`
  (PRs #347 IRMEL-ADA-051, #343 PY-MEL-046 and #349 IRMEL-ADA-052) into
  R2 HEAD `41247e5`, giving `97b728813c6782f3c9fdefaf5673788a8595aa81`,
  tree `7bf51d033dc4df91043c173e181d75a2de5f562e`. No conflicts.
- #347 edits `native/src/ir_c2.cpp`: the `ams_mel_ir_c2_enable` Return
  diagnostic and a new include. #349 adds the public export
  `ams_mel_ir_buffer_observe_addresses_v1`. Both also edit
  `native/CMakeLists.txt` and `native/tests/mock_provider.cpp`.

### Coverage checkpoint reconciliation

After the merge, `MEL_BASE=origin/main make
check-mel-api-coverage-delta` failed with
`contradictory evidence for ('native/src/ir_c2.cpp', '@context'):
['irmel-ada-051', 'native-qa-005']`. Both task records had checkpointed
that unit as independent successors of `baseline`, with different
fingerprints. Under the predecessor rule in `scripts/mel_changes.py`, a
later change must explicitly join the live tip. Only this task's
record was changed (commit `b8ba61d`):

| Unit | Before | R3 |
|---|---|---|
| `native/src/ir_c2.cpp` `@context` | `c21adcc0…41c7`, predecessor `baseline`, 4 affected IDs | `3192050119737bee0abe0ab2419a6e3c5cec50ee4a33a13b374c5d868b942b58`, predecessor **`irmel-ada-051`**, 5 affected IDs (this task's 4 plus `Channel::enable()` from IRMEL-ADA-051; a superset) |
| `native/src/ir_c2.cpp` `ams_mel_ir_c2_metadata_close` | `5960aea1…d575`, `baseline` | unchanged |
| `native/CMakeLists.txt` `file` | not checkpointed | `b5ee059fbce7a731e94ab442a6ce9ec3df8e5bd7cec06379b52b60d6fe0b7b71`, predecessor **`irmel-ada-052`** (the live tip, itself a successor of `irmel-ada-051`), its 6 affected IDs unchanged |

The `CMakeLists.txt` checkpoint was required once the `@context`
contradiction was resolved. The delta check then reported `source requires
review: native/CMakeLists.txt#file`, because this task adds the
`test_c2_metadata_lifetime` registrations to a file that IRMEL-ADA-052
last reviewed. The IRMEL-ADA-051/052 records are not modified. No
coverage status, qualification, denominator, exclusion or historical
evidence changes. The resulting delta reports regressions, denominator,
exclusion, unverified-promotion, qualification and limitation changes all
**0**.

### R3 qualification

All rows are for commit `b8ba61da84f4a1ccd330c74974afeb395e41bb38`, tree
`51861b7fffd60f5fb6fb78510a75d2cbb279f1aa`. Logs are in
`build/qa005/log/r4/` (ignored). Every build tree was rebuilt from this
tree. The two mutant trees were regenerated from it, each differing from
it by exactly the one documented line.

**Focused C2 and Enable behaviour.** The "other C2" set is `ir_c2_contract`,
`channel_disable_c2_*`, `c2_comms_registration_*`, `c2_submission*`,
`c2_finish*`, `ir_c2_system_response` and #347's new
`ir_channel_lifecycle_c2_*` Enable/lifecycle tests (50 cases).

| Lane | Result |
|---|---|
| Builds: GCC/Clang Debug, Release, ASan, UBSan, GCC TSan, and the 3 mutant trees | exit 0, **0 warnings** (`-Werror`) |
| Clang TSan full-tree build | **exit 1**: the known F6 link failure, now in `test_ir_discovery_allocation` and `test_image_checkout_allocation`. `test_c2_metadata_lifetime` and the library linked. `test_ir_channel_lifecycle` was not reached and was built separately (exit 0, 0 warnings); see below. |
| Environment guard: failpoint unset / left set | exits **1** each, as intended |
| `test_c2_metadata_lifetime`, GCC/Clang Debug and Release, ×20 | **15/15** each |
| Same, GCC/Clang ASan (`detect_leaks=1:halt_on_error=1`) and UBSan, ×20 | **15/15** each |
| Other C2 + Enable set, all 8 of those configurations, ×5 | **50/50** each |

**Focused TSan** (`halt_on_error=1`), one process per run, 5 runs per case.
The cases are the 15 lifetime cases plus the 7 `ir_channel_lifecycle_c2_*`
cases (110 runs per compiler):

| | GCC 14.2 | Clang 19.1.7 |
|---|---|---|
| Runs | 110 | 110 |
| Exit 0 | **100** | **65** lifetime + **35/35** lifecycle (separate rerun after building the missing executable) |
| Exit 66, `thread leak` | 10 (`pending-request`, `pending-request-metadata-last`) | 10 (same two cases) |
| `heap-use-after-free` | **0** | **0** |
| `data race` | **0** | **0** |

In the main Clang run, the 35 `ir_channel_lifecycle_c2_*` results were
CTest `Not Run` (exit 8, executable missing, because of the F6 build stop).
They are recorded as **not run**, not as failures and not as passes. The
rerun after building `test_ir_channel_lifecycle` alone produced the 35/35
clean exits shown. The 10 exit-66 thread-leak results per compiler are
again **not counted as passes** and remain unattributed.

**Mutation controls on the merged tree:**

| Mutant | Build | Result |
|---|---|---|
| 1: main's Close ordering | GCC Debug | **8/15 fail**, the same 8 cases as R2 |
| 1 | GCC ASan, `close-after-c2`, now with `--output-on-failure` | exit 8; console **1** and raw `LastTest.log` **1** `ERROR: AddressSanitizer: heap-use-after-free`, with `ams_mel_ir_c2_metadata_close` in the stacks. Raw log preserved as `log/r4/mutant-asan-LastTest.log`, SHA-256 `f6901c53ae97de69c65ca76523ecae45199855cac78b2e0a0592cc25dc268d3d` |
| 1 | GCC TSan, `close-after-c2` | exit 8; **1** `heap-use-after-free` in `ams_mel_ir_c2_metadata_close` |
| 2: R0 `noexcept` constructor | GCC Debug | **2/15 fail**: exactly the two construction cases |

**Full native, sanitizer, ABI and repository gates:**

| Gate | Result |
|---|---|
| Full native, GCC/Clang Debug and Release | **1,485/1,485** each |
| Production shutdown, Debug / Release | **22/22** each |
| Full GCC UBSan | **1,483/1,485**: the 2 pre-existing vendored `HotRegion.h` cases (`ir_image_candidate_preproc-malformed`, `ir_track_metadata_contract`) |
| Full Clang UBSan | **1,478/1,485**: the 5 F5 RF ProductRx cases plus the same 2 `HotRegion.h` cases |
| Full GCC / Clang ASan, `detect_leaks=1` | **1,398/1,485** each: 82 pre-existing LeakSanitizer failures plus the 5 F5 cases. See *Full ASan leak results* below. |
| Full GCC ASan, `detect_leaks=0` (the earlier lanes' setting) | **1,480/1,485**: only the 5 F5 cases |
| ABI vs `origin/main` `6bbbfe0`, tests OFF, GCC Debug and Release | **385 → 385 identical** (`cmp`), SHA-256 `72700fb8849f509ed71a4a08cfb77e8f6e97d4bca2b3315a2ab8f12b547eed18`; SONAME `libams_mel_c.so.0`; 0 `ams_mel_test_*`. The +1 from 384 is #349's `ams_mel_ir_buffer_observe_addresses_v1`, present on both sides. |
| `make check-mel-api-coverage` | pass |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta` | pass, all change counts **0** |
| `make test-policy`, `make check` | pass |
| `make test-python` (re-run; #343 changed Python) | **Ran 1,437 tests, OK** |
| `make test-rust` | **1,176 passed, 0 failed, 19 ignored** |
| `alr -n -C ada build`; `alr -n -C ada/tests run` (re-run; #347/#349 changed Ada) | pass; **58 PASS, 0 FAIL** |
| Pinned documentation build | pass: 3,447 files, coverage 5,703/5,715; `manifest.json` SHA-256 `be3a6c73d507b57533480509290cc881cc08ab7e547a901e452f277cf12abcd6` |
| `make test-documentation-source` (`GNATDOC_PREFIX` set) | **Ran 11 tests in 1374.573s, OK** |
| Working tree after all gates | clean |

**Full ASan leak results.** Earlier full-ASan lanes ran with
`detect_leaks=0`. R3 ran the full trees with `detect_leaks=1`, a stricter
setting than any earlier full run, so these counts are not comparable with
R0–R2:

- **87 failures per compiler:** 82 are LeakSanitizer reports. The other 5
  are the F5 RF ProductRx guard-page `SEGV` cases. No test reports
  `heap-use-after-free` or another ASan memory error.
- **The four C2-named leak failures** are `common_c2-weak`,
  `common_c2-close-first`, `common_c2-cross` and `rf-c2-lifecycle`. None
  of them is a `c2_metadata_lifetime_*` or C2 metadata test.
- **Leak origins:** the leaked objects are dominated by
  `unload_quiescence.c`, `rf_product_rx.cpp` and `provider.cpp`
  allocations. The `ir_c2.cpp` frames that do appear are public
  `ams_mel_ir_c2` owners opened by `test_completion_cross_family.c`
  (`open_all`, `ams_mel_ir_c2_open`), not `MetadataState`.
- **Comparison with main:** a GCC ASan tree built from unmodified
  `origin/main` `6bbbfe0` with identical flags (`build/qa005/base-gcc-asan`,
  0 warnings) ran exactly these 82 tests with `detect_leaks=1`: **82/82
  fail with LeakSanitizer reports** (82 reports). They are pre-existing on
  main and not introduced by this PR. Their root causes are **not**
  established here.
- **Comparable setting:** with `detect_leaks=0`, matching earlier full-ASan
  lanes, the candidate's full GCC ASan tree is **1,480/1,485**. The only
  failures are the 5 F5 RF ProductRx cases.

These leak reports are **outstanding sanitizer findings** for the
sanitizer campaign. They are not suppressed, waived or counted as passes.

### Reused evidence in R3

Nothing was reused for the native, ABI, Python, Ada, coverage, policy or
documentation gates; each was re-run on `b8ba61d`. The only evidence
carried forward without re-running is:
- the R1 qualitative investigation of F-R1-1, F-R1-2 and F-R1-3;
- the 200-run `concurrent-graphs` GCC ASan lane from R2. Its test source
  and `ir_c2.cpp`'s Close unit are unchanged, and the ×20 GCC ASan focused
  lane above re-ran that case on the merged tree.

### Outstanding findings after R3

Unchanged, unsuppressed and not waived:
- **F-R1-1:** mock provider static-destructor race on concurrent unload.
  It is isolated from `concurrent-graphs`, not fixed.
- **F-R1-2:** the single R1 GCC ASan `SEGFAULT` in `concurrent-graphs`.
  Its cause is unknown; later passing runs are not evidence of a cause.
- **F-R1-3:** the `setenv`/`getenv` race in `ir_c2_contract`'s test-only
  completion probe.
- **TSan exit 66:** the `thread leak` reports in `pending-request` and
  `pending-request-metadata-last` remain unattributed.
- **Full-ASan leak reports:** the 82 LeakSanitizer failures above, pre-existing on main and newly surfaced by `detect_leaks=1`. Their attribution is not established.
- **F5, F6 (now also `test_ir_discovery_allocation` and
  `test_image_checkout_allocation`), F7, F8 and the vendored `HotRegion.h`
  UBSan cases:** as previously recorded.

All of these belong to the NATIVE-QA-006 to NATIVE-QA-011 sanitizer
campaign. None was started here.

## R5 — hosted CI integration refresh

Hosted policy CI for R3 HEAD `826194c` failed in *Check coverage
transitions on the integration tree* with `MEL transition check failed:
wrong integration parents`. The workflow passed PR base
`MEL_BASE=6bbbfe0`, but GitHub's synthetic merge (`0da11e3`) was built on
a newer main (`09daacd`, #348), so its parents were not `[MEL_BASE,
MEL_HEAD]`. Main then advanced again to `86e630d` (#350 IRMEL-ADA-053). The
identity validator in `scripts/mel_delta.py` is unchanged; the branch
was brought up to date instead.

### Integration and coverage reconciliation

- Normal merge of `origin/main` `86e630d6687c8a51bd28354e15cfe3ff36507c53`
  (#348 PY-MEL-047 and #350 IRMEL-ADA-053) into R3 HEAD `826194c`, giving
  `4f800ebcdf74c13924af7c2b541620f97c2e519a`. No conflicts.
- `native/src/ir_c2.cpp` and `native/tests/test_c2_metadata_lifetime.c`
  are byte-identical to `826194c`, and so to the reviewed R2 correction and
  its 15 cases.
- #350 changes, in shared native files: `native/CMakeLists.txt` (new
  `ir_frame_release_result` and `image_checkout_result-*` tests),
  `abi.h`, `exports.map`, `ir_stream.cpp`/`.hpp`, `mock_provider.cpp`,
  `test_ir_stream.c`, `test_image_checkout.c` and a new release-result
  layout probe. None of them is a C2 source.
- The delta check then reported `contradictory evidence for
  ('native/CMakeLists.txt', 'file'): ['irmel-ada-053', 'native-qa-005']`.
  Both records named `irmel-ada-052` as predecessor. Commit `507b3b7`
  changes only this task's record: the `CMakeLists.txt` checkpoint is now
  `f3690c13fd81544c27fcdab7ba24647d5089e3aa0eaffdfc50e8a58e066c0781`
  with predecessor **`irmel-ada-053`**. Its affected IDs are IRMEL-ADA-053's
  7 (adding `Buffer::release()` to the previous 6), a superset. The two
  `ir_c2.cpp` checkpoints are unchanged.

### R5 qualification (newly affected inputs only)

All rows are for `507b3b7672eb990493cd8dbd4e71ff501a449062`, tree
`2e980a7f842c8fb4faad54b4fbd483099bfed1b1`. Logs are in
`build/qa005/log/r5/` (ignored). Each of the 8 trees was rebuilt
incrementally from this tree.

| Gate | Result |
|---|---|
| Builds: GCC/Clang Debug, Release, ASan, UBSan | exit 0, **0 warnings** |
| `test_c2_metadata_lifetime` ×20, all 8 configurations | **15/15** each |
| Other C2 and Enable tests ×5, all 8 configurations (R4 set) | **46/46** plus the 4 `ir_c2_system_response_*` cases **4/4** each (50 total, as in R4) |
| #350's new and changed stream/checkout tests (`ir_stream_contract`, `ir_float32_contract`, `ir_frame_release_result`, `image_checkout_result-{success,refusal,unknown,throw,uncertain}`), all 8 configurations | **8/8** each |
| Full native, GCC/Clang Debug and Release | **1,491/1,491** each |
| ABI vs `origin/main` `86e630d`, tests OFF, GCC Debug and Release | **387 → 387 identical**, SHA-256 `23adceeaf198f554f9f2d3e6b8731b5fe553d17c9a065b5b79af6dd39793d1cf`; SONAME `libams_mel_c.so.0`; 0 `ams_mel_test_*` |
| `make check-mel-api-coverage` | pass |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta` | pass |
| Hosted-identity simulation: synthetic merge of `507b3b7` into `86e630d` (parents `[86e630d, 507b3b7]`, tree equal to `507b3b7`'s), with `GITHUB_EVENT_NAME=pull_request`, `MEL_BASE`/`MEL_HEAD`/`MEL_BUILD`/`MEL_PR` set as in CI | **pass** (exit 0) |
| `make test-policy` | pass |
| `make check` | pass: native **1,491/1,491**, production shutdown **22/22**, Ada format, Ada suite, final newlines, `git diff --check` |
| Working tree after all gates | clean |

**Not re-run, with reasons.** This PR's diff against main is still only
`ir_c2.cpp`, `test_c2_metadata_lifetime.c`, the test registrations in
`native/CMakeLists.txt`, its coverage record and this ledger. The
following evidence is therefore carried forward from R3 (`b8ba61d`), and
main's own CI qualifies main's changes:
- TSan, the mutation controls and the full ASan/UBSan suites. No C2
  source, C2 test or sanitizer configuration changed.
- Production shutdown, Python, Rust, Alire tests and the documentation
  builds. This PR changes none of their inputs. `make check` still builds
  the Ada suite against the merged tree.

All R3 outstanding findings are unchanged and remain open.

## Scope and limitations

- Mock-provider, single-host evidence only. There is no real provider,
  Squall, hardware or hosted-CI qualification claim.
- Only the C2 metadata receiver lifetime is corrected. No callback
  unregistration, quiescence promise or Close semantics change.
- The focused TSan scope is the C2 suite: 56 cases in R0 and 58 in R1;
  in R3, the 15 lifetime cases and the 7 `ir_channel_lifecycle_c2_*` cases.
  Full-repository TSan was not run, because of F6 and F8, and is not claimed.
- The construction-failure failpoint throws from the probe, the last
  member. It therefore models a failure after the other members were built.
  A throwing deque or condition-variable constructor is covered by the same
  language rule (no `noexcept` constructor, probe not yet constructed). That
  case is not separately injected.
- PR #333 was not modified.

## Delivered identities

### R5 (current)

- R5 integration: merge of `origin/main`
  `86e630d6687c8a51bd28354e15cfe3ff36507c53` into R3 HEAD
  `826194cc2fe01954f6a8bf14467012a64cb615ab`, giving
  `4f800ebcdf74c13924af7c2b541620f97c2e519a`.
- R5 coverage reconciliation (qualified candidate):
  `507b3b7672eb990493cd8dbd4e71ff501a449062`, tree
  `2e980a7f842c8fb4faad54b4fbd483099bfed1b1`.
- Delivered HEAD: the commit that adds this R5 ledger on top of `507b3b7`.
  It changes only this document. Its identities are reported in the PR.

### R3 (superseded by R5)

- R3 integration: merge of `origin/main`
  `6bbbfe030344ed1af2f07c4d4864215df4c84881` into R2 HEAD
  `41247e547f4bd62fa55e104486574e7ea960c948`, giving
  `97b728813c6782f3c9fdefaf5673788a8595aa81`, tree
  `7bf51d033dc4df91043c173e181d75a2de5f562e`.
- R3 coverage reconciliation (qualified candidate):
  `b8ba61da84f4a1ccd330c74974afeb395e41bb38`, tree
  `51861b7fffd60f5fb6fb78510a75d2cbb279f1aa`. All R3 results above ran on
  this commit.
- Delivered HEAD: the commit that adds this R3 ledger on top of `b8ba61d`.
  It changes only this document. Its exact commit and tree identities are
  reported in the PR, because a commit cannot contain its own hash.
- The R2 integration gap recorded below is closed by the R3 merge.
- **Integration status at delivery:** one PR behind. Just before delivery,
  `origin/main` advanced to `09daacd239f44d1e3ca101dcc4cac7ca234dcaca`
  (#348 PY-MEL-047). That change touches only Python sources, Python tests,
  Python docs and its own Python coverage records. It changes no
  `native/`, Ada, Rust or `docs/coverage/changes/native` file, and a trial
  `git merge-tree` is conflict-free. It was deliberately not merged here,
  so that the delivered candidate is exactly the qualified tree.

### R2 (superseded by R3)

- R2 integration: merge of `origin/main`
  `88f98fe88ea63c55827cad5ff1d185506cf9e25d` into R1 HEAD `a16661f`, giving
  `e8ffdc4c7d0e955f1602c4aab8e56e97d3547bbd`, tree
  `039de917098f3644a4ff67e7d77e0e5fdb599117`.
- R2 correction (qualified candidate):
  `067ee5dff640347b2661d1da7e100b6483715c28`, tree
  `b711f6675817adc28248b9c1fa5ed3c32f1d1007`. All R2 results above ran on
  this commit.
- Delivered HEAD: the commit that adds this R2 ledger on top of `067ee5d`.
  It changes only this document. Its exact commit and tree identities are
  reported in the PR, because a commit cannot contain its own hash.
- **Integration status at delivery: behind current main.** Just before
  delivery, `origin/main` had advanced to
  `245ee83e695e2aa531852f734a5e771d6baf8ba4` (PRs #343 PY-MEL-046 and #347
  IRMEL-ADA-051). A trial `git merge-tree` is conflict-free, but the
  incoming IRMEL-ADA-051 change edits `native/src/ir_c2.cpp` (the
  `ams_mel_ir_c2_enable` Return diagnostic and a new include). It also
  edits `mock_provider.cpp`, `CMakeLists.txt` and other channel families.
  Merging it changes this task's `@context` coverage fingerprint, because
  the include sits outside any declaration; `ams_mel_ir_c2_metadata_close`
  keeps its fingerprint. That merge therefore needs a coverage-record
  refresh and native requalification. It was deliberately not done in R2,
  so that the delivered candidate matches exactly what was qualified. It
  remains an outstanding integration step before any merge.

### R1 (superseded by R2)

- R1 correction commit: `ece0471` (review findings P2-1 and P2-2), on top of
  R0 HEAD `90d7769aeef536c508dd802abf6d2302e090ad0d`.
- First integration: merge of `origin/main` `51e8755`, giving
  `45e9052d49ea2136d7dc4a030ec8c7964d606982`, tree
  `a7bf4413fd5fca7a4733ab99741385195749bea9`. Every R1 sanitizer, focused,
  mutation and TSan-frequency result above was measured on this tree or on
  `ece0471`.
- Second integration: merge of `origin/main`
  `9835060dcab054c7edcb59c7207b10ae4b9d350c`, giving
  `0d466100deebaa88d8442a364f5a5d9a762608f4`, tree
  `67be6d1005dd44a342c609f889875851d97c401b`. The gates in the section on
  the second integration ran on this commit.
- Delivered HEAD: the commit that adds this ledger on top of `0d46610`. It
  changes only this document. Its exact commit and tree identities are in
  the PR re-review request, because a commit cannot contain its own hash.

### R0 (original delivery, superseded)

- Base: `origin/main` `19429bc184d2025bda64da0eca4e5de24ec5683d`, tree
  `4f86d66f9ebfb286284ee34bc69098da34ad7d58` (merged PR #336). It contains
  PR #337 merge `3c91edb870745cf4ec99bcfa540b558112147ba1`. Main was
  re-fetched before delivery and had not advanced, so no integration merge
  was needed.
- Correction commit: `f94e83531ad06b6feb750ba5b4d0de3a5553ad0d`, tree
  `16dcae0639f270778da92b78f1ade5ef639f3579`.
- Qualified candidate: `ea75a1b20745dd600e3ff42f0ab77b6d0a836db6`, tree
  `bf5d529f11c161a2b36fe47fce0eb21c3e11504d`. All repository gates and the
  pinned documentation build ran on this commit. It has the same native,
  test and coverage content as the delivered HEAD.
- Delivered HEAD: the commit that adds this section. It changes only this
  document. Its exact commit and tree identities are in the pull-request
  review request, because a commit cannot contain its own hash.
- Worktree `/home/zboll/git/ams-native-qa-005`, branch
  `fix/native-qa-005-c2-metadata-lifetime`. No other agent's worktree or
  branch, and not PR #333, was modified.
