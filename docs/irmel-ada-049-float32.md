# IRMEL-ADA-049 — Explicit binary32 Image acquisition

Base `ee17e96ffde3624186c6f52c5bc3b5f7b1aedbc7`, tree
`1e245ce1d2c067da79cee158d9104d2622dc9129` includes #330
(`691c9fed7c5b0e5509395e6ac68c8f7a8e6be3f1`) and #325. The pull request
records the delivered commit/tree, synthetic merge, hosted checks and review
request outside the tree being identified.

## What must be agreed

The [pinned IR headers](irmel-ada-047-pixel-representation-foundation.md#what-the-pin-says)
at `8d9224519f12b44e0b28815755c56a32a28d24a0` have no floating-point
PixelFormat, scalar tag or byte-order getter. This is an **external bilateral
agreement**, not an in-band negotiation. Do not select a representation from
Mono, 32 bpp, frame length, or the contents of a pixel. A deployment must
provision the session and exact channel UCI ID (UUID and label) with the
provider's encoding and order. A wrong deployment record or a provider silently
substituting same-shaped UInt32 or byte-swapped data cannot be detected by MEL.

The [GigE agreement](https://github.com/zackboll/ams-gra-gige-mel-provider/blob/a813a1e8a4ca5432a483d3fa646b03e31d295b40/docs/pixel-representation.md)
uses the same pin. Its explicit per-product `backend::float32` is IEEE 754
binary32, little endian, **no** integer significant-bit count or alignment.
Its provider checks native representation and order, then copies tight rows to
MEL. Configure it separately; this bridge does not select its product, change
its transport or invoke a provider-specific API. Big endian is a separate
agreement tested with the mock, not a GigE support claim.

See the [compiled example](../ada/tests/src/ams_mel_ir_float32_example.adb).
Pass `Image.Open` a `Float32_Agreement` and independently selected
`Expected_Order`. A mismatch with the configuration identity or expected order
raises `Constraint_Error` before attachment. The native v2 Open also verifies
the returned capability identity for this profile. Mono, one band, depth 32
(encoding width, not ADC depth or significand precision), positive dimensions,
tight nominal pitch and compatible sizes are required. Contradictions fail
Open. `AMS_MEL_IR_TIGHT_F32` is a bridge constant only. Use alignment FULL
and LITTLE or BIG, never order zero. No signature, record, symbol version,
integer profile or default changed. Rust sys and private ctypes mirror only
the constant. Neither safe binding gains acquisition support.

Each ordinary callback still checks Mono, one band, actual dimensions, 32
frame bits/pixel, registered base, displacement and signed checkout capacity.
Width is bounded before multiplying by four. The checked span is
`(height - 1) * pitch + 4 * width`, with division before multiplication to
exclude overflow. Pitch is four times the **actual** width, including for
subframes. Padded rows are only modelled by the internal layout helper;
neither padding nor a payload length is reported per frame. Reject non-tight
nominal pitch; undisclosed padding or unwritten bytes within capacity cannot
be verified. Frame offsets are sensor coordinates, not byte displacements.

## Reading and releasing frames

`Image.Receive` copies into `Full_Frame` and releases the snapshot. The copy
survives buffer reuse and closure. `Image.Acquire_Frame` dequeues from the same
FIFO and retains the actual checkout until `Image.Close`. Never race Close
with an accessor or retain a `With_Pixels` view. A held internal lease can
defer teardown across stream and Session Close. Disable preserves registrations;
drain and close leases, unregister application buffers, then close them. Use
explicit Close to observe release failures. No additional queues, owners,
callback quiescence or cancellation guarantees. Legacy receives refuse this
stream without consuming its first frame. Mono8 and agreed unsigned
Mono10/12/14/16 streams may coexist.

`Representation` reports `IEEE_Float`, order, dimensions, storage width,
byte pitch and byte span. Pixel counts remain **bytes**. `Float32_Bits` reads
four octets at one-based storage row/column, without an aligned word overlay or
floating-point evaluation. `Float32_Value` bit-casts only finite words to
`Interfaces.IEEE_Float_32`; all-ones exponents raise `Constraint_Error` before
conversion. Inspect infinities and NaN payloads as bits. No arithmetic, clipping,
calibration, swapping of stored bytes or integer conversion. Integer frames and
out-of-range indices raise `Constraint_Error`; empty or closed frames raise
`Provider_Error`. No Float16/64, packed, multiband, interleaved, stacked, GPU
or RDMA acquisition. Qualification is host-only, not physical camera validation.

## Coverage

The [task evidence](coverage/changes/ada/ir/irmel-ada-049.json) extends the
existing higher-depth monochrome carrier and ImageListener limits, not the
catalog. Both remain partial. Ada IR stays 75 complete / 7 partial / 2 missing
of 84 operations; 113 complete / 3 partial / 1 missing of 117 representations.
No new upstream operation, facet credit or exclusion. The earlier task's
decisions and source checkpoints are predecessors, not files to rewrite.
