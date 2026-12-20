# PY-MEL-051 — Python Common `UCI_ID` representation audit

Starting main: `63ea7b2cfd2a657c27e6b5637e6d44cc5db11a80`,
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

## Qualification history

| Source identity | Commit | Tree |
| --- | --- | --- |
| Original candidate | `0882db84d1751172c59fc7f1fe81577a97700dae` | `d1e5a264469f241b312d07deada1fdb92033d276` |
| R1 main, with #359 | `2e7090dfba095cdcc6eaaf1abb243a08fd875404` | `4618c26bec1c2b531e46888d5ad974c5df856f3b` |
| R1 ordinary merge | `ba8607f03b1e55f45ca34f674ff25463653a154b` | `1c809cc12630322541572a1454a7ec2af7cb232f` |
| R1 reconciled candidate | `16e7b3e63c1754a332a1d38409ccaad9d042de9b` | `5d8209522601c633e5bde50ba7f650142a4ac089` |
| R2/R3 incorporated main, with #351 | `add665b5e85594e5be14a67f195f0eafcb7935a7` | `e6635346da8a9041d5f43704cecea13fab245273` |
| R2/R3 candidate | `ef09a81e66fddfd83eb893e2e8e3b9690ab593f3` | `3c5e7300fb3cd30d36d0c551ea8c6f2422a9a245` |
| Final incorporated main, with #360 and #361 | `111f16f83c82def1054195770ec60afc9e60950b` | `d339671d40339bad1fd7217bbfab057b081ffa45` |
| Final source integration before this note | `d72ff1c35ff99c6aea13cfa19cd74db6817e15a8` | `16bfcc1bfb2c13eec015181ce470a6ede83545c0` |

### Original qualification and R1

- `make check` passed (22 production and 1,522 contract native cases, Ada
  smoke and examples). The focused Python/C11 gate passed 11 cases, the
  pinned C++ declaration probe passed, all 12 mutation controls behaved as
  expected, and the Python API-reference regression passed. The affected
  Python gate passed 91 cases; `make -o test-native test-rust`, byte-compilation,
  policy, deterministic coverage reports and pinned docs build, manifest
  verification and Python runtime reflection also passed.
- The original full Python gate exited 2: 1,508/1,509 passed. The sole failure
  was `StackedIsolatedTests.test_stacked_keepalive_throw`, whose child exited
  `-6` (SIGABRT) with no captured child output. The original strict policy
  checks passed on the candidate, but the history-aware coverage delta failed:
  #357 and #358 had competing live checkpoints for the shared mock on main.
  #359 repaired the merged baseline. R1's normal merge and reconciliation
  retained the repaired main history and removed this task's redundant
  whole-file mock checkpoint. The task still names the 40 live source
  predecessor lists and the `baseline` decision predecessor. Strict main and
  candidate checks and the history-aware delta then passed. An initial
  acceptance check requiring zero `unverified_promotions` was incompatible
  with the authorized `unverified` to `partial` change; no validator or report
  was changed to hide that event.
- R1's full Python gate exited 2: 1,508/1,509 passed. The fixture build omitted
  `missing_symbol_rf_provider`, so the loader returned `LIBRARY_LOAD_FAILED`
  instead of `SYMBOL_NOT_FOUND`. R2 built all four fixture DSOs and checked
  that `libmissing_symbol_rf_provider.so` loaded but lacked `createAdminMEL`.
  The targeted missing-symbol regression passed. No fixture source, loader or
  test assertion was changed by this task.
- `alr -n -C ada build` passed. The first `alr -n -C ada/tests run` exited 1
  before launch because the inherited provider path spelling did not match
  the manifest. Removing the override alone reached the executable but loaded
  the production facade and failed the test-only log check. R1 used the exact
  manifest-relative provider path spelling and explicit test-facade
  `LD_LIBRARY_PATH`; the existing executable passed. R3 rebuilt and ran the
  tests in a separate checkout with the same corrected environment.
- The independent production Release libraries were byte-identical at this
  baseline: 391 versioned exports and SONAME `libams_mel_c.so.0`. Seven focused
  native sanitizer tests and eight dedicated Python UCI_ID sanitizer tests
  passed. The broader Python sanitizer run passed its 24 assertions but exited
  1 with a 741-byte LeakSanitizer finding; four comparison assertions on
  unchanged main also passed and the same 741-byte finding reproduced at exit.
  It remains unresolved. The dedicated passing runs do not clear that result.

### R2 and R3

R2 integrated #351, which changed the shared mock, test inputs and coverage
evidence. The 24 successful R2 gates include baseline and candidate strict
and history-aware coverage checks, policy, native build, fixture inventory,
isolated RF missing-symbol regression, seven native sanitizer cases, frozen
binary verification, and the pinned docs build, standalone manifest verify
and Python runtime reference check. The R2 documentation manifest SHA-256 was
`2881c8d3a9342aea4db62a52611807e905b19c133b562a8eb227c0d71b6080d0`.
The production Release inputs were unchanged at R2. The full Python gate
exited 2: 1,509/1,510 passed, with the sole failure again the Stacked KeepAlive
child's `SIGABRT` (`-6`, no captured stdout or stderr). These two aborts have
the same visible signature; neither traceback establishes a root cause.

