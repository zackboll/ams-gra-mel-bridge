# PY-MEL-048 — Python-owned higher-bit-depth IR Image snapshots

Baseline: `09daacd239f44d1e3ca101dcc4cac7ca234dcaca`, tree
`630986cbc790cf5029e59f3d54e9c6f66ad3529a` (PR #348, reviewed implementation
`14841b4b6e5de2739b72611b857d42a3d24e37f5`). This task uses a separate worktree.

## Public contract

`Session.open_image_stream_with_agreement(config, agreement)` uses the existing
`ams_mel_ir_stream_open_v2`. `ImageConfig` supplies the same identities and
capacities as before. `ImageAcquisitionAgreement` is frozen and requires
explicit enum members for the storage profile, byte order and bit alignment.
For this factory, `PixelStorageProfile.TIGHT_U16` admits exactly:

| Profile | Significant bits | Storage bits | Byte order | Bit alignment |
| --- | ---: | ---: | --- | --- |
| Mono10 | 10 | 16 | LITTLE or BIG | LSB or MSB |
| Mono12 | 12 | 16 | LITTLE or BIG | LSB or MSB |
| Mono14 | 14 | 16 | LITTLE or BIG | LSB or MSB |
| Mono16 | 16 | 16 | LITTLE or BIG | FULL |

Mono12 and Mono16 both occupy two bytes per pixel, but only Mono16 uses all
16 bits as significant. LSB and MSB anchor significant bits at the low or
high end of the scalar. LITTLE puts the low byte first, BIG the high byte.
These are independent choices. The agreement describes the required storage;
it is **not proof that a provider emits the agreed encoding**. Native
admission checks capability depth, monochrome single-band layout, nominal
tight pitch, and configured capacity, not the provider's bit placement or
byte order. Python does not infer these from the host, pixels or MEL `MONO`.

`ImageStream.receive_representation_snapshot(timeout_ms)` uses the existing
`ams_mel_ir_stream_receive_snapshot_v2` and returns a distinct frozen
`RepresentationFrameSnapshot`. It contains the same complete metadata fields
and units as the [Mono8 snapshot](py-mel-047-image-frame-snapshot.md#field-inventory)
and an `ImageRepresentation` with the admitted agreement and per-frame
`row_pitch_bytes`. Python checks the native agreement against the requested
one and checks the actual dimensions, single band, format, storage width,
row pitch and payload byte count. A subframe need not have the advertised
nominal width. Pixels are immutable bytes, unchanged, with no padding,
normalization, scaling, shifting, byte swapping or numerical decoding.

Start is explicit. Zero milliseconds polls; a finite timeout bounds the
native queue wait, not copying or cleanup. Stop drains frames already queued.
Serialize operations on each owner externally. Existing Mono8 open and both
unversioned receives are unchanged; on TIGHT_U16, those receives fail without
consuming a queued frame. The new receive also supports legacy Mono8 from the
same FIFO (`TIGHT_U8`, depth 8, `NOT_APPLICABLE` byte order, `FULL` alignment).
That descriptor is not an explicit open option. Control-only Images refuse
pixel acquisition. Metadata reception and counters remain separate.

Like PY-MEL-047, the versioned path copies the metadata and payload and
closes the native snapshot before the result is returned. A contradictory
status and handle is not a reliable transfer. Confirmed transfers are
cleaned up once on conversion or diagnostic failure. If copy and cleanup
both fail, the primary exception wins and cleanup is its cause. This is not
an opaque checkout lease: no returned object retains native memory or needs
Close. Results remain usable after subsequent receives and after Image,
Session and provider cleanup.

No Float32, packed pixels, arbitrary strides, RGB, Bayer, multiband,
ImageStack, camera integration, numerical decoding, zero-copy or NumPy.
There is no real-provider or device qualification.

## Example

After `make test-native`, set `PYTHONPATH` to `python`,
`AMS_MEL_NATIVE_LIB` to the test facade and `AMS_MEL_TEST_PROVIDER_DIR` to
the compiled test providers. Run
`python3 -W error python/examples/image_representation_snapshot.py`. It
prints the exact synthetic Mono12 bytes only after all owners are closed
and the native shutdown fence has completed.

## Coverage scope

Only the Python **Higher-bit-depth monochrome** profile changes from
`raw_binding_only` to `partial` / `mock_profile`. It remains partial for
the broader acquisition identity. This does not promote generic
`ImageListener::onImage`, `FrameHeader` or any representation identity.
The task record revalidates the shared Mono8 conversion/ownership path,
affected Image exports and compiled ctypes evidence without rewriting
predecessors or historical records.
