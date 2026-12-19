# PY-MEL-050 — Safe Python StackedImage header acquisition

Starting main: `7fcc8e226df5a2bc36f1b2cc8df1349a2813f51d`, tree
`84548d4160deb767641681ef9e7679f6e933eaef`. This is also the incorporated
main for the implementation.

`Session.open_stacked_channel_with_listener(config, queue_capacity)` installs
the native listener during attachment. `Session.open_stacked_channel(config)`
remains listener-free. Both return the same `StackedChannel` owner; neither
enables it or creates Buffers. Use the existing weak `ChannelView` and same-
Session `HostBuffer` owners. Register 1–64 Buffers while attached, explicitly
Enable, receive, then Disable, drain, unregister and close. Serialize all
channel operations, including through the views. The channel does not borrow
the Python Session. Existing common communication metadata remains independent.

`StackedChannel.receive_header(timeout_ms)` returns an immutable
`ams_mel.ir.StackFrameHeader`. Its native header is closed before publication;
the value has no native Close obligation and survives teardown. The queue
allows 1–64 headers (drop incoming on full). Zero polls; a positive uint32
timeout waits up to that bound in the native receive. Disable leaves queued
headers available, then reports `STREAM_STOPPED` on empty. The listener only
publishes after the corresponding provider Buffer return succeeds.

| Python field (C ABI order) | C ABI type | Pinned upstream getter |
| --- | --- | --- |
| `capability_id` | UCI ID | `getCapabilityId` |
| `activity_id` | UCI ID | `getActivityId` |
| `stack_id` | uint32 | `getStackId` |
| `packed_pixels_size` | uint32 | `getPackedPixelsSize` |
| `width` | uint32 | `getWidth` |
| `height` | uint32 | `getHeight` |
| `dead_pixel_mask` | uint32 | `getDeadPixelMask` |
| `platform_id` | uint16 | `getplatformId` |
| `stack_depth` | uint16 | `getStackDepth` |
| `txa_fom` | uint8 | `getTxaFOM` |
| `bit_depth` | uint8 | `getBitDepth` |
| `pixel_depth` | uint8 | `getPixelDepth` |

Both `UciId` values own all UUID bytes and the complete UTF-8 label; malformed
spans, embedded NUL and invalid UTF-8 are not published. Width and height use
the ABI/getter width; the pinned C++ fields are stored in uint16. Packed size
and dead-pixel mask are fields, not storage descriptors. Stack depth is not
band count, and the two bit depths are independent. Zero values are copied.
No pixels, addresses, layout negotiation, inference, decoding, or new
metadata family is introduced.

## Native and cross-language evidence

The pinned IR commit `8d9224519f12b44e0b28815755c56a32a28d24a0`, tree
`bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`, supplies `StackedImageChannel.h`,
`StackedImageListener.h`, `StackFrameHeader.h`, `Config.h`, `Channel.h`,
`ImageListener.h` and `Buffer.h`. Both identities reuse pinned Common `UCI_ID.h`.
The vendored headers were compared with the frozen Git evidence. The listener
is carried by `Config`, not separately registered. Ordinary `onImage` is a
no-op. `native/src/ir_stacked.cpp` implements admission, FIFO, exact Buffer
return and retention; `native/include/ams_mel/abi.h` specifies the four existing
listener/header exports. The existing C11 probes and Python ABI assertions
verify both records, all header offsets and the four signatures. No raw
declaration or production native, Ada or Rust file changes.

Ada has a safe header receive path copying the twelve fields and both labels;
its View/Close status handling differs from Python's. Rust has sys declarations
and ABI tests, not a safe StackedImage listener/header receiver. Neither prior
binding supplies Python ownership or lifecycle evidence.

## Python ownership boundary

The factory prepares an empty Python owner, diagnostics and private output
before dispatch; it checks the live Session again after preparation. Receive
does the corresponding final owner check and prepares diagnostic/record/output
storage first. A contradictory status/handle pair has no trustworthy transfer
and is not closed speculatively. With a valid transfer, a diagnostic, View or
conversion failure cannot skip the one private cleanup attempt. View and Close
are status-only. Unexpected retained/replaced output is unresolved and never
retried. A cleanup failure prevents publication; if conversion and cleanup
both fail, conversion remains primary with cleanup as its cause.

The existing StackedChannel Close state machine is not changed: it distinguishes
live Buffer-obligation refusal, logical closure, documented retained detach
failure eligible for explicit retry, and unresolved ownership. The provider's
failed-return policy retains the graph/checkout; Python does not release it
again. None of these contracts promises provider callback quiescence.

## Fixture and coverage boundaries

The existing compiled fixtures exercise FIFO, overflow, malformed/null and
reentrant delivery, listener refusal, releasing and retained attachment
rollback, and failed/throwing Buffer return. One new test-only variant,
`stack-listener:rich`, combines the existing common metadata registration with
header delivery and supplies two nonempty UTF-8 identity labels and distinct
zero/high field patterns. Existing variants did not supply both contracts
together. Native-width extremes beyond the pinned C++ storage and malformed
ABI output and cleanup paths are separately injected at the Python boundary.

The task-owned declaration record advances only the restricted listener
delivery and StackedImage profile; it audits every copied header facet. The
header representation remains partial in the coverage model because the
required nested Common `UCI_ID` representation is not independently audited
as complete for Python. No Common representation, Buffer operation, Image
acquisition profile, or unrelated declaration is promoted.
