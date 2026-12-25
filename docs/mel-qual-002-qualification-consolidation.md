# MEL-QUAL-002 — Local qualification consolidation

## Run it

Use a fresh, dedicated worktree of the **committed** candidate, with full Git
history and an integrated, fetched base. From the worktree root:

```sh
MEL_BASE=origin/main make -j1 qualify-policy
```

This is the local equivalent of the Bootstrap policy sequence: final newlines,
dependency integrity and workflow boundaries, all IR/MEL and remaining policy
controls, live MEL validation, integration delta, and generation and verification
of the ten coverage reports. The two delta files and ten reports are written to
`build/`. A partial run can leave files there; they are not evidence of success.
Keep the logs, outputs and exit status together. For a repeat, use a fresh
worktree or move those outputs aside in the dedicated worktree before rerunning.
Do not edit that worktree while qualification is running.

For just the three live coverage steps (no policy tests), use
`MEL_BASE=origin/main make -j1 qualify-mel-api-coverage`. Neither target accepts
hosted event context. Keep using the standalone `make test-policy`,
`make check-mel-api-coverage`, `make check-mel-api-coverage-delta`, and
`make generate-mel-api-coverage` for their existing purposes, including diagnostic
runs on edited inputs where supported. Do not run those again as independent
evidence for a successful consolidated campaign on the same inputs. If only
the standalone policy and its existing prerequisites are needed, a single
`make -j1 check-mel-api-coverage test-policy` already avoids rerunning their
shared prerequisite. Do not combine both campaign targets in one invocation.

## What is shared

The MEL-QUAL-001 assessment found that Bootstrap's `test-policy` invokes
`check-mel-api-coverage`, whose recipe runs the live MEL validator after the
standalone IR check and both IR/MEL regression discoveries. Both delta and
report generation then independently call the same strict live MEL validator.
Combining Make goals alone does not remove those two calls inside the Python
recipes. `test-policy` also already calls `test-docs-ci`; the consolidated
target uses those same recipes, not a second documentation test invocation.

The new local driver calls the strict validator once and passes its returned
inventory, classifications and lineage directly to the delta and report
consumers in the same process. It does not pass an externally supplied result
or write any validation cache. Delta still resolves the pinned base, checks
history/ancestry and record preservation, reconstructs the historical ledger
where applicable, compares and enforces the transition. All ten report outputs
are rendered, written and read back by the existing verifier. The driver also
requires exactly the two new delta files and ten new report files. Existing
regression fixtures, standalone IR checks and independent recounts still run;
intentionally different fixture inputs never share a result.

The driver binds the resolved base, `HEAD` and its tree at entry. At each
stage boundary it verifies those identities, index cleanliness, and the exact
tracked path inventory, regular types, executable bits and raw Git blob bytes.
It compares identity and change timestamps of tracked files and directories to
catch edits restored between stages. Extra paths, including ignored files, are
rejected except for the intended output directories and the outputs of stages
already completed. This prevents an index stat shortcut or a previously
generated report from establishing success. Child Make invocations are serial
and do not inherit flags that skip recipes or ignore failures. A changed or
unverifiable snapshot is a failure, not a cache miss with a fallback.

This is a local tool for a trusted Git repository, toolchain and dedicated
worktree, not an OS sandbox against concurrent adversarial writes or altered
Git metadata, executable or import configuration. Checkout filters that alter
tracked bytes, symlinks, submodules and preexisting build products are not
supported by the consolidated path. Use the stock targets when the dedicated
worktree requirements cannot be met. There is no cross-job reuse, parallel
execution change, policy tier change or new hosted authority.

## Regression controls

`python3 -B -W error -m unittest discover -s scripts -p test_mel_qualification.py -v`
covers exact policy stage order, one validation per run including after a new
commit, a dirty file hidden from Git status, unexpected ignored inputs, a
symlinked output directory, source edits restored to the original bytes,
base-ref movement, a failed validator and child policy check, missing historical
base reconstruction, and incomplete generated outputs. The stock recipes and
existing negative-control assertions were not relaxed. The timed standalone
delta and report commands run in separate processes, each freshly validating
its own inputs. Full campaign inventory is compared by test ID and terminal
outcome, not just the number of tests.

## Measurement method

- Baseline: refreshed `origin/main` commit
  `02c16dac43bfe7ab6425630279bd5d2a41513f06`, tree
  `1c14c7b2b46c57eeef86cb03c651ec2c017fc2fb`. The isolated baseline policy
  command was `PYTHONDONTWRITEBYTECODE=1 make -j1 test-policy`.
