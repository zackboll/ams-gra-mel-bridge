# NATIVE-QA-005 — C2 metadata Close lifetime correction

First task of the native sanitizer qualification campaign that is meant to
support eventual qualification of IRMEL-ADA-049 (PR #333). It corrects finding
**F2** from [NATIVE-QA-004](native-qa-004-tsan-c11-threads.md). The other
NATIVE-QA-004 findings are unchanged and remain separate campaign items
(NATIVE-QA-006 through NATIVE-QA-011). **This is not complete repository-wide
TSan qualification, and PR #333 is not unblocked by it.**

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
- **Regression.** A new compiled-C11 test, `test_c2_metadata_lifetime` (13
  CTest cases), and a private test-facade probe. The probe counts live
  `MetadataState` objects and states destroyed while their mutex was held, so
  the defect fails deterministically in ordinary Debug/Release, ASan, UBSan
  and TSan builds alike.
- **ABI preserved.** The production library exports the same 380
  `AMS_MEL_0.1` symbols, byte-identically, in Debug and Release. SONAME is
  `libams_mel_c.so.0`. No public header, export map, Ada, Python or Rust file
  changed.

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

The probe `ams_mel_test_c2_metadata_states(size_t *live, size_t *destroyed_locked)`
exists only when `AMS_MEL_BUILD_TESTS=ON` (`AMS_MEL_ENABLE_TEST_FAILPOINTS`)
and is added only to the test-facade export map. It is absent from the
production library (0 `ams_mel_test_*` symbols measured).

**Mutation control.** The original Close was restored in a copy of the tree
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

## Qualification results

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
  completion worker.
- **F3/F4:** mock and other data races in non-C2 families. No race was
  observed in the C2 suite after this change.
- **F5:** RF ProductRx guard-page probes under sanitizers.
- **F6:** Clang full-tree TSan link failure in
  `test_ir_buffer_allocation.cpp`. Focused Clang TSan builds only the C2
  targets.
- **F7:** GCC `-O1` TSan `stringop-overread`. GCC TSan uses `-O0`.
- **F8:** `rf-job-interval-event-controls` TSan out of memory.

These belong to NATIVE-QA-006 through NATIVE-QA-011 and are not started here.

## Scope and limitations

- Mock-provider, single-host evidence only. There is no real provider,
  Squall, hardware or hosted-CI qualification claim.
- Only the C2 metadata receiver lifetime is corrected. No callback
  unregistration, quiescence promise or Close semantics change.
- The focused TSan scope is the 56-case C2 suite. Full-repository TSan was
  not run, because of F6 and F8, and is not claimed.
- PR #333 was not modified.

## Delivered identities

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
