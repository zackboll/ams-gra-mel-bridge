# Consumer coverage: method and maintenance

Run `make generate-mel-api-coverage` and open `build/coverage/summary.md`, or download the `mel-coverage-<SHA>` Bootstrap artifact. The published API Map shows the matrix from that documentation revision.

## Reconstruct a number

`summary.json` is keyed by `domain/metric[/interface]` or by a partition of
operations (`domain/category/...`, `domain/requirement/...`). Filter `ledger.json`
by `domain` and `metric`, omit entries with `exclusion`, group `status` by layer.
Count **only** `complete` in the numerator. Divide by the number of retained
identities, multiply by 100, round for display to two decimals. Empty target:
null, not 100%. `all` pools counts across domains within one metric, never rates.
The independent recount test reconstructs every group without the report grouper.

* One operation per public virtual declaration or override (including listeners),
  public factory contract or audited utility. Distinct declaring interfaces and
  overloads stay distinct. Destructors and provider exceptions are recorded, not
  consumer calls. A derived family exposure has `family|declaring-ID`; it never
  increases the operation total. Overrides replace the inherited signature.
  A complete common operation requires all applicable family paths. Member-local
  `RequiredIf...` tags form one conditional bucket even for multiple conditions;
  `Optional`, `Required` and untagged declarations are separate. Class prose does
  not invent a method requirement. None of these tags removes a target.
* A representation is a defined data class, enum or alias, not a second copy of
  an interface. Interface ownership summaries, acquisition profiles, constants
  and unresolved forwards have their own metrics. Constructors, accessors,
  ordinary inline value helpers and alternatives belong to their type, not to
  the command denominator. Concrete RF SubsystemConfiguration's virtual getters
  are also operations. Callback signature and registration belong together;
  separately declared delivery methods count independently. A `via` link names
  a path carrying a value; it does not copy that operation's
  status. A limited operation may carry a fully represented value and vice versa.
  An implementation under IR can carry a Common value. The three BIT_Command
  definitions have different IDs; no credit transfers between them.
* `complete` means the documented consumer contract, not every provider or
  every possible C++ use. `partial` means a restricted payload, family, profile
  or lifecycle. `raw_binding_only` verifies a private FFI path without a verified
  safe surface; `native_only` is an adapter without even that path. `missing`
  means no applicable path identified, `unverified` insufficient evidence.
  `provider_only` requires an anchored rationale (C++ implementation mechanics).
  A future `not_applicable` exclusion requires an explicit catalog-keyed rationale,
  evidence and reviewed policy change, never a mapping edit or provider refusal.
  No consumer declaration is excluded just because it is hard to represent.
* Qualification is separate. `mock_profile` records regression evidence for the
  represented profile; `not_established` makes no qualification claim. See the
  originating task for actual integration results. No provider, device access,
  hardware, compliance, certification, or callback quiescence follows from a rate.

## Evidence and ownership

All artifact paths are repository-relative. The existing [IR schema](../reference/irmel-api-schema.md),
its frozen Git objects, declaration catalog, reviewed bindings and [Ada mapping](../irmel-ada-coverage.json)
are the historical IR/Common Ada baseline. `native/{common,ir,rf}.json` contains
the original native decisions. `legacy` is an exact evidence reference (declaring operation for
inherited paths), **not** a status import. It reuses native definitions, exports
and C test calls, including the Scheduling `CALL` macro. Direct paths can use
`abi`, `public`, `symbol`, `dispatch` and `test` without a safe Ada binding.
An interface rollup measures its child calls, not general ownership guarantees.
Safe complete requires native complete for adapter-backed targets, never the
converse. A true language-only value must explicitly mark `value_only`, provide
a `pure` rationale and still pass public type, conversion, test and facet checks.
The legacy generic `Config` entry is missing; this report records
**partial** typed representation on all layers via `Control::attachChannel`:
`native/src/ir_stream.cpp` constructs `irmel::Config` from channel/platform IDs,
type and location with a bridge-selected listener and fixed flags; see
`ada/src/ams-mel-ir.adb` `Open_Image_Stream` and `native/tests/test_ir_stream.c`.
No claim of a generic config or caller-selected C++ listener. Legacy reviewed
notes describe earlier points in time: the 56 exposure rows and current typed
owners, not old prose about absent attachment, determine today's family evidence.

