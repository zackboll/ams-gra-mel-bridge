# MEL-COVERAGE-REPAIR — IR ABI probe evidence lineage

## Failure and reviewed source

Broken main is `d77d396d0875b61066d1ae6a706c4d5d0dbfab64`, tree
`de863207b6af1cb0ecc79201028a3b1f0f65b106`. On that clean commit,
`python3 -W error scripts/check_mel_api_coverage.py` (exit 1) and
`MEL_BASE=origin/main make check-mel-api-coverage-delta` (exit 2) reported:

```text
contradictory evidence for ('python/tests/abi_probe_ir.c', 'main'): ['irmel-ada-070', 'py-mel-054-imaging-enum-audit']
```

Both reviews follow `irmel-ada-069` for this unit. #412 (Python) landed
before #411 (Ada); Git integrated both changes, but landing order cannot turn
one review into a successor to the other. Each record matches its originating
Git object's `main` scope with the production scope extractor:

| Record | Originating commit | `main` scope SHA-256 | Affected IDs |
| --- | --- | --- | ---: |
| `irmel-ada-070` | `4a65f78137d236fccbcb1cd88d806da83ef8755a` | `831336175bef2d99d0a3c059735c4bd9942f6c45c002b5fba4ca6d6d43714362` | 23 |
| `py-mel-054-imaging-enum-audit` | `f81ece431913f3105a1a1040489254fd57f5658f` | `1e17994016420e7de0fdc1936aaf34adf81e5488cbf6b0a4212e5be2c45e6a60` | 25 |
| Integrated main | `d77d396d0875b61066d1ae6a706c4d5d0dbfab64` | `b55aa943d3a42846e5ed1b01dbec7d65e39a81e77df2d0fbbdc181e24c717291` | 29 (union) |

Joining only the C scope exposed a second fork between the same records,
also following `irmel-ada-069`, in `python/tests/test_abi_ir.py`, unit
`AbiTests.test_ctypes_declarations_match_compiled_ir_header`. Both recorded
digests match that unit at the same origin commits:

| Record | Python comparison scope SHA-256 | Affected IDs |
| --- | --- | ---: |
| `irmel-ada-070` | `c2011b4dafb7533b5a40b624064018a04cdea4a249762a782fdd1c0632fa1c71` | 22 |
| `py-mel-054-imaging-enum-audit` | `073e84dc926b1638a69acff67933e47ef19d2e7faa879f398002c6963cb69c3c` | 24 |
| Integrated main | `a3e43e077028025add285378153d190552c54f996969b676bf228ec4bfc4b5a6` | 28 (union) |

`git merge-tree --write-tree HEAD^1 HEAD^2` on broken main reproduces its
tree. For both ABI test files, the zero-context diff against each landing parent
has the same stable patch ID as the other parent's diff from their shared merge base
`3112ba704a4cc6e77c2be2fe1d8de6a4269ce487`. The probe retains the Track v2
signature check and four selection constants, and the Python imaging carrier
static asserts and added pixel/band constants. The ctypes comparison retains
both sets of constants, and the separate Track signature comparison retains
`open_v2`. The C probe `@context` checkpoint already matches main and remains
untouched.

## Repair and boundaries

The [source-only successor](coverage/changes/python/ir/mel-coverage-abi-probe-lineage.json)
names both tips for each scope, retains their exact 29- and 28-ID unions, and
makes no decision claims (`changes: []`). Both original records, mappings,
classifications, and all production and ABI test source bytes are unchanged.

After both source joins made the current-tree check pass, the ordinary delta
still failed on the C probe conflict in the immutable baseline (make exit 2).
The historical delta follows the pinned exact-base procedure from
[MEL-COVERAGE-MOCK-PROVIDER](mel-coverage-mock-provider-lineage.md): export the
exact broken commit, add only the pinned successor and its evidence note to
the export, and run the normal strict checker on that export. This baseline
already uses scoped evidence, so the pre-adoption compatibility mode is not
used. The resulting ledger must equal the strictly validated candidate ledger
in full. The report names the real historical base; no older base, substituted
decision, skipped check, rewritten historical record, or generated report
enters the change.

## Documentation failure

The [main documentation job](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/52900396216/job/163773630268)
reported `Documentation pipeline failed (Invalid)`, also seen on #413.
Calling `source_epoch.coverage_guide` on the unchanged source reproduced the
the exact contradictory-evidence traceback under `coverage.validate`, before
renderer generation. The repair changes neither the documentation pipeline
nor its validation policy. Hosted documentation checks still have to pass.

The non-deploying resize workflow is distinct from publication: its first
post-repair push still selects the broken `before` commit as the resize
baseline and rebuilds it with baseline-owned tools. It cannot rebuild that
unchanged commit. The existing manual resize dispatch can qualify the repaired
main commit against an explicitly selected, valid ancestor; it does not make
the original push run a pass. Later pushes can use the repaired baseline.

## Focused validation

- Five focused evidence controls passed: the three `ExactIrProbeBase` tests,
  Python migration predecessor/affected-ID preservation, and complete enum
  evidence validation (`python3 -W error -m unittest`, with `PYTHONPATH=scripts`).
- `make check-mel-api-coverage-current` passed. The exact-source delta
  (`MEL_BASE=origin/main make check-mel-api-coverage-delta`) passed with zero
  transitions and unchanged denominators and qualification counts. It reported
  candidate ledger SHA-256 `e487a2234f851617308d8b49a993f1f2aa21c5ac62919e456023bca2444f426f`.
- `make generate-mel-api-coverage` and byte-for-byte verification with
  `check_mel_api_coverage.compare` passed for all ten reports. Source integrity,
  final newlines, and `git diff --check` passed. No generated report is tracked.
- `source_epoch.export_publication` generated the API Map successfully from
  the repaired Git tree in a disposable directory. This checks the stage that
  reproduced the failure, not the full documentation build.
- Integrated acceptance is reserved for hosted CI; no full local qualification,
  unrelated native rebuild, or language test rerun was performed.
