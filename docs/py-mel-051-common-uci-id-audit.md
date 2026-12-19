# PY-MEL-051 — Python Common `UCI_ID` representation audit

Starting and incorporated main: `63ea7b2cfd2a657c27e6b5637e6d44cc5db11a80`,
tree `7af0f6b8317ee481348256798f097b17527d1ff4`. The pinned Common MEL
commit is `f6908437d8fd2f7fb69896f9eb9cfd272d10c439`, tree
`f1f146d79f03a2ca0a59412aaf3d2c6d7dfba40f`. The exact upstream header
`include/mel/library/UCI_ID.h` is blob `df08fafc7d3f8c8152ea6bb22d8473bee1e8523f`,
SHA-256 `680fac8ebb27b6e57b05db5cd197919d043802ae89c31fbddee569ee5590d3af`.
The [frozen Git evidence](reference/irmel-upstream-git-evidence.json) reconstructs
the pinned commit/tree/blob; its bytes match the [vendored header](../native/vendor/common-mel/include/mel/library/UCI_ID.h).

## Declaration and disposition

`common:type:ams::iface::mel::UCI_ID` was **unverified** in Python, with no
type-specific audit. This task records **partial** (`mock_profile`), not
complete. The pinned declaration describes the label as human-readable text
but calls no validator: construction moves the supplied `std::string` and the
setter assigns it without inspecting bytes. For example, a string of three
bytes `61 00 62` and a one-byte string `ff` are representable upstream. Neither
survives the bridge's existing NUL-free, strict UTF-8 policy. This is a restricted
payload in the sense of the [coverage methodology](coverage/methodology.md),
not a provider-only feature or a language exception. No native redesign or
weakening of validation is attempted.

| Required frozen facet | Pinned declaration / semantics | Python mapping and evidence | State |
| --- | --- | --- | --- |
| `a2082f95b631b9e1f86b` | `UCI_ID(const std::array<std::uint8_t, UUID_SIZE>&, std::string)` copies all 16 octets and owns the supplied string | `UciId(uuid, descriptive_label)`, direct value, both direction boundary tests and compiled Track/attachment sends; strict UTF-8/no NUL only | partial |
| `59981aad07654506998a` | `bool operator<(const UCI_ID&) const`: UUID **and** label lexicographically less | `UciId.__lt__`; `test_pinned_comparison_is_strict_on_both_fields` checks both-less, equal-axis, opposite-axis, reverse and unrelated type. Unicode scalar order agrees with unsigned bytewise UTF-8 order on the accepted domain | represented on the accepted domain |
| `d9cde8cd50035f88ca35` | `getUUID() const` returns a const reference to the entire unsigned array | `.uuid` owns the exact `bytes`; layout probe, independent boundary byte patterns in both directions and copied runtime snapshots | represented |
| `90323f6aac52124f8ae2` | `setUUID(const std::array<std::uint8_t, UUID_SIZE>&)` replaces the UUID only | `replace(value, uuid=...)`, or explicit construction; `test_value_operations` verifies exact replacement and unchanged original. No live mutable C++ owner is exposed | represented |
| `65d5f134c00b9abd6296` | `getDescriptiveLabel() const` returns a const reference to the entire string | `.descriptive_label`, C span copy before snapshot Close, no label aliasing; arbitrary non-UTF-8 or NUL bytes not carried | partial |
| `e9604fa6595866ee5b48` | `setDescriptiveLabel(const std::string&)` replaces the label only | `replace(value, descriptive_label=...)`, or explicit construction; exact preserved text, but can only replace with NUL-free UTF-8 | partial |

Three of six catalog facets are represented; three are tested for the narrower
profile but not fully represented. `scripts/mel_facets.py:facets` already
includes mutators for value fidelity rather than requiring mutable setters on
owned snapshots. The setter mapping does not claim in-place mutation or alias
effects. The catalog excludes defaulted special members and uses a lexical
`operator=` filter that also omits `operator==`; the following are independently
audited from the header, not ignored or granted invented facet IDs:

* Default construction zero-initializes the UUID and uses an empty string.
  `UciId(bytes(16), "")` carries this exact value; `UciId()` still raises
  `TypeError`. C++ copy and move construction and assignment are defaulted.
  Python copies, pickle and rebinding preserve an owned value; there is no
  moved-from state or in-place assignment. Destruction is defaulted; Python
  values require no `close()`.
* The explicit `operator==` requires both UUID and label equality. Python
  dataclass equality and hashing use both fields. Same label/different UUID at
  each byte position, and same UUID/different label, compare unequal. There is
  no separately declared `operator!=`; Python `!=` complements equality.
  There is no declared `<=`, `>=`, three-way comparison, hash or other
  identity comparison. Python may reflect `<` for `>`; it is not a total order.
* `UUID_SIZE` is a namespace constant, not a type member. Private `uuid{0}` and
  `descriptiveLabel` are projected through their accessors, not independent
  public fields. No other public UCI_ID members or nested representations.

