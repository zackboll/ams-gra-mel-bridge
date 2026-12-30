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
