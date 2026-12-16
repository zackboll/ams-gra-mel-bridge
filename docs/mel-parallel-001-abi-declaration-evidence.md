# MEL-PARALLEL-001 — independent Rust sys ABI declaration evidence

## Original integration and scope

Original common base: `ee17e96ffde3624186c6f52c5bc3b5f7b1aedbc7`.
PR #327 merged as `517eff08f93248728842c2b0f324245a3e0edcd8`, with
head `88652d17a0a7e8da266b0626b5236bf3c60c3407`. PR #332 head was
`76275c7bb389a93893836dc9fdedc5ca8d02c312`. GitHub's original #332
synthetic merge `c887cdabe030d5d2a0199022a373049f512a5302` used the old base,
not merged #327. Before any validator edit, an ordinary local merge of #327
then #332 produced commit `54d8557a980876bf941f92085ab867cf369be8ff`, tree
`be68af54233ee47f959610bb7966f682140d2b27`. This merge had no Git conflicts.
Both the standalone checker and the history-aware delta rejected:

```text
contradictory evidence for ('rust/ams-mel-sys/src/lib.rs', 'file'):
['rfmel-ada-001-provider-version', 'rust-ir-045']
```

Track changed no raw ABI source. The only Rust sys source difference was the
two added RF provider-version functions. The original file digests were
`3defbda7fa9fc902d81494b980bdf8cd101d4eb6cc753bcece7694c2fda7e66c`
and `beec6cbb6d6c02916f647201f6d95131b4538d48860f9844e568c1db841d1790`.
This change is based on fetched main `1d1a34d8815a4b21c59ce50851cc10ab8b49f385`,
tree `d28389195dd53a9242b725c6dfa7c7951e8430b8` (#334). It changes no
production code, public API, upstream input, ABI version or hosted policy.

## Evidence and migration

Use `python3 scripts/mel_scopes.py rust/ams-mel-sys/src/lib.rs` to inspect
`abi:<name>` units. The parser consumes the entire flat file. Each unit hashes
the normalized tokens of the declaration (including owner/extern block header,
attributes, visibility, ABI string and linkage) plus a sorted transitive map of
declaration IDs to individual hashes. The map follows aliases, pointers, fixed
arrays, record and union fields, callback types and literal/alias constants.
Cycles through pointers do not recurse indefinitely. Added sibling items are
not in this map. Unsupported syntax or unresolved names invalidate the split;
the CLI identifies the whole-file fallback, but the migration gate will not
substitute it for active declaration reviews.

A source entry at the Rust sys path must have the usual `path`, `unit`,
`sha256`, `affected` and `predecessors` plus `dependencies`. The map includes
the root. Its canonical digest is checked against the entry, and both the
entry and the entire map are checked against source. Rust promotions (row,
owner and audit) must attest at least one `dispatch` scope that actually
references the claimed ABI; the scope label is not matched to the row symbol.
Every owned `public`, `dispatch` and `conversion` scope, including a
whole-file `file` fallback and residual `@context`, contributes all ABI
declarations it names directly, and each needs its own declaration review.
The extractor skips comments and literals and also counts fully qualified
`ams_mel_sys::` paths and bare declaration names passed to local macros. It
rejects unresolved `sys::` names, renamed ABI imports and unterminated
literals. Review the additional roots used by called helpers, local aliases,
and regression cases: neither the source checker nor a refreshed hash can
establish that a reviewer audited consumer behavior.

Each foreign function must import exactly its own name. The reviewed alias
table `REVIEWED_IMPORTS` in `scripts/mel_rust_abi.py` is empty; an entry is
an explicit ABI review decision, not an exemption. Every claimed Rust ABI
identity must resolve to that typed foreign function, in addition to global
export-set parity. Empty foreign blocks and linkage attributes outside a
foreign block are unsupported: block linkage is hashed only into the
declarations a block encloses.
Different live reviews for one declaration require an explicit join, and
changed reviews must still name all affected prior IDs. A join does not resolve
incompatible signatures or layouts; those need source and ABI review.

The [crosswalk](coverage/history/mel-parallel-001-rust-sys.json) records the
two retired `file` identities, the exact original checkpoint and task digest,
the historical source object, the per-affected-ID replacement identities and
their complete closures. `python3 scripts/freeze_mel_rust_abi.py` reproduces it
from the exact original commits and writes only to stdout. Both historical
records remain unchanged. The 1,310 declarations from the IR checkpoint are
identical in the 1,312-declaration RF checkpoint; the two absent identities
are explicitly listed. The complete current inventory contains 380 foreign
functions, 411 explicit records (including opaque handles), 27 declarations
from the exact audited `span!` template, 22 aliases and 472 constants.
The two explicit `Default` initializers are retained with their declarations;
the parser rejects other macros, module scopes and unknown attributes.

The crosswalk is independently pinned; the #331 immutable input digest is
unchanged. Historical tasks are projected only by exact task and checkpoint
identity. Task decisions and source evidence are not edited. Pre-migration
open proposals must port their own unmerged checkpoints. All pre-existing
declarations remain required. New or changed declarations require their own
source review even if not used by a promoted cell. The Rust/native export
namespace, version script and parity are checked globally; compiled signature,
layout and runtime probes remain separate mandatory checks. Declaration
extraction does not infer target `cfg` values or prove Rust/C layout parity.

## Parallel qualification design

`python3 scripts/qualify_mel_parallel_001.py /absolute/new/output` uses a
committed candidate and normal Git merges in disposable worktrees. It first
replays the original collision, then ports only the open Track evidence without
touching its feature sources. The four independent lanes use #333's Ada IR
binary32 feature, #332's Rust IR Track foundation, an Ada RF provider-version
projection and a Python IR owned-Buffer flag query. The latter two APIs are
qualification fixtures only. Each lane adds a task record. The driver checks
each lane separately and every integration order, preserving task blobs and
comparing final trees and all ten reports. These synthetic fixtures do not
claim production coverage credit for either projection.

## Qualification results

- The original #332 alone and the adapted combined replay both moved Rust IR
  inherited coverage **45/56 → 49/56**, with four mock qualification changes
  and no denominator changes. Adapted replay `a895a378da0efcdd03ff10c31dc35cb5a5873b30`,
  tree `5dba1215944dbd5f16c3f252b0382577154dee9e`, has byte-identical Ada,
  native, Python and Rust sources to the failing original replay. Its open
  Track record explicitly names 135 roots (139 distinct declarations with
  dependencies). `cargo test --manifest-path rust/Cargo.toml -p ams-mel
  --test ir_track` against the compiled mock passed 5 tests; the child-process
  entry point is intentionally ignored when run as a standalone test.
- The first four-branch run, from
  `dc11fb99a028be432b05721ca10d0e61185c915c`, completed **24 orders / 96 Git
  merges**, with no merge or coverage evidence conflict. All final trees were
  `886264ce04387a5241aa85f979ed478cf67d6619`; all ten generated files compared
  byte-for-byte, including `evidence.json`. The driver ran comprehensive
  validation, legacy IR validation, and the history-aware delta for each
  branch and final merge. All kept four task records, 311 operations and 320
  representations. Fixture heads: Ada RF `44c327b3330d21eede4dbd4bb984e05bad5b3edb`,
  Ada IR `42a33979bb66024ad9d26643122bd8b8306b57b7`, Rust IR
  `394b46d5d014eb42d5e8f35bcb1ffa57653c8c30`, Python IR
  `926751af77a8bb4f795c8a3fa6eb96025634be86`. The Python projection's compiled
  mock test and Ada RF projection's GNAT/GPRbuild compiled mock program both
  passed. The Ada fixture sources passed GNATformat and the changed-declaration
  GNATdoc annotation check (14 inspected, no missing annotations).
- `make test-policy` passed on the candidate: 103 legacy IR, 57 comprehensive
  coverage and the retained source, Bootstrap and documentation policy tests.
  `make check-mel-api-coverage-delta MEL_BASE=1d1a34d8815a4b21c59ce50851cc10ab8b49f385`
  passed with **no classification events**. The migration produced all ten
  reports byte-for-byte identical to unmodified main. Focused negative
  controls verify function/alias/union/record/constant edits, calling convention,
  linkage, visibility and conditional ownership, required declarations and
  versions, unsupported syntax, conflicting reviews, changed affected IDs and
  a digest refresh that leaves stale dependency hashes.
- `make check` passed, including 1,395 native tests, 21 production shutdown
  tests, build isolation, Ada tests/format and newline checks. A sequential
  `make test-rust test-python` passed 1,146 Rust tests/doctests and 1,346 Python
  tests (plus compileall). `alr -C ada build` and `alr -C ada/tests run` passed.
  Initial runs overlapped an isolation rebuild, producing transient ELF/link
  errors; those are not credited. The sequential run did not share a build
  tree with another native build.
- Separate GCC 14.2 Release builds with tests off produced **byte-identical**
  main and candidate `libams_mel_c.so.0` files, SHA-256
  `67bbd5c167ca8830aa814b0b8446ba05be364a34b8caa01e44fd7ca20e141bbe`.
  `readelf` confirmed 380 `AMS_MEL_0.1` exports and unchanged SONAME
  `libams_mel_c.so.0`; the language suites exercised the compiled signature and
  layout probes. No production or policy inputs changed.
- Pinned current-Git `docs_ci.py build` and separate `verify` passed on
  `dc11fb99a028be432b05721ca10d0e61185c915c`, with the GNATdoc 26.0.0,
  GNAT 16.1.0, Alire 2.1.1, enhancer 0.1.8 and Rustdoc 1.98.1 environment.
  Manifest SHA-256 `a9af2f25a868d81d1e793fc84b188f9cfc0d953a81c5634bcc3e718b644eba82`.
  This is local, non-deploying qualification, not hosted authorization.

## R1 corrections (independent review of `5ce0e82c30dadb7418b93ffcbd3aacfb29b771b4`)

Main remains `1d1a34d8815a4b21c59ce50851cc10ab8b49f385` and is already an
ancestor; no integration merge was needed. The correction changes only
`scripts/` validation and tests. `python3 scripts/qualify_mel_parallel_001_r1.py
/absolute/new/output --candidate <commit>` commits each control to a disposable
worktree of the candidate. It then runs that worktree's own
`scripts/check_mel_api_coverage.py` and, with `MEL_BASE=origin/main`,
`scripts/mel_delta.py`. Both must reject each negative control for the named
reason, and both must accept the positive control. The same driver replayed
against the reviewed head shows the "before" state.

| Control | Reviewed head (both validators) | Corrected (both validators) |
|---|---|---|
| P1 `#[link(name = "m")] extern "C" {}` | accepted | rejected: `unsupported empty foreign block` |
| P1 `#[cfg_attr(unix, link(name = "m"))] unsafe extern "C" {}` | accepted | rejected: `unsupported empty foreign block` |
| P2 whole-file `ir_mode.rs`, `sys::AMS_MEL_IR_MFA_MODE_SCAN_BAR_SCHED` in `submit_mode`, primary ABI only (review reproduction) | accepted | rejected: `missing Rust ABI declaration scopes:` six names, including the constant |
| P2 same, every direct root except the constant | accepted | rejected: `missing Rust ABI declaration scopes: AMS_MEL_IR_MFA_MODE_SCAN_BAR_SCHED` |
| P2 same, all roots, stale constant review | rejected (closure) | rejected: `… require review: abi:AMS_MEL_IR_MFA_MODE_SCAN_BAR_SCHED` |
| P2 positive: same, complete whole-file evidence | accepted | **accepted** |
| P3 exchanged admin/C2 `link_name`, both declarations refreshed with predecessor `rfmel-ada-001-provider-version` and affected IDs | accepted | rejected: `Rust ABI import mismatch: ams_mel_rf_admin_get_provider_version -> ams_mel_rf_c2_get_provider_version, ams_mel_rf_c2_get_provider_version -> ams_mel_rf_admin_get_provider_version` |

**P1.** The parser rejects a foreign block with no declarations, whatever its
attributes: plain or `unsafe`, `link`, `cfg` and `cfg_attr` linkage. It also
rejects `link`, `link_name` or `link_section` (including within `cfg_attr`)
on any non-foreign item. Nonempty blocks are unchanged: their attributes,
including conditional linkage, are hashed into each enclosed declaration only.
Siblings outside the block keep their identities.

**P2.** `check_change` no longer matches a scope label to the row symbol. For
each Rust row, owner and audit, it:

- resolves the claimed ABI to a typed foreign function;
- requires an owned `dispatch` scope whose source actually references it;
- requires a declaration checkpoint for every ABI name in any owned `public`,
  `dispatch` or `conversion` scope, including `file` and `@context`.

The existing migration gate then verifies each checkpoint's complete transitive
closure. An unrelated sibling cannot satisfy the dispatch requirement, and a
differently named owned scope contributes its own dependencies. The reference
extractor is a token-level superset: it skips comments and every literal form,
and it counts `ams_mel_sys::` paths and bare names passed to local macros (for
example `span!`). It fails closed on the cases listed in the evidence section
above. Across current consumer sources, the old regex missed
`ams_mel_sys::ams_mel_shutdown` (`rust/ams-mel-rf/src/lib.rs`) and three
span types passed to the test-only `span!` macro in `ir_health_metadata.rs`
(`AmsMelCompletedBitSpanV1`, `AmsMelFaultAmbiguityGroupSpanV1`,
`AmsMelFaultSpanV1`). No current-main task carries a Rust implementation
row, so no merged evidence changed.

**P3.** `check_exports` keeps exact export-set parity. It now also requires
every one of the 380 foreign functions to import its own name. The only
exception is a reviewed alias in `REVIEWED_IMPORTS`; that table is empty, and
a stale entry is rejected. `Sources.check` resolves each claimed `abi`, for
both direct and raw-binding rows, to that typed foreign function. A missing
declaration, or one that is a record, alias, constant or callback type, is
rejected.

Permanent regressions are in `scripts/test_mel_rust_abi.py` and
`scripts/test_mel_changes.py`:

- empty/conditional/unsafe linkage blocks and non-foreign linkage;
- nonempty-block ownership;
- exchanged, same-name, reviewed and stale aliases;
- mistyped claims;
- extractor positive and fail-closed cases;
- a production-gate copy;
- precise-scope missing primary, unrelated sibling, additional-scope dependencies,
  stale dependency and valid evidence;
- the whole-file primary-only, missing, stale and complete cases.

Run against the reviewed head's validators, the new tests fail: 14 failures and
2 errors. Restoring only the old `check_change` reproduces the P2 failures.

### R1 local qualification

All results are for validation commit `c40067d0`, tree
`af2496e8b459cb78d3586c13fa865ece96deda04`, in a clean disposable worktree.
That commit is this document's parent, and this commit changes only this
document.

- Controls: `python3 scripts/qualify_mel_parallel_001_r1.py <out> --candidate c40067d0`
  passed (rc 0) with every expected outcome in the table above. Run with
  `--candidate 5ce0e82c…`, it exits 1 with 10 unexpected outcomes: both
  validators accept all five negative controls other than the stale
  dependency, which the closure check already rejected.
- `python3 -W error -m unittest discover -s scripts -p 'test_mel_*.py' -v`:
  65 tests OK (57 before R1). `make check-ir-api-coverage`: 103 legacy IR tests OK.
- `make check-mel-api-coverage`: passed (rc 0).
- `MEL_BASE=origin/main make check-mel-api-coverage-delta`: passed against
  `1d1a34d8…`. Regressions, denominator, exclusion, unverified-promotion,
  qualification and limitation changes are all 0.
- `make test-policy`: passed.
- `make check`: passed. This includes 1,395/1,395 native and 21/21 production
  shutdown tests, plus build isolation, Ada tests/format and newline checks.
- Sequential `make test-rust` then `make test-python`: 1,146 Rust
  tests/doctests passed (0 failed, 18 ignored, 65 suites), and 1,346 Python
  tests passed.
- `python3 scripts/freeze_mel_rust_abi.py` regenerated the crosswalk
  byte-for-byte; SHA-256 `148c74351fa717060562dc41e86c3eaad691c174a6485d578a3cc83e19104ed9`
  equals the pin.
- `python3 scripts/qualify_mel_parallel_001.py <out> --candidate c40067d0`
  passed:
  - 24/24 merge orders and 96 ordinary Git merges, with no merge or evidence
    conflict.
  - Every order kept the same four task records (`irmel-ada-049`, the RF,
    Python and Track fixtures) with branch-identical blobs.
  - All ten generated reports were byte-identical across orders; the single
    final tree is `c22da17b44b88a2dcc703e651aee69069cbf34a8`.
  - Zero denominator changes.
  - The original #327/#332 replay (tree
    `be68af54233ee47f959610bb7966f682140d2b27`) still fails with the
    `contradictory evidence for ('rust/ams-mel-sys/src/lib.rs', 'file')`
    collision.
  - The adapted replay (tree `351aa34b3a37fd386f3174d880a04181e1da78a9`) keeps
    Rust IR inherited coverage at **45/56 → 49/56**.
  - Fixture heads: Ada RF `da5fbb9e78c1f86c321c42472254a17ae8cfd8c2`, Ada IR
    `93fedcee7f96ba585a845c24ff50bad7f946966e`, Rust IR
    `5a39d3d9c5c77fec6b3f3f5215528be23613d4e3`, Python IR
    `ab6997bfe3d739777a1adcd6c812153ff74f1c60`.
