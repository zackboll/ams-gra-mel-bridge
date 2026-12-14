# MEL-COVERAGE-002 — parallel coverage evidence

Independent technical review requested. This is the architecture change, not
the separate Python audit in #329. No production, upstream or ABI change.

## Reconciliation

I started a dedicated worktree at refreshed merged #325,
`0583557467a1afd7211df0199f0edc3169d8133a`. #320 R1 had introduced strict
per-cell accounting, facet checks and per-layer checkpoints. Its fork missed
#322–324; #325 already recorded those decisions. Replaying them would duplicate
history. The frozen ledger SHA-256 is
`c864b58b2a32f45fd363aef29415e1b7fa3685aed008e4d30111344cd95ad96d`.
The sorted path → raw SHA-256 dictionary (Python `json.dumps(sort_keys=True)`)
for 37 immutable inputs has SHA-256
`6e7a663ae66039443736dd5e0ead1f99177c736e8beeea6d5dcb29af722587b1`.
See `scripts/mel_changes.py` and [method](coverage/methodology.md). The
original R1 and #325 transition evidence moved byte-for-byte to `history/`.
The snapshot derives from merged reviews; this migration still needs its own
independent review. Future replacements must preserve old evidence and replay.

The reconstructed ledger matches **byte for byte**, including 1,013 identities,
153 exclusions, limitations, qualification and facet identities. No transition,
denominator or exclusion change. The summary JSON, pooled counts, parity and
backlog also match; dashboard links now refer to artifact-local files.

| Metric (unchanged) | Native | Ada | Rust | Python |
|---|---:|---:|---:|---:|
| Unique operations | 140/311 | 140/311 | 70/311 | 59/311 |
| Mock-qualified operations including partial | 175 | 175 | 89 | 67 |
| Representations | 192/320 | 192/320 | 16/320 | 14/320 |
| Inherited exposures | 68/140 | 68/140 | 48/140 | 36/140 |
| Acquisition profiles | 2/10 | 2/10 | 2/10 | 2/10 |

Complete safe-language cells: 269/933 operations, 222/960 representations;
all-language operation parity 40/311. No carrier-based field credit. The
609 unverified representation cells are still unverified. No hardware claim.

## Developer cost and qualification

Before: edit layer maps and locks, reconcile other campaigns and commit the
ledger, reports, transition and guide. #325 changed 22 `docs/coverage/` files
plus the API Map, three IR evidence files and the IR checker. `git merge-tree
--write-tree 0583557 76cd178` found **17** coverage conflicts with #327.
After: implement and test, add **one** task JSON plus the usual feature note,
validate and open a PR. No index or tracked dashboard. Unaffected work needs
zero records. CI generates the integration delta and the full report artifact;
documentation derives the matrix before the official renderer seals its input.

- `make test-mel-api-coverage` includes a fresh Git repository with five
  sibling branches, one file each: Ada IR Buffer, Ada RF DataPipe, Rust IR
  Instrumentation, Python IR Scheduling and a Common ActiveBIT audit. Controlled
  withdrawals/uncertainty, not new production credit. Each branch is validated
  independently. For each of 120 permutations the test switches to the same
  detached baseline and performs five normal `git merge --no-ff` operations.
  **600 merges, zero conflicts**. It checks five decisions, exact totals and
  identical SHA-256 for all ten generated files. Source validation is reused
  across identical final source trees. A main-to-feature update preserves both
  records. A sixth branch merges textually but is rejected by the resolver.
  Separate tests cover joins, cycles, bad predecessors, borrowed promotions,
  incomplete facets, stale shared evidence and unrelated body additions.
- Replayed merged #322 and #323 mappings with actual dispatch, typed owner and
  test units. Separately applied #327's implementation/test and task-note diff
  (`a9e598a..76cd178`) only in a disposable clone. Converted its RF rows into
  one record with 37 scoped checks. `MEL_BASE=HEAD^ make check-mel-api-coverage-delta`
  reported exactly eight inherited decisions: Admin/C2 complete native/Ada,
  raw Rust/Python; unique version operation still partial. The previous patch
  changed 28 coverage files plus the guide. This is validation of evidence,
  not a new runtime qualification of that open PR. No other PR was changed.
