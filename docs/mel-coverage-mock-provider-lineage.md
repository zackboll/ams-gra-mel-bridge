# MEL coverage — reconcile main's mock-provider checkpoint

## Baseline failure

The unchanged main commit `63ea7b2cfd2a657c27e6b5637e6d44cc5db11a80`
(tree `7af0f6b8317ee481348256798f097b17527d1ff4`) fails
`python3 scripts/check_mel_api_coverage.py` in a clean detached worktree
(exit 1):

```text
MEL coverage validation failed: contradictory evidence for ('native/tests/mock_provider.cpp', 'file'): ['irmel-ada-056b', 'py-mel-050-stacked-image-headers']
```

This failure exists without PR #351 and is unrelated to the Track enum fix.

## Review of the integrated source

The two tips are siblings in the file's evidence graph. Both follow
`irmel-ada-056`, whose checkpoint matches main at `4dc0e5ba` (#356).
The merge base of #357's feature head `a5ee9691` and its landing base
`da0a1286` is `4dc0e5ba`; #357 had integrated #356, but not #358. #358
landed first, so #357's final merge on main combined both sets of fixture
changes. Main's first-parent order does not make either historic checkpoint
a successor to the other.

| Review | Source matched by its recorded digest | Mock-provider SHA-256 |
| --- | --- | --- |
| `irmel-ada-056` (#356) | `4dc0e5ba` | `98ee6cc5508fd565a49e6d89a4a5c16ed300a81725692f3906185c3ed53ad4ca` |
| `irmel-ada-056b` (#358) | `da0a1286` and #358 head `4c111077` | `bc6705d3f158a8b3577d22dfed89570316acb3224467077e86ae851a5b7622a0` |
| `py-mel-050-stacked-image-headers` (#357) | #357 head `a5ee9691` | `cfca69fb95179b0645e959ccb45cc0716e22de7649a6125c9a50b5e38c5ca043` |
| This join | Main `63ea7b2c` | `978851474652bf87561e42332c4fab294bd4d778c33cc99061408c44471703f1` |

`git merge-tree --write-tree 63ea7b2c^1 63ea7b2c^2` reproduces main's
exact tree. The zero-context mock-file diffs, compared in both directions
using `git patch-id --stable`, preserve the C2 held-request, Disable and
detach-outcome scenarios from #358 and the rich StackedImage header and
synchronous common-metadata fixture changes from #357. The existing
compiled C11 `test_ir_c2_detach_result` and Python
`test_ir_stacked_headers.StackedHeaderTests` evidence is unchanged; see
the [C2](irmel-ada-056b-c2-detach-outcomes.md) and
[StackedImage](py-mel-050-stacked-image-headers.md) task notes for its scope.

The [append-only reconciliation](coverage/changes/native/ir/mel-coverage-mock-provider-lineage.json)
follows [the coverage methodology](coverage/methodology.md): it names
both live predecessors, attests the actual integrated whole-file digest from
`python3 scripts/mel_scopes.py native/tests/mock_provider.cpp`, and retains
the union of their affected IDs (25). It has `changes: []`. It modifies no
prior decisions, records, frozen inputs, source files, tests or validator.
No runtime qualification or new coverage credit is claimed.

## Validation and remaining gate blocker

- `python3 scripts/check_mel_api_coverage.py` passes with the join. The
  candidate ledger SHA-256 is
  `e6f18a65a4e403493983ebf47cc9b19b6fb856f38c7cda4699b6a8607d153304`.
  A scope audit also confirmed that all 30 prior task records are unchanged,
  only the one source checkpoint was added, and all 25 affected IDs were
  retained. Final-newline and source-integrity checks passed.
- `MEL_BASE=origin/main make check-mel-api-coverage-delta` fails (make exit 2).
  This is not a failure to validate the candidate: `mel_delta.baseline`
  resolves only the immutable task set present at the base commit, including
  its conflicting source tips, before it can project historical decisions.
  The exact-base delta is therefore unavailable with the current checker.
- A diagnostic `MEL_BASE=da0a1286a5ed8e7fecf2d4afc733d8bad4801d8e make
  check-mel-api-coverage-delta` passes, with the already merged #357 Python
  decisions and their interface roll-up as the only changes. This is not a
  substitute for the exact-main gate and must not be used to mark it passed.

These were the results for the evidence-only proposal `b1f8b64`, before
exact-base support. The failure and the older-base diagnostic remain recorded;
neither is a substitute for the exact-main qualification below.

## Exact-base reconciliation

The historical delta ordinarily resolves the task subset present at the base
and projects its decisions. Here the source fork fails `mel_changes.tip`
before the projection: the join is a *new* task and is correctly absent from
that subset. Neither an older base nor a choice of one source tip is valid.

`mel_reconciliation` is an explicit, reviewed exception for the one frozen
commit and tree in this note, not a switch to waive conflicting evidence.
It independently compares the two base records with their Git objects at
the original review commits and hashes those commits' source bytes. It
checks baseline source bytes, the same source in the candidate commit and
checkout, and the pinned blob of the existing join. It validates the source
graph to require the exact two conflicting live tips and the exact union of
25 affected IDs. The join must be source-only and single-scope. Additional
task records are not allowed in this repair.

The checker exports the exact base from Git without running its scripts,
adds only the pinned record and its evidence note to the temporary snapshot,
and runs the **full strict coverage validator** there. An unrelated fork,
stale source fingerprint, invalid decision or broken frozen input still
fails. The independently validated candidate ledger must equal that
reconstructed baseline ledger in full. The report still names the original
base, and ordinary validation and all other historical bases follow their
existing paths. No historical evidence, runtime inputs or CI definitions
were changed.

The integration tests use immutable Git objects and a synthetic hosted PR
merge with the exact two parents. They exercise a valid repair and reject a
wrong base/tree, changed record, wrong source digest, bad live-tip lists,
missing or extra affected IDs, extra scope or decision claims, unrelated task
records, and a stale unrelated source in the independent baseline snapshot.