`upstream/rf-git-evidence.json` uses the same SHA-1 commit/tree/blob traversal,
preserving LICENSE, INTENT and all published headers. `upstream/rf-api.json`
extends the fixed-dialect lexical extractor with aligned classes, operator
overloads, returned function objects, registry and direct static factories,
dynamic factory pointer contracts, the VADB loader, constants and unresolved
forwards. Six `fn...` types describe callable dynamic factory entry points;
count the callable once, not its pointer storage again as data. The dynamic
loader does not establish `create(string)` or `RFFactory::create...(int)`.
All virtual and override tokens are reconciled per header. The three pinned
trees publish headers only under `include`; RF test code and VITA tailoring
notes aren't additional MEL interfaces. AMS Math, VITA and Boost dependencies
remain in literal includes and signatures, not additional MEL definitions.
See [provenance](../upstream-provenance.md) and [RF closure](../task-033a-rf-mel-source-closure.md).

`python3 scripts/mel_rf_audit.py` is an optional Clang 19 AST comparison, not
an ordinary build dependency. It reconstructs exact Common/RF headers in a
temporary directory and uses the repository Math, VITA and Boost includes.
Two VADB headers need Boost.DLL outside that closure. Both remain mandatory in
the offline source checks. Direct `create(config)`, callable `fn*(string_view)`
and registry `create*(id)` are alternatives for acquiring the same family, but
distinct declaration contracts with different inputs and linking requirements.
Count all three, never infer one from another. Public `RFFactory::loadRegistry`
selects the ID mapping and returns success: an additional consumer setup call.
RFRegistry/RegistryEntry are lower-level library, symbol and storage machinery;
they do not add independent consumer calls. The VADB loader takes a filesystem
path and returns a database, not another family variant.

The offline dialect is not a compiler. Links are lexical and can overapproximate nested
dependencies. Source blobs and complete member lists preserve private state,
initializers, access and helpers even when constructors yield fragments. Stable
keys follow the IR schema: repository plus qualified type, or qualified method
and normalized overload; declaration signatures and blobs are frozen separately.
The ledger indexes public value facets by a SHA-256 prefix of type ID and member
signature. Per-layer `facets.json` binds these IDs to a conversion target and
`represented`, `partial`, `not_represented`, `unverified`, `inaccessible_upstream`
or `not_applicable` with rationale. An unaudited type has no facet credit.
Include public fields, getters, construction and mutation semantics, meaningful
enum/variant alternatives and nested values. Setters on a receive-only snapshot
mean preserving the corresponding data, not reproducing a mutable C++ object.
Only reviewed exclusive bounds may be omitted; private storage is not a field
obligation. The inaccessible TempPoint error is explicitly identified and
`ada/corrections.json` conservatively limits its parent without altering the IR audit.
`nested` must match the catalog's data dependencies, excluding infrastructure
and enum-name collisions. A complete parent needs complete nested evidence.
An IR review reference resolves the original type-specific getter audit, profile
notes, test paths and public conversion entry by ID. Other mappings name the
operation, conversion, public type or scalar projection and test, with a checked
dependency path from the operation. One canonical mapping may serve many calls.
Review signedness and width, optional absence, order, units, coordinates, copying,
resource lifetime, errors and unavailable values against that exact path.
See the original header for sentinel values,
units, private state or accessorless construction. Unresolved RF forwards have
no definition to measure. Unverified constants are not invented commands.

## Frozen inputs and current authority

Baseline: merged #325, `0583557467a1afd7211df0199f0edc3169d8133a`.
Ledger SHA-256 `c864b58b2a32f45fd363aef29415e1b7fa3685aed008e4d30111344cd95ad96d`.
The resolver checks both this reconstruction and a digest of all immutable
inputs (see `scripts/mel_changes.py:frozen`). The four layer directories,
`upstream/`, `history/` (original #320 R1 and #325 decisions, not live
transitions), `scopes.json`, both legacy IR inventories, Git evidence, review
and historical Markdown are read-only. `review.json`, `review.sha256` and
helper lists document the migration source, not routine update targets.
`python3 scripts/mel_scopes.py --freeze` reproduces the migration scopes only
on those exact source bytes. No ordinary baseline rotation. Any replacement
or compaction needs a separate independent review, archived old inputs and
history, reproducible before/after ledgers, identity crosswalk, exact deltas
and new pins. Upstream additions require separate provenance/catalog review.

