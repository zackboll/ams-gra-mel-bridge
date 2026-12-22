# NATIVE-QA-009 — Remaining IR concurrency qualification

## Scope and frozen baseline

`origin/main` was fetched at `c2695eebc2f95e8b1f35d652f59fc92fcc28c01c`
(tree `c39941a9147613714a2062fac91b8acfeb2b7043`, native tree
`713334d767f8b49b56136150487f609e9355f62e`). This includes NATIVE-QA-005
through NATIVE-QA-008 and PR #379. The only open PR against main at intake,
#380 (Rust Track detach outcomes), had no overlapping files. This task does
not qualify RF or real providers and does not change the native ABI, mock
provider, CMake registrations, or QA-007 shutdown predicates.

## Image Checkout — corrected test pointer-slot race

The old waiter loaded `receiver`, the global test slot that Close mutates by
`std::exchange`. Polling for the marker file is a progress witness, not a
C/pthread synchronization primitive for sharing that slot. The creator now
passes the handle **value** to `pthread_create`; the waiter never reads the
slot. The existing marker is written only after Receive has copied its own
graph reference and acquired the callback mutex. Close still overlaps that
already-entered Receive; the thread is joined only after Close. The test
still requires `AMS_MEL_STREAM_STOPPED`, no lease publication, and the same
callback release and provider unload ordering. No facade code changed.

The exact-main GCC TSan control reports the same global `receiver` conflict
and exits 8 under CTest. The corrected case passed 30 independent repetitions
each on GCC and Clang TSan and passed in the full candidate GCC inventory.
The fix is the separate pointer storage, not the repeat count. In particular,
the marker still precedes the waiter's release of the callback mutex in
`wait_for`; Close takes that mutex before stopping admission and waking it.

## Cross-family exception message — runtime instrumentation limitation

The exact-main and candidate reports have the same two sides: the gate
thread destroys a promise shared state and `std::runtime_error` frees its
message; a worker copies bytes from `error.what()` into owned string storage.
The candidate full inventory also reports the same signature in
`completion_retained_exception`; exact main additionally reports it in
`admission_exception_3`. There is no competing write to the diagnostic
buffer or to the test logger in those reports.

- The mock moves one callable out of the gate under its mutex and invokes it
  once. Its promise publishes one `exception_ptr`. The sole worker consumes
  its `future` once. The catch copies the diagnostic **inside** the handler,
  before the completion boundary and graph cleanup. No `what()` pointer
  crosses the catch or is published to a caller.
- `std::future::get` rethrows the saved exception. In the tested libstdc++
  14.2 build (Build ID `133b71e0013695cc7832680a74edb51008c4fc4c`),
  `std::rethrow_exception` creates a dependent exception and increments the
  primary count with `lock addl`. The dependent exception's unwind cleanup
  after `__cxa_end_catch` and `exception_ptr::_M_release()` each use
  `lock subl` on that count and destroy the primary only on the last release.
  The future still owns the shared state when the dependent exception is
  created; thereafter the active catch independently keeps the primary alive.
  The locked instructions are inside the uninstrumented DSO. The tested
  GCC and Clang runtimes do not intercept those exception ownership operations.
  When the producer is the last releaser, TSan can see the final free but
  misses the ordering from the worker's handler to that free.
- A standalone C++20 probe uses only `promise<int>`, `future<int>`,
  `make_exception_ptr(runtime_error)`, one `std::thread`, and a string copy
  inside the catch. With the promise destroyed before `join`, both TSan
  runtimes give exit 66 and the same `_Result` → `_M_release` → message
  destructor versus `char_traits::copy` report. Holding the promise until
  after `join` is clean. Another control waits until the catch has begun,
  destroys the promise, then signals the worker to copy and compare the
  exact message. It is clean on both runtimes: the catch still owns the
  exception even after the producer and the future state release it. The
  concurrent and ordered-destruction-before-copy controls also passed with
  ASan+UBSan. A static-message exception in the unsequenced variant changes
  the diagnostic to exception-object free versus virtual `what()` access;
  it is not a fix. These probes link neither MEL nor any provider DSO and
  require no test-facade instrumentation.

