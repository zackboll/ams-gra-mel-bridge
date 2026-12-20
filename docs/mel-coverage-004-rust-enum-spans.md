# MEL-COVERAGE-004 — Rust prefixed enum and span-element qualification

Reproduction base: `38d08342a297a0feadd69572a30714aa9e707947` (merged #370), tree
`3c8ba6c1a8f454fb69adebdc4dde38a8d719f87f`. Prerequisites are
[MEL-COVERAGE-003 (#366)](mel-coverage-003-rust-enum-facets.md),
[MEL-INTEGRATION-001 (#369)](mel-integration-001-composable-evidence.md), and
[RUST-IR-051 (#370)](rust-ir-051-candidate-object-metadata.md). No changes
to production or runtime test sources, public API, or ABI.

Main advanced to `9149fe6f77a91e7e3c8f2839138a23f8b42c1187`, tree
`7578606e4b511b7a67e0dcfd60df13353cca79ee`, when independent #371 merged.
That is the integration base. Its `MockTrackChannel` class unit overlapped
#370's earlier fingerprint. The new record explicitly joins both source
predecessors and retains their affected-ID union at the merged #371 digest.
This is a scoped revalidation, not a new detach decision or an edit to #371.
The added mock branch only releases a held completion in the new detach
example scenario. The ordinary delta now reconstructs historical decisions
without requiring a winning *historical source* fingerprint. Source entry
shape and ancestry, immutable records, and an unambiguous decision graph
remain mandatory; the live integration must still pass the strict source-tip
check. No historical record or exact-base exception is changed.

## Original validator rejections

On the exact base, individually requesting `complete` on the three audited
structs, and attempting the enum audit through the existing enum lane, gave:

```text
HotRegionTypeEnum: wrong Rust enum facet: HOTREGIONTYPE_INVALID = 0
HotRegionTypeEnum after supplying the exact mapping directly: unrelated Rust enum alternatives regression: HotRegionType
HotRegion: missing nested evidence: ir:type:ams::iface::irmel::HotRegion
CandidateObjectHeader: missing nested evidence: ir:type:ams::iface::irmel::CandidateObjectHeader
CandidateObjectMessage: missing nested evidence: ir:type:ams::iface::irmel::CandidateObjectMessage
```

The direct mapping check already accepted the `copy_hot_region` arms and
unknown rejection. The enum checker could not match the prefixed upstream
names, and its report-style test checker expected a direct raw struct conversion
in an enum loop, not an ordered span selected via `convert_event`. The existing
struct facet audits already covered their published data; the unresolved child
blocked each complete parent. These were validator limits, not missing Rust
converters, missing runtime tests, or an unsupported published enum value.

## Evidence contract

The optional `upstream_prefix` is an explicit uppercase prefix ending at an
underscore boundary. For this bounded dialect each single-word Rust variant
must reconstruct its exact pinned spelling as prefix plus uppercase variant.
The reconstructed set must equal the full enumerator set; there is no inferred
prefix, arbitrary alias, punctuation removal or fuzzy match in this lane.
`HOTREGIONTYPE_INVALID`, `HOTREGIONTYPE_FLARE`, `HOTREGIONTYPE_SOLAR` and
`HOTREGIONTYPE_MASK` map to `Invalid`, `Flare`, `Solar` and `Mask`, with values
0, 1, 2 and 3. The converter must use the corresponding canonical
`AMS_MEL_IR_HOT_REGION_*` sys constants, with matching values and rejecting
fallback. `Invalid` is published (0); it is not an unknown discriminant.
The unprefixed Common/IR dialect and historical report decisions are retained.

The `track_candidate_span` profile verifies active Rust token groups, not
comments, string occurrences, or arbitrary matching names. It links the
public receiver and v2 tagged event to `convert_candidate`, the checked span
and fallible `copy_mapped(..., copy_hot_region)?` initializer. The vector is
unpublished on element error; the selected event can return only a complete
message. The explicit success release and disarmed guard's error cleanup are
checked, as are the re-exports through `ams-mel-ir` and `ams-mel`.

The existing private positive test initializes the ordered raw alternatives,
converts the full span through `convert_event`, checks the returned length,
and compares each returned `kind` to its expected variant. The existing
receiver test injects unknown value 4 in a valid active span, unwraps the actual
result as an error and checks both `ProtocolInconsistency` and the specific
unknown-value diagnostic. Its successful candidate case asserts the returned
data. Both branches check the release probe count after receive; this is a
probe of native handle release calls, not a new provider lifetime guarantee.
Public mock tests exercise the existing facade and owned snapshots.

## Coverage delta

| Rust IR representation | Previous | New |
| --- | --- | --- |
| `HotRegionTypeEnum` | `unverified / not_established` | `complete / mock_profile` |
| `HotRegion` | `partial / mock_profile` | `complete / mock_profile` |
| `CandidateObjectHeader` | `partial / mock_profile` | `complete / mock_profile` |
| `CandidateObjectMessage` | `partial / mock_profile` | `complete / mock_profile` |

The append-only record succeeds RUST-IR-051 for these four cells. Its source
units name their own live predecessors and use declaration closures for Rust
sys. No new shared whole-file dependency, migration or exact-base exception.
The enum enables `HotRegion`, then the header and message; the other nested
values retain their reviewed evidence. Rust IR complete representations move
15/117 → 19/117; all-domain Rust complete representations move 25/320 →
29/320. Rust IR operations remain 46/84 and Track inherited remains 8/8.

## Qualification evidence

- The positive controls reconstruct the #366 report enums, all four candidate
  alternatives and the nested candidate values. Mutation controls reject
  incorrect prefix use, enum domains, values and sys associations; missing or
  wrong exports; bypassing the active converter; synthetic, skipped, or vacuous
  assertions; accepting unknown values; cleanup failures; incomplete nested
  audits; stale fingerprints; and missing source or ABI units. Git fixtures use
  immutable commits. The reconstruction also exercises the actual #371 overlap
  and a separate scoped CMake registration with no change to the resulting
  ledger; dropping that registration's checkpoint is rejected.
- Fresh Rust 1.98.1, `cargo test --locked --offline`: private
  `-p ams-mel-ir --lib ir_track::metadata::tests::candidate_` **2/2**,
  `report_` **2/2**, and `event_released_on_view_and_conversion_failure`
  **1/1** (same private module); public `-p ams-mel --test ir_track
  track_metadata` **6/6**. All exited 0 on both pinned bases, using the existing
  #370 facade/mock and then a focused GCC Debug facade/mock build from #371.
  `ctest --no-tests=error -R '^ir_track_(metadata|request_system_data)_contract$'`
  on the latter build passed **2/2**, exit 0. The tests remain unchanged;
  `cargo fmt` is not required for this source-only validator change.
- The committed proposal changes no `native`, `rust`, `ada`, `python`,
  `integration`, Makefile, GPR or `.github` source relative to integrated main.
  Native tree `b9af3c7f4b00daf9780fb0ec864f97267c60127d`, Rust tree
  `d1dffb5d7d3a6c7579b80b07009ebee372e8efb9`, Rust sys tree
  `ce90a32575b542ba3cff1a09cae0acf5ac6da5ab`, and `.github` tree
  `bf8ecd3e859aa90596a7ce9d85c2194534dba640` identify the inputs. The public C
  header, native mock and export-map blobs are `4bef3fb9f7c329878e088e0302ad66abd0950ed0`,
  `728a9b322102583b285795544410fddd438c3fe5`, and
  `70119705d9384e591c6eb5620f5ef5007333ab68`. The #371 tests-disabled ELF's
  395 versioned exports (SHA-256
  `48d961d471a803d3651f40a78ad5c715696d74dddc92097b66f9c23abb4ee6bf`) and
  `libams_mel_c.so.0` SONAME are reused; the single export added since the
  reproduction base belongs to #371. No new binary ABI claim is made.
- #370's native and Rust sanitizer results are historical, not a fresh pass on
  #371. #371's native qualification applies to its identical native inputs
  (verified against `4b6b14c1`); the focused tests above cover the integrated
  candidate and report path with the current facade. No full compiler or
  sanitizer matrix was rerun. Hosted CI policy is unchanged.
- `make generate-mel-api-coverage` ran twice; all ten reports matched byte for
  byte and both commands exited 0. The sorted `sha256sum` manifest digest is
  `306a58bec40279b55ed88ac598c74eb0c159aa6ea7b153791d1fa59a19829eff`.
  Generated reports and logs are not committed. The PR records the exact
  integration, policy, and pinned documentation results on the committed tree.

## Remaining limits

Representation qualification covers the existing inbound mock profile. It
does not implement independent callback registration, candidate pre-processing
metadata, mutable upstream objects, real-provider or hardware qualification,
or callback quiescence. Track callback registration limitations are unchanged.
The collection checker intentionally supports the reviewed syntax of this path,
not arbitrary Rust dataflow, macro expansion or equivalent refactors. Relevant
scope changes require reviewed requalification, not merely refreshed hashes.