R1's isolated trials passed 32/32 on each tree. R3 ran one full-suite
comparison per tree under matched conditions, with the same frozen R2
libraries, `PYTHONFAULTHANDLER=1`, and no changes to tests, assertions or their
timeouts. `make -o test-native test-python TEST_TREE=/tmp/py-mel-051/r2-candidate/native/build-tests`
passed 1,502/1,502 on unchanged `add665b` and 1,510/1,510 on `ef09a81`, including
the Stacked case on both. Neither comparison reproduced the abort. The full
suite launches a fresh child with inherited environment and search path; the
isolated trials do not cover the same test order and process conditions. The
results do not prove a baseline diagnosis or distinguish timing from other
causes. No Stacked implementation correction was made or claimed; a separate
QA investigation should capture the native abort site if the failure recurs.

All nine R3 gates exited 0, ending at `2026-12-19T23:54:45-05:00`. The Alire
invocation was `alr -n -C /tmp/py-mel-051/r3-alire/ada/tests run` with
`AMS_MEL_TEST_PROVIDER_DIR` and `LD_LIBRARY_PATH` set to that checkout's
`ada/tests/../../native/build-tests/test-providers` and
`ada/tests/../../native/build-tests/lib`, respectively. Native input equivalence,
clean-state checks and binary hashing before and after the comparison passed.
Original, R1, R2 and R3 commands, logs and exit codes are preserved under
`/tmp/py-mel-051/logs/` and its `r1`, `r2` and `r3` subdirectories. The R3
passes are separate observations, not replacements for the failed gates.

### Final integration

The refresh merged #360 (Health detach) and #361 (Rust Track metadata)
normally. Those upstream commits changed compiled native and mock inputs,
Ada and Rust sources, Python ABI definitions/tests and coverage evidence.
The candidate's native, Ada and Rust trees exactly match refreshed main.
All 40 source predecessor lists and the one decision predecessor still match;
the active shared mock checkpoint is now owned by `irmel-ada-056c`, succeeding
`native-qa-006`. The Python task record and its implementation/test inputs
are unchanged from R3, and all merged historical records are byte-identical
to main. No additional implementation or coverage changes were made here.

The changed inputs were requalified on the final source integration, with
builds isolated from the R2/R3 binaries. The full Python comparison, pinned
UCI_ID C++ probe and mutation controls were not repeated. The targeted results
are not a claim that a full suite was run on this newer tree.

| Gate | Result |
| --- | --- |
| Strict coverage and history-aware delta on unchanged refreshed main and the integration | Passed. Relative to refreshed main, exactly one `unverified_promotions` event: Python Common `UCI_ID` to `partial / mock_profile`. No regressions, denominator changes, exclusion changes or other decision changes. `StackFrameHeader` stays partial; complete Python representations remain 5/66 Common and 18/320 pooled. |
| `make format-ada`, `make check-ada-format`, and annotation check against `add665b` | Passed; tracked sources unchanged by formatting. |
| `cmake --build native/build-tests --parallel 10`; `ctest --test-dir native/build-tests --output-on-failure --no-tests=error -R '^ir_health_'` | Complete test build and 22/22 focused Health cases passed. |
| `python3 -W error -m unittest -v` on Common/IR ABI, UCI_ID, Common Channel, Health, TrackDataUpdate, Stacked headers and the specific KeepAlive case | 175/175 passed against the rebuilt mock, including the Stacked case. No change to the earlier abort disposition. |
| `cargo test --locked --offline` on the public Track metadata cases, private Track metadata unit tests, and `ams-mel-sys` `abi` and `stacked_abi` tests | Passed: 4 public, 3 private and 53 ABI tests. |
| Clang 19 ASan/UBSan, leak detection enabled, focused native CTest | 10/10 passed (prior seven cases plus three Health detach cases). No new broad LeakSanitizer claim. |
| GCC Release production facade, `readelf` and versioned `nm` inventory against `exports.map` | Passed, same SONAME `libams_mel_c.so.0`; 392 versioned exports because #360 added `ams_mel_ir_health_close_with_result_v1`. PY-MEL-051 itself adds or changes no C ABI. |
| `alr -n -C /tmp/py-mel-051/finalize-integration/ada/tests run` | Exit 0 with the corrected manifest-relative provider path and test-facade `LD_LIBRARY_PATH` in the integration checkout. |
| Pinned `docs_ci.py build` and standalone `verify --manifest-sha`, followed by the separate Python runtime reference check | All exited 0 on the pre-note integration. Manifest SHA-256 `b26733d9d5ef47908201d7404e1775a9bac6ccfa82ee713b909ec8e22d8538d3`. GNATdoc reported 5,790/5,802 documented entities with 127 informational warnings. Runtime reflection used the rebuilt Release facade. The hosted documentation workflow binds its own manifest to the delivered commit. |

Exact targeted commands, logs and exits for the refresh are under
`/tmp/py-mel-051/logs/finalize/`. The delivery commit changes only this note.

Qualification is local and mock-provider only. Nothing here qualifies arbitrary
label bytes, a real provider or hardware, repairs the unresolved Stacked abort
or leak, or promotes a dependent representation. The existing scoped evidence
and the limits of the mock profile require independent manual technical review.