Two narrow Python changes: expose the pinned `<` rather than tuple ordering
or no ordering; validate `bytes`/`str` subclasses by actual contents and store
exact immutable primitives. A subclass cannot spoof length, NUL validation or
encoding, nor carry custom equality/hash state into the value. Both constructor
arguments and public field names remain unchanged. `ams_mel.UciId` is a
compatibility re-export of `ams_mel.common.UciId`; IR and RF do not define or
export copies. Ada's private value owns a 16-octet array and label (predefined
two-field equality, no UTF-8 validation in `Create_UCI_ID`); Rust's Common value
owns `[u8; 16]` and a NUL-free `String`, with derived two-field equality. Neither
supplies independent proof of Python coverage or of unrestricted C ABI labels.

## ABI, conversion and tests

`ams_mel_uci_id_v1` carries `uint8_t uuid[16]` at offset 0 and
`ams_mel_string_view_v1 descriptive_label` at offset 16; LP64 size 32,
alignment 8. The view is `{const char *data; size_t size;}` (offsets 0/8,
size 16, alignment 8 on LP64). The Common C11 probe checks field types and the
exact array extent; `test_abi_common` compares compiled size/alignment/offsets
with the private `UciIdV1`/`StringViewV1` ctypes records. Length is in bytes,
not characters and not inclusive of a terminator. A zero-length span requires
no reads and may use a null pointer; nonempty spans require valid readable
storage for their stated extent. Python checks null, address arithmetic and
size, not whether arbitrary non-null storage is mapped. Labels in received
views are borrowed only until the carrier snapshot closes.

* **Direct value and injected boundary:** `test_common_uci_id.UciIdTests`
  is discovered by `make test-python`. The declaration-level profile test
  asserts the two fields independently. `_RawImageConfig._id`/`_view` handles
  Image (including versioned mode), StackedImage, Track, Scheduling, Image
  control, C2, Health and Instrumentation attachment. Track and Scheduling also
  capture stable values via `_attachment_identity`. TrackDataUpdate instead
  captures all three identities with `_track_update_types._identity`, then
  uses `_RawTrackDataUpdate._id`. Both serializers copy all octets and retain
  independent UTF-8 buffers in their call bundle; both use byte length without
  the extra terminator. They are equivalent for canonical `UciId` values.
  The isolated serializer probe does not dispatch a native call.
* **Inbound ABI boundary:** `_copy_uci_id` uses `_copy_string_view` and
  publishes owned primitives; this is shared by capabilities, C2 security,
  Health/BIT, CalibrationConfiguration, CalibrationStatus and StackedImage
  header converters. Injected spans check exact length (not the backing
  string length), non-null and null empty spans, invalid UTF-8, embedded NUL,
  null nonempty spans, oversized extent and address overflow. Overwriting UUID
  and label backing and deleting the ctypes objects leaves the value unchanged.
* **Native:** the typed attachment and TrackDataUpdate native parsers copy the
  UUID in array order and copy/validate label spans before provider dispatch.
  Channel capability (`ir_channel.cpp`), StackedImage (`ir_stacked.cpp`),
  Health, C2 and calibration readers copy the getters into snapshot-owned
  backing before exposing their C views. The native UTF-8 policy, not the
  pinned declaration, is the limitation. No native ownership/API change.
* **Compiled mock, unchanged regression inputs:** the StackedImage
  `test_factory_boundaries_and_identity_forwarding` scenario verifies both
  outbound identities in the provider. TrackDataUpdate's
  `test_rich_dispatch_once_no_other_send_enable_query_or_registration` uses
  `verify_rich_track_update` in the compiled mock to check three independent
  UUIDs and labels, not echo them back. `test_c2_rich_capability_snapshot_is_fully_owned`
  copies two provider-supplied values and verifies them again after provider
  unload. PY-MEL-050's `test_complete_copied_headers_and_common_metadata` checks
  both nested identities in each of two headers after header Close and provider
  unload, including supplementary-plane text. These are complementary inbound
  and outbound evidence, not claims that the mock echoes the same identity.

## Dependent Python representation audit inventory

The only Python audit with an explicit `nested` edge to this ID is
`ir:type:ams::iface::irmel::StackFrameHeader` (`ams_mel.ir.StackFrameHeader`,
partial). The merged record accounts for all 25 header facets and qualifies
copying of all twelve fields. The only unresolved nested dependency is Common
`UCI_ID`; there is no missing header field in that audit. The Stacked operation
and profile are independently partial (pixel storage/delivery isn't covered).
This task unlocks **zero** complete dependents; it leaves the header unchanged
for individual reassessment in PY-MEL-052. Other lexical dependencies (for
example `ChannelCapability` and `TrackDataUpdate`) are not explicit completed
Python audits; no completeness is inferred for them from carrier tests.

## Integration boundary

Unmodified main fails MEL evidence resolution: PRs #357 and #358 produced two
different live whole-file checkpoints for `native/tests/mock_provider.cpp#file`
from `irmel-ada-056`. A source-only checkpoint can join the tips for the
candidate, but the history-aware validator reconstructs the baseline using just
the merged tasks, so candidate evidence does not repair that baseline. No
historical record, validator, lock, exclusion or denominator was changed.