## Ordinary feature or audit

1. Implement and test. Record exact commands, profiles, negative tests and
   omissions in the uniquely owned task note. Generate the dashboard to find
   IDs and `members`. Check `build/coverage/evidence.json` for predecessors.
2. Add **one** `docs/coverage/changes/<language>/<domain>/<task>.json` (lowercase
   letters, numbers and hyphens). The directory is the primary campaign;
   native, Ada, Rust and Python decisions, even across domains, may coexist.
   Example non-credit audit (use your own note and a real affected identity):

```json
{
  "task": "py-audit-activebit",
  "evidence": "docs/py-audit-activebit.md",
  "reason": "Construction and optional fields not yet independently verified.",
  "qualification": "Offline facet review only; no runtime qualification claimed.",
  "changes": [{
    "layer": "python",
    "id": "common:type:ams::iface::mel::ActiveBIT",
    "predecessors": ["baseline"],
    "proposed": {"status": "unverified", "qualification": "not_established",
                 "limit": "Construction and optional fields pending review."}
  }],
  "sources": []
}
```

3. Run `make check-mel-api-coverage` (offline, including controls); for the
   fast data-only pass use `python3 scripts/check_mel_api_coverage.py`.
   Integrate current main and run `MEL_BASE=origin/main make check-mel-api-coverage-delta`.
   Review `build/mel-delta.json` and `.md`. Do not commit build outputs.
4. Open the PR and request independent technical review. Bootstrap checks
   the clean synthetic integration and both event parents, retains proposal
   records and compares to the merged first parent, not the fork. Main pushes
   compare with the event before SHA even across batches; manual builds use
   the first parent. Full Git history required only for integration checks.
   CI publishes exact changes and reports; the documentation build derives
   the API Map in a disposable Git export. Unaffected work needs no record.

### Decision and dependency rules

Each `(layer,id)` and `(path,unit)` has its own predecessor graph. Use
`["baseline"]` initially, then the previous task name. Forks fail until an
explicit reconciliation names **all** competing tips and supplies a new
reviewed decision. No edits to merged files. A record must have decisions,
source revalidation or both. No timestamps, filenames or task number priority.

`proposed` is a full decision, not a patch. Supply `status`, `qualification`
(`mock_profile` only on supported complete/partial paths), and `limit` for
partial/unverified. A direct implementation names `abi`, `public`, `symbol`,
`dispatch`, `test` as in the frozen mappings; include `owner` for typed IR
exposures. Native needs the production symbol, definition, header, map and
compiled C regression. Safe layers need the same native contract, a public
   body, dispatch and language test. A direct partial native operation may
   have `additional_abis` when an additive ABI leaves older consumers on a
   still-supported path. Each entry needs `abi`, `public`, `symbol`, `dispatch`
   and `test`, distinct from the primary ABI, with a checkpoint for the
   exact native definition calling the same pinned operation. This preserves
   existing language evidence without granting new safe-layer credit.
   Raw mirrors name `abi` and `raw` only.
For complete values use `via` to the carrying operation and a sibling `audit`
shaped like `facets.json`: `contract`, `limitations`, `operation`, `nested`,
`public`, `symbol`, `conversion`, `test`, `probe` and every stable `facets`
entry with `state` and `target`. Direct Ada/C projections identify the field
in public and conversion code. No new `legacy` or `review: irmel` shortcuts.
Preserve the baseline facet audit when omitted, or use `audit: null` when
withdrawing an audit; never award complete without it. Incomplete new audits
may stay unverified with an explicit limit, without supplying partial facets.
See `scripts/test_mel_changes.py` for executable #322/#323 examples.

The [IRMEL-ADA-058 reporting transition](../irmel-ada-058-interface-rollup.md)
applies only to snapshots containing that task record. Ada IR owner status then
comes from applicable declared operations and inherited exposures, not from a
frozen owner label. It does not confer qualification or validate child evidence.
For Ada IR operation, acquisition and interface rows, a `proposed` object
containing only `limit` is a prose-only successor. It cannot change evidence
or qualification. For operations and profiles it must name exactly one
predecessor and inherits the last full decision, or the frozen baseline. A
full successor still needs its own evidence and must name the live prose tip.
Interface rows accept only
prose successors; their statuses are not editable decisions.

