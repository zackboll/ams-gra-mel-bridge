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

## R1 — Historical fixture and Instrumentation integration repair

Independent review of `6c16f9a3654e9114d90417498f30bf564b12d76f` found that
`ExactCmakeBase` passed the live checkout and `HEAD` to an intentionally
exact-base-only validator. On a detached copy with changed CMake bytes and a
valid source-only record following the join, strict coverage validation passed
but the original test failed with `immutable CMake reconciliation source
fingerprint mismatch`.

The corrected test checks out the exact `9b078ec6204786c38ef1fff1444beffc30eec4ae`
base from Git objects and copies just the reviewed join and enum records and
their notes from the reviewed proposal commit. The current checker validates
that isolated candidate; it does not execute historical scripts. The exact-base
reconstruction still strictly validates a separate export with only the source
join and its note added. The successor control strictly validates a later
checkout with new CMake bytes and append-only evidence, then runs the historical
reconstruction independently of that checkout. The original extra-task and
unrelated-decision controls remain, and the successor control also verifies
that filtering down the later task set does not let the later source through
the exact-base exception. Neither production validator nor historical hash was
changed. The only coverage delta remains the three rows above, **8/117 → 11/117**.

### Independent native failure

The [original PR Bootstrap run](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/50653902760)
and [exact-main GCC Debug job](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/50651597354/job/156294183579)
reported the same four failures. A local GCC Debug control with the original
registry passed 37/41; the only failures were the four 30-second wrapper
waits, with status 9 and `provider loader references are still outstanding
(possibly retained)`. The wrapper cannot infer intention from that diagnostic.
The existing test bodies and the IRMEL-ADA-056D contract independently establish
that intention:

| Instrumentation case | Contract exercised |
| --- | --- |
| `refusal` | Deferred Close has consumed the owner. The final claim sees `UINT32_MAX`, publishes the exact refused Return and retains the orphan graph. |
| `deferred-throw` | Deferred Close has consumed the owner. The final claim sees the provider exception and retains the orphan graph. |
| `uncertain` | A test-injected bookkeeping exception after the deferred handoff leaves the claim outstanding and publishes uncertain cleanup; no detach or channel destruction is attempted. |
| `uncertain-early` | The same exception occurs before Close; Close observes the latch, consumes the public owner and reports uncertain cleanup without detaching or destroying the provider channel. |

Each test closes the remaining public handles, requires `AMS_MEL_TIMEOUT`,
drops its explicit mock DSO pin and requires no unload marker. Immediate
refusal/exception followed by explicit retry, and the deferred-Disable-failure
case with a successful detach, still require `AMS_MEL_OK` and actual unload.
The separate native commit declares exactly the four named cases in the
existing retention registry. It changes neither the wrapper's exact status
and diagnostic matching nor the tests' retirement assertions. The registry
is already included by the pinned CMake file, has no prior scoped fingerprint,
and requires neither a CMake edit nor a new exact-base exception or join.

`ctest -V -R '^(ir_instrumentation_detach_result_|ir_detach_result_layout$|shutdown_wrapper_|unload_quiescence_)'`
passed **41/41 each** with GCC 14.2 and Clang 19.1.7, in Debug and Release.
The four newly declared cases emitted their named retained-provider diagnostics
in every profile; they did not establish a shutdown fence. The seven wrapper
controls still reject unlisted retention, a hard error with loader text, and a
declared retention case that actually drains, and preserve original nonzero
test statuses. The ordinary retirement checks also passed. No production,
language or sanitizer inputs changed; no sanitizer campaign was rerun.

The delivered commit and merge-tree identities, R1 documentation manifest and
independent verification, and hosted check results are recorded on
[PR #366](https://github.com/zackboll/ams-gra-mel-bridge/pull/366).
