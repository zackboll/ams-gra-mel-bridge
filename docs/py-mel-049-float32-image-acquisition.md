# PY-MEL-049 — Safe Python-owned Float32 Image acquisition

Starting main: `0b90cc0f24cb48fd41ff0d89b03cec36b1b3e983` (PR #352), tree
`18b9d5933ffe79abac3a966238ed16a7b2c2f904`.

## Contract and implementation boundary

The existing `Session.open_image_stream_with_agreement` and
`ImageStream.receive_representation_snapshot` accept `PixelStorageProfile.TIGHT_F32`
with depth 32, `FULL`, and explicit `LITTLE` or `BIG`. Depth 32 describes the
IEEE 754 binary32 encoding width, not significand precision. This is a
single-band `MONO` host-memory profile: every pixel takes four bytes; pitch
and payload length use the actual width and height. No ABI layout, export,
default, owner hierarchy, or public method signature changes.

The pinned IR MEL headers (`8d9224519f12b44e0b28815755c56a32a28d24a0`)
expose format, dimensions, band count, depth and nominal capability pitch,
not a scalar encoding tag or byte order. Native v2 additionally checks the
Float32 capability channel identity and advertised pitch and capacities.
On delivery it checks the actual frame layout and registered buffer span.
Python checks all four descriptor fields against the explicit agreement,
requires exact tight pitch and payload size, and uses the existing checked
span and complete metadata copy. Neither layer can detect a provider that
silently substitutes another same-shaped encoding or byte order.

The snapshot owns exact bytes: no decoding, swapping, scaling, normalization,
or NaN canonicalization. Both unversioned receives refuse an explicit
Float32 stream without dequeuing. Start is explicit; Stop drains the FIFO;
poll and timeout semantics are unchanged. Callers serialize Image operations
externally. Control-only Images cannot acquire pixels; metadata and opaque
checkout retain their separate contracts. The native snapshot is closed once
before publication, and a failed close is not retried. A copy exception takes
precedence over a simultaneous close failure. The resulting value has no Close
obligation and survives Image, Session and provider closure.

No ImageStack/StackedImage, multiband, packed or arbitrary-stride layouts,
rendering, arithmetic, calibration, sensor-specific processing, borrowed
pixel views, numerical decoding API, or real-provider/hardware qualification.
Unrelated native sanitizer work is out of scope.

## Evidence scope

The existing compiled mock provides both orders, exact signed-zero, finite,
subnormal, infinity and distinct quiet NaN payloads, application and internal
checkouts, metadata coexistence, a narrower actual frame, and refusal cases.
Python boundary fixtures cover malformed descriptors and spans, copied nonempty
metadata collections, signaling NaN bytes, and ownership/error precedence.
There are no new mock fixtures. The corresponding Ada value decoders are not
used by Python. The example is `python/examples/image_float32_snapshot.py`;
run with the compiled mock, using `--byte-order little` or `--byte-order big`.

The only coverage decision extended is Python IR's `Higher-bit-depth
monochrome` acquisition profile; it remains `partial / mock_profile`. The
existing integer evidence remains applicable. No upstream representation
declaration gets credit for being carried by the shared route.
