# MEL-QUAL-004 — Evidence dependency classification

Local qualification separates a record's campaign and decision layers from
the paths cited as source evidence. A Python-owned record can cite a C ABI
declaration (`cabi:` in `native/include/ams_mel/abi.h`) or a whole-file vendored
Common/IR/RF MEL header without adding a native decision layer. The regular
file's Git blob and mode must match at both the integrated base and candidate;
an unchanged declaration digest alone is not enough if the file changed.

Use `make -j1 plan-local-qualification` in a clean committed worktree integrated
with fetched `origin/main`. A plan is not qualification. The selector resolves
current checkpoints with the existing source-scope and declaration extractors,
including ctypes dependency maps. A narrow record-bearing candidate must also
pass the existing strict current-tree validator before selection. The selected
execution profile still runs the unchanged strict, historical, integration
delta, and report checks; the preflight does not replace them.

Native changes anywhere in the diff, shared infrastructure, mixed-language
implementations or decision owners, unrecognized dependencies, and invalid
evidence require full local qualification (or fail snapshot verification before
a plan can be made). No ABI, validator, coverage ledger, workflow, hosted gate,
or historical evidence changes here. No coverage task record is needed.

An eligible Python implementation/test diff selects Python; an eligible
evidence-only diff selects evidence qualification. `LOCAL_TARGETED_PASS` is
not `LOCAL_FULL_QUALIFIED`, and neither status satisfies hosted CI or independent
manual technical review.

## Replay and regression controls

The isolated branch started from `8f0678cfb14a7254f1e3f3ffa676890af0e569b1`
(merged #406, with MEL-QUAL-003 already integrated). The original implementation
did not depend on the then-unmerged PR #388 or PY-MEL-054. For the private replay only,
apply the seven-path patch between `02fe3406` and `bd57fb44` on top of the
MEL-QUAL-004 candidate. The copied evidence initially selected full: the two
Python ABI-test checkpoints no longer matched the rebased test bodies. In the
fixture only, re-attest `python/tests/abi_probe_ir.c#main` and
`python/tests/test_abi_ir.py#AbiTests.test_ctypes_declarations_match_compiled_ir_header`
with current digests and their `irmel-ada-068` predecessor. Do not change the
native checkpoints, the decisions, or the original feature branch.

The replay contains 198 source checkpoints: 126 Python, 70 C ABI declarations
and two whole-file upstream headers. The ABI and upstream files are identical
in both Git trees. On replay base `30dedd7066d60d1e9178bf236fcaee30a60ce1fb`
and candidate `9a019e9196f0492d56d78d5472316289c2c5865c` (tree
`9562abcc3438364e94c476dbc3290db193ff7763`), the original selector prints
`PROFILE full` and the corrected selector prints `PROFILE python`. Neither
plan emits a pass token. A separate source-only BandType revalidation fixture
selects `evidence`; stale, missing, duplicate and cross-layer record variants
select `full`. The production branch does not contain any fixture record.
The standalone exact-base delta on the replay reports six Python-only
representation events, no regressions, and no denominator or exclusion change.

`PYTHONDONTWRITEBYTECODE=1 python3 -W error -m unittest discover -s scripts -p
test_mel_local_qualification.py -v` passes all 18 selector and execution
controls, including with a simulated hosted event. The two-worker MEL
discovery plan retains all 152 main cases and adds seven, distributed as
79 and 80 cases. The tests verify that a fresh digest does not excuse a native
mutation, an unchanged scoped digest does not excuse a changed declaration
file, and targeted success cannot emit full qualification.

## Measurement method

The original measurements used `MEL_POLICY_WORKERS=2 make -j1 qualify-local-full`
for the full runs. The matching Python arm uses `MEL_POLICY_WORKERS=2 make -j1
qualify-local` on a fresh replay checkout at the same commit, tree, and base as
the completed full benchmark. The driver builds from a disposable runtime
checkout; no prior build output or qualification status is reused. The two
benchmark arms run serially. The bench base is deliberately pinned in a
separate clone, not by changing the feature worktree's `origin/main`.

Timing is monotonic elapsed time; aggregate peak is cgroup v2 `memory.peak`
for the service and all descendants, including charged cache, not the largest
child's RSS. Each run uses a separate systemd user service (4 GiB memory cap,
no swap) on the same shared Linux workstation (GCC 14.2, Python 3.13.5,
Git 2.47.3, Make 4.4.1). OS caches are not flushed. Only the named local
checks and mock/provider-free test suites are measured; this is not a hosted
runtime estimate or hardware/provider qualification.

The initial task run at `30dedd7066d60d1e9178bf236fcaee30a60ce1fb`, tree
`837a863fb3c8adbb85becb8782acec544d92d9d5`, against `8f0678cf` passed policy,
including both MEL shards and strict historical delta/report checks. It was
deliberately stopped during native build-tree isolation when #407 advanced main to
`405858e91b6a9f1fb12a8689199fc8768355d416` and changed the mock and scope
validation inputs. It is not a passing full campaign. An intermediate rerun at
`b187b7d60324fa97401b8f000c470b8ae52ba6ce`, tree
`a49fb2c0bf1667b32a3188e093d5ed4b76cc440e`, was stopped during policy when the
candidate changed; it also did not pass full qualification.

