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
  CTest cases since R1), and a private test-facade lifetime probe. The probe
  counts fully constructed `MetadataState` objects and states destroyed
  during an active metadata Close lock scope, without touching the mutex.
  The defect fails deterministically in ordinary Debug/Release, ASan, UBSan
  and TSan builds alike.
- **ABI preserved.** At each base the candidate exports exactly the same
  `AMS_MEL_0.1` symbols as `origin/main`, byte-identically, in Debug and
  Release: 380 at R0 and the first R1 integration, 384 at the delivered
  integration. SONAME is `libams_mel_c.so.0`. This PR changes no public
  header, export map, Ada, Python or Rust file.
- **Delivery status: BLOCKED_PENDING_INDEPENDENT_REVIEW.** F-R1-1, F-R1-2,
  F-R1-3 and the unattributed TSan thread-leak (exit 66) reports remain open.
  None is counted as a pass, suppressed or waived. The independent review
  decides whether more corrective work is needed in this PR.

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
| `concurrent-graphs` | Four threads, each with 16 independent graphs closed in alternating order. Setup is serialized because the mock's re-entry hooks are documented as unsynchronized |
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

## Scope and limitations

- Mock-provider, single-host evidence only. There is no real provider,
  Squall, hardware or hosted-CI qualification claim.
- Only the C2 metadata receiver lifetime is corrected. No callback
  unregistration, quiescence promise or Close semantics change.
- The focused TSan scope is the C2 suite: 56 cases in R0 and 58 in R1.
  Full-repository TSan was not run, because of F6 and F8, and is not claimed.
- The construction-failure failpoint throws from the probe, the last
  member. It therefore models a failure after the other members were built.
  A throwing deque or condition-variable constructor is covered by the same
  language rule (no `noexcept` constructor, probe not yet constructed). That
  case is not separately injected.
- PR #333 was not modified.

## Delivered identities

### R1 (current)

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
