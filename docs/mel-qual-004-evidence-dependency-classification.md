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

The isolated branch starts from `8f0678cfb14a7254f1e3f3ffa676890af0e569b1`
(merged #406, with MEL-QUAL-003 already integrated). No code or history from
PR #388 or PY-MEL-054 is required by this branch. For the private replay only,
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

The private replay's two arms use fresh worktrees at the same commit and base.
Run `MEL_POLICY_WORKERS=2 make -j1 qualify-local-full` for the full arm and
`MEL_POLICY_WORKERS=2 make -j1 qualify-local` for the selected Python arm. The
task itself selects full and runs `MEL_POLICY_WORKERS=2 make -j1 qualify-local-full`
against real `origin/main`. All runtime builds start from the driver's disposable
checkout; no prior success or build output is reused. The long runs are serialized
and start only after observing that PY-MEL-054 qualification has ended.

Timing is monotonic elapsed time; aggregate peak is cgroup v2 `memory.peak`
for the service and all descendants, including charged cache, not the largest
child's RSS. Each run uses a separate systemd user service (4 GiB memory cap,
no swap) on the same shared Linux workstation (GCC 14.2, Python 3.13.5,
Git 2.47.3, Make 4.4.1). OS caches are not flushed. Only the named local
checks and mock/provider-free test suites are measured; this is not a hosted
runtime estimate or hardware/provider qualification.

The initial task run on `8f0678cf` passed policy, including both MEL shards
and strict historical delta/report checks. It was deliberately stopped during
native build-tree isolation when #407 advanced main to
`405858e91b6a9f1fb12a8689199fc8768355d416` and changed the mock and scope
validation inputs. It is not a passing full campaign. The task is qualified
again on the reconciled tree; the benchmark fixtures remain private.
