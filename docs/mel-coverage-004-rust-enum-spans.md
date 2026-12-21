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

## R1 — reconcile with merged Image detach outcomes (#373)

The refreshed base is `98b9a6de4718cfdaabe6033d175913043990e9b6` (tree
`b4fcfab8d921486cf2bccc6d141b4e18f6d81730`). Strict
`python3 -W error scripts/check_mel_api_coverage.py` passed on its unchanged
tree before the merge. The original proposal and #373 had independently joined
`irmel-ada-056f` and `rust-ir-051` for `mock:namespace.MockTrackChannel` in
`native/tests/mock_provider.cpp`. Both joins covered the same 12 affected IDs.
R1 retains #373's pinned #371 reconstruction and removes the general historical
source-graph relaxation described above. Ordinary history resolves source
tips strictly again, as it does decision tips; all existing exact-base repairs
and historical records remain unchanged. No new reconstruction exception is
introduced.

The Rust task retains its Track mock attestation alongside the candidate
representation evidence, now as a successor of the live `irmel-ada-056g`
checkpoint. Re-extracting the integrated class yields the same SHA-256,
`d7d67aa2e54a1f1eabeb207789835edfddf7f5e05111a380c120fd372a14d748`,
and the full affected-ID set is preserved. It is the only direct scope
overlap. Verified against current source and live predecessors: 16 C ABI
declaration units, three native mock units, and 20 Rust sys declaration
closures on the files shared by the two records. No whole-file review was
added or refreshed.

The exact-main delta control passed on the pinned #373 fixture plus the Rust
record. It requires the four Rust representation transitions in the table
above and nothing else: IR 15/117 → 19/117, all-domain 25/320 → 29/320, IR
operations 46/84 unchanged, and Track inherited 8/8 unchanged. It also requires
the unchanged #371 fork to fail strict resolution, the pinned repair to
reconstruct only the native and Ada detach limitation updates introduced by
#373, an ordinary source fork to fail history-aware reconstruction, and any
edit to the merged Ada evidence record to fail the immutable-history check.
Missing Track join predecessors, affected IDs or fingerprints, missing nested
evidence, and a scoped addition without review are rejected; an independently
reviewed scope composes with the Rust task. The focused reconstruction run
passed 3/3, and `cargo +1.98.1 test --locked --offline -p ams-mel-ir --lib`
with the `ir_track::metadata::tests::candidate_` and `report_` filters passed
2/2 each against the integrated native inputs.

The original PR #372 hosted qualification (10/10) is prior evidence for
`688cb208771096acc8446057b0ef91095b2bfbad`, not a fresh R1 result. Compared
with refreshed main, R1 changes neither runtime inputs nor hosted policy:
native `850e84741fcd7c1a9dbc00908cd76bea345bd4aa`, Ada
`afe7d90484a7da2b180f771604715c7f0380b643`, Python
`95603e9512f55ac6efdf6fff1f6a36ff2ffddd41`, Rust
`01b4e5812343979196f344d0ff86582d1bff5a33`, Rust sys
`99dbc33f1b920d119eeed2bce84c27cf0bee56df`, and `.github`
`bf8ecd3e859aa90596a7ce9d85c2194534dba640`. The native build inputs match
qualified #373 HEAD `dcd5dc9aec340d6d2486c75c258358913f68130f`. Its
tests-disabled Release ELF has SONAME `libams_mel_c.so.0`; counting its
versioned exports yields 396, including the Image addition. The sorted export
list SHA-256 is `31f0a34bb488bd56df286fe47d6bcd3bb9ef9f2f304958cb3b52ab18d7da97df`.
The full compiler and sanitizer matrices are reused on matching inputs, not
rerun or claimed as new passes on the changed baseline.

R1's remaining qualification gates are `make test-policy` (which includes
`make check-mel-api-coverage`), the exact-main history-aware delta, two
independent ten-report generations, the pinned documentation-source
regressions, and a pinned documentation build with separate verification.
Exact commit and artifact identities and gate exit codes are recorded with
the qualification on the existing [PR #372](https://github.com/zackboll/ams-gra-mel-bridge/pull/372),
not in committed generated reports.

All merged Ada detach decisions and limitations stand, including Image's
supported acquisition boundaries, inherited pending Stop cleanup without
historical Stop Returns, and no claim of provider callback quiescence,
unload, or Session shutdown. Rust remains qualified only for the existing
mock representation profile; it gains no callback registration guarantee,
real-provider qualification, or API/ABI changes.
