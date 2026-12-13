# IRMEL-ADA-045 — Image and StackedImage LOS3D metadata

## Scope and baseline

PR #315 merged before this work. Its reviewed head was
`52be66e8ebb2cd608cc971895f6b9b820dbe63d5`, tree
`6e4ffe8c8c9dd4ac3384188ef5e10c5b41905974`. The isolated branch starts at
`origin/main` `97a608811a8b5f367196e785c92376de882e8a86`, tree
`b6390de1d2031d47a028dfc16634c375591efdb6`. Initial implementation
`8312cfea5d913ffbef0b4b14cca5ff68ea65c242` had tree
`42a615a83ef85b0938695cb7dfb98c6c69f73fbb`. During qualification #316
advanced main to `d8878734286b45265e714c5b98f4399f3feb1256`, tree
`a014bb3ab0c6f2f9819c137c04c29a29c35d2e08`. The clean rebase produced
`4b9927b508d029150f86d9593e26d80af1f5ac7f`, tree
`5312990f934ce18733b2e75e2abe3942b703b09d`, identical to the precomputed
integration tree. Native, Ada and Rust source trees are unchanged by #316;
the shared Python ABI test edits are disjoint. The PR records the final
report-inclusive candidate and integration identities.

IR pin `8d9224519f12b44e0b28815755c56a32a28d24a0` declares the overloads in
`ImageChannel.h:105` and `StackedImageChannel.h:30` as **@Optional**, despite
required data declarations. Both take a const reference to the callback and
deliver a pointer to a const `LOS3D_KinematicsType`. The existing attachment
query caches membership of `ChannelMetadataCapabilityType::LOS3DKinematicsType`
in `ChannelCapability::getChannelMetadataCapabilities()`. No extra query,
Control-level inference, listener or implicit registration. Acquisition Image,
control-only Image and ownership-only StackedImage can receive before Enable or
Start. No stack listener, `onImageStack`, `StackFrameHeader` conversion,
processing, tracking, frame conversion or new frame access is provided.

## Public Ada

[Compiled example](../ada/tests/src/ams_mel_ir_los3d_example.adb) and
[public regression program](../ada/tests/src/ams_mel_ir_los3d_tests.adb).
With `Image : AMS.MEL.IR.Image_Stream` of either profile and
`Stack : AMS.MEL.IR.Stacked_Image.Stacked_Channel`:

```ada
declare
   package L renames AMS.MEL.IR.LOS3D;
   A : L.Receiver := L.Open (Image, 16);
   B : L.Receiver := L.Open (Stack, 16);
   First  : constant L.Message := L.Receive (A, 1000);
   Second : constant L.Message := L.Receive (B, 1000);
   Counts : constant L.Metadata_Counters := L.Counters (B);
begin
   L.Close (A);
   L.Close (B);
end;
```

`Receiver` is the single limited controlled `IR.LOS3D_Receiver`. The typed
Stacked overload delegates to `Stacked_Image.Open_LOS3D` inside the package
that can see its owner. Only private declarations and bodies see C handles.
Serialize public use of each owner, especially Close. Receiver Close is
idempotent, does not close the channel or unregister a callback, and does not
allow another attempt. Finalization is non-raising. Messages have no pointers
and survive receiver, channel, Session and provider destruction.

## Representation and diagnostics

One getter conversion feeds both queues. `Message` contains:

* `Timestamp_NS`: signed 64-bit `getTimestamp().count()` in nanoseconds, no epoch.
* `Slant`: relative slant range, range error, range rate and rate error.
* `Covariance`: Rv_Rv, Rv_Rh, Rh_Rh, Ps_Rv, Ps_Rh, Ps_Ps in getter order.
* `Frame`: Body_Frame (Body is reserved in Ada), MFA or NED, codes 0, 1, 2.
* `Angles` and `Uncertainty`: distinct pair types, first azimuth, second elevation.
* `Point`: latitude, longitude and altitude. `AbsoluteReferencePoint.h:60–65`
  explicitly documents **altitude in radians**. This is ambiguous; the bridge
  neither assumes metres nor performs any conversion.

The 17 doubles remain binary64; no derived entries, clamping, normalization,
unit guesses or physical-validity checks. Nonfinite values are not replaced;
check `'Valid` before checked Ada scalar use. No NaN payload-bit guarantee.

Missing advertisement returns `INITIALIZATION_FAILED` without a provider call.
Preparation failure (`INTERNAL_ERROR`) does not consume the attempt. Duplicate
or ineligible registration returns `INVALID_ARGUMENT`. A provider attempt is
one-shot even on throw (`PROVIDER_EXCEPTION`) or refusal (`PROVIDER_FAILED`).
Only a returned result writes the optional Return output; non-success includes
the numeric `Return=` in the diagnostic, including NotSupported and unknowns.
Ada raises `Provider_Error` with this diagnostic. Only successful registration
and successful claim release publish a receiver. A synchronous callback can
already have queued data, or a reentrant Close can already have stopped it.

