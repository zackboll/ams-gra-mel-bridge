# IRMEL-ADA-044 — Image CandidateObjectPreProcMessage reception

This is an optional inbound metadata callback, not a command, a Track
attachment, frame processing or an algorithm. Qualification uses only the
separate synthetic provider. No real-provider or hardware claim is made.

## Baseline and integration

* PR #311 including R1, `3721c6698a88467d3d39407f758280cf93888517`,
  had already merged as `f46614574589a52c06646311f2049851a4de7aaf`.
  Both trees are `bb153c7df6c938bfcc0d9f43c0a6035d69bac609`.
* Started there and fast-forwarded to main after #312,
  `0914d063440e20cbd0c3e92eecf216344d9bf1a1` (tree
  `18d624e51e767b81c93d196d63183b54fc1ea929`). Only Rust and its task
  document changed upstream; native, Ada and inventory inputs are identical.
* Implementation and inventory `d557d33a6736a7d0f7bcc56a256823f3fd97eb44`,
  tree `420c3f156f1d809c89a0aa3d5560f62470c65980`, also returned by
  `git merge-tree --write-tree origin/main HEAD` at that commit. The PR
  records the final head including this report and the integration identity.

## Registration and use

The IR pin `8d9224519f12b44e0b28815755c56a32a28d24a0` marks this
overload **@Optional** (`ImageChannel.h:115–121`), not the neighboring
`@RequiredIfDetectCandidateObjects`. `ChannelCapability.h:266–268` expects
NotSupported if the corresponding metadata capability is absent. Both Image
profiles cache `ChannelMetadataCapabilityType::CandidateObjectPreProcMessage`
separately from `CandidateObjectMessage` during the existing attachment query.
There is no additional query, inference from Control, or speculative call.

Track still attempts the optional registration and tolerates NotSupported
because its shared receiver can deliver other kinds. An independent Image
PreProc receiver would then have **no** source. Only registration Success
publishes it; refusal has no effect on any other receiver.

| Open outcome | C status | Registration output |
|---|---|---|
| Not advertised | `AMS_MEL_INITIALIZATION_FAILED` before entry | unchanged |
| Invalid arguments, duplicate or ineligible attachment | `AMS_MEL_INVALID_ARGUMENT` | unchanged |
| Success and successful claim completion | `AMS_MEL_OK` | 0 |
| NotSupported, Fail, any other non-success including unknown | `AMS_MEL_PROVIDER_FAILED` | exact uint32, also in diagnostic |
| Provider throws | `AMS_MEL_PROVIDER_EXCEPTION` | unchanged |

Only a normal return writes the optional numeric output. Deferred cleanup
failure also prevents publication. Ada raises `Provider_Error` with the
diagnostic on open failure. Serialize operations on each public owner.

For an attached or running acquisition or control-only `Image`:

```ada
declare
   package M renames AMS.MEL.IR.Image.Metadata;
   package T renames AMS.MEL.IR.Track.Metadata;
   Queue : M.Candidate_Object_PreProc_Stream := M.Open_Candidate_Object_PreProcs (Image, 4);
   Value : constant M.Candidate_Object_PreProc_Message :=
     M.Receive_Candidate_Object_PreProcs (Queue, 1000);
   Length : constant Natural := T.Candidate_Object_PreProc_Count (Value);
begin
   M.Close (Queue);
   for Index in 1 .. Length loop
      Ada.Text_IO.Put_Line (T.Candidate_Object_PreProc_At (Value, Index).Sensor_Index'Image);
   end loop;
end;
```

The [compiled example](../ada/tests/src/ams_mel_ir_image_candidate_preproc_example.adb)
uses neither Start nor frames nor application Buffers. A zero timeout polls.
Empty active queues raise `Timeout_Error`; drained terminal queues raise
`Stream_Stopped` or `Provider_Error` on failure. `Candidate_Object_PreProc_Counters`
reads saturating counts, including arrivals that enter after admission closes.
The limited queue component supplies non-raising finalization. Close ends
consumption only, not registration, and does not invalidate returned values.

## Payload and lifetime

The Image subtype is the Track-owned value. The Track queue factory and
`Receive_Event` reuse the v3 event, check the kind and copy into Ada before
event release. The native callback uses the same `copy_candidate_preproc_message`
as Track. Header count, stack index, binary32 CFAR, validity and signed TOV
are preserved. Hot regions keep type, size and all bounds. Both message and
per-entry inertial states retain signed nanoseconds, both XYZW quaternions,
position, velocity and both uncertainty words. Every entry keeps its own
time, category bits, sensor index, subpixel row/column, intensity, direction,
SIR, SNR, nine signed int16 samples in row-major order, clutter, quality,
SIR delta, edge, azimuth/elevation sigma and background normalizer. No
unit conversion, inference, clamping, sorting, normalization or deduplication.

`getCandidateObjectPreProcs()` returns a vector by value. Its **actual**
length, not `numberOfCOs`, determines the span. The 900-slot prefix rule
belongs only to CandidateObjectMessage. Tests preserve a reported 3 with
actual sizes 2, 0 and 901. Both collections check native destination capacity
and signed Ada index representability. Upstream by-value getters can allocate
before those checks. Null input or unknown region type counts as malformed;
a copy exception fails the queue. No partial event is published. Empty spans
are NULL/0. Owned events and Ada copies outlive provider unload.

Each slot retains its own one-shot under the Image lock, even after provider
refusal or throw. Registration holds a counted claim, runs unlocked and can
deliver synchronously or reenter Close. There is no new worker or loader.
Each independent FIFO drops incoming complete messages on overflow. Standalone
Disable and restart preserve both queues. Application Buffer obligations refuse
terminal cleanup before admission changes; live leases defer physical release.
Terminal Stop/Close closes both gates before waiting for either admitted copy.
Unfinished copies cannot publish after closure. Accepted messages drain first.

