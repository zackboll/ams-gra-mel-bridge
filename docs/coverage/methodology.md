# Consumer coverage: method and maintenance

[Dashboard](summary.md) · [All states](ledger.json) · [Parity](parity.md) · [Backlog](backlog.md)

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
remain authoritative for IR/Common Ada. `native/{common,ir,rf}.json` owns native
decisions. `legacy` is an exact evidence reference (declaring operation for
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

`native/rf.json`, `ada/rf.json`, `rust/{common,ir,rf}.json` and
`python/{common,ir,rf}.json` are independently owned. Follow the same key
through the layers, `parent` for inheritance, `owner` for family reachability,
and `via` for nested conversions. `abi` resolves the production C header, export
map and definition. `public`, `symbol`, `dispatch`, `test`, and `task` where
available point to source, body, test and supporting contract. For Ada the body
uses a private imported function. The layer's `review.json` seals mappings and
source/test bytes, including separately listed conversion helpers. Each layer
owns its `review.sha256`; no common mutable anchor. Checks verify those references,
not semantic correctness by string matching. The locks are review checkpoints,
not independent approval. Reviewers must examine behavior, actual tests, units,
variants, failure atomicity, ownership, timeout versus cancellation and cleanup.

## Feature and correction workflow

1. Start from merged main, identify affected IDs including Common reuse,
   descendants, profiles and aliases. Add implementation and negative tests
   together. Document supported fields and omitted alternatives, provider
   prerequisites, resource lifetime and unresolved semantics in the task note.
   Leave unknowns unverified. Preserve earlier qualification evidence.
2. Edit just the owning maps. For Ada IR follow the existing review procedure
   too. Update bindings, C and safe tests and referenced helper paths together.
   Generate a **candidate**, e.g. `python3 scripts/mel_review.py rust > /tmp/rust-review.json`.
    Diff against the layer lock and inspect each changed dependency, including
    `helpers.json`. After review replace only that lock and its adjacent SHA-256
    (lowercase hex plus newline). No wildcard directory seals. Changed contract,
    conversion or regression files require a checkpoint and affected tests;
    formatting or inline comments also change file bytes, but can retain the
    classifications after diff review and requalification. Separate documentation,
    unrelated files and new modules not used as evidence do not invalidate these
    checkpoints. Register new helper dependencies with their owning layer.
    A native checkpoint requires rerunning all consumers of the affected contract.
3. A new upstream declaration requires separately reviewed provenance. Re-freeze
   Common/IR per their schema; for RF run `python3 scripts/rf_catalog.py CHECKOUT OUTPUT`
   with absolute checkout and fresh existing output directory. Verify identities,
   all headers, aliases, callbacks, inheritance, overloads, helpers and exclusions
   independently before updating pins, catalog anchors, maps and control totals.
   Ordinary validation never fetches dependencies or approves a new denominator.
4. Run `make generate-mel-api-coverage`, review the derived diff, then
    `MEL_BASE=origin/main make check-mel-api-coverage-delta`. The first run writes
    `build/mel-delta.json` and `build/mel-delta.md` **before** rejecting unmatched
    changes. Add a uniquely named `transitions/<task>.json` array of records with
    `reason`, repository-relative `evidence` file, `qualification` requirements
    and a nonempty `changes` list. Copy only the exact reviewed entries (`id`,
    `layer`, `metric`, `previous`, `proposed`), including qualification and limits;
    `catalog` covers additions, deletions and changes of applicability or taxonomy.
    Every change needs one record; no broad waivers, duplicate events, replays
    or edits to prior records. No transition file for an unchanged ledger.
5. Fetch and integrate current main. Reconcile overlapping decisions explicitly.
    Regenerate summaries, parity, backlog, ledger, pooled counts and API Map from
    combined inputs. For a conflicted embedded guide preserve independent prose,
    restore a single matrix marker and regenerate. Never select one side's totals.
6. Repeat the delta command, then
   `make test-mel-api-coverage` and `make check-mel-api-coverage` (also required by
   Bootstrap `make test-policy`). Generation never edits locks. Commit reports
   and the embedded API Map matrix with the evidence, not hand-edited numbers.
   Run `make check`, `make test-rust test-python`, documentation and applicable
    feature qualification.
7. Request independent technical review of the exact commit/tree, records and
    evidence. A syntactically valid rationale or refreshed hash is not approval.

## Integration and reporting

Bootstrap checks the clean synthetic merge and both event parents. Compare the
integrated result with its merged first parent, **not** a stale branch fork.
The head/base fork is checked separately for lost proposed decisions and transition
records. Main pushes use the event's previous first-parent commit; manual runs
use the immediate first parent. Locally specify an integrated ancestor with
`MEL_BASE`; use `HEAD^1` for a local merge. No history search for a convenient
inventory. A shallow clone must fetch full history. A source archive can run
the offline inventory but cannot certify a merge delta. Only PR 320 at the
exact pre-adoption base in `mel_delta.py` can reconcile against the independently
reviewed PR ledger rather than a merged ledger. Its merge must retain ancestry.
If main advances before adoption re-review the exact pin; never skip the gate.

`aggregates.json` pools complete operation cells over three times the applicable
operation count, complete representation cells over three times the value count,
and separately counts operations complete in all three languages once. Native
gaps, family exposures, requirements, profiles and mock qualification are not
extra unique operations. The delta separates group totals and qualified counts
from per-layer transitions. Bootstrap publishes the Markdown in the job summary.
