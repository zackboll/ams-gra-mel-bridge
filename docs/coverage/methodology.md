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
  the exact reviewed path carrying a value; it does not copy that operation's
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
remain authoritative for IR/Common Ada. Native IR/Common uses the native definition,
export and compiled C evidence in that review, not the existence of a raw import.
The current review has no native-only deltas. Its operation classifications
are unchanged. The legacy generic `Config` entry is missing; this report records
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

The dialect is not a compiler. Links are lexical and can overapproximate nested
dependencies. Source blobs and complete member lists preserve private state,
initializers, access and helpers even when constructors yield fragments. Stable
keys follow the IR schema: repository plus qualified type, or qualified method
and normalized overload; declaration signatures and blobs are frozen separately.
The ledger indexes public value facets by a SHA-256 prefix of type ID and member
signature. These are inspection aids, not independent completeness assertions
about every field of a partial type. See the original header for sentinel values,
units, private state or accessorless construction. Unresolved RF forwards have
no definition to measure. Unverified constants are not invented commands.

`native/rf.json`, `ada/rf.json`, `rust/{common,ir,rf}.json` and
`python/{common,ir,rf}.json` are independently owned. Follow the same key
through the layers, `parent` for inheritance, `owner` for family reachability,
and `via` for nested conversions. `abi` resolves the production C header, export
map and definition. `public`, `symbol`, `dispatch`, `test`, and `task` where
available point to source, body, test and supporting contract. For Ada the body
uses a private imported function. The layer's `review.json` seals mappings and
source/test bytes, including conversion helpers. Checks verify those references,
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
   Diff against the layer lock. For a justified regression or correction record
   old/new IDs, rationale and reproducible evidence; review changes before replacing
   that lock and its `ANCHORS` digest in `scripts/mel_evidence.py`. Do not blindly
   refresh hashes. Concurrent source changes in reviewed paths require a recheck.
3. A new upstream declaration requires separately reviewed provenance. Re-freeze
   Common/IR per their schema; for RF run `python3 scripts/rf_catalog.py CHECKOUT OUTPUT`
   with absolute checkout and fresh existing output directory. Verify identities,
   all headers, aliases, callbacks, inheritance, overloads, helpers and exclusions
   independently before updating pins, catalog anchors, maps and control totals.
   Ordinary validation never fetches dependencies or approves a new denominator.
4. Run `make generate-mel-api-coverage`, review the derived diff, then
   `make test-mel-api-coverage` and `make check-mel-api-coverage` (also required by
   Bootstrap `make test-policy`). Generation never edits locks. Commit reports
   and the embedded API Map matrix with the evidence, not hand-edited numbers.
   Run `make check`, `make test-rust test-python`, documentation and applicable
   feature qualification. Reconcile changed main before requesting independent
   review. Preserve normal Git conflict resolution; regenerate derived outputs
   only after reconciling their inputs.
