# PY-MEL-053 — Python IR `BufferFlag` representation audit

The pinned IR MEL declaration is `enum class BufferFlag : std::uint32_t`
in `include/irmel/library/irmel-types/CommonIR_MEL.h:419` at upstream commit
`8d9224519f12b44e0b28815755c56a32a28d24a0`, tree
`bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`, blob
`0fc9bd51b6b4b08b58be85b65cd925d7d133f3a3`. The pinned inventory defines
exactly these public facets and no nested value dependency or sentinel:

| Facet ID | Pinned alternative | Implicit uint32 value | C ABI constant | Canonical Python member |
| --- | --- | ---: | --- | --- |
| `2e9c2f7521bb997b73ec` | `Host` | 0 | `AMS_MEL_IR_BUFFER_HOST` | `BufferFlag.HOST` |
| `45fcdb52b0e44c6c252b` | `GPU` | 1 | `AMS_MEL_IR_BUFFER_GPU` | `BufferFlag.GPU` |
| `9e510555ce8b3efb1d0c` | `RDMA` | 2 | `AMS_MEL_IR_BUFFER_RDMA` | `BufferFlag.RDMA` |

PY-MEL-044 introduced the public enum and exercised all three alternatives,
but did not qualify the representation. The prior name-only branch of the
Python facet checker did not prove pinned numeric correspondence or bind the
mapping to exact source scopes. The existing `getFlags` operation and its
mock regressions supply the carrier and conversion evidence; no Buffer
operation or neighboring representation is reclassified.

The audit checks the canonical `IntEnum`, maps each pinned alternative to an
actual member assignment, resolves the ctypes declaration and C ABI constant,
checks the exact discriminant and pinned order, and attests the carrier's
reconstruction scope. It adds a narrow static dialect (simple public integer
members, direct reviewed native constants, fixed `range(n)` unpacking), not a
Python evaluator. It retains the independent declaration, export, evidence
lineage and coverage-report checks. Ordinary Python class data currently lives
in `@context`; `export:`, `decl:`, `cabi:` and method units are used where
available. Dataclass, Rust, Ada and native audit behavior is unchanged.

The values describe bookkeeping only. They do not establish GPU allocation,
device-memory access, RDMA transport, access to provider addresses or
qualification with a commercial provider or real hardware.

## Coverage and source identities

The official history-aware replay and a full before/after effective ledger
comparison found one decision change: `ir:type:ams::iface::irmel::BufferFlag`
for Python, from `unverified / not_established` to `complete / mock_profile`.
The validator recorded one `unverified_promotions` event, one qualification
change and one limitation change, with zero regressions, denominator or
exclusion changes. Every other cell is identical.

| Complete representations | Refreshed main | Audit |
| --- | ---: | ---: |
| Python IR | 13/117 | 14/117 |
| Python all-domain pool | 17/320 | 18/320 |
| All three binding languages combined | 241/960 | 242/960 |

