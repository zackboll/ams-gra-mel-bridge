# MEL-PARALLEL-003 — Independent native IR/RF test registration

Baseline: `14b65ea5268e70a56915b97ce7d40ba565278a1e` (PR #402), tree
`ad67ab0a93b81964d1a6e72688371b95f98aacb0`. No implementation or API change.

## Source ownership and evidence

The native CMake entry point includes the RF value, Data/Admin/C2, VA and Job
contract registrations from `native/tests/cmake/rf.cmake`, and the IR Track
metadata and update/system-data registrations from `native/tests/cmake/ir.cmake`.
Use the respective fragment for new domain tests. Both fragments run in the
original CMake directory and at the original positions, before the common exit
wrapper census. Additional existing test groups (including ProductRx, header
closure probes and allocation interposition) remain where they were.

Production, warning and sanitizer configuration, mock-provider targets,
shared bootstrap and shutdown tests, the automatic wrapping pass, retention
declarations, and installation/export configuration remain centrally owned.
No test source, public header, export map, or build-tree selection changed.

The existing scoped validator reads the two literal includes in place. The
registration evidence keys are still `native/CMakeLists.txt#cmake.target.*`
and `native/CMakeLists.txt#cmake.test.*`; generate hashes with
`python3 scripts/mel_scopes.py native/CMakeLists.txt`. The include directives
themselves are part of `@cmake-context`, not the domain units. Unknown shared
commands in a fragment and unsupported parsing are errors, not fallback evidence.
The sole [migration record](coverage/changes/native/common/mel-parallel-003-native-test-isolation.json)
is a source-only successor to `native-qa-011` for that shared context. No existing
review was rewritten and no classification, denominator, exclusion or
qualification changed.

The source comparison against the baseline Git object verified the same entire
CMake command sequence and argument tokens after replacing the literal includes
with their contents. The 366 scoped identities remain: 365 registration digests
are identical, and only `@cmake-context` changed. The proof also compared all ten
generated reports against the baseline: nine are byte-identical; `evidence.json`
differs only by the appended migration record. The shared context still detects
edits to the production and common test configuration. A domain-only addition
needs a task-owned checkpoint for the new unit, not a refreshed sibling digest
or a successor to the common context.

To reproduce the migration comparison, read the baseline entry point with
`git show 14b65ea5268e70a56915b97ce7d40ba565278a1e:native/CMakeLists.txt`.
Use `mel_cmake_scopes.commands()` on that text and on the candidate expanded
with `mel_cmake_scopes.registration_source()` and a repository-root reader.
Compare the ordered `(command, arguments)` pairs after dropping only the two
new include directives. Compare `mel_scopes.hashes(mel_scopes.scoped_parts(...))`
with that same reader (no reader needed on the baseline). This checks command
order separately from the evidence hash, which groups commands by owner.

## Independent development proof

In a disposable shared clone based on the implementation commit below, A added
`ir_track_update_fixture` (existing Track timeout-then-success scenario) to the
IR fragment and B added `rf-data-fixture` (existing RF quantize scenario) to the
RF fragment. Each added its own evidence note and task record. Neither touched
common CMake or another review. Each branch passed strict validation separately.
C removed only the shared `--wrap=main` link option as a negative control.

| Fixture | Commit | Tree |
| --- | --- | --- |
| A (IR) | `3bdc8c6abd986d74ab9d81cc8687b97a79f4e672` | `19ebc214786b3a207a16755cd38ab2c58e392ccb` |
| B (RF) | `a3efc4775f73a6781fe4fc153c04086e15c62c39` | `516c2bbe37363855b640036c7a7a61d5cc09360e` |
| C (common, rejected) | `b23c2bf12e7ef26702344e36ffa82671f78a61ad` | `f9536f9db7a60478fbc849e89844b2e4b65e6910` |
| A then B | `eff68fca04c948e5aa984b8f2af7d21107a6e727` | `3232545ed4aa35875e3e1779c9c32d6117d1c321` |
| B then A | `738de05526aa7aef92f369fb4fff7d933ed576c9` | `3232545ed4aa35875e3e1779c9c32d6117d1c321` |

Both orders used ordinary `git merge --no-edit --no-ff`, with no conflict
resolver or evidence reconciliation. Their complete generated CTest commands
and properties compare byte-for-byte (1,685 registrations, SHA-256
`64baba4672e12642e460661f0fc0cad2120e6931ea0167dbfc02481b38dba35c` after path
normalization and omission of CMake backtrace locations). These branches were
not published. Strict validation produced ten identical reports across the two
orders, including `evidence.json`, and the two added tests passed in both builds.
The following controls exercised the production checker (except the link census,
which inspected the generated Ninja rules):

| Mutation | Failure observed |
| --- | --- |
| Delete `rf-job-pointing` and its timeout | Missing `cmake.test.rf-job-pointing`. |
| Duplicate `rf-job-pointing` in the IR fragment | Duplicate registration detected across the two include sites. |
| Change the IR Track update timeout 30 → 31 | Stale `cmake.test.ir_track_update_contract`. |
| Change the RF modulation trace filename in `ENVIRONMENT` | Stale `cmake.test.rf-job-modulations`. |
| Add A or B before adding its task record | The corresponding new `cmake.test.*` unit requires review. |
| Remove shared `--wrap=main` (C) | `@cmake-context` requires review; generated wrapper count dropped from 126 to zero. |

## Build and runtime qualification

All paths below are relative to the task worktree unless given as absolute
paths. Local logs and helper scripts are under ignored `build/parallel-003/`.
Builds used GCC 14.2, at most two compiler jobs per build, separate binary trees
and durable user services. No full sanitizer matrix or provider integration ran.

| Check | Result |
| --- | --- |
| Baseline vs. candidate GCC Debug Ninja builds | 145 executable targets and runnable files; all 1,683 CTest names, commands, working directories, timeouts, environment properties and labels identical after path-prefix normalization. 299 retained-provider registrations; declarations unchanged. |
| Generated compile and link comparison | 199 compile commands and 151 link rules (including the wrapper archive), 126 `--wrap=main` links; exact match with only source/build paths normalized. The same comparison passed for all three configured sanitizer profiles. |
| `make test-build-isolation` | PASS: complete ordinary GCC Debug suite (1,683/1,683), both build orders, failpoint separation, and 25/25 shutdown cases against the tests-disabled facade. |
| `MEL_BASE=14b65ea5268e70a56915b97ce7d40ba565278a1e MEL_POLICY_WORKERS=2 make qualify-policy` | PASS: repository policy (including 103 legacy IR and 76 MEL tests), strict evidence, exact-main history-aware delta and ten generated reports. Zero classification events; ledger SHA-256 `c752f70f993b3ce2d679efb2bb4aff5d717bd4872f775e80104b4be141ff4809`. |
| Focused registration and evidence controls; `git diff --check` | PASS. The original independent-scope replays still run under policy qualification. |
| Independently built tests-disabled GCC Release libraries | Byte-identical; SHA-256 `8c655d1747a96ca7e32c7431be8151dc1e69f807cf84d54905aa628fd808b7d0`. SONAME `libams_mel_c.so.0`, 405 `AMS_MEL_0.1` exports, version sections and public headers unchanged. |
| GCC ASan/LSan and UBSan, focused RF | 26/26 each, raw CTest 0. RF Data, Job and ProductRx controls; leak detection enabled for ASan. |
| GCC TSan, focused RF | 4/7 passed, **3 failed**, raw CTest 8. No suppression, retry or waiver. |

Sanitizer builds used `-O0 -g1`, the original CMake instrumentation flags and
QA-012 runtime options. Only the five RF fixture targets (and their native
dependencies) were built in each profile. The three TSan failures were
`rf-product-rx-negative-no-library-pin`,
`rf-product-rx-negative-no-exact-lvalue` and
`rf-product-rx-negative-old-close-order`. Each reported a finished but unjoined
worker from `launch_completion` in the deliberate child-exit scenario, with
the parent's assertion rejecting the child status. This is the same
`RETAINED_TEST_SCENARIO` class recorded by
[QA-012](native-qa-012-final-sanitizer-qualification.md); none is a passing
test. The raw CTest statuses, JUnit and `LastTest.log` were retained. The first
accounting invocation supplied the full inventory to the full-evidence validator
while selecting a subset and was rejected. Replaying **only the validator**
with the exact inventory subset matched all statuses (including TSan 8), with
no skips or omissions. The existing campaign disposition remains
`CAMPAIGN_COMPLETE_WITH_LIMITATIONS`.

No language runtime suite was rerun solely for this CMake move. The Ada, Rust
and Python trees, provider sources and public contracts are unchanged relative
to exact main. The Release ABI artifact and test build configuration are
verified above. Earlier QA-012 language results retain their original source and
artifact identities; this task does not claim a fresh Ada, Rust, Python or
Alire runtime result. Documentation verification is separate from runtime
qualification.

The checks above concern the implementation tree represented by commit
`bd863ad63283fb6492490a88493d08afd4fe6944`, tree
`03b72a64008f8690d3877cf7b492b7568eec5a8f`. The delivery record added after
qualification changes only this note; the PR identifies the exact final
commit/tree. The pinned documentation `build` and standalone `verify` on that
implementation tree passed with GNATdoc 26.0.0, GNAT 16.1.0, enhancer 0.1.8 and
Rustdoc 1.98.1. Non-deployable manifest SHA-256:
`730a6413466c0201663a6c51e14a9547d7fdcdd0b147d8991bdc363ac9fbf90d`.

## Remaining contention and narrow follow-ups

| Shared path | What still conflicts or requires coordination | Proposed follow-up |
| --- | --- | --- |
| `native/CMakeLists.txt` (2,306 → 1,931 lines) | The two domain additions no longer share an edit point. Common test probes, mock targets and sanitizer/link options still intentionally share one checkpoint. The unrelocated test groups are not build-isolated. | Move another existing block only with clear domain ownership and proof of unchanged scope, registration and link configuration. Avoid a new test DSL or policy engine. |
| `native/tests/mock_provider.cpp` (9,650 lines) | High chance of overlapping feature edits in IR; the existing class/function evidence is already scoped. Shared DSO, Control routing and observer lifetime are real runtime dependencies. | Pilot one channel family in a separate private translation unit; retain one DSO, test unload and mock-state ownership. Do not repeat the scoped-evidence adoption. |
| `native/tests/mock_rf_provider.cpp` (3,935 lines) | Shared source and mock runtime state, with less established evidence granularity than IR. Job/VA/ProductRx lifetimes can cross family boundaries. | Choose one RF family with a clear state boundary. Prove identical mock probe identities and retirement behavior before splitting more. |
| `native/include/ams_mel/abi.h` and `native/src/exports.map` (7,182 and 412 lines) | Real cross-language ABI contract. The C header already has scoped `cabi:` evidence, but adjacent declarations and exports still share Git edit points. | Evaluate domain-owned declaration sources and export-list composition as a separate compatibility task. Preserve the installed header, export symbol versions, compiler visibility and raw binding parity. Higher migration risk than registration ownership. |
| `native/tests/retained_provider_scenarios.cmake` (152 lines) | Exact names, labels and per-case environment affect the shared shutdown contract; both domains can edit the same file and historical reviews attest it. | Separate domain lists when there is measurable overlap; keep validation, error semantics and application centralized. Do not infer retention by name. |
| Shared fixtures and wrappers | Multiple language suites consume the same providers, failpoints and shutdown semantics. A common behavior change legitimately needs wider qualification. | Assign fixtures by contract owner where dependencies are local. Keep the wrapper/fence, shared ABI checks and provider lifetime controls common. |

The immediate gain is two independent registration files and task-owned
checkpoint records instead of a common edit block. Mock and ABI work may further
reduce cross-language friction, but only if it separates genuine ownership
without hiding shared runtime dependencies or invalidating unrelated evidence.