## R1 integration and delivery qualification

Refreshed `origin/main`: `c4e905da30393ebb79910b0f2a1e4e401cee531b` (the
merge of #388). The normal merge into the task branch produced
`767661e495a6e4c02f5d1dbc274ec90051999420`, tree
`54f1e46f79a22419ec49382a15592195b2ee3e95`, before the note-only delivery
commit. No edits to PR #388, PY-MEL-054, policy validators, hosted merge gates,
or coverage decisions were part of R1. The Python enum validator and exact
C ABI checkpoints from #388 are unchanged from refreshed main.

- The 18 local qualification controls ran with `GITHUB_EVENT_NAME=pull_request`
  and all passed. `scripts/mel_policy.py plan --count 4` discovered each
  exactly once among 173 hosted MEL cases, without running those shards locally.
- All 13 Python enum evidence controls in `test_mel_python_enums.py` and all
  three `test_mel_changes.py -k prioritized` controls passed. Additional
  disposable Git controls confirmed mode-only ABI drift with an unchanged
  blob, shared-validator and mixed-language changes, malformed JSON and
  duplicate keys all escalate to full. The controls also retain stale,
  missing, unsafe or ambiguous evidence, cross-language decision escalation,
  and distinct plan, targeted-pass and full-pass reporting.
- Both selectors planned the same disposable seven-path PY-MEL-054 replay:
  base `c4e905da30393ebb79910b0f2a1e4e401cee531b`, candidate
  `da2638ae13bfd4802c0c358ce931f08be80cf20e`, tree
  `192e07cc30fe62bdd4f6c02aca778831ce604109`. The original selected **full**;
  the corrected selector selected **Python** after strict current validation.
  All three cited native files had identical blob IDs and mode `100644` on
  both sides. Neither plan emitted a qualification pass. This replay reused
  the prior fixture-only checkpoint reconciliation, not the live feature.
  The separate evidence-only replay also selected **evidence** on the refreshed
  base after strict current validation (fixture `459702b835c6b5cbe0638ecf6a8762326321a7ec`).
- Whitespace, final newlines and documentation source integrity passed.
  `MEL_BASE=origin/main make -j1 qualify-mel-api-coverage` passed strict
  current and historical validation, the exact-base delta and report generation
  in one run. The official delta has **0 events across 56 groups**: no regressions,
  promotions, qualification or limitation changes, denominator or exclusion
  changes. All 12 artifacts were generated; none is committed.

### Recovered run evidence

| Run | Exact HEAD / tree / base | Outcome | Wall time | Cgroup peak |
| --- | --- | --- | ---: | ---: |
| Previous task full attempt | `c8f83489c8803623a688399e1e54928ab7f93d72` / `b4991cc27e9498dc93956d1d6aee7fe37171d340` / `405858e91b6a9f1fb12a8689199fc8768355d416` | Exit 2 in Ada smoke; policy and both separate coverage gates passed | 1,747.0 s | 1,685.8 MiB |
| Historical matched replay, full arm | `9a019e9196f0492d56d78d5472316289c2c5865c` / `9562abcc3438364e94c476dbc3290db193ff7763` / `30dedd7066d60d1e9178bf236fcaee30a60ce1fb` | Exit 0, `LOCAL_FULL_QUALIFIED` on this fixture only | 1,002.2 s | 4,096.0 MiB |

The failed task run raised `AMS.MEL.RESOURCE_EXHAUSTED: async request limit
reached` after the Ada CalibrationConfiguration test and before the
CalibrationStatus success marker. No OOM or memory-limit event was logged;
the runtime root cause is not established. The same failure signature is
documented in [MEL-QUAL-003](mel-qual-003-local-profiles.md). Neither the
failure nor the fixture's full pass qualifies the refreshed integration.

The first Python benchmark attempt stopped at its clean-input check because
its checkout contained ignored build output; no measurement came from that
attempt. The clean retry on the pinned snapshot produced all 12 coverage and
delta artifacts byte-for-byte equal to the full arm's artifacts. At delivery
preparation the retry's Python runtime checks were still in progress; artifact
agreement does not imply a runtime pass. The full benchmark reached its 4 GiB
cgroup cap without an OOM, so any memory comparison is cap-limited. The older
MEL-QUAL-003 73.1% saving was measured on a different matched fixture and is
not a new result here.

The user explicitly authorized not repeating full local qualification on the
refreshed task. Neither `make qualify-local-full` nor `make qualify-local` was
run on R1 itself. No full policy, native, Ada, Rust, Python or documentation
campaign was rerun on R1. That includes build-tree isolation, Ada formatting
and smoke, the native matrix, workspace Rust tests/lints and the full Python
suite. The historical benchmark is separate. Mandatory hosted CI and
independent manual ChatGPT technical review remain required before merge.