- Candidate used for timed and full policy qualification: commit
  `16c039cc79561c28b0334dff6b469a945a3747e1`, tree
  `71f4490da7985675ff537ea1900ff2c359434cf1`. The document is added separately
  so the tested code identity remains explicit.
- Both timed paths use this **same candidate commit, worktree and base**
  (pinned to the baseline SHA above). The original path is three independent
  commands: `python3 scripts/check_mel_api_coverage.py`,
  `make -j1 check-mel-api-coverage-delta`, and
  `make -j1 generate-mel-api-coverage`. The consolidated path is
  `make -j1 qualify-mel-api-coverage`. A separate stock run on the original
  baseline commit compares the source coverage outputs independently.
- The timed sequence does not run policy tests; the two full policy runs
  verify test-inventory parity separately. No per-test result is reused.
- Linux `6.12.122+deb13-amd64`, AMD Ryzen 9 7945HX (32 logical CPUs),
  Python 3.13.5, Git 2.47.3, GNU Make 4.4.1, systemd 257, 85 GiB RAM.
  Paired trials set `LC_ALL=C.UTF-8` and `PYTHONDONTWRITEBYTECODE=1`.
  No page cache flush: this was a shared workstation. Timed trials are
  serial in alternating order by pair, with fresh outputs each time.
- Each measurement used a detached systemd user service, 2 GiB `MemoryMax`
  and `MemorySwapMax=0`. Wall time is monotonic elapsed time; CPU time is
  cgroup v2 `cpu.stat` usage. Individual RSS is Linux `wait4`'s maximum over
  the child process hierarchy; aggregate peak is cgroup `memory.peak`
  (including charged cache and kernel memory, not a sum of per-process RSS).
  The on-disk logs and completed artifact directories are outside the tested
  worktree, so interrupting a run does not erase previous evidence.

MEL-QUAL-001's 592 tests, 16m55s serial policy run, 77s-to-36s prototype and
12 matching files were reference measurements on another snapshot/base, not
an expected result. The assessment note, `per-test.tsv` (592 test IDs) and
its review archive were read without modifying that campaign.

## Performance and artifact equivalence

| Trial | Wall (s) | CPU (s) | Peak process RSS (MiB) | Aggregate peak (MiB) | Live MEL validations |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stock 1 | 46.110 | 46.072 | 91.910 | 96.082 | 3 |
| Stock 2 | 44.779 | 44.761 | 91.930 | 95.590 | 3 |
| Stock 3 | 46.151 | 46.139 | 93.816 | 95.676 | 3 |
| **Stock median** | **46.110** | **46.072** | **91.930** | **95.676** | **3** |
| Consolidated 1 | 22.368 | 22.355 | 97.500 | 100.324 | 1 |
| Consolidated 2 | 24.556 | 24.552 | 96.195 | 100.402 | 1 |
| Consolidated 3 | 21.757 | 21.744 | 96.930 | 101.406 | 1 |
| **Consolidated median** | **22.368** | **22.355** | **96.930** | **100.402** | **1** |

The median improvement on this **sequence only** was 23.742s, or **51.49%**
wall time (51.48% CPU). Median aggregate memory rose by 4.727 MiB (4.94%);
peak process RSS rose by 5.000 MiB (5.44%). The extra memory is small relative
to the policy suite and service budget, but is not a memory saving. All six
trials exited 0 with no limit or OOM events. The separate stock sequence on
the unchanged main commit took 50.308s wall / 50.265s CPU, with 92.520 MiB
process RSS and 95.211 MiB aggregate peak. It is an output cross-check, not
included in the paired medians.

A separate untimed Python call trace observed three versus one strict live
validations; the historical baseline, delta enforcement and report writer's
byte verification were each called exactly once per path.

`diff -qr` confirmed byte equality of all 12 files across all six trials and
the unchanged main sequence. The main-to-candidate delta has no decision or
catalog events or new records, and zero regressions, denominator, exclusion,
limitation or qualification changes. All 56 groups have identical baseline
and proposed totals, complete counts and qualification counts. The generated
files are not checked in; comparison identities (SHA-256, relative to `build/`):

