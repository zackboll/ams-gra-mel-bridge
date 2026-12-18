# PY-MEL-047 — Python-owned Mono8 Image snapshots

Baseline: `245ee83e695e2aa531852f734a5e771d6baf8ba4`, tree
`6bfccbf16e27755cc1cd1f8d313980d5dc629717`, the merge of PR #343.
Development uses a separate worktree and does not change the PY-MEL-046 branch.

## Public API and native contract

`ams_mel.ir.ImageStream.receive_snapshot(timeout_ms: int) -> FrameSnapshot`
is additive. The new value types are exported by `ams_mel.ir`, not the
compatibility package root. Legacy `Frame`, its integer flags, and the
two-call implementation of `ImageStream.receive` are unchanged.

The existing unversioned `ams_mel_ir_stream_receive_snapshot` (not `_v2`)
accepts a null-initialized output handle, only delivers the Mono8 profile,
and dequeues one frame on success from the same FIFO as legacy receive.
Start is explicit, zero polls, and positive uint32 milliseconds bound the
queue wait, not conversion or release. Timeout is not cancellation. A
stopped stream drains queued values before `STREAM_STOPPED`; control-only
attachments refuse pixel receive even after Start. Serialize all operations
on a Python Image owner externally; do not interleave receives, lifecycle,
or lease registration on the same owner. No queue, worker, implicit Start,
or restart has been added. Opaque checkout operates on a control-only Image
and cannot be consumed through either pixel receive method.

The native snapshot owns the copied header, retains the checked-out provider
buffer and provider graph, and lends an immutable view (including nested
spans) until `ams_mel_ir_frame_snapshot_close`. Its pixel span is **not** an
owned C byte copy. Python checks the successful status and non-null handle
before treating it as owned, validates the diagnostic and borrowed output,
copies all values, and closes the snapshot before returning. Successful
ownership transfer with an invalid diagnostic still requires Close; an
output handle that contradicts a failure status is not adopted or closed.
Struct/span checks cover null, alignment, size and address arithmetic, not
whether arbitrary non-null addresses supplied by a broken bridge are mapped.

Native Close consumes the handle before provider release, including on a
reported provider failure. The bridge itself retains ownership-uncertain
resources; Python never retries, including on an anomalous non-null output.
Native status, available strict UTF-8 diagnostic and required size are
reported using `MelError`. Oversized failure diagnostics retain the required
size without replay. On failure zero or one Close is attempted:
once for an acquired owner, never for contradictory/unconfirmed ownership.
When both conversion and Close raise, the original exception stays primary
and the Close exception is its explicit cause. A failure after copy still
returns no result. No returned value owns, references or finalizes native
memory. There is no NumPy dependency.

## Field inventory

All columns below have the same native and Python names unless a nested field
mapping is noted. Python does not apply orientation, calibration, coordinate or
clock conversion, or any interpretation of reported values.

| Native view field(s) | Python type and meaning |
| --- | --- |
| `system_time_ns`, `integration_time_ns` | `int`, signed nanosecond counts, no inferred epoch |
| `width`, `height` | `int`, positive pixel dimensions |
| `bits_per_pixel`, `number_of_bands` | `int`, exactly 8 and 1 |
| `horizontal_fov_rad`, `vertical_fov_rad` | `float`, original radians |
| `contributing_sensor` | `ContributingSensor`: `ComponentLocation` with `offset_x_m`, `offset_y_m`, `offset_z_m` (`float`), `key` and `system_name` (strict UTF-8 decoded `str`); `sensor_id` (uint32 as `int`) |
| `pixel_format` | `PixelFormat.MONO` only |
| `frame_id`, `subframe_id`, `subframe_total` | `int`, unsigned frame/subframe identifiers and total |
| `image_type` | `SnapshotImageType`: `STARING`, `SCANNING`, `RESERVED13`; new enum so legacy `ImageType` stays unchanged |
| `image_flip` | `ImageFlip`: `NONE`, `VERTICAL`, `HORIZONTAL`, `BOTH`, not applied to pixels |
| `image_flags` | `tuple[ImageFlag, ...]`: `SCAN_FIRST`, `SCAN_LAST`, `STARE_SNAPSHOT`, `STARE_ROLLING`; keeps order and duplicates |
| `dither_row`, `dither_column` | `float`, copied verbatim |
| `row_offset`, `column_offset` | `int`, unsigned values |
| `sensor_inertial_states` | `tuple[SensorInertialState, ...]`: `system_time_ns`, `q_xyzw`, `q_ecef_xyzw`, `sensor_position`, `sensor_velocity`, `uncertainties`; reuses `Quaternion`, `Directional` and `Uncertainty` (`sensor_uncertainties` and `platform_uncertainties`, both unsigned) |
| `sensor_nav_states` | `tuple[SensorNavState, ...]`: `position`, `velocity`, `acceleration` (`Directional`); `orientation`, `orientation_velocity`, `orientation_acceleration` (each independently `Euler` roll/pitch/yaw or `Quaternion` x/y/z/w); corresponding six `*_error` fields (`NavError` x/y/z/w); `coordinate_system` (`CoordinateSystem`, four native tags) |
| `band_index` | `int`, unsigned byte; no relationship inferred to the reported band count |
| `pixels` | `bytes`, exactly `width * height`; one unconverted byte per pixel, tightly packed rows with no padding |