This classifies **the observed signature on these libstdc++/TSan builds**.
The runtime model can apply to any provider using that library's exceptional
future path; it does not establish the correctness of arbitrary provider
exception types or other diagnostic stacks. It is not a production ownership
correction. Neither the real exception case nor the mock was changed to hide
the warning, and every reported CTest failure is still counted as a failure.

The standalone probe's essential sequence is below. Build the full local
probe, `build/qa009/exception-probe.cpp`, with either `g++` or `clang++-19`,
`-std=c++20 -O0 -g1 -fsanitize=thread -pthread`, then run `concurrent`,
`ordered` and `drop-before-copy` under `setarch x86_64 -R` with
`TSAN_OPTIONS=halt_on_error=1`. The sequence is repeated 1,000 times unless
TSan stops first. The `ordered` mode leaves the promise intact until after
`join`; the latter mode adds two latches around the same early destruction.

```cpp
std::promise<int> promise;
auto future = promise.get_future();
std::thread worker{[future = std::move(future)]() mutable {
    try {
        static_cast<void>(future.get());
        std::abort();
    } catch (const std::exception& error) {
        const std::string copy{error.what()};
        if (copy != "held future exception") std::abort();
    }
}};
promise.set_exception(std::make_exception_ptr(std::runtime_error{"held future exception"}));
{ auto destroy = std::move(promise); }
worker.join();
```

## Image Control — deliberate child exit, no shutdown fence invoked

Both focused TSan builds report a **finished** Navigation worker created by
`exercise`, then the parent fails its `waitpid` exit-status assertion. The
child calls `_exit(0)` directly after `exercise`; it cannot return through
the parent's QA-007 `__wrap_main`. Close and successful request observation
are not a successful shutdown fence. Even an ordinarily released graph can
leave its last worker joinable: it cannot join itself. The explicit
`ams_mel_shutdown` fence has not been invoked in the child, so this is not
evidence of a failed join after shutdown returned OK. An independent C11
control forks, creates a pthread, and leaves the child through `_exit(0)`;
both TSan runtimes report a finished unjoined worker and change the child
status to 66. Explicitly joining in the standalone control preserves exit
status 0. This is observable non-retirement at intentional process exit,
distinct from the fallback's accounting of a *successful* timed join.

The Image Control test, including its child exit status expectation and
checks that uncertain release keeps the graph loaded, is unchanged. This is
not a TSan pass. The separate tests-disabled shutdown suite covers actual
retirement, including timeout while an otherwise completed worker is still
in its exit path, not just request observation or DSO unload.

## Other IR findings

| Finding | Disposition |
|---|---|
| QA-004 C11 thread entry crash; QA-005 C2 metadata lifetime; QA-006 HotRegion invalid enum | Preserve the established classifications: missing C11 TSan interception, production unlock-after-destruction corrected by QA-005, and invalid mock construction corrected by QA-006, respectively. No relevant code changed here. |
| F-R1-1 (IR mock static receipt destructor / concurrent unload) | QA-008 removed that static ownership witness and added an unpinned concurrent-unload control. QA-005's `concurrent-graphs` also retains its anchor until all helpers join. This corrects the specific fixture mechanism, not arbitrary concurrent DSO unload; the RF vector signature is separate. |
| F-R1-2 (historical GCC ASan `concurrent-graphs` SIGSEGV) | **Unresolved.** There is no stack, core or per-test ASan output and no proven link to F-R1-1. The current anchored fixture passed 50 independent GCC ASan repetitions with leak detection and cores enabled; that is a result for the current fixture, not an attribution or resolution of the historical event. |
| F-R1-3 and the Navigation lifetime-probe environment report | QA-008 isolates C2 environment variants and runs finite producer retirement before reconfiguration. The original test-only reports did not recur in these inventories. This does not make general concurrent environment mutation safe. |
| QA-005 pending-request / pending-request-metadata-last worker reports | Both current cases ran in the focused and GCC full inventories without those reports. The historical reports remain unattributed; a passing repetition does not establish their mechanism. |
| QA-008 original five Comms races, five finite mock producer reports, and four missing retention declarations | None of the 14 recurred on exact main or the candidate. The fixes remain those of QA-008, not new changes or coverage here. |
| Declared IR retention with worker report | The wrapper emitted its exact outstanding-loader diagnostic for declared cases, and their test bodies passed. `ams_mel_shutdown` did **not** establish its fence; any still-joinable workers remain visible to TSan. Exact main: CameraProtect and Stacked. Candidate: Image and Instrumentation common finish, two C2 finish-exception cases, C2 CameraCommand, Stacked, and Scheduling Scan. These are reported failures, not undeclared retention, successful retirement, or proof that every outstanding reference is permanent. |
| F1 timed join | **Partially corrected**, as in QA-007. The ordinary pidfd path exposes its `pthread_tryjoin_np` to TSan. The fallback's `pthread_clockjoin_np` can join successfully without being seen by the tested runtimes. No change or suppression. |

