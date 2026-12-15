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
entry and the entire map are checked against source. Rust promotions must
include their proposed ABI, owner ABI and direct `sys::` references on the
attested dispatch declaration. Review the additional roots used by conversion
helpers, aliases, constants and regression cases: neither the source checker
nor a refreshed hash can establish that a reviewer audited consumer behavior.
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
