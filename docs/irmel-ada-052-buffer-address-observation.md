# IRMEL-ADA-052 — Safe Buffer address observation

## Pinned contract audit

IR MEL commit `8d9224519f12b44e0b28815755c56a32a28d24a0`, tree
`bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`,
[`include/irmel/library/irmel-types/Buffer.h`](https://github.com/open-arsenal/ams-gra-hello-world-sk-interfaces-ir-mel/blob/8d9224519f12b44e0b28815755c56a32a28d24a0/include/irmel/library/irmel-types/Buffer.h#L27-L72),
blob `e98b1f84aa55aea128f01ee10da2d893290143b9`. The vendored header
and independently pinned declaration catalog agree on the blob identity.

| Item | Source and treatment |
|---|---|
| Original allocation capacity | The bridge fixes the size of a zero-initialized byte vector before `init(void*, size_t, int64_t)`. Its size, not the provider's reported size or the vector's reserved capacity, bounds copied storage and address observations. |
| Buffer start | `getBufferAddress() const` returns `void*`. The existing `Properties` reports equality with the original base; `Observe_Addresses` separately classifies the actual getter result and preserves a valid interior byte offset. |
| Image start | `getImageAddress() const` independently returns `void*`. The new observation classifies that value relative to the same original allocation, not relative to the provider's Buffer start. |
| Reported size | `getSize() const` returns a signed `int64_t`. Existing `Properties` preserves it verbatim, including negative values or values larger than the allocation. It is not an address bound or an image extent. |
| Initialized and reported context | `init` takes a signed `int64_t`, and `getContext() const` independently returns a signed `int64_t`. Both remain separate in `Properties`, even if they differ or are negative. The upstream description mentions an address; its declared type is not a pointer and the bridge does not reinterpret it. |

## Safe Ada contract

`AMS.MEL.IR.Buffer.Observe_Addresses` returns an ordinary, copyable
`Buffer_Addresses` value with independent `Buffer_Start` and `Image_Start`
observations: `Null_Address`, `In_Owned_Storage`, or `Outside_Owned_Storage`.
`Byte_Offset` returns the exact zero-based byte offset only for an in-storage
start; it raises `Constraint_Error` otherwise. Offset zero denotes the first
byte, and capacity minus one denotes the last. The one-past address is outside
even though an empty copied storage operation at that offset is valid. Neither
provider address is dereferenced. The native comparison checks the numeric
lower bound before subtraction and does not form `base + capacity`. This is a
location comparison for the supported flat host ABI, not a proof of pointer
provenance, address lifetime, alignment, format, stride, image length, or safe
access through the provider pointer. Outside starts retain no identity or offset.

Observations are published only when both getters and conversions succeed. An
owned observation remains a location value after ordinary Buffer closure; it
does not keep any storage, owner, or provider alive. The standalone `Host_Buffer`
remains limited. The new call refuses a closed owner, active/in-progress/uncertain
registration, or an outstanding provider shared owner. It participates in the
existing reconciliation after successful unregister but does not unregister,
retry failed provider calls, establish callback quiescence, or release a
checkout. Consumers must still externally serialize Buffer operations and
lifecycle. `Buffer_Properties`, `Properties`, `Read_Storage`, and `Write_Storage`
retain their existing behavior. Explicit `Close` and non-raising finalization
continue to retain the native graph when cleanup cannot safely proceed.

The [compiled public-only example](../ada/tests/src/ams_mel_ir_buffer_address_example.adb)
uses the production facade and synthetic mock provider under `make test-ada`.
It closes the Buffer and Session before reading the two saved offsets.

## ABI decision

The old `ams_mel_ir_buffer_get_info` record cannot carry both classifications
and offsets without changing its layout or overloading fields. One additive
`AMS_MEL_0.1` export, `ams_mel_ir_buffer_observe_addresses_v1`, writes a separate
versioned record with two `uint64_t` offsets and two `uint32_t` classifications.
The C record uses zero for inactive offsets; Ada does not expose them. No output
record bytes are written on failure. The old symbol, its 40-byte LP64 record,
all other existing export signatures, and the SONAME remain unchanged. The new
record is 24 bytes (LP64 alignment 8; offsets 0, 8, 16, 20). Python ctypes and
Rust sys mirror the C declaration and test layout only; neither safe API changes.

## Coverage decisions

On integrated main, Ada IR has 76/84 complete operations, 7 partial and 1
missing; 114/117 representations are complete. `getBufferAddress() const`
remains partial: it now preserves exact location for a bounded host subset but
does not expose generic pointer identity or storage. `getImageAddress() const`
independently remains partial: it adds the image start's host offset, not an
image span, format, layout or access right. These four native/Ada decision
updates are limit and evidence revisions only. No coverage credit changes for
release, generic Config attachment, Control detachment, ordinary or stacked
image delivery, GPU/RDMA storage, or the Rust/Python safe surfaces.

## Qualification ledger

All Buffer address fixtures are deterministic and synthetic. The C regression
compares the observation to test-provider logs of the actual getter returns;
the bridge contains no fixture dispatch. Ada tests exercise value conversion,
inactive-offset rejection, existing storage operations and ownership restrictions.
No hardware, Squall, real provider, or whole-repository TSan qualification is claimed.
