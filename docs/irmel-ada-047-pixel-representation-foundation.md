# IRMEL-ADA-047 — Generalized image pixel representation foundation

The acquisition contract is still **single-band, row-major, tight host Mono8**.
This change describes the bytes; it does not select a new format, decode a
sample, transform an image or deliver a stack. No provider or hardware support
is inferred from the synthetic layouts.

Initial `origin/main` was #324 (IRMEL-ADA-046), commit
`bc295f9d67b05c87b7375c09bafc76639ccac6f6`, tree
`68110500506ac109491b57ef95bb2e536002db49`. Rebased onto #320,
`a9e598afd08686561dad5c5af3fc7a2451998432`, tree
`77c31ecdfc05a6f729cd0eca28f5e3967961cf7f`. No runtime sources changed
between these baselines. Existing qualification covers copied and retained
Mono8, [Disable/restart](irmel-ada-041-image-disable.md) and [application
registration](irmel-ada-042-image-buffer-registration.md) with a separate mock.

## What the pin says

IR commit `8d9224519f12b44e0b28815755c56a32a28d24a0`. Paths below are relative
to `include/irmel/library/`; the stack declarations are in the [pinned Git
evidence](reference/irmel-upstream-git-evidence.json), not new build inputs.

| Source | Reported or required by MEL | Not established by that report |
|---|---|---|
| `irmel-types/CommonIR_MEL.h:426–435` | PixelFormat is Mono, RGB or Bayer | Scalar kind, component order, Bayer pattern, container or byte order |
| `irmel-types/ChannelCapability.h` (private field comments and getters) | Buffer dimensions, dynamic-range bit depth (e.g. 12-bit ADC), row pitch in bytes, buffer/image sizes, format, number of bands produced and optional band map | Per-frame stride, final padding, packing, significant-bit alignment, signedness or IEEE encoding |
| `irmel-types/FrameHeader.h:270–308` | Row-major, pixel dimensions, frame bits per pixel; bits per pixel times columns divisible by eight. `numBands` comment describes a band; `bandIndex` keys the capability map. Row/column offsets are sensor coordinates. | Neither row alignment nor band reporting specifies bit packing, planes, interleaving, sample count or byte offsets |
| `irmel-types/ImageListener.h::onImage`, `irmel-types/Buffer.h:37–72` | Service-registered storage; buffer base, separate image start, signed buffer capacity in bytes, release of delivered checkout before reuse | No payload length getter or guarantee of wrapper identity; capacity is not image length |
| `stacked-image/StackedImageListener.h`, `stacked-image/StackFrameHeader.h` | Ordinary callback is a no-op; distinct stack callback defaults to NotSupported. Stack depth, byte-multiple field depth, logical pixel depth, packed size, IDs and dead-pixel mask | No ordinary-frame rule. Packed-size comment gives a bit product without a byte-span contract; no stack ordering, unit or padding assumption here |

## Model and checks

[Native layout component](../native/src/internal/ir_image_layout.hpp): `Report`
keeps MEL format, admission depth, frame bpp, width, height, band report and
index. `Agreement` supplies storage layout, field width, sample interpretation,
byte order and effective pitch independently. `Representation` adds the checked
payload length. No owner or address is part of that value.

1. `ir_stream.cpp` checks capability Mono/depth 8/one band at acquisition Open.
   Thus the admission depth is exactly 8, not inferred from bpp or a later
   capabilities call. `legacy_layout` independently requires a Mono/8/1 frame.
   The legacy agreement is one unsigned octet per column, no padding, byte
   order irrelevant. Use actual frame dimensions. Do not substitute capability
   geometry, buffer/image size or advertised pitch, or reject a subframe just
   for differing geometry. A provider must supply tight frames; there is no
   frame stride getter to detect undisclosed padding. `ir_channel.cpp` still
   reports the separate capability values verbatim.
2. `checked_layout` requires positive dimensions and depth. Synthetic scalar
   agreements only: single-band Mono, byte-aligned 8/16/32-bit integer fields
   or explicitly IEEE 32-bit float, frame bpp equal to storage width, depth
   no larger than that width (32 for the float fixture). Multibyte fields need
   explicit endian order. Unknown sample/storage, packed and multiband reject.
   Depth 12 in an agreed 16-bit field can establish a span, not significant-bit
   position. Neither 12 bpp nor 32 bpp selects an agreement.
