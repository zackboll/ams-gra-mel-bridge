# MEL-INTEGRATION-001 — Composable coverage evidence

## What failed

| Integration | Evidence failure |
| --- | --- |
| [#358](https://github.com/zackboll/ams-gra-mel-bridge/pull/358), then [#357](https://github.com/zackboll/ams-gra-mel-bridge/pull/357) | C2 detach fixtures and rich StackedImage header fixtures entered different C++ classes and helpers. Git produced `7af0f6b8317ee481348256798f097b17527d1ff4`, but the two `mock_provider.cpp#file` attestations forked from `irmel-ada-056`. Neither digest described the combined file. |
| [#359](https://github.com/zackboll/ams-gra-mel-bridge/pull/359) | The reviewed source-only join preserved both tips and all 25 affected IDs. The original delta still failed reconstructing the unrepaired first parent; #359 added an exact-object historical reconstruction for that event. |
| [#362](https://github.com/zackboll/ams-gra-mel-bridge/pull/362), then [#364](https://github.com/zackboll/ams-gra-mel-bridge/pull/364) | Shutdown thread accounting and typed Instrumentation test registration merged textually (`fd9b78a8ecb5286581f199700768d4a023392898`). Their CMake whole-file source tips disagreed: `native-qa-007-r2-retention` and `irmel-ada-056d`. |
| [#366](https://github.com/zackboll/ams-gra-mel-bridge/pull/366) | The merged enum audit owns the separate 11-ID CMake join, exact-base repair and three Rust representation decisions. This task preserves them without a replacement join or new coverage credit. |
| [#367](https://github.com/zackboll/ams-gra-mel-bridge/pull/367) | Its own Scheduling fixture registration can be reviewed on a candidate with a join, but its exact-main delta was blocked by the same pre-existing fork. The open proposal is not a baseline and is not amended by this task. |

MEL-COVERAGE-001/002 separated catalog, qualification and independently
owned decisions, then established append-only predecessor graphs and
lexical source scopes. MEL-PARALLEL-001/002 applied declaration inventories
and pinned migrations to Rust sys and Python ctypes and exports. The missing
piece was the remaining shared CMake, mock-provider, C header and private Ada
binding files whose live evidence still hashed the whole file.

## Design and compatibility

New checkpoints use the existing `(path, unit)` key and `affected` stable
IDs. Source scopes use bounded static extraction; they never configure
CMake, load a library, compile a binding or execute a historical script.
CMake registration groups carry lexical conditions, loop arguments and the
target census boundary. Shared setup remains separately checked. A mock
class includes its complete contents and owner; standalone helpers have
their own units, while shared macros, globals and unsupported subdivisions
remain in context. C and private Ada declarations include their defining
text, owner/linkage as applicable, and nearby documentation. Existing Rust
and Python declaration-closure rules do not change.

The pinned inventory derives from exact Git blobs whose whole-file hashes
already match the reviewed live tips. It binds the exact old task records,
the frozen file guards and every initial unit. The old graphs still resolve
normally. The new mechanism checks every scoped digest and requires a
task checkpoint for changed or new units; it does not regenerate or accept
fingerprints during validation. Same-unit replacement retains prior
affected IDs. Equal reviews can coexist, unequal tips fail. This changes
neither stable catalog IDs nor precedence for coverage decisions. Old
archives are checked under their original scope rules, including the
existing exact-object #359 and #366 historical reconstructions.

## Historical qualification

`PYTHONPATH=scripts python3 -W error -m unittest test_mel_composable_sources -v`
ran both historical pairs. The original unported trees failed at their
whole-file forks. In disposable exports, each lane's evidence was ported
using only its reviewed Git blob and the common reviewed ancestor. Both
`git merge-tree --write-tree` orders yielded the original integrated tree.
The lane-local records validated separately, then together in either lane
order, without a merge-time checkpoint or regenerated result hash.

| Replay | Common base | Integrated decisions and rollups | Ledger SHA-256 |
| --- | --- | --- | --- |
| #358 / #357 (mock provider) | `4dc0e5ba` | 6 exact events from both lanes; no denominator or exclusion changes | `e6f18a65a4e403493983ebf47cc9b19b6fb856f38c7cda4699b6a8607d153304` |
| #362 / #364 (CMake, C header, Ada binding) | `111f16f8` | 2 limitation events (native and Ada detach); no denominator or exclusion changes | `9ae4f2fd82985ea195997a282779a02978c4cff8ce6b01a2e1ecb260b6080525` |

The mock replay splits into two C2/Control class units and three Python
fixture units (common comms, StackedImage, and the common-metadata selector).
The CMake replay separates the Instrumentation target and registration
template from the QA shutdown setup, cases and census. An optional replay
of #367 at `dc902961d94408ee78496fcb71a7337a6d25e23e` identifies two new
Scheduling units and one changed existing common-metadata test template.
It does not attest the open PR's runtime or repair its historical base.

Negative controls reject changed or absent source, missing evidence,
different fingerprints on one unit, omitted affected IDs, duplicate or
unbalanced source identities, and edited, removed or novel legacy reviews
on an adopted path. Earlier Rust and Python dependency evidence and cell
conflict tests remain separate controls.

A disposable compatibility checkout on the corrected **proposal**
`080e95659639fe1bad731dff3e2abe7ee4a36b57` exercises the pinned inventory
without importing the proposal into this branch. Its exact-parent gate
(`MEL_BASE=080e95659639fe1bad731dff3e2abe7ee4a36b57 make check-mel-api-coverage-delta`)
passed with zero classification, qualification, limitation, denominator,
exclusion or regression changes; ledger SHA-256
`c9672c8c639480a2c2923a10cb0e8b8334a48a356ee408199a855b7afc9c2c6e`.
The focused exact-base reconciliation and native source-mutation controls
passed 8/8 on that compatibility checkout. The documentation-source policy
controls (`test_doc_source_integrity.py`, `pol002_source_tests.py`, and
`test_documentation_qualification_workflows.py` under Python warnings as
errors) passed 18/18, 18/18 and 15/15 respectively. This does not qualify
against merged main. Recovered compatibility logs also show that `make
test-policy` exited 0 (103 IR tests and 115 MEL tests, followed by all policy
groups), and pinned `make test-documentation-source` exited 0 in both
completed runs (11 tests each). Earlier failed attempts are not qualification.

## R1 — merged baseline and follow-on control

Production source inventory: merged #366 commit
`dbe14a9608d717b1c8dc273d62c0b61b5334ae08`, tree
`031ab65885e28ac5c4637e3d760439788c29a377`. The normal merge retains the
Rust facet validator, the original 11-ID CMake join and its exact-object
reconstruction, and the updated native retention fixture verbatim. No
historical review records, layer locks, bindings, runtime fixtures, or
hosted qualification workflows are changed relative to this baseline.

`python3 -W error scripts/check_mel_api_coverage.py` and
`MEL_BASE=origin/main make check-mel-api-coverage-delta` both passed on the
unmodified repaired main tree. The latter reported zero changes. The same
official gate comparing main to its first parent reproduced exactly #366's
three Rust representation changes, with no denominator, exclusion, or
regression changes. The inventory is reproducible with
`python3 scripts/freeze_mel_source_scopes.py`; its SHA-256 is
`84c1410c9b2e787d0ef172372c8ebf360adc0cc671361a7f80f0ad330b8cad41`.

The R1 follow-on control starts from repaired main with the checked inventory
installed. It creates two source-only proposals in a disposable repository:
separate C2 and Instrumentation CMake test registration units, each with a
lane-local checkpoint and no coverage decision. It validates each lane, then
validates both synthetic merge orders with the official baseline resolver and
strict checker. The control requires an identical ledger and unchanged #366
review records, no additional join, and rejection if a lane's checkpoint is
missing. These are lexical controls, not changed runtime tests or new runtime
qualification claims.

The full `make test-policy` passed (103 IR tests, 116 MEL tests, and all
remaining policy and documentation-control groups). Both historical replay
pairs reproduced the ledger hashes above. The follow-on control passed as
part of the full suite and independently under `python3 -W error -m unittest`.

Pinned `make test-documentation-source` passed all 11 source-epoch tests
with GNAT 16.1.0, GNATdoc 26.0.0, the pinned GPRbuild crate and enhancer
0.1.8, and Rustdoc 1.98.1. It ran from R1 commit `f35f052e`; the only
subsequent changes are the disposable Git test-helper fix and this task
note. The generated API Map was byte-identical in the source-epoch fixture
and a separate Git export after the test-helper fix. No local runtime or
sanitizer campaigns were started; hosted requirements remain unchanged.

The integrated worktree also passed the official exact-main delta: zero
changed declarations, regressions, denominator, exclusion, qualification or
limitation changes, and no new decision records. The ledger SHA-256 remains
`c9672c8c639480a2c2923a10cb0e8b8334a48a356ee408199a855b7afc9c2c6e`.
`python3 -W error scripts/check_doc_source_integrity.py`,
`python3 scripts/check_final_newlines.py`, `make check-ada-format`, and
`git diff --check origin/main` passed. GNATformat reports the existing
source-less native import GPR warning; no Ada files are changed.

## Limits

The inventory is lexical source evidence, not transitive dependency or
runtime proof for CMake, C++ fixtures, the C ABI or Ada. Exact compiler,
ABI, layout and runtime checks remain mandatory where they already apply.
Shared registration helpers, common context, tests spanning several units,
and genuinely overlapping class or signature changes still require review.
New language forms, removals or ownership moves may need an explicit
migration. No production code, public binding, test fixture or hosted policy
is part of this task.
