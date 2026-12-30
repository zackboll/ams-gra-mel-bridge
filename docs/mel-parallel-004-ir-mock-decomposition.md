# MEL-PARALLEL-004 — Independent IR mock-provider development

Baseline: `02fe3406d64c4ca61343482d6bcd02efee45eb1f` (PR #404), tree
`13f5b24c940cb83810bba300de54ed2011b949fa`. The two open PRs at intake
were #403 (selective Image metadata) and #388 (BufferFlag). This pilot
changes neither feature area nor any production source or public interface.

Refreshed baseline: `866d0b26eeb0e61c69cd536c6e290473dd3e5cee` (PR #403),
tree `0f700ea8d8fc9fb0d83cc094469c823871c1337b`. The ordinary integration
merge `1ac12e22c34ca50896b5e09ed26dc4fe149c6ff3` (tree
`8e5332c0ec34a08572c4f2156e29f060d39af029`) has no textual or coverage
conflict. #403's Image changes are inherited from main, not included in
this task's diff. The open #405 StackedImage work did not touch the mock.

## Family and runtime boundary

`native/tests/mock_ir/health_status.inc` owns `MockHealthStatusChannel`,
the Health-only rich MFA, subsystem and security payloads, and the LFStatus
delivery route and its exported `mock_emit_lf` test control. The literal
include follows the C2 callback macro teardown, before Instrumentation,
inside the original anonymous namespace. It is not a header or another
compiled source. CMake still builds one `libmock_ir_provider.so` from one
translation unit. The LF delivery function object has its original static
storage, initialization and destruction order; this refactor does not
extend the scenarios in which it is safe to use.

The class consumes `MockRouteOwner` and the owning Control's route table,
`MockCommonComms`, `MockNuc`, `ApplicationRegistration`, the shared BIT
payload builder, ready/held request helpers and their completion gate/worker
controls. Shared reentry, callback barriers, lifecycle and logging helpers
remain in the parent. Health-specific callback storage, producer join,
registration behavior and barrier calls move only as part of the class.
`MockControl` still constructs the same concrete channel, binds routes and
uses the same dynamic type checks on detach. No factory or control signature,
provider reference, lock, owner, admission rule or callback lifetime changed.

## Evidence

`python3 scripts/mel_scopes.py native/tests/mock_provider.cpp` interprets
only the fixed literal include. The fragment is read by the repository
source reader, not by resolving a C++ include search path. Its declarations
are parsed in the parent's lexical scope; they retain their existing path,
identity and digest. The literal directive and the existing `emit_lf` global
remain in `@mock-context`. No other global, directive, linkage/namespace
wrapper or source-location construct is accepted in the fragment. The
pilot fixes the top-level declaration set and order because scoped body
digests alone do not detect initialization-order changes. Extend fixture
scenarios and helpers inside the class; a new file-scope declaration or
include site requires explicit extractor review. The legacy inline layout
remains readable for historical validation.

Of 216 source units, 215 are identical. The sole
[source-only migration record](coverage/changes/native/ir/mel-parallel-004-ir-mock-decomposition.json)
advances `@mock-context` from `native-qa-008` and carries forward its affected
IDs. No frozen record, decision, exclusion or denominator changed.

## Source and binary comparison

Replacing the single include directive with the exact 214 fragment lines
reconstructs the baseline Git blob byte for byte (SHA-256
`b29415bbca1795afa466b8cacdc1c832680c5c6e5a960cd49de562e5f2d262a6`).
That comparison preserves every declaration, token, comment and ordering
boundary. Independent GCC `-E -P` output matched with only the absolute
checkout paths normalized (SHA-256
`3003324161d7308fd32fa2459a0309ee4fe3263e55b9d168d87809fd7e1e70c9`).
The shared file shrank from 9,650 to 9,437 lines (213 lines, 2.2%).
On refreshed main it shrank from 9,666 to 9,453 lines. Reconstructing the
refreshed blob again matched byte-for-byte (SHA-256
`bce14a4bbd2d7e26fafe70fbb53b248dad2503d38d9c6e13c5a6142b1d08b973`), with
the same 215 unchanged units and the same one context successor.

GCC Debug mock DSOs have the same 4,113 defined dynamic symbols (including
symbol types, mangled C++ signatures, all mock controls and the
`getAPI_Manager`, `getControl` and `getBuffer` factories), `DT_NEEDED` list
and SONAME `libmock_ir_provider.so`. Exact preprocessed declarations and
DWARF inspection confirm the unmangled factory and `mock_emit_lf`
signatures. `.text`, `.init_array` and `.fini_array` are byte-identical.
After removing debug information and the derived GNU build ID from
**copies**, the entire mock DSOs match (SHA-256
`ed07a7cfd1798e44e0887842ce442d14209af11391325824658be10c6b6de3c3`).
The original Debug binaries retain their different file/line tables and
build IDs; no runtime artifact was stripped for testing.

Independent tests-disabled GCC Release facade builds match byte-for-byte
(`cmp` 0, SHA-256 `8c655d1747a96ca7e32c7431be8151dc1e69f807cf84d54905aa628fd808b7d0`).
Both have 405 `AMS_MEL_0.1` exports, SONAME `libams_mel_c.so.0`, and no
test exports or RPATH/RUNPATH. The production sources, public headers,
export map, CMake entry point and vendor inputs are untouched.

## Independent development proof

In a disposable shared clone from decomposition commit
`c6837c723b67ab922b56607d7224f8498c186108`, A adds a new LFStatus delivery
scenario in the fragment. It checks the exact two queued snapshots, no
third event, parent-first shutdown, actual unload and the stopped queue.
B adds a Track capability exception only after Enable in the original
parent source. It checks the exact diagnostic, no published failed owner,
continued validity of the prior snapshot, and parent-first teardown.
Each branch has a C11 regression, its own CTest registration and its own
source-only evidence record. Neither revalidates the other's units or
changes shared mock context. Neither branch is delivered.

| Disposable branch or ordinary merge (`--no-edit --no-ff`) | Commit | Tree |
| --- | --- | --- |
| A: Health/LFStatus | `b7bb6090b2d94d27b12b38cbbb02016aa5532f6b` | `d19572fd9cf1333311958520baa6db5d91bcba49` |
| B: Track | `9c22a3229881081567ef20e27dc0a88ad138118d` | `d8015dff6dbf8267a19ae1ac09d391045a60756d` |
| Health then Track | `6c2b190ff2fbda566ede4313d0cd87e0dcb5cb8d` | `4963b223af1eddbe2873853fb09aaf438dcc9402` |
| Track then Health | `2d6aad9b56eb481dba4433ea3fc3fb2835b89b41` | `4963b223af1eddbe2873853fb09aaf438dcc9402` |

Both orders passed `ctest -R '^(ir_lf_status_pilot|ir_track_foundation_pilot)$'`
(2/2) and strict coverage generation (`scripts/check_mel_api_coverage.py
--write`); all ten generated reports, including `evidence.json`, matched.
No merge or evidence reconciliation was needed. The unchanged-main mock
substituted in the disposable build failed both new assertions (CTest 8);
the merged mock was restored afterward.

The proof was replayed from the final implementation/policy checkpoint
`599957fd9eaed859ea25ca40f4ded4706a56b214`, tree
`bc9fc8c05605f7e48f734bf7cb48dfe19e9154c6`. That replay checks the updated
validator and reuses the two corresponding native builds only after proving
that each build's entire `native/` CMake source tree is identical.

| Replay branch or merge | Commit | Tree |
| --- | --- | --- |
| A | `f86e1707acbf45334c99b8d4cf841239e2ae7572` | `3de55a16f4f95319a59ec15e34ec166fe0263be8` |
| B | `abd769b58a924248c2489270567674aaa8db96d0` | `cefc01996aba6a4677b266b8653ca47e4ce370fc` |
| Health then Track | `ca11bfaef1082ec3ce8eb42f92ff66ff28ee3ff1` | `f83d0ac74b995b570ef4b518f3399d36e290b893` |
| Track then Health | `0b12461e2586efa0e7f4766c1d112e6aea0c7e9d` | `f83d0ac74b995b570ef4b518f3399d36e290b893` |

The replay again passed 2/2 in both orders, matched all ten reports, and
rejected all twelve evidence mutations. The subsequent Image-only main
integration also merged ordinarily and did not touch either pilot unit.

The production coverage validator rejected the following controls on a
disposable merged tree. The fast extractor tests also cover these include
rules without requiring native compilation.

| Mutation | Rejection |
| --- | --- |
| Absent fragment file, absent include, or missing class in the fragment | Missing evidence path, missing historical scope identities, or missing HealthStatus implementation, respectively. |
| Duplicate class in the fragment or duplicate `mock_emit_lf` in the parent | Duplicate fragment declaration or ambiguous whole-TU identity. |
| Change an LF delivery index without review or alter the recorded class digest | `mock:namespace.MockHealthStatusChannel` requires review. |
| Duplicate, rename or move the include | Duplicate, unsupported or misplaced include, respectively. |
| Add `#line`, a nested include, `__FILE__`, or a new global in the fragment | Unsupported directive, source context or non-family residue. |
| Add an unreviewed shared static-storage variable to the parent | `@mock-context` requires review. |

## Initial local qualification (PR #404 baseline)

Local artifacts are under `build/parallel-004/` in the task worktree.
Qualification used GCC 14.2 and Clang 19.1.7, separate Ninja build trees,
bounded compiler/CTest concurrency, and durable user services. Commands
below are relative to the appropriate source or build tree.

| Gate | Result |
| --- | --- |
| `CMAKE_GENERATOR=Ninja CTEST_PARALLEL_LEVEL=6 make test-build-isolation` | PASS: full GCC Debug suite 1,683/1,683; both build orders, failpoint separation and tests-disabled Debug shutdown 25/25. Baseline and candidate CTest names, commands and properties match after path normalization and omission of backtrace offsets. |
| Baseline and candidate GCC Debug focused CTest | 38/38 each; Health metadata registration and non-quiescing delivery, all six LFStatus cases, KeepAlive/Comms, Health buffer registration, Enable/Disable/detach, parent-first closure, independent graphs and actual provider unload. |
| Baseline and candidate Release tests-disabled `ctest` (ordinary and QA-012 `nopidfd 22`) | 25/25 per build per path, including LF reentry and refusal; the fallback is forced on the host kernel, not an older-kernel test. |
| `make -o test-native test-ada` | PASS: full smoke and examples, including Health/LFStatus and shared Channel. The test DSO was rebuilt and the CMake production/test trees stayed separate. |
| `alr -n -C ada build`; `alr -n -C ada/tests run` | PASS in an independent checkout and task-local pinned settings. |
| `make -o test-native test-rust` | PASS with offline Cargo: 1,242 passed, 22 ignored, no failures, including doctests. |
| `make -o test-native test-python` | PASS: all 1,520 tests and byte-compilation. |
| `make check-ada-format`; `make check-ada-docs-changed` | PASS; zero public Ada declarations affected. |
| `MEL_BASE=02fe3406d64c4ca61343482d6bcd02efee45eb1f make qualify-mel-api-coverage` | PASS: strict evidence, history-aware exact-main delta and ten generated reports; nine are byte-identical to main and `evidence.json` adds only the migration. All 56 groups retain their totals and qualification; zero decision changes. Delta SHA-256 `195cdacff0aa50ac7aab4c94648fa01dd339fc2f4db51a6e7f461e2700973fa6`. |

The focused sanitizer selection uses the same 38 cases, with fresh artifacts
on baseline and candidate. CMake uses `AMS_MEL_TEST_SANITIZER` with
`-O0 -g1`; ASan enables LSan and ASan/TSan use process-local `setarch -R`.
Runtime settings match QA-012 (`halt_on_error=1`, UBSan stack traces).
The full-evidence validator works from each exact selected inventory, JUnit
and raw CTest status. Each of GCC and Clang ASan/LSan, UBSan and TSan
passed 38/38 on both baseline and candidate (456 executions total; no
failures, skips or omissions; raw CTest and validator both 0 in every lane).
No assertions, timeouts, suppressions or graph
retention policies changed. This is not a new full sanitizer campaign; all
[QA-012 limitations](native-qa-012-final-sanitizer-qualification.md) remain
in force, including findings outside this selection. No real provider,
hardware or platform beyond this Linux host was qualified.

The first repository policy attempt stopped on missing final newlines in
the new evidence files. After correction, the adversarial native transition
fixture failed before it reached its intended `ir_health.cpp` mutation:
it copied the parent file but not its now-required private fragment. The
fixture's source inventory now includes the fragment, and the original
mutation assertion passes unchanged. No coverage validation was bypassed.
The initial pinned documentation invocation correctly rejected an older
enhancer installation. A fresh artifact using the pinned enhancer 0.1.8,
GNATdoc 26.0.0, GNAT 16.1.0 and Rustdoc 1.98.1 built successfully at
`cb86af8160f1821ff1b260f82dd07b15a29ec77b`; that artifact is not a
documentation attestation for the delivered tree.

## Refreshed-main qualification

PR #403 changed common build inputs: the shared IR mock, facade and
language bindings. Initial results above are retained against their frozen
tree, not used to attest to the integrated binaries. Refreshed logs,
artifacts and JUnit files are under `build/parallel-004/refreshed/`.

`MEL_BASE=866d0b26eeb0e61c69cd536c6e290473dd3e5cee make
qualify-mel-api-coverage` passed against the refreshed base. All 56 groups
are unchanged, with zero decision, qualification, denominator or exclusion
changes. The only added task is the source-context successor. Delta SHA-256:
`1b3408ff416f0442edc1b98e8af0db69ad09506024ca5cb841cb8652ab0ba9b0`.
Nine generated reports match refreshed main; `evidence.json` differs only
by the new record. The two refreshed GCC Debug mock DSOs still have 4,113
defined dynamic symbols, the original SONAME and dependencies, and equal
copies after debug sections and the build ID are removed (SHA-256
`0953fa41e130039bcd110f250f04d5a4e9911f9353f782c2c449c57e8bcf89a5`).

The first refreshed ordinary Ada run failed with `RESOURCE_EXHAUSTED`
immediately after CalibrationConfiguration passed. A GDB control used
the same unchanged Ada smoke executable against the two independently
built sets of native artifacts. In both runs it stopped the
CalibrationStatus worker after result publication but before retirement,
and observed the native one-permit refusal for command `(23, 230)` in
`Test_Held`; both inferiors exited 1. This is an outstanding
CalibrationStatus fixture-ordering limitation, not a recurrence in the
corrected CalibrationConfiguration test. The first failure and both
controlled failures are retained in `ada.log` and `ada-admission-*.log`.
The unchanged, unforced repeat passed but does not establish a fix. No
fixture ordering, admission limit, assertion or timeout was changed here.

The first refreshed Python run recorded 15 failures: 14 Quaternion
subtests failed to load the facade while the separate Ada repeat relinked
it (`file too short` or other ELF-load errors); the fifteenth was a Mono8
unexpected frame/protocol error. The latter passed in focused replays on
both artifact sets, but its exact mechanism was not established. The full
replay uses a completed build with no concurrent writer and checks the
facade and IR mock hashes before and after. The first run is not counted as
a pass.

| Refreshed check | Result |
| --- | --- |
| `make test-build-isolation` (GCC Debug/Ninja) | PASS: 1,683/1,683; build-tree and failpoint separation; tests-disabled Debug shutdown 25/25. |
| Paired GCC Debug focused CTest | 38/38 per build, with the original Health/LFStatus and lifetime selection. |
| Tests-disabled GCC Release facade and shutdown | Byte-identical libraries, SHA-256 `782d2ec1c5b17f5661acd1621c2d9aa3ba0a7d24c791fa8882f4da908ea978ee`; 406 versioned public exports (the extra export belongs to #403), no test exports. Ordinary and forced-fallback shutdown each 25/25 per build. |
| Focused GCC/Clang ASan/LSan, UBSan and TSan | 38/38 in each of six profiles on each source tree; all 456 executions passed, zero skips or omissions, raw CTest and full-evidence validation both 0 throughout. |
| Full `make -o test-native test-ada`, `test-rust`, `test-python` | Ada smoke and examples passed on the unchanged repeat. Rust 1,242 passed, 22 ignored. Python 1,521 passed plus byte-compilation on the completed build. First-run failures are retained above. |
| `alr -n -C ada build`; `alr -n -C ada/tests run`; Ada formatting and annotation gates | All passed; no Ada changes relative to refreshed main. |
| Repository policy on refreshed main | 103 IR tests and both MEL shards (153 tests) passed. The consolidated target then stopped because the concurrent Python gate wrote `__pycache__` into its checkout. Remaining controls (`make test-policy-controls`) and strict/exact-main qualification passed in separate clean checkouts; no successful shard was repeated and no snapshot safeguard changed. |

Pinned documentation validation uses the artifact build and its verifier,
not the extra source-control stress replay on the initial tree. The delivery
procedure builds and verifies a pinned, non-deployable artifact and exact
coverage delta on the final committed tree before publishing. The PR body records that
manifest hash, exact final commit and prospective merge tree; they cannot
be embedded in their own attested tree. All QA-012 limitations still apply.


## Follow-up order

Extract Track next (parallel feature demand and existing scoped contracts),
then Scheduling (separate its payload helpers from the common request
machinery). Follow with Instrumentation (small boundary with shared buffer
registration), then StackedImage (observer and listener lifetimes need a
joint qualification). Defer C2 (shared completion and command helpers) and
Image (the widest buffer, control and callback dependencies, and active
feature work). Recheck open work and name tied ownership before each move.
This pilot reduces shared Git edit points, not compilation work: a change
to the fragment still rebuilds the entire mock translation unit.

## Integration with IRMEL-ADA-068 (PR #406)

The previously qualified PR head `c945ad5fafa3a5e5a33641074f3bf17ce73abda8` was integrated with
`8f0678cfb14a7254f1e3f3ffa676890af0e569b1` using a normal merge. The conflict in
`native/tests/mock_provider.cpp` was resolved by extracting the updated
HealthStatus/LFStatus region from that exact main revision, preserving the
CommonComms changes outside the fragment. Expanding the include reproduces
main's entire mock source byte-for-byte. The fragment is now 244 lines.

The composable source parser was run against the inline main source and
resolved split source: all 215 implementation checkpoints are identical.
All three mock checkpoints in the merged IRMEL-ADA-068 record match both
sources. The only changed digest is the existing MEL-PARALLEL-004
`@mock-context` checkpoint; its recorded fingerprint and predecessor remain
valid. No historical evidence was rewritten. The earlier qualification
results above refer to their original revisions, not this integration;
fresh hosted checks are required for the resolved revision.
