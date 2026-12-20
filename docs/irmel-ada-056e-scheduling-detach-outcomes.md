# IRMEL-ADA-056E — Typed Scheduling detach outcomes

`AMS.MEL.IR.Scheduling.Close_With_Result` observes the same teardown as legacy
`Close`. It reuses the [shared detach contract](irmel-ada-056-detach-outcomes.md)
and its Ada `Detach_Result`, `Detach_Attempt`, `Detach_Observation`, `Poll`, and
`Wait`. Qualification is mock-provider only.

## Pinned contract and supported profiles

IR MEL commit `8d9224519f12b44e0b28815755c56a32a28d24a0` (tree
`bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`) declares
`Control::detachChannel(std::shared_ptr<Channel>)` in `Control.h` (blob
`3f0bb20294374e37d88ea636c089d92bfab1d7a8`). The bridge passes the original
attached Channel to the original Control, including after parent-first Session
Close. `Return : uint32_t` in `CommonIR_MEL.h` (blob
`0fc9bd51b6b4b08b58be85b65cd925d7d133f3a3`) defines Success=0, BadPointer=1,
Fail=2, NotSupported=3 and NotImplemented=4. Every bit of a Return is preserved,
including `UINT32_MAX`; a thrown exception has no Return. The enum names do not
prove provider side effects or retry safety.

The pinned `@RequiredIfIRSTTrackTasking` `SchedulingChannel.h` (blob
`f11932ac09f2644aa47b00ed7623bb3b8ca9ddf2`) virtually inherits Channel.
The existing typed attachment requires advertised Scheduling capability, a
Scheduling concrete cast, and Scheduling capability on the returned channel.
The bridge supplies no image listener and both attachment flags remain false.
Attached, Enabled, and failed lifecycle paths use the same Close policy as
before. Failure to validate an attachment still uses the original rollback.

Inherited KeepAlive and CommsTest, four `exec` futures (AbortTask,
IRSTStareTask, IRSTScanTask, IRSTTrackTask), `send(PrioritizedTrackListCmd)`
(`RequestFor<TrackListResponse>`), and admitted Enable and Disable all use the
same Scheduling claim counter. Logical Close blocks new claims; the last
admitted claim may perform cleanup. Metadata delivery never retires a claim.
Outstanding Buffer registration obligations or in-flight Buffer operations
reject Close before changing admission or stopping receivers.

Logical Close stops the six independent Scheduling receivers (ExecuteTaskAck,
TaskExecutingRep, SchedCreatedRep, UpdateTrackListResponse, TaskEvents,
ScanPerformanceReport) and the inherited CommsTest receiver. Already queued
values can drain. Physical cleanup preserves Scheduling's existing ordering:
drain admitted payload reads for SchedCreated, UpdateTrackList, TaskEvents and
ScanPerformance; attempt any outstanding Disable; detach; release the two
provider channel references; drain admitted ExecuteTaskAck, TaskExecuting and
CommsTest work. On refusal/exception, receiver failure and graph retention
remain unchanged. A synchronous refusal leaves an owner for explicit retry;
deferred refusal retains the orphan graph. Scheduling consumes the Close-only
Disable obligation before provider entry, so retry never repeats Disable or
replays its outcome. An earlier standalone Disable failure remains observable
as before. Successful detach consumes the owner even if that attempt's
aggregate cleanup reports failed Disable. The non-raising finalizer still
uses legacy Close.

## Ownership and limits

The snapshot independently describes disposition, attempt, aggregate cleanup
and observed Disable failure. A deferred ticket can report Pending, In_Progress,
a known Return or exception before cleanup finishes, and terminal cleanup.
Loss of provable claim bookkeeping makes cleanup Uncertain, including when
that loss precedes the handoff. A known Return is not erased by later cleanup
uncertainty. Empty or disposed observations report Unavailable. Earlier
snapshots are values and never change as a result of retry or completion.

The ticket owns result data and synchronization only; it owns no provider,
Session, channel, request or receiver. Polling, bounded waiting, disposal and
finalization neither cancel nor retry work. A wait may expire with nonterminal
data. Serialize owner use as before and observer access against observation
Close/finalization. Do not wait from a provider call that itself defers the
work. A never-completing claim can leave a ticket pending. Terminal data can
outlive provider teardown, but does not attest physical effects, provider
unload, callback quiescence or runtime shutdown.

## ABI and coverage

One additive C entry point, `ams_mel_ir_scheduling_close_with_result_v1`, uses
the existing `AMS_MEL_0.1` symbol version, detach record and observation
handle. Ada imports it privately; Python ctypes and Rust sys mirror it
without adding safe Python or Rust operations. The SONAME and existing
record layouts and signatures are unchanged.

