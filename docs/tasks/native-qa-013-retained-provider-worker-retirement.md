# NATIVE-QA-013 — Retire completion workers when the provider is retained

**Status: implemented; qualification results below.** Separate Native QA corrective work
from [IRMEL-ADA-069-R1](../irmel-ada-069-selective-c2-metadata.md#r1--baseline-tsan-reconciliation).
Extends [NATIVE-QA-007](../native-qa-007-shutdown-thread-accounting.md) without
assuming that preserving the provider graph requires preserving a joinable
completion thread after it has exited.

## Reproduce and distinguish the failures

Use an untouched checkout of `405858e91b6a9f1fb12a8689199fc8768355d416` and a
fresh build directory. Repeat with the proposed fix under identical settings.
`SRC` is the absolute checkout path and `BUILD` a distinct absolute build
path for each revision:

```sh
CC=clang-19 CXX=clang++-19 cmake -G Ninja -S "$SRC/native" -B "$BUILD" \
  -DCMAKE_BUILD_TYPE=Debug -DAMS_MEL_BUILD_TESTS=ON \
  -DAMS_MEL_TEST_SANITIZER=thread
cmake --build "$BUILD" -j2 --target test_ir_c2_detach_result test_channel_comms_metadata
TSAN_OPTIONS=halt_on_error=1 ctest --test-dir "$BUILD" -j2 --output-on-failure \
  --output-junit "$BUILD/retained-worker-repeat.xml" --repeat until-fail:40 \
  -R '^(ir_c2_detach_result_ticket-fail|comms_metadata_scheduling_scheduling-deferred-detach)$'
```

Both reports reproduced before the fix: a C2 KeepAlive `ReturnCompletion`
worker and a Scheduling communications `CommsCompletion` worker,
respectively. The retained candidate and exact-main runs both reported
`ThreadSanitizer: thread leak` with the worker marked `finished`, and identical
symbolized creation paths per test. Both reported outstanding loader
references after the declared provider retention. Successful request
completion and `CLEANUP_RETAINED` are not evidence of worker retirement.
An occasional passing run is not evidence of a fix. Preserve full logs and
CTest results; do not classify every leak from a retained-provider test as
this defect.

The test wrapper accepts a zero-timeout shutdown with the expected loader
diagnostic without establishing the fence. Trace worker completion,
nonblocking reap, actual join result and record retirement separately from
the loader obligation. Isolate the known `pthread_clockjoin_np` interception
gap using the NATIVE-QA-007 fallback and join probes; do not count a missed
interception of a successful join as the same defect as an unjoined worker.

## Required regression controls

- Include deterministic, barrier-driven controls that make a worker exit
  after a nonblocking reap while an intentional loader obligation survives.
  Prove actual join and registry retirement in the corrected path, not just
  disappearance of the TSan report. Exercise provider TLS/pthread-key
  destruction after callable completion.
- Preserve the exact refused-detach/retention outcomes, no detach retry, and
  no premature provider unload. A shutdown fence must not return `OK` while
  the graph is retained, even when all workers have been joined. Keep the
  existing retained-provider assertions active.
- Cover normal successful release (`ir_c2_detach_result_ticket-success` and
  `comms_metadata_scheduling_scheduling-pending`), outstanding work with a
  bounded timeout, self-join/reentrant shutdown rejection, and competing
  shutdown callers. An unfinished worker must not be reported retired. Test
  the thread-pidfd and forced fallback paths and distinguish sanitizer-runtime
  limitations explicitly. Preserve deadline, load-admission, and unload
  ordering semantics.
- Rerun both retained cases with the same focused TSan command, the complete
  C2 and communications selection from IRMEL-ADA-069 (including all seven
  `c2_metadata_selection_*` cases), and the existing native shutdown and
  retained-provider controls under Release and ASan/UBSan with leak detection.
  Report every remaining failure and skipped case separately.
- Do not suppress diagnostics, skip tests, replace joins with sleeps or
  `_Exit`, force provider unload, or weaken assertions. Start with the shared
  worker/fence and test-wrapper contract. No C2 behavior changes or public ABI
  changes are part of this task.

## Root cause and corrected contract

Both requests register a joinable worker before `pthread_create`. The C2
KeepAlive and Scheduling CommsTest workers consume their futures and run the
deferred channel cleanup. Refusal leaves the channel's permanent retention
root in place. That root owns the channel and Session (including the
`SharedLibrary` loader obligation); closing the public handles, request
observers and test `dlopen` pins does not release it. Neither result
publication nor the separate unload-quiescence probe proves thread exit.

After the callable and its captures are destroyed, the worker publishes
completion and its exit descriptor and tries to reap siblings, not itself.
C++ TLS and pthread-key destruction and kernel exit follow that publication.
At baseline, a wrapper `Shutdown(0)` could call `pthread_tryjoin_np` before
kernel exit, get `EBUSY`, and return the outstanding-loader timeout. The
wrapper accepted that diagnostic without further retirement. The record was
still in the registry and the test could exit after the worker had finished,
before any other thread joined it. Even a bounded shutdown did not claim a
completed worker while any loader obligation survived. Neither baseline path
involves a successful timed join that TSan missed.

Bounded shutdown now claims a completed worker independently of loader
obligations. The caller releases the registry lock while waiting for exit and
joining. Other callers skip that claimed record and retain their own deadlines.
Only a successful join retires the record and closes its pidfd. A timeout
leaves the record available to a later caller. The production fence still
requires **both** an empty registry and no loader obligations; zero timeout
still polls, and the public diagnostics, admission fencing, reentry rejection
and unload failure paths are unchanged. The join neither retries detach nor
destroys any retained object or loader reference.

The shared wrapper still probes unload quiescence and polls the public fence.
For declared retention only it uses a bounded, test-facade-only variant of
the same fence: the ordinary loader diagnostic is accepted only after the
registry is empty. A still-unjoined ordinary worker at deadline reports a
distinct diagnostic and fails the test. The eight intentional ProductRx
never-ready mock cases are different: their existing test-only failpoint
has no settlement path (and aborts if the promise settles). It marks that
specific record in the test facade. A separate timeout diagnostic identifies
that all remaining records are deliberately pending, with loader obligations
still outstanding. It does not retire any of those records or change the
production fence. A clean fence is still an error when the scenario declares
retention. No installed declaration or production export is added.

## Deterministic ordering witness

The compiled-C `production_shutdown_retained-detach` control uses the same
tests-disabled library as the other production checks. The mock refuses a
held Instrumentation KeepAlive's deferred detach. A pthread-key destructor
parks the worker after its callable has returned, rejects self-shutdown, and
later calls code in the retained DSO after the test has dropped its pin. The
first zero-time shutdown must observe a real `pthread_tryjoin_np` returning
`EBUSY`. The bounded waiter must reach the actual `ppoll` or timed join before
the test releases that barrier. A competing caller must time out without
attempting to join the claimed worker. The fixture records one successful
join and no further join attempts on subsequent polls, while continuing to
get the retained-loader diagnostic and observing exactly one refused detach,
no channel destruction and no unload. No mock provider changes or sleeps
are needed. The existing successful cleanup cases remain positive controls.

The old production library instead enters a registry condition-variable wait
with the worker held. Running the same fixture against it fails at the
exit-wait assertion, rather than depending on whether the worker wins a race
with a final nonblocking reap. The wrapper subprocess controls separately
require its bounded retained path and reject a worker timeout, unexpected
success, and hard shutdown errors.

## Qualification evidence

The reviewed specification came from merged PR #409. The isolated corrective
worktree started at `6ef77a44787da725cfeb0bef22cac6cef5d9fa86` (tree
`f6f7c2e6459498c21836de87e0c2c8713f76181a`). The native and evidence inputs
for the corrected-source campaigns are `dcf628774c4f7a15bb99e750e033a704c0a6984e`
(tree `328883e54b4a1783858d90967c3f1fd1be4e4c2d`, native subtree
`6eba6b4eaf32a0445c85471a22a15704a47dcd58`). The C2 suite includes the seven
selective metadata cases from that already-merged PR; no feature PR was
cherry-picked. All results are local mock-provider evidence only.

- **Untouched baseline:** `405858e91b6a9f1fb12a8689199fc8768355d416`
  (tree `d9a640cc8e7d1878c63893e642699e658e7c9782`); the documented Clang 19
  TSan command exited 8. C2 passed 34 invocations before failing on 35;
  Scheduling passed 10 before failing on 11. Both failures reported a
  finished worker and the expected retained-loader diagnostic. These
  counts describe this run, not a measured failure probability.
- **First candidate, `61838046552a269a4ca606ea17524201b80aa466`:** Release
  and TSan each passed 524/532 focused cases; the eight RF `*-never-ready`
  cases timed out under the stricter wrapper. All original C2 and Scheduling
  selections passed once. The first launcher attempt did not execute the
  repeat gate (shell error); neither that attempt nor the superseded full
  planner campaign is counted as qualified. The strict-current preflight
  also caught an initial C++ evidence-unit extraction issue; keeping the
  existing template signature and adding a separate test-only launcher
  preserved the original unit.
- **Deterministic negative control:** compile the new C11 production probe
  against the unchanged tests-off Release library from integrated main.
  Both default and forced `pidfd_open` EINVAL runs exit 2 at the assertion
  that shutdown must reach the exit wait. The pulse is the pthread-key
  barrier, not a sleep or an exit-time leak. On the first candidate it
  instead witnessed `pidfd/tryjoin` and `clockjoin` each joining exactly
  once; both Release production selections passed 25/25.

### Clang 19 TSan limitation

Linux `6.12.122+deb13-amd64` supports the normal thread-pidfd path. The
established NATIVE-QA-012 `nopidfd 22` launcher forces EINVAL for the
fallback; this does not change the compiled facade. With Clang 19.1.7 and
`TSAN_OPTIONS=halt_on_error=1`, the standalone NATIVE-QA-007 join control
reports `status=0` for `pthread_join`, `pthread_tryjoin_np`, and
`pthread_clockjoin_np`. The first two exit 0; the timed join exits 66 with a
finished-thread report. The deterministic forced-fallback control likewise
records a successful join and no worker on subsequent polls before TSan
reports a thread leak. This is the known timed-join accounting limitation,
not the original unjoined-worker defect. Forced-fallback TSan failures are
reported as failures, with no suppression or leak-check override.

### Corrected-source results

The focused selection is the union of the 219 IRMEL-ADA-069 C2/communications
cases, all 301 retained-provider cases, shared completion and shutdown
wrapper controls, and C ABI/layout probes (532 distinct cases). It uses the
CTest inventory, not a list of successful executables. There were no skips.
The two original scenarios also ran separately with `--repeat until-fail:40`.

| Clang 19 configuration | Original scenarios | Focused selection |
| --- | --- | --- |
| Release | 40/40 each | 532/532, exit 0 |
| Debug ASan/UBSan with LSan | 40/40 each | 521/532, exit 8 |
| Debug TSan, normal pidfd path | 40/40 each | 530/532, exit 8 |

All 219 C2/communications cases, including `c2_metadata_selection_*` (seven),
and all wrapper and unload-quiescence controls passed in each profile. The
failure inventory was not reduced to those passing slices:

- **ASan/UBSan:** LSan reported ten `admission_retention_{1,3,4,5,6}_*`
  cases (both `allocation` and `worker-launch` in each family) and
  `ir_buffer_foundation`. The admission totals match the remaining reports
  after [QA-012A](../native-qa-012a-admission-observation-token-cleanup.md)'s
  observer-token correction. Buffer reports 1,201 bytes / 15 allocations,
  matching the baseline and candidate documented in
  [QA-012B](../native-qa-012b-mandatory-gate-recovery.md). These are not a
  clean sanitizer gate; no retained path or leak check was altered to hide them.
- **TSan:** `completion_cross_family_exception` and
  `completion_retained_exception` reported exception-state races between mock
  completion destruction and worker-side diagnostic copying. These are the
  same test names and failure class described by
  [QA-007](../native-qa-007-shutdown-thread-accounting.md#intermittent-data-races-in-the-candidate-inventory),
  not the finished-unjoined worker signature. The reports arise during the
  test body, before the exit fence. A separate exact-main Clang 19 TSan run
  of just these two cases reproduced both races (CTest exit 8). They are
  left for independent follow-up.

The tests-disabled Release and ASan/UBSan production suites each passed all
25 contracts on both pidfd and forced fallback. The TSan production suite passed 25/25 on pidfd;
forced fallback passed 15/25 (exit 8). Every failure there is a finished-thread
report: `poll`, `ready`, `pending`, `unscheduled`, `unload`, `retirement`,
`retained-detach`, `multi`, `workers`, `workers-concurrent`. The retained
control's successful `clockjoin` witness is in the failing JUnit case.

### Logs and scope

The durable local evidence root is `/home/zboll/git/ams-native-qa-013-qa`.
It retains the original `baseline-tsan.log` and repeat JUnit, first
attempts, corrected profile logs, CTest inventories and JUnit reports,
production join witnesses, Git identities, and explicit exit markers.
The focused launcher uses two build/test jobs per tree and no sanitizer
suppressions. Leak detection remains enabled for Clang ASan/UBSan
(`ASAN_OPTIONS=detect_leaks=1:halt_on_error=1`;
`UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1`).

`python3 -B scripts/check_mel_api_coverage.py` and the official historical
`MEL_BASE=origin/main make -j1 check-mel-api-coverage-delta` both exited 0
on the corrected source. The delta contains no declaration or semantic
events across 56 groups: all six regression/policy counters are zero. The
proposed ledger SHA-256 is
`bd29d93cfab5a9ff36c30e2d3319fc6b9a0a066bfb725ce648649322fde2f976`.

The task-owned source-only record preserves the live `native-qa-007`,
`native-qa-010a` and `irmel-ada-069` checkpoint predecessors. It does not
change any coverage decision. Installed headers and the production version
script are byte-identical to integrated main; no provider, upstream MEL
header or language API changed.

`nm -D --defined-only` on the tests-disabled Clang Release libraries showed
identical versioned export inventories: 408 `ams_mel_*` exports and no test
hooks, inventory SHA-256
`c1ade280eb8f9cc41e9df3a241c0438b44caf47cc254aa44c6719f9d6bcff950`.
`readelf` confirmed SONAME `libams_mel_c.so.0`, no RPATH/RUNPATH, and
maximum GLIBC requirement `2.34`. The compiled C ABI and detach layout and
signature controls passed in all three profiles.

The official `MEL_BASE=origin/main MEL_POLICY_WORKERS=2 make -j1
plan-local-qualification` selected `full`. The corresponding
`make -j1 qualify-local` is run on the isolated corrected-source checkout
with two policy workers. No full pass is claimed without the terminal
`LOCAL_FULL_QUALIFIED` and zero exit marker. The live log and terminal marker
are `planner-r2-qualification.log` and `planner-r2-qualification.done` in
the evidence root.