The queue preallocates a positive bounded ring, serializes producers and
publishes only whole copies. Null and unknown frame values count as malformed
even when full. Full drops the incoming valid snapshot, not the oldest.
Received counts all entries, including late ones; all three counters saturate.
Copy exceptions fail the receiver without a partial event. Zero polls;
`Timeout_Error` does not cancel. Accepted copies drain before `Stream_Stopped`
or `Provider_Error` on failure. A closed consumer cannot receive.

## Lifetime and synchronization

Both families install the queue and increment the existing request count under
the lifecycle mutex. Registration runs unlocked; the captured state, not the
possibly consumed handle, releases the claim after the local channel reference
is dropped. Refusal or exception leaves inactive callback state retained.
No Ada callback, provider pointer in a snapshot, new worker or loader mechanism.
Standalone Disable and restart preserve the one-shot, queue and counters.

Application Buffer obligations refuse terminal closure before deactivation.
Image keeps its frame-lease and deferred-cleanup guards. Terminal paths close
LOS3D and candidate/PreProc gates before waiting for any payload copy. Stacked
closes its LOS3D and communications admissions at logical Close. Admitted LOS3D
copies finish outside lifecycle locks before destructive calls. After successful
detach and channel destruction, the graph retains the Session through bridge
entry drain. This does not promise provider-wide quiescence after Disable.

Detach refusal does **not** drain callback entries: failure is published before
releasing cleanup ownership. Accepted data survives, late entries cannot read
payloads, and retained ownership blocks shutdown. Explicit retry preserves the
existing family result: Image can consume the handle while still reporting
failure; Stacked can return success. Neither revives a failed receiver.
Deferred failure without a retry owner follows existing retention policy.

## Additive ABI and reviewed coverage

The fixed value fits a single caller-owned C11 `ams_mel_ir_los3d_v1`, not a
Track event. LP64: 152 bytes, alignment 8, signed timestamp at 0, first angle
at 88, uint32 frame at 144. C offsets, private Ada size/alignment and scalar
precision, public field fidelity, Rust sys and private ctypes mirrors are
checked. No event-view or event-destruction API is needed. Exactly five new
`AMS_MEL_0.1` exports (365 → 370): `ams_mel_ir_image_los3d_open`,
`ams_mel_ir_stacked_los3d_open`, `ams_mel_ir_los3d_receive`,
`ams_mel_ir_los3d_get_counters`, `ams_mel_ir_los3d_close`. No public Python
or safe Rust feature. Existing declarations, enums and export-map entries are
unchanged. `nm -D --defined-only`, `readelf -d -V`, and `comm -3` on sorted
`readelf --dyn-syms --wide` defined `ams_mel_*` type/binding/visibility/name
rows of baseline and candidate GCC Release production libraries confirm only
these additions, SONAME `libams_mel_c.so.0`, no RPATH/RUNPATH. Row SHA-256:
`3f6ccff3e4111b4cff4bfc8fb466a99929e754403664e90884becf147718b19f` →
`96d2a72a4c25c18f2d100eb69973ae3609de48bef54be666fd59ceb459986adb`.

Both registrations and only the seven corresponding payload declarations move
from missing to safe Ada. Safe operations 72 → 74; missing 5 → 3; partial 7,
native-only 0, provider-only 64, consumer total 84 and inherited exposures
unchanged. Metadata 35 → 37 of 38; Health LFStatus remains missing.
StackedImage acquisition remains partial. Inventory SHA-256:
`5c0a6f69c554ed9ea69d8da051771b01c493afd00cc8a57a52359d8ddf400255` →
`c5a88ed87d5c389d625bc22f348da757106d891c6767a0b96c5ee1726ccff9c9`.

## Qualification (Linux x86-64, synthetic separate mocks)

The C barrier distinguishes a counted entry before admission from an admitted
copy. The refusal test requires Close to return while the entry remains parked,
drains the saved snapshot, checks failure and shutdown timeout, releases the
entry, checks no publication, and retries detach. Separate cases observe
successful post-destruction drain and pre-detach copy synchronization. In an
isolated GCC Release negative control replacing `los3d.queue->stop(true)`
with `drain(true)` in both failed-detach paths, `ctest -R
'^ir_los3d_.*_refusal$' -j2 --output-on-failure` failed both bounded deadlines
as intended. Test-only hooks are absent from production. Production regressions
exercise both families' reentrant registration claims and failed detach/retry,
plus acquisition Image with application storage and frame leases. Public
receivers and queued snapshots survive successful shutdown.