The native and Ada `Control::detachChannel` decisions stay partial with
mock-profile qualification. The observed families are StackedImage, C2,
Health, Instrumentation and Scheduling. Track and ordinary Image remain
aggregate-only and are outside this task. No attachment, payload or command
semantics are expanded.

## Original qualification at `dc902961` (historical)

Qualification starts from refreshed `origin/main`
`9b078ec6204786c38ef1fff1444beffc30eec4ae` (tree
`6fd684fde932db83b8021e93b0bc3ccf2cdd4f06`), incorporating both #364 and
[NATIVE-QA-007](native-qa-007-shutdown-thread-accounting.md) #362. The two
coverage decisions advance `irmel-ada-056d`. The CMake source record joins
both live tips, `irmel-ada-056d` and `native-qa-007-r2-retention`, preserving
all 11 affected IDs. The mock-provider source carries forward all 33 IDs
through `irmel-ada-056d`. Other shared units carry their individual
predecessors and affected IDs in the task record.

Unmodified main rejects strict coverage with contradictory fingerprints
for `native/CMakeLists.txt#file`. The candidate joins those fingerprints
and validates strictly, but `MEL_BASE=origin/main make
check-mel-api-coverage-delta` still exits 2: it separately resolves the
previous task records, which exclude the candidate join. No validator or
historical record was modified. In a disposable archive of that exact
main, adding only a source-only CMake join against the baseline bytes
allows strict reconstruction. Comparing that ledger with the strict
candidate ledger gives exactly two limitation edits (native and Ada
`Control::detachChannel`), with zero promotions, regressions, denominator,
exclusion or qualification changes. This diagnostic is not a pass of the
official transition gate. Ada IR remains 76/84 operations complete (7
partial, 1 missing), 114/117 representations complete and 56/56 inherited
exposures complete. Concurrent PR #366 proposes a separately reviewed CMake
lineage repair and coverage tooling changes. It was open when reviewed; this
task does not incorporate unmerged validator changes. If that repair lands
first, the exact-base gate must be run again after integrating the repair.

Matched tests-disabled Release builds verified 393 → 394 versioned exports
with `nm -D --defined-only` and `readelf`. The sole addition is
`ams_mel_ir_scheduling_close_with_result_v1@@AMS_MEL_0.1`. There are no
removals, and the version definitions and `libams_mel_c.so.0` SONAME match.
The compiled C11 layout probe reports size 20, alignment 4 and offsets
0/4/8/12/16, also checked against ctypes and Rust sys. The first combined
ABI log verified symbols and versions but pointed the layout invocation at
the wrong tree; the standalone layout check passed from the sanitizer tree.

### Original test results

- Focused CTest passed 26/26 (24 result scenarios, one seven-receiver case
  carrying all five admitted Scheduling command families, and the shared
  layout/signature probe). It checks exactly-once Detach and Disable,
  retry without replay, both handoff orderings for uncertainty, bounded wait,
  disposal, parent-first close, and observation validity after mock unload.
- `make check` exited 2 in its first full native pass: CTest passed
  1,595/1,599. Four unchanged Instrumentation fixtures (`refusal`,
  `deferred-throw`, `uncertain`, `uncertain-early`) failed the QA-007 wrapper's
  exit fence because deliberate retention was not declared for those
  fixtures on merged main. All four reproduced on unmodified main. The
  new Scheduling tests declare only their own four intentionally retained
  scenarios. Neither the wrapper nor Instrumentation expectations were altered.
- Tests-disabled Release production shutdown passed 25/25 on the host's
  available-pidfd path and 25/25 with QA-007's forced `EINVAL` fallback;
  the latter witness counted 273 failed opens and zero successful opens.
  This is not a test on an older kernel.
- Clang 19 ASan and ASan+UBSan with leak detection, and TSan with available
  pidfds, each passed 26/26 with `ctest --repeat until-fail:3`. First attempts
  failed at compile time on a missing C11 final newline; the correction and
  original logs are preserved. TSan on unmodified main passed five selected
  Scheduling controls with available pidfds. A forced fallback TSan
  comparison passed only 3/4 candidate cases: the seven-receiver test reported
  a finished completion-worker thread leak. The unchanged seven-receiver
  case on main reproduced this class in a bounded repeat. No race was
  reported in these selections. The NATIVE-QA-007 fallback accounting
  finding remains observable; no full sanitizer claim or waiver is made.
