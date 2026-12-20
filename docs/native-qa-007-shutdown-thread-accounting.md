# NATIVE-QA-007 — Shutdown thread accounting and TSan runtime compatibility

Resolves NATIVE-QA-004 finding **F1** (`pthread_clockjoin_np` thread leak,
563 tests) as far as this repository can. All results are mock-provider only.
No real provider, Squall, hardware or platform was qualified.

## Outcome

- **F1 combined two different problems.** In the GCC TSan baseline at
  `0b90cc0`, 567 tests had a first report of a thread leak. The follow-up
  fence experiment attributed 550 to test-harness non-retirement and five
  to successful `pthread_clockjoin_np` joins not seen by TSan. The other 12
  involved outstanding provider graphs (3), processes leaving through
  `_exit` (7), or mock-provider `std::thread`s (2). These are classifications
  from the recorded comparison, not measurements of every individual join.
- **Test correction (wrapper commits).** The shared NATIVE-QA-002 exit wrapper
  now establishes the production fence after its quiescence proof. The wrapper
  is now applied to all **118** test executables, up from 114.
  Deliberately retained graphs are reported on stderr and left alone. They are
  not joined, not hidden and do not change the test status.
- **Production correction (shutdown commit).** Where Linux provides thread
  pidfds (kernel ≥ 6.9), shutdown waits for kernel thread exit with `ppoll` on
  its single monotonic deadline. It then retires the worker with
  `pthread_tryjoin_np`, which both tested TSan runtimes recognize. When no
  pidfd can be used, the bounded `pthread_clockjoin_np` join remains
  available. No ABI, header, export, status or timeout semantics change.
- **Result (GCC TSan, full suite, 1,491 tests):**
  - Thread-leak failures: **567 → 15**.
  - All failures: **582 → 31**.
  - **0** harness non-retirement, **0** runtime accounting and **0**
    unexplained leaks remain.
  - The remaining 15 leaks are all in classes outside F1: 7 retained graphs,
    4 mock `std::thread`s, 4 `_exit` processes.
  - The production shutdown suite is TSan-clean under GCC and Clang except
    `multi`, a pre-existing mock-provider data race (F3 class).
- **F1 disposition: partially corrected.** The tested pidfd path eliminates
  successful-join accounting reports; the fallback does not. With thread
  pidfds unavailable, the same runtime limitation showed in 9 contract-suite
  tests and 8 of 25 production cases under GCC TSan. The fallback still joins
  correctly, but neither TSan runtime tested here intercepts
  `pthread_clockjoin_np`.
