# IRMEL-ADA-050 — StackedImage listener foundation

## Baseline and upstream contract

Development started at refreshed `origin/main` commit
`97552e0afdca8b4d7ff0e7798a8db0b17a2b2c9a`, tree
`1c392ee73e4cc139964fa26660142d422e85d4b5` (the merge of PR #333). The
initial open-PR search found #341 (NATIVE-QA, C2 metadata), #342 (Rust
Track Disable), and #343 (Python ordinary Image checkout); none implements
this listener. This task does not change the NATIVE-QA campaign or gates.

`StackedImageListener.h` and `StackFrameHeader.h` are copied byte-for-byte
from pinned IR commit `8d9224519f12b44e0b28815755c56a32a28d24a0`, tree
`bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`. They are checked against the
frozen Git evidence without rewriting the historical presence inventory.
`Config::getImgLstnr()` carries the listener at attachment; the pin has no
standalone listener registration or generic stack-acquisition capability
negotiation. `StackedImageListener::onImage` is inherited unchanged (an
ordinary Image no-op), and never publishes a stack event.

## Safe surface and boundaries

Use `AMS.MEL.IR.Stacked_Image.Open_With_Listener`, the existing common
`Register_Buffer`, and typed `Enable`. `Receive_Header` polls or waits for
owned `Stack_Header` values. Use common `Disable` and `Unregister_Buffer`
before closing Buffers and the channel. The [compiled Ada example](../ada/tests/src/ams_mel_ir_stack_listener_example.adb)
uses a separate mock provider, two independent listener attachments, and
LOS3D metadata on the first attachment. `Open` still installs no listener.

All twelve header getters are represented. Both IDs preserve UUID bytes and
UTF-8 labels; an empty label is distinct from a nonempty one. Width and height
use the getter's unsigned 32-bit type, although the pinned backing storage
is 16-bit. TXA FOM, bit depths, packed size and dead-pixel mask are forwarded,
not normalized, applied or used to infer the payload length. No public getter
provides a per-frame offset, stride, endianness, plane layout, timestamp, or
storage discriminator. No stack pixel bytes are read or exposed by the
listener, including packed, integer, float, device and RDMA representations.
The separate host Buffer contract remains byte-storage bookkeeping, not a
stack decoding API. This task does not change ordinary Mono8/10/12/14/16 or
Float32 acquisition.

There is a per-channel FIFO of 1–64 headers. On full, malformed, or reentrant
delivery, no new header is published. Accepted headers become visible only
after successful return of the exact provider Buffer; no provider data or
memory address survives in the result. Disable closes admission; already
queued headers can drain. Consumer lifecycle/use is externally serialized,
including operations through the common view. The listener permits up to 64
registered Buffers. It holds the exact checkout before release, without
holding a bridge mutex across provider code. Concurrent or reentrant returns
transfer ownership to the running return executor. Failed or throwing release
is not retried and retains the provider graph and checkout; excess outstanding
checkouts beyond the finite emergency reserve fail-stop. These are ownership
rules, not claims of provider callback quiescence or hardware support.

Four additive C symbols remain under `AMS_MEL_0.1`: `ams_mel_ir_stacked_open_listener`,
`ams_mel_ir_stacked_receive_header`, `ams_mel_ir_stack_header_view`, and
`ams_mel_ir_stack_header_close`. Python and Rust have raw mirrors only.

## Coverage

IR Ada complete operations remain **75/84**. `onImageStack` moves from missing
to partial (header delivery and Buffer return only); `onImage` remains
uncredited (pinned no-op, not a second delivery path). StackedImageListener
therefore remains short of complete. No new inherited exposure is counted as
a unique operation. Header representation is audited separately from delivery.

## Qualification ledger

Only synthetic, compiled mock-provider evidence applies to this feature.
No physical provider, Squall, or device is qualified.
