# MEL-CI-003 — Parallel coverage policy qualification

## Design and scope

Bootstrap still qualifies the integration checkout. `policy-current` runs the
final-newline and dependency/deployment guards, strict MEL validation, the exact
integration delta with the original event and SHA inputs, report generation,
the tracked-tree diff check, and stages the coverage reports. `policy-ir`
runs the unchanged IR audit and unittest suite. `policy-controls` runs the other
existing policy and documentation-source controls plus scheduler regressions.
`policy-mel` runs the MEL regressions on separate hosted runners. No coverage
records, source evidence, historical fixtures, production code, native jobs or
documentation publishing workflows change.

The shard runner discovers every `scripts/test_mel_*.py` leaf with unittest.
It assigns the heaviest test first, breaking ties by canonical ID, to the shard
with the least assigned weight, then fewest tests, then lowest index. An unseen
test gets the median known weight floored at one second. Tests execute in
discovery order within a shard to keep class/module fixture lifetimes intact.
The initial `scripts/mel_policy_weights.json` maps all 132 canonical IDs to
estimates from the timestamped PR #393 policy log. Gaps between completion lines
include fixture setup and intervening output; these are scheduling weights, not
precise test-body measurements. The JSON shard reports provide actual per-test
wall time; shard-level wall time also includes class/module fixtures.

The sole aggregate check is `policy`. It runs even if a dependency does not
succeed, requires an exact dependency set and successful job results, downloads
reports from the current run attempt, rediscovers the tests, then checks the
full per-index assignment and ordered execution inventory. Only then does it
publish the original `mel-coverage-<SHA>` artifact and coverage job summary.
Missing, duplicate,
foreign, stale, failed and skipped results cannot stand in for executed tests.
Rerun **all jobs**, not just failed jobs, to produce a fresh, complete report
set for the new attempt. Unittest still owns execution, fixture errors,
subtests and expected-failure semantics; a skip does not count as qualification.
No workflows use elevated permissions or persisted checkout credentials for
these jobs. No settings or branch-protection changes are needed.

## Local use

Run from the repository root with full Git history:

```sh
make test-policy                         # complete local suite, sequential by default
make test-policy MEL_POLICY_WORKERS=2    # same suite; two MEL workers, clean checkout only
make check-mel-api-coverage-current      # strict evidence check, no regressions
MEL_BASE=origin/main make check-mel-api-coverage-delta
PYTHONPATH=scripts python3 -W error -m unittest -v \
  test_mel_composable_sources.HistoricalReplay.test_cmake_362_364
python3 -W error scripts/mel_policy.py plan --count 4
python3 -W error scripts/mel_policy.py run --count 4 --index 0 \
  --output build/policy/shard-0.json
```

Indexes are zero-based; the output file must not exist. Do not start concurrent
direct `run` commands in the same checkout. The optional two-worker Make mode
requires a clean, full committed checkout. It rejects staged or unstaged changes,
non-ignored untracked files, and index flags that can hide changes (`skip-worktree`
or `assume-unchanged`). Commit or stash your changes (including untracked inputs),
or use sequential `make test-policy` to qualify the live checkout. Put qualification
inputs in Git; ignored build products and local state are not copied to workers.
Each worker checks out the same pinned commit in a separate temporary clone with
its own Git index, writable object store and `TMPDIR`, borrowing immutable Git
objects. Do not change the checkout or prune Git objects during a run. Hosted
runners each get a separate full-history checkout and private temporary directory.
Some historical tests `merge-tree --write-tree`
in their checkout; others create disposable repos, alternate indexes, or exported
historical trees. Class fixtures and patches of evidence readers are process-local.

## Performance qualification

PR #393's [policy job](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/51505033493/job/159172583936)
took 904 seconds from job start to completion. The MEL suite ran 132 tests in
772.080 seconds; the IR suite ran 103 in 46.337 seconds. Approximate test gaps
include 144 seconds in `SafeClaims.test_safe_claim_in_production_validator`,
95 seconds in `HistoricalReplay.test_mock_provider_357_358`, and 73–74 seconds
each for two independent CMake replays. The Python test is the floor for pure
sharding; a separate optimization could profile its repeated strict validations,
but this change does not reduce their number or alter their assertions.

The initial scheduling estimates for four, six, and eight shards are 193, 144,
and 144 seconds respectively before overhead. They are not speedup claims:
class setup can repeat across shards, and runner provisioning and queueing are
outside these estimates. The optional hosted `workflow_dispatch` shard count
is for qualification; it does not skip tests.

### Refreshed-main local baseline