## GCC TSan inventory

GCC 14.2.0, Clang 19.1.7, glibc 2.41, Linux 6.12.122 x86-64.
Full GCC runs: Debug, C/C++ flags `-O0 -g1 -fno-omit-frame-pointer
-fno-sanitize-recover=all -fsanitize=thread`, `setarch x86_64 -R`,
`TSAN_OPTIONS=halt_on_error=1`, `ctest -j16 --output-on-failure --output-junit`.
Counts are first diagnostic per failing CTest case, not distinct threads.

| Outcome | QA-008 correction (historical) | QA-009 exact main | QA-009 candidate |
|---|---:|---:|---:|
| Original QA-008 races, producers and declaration failures | 0 | 0 | 0 |
| Checkout slot race | 1 | 1 | 0 |
| libstdc++ exception lifetime instrumentation | 1 | 2 | 2 |
| Image Control child exit | 1 | 1 | 1 |
| Declared retained IR graph with unjoined worker | 0 | 2 | 7 |
| RF declared retention with unjoined worker | 0 | 3 | 5 |
| RF child exits | 3 | 3 | 3 |
| RF static observation race | 1 | 2 | 0 |
| RF guard-page abort | 5 | 5 | 5 |
| RF interval-event-controls timeout | 1 | 1 | 1 |
| **Passed / total** | **1,608 / 1,621** | **1,648 / 1,668** | **1,644 / 1,668** |

Both exact-main and candidate inventories returned CTest exit 8 (zero
disabled or skipped). The higher number of sampled retained-worker reports
is not an increase in missing-retention declarations; the QA-007 predicates,
test bodies and mock ownership are unchanged. No resolution is inferred for
fluctuating cases or for the RF vector report absent in the candidate run.

## Qualification ledger

Runtime/evidence commit `5c6b405d07c1a67914794b3b6a95a259a6b67270`, tree
`3e34323b94137b2f75d21c9c5169812002d021f4`. Results use isolated build
directories. Raw output, JUnit, manifest of registered tests, commands and
exit files are retained locally under
`/home/zboll/git/ams-native-qa-009/build/qa009/log`. `run-native.sh`,
`run-gates.sh`, `run-controls.sh` and `run-extra.sh` are build-local
drivers (checked with `bash -n`); the `.driver` files have per-run completion
markers. Retained logs include the initial control invocation interrupted
by the command timeout; the complete controlled run is `controls.driver`.

| Gate | Actual outcome |
|---|---|
| GCC / Clang Debug and Release, tests enabled | 75/75 focused and **1,668/1,668** full in each configuration. |
| GCC / Clang ASan and UBSan, separately | **74/74 each**. Debug, `-O0 -g1 -fno-omit-frame-pointer -fno-sanitize-recover=all`, `-fsanitize=address` or `undefined`; ASan `detect_leaks=1:halt_on_error=1`, UBSan `halt_on_error=1:print_stacktrace=1`. |
| GCC / Clang TSan focus (same 74 cases) | **72/74 each**, CTest exit 8: exception-message instrumentation and Image Control child exit. Checkout passed on both. |
| Tests-disabled GCC Release `production_shutdown_*`, separately built mock DSOs | **25/25** ordinary and **25/25** with `pidfd_open` forced to return `EINVAL` by QA-007's seccomp launcher. GDB syscall catchpoint in the `retirement` case witnessed fd `3` versus `-22` at syscall return; both inferiors exited normally. Separate call-stack probes observed `ppoll` and `pthread_clockjoin_np`, respectively, from `ams_mel_shutdown`. The fallback was exercised on the same kernel, not on an older one. |
| Tests-disabled GCC Release ABI against exact main | **404** matching defined versioned `ams_mel_*` symbols, SONAME `libams_mel_c.so.0`, identical ELF version data, GLIBC imports and `.text`; no test exports or RPATH/RUNPATH. The entire library was byte-identical, SHA-256 `cd2ea358ecae7eabe9bb3a656fe483d3148f49cdb81c3a71cad3f845cfdd8601`. |
| Pinned documentation build and internal artifact verification | Exit 0 on the runtime/evidence commit above: 3,589 files, 5,872/5,890 documented, 138 informational GNATdoc warnings. Manifest SHA-256 `9a2ae42346adb1eac1022dd842dc2ce261dd50bb0b613ff92ae78ebc836a954c`. This is a local, non-deployable artifact. |

