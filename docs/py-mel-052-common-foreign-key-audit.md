# PY-MEL-052-R1 — Python Common `ForeignKey` representation audit

**Audit outcome: `COMPLETENESS_UNSUPPORTED`.** The existing value preserves
both fields exactly within the Health receive path's NUL-free UTF-8 profile.
The pinned `std::string` declaration has a wider domain for **both** fields.
Recommend `partial / mock_profile` for this Python representation only,
pending a maintainer disposition on the coverage regression. This audit
does not submit a downgrade or change validation.

## Source identities and existing evidence

| Source | Commit | Tree |
| --- | --- | --- |
| Resumed branch and previous main (#365) | `9b078ec6204786c38ef1fff1444beffc30eec4ae` | `6fd684fde932db83b8021e93b0bc3ccf2cdd4f06` |
| Composable evidence integration (#369) | `8b3074b589ba172794638ef3a449c6fd16b57579` | `31641fc5f40e96a79b2e559115f3e02329c605b0` |
| Fetched, fast-forwarded and last refreshed `origin/main` (#367) | `22126177e2bf171f08bd7838a99f3a94d87a618a` | `5cfc960cc8d911e0bf1e63bc6902c3734e3f67df` |

`common:type:ams::iface::mel::ForeignKey` resolves to the frozen Python
`complete / mock_profile` decision, with no task decision successors. The
classification originated in `b9c4fbe6f1b552bd2441c30449a420d59b0fbca8`;
`052a797719252ced3f0d8970a035c1964ebe30a1` supplied the frozen facet audit.
The decision is in `docs/coverage/python/common.json` and the audit is in
`docs/coverage/python/facets.json`. The audit describes owned UTF-8 text and
explicitly limits its evidence to a receive projection. It cites the Python
value and converter introduced by PY-MEL-005 (`c014730af5ced0aa38f86e673958963c67d99700`)
via the pinned `HealthStatusChannel::registerMetadataCallback` overload for
`MFA_Status`. That operation independently remains `complete / mock_profile`.

The canonical export is `python/ams_mel/ir.py#export:ForeignKey`; the original
flat `ams_mel.ForeignKey` is the identical class. The frozen source scopes
cover `_health_types.py#@context` (the field-only dataclass),
`_health_convert.py#_component` / `_mfa` / `_text`,
`_health_metadata.py#HealthMetadataStream.receive` and
`test_ir_health_metadata.py#expected_mfa` /
`HealthMetadataTests.test_all_six_families_full_graph_after_all_native_owners_and_dso_close`.
The existing regression compares the entire expected graph after provider
unload, including both fields (`rack-β`, `aircraft`) in both components, and
checks pickle round-tripping. The Common C11/ctypes regression checks both
field offsets, size and alignment. These specific checks, not the carrier's
classification, are the existing evidence.

The live `_ffi.py#_copy_string_view` / `_checked_span_address` and
`_validation.py#_utf8_input` task tips are `py-mel-051-common-uci-id-audit`.
The Common layout is covered by the pinned `cabi:ams_mel_foreign_key_v1`
and associated carrier units, with `mock:namespace.rich_mfa_status` and
`mock:namespace.MockHealthStatusChannel` from the composable inventory.
The new record is source-only (`changes: []`): it attests the focused test
units, export, conversion and directly used `decl:` scopes. It does not join
existing source lineages or add a whole-file checkpoint for shared code.

## Pinned declaration and facet mapping

The [vendored `UCI_ID.h`](../native/vendor/common-mel/include/mel/library/UCI_ID.h)
matches the Common MEL commit `f6908437d8fd2f7fb69896f9eb9cfd272d10c439`,
tree `f1f146d79f03a2ca0a59412aaf3d2c6d7dfba40f`, blob
`df08fafc7d3f8c8152ea6bb22d8473bee1e8523f` (SHA-256
`680fac8ebb27b6e57b05db5cd197919d043802ae89c31fbddee569ee5590d3af`).
The frozen Git objects were reconstructed and the selected blob compared
byte-for-byte with the vendor copy. The declaration has two private, owned
`std::string` members, `key` and `systemName`. It defines a key into another
system but specifies no encoding, normalization, or NUL restriction.

| Required catalog facet | Pinned member | Python value mapping |
| --- | --- | --- |
| `cfef2a001584aff19ab5` | `ForeignKey(std::string k, std::string sn)` | `ForeignKey(key, system_name)` supplies independently specified fields; only supported text can be carried over the ABI. |
| `090fd54e21c554c873ab` | `getKey() const` | `.key`, an owned `str` on receive, not a borrowed C++ reference. |
| `bf3bedb53a311775f569` | `setKey(const std::string&)` | `dataclasses.replace(value, key=...)` replaces only `key` in a new value. |
| `7c5f07004cfad06dc8a8` | `getSystemName() const` | `.system_name`, independently copied and decoded. |
| `4bb4b5d874ee8d8a5540` | `setSystemName(const std::string&)` | `dataclasses.replace(value, system_name=...)` replaces only `system_name` in a new value. |

All five facets preserve field semantics within the supported text domain;
none establishes unrestricted byte-domain fidelity. In-place setters and
their reference/alias effects are not part of the immutable receive value.
The frozen catalog omits the defaulted special members from these five
facets. Independently, default C++ construction yields two empty strings;
Python expresses that value as `ForeignKey("", "")`, not `ForeignKey()`.
C++ copy and move construction/assignment are defaulted. Python shallow and
deep copies retain both fields; rebinding can transfer a value reference
without modeling C++ moved-from state. The C++ destructor releases the
strings; Python values hold no native handle or borrowed storage and require
no explicit Close.

## String domain and boundary behavior

`copy_mfa_status` copies both getters into event-owned strings and validates
both with the native `valid_utf8` helper. Embedded NUL and malformed UTF-8
reject the callback payload rather than truncating, replacing or dropping a
field. `ams_mel_foreign_key_v1` carries two `ams_mel_string_view_v1` values
with independent byte lengths, excluding any terminator. Python's `_component`
uses `_copy_string_view` via `_text` before `HealthMetadataStream.receive`
closes the event. A zero-length span needs no read. If an invalid C view is
injected at the Python boundary, NUL raises `PROTOCOL_INCONSISTENCY` and
invalid UTF-8 raises `INVALID_UTF8`; no partial object is returned. The
existing compiled mock does not exercise malformed `ForeignKey` bytes. Its
malformed Health sample puts invalid bytes in a different MFA text field.

The production receive path produces ordinary Unicode scalar text, preserving
empty and unequal fields, whitespace, case, composed and combining sequences,
and supplementary-plane code points. It does not normalize. `_utf8_input`
already rejects non-`str`, embedded NUL and lone surrogates with
`INVALID_ARGUMENT` where that input helper is used. It is not called by the
bare `ForeignKey` constructor or by `dataclasses.replace`: Python type
annotations are not runtime validation. A caller can create an out-of-profile
object locally (including with `bytes` or a surrogate), but there is no
outbound `ForeignKey` operation on this receive path. This does not establish
transport support or a supported-domain bug in the conversion. The audit
makes no runtime correction and does not broaden the accepted domain.

The independent C++ probe preserved `61 00 62` and `ff` through construction,
both setter/getter paths, copy and move, and verified the empty default. The
Python probe rejected those inputs separately in each field at the receive
conversion boundary. This is the same restricted-payload distinction used
for the label in the adjacent
[UCI_ID audit](py-mel-051-common-uci-id-audit.md); a passing mock profile does
not remove the restriction.

## Qualification and coverage disposition

The strict data reconstruction (`python3 -W error scripts/check_mel_api_coverage.py`)
and `MEL_BASE=origin/main make check-mel-api-coverage-delta` passed on unchanged
refreshed main before repository edits. There were zero events and zero
regressions, denominator, exclusion, qualification or limitation changes.
No superseded repair branch or exact-base exception was added or reopened.

| Check | Result |
| --- | --- |
| `c++ -std=c++20 -Werror -Wall -Wextra -pedantic` on the standalone probe against the pinned Common include directory, then run the executable | Exit 0. Default construction, independent setters, copy and move, and NUL/non-UTF-8 byte counterexamples. |
| `python3 -W error -m unittest -v test_common_foreign_key` | 5/5. Public construction, copies and replacement; independent supported and unsupported payloads in the actual Health converter; shared validation. For injected spans, storage is overwritten and released before verifying the owned result. |
| `python3 -W error -m unittest -v test_ir_health_metadata test_abi_common` | 37/37. Includes real Python receive calls against the unchanged compiled mock and the compiled Common C11 ABI layout check. |
| Direct constructor/replacement inspection with the same facade | Exit 0. Out-of-profile objects can be constructed locally without validation; not an outbound ABI test. |
| Strict reconstruction and `MEL_BASE=origin/main make check-mel-api-coverage-delta` on the evidence-only candidate | Both exit 0. Ledger SHA-256 `50199af58d9037c30c8ade55ced3f70be447e828e7bed9edd3d406535faccbbf`, identical to main; one source-only record and no decision events. |
| Legacy IR and MEL coverage controls | 103/103 IR controls passed. 114/116 MEL controls passed in the initial run, which overlapped the final-newline edit to the new test. The two failures rejected the stale test-scope hash. After correcting that hash, both controls and the batched-regression control passed together (3/3). The combined initial run did not pass. |
| Policy and documentation tests | All remaining `make test-policy` constituent groups passed individually: source integrity tests, POL-002 source/epoch tests, history and Bootstrap policy tests, and `make test-docs-ci`. |
| Documentation source integrity, final newlines and Git whitespace | Exit 0. The first newline check found missing terminators on the three new files; the corrected files passed. |

The Python commands used a private copy of the complete #367 test build's
facade and all four mock/missing-symbol DSOs. The original repository build
(`make check`, including `make test-native`) and its isolated full Python run
had exit 0; the native build inputs here match `e0c233260c409178b34b01b067c581e0a0d4927d`
exactly (`native` tree `bb51cbfae49938bafc51352b21c9487d16b34549`). The local
ledger at `/tmp/py-mel-052/evidence/qualification.log` records commands, exits
and DSO digests. This task did not repeat a complete native, Ada, Rust or
Python runtime campaign. No real provider, Squall, or hardware was used.

The actual decision delta is zero: Python Common stays **5/66 complete**
and **6/66 mock-qualified**. An in-memory delta preview confirmed that a
maintainer-approved `partial / mock_profile` would lower the complete numerator
to **4/66**, keep qualification and the denominator unchanged, and report
one regression and one limitation change. It would not change the Health
operation's status. No other representation is proposed for a change. The
proposed limit is: “Owned, receive-only NUL-free UTF-8 for both fields; other
upstream `std::string` bytes cannot be carried.” The proposed successor would
name the frozen `baseline` decision as predecessor. The audit is held for
manual disposition; no branch was pushed and no PR was opened.
`UCI_ID` and `StackFrameHeader` remain partial. Native CMake and production
code, mock code, public C ABI, Python runtime code, Ada (including private
imports), Rust, vendor/dependency pins, and hosted gates are unchanged.
