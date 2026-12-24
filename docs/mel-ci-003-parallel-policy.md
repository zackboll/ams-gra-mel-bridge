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
make test-policy MEL_POLICY_WORKERS=2    # same suite; at most two MEL workers
make check-mel-api-coverage-current      # strict evidence check, no regressions
MEL_BASE=origin/main make check-mel-api-coverage-delta
PYTHONPATH=scripts python3 -W error -m unittest -v \
  test_mel_composable_sources.HistoricalReplay.test_cmake_362_364
python3 -W error scripts/mel_policy.py plan --count 6
python3 -W error scripts/mel_policy.py run --count 6 --index 0 \
  --output build/policy/shard-0.json
```

Indexes are zero-based; the output file must not exist. Do not start concurrent
direct `run` commands in the same checkout. The optional two-worker Make mode
creates separate temporary clones with their own Git indexes and writable object
stores, borrows immutable Git objects, copies live non-ignored source files,
and gives each worker its own `TMPDIR`. Do not change the checkout or prune Git
objects during a run. Hosted runners each get a separate full-history checkout
and private temporary directory. Some historical tests `merge-tree --write-tree`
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
and 144 seconds respectively before overhead. Six is the initial candidate:
eight adds runners without reducing that estimated floor, whereas four uses
fewer runners at the cost of a longer estimated last shard. The optional hosted
`workflow_dispatch` shard count is for qualification; it does not skip tests.
Hosted results, baseline profiling and exact-delta comparisons are recorded
separately from these estimates.