The focus selects the checkout, Image Control and cross-family completion
cases, QA-005 C2 lifetime, the five finite producer contracts, Comms
concurrency, the four Instrumentation retention declarations and shutdown
wrapper cases. The allocation-operator override executable is in the normal
and full GCC TSan runs, not the focused sanitizer selection. No test was
disabled, no assertion weakened, and no sanitizer suppression added.

## Coverage delta and integration

The new task record revalidates only the existing
`native/tests/test_image_checkout.c#file` checkpoint, following
`irmel-ada-057b` and keeping `Buffer::release()` as the affected identity.
`changes: []`: no status credit. Strict coverage data validation on the
detached exact main passed. On the local two-parent synthetic integration of
main and `c2d6ae1e`, the history-aware `make check-mel-api-coverage-delta`
with PR-shaped inputs passed: zero changed declarations, regressions,
denominator/exclusion changes, unverified promotions, qualification changes
or limitation changes. Proposed ledger SHA-256:
`0563d0be0ec983cbf332a9db94104bdbc28cca5a9f1ded9830a4c530015dbdf8`.
The synthetic tree matches the candidate tree for that run. It is local
evidence, not a claim about a delivered PR or a hosted check.

## Separate blocker: Python CameraProtect child process

The ordinary Python campaign ran 1,518 tests and returned Make exit 2:
the CameraProtect `finalize-observer` child returned `-11` with no output.
The fixture and all of its production, Python and
mock inputs are unchanged. The targeted diagnostic used separately built
exact-main and candidate GCC Debug facades and IR mock DSOs. The exact-main
child independently exited on `SIGSEGV` (4 of 30 starts), as did the candidate
(2 of 30 starts), with no child output from those starts. The raw test and
repeat logs are `test-python.log`, `python-baseline.driver` and
`python-camera-protect-{main,candidate}/`. Do not infer a cause, conflate
this with F-R1-2, or use a passing repeat to replace a failed gate. A separate
exact-main run captured a core (`python-camera-protect-core/gdb.log`): the
faulting PC is unresolved and the IR mock DSO is absent from the loaded
object list. This is a lead, not a complete call stack or proof of the
mechanism. A follow-up should distinguish the Python observer and mock DSO
lifetimes before changing either. No CameraProtect code or expectation was
changed in QA-009.

The first `make check` completed the native, isolation, formatter and Ada
runs but returned exit 2 at the final-newline check. The two new text files
were corrected and `scripts/check_final_newlines.py` passed. The initial
aggregate remains a failed gate; the separately logged aggregate rerun is
`make-check-after-newline.log`. `make -o test-native test-rust` reused the
finished, isolated default test build from the aggregate and passed (1,200
passed, 19 ignored, zero failed). The Python command used that same build;
the later `compileall` recipe was not reached after the failure. No shell
or qualification driver is authorized to push automatically. The Python
failure blocks delivery; any other gate without a final status is also not
a delivery pass. No branch has been pushed, and no PR, review or hosted CI
result is claimed.

## Remaining backlog and limits

No RF qualification is claimed. The RF teardown/static-vector race,
guard-page aborts, deliberate child exits, retained graph accounting and the
interval timeout remain separate. The timeout is not proof of OOM in these
runs. Full Clang TSan remains unexecuted here; the historical F6 sized-delete
link conflict is not repaired. GCC TSan uses `-O0`, not a claim about the
historical F7 `-O1` build warning. Full ASan/UBSan and the historical
LeakSanitizer failure inventory were not rerun. No Squall, hardware, real
provider, or platform other than this local Linux host was qualified.
