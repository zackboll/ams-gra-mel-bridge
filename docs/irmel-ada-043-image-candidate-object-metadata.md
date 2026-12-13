# IRMEL-ADA-043 — Image CandidateObjectMessage reception

## Scope and provenance

The independently registered Image callback is inbound metadata only. There is
no send, RequestFor, command response, processing algorithm, or conversion to a
Track. Only synthetic mock-provider qualification is claimed. Image
CandidateObjectPreProcMessage and LOS3D remain unbound.

* Base `origin/main` after merged PR #308:
  `406f7db7c85e7b25cf27b66242199346c355c3cd`, tree
  `a6bff7fad6e3ce1b2705887363c23eef9205d30a`. No competing Image binding was
  found in main, remote feature heads or open PRs at preparation.
* Qualified implementation and inventory `9cf086b7fb0011a01a9692bc86126e880257a141`,
  tree `ac60a5e4d33aacd3c9388fc154720e1f36295ae3`. `git merge-tree --write-tree`
  against that main returned the identical tree. This report follows the code;
  the PR records the final head and integration identities separately.
* IR pin `8d9224519f12b44e0b28815755c56a32a28d24a0`, tree
  `bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`. Common pin
  `f6908437d8fd2f7fb69896f9eb9cfd272d10c439`, tree
  `f1f146d79f03a2ca0a59412aaf3d2c6d7dfba40f`. Vendor tree
  `47a16b10c1382f84814d63549f1d082c852d1c79` unchanged; `sha256sum -c`
  on the vendor manifest verified all 825 files.

`ImageChannel.h:107–113` declares `registerMetadataCallback(std::function<void(Channel&, const CandidateObjectMessage* const)>)`
as **@RequiredIfDetectCandidateObjects**. This is distinct from the message
class's @RequiredIfBuiltInTracker and the candidate/header @RequiredIfTrack.
`ChannelCapability.h:192,266–268` specifies the metadata set and expects
NotSupported for unlisted registrations. Both Image attachment modes cache
membership of `ChannelMetadataCapabilityType::CandidateObjectMessage` (11)
from the existing channel capability query. No Control inference, extra query,
speculative registration or PreProc capability substitution occurs.

## Public use and representation

The [compiled Ada example](../ada/tests/src/ams_mel_ir_image_candidate_example.adb)
opens a control-only Image, receives before Start and inspects its copy after
closing every provider owner. For an attached or running Image `Stream`:

```ada
declare
   package M renames AMS.MEL.IR.Image.Metadata;
   package T renames AMS.MEL.IR.Track.Metadata;
   use type AMS.MEL.IR.Counter;
   Receiver : M.Candidate_Object_Stream := M.Open_Candidate_Objects (Stream, 4);
   Value : constant M.Candidate_Object_Message := M.Receive_Candidate_Objects (Receiver, 1000);
   Counts : constant M.Metadata_Counters := M.Candidate_Object_Counters (Receiver);
begin
   M.Close (Receiver);
   if Counts.Events_Received = 0
     or else T.Candidate_Object_Count (Value) /= Natural (T.Header (Value).Number_Of_COs)
   then
      raise Program_Error;
   end if;
end;
```

No frame delivery, application Buffer, acquisition Start or Track owner is
required. The four-kind Image stream is unchanged. `Candidate_Object_Stream`
contains a limited controlled queue with non-raising finalization. Serialize
operations on a public owner, including Close. Zero timeout polls; empty active
queues raise `Timeout_Error`, drained stopped queues `Stream_Stopped`, and
closed/failed owners `Provider_Error`. Counters saturate; received includes
late callback entries and is not necessarily the sum of the other counts.

The minimal sharing boundary is the existing Track metadata queue, **not**
the Track channel. `Track.Metadata.Open_Image_Candidates` constructs a
candidate-only queue. Image uses `Receive_Event`, checks the discriminant and
returns the original owned `Candidate_Object_Message` subtype. This preserves
the identity of all public types, enum literals, overloads and private Ada
vectors, including those also used by PreProc. Moving the type family would
change primitive visibility or require forwarding existing declarations.
The native registration lives beside the existing callback builder in
`ir_track.cpp`; there is one getter conversion and one Ada copy-out path.