* GCC 14.2 and Clang 19.1.7, Debug and Release: `cmake -S native -B <tree>
  -DAMS_MEL_BUILD_TESTS=ON -DCMAKE_BUILD_TYPE=<config>`, `cmake --build <tree>`
  and `ctest --test-dir <tree> --output-on-failure`: **1,360/1,360 each**.
  GCC Debug used the repository test tree. `-R
  '^ir_los3d_(image|stacked)_(refusal|drain|copy)$' --repeat until-fail:20`
  also passed on both Release builds. Production Release with
  `-DAMS_MEL_BUILD_TESTS=OFF -DAMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON` and
  `AMS_MEL_SHUTDOWN_IR_MOCK`/`AMS_MEL_SHUTDOWN_RF_MOCK` from the independent
  GCC Release test tree: **17/17**. No broad shutdown stress campaign.
* Clang C and C++ `-O1 -g1 -fno-omit-frame-pointer -fno-sanitize-recover=all`
  with `-fsanitize=address` or `-fsanitize=address,undefined`, executable link
  `-DCMAKE_EXE_LINKER_FLAGS=--driver-mode=g++`, `--target test_ir_los3d`.
  `ASAN_OPTIONS=detect_leaks=0:halt_on_error=1` and separately
  `detect_leaks=1:halt_on_error=1`, `UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1`,
  `ctest -R '^ir_los3d_' --repeat until-fail:5 --output-on-failure`:
  **200/200** (10 cases × 5 repeats × 2 builds × 2 leak settings), no findings.
  The initial combined build's directory contained a comma, splitting the
  linker version-script path; a fresh comma-free build succeeded.
* `-std=c11` / `-std=c++20 -Wall -Wextra -Werror -pedantic-errors -fsyntax-only`
  on the public header and changed translation units passed with both compilers.
  `sha256sum -c` on the vendored rows of `docs/upstream-files.sha256.md`
  verified 825/825; unchanged vendor tree `47a16b10c1382f84814d63549f1d082c852d1c79`.
* `make format-ada`, `make check-ada-format`, `make check-ada-docs-changed`
  (16 changed declarations, zero invalid annotations), `make test-policy`
  (339 tests before #316, 340 on the integration), `python3 scripts/check_ir_api_coverage.py --write-report`
  and `make check-ir-api-coverage` (102 controls) passed. Both focused public
  Ada programs passed; the example also ran against the Release production
  facade and separate mock. A standalone GPR link attempted during an Alire
  native rebuild lacked `-lams_mel_c`; the serialized rerun passed.
* `make test-native` and `make test-rust test-python` passed on the initial
  implementation (Rust 1,095 passed, 18 ignored; Python 1,226 passed).
  `cargo fmt --manifest-path rust/Cargo.toml --all -- --check` and
  `cargo clippy --manifest-path rust/Cargo.toml --workspace --all-targets --
  -D warnings` passed with the test facade and mock directory configured.
  `alr -n -C ada build` passed. The external native import project emits
  its existing GPR warning that the project itself has no C sources.
* On the exact `5312990f` integration tree, with byte-identical test facade
  and provider copies in the archive, `python3 -W error -m unittest discover
  -s python/tests -v` passed **1,241/1,241**; `python3 -W error -m compileall
  -q python/ams_mel` passed. The Python reference tests passed 22/22 and the
  unchanged IR checker confirmed 74 safe operations. Source comparison found
  no differences in the native, Ada or Rust inputs between the two trees.
* `alr -n -C ada/tests run` passed. The first two `make test-ada` attempts
  stopped in `ams_mel_smoke` with `AMS.MEL.RESOURCE_EXHAUSTED: async request
  limit reached`, after the CalibrationConfiguration and CameraProtection
  markers respectively, before running the separate LOS3D programs. The third
  unchanged invocation passed the complete suite. In a clean detached worktree
  at **unmodified main `d887873`**, after building all Ada test mains, three
  consecutive direct `ams_mel_smoke` runs passed and the fourth reproduced the
  same exception after CameraProtection. Two additional candidate smoke runs
  passed and a third reproduced it. The Session contract does not make Wait or
  request Close a capacity-release fence. The precise timing was not established;
  no calibration test, request limit, worker or admission contract was changed.
  The focused LOS3D public tests and example passed separately.
* `make check` passed on a clean detached checkout of `4b9927b` (tree
  isolation, 17/17 Debug production shutdown cases, 1,360/1,360 native,
  Ada format, 102 coverage controls, full Ada suite and examples, newline
  and Git whitespace checks). Integrated `make test-python` also passed
  1,241/1,241 following its native prerequisite. An extra direct Python run
  against a mutable test tree during relinking produced eight short/invalid
  ELF load errors and one missing RF negative-fixture failure; the isolated
  archive and serialized Make run above both passed without test changes.

No real-provider or hardware qualification, 32-bit layout qualification,
hostile pointer validation or numerical interpretation is claimed. The parked
entry, admitted-copy and synchronous reentry barriers are native-only test
instrumentation; public Ada tests use no native imports or callback hooks.
