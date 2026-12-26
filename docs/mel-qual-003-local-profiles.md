# MEL-QUAL-003 — Dependency-aware local qualification (proposal)

**Decision requested:** independent manual technical review before any change
to the default developer workflow. This is an opt-in local tool, not a new
merge gate. It grants no coverage credit or provider qualification.

## Developer workflow

Fetch main, reconcile it into the candidate, commit the candidate, and use a
fresh, dedicated full-history worktree. From the new worktree root:

```sh
make -j1 plan-local-qualification
make -j1 qualify-local MEL_POLICY_WORKERS=2
```

Use `make -j1 qualify-local-full MEL_POLICY_WORKERS=2` to force full local
qualification. Omitting the worker setting retains the existing sequential
default. The two-worker option affects only the full MEL policy regressions;
it does not parallelize Make or change the Python test suite. `MEL_BASE`
defaults to the fetched `origin/main`; a different integrated commit can be
used for a **full** historical diagnostic, not to shrink the targeted diff.
Do not use Make dry-run, touch, ignore-error, or skip options for evidence.

`PLAN_ONLY` is not an execution result. Both execution modes print the exact
base/head/tree, classified paths, required command list, and each command's
start/result. The terminal outcome is one of:

- `LOCAL_TARGETED_PASS` — only the named targeted profile passed.
- `LOCAL_FULL_QUALIFIED` — the complete local campaign below passed.
- `QUALIFICATION_FAILED` — no local pass; retain the failing command and log.

Both local pass modes also report `HOSTED_CI_PENDING`. This means that the
caller must consult and satisfy the independent hosted checks on the exact PR
revision; the tool does not query GitHub, infer an approval, or set a check
conclusion. An interrupted process without a terminal success is not a pass.

The source worktree retains the 12 delta and coverage report files under
`build/`. Keep logs outside it. A second run requires a fresh worktree (or
removing the prior outputs from the dedicated worktree); a partial run can
leave outputs which are not evidence of success. Native/mock, Ada and Rust
builds run in a disposable checkout of the same commit, without reusing a
previous local success or copying artifacts from another source tree. Save
stdout/stderr with the commit identity and terminal status in delivery notes.
For uncommitted iteration, use existing focused targets such as `make
test-python` in the development checkout and label them diagnostic runs.

## Profile and dependency rules

Every profile checks Git diff whitespace and performs strict current coverage
validation, a history-aware delta against the pinned base, and verification
of the generated reports. Existing prerequisite targets supply the checks;
no validator, report, test selection inside an existing suite, historical
input, or hosted workflow is changed.

| Profile | Additional mandatory local work |
| --- | --- |
| Documentation | Final newlines, source/deployment-boundary integrity, and all `test-docs-ci` controls. Only narrowly recognized prose and existing Python guide pages qualify; arbitrary paths under `docs/` do not. |
| Coverage evidence | `qualify-policy`, with the full existing IR/MEL, historical, documentation and remaining policy controls. Append-only records and existing task-note edits without language changes need no native or language runtime build. |
| Python | Documentation-profile checks plus `test-python`: rebuild the native test facade and mock providers, execute the native CTest inventory and all Python tests (including compiled C ABI probes), then compile the Python package. Python reference, publication, and example policy controls remain in `test-docs-ci`. |
| Ada | Documentation-profile checks, `check-ada-format`, `test-ada` against production and mock/test-native prerequisites, and the Ada annotation check for changed `ada/src/*.ads`, pinned to the same base. Run `make format-ada` before committing changed Ada sources. |
| Rust | Documentation-profile checks, production native build and `test-rust` (includes `test-native`), workspace `cargo check`, Clippy with warnings denied, and formatting check. |
| Shared validation infrastructure | Full local: consolidated `qualify-policy`, the profile regression controls, build-tree isolation, Ada/Python/Rust qualification, including their formatting, lint, compile and ABI checks as applicable. |
| Native implementation or shared ABI | Same full local campaign, including downstream tests against fresh native artifacts. Native mocks, vendored headers and build rules count as native inputs. |

A single known language absorbs accompanying documentation and append-only
coverage records for that language, rather than escalating just because there
are multiple kinds of file. Record classification considers decision layers
and the roots of cited source checkpoints as well as the record's directory;
unrecognized or cross-language dependencies escalate. A local Python/Rust C
ABI *probe* is distinct from a shared ABI change under `native/`. Recognized
task notes modified in place count as evidence rather than plain prose.