After successful detach and channel destruction the bridge waits for entered
callbacks, not arbitrary provider code. **Failed detach fails both queues
without waiting for entry retirement**, before cleanup ownership is released
to retry. The retained graph prevents false shutdown success; retry can release
the graph but does not erase receiver failure. The deterministic C cases park
each kind in turn with both queues registered, including Stop and Close refusal,
drain after destruction, and copy barriers with and without receiver Close.
Public Ada tests also drain both queues across detach failure and retry.

## Coverage and ABI

Only this Image registration moves missing → safe Ada. Unique safe operations
71 → 72, partial 7, missing 6 → 5, native-only 0, provider-only 64; consumer
total 84. Metadata is 35/38. No Track, inherited or payload promotion.
Inventory SHA-256 `5c0a6f69c554ed9ea69d8da051771b01c493afd00cc8a57a52359d8ddf400255`.

`ams_mel_ir_image_candidate_preproc_open@@AMS_MEL_0.1` is the sole addition
(364 → 365). Pass an initially NULL `ams_mel_ir_track_metadata *` by address;
reuse `ams_mel_ir_track_metadata_` receive, get_counters, close, event_view_v3
(kind 4) and event_close. Views borrow only until event close. Removing the
new declaration and comment restores the byte-identical public header. No
existing signature, record, enum, version definition or SONAME change. Rust
sys and private Python ctypes mirror only the ABI; no safe feature API there.

## Qualification

* `make format-ada`, `make check-ada-format`, `make check-ada-docs-changed`
  (7 public declarations, no invalid annotations), `make test-native`
  (1,350/1,350), `make test-ada` (including the public tests and example),
  `make test-policy` (339) and `make check-ir-api-coverage` (100/100) passed.
  The external native GPR import still reports its existing no-C-sources
  warning. The example also passed 10/10 with `LD_LIBRARY_PATH` selecting
  the Release production facade and the separate GCC Release IR mock.
  `cargo fmt --manifest-path rust/Cargo.toml --all -- --check` and
  `cargo clippy --manifest-path rust/Cargo.toml --workspace --all-targets -- -D warnings`
  passed after the main fast-forward. `sha256sum -c` verified all 825 vendor
  entries; vendor tree `47a16b10c1382f84814d63549f1d082c852d1c79` unchanged.
* On the integrated Rust baseline `make test-rust` passed (1,079 passed,
  18 ignored); `PYTHONFAULTHANDLER=1 make test-python` passed 1,209/1,209.
  Both also passed their native prerequisites.
* `alr -n -C ada build` and `alr -n -C ada/tests run` passed. `make check`
  exited 0: native tree isolation, Debug production shutdown (13/13),
  native (1,350/1,350), Ada format, coverage (100/100), Ada tests and
  examples, final newlines and Git diff checks.
* GCC 14.2 and Clang 19.1.7, Debug and Release: `cmake -S native -B <tree>
  -DAMS_MEL_BUILD_TESTS=ON -DCMAKE_BUILD_TYPE=<config> -DCMAKE_EXPORT_COMPILE_COMMANDS=ON`,
  `cmake --build <tree>` and `ctest --test-dir <tree> --output-on-failure`:
  **1,350/1,350 each**. Additional `-R '^ir_image_candidate_(preproc-)?(stop|close|drain)$'
  --repeat until-fail:10` passed 60/60 per tree. Strict `-std=c11` and
  `-std=c++20 -Wall -Wextra -Werror -pedantic-errors -fsyntax-only` checks
  passed with both compilers on the public header and changed translation units.
* Clang C/C++ `-O1 -g1 -fno-omit-frame-pointer -fno-sanitize-recover=all`
  with `-fsanitize=address` and separately `-fsanitize=address,undefined`,
  `-DCMAKE_EXE_LINKER_FLAGS=--driver-mode=g++`, `--target test_ir_image_candidate`.
  `ASAN_OPTIONS=detect_leaks=0:halt_on_error=1` and separately `detect_leaks=1:halt_on_error=1`,
  `UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1`, CTest
  `-R '^ir_image_candidate_(contract|(preproc-)?(stop|close|drain))$' --repeat until-fail:5`:
  **140/140**, no findings. Like #311, ordinary tests alone exercise the
  deliberately out-of-range non-fixed C++ region enum. Invalid C++ objects,
  hostile pointers and vectors near memory limits are not qualified.
* Release `-DAMS_MEL_BUILD_TESTS=OFF -DAMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON`
  with `AMS_MEL_SHUTDOWN_IR_MOCK` and `AMS_MEL_SHUTDOWN_RF_MOCK` from the
  separate GCC Release tree: 13/13. No broad shutdown stress rerun.
  `nm -D --defined-only`, `readelf -d -V` and `LC_ALL=C comm -3` on sorted
  `readelf --dyn-syms --wide` defined `ams_mel_*` type/binding/visibility/name
  rows confirmed the sole export, `libams_mel_c.so.0`, no RPATH/RUNPATH.
  SHA-256 from the verified #311 Release binary
  `caa74c9870264162c6b5ad4b391697c978d3efe2eb18a070652d47ad495818f8` →
  `3f6ccff3e4111b4cff4bfc8fb466a99929e754403664e90884becf147718b19f`.
* During development GCC production Release flagged possible truncation in
  nested diagnostic formatting. Direct numeric formatting fixed it. A comma
  in the initial combined sanitizer build directory split the linker version
  script argument; the clean build used a directory without commas.