Base: `02c16dac43bfe7ab6425630279bd5d2a41513f06`. Unmodified `make test-policy`
in a full-history clone passed in 850.0 seconds: 849.1 CPU seconds (99.9% of
one core on average) and 206.8 MiB peak sampled process-tree RSS. Host Python
was 3.13.5, Git 2.47.3, and Linux 6.12. RSS is the sum over the observed tree
at 100 ms intervals, not unique physical pages or total runner utilization.
The regular unittest commands were unchanged; a local `TextTestResult` hook
recorded start/stop times and canonical IDs, with Git Trace2 recording nested
Git activity. Per-test measurements exclude class setup/teardown; total
suite time includes it. The baseline logs and raw samples are local profiling
outputs, not checked-in coverage reports.

| Suite (canonical module prefix) | Tests | Sequential elapsed (s) |
| --- | ---: | ---: |
| `test_ir_api_coverage` | 103 | 60.506 |
| `test_mel_*.py` | 132 | 746.287 |
| `test_doc_source_integrity` | 18 | 0.162 |
| `pol002_source_tests` | 18 | 9.089 |
| `test_qualify_history` | 28 | 1.095 |
| `pol002_epoch_tests` | 65 | 6.668 |
| `test_bootstrap_ci_policy` | 76 | 7.478 |
| `test_documentation_qualification_workflows` | 15 | 0.209 |
| `test_docs_ci` | 27 | 0.686 |
| `test_rustdoc_publication` | 17 | 0.560 |
| `test_python_api_reference` | 32 | 3.101 |
| `test_python_publication` | 10 | 0.030 |
| `test_qualify_python_reference` | 16 | 0.033 |
| `test_rustdoc_001_foundation` | 9 | 0.026 |
| `test_static_subtype_audit` | 13 | 0.119 |
| `test_doc_coverage` | 13 | 0.018 |

There are 592 baseline tests (including 357 outside MEL/IR); unittest runs
invoked by negative-control fixtures do not add to that top-level inventory.
`make test-policy-controls` adds 11 regressions, with the original 357 retained.
The canonical MEL IDs are the keys of `scripts/mel_policy_weights.json`;
`plan --count 1` lists the current canonical inventory in discovery order.
The hosted shard artifacts contain every executed MEL ID and duration.

| Independent test (canonical ID) | Body (s) | Top-level Git elapsed (s) |
| --- | ---: | ---: |
| `test_mel_python_declarations.SafeClaims.test_safe_claim_in_production_validator` | 134.09 | 0.00 |
| `test_mel_composable_sources.HistoricalReplay.test_mock_provider_357_358` | 92.24 | 1.04 |
| `test_mel_composable_sources.HistoricalReplay.test_independent_cmake_successors_of_repaired_main` | 77.44 | 0.76 |
| `test_mel_composable_sources.HistoricalReplay.test_cmake_362_364` | 68.91 | 1.14 |
| `test_mel_rust_enum_spans.RustEnumSpanReconstruction.test_reconstruction_and_independent_scoped_evidence` | 47.90 | 0.86 |
| `test_mel_ada_ir_rollup.Policy.test_parallel_records_and_same_cell_successor` | 31.05 | 0.00 |
| `test_mel_reconciliation.ExactBase.test_exact_delta_runs_full_strict_validation_of_repaired_snapshot` | 28.53 | 1.03 |
| `test_mel_changes.Records.test_real_git_every_order` | 26.64 | 3.54 |

The mock replay made 238 top-level Git calls; the two CMake replays made 251
and 298. The summed Git times exclude Python validation and reconstruction,
tar extraction, and Git-independent setup. The replay cost is predominantly
validation/reconstruction, not the `merge-tree` calls themselves.

### Correctness validation

- Sequential discovery, direct shard assignments at 2/4/6/8 and collected
  shard inventories are checked by canonical ID, not just test count. Existing
  MEL, IR and remaining policy test bodies are unchanged. The bootstrap
  workflow assertions now require the specific aggregate dependencies instead
  of forbidding every `needs`, and still forbid conditional qualification.
- `make test-policy` and `make test-policy MEL_POLICY_WORKERS=2` passed:
  IR 103, MEL 132 (66 + 66 in the parallel run), strict current-tree
  validation and all 368 remaining controls. The new
  controls cover a real historical CMake replay with a missing Git input,
  warnings, skips, class setup failure, missing/duplicate/stale reports,
  and unsuccessful/absent dependency status. The failed replay leaves a
  failed report which the aggregate independently rejects.
- `MEL_BASE=origin/main make check-mel-api-coverage-delta` produced byte-identical
  JSON and Markdown on the baseline and candidate against the exact same main.
  The JSON SHA-256 was `2a3a4ed728043fe94515fdbd57b9c208c40ca19b8fb2f7f62218bbaa5095025c`.
  No denominator, exclusion, qualification, limitation, or classification changed.