Shared validator/tools/fixtures, CI and Makefile changes, multiple language
implementations, changes to previous evidence records, library or build
manifests, unrecognized paths, and ambiguous modes, source deletions or moves
select full. An empty change set also selects full. The classifier examines
the complete base-to-HEAD changes (moves are delete plus add); it never simply
trusts an author's requested language. A divergent, shallow, dirty,
unverifiable or actively changing checkout cannot report a targeted pass.
`origin/main` means the locally fetched ref; this tool does not contact the
network to establish freshness. The review must still assess dependency and
semantic fidelity; path classification is not a compiler call graph.

Full local qualification is not CI parity. The Bootstrap aggregate `policy`
and its exact attempt inventory, strict current/delta/report, IR, MEL and
control jobs; GCC/Clang Debug/Release native matrix and build-tree isolation;
Ada, Rust and Python jobs; and the separate **Ada, Rust and Python API
Documentation** build remain required as before. Main-only deploy/live checks,
and existing non-deploying docs workflows on their push/manual/scheduled
triggers, are unchanged. No branch settings were altered. This pilot does not
replace pinned documentation builds, real provider, sanitizer, architecture
matrix or hardware campaigns. A fresh native build may dominate the targeted
latency; the tool does not add cache attestations or change concurrency limits.
Use a trusted checkout, toolchain and execution environment. The snapshot
verification checks actual file bytes and pins both checkouts; it is not a
sandbox against an altered Makefile, compiler, environment or active writes
to Git metadata.

The targeted language profiles defer execution of the standalone IR and MEL
policy regression suites to hosted CI (the existing Ada test target separately
runs its IR audit). Evidence-only and full local runs still exercise those
controls. The change is in *where* those suites must run, not in their test
inventory, inputs, rejection rules or merge authority.

## Benchmark method

