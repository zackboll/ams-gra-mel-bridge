# IRMEL-ADA-050 — StackedImage listener foundation

## Baseline and upstream contract

Development started at refreshed `origin/main` commit
`97552e0afdca8b4d7ff0e7798a8db0b17a2b2c9a`, tree
`1c392ee73e4cc139964fa26660142d422e85d4b5` (the merge of PR #333). The
initial open-PR search found #341 (NATIVE-QA, C2 metadata), #342 (Rust
Track Disable), and #343 (Python ordinary Image checkout); none implements
this listener. This task does not change the NATIVE-QA campaign or gates.
Before delivery the branch integrated #342 at main
`51e8755f77025d5df3a5e64789675ec39d24e7ae`, tree
`87d2e78aefeee32521302c0b90b8361d05568aae`. This changed only Rust Track
Disable and its evidence, not the Ada/native inputs or listener decisions.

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

IR Ada complete operations remain **75/84** (89.29%); partial operations go
**7 → 8**, missing **2 → 1**. Listener complete operations remain **0/2**.
`onImageStack` moves from missing to partial (header delivery and Buffer
return only); `onImage` remains uncredited (pinned no-op, not a second delivery
path). No new inherited exposure is counted as a unique operation. IR Ada and
native complete representations increase **113 → 114 / 117**: all header
facets and both UCI IDs are audited separately from delivery. The Rust and
Python operation cells move from missing to raw-binding-only; no new safe
operation is credited for either language.

## Qualification ledger

Only synthetic, compiled mock-provider evidence applies to this feature.
No physical provider, Squall, or device is qualified.

| Command / profile | Measured result |
| --- | --- |
| `make test-native` (initial implementation) | 1,402/1,402 passed; the subsequent return-ring revision adds a sixth feature case. |
| Clang 19 ASan, ASan+UBSan, TSan (return-ring revision `afb13aeaed57c86960051c3c15120a6bd4a0bc9a`) | Six feature cases passed in each build, three executions per case. ASan leak detection is disabled for the intentional retention cases. |
| Compiled Ada example using the production facade (`alr -C ada/tests exec -- gprbuild -p -j8 -P ada/tests/ams_mel_tests.gpr ams_mel_ir_stack_listener_example.adb`, then run with the mock DSO path from `native/build-tests/test-providers`) | Passed independent listeners, exact header fields, ordinary/stack separation, LOS3D coexistence and owned values after shutdown. |
| `make format-ada`, `make check-ada-docs-changed` | Formatting completed; four declarations inspected, zero invalid annotations. |
| Domain Python ABI suite against the production facade | 38/38 passed, including layout, signatures and inventory. |
| `cargo test --manifest-path rust/Cargo.toml -p ams-mel-sys --test stacked_abi` | 2/2 passed against the production facade. |
| `python3 scripts/check_final_newlines.py`, `python3 scripts/check_doc_source_integrity.py`, `git diff --check origin/main` | Passed; 827 vendor files checked. |

Sanitizer configuration: separate trees, `-DAMS_MEL_BUILD_TESTS=ON`,
`CC=clang-19 CXX=clang++-19`, C/C++ flags
`-O1 -g1 -fno-omit-frame-pointer -fno-sanitize-recover=all -fsanitize=<mode>`,
`-DCMAKE_EXE_LINKER_FLAGS=--driver-mode=g++`. Build `test_ir_stack_listener`
and use `ctest --repeat until-fail:3 --output-on-failure -R '^ir_stack_listener_'`
with sanitizer halt-on-error settings. The new reentrant test delivers 71
checkouts with at most two simultaneously live, verifying reuse of the
bounded return reserve and no recursive release. Initial test iterations
rejected the mock's missing Stacked discovery and a C file's missing final
newline; both were corrected, not counted as successful runs.

The full native TSan matrix is not a feature gate or claimed here. The
inherited baseline sanitizer failures and their scope are recorded in the
[merged IRMEL-ADA-049 ledger](irmel-ada-049-float32.md); these findings are
separate from the focused StackedImage sanitizer runs above. Delivery and
pending qualification status are tracked in the PR ledger rather than
embedding this document's own commit hash.
