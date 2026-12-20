# MEL-COVERAGE-003 — reconcile native CMake coverage evidence

## Baseline and reviewed inputs

Starting and incorporated main: `9b078ec6204786c38ef1fff1444beffc30eec4ae`,
tree `6fd684fde932db83b8021e93b0bc3ccf2cdd4f06`. PR #365 was already merged.
No open PR or subsequent main commit repaired this conflict at preflight.
On a clean checkout of this main, `python3 scripts/check_mel_api_coverage.py`
exited 1 and `MEL_BASE=origin/main make check-mel-api-coverage-delta` exited 2.
Both reported contradictory evidence for `('native/CMakeLists.txt', 'file')`
with live tips `irmel-ada-056d` and `native-qa-007-r2-retention`.

| Record | Originating commit | Checkpoint predecessor | Recorded SHA-256 |
| --- | --- | --- | --- |
| [irmel-ada-056d](coverage/changes/ada/ir/irmel-ada-056d.json) | `99f91394ee6bb41d0ca03d55d7736bdc8135e370` | `irmel-ada-056c` | `84a228146111acd054c885d0dea44c6b36f4409fd98d7baeb395e4bcac9a6f63` |
| [native-qa-007-r2-retention](coverage/changes/native/common/native-qa-007-r2-retention.json) | `a745e2dde676aba9b0fb00db70a17323dff60df7` | `native-qa-007` | `460b036abf4930f133a21d21129a690ac9fc8420262cb1ed82a5ab4ebdbd7f6d` |

Both origin commits contain the recorded CMake bytes. The graph forks at
`irmel-ada-056c`: `native-qa-007` follows it, but `irmel-ada-056d` does not
follow either Native QA checkpoint. PR #362 landed before #364. Git reports
their landing-side merge base as `111f16f83c82def1054195770ec60afc9e60950b`;
`git merge-tree --write-tree 849e12b^1 849e12b^2` reproduces the exact #364
tree `fd9b78a8ecb5286581f199700768d4a023392898`. The Instrumentation patch
is identical relative to #364's first parent; relative to its second parent,
the integrated CMake file contains the full #362 delta, including its earlier
shutdown worker scenarios, the seven wrapper cases, and the retained-provider
scenario include. The Instrumentation executable and its 24 registrations
are retained. Current main still has that exact integrated CMake blob
`fc762986ba676263be6df0af047d6ae49ca5bee0`, SHA-256
`2a70222fea469a4f944307cbcee14a134c878f21f475a043f9090a814d194ce0`
(`python3 scripts/mel_scopes.py native/CMakeLists.txt`).

## Reconciliation

The [source-only record](coverage/changes/native/common/mel-coverage-003-cmake-lineage-repair.json)
names both live predecessors and the actual merged file digest. Both
predecessors name the same 11 affected IDs; the record reproduces that exact
union: Buffer address, image address and release; Channel disable and enable;
Control attach and detach; ImageChannel CandidateObjectPreProcMessage callback;
and the CandidateObjectPreProcMessage, HotRegion and HotRegionTypeEnum types.
The historical records and hashes are untouched. The join carries no decision
entries and changes no production source, CMake, public ABI input, language
binding, fixture, pin, workflow or validator. Previous runtime evidence is
limited to the source and profiles actually tested by those tasks.

The [#359 precedent](mel-coverage-mock-provider-lineage.md) validates an
independently exported exact baseline with only its reviewed source join and
evidence note added. Its stock exact-base exception is pinned to that one
earlier repair; it is not a general way to opt a new record into the hosted
delta check. A comparison with the source join applied to an archived baseline
must be reported separately from ordinary delta validation of unchanged main.
