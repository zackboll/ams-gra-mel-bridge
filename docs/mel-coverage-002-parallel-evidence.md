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
