# IRMEL-ADA-069 — Selective C2 metadata

```ada
package Metadata renames AMS.MEL.IR.C2.Metadata;
Stream : Metadata.Metadata_Stream :=
  Metadata.Open
    (Channel,
     Selection => [Metadata.BIT_Configuration_Event | Metadata.BIT_Status_Event => True,
                   others => False]);
```

`Metadata_Selection` is indexed by the three base event kinds. Both overloads
default to a queue capacity of 16. Legacy `Open` selects all three families.
Both register in the same order: BIT Configuration, Command Status, BIT Status.
Only selected callbacks are attempted. Both share one attempt per C2 attachment;
an empty selection raises `Provider_Error` without consuming that attempt.
`Enable_Comms_Test_Events`, generic channel communications metadata, Camera
Protection, Calibration Configuration and Calibration Status are not selected
implicitly. On C2, the existing explicit communications opt-in uses the C2
metadata queue; it is not a second generic C2 queue.

## Registration and lifetime

- The lifecycle mutex protects one-shot admission and publishes the private
  queue before synchronous callbacks can arrive. One `CommonRequestClaim`
  covers the registration sequence. Provider calls run without the lifecycle
  mutex. If a provider reenters C2 Close, Close consumes the public C2 handle
  and defers physical cleanup until the claim finishes. Open holds a local
  channel state, does not revisit the public handle, and does not call later
  families or publish an owner if Close won. The temporary provider reference
  is released before deferred teardown. The detach observation reports actual
  deferred cleanup, including provider retention on failed detach.
- The first selected refusal or exception stops registration. Failure publishes
  no owner, leaves the attempt consumed, and stops retained callbacks from
  converting/enqueuing new payloads without assuming unregistration. Legacy
  statuses remain distinct: refusal returns `PROVIDER_FAILED` with the family
  diagnostic; standard exceptions other than `bad_alloc` retain the existing
  `PROVIDER_FAILED` and exception text, unknown exceptions return
  `PROVIDER_EXCEPTION`, and allocation failures return `INTERNAL_ERROR`.
  Operational failure takes precedence over deferred cleanup failure.
- Queue behavior is unchanged: bounded FIFO by successful enqueue, drop incoming
  when full, saturating counters, and independent owned copies. An inactive or
  stopped receiver drains existing events before `STREAM_STOPPED`; failed
  consumption drains before `PROVIDER_FAILED`. Neither polling nor metadata
  Close sends a command, cancels work, or unregisters provider callbacks.

## ABI, baseline and companion

- Refreshed bridge main: `405858e91b6a9f1fb12a8689199fc8768355d416`, tree
  `d9a640cc8e7d1878c63893e642699e658e7c9782`. It includes PR #406
  (IRMEL-ADA-068) and the concurrent HealthStatus mock split from PR #407.
  The latter changes no production compilation inputs. The production ABI
  comparison found 407 → 408 versioned exports, with only
  `ams_mel_ir_c2_metadata_open_v2@@AMS_MEL_0.1` added and none removed.
  Mask bits are explicitly `uint32_t` 1/2/4 in legacy order; zero or an unknown
  bit is invalid before any provider call. No existing layout, signature or
  SONAME (`libams_mel_c.so.0`) changed. All 1,467 existing C declaration/context
  units and 1,389 Rust ABI units are unchanged; Python ctypes and Rust sys
  mirror the raw ABI only.
- Unmodified SDK-free GigE pin `452075e33399ff80089dcd83515b2d09d35363a9`,
  tree `d8a0fd39a1e32fb85dfddce9288dc72f7c01a22f`. The synthetic instance
  advertises and registers all three base families. BIT Configuration publishes
  the fixed software catalogue inline; BIT Status publishes the initially empty
  active/completed/fault collections without executing BIT. Command Status
  installs a slot but publishes only on a command, so the witness checks
  successful registration and no initial event, not an invented status value.
  The three independent Camera Protection and calibration registrations return
  NotSupported. The witness checks each singleton and the combined selection,
  validates copies after clean shutdown, and sends no commands. This is not SDK,
  physical camera, BIT execution, calibration or hardware qualification.
- The three upstream operations already have complete consumer bindings. This
  is source revalidation only, with no semantic credit or qualification-tier
  change. Refreshed main Ada IR: 76/84 complete operations (7 partial, 1 missing),
  114/117 complete representations and 56/56 complete inherited exposures.

## Local qualification