An empty collection is `()`. Unknown snapshot flags, image classification,
flip, coordinate system and orientation discriminators are rejected; the
capability API's forward-compatible enum policy is not an acquisition policy.
No Mono10/12/14/16, Float32, RGB, Bayer, zero-copy, ImageStack or real-provider
acquisition is qualified here.

## Evidence scope

The compiled C snapshot and Ada `Image.Receive`/`Full_Frame` tests establish the
existing native field and release contract. On this baseline the Rust workspace
has the raw `AmsMelIrFrameSnapshotV1` and receive/view/close bindings; the safe
Rust Image `Frame` is the legacy owned copy, not a full owned snapshot API.
No Rust or Ada implementation changes are needed. Python holds the same
native owner only during conversion and independently checks Close.

The existing Mono8 acquisition profile records the metadata-copy extension;
it was already complete. Its classification anchors the existing acquisition
Open, as required by the native profile row, and its task sources attest the
separate receive/view/close path. The ImageListener operation remains partial:
not the generic upstream callback or buffer surface. Its current native row
selects `_v2` as its single ABI witness, so a Python row for the unversioned
entry cannot replace the listener decision without a broader coverage-schema
or native-decision change. This task does not relabel the Python path `_v2`
or change native coverage to get credit. No unverified representations are
promoted. The legacy `FrameHeader` value cell stays partial rather than
treating this Mono8 carrier as proof across all formats.
The PY-MEL-046 `Buffer::release()` decision continues to describe the public
opaque release operation; private snapshot cleanup does not extend that API.

## Run the compiled-mock example

From the worktree root:

```sh
make test-native
PYTHONPATH="$PWD/python" \
AMS_MEL_NATIVE_LIB="$PWD/native/build-tests/lib/libams_mel_c.so.0" \
AMS_MEL_TEST_PROVIDER_DIR="$PWD/native/build-tests/test-providers" \
python3 -W error python/examples/image_frame_snapshot.py
```

The example reads and prints the owned value **after** Image Close, Session
Close and the final native shutdown fence.

## Qualification evidence

The implementation candidate is `fbaf512221b2a3e1f1a44f5c975aa4dab4d7db7c`
(tree `4c8b3a97465edb768187fa20fc0e71d35dc1c5ba`). Later qualification-note-only
changes do not change the test or production source. The PR records the delivery
and synthetic merge identities. Logs, separate source checkouts and binaries
are under `/tmp/py-mel-047`, not tracked source paths.

