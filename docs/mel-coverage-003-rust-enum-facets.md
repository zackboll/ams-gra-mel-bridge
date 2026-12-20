# MEL-COVERAGE-003 — Rust Common/IR enum facets

The former Common/IR Rust facet path required `pub struct` and compared its
public fields to upstream getters. The real `IrstTrackState` and
`IrstTrackMode` declarations both failed with `missing public value`, leaving
the complete report projection blocked by the nested-value gate. The RF enum,
Python `IntEnum`, Rust struct, native and Ada paths are unchanged.

This task adds representation evidence only. It does not change the report
registration operation or the shared receiver. Track remains **8/8 inherited,
0/6 Track-specific complete (two partial), 8/14 complete overall**.

## Evidence contract

- The Rust declaration must be a top-level, unconditional, unrestricted
  `pub enum` with unit variants. Outer comments, standard derives and
  `#[non_exhaustive]` are allowed. Restricted visibility, generics, explicit
  Rust discriminants, variant attributes, payloads and macro-generated or
  nested declarations are not supported. The token reader treats comments and
  strings as non-evidence. Exact declaration and re-export checks do not use
  a whole-file identifier search.
- Every pinned upstream facet ID must appear. Each credited alternative names
  one declared variant; comparison ignores underscores and ASCII case but
  rejects collisions. Complete requires a bijection between non-sentinel
  upstream alternatives and the Rust enum. A partial audit can explicitly
  leave a facet uncredited, but it cannot hide or invent an alternate meaning.
- The supported ABI profile carries the upstream unsigned discriminants:
  implicit ordinals or unique explicit decimal `u32` values. Each Rust arm
  reads the named sys `u32` field and resolves a sys constant with its exact
  pinned value. The converter returns the matched variant in the owned value
  and rejects unmatched raw values with `ProtocolInconsistency`. Rust enum
  ordinals are not used as ABI values.
- A named alternatives regression checks raw-value/variant pairs, and a named
  rejection regression exercises malformed raw records. A public integration
  regression is still required for the audited operation path. The ledger
  owns source checkpoints for the declaration context, converter, rejection
  helper, regression bodies and explicit same-name re-exports through
  `ams-mel-ir` and `ams-mel`. Sys references use the existing transitive ABI
  declaration checkpoints; neither scope splitting nor digests changed.
- This is a conservative recognizer for the existing direct field-match and
  table-driven regression forms, not Rust name/type resolution or a proof of
  arbitrary Rust control flow. It does not infer alias chains, glob exports,
  arbitrary conversions or claims for other enum shapes. Compiled tests and
  review remain necessary. Evidence is mock-profile only.

## Coverage delta

| Rust representation | Before | After |
| --- | --- | --- |
| `IrstTrackState` | unverified | complete / mock_profile |
| `IrstTrackMode` | unverified | complete / mock_profile |
| `IRSTTrackReport` | partial / mock_profile | complete / mock_profile |

`NorthEastDown` is already complete. The new task record follows the three
`rust-ir-050` decisions and reuses the existing report's 16-field audit. The
historical record, report registration, Track counts and all other decisions
are unchanged. The strict baseline on `9b078ec6` also exposes a separate
[native CMake source lineage conflict](mel-coverage-003-cmake-lineage-repair.md).
The source-only join adds no decisions. The exact-base delta reconstructs the
pinned main snapshot with only that join before comparing it to the fully
validated candidate. The earlier PR #359 exception retains its original
scope and zero-transition requirement.

## Qualification

The old validator rejects the complete and partial positive fixtures with
`missing public value` (exit 1); it gives that result independently for
`IrstTrackState` and `IrstTrackMode`. The enhanced validator passes the focused
suite, including the partial case where an uncredited variant is absent.
Negative controls reject omitted and duplicated facets, swapped variant
mappings, wrong or missing conversions, accepting an unknown value, missing
or unrelated test bodies, unrelated/non-public/conditional/non-unit enums,
decoys in comments or raw strings, missing re-exports, missing task scopes,
stale fingerprints and an incomplete nested representation.

The focused runtime commands were `cargo test --locked --offline -p
ams-mel-ir --lib ir_track::metadata` and `cargo test --locked --offline -p
ams-mel --test ir_track track_metadata` using the Rust workspace manifest and a
fresh GCC Debug test-enabled facade and separately compiled mock built from
the exact-base inputs. Both passed (5 private tests and 5 public parents).
No sanitizer matrix was rerun. The source and build input identity audit
compares `native`, `rust`, `ada`, `python`, `integration`, `Makefile` and the
hosted workflow directory to the refreshed main, including the public
headers, export map, sys declarations and runtime fixtures. Those inputs are
unchanged by this task. RUST-IR-050's sanitizer results remain historical:
main has since integrated unrelated shutdown and Instrumentation changes, so
those runs are not presented as new sanitizer results for this exact main.