Use a clean committed worktree with `MEL_BASE=origin/main MEL_POLICY_WORKERS=2
make plan-local-qualification`, then `make qualify-local` with the same
environment. The selected profile, strict integrated coverage, history-aware
delta and policy stages are reported by the planner. Run the C2 contract and
related lifecycle/communications tests in separate Release, Clang 19
ASan/UBSan (`detect_leaks=1`) and TSan build trees. The SDK-free standard-factory
Ada example is `ams_mel_ir_gige_c2_metadata_example.adb`; compile it using
`ada/tests/ams_mel_tests.gpr` and pass the companion's Release
`libgige_mel_provider.so.0` as its single argument. No provider downloads are
required for the ordinary build or test suite.

Local logs and exit-status markers are retained outside the worktree under
`/home/zboll/git/ams-irmel-ada-069-qa`. The focused Release C11, ASan/UBSan
(leak detection enabled) and TSan runs each executed 219 CTest cases with no
failures or skipped tests. Python ctypes passed all 101 ABI tests, Rust sys
passed all 75 ABI tests, and the SDK-free GigE witness passed. GNATformat and
the changed-declaration check passed, and GNATdoc rendered the selection and
its parameter documentation. These focused runs preceded the unrelated
HealthStatus mock split; integrated qualification exercises the merged tree.

On the reconciled candidate `4ce2dfe180b796caa263e8f0a4d1e1ad0d48263c`
(tree `c29075407a9d801a32694921f79a1c3cc659e41b`), strict coverage and
the official `MEL_BASE=origin/main make check-mel-api-coverage-delta` passed.
All 56 reported groups were unchanged; there were zero semantic changes and
one new source-only record. The exact-main rerun on the documentation-only
follow-up `8e1bad9c6c07c49b9df955ee3bb1dfa3b673febb` produced byte-identical
delta JSON. The independent refreshed-main Release comparison
confirmed the same single production export addition. The Release C11 and
ASan/UBSan selections each passed 219/219 on the integrated source, including
all seven new C2 cases. The integrated TSan selection ran 219 tests with no
skips: 217 passed, including all seven new cases, and these two failed:

- `ir_c2_detach_result_ticket-fail`
- `comms_metadata_scheduling_scheduling-deferred-detach`

Both reported a finished completion thread that had not been joined at process
exit. The same two tests reproduced both reports on the candidate and on an
independently built Clang 19 TSan checkout of exact main. The shared test
shutdown wrapper accepts a verified retained-provider timeout, but the observed
worker is not necessarily joined when that timeout is reported. None of these
runs is a waiver: the integrated TSan gate remains failed (`tsan-407.log`,
`tsan-407-candidate-repro.log`, `tsan-407-baseline-repro.log`). This task does
not change shutdown or retained-graph semantics to avoid the sanitizer report.
The initial delivery was held while the baseline was reconciled separately.

The full planner-selected `MEL_BASE=origin/main MEL_POLICY_WORKERS=2 make
qualify-local` run on `4ce2dfe1` finished with `LOCAL_FULL_QUALIFIED` and exit
0. It passed the policy suite, Ada documentation and formatting, build-tree
isolation, 1,690/1,690 ordinary native cases, the full Ada suite, 1,523 Python
tests, and the Rust workspace (1,242 passed, 22 ignored), including Rust check,
Clippy and format checks. See `qualification-407.log` and
`qualification-407.complete`. The older pre-#407 campaign exited 2 after
detecting that `origin/main` moved; it is not counted. The planner's success
does not cover or replace the separate failed TSan gate.

Compiled public Ada examples passed 13 run cases across nine programs using
the production facade. The Ada smoke executable passed after building all GPR
project mains. The first two ad hoc smoke runs passed the C2 metadata
suite but did not build all helper mains dispatched by the smoke executable:
the first stopped at a Scheduling helper, the second at an RF helper. Those
are incomplete smoke runs, not full Ada qualification.

Initial compilation found a mock logger
argument type mismatch and a missing Ada operator visibility clause. The first
executed retained-detach test reached expected provider retention but failed the
process teardown check because the new case was not yet declared as an expected
retention scenario. The regression explicitly checks the retained provider
state and is listed with the existing shutdown observation cases. The first
Clang sanitizer compile also rejected a missing final newline in the C test.
The first TSan execution ran 216 cases without diagnostics but did not build
the executable backing three Scheduling communications tests in the selected
inventory. The subsequent sanitizer runs built all selected executables; the
original failures and integrated TSan results are retained separately.

Independent manual technical review is required.

## R1 — Baseline TSan reconciliation