- In another disposable clone, simulated two-parent PR and first-parent push
  events with `make check-mel-api-coverage-delta`: migration zero changes;
  two successive audit withdrawals reported two regressions against the batch
  base and only the second against the previous main. No branch-point fallback.
- `make check` passed: build isolation, 19 production shutdown cases, 1,374
  native tests, formatting, 103 legacy IR controls, Ada smoke and examples.
  `make test-rust test-python` passed (1,142 Rust passed, 18 ignored;
  1,283 Python plus compileall). `python3 scripts/check_doc_source_integrity.py`
  checked 825 vendor files and eight workflows. `git diff --exit-code 0583557
  HEAD -- native ada rust python` clean. `nm -D --defined-only` sorted versioned
  production exports match the baseline export map exactly: 376, SHA-256
  `dbe69894426d6879136532f70b28669fcdc5d7196ff8e06e70056f7604bcc2c8`.

## Measurements and reproducibility

Implementation `362462c345e76ad58cb68318e515d21d1e148760`, tree
`7da24fedea61783d0e5d35ac0379672fc4c92a62`. GitHub merge `659fb754568aeab6b738d5ea883dc34f602c3687`
had the same tree and expected parents. Its local event-bound delta passed.
Wall measurements vary with concurrent builds; not a benchmark SLA:

| Command | Local seconds |
|---|---:|
| `python3 scripts/check_mel_api_coverage.py` | 6.53 |
| `make check-mel-api-coverage-delta` with synthetic PR event and parents | 12.18 |
| `make generate-mel-api-coverage` including verification and writes | 12.65 |
| `make check` | 201.46 |
| `make test-rust test-python` | 149.59 |
| `make test-policy` (493 tests including 43 MEL and 103 IR) | 494.32 |

The CI-shaped local timing is **not** a hosted measurement. See the PR's
Bootstrap policy job for the hosted validation, generation and upload steps;
hosted policy was queued at the time of this record. No deployment claim.

`sha256sum -c` on a repeat generation matched all ten outputs. The #327
fixture also passed `make test-mel-api-coverage` (43 tests). Controlled
failures during development: final-newline hygiene, the Bootstrap restriction
on conditional upload steps, Ada trailing whitespace and forward declarations
in scope extraction, and transient source-scope mismatch while regenerating
the migration snapshot. Fixed and rerun; no policy exemptions.

`make docs` in the [pinned environment](doc-ci-simplify-001.md) passed with
GNATdoc 26 and enhancer 0.1.8. Local nondeployable manifest SHA-256
`59022d04820ad5a2db5aca178b0cc5417a00978b5f605a41631db5423317ac70`;
all 3,397 payload digests rechecked. API Map contains generated Common/IR/RF
counts including inherited exposure. GNATdoc 5,605/5,617 and 125 warnings are
informational, not MEL implementation coverage.

## Boundaries

The legacy IR audit, upstream objects and mapping ceilings remain read-only and
continue checking referenced symbols, vendor presence and getter evidence.
The comprehensive resolver overlays direct task decisions; it does not edit or
claim to regenerate historical IR prose. Retiring legacy entry points or
changing vendor closure needs a separate compatibility review. New declarations,
exclusions, profiles requiring new catalog identities, and upstream changes are
not ordinary evidence updates. Open pre-migration branches must port their
decisions, not restore deleted aggregates. In particular #329's proposed four
Python promotions are not part of this merged baseline.

8,237 scoped identities cover 510 historical files. Lexical C/C++, Rust and Ada
boundaries are conservative; overloads, shared context, headers, Ada specs,
export maps and changed common helpers can still require explicit revalidation.
Identical dependency attestations can coexist; different bytes or competing
cell decisions need an explicit join. Actual shared source and contract edits
can still conflict. This is not a compiler call graph, test execution proof or
semantic equivalence check: reviewers must confirm affected ID lists, helpers,
units, variants, lifetime and regression results. A hash cannot grant credit.

## MEL-COVERAGE-002-R1 — declaration scope identity correction