* `Header`: uint16 count, stack index and opaque validity bits, binary32 CFAR
  and signed UTC-named nanoseconds. `Hot_Region_Count/At`: the independent
  ordered vector, type 0–3 including Invalid, and all five uint16 geometry
  values. No upstream maximum is invented; native vector and signed Ada index
  representability are checked. Empty spans are NULL/0.
* `Inertial_State`: signed nanoseconds, both XYZW quaternions, XYZ position
  and velocity, and both uint32 uncertainties. `Candidate_Object_Count/At`:
  exactly the declared prefix of 900 slots. Each record preserves signed
  nanoseconds, uint32 category and sensor index, RowCol, intensity, XYZ
  sensor-relative direction, SIR and SNR. Binary64 fields stay binary64.
  No coordinate transformation, normalization, inferred epoch, sorting,
  deduplication or validation of physical meaning. Ada indexing is one-based.
* Null input, count above 900 or an unknown hot-region category rejects the
  entire event. As with Track, the provider must supply valid C++ objects:
  the non-fixed upstream HotRegion enum cannot portably encode an out-of-range
  value. Existing Track malformed-enum fixtures exercise the shared rejection
  path in ordinary tests; the Image sanitizer fixture uses null and 901 rather
  than constructing an invalid C++ enum. Arbitrarily large vectors, non-finite
  numeric payloads and hostile invalid pointers were not qualified here.

## Lifetime and ABI

The one-shot claim stores an independent queue token and increments Image's
existing deferred-cleanup count under the lifecycle lock. Registration runs
unlocked, including synchronous delivery. The provider channel reference is
released before `finish_image_request`; no future or worker is created. On
refusal or throw, no consumer is published and the captured state fails closed
even if retained. Receiver Close deactivates consumption, not registration.
There is no provider unregister. Successful standalone Disable and restart
preserve the queue. Buffer obligations refuse terminal Stop/Close **before**
candidate admission changes. Leases and other outstanding claims still defer
physical cleanup.

The callback reads borrowed data only during an admitted copy. Both vectors
are built before spans are bound and the complete event is enqueued. The FIFO
drops incoming messages when full; allocation exceptions fail the queue without
publishing partial data. Published events drain first. Terminal Stop/Close
closes admission and wakes waiters; an unfinished copy cannot publish after
that point. Physical cleanup waits unlocked for admitted payload reads before
disable/detach, then drains bridge callback entries after channel destruction.
This does not prove quiescence of arbitrary provider code. Failed detach retains
the graph and fails the receiver. Neither a snapshot nor a receiver holds the
provider library open. The production shutdown fence remains explicit.

**One additive C11 export:** `ams_mel_ir_image_candidate_open@@AMS_MEL_0.1`.
Supply the Image stream, positive capacity, address of a NULL
`ams_mel_ir_track_metadata *`, optional registration result and standard
diagnostic arguments. Missing advertisement yields `INITIALIZATION_FAILED`
without a call. Duplicate attempts yield `INVALID_ARGUMENT`. An advertised
non-Success (including NotSupported) yields `PROVIDER_FAILED` with the exact
numeric Return in both diagnostic and optional output, including unknown codes.
A throw yields `PROVIDER_EXCEPTION`; no return leaves the result untouched.
Only success transfers ownership. Use the existing `ams_mel_ir_track_metadata_`
operations `receive`, `get_counters`, `close`, `event_view_v2` or `event_view_v3`
and `event_close`. Only kind 3 is produced. Views borrow immutable event-owned
data until event close, including after provider unload. No new payload, handle
layout, counter, enum, symbol version node or safe Python/Rust API. Private
ctypes and Rust sys export inventories mirror the new symbol.