| Source | Commit | Tree |
| --- | --- | --- |
| Refreshed main (includes PR #376 merge `8901d8aebcaeb6bf27ba680ad95a245c8279dd06`) | `9766206b41f0469162e0347165acb03432dd10f0` | `f15cf84acda21a7cdd75f89e2ce7c71724e8234f` |
| Frozen audit | `06de7561ec3e23753029894308957c996af83360` | `e364185cf4bc86a61476ea88a80077b194336441` |
| Existing PR #377 compiled fixture source | `c56d3805a0f816b8cce39270adee8c0c2b398a98` | `b13bb0e71dc11e70f75d7fae3a63fc8efe2b7742` |

All three have the same native tree `919e01d35df9104b47c0c5ebd772fa68bd01330c`
and package tree `f7ab30e4f5fbd6977ca4d70d954488810726b446`. The ABI header
blob (`6383454ba2c9f972362c221e55133b6432aa7cca`), export-map blob
(`74d0ce6e937d17e611cd4db2921483949af6c0f6`), canonical enum source blob
(`cdd5c81797180c5ea20454314fb100dd415839d7`), ctypes IR partition blob
(`92334c86243985d4ce3a6ac01eb463e5ce513965`), domain export blob
(`eaf74b56215acebced109f9f20702b8e20f7706c`) and flat export blob
(`9789188c1d64f73d7af7c87660ae22f559fb0188`) are unchanged. There is no
change to production source, public API, provider behavior or ABI.

Reused Linux x86-64 Debug binaries from `/home/zboll/git/ams-irmel-ada-057b/native`:
compiled-test facade SHA-256 `1a1613b0156cb23048c74b2c0c1b4fd48a12df0f4905e7564c00b49a21c60104`,
IR mock SHA-256 `858e94c1a7fdeaeed367f9181654d919a99e48c7cb92882d3c5f4e92eefcb597`,
production facade SHA-256 `58c8e247743a50bec2f88b78d20f0303a1a2491882f6efcc1b2418d4ce305b3b`.
The production facade lists 404 defined `ams_mel_*` exports and SONAME
`libams_mel_c.so.0` without RPATH/RUNPATH. No identical library rebuild or
unrelated language or sanitizer suite was run for this audit.

The existing compiled mock round-trips flags in order, including duplicates,
and `foundation-unknown-flag` fails with `PROVIDER_FAILED` (11), preserving
provider Return `0`. The injected native-copy test independently rejects
unknown values as protocol inconsistencies. The new focused tests check
canonical flat/IR identity, exact membership including aliases, order, numeric
reconstruction and `ValueError` for unknown integers; no acceptance behavior
is changed. Nine source controls include one positive and eight negative
methods (with mutations of the pinned facet set, Python and ABI discriminants,
canonical base and export, source dependencies, source freshness and complete
membership and order). Mutations are confined to temporary source fixtures.

## Local qualification

Commands, exit codes and per-gate logs for the corrected campaign are retained
under `/tmp/py-mel-053/r2/`; earlier attempts and clean-main baseline logs are
retained under `/tmp/py-mel-053/`.
The main report and frozen report ledger SHA-256 values are respectively
`0563d0be0ec983cbf332a9db94104bdbc28cca5a9f1ded9830a4c530015dbdf8` and
`217eca25fb8801854a92cde03301450ab7890fd5b9839f921ac52df27143bc00`.
Generated reports remain ignored build artifacts.

| Command | Exit and result |
| --- | --- |
| Main: `python3 scripts/check_mel_api_coverage.py` and `MEL_BASE=origin/main make check-mel-api-coverage-delta` | Both 0; no base transitions. The first foreground delta exceeded the tool's 30 s limit and was run to completion in the background. |
| `python3 -W error -m unittest -v test_ir_buffer test_buffer_abi test_public_modules test_import_identity test_package_layout test_abi_ir` | 0; 123/123, with Python 3.13.5 and compiled C11 ABI probes (GCC 14.2). |
| `python3 -W error -m unittest discover -s scripts -p test_mel_python_enums.py -v` | 0; 9/9. |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta` and full-ledger comparison | Both 0; exact one-cell transition above. |
| `make generate-mel-api-coverage` and `PYTHONPATH=scripts python3 -W error /tmp/py-mel-053/verify-reports.py` | Both 0; regenerated ten artifacts and independently compared their exact bytes. |
| `python3 -W error scripts/check_doc_source_integrity.py`, `python3 scripts/check_final_newlines.py`, `git diff --check origin/main HEAD` | All 0; 827 vendor files and 8 workflows verified. |
| `make check-ir-api-coverage` | 0; 103/103 controls passed. |
| `make check-mel-api-coverage` | 0; 103/103 IR and 137/137 MEL controls passed. |
| `make test-policy` | 0; the IR and MEL suites and all remaining policy suites passed. |
| `python3 -W error scripts/check_mel_api_coverage.py` | 0; standalone strict reconstruction passed. |
| Reused-binary source and digest checks; frozen checkout clean-tree check | Both 0; compiled inputs match the verified source and checksums, and the frozen checkout is clean. |

Development attempts rejected the valid enum before the declaration-binding
check accounted for class bindings and existing abbreviated ABI spellings;
those attempts are not qualifying passes. The final validator does not special
case a declaration or weaken the existing source/checkpoint enforcement.

The first committed campaign caught an existing prioritized enum control
that asserts the duplicate-target diagnostic. The explicit duplicate check
now preserves that diagnostic while maintaining the same rejection and
adding numeric/source checks. The affected preexisting control passes on
`06de756`; the failed reproduction and superseded campaign are preserved
as `diagnose-prioritized.log` and `mel-coverage.log` under `/tmp/py-mel-053/`.
Corrected qualification logs are under `/tmp/py-mel-053/r2/`.

The corrected campaign finished on 2026-12-21 at 22:40:24 EST. All 13
mandatory gate exits were verified individually in the R2 ledger. These
are local results; hosted checks and independent technical review are separate.

## Refreshed integration qualification

| Source | Commit | Tree |
| --- | --- | --- |
| Refreshed main (through PR #384) | `662d2beb64cdcfca7e497964a42183cf9c93801b` | `b14aaab9cdc79b4ac69617b6a1f27455173f9f87` |
| Frozen refreshed integration | `5281eee583002c7221240c0571aa812c6d119299` | `86d7fdaa334852ecf1b7ab0585d5c93b0dc60430` |
| Delivery base (through PR #387) | `6fdef202c39ebed61608a028f534b47a709be59c` | `26a8e5f5b5770b2a8ce59e092abb1db3019b2d12` |
| Delivery integration before this note update | `d05e65784ffd53e0d0eb42636a791733b99eda4a` | `510c925111cc19c9abaa371d302cb1e7542250d6` |

The first refresh changed the coverage engine and native mock sources.
All 15 integration gate exits were 0 (`/tmp/py-mel-053/integration-662d2be/`).
Clean-main strict validation and history-aware replay passed with zero
transitions. The combined `make check-mel-api-coverage test-policy` invocation
passed 103 IR and 141 MEL controls and all remaining policy suites. Standalone
strict reconstruction, comparison of all ten generated reports, the full
before/after ledger comparison, source integrity, newlines, whitespace checks,
and clean-tree checks passed. Nine enum evidence controls and all 123 focused
Python runtime and ABI tests passed with fresh test fixtures.

The refreshed test fixtures were built with CMake/Ninja in Debug mode using
`-DAMS_MEL_BUILD_TESTS=ON` and targets `ams_mel_c`, `mock_ir_provider`, and
`mock_rf_provider`. SHA-256: test facade
`7e204f64609aa56ca2128338d6d639d57bb33b33cafc6f6e332278906299b417`, IR mock
`872077a3d44a0c25e6b803ecc95e162e2948bf287743e51a372140d680df1f7e`, RF mock
`66b3b5f04b9457de2dc0b22eb66bf0609e51600da436194b91ecb6ba5ecafaef`.
The refreshed main and candidate report ledgers had SHA-256 values
`af22123c117478dfb24f8dce49a073d9c7211878fafb4c81775314900a9e040b` and
`99858fd6e6f791731d8254fb97f9257f6665a92ef3773ce6f33b9b542d3bd8e8`.

The delivery refresh added unrelated Ada/native evidence and Rust coverage
and implementation, but did not change the Python package, focused test
sources, compiled test-fixture inputs, coverage tools or policy test sources.
The existing runtime and policy-suite results were retained. On the delivery
integration, the clean-main strict check, clean-main history-aware delta and
report generation, candidate history-aware delta and report verification,
all nine enum controls, full-ledger comparison, integrity, whitespace,
newlines and clean-tree checks exited 0 (`/tmp/py-mel-053/delivery-6fdef20/`).
The delivery clean-main replay had zero transitions. The candidate again
changed only Python `BufferFlag`: IR **13/117 → 14/117**, pooled Python
**17/320 → 18/320**, with no regressions, denominator or exclusion changes.

## R1 — Require the exact C ABI declaration scopes

The P2 finding at reviewed HEAD `2b6da08f9ed607373cd1a9f0dbf2a96a71c3f704`
concerned source ownership, not the numeric comparison. The task record already
owned the three `cabi:` checkpoints. The enum validator read and compared the
header constants but did not require those checkpoint identities from this
decision. The global `mel_scoped_migration.expected` validator rejected stale
header bytes (including a whitespace-only change that retained the numeric
value), but the frozen, composable header review could not prove that a
particular enum claim attested each declaration.

Before the fix, `python3 -W error -m unittest discover -s scripts -p
test_mel_python_enums.py -v` ran 12 controls and failed five subtests: omission
of each of the three checkpoints passed the decision validator, and full
strict validation accepted both omission and substitution by the unrelated
same-value `AMS_MEL_IR_BUFFER_IMAGE_NULL` scope. The stale-header control and
the existing semantic controls passed. The pre-fix log is retained at
`/tmp/py-mel-053/r1/before-fix-confirmed.log`.

The generic direct-constant path now requires both the exact Python `decl:`
scope and the matching header `cabi:` scope, derived from the same member
expression already checked against C and upstream values. Literal members do
not gain a header dependency. Freshness remains with the composable-source
validator; ordinary Python declaration, conversion, export, and numeric
checks are unchanged.

The append-only `py-mel-053-r1-c-abi-enum-scopes` record re-attests the existing
Scheduling `TaskKind` and `TrackListResponse` decisions with 17 and four
additional header scopes, respectively. It preserves their predecessor
decisions, mappings, qualifications, limitations and regression evidence.
The validator retains the previous header-scope policy only for byte-equivalent
claims in the digest-pinned `mel-coverage-002-python-prioritized-audit` record,
which is needed to reconstruct older Git snapshots without changing them.
Successors must supply the exact declaration scopes. No frozen inventory or
merged record was edited. No production Python, ABI, Ada, Rust or provider
source changed.

## R2 — Repair the Scheduling policy controls

R1 candidate `aafcf293e53a3663d4f72025755596c478f6ea3b` (tree
`12e1ae91ed7f689a8729764a7439e41ae56a0d83`) did **not** pass full policy
qualification. Of 145 MEL controls, two Scheduling subtests failed at the
wrong gates. Both failures reproduced independently on that exact candidate
with `PYTHONPATH=scripts python3 -W error -m unittest -v
test_mel_changes.Records.test_prioritized_task_<suffix>`, using the full
suffixes below. The original suite log is retained at
`/tmp/py-mel-053/r1/policy.log`, and the independent reproducers are under
`/tmp/py-mel-053/r2/`.

| Test suffix | R1 rejection | R2 fixture correction |
| --- | --- | --- |
| `rejects_incomplete_declaration_closures` | `ABI revalidation omits previously affected IDs` | The fixture no longer alters the predecessor in place. It adds a source-only successor of every live declaration tip with the union of the lineage's affected IDs. Resolution succeeds with the intentionally incomplete, recomputed closure; verification against real source rejects that exact Python or Rust declaration. |
| `requires_scoped_python_evidence` | `invalid predecessors` | The fixture resolves the live graph and first accepts the complete decision. It then removes only the decision's ownership of the exact declaration or export tuple, leaving the globally reviewed checkpoint and its lineage intact. The relevant Python ownership check rejects the omission. |

In R1, replacing the historical `decl:ir.IrPrioritizedTrackListCmdV1` digest
made its unchanged successor look like an ABI change that omitted the
predecessor's other two affected IDs. Removing the historical checkpoint
instead left the successor with a missing predecessor. R2 changes only the
controls and this note. All lineage, affected-ID, closure, and C ABI scope
requirements remain unchanged.

## R3 — Recovered corrections and focused qualification

R3 recovered R1 `aafcf293e53a3663d4f72025755596c478f6ea3b` and R2
`52087fb0311525562e40fcfcad423e1e9b9433c9`. The old R2 integration
`21f598b7698f070cab92e13ac14e41b811064213` passed seven recorded gates, but
its policy process was terminated during an OOM incident in a shared VS Code
scope. Neither that run nor its resource-wait retry established a full pass.

The focused R3 results belong to `eaa0ff9ec00d894846ace667715084d0f5430afe`
(tree `ae6e755c8252a6b164a4cff03d2e34a09719fc9a`), against main
`8f0678cfb14a7254f1e3f3ffa676890af0e569b1`. The compiled Debug test
facade and mocks came from a checkout of that main tree, not the R4 tree.
The focused run exited 0 (`/tmp/py-mel-053/r3/focused/`):

- All 13 enum controls and both corrected historical checkpoint controls
  passed. Omitted, unrelated equal-value, stale, and mis-mapped C ABI
  evidence was rejected; the ownership and closure controls each reached
  the intended rejection without breaking the historical graph.
- All 126 focused tests passed (`test_ir_buffer`, `test_buffer_abi`,
  `test_public_modules`, `test_import_identity`, `test_package_layout`,
  `test_abi_ir`). Source and fixture integrity and clean-tree checks passed.
- `MEL_BASE=<R3 main SHA> make -j1 qualify-mel-api-coverage` passed strict
  coverage and history-aware delta. All ten generated reports were verified;
  the whole-ledger comparison found only the `BufferFlag` promotion.

The focused run took 143 s and peaked at 114,233,344 aggregate cgroup bytes,
with no OOM events. It was not a full qualification run.

## R4 — Hosted integration qualification

**`LOCAL_FULL_QUALIFICATION_OMITTED_BY_USER_AUTHORIZATION`** for PR #388 only.
The R3 full campaign and its waiting delivery service were stopped while
queued, before any full checks ran. The plan and earlier results are retained.
No local full policy campaign, native build/test or build-isolation campaign,
Ada format/test campaign, Python full suite/package compilation, or Rust
test/check/Clippy/format campaign was run for R4. Repository policy and hosted
gates are unchanged; the applicable hosted checks must pass on the delivered
revision and independent technical re-review is required.

R4 merged main `405858e91b6a9f1fb12a8689199fc8768355d416` (tree
`d9a640cc8e7d1878c63893e642699e658e7c9782`, PR #407) without conflicts.
The integration before this note was `9a4a6a5ae23c4e4f8a75c77074ed13dbc531a02e`
(tree `7bc6f0117980b5d98ce23662b549959d65d22e18`). Both diff comparisons
were byte-identical: R3's task changes stayed intact, and #407's validators,
source checkpoint, tests and mock-provider decomposition were preserved.

Because #407 changed the source-checkpoint extractor, R4 ran the static
`MEL_BASE=405858e91b6a9f1fb12a8689199fc8768355d416 make -j1 qualify-mel-api-coverage`
check and generated the main reports separately with
`make -j1 generate-mel-api-coverage`. Both exited 0. The official delta and
an independent full-ledger comparison again found only Python `BufferFlag`:
`unverified / not_established` → `complete / mock_profile`. Python IR complete
representations rose from 13/117 to 14/117 and the Python all-domain pool from
17/320 to 18/320. Both Scheduling classifications and facet mappings are
unchanged; there are no unrelated classification, regression, denominator,
exclusion, production runtime or public ABI changes. R4 did not rerun the R3
runtime or targeted control tests. Hosted qualification remains separate.