| Command / gate | Exit and result |
| --- | --- |
| `python3 -W error -m unittest -v test_ir_image_snapshot test_abi_ir test_image_stream test_ir_image_control test_ir_image_metadata test_ir_image_checkout test_checkout_abi` (test facade/mock) | 0; 180 tests |
| `python3 -W error -m unittest discover -s python/tests -v` | 0; 1,448 tests, both on the ordinary and frozen test facade/mock |
| `python3 -W error -m compileall -q python` | 0 |
| `make check` | 0; both build-isolation orders, 22 production shutdown tests, 1,461 native contracts, Ada format check and Ada regressions (including IR coverage controls) |
| `ctest --test-dir native/build-tests --output-on-failure -j 4` | 0; 1,461/1,461 |
| `cargo test --manifest-path rust/Cargo.toml --workspace` (stable test facade) | 0; 1,176 passed, 19 ignored on repeat |
| `alr -n -C ada build`; `alr -n -C ada/tests run` | 0 each |
| Clang ASan/UBSan focused Python (`test_ir_image_snapshot test_ir_image_checkout test_checkout_abi`) | 0; 56 tests |
| Same instrumentation with `ASAN_OPTIONS=detect_leaks=1:halt_on_error=1` and fresh subprocess caches | Each exit 0: rich, stopped FIFO drain, idle timeout, metadata coexistence, control-only, malformed-view cleanup, checkout coexistence and executable example |
| Instrumented native CTest | `ir_stream_contract` exit 0 with leak checking off for its intentional retention fixtures; `ir_image_layout` and `image_checkout_normal` exit 0 with leak checking on |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta` | 0; one reviewed limitation update, no status or qualification change |
| `python3 scripts/check_mel_api_coverage.py` | 0; standalone inventory validation |
| `make test-policy` (includes `make check-mel-api-coverage`) | 0; 103 IR audit and 86 MEL controls, source integrity, repository and documentation policy tests |
| `docs/tools/docs_ci.py build` and separate `docs/tools/docs_ci.py verify` (pinned toolchain, detached candidate) | 0 each; 361 generated Python HTML pages; manifest SHA-256 `264ccd3198bb08fd516eebe88da6dafaedb3713dc4676681348b043ffd04f813` |
| `python3 scripts/qualify_python_reference.py --root <candidate> --inventory <bundle>/python-reference.json` (production facade) | 0; 294 exports reflected, including 168 dataclasses and 275 methods |
| `python3 -W error -m unittest discover -s docs/tests -p test_python_api_reference.py -v` | 0; 29 tests |
| `python3 scripts/check_final_newlines.py`; `python3 scripts/check_doc_source_integrity.py`; `git diff --check origin/main HEAD` | 0 each on the corrected candidate |

Toolchain: Python 3.13.5, GCC 14.2.0, Clang 19.1.7, CMake 3.31.6,
Rust 1.98.1, Alire 2.1.1; pinned documentation GNAT 16.1.0, GPRbuild 26.0.0,
GNATdoc 26.0.0 and Ada GNATdoc Enhancer 0.1.8.

Independently built source archives of main and the feature using
`cmake -DCMAKE_BUILD_TYPE=Release -DAMS_MEL_BUILD_TESTS=OFF` followed by
`cmake --build <build-dir> --parallel 2`. Native tree
`98fab43ea5e985e6ec1cd7a026949dcb642a1c99` is identical, as are Ada and Rust
trees. The two production binaries have SHA-256
`1561eb59005631e29a49d245182386eee110dedd92c2de142d6c520587b2959f`.
The `readelf` comparison found 384 identical `AMS_MEL_0.1` exports, the same
`libams_mel_c.so.0` SONAME and dependencies, and no test exports, RPATH or
RUNPATH. Native headers, export maps, vendor sources and dependency pins are
unchanged. The sanitizer test facade and mock hashes are respectively
`4a6398260add3a36a3b224221e3ea54978ce820ac8547ccedb4f0e129523161e` and
`3f6137dcc63c32dae6d9954f1672c38539e897ce1b05de3e0fe5346340fedfed`.

Coverage before → after: Python IR operations 64/84 → 64/84 (mock-qualified
75 → 75), representations 13/117 → 13/117 (17 → 17), acquisition 2/10 → 2/10
(3 → 3); pooled Python operations 66/311 → 66/311 and representations
18/320 → 18/320. There were zero regressions, denominator changes, exclusion
changes, or unverified promotions. The scoped record preserves the live
predecessors including the checkout `ImageStream` export, native transport
contracts and shared compiled ctypes layout tests.

Earlier attempts remain in the logs. A Rust link failed (exit 101) while the
contract facade was being relinked. A subsequent Rust run (exit 101) saw an
unrelated `multiple_c2_views_are_independent_and_weak` log-order assertion:
`completion_owner_destroyed_2` was appended after the required unload event.
The stable rerun passed without source or assertion changes. Initial full
Python discovery (exit 1, 1,447 tests, 14 failures) overlapped relinking and
source edits; the affected ABI-link and import failures are invalid evidence.
Two independent teardown failures were investigated with identical frozen
native artifacts on both trees: the camera `finalize-observer` child segfaulted
in 2/8 unchanged-main runs and 0/8 feature runs; StackedImage
`stacked-keepalive-throw` aborted in 1/32 unchanged-main runs and 0/32 feature
runs, after passing 8/8 in the initial retry on each tree. The failure modes
exist on the baseline; no unrelated teardown changes were made. An early
sanitizer invocation that modified the environment during process lifetime
reported a Python allocator leak (741 bytes); the established fixed-lifetime
log/fresh-cache runner reported no leaks in the fully releasing cases above.
The standalone first newline check failed before the missing terminators were
added; the corrected full `make check` and standalone check passed.

## PY-MEL-047-R1 — main reconciliation and final receive admission

Independent review passed the original `2519d594e56eea62c9358e2de49fba0c42da12d1`
implementation delivery with one P3 consistency recommendation. All ten
applicable hosted checks passed on that delivery ([Bootstrap][r1-old-ci],
[API Documentation][r1-old-docs]); those results do not qualify this merge.
The previously running opt-in documentation-source campaign completed with
exit 0 and 11 tests in 1085.549 s. Its original log and exit file under
`/tmp/py-mel-047/logs/` were retained; the campaign was not restarted.

[r1-old-ci]: https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/50357858866
[r1-old-docs]: https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/50357859017

Refreshed `main` was `6bbbfe030344ed1af2f07c4d4864215df4c84881`, tree
`465dd37df2e731c20291aaead0026b208ee2e136`, the merge of IRMEL-ADA-052
(PR #349). The 27 changed paths since `245ee83` were the Buffer observation
ABI, compiled mock and language changes, their tests and evidence, and
coverage support for multiple native paths to one partial operation. Git
merged `_native_ir.py` and `test_abi_ir.py` cleanly. The merged file retains
both the Buffer-address C11 layout/signature test and the snapshot tests;
`abi_probe_ir.c` retains the original snapshot additions unchanged. No
production native, Ada, Rust, vendor or dependency-pin difference from
refreshed `main` was introduced. PY-MEL-046 was not changed.

### Admission correction and source identity

The public method still checks ownership and validates the timeout at entry.
The private helper receives the Image owner instead of its raw handle, prepares
all outputs and diagnostics, and rechecks the live owner immediately before
dispatch, following the checkout pattern. No locking or change to serialization,
native status/diagnostics, snapshot cleanup or exception precedence was added.
The deterministic regression calls Image Close during diagnostic preparation;
it asserts the exact local closed-Image error and zero native snapshot receive,
view and Close calls. It fails with exit 1 against the original receive code
because it dispatches with the now-empty handle, and passes on R1. This is a
consistency improvement, not evidence of a previously observed production failure.

Qualified implementation: `31b1aca7617f80542c089bc52d3da97095964ed6`, tree
`9e30ebf94dac59433cedf5d86668b00a2fe31156`; integration merge `3b97a2b62fa01d44b2def5d978bb046623171fff`.
Git blobs for `_image.py`, `_image_snapshot.py` and `test_ir_image_snapshot.py`
are `25ccec175460ef4ecb8361295500124ad471d433`,
`4e643be774c6290f6dfa9e7af2ae74d4ecae93fc` and
`2f3374573ae9e80d51068f53129eb27db61464af`. Complete input identities,
logs and tool outputs are in `/tmp/py-mel-047/r1/logs/`.

The first integrated Python discovery (`3b97a2b`, exit 1, 1,450 tests) failed
only the import-graph test because even a `TYPE_CHECKING` import counts as a
cycle in this repository. Using the existing checkout helper's private
annotation convention fixed it without changing the public annotation.
The first policy run was started before the annotation/checkpoint edit and
reported stale `_image_snapshot.py` units (exit 2; three failures, one error).
The targeted controls passed on the stable candidate and on refreshed main;
no validator, fixture assertion or acceptance policy was changed. Earlier
PY-MEL-047 failed and passing campaigns above remain historical evidence.

### Refreshed qualification

Native ABI/mock input changes required fresh binaries and language/sanitizer
qualification. Immutable external Ninja test trees separated the Python and
Rust consumers from `make check` and Alire relinks. The native, Ada and Rust
source trees are exactly the refreshed-main trees (`8d23c812ce46709bdde8f7c7d3a4e48367cd4d08`,
`7065cdc66eff3983eb7ed5670e5e93d75d52eebe`, `496efd7be76aba21de74fd4ace4980973ddf248e`);
these binaries were reused across the private annotation correction. Public
exports, snapshot values/conversion, workflow docs and the mock example
are unchanged from the reviewed delivery. The documentation build itself
was refreshed because the manifest is tied to the source tree.

| Command / gate | Result |
| --- | --- |
| `python3 -W error -m unittest -v test_ir_image_snapshot test_abi_ir test_image_stream test_ir_image_control test_ir_image_metadata test_ir_image_checkout test_checkout_abi` | Exit 0; 182 tests, including the admission regression and the inherited Buffer ABI check. |
| `python3 -W error -m unittest discover -s python/tests -v`; `python3 -W error -m compileall -q python` | Exit 0 each; 1,450 Python tests. |
| `ctest --test-dir <R1>/contract -j 4 --output-on-failure` | Exit 0; 1,470 native contracts. |
| `make check`; `alr -n -C ada build`; `alr -n -C ada/tests run` | Exit 0 each; both build isolation orders, 22 production shutdown checks and Ada regressions. |
| `cargo test --manifest-path rust/Cargo.toml --workspace` | Exit 0; 1,176 passed, 19 ignored. |
| Clang ASan/UBSan focused Python (`test_ir_image_snapshot test_ir_image_checkout test_checkout_abi`) | Exit 0; 57 tests. |
| Same sanitizer builds, leak detection enabled with fresh per-case caches and fixed lifetime logs | Exit 0 each for rich, drain, idle, metadata, control, malformed, checkout and example. |
| Instrumented native CTest | Exit 0; `ir_stream_contract` with leak checking off for the same intentional retention cases as before; `ir_image_layout` and `image_checkout_normal` with leak checking on. |
| `python3 scripts/check_ir_api_coverage.py`; `python3 scripts/check_mel_api_coverage.py`; `MEL_BASE=origin/main make check-mel-api-coverage-delta` | Exit 0 each; scope and counts below. |
| `make test-policy` (includes `make check-mel-api-coverage`) | Exit 0; 103 IR coverage and 87 MEL controls plus repository and documentation policy tests. |
| Pinned `docs_ci.py build`, independent `docs_ci.py verify`, runtime `qualify_python_reference.py` | Exit 0 each; 361 Python HTML pages; 294 exports, 168 dataclasses and 275 methods verified. Manifest SHA-256 `ab2475cb853acd15be39a2fd91de9895d97b52823db43a069583360e916d6a4e`. |
| `python3 -W error -m unittest discover -s docs/tests -p test_python_api_reference.py -v` | Exit 0; 29 tests. |
| Final newline, source integrity and `git diff --check origin/main HEAD` | Exit 0 each. |

Toolchain: Python 3.13.5, GCC 14.2.0, Clang 19.1.7, CMake 3.31.6,
Rust 1.98.1, Alire 2.1.1; pinned documentation GNAT 16.1.0, GPRbuild 26.0.0,
GNATdoc 26.0.0 and Ada GNATdoc Enhancer 0.1.8.

### Production ABI and coverage

Separate `git archive` source trees were configured with CMake/Ninja
`-DCMAKE_BUILD_TYPE=Release -DAMS_MEL_BUILD_TESTS=OFF` and built with
`cmake --build <dir> --parallel 2`. `readelf` and `cmp` checks exited 0.
Both production files have SHA-256
`f661844ba86edfc462de62e43e26aca189dd400442986ac242166575f4176b5d`,
385 identical versioned exports, identical export maps and public headers,
SONAME `libams_mel_c.so.0`, identical dynamic dependencies, and no test exports,
RPATH or RUNPATH. The sole increase from the previous 384-export baseline is
main's `ams_mel_ir_buffer_observe_addresses_v1@@AMS_MEL_0.1`.

The original 123-checkpoint coverage record is byte-identical. A six-checkpoint
R1 record supersedes the two competing header and export-map tips from
IRMEL-ADA-052 and PY-MEL-047, keeps the three affected Python admission scopes
current, and attests the new regression. Unchanged declaration and canonical
export checkpoints are reused, not refreshed indiscriminately. There is no
R1 coverage decision. Against refreshed `main`, the sole difference is the
original Mono8 `complete` / `mock_profile` limitation refinement. Python IR
complete/mock-qualified operations are 64/84 and 75/84 before and after;
representations 13/117 and 17/117; acquisition 2/10 and 3/10. The delta reports
zero regressions, denominator changes, exclusion changes, unverified promotions
or qualification changes; one limitation change. Nothing expands the scope
beyond copied Mono8 bytes and native v1 metadata with the compiled mock. No
other format, zero-copy, ImageStack or real provider was qualified.
