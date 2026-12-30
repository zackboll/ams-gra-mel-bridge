# NATIVE-QA-013 — Retire completion workers when the provider is retained

**Status: defined, not implemented.** Separate Native QA corrective work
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