- Rust workspace tests (`cargo test --locked --offline --manifest-path
  rust/Cargo.toml --workspace`) passed 1,192, with 19 ignored and no failures.
  Ada/Rust formatting, GNATdoc annotation checking and final-newline checking
  passed.
- The public-only Ada detach example compiled with GPRbuild and passed against
  the production facade and mock. `make test-ada` passed the direct-GPR
  regression and compiled examples separately from `make check`.
  `alr -C ada build` passed. The first
  `alr -C ada/tests run` built successfully but failed in the existing Ada
  smoke suite with `Resource_Exhausted: async request limit reached`, after
  CameraProtect and before Scheduling. In a bounded comparison using that
  smoke executable, baseline facade runs passed 3/3 and candidate runs
  passed 2/3. The observation path is not invoked by this executable. The
  intermittent admission failure remains open; the sample does not prove a
  baseline reproduction or a candidate regression.
- Pinned GNATdoc 26.0.0 generation and manifest verification passed on the
  frozen implementation and ABI-test tree (`25a30191`), before this
  results-only documentation update. The output includes the Scheduling
  declaration. Earlier attempts recorded an enhancer-version mismatch and
  a source/run identity mismatch when the working checkout advanced; the
  successful run used enhancer 0.1.8 and a detached source worktree.
- `make test-policy` passed, including `make check-mel-api-coverage`, its
  103 legacy IR controls, and 93 MEL coverage and policy controls. The
  separate exact-base transition command remains blocked as described above.
- The first full Python run (`python3 -W error -m unittest discover -s
  python/tests -v`) ran 1,511 tests with three failures. The exact private
  Scheduling ABI list was missing the new entry; after correcting it, the
  dedicated ABI module passed 43/43. Two unrelated provider-exit cases
  (CameraProtect `gc-parents` and StackedImage `keepalive-throw`) also failed
  on unmodified main under a bounded comparison. The pair passed 1/12 fresh
  repetitions on main and 2/12 on the candidate; this is not a rate comparison.
  Python `compileall` passed. The full Python suite was not repeated to dilute
  the initial failures.

Task logs, including first attempts, are retained in
`/home/zboll/git/ams-irmel-ada-056e-qa`. No suppression, waived gate, or
real-provider qualification is claimed. Independent manual review is required.

## R1 — refreshed-main integration and qualification

Normal merge `e0c233260c409178b34b01b067c581e0a0d4927d` incorporates
`origin/main` at `8b3074b589ba172794638ef3a449c6fd16b57579` (tree
`31641fc5f40e96a79b2e559115f3e02329c605b0`), with original PR head
`dc902961d94408ee78496fcb71a7337a6d25e23e` as first parent. Both #366
(`dbe14a9608d717b1c8dc273d62c0b61b5334ae08`) and #369 are ancestors.
Git merged without conflicts. The merged retention manifest keeps all four
Instrumentation corrections, all four Scheduling additions, and the original
shutdown and provider-retention assertions. The CTest census preserves all
1,574 main test names and labels and adds only 25 Scheduling cases (24 result
cases and one seven-receiver result case). The reviewed production code, Ada
code, raw Python and Rust declarations and ABI tests are unchanged from the
original PR head. No hosted policy, coverage validator, pinned source inventory,
historical coverage record, or Rust representation decision was changed by R1.

### Evidence and exact deltas

The unmerged `irmel-ada-056e` record uses seven changed or new source units:
`cmake.target.test_ir_scheduling_detach_result`, the
`cmake.test.ir_scheduling_detach_result_${case}` and
`cmake.test.comms_metadata_${case}` registrations,
`mock:namespace.MockControl` and `mock:namespace.MockSchedulingChannel`,
`cabi:ams_mel_ir_scheduling_close_with_result_v1`, and
`ada-decl:ir_scheduling_close_with_result`. `python3 scripts/mel_scopes.py`
generated the fingerprints. No adopted-path shared context changed. Each of
these units has no prior task checkpoint, so its predecessor is `baseline`;
the existing whole-file reviews and their affected IDs remain pinned. The
native and Ada decisions still advance `irmel-ada-056d`. The separate retention
manifest fingerprint reflects the merged fixture list. No new adopted-path
whole-file checkpoint or lineage join was added.

`MEL_BASE=origin/main make check-mel-api-coverage-delta` passed on the merge
commit. It reports exactly two changes: the native and Ada limitation texts
for `Control::detachChannel`. Both remain partial and mock-qualified. There
are no regressions or changes to classifications, qualifications, denominators
or exclusions. Ada IR remains **76/84 complete operations**, 7 partial and
1 missing, **114/117 complete representations**, and **56/56 complete inherited
exposures**. The first R1 invocation was run before the merge commit and was
rejected by the (unchanged) ancestry check. No substitute baseline was used.