3. Check `width * field_bytes` against `SIZE_MAX`; require pitch at least that
   row size. Check `height - 1 <= (SIZE_MAX - row_bytes) / pitch` before forming
   `(height - 1) * pitch + row_bytes`. This fixture convention includes only
   inter-row gaps, never final-row padding. No rounding of bits, band multiplier
   or addition of sensor offsets. Legacy pitch equals width, giving exactly
   `width * height` bytes.
4. Inside the existing source-channel and registration lock, require matching
   non-null base, non-wrapping registered extent, positive provider capacity no
   larger than that allocation and a non-null image at or above base. Check
   span against capacity before comparing image displacement to remaining space.
   Exact end is valid; no prefix or spare capacity is exposed. Snapshot metadata
   and the payload length come from the same validated description.

The callback's armed releaser still covers refusals, exceptions, queue overflow
and stale epochs. Accepted entries transfer the actual provider checkout, not
the registered descriptor. No change to internal plus up-to-16 application
allocations, retention limits, deferred/reentrant release, uncertain graph
retention, Disable, restart, pending registration obligations, deferred teardown
behind leases or shutdown fencing. Control-only callbacks branch before layout
and provider storage getters. No new quiescence or cancellation assumption.

## Consumer and ABI audit

* Native legacy receive copies the checked byte span into caller storage;
  `pixel_required` and capacity are bytes. Snapshot `pixels.size` is the same
  span on the shared FIFO, retained until snapshot Close. No additional C
  information is needed to recover the one admitted agreement.
* Legacy `ams-mel-ir.ads/.adb` uses `Frame.Pixel_Count` as the array bound from
  `pixel_required` and validates the Mono8 profile. `ams-mel-ir-image.adb` uses
  the snapshot byte length, checked against Ada index bounds. `Pixel_Count` and
  `Payload_Byte_Count` both count **bytes**, not decoded samples. `Representation`
  checks dimensions against that length using a widened product. `Full_Frame`
  owns the copy; `Pixels` and `Copy_Pixels` return independent bytes.
  `With_Pixels` borrows only during the callback. `Frame_Lease` Close ends
  borrowing and resets its count; describing a closed or empty frame raises
  `Provider_Error`. A previously returned description survives Close.
  [Compiled public example](../ada/tests/src/ams_mel_ir_image_buffer_example.adb)
  compares both representations and reads bytes from an offset application buffer.
* Rust `ams-mel-ir/src/lib.rs::frame_from_raw` and Python
  `ams_mel/_image.py::_frame_from_raw` still require Mono/8/1 and compare the
  owned byte length to width times height. Neither is generalized. Optional
  Squall smoke checks of dimensions and fixture sizes are not layout authority.
* **376 → 376 production exports**, zero additions. Byte-identical public C
  header and export map; no signature, record layout, enum, private import,
  sys or ctypes change. SONAME `libams_mel_c.so.0`; sorted `readelf --dyn-syms
  --wide` defined `ams_mel_*@@AMS_MEL_0.1` type/binding/visibility/name digest
  `b24d2fe566cc45f967cdd64fdeda9ff9c1ad251457c18d5d1ce29207764e8ae2` on
  both the source-identical #324 production baseline and GCC Release candidate.

## Inventory reconciliation

No new upstream operation or acquisition promotion: 75 safe Ada, 7 partial,
2 missing, 0 native-only, 84 consumer, 64 provider-only, 38/38 metadata
registrations. `ImageListener::onImage` remains partial. The original IR audit
retains its historical source hashes; current source checkpoints are in the
merged multilingual inventory. No competing definitions.

The #320 ledger predated three merged changes. Its initial check rejected the
stale native ABI hash. [Exact transitions](coverage/transitions/irmel-ada-047.json)
separate two Image limitation updates from 23 reconciliation entries:
[LFStatus](irmel-ada-046-health-lf-status-metadata.md) including inbound facets
and raw-only Rust/Python, [Python prioritized submission](py-mel-042-prioritized-track-list.md)
without inferring full nested value coverage, and [Rust Instrumentation Buffer
qualification](rust-ir-043-instrumentation-buffer-registration.md) including
derived interface roll-ups. No denominator or exclusion changes.

## Next agreements, not admissions

1. Opt-in higher-depth integers: field size, significant-bit alignment, sign,
   byte order, per-frame stride and final padding; add versioned transport of
   variable agreements before widening any consumer.
2. Explicit IEEE binary32 identity and byte order, including exceptional values.
3. Packed groups: bit order, row boundaries, tails and exact byte lengths.
4. Multiband planes or interleaving: map keys, component order, offsets and strides.
5. Separate stack callback and ownership qualification after resolving size
   units, depth, frame boundaries, order and mask semantics.
