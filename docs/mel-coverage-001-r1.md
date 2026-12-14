# MEL-COVERAGE-001-R1 — PR 320 qualification ledger

**Merge hold.** Independent technical re-review and final hosted results required.
The PR records the delivery commit/tree and GitHub integration check separately:
a committed file cannot contain the hash of its own tree. Local documentation is
not deployable. No provider, hardware, formal proof or certification claim.

## Provenance

| Checkpoint | Commit | Tree |
|---|---|---|
| Reviewed branch, unchanged at start | `02e4107fba0fd8c401c13865c2b2612c432aac86` | `2dbe2fcbf0f68ab707dbff0488973c1116af7ae9` |
| Previous main | `eade866aaf90fadd47d5c6ee6db118eda83b7fe8` | `a5b774e7eb45af0f92e846afdba14bac8c3265cc` |
| Main after #319 | `eaed8168faf7d1e5980961991b76dc9ff8918ffb` | `87b12f605f039346bc9a85247b96c0282789e8c2` |
| Fetched main after #321 | `dae32c3c2c606d127b092c41a8605d037915d080` | `6f93c942a510b524612f963f59ed14dcccf6949d` |
| Reconciled PR | `3ba25b17032278b8be3a09ac12eaf33d6418052f` | `8d35a3c34937491f15256b33822890c5b64ca9d7` |
| R1 implementation | `052a797719252ced3f0d8970a035c1964ebe30a1` | `9359758985b6cc24fb47d11bb25ca29ed4e64ab8` |

`git fetch origin main` and `git merge --no-edit origin/main` in the existing
`feature/mel-coverage-001` worktree. No intervening feature commits. #319 adds
the two LOS3D registrations and seven value IDs (AbsoluteReferencePoint,
AzElAnglePair, AzElUncertainty, LOS3D_KinematicsType, LOS3D_OrientationCovariance,
ReferenceFrame, RelativeSlantRangeLOS3D); Rust and Python have only raw mirrors.
#321 adds one tested Rust Instrumentation communications exposure, not a new call.
No change relative to reconciled main in production, vendored headers, upstream
pins, or the authoritative IR/Ada inventories and reports.

## Reconciliation with the [original delivery](mel-coverage-001-inventory.md)

Each cell shows original → R1 complete/applicable, not a measure of run-time use.

| Metric | Native | Ada | Rust | Python |
|---|---|---|---|---|
| Common representations | 65→65/66 | 65→65/66 | 57→5/66 | 65→5/66 |
| IR operations | 72→74/84 | 72→74/84 | 46→46/84 | 56→56/84 |
| IR representations | 104→110/117 | 104→110/117 | 72→7/117 | 93→9/117 |
| RF operations | 65/226→65/227 | 65/226→65/227 | 24/226→24/227 | 2/226→2/227 |
| RF representations | 39→14/137 | 39→14/137 | 4→4/137 | 0→0/137 |
| IR inherited | 56→56/56 | 56→56/56 | 42→43/56 | 35→35/56 |
| RF inherited | 12→12/84 | 12→12/84 | 3→3/84 | 1→1/84 |