| Qualification item | Disposition |
| --- | --- |
| Selective C2 feature | Passed. All seven selected C2 cases passed under TSan, including selection, failure, competing Open, reentry and reentrant Close with refused deferred detach. Release and ASan/UBSan (with leak detection) passed 219/219 each. |
| Full selected TSan campaign | **217/219 passed; not fully qualified.** No skips. |
| Reproduced baseline findings | Two. No feature-specific failure was identified. |
| Shared worker-retirement correction | Outstanding: [NATIVE-QA-013](tasks/native-qa-013-retained-provider-worker-retirement.md). Not implemented in this branch. |

The selected candidate JUnit result (`tsan-407.xml`) and both focused
reproductions (`tsan-407-candidate-repro.xml`, `tsan-407-baseline-repeat.xml`)
identify the same two CTest names and scenarios. Independent candidate and
clean `405858e91b6a9f1fb12a8689199fc8768355d416` builds both used Ninja,
Clang/Clang++ 19.1.7 Debug, `-fsanitize=thread -fno-omit-frame-pointer
-fno-sanitize-recover=all`, and `TSAN_OPTIONS=halt_on_error=1`. The focused
runs used the same selection, two jobs and `--repeat until-fail:40`. CTest
numbers, addresses, PIDs, paths and build IDs are not test identities.

| Failing test | Matching worker creation path in all three runs | Independently observable retention |
| --- | --- | --- |
| `ir_c2_detach_result_ticket-fail` | `scenario_ticket(REFUSE)` → `ams_mel_ir_c2_send_keepalive` → `submit_return_operation` → `submit_return` / `submit_common<ReturnCompletion>` → `start_completion_worker` → `launch_completion` → `pthread_create` | Deferred Close consumes the owner; the returned detach observation records provider refusal and `CLEANUP_RETAINED`. No base metadata stream is opened by this variant. |
| `comms_metadata_scheduling_scheduling-deferred-detach` | `pending_scheduling` → `ams_mel_ir_channel_submit_comms_test` → `submit_common_comms` / `submit_common<CommsCompletion>` → `start_completion_worker` → `launch_completion` → `pthread_create` | Scheduling Close defers cleanup while the communications request is outstanding, then the mock refuses detach. The orphan branch does not open C2 or call its metadata Open. |

Both failures report a **finished** thread and the wrapper's expected-retention
diagnostic, after the case's assertions. The wrapper accepts the exact
outstanding-loader diagnostic from `ams_mel_shutdown(0)` in a declared
retention case. That call does only a nonblocking reap before returning at
its deadline. A worker that exits after the reap can still be unjoined when
the process exits; completing the request or publishing detach state is not
a join. Both Clang runtimes expose `pthread_tryjoin_np` interception but lack
`pthread_clockjoin_np` interception. The zero-timeout path cannot reach the
timed join, and shutdown also defers timed joining while loader references
remain outstanding. These reports are consistent with actual unjoined workers
at exit, not a successful timed join that went unaccounted for by TSan. The
logs do not record the exact nonblocking reap timing and cannot compare
failure rates. No suppression, modified test, or additional TSan campaign
was needed for this comparison.

### Refreshed integration

R1 incorporated main `c4e905da30393ebb79910b0f2a1e4e401cee531b`
(PR #388). The official planner still selected the full profile for the
feature diff. Native source, CMake, mock, Ada, Rust, and installed Python
source inputs did not change from the preceding qualification. The existing
native, Ada, Rust, ABI and sanitizer results therefore carry forward without
restarting those campaigns. The production export comparison still gives
407 → 408, with the one C2 symbol and no removals or SONAME change.

Strict current-tree coverage and the official exact-main delta passed. All
56 groups are unchanged relative to refreshed main, with one source-only
record and zero semantic changes. Main's Python `BufferFlag` representation
promotion is preserved; it is not part of the C2 feature delta. GNATdoc
changed-declaration annotations passed against refreshed main.

The integrated Python suite passed 1,525/1,525 and package compilation
passed against the unchanged native and mock interfaces. The first ad hoc
run reused a partial test build that lacked the RF missing-symbol fixture;
the normal assertion passed after building `missing_symbol_rf_provider`.
The policy rerun is tracked separately from the completed original campaign.
See `r1-python-complete-fixtures.log`, `r1-delivery-static.log`,
`r1-production-abi.log`, `r1-policy-clean.log` and `r1-policy-clean.exit` in
the external evidence directory for the individual gate outcomes.

R1 delivery is for independent manual review only. The documented baseline
findings are not a clean sanitizer result, a waiver of sanitizer
qualification, or authorization to merge.
