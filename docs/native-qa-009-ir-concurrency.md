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

Both inventories returned CTest exit 8 and registered the same 1,668 case
names, with zero disabled or skipped. A name-by-name comparison of
`base-gcc-tsan-full.xml` and `gcc-tsan-full.xml` found **13 shared failures,
7 exact-main-only failures and 11 candidate-only failures** (31 distinct
cases). The original JUnit, CTest output and status files are unchanged.
`gcc-tsan-full-reconciled.json` in the local log directory preserves the
outcomes and JUnit diagnostics from both sides for every case below.

| Case | Exact main | Candidate |
|---|---|---|
| `admission_exception_3` | Exception-message free vs. copy | Pass |
| `c2_finish_exception_1` | Pass; retention declared | Declared retention; finished unjoined worker |
| `c2_finish_exception_2` | Pass; retention declared | Declared retention; finished unjoined worker |
| `common_image-finish` | Pass; retention declared | Declared retention; finished unjoined worker |
| `common_instrumentation_finish` | Pass; retention declared | Declared retention; finished unjoined worker |
| `completion_cross_family_exception` | Exception-message free vs. copy | Same signature |
| `completion_retained_exception` | Pass | Exception-message free vs. copy |
| `image_checkout_wait-close` | Global `receiver` slot read vs. Close exchange | Pass |
| `ir_camera_command_c2_finish_failure` | Pass; retention declared | Declared retention; finished unjoined worker |
| `ir_camera_protect_finish_failure` | Declared retention; finished unjoined worker | Pass |
| `ir_image_control_contract` | Finished unjoined Navigation worker in `_exit` child; parent `waitpid` assertion | Same signature |
| `ir_scheduling_scan_detach-fail` | Pass; retention declared | Declared retention; finished unjoined worker |
| `ir_stacked_foundation_deferred-detach-fail` | Declared retention; finished unjoined worker | Same signature |
| `rf-job-event-extension` | Pass; retention declared | Declared retention; finished unjoined worker |
| `rf-job-interval-event-controls` | CTest timeout; no per-case output | Same outcome |
| `rf-job-interval-spatial` | Declared retention; finished unjoined worker | Pass |
| `rf-job-pointing` | RF mock static vector destruction vs. `MockC2MEL` teardown | Pass |
| `rf-job-request` | Pass; retention declared | Declared retention in child; finished unjoined worker and parent `waitpid` assertion |
| `rf-job-tx-groups` | RF mock static vector destruction vs. `MockC2MEL` teardown | Declared retention in child; finished unjoined worker and parent `waitpid` assertion, plus a parent worker report |
| `rf-product-rx-extra-large-mid-callback-close` | Guard-page child SIGSEGV handled by TSan; fixture aborted | Same signature |
| `rf-product-rx-extra-large-pages` | Guard-page child SIGSEGV handled by TSan; fixture aborted | Same signature |
| `rf-product-rx-extra-large-registration-throw-active` | Guard-page child SIGSEGV handled by TSan; fixture aborted | Same signature |
| `rf-product-rx-i8` | Declared retention; finished unjoined worker | Pass |
| `rf-product-rx-large-claim-unique` | Declared retention; finished unjoined worker | Pass |
| `rf-product-rx-large-mid-callback-close` | Guard-page child SIGSEGV handled by TSan; fixture aborted | Same signature |
| `rf-product-rx-large-registration-throw-active` | Guard-page child SIGSEGV handled by TSan; fixture aborted | Same signature |
| `rf-product-rx-medium` | Pass; retention declared | Declared retention; finished unjoined worker |
| `rf-product-rx-negative-no-exact-lvalue` | Finished unjoined worker in negative-control child | Same signature |
| `rf-product-rx-negative-no-library-pin` | Finished unjoined worker in negative-control child | Same signature |
| `rf-product-rx-negative-old-close-order` | Finished unjoined worker in negative-control child | Same signature |
| `rf-product-rx-sync-callback` | Pass; retention declared | Declared retention; finished unjoined worker |

Of the eleven candidate-only failures, ten reported finished unjoined workers
with declared retention (six IR, four RF); **all ten already emitted the
retention diagnostic on exact main**. The other one reproduced the exception
signature classified above. `rf-job-tx-groups` failed on both runs, but with
different diagnostics; a missing static-vector report in this run does not
resolve the race. The guard-page stacks point to the intentional volatile
read in `require_inaccessible`, not an unexpected product payload read.

None of the candidate-only failures ran `test_image_checkout`, the only
CTest executable containing the changed translation unit. Their stacks
refer to the unchanged completion, retention and RF paths, not to the
checkout waiter or Close. No candidate-only failure is attributable to the
pointer-slot correction in the retained evidence. This is not a claim about
the relative frequency of any of these intermittent diagnostics. Each
failure, including retained-worker cases, remains counted as a failure.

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

## Original Python gate failure: CameraProtect child process