Fetched `origin/main` was `e77a6912f484b4d87d4100c2b557d112f7c0a717`
(MEL-CI-003, #397), with `23c9de14d04c8d8dc27cf49da42ffb6b14b2e228`
(MEL-QUAL-002, #398) verified as an ancestor. The clean-main baseline uses
`MEL_POLICY_WORKERS=2 make -j1 qualify-policy`, then one serial Make call for
build-tree isolation, Ada format and tests, Python tests and Rust tests,
followed by Rust check, Clippy and format checks. The paired full trials use
the explicit full entry point, not the obsolete sequential policy baseline.

The timing pairs use the exact changes from the first-parent diffs of #365
(`9b078ec6`) and #376 (`8901d8ae`). In private repositories, reverse each
change against refreshed main plus the driver, commit a counterfactual base,
and reapply the unmodified diff. The base-to-candidate raw status, modes and
blob IDs match the originals exactly; both candidates have the same tree
as the measured driver revision `88235918`. Both arms of a pair check the
same base and candidate, with the current validators, fixture inventory,
native code and two-worker execution. These are performance fixtures, not
rewritten project history and not new coverage decisions. The direct #365
historical replay failed as expected on the old CMake lineage conflict;
see [the exact-base repair](mel-coverage-003-cmake-lineage-repair.md). That
failure is **not** a performance sample. The original #357 diff (`63ea7b2c`)
was used as a selector-only negative control: `native/tests/mock_provider.cpp`
selects full, and planning prints no local success status.

| PR | Counterfactual base | Replay candidate |
| --- | --- | --- |
| #365 | `b8752b8608c7d0abd47aedf3cb7ed780bddc8265` | `de9c1bb3d0a97b2182603c5cfb638a5237a17ce6` |
| #376 | `cee76cf64562fbc91ee9378333d2d1130514ea91` | `6dfc6e2711607121cf4df2cd5a5bdfd434f20cfb` |

The later runner hardening (runtime raw-source verification, handling for
executable Python examples, shared publication tests and hidden gitlink
removals) was validated by the focused regression suite. It does not change
the selected profiles or the constituent qualification commands for these
fixtures. The timing figures are for the explicitly pinned benchmark driver,
not for later documentation or hardening commits.

Wall clock is monotonic elapsed time. CPU seconds are cgroup `cpu.stat`
usage time for all descendants. Aggregate peak is cgroup v2 `memory.peak`,
including charged page cache and kernel memory, not per-process peak RSS.
Trials use separate systemd user services (4 GiB maximum, no swap), clean
checkouts, GCC 14.2, Python 3.13.5, Git 2.47.3, Make 4.4.1 and Linux 6.12
on a 32-logical-CPU Ryzen 9 7945HX workstation. Runs overlap and the host is
shared; caches were not flushed. Treat the wall-time comparison as observed
developer latency, not as a reproducible speed guarantee or hosted estimate.

### Measured outcomes

| Fixture / local campaign | Elapsed (s) | CPU (s) | Aggregate peak (MiB) | Outcome |
| --- | ---: | ---: | ---: | --- |
| Refreshed `origin/main`, existing optimized full-local commands | 2,229.6 | 3,231.7 | 3,479.4 | All commands passed |
| #365, exact historical tree, targeted | 16.0 | 15.7 | 78.7 | Failed strict coverage: known CMake lineage conflict; no runtime tests |
| #376, historical tree with both prerequisite tools, targeted | 648.3 | 746.7 | 1,441.5 | `LOCAL_TARGETED_PASS` |
| #365, refreshed-main replay, targeted | 652.9 | 756.0 | 1,461.6 | `QUALIFICATION_FAILED`: 1 Python runtime failure |
| #376, refreshed-main replay, targeted | 656.4 | 758.8 | 1,434.8 | `QUALIFICATION_FAILED`: 2 Python runtime failures |
| #365, refreshed-main replay, clean targeted repeat | 594.0 | 726.2 | 1,510.0 | `LOCAL_TARGETED_PASS` |
| #365, refreshed-main replay, full local | 2,206.5 | 3,204.9 | 3,419.2 | `LOCAL_FULL_QUALIFIED` |
| #376, refreshed-main replay, clean targeted repeat | 591.3 | 723.9 | 1,455.9 | `LOCAL_TARGETED_PASS` |
| #376, refreshed-main replay, full local | 1,748.5 | 2,680.5 | 1,702.3 | `QUALIFICATION_FAILED` in Ada; no Python or Rust runtime pass |
| Proposal driver (`88235918`), full local | 1,741.2 | 2,713.1 | 1,673.8 | `QUALIFICATION_FAILED` in Ada; no Python or Rust runtime pass |

The historical #376 pass ran 152 documentation controls, 1,653 native
CTest cases, 1,517 Python cases including the Common ABI probes, and package
compilation. The refreshed-main targeted trials each ran the same 152
documentation controls, 1,683 passing native CTest cases and 1,520 Python
cases. Both executed the UCI_ID and ForeignKey tests, the compiled Common ABI
comparison and the usual strict coverage, exact-base delta and report checks.
Neither failed arm reached package compilation or emitted a local pass.
Clean repeats of both fixtures passed all 152 documentation, 1,683 native
and 1,520 Python tests and package compilation with the same 12 coverage
artifacts and no test exclusions, warnings promoted to errors as in the
original targets, and no cgroup OOM events.
The passing targeted repeats and clean-main full run had identical Python
and native CTest case IDs, compared from the verbose logs. The extra native
executions under build-tree isolation are tracked separately.

Both refreshed-main trials hit `test_stacked_keepalive_throw` (the mock
reported that it could not append a lifetime event). The #376 fixture also
hit `test_mono8_versioned_and_legacy_keep_one_fifo` (unexpected protocol
inconsistency instead of timeout). The two arms ran the **same candidate
tree**; these failures are in unchanged tests, not evidence of a profile
specific semantic difference. Both cases passed in isolation on the exact
main tree against the freshly compiled main test facade; that diagnostic is
not a replacement for either complete suite. Failures stay in the inventory;
no test or mock was patched, skipped or reclassified. Do not calculate
pass-to-pass savings using a failed or interrupted run.

The optimized clean-main baseline passed the entire local sequence. Its
consolidated two-worker **policy stage** took 1,062.0 s and passed 614 tests:
103 IR, 140 MEL (two shards of 70), and 371 remaining controls. The next step
passed build-tree isolation (including 25 production-shutdown scenarios),
Ada formatting and mock tests, another 103 IR audit cases in `test-ada`,
1,683 native CTest cases plus the repeated native executions in the isolation
control, and 1,520 Python tests and package compilation. The Rust workspace
reported 1,226 passes (including doctests), zero failures and 22 pre-existing
ignored cases; workspace check, Clippy and formatting also passed. No cgroup
OOM or memory-limit events occurred. These are local checks, not CI results.

Relative to that **refreshed-main** baseline, the successful Python repeats
were 73.4–73.5% shorter in wall time (about 27 minutes), used 77.5–77.6% less
CPU time and had 56.6–58.2% lower aggregate peak memory. This is a comparison
against the optimized main baseline, not a claim that the different profiles
execute the same total test inventory. In the passing **same-fixture #365
pair**, targeted was 73.1% shorter, used 77.3% less CPU and had 55.8% lower
aggregate peak memory. Full passed all the policy and mock consumer suites,
build-tree isolation, and the Rust checks; it also ran the nine profile
controls in the pinned benchmark driver. There is no successful same-fixture
full denominator for #376. The #376 full replay and the proposal's
full campaign passed policy, build-tree isolation and Ada format, but stopped
in the existing Ada suite with `AMS.MEL.RESOURCE_EXHAUSTED: async request
limit reached`. Main's same Ada suite passed. There was no memory-limit or
OOM event, and no diagnosis of that runtime failure is claimed here. These
attempts are not valid full passes or savings denominators.

Both refreshed-main historical replay full arms passed the consolidated
policy stage. Their 12 coverage artifacts match the
corresponding targeted arm byte for byte. Clean main and the proposal's
coverage-only runs also match byte for byte, with no delta events. This
confirms the coverage work retained in the Python profile; it does not grant
a passing Python runtime result for the failed trials.

The original profile regression controls passed before integration into
ordinary policy discovery (see R1 below). Final-newline, source integrity and
Git diff whitespace checks pass. Strict validation and exact-base delta pass
through `MEL_BASE=origin/main make -j1 qualify-mel-api-coverage`; the standalone
`MEL_BASE=origin/main make -j1 check-mel-api-coverage-delta` also passes with
zero events. Both coverage paths use real inputs. No coverage record is
needed: this task changes no classified operation, value or evidence source.

Raw benchmark logs, metrics and reproduction scripts are retained in the
local review archive `/tmp/mel-qual-003/observed-benchmarks.tar.gz`. No
generated reports or benchmark outputs are committed.

## R1 — Include profile controls in ordinary policy

The original 11 controls were outside the `test_mel_*.py` inventory and ran
only as a separate local full-profile step. They now live in
`scripts/test_mel_local_qualification.py`, under existing MEL unittest
discovery. Full local selects `qualify-policy` once; there is no separate
invocation. No workflow, job dependency, historical negative control or
shard-validation rule changes. The default four-shard plan contains
37/38/39/37 cases (2/3/3/3 profile controls); the two-worker plan contains
75/76 cases (6/5 controls). Each of the original 140 MEL IDs is retained
and each of the 11 profile IDs is assigned once. The same inventory was
verified for sequential discovery and for the optional six- and eight-shard
plans. The full policy inventory grows from 614 to 625 tests; the other
policy jobs and coverage inputs do not change.

The existing failure control now checks a missing output, missing executable,
nonzero exit, terminated child and interrupt, and verifies that each fixture
actually reaches the injected failure. It isolates local event variables so
that a hosted `GITHUB_EVENT_NAME` cannot make the negative control pass before
it exercises the intended check. All 11 also passed under a simulated hosted
event. No success token is rendered on any of those failures. Targeted
Python checks, historic benchmark fixtures and all coverage evidence are
unchanged; none of the original timings were recomputed.

### Ada failure investigation

Reused the exact-main smoke executable and the two facade/mock directories
from its successful full-local baseline. Main was still
`e77a6912f484b4d87d4100c2b557d112f7c0a717`, tree
`8d39f307bd1a457be4fecc71dbb27c393e3e307a`, and an ancestor of the correction.
Six sequential smoke runs under a detached systemd user service (4 GiB,
no swap, no competing qualification campaign) produced exits
`0, 0, 0, 0, 0, 1`. The failure had the same Ada exception and last successful
subsuite as the two prior failed campaigns, with no memory-limit or OOM event.
An additional diagnostic invocation under GDB also failed with that message.
This is intermittent on exact main, not specific to the profile runner or
dependent on overlapping qualification campaigns to reproduce.

The source shows a possible scheduling window in the Calibration Configuration
hold test: it uses one admission slot and submits a new request immediately
after waiting for and closing the earlier public request. The native worker
publishes result readiness before its captured input is destroyed, and the
permit is returned during input destruction, not by the public `Wait` or
`Close`. The runtime suite and production permit semantics are unchanged;
no retry, conditional skip, assertion change or configuration override was
introduced. A clean pass does not establish that this intermittent failure
has been fixed. The original failed logs and terminal results remain in the
MEL-QUAL-003 review archive.

### Refreshed-base validation

While R1 was running, #400 advanced `origin/main` to
`c986cc451e463c9966e35f33b0f8ff2a801f87f6` (tree
`93826fc2f2c3a46d78fafb92e998b93ebc3fcf94`). The original-base attempt was
interrupted on purpose and is not a pass. R1 merged the new base normally
and preserved its witness and evidence verbatim. The reconciled qualification
input is `d53f85bdc419a2fc5a28ad6822e8e9543be92451` (tree
`a09edb1f33953f146f7f5028c4991fce94175366`).

- `make -j1 check-mel-api-coverage MEL_POLICY_WORKERS=1` passed: 103 IR and
  151 MEL cases; the execution log matched the single-shard plan exactly,
  with all 11 profile tests present once. All 13 original shard/aggregate
  controls passed separately, including duplicate, missing and failure cases.
- The consolidated policy stage of `MEL_POLICY_WORKERS=2 make -j1
  qualify-local-full` passed all 625 controls. Saved worker reports are bound
  to the qualified commit and contain 75/76 successful tests, none skipped;
  the aggregate CLI independently verified all 151 IDs. Their combined
  inventory is exactly the sequential inventory, including the same 11
  profile controls. No second explicit profile-test invocation ran.
- With `MEL_BASE` pinned to refreshed main, standalone
  `make -j1 check-mel-api-coverage-delta` and consolidated
  `make -j1 qualify-mel-api-coverage` passed. All 12 artifacts match the
  independent refreshed-main run byte for byte. There are zero delta events
  across 56 groups; the ledger, aggregates and summary also match the
  original main baseline. No status, denominator or exclusion changed.
- Plan-only replays still select Python for #365/#376 and full for the #357
  native mock change; the reconciled proposal selects full. No plan emits a
  success token. The Python runtime and report commands are unchanged, so the
  successful MEL-QUAL-003 benchmark results above are preserved, not repeated.
- Long campaigns used detached systemd user services, with the sequential
  and full campaigns serialized. Raw evidence is under `/tmp/mel-qual-003-r1`.

The full two-worker command completed with exit **0** and
`LOCAL_FULL_QUALIFIED` on the reconciled qualification input above. It passed
build-tree isolation, all 25 production shutdown scenarios, Ada formatting
and the complete mock Ada suite (including the earlier failing area), all
1,683 native cases, all 1,520 Python tests and package compilation, and the
Rust suite (1,226 passed, 22 pre-existing ignored), workspace check, Clippy,
and formatting. The full worktree and the independent sequential/report run
produced identical coverage and delta outputs. The memory cgroup hit its
4 GiB limit and reclaimed memory without OOM or a kill; no gate was skipped
or retried by the runner. This qualification is not a new performance trial.
Only this task note changed after that qualified commit; the base, executable
inputs, test inventory and invoked checks are unchanged on the delivery commit.

The completed logs, actual shard reports, test ID lists, report hashes and
terminal status are retained in `/tmp/mel-qual-003-r1/review-evidence.tar.gz`.
The older failed campaigns and timings remain in the original archive. Hosted
qualification and independent manual re-review still apply to the delivery
HEAD; local success does not satisfy them.

## Recommended adoption

Keep the default gates unchanged until independent review of the classification
boundaries and measurements. Use the targeted Python profile for a committed
edit/test/qualification cycle when the printed diff is confined to the
Python dependency set. Request full qualification on mixed or uncertain work
and for changes to this policy itself. As the next Python work, batch related
representation audits with a shared validation profile, preserving separate
inventory evidence and assertions for each representation; do not start
another qualification infrastructure task as part of that batch.
