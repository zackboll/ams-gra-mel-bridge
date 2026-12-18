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
