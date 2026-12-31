# MEL-CI-004 — Build-tree isolation efficiency

## Hosted baseline

The [PR #412 isolation job][pr412] ran on `ubuntu-24.04`, image
`20261129.29.1`, and passed at checkout `2e910138be90902f6085b7eb23b73d88e371df30`
(PR head `5d605bac21484ff9f7e3b770648b438b56e700a1`). Job wall time was
**24m42s**; `make test-build-isolation` took **24m26s**. The two ordinary
`test.sh` calls also ran CTest, in addition to the explicit post-production
run: three full native executions and one shutdown execution. Wrapper output
and the post-production test log were not published, so some phase timings
and compilation counts cannot be separated from that job's logs.

| Phase | PR #412 isolation log |
| --- | ---: |
| Initial test configuration + compilation | Not individually timed |
| Initial full CTest | Not individually timed; combined with preceding phase: 11m07s |
| Production configuration + compilation | About 4m46s, including preceding test artifact snapshots and discovery |
| Post-production full CTest | 1m37s, 1,691/1,691 |
| Reverse-order build verification | Production wrapper: ~0.9s; test wrapper and repeated suite not individually timed |
| Repeated full CTest | Combined with reverse-order test build: ~2m06s |
| Test-disabled shutdown configuration / compilation / CTest | ~1.9s / 4m40s / 5.68s; 45 object compilations, 25/25 tests |

An important cross-check: the [PR #412 merge push][push412] used the **same
source tree** (`f459c83f9e298c4b3aba8fe5531e91f953a12465`), image and unchanged
harness and took **5m08s** for the isolation job. Post-production CTest took
~20s, the reverse-order test wrapper including CTest ~26s, and shutdown
compilation ~58s. The [refreshed-main isolation run][main] at
`d77d396d0875b61066d1ae6a706c4d5d0dbfab64` took **4m19s** with 1,702 native
tests (11 additional Track cases) and the same 25 shutdown cases, before any
MEL-CI-004 changes. Its visible native CTest pass took ~16s and the reverse
test wrapper including CTest ~20s. CPU and peak aggregate memory were not
recorded by these baseline isolation jobs. The hidden builds did not report
actual object compilation counts. The [#412 Clang Debug native job][clang]
shows the exact original 1,691 names and passing outcomes from its ordinary
single execution on the same integration source; it is not an isolation log.

The 50% goal against the supplied job is **12m21s**; the stretch goal is
**10m00s**. Two avoided serial suite passes are worth roughly 3m14s using the
slow run's visible test time as a proxy, or ~32s using refreshed main's pass.
Those are estimates, not matched-run measurements. Even eliminating both
passes would not explain a 50% reduction in the slow run: compilation and
hosted runner variation dominate. At unchanged speed of the other jobs, the
slow run's 9m08s Clang Debug job is a separate floor on the job-duration
critical path. Isolation was not the critical path on either later baseline
run, so optimizing it alone was not expected to shorten those runs.

## Implementation and controls

- `test.sh --build-only` shares the default test-enabled configure/build path.
  No arguments still build and run the whole native suite (`make test-native`);
  invalid arguments fail before configuration.
- A still builds tests, snapshots the test facade, Navigation executable,
  cache and CTest inventory, then builds production and runs CTest **once**,
  directly against the existing test tree. CTest success and a `Passed` row
  for every discovered test ID are both required, with no extra or duplicate
  rows. No test filter is used. B invokes the production build before invoking
  the test build again, then verifies production facade and cache bytes.
- Both opposite cache modes, coexistence, physical directory identity (also
  checked before builds), and actual dynamic completion symbols remain
  required. Failed or empty symbol inspection fails the job.
- E still configures and compiles a fresh, test-disabled shutdown tree and
  runs its entire CTest inventory once against the separate mock DSOs. No
  production sources, ABI, provider, CMake targets, or shutdown scenarios
  change. Compiler parallelism remains two and isolation CTest is serial.
  No persistent cache or reused shutdown build was introduced.
- The focused regression controls run the real scripts and CTest on disposable
  fixture trees, simulating compiler and symbol tool output. They verify both
  build orders, exactly one native and one shutdown execution, and the ordinary
  wrapper's execution and error propagation. They reject literal and symlinked
  shared paths, both wrong cache modes, cross-tree rewrites in either direction,
  missing/misplaced failpoints, failed/empty symbol inspection, failed discovery,
  removed/skipped/disabled/failed tests, a no-op execution and a failing shutdown
  test. They do not replace the real native or shutdown suites.

## Qualification and limitations

The hosted job name, workflow triggers and existing gates are unchanged.
The job now exposes build-phase output, exact CTest outcomes, command CPU
seconds and sampled peak aggregate process-tree RSS (shared pages can be
counted more than once; this is not a cgroup high-water mark).

The [optimized PR #413 isolation job][optimized] passed in **3m51s** at
integration checkout `6d3a704aae1048eaf8db8de442a075a94cbbe302` (PR head
`3f18c7ae90247444de57b026891201c8d4766083`). The command took **3m31s**
(211.19 wall seconds, 369.79 CPU seconds, 1.37 GiB sampled peak tree RSS).
The five regression controls passed in a separate 10.88s step.

| Optimized hosted phase | Wall | Objects compiled |
| --- | ---: | ---: |
| Initial test configuration and build, including snapshots and inventory | 96.31s | 201 |
| Initial full CTest | Not run | — |
| Production configuration and build, including artifact rechecks | 44.62s | 44 |
| Post-production full CTest | 16.46s, 1,702/1,702 | 0 |
| Reverse-order build verification | 3.82s | 0 |
| Repeated full CTest | Not run | — |
| Test-disabled shutdown configuration / build / CTest | ~0.23s / 44.35s / 5.18s, 25/25 | 45 |

This is **84.4%** shorter than the supplied slow run, **25.0%** shorter than
the #412 push run, and **10.8%** (28s) shorter than refreshed main with the
same native source and test inventory. The runs had the same runner image
but distinct hosts. The slow run was on Azure westus3; the refreshed-main
and optimized runs were on AWS us-west-2 and us-east-1, respectively. In the
same original PR run, [the Python job][python412] separately used `make
test-native`, reporting 200 object compilations and a 17.35s full CTest
pass; those counts and timings are not measurements of the isolation runner.
Thus the observed run beats the 10-minute stretch target, but the closest
comparison does **not** establish an attributable 50% improvement. Fresh
configuration and compilation still account for ~185s of 211s. The remaining
bottleneck is the three required builds, not native CTest; no additional
parallelism or build reuse was introduced. In particular, the reverse-order
checks genuinely invoke both wrappers but built zero objects, so they are
not the source of the remaining cost.

Against the slow #412 PR, removing about 3m14s of tests on its same timeline
would reduce its observed Bootstrap critical path by about 3m14s (estimate).
On refreshed main, isolation already finished before the longest Bootstrap
job; the same is true of the optimized PR, where GCC Debug took 6m37s and
finished last. From the first job start to the last job finish, Bootstrap
went from 25m40s (#412, passed) to 6m38s (#413, policy failed): an observed
19m02s difference, not an equivalent green-PR comparison. A faster hosted
run on a different runner does not measure the causal reduction of the PR's
full CI critical path.

In the clean local GCC 14.2 / CMake 3.31.6 Debug worktree, `make
test-build-isolation` passed in ~5m04s (556 CPU seconds, 1.49 GiB peak cgroup
charged memory, zero OOM events). It compiled 201 objects in the test tree,
44 in production, zero on the reverse-order builds, and 45 in the fresh
shutdown tree. It ran the 1,702 native tests once (26.44s) and all 25 shutdown
tests once (5.32s), with zero failures, skips, or missing results.
`make test-native` then passed the same 1,702 IDs on the incremental tree in
57.88s, including reconfiguration (39.63s CTest). These are workstation
measurements, not comparisons to hosted wall time.

The exact passing IDs are emitted in the isolation job log. For comparison,
SHA-256 of the lexically sorted passing native names, one LF-terminated name
`a7105084aea70666de2c6a7337d20f78fa9d885e5ceb5672d522562319782b9b`
for both local commands, the optimized hosted isolation, and the refreshed-main
Clang Debug native job. The #412 Clang Debug ordinary suite used the same
names except for these eleven `ir_track_metadata_selection_` suffixes added
on refreshed main: `active`, `allocation`, `competing`, `independence`,
`legacy-reentrant`, `masks`, `reentrant`, `reentrant-exception`,
`reentrant-refusal`, `reentrant-registration-failure`, `refusal`.

The `production_shutdown_` inventory, all passed, is `poll`, `ready`,
`pending`, `unscheduled`, `unload`, `retirement`, `retained`, `retained-detach`,
`multi`, `image`, `reentry`, `image-buffer`, `image-buffer-retained`, `unpacked`,
`unpacked-retained`, `float32-lease`, `los3d-image-reentry`, `los3d-image-refusal`,
`los3d-stacked-reentry`, `los3d-stacked-refusal`, `lf-reentry`, `lf-refusal`,
`workers`, `workers-concurrent`, and `repeated`.

The five focused control methods passed (`python3 -W error -m unittest discover
-s native/scripts -p test_build_tree_isolation.py -v`). `sh -n` on the native
wrappers, `git diff --check`, `python3 scripts/check_doc_source_integrity.py`,
and `python3 scripts/check_final_newlines.py` passed. No full multi-language
local qualification or local reproduction of the slow hosted baseline was
needed.

There is no API coverage delta. The inherited [refreshed-main policy failure][policy]
is contradictory evidence for `('python/tests/abi_probe_ir.c', 'main')`
between `irmel-ada-070` and `py-mel-054-imaging-enum-audit`. The local live
validator and `MEL_BASE=origin/main make check-mel-api-coverage-delta` reproduce
it. This task does not edit coverage records or bypass any policy check.
The PR's documentation build also reports `Documentation pipeline failed
(Invalid)`, the same visible failure as the [refreshed-main documentation
run][main-docs]. The documentation workflow is unchanged.

[pr412]: https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/52897100391/job/163762756200
[push412]: https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/52900343322
[main]: https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/52900396249/job/163773520204
[clang]: https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/52897100391/job/163762756078
[python412]: https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/52897100391/job/163762756172
[policy]: https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/52900396249/job/163773520112
[main-docs]: https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/52900396216
[optimized]: https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/52903105191/job/163782374833