Run `python3 scripts/mel_scopes.py path/to/file ...` to inspect current units.
Each `sources` entry names `path`, `unit`, `sha256`, `affected` (stable ID
array), `predecessors`. Include each relevant public body, dispatch, conversion
helper, regression body and owner, plus changed shared units. Copy the **entire**
unit label and digest, not just the final symbol. For example, a method in
`impl ChannelView` uses `impl ChannelView.register_buffer`. Check every source
tip in `build/coverage/evidence.json`; name all live predecessors for that unit.
Use `changes: []` for a source-only requalification. Do not run `--freeze` to
fix a stale checkpoint. An unrelated body or module does not need an existing
task's checkpoint. Changed shared code requires explicit
revalidation with affected IDs and test results, even if no status changes.
This is not compiler call-graph inference. Review dependency completeness,
semantic fidelity and tests; refreshed hashes alone confer no credit.

### Declaration identity (MEL-COVERAGE-002 R1)

The proposed migration uses the [corrected scope snapshot](../mel-coverage-002-parallel-evidence.md)
over the same #325 source and ledger. The key includes the path and lexical
owner. Hashes bind the declaration, including its signature and body, to its
enclosing context without hashing siblings. Same-owner overloads are an
ordered group of individually framed definitions: a change to any requires
review of the group. A move is **not** a new sibling: an absent old unit fails
validation. Do not use a new unit as a substitute for an absent predecessor;
identity retirements require separate migration review.

- Rust: inline modules, trait and inherent `impl` headers, simple type
  parameters and `where` constraints, visibility, attributes (including
  `cfg` and `cfg_attr`) and the function itself. Nested functions remain
  inside the outer body. No crate expansion or cross-file module inference.
- C/C++: balanced namespace, linkage and class/struct blocks, access labels,
  qualified definitions, parameters and trailing qualifiers. Conditional
  arms include enclosing `#if`/`#ifdef`/`#ifndef` and intervening `#elif` or
  `#else`. Checks cover source, not a particular compiler configuration.
- Ada: named ends for direct siblings in the repository's formatted dialect,
  package body name and simple generic formals. Local subprograms remain
  inside the enclosing body. Forward declarations and expressions stay in
  shared context. Specifications are whole-file evidence.
- Python: AST spans include decorators and nested function bodies. Direct
  methods include class identity, decorators, bases and class keywords.
  Conditional definitions, nested classes and duplicate names are conservative.

`@context` covers residual source (including shared setup and unextracted
data), ignoring blank lines. Include relevant shared context explicitly for
new files. `file` means revalidate the entire file, **not** a wildcard for a
missing method. The extractor falls back for unsupported macro declarations,
raw literals or spliced directives, unbalanced or crossing conditionals,
complex owners, ambiguous Ada boundaries and unsupported formats. It does not
expand includes, macros or generics, resolve aliases, or prove dependencies.
If a previously split file becomes ambiguous, the old checks fail closed;
separate the unsupported addition or seek explicit migration review.

### Python declaration identity (MEL-PARALLEL-002)

- Domain export modules (`python/ams_mel/{common,ir,rf}.py`) may contain only
  documentation, named relative imports from private modules and one literal
  `__all__` naming exactly those imports. Each export is a unit
  `export:<Name>` bound to its canonical source module; `@context` is the module
  documentation. Unsupported export syntax is rejected; a module-wide
  checkpoint cannot replace `export:<Name>`. A new public export needs its
  own task checkpoint.
- Ctypes partitions (`python/ams_mel/_native_{common,ir,rf}.py`) are reviewed
  only through `decl:<domain>.<name>` units with a `dependencies` map, exactly
  like Rust `abi:` units: the digest covers the declaration's exact statements
  and its transitive closure, including Common imports and the native library
  loader. `python3 scripts/mel_scopes.py <partition>` prints current
  checkpoints. Unsupported dynamic syntax, detached comments, ambiguous
  ownership, cross-domain dependencies and unresolved names are rejected. Any
  declaration added or changed relative to the pinned baseline needs a task
  checkpoint; a `raw_binding_only` decision needs the checkpoint of its ABI.
