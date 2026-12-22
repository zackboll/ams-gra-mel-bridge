# PY-MEL-052 — Python Common `ForeignKey` representation audit

**Audit outcome: `COMPLETENESS_UNSUPPORTED`.** The existing value preserves
both fields exactly within the Health receive path's NUL-free UTF-8 profile.
The pinned `std::string` declaration has a wider domain for **both** fields.
PY-MEL-052-R2 accepts `partial / mock_profile` for this Python representation
only. This corrects an overstatement in the coverage evidence; no runtime
behavior, public API, native ABI, or coverage validator changes.

## Source identities and existing evidence

| Source | Commit | Tree |
| --- | --- | --- |
| Resumed branch and previous main (#365) | `9b078ec6204786c38ef1fff1444beffc30eec4ae` | `6fd684fde932db83b8021e93b0bc3ccf2cdd4f06` |
| Composable evidence integration (#369) | `8b3074b589ba172794638ef3a449c6fd16b57579` | `31641fc5f40e96a79b2e559115f3e02329c605b0` |
| Main incorporated for R1 (#367) | `22126177e2bf171f08bd7838a99f3a94d87a618a` | `5cfc960cc8d911e0bf1e63bc6902c3734e3f67df` |
| Evidence-only R1 audit | `3a21c748cd81e2083e1ab3098c001250d017e69c` | `afd420d9f4dde1f975539b8bbfd7bda4a435430a` |
| First R2 exact-main qualification base (#370) | `38d08342a297a0feadd69572a30714aa9e707947` | `3c8ba6c1a8f454fb69adebdc4dde38a8d719f87f` |
| Refreshed R2 exact-main delivery base (#371) | `9149fe6f77a91e7e3c8f2839138a23f8b42c1187` | `7578606e4b511b7a67e0dcfd60df13353cca79ee` |

On the R2 base, `common:type:ams::iface::mel::ForeignKey` resolves to the
frozen Python `complete / mock_profile` decision. The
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
R1 was source-only (`changes: []`). R2 preserves those checkpoints and adds
the class context and the carrier's field and ownership regression scopes.
The decision names `baseline` as its predecessor and retains all five
facets, each partial for the upstream string domain. The compiled Health
test remains the carrier-linked evidence; the focused tests independently
exercise construction, replacement and both fields at the conversion boundary.
No shared source or historical evidence was rewritten.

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
| Outstanding R1 replays, inspected in R2 | Clean #367 `make check-mel-api-coverage`: exit 0 (103 IR and 116 MEL controls). Committed R1 `MEL_BASE=origin/main make check-mel-api-coverage-delta` against #367: exit 0, zero events. |
| Policy and documentation tests | All remaining `make test-policy` constituent groups passed individually: source integrity tests, POL-002 source/epoch tests, history and Bootstrap policy tests, and `make test-docs-ci`. |
| Documentation source integrity, final newlines and Git whitespace | Exit 0. The first newline check found missing terminators on the three new files; the corrected files passed. |

In R1, the intermediate strict and delta commands also exited 1 and 2,
respectively, on the stale focused-test checkpoint. Strict reconstruction
and the committed audit delta passed after the checkpoint was corrected.

The Python commands used a private copy of the complete #367 test build's
facade and all four mock/missing-symbol DSOs. The original repository build
(`make check`, including `make test-native`) and its isolated full Python run
had exit 0; the native build inputs here match `e0c233260c409178b34b01b067c581e0a0d4927d`
exactly (`native` tree `bb51cbfae49938bafc51352b21c9487d16b34549`). The local
ledger at `/tmp/py-mel-052/evidence/qualification.log` records commands, exits
and DSO digests. This task did not repeat a complete native, Ada, Rust or
Python runtime campaign. No real provider, Squall, or hardware was used.

R2 applies the accepted `complete / mock_profile` → `partial / mock_profile`
correction to Python Common `ForeignKey` only. Python Common representations
go from **5/66 to 4/66 complete** and stay **6/66 mock-qualified**. The delta
counts the corrected cell as one coverage regression and one limitation
change; no implemented functionality was removed or changed. `UCI_ID` and
`StackFrameHeader` stay partial, and the Health `MFA_Status` carrier stays
`complete / mock_profile`.

### R2 qualification and delivery blocker

| Scope and command | Result |
| --- | --- |
| R2 against #370: `python3 -W error scripts/check_mel_api_coverage.py` and `MEL_BASE=origin/main make check-mel-api-coverage-delta` | Both exit 0. An independent full-ledger comparison found only `ForeignKey`'s Python status and limit changed. The pooled representation count moved from 236/960 to 235/960; no denominator, exclusion, qualification, or promotion changes. Ledger SHA-256: `3fb087596a27a7f04defa4467cf108ad09994d850bce16d14cc84bd2298092c8` → `94ead6ab4b42daf9cc2d8274276902d3929fd29a3c0590790b6453bac6db8005`. |
| Clean #371 and #371 with the R2 candidate: strict reconstruction and the official delta | Strict exit 1; delta `make` exit 2 (validator exit 1) on both trees. The error below occurs before the ForeignKey delta is evaluated. |
| #371 candidate: `python3 -W error -m unittest -v test_common_foreign_key test_ir_health_metadata test_abi_common` | Exit 0, 42/42 against the existing #371 Debug fixture from `4b6b14c1f4cd96d9c102811af02cc2227ac0853c`, with identical native source tree `b9af3c7f4b00daf9780fb0ec864f97267c60127d`. The pinned C++ header did not change; its passing R1 probe remains applicable. |
| `make test-policy` on the #370 candidate and `make check-mel-api-coverage` on the #371 candidate | All 103 IR controls passed in each run. Both longer runs were stopped once the exact-main blocker was reproduced. Neither is claimed as a passing full R2 gate. |

```text
contradictory evidence for ('native/tests/mock_provider.cpp', 'mock:namespace.MockTrackChannel'): ['irmel-ada-056f', 'rust-ir-051']
```

#370 adds Rust IR candidate metadata; #371 adds Track detach outcomes and
touches shared native and binding inputs. The two merged task records supply
different checkpoints for the same mock class without a common successor.
The validator correctly rejects the unresolved lineage on clean main. A
separate, reviewed evidence reconciliation must name both predecessors and
retain their affected IDs; PY-MEL-052 does not attempt it, alter history, or
bypass the check. No push, PR, or hosted run was initiated for this task.

Relative to #371, the candidate contains only this note, the task record,
and the unchanged R1 focused Python tests. Native, Ada, Rust, Python runtime,
public API and ABI, dependency inputs, and hosted checks match incorporated
main. No full language rebuild or sanitizer campaign was repeated.

### R4 qualification on repaired main

| Source | Commit | Tree |
| --- | --- | --- |
| Qualified clean main and R4 integration base ([#372](https://github.com/zackboll/ams-gra-mel-bridge/pull/372)) | `81a066f3dbc12fc8461e3b5d428432318befc845` | `ff32404fec4ae10aa8e559c547172ad9089a4119` |
| Qualified integration before this prose-only update | `923ec91f7afe7ac96964e8a398a63bd172b4b272` | `d952e73a6c852b3418fbefc0badf780be517fe37` |

The merged `irmel-ada-056g` evidence joins `irmel-ada-056f` and `rust-ir-051`
for `native/tests/mock_provider.cpp#mock:namespace.MockTrackChannel`. The
live `mel-coverage-004-rust-enum-spans` tip from #372 preserves their 12-ID
union and matches scoped digest
`d7d67aa2e54a1f1eabeb207789835edfddf7f5e05111a380c120fd372a14d748`.
The merged history-aware validator can now replay the previously blocked
#371 base. This task adds no reconciliation or validator change. The Ada
detach changes and the four Rust representation improvements remain intact.

| Check | Result |
| --- | --- |
| Clean #372: `python3 -W error scripts/check_mel_api_coverage.py` and `MEL_BASE=origin/main make check-mel-api-coverage-delta` | Both exit 0; zero decision changes. The official replay with `MEL_BASE=9149fe6f77a91e7e3c8f2839138a23f8b42c1187` also exits 0 and reports only the intervening Ada/native limitations and Rust decisions. |
| R4 integration: strict reconstruction and `MEL_BASE=origin/main make check-mel-api-coverage-delta` | Both exit 0. One Python `ForeignKey` representation changes status and limitation, with qualification unchanged. An independent full-ledger comparison confirmed no other change, including exclusions, denominators, `UCI_ID`, `StackFrameHeader`, and the Health `MFA_Status` carrier. |
| `python3 -W error -m unittest -v test_common_foreign_key test_ir_health_metadata test_abi_common test_abi_ir` | Exit 0, **86/86** (5 focused, 37 Health/Common ABI, and 44 IR ABI). Built only the CMake Debug facade and four mock/missing-symbol DSOs from #372 (native tree `fcb9cd046d0ac8f5c83ffc7fc3e411a40ac98c65`) for the shared native and IR ABI inputs that changed since #371. |
| `make test-policy` | Exit 0, including 103 IR and 127 MEL coverage controls, source-integrity and history checks, Bootstrap policy, and `make test-docs-ci`. |
| `python3 -W error scripts/check_doc_source_integrity.py`, `python3 scripts/check_final_newlines.py`, and `git diff --check origin/main HEAD` | All exit 0 on the qualified integration. |

Python Common representations move from **5/66 to 4/66 complete**, with
**6/66 mock-qualified** unchanged. The pooled representation count moves
from 240/960 to 239/960. Ledger SHA-256 values are
`3642726fce6bd8c7699f2a3240e101c23e01d5ba4cb774861a2b6a2cb17bd71c` (main) and
`939da45b02d1b386703e5b690f4e42536afa2b100fb2be0eb5b8667958073d43` (candidate).
This is an evidence correction for the unsupported unrestricted string
domain, not a runtime regression.

The scoped task record (Git blob `3ebf76e6bd67fbcf6900c799942533082961f4a3`)
and focused tests (Git blob `4d1b794ff076978f1221d20a8cfb4a7fa63661e1`)
are unchanged from R2. The pinned C++ declaration and its R1 probe evidence
remain applicable. Apart from this note, that record, and the focused tests,
the delivered tree matches incorporated main byte for byte. Runtime sources,
public API and ABI, dependency inputs, and vendor pins are unchanged. No
new cross-language or sanitizer campaign was run.