Matched tests-disabled GNU Release builds confirm **393 → 394** exports,
counted from refreshed main and the candidate using `nm -D --defined-only`.
The only addition is `ams_mel_ir_scheduling_close_with_result_v1@@AMS_MEL_0.1`.
No signatures or layouts were replaced. `readelf` confirmed the same version
definitions and `libams_mel_c.so.0`; the initial comparison included ELF
section addresses and failed only on their expected shift. The corrected
comparison used the same binaries and compared version definitions instead.
The compiled C11 signature/layout probe gave size 20, alignment 4 and offsets
0/4/8/12/16. Python ctypes, Rust sys and GNAT's `-gnatR3` representation
output agree. The first Ada report comparison used case-sensitive field names;
the corrected comparison matched the compiler's uppercase names without
recompiling.

### R1 test results

- `ctest --test-dir native/build-tests --output-on-failure -R
  'scheduling|ir_instrumentation_detach_result_|ir_detach_result_layout'`
  passed **435/435**. The four previously failing Instrumentation retention
  cases (`refusal`, `deferred-throw`, `uncertain`, `uncertain-early`) all pass
  with the #366 fixture corrections and unchanged assertions. The selection
  covers legacy Close, explicit retry, bounded wait, observation disposal,
  exact unsigned Return, acquisition, and ScanPerformance. The public Ada
  detach-result example compiled with GPRbuild and ran with the production
  facade and the mock, including immediate and deferred Scheduling results.
- Production shutdown passed **25/25** with available pidfds and **25/25**
  with forced `EINVAL` fallback. The QA-007 witness recorded 273 successful
  opens in the first run and 273 failed, zero successful opens in the second.
- Clang 19 ASan (leak detection enabled), ASan+UBSan, and TSan each passed
  **30/30** focused tests: Scheduling result scenarios, the seven-receiver
  result case, the layout probe, and the four corrected Instrumentation cases.
  The TSan fallback selection passed all four cases with up to three attempts
  per case (`--repeat until-fail:3`, no retries after failure). The historical
  finished-worker leak on both baseline and original candidate remains a
  documented limitation, not a clean repository-wide sanitizer claim.
- Rust workspace tests (`cargo test --locked --offline --manifest-path
  rust/Cargo.toml --workspace`) passed **1,192**, with 19 ignored. Rustfmt
  and workspace/all-target Clippy with `-D warnings` also passed.
- `make check` passed: build-tree isolation, **1,599/1,599** native tests,
  Ada formatting, 103 pinned IR coverage controls, the direct-GPR Ada smoke
  suite and compiled examples, plus final-newline and whitespace checks.
- `make test-policy` passed, including `make check-mel-api-coverage`,
  103 pinned IR controls, 116 MEL controls, and the remaining policy and
  documentation controls. These tests were not repeated in a separate
  coverage campaign.
- The first R1 Python suite ran 1,511 tests with six loader errors reported
  as failures: four `file too short` and two `invalid ELF header` while
  `make check` relinked the test facade. The two earlier provider-exit cases
  and the ABI tests passed in that run. Both affected Scheduling update-list
  test methods (six scenarios) passed the targeted recheck against a private
  copy of the native artifacts. One full isolated run (`python3 -W error -m
  unittest discover -s python/tests -v`) then passed **1,511/1,511** on the
  same private artifacts. Neither earlier provider-exit failure recurred in
  R1; the earlier findings remain recorded. Python `compileall` passed.
- `make format-ada`, `make check-ada-format`, `make check-ada-docs-changed`,
  source integrity, final newlines, and `git diff --check origin/main` passed.
  The pinned `docs/tools/docs_ci.py build` passed generation and manifest
  verification at `e0c23326`, including the public Scheduling declaration.
  That local documentation artifact is bound to the merge commit, not the
  later results-only note; hosted documentation qualification is unchanged.
- In a separate worktree at the merge commit, `alr -n -C ada build` and
  `alr -n -C ada/tests run` both passed on their first R1 attempt. The
  original admission failure did not recur; the single passing run does not
  explain it or establish that it cannot recur.

The prior logs were kept in place. R1 logs and first-attempt exit codes are
under `/home/zboll/git/ams-irmel-ada-056e-r1-qa`. Prior evidence is used for
historical failure attribution and the unchanged reviewed implementation,
not as a substitute for the refreshed-main gates. The QA-007 `nopidfd` and
pidfd witness utilities were reused unchanged to exercise the same fallback
configuration; the facade and fixtures were built from the integrated source.