This section supersedes the **scope format only** in the original qualification
above. Fetched main still pointed to #325 (`0583557467a1afd7211df0199f0edc3169d8133a`,
tree `e68c8a9b6d67d8294497d22aa5c2a9199fa836d6`). Local and remote PR head
were `f6855f1847dda4ff5e5b540cc052ecac04ca93f2`, tree
`297d3c3ff38db5b3570b2268b10483953aeaf1be`. No intervening merged decisions.
Implementation `762cadf42a50186a8befe898822798034ef3dd1c`, tree
`6547af2c4cc27e6d1712859f2130cd339355d397`. The delivery commit adds this
record; its own SHA, tree, integration parents, hosted results and review
request are recorded externally on [PR #331](https://github.com/zackboll/ams-gra-mel-bridge/pull/331)
to avoid a self-referential digest or a push that invalidates CI.

### Reproduction and repair

On the exact reviewed checkout I called `mel_scopes.validate` on a valid
baseline then reused it against the moved body (separate source roots, verified
reads). Use the `FirstOwner` case in `SourceCheckpoints.test_owner_relocation`:
`impl FirstOwner {\n%s}\n\nimpl SecondOwner {\n%s}\n` with
`    pub fn query(&self) -> u32 {\n        42\n    }\n` in one slot, then the other.
Both **passed** instead of rejecting the stale checkpoint. Both reported
`query` SHA-256 `301f71a9cc3470476d4392d0d50f24b10add054eb13db1a480c37b19fdd6c67b`
and `@context` `de3143f7329e9a3ca2c63243d07ad88e00302e95bb2230df1fd5aeafb8078209`.
R1 retains the equal residue but distinguishes `impl FirstOwner.query`
(`0c0fbbfb057dfd6562b5dcff42b88c3dec3e6ce316a37e8073dfe2c644d7d79a`)
from `impl SecondOwner.query`
(`ca80cdd28de826911ca4524d896e11c1065fa01ed4317bce5fcfc50044f4869e`).
The old unit is absent and validation rejects it. Fresh evidence snapshots
also read fresh bytes instead of inheriting the process-wide IR reader cache.

See [identity and feature workflow](coverage/methodology.md). For Rust and
C/C++ we pair delimiters and walk items, not every function-like substring.
Each digest frames the ordered definitions with raw owner headers and active
conditional context. This distinguishes modules, traits, inherent and generic
implementations, attributes, linkage, access and qualifiers. Ada retains
named ends, qualified by package with locals inside their outer body. Python
retains AST boundaries with class context and decorators. Only real source
fragments may satisfy test probes. No compiler dependency or resolver change.

### Proposed snapshot replacement, not an ordinary feature update

`python3 scripts/mel_scopes.py --freeze` verifies every reviewed input byte
before extraction. Two generations compared with `cmp`. Only `scopes.json`
changed among 37 immutable inputs; all four source trees match #325.

| Check | Reviewed | R1 |
|---|---:|---:|
| Files | 510 | 510 |
| Units (including context and file guards) | 8,237 | 6,527 |
| Whole-file guards | 59 | 140 |

- Snapshot SHA-256: `008904103f62f32cf6ccc98c0a552930e4bb1e0243ce2bbf2ed9ffa2c2b93326`
  → `02059ca83826114dafac3d500d1a87dd67e3162dc6491645b46a0ed5eb1af30c`.
- Input-set SHA-256: `6e7a663ae66039443736dd5e0ead1f99177c736e8beeea6d5dcb29af722587b1`
  → `03896768832902e27380d483acfb7a05a4207148430a0924288145efdfb6fc81`.
- Added guards: 42 C tests and five C++ files (unsupported macros, lexical
  forms or line splicing); 28 Rust files (17 macro definitions/inner
  attributes, ten item macros, one unsupported literal/comment); six Ada
  bodies (four complex owners and two ambiguous ends). A further 28 files
  have only residual context. No per-declaration independence claimed there.
  Recognized statement assertions, numeric defines and the repository's
  data-only completion probe are not interpreted as method declarations.
  No macro expansion, cross-file binding, general parsing or call-graph proof.

### Reconciliation and measurements

`make generate-mel-api-coverage` before and after plus `cmp` matched #325's
ledger SHA-256 `c864b58b2a32f45fd363aef29415e1b7fa3685aed008e4d30111344cd95ad96d`.
1,013 identities, 153 exclusions, 269/933 operations, 222/960 representations,
40/311 all-language parity. No classification, qualification, limitation,
exclusion, denominator or ABI change. `sha256sum -c` matched all ten repeat
outputs; only methodology prose differs from the reviewed artifacts.
`git diff --exit-code` against both #325 and the reviewed PR was clean for
native, Ada, Rust and Python. `nm -D --defined-only` matched all 376 versioned
production exports from #325's map (same sort order and digest as above).

Local wall seconds, Python 3.13.5, concurrent builds, not hosted timings:

| Check | Original | R1 |
|---|---:|---:|
| `python3 scripts/check_mel_api_coverage.py` | 6.53 | 7.59 |
| `make check-mel-api-coverage-delta` with local PR event/parents | 12.18 | 8.72 |
| `make generate-mel-api-coverage` | 12.65 | 7.89 |
| `make test-mel-api-coverage` via `make test-policy` | 164.21 | 84.55 |

Side-by-side fast-pass reruns on this host: reviewed 7.62 s vs R1 7.97 s.

`MEL_BASE=0583557467a1afd7211df0199f0edc3169d8133a make check-mel-api-coverage-delta`
also passed (7.88 s). Local two-parent merge `3b06e4419c26b6c5a3ab3a1f86781a8d8bd537a5`
had the implementation tree and zero changed cells. Not a GitHub result.

### Qualification

- Focused `PYTHONPATH=scripts python3 -W error -m unittest test_mel_changes.SourceCheckpoints -v`
  passed. Negative edits start valid and exercise both frozen and task-only
  validation: owner moves, conditional arms and attributes, signatures,
  overloads, generic formals, decorators, locals and ambiguous files.
  Unrelated sibling additions work in each supported language, including
  documented Rust methods. A separate fixture validates two independent
  additions to one Rust implementation in both record orders, rejects a stale
  visibility change and accepts explicit task-owned predecessor revalidation.
- Disposable #327 replay: applied `a9e598a..76cd178` implementation, tests and
  note, not old coverage. `MEL_BASE=HEAD^ make check-mel-api-coverage-delta`
  passed: same eight inherited decisions, one JSON instead of 29 files,
  33 checkpoints across 22 paths (12 file guards). No #327 or #329 decision
  included in this PR.
- `make check` passed (317.81 s; 19 shutdown, 1,374 native, 103 IR, Ada
  formatting/smoke/examples). `make test-rust test-python` passed the Rust
  workspace (1,142 passed, 18 ignored) before Python failures described below.
  `python3 scripts/check_doc_source_integrity.py` (825 vendor files, eight
  workflows), `python3 scripts/check_final_newlines.py` and `git diff --check`
  passed.
- The first local Python run failed `gc-parents` (signal 11) and
  `stacked-keepalive-throw` (signal 6). The latter was the only failure on
  `make test-python` rerun and on a **separate clean build of reviewed
  f6855f1** (1,283 tests each). A targeted attempt during relinking could
  not load the DSO; discarded. With the DSO stable, the camera lifetime
  test also intermittently failed `finalize-observer` (signal 11). No
  production or client-test change, no waiver, no root-cause claim.
- The final #327 replay also passed `make test-mel-api-coverage` (49 tests,
  102.30 s) including the full permutation test and legacy feature replays.
- The R1 coverage suite passed all 49 tests. The five-branch test again
  performed 600 normal Git merges, 120/120 orders without conflict, identical
  final decisions and ten report hashes, successful feature update and
  rejection of contradictory evidence. Shared-source and transition controls
  passed. Neither the resolver nor the historical IR checks were relaxed.
- `make test-policy` passed all 499 tests (247.39 s), including the 103 IR
  and 49 MEL controls. `python3 -W error -m compileall -q python/ams_mel`
  passed separately. The pinned `make docs` produced local non-deployable
  manifest `85b7e5ff6e2d26c94cb3eb4c3ac635ad869d0d191d7f0a26948f373f4f4cc8dd`.
  Independently rehashed all 3,397 payloads and matched every generated API
  Map row in the published tree. GNATdoc: 5,605/5,617, 125 informational
  warnings. No deployment claim.
- The final clean checkout of `762cadf` passed `make test-python` (1,374
  native, 1,283 Python including both earlier failures, and compileall;
  353.99 s). This does not resolve the earlier intermittent failures.
  The pinned `make docs` followed by independent `docs_ci.py verify` with
  `--manifest-sha` and `--gnatdoc-prefix` passed (320.66 s combined).
  Hosted qualification and independent re-review were pending at commit time.