The ordinary Python campaign ran 1,518 tests and returned Make exit 2:
the CameraProtect `finalize-observer` child returned `-11` with no output.
The fixture and all of its production, Python and
mock inputs are unchanged. The targeted diagnostic used separately built
exact-main and candidate GCC Debug facades and IR mock DSOs. The exact-main
child independently exited on `SIGSEGV` (4 of 30 starts), as did the candidate
(2 of 30 starts), with no child output from those starts. The raw test and
repeat logs are `test-python.log`, `python-baseline.driver` and
`python-camera-protect-{main,candidate}/`. The observed frequencies do not
establish equivalence, and the launches do not identify the mechanism of
every crash. Do not conflate this with F-R1-2 or use a passing repeat to
replace a failed gate.

One separately captured **exact-main** core does identify a mechanism.
The mock DSO is absent from the loaded-object list and the fault was an
instruction fetch (`SEGV_MAPERR`, `si_addr == RIP`). The saved `libffi`
call target and the stack return site both give the same load bias for the
exact-main mock ELF (Build ID `216fb179f76941957d9166969a2468c1e61a1870`).
Loading just its symbols into GDB recovers `ctypes` → `libffi` →
`mock_completion_release_family(8, 2)` → the CameraProtect `held_request`
callable → `std::promise::set_value`. The fault PC, DSO offset `0x151222`,
is the instruction immediately after the futex wake call in the inlined
promise result publication. The timestamp-matched fixture log records C2,
Control and manager destruction followed by `library_unloaded`. The stack,
mapping, disassembly and fixture log are preserved together in
`python-camera-protect-core/recovered-stack.log`. This crash occurred while
returning into the unmapped mock, not inside the Python observer finalizer.

**Separate baseline corrective task: CameraProtect test-control DSO
lifetime.** The original test dropped its lookup `dlopen` reference and
called the raw release function after closing both parents. Publishing the
last held future can allow the workers to release their native graph before
the out-of-band test-control call has returned.
[NATIVE-QA-009A](native-qa-009a-camera-protect-test-lifetime.md),
merged as PR #384, corrected the test caller's code-residency ownership with
a temporary `RTLD_NOLOAD` reference scoped to invocation. It preserves the
observer-finalization, no-cancellation and retained-admission assertions,
checks native retention before acquiring the reference, and verifies actual
unload after releasing it. Its ordering regression and native call-site audit
are recorded separately. QA-009 does not change CameraProtect code, fixtures,
or expectations relative to refreshed main.

The first `make check` completed the native, isolation, formatter and Ada
runs but returned exit 2 at the final-newline check. The two new text files
were corrected and `scripts/check_final_newlines.py` passed. The initial
failure is retained; the separately logged `make check` rerun passed, including
build-tree isolation, 1,668 native cases, the Ada format check, the Ada suite
and the newline check. `make check` does not run the mandatory Python suite.

| Other qualification gate | Observed result |
|---|---|
| `make test-policy` | Exit 0 (`test-policy.status`). |
| `make -o test-native test-rust` | Exit 0, 1,200 passed, 19 ignored, zero failed. Reused the qualified default native test build. |
| `alr -n -C ada build`, `alr -n -C ada/tests run` | Exit 0 for both. |
| `make -o test-native test-python` | Exit 2; the CameraProtect failure above. Used the qualified default native test build. The recipe's `compileall` did not run; `python3 -W error -m compileall -q python/ams_mel` subsequently passed separately and does not replace the failed gate. |
| Standalone coverage validation, exact-main delta and report generation | Exit 0 for `python3 scripts/check_mel_api_coverage.py` on both sides, `MEL_BASE=c2695eebc2f95e8b1f35d652f59fc92fcc28c01c make check-mel-api-coverage-delta` and `make generate-mel-api-coverage`. |
| Commit-bound docs build/verification and PR-shaped synthetic delta | Both exited 0 for the earlier ledger HEAD `83381a13` (not `2b7bb9f4` or a delivery revision), with the same zero decision changes and ledger hash as above. Docs manifest SHA-256 `f27903f96efb26949fa33d358a1c791a690256fa06704accd782a1848a6b192f`. |

`qualification-final.log` identifies the previous candidate as
`2b7bb9f4d1eba1763a220b173935d51ac169e1a3` (tree
`c9f13b860a4316becc9cb3a536f68a3433e2e4d7`). Its trailer is
`NATIVE-QA-009-QUALIFICATION-COMPLETE rc=1`: the original mandatory Python
gate failed. That qualification is complete, not passing; its logs and status
files remain intact. Later results apply to different inputs and do not
rewrite that failure or any TSan outcome.

## Final integration and evidence reuse

