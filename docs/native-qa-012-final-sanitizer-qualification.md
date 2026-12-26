# NATIVE-QA-012 — Final native sanitizer qualification

**Combined disposition: CAMPAIGN_COMPLETE_WITH_LIMITATIONS.** All mandatory
ordinary and language gates passed. Remaining sanitizer findings retain the
explicit limitations below; this is not `FULLY_QUALIFIED`.

**QA-012/012A historical disposition: BLOCKED.** All 14 original native
matrix lanes ran and their raw results were validated. QA-012A corrected and
requalified the first-party admission observation token defect. The original
Python and Alire failures and all sanitizer results remain unchanged. See
[QA-012B recovery](#qa-012b-recovery-and-disposition) for the current state.
This is a mock-provider campaign, not real-provider, hardware, or cross-platform
qualification. A complete run and a clean run are distinct. Neither a test-body
`PASS` nor a zero validator status overrides a nonzero CTest status.

## Frozen inputs and host

- Fetched `origin/main`: `ae39bc941c8f353809f1ad4118b933ab75a53c1e`, tree
  `a5820cb886c86a659b302c092cb40cd7045bae1e`. It is the merge of PR #396
  (QA-011/R1); PR #391 (QA-010/010A) is an ancestor. PR #398 supplies the
  consolidated local policy and coverage qualification.
- Frozen native subtree `2397cc6c58048ee30fdac4412982330ea6a5c8ec`:
  production sources and export map `a921c51eecdc391ed3832d8640e4fee432867e7b`,
  public headers `d7acad5eec999454c5a015a91fdd1881a76ac763`, tests and mock
  sources `fac4621ed136862ccd31bcd73a6db57ec26fed14`, vendored inputs
  `f8bd9702a3793a96c0d3c6b2c2a1b6188468c379`, and native CMake entry point
  `b1b40c50a7ac9c75eb9d8ba8e6113640dba125cb`. Neither the matrix configuration
  nor the production, tests, vendor or language sources are changed by the
  qualification tooling commit `594b404e9b7e8d18a6a509fb52cc94ef4be603c6`
  (tree `261ae4798a52a7c37727b8dc3dce62dfd20b0bde`).
- Linux `6.12.122+deb13-amd64` x86-64, AMD Ryzen 9 7945HX, 32 logical CPUs;
  85 GiB RAM (41 GiB available at intake), 32 GiB swap (about 24 GiB free),
  288 GiB disk and about 95 million inodes free at intake. Open PRs #397,
  #394 and #388, existing worktrees, running processes and user services are
  recorded in `host-at-start.log`. No other worktree or campaign was modified.
- Debian GCC/G++ `14.2.0-19`, Clang `19.1.7` and compiler-rt `1:19.1.7-3+b1`,
  GNU ld `2.44-3`, glibc `2.41-12+deb13u6`, CMake/CTest `3.31.6-2`, Ninja
  `1.12.1-1`. GCC `libasan8`, `liblsan0`, `libubsan1`, `libtsan2` and
  `libstdc++6` are all Debian `14.2.0-19`. `matrix/identity.json` records
  actual tool and runtime paths and SHA-256 digests. No runtime upgrade.

## Full native matrix

The frozen GCC Debug configuration produced **145 executable targets and
1,683 CTest registrations**. Every lane must match executable targets and
runnable files, test names, commands and registration properties. Only the
build/source path prefixes are normalized. The initial runner did not
normalize the absolute paths embedded in eight assignment arguments and
environment properties. This blocked the second and third lanes *before*
CTest. Their original results and the interrupted GCC UBSan build are retained
under `matrix-initial/` and each lane's original attempt. After a focused
control, replaying the three saved inventories proved that the absolute paths
were the only difference. The original GCC Debug execution and checksums were
retained; the completed GCC Release and ASan builds were reused through Ninja.
This was a `QUALIFICATION_INFRASTRUCTURE_FAILURE` in the initial attempt, not
missing native targets or a runtime diagnostic.

CTest is invoked without include/exclude selectors. The QA-011/R1 validator
cross-checks the full inventory, raw status and JUnit. The full-evidence mode
can validate accounting for CTest 8 without classifying the failures or
exempting them. Abnormal termination, startup failure, timeout, skipped tests,
status disagreement and sanitizer markers in passing cases fail closed. The
ordinary lanes use the stricter `required` mode. Six focused controls and the
five merged QA-011/R1 runner controls passed; logs are
`full-evidence-controls-r2.log` and `r1-controls.log`.

| Compiler | Profile | Optimization | Registered | Executed | Passed | Failed | Skipped | Not run | CTest exit |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| GCC | Debug | default, `-g` | 1,683 | 1,683 | 1,683 | 0 | 0 | 0 | 0 |
| GCC | Release | `-O3 -DNDEBUG` | 1,683 | 1,683 | 1,683 | 0 | 0 | 0 | 0 |
| GCC | ASan+LSan | `-O0 -g1` | 1,683 | 1,683 | 1,666 | 17 | 0 | 0 | 8 |
| GCC | UBSan | `-O0 -g1` | 1,683 | 1,683 | 1,683 | 0 | 0 | 0 | 0 |
| GCC | ASan+UBSan+LSan | `-O0 -g1` | 1,683 | 1,683 | 1,666 | 17 | 0 | 0 | 8 |
| GCC | TSan | `-O0 -g1` | 1,683 | 1,683 | 1,671 | 12 | 0 | 0 | 8 |
| GCC | TSan | `-O1 -g1` | 1,683 | 1,683 | 1,675 | 8 | 0 | 0 | 8 |
| Clang | Debug | default, `-g` | 1,683 | 1,683 | 1,683 | 0 | 0 | 0 | 0 |
| Clang | Release | `-O3 -DNDEBUG` | 1,683 | 1,683 | 1,683 | 0 | 0 | 0 | 0 |
| Clang | ASan+LSan | `-O0 -g1` | 1,683 | 1,683 | 1,666 | 17 | 0 | 0 | 8 |
| Clang | UBSan | `-O0 -g1` | 1,683 | 1,683 | 1,683 | 0 | 0 | 0 | 0 |
| Clang | ASan+UBSan+LSan | `-O0 -g1` | 1,683 | 1,683 | 1,666 | 17 | 0 | 0 | 8 |
| Clang | TSan | `-O0 -g1` | 1,683 | 1,683 | 1,677 | 6 | 0 | 0 | 8 |
| Clang | TSan | `-O1 -g1` | 1,683 | 1,683 | 1,676 | 7 | 0 | 0 | 8 |

In total, 23,562 test executions produced 23,461 passes and 101 failures.
There were no skips, omissions, or not-run cases. Four ordinary and both
UBSan-only lanes passed; all four leak-enabled and all four TSan lanes
failed, with complete evidence and raw CTest 8. Each lane recorded 199
compile database entries plus link commands for 145 executables and five
shared objects. Independent review of those commands found the requested
sanitizer option in every instrumented link; exactly the four allocation
fixtures used the shared TSan runtime in the Clang lanes. The matrix driver's
terminal status is `NATIVE-QA-012-MATRIX-COMPLETE rc=8`.

| TSan failure class | GCC `-O0` | GCC `-O1` | Clang `-O0` | Clang `-O1` |
| --- | ---: | ---: | ---: | ---: |
| Image Control and three ProductRx deliberate child exits | 4 | 4 | 4 | 4 |
| Exception-message free versus copy | 2 | 1 | 1 | 2 |
| Declared retained graph or retained RF Job child; worker still joinable | 6 | 3 | 1 | 1 |

The last row includes `rf-job-pointing` (GCC `-O0`) and `rf-job-request`
(Clang `-O0`); the remaining cases are declared IR retentions. The child exit
assertions still reject sanitizer exit status 66. These counts describe the
first observed diagnostics, not the number of distinct threads or defects.

## Original finding register (QA-012)

Historical corrective evidence is distinguished from observations on these
binaries. In particular `halt_on_error=1` does not establish the absence of
secondary diagnostics in a failing process. The detailed roots, original
controls and negative mutations are in the linked records.

| Finding | Original evidence and corrective PR | QA-012 status and limitation |
| --- | --- | --- |
| Scheduling mock function type and hosted Track Python environment restoration | [QA-001/R1](native-qa-001-mock-function-type.md), #274: UBSan found an incompatible indirect call; hosted subprocess cores and widened restore controls identified a logger/fixture environment race. The mock declaration was made exact and the Python producer milestone now precedes environment restoration. | `CORRECTED_AND_QUALIFIED` for the native function type: current Scheduling Track success and conversion checks pass in both UBSan lanes. The Python fix has historical negative-control evidence; the current Python gate is separate. No guarantee about arbitrary concurrent `setenv`. |
| Track process-exit/DSO ordering | [QA-002/R1](native-qa-002-track-teardown.md), #301: `__cxa_finalize` SEGV while native worker unload overlapped process exit; also 337/1,500 unwrapped public-client polls. [QA-003](native-qa-003-production-shutdown-quiescence.md), #305 added the explicit fence; QA-007 #362 requires actual join in the harness. | `CORRECTED_AND_QUALIFIED` for the Track and exit-wrapper regressions in the full matrix. The remedy for consumers requires an explicit successful shutdown before exit; Wait/Close alone still do not establish quiescence. Both production paths are gated separately. |
| C11 TSan handoff | [QA-004](native-qa-004-tsan-c11-threads.md), #337: stand-alone `thrd_create` control and contract cases faulted at `0x18`; tests now use intercepted pthreads without changing synchronizing assertions. | `CORRECTED_AND_QUALIFIED` for the harness: Stream, Image metadata and `native_tests_no_c11_threads` passed all four TSan lanes. The missing C11 interceptor remains an `EXTERNAL_RUNTIME_LIMITATION`. |
| **F1: timed-join accounting** | QA-004's 563 cases mixed mechanisms; [QA-007](native-qa-007-shutdown-thread-accounting.md), #362 separated real harness non-retirement from successful `pthread_clockjoin_np` not seen by TSan. Harness fence and pidfd/`pthread_tryjoin_np` path corrected; bounded fallback preserved. | `PARTIALLY_CORRECTED`. QA-011 standalone and production results reproduced the missing fallback interception. QA-012 reruns the standalone and paired production gates; failed fallback TSan is not a failed production join merely because TSan reports a leak, and it is not a pass. |
| **F2: C2 MetadataState lifetime** | QA-004: 19 pre-fix tests; last-state destruction preceded mutex unlock. [QA-005](native-qa-005-c2-metadata-lifetime.md), #341, corrected the lock/owner order with state-lifetime and concurrent graph controls. | `CORRECTED_AND_QUALIFIED`: original and targeted lifetime cases passed all lanes. The historical unattributed GCC ASan crash is tracked separately below. |
| Invalid `HotRegionTypeEnum` | [QA-006](native-qa-006-track-enum-validation.md), #351: UBSan invalid value 4 constructed by the mock before facade conversion; all actual alternatives now exercised in C/Ada/Python. | `CORRECTED_AND_QUALIFIED` for the fixture: affected Track and Image cases passed both UBSan and both combined lanes. No promise about undefined provider enum values. |
| F3 and Scheduling F4: shared mock Comms state | [QA-008](native-qa-008-mock-synchronization.md), #378: four shared `bind` races and a cross-Control Scheduling tree teardown race. Corrected with per-Control routing and synchronized one-shot configuration; added independent graph controls. | `CORRECTED_AND_QUALIFIED`: all five original cases passed every TSan lane. This is a mock correction, not a general provider thread-safety claim. |
| Mock finite producers, retention declarations, F-R1-1 and F-R1-3 | QA-005 R1 and QA-007/008 recorded five finite mock producer leaks, four missing Instrumentation retention declarations, a static IR receipt destructor race, and test `setenv`/logger races. #378 removed that IR static owner, isolated environment variants and joined finite mock producers, not retained facade graphs. Its R2 refresh proves retention after producer retirement. | `CORRECTED_AND_QUALIFIED` for these specific mechanisms: the five producer, four declaration, unpinned mock-unload and anchored C2 controls passed. Does not establish general safety of `setenv`, concurrent DSO teardown, or retirement of facade workers in retained scenarios. |
| Image Checkout F4 and Python CameraProtect DSO control | [QA-009](native-qa-009-ir-concurrency.md) #387: global receiver-slot read/exchange race; handoff now passes the handle value. [QA-009A](native-qa-009a-camera-protect-test-lifetime.md) #384: core recovered instruction fetch from unloaded mock inside the Python release callback; an invocation-scoped `RTLD_NOLOAD` pin preserves unload assertions. | `CORRECTED_AND_QUALIFIED` for the native Checkout race, which passed every TSan lane. The Python gate is separate; the pin does not make other borrowed control pointers safe. |
| Python weak-view lifecycle observation | QA-007 R1, #362: C2 weak-view test sampled the unload marker before facade-only Comms worker tail diagnostics. Bounded completion-probe observation separates those events from the rejected-dispatch assertion; no new join promise. | Historical deterministic control rejects a late provider dispatch, duplicate/missing unload, or reversed destruction. The current Python gate is separate. |
| RF static observation / **F5 guard pages** / **F8 interval-event timeout** | [QA-010](native-qa-010-rf-sanitizer-qualification.md), #391: static vector teardown versus worker update; child guard probe intercepted at intentional invalid read; TSan loader lookups repeated for each byte caused 90 s timeout. Corrected by explicit observer ownership, exact self-`process_vm_readv` `EFAULT` checks with no page extent change, and one lookup per span with unchanged timeout/byte assertions. | `CORRECTED_AND_QUALIFIED` for these mechanisms. No original race or guard signature. `rf-job-pointing` failed with a different retained-child signature. The interval case passed in 16.71/11.05 s (GCC), 13.84/7.43 s (Clang), at `-O0`/`-O1`. |
| RF mock LSan heap roots | [QA-010A](native-qa-010a-rf-mock-lifetime.md), #391: 29/30 baseline/candidate RF LSan failures before mock retirement correction; the lifetime regression observes two independent graphs, retirement, and real unload. | `CORRECTED_AND_QUALIFIED`: all RF cases in the four leak-enabled full suites passed, including `rf-product-rx-mock-lifetime`. Not the newly sampled IR admission or Buffer allocations. No provider pin, LSan suppression, or shutdown relaxation added. |
| **F6: Clang TSan allocation interposition** | [QA-011](native-qa-011-sanitizer-compatibility.md), #396: duplicate strong C++ allocation operators in static compiler-rt; the four fixture binaries now link shared compiler-rt with the same instrumented objects and explicit injection assertions. | `CORRECTED_AND_QUALIFIED` for compatibility: both full Clang TSan builds complete, correct runtime found in the link commands, and all four allocation cases pass in both. Not a provider/ABI change. |
| **F7: GCC optimized build** | QA-011 #396: `-O1 -Werror=stringop-overread` via `FrameHeader::setFlags`; directly construct the same final vector, no warning relaxation. | `CORRECTED_AND_QUALIFIED` for build compatibility: both GCC TSan optimizations compiled all 145 executables; the relevant Image cases passed. This is not a clean full TSan result. |
| Cross-family exception-message diagnostic | QA-009 standalone ownership control: uninstrumented libstdc++ exception last release/free versus copy in a still-owning handler. No corrective production PR; no synchronization inserted to hide it. | `EXTERNAL_RUNTIME_LIMITATION` for that signature on these exact libstdc++ and TSan runtimes. `completion_cross_family_exception` reproduced it in all four TSan lanes; `completion_retained_exception` also reproduced it in GCC `-O0` and Clang `-O1`. A different pair of accesses requires its own attribution. |
| Declared retained graphs and child exits | QA-007–011 record finished-but-unjoined workers after an outstanding-loader timeout, Image Control `_exit`, RF destructive controls, and retained RF Job exec children. No corrective PR for these declared behaviors; the child status assertions remain. | `RETAINED_TEST_SCENARIO` for specific confirmed stacks only. No successful production join is implied and a sanitizer exit does not satisfy the expected child status. |
| **F-R1-2 GCC ASan `concurrent-graphs` SIGSEGV** | QA-005 R1 had one CTest `SEGFAULT` and no stack/core. QA-005 R2, QA-008 and QA-009 repetitions exercised a changed anchored fixture without reproducing it; no proven link to the static-destructor conflict. | `NOT_REPRODUCED_UNRESOLVED` in the completed GCC ASan and combined runs. No corrective PR can be attributed. QA-005's previously unattributed pending-worker reports also cannot be resolved merely by a clean repeat. |
| New LSan: unclosed test admission token | Both ASan and both combined lanes: four `common_{c2,image}-{weak,close-first}` (40 bytes each), both `ir_calibration_status_post_send_*` (16 bytes per process), and ten `admission_retention_{1,3,4,5,6}_*` include allocation from `ams_mel_test_admission` in every stack. No corrective PR. | `NEW_DEFECT` in first-party fixtures: normal early returns and intended graph-retention branches omit token release (op 2). At least the four weak/close-first cases require actual unload and are not expected retention. The token is test-only and owns no provider-dependent state. Propose a narrowly scoped fixture follow-up that releases it after the last observation and preserves all existing assertions. |
| New LSan: deliberate retention allocations beyond the token | Same four lanes: the ten admission scenarios hold requests, permits and fixture owners by design; LSan reports additional allocations. `ir_buffer_foundation` includes the deliberately retained throwing-Init owner and the fixture's intentionally abandoned live handle after failed Close (2,396 bytes in 30 allocations in both ASan lanes). No corrective PR. | `RETAINED_TEST_SCENARIO` for those traced paths. Buffer's ambiguous-init storage must not be freed on the strength of a failed initialization, and failed Close is not consumption of its handle. Do not reachability-mask these allocations or recast the combined LSan failures as passes. |

## QA-012A correction and targeted qualification

[QA-012A's case-by-case report](native-qa-012a-admission-observation-token-cleanup.md)
reconciles all 17 original failures to the allocation roots and records the
ordinary, UBSan and TSan reruns. Three fixture-only calls release the observer
after its last use without changing provider retention or any original lifetime
assertion. Each leak-enabled lane originally failed 17/1,683; the targeted
replay failed 11/60 (raw CTest 8 in each):

| Finding | Original result per leak-enabled lane | QA-012A replay per lane |
| --- | --- | --- |
| Four C2/Image weak or close-first cases | Four failures, each 40 bytes / 2 allocations | Four passes; no token or admission-state leak |
| Two CalibrationStatus post-send retention cases | Two failures, each 16 bytes / 1 allocation | Two passes; no token leak; intended retention unchanged |
| Ten cross-family post-send retention cases | Ten failures, each with a 16-byte token allocation | Ten failures, each 16 bytes and one allocation smaller, with no token stack; retained Mode/Navigation/Instrumentation/Track paths and fixture owners remain visible |
| `ir_buffer_foundation` | 2,396 bytes / 30 allocations | Unchanged executable and result; independent ambiguous `init` and refused `Close` scenarios, no token involved |

All 59 selected tests passed in each of the four ordinary profiles and both
UBSan-only profiles. The four TSan selections reported 2/3 GCC and 4/3 Clang
failures at `-O0`/`-O1`. The exception-message free-versus-copy signature and
finished worker in the declared CalibrationStatus finish-failure retention
remain visible. Previous failures are not overwritten by clean repeats.
Across the 830 targeted executions, 774 passed and 56 failed, with zero skips
or omissions. Each selection's evidence validator exited 0; the targeted
driver exited 8.

Only the three changed C fixture objects and executables were rebuilt in
each profile. Original build commands, tool/runtime hashes, facade and mock
hashes and CTest registrations were compared before reuse. No complete
matrix lane was restarted. Tests-disabled shutdown, ABI, and standalone
controls did not consume these fixture executables. The structured MEL
checkpoint is source-only and adds no coverage decision. Original language
and test evidence is carried forward only where inputs match; a failed gate
is carried forward as failed. The original report-tree artifact is not a
documentation attestation for the QA-012A tree.

## Repository gates at this checkpoint

### Tests-disabled production shutdown and ABI

The process-local witness on the frozen host observed `fd=3 errno=0`
for a real thread pidfd and `fd=-1 errno=22` with the established `nopidfd 22`
launcher. GDB on the tests-disabled Release `retirement` case showed
`ams_mel_shutdown` in the call stack for `ppoll` on the pidfd path and
`pthread_clockjoin_np(CLOCK_MONOTONIC)` on the forced fallback. Both inferiors
exited normally. All 25 ordinary shutdown cases passed on each path (all
executed, no skips, CTest 0), including `workers-concurrent` and `repeated`.
This is a forced fallback on the same kernel, not an older-kernel test.

Separate tests-disabled GCC Release builds from exact main and the tooling
tree produced byte-identical DSOs (`cmp` 0, SHA-256
`8c655d1747a96ca7e32c7431be8151dc1e69f807cf84d54905aa628fd808b7d0`).
`readelf -W --dyn-syms -d -V` showed 405 `AMS_MEL_0.1` public exports,
SONAME `libams_mel_c.so.0`, maximum required `GLIBC_2.34`, no test exports and
no RPATH/RUNPATH. Public headers, exports map, native CMake and production
source identities match exact main. The instrumented shutdown trees also
use tests-disabled facades and the matching sanitizer-built mock DSOs; no
ordinary test-facade binary substitutes for a production one. The GCC and
Clang TSan symbol inspections (`tsan-interceptors.log`) show join and tryjoin
interception but no clockjoin interception. The standalone probes from frozen
main confirm this on both compilers at both optimizations: pthread return 0
in all 12 processes; `join` and `tryjoin` process exit 0, `clockjoin` process
exit 66 with the finished-thread leak report in all four configurations.
Logs are in `f1-standalone/`, with control summary `f1-standalone.log`.

### Coverage, documentation and bindings

`MEL_BASE=ae39bc941c8f353809f1ad4118b933ab75a53c1e make -j1
qualify-mel-api-coverage` exited 0 on the tooling tree: strict MEL validation,
history-aware comparison to exact main, and verified generation of ten reports.
The 56 groups did not change; zero decisions, tasks, regressions, denominators,
exclusions, limitations, or qualification changes. `mel-delta.json` SHA-256:
`737d3668f5f44c597f9452dd77444393ff6b4128339cadf7f0290b30eac44710`.
No coverage checkpoint was necessary. On exact main, the merged consolidated
`MEL_BASE=<frozen-main> make -j1 qualify-policy` exited 0 (600 tests across
16 discoveries); its generated reports and delta match the tooling-tree run.
Python, Rust, Ada and Alire gates are not inferred from the matrix or strict
delta.

The pinned `docs/tools/docs_ci.py build` verified a non-deployable manifest
for the tooling tree (3,615 files, 5,881/5,899 documented, 138 informational
GNATdoc warnings). Manifest SHA-256:
`aea90cf48398b47d7dfc85bcba3d00bf91738868f28731df75d159e7a8e4c51d`.
The initial symlinked tool prefix was rejected; the retained second log shows
the successful build followed by a source-control setup error from unset
`GNATDOC_PREFIX`. The source tests were relaunched with that variable; the
completed artifact was retained without repeating the build. No deployment
claim is made and the artifact does not attest to the later report tree.

### QA-012 follow-on gates

All 22 tests-disabled shutdown selections executed all 25 cases and passed
evidence validation. Every pidfd selection passed. Ordinary, ASan, UBSan and
combined ASan/UBSan passed on forced fallback as well. The four forced TSan
fallback results were:

| Profile | Passed | Failed | CTest exit |
| --- | ---: | ---: | ---: |
| GCC `-O0` | 21 | 4 | 8 |
| GCC `-O1` | 20 | 5 | 8 |
| Clang `-O0` | 20 | 5 | 8 |
| Clang `-O1` | 17 | 8 | 8 |

All 22 fallback failures reported finished-thread leaks. The matching pidfd
lanes, GDB retirement witness and standalone join controls support the timed
join accounting attribution for those stacks. Nonzero CTest results are
retained. The concurrent exception and unjoined child controls exited 66 on
both TSan runtimes; the ordered exception, drop-before-copy and joined child
controls exited 0. No production shutdown input changed in QA-012A.

The original Python gate (`make -o test-native test-python` using the frozen
GCC Debug test facade and mocks) ran 1,520 cases and failed one (Make exit 2).
`StackedIsolatedTests.test_stacked_keepalive_throw` observed a child exit
`-6` while appending `completion_owner_destroyed` to the fixture's temporary
lifetime log. A focused replay with the same unchanged Python test, facade
and mocks reproduced that exact failure 9/20 times (11 passed), without
replacing the full-suite result. The evidence points to late facade-only
destruction logging overlapping temporary-directory cleanup. An unload
marker alone does not establish that the log has had its final writer. This
is a separate unresolved fixture-lifetime blocker; QA-012A does not change
the Python test, log, or production shutdown contract.

The original `make -j1 check` exited 0 (build isolation, 1,683 ordinary
native cases, Ada formatting, Ada and IR audit gates). The original Rust
gate exited 0 (1,226 passed, 22 ignored). The pinned
`make test-documentation-source` passed all 11 controls. The Alire build
(`alr -n -s <settings> -C ada build`) exited 0; the Alire test run
(`alr -n -s <settings> -C ada/tests run`) built successfully but exited 1
with `AMS.MEL.RESOURCE_EXHAUSTED: async request limit reached` after the
CameraProtect pass and before the CalibrationConfiguration pass. The latter
fixture submits again immediately after Wait/Close in a one-permit Session;
this is a candidate ordering issue, not a proven exception site or a change
introduced by any of the three C fixture edits. The ordinary `make check`
success does not override the Alire failure. The strict
report-tree coverage delta exited 0 with the same JSON digest as the tooling
tree; the pinned report-tree documentation build exited 0. Those two gates
targeted `f5e5bc71`, not the combined tree.

Refreshed `origin/main` at `e77a6912f484b4d87d4100c2b557d112f7c0a717`
(PR #397) changes policy orchestration and its tests, not the native or
binding build inputs. The conflict-free prospective merge of the QA-012A
implementation checkpoint `d02f9b39` has tree
`89c88c6b80248def23cfb36b537d48f58843f0df`. On that checkout,
`MEL_BASE=e77a6912f484b4d87d4100c2b557d112f7c0a717 make -j1
qualify-mel-api-coverage` exited 0: one source-only evidence record, zero
decision changes. Delta JSON SHA-256:
`c18d42e20c295c1be6a06810958626abec78e102471f01bc1ff3c9fead8f756b`.
The pinned documentation build also exited 0 for the local prospective
commit `504d1a7302144badad1e96b475c2bfbf49ab04f9` (non-deployable manifest
SHA-256 `551075359d53633d428397466214c6c4cb6f60c43e7ad9813dcff086d4fe96da`).
These checks do not change the failed Python or Alire outcomes and do not
attest to later report-only edits.

The original completion marker is
`NATIVE-QA-012-QUALIFICATION-COMPLETE rc=1`. The path-triggered sealer hit
systemd's start limit while waiting for gate outputs; once every gate was
finished, the unchanged sealer ran once under a separate unit. No gate or
matrix lane was restarted. `sha256sum -c evidence.sha256` in the original
evidence root verified all 738 entries. The automated status is separate
from the reviewed `BLOCKED` disposition.

| Completed QA-012 evidence | SHA-256 |
| --- | --- |
| `evidence.sha256` | `16c5023ab0f0039ba7a54a5ff671a12399e7120673352370038ecd7ba9100766` |
| `qualification-results.json` | `ec40ceeac87c0eda5c48c19f1e1d6e0396b91ef209110d19306af6a941dbcc79` |
| `qualification-tables.md` | `09e8452c5e04fd1acbaaf38014268c42bdc8e2655ba0e1256257a45036df807f` |

At the QA-012A checkpoint no PR was ready while the Python and Alire gates
failed. The combined PR requires independent manual ChatGPT review of the
observer ownership paths, Buffer and TSan attributions, blocker corrections,
and evidence reuse. Do not request automated Codex review or enable auto-merge.

| Completed lane | Wall seconds | Peak cgroup GiB |
| --- | ---: | ---: |
| GCC Debug | 55.068 | 2.58 |
| GCC Release (Ninja reuse) | 6.688 | 0.19 |
| GCC ASan+LSan (Ninja reuse) | 19.378 | 0.91 |
| GCC UBSan (resumed Ninja) | 73.161 | 2.94 |
| GCC ASan+UBSan+LSan | 160.398 | 3.68 |
| GCC TSan `-O0` | 140.306 | 5.51 |
| GCC TSan `-O1` | 121.162 | 5.50 |
| Clang Debug | 79.597 | 1.59 |
| Clang Release | 90.772 | 1.51 |
| Clang ASan+LSan | 89.250 | 2.26 |
| Clang UBSan | 77.778 | 2.25 |
| Clang ASan+UBSan+LSan | 112.594 | 3.34 |
| Clang TSan `-O0` | 132.425 | 7.24 |
| Clang TSan `-O1` | 115.961 | 7.45 |

Resource event counters were unchanged for these completed attempts. Reused
or resumed timings do not include the earlier interrupted attempt; those
attempts remain on disk. The follow-on service is ordered by the sealed
`matrix-result.json` path, not just service activation: `After=` was insufficient
to wait for a `Type=exec` service to finish, so the premature attempt was
stopped and archived in `gates-initial/` before shutdown CTest started.

## QA-012B recovery and disposition

The [recovery report](native-qa-012b-mandatory-gate-recovery.md) identifies the
exact test and artifact inputs, supported causes, failed attempts and targeted
replays. The original QA-012 and QA-012A sealed inventories (738 and 395
files) verified against their recorded SHA-256 manifests; the three corrected
admission-token fixture sources are unchanged from QA-012A. No native matrix
lane was restarted.

| Finding | QA-012B disposition |
| --- | --- |
| Stacked KeepAlive Python child abort; Common Channel full-gate abort | Corrected fixture log lifetime; 40/40 Stacked KeepAlive, 101/101 combined focused, full Python 1,520/1,520 and byte-compilation. Earlier failures preserved. |
| Alire `RESOURCE_EXHAUSTED` | Corrected fixture ordering at CalibrationConfiguration `(23, 230)`; forced-order control and 40/40 focused passes, Alire build and smoke exit 0. No host limit, provider logic or admission change. |
| Buffer Foundation refused Close | Corrected recoverable C fixture cleanup while retaining same-handle refusal and parent-first ownership assertions. Removed 1,195 bytes / 15 allocations in each leak-enabled replay. |
| Buffer Foundation ambiguous init | Intentional safety retention: 1,201 bytes / 15 allocations, CTest 8 in each of four leak-enabled replays. No published handle, no proven safe teardown. Ten neighboring Buffer cases passed per profile; GCC Debug 11/11. |
| Ten cross-family post-send graphs | Unchanged QA-012A results and artifacts. The removed 16-byte token allocation in each case is distinct from remaining provider graphs and dependent owners. No changed policy or suppression. |
| TSan, timed-join and historical unattributed cases | Original and QA-012A raw failures and supported stack-specific dispositions above are unchanged. No expanded attribution or new clean claim. |

The ten retained failures in each of GCC ASan, GCC ASan+UBSan, Clang ASan
and Clang ASan+UBSan still have the following exact QA-012A results (individual
case failures, raw selection exit 8). Both failpoint variants listed in each
row report the same bytes/allocation counts; none has an observer-token stack.

| `admission_retention` case suffixes | Original | QA-012A (carried forward) |
| --- | ---: | ---: |
| `1_allocation`, `1_worker-launch` | 6,130 / 28 | 6,114 / 27 |
| `3_allocation`, `3_worker-launch` | 2,251 / 15 | 2,235 / 14 |
| `4_allocation`, `4_worker-launch` | 6,362 / 28 | 6,346 / 27 |
| `5_allocation`, `5_worker-launch` | 6,314 / 28 | 6,298 / 27 |
| `6_allocation`, `6_worker-launch` | 6,314 / 28 | 6,298 / 27 |

Current main at integration: `c986cc451e463c9966e35f33b0f8ff2a801f87f6`.
Production native inputs and the mock provider are unchanged. The additional
upstream manual multichannel example is not part of the ordinary CMake or
Alire test targets; exact-main coverage and integrated ordinary validation
still use the merged sources. The original Rust and production ABI/shutdown
results use unchanged inputs. The local QA-012B evidence root is
`/home/zboll/git/ams-native-qa-012/build/qa012b`.

Strict coverage and exact-main delta (`MEL_BASE=c986cc451e463c9966e35f33b0f8ff2a801f87f6
make -j1 qualify-mel-api-coverage`) passed: four source-only task records
including QA-012A, zero decision or denominator changes. The delta SHA-256
is `f0858e9ddd51359edee673ad5c21b75202001133c5a9141fcdce97346fa4aba4`.
The per-profile retention reconciliation is `retention-evidence.json`,
SHA-256 `9a0f12b89c53db80f26bcb8037530944ac54b26a3d000c3fd39529186c6442f5`.
Integrated `make -j1 check` exited 0: build-tree isolation, 1,683 ordinary
native registrations, Ada format, 103 IR coverage controls and the Ada smoke
and examples. `aggregate.log` SHA-256:
`1363fcc04660f8c2f5fc6b442f3fbdc7ac17438cd8d263ef869010e3cefc9320`.

`MEL_BASE=<exact current main> make -j1 qualify-policy` passed
(618 reported test cases, 1 expected skip in a nested policy
control, identical strict coverage delta; `policy-r2.log`
SHA-256 `1af763f5ed5540df47e291482377782d1c81b16a65bffb4f471a02a3d601d8ac`).
The original pinned `make test-documentation-source` passed 11 controls
(`../qa012/docs-controls.log`, SHA-256 `5cbd334aef36e6c81e726c6a4a0e5bce915c07b8f45a0d0166525f2ccd164a6f`). The control program,
documentation tools, public binding sources and project inputs are unchanged.
The optional repeat is separately recorded and is not counted as a pass here.
The pinned documentation
build for the pre-closeout tree passed (3,615 files, 5,881/5,899 documented,
138 informational warnings; manifest SHA-256
`17c38ab4a991e412edb613db5974d790f8bdc7d78abd7a262f4de380144bf8c0`).
The delivery handoff identifies the separately verified final prospective
tree, its non-deployable manifest, and the sealed QA-012B result and checksum
identities; those commit-bound values are not embedded in their own tree.

## Reproduction and evidence

Evidence root: `/home/zboll/git/ams-native-qa-012/build/qa012`. The detached
`source` checkout holds frozen main; each matrix lane has its own Ninja
directory. Each attempt preserves the configure/build/CTest commands and
statuses, expanded Ninja commands, compile database and cache, inventories,
binary SHA-256 hashes, CTest JUnit and `LastTest.log`. `result.json` seals the
attempt records and reports elapsed wall time, aggregate cgroup `memory.peak`
(charged cache and kernel memory included) and memory events. Review any
failed case using raw CTest output and its stack, not just its name.

| Evidence | SHA-256 |
| --- | --- |
| `matrix/identity.json` | `c9e3f452de268297d5d044195a3f52a3bdfca2648b55481d58c5bd4490980ba0` |
| `matrix/expected-inventory.json` | `5ca012ab48d83ff6693a1515497ebcb4d5b5a52eac9c8ee0ba49fc31ded72e1a` |
| `matrix/matrix-result.json` | `2e5e9607df1bf42ebf774bb2a8bdb44a412f7ba96251a9eca24502a235dbdeba` |
| `matrix/gcc-asan/attempt-02/ctest.xml` | `205798c4e89f16471d4576d8609bc1fcd2046132184d932599c553575e633002` |
| `matrix/gcc-asan-ubsan/attempt-01/ctest.xml` | `876c5b1005e1bb771cc5c8a567aa5978fdd667314f3ca98d293888ae1c14d6d9` |
| `matrix/gcc-tsan/attempt-01/ctest.xml` | `b483c95b988dac24d15f6a69c5a2e01f116d62d2b25b7ec71531a2fae1294aaa` |
| `matrix/gcc-tsan-o1/attempt-01/ctest.xml` | `0b169c34f0cdbcf41462294e2bbc004474049a0a1b976543da15f4bcad01255d` |
| `matrix/clang-asan/attempt-01/ctest.xml` | `0b99e5ad5c124e1c396c21d9de073d23ec936380b5da52e2f646a0edc31d7b9a` |
| `matrix/clang-asan-ubsan/attempt-01/ctest.xml` | `0b1eaf235e95e855cf1a4bee6a8927b43f067dff59dc1b16b47f52690fcc6245` |
| `matrix/clang-tsan/attempt-01/ctest.xml` | `3c2d84bf2553a22d1cb0b30333887fdb60b0ac94753ac59324c527230f794b24` |
| `matrix/clang-tsan-o1/attempt-01/ctest.xml` | `a6b59d86bc198ff6f7efeeaa91ee63cdead44d826ace28348ccc6372392bad02` |
| `historical-regressions-interim.tsv` (all 14 lanes) | `30033ca69ab31ca693dea3bb8a714e191b572aa95adc2de72fe330519cc4b448` |
| `link-evidence-interim.log` (all 14 lanes) | `a69391da30cc1bcc52413884d97f928e1c476cc1d7b85a9cd02baf8f8d4889f1` |
| `f1-standalone.log` | `8cd3640a86e4a9961901376abc5f04b95acabc60bbd4e16192b8d721b2251b7d` |

```bash
root=/home/zboll/git/ams-native-qa-012
q="$root/build/qa012"
base=ae39bc941c8f353809f1ad4118b933ab75a53c1e
git -C "$root" worktree add --detach "$q/replay-source" "$base"
systemd-run --user --unit=native-qa-012-replay --property=Type=exec \
  --property=MemoryHigh=8G --property=MemoryMax=12G --property=MemorySwapMax=0 \
  --property=CPUQuota=500% --property=Nice=5 \
  --property="StandardOutput=append:$q/replay.log" \
  --property="StandardError=append:$q/replay.log" \
  /usr/bin/python3 -B -W error "$root/native/scripts/qualify-native-matrix.py" \
  "$q/replay-source" "$q/replay" "$base" --jobs 4 --test-jobs 3
```

Once the matrix artifacts exist, the shutdown gate is reproducible with the
existing launcher and standalone witness (copied into the evidence directory,
with hashes recorded there). Use a new shutdown output path under an existing
parent and the same systemd resource limits:

```bash
bash "$root/native/scripts/qualify-native-shutdown.sh" \
  "$q/source" "$q/language-source" "$q/matrix" "$q/shutdown-replay" \
  "$q/nopidfd" "$q/pidfd-probe.c"
```

The shutdown runner is **not resumable**: it rejects any existing output path,
even an empty directory, without replacing its evidence. Keep interrupted and
completed output untouched. See [QA-012-R1](native-qa-012-r1-runner-evidence-integrity.md).

For the **matrix runner only**, use the same evidence location to resume an
interrupted invocation with the same inputs. Completed lanes are
checksum-verified and not rerun; a command
interrupted while CTest was in progress keeps its partial attempt. If CTest
completed but finishing the seal did not, validate the original CTest evidence
before considering another execution. Use a distinct attempt for any later
diagnostic reproductions; they do not replace first-run results.

ASan/combined runs set `ASAN_OPTIONS=detect_leaks=1:halt_on_error=1`; UBSan
sets `UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1`; TSan sets
`TSAN_OPTIONS=halt_on_error=1`. ASan and TSan use QA-011's process-local
`setarch x86_64 -R`, not a host setting. All sanitizer builds use the merged
`AMS_MEL_TEST_SANITIZER` option; no suppression, exclusions, test timeout or
ownership changes. Only one heavy native lane runs at a time. The separately
bounded policy and pinned documentation services can overlap the matrix.

Monitor without launching anything again:

```bash
tail -F /home/zboll/git/ams-native-qa-012/build/qa012/{matrix,gates,qualification,base-policy,exact-delta,docs-r2,docs-controls}.log
```

The matrix writes `NATIVE-QA-012-MATRIX-COMPLETE` and the follow-on service
records individual commands and raw results. The evidence sealer writes
`NATIVE-QA-012-QUALIFICATION-COMPLETE rc=<status>` to `qualification.log`
after the automated gates. That exit status is separate from the reviewed
disposition in this report. For the final handoff, read the sealed results,
compare refreshed main inputs and separately validate any prospective report
tree. No publish or PR is authorized by a zero exit from the reporting script.

## Future qualification policy

- **Fast mandatory PR checks:** retain existing policy and history-aware
  coverage, warnings-as-errors, native build separation and ordinary native
  contracts. Run the relevant binding and documentation checks when those
  inputs change. A one-language API addition does not require 14 local lanes.
- **Change-specific sanitizer checks:** use ASan with LSan and UBSan on the
  affected fixture plus lifecycle neighbors when storage/lifetime changes;
  run TSan for thread/callback changes, including a same-compiler ordinary
  control. For allocation interposition, require both compiler families.
  Never count an expected failure as a clean report. Preserve original raw
  results; use separate follow-up attempts for diagnosis.
- **Comprehensive campaigns:** periodically run the complete matrix on
  frozen main, and repeat after foundational shared ownership, concurrency,
  shutdown, ABI or sanitizer-runtime changes. For shared shutdown changes,
  independently exercise both tests-disabled paths and the join witnesses.
  Record cost and recurring signatures before proposing any new mandatory
  hosted job.
- **Reuse:** require the same relevant tracked sources, flags, tool/runtime
  and registration identities, route and environment, and hashes of the
  actual artifacts and raw results. Source changes to one test fixture can
  invalidate its executable's executions and coverage checkpoint without
  invalidating unrelated artifacts. Shared facade/provider changes can
  invalidate every run that links or loads that binary. Toolchain/flag
  changes invalidate the affected builds; reporting-only changes can replay
  retained logs. Authored-note changes generally preserve binary evidence
  but do not preserve commit-bound documentation/merge attestations. Review
  semantic scope and compare prospective merge inputs before borrowing any
  result from a previous campaign.