- A new implemented Python decision needs task-owned `decl:` checkpoints for
  the named ABI and all direct ctypes references in its attested public,
  dispatch, helper and conversion units, including whole-file fallback.
  The dispatch evidence must actually reference the claimed ABI. Use direct
  facade references or a literal `getattr` on a statically recognizable facade
  import; unresolved, ambiguous or dynamic facade usage cannot attest a claim.
  For a public method, also attest the canonical export of its class; for a
  direct value audit, attest the value class's canonical export. The same rule
  applies to typed owners. Frozen layer mappings and exact historical task
  records in the crosswalk retain their reviewed qualification; successors do not.
- Merged whole-module checkpoints on `_native.py`, `__init__.py`, `common.py`,
  `ir.py` and the former monolithic `test_abi.py`/`abi_probe.c` are projected by
  the separately pinned `docs/coverage/history/mel-parallel-002-python.json`
  (reproduce from the original Git objects with
  `python3 scripts/freeze_mel_python_migration.py`). Task
  records are never edited; forged, dropped or rewritten records fail.

### Composable evidence for shared native sources and the Ada C API

On a checkout with the MEL-INTEGRATION-001 source inventory, use
`python3 scripts/mel_scopes.py <path>` on the four paths below. The `sources`
schema and the stable operation/representation IDs in `affected` are unchanged.
Use the full unit label. Check changed and newly added units against your
branch's base; attest each relevant unit in your own task record and retain
all affected IDs whenever you replace a prior review. `['baseline']` means
there is no prior *task checkpoint for that unit*. When there are existing
task tips, name all incomparable tips for a changed unit.

| Path | Unit | Also review |
| --- | --- | --- |
| `native/CMakeLists.txt` | `cmake.target.<target>` / `cmake.test.<registration template>` | `@cmake-context` for shared setup, helpers, multi-target commands and includes; retain any affected included files as separate evidence. |
| `native/tests/mock_provider.cpp` | `mock:<lexical owner>.<class or function>` | Attest each touched fixture family, shared helper and `@mock-context` when changed. Complete classes contain bodies and data; globals with initialization stay in context. |
| `native/include/ams_mel/abi.h` | `cabi:<declaration>` | Reference relevant records, aliases, enum groups and constants as well as the prototype; review `@cabi-context` for shared directives, macro definitions and linkage. |
| `ada/src/ams-mel_c_api.ads` | `ada-decl:<lowercase name>` | Reference relevant types and imports with their aspects; `@ada-decl-context` covers package configuration. Other Ada specs are unaffected. |

The inventory is a separately pinned projection of an independently reviewed
Git revision. Frozen whole-file guards and merged task records remain
immutable; the exact reviewed file tips are checked before their unit
inventory is used. Do not write a new `file` checkpoint for an adopted path
or change the inventory to satisfy a stale fingerprint. `--legacy` prints
the old fingerprints for historical diagnostics. No new source may disappear
into a parser fallback: every extracted unit, including shared context, must
be unchanged or have an explicit current checkpoint; missing units fail.
Moving an identity or retiring a test requires reviewed migration, not an
unrelated successor. Overlapping reviews with different fingerprints and
contradictory stable-ID decisions still need explicit resolution.

This is lexical evidence, not a CMake evaluator, compiler, link checker or
fixture dependency analyzer. Review calls, includes, headers, properties,
macro effects, type dependencies and order-dependent shared setup. Retain
existing C tests, Ada validation, Rust `abi:` closures, Python `decl:`
closures and `export:` identities as applicable. The mechanism cannot grant
qualification or change catalog coverage on its own. See the
[MEL-INTEGRATION-001 qualification](../mel-integration-001-composable-evidence.md).

## Reporting

`aggregates.json` pools complete operation cells over three times the applicable
operation count, complete representation cells over three times the value count,
and separately counts operations complete in all three languages once. Native
gaps, family exposures, requirements, profiles and mock qualification are not
extra unique operations. The delta separates group totals and qualified counts
from per-layer transitions. Bootstrap publishes the Markdown in the job summary.