- Relative to main, the only non-`scripts/` change is the task-owned note,
  together with the crosswalk this PR already pins. No native, Ada, Rust,
  Python, workflow, Makefile, frozen inventory, mapping, historical task record
  or methodology byte changed in R1. The ABI exports, version and layouts are
  therefore unchanged. The 380-function import identity is now checked
  explicitly against `native/src/exports.map`.

Independent technical review is requested on the parser grammar, immutable
crosswalk and fail-closed negative controls. Delivery commit and hosted
integration identities are recorded on the pull request, not embedded in a
self-referential commit. No self-approval or merge.

## Follow-on work

1. **Rust sys:** add declaration support for new syntax only after reviewing
   its name resolution and ABI consequences. A later physical Common/IR/RF
   split should preserve a crate-wide symbol/type index and a separate
   migration for ownership changes; no split is needed for this fix.
2. **Native C:** independently scope `native/include/ams_mel/abi.h` and the
   export map by declared symbol, linkage and preprocessor context. Keep
   shared typedef, layout and symbol-version checks across domains.
3. **Ada imports:** scope `ada/src/ams-mel_c_api.ads` by imported declaration,
   representation clauses and type dependencies. Preserve private ownership
   and whole-file fallback until extraction can account for every import.
4. **Python ctypes:** independently scope initialization signatures and record
   `_fields_` with dependencies. Preserve ordering, alias and conditional
   assignment semantics; keep a full-library load and parity test.

Parallel work that changes the same native header, Ada import file or ctypes
context may still require an explicit source reconciliation. This task does
not extend declaration partitioning to those files or weaken their gates.
