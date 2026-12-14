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

## IRMEL-ADA-045-R1 — documentation qualification

### Reproduction and diagnosis

[Documentation run 49180112231, job 151290717404](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/49180112231/job/151290717404)
checked out PR #319 head `f5be8b8a426d0bf0984dd9378dfa68b1ed4e9ca4`
(tree `1e3e56ab143737d36d5e5b8fb1937357f25e815f`). The build step reported
only `Documentation pipeline failed (ValueError); reproduce locally.` Local
reproduction without Actions exposed the exception:

```text
ValueError: independent type audit: private ordinary subtype target
```

Use a clean checkout of the revision being tested, with fresh output, outside
Actions. The workflow's installer pins Alire 2.1.1, GNAT Native 16.1.0,
GPRbuild package 26.0.1, GNATdoc 26.0.0 (20260415), the hash-verified
`ada-gnatdoc-enhancer` 0.1.8 wheel and Rust/Cargo/rustdoc 1.98.1. Local
Python was 3.13.5. For comparisons the same isolated installation was copied
to separate worktrees with their own settings and output directories.

```sh
sh docs/tools/install_docs_toolchain.sh
export PATH="$PWD/.doc-tools/bin:$PATH"
export ALIRE_SETTINGS_DIR="$PWD/.doc-tools/settings"
export GNATDOC_PREFIX="$PWD/.doc-tools/gnatdoc-26.0.0"
python3 scripts/check_doc_source_integrity.py
make test-docs-ci
alr -n -s "$ALIRE_SETTINGS_DIR" -C docs/toolchain exec -- sh -c \
  'cd ../..; .doc-tools/enhancer/bin/python docs/tools/docs_ci.py build --gnatdoc-prefix "$GNATDOC_PREFIX"'
```

GNATdoc, native coverage reconciliation and enhancement completed. The failure
was in `docs_ci.build` → `_verify` → `source_epoch.verify_presentation` →
`local_type_audit.restore_page` → `Authority.occurrence` (old line 268),
before writing `current-summary.json`. The source at
`ada/src/ams-mel-ir-los3d.ads:75`, `subtype Receiver is LOS3D_Receiver;`,
links to `type LOS3D_Receiver is limited private;` at `ams-mel-ir.ads:330`.
The enhancer selected the **public partial view**, native anchor
`3b8f880c96f6170c4078c73ca7e22f5d1c929b41f00abca5d5aa61da642edae7`,
not its private completion. The independent consumer audit rejected any
subtype base declaration containing the token `private`. Both `Open`
overloads had distinct native sections and all 54 LOS3D elements were
documented. No authored annotation, navigation or dependency fix was needed.

### Correction and controls

The auditor now proves an unqualified, unconstrained subtype's direct parent
target when the exact declaration is `type T is limited private;`. Both
declarations must occur in their flat public scopes and agree with their
native tokens. The usual visibility, whole-mark, identity, page, anchor and
byte restoration checks still apply. The source-derived required set grew
from 30 to 31 occurrences on this PR: removing this link also fails. There
is no package allowlist, generated output change, pin change or deployment
permission change.

Before the fix, `python3 -W error -m unittest discover -s docs/tests -p
test_static_subtype_audit.py -k test_receiver_links -v` reproduced the same
exception. All 13 tests in that module now pass, including missing links,
wrong destinations, changed native text, private-part declarations and
other private views. Additional legacy link suites (`test_*request_links.py`
and `test_calibration_status_links.py`) passed 10 + 5 with the pinned
interpreter. Direct checkout setup lacked ephemeral native/authored manifests;
the successful runs used a disposable Git export with `prepare_source` and
`authored_html.bind` and the effective configuration, not a modified checkout.

### Qualification and identities

* The original base `d8878734286b45265e714c5b98f4399f3feb1256`, subsequent
  `06d44bcbbd3e12433dc84d55fb592bef8220725c` and refreshed main
  `eade866aaf90fadd47d5c6ee6db118eda83b7fe8` all passed the full pinned build
  unmodified (5,479/5,491). IRMEL-ADA-045 introduced the triggering declaration,
  not the verifier limitation.
* Clean corrected source `7d644bf899b56471704f78afd6071967f5ef9c72`, tree
  `fd8433d7ddbdb2eb6c119c8158dd961171ec9c8b`, passed end to end. Manifest
  SHA-256 `4d7208a3f8c421f5c4b6e12ecba2f0bba41e5cf7604b7602da3bbee10e1db523`
  covered 3,369 files. All 58 pristine and 157 enhanced Ada files, coverage
  and native anchor evidence were byte-identical to the failed build.
* `git merge-tree --write-tree origin/main HEAD` against `eade866` produced
  `87bebae49d75864acfcf7b0e48d6540b4a14d5ca`. A detached local test commit
  of that tree passed the same build (3,374 files, manifest SHA-256
  `9d9f8dad47214662c6520f0ecdca627b7b6e178d259b6bb2256e951d85e28a41`).
  These are the code identities before the report-only commit. Neither
  integration nor local publication authorizes deployment.
* Both builds passed source identity, native restoration, coverage, navigation,
  destination, source-view and assembly verification. Ada: 5,538/5,550
  documented (99.7838%), 125 informational warnings, 47 packages, 1,655 native
  sections and 1,958 type links. Rust: 1,949 HTML + 705 assets. Python: 330
  HTML + 3 assets on the branch, 335 + 3 with main. Independently recomputed
  all manifest payload hashes and checked summary digest and Git identities.
* `make check-ada-format`, `make check-ada-docs-changed` (16 inspected,
  zero invalid), `make test-docs-ci` (139), `make test-policy` (344 including
  those controls), `make check-ir-api-coverage` (102), final newline and Git
  whitespace checks passed. Coverage remains 74 safe + 7 partial + 3 missing
  = 84 consumer, 64 provider-only, 37/38 metadata. Vendor SHA-256: 825/825.
* R1 changes only the independent auditor, regression tests and this report.
  `source_epoch.production_fingerprint` (including native, Ada, Rust, Python,
  integration and test inputs) matches the reviewed head before and after R1:
  `fe4c4360430303c2025d74ba8c61574648514591723c5de6924c4dc3ada89bb4`.
  The same comparison on the two integrations with `eade866` also matched.
  `nm -D --defined-only` and `readelf -d` on the retained production library
  confirmed 370 `AMS_MEL_0.1` exports and SONAME `libams_mel_c.so.0`. No
  changes to layouts, signatures, enumerations, ownership or test behavior.
  The preceding native, language, sanitizer and shutdown evidence is reused,
  not rerun. No calibration changes or real-provider qualification.
