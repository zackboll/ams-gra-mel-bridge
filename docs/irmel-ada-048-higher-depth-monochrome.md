# IRMEL-ADA-048 — Opt-in higher-bit-depth monochrome acquisition

## Contract

This is a byte transport contract between consumer and provider, not a new
MEL PixelFormat, a PFNC mapping or a negotiation. The [pinned declarations](irmel-ada-047-pixel-representation-foundation.md#what-the-pin-says)
report dynamic range separately from frame bits per pixel. The bridge copies
the agreement before attachment and never switches it, including on restart.

| Agreement | Capability depth | Frame bpp / storage bits | Alignment |
|---|---:|---|---|
| Legacy Mono8 | 8 | 8 / 8 | Full_Width, byte order irrelevant |
| Mono10 | 10 | 16 / 16 | Least_Significant or Most_Significant |
| Mono12 | 12 | 16 / 16 | Least_Significant or Most_Significant |
| Mono14 | 14 | 16 / 16 | Least_Significant or Most_Significant |
| Mono16 | 16 | 16 / 16 | Full_Width only |

The last four require explicit little or big endian order. One unsigned,
byte-aligned scalar per column, one band, Mono. Alignment concerns the low
or high bits of a scalar, not the position of its first octet. For example,
12 significant bits do not become 16 just because the container is 16 bits.
The bridge neither validates unused bits nor swaps, masks or decodes bytes.

At v2 Open the capability must match format, band count and depth. Its
positive nominal dimensions must fit the configured Buffer and its pitch
must equal twice its width. Nonzero advertised image size must match that
tight nominal span; nonzero buffer size must cover it and fit the allocation.
Zero size fields supply no additional size constraint, never a substitute for
checking dimensions, pitch or checkout bounds. Control-only attachment and
the legacy Mono8 capability checks do not acquire these new requirements.

Each callback independently checks FrameHeader format, bands, bpp and actual
positive dimensions. [Acquisition::admit and checked_layout](../native/src/internal/ir_image_layout.hpp)
check width against SIZE_MAX / 2 before multiplication and the remaining rows
against (SIZE_MAX - row) / pitch. Tight pitch equals row, so the result is
exactly 2 × width × height, without final padding. A smaller subframe has its
own row length. Sensor offsets are not byte offsets. **Providers must deliver
tight rows for every frame**: MEL supplies no per-frame stride or payload
length, so hidden padding or falsely labelled samples cannot be detected from
capacity. Reject a contradictory advertised pitch rather than guessing.

## ABI and public Ada

Two additional `AMS_MEL_0.1` exports. No existing record, signature, enum,
symbol version or SONAME (`libams_mel_c.so.0`) changes.

* `ams_mel_ir_stream_open_v2` takes the existing stream config plus a required
  `ams_mel_ir_acquisition_v1`. `TIGHT_U16` fixes frame/storage width, unsigned
  interpretation and row policy. Invalid agreements return `INVALID_ARGUMENT`;
  incompatible capabilities return `INITIALIZATION_FAILED` after successful
  detach. The original Open remains Mono8 only.
* `ams_mel_ir_stream_receive_snapshot_v2` takes a required representation
  output. It copies the queued admitted profile, depth, byte order, alignment
  and actual pitch on success for **either** Open. The ordinary snapshot view
  gives the other reported fields and `pixels.size`. Together these describe
  the entire frame without another capability query or another accessor.
  Keep using snapshot Close. Both old receives refuse v2 streams with
  `INITIALIZATION_FAILED` before waiting or touching the FIFO. Root Ada
  `IR.Receive` raises `Provider_Error` there. Safe Rust and Python stay on
  legacy Open and retain their Mono8 checks; only sys and ctypes mirror v2.

With `IR` and `Image` renaming `AMS.MEL.IR` and its Image child, respectively,
and an open Parent and sized Config:

```ada
declare
   Stream : IR.Image_Stream := Image.Open
     (Parent, Config, (Image.Mono12, Image.Little_Endian, Image.Least_Significant));
begin
   IR.Start (Stream);
   declare
      Frame : constant Image.Full_Frame := Image.Receive (Stream, 1_000);
      Layout : constant Image.Image_Representation := Image.Representation (Frame);
      Position : constant Image.Bit_Alignment := Image.Alignment (Frame);
      Bytes : constant IR.Pixel_Array := Image.Pixels (Frame);
   begin
      if Layout.Payload_Bytes /= Bytes'Length or else Position /= Image.Least_Significant then
         raise Program_Error;
      end if;
   end;
   IR.Stop (Stream);
   IR.Close (Stream);
end;
```

The [compiled public example and matrix](../ada/tests/src/ams_mel_ir_unpacked_example.adb)
also uses `Acquire_Frame`, `Copy_Pixels`, callback-scoped `With_Pixels` and
explicit lease Close. Both owners copy the native description after checking
Ada bounds and dimensions. `Alignment` complements the unchanged public
record. `Pixel_Count` and `Payload_Byte_Count` count bytes. Independent copies
survive Close, not borrowed views. A closed lease has zero bytes.

## Ownership and limits

The existing registered range must match the actual checkout base, not the
identity of a descriptor. The provider's signed capacity must be positive
and fit that non-wrapping range. The displacement from base to image must
fit capacity minus the complete span. Prefix bytes and spare capacity are
excluded. The same armed callback release handles malformed, stale and
drop-incoming cases. The existing bounded internal pool plus at most 16
application registrations retains actual checkouts; release failure or
exception parks the graph without retry. Disable separates epochs and does
not unregister. Drain and unregister application Buffers before terminal
Close. An internal lease can outlive logical Close and defer physical cleanup.
Shutdown still fences active and uncertain ownership. No new promise of
callback quiescence.

Packed, signed, ambiguous 32-bit Mono, floating-point, multiband, RGB, Bayer,
GPU/RDMA and StackedImage acquisition remain unsupported. IRMEL-ADA-049 can
use a distinct explicit IEEE binary32 profile with 32-bit field and frame
width, explicit order, full alignment and checked four-byte rows. Require
positive provider agreement on IEEE semantics and test exceptional bit
patterns without numeric conversion. Reuse Report, Agreement, checked_layout,
the queued representation and lifetime engine; never infer float from bpp.

## Coverage and identity

Baseline #325 `0583557467a1afd7211df0199f0edc3169d8133a`, tree
`e68c8a9b6d67d8294497d22aa5c2a9199fa836d6`. Implementation
`e1664294dabd217cc12c72fadf2af3a902d3965f`, tree
`f0eec3c7dc89811701592b4c8255c71c5e40dfd1`. Candidate and integration
identities are recorded outside their own trees in the PR.

Ada IR remains 75 fully supported, 7 partial, 2 missing, 0 native-only of
84 consumer operations, plus 64 provider-only and 38/38 metadata registrations.
ImageListener and generic application-managed buffers remain partial. The
[14 exact transitions](coverage/transitions/irmel-ada-048.json) cover the
higher-depth profile (missing to partial native/Ada, raw only Rust/Python),
the listener and four carrier limitations on native and Ada. No change to
denominators, exclusions or complete counts. Only merged work is included.

## Qualification — Linux x86-64, synthetic providers only

GCC Release production `readelf --dyn-syms --wide`, sorted defined
`ams_mel_*@@AMS_MEL_0.1` type/binding/visibility/name: 376 → 378,
SHA-256 `b24d2fe566cc45f967cdd64fdeda9ff9c1ad251457c18d5d1ce29207764e8ae2`
→ `71dc589d66464bf39063c10783fe8cefd7313afc3c22297a4859fb350752b6a2`.
GCC and Clang C11 baseline/candidate size/alignment/offset probes unchanged:
frame 136/8/required 128, snapshot 232/8/pixels 216, config 152/8/buffer size
136, capability 248/8/row pitch 44. New acquisition 16/4/alignment 12,
representation 24/8/row pitch 16. No 32-bit, real-provider or hardware claim.