- `make generate-mel-api-coverage`, final-newline and dependency/deployment
  guards, and `git diff --check` passed. No historical or layer-lock files or
  generated reports are changed. Independent manual technical review is required.

### Hosted comparison

The PR #395 [baseline run](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/51509918846)
tested merge result `36661fb077def412874b2fb5bd684499491d585b`. Its tree
`1c14c7b2b46c57eeef86cb03c651ec2c017fc2fb` is exactly the refreshed-main tree.
It ran the 132 MEL tests in 1019.132 seconds and the 103 IR tests in 63.008
seconds. The [refreshed-main push](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/51513046063)
also passed on the exact commit; it ran MEL in 1239.595 seconds and IR in
85.968 seconds. The sequential references illustrate hosted runtime variation.

Policy path is workflow creation to successful `policy`; Bootstrap wall is
creation to the last Bootstrap job completion (not the separate documentation
workflow). Runner-minutes sum actual started-to-completed intervals, not billed
minute rounding. Queue is job creation to runner start; the aggregate only
becomes eligible after its dependency jobs finish. Peak RSS is the largest
sampled policy workload process tree on one runner; old hosted jobs did not have
resource instrumentation. These are single samples, with overlapping workflows,
not a controlled runner benchmark.

| Hosted run | Policy path (s) | Bootstrap wall (s) | Policy / Bootstrap runner-min | Peak RSS (MiB) | Work queue / aggregate queue (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| [PR #393 sequential](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/51505033493) | 907 | 907 | 15.1 / 62.7 | not recorded | 2 / — |
| [PR #395 sequential, exact tree](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/51509918846) | 1300 | 1300 | 20.1 / 69.5 | not recorded | 96 / — |
| [Refreshed-main push, sequential](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/51513046063) | 1461 | 1461 | 24.3 / 72.7 | not recorded | 3 / — |
| [Four shards](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/51514323418) | 405 | 444 | 24.3 / 67.9 | 290.6 | 3 / 9 |
| [Six shards](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/51514328610) | 471 | 536 | 23.5 / 69.3 | 284.4 | 3–158 / 65 |
| [Eight shards](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/51514905697) | 322 | 552 | 24.9 / 72.3 | 260.9 | 3–113 / 3 |
| [Selected four-shard PR workflow](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/51516082558) | 297 | 483 | 21.3 / 67.2 | 291.6 | 2–3 / 3 |

All three comparison aggregates succeeded. Independently downloaded JSON
reports from each run match the canonical MEL IDs from sequential refreshed-main
execution exactly once (132/132). Longest measured MEL workload was 374, 228,
and 188 seconds respectively. Mean CPU utilization across the shard workers was
100.3%, 100.1%, and 100.2% of one logical CPU. Setup through checkout took
4–9 seconds on four shards, 3–8 on six, and 3–9 on eight. This includes the
observable runner provisioning/checkout steps, not GitHub's internal pool time
which is indistinguishable from queueing via the API. GitHub does not expose a
repository-specific hosted concurrency limit here; the observed queue is the
practical runner-budget signal.

A [four-shard PR run](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/51516082558)
with the selected default and publish-after-gate workflow passed in 297 seconds
(67.3% below PR #393; 79.7% below the refreshed-main push). It used 21.3 policy
runner-minutes and peaked at 291.6 MiB; policy job queues were 2–3 seconds. The
aggregate verified all 132 IDs and published the complete artifact. Both
downloaded exact-main delta files matched the local baseline byte for byte.
The longest individual test in this run was `test_safe_claim_in_production_validator`
at 160.4 seconds, still the largest single-test cost.

A [second six-shard run](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/51515177297)
on the updated workflow reached policy in 351 seconds (23.2 policy runner-minutes).
It verified inventory and then published the original artifact. Downloaded staged
and published files were identical, including both exact-main delta files.
This shows that six can beat four with a shorter queue; it does not establish a
stable advantage across the observed runs.

**Default: four shards.** In the comparison, four reduced the hosted policy path
by 55.3% vs PR #393, 68.8% vs the exact-tree PR #395, and 72.3% vs the
refreshed-main push. Eight was 83 seconds
faster than four in this sample, but doubles the number of MEL runners, queued
some for nearly two minutes, and buys less than two minutes beyond an already
substantial reduction. Six did not improve end-to-end latency over four on the
observed queue. Four adds about 9.3 policy runner-minutes vs PR #393 while
saving over eight minutes before the policy decision; that tradeoff justifies
the added workflow jobs for this repository. Larger matrices remain available
for measurement, not enabled by default. GitHub reported no required contexts
or active main rulesets via the read-only checks; no settings were altered and
the workflow still exposes the single `policy` gate.

## R1 — Local worker input fidelity

The review of `15c1b33d` found that copying live files over an index reset to
`HEAD` could make staged additions invisible to `git ls-files` in a worker.
Two-worker Make qualification now checks for a supported checkout before the IR
audit, and the scheduler checks again before discovering tests or cloning. Both
workers check out the pinned, committed revision rather than overlaying live
files. Sequential mode still qualifies the live checkout. Hosted sharding, its
aggregate and artifact publication, and the performance evidence above are
unchanged; the benchmark matrix was not rerun.

- `python3 -W error -m unittest discover -s scripts -p test_policy_sharding.py -v`
  passed all 13 controls. The clean fixture checks the pinned commit, staged
  inventory, working-tree content and write isolation. Each of a newly staged
  source, staged modification, staged deletion, unstaged modification and
  untracked input is rejected before discovery or worker checkout. The tests
  also check the index-flag guard and sequential access to an unstaged edit.
- `make test-policy MEL_POLICY_WORKERS=2` rejected a dirty checkout before the
  IR audit with instructions to commit, stash, or use one worker. On clean
  commit `b675697e` it passed the complete suite: 103 IR tests, 132 MEL tests
  (66 per worker), strict validation and 370 remaining controls. Both live
  worker indexes matched all 2,652 source index entries byte for byte.
- `make check-mel-api-coverage-current` and
  `MEL_BASE=origin/main make check-mel-api-coverage-delta` passed against
  `02c16dac43bfe7ab6425630279bd5d2a41513f06`. The delta JSON and Markdown were
  byte-identical to the sequential baseline and prior hosted artifact. There
  is no coverage or evidence change.

## R2 — Integration with MEL-QUAL-002 and refreshed main

Merge `eb5811b4` integrates main `ae39bc941c8f353809f1ad4118b933ab75a53c1e`,
including MEL-QUAL-002 (PR #398) and NATIVE-QA-011 (PR #396). The only conflict
was in `Makefile`. `test-policy` keeps its standalone coverage prerequisite;
both ordinary and consolidated policy use the same `test-policy-controls`
recipe, including scheduler regressions. Both sets of help entries survive.
The consolidated driver still uses one strict live validation for the verified
snapshot, reuses that result for historical delta reconstruction and report
verification, and does not call the standalone live validator again.

Refreshed-main discovery and the integrated sequential inventory match by ID:
**140 MEL tests**, including all eight `test_mel_qualification` controls. Two
independent four-shard plans were identical and assigned every ID exactly once
(34, 36, 36, 34). The eight new tests use the unchanged deterministic fallback
weight of one second; no IDs were added to the historical timings. The hosted
aggregate still verifies reports against fresh discovery rather than a fixed
total. Hosted workflow code and the earlier 4m57s policy / 8m03s Bootstrap
measurements are unchanged; the four-, six- and eight-shard campaign was not
repeated.

All four requested local entry points passed on the integration commit. An
additional two-worker consolidated run passed without changes to the snapshot
driver or clean-checkout guard:

| Command | Result |
| --- | --- |
| `make test-policy` | 103 IR + 140 MEL + 371 remaining controls |
| `make test-policy MEL_POLICY_WORKERS=2` | Same 614 tests; 70 MEL tests per worker |
| `MEL_BASE=origin/main make -j1 qualify-policy` | Same 614 tests, verified delta and reports |
| `MEL_BASE=origin/main make -j1 qualify-mel-api-coverage` | Verified delta and reports; no policy tests by design |
| `MEL_BASE=origin/main make -j1 qualify-policy MEL_POLICY_WORKERS=2` | Same 614 tests; 70 MEL tests per worker, verified delta and reports |

The consolidated invocations each used a fresh dedicated worktree. Only the
MEL regressions fan out in the optional two-worker mode; Make stays serial,
workers use isolated pinned checkouts, and the consolidated driver still
verifies the source snapshot at each stage boundary. The four full policy logs
match refreshed-main MEL discovery by exact ID, with one execution of each.
The independent scheduler/aggregate (13), snapshot/consolidation (8), and
Bootstrap contract (77) suites also passed, along with documentation-source
integrity, final-newline and Git whitespace checks.

`make check-mel-api-coverage-current`, the standalone history-aware delta
(`MEL_BASE=origin/main make check-mel-api-coverage-delta`), and
`make generate-mel-api-coverage` passed. The standalone outputs and the
outputs from both consolidated policy modes and both (integrated and
refreshed-main) `qualify-mel-api-coverage` runs match byte for byte: ten
generated reports and both delta files. The 56 delta groups
are identical, with no changed declarations or new evidence records and all
six delta counters zero. The ABI, production sources, runtime fixtures, and
coverage and historical evidence match refreshed main, including the
NATIVE-QA-011 sanitizer changes and source-only revalidation. No historical
sanitizer matrix was rerun.
