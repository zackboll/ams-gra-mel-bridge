# NATIVE-QA-008 — Mock synchronization and thread ownership

## Frozen baseline

`origin/main` commit `9b078ec6204786c38ef1fff1444beffc30eec4ae`, tree
`6fd684fde932db83b8021e93b0bc3ccf2cdd4f06`, incorporates NATIVE-QA-005 (#341),
006 (#351), and 007 (#362). The GCC 14.2 Debug inventory used `-O0 -g1
-fno-omit-frame-pointer -fno-sanitize-recover=all -fsanitize=thread`,
`setarch x86_64 -R`, `TSAN_OPTIONS=halt_on_error=1`, and CTest `-j16`.
Configure and build exited 0. CTest exited 8: **1,547 passed, 27 failed out
of 1,574; zero disabled or skipped**. This replaces no historical result.
The raw stdout, JUnit, test manifest, and source/command identities are in
the isolated `build/qa008/log` directory (`baseline-inventory.out`,
`baseline-gcc-tsan-full.xml`, `baseline-inventory-json.out`,
`baseline-source.txt`, and `qualification-summary.txt`).

## Baseline failure classification

Each failed test is counted once by its first retained failure. In particular,
the TSan `halt_on_error` setting makes absence of a second report inconclusive.

| Class | Count | Tests and evidence |
|---|---:|---|
| Mock-provider data race | 5 | `comms_metadata_health_concurrent`, `comms_metadata_image_concurrent`, `comms_metadata_stacked_concurrent`, `comms_metadata_acquisition_concurrent`: concurrent writes to `MockCommonComms::bind`. `comms_metadata_scheduling_scheduling-pending`: `MockCommonComms` erases a shared red-black tree node while `MockC2Channel` accesses the same registry during independent deferred cleanup. This instance of the previously unclassified Scheduling report is attributable to the test mock. |
| Mock-provider thread ownership leak | 5 | `ir_stream_contract` (`release-throw`, Image `enable` producer), `ir_c2_contract` (Mode post-send failure producer), `ir_navigation_contract` (post-send failure producer), `ir_instrumentation_contract` (post-send failure producer), `ir_track_system_response_contract` (deferred-detach refusal, response producer). All five report a finished `std::thread` created by the mock, not a timed pthread join in the facade. |
| Test diagnostic or instrumentation race | 1 | `image_checkout_wait-close`: waiter reads the test's `receiver` pointer slot while Close exchanges that slot. This is the historical checkout F4 case, excluded here. F-R1-3 (completion logger versus C2 test environment mutation) was not sampled in this inventory. |
| Provider unload/destructor synchronization | 2 | `rf-job-request-v2`, `rf-job-pointing`: destruction of the RF mock's static `c2_owner_observations` vector versus a prior `MockC2MEL` destructor updating the observations under `job_cleanup_mutex`. The diagnostic is in the vector's deallocation, not a map. This is a distinct RF mock teardown signature (historical F4); the IR F-R1-1 receipt destructor was not sampled. Do not infer a production loader defect or count either as fixed. |
| Intentional retained graph | 4 | `ir_instrumentation_detach_result_refusal`, `ir_instrumentation_detach_result_deferred-throw`, `ir_instrumentation_detach_result_uncertain`, `ir_instrumentation_detach_result_uncertain-early`: wrapper rejected `AMS_MEL_TIMEOUT` with outstanding loader references. The test explicitly verifies timeout and absence of unload, but the four tests were missing from the merged QA-007 manifest. Correct the exact declarations, not the wrapper predicate. |
| Forked-child exit behavior | 4 | `rf-product-rx-negative-no-library-pin`, `rf-product-rx-negative-no-exact-lvalue`, `rf-product-rx-negative-old-close-order`, `ir_image_control_contract`: child reports an unjoined facade worker, exits with TSan failure instead of the expected child status, and the parent rejects the status. No change to child-exit semantics. |
| Production defect | 0 | No new production defect established by these logs. |
| RF guard-page failure | 5 | `rf-product-rx-large-registration-throw-active`, `rf-product-rx-large-mid-callback-close`, `rf-product-rx-extra-large-registration-throw-active`, `rf-product-rx-extra-large-mid-callback-close`, `rf-product-rx-extra-large-pages`: TSan SEGV at mock `require_inaccessible`. |
| Sanitizer runtime or build limitation | 0 | GCC TSan built, and no failed case shows successful fallback join misaccounting in this run. F1 remains **PARTIALLY_CORRECTED**. |
| Unclassified | 1 | `rf-job-interval-event-controls`: 90 s CTest timeout, no output in this run. Historically associated with F8; this log does not prove resource exhaustion. |

## Candidate design and boundaries

- Comms sends take the channel explicitly; there is no write on every send
  to a shared binding. Each mock Control owns its destination router. Route
  lookups snapshot weak routes under the router lock and acquire strong
  channel/callback references before invoking outside the lock. Destroying
  an independent Control cannot overwrite or erase another Control's routes.
  One-shot reentry hooks use atomic exchange; promise gate configuration uses
  the existing promise gate mutex.
- The finite producer checkpoints in retention scenarios join only the mock
  producer and require it to have finished its task. They do not release the
  provider graph, satisfy the facade's fence, or bypass a test's assertion.
  Normal teardown still joins its own producers. Other scenario-controlled
  callback producers remain owned by their existing channel or DSO; no new
  exit-time drain or detachment is introduced. The registry is a test-only
  observer, not a replacement for publication, teardown, or shutdown.
- C2 log/failpoint variants run by exec with per-case configuration set before
  provider use; no live sibling completion worker reads a mutated environment.
  The logger keeps the same environment keys and line formats and uses one
  `O_APPEND` write per event, including newline, without a shared stream.
  These changes do not claim to make arbitrary external concurrent `setenv`
  safe. In the Mode retained case the fixture joins its producer and still
  proves absence of channel destruction and unload. Shared Return/Comms and
  BIT publication failures instead prove a successful bounded shutdown in
  their own processes.
- The malformed Scheduling aliases use fixed, trivially destructible enum
  backing; no DSO static ownership is needed to provide a non-null pointer
  with an empty control block. The unpinned unload regression closes two live
  independent Sessions from competing threads in each wave and checks the
  exact loader and destructor counts. This removes the specific IR static
  destructor witness, not all possible DSO lifetime reports.

## Coverage and integration

The frozen main's coverage validator rejected the two live
`native/CMakeLists.txt#file` tips `irmel-ada-056d` and
`native-qa-007-r2-retention`. PR #366 supplied the baseline join, #369
adopted composable source evidence, and #367 added Scheduling detach
outcomes. The integration uses the scoped CMake and mock units and preserves
the merged Instrumentation and Scheduling retention declarations, with no
duplicate entries or rewritten historical task records. No coverage
promotion is proposed.

## Qualification state

Development GCC Debug focused run: **11/11** (Comms concurrency and
independence, C2 contract, concurrent mock unload). Earlier incomplete-target
and failing development attempts are retained in `build/qa008/log`.
This is not the candidate matrix or a complete sanitizer qualification.

### Completed pre-integration campaign

- GCC Release: 1,576/1,576. The GCC Debug driver reused a partial-target
  tree and loaded a facade without test-only symbols; it did not provide a
  valid full run. GCC ASan, UBSan and TSan
  focused: 800/800 each (40 cases per repetition, 20 repetitions).
- Full GCC TSan: 1,564/1,576. None of the five IR mock races, five IR mock
  thread leaks, or four missing-retention diagnostics recurred. The 12
  residuals were `rf-job-tx-groups` (same RF static-vector destructor/write
  signature as the two different baseline RF jobs), `image_checkout_wait-close`
  (F4), `rf-job-interval-event-controls` (unclassified timeout), and the
  same four child-exit and five RF guard-page cases listed above. This is
  not evidence that the RF static-observation race was fixed.
- All Clang builds stopped on a missing trailing newline in the retirement
  header. Production shutdown configuration pointed at a partial tree with no
  RF DSO; the ABI comparison lacked the candidate library. The repository
  isolation failure and Python failures were not qualification passes.
  Alire build and run exited zero before integration.
- `make test-documentation-source` reached `GeneratedSourceTests.setUpClass`
  and failed while exporting the Git-sourced API Map: the exact same
  `native/CMakeLists.txt#file` contradiction as the frozen baseline. It
  executed zero test methods. This was not a GNATdoc or enhancer failure.
  The full documentation build had not run. Recovery installs the repository
  pins with `sh docs/tools/install_docs_toolchain.sh` in this worktree.

### Integrated recovery

Unchanged main `22126177e2bf171f08bd7838a99f3a94d87a618a` passed
strict validation and the self-delta. Reconstructing its first parent
`8b3074b5` yielded the two expected Scheduling detach limitation edits,
with no regressions, promotions, qualification, denominator, or exclusion
changes. The exact historical replay from `9b078ec6` at #366's merge
`dbe14a96` exited 0 and reproduced the three Rust representation changes.
The validator intentionally rejects that exact historical base when later
tasks are also present. The integrated candidate's delta against
`22126177` passed without changes to coverage decisions.

Runtime recovery started from `4da7ed7d`, tree
`e09b5a1a6fb6488557dd27c6a08a0bda5f2cdad2`. The full GCC Debug and
Release and Clang Debug runs each passed 1,601/1,601. Tests-disabled Release
shutdown passed 25/25 on both paths. The witness recorded 273 successful
thread-pidfd opens on the ordinary path and 273 failed opens on the forced
`EINVAL` fallback, with no opposite outcomes. Compared to the same build
from current main, 394 versioned public exports, the SONAME
`libams_mel_c.so.0`, GLIBC symbol imports, and `.text` were identical;
neither library exported test symbols. The remaining recovery results and
exact invocations are retained separately under `build/qa008/recovery`.

### Qualification correction

The completed recovery also passed Clang Release (1,601/1,601), six
focused sanitizer lanes (GCC and Clang ASan, UBSan, TSan: 20 × 84 per
lane), policy and Alire checks, and the pinned source suite (11/11). The
first full documentation build correctly rejected a ledger edit during
verification. The clean retry on `f98cdfec` passed and recorded its exact
commit and tree; it is not qualification of later source.

The integrated full GCC TSan run passed 1,583/1,601. Its 18 observations
were two RF static-vector races (`rf-job-pointing`, `rf-job-tx-groups`),
one RF interval timeout, eight completion-thread leak/child-exit reports,
five RF guard-page failures, the Image Checkout race, and a race in
`completion_cross_family_exception` involving exception-message
destruction and a concurrent copy. These diagnostics remain open; no
suppression, reclassification as passed, or shutdown-contract change was
made. The per-case output and stacks are retained in the original JUnit.

`make check` incorrectly looked for Makefiles-only `flags.make` under the
Ninja build. Both actual Ninja compile rules were correct. The isolation
check now examines the failpoint-only dynamic export in each real facade
and fails if either cannot be inspected.

The exact incorporated main (`22126177`) passed all 20 affected Python
test methods and all 17 Rust cases using its own facade and IR mock. The
unfixed candidate reproduced 25 Python failures (including subtests) and
17 Rust failures. A Rust child completed its test body and then received
`SIGABRT` in the mock's unload recorder: the binding had already read its
lifetime evidence and removed its temporary directory. The single-write
sink remains strict at runtime. The mock's unload record alone tolerates
`ENOENT` when its optional destination has disappeared; a live sink still
records unload, and other errors abort with a diagnostic. The same focused
Python and Rust selections passed after the fix. A native child-process
regression checks both the removed directory and an actual write failure
at `/dev/full`.

Main advanced to `9149fe6f` (#370 and #371). The correction integrates
those changes, uses both live Track mock predecessors, and does not change
their coverage decisions or production interfaces. Correction logs and
source identities are stored under `build/qa008/correction`, separately
from the preserved campaigns. A new exact-source documentation build
must run on a clean committed tree without editing this ledger in flight.

### Completed correction evidence (`8cdbf964`)

`make check`, `make test-python` (1,511 tests), `make test-rust`, the two
Alire gates, strict coverage, policy, and pinned documentation build/source
tests (11/11) exited zero. The history-aware delta did not pass at this
base: #371 contained contradictory `MockTrackChannel` source tips. The
pinned documentation manifest SHA-256 was
`4cb8e63b04fe4f2060b227f75c521ced2e57e470e597c23dab2fb7a8567b3cca`.
GCC and Clang Debug and Release each passed 1,621 native tests. The two
tests-disabled shutdown paths passed 25/25 each; the 395 versioned exports,
SONAME, GLIBC imports and `.text` matched the incorporated main, with no
test-only exports.

| GCC TSan first diagnostic per failed case | Frozen | Pre-integration | Integrated recovery | Correction |
|---|---:|---:|---:|---:|
| IR mock Comms race | 5 | 0 | 0 | 0 |
| Finite IR mock producer leak | 5 | 0 | 0 | 0 |
| Missing retention declaration | 4 | 0 | 0 | 0 |
| RF static observation vector race | 2 | 1 | 2 | 1 |
| Image Checkout test pointer-slot race | 1 | 1 | 1 | 1 |
| Child-exit / facade worker leak | 4 | 4 | 8 | 4 |
| RF guard-page SEGV | 5 | 5 | 5 | 5 |
| RF timeout without a sanitizer diagnostic | 1 | 1 | 1 | 1 |
| Cross-family exception-message race | 0 | 0 | 1 | 1 |
| Passed / total | 1,547 / 1,574 | 1,564 / 1,576 | 1,583 / 1,601 | 1,608 / 1,621 |

Full GCC TSan returned 8 in all four runs; none skipped. All six correction
focused lanes (GCC/Clang ASan, UBSan and TSan) passed 2,100/2,100 each.
The RF vector signature moved among RF jobs; the correction witness was
`rf-job-request-v2`. Three RF negative child cases and `ir_image_control_contract`
still reported a facade worker leak at child exit. The four additional
recovery leak reports did not recur in the correction; this is not a fix.
The cross-family exception-message destruction/copy race recurred in the
full run but not the focused repetitions. Its root cause and production
reachability remain unresolved; it is not evidence of a new Comms route
race. The RF timeout is unclassified, not waived or treated as a pass.
F1 remains **PARTIALLY_CORRECTED**. Full Clang sanitizer suites and full
ASan/UBSan inventories were not run. No real provider was qualified.

### Final integration base

Main `81a066f3dbc12fc8461e3b5d428432318befc845` contains #373 (Image detach),
#374 (automatic Image release), and #372 (Rust enum-span evidence and
strict historical reconciliation). QA-008 advances only the shared
`MockControl`, `MockImageChannel`, `MockTrackChannel`, and IR Stream test
checkpoints to their live lineage and retains every affected ID. No merged
record, validator, production interface, or shutdown predicate is edited
by QA-008. Final verification outputs are separate under `build/qa008/final`.

### R1 — PR #378 integration with PRs #375–#377

The normal merge `f5adb71e6b60dcbd2f6fa5942deeaf68f3adb6c7` incorporates
`9766206b41f0469162e0347165acb03432dd10f0` into the previous PR head
`f7ce9e89197346f6077b622bc748c37b55b71170`. The Stacked mock delivers
the inactive-observer scenario from #377 and passes its owning Control's
route registry to the standalone-disable fixture from QA-008. CMake
keeps both sets of test registrations and retains generator-independent
failpoint checks. The retention manifest, public headers and production
shutdown harness match refreshed main. The Rust Track metadata and Python
ForeignKey correction are unchanged from their merged versions.

Only the existing QA-008 evidence record changed: `MockStackedImageChannel`
and the existing IR Stream C test checkpoint follow `irmel-ada-057b`;
`MockTrackChannel` follows `rust-ir-052` and carries forward its
`CandidateObjectPreProc` identity. The last two checkpoint digests were
unchanged from the previous PR head. No new whole-file checkpoint, historical
rewrite, or status/qualification decision was added. The first two strict
data attempts exposed the Track and IR Stream forks; both logs are retained.
`MEL_BASE=origin/main make check-mel-api-coverage-delta` passed with zero
semantic changes and the same proposed ledger digest as the untouched main
self-comparison: `0563d0be0ec983cbf332a9db94104bdbc28cca5a9f1ded9830a4c530015dbdf8`.

Compared with the previous head, the runtime inputs that changed were the
Stacked fixture and production observer (including its shared Image queue),
the Ada example and ABI mirrors/tests, and the Rust Track bindings/fixtures
and Python ForeignKey audit. The route implementation outside Stacked,
finite producer retirement, diagnostic sink, shutdown implementation and
isolation script did not change in R1. Earlier standalone stress, compiler
matrix and broad sanitizer results still describe their original trees; R1
does not repeat them or claim that they measured the combined tree. The
historical log checksum manifest verified unchanged.

| R1 qualification | Actual result |
| --- | --- |
| GCC Debug CTest focused on Comms isolation and concurrency, finite producers, Stacked listener/observer, cross-family retention and shutdown wrapper | 127/127 passed. |
| Clang 19 ASan+UBSan, same focus, leak detection enabled | 127/127 passed. Seven additional ordinary Image observer cases passed; two checkout cases were initially not run because their target was not built. Both passed after building `test_image_checkout` and running only the two missing cases. |
| Clang 19 TSan, same focus, `setarch x86_64 -R` and `halt_on_error=1` | 126/127 passed. `completion_cross_family_exception` again reported destruction of an exception message racing with a worker copy. A targeted run on untouched refreshed main reproduced the same signature (Navigation worker on main, Track worker on the candidate). This does not establish root cause or production reachability. |
| GCC Release tests-disabled shutdown, independently built mock DSOs | 25/25 on each path; witness counted 273 successful opens and zero failures on pidfd, and zero successes and 273 forced `EINVAL` failures on fallback. |
| GCC Release tests-disabled ABI, compared to refreshed main | All 404 public versioned exports, ELF version info, GLIBC imports, SONAME `libams_mel_c.so.0` and `.text` matched. No test exports. Public declarations are byte-identical; the C11 Stacked observer probe matched (size 24, alignment 4, offsets 0/4/8, reasons 1–8). |
| `CTEST_PARALLEL_LEVEL=8 CMAKE_GENERATOR=Ninja make check`; separate `Unix Makefiles` `make test-build-isolation` | Both passed; 1,668/1,668 native tests, failpoint isolation and 25/25 tests-disabled shutdown cases under each generator. The Ninja aggregate also passed Ada smoke, examples, formatting, newline and whitespace checks. |
| `make -o test-native test-rust` (offline Cargo); `make -o test-native test-python` using the already qualified isolated trees | Rust: 1,200 passed, 19 ignored, zero failed. Python: 1,518 passed plus compileall. The initial combined language invocation overlapped a relink in the Ninja aggregate, causing 14 Python child ELF-load errors; the Python-only retry used the finished Makefiles tree. Rust did not fail and was not repeated. |
| `alr -n -C ada build`; `alr -n -C ada/tests run` | Both passed in the separate Alire worktree. |
| `make format-ada`; `make check-ada-format`; `make check-ada-docs-changed` | Passed. The formatter changed no tracked source; no public Ada declarations differ from refreshed main. |
| `make test-policy` (includes `make check-mel-api-coverage`) | Passed: strict validation, 103 IR coverage controls, 128 MEL controls and the remaining policy/documentation checks. |
| Pinned `docs_ci.py build` (includes artifact verification) | Passed on clean runtime/evidence head `ba8309c02a0c91185db235ed676b4fe1fd01600d`, before this ledger-only update; 5,872/5,890 documented elements, 138 informational warnings. Manifest SHA-256: `d1298084bad8d1f3188200e1574d5dcf37e93e04fae90ef2d74655060132a0aa`. |
| Pinned `make test-documentation-source` | 11/11 passed on the same runtime/evidence head. The first attempt stopped before running tests because the enhancer path was a symlink; the retry used a local copy of the same pinned environment. The symlink rejection was not changed. |

The historical Image Checkout pointer-slot race, Image child-exit worker
report, RF observations and unclassified timeout remain open under their
original classifications. F1 remains **PARTIALLY_CORRECTED**. No sanitizer
suppressions, weakened assertions, exclusions or waivers were added. No
real provider or hardware was qualified. R1 raw logs, including failed
attempts and baseline comparison, are separate in
`/tmp/native-qa-008-r1.gqyZ2b/logs`.

### R2 — Refresh the retention witness after producer retirement

The C2 Mode, Navigation, Instrumentation and Track SystemTrackDataResponse
C11 tests now reread the lifetime log after the successful mock producer
retirement call has also released its temporary DSO pin. Their existing final
destruction and unload checks now inspect the post-retirement log rather than
the earlier snapshot. The pre-retirement assertions, send/completion markers,
C2 duplicate-retirement check, retained-provider manifest and shutdown
requirements are unchanged. No mock or production source changed in R2.

The existing `native-qa-008` coverage record refreshes only the four affected
C test checkpoints, preserving their predecessor and affected-ID lists.
There is no new checkpoint or coverage decision. The exact-main delta is
checked with the official history-aware target on the synthetic integration
tree, against the same main SHA as R1 (`9766206b41f0469162e0347165acb03432dd10f0`).

Fresh Ninja Debug builds ran
`ctest -R '^ir_(c2|navigation|instrumentation|track_system_response)_contract$'`
with the normal shutdown wrapper: GCC **4/4**, Clang 19 ASan+UBSan **4/4**
(leak detection enabled), and Clang 19 TSan **4/4** (`setarch x86_64 -R`,
`halt_on_error=1`). The four contracts include C2, Navigation and
Instrumentation post-send allocation/worker-launch failures and the Track
deferred-detach refusal. No suppressions or exclusions were added. R2 does
not reclassify the historical TSan findings or change F1's
**PARTIALLY_CORRECTED** status.

R1's ABI comparison (404 versioned exports), production shutdown, binding,
build-isolation and broader qualification evidence is retained for its
unchanged inputs. The full historical sanitizer campaigns were not repeated.
R2 logs and JUnit files are in `/tmp/native-qa-008-r2.1A9Dbj/logs`.