- **Data races (10 in the candidate inventory, 9 on main):** the difference in
  counts includes intermittent mock and test-probe reports. Some remaining
  races are not attributed to a root cause here.
  - In the candidate's single inventory run they hit
    `completion_cross_family_exception`, `completion_retained_exception` and
    `ir_navigation_contract`.
  - Repeating those three tests 20× showed **0** races on the candidate.
    `completion_cross_family_exception` raced 1 time in 20 on main with the
    production fence.
  - On main's single inventory run the intermittent races hit
    `rf-job-pointing` and `rf-job-tx-groups` instead, and both pass in the
    candidate's run.
  - The racing accesses are in mock-held completion state and in the test
    lifetime probe. None is in the changed retirement code (see
    [Intermittent data races](#intermittent-data-races-in-the-candidate-inventory)).
  - They are recorded as backlog and not fixed here.

## Identities and environment

- Original base: origin/main `0b90cc0f24cb48fd41ff0d89b03cec36b1b3e983`
  (tree `18b9d5933ffe79abac3a966238ed16a7b2c2f904`).
- Qualified candidate: `39a3b5f151e56fbbd7baed3a7f469d2f7a258a99`
  (tree `a927e887e4ef1ba115a6372c440b308abcc7677f`, native tree
  `64fdc4afca933cd8a45202ed9d7e2a33fa03da62`). The worktree was clean for the
  entire campaign.
- Integration: origin/main was fetched once, at
  `4dc0e5ba7b38e0f10fe705d2c61c3bf657310666`, and merged normally with no
  conflicts. The merged-tree requalification is in
  [Integration](#integration-with-current-main).
- Host:
  - Linux 6.12.122 x86_64 (thread pidfds available).
  - Debian glibc 2.41, GCC 14.2.0 with libtsan2 14.2, Clang 19.1.7, CMake 3.31.6.
- Hosted native CI uses `ubuntu-24.04`. Its actual kernel and whether it takes
  the pidfd or fallback path were not measured here.

## Root cause

The completion-worker registry (`native/src/shutdown.cpp`) was already correct:

- A record exists from before `pthread_create` until a successful join.
- `ams_mel_shutdown` joins each worker with `pthread_clockjoin_np` against one
  monotonic deadline.

The NATIVE-QA-004 count of 563 mixed two different causes:

1. **Harness non-retirement (550 on main).** The NATIVE-QA-002 exit wrapper
   proved unload quiescence through TLS milestones. Those milestones are not
   joins. Almost no test called `ams_mel_shutdown`, so finished completion
   threads were never joined and TSan correctly reported them at exit. The
   baseline evidence:
   - 208 of the leaking tests had printed PASS.
   - In an experiment tree where the wrapper also called production shutdown,
     leaks fell from 567 to 16.
2. **Runtime accounting (5 on main).** When shutdown *did* run, the join used
   `pthread_clockjoin_np`. Neither GCC 14.2 nor Clang 19.1.7 TSan intercepts
   it, so TSan never sees the thread retired. The standalone probe
   (`native/tests/tsan-runtime/join_probe.c`) reproduces this in 20/20 runs
   under both compilers at `-O0` and `-O1`. In the same runs, `pthread_join`
   and `pthread_tryjoin_np` are clean in 20/20.

## Corrections

### Production: sanitizer-visible retirement (`49a81dc`)

The worker record is `{thread, task, exit_fd = -1, completed, joining}`.

- The worker takes its task under the registry mutex, runs it, destroys it,
  and then opens a pidfd for its own thread with
  `syscall(SYS_pidfd_open, gettid(), PIDFD_THREAD)`.
  - It uses the raw syscall because glibc's `pidfd_open` wrapper would raise
    the maximum GLIBC symbol version from 2.34 to 2.36.
  - `PIDFD_THREAD` is the `O_EXCL` value, taken from a constant rather than a
    macro.
- Under the mutex, the worker then publishes `exit_fd` and `completed`, reaps
  any already-exited siblings with the non-blocking `pthread_tryjoin_np`, and
  notifies.
- Shutdown takes the first worker that is completed and not already being
  joined, and marks it `joining`. It releases the lock and then:
  1. `ppoll`s the fd against the remaining time to the single `steady_clock`
     deadline, recomputing after EINTR.
  2. On readiness, calls `pthread_tryjoin_np`.
  3. Uses the unchanged `pthread_clockjoin_np` bounded join when no fd exists,
     when the poll reports any error other than timeout, or when tryjoin
     returns EBUSY. EBUSY was never observed: 0 in 24,000 probe iterations.
- A timeout clears `joining` and keeps the record. Only `retire()`, after a
  successful join, closes the fd and erases the record. A completed but
  unjoined worker still blocks the fence.

Contracts preserved:

- Timeout, cancellation and failure meanings, status codes and diagnostics are
  unchanged.
- One deadline governs every wait. Concurrent shutdown callers keep their own
  deadlines; one caller owns each join.
- Records still cover unscheduled workers.
- No provider code runs under the registry lock.
- No exception crosses the C ABI.
- Exports, SONAME, version nodes and maximum GLIBC 2.34 are identical to main.

### Tests

- `native/tests/manual/native_qa_003_shutdown.c`:
  - Resolves `__interceptor_*` first, so the fixture does not bypass Clang
    TSan's thread interceptor. The baseline production probe recorded
    sanitizer-runtime failures before this fixture correction.
  - New cases:
    - `workers`: several held workers.
    - `workers-concurrent`: 4 held workers, concurrent long and short
      deadlines, and an abandoned request.
    - `repeated`: 256 workers, checking that the open fd count does not grow.
- `native/tests/unload_quiescence.c` (`5363ca5`, `37c35d9`):
  - After the existing quiescence proof, calls `ams_mel_shutdown(0)`. If
    workers rather than loader references are pending, it retries with a
    bounded 30 s timeout.
  - OK returns the original test status.
  - A timeout on loader references (which may be deliberately retained)
    prints `NATIVE-QA-007: shutdown fence not established at exit (retained
    provider graph): <diagnostic>` and keeps the test status.
  - Any other result prints the status and diagnostic and `_Exit`s non-zero.
  - Wrapper registration now follows the last test executable: 118 executables,
    up from 114. `rf-job-user-context`, `rf-job-waveform-stream` and two others
    were previously unwrapped.

## Alternatives rejected

| Alternative | Reason rejected |
|---|---|
| `pthread_timedjoin_np` | Its deadline is CLOCK_REALTIME, so a wall-clock step would change the bounded shutdown timeout. |
| Helper thread doing an unbounded `pthread_join` | The task forbids unbounded waits. An abandoned helper is itself a leak, and a timed-out join could never be reclaimed. |
| Detach on timeout | Gives up the join guarantee that unload safety depends on. |
| TSan suppressions or `report_thread_leaks=0` | Forbidden; would hide genuine harness non-retirement. |
| Wrapper only, no production change | Viable. Rejected on the evidence in [Engineering justification](#engineering-justification-for-the-pidfd-path). |

## Engineering justification for the pidfd path

Before qualification, the question was whether about five runtime-accounting
failures justify roughly 90 added production lines. Forcing `pidfd_open` to
fail with EINVAL in the same binaries measures the effect of removing pidfd
readiness from the candidate. This is not literally the wrapper-only tree:
worker completion publication and sibling reaping are still present. The
baseline-plus-fence experiment independently shows the wrapper's benefit.

| Measurement | pidfd path | Forced fallback |
|---|---|---|
| Full-suite runtime-accounting leaks (1,491 tests) | **0** | **9** |
| Production shutdown suite failures (25 cases × 20) | 1 (`multi`, mock race) | 9 |
| Clang TSan production suite failures (25 × 20) | 1 (`multi`, mock race) | 8 |
| `pidfd_open` witness (all 25 production cases) | ok=273 fail=0 | ok=0 fail=273 |

**Decision: keep.**

- **The benefit is to consumers, not just to test counts.** The leaks in the
  fallback column come from *production* `ams_mel_shutdown` returning OK after
  a correct join. Any Ada, Python, Rust or C application that runs its own
  TSan build gets those reports from correct library code. It cannot tell them
  apart from real non-retirement, which is exactly how F1 came to be
  misclassified. With the pidfd path, a TSan leak report attributed to
  `launch_completion` again means a worker was not retired.
- **The production regression becomes a sanitizer oracle.** On main the
  regression could not run cleanly under TSan in either compiler. Now 24 of 25
  cases are clean under both. That covers the contract cases: poll, ready,
  pending, retirement, unload, unscheduled, workers and workers-concurrent.
- **The risk is contained.**
  - The bounded `join_until` implementation is unchanged and is used when the
    fd is unavailable, when polling fails other than by timeout, or when the
    ready-path tryjoin returns EBUSY.
  - Records, the deadline and status semantics are shared by both paths.
  - Both paths passed all eight non-TSan production configurations with 20
    runs per case, and the complete suite in GCC Debug. The TSan production
    configurations had the failures in the table above.
  - Mutants M1 to M3 are caught (record erased on completion; success when
    merely completed; false zero-timeout success).
  - The fd count stays bounded (`repeated`, 256 workers), and the fd is closed
    only on retirement.
- **Costs accepted:**
  - One fd per finished but not yet reaped worker. Siblings are reaped on every
    completion and launch.
  - The benefit requires working thread pidfds (introduced in Linux 6.9).
    Runtime availability can also depend on syscall policy or fd resources.
  - Linux-specific syscall use, which the facade already has.

Review should weigh that benefit against a syscall per completion and a
file descriptor per unreaped worker. The wrapper-only experiment is a viable
smaller alternative, but it leaves TSan blind to the bounded timed join.

## TSan inventory — before and after (GCC 14.2, `-O0`, full suite, 1,491 tests)

Classified by `build/qa007/classify2.py`; per-test TSVs are in
`build/qa007/log/q/`. Baseline leaks were attributed using an experiment tree
(not a candidate) whose wrapper also called production shutdown.

| Class | Main `0b90cc0` | Candidate (pidfd) | Candidate (fallback) |
|---|---:|---:|---:|
| Pass | 909 | **1,460** | 1,455 |
| Harness non-retirement | 550 | **0** | 0 |
| Runtime accounting (`pthread_clockjoin_np`) | 5 | **0** | 9 |
| Outstanding provider graph | 3 | 7 | 2 |
| `_exit` / forked child, no fence possible | 7 | 4 | 4 |
| Mock `std::thread` | 2 | 4 | 5 |
| Thread-lifecycle defect | 0 | **0** | 0 |
| Unrelated: data race | 9 | 10 | 10 |
| Unrelated: RF ProductRx SEGV (F5) | 5 | 5 | 5 |
| Unrelated: timeout (F8) | 1 | 1 | 1 |
| **Total failures** | **582** | **31** | **36** |

Per-test transitions from main to the pidfd candidate (sorted join of the TSVs):

- 541 harness non-retirement → pass.
- 5 runtime accounting → pass.
- 3 no-fence → pass: `rf-job-request`, plus `rf-job-user-context` and
  `rf-job-waveform-stream`, which are newly wrapped.
- 2 data races → pass: `rf-job-pointing` and `rf-job-tx-groups`. These are
  intermittent mock races, not fixed here.
- 7 harness non-retirement → retained graph.
- 2 harness non-retirement → data race (intermittent, pre-existing).
- 2 retained graph → mock thread.
- 1 retained graph → data race (intermittent, pre-existing).
- **No test that passed on main fails on the candidate.** Every remaining
  failure is classified below.

### Classification of every remaining thread-leak report (pidfd candidate)

| Class | Tests | Evidence | Disposition |
|---|---|---|---|
| Outstanding provider graph (7) | `common_track_finish`, `ir_c2_system_response_finish_failure`, `ir_camera_command_c2_finish_failure`, `ir_camera_protect_finish_failure`, `rf-product-rx-late-copy`, `rf-product-rx-sync-callback`, `rf-product-rx-vita` | Each prints the wrapper's retained-graph line. The fence diagnostic is "provider loader references are still outstanding (possibly retained)". | **Timing-dependent.** At the exit poll the fence sees a live library obligation, so it does not seal and the reported worker is not joined. Some scenarios deliberately retain graphs; the diagnostic does not prove every reference is permanently retained. The fallback inventory had a disjoint set of 2. In focused `until-fail:20` runs, `common_track_finish`, `common_*_detach` and `rf-job-request` showed this on their first failing invocation. Neither original candidate inventory contained a "completion workers not retired" wrapper diagnostic. |
| Mock `std::thread` (4) | `ir_c2_contract`, `ir_instrumentation_contract`, `ir_stream_contract`, `ir_track_system_response_contract` | Leak created at `std::thread::_M_start_thread` in `mock_provider.cpp` (lines 4624, 5316, 3032 and 6006). | Test-provider defect: the mock never joins its own threads. Pre-existing; on main, two of these were masked by completion-worker leaks. Out of scope (would edit `mock_provider.cpp`, which open PR #351 also changes). |
| `_exit` / forked child (4) | `ir_image_control_contract`, `rf-product-rx-negative-no-library-pin`, `rf-product-rx-negative-no-exact-lvalue`, `rf-product-rx-negative-old-close-order` | The leak stack goes through `fork()`ed child code (`test_ir_image_control.c:206–224`, `test_rf_product_rx.c:1218/1443`). The child leaves through `_exit`. | No exit fence can run in an `_exit` process. Destructive negative controls deliberately kill the provider lifetime. Changing them is out of scope. |
| Runtime accounting | none on the pidfd path; 9 on the fallback path | No fence-failure diagnostic in these wrapped runs; the forced path reproduces `pthread_clockjoin_np`'s missing TSan account. | F1 residual without usable thread pidfds. |
| Unexplained thread-lifecycle defect | **none observed** | — | — |

The nine additional fallback accounting cases were
`channel_disable_track_requests`, `common_health_comms-worker-launch`,
`common_health_return-throw`, `common_instrumentation_post-comms-allocation`,
`common_track_comms-throw`, `ir_lf_status_deferred`,
`ir_track_update_request-close-is-not-cancel`, `unload_quiescence_exit-ordering`,
and `unload_quiescence_pending-exit`. The forced-fallback inventory also
reported outstanding graphs in `channel_disable_track_deferred-detach` and
`rf-product-rx-medium-registration-throw-before`, the same four `_exit`
cases, and the four mock-thread cases plus `ir_navigation_contract`.

### Intermittent data races in the candidate inventory

With `halt_on_error=1`, TSan reports a race when it happens and stops the
process, so an exit-time leak report cannot hide an earlier race. The races
below occur during the test body: the worker frame is `task->run()`, and the
main thread is in the mock gate or in `setenv`. Their rarity makes single-run
attribution unreliable. `build/qa007/racerepro.sh` repeated each affected test
20 times per tree (L = leak, race = data race, pass = clean):

| Test | Main | Main + production fence (experiment) | Candidate |
|---|---|---|---|
| `completion_cross_family_exception` | L×20 | race 1/20 | pass 20/20 (race 1/1 in inventory) |
| `completion_retained_exception` | L×20 | pass 20/20 | pass 20/20 (race 1/1 in inventory) |
| `ir_c2_contract` | L×19, race 1/20 | L×19, race 1/20 | L×20 (mock thread) |
| `ir_navigation_contract` | L×20 | L×20 | L×20 (mock thread); race 1/1 in inventory |

A race that did not reproduce in 20 runs on main cannot be proven
pre-existing. These are classified from their stacks, whose racing accesses
lie outside the changed code:

- **`completion_cross_family_exception` and `completion_retained_exception`:**
  - Race between the main thread destroying a held mock completion lambda
    (`mock_provider.cpp:140`, through `mock_completion_gate` and
    `mock_completion_release_family`) and a completion worker still reading the
    shared exception object (`ir_c2.cpp:676` and
    `common_channel_requests.cpp:855`).
  - A mock exception-sharing race, F3 class.
- **`ir_navigation_contract`:** a worker's test-only lifetime probe
  (`completion_probe.hpp:71`, `getenv`/`fopen` of `AMS_MEL_TEST_LIFETIME_LOG`)
  races the test's `setenv`/`unsetenv` (`test_ir_navigation.c:1210`).
  Test-instrumentation race.
- **`rf-job-request-v2`:** a race at `rf_c2.cpp:62/153`, identical on main
  (F4 class).

## Qualification ledger (candidate `39a3b5f`)

- Runner: `build/qa007/qualify.sh` (stages in `build/qa007/stages/`), run once
  with no rerun.
- Summary ledger: `build/qa007/log/qualification-summary.txt` (282 lines,
  ending in `NATIVE-QA-007-QUALIFICATION-DONE`).
- Run window: 2026-12-18 22:19 to 23:12 local time.
- Environment: `ASAN_OPTIONS=detect_leaks=0:halt_on_error=1`,
  `UBSAN_OPTIONS=halt_on_error=1`, `TSAN_OPTIONS=halt_on_error=1`.
  No suppressions.

| Gate | Command / configuration | Result |
|---|---|---|
| Builds (warnings as errors) | GCC/Clang Debug and Release, GCC/Clang ASan and UBSan, GCC TSan `-O0`; Clang TSan mocks only (F6) | all exit 0, **0 warnings**, wrapper on **118** executables in each tree |
| Full native suite | `ctest -j16` in GCC Debug, GCC Release, Clang Debug, Clang Release | **1491/1491** in each |
| Full suite, fallback forced | `nopidfd 22` (EINVAL) and `nopidfd 38` (ENOSYS), GCC Debug | **1491/1491** in each |
| Production suite, tests OFF | `--repeat until-fail:20`, 25 cases; GCC/Clang × Debug/Release/ASan/UBSan, both paths | **25/25** in all 16 runs |
| Production suite, GCC TSan | pidfd / fallback | 24/25 (`multi`: mock race `mock_provider.cpp:5140`) / 16/25 (8 runtime-accounting leaks + `multi`) |
| Production suite, Clang TSan | pidfd / fallback | 24/25 (`multi`, same race) / 17/25 (7 leaks + `multi`) |
| Path witness | `LD_PRELOAD=pidfd_used.so` | pidfd ok=273 fail=0; fallback ok=0 fail=273 |
| Focused ×20, ASan | GCC, Clang; 346 tests | **346/346** each |
| Focused ×20, UBSan | GCC, Clang | 345/346: `ir_image_candidate_preproc-malformed`, the known vendored `HotRegion.h:43` invalid enum load (value 4), recorded since IRMEL-ADA-038/049. Not related to this change. |
| Focused ×20, GCC TSan | 346 tests | 334/346. Every failure is classified in the inventory section (retained graph, mock thread, `_exit` child, intermittent mock race). No runtime-accounting or lifecycle-defect leak. |
| Affected scenarios, GCC TSan | 36 tests × 20 separate processes (720 runs) | all pass except `ir_c2_contract` (17 mock-thread leaks + 3 mock races), `ir_instrumentation_contract`, `ir_navigation_contract` and `ir_stream_contract` (20/20 mock-thread leaks). On main, all four fail in the inventory. In repeated runs (×20), `ir_c2_contract` and `ir_navigation_contract` failed 20/20; the other two were not repeated on main. |
| GCC TSan inventory | full suite, both paths | pidfd 1460/1491; fallback 1455/1491 (table above) |
| ABI, tests OFF | Debug and Release vs origin/main `0b90cc0` | 387 exports, sorted lists identical (sha256 `23adceea…93d1cf`); SONAME `libams_mel_c.so.0`; version node `AMS_MEL_0.1`; 0 `ams_mel_test_*`; max `GLIBC_2.34`; no RPATH/RUNPATH; headers and `exports.map` unchanged |
| Coverage | `make check-mel-api-coverage`; `MEL_BASE=origin/main make check-mel-api-coverage-delta` | exit 0; regressions, denominator, exclusion, qualification and limitation changes all **0** |
| Repository | `make test-policy`; `make check` | exit 0; `make check` ran 1491/1491 and the production 25/25 plus Ada tests |
| Languages | `make test-python`; `make test-rust`; `alr -n -C ada build`; `alr -n -C ada/tests run` | Python 1,465 OK; Rust 1,177 passed, 0 failed, 19 ignored; Ada build and tests exit 0 |
| Docs build | pinned `docs_ci.py build` (GNATdoc 26.0.0, GNAT 16.1.0 via `docs/toolchain`) | exit 0; 5,747 entities, 5,735 documented, 125 informational GNATdoc warnings |
| Docs source | `make test-documentation-source` | **campaign run invalid (exit 2):** it ran outside the pinned `docs/toolchain` environment and so found system GNAT 14.2 ("unqualified GNAT"). Rerun as CI does it, inside `alr … -C docs/toolchain exec`: see [Integration](#integration-with-current-main). |
| Runtime probes | `run_probes.sh 20 gcc clang-19` | `join` and `tryjoin` 20/20 clean; `clockjoin` 20/20 leak in every compiler and optimization level (the residual limitation) |
| Design probe | `pidfd_probe` native 20,000; GCC TSan 2,000; Clang TSan 2,000 | `tryjoin` EBUSY after POLLIN: **0**; other failures 0 |

Earlier dedicated runs, not repeated in the campaign:

- Mutants (`build/qa007/mutants.sh`):
  - M1 (erase record on completion): caught by `retirement` and `repeated`.
  - M2 (success when merely completed): caught by `retirement`.
  - M3 (false zero-timeout success): caught by `retirement`.
  - M4 (baseline `shutdown.cpp`): passes 25/25, as expected, because the
    baseline is functionally correct.
- `workers-concurrent` under `nopidfd`: errno 0 gives 4 ok; errno 22 and 38
  give 4 fail; all exit 0.
- Invalid-flag fallback tree: 25/25 ×5.

## Integration with current main

- Fetched once: origin/main `4dc0e5ba7b38e0f10fe705d2c61c3bf657310666`.
  Merged with `git merge --no-ff`, no conflicts (`fb374fc`).
- Affected inputs from main:
  - `ir_stacked.cpp`, `abi.h` and `exports.map` (StackedImage detach outcome).
  - The mock provider.
  - The CMake test list, including the new `test_ir_detach_result_layout`
    executable.
  - Ada, Python and Rust consumers.
- Coverage: main's `irmel-ada-056` superseded `native-qa-005` for
  `native/CMakeLists.txt`. The NATIVE-QA-007 checkpoint now records the merged
  digest `fb7c7dbf…46dcf6` with predecessor `irmel-ada-056`, and keeps all 7
  affected IDs (`ddc65a9`). The other NATIVE-QA-007 sources are unchanged by
  the merge. The computed coverage ledger SHA-256 is
  `04279cd2a26bb8f7179c73bf818fb2467a9f057d8b8cb86619fcfb0652facd45`.
- The wrapper now covers **119** executables: main added one, and it is wrapped
  automatically because registration follows the last executable.
- Merged-tree requalification: `build/qa007/requalify.sh`, ledger
  `build/qa007/log/requalification-summary.txt`. Results are below.

The integration run used HEAD `ddc65a9e2bbb4a9d95aa39e0cc0c2b94c3ae911e`,
Git tree `7b6981030d22353c7ec684eab977a691ab167c75`, and native tree
`53daaa76fc1cd37d45fe69fe1f95c139f8cbcacf`. The only working-tree edit at
both endpoints was this Markdown ledger, not a build input. In particular,
the documentation-source fixtures read the committed integration HEAD.
The delivery commit completes this ledger; it does not change compiled
sources, test sources, public headers, or coverage fingerprints. The remote
`refs/heads/main` still matched the integrated `4dc0e5ba` when checked with
`git ls-remote`; no additional integration or qualification campaign was needed.

| Integrated check | Exit | Result |
|---|---:|---|
| GCC Debug, Clang Release, GCC ASan and GCC TSan builds | 0 each | 119 wrapped executables and no compiler warnings in each build |
| Full CTest: GCC Debug, Clang Release, GCC Debug forced EINVAL fallback | 0 each | 1,506/1,506 in each run |
| GCC ASan affected-area CTest, `--repeat until-fail:5` | 0 | 77/77, all 385 invocations passed; leak detection was disabled |
| GCC TSan full inventory | **8** | 1,481/1,506 passed; 25 failures classified below. Diagnostic run, not a clean sanitizer gate. |
| `make check-mel-api-coverage`; `MEL_BASE=origin/main make check-mel-api-coverage-delta` | 0 each | No changed declarations, regressions, denominator or exclusion changes, unverified promotions, qualification changes, or limitation changes |
| `make test-policy`; `make check` | 0 each | Policy, build isolation, production CTest 25/25, native CTest 1,506/1,506, Ada format and direct GPR tests passed |
| `make test-python`; `make test-rust` | 0 each | Python 1,481 OK; Rust 1,178 passed, 0 failed, 19 ignored |
| Tests-off GCC Release ABI: build main and integrated candidate, then compare | 0 each | Identical 390 versioned exports (the three additions came from main), `libams_mel_c.so.0` SONAME, `AMS_MEL_0.1` version node, max `GLIBC_2.34`; no test exports or RPATH/RUNPATH; C headers and export map unchanged against main |
| `make test-documentation-source`, run by `alr -n -s .doc-tools/settings -C docs/toolchain exec` with GNATdoc 26.0.0 and GNAT 16.1.0 | **0** | **11/11 passed** in 1,096.685 s; closes the earlier unqualified-GNAT failure. This is the local source regression suite, not the hosted browser/documentation deployment workflow. |

The new `ppoll@GLIBC_2.4` and `gettid@GLIBC_2.30` imports change the set of
required GLIBC versions, not its maximum (`GLIBC_2.34`) or the public ABI.

The focused Alire follow-up built the main Ada crate (`alr -n -C ada build`,
exit 0). The first integrated `alr -n -C ada/tests run` built successfully
but exited 1 in smoke with `AMS.MEL.RESOURCE_EXHAUSTED : async request limit
reached` immediately after the CalibrationConfiguration pass. The status
suite submits again with a one-request limit after observing a ready result;
ready-result publication and worker capture cleanup are not the same event.
That is a plausible timing explanation, not a backtrace proving the exact
failed submission. IRMEL-ADA-049 recorded the same exception in the adjacent
CalibrationConfiguration suite on an older unmodified main; that is not an
exact baseline reproduction of this integrated failure. The `--skip-build`
diagnostic also exited 1 on a missing `snapshot-addresses.log`.
An isolated direct invocation of the Alire-built
smoke executable with the qualified integrated GCC Debug test library and
mock directory passed (exit 0, 54 `PASS:` lines); an earlier relative-path
invocation failed during workspace discovery. The targeted repeat of the
full `alr -n -C ada/tests run` command then passed (exit 0, 54 `PASS:` lines),
without changing sources or test expectations. This qualifies the standalone
Alire command on the repeat, not first-run reproducibility. These results
are separate from the direct GPR pass in `make check`; every failed run is
retained as such in `r/final-alr-*.log`.

The merged GCC TSan JUnit records 11 thread-leak failures and 14 other
failures. Counts are failing test cases, not distinct leaked threads:

- **5 mock-provider threads:** `ir_c2_contract`, `ir_instrumentation_contract`,
  `ir_navigation_contract`, `ir_stream_contract`,
  `ir_track_system_response_contract`.
- **2 outstanding provider graphs:** `ir_camera_command_c2_finish_failure`,
  `rf-product-rx-worker-shutdown-throw`. The wrapper logged outstanding loader
  references; no successful fence is claimed for these runs.
- **4 forked-child `_exit` cases:** `ir_image_control_contract` and the three
  `rf-product-rx-negative-*` controls listed above.
- **8 data races:** five `comms_metadata_*` cases, `image_checkout_wait-close`,
  `rf-job-pointing`, and `rf-job-tx-groups`; one timeout in
  `rf-job-interval-event-controls`; the same five RF ProductRx guard-page
  SEGV cases as before integration. None was counted as passed based on a
  printed `PASS`.
- **0** harness non-retirement, successful-join accounting, or unexplained
  completion-worker leak cases in this inventory. The integrated EINVAL run
  established functional fallback behavior; it was not a TSan fallback rerun.
  The original forced-fallback inventory and the dual-compiler probes remain
  the fallback accounting evidence.

Raw evidence remains local under `build/qa007/log/`: `q/` and
`qualification-summary.txt` preserve the original runs (including the exit-2
`q/docs-source.log`); `r/`, `requalification.out`, and
`requalification-summary.txt` contain the integration results and exit
statuses. The integration summary SHA-256 is
`2fc03fb37c5a3e84c7ed1d31a5ed8e48551a4eb9e22fd6829f49a3a4970092f5`.
The original summary SHA-256 is
`04319d92b33586757d9fb3c5eba9988f7c978e0c659f10b85e36f7f713e26e23`.
Neither campaign was restarted.

### Subsequent main advance before publication

The pre-push check found that remote main had advanced from `4dc0e5ba` to
`63ea7b2cfd2a657c27e6b5637e6d44cc5db11a80`; no push took place. The newer
main was merged normally (`43a98df34c458c21ea744d52b72ad437d618e5d2`). It adds
C2 detach outcomes, Python StackedImage header snapshots, one native export,
and the `test_ir_c2_detach_result` executable with 16 scenarios. It also
changes the mock provider, public Ada and C declarations, and Rust ABI
checks. The NATIVE-QA-007 shutdown source, wrapper source and production
regression source are unchanged.

Checkpoint commit `8da3a68108fd64b81d0c2e9b62c3d2534157d667` (tree
`b5de95e506f1ee5f85a72c46aae4ecdd06fe453e`, native tree
`9097c66de4a286b2a8bc0446032fca032dc25d5f`) records the merged
`native/CMakeLists.txt` digest
`b873700c142ee28d7fbc119dc34b25785b69ee344428b2c43fc08c0b87e1a767`, with
`irmel-ada-056b` as its live predecessor and all seven affected IDs retained.
Targeted integration checks are recorded in `build/qa007/log/latest/`,
including the initial ABI CMake cache/source mismatch (exit 1) and the
fresh tests-off GCC Release builds and ABI comparison (all exit 0): 391
matching versioned exports, unchanged SONAME and maximum `GLIBC_2.34`, no
test exports or RPATH/RUNPATH, and unchanged headers and export map against
new main. On the newer integration, GCC Debug built with 120 wrapped
executables; full CTest passed 1,522/1,522 and focused forced-EINVAL CTest
passed 109/109, all exit 0. Focused GCC TSan exited 8 (107/109 passed):
`ir_c2_system_response_finish_failure` reported a worker leak with outstanding
loader references, and `ir_c2_contract` reported a race in the test lifetime
probe. Neither was counted as a pass.

**Delivery blocked on the new main's coverage baseline.** The direct MEL
coverage validator exited 1; the pinned documentation-source command reached
GNAT 16.1.0 but the source regression suite failed in setup (zero tests run,
Make exit 2, Alire exit 1). Both report contradictory file-level checkpoints
for `native/tests/mock_provider.cpp`: `irmel-ada-056b` and
`py-mel-050-stacked-image-headers` independently supersede `irmel-ada-056`
with different digests. The source itself is byte-identical to main. The
coverage delta resolves historical records from main separately, so adding
an otherwise valid branch-only join would not repair that baseline. A
reconciliation on main must explicitly join both predecessors, preserve
their affected IDs and attest the merged inputs. No existing feature records
or validators were altered to bypass the failure.

The tables above remain evidence for the previous source identity; their
passes are not carried forward as a pass for the newer main. No push or PR
was made while a mandatory gate was failing.

## F1 disposition

- **Partially corrected overall.** No successful-join accounting leak was
  observed with working thread pidfds in the GCC TSan inventory, the GCC/Clang
  TSan production runs, or the 720 affected-scenario runs.
- **The wrapper fixes harness non-retirement on both paths:** 550 → 0 in
  the original GCC TSan inventory. This fix does not depend on pidfds.
- **Residual, documented limitation:**
  - Without a usable thread pidfd, including on older kernels without
    `PIDFD_THREAD`, shutdown can still join correctly through the bounded
    `pthread_clockjoin_np` path. GCC 14.2 and Clang 19.1.7 TSan do not
    intercept that join.
  - The forced-fallback run observed 9 contract-suite reports and reports
    in 8 GCC and 7 Clang production cases. These are observed counts, not
    upper bounds.
  - The upstream fix belongs in the TSan runtime (an interceptor for
    `pthread_clockjoin_np`). No suppression is added for it.

## Limitations

- Mock-provider only. Outstanding loader references block a successful
  production fence; the test wrapper reports such a timeout rather than
  claiming retirement. A timeout diagnostic alone cannot establish whether
  retention is permanent.
- The pidfd benefit requires runtime support for `PIDFD_THREAD`, introduced
  in Linux 6.9. The bounded timed join remains the fallback on Linux.
- The ASan campaigns used `detect_leaks=0`; no LeakSanitizer qualification is
  claimed. `until-fail` stops each failing scenario at its first failure, so
  only successful scenarios reached the requested repetition count. The
  independent 720-process run did not stop early per scenario.
- Clang TSan results cover only the tests-off production smoke suite, which
  still has the `multi` race. They do not qualify the Clang TSan contract
  suite, which still fails to link (F6).
- Leaks associated with outstanding loader references were timing-dependent:
  two to seven failing cases across the candidate inventories. The wrapper
  reports the failed fence on stderr and preserves the original test status;
  a TSan thread-leak report still fails the run.
- The `_exit` negative controls cannot be fenced.
- The hosted CI kernel and selected retirement path were not measured. The
  witness confirms thread pidfd availability and forced unavailability locally.

## Remaining findings (backlog, not changed here)

| Finding | Tests | Class |
|---|---|---|
| Mock `std::thread` never joined | `ir_c2_contract`, `ir_instrumentation_contract`, `ir_stream_contract`, `ir_track_system_response_contract`, `ir_navigation_contract` | test-provider defect (`mock_provider.cpp`) |
| Mock completion exception sharing reports | `completion_cross_family_exception`, `completion_retained_exception` | mock-held exception state versus completion worker |
| Mock-provider races | `production_shutdown_multi` (`mock_provider.cpp:5140`), five `comms_metadata_*` cases | F3 class; distinct from the exception sharing reports |
| Lifetime-probe `getenv` vs test `setenv` | `ir_navigation_contract` | test-instrumentation race |
| RF job races | `rf-job-request-v2`, `rf-job-pointing`, `rf-job-tx-groups` | F4, unclassified |
| `image_checkout_wait-close` race | 1 | F4, unclassified |
| RF ProductRx guard-page SEGV | 5 | F5 |
| Clang TSan link failure | 4 allocation binaries | F6 |
| `rf-job-interval-event-controls` TSan timeout/OOM | 1 | F8 |
| Vendored `HotRegionTypeEnum` invalid enum load (UBSan) | `ir_image_candidate_preproc-malformed` | upstream header |
| Forked-child `_exit` leaks | 4 | test design |
| `pthread_clockjoin_np` not intercepted | fallback path only | TSan runtime (upstream) |

## Resume after the main coverage repair (2026-12-19)

- Recovered the clean task branch at `f78139cb58f1ec82339c85a224ab4d812d42d024`
  (tree `df9258784a3928f7eeba83c9316218bcfda8f355`). The earlier commits and
  all campaign logs were kept.
- Incorporated origin/main `2e7090dfba095cdcc6eaaf1abb243a08fd875404`
  (tree `4618c26bec1c2b531e46888d5ad974c5df856f3b`), the merge of PR #359.
  The ordinary `--no-ff` merge had no conflicts. Qualification ran on the
  clean integration commit `ade4718f3e3564f63719f10721e0ff739e374cf7`
  (tree `6ea78a5c5eda52f823d84b166d7dbda9480ab082`, native tree
  `9097c66de4a286b2a8bc0446032fca032dc25d5f`). This is still the local HEAD.
  **No delivered HEAD or tree, PR, or hosted CI result exists.**
- The merge changed six coverage tooling, test, record and documentation
  files. It did not change production retirement, the shared wrapper, the
  production regressions, their CMake registration, or the shutdown contract.
  A worker record still covers the unscheduled window through a successful
  join; the pidfd path releases its descriptor only at retirement, and the
  fallback retains the single monotonic deadline and exclusive join ownership.
  The wrapper preserves the test status for an outstanding loader-reference
  diagnostic without claiming that the shutdown fence succeeded.

### Coverage and executed gates

Unchanged main passed strict coverage validation in a detached worktree.
The live mock-provider file checkpoint is `mel-coverage-mock-provider-lineage`
with the union of 25 affected IDs. The task neither modifies that source nor
supersedes its checkpoint. All seven QA-007 entries match their current
predecessors and merged-source fingerprints: five shutdown units remain on
`baseline`, the CMake file on `irmel-ada-056b` (seven affected IDs), and the
production regression file on `irmel-ada-049` (five affected IDs). The QA-007
record was left unchanged. The exact-main delta used ordinary historical
reconstruction, not the special case for the older `63ea7b2` base. It reported
no changed declarations and zero regressions, denominator changes, exclusion
changes, unverified promotions, qualification changes or limitation changes.
The independently generated main and candidate ledgers are byte-identical
(SHA-256 `e6f18a65a4e403493983ebf47cc9b19b6fb856f38c7cda4699b6a8607d153304`).

| Gate | Exit | Result |
|---|---:|---|
| `make check-mel-api-coverage` on exact main and candidate | 0 each | First exact-main Make attempt was interrupted by the 30-second command timeout; no Make exit was observed for that attempt. The full background run passed. |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta`; generated-ledger comparison; `make test-policy` | 0 each | No coverage decision change; no historical record or validator edit by QA-007. |
| Native GCC Release, Clang Debug and Clang Release builds and full CTest | 0 each | 1,522/1,522 in each; 120 wrapped executables per build; no compiler warnings. |
| Tests-disabled GCC Debug production regression build and CTest, available pidfd and forced EINVAL | 0 each | 25/25 on each path. The witness recorded 273 successful opens and zero failures on the available path; zero successful opens and 273 failures with EINVAL forced. Both ran on Linux 6.12.122; this does not claim a test on an actual older kernel. |
| Focused GCC ASan and UBSan builds and CTest | 0 each | 109/109 per configuration, one pass; `ASAN_OPTIONS=detect_leaks=0:halt_on_error=1`, `UBSAN_OPTIONS=halt_on_error=1`. Not a LeakSanitizer pass or a retest of the vendored enum finding. |
| Standalone documentation version probe | 1 | Printed GNAT 16.1.0 and GNATdoc 26.0.0; the direct GNATdoc `--version` command returned nonzero. The repository toolchain check verifies the exact version string along with the pinned compiler and GPRbuild. |
| Pinned documentation build and `make test-documentation-source` | 0 each | Ran under Alire `docs/toolchain` with the pinned enhancer and GNATdoc 26.0.0. Build: 5,786/5,798 documented, 127 informational GNATdoc warnings. Source tests: 11/11 in 1,380.549 s. |
| Strict tests-disabled Release ABI comparison | 1 | Identical public ABI; extra GLIBC version nodes. See below for the subsequent symbol-level comparison and task-specific acceptance. |
| Full GLIBC symbol comparison against the two authorized additions | 1 | A third direct import, `close@GLIBC_2.2.5`, is outside the stated acceptance. |
| `ldd -r -v` on both tests-disabled Release libraries | 0 each | No missing versions or unresolved relocations on the local Debian glibc 2.41 runtime. No dynamic test at exactly 2.34 was performed. |

The resume campaign ran once and finished with
`NATIVE-QA-007-RESUME-QUALIFICATION-DONE`. Its raw output and exit ledger are
`build/qa007/log/resume-qualification.out` and
`build/qa007/log/resume-qualification-summary.txt` (summary SHA-256
`4a6e5fe75c8cd069b4b29df8f07f4a05ffa0fe7c5d85441fcf23a8ae65a2c5d6`).
Per-gate logs are in `build/qa007/log/resume/`; the full symbol comparison
and loader check are also recorded there in `glibc-acceptance.log`.

### Evidence reused without repeating campaigns

The task's native tree, mock providers, CMake inputs, and Ada, Python and Rust
inputs are byte-identical to the `8da3a68` integration. No build-tool or
deployment configuration for these gates changed in #359. The results in
`build/qa007/log/latest/` therefore remain applicable to those same runtime
inputs: GCC Debug CTest 1,522/1,522, focused forced-EINVAL 109/109, `make check`
including direct Ada and the production shutdown regression, Python 1,501
tests, Rust 1,178 passed with 19 ignored, and Alire build and smoke (54 PASS
lines), all exit 0. The tests-disabled GCC Release artifacts were also reused:
the main and candidate native inputs and build options were unchanged. Their
inventories and relocation checks were recomputed for this comparison.

Focused GCC TSan on the same native inputs remains **107/109 (exit 8)**:
`ir_c2_system_response_finish_failure` reported a worker leak with outstanding
loader references, and `ir_c2_contract` reported a lifetime-probe race. Neither
failure is waived or established as pre-existing from the stack alone. The
original inventory's **567 → 15** thread-leak failures and **582 → 31** total
failures belong to its original measured revisions, not this merge. The full
sanitizer and 20-repeat campaigns were not restarted.

F1 remains **PARTIALLY_CORRECTED**. Tested pidfd-backed joins retire workers
visibly to the tested TSan runtimes. The fallback still joins correctly when
the fence succeeds, but `pthread_clockjoin_np` remains unaccounted for by those
runtimes. The wrapper independently corrects harness non-retirement; it does
not retire workers with outstanding loader obligations or prove an observed
graph is permanently retained. Mock-provider thread leaks and races, forked
children using `_exit`, and the unrelated findings in the backlog remain
separate. Follow-up QA includes the mock/probe races, the Clang TSan contract
link failure, the RF SEGV/timeout cases, and the upstream timed-join interceptor.
No full TSan or LeakSanitizer qualification, provider hardware qualification,
or hosted-kernel result is claimed.

### GLIBC compatibility clarification and delivery blocker

The production libraries have **391** matching versioned exports from the
current main comparison, identical `AMS_MEL_0.1` version definitions and SONAME
`libams_mel_c.so.0`, no test-only exports or RPATH/RUNPATH, and no public header
or export map changes. The maximum direct GLIBC requirement of both builds is
`GLIBC_2.34`; existing imports such as `pthread_clockjoin_np@GLIBC_2.34` still
set that floor. All added symbols are available below that floor, and all
resolved on the tested glibc 2.41 host.

The original strict comparison (exit 1) found two new **version nodes**:
`GLIBC_2.4` and `GLIBC_2.30`. The operator explicitly authorized
`ppoll@GLIBC_2.4` and `gettid@GLIBC_2.30` only if they were the only additional
GLIBC symbol requirements. Comparing the complete undefined dynamic symbol
sets with `readelf --dyn-syms --wide` and `comm` found **three** additions and
no removals: `ppoll@GLIBC_2.4`, `gettid@GLIBC_2.30`, and `close@GLIBC_2.2.5`.
`close` releases the pidfd after a successful join. It did not appear in the
version-node delta because main already requires `GLIBC_2.2.5` for other
symbols. It does not increase the GLIBC floor, but it is a new direct import
and is not covered by the explicit two-symbol authorization. No repository-wide
policy explicitly prohibiting these imports was found in the reviewed ABI
policy, build scripts or CI gates. No policy, gate or production source was
changed. Delivery remains **BLOCKED** on the scope of the task-specific
acceptance; nothing was pushed and no review was requested.

### Final task-specific GLIBC acceptance

The operator subsequently authorized all three additional direct imports for
NATIVE-QA-007: `ppoll@GLIBC_2.4`, `gettid@GLIBC_2.30`, and
`close@GLIBC_2.2.5`. The unchanged direct GLIBC symbol-version floor of 2.34
is acceptable for this task. The original strict comparison and subsequent
two-symbol comparison both remain recorded as failures. This acceptance is
not a change to a repository-wide compatibility gate. Runtime tests and
relocation checks used glibc **2.41**; glibc **2.34** was not run.

## Delivery integration and qualification disposition

Main advanced through PR #351 to `add665b5e85594e5be14a67f195f0eafcb7935a7`
(tree `e6635346da8a9041d5f43704cecea13fab245273`). It was incorporated by
ordinary merge `c0b88e62daebfcf3760638b6c58c7b384b3d3276`. The candidate for
the affected-input run was `0d3e6846750ce6cb9759a978300af87f2c2eded3`
(tree `fb52f391286d31e8235d1ba536321c715f8b348a`). The final fetch before
delivery review found the same main commit and tree; no further integration
or requalification was triggered. No branch was pushed, and there is no
delivered HEAD/tree, PR, synthetic merge identity, or hosted CI result.

The merge changed the shared native mock and native, Ada and Python tests,
not production retirement, the wrapper, the production regression source,
or public headers. The task's CMake checkpoint now follows `native-qa-006`
and covers the union of its four affected IDs and the existing seven. The
merged fingerprint is
`4420dff046da5e7aaf14c0f14394603e6b7d7add99684696433a64413bd1694d`.
The other six task checkpoints, historical records and validators were not
changed. Exact-main reconstruction ran through the normal coverage path;
the main and candidate ledgers were byte-identical, SHA-256
`e6f18a65a4e403493983ebf47cc9b19b6fb856f38c7cda4699b6a8607d153304`.

| Gate | Exit | Result |
|---|---:|---|
| Exact-main strict validation; candidate `make check-mel-api-coverage`; `MEL_BASE=origin/main make check-mel-api-coverage-delta`; ledger comparison; `make test-policy` | 0 each | No changed declarations, regressions, denominator or exclusion changes, unverified promotions, qualification changes or limitation changes. |
| Native GCC/Clang Debug and Release builds and full CTest | 0 each | 1,522/1,522 in all four configurations; 120 wrapped executables per build. |
| Tests-disabled production build and shutdown regression, available pidfds and forced EINVAL | 0 each | 25/25 on each path. Witness: 273 successful opens with pidfds available, 273 failed opens with EINVAL forced, and no opposite outcomes. Both paths used the same Linux 6.12.122 host, not separate kernel installations. |
| Focused GCC ASan and UBSan builds and CTest | 0 each | 118/118 each, including the updated Image/Track fixtures. ASan had leak detection disabled. |
| Focused GCC TSan build and CTest | 0 / 8 | 114/118 passed; four diagnostics classified below. |
| Tests-disabled GCC Release builds and task-authorized ABI comparison | 0 each | 391 identical versioned exports, unchanged headers, version definitions and SONAME, no test-only exports or RPATH/RUNPATH. Exactly the three authorized direct GLIBC additions and no removals; floor unchanged at `GLIBC_2.34`. `ldd -r -v` resolved both builds on glibc 2.41; no glibc 2.34 runtime test. Earlier strict exit 1 is not overwritten. |
| `make check` | 0 | Build isolation, production 25/25, native 1,522/1,522, Ada format/tests and repository checks passed. |
| `make test-python` | **2** | Native prerequisite passed, then Python ran 1,502 tests with one failure; `unittest` exited 1. Delivery blocker below. |
| `make test-rust`; `alr -n -C ada build`; `alr -n -C ada/tests run` | 0 each | Rust: 1,178 passed, 19 ignored. Alire smoke: 54 `PASS:` lines. |
| Pinned documentation build and `make test-documentation-source` | 0 each | Build: 5,786/5,798 documented, 127 informational warnings; source tests: 11/11 in 1,815.992 seconds. Both used the repository's pinned documentation environment. |

The campaign ran once. `build/qa007/log/delivery/qualification.out` ended in
`NATIVE-QA-007-RESUME-QUALIFICATION-DONE` (SHA-256
`1e58ee3723ee00debb4afa2696d17501a2ea70808f3b85f33b94e000468af571`). The
per-gate logs and `summary.txt` remain beside it. Older inventories and
probes establish historical behavior only; the full sanitizer inventories,
20-repeat campaigns and join probes were not rerun. The 107/109 focused GCC
TSan result above is the prior run, not this run's 114/118. The historical
GCC counts remain 567 → 15 thread-leak failures and 582 → 31 total failures.

### Focused GCC TSan: four retained failures

| Scenario | Current diagnostic and prior evidence | Classification |
|---|---|---|
| `ir_c2_contract` | The probe reads the `AMS_MEL_TEST_LIFETIME_LOG` environment string at `completion_probe.hpp:71`; the main thread updates the environment through `setenv` at `test_ir_c2.c:1419`. The original unmodified `0b90cc0` GCC baseline recorded the same probe-versus-`setenv` race in `build/qa007/log/q/rr-base-gcc-tsan-ir_c2_contract-17.log`; IRMEL-ADA-056B's main run also recorded that race class. | Pre-existing test-instrumentation race. Not the separate mock-provider thread leak also seen historically in this executable. |
| `ir_c2_detach_result_ticket-fail` | A finished KeepAlive worker remained unjoined at exit. The case checks refused deferred detach and intentional retention; the exit fence reports outstanding loader references. The same scenario and worker-creation path reported a thread leak in IRMEL-ADA-056B's Clang TSan run before QA-007, including the first invocation of its focused repeat. See its qualification note and retained `tsan-c2-rep10.log`. | Previously observed completion-worker leak in a deliberately retained graph case. No successful join misaccounted for here. |
| `ir_stacked_foundation_deferred-detach-fail` | The KeepAlive worker in `scenario_pending_both` is finished but unjoined after a refused deferred detach with no retry owner. The wrapper reports outstanding loader references. The original unmodified GCC baseline (`base-gcc-tsan-full.xml`) reported a leak for the same scenario and KeepAlive creation path; it was also seen in the diagnostic join-primitive comparison. | Pre-existing worker leak in an ownership-retention scenario. The fence did not succeed; this is not fallback join accounting. |
| `ir_stacked_foundation_ticket-fail` | Finished KeepAlive worker from `scenario_detach_ticket`; the test checks `CLEANUP_RETAINED` and refused detach, and the wrapper reports outstanding loader references. The same case and creation path reported a thread leak on unmodified main in the earlier IRMEL-ADA-056B Clang TSan comparison (`main-san-tsan.run.log`). | Previously observed worker leak in a deliberately retained graph case; no successful fence or missed accounting of a completed join. |

The three retained-graph cases passed their test-body assertions but failed
CTest under TSan. The retirement path does not override retention or force
unload; the wrapper emits the refused-fence diagnostic. In these test cases,
the explicit refusal and retention assertions give evidence beyond that
diagnostic. Earlier observed failures establish that these mechanisms are
not new to QA-007; they do not establish identical frequency or scheduling
on the exact incorporated main. The prior candidate's successful invocations
of the three cases do not establish baseline equivalence. None of the four
reports demonstrates a missed **successful** pidfd join, and none is counted
as a pass. F1 remains **PARTIALLY_CORRECTED**. The older-kernel timed-join
accounting gap, separate mock-worker failures, forked-child `_exit` behavior,
and other outstanding sanitizer findings remain as recorded above. No full
TSan or LeakSanitizer qualification is claimed.

### Delivery blocker: ordinary Python regression gate

`build/qa007/log/delivery/python.log` records one failure in
`CommonChannelTests.test_multiple_views_are_independent_and_weak`, C2 subtest.
`assert_expired` completed, so the expired view's calls returned the expected
failure statuses. The subsequent exact lifecycle-log comparison at
`python/tests/test_common_channel.py:197` failed: after the
`library_unloaded` snapshot, it saw a second `completion_owner_destroyed_2`,
plus `safe_owner_destroyed_2` and `worker_return_boundary_2`, in addition to
the two expected rejected-request destruction events. It did not see another
provider dispatch. The extra lines are completion probes and are consistent
with an earlier CommsTest worker finishing after the test's unload marker.
That marker is not a worker-retirement fence. This explains the assertion's
shape, but does not prove how often baseline or candidate can produce it.

No retained exact-main reproduction of this Python failure was found. The
unchanged test and earlier passing runs are not proof that the candidate's
scheduling changes are unrelated. **Delivery is blocked** by the failed
ordinary Python gate and unresolved baseline attribution. Preserve the
failure and compare the focused C2 weak-view case on the exact main and
candidate under matched conditions before deciding whether a test-observation
fix or a candidate correction is required. No additional campaign or rerun
was started, and no gate was waived.

## R1 — Python lifecycle observation

### Frozen comparison

The comparison used the exact main and candidate identified above, with clean
detached sources and separate build directories. Both used GCC/G++ 14.2.0,
Ninja Debug, `AMS_MEL_BUILD_TESTS=ON`, the same mock-provider source, and Python
3.13.5 with `-W error`. The original `test_multiple_views_are_independent_and_weak`
method was run in 100 fresh processes on each side, alternating the first side
between iterations. The method exercised C2 and Image as written. A local
observer copied the complete lifetime trace before each subtest's log could be
removed, without changing the test assertions. The per-process timeout was
25 seconds. Both sides passed **100/100**. Neither reproduced the assertion
failure, and the result is not a basis to infer equal failure rates or timing.
The original failing log was not rerun, replaced or invalidated. Copies of it
and the uncommitted pre-R1 ledger are under `build/qa007/r1`, with hashes in
`frozen.sha256`. The bounded driver, per-process output and lifetime logs are
retained there; `compare.tsv` has SHA-256
`c9a5623a766391eee3219c6c23ccb95b1481d53b88580e728c2ccf6d33cfdc24`.

### Contract and correction

- A weak View owns a consumption handle, not the channel or Session; its
  handle can remain open after the source closes. It must not pin the provider,
  and its operations must fail closed when the source is gone. An earlier
  admitted request can still own a provider graph until completion cleanup.
- `library_unloaded` is a mock static destructor's marker **inside** `dlclose`,
  not evidence that `dlclose` returned. See the NATIVE-QA-002 ownership analysis
  and its `worker-unload` case, which has previously demonstrated an unload
  marker before worker retirement. The result returned by Wait is a cached
  result, not a pthread join. The actual join guarantee is provided separately
  by successful `ams_mel_shutdown`, as specified in `native/include/ams_mel/abi.h`
  and NATIVE-QA-003.
- `complete_comms` consumes the future and exits the provider-result scope
  before finishing the channel claim. `run_comms_worker` then reaches the
  facade-only return probe; the task's last input owner writes the final-owner
  probes. If the main thread drops the remaining Session reference in this
  interval, unload may be observed before any of those tail diagnostics. Both
  frozen revisions have this ownership order and contain no join on the
  ordinary request/channel/Session Close path. The recorded extra events match
  this allowed order. Their source and ownership, not just the absence of new
  dispatch, establish that the specific assertion was invalid. The comparative
  frequency remains unknown.

The Python test now observes unload while the View is still open, then uses
the existing non-sealing test probe to wait for the prior completion tasks
and their diagnostics before starting the exact post-expiration comparison.
The observer is bounded at 5 seconds and does not stand in for the production
fence. The no-prior-requests path still requires unload at Session Close with
no waiting. Teardown must report the channel destruction and unload exactly
once, in order. Only the named facade completion diagnostics are allowed
after the unload marker and before the stable snapshot. The rejected
KeepAlive, CommsTest and Capabilities checks, exact two rejected-owner events,
and no activity on repeated View Close still apply. A deterministic log test
accepts the original facade-only tail and rejects late dispatch, duplicate or
missing unload, and reversed control/manager destruction. The Python test
and its structured checkpoint have no public API or coverage-status change.
Both corrected focused tests passed against both isolated frozen builds.
No production, native fixture, or sanitizer suppression was changed to fix
the assertion, and the original failed gate was not waived.

### Current-main integration

Main advanced to `111f16f83c82def1054195770ec60afc9e60950b`
(tree `d339671d40339bad1fd7217bbfab057b081ffa45`) through PRs #360 and #361.
It was integrated by ordinary merge `340eca995b4808be687ba286917eeb7ad9ae75fc`.
The integrated inputs including both coverage records are
`82e4b8c6cf3861b6b41cab5570357c9bab70dcb8`
(tree `6238e7086218b7926f2d55a12d7d24a972059786`). The Health work adds an
upstream production export and changes the shared mock and CMake tests;
the Rust Track metadata work is inherited from main. The QA-007 CMake
checkpoint now follows `irmel-ada-056c`, preserves all 11 affected IDs, and
pins `dcff5073dfb96bebc8acd0f8764e26dbb2876f9133b1110cf60b12a890bef66c`.
The first exact-base delta check rejected the changed frozen Python test
scope before its new evidence checkpoint was recorded (exit 2). With the
reviewed checkpoint in place, the exact-base delta passed with no changes.
Both tests-disabled GCC Release builds have 392 matching versioned exports,
no public-header or map changes relative to the new base, and exactly the
same three accepted GLIBC imports, no removals and a 2.34 floor. Relocation
checks ran on glibc 2.41 only. The new export count reflects upstream Health,
not a QA-007 ABI change.

Fresh exact-main and integrated coverage ledgers are byte-identical (SHA-256
`1fdae1a77607def9d4def90ef5aff424353ee0bb40ac46e0a0408abb9ec68caf`). GCC Debug
CTest passed 1,543/1,543. The tests-disabled production shutdown suite passed
25/25 on each path (273 successful pidfd opens, or 273 forced failures,
respectively). The tests and source changes inherited from main do not
modify QA-007's shutdown, wrapper or production regression sources. The
original sanitizer matrix was not restarted; the four findings above and
F1 **PARTIALLY_CORRECTED** remain in force. There is no new full TSan or
LeakSanitizer claim.

Preserved R1 failed attempts in `build/qa007/r1`:

- `integrated-python.log`: native prerequisite passed 1,543/1,543 and the
  corrected weak-view test passed. The full Python suite exited 2 at the
  Make level after 19 failures in 1,503 tests. Eighteen were child imports
  with an invalid/partial ELF facade while the shared test tree was being
  rebuilt. One `stacked-keepalive-throw` child reported SIGABRT with empty
  output. This separate signature predates QA-007: NATIVE-QA-006 reproduced
  it on unchanged `6bbbfe03` (2/30) and its candidate (3/30), and
  IRMEL-ADA-053 independently reproduced it with immutable DSOs. A focused
  R1 check of the historical Stacked child passed 30/30 on each frozen
  revision; that does not disprove the existing failure or tie this specific
  abort to the concurrent rebuild. No Stacked fix or waiver was applied.
- `rust.log`: initial exit 101 from undefined RF symbols during linking to
  the shared build directory. Both symbols are present in the final
  immutable facade. `cargo test --offline --locked --manifest-path
  rust/Cargo.toml --workspace` with a separate Cargo target directory and
  the immutable facade/provider copies passed (1,189 passed, 19 ignored).
- `ada.log`: initial Ada regression link could not find `-lams_mel_c` while
  the build-isolation check also used the production tree.
- `alire-smoke.log`: Alire refused the manually overridden existing
  `AMS_MEL_TEST_PROVIDER_DIR` environment variable before running a test.
  The next attempt in the shared tree also failed during binding because
  GNAT 14 and GNAT 16 objects had been written to the same build directories.
- `docs-build.log`: the docs tool correctly rejected the dirty ledger
  in the working checkout. Pinned `docs_ci.py build` succeeded from the
  clean `82e4b8c6` checkout, including its internal manifest verification:
  5,790/5,802 documented elements and 127 informational warnings. Manifest
  SHA-256 `6fb823a524e277e420342a53aa4739f642ad828c59d597dc1aac27f78be6ff3a`
  binds that source, not a later ledger-only commit.

The corrected integrated focused tests passed **4/4**. The full Python gate
with the immutable facade and mock copies (`make -o test-native
TEST_TREE=<immutable fixture directory> test-python`, after the native
prerequisite had passed) exited **0**: **1,503/1,503** in 143.220 seconds,
including byte-compilation. This resolves the C2 weak-view assertion blocker
without waiving the original failure or claiming to have fixed the unrelated
Stacked subprocess intermittency. Build-tree isolation, Ada formatting and
the changed-declaration documentation check also passed. The direct Ada
regression against the rebuilt facade and immutable mock included the
production-linked example for immediate and deferred StackedImage, C2, and
Health detach. The original pinned
documentation-source suite remains evidence for the earlier integrated run;
it was not restarted as part of the Python correction.

A local negative control injected `comms_sent` only after the expired-view
calls returned their correct errors. The exact post-expiration comparison
failed both C2 and Image subtests, demonstrating that diagnostics from real
new dispatch cannot be hidden by the corrected snapshot boundary. This
temporary control did not alter the tracked test or provider.

`make test-policy` passed after both reviewed checkpoints were in place.
The full corrected Python log SHA-256 is
`8d7348a89c91155cb8cd01981e56c4e47c11b2280db90b4ef534be904bf28e1d`;
the earlier R1 Python attempt is retained under SHA-256
`44f5c01f8768e5bbd5258407990c0485f8dee96ee35a3428bc350524b241e7c3`.
The manual-review handoff binds the final ledger commit, delivered tree and
GitHub synthetic merge commit separately. The integrated Alire library build
passed; the separate clean-checkout Alire smoke is not a claimed pass in
this ledger. Original Alire qualification for the frozen candidate is
recorded above.

## R2 — Explicit test retention classification (PR #362)

The independent review found that the old exit wrapper treated a loader
timeout as permission to pass. A facade loader obligation can instead mean
temporary ownership or an unexpected leak. The production shutdown, facade
ABI, mock implementations, and Python/Rust/Ada sources are unchanged from
`31bf48b98ecd1349d8f8638df6db8b4d19ec55e9`.

### Exit contract and scenario audit

The wrapper first waits at most 30 seconds for the existing test observation
of completion tasks, `dlclose` and unloading-thread TLS milestones. It does
not seal that observation yet: an outstanding test-owned Session may still
need to unload on another thread during shutdown. The wrapper then polls the
production fence and gives an ordinary timeout the full 30-second bounded
retry, even when the poll reported loader obligations. It seals the test
observation only before returning to normal process exit. The production
fence, not the test observation, proves worker joins. Explicit CTest fixture
timeouts allow for both bounded wrapper waits.

Only an exact scenario declaration plus `AMS_MEL_TIMEOUT` with the facade's
outstanding-loader diagnostic can take the retained path. The declaration is
independent of the diagnostic; the latter only distinguishes a live loader
obligation from a worker-only timeout. The retained path reports that the
fence was **not** established. Hard errors, worker-only timeouts after the
bounded retry, and an unexpectedly clean shutdown for a declared retained
scenario fail. The wrapper preserves a nonzero original test status and uses
`_Exit(70)` or `_Exit(71)` for an otherwise successful test that did not meet
its exit contract. It does not force unload or suppress sanitizer reporting.

The audit compared the 1,543 original CTest entries and their executable
links, the retained diagnostics from two earlier configurations, a fresh
full Debug run of the frozen PR, and the corresponding scenario bodies.
There are 122 wrapped executables after adding the regression fixture.
`native/tests/retained_provider_scenarios.cmake` is the registry for exact
CTest names and retention reasons. Its declarations cover injected post-send
failure, uncertain detach or Buffer cleanup, RF callback residency, never-ready
futures, and throwing RF shutdown. Ordinary entries clear any inherited test
override. The compound C2 test declares its parent-only fail-safe controls
after the clean subprocesses. RF Job v1 declares both its named retaining
children and its parent's throwing shutdown; v2, pointing and TX group tests
declare only the validated retaining child branches. Forked negative controls
that deliberately call `_exit` still bypass the main wrapper; no fence is
claimed for them. The CTest inventory and per-case logs are in `build/qa007/r2`.

The frozen Debug run passed 1,543/1,543 and emitted the old loader-based
acceptance line in 273 cases. Two of those were not intentional:
`common_c2-cross` left the Image stream open, and `common_image-cross-reverse`
left the C2 owner open. Both reached shutdown with the secondary public owner
still live and failed the first strict run. Their test bodies now close the
secondary owner and require the mock unload marker. Neither is on the
retention list. The final Debug run reports named retention in the other 271
original CTest entries (including expectations set only in subprocesses).
The CTest `retained-provider` label covers 266 original entries plus five
wrapper controls; the five original compound entries with in-test declarations
are accounted for separately.
The initial strict Debug and GCC TSan logs remain intact; the first cut also
identified declarations that were too broad for compound tests with clean
parent or child processes. These were narrowed to the exact internal paths.

### Affected-input requalification

- GCC Debug (`cmake --build`, `ctest -R` on wrapper and affected fixtures,
  then full `ctest -j12 --output-on-failure`): focused **23/23**, full
  **1,550/1,550**, exit 0. Seven new compiled-C subprocess controls check a
  real Session released only on the bounded retry, a persistent unlisted
  Session, explicit retention, nonzero original status in both retained and
  failed-fence paths, an injected hard error carrying loader text, and an
  expectation whose graph actually drains. The persistent test checks that
  the wrapper requested 30 seconds and then uses a real 20 ms test deadline
  to avoid adding 30 seconds to every run. The parent checks exact child
  statuses, messages, and whether normal exit handlers ran.
- GCC Release (separate Ninja tree, `ctest -j16 --output-on-failure`):
  **1,550/1,550**, exit 0. An additional focused check with a deliberately
  inherited retention environment value passed 6/6, verifying that ordinary
  CTest cases cannot opt out through the invoking shell's environment.
- Tests-disabled production shutdown against the unchanged mock fixtures:
  **25/25** with available pidfds and **25/25** with forced `EINVAL` fallback;
  the syscall witness counted 273 successful opens or 273 forced failures,
  respectively. No change to the production inputs, public ABI, or the three
  authorized GLIBC imports. A matched tests-disabled GCC Release comparison
  against the R1 Release facade confirmed 392 matching versioned exports,
  identical GLIBC imports, SONAME and version definitions. The preliminary
  unmatched Release-versus-Debug comparison found configuration-dependent
  imports and was not used as compatibility evidence. No new glibc-floor
  runtime claim.
- Exact-base MEL delta against `111f16f83c82def1054195770ec60afc9e60950b`
  and strict report generation: exit 0, all delta counters zero, byte-identical
  qualification ledger (`1fdae1a77607def9d4def90ef5aff424353ee0bb40ac46e0a0408abb9ec68caf`).
  The R2 CMake checkpoint preserves all 11 affected IDs. No versioned export,
  historical baseline or coverage status was amended. R1 language and
  documentation results carry forward for unchanged inputs.
  The first coverage regression suite tracked-copy control ran before the new
  task record had been added to the Git index, so that control's copied tree
  lacked the new evidence and correctly refused the modified scopes.

### GCC TSan inventory

Both isolated builds used GCC 14.2 Debug with `-O0 -g1 -fno-omit-frame-pointer
-fno-sanitize-recover=all -fsanitize=thread`. Runs used available pidfds,
`setarch x86_64 -R`, `TSAN_OPTIONS=halt_on_error=1`, `ctest -j16` and preserved
JUnit outputs. Both exited 8. The frozen PR ran **1,518/1,543** passing; R2
ran **1,527/1,550** passing. Both observed eight race failures, five RF
guard-page failures, five mock-origin thread leaks, four forked-child
thread-leak failures, and the `rf-job-interval-event-controls` timeout (the
fixture timeout allowance changed from 30 s to 90 s). The sets of cases need
not match within a class. The two completion-worker leak reports accompanied
by the old loader line in the frozen PR were
`ir_camera_command_c2_finish_failure` and
`comms_metadata_scheduling_scheduling-deferred-detach`. Both passed the R2
run with explicit retained-provider diagnostics: neither established the
fence. This is not evidence of a fixed join or equivalent frequency. Both
formerly leaked cross-family test fixtures passed without a retention line.

All three previously reported focused retained-graph cases passed this
inventory **with** explicit retention and **without** a proven fence.
`ir_c2_contract` reported a mock-origin thread leak in both matched inventories;
the earlier probe/`setenv` race remains documented separately. A seven-case
`--repeat until-fail:10` check confirmed that retained-graph leak reports are
still observable: the frozen PR passed 4/7, and R2 passed 5/7. CameraCommand
finish failure and Stacked ticket failure reported completion-worker leaks
on both; Stacked deferred detach failure reported one on the frozen PR only.
This stop-on-first-failure sample is not a rate comparison. The old
114/118 and 107/109 focused counts and all historical sanitizer failures
remain unchanged. No suppression, new fallback TSan qualification or
LeakSanitizer qualification is claimed. **F1 remains `PARTIALLY_CORRECTED`.**