| Artifact | SHA-256 |
| --- | --- |
| `coverage/aggregates.json` | `25caa3751e1bab9c23c45c83c462927efa86ead02b7b6f24fea1818dbb906c47` |
| `coverage/api-map.html` | `7b5bc2d4b4b493a412c1055635a612b977ae9990cab8048be95f4ea4390d3792` |
| `coverage/backlog.md` | `2092ed6499fad2e1d5704ebb58ad94525cae27002584db40d41694f6b98168ac` |
| `coverage/evidence.json` | `f43698157b2f40428cace4c15465fd94dca59ac7f0a1caf24a86cb0dd67f1b88` |
| `coverage/irmel-ada-coverage.md` | `2dd171533024531e44fd93874b0f3c652560ecd704823f69619bcdea65434d2d` |
| `coverage/ledger.json` | `c752f70f993b3ce2d679efb2bb4aff5d717bd4872f775e80104b4be141ff4809` |
| `coverage/methodology.md` | `a2d2897cab829a26ef219e4493334e0318e4461e6d8749e06d4e45046c8bee40` |
| `coverage/parity.md` | `781e3fda455dca40dc790beb992c851be9125405cc68491c72c451f691cada35` |
| `coverage/summary.json` | `c7ea4335c49c0288cc2f2bb14e77d3ebfdb4e63f4b1095c19c8f05b05c551100` |
| `coverage/summary.md` | `b6097874b8123cc4bfad599f65d2b25bae23a72db879c8e5c9190b67c2ceafd6` |
| `mel-delta.json` | `2a3a4ed728043fe94515fdbd57b9c208c40ca19b8fb2f7f62218bbaa5095025c` |
| `mel-delta.md` | `613c1cafa853258b0e2195efd76f504fce7911843d83e42cd43b5f6bfc60dc41` |

## Local qualification

On refreshed main, the standalone `make -j1 test-policy` passed all 592
tests, matching the MEL-QUAL-001 inventory exactly. It took 826.487s wall,
826.794s CPU, 169.539 MiB peak process RSS and 440.531 MiB aggregate peak,
with no memory limit or OOM events. The separate stock coverage sequence on
that exact commit is recorded above. The normalized `make -n -j1 test-policy`
recipe list also matched between main and candidate.

`MEL_BASE=02c16dac43bfe7ab6425630279bd5d2a41513f06 make -j1 qualify-policy`
passed **600/600**: every one of the 592 existing tests with the same passing
outcome, plus the eight new controls. No skips, duplicate IDs, or missing
tests. Full candidate wall time was 816.954s, CPU 817.112s, peak process RSS
170.242 MiB, aggregate peak 459.461 MiB; no memory limit or OOM events.
The full runs had different start times and workstation load; this is not a
paired whole-suite performance claim. Candidate full-policy outputs matched all
12 stock outputs byte-for-byte. Final-newline and source integrity checks
passed (827 vendor files, eight workflows).

The documentation-only delivery commit does not change the qualified policy
code, test inventory, reference baseline, or coverage inputs. The delivery
check reruns the source gates, the focused controls, and the coverage-only
sequence on the delivered tree, then compares the artifacts to the stock run.
The full policy suite was run against the qualified code commit above rather
than charged again for a results note not referenced by coverage evidence.

On a separate worktree of the candidate, `PYTHONDONTWRITEBYTECODE=1 make -j1 check`
also passed: build-tree isolation (including 25 reverse-order smoke checks),
the 1,683 native CTest cases, Ada format checks and mock-provider Ada tests.
This check used GCC/GNAT 14.2.0, CMake 3.31.6 and Alire 2.1.1. The toolchain
printed the existing GPR warning about an external C project with no C sources.
This was not an Alire packaging, real-provider or hardware campaign.

Raw measurements, argument vectors, logs, call counts and artifact captures
are retained in `/tmp/mel-qual-002` on the qualification workstation. The
`policy-test-inventory.tsv` has SHA-256
`d5c74d39351c9274537069494622bfae084b34ca0113125a5d2456aea6061479`;
`review-evidence.tar.gz` has SHA-256
`0c8c89e6f10f6fe12fd5a132d0f6f8361f4d66dbcf5517c356fa2547cd7da077`.
The first full candidate attempt failed at the final-newline gate before policy
tests ran. The two files were fixed and the run restarted from a fresh
worktree; the failed run is not counted in the measurements.

## Limitations and next work

The measured result supports retaining an **opt-in local target**: it saves
about 24 seconds on each same-snapshot coverage sequence, while the reuse is
confined to one driver and two existing consumers. It does not accelerate the
distinct, expensive historical and negative fixtures. Do not extrapolate the
sequence speedup to a whole policy campaign or a hosted job.
Hosted Bootstrap and documentation workflows, native configurations and
deployment requirements remain unchanged. Independent hosted or historical
qualification results are not interchangeable with this local run.

A future review could look at the overhead of independent fixture setup or
the remaining standalone IR data pass. Any further reuse would first need to
prove that the checks use the same inputs and preserve the independent
reconstruction and recount requirements. This task adds no persistent cache,
cross-job sharing, parallel qualification, production code, ABI or coverage
evidence record.