Refreshed `origin/main` was `662d2beb64cdcfca7e497964a42183cf9c93801b`
(tree `b14aaab9cdc79b4ac69617b6a1f27455173f9f87`). The normal merge from
`2b7bb9f4` is `5e35c69a23c01b07bdc16e50789ffb222f63dd5d` (tree
`75b7a4bcb2ad92094e07737f35b99903cecf2cdb`). These are the exact runtime
inputs for delivery; the final ledger commit changes only this note. The
mainline additions since the original freeze were:

| Mainline addition | Affected inputs and disposition |
|---|---|
| #380, `8c189821b859315a3bf38d8ba5a78ecf058163fc` | Safe Rust Track detach outcomes/observation, re-exports, tests, example and task-owned coverage. The Rust workspace gate was rerun; these public Rust additions are already on main and are not a QA-009 API change. |
| #381, `33885153f0a0cd7a96c173f892ec8dd3a8910845` | Ada IR owner rollups and profile-limit coverage policy, scripts and tests. No Ada code or ABI changed. The integrated policy and history-aware coverage checks include the merged rollup. |
| #384, `662d2beb64cdcfca7e497964a42183cf9c93801b` | CameraProtect Python fixture, source-only checkpoints and task note. Production Python is unchanged. The full Python gate was rerun with this correction. |

The native subtree (`36ca5df588d0941f729ca3cf236a8c682c259a13`) matches the
original runtime candidate exactly; the main native subtree still matches
the frozen main (`713334d767f8b49b56136150487f609e9355f62e`).
Ada, the native/Ada build scripts and ordinary CI workflows are unchanged.
This preserves the completed native four-configuration matrix, focused
sanitizer and control runs (including their failures), shutdown, isolation,
Ada and Alire evidence for their original profiles. The full Python gate's
ordinary native prerequisite ran as part of that gate, not as a new
matrix or sanitizer campaign. PR #384 does not change the recorded native
TSan CameraProtect retention/worker outcome.

Against refreshed main, production C headers, implementation, export map,
build inputs, provider/mock sources and all production binding sources are
unchanged. `cmp` on the retained tests-disabled GCC Release libraries passed
again after verifying the exact source identities; the 404 versioned exports,
ELF version data, GLIBC imports, `.text`, SONAME and absence of test exports
or RPATH/RUNPATH were rechecked. No production rebuild was needed for this
comparison (`delivery/source-abi.log`). The only runtime diff against that
main is the Image Checkout C test translation unit. The only QA-009 coverage
record is still its `file` checkpoint with predecessor `irmel-ada-057b`;
the merged CameraProtect checkpoints and all historical records are intact.

| Integrated gate | Observed result at the runtime revision above |
|---|---|
| `CMAKE_GENERATOR=Ninja CTEST_PARALLEL_LEVEL=12 make test-python` | Exit 0: 1,668/1,668 native tests, 1,519/1,519 Python tests and `compileall`. The original failing 1,518-test campaign remains separate. |
| `make -o test-native test-rust`; `cargo fmt --manifest-path rust/Cargo.toml --all -- --check` | Both exit 0. Rust ran against the completed, stable Python-gate test build: 1,208 passed, 19 ignored, zero failed. |
| `MEL_BASE=662d2beb64cdcfca7e497964a42183cf9c93801b make check-mel-api-coverage-delta` | Exit 0. Only the QA-009 task checkpoint was added. Zero declaration, regression, denominator, exclusion, unverified-promotion, qualification or limitation changes. Proposed ledger SHA-256 `af22123c117478dfb24f8dce49a073d9c7211878fafb4c81775314900a9e040b`, the same as the freshly generated exact-main ledger. |
| Documentation-source integrity, Ada annotation scope, final newlines and `git diff --check` | Exit 0; no changed public Ada declarations. The original generated-source regression (11/11) remains evidence for its tested revision; the final tree gets a fresh pinned artifact build and internal verification, not a repeat of that historical regression campaign. |

The delivery logs are under
`/home/zboll/git/ams-native-qa-009/build/qa009/log/delivery/`.
`policy.driver` records strict coverage (`make test-policy`), exact-main
data validation and integrated report generation. `docs-and-tree.driver`
records the prospective two-parent merge and PR-shaped replay with exact
base/head/build inputs, plus the pinned documentation build on the final
ledger commit. `identity.txt` and `docs-summary.json` bind those checks to the
final HEAD and tree without putting self-referential hashes in this note.
These are local artifacts, not evidence of hosted CI or independent review.

## Remaining backlog and limits

No RF qualification is claimed. The RF teardown/static-vector race,
guard-page aborts, deliberate child exits, retained graph accounting and the
interval timeout remain separate. The timeout is not proof of OOM in these
runs. Full Clang TSan remains unexecuted here; the historical F6 sized-delete
link conflict is not repaired. GCC TSan uses `-O0`, not a claim about the
historical F7 `-O1` build warning. Full ASan/UBSan and the historical
LeakSanitizer failure inventory were not rerun. No Squall, hardware, real
provider, or platform other than this local Linux host was qualified.