Release production comparison: 363 → 364 defined exports, SONAME
`libams_mel_c.so.0`, no RPATH/RUNPATH. `readelf --dyn-syms --wide` defined
`ams_mel_*` type/binding/visibility/versioned-name rows sorted with `LC_ALL=C`
hash to `7913ea393b249c3d381b38c322292676a54abe41be3ee2082053c06687d295e2`
before and `caa74c9870264162c6b5ad4b391697c978d3efe2eb18a070652d47ad495818f8`
after. `comm -3` and `nm -D --defined-only` confirm only the addition. Removing
the new declaration and comment leaves a byte-identical public header.

## Coverage and qualification

The reviewed bindings, implementation hashes, checker anchor, mutable inventory,
generated report and regression controls change only the status of this Image
overload. Unique safe Ada **70 → 71**, partial 7, missing **7 → 6**, native-only
0, provider-only 64, consumer total 84. Metadata registrations 33 → 34 of 38.
No type, inherited operation or Track status changes. Baseline inventory file
SHA-256 `88618e2d83f27dcd4443323acfc7f90535f64cd36afa1c3cb335f730086a59a3`;
candidate `f07bcc9f4c1d0420d9a28a06b580a5285d68ea6ae5febb6b36e34b7de5420163`.

* `cmake -S native -B <tree> -DAMS_MEL_BUILD_TESTS=ON -DCMAKE_BUILD_TYPE=<config>`,
  `cmake --build <tree>` and `ctest --test-dir <tree> --output-on-failure`:
  GCC 14.2 and Clang 19.1.7, Debug and Release, 1,343/1,343 each, including
  Track. `make test-native`, `make test-ada`, `make test-rust` (1,053 passed,
  17 ignored), `make test-python` (1,195), `make test-policy` (339) and
  `make check-ir-api-coverage` (98) passed. `make format-ada`,
  `make check-ada-format`, `make check-ada-docs-changed` (7 public declarations,
  no invalid annotations), `cargo fmt --all -- --check` and
  `cargo clippy --workspace --all-targets -- -D warnings` passed with the Rust
  workspace manifest. Strict `-std=c11` / `-std=c++20` syntax checks with
  `-Wall -Wextra -Werror -pedantic-errors` passed for both compilers on the public
  header and changed translation units.
* `make check`, `alr -n -C ada build` and `alr -n -C ada/tests run` passed.
  `make check` also exercised native tree isolation and Debug production
  shutdown (13/13). The external native import project emits its existing
  informational GPR warning about having no C sources.
* `-DAMS_MEL_BUILD_TESTS=OFF -DAMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON` Release
  with separate IR and RF mocks, `ctest --repeat until-fail:10 --output-on-failure`:
  13/13 × 10. The ordinary Buffer case now also receives a candidate and checks
  its snapshot after cleanup. The public Ada example passed 30/30 runs against
  the production Release facade and separate Release mock.
* Focused Clang `-O1 -g1 -fno-omit-frame-pointer -fno-sanitize-recover=all`,
  `-fsanitize=address` and separately `-fsanitize=address,undefined` for C/C++;
  `--driver-mode=g++` at executable link. For each build,
  `ASAN_OPTIONS=detect_leaks=0:halt_on_error=1` and separately `detect_leaks=1:halt_on_error=1`,
  `UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1`,
  `ctest -R '^ir_image_candidate_contract$' --output-on-failure --repeat until-fail:10`:
  **40/40**, no sanitizer findings. This covers reentrant registration Close,
  synchronous refusal/throw and retained callbacks, mutation and unload,
  all existing Image metadata owners, mid-copy allocation failure, a barrier
  between collections racing receiver Close and terminal teardown, and live
  leases with refused terminal Close. No broader sanitizer campaign was run.
* During development a redundant Ada context clause and a missing C final
  newline failed warnings-as-errors; both were fixed. An audit run overlapping
  the reviewed mock hash refresh rejected the changed anchor; the stable rerun
  passed. The first Python run aborted in the existing C2 test
  `test_metadata_close_leaves_c2_requests_and_weak_services_operational`.
  It passed 10/10 in isolation and the full `PYTHONFAULTHANDLER=1 make test-python`
  rerun passed. Cause not established; no C2 behavior or test was changed.
  A separate full Python run against the final GCC Release test facade also
  passed 1,195/1,195, and the Rust workspace passed again against that build.