Common has no applicable standalone operations. Acquisition remains 2/10 per
layer. Unique operations: Ada 137/310 → 139/311; Rust 70/310 → 70/311;
Python 58/310 → 58/311. Combined 265/930 → **267/933**, all-language parity
39/310 → **39/311**, combined representations 499/960 → **219/960**.
Native-complete operation gaps: Ada 0, Rust 67→69, Python 79→81. Native
operation rollups now independently show C2, Image and StackedImage complete
for counted calls; this does not promote historical Ada owner assessments.
See the [dashboard](https://github.com/zackboll/ams-gra-mel-bridge/blob/008d4df337ecf137f2ca3c4f4ecba044f4800765/docs/coverage/summary.md), [counts](https://github.com/zackboll/ams-gra-mel-bridge/blob/008d4df337ecf137f2ca3c4f4ecba044f4800765/docs/coverage/aggregates.json)
and [exact events](coverage/history/mel-coverage-001-r1.json). The latter
is a review submission, not a claim of independent approval.

## Findings and boundaries

**P1-A.** The [method](coverage/methodology.md) separates current-file validation
from the Git integration diff. Bootstrap verifies the proposed merge and both
event parents, compares with merged main and checks for lost head changes.
Post-merge pushes use the previous first-parent baseline. Shallow/missing history
fails closed. The original PR ledger is the *comparison reference only* for the
initial adoption at the exact pre-inventory main above. No assertion that main
already had these counts. A different base before adoption needs explicit review.
856 exact layer/catalog events including 313 representation reductions, one
denominator/exclusion correction, 341 qualification and 833 limitation changes
(overlapping counts). One previously unverified inherited promotion. No operation
regressions. Limit changes include surfacing existing IR restrictions. Every event
requires matching before/after evidence, not just new lock bytes.

**P1-B.** Type-specific review joins operation, actual C/public projection,
conversion and test evidence to the pinned member IDs. Native/Ada each have
1,721 audited facets (1,698 represented, 21 exclusive bounds, one inaccessible
and one partial); Rust 124 and Python 120 represented. Reuse the original IR
getter audit; correct the Return path to `send(BIT_Command)` rather than a mode
result. TempPoint's inaccessible error limits NUC_TempData to partial on both
native and Ada, so the IR net increase is six each. No change to operation
qualification follows automatically from a value classification.

Withdraw 25 RF native and 25 Ada, 117 Rust and 144 Python representation credits
to unverified: carrier/profile links alone do not establish all facets. This is
not evidence of absent functionality. Common retained in Rust/Python: About,
Euler, FaultData, ForeignKey and NameValuePair. IR retained in both: the comms
report, ExecuteTaskAck, ForwardRightDown, RowCol, OpticalDistortionMap,
Quaternion and LineOfSightQuaternion. Python also has RequestSystemTrackData and
Uncertainty. RF Rust retains FaceID, Frequency, FrequencyRange and JobDataFormat
via the actual RFMFAInfo getters, not merely `getRFMFAInfo()`. Native/Ada retain
those and ten reviewed scalar/pair projections. Unverified totals native/Ada 82
each, Rust 263, Python 264. Further type-by-type audits can restore justified
credit. Human review of conversions, units, lifetime and failure semantics remains
necessary; matching a declaration, projection and regression is not a semantic proof.

**P2-A.** Source/test dependencies are explicit per layer, not a glob of all
future modules. Original historical IR source hashes are not current locks; the
R1 checkpoints include current referenced sources, tests and helper paths.
144 native, 168 Ada, 81 Rust and 106 Python paths. This deliberately retains
large reviewed surfaces where dependencies are shared, notably Python. Hashing
is file-level, so changing a reviewed helper or formatting requires rechecking
that layer. No shared language anchor. Task-specific transition records compose;
aggregate files remain committed and may conflict. Resolve inputs and regenerate,
never merge numbers manually. Parallel qualification used isolated copies of the
same reviewed evidence, not three actual feature implementations.

**P2-B.** Native decisions are owned separately, reusing definitions, exports
and C tests by exact ID. Safe complete needs adequate native support for an FFI
path; the reverse is not implied. Raw declarations do not count. The fixtures
exercise complete native with partial and absent Ada, reject insufficient native
support and distinguish pure value contracts. No fabricated production credit.

## RF cross-check

At `762ce84c5555dd0f3ea66f36b321fecf8839b89f` (tree
`f5b9d4a8601cae5639785bad7d3d2f1f8b3d9ae8`), 105 headers, 195 definitions
(120 classes, 48 aliases, 27 enums), 282 calls, 84 inherited exposures and 137
values confirmed. Applicable operations **226 → 227**: restore
`rf:operation:ams::iface::rfmel::RFFactory::loadRegistry(std::string_view)`
as missing, unspecified requirement. The public file-to-ID setup is distinct
from the registry's internal library/symbol handling. Remaining exclusions:
44 destructors, four exception `what` methods and seven storage/registry helpers.
Six pointer contracts, six static config factories and six registry factories
are different public contracts for six families. Count each once, not also as
pointer data. VADB Load is separate. Keep 17 registrations with their callback
signatures, concrete SubsystemConfiguration as a value as well as its two virtual
getters, overrides instead of duplicate exposures, and no extra operation for
ordinary inline value helpers. No multihop interface chain at this pin; synthetic
tests exercise transitive traversal and override stopping. UCI, EndpointFail and
VirtualApertureFailReason remain unresolved; Math, Boost and VITA are dependencies,
not additional MEL declarations.

`python3 scripts/rf_catalog.py /home/zboll/git/squall/ams-interfaces/rf-mel /tmp/melr1/rf`
then `diff -rq /tmp/melr1/rf docs/coverage/upstream`: identical. An all-header
probe failed on missing `boost/dll.hpp`. `python3 scripts/mel_rf_audit.py` passed
with Clang 19.1.7: 103 headers, 194 definitions including scoped enums and aliases,
270 method signatures and six public fields. Only VADB Load and VirtualApertureDatabase
headers excluded from Clang. Five database methods, Load and the six callable
aliases account for the 12 other operations; source checks remain mandatory for
all 105. Normalize namespace spelling and `PointingType const&` for comparison.
Not an all-header compile, arbitrary C++ parser, or external ABI qualification.

## Local commands and results

From `/home/zboll/git/ams-mel-coverage-001` (logs under `/tmp/melr1`):

- `make check` initially caught a missing final newline in a new script; after
  correction passed isolation, 17 shutdown cases, 1,367 native tests, formatting,
  102 IR controls, Ada smoke and public examples. `make check-ir-api-coverage`
  also passed independently. `make check-ada-docs-changed` inspected zero changed
  public declarations. `python3 scripts/check_doc_source_integrity.py` passed
  825 vendor files/eight workflows; `python3 scripts/check_final_newlines.py`
  and `git diff --check origin/main...HEAD` passed.
- `make test-rust test-python`: native 1,367; Rust 1,114 passed, 18 ignored;
  Python 1,259 passed. With `AMS_MEL_NATIVE_LIB_DIR=$PWD/native/build-tests/lib`,
  `cargo check --manifest-path rust/Cargo.toml --workspace --all-targets`,
  `cargo clippy --manifest-path rust/Cargo.toml --workspace --all-targets -- -D warnings`
  and `cargo fmt --manifest-path rust/Cargo.toml --all -- --check` passed.
  `AMS_MEL_NATIVE_LIB="$PWD/native/build/lib/libams_mel_c.so.0" python3 scripts/qualify_python_reference.py`
  passed: 273 exports, 249 methods, 41 properties.
- `make test-policy` passed 484 tests including `make check-mel-api-coverage`.
  `make test-mel-api-coverage` passed 36 controls including the independent
  recount of 120 groups. For parallel qualification run
  `PYTHONPATH=scripts python3 -W error -m unittest test_mel_transitions.Integration.test_parallel_orders_and_refreshed_regressions -v`.
  With refreshed locks, isolated withdrawals of Ada DataPipe associateEndpoint,
  Rust RFMFAInfo containsOpenAdditions and Python commandState compose in all
  six orders, 267→266→265→264/933, byte-identical combined reports. Rejected
  lost and contradictory decisions, stale reports, unreviewed mixed deltas,
  broken native dependencies, bad fields/alternatives, unrelated carriers,
  incomplete inheritance and incorrect Git baselines. Restoration uses real
  original evidence, not synthetic gains in committed counts.
- `make generate-mel-api-coverage` and `MEL_BASE=origin/main make check-mel-api-coverage-delta`
  twice: identical SHA-256 across six reports, API Map and both delta outputs.
  Ledger `50fde13b1786a3f9ec23c506b11c813ffda2fe4c7bae65a68f662889c27976e5`.
  Transition validation rejected missing records before reconciliation.
- `git archive origin/main native | tar -xC /tmp/melr1/base` followed by
  `sh native/scripts/build.sh` there. Sorted `nm -D --defined-only` names with
  `@@AMS_MEL_0.1` on both production builds: **370/370**, SHA-256
  `105bba8633dd3b98bf638ce461f137073a3e5f31c6bb6fcd738ff22766d671b4`;
  `readelf -d` SONAME `libams_mel_c.so.0`. Five new exports versus 365 are
  entirely #319; **R1 ABI delta zero**.
- Pinned documentation build and independent verification passed on the R1
  implementation commit. 3,374 sealed files; 125 informational GNATdoc warnings;
  API Map checked in published output. Manifest SHA-256
  `1ab01febe49994fcb83db9780fb719835f623246050fcee24b838f719ce4d574`.
  Reproduce with a fresh output directory and the existing pinned environments:

```sh
export GNATDOC_PREFIX="$PWD/.doc-tools/gnatdoc-26.0.0" DOC_PYTHON="$PWD/.doc-tools/mel001-enhancer/bin/python"
export OUT="$PWD/.doc-tools/melr1-inventory"
alr -n -s "$PWD/.doc-tools/settings" -C docs/toolchain exec -- sh -ec '
  cd ../..
  "$DOC_PYTHON" docs/tools/docs_ci.py build --gnatdoc-prefix "$GNATDOC_PREFIX" --directory "$OUT"
  "$DOC_PYTHON" docs/tools/docs_ci.py verify --gnatdoc-prefix "$GNATDOC_PREFIX" --directory "$OUT" --manifest-sha "$(sha256sum "$OUT/manifest.json" |cut -d" " -f1)"'
```
