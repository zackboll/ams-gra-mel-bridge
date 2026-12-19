# PY-MEL-050 — Safe Python StackedImage header acquisition

Starting main: `7fcc8e226df5a2bc36f1b2cc8df1349a2813f51d`, tree
`84548d4160deb767641681ef9e7679f6e933eaef`. Incorporated main (ordinary merge,
PR #356 IRMEL-ADA-056): `4dc0e5ba7b38e0f10fe705d2c61c3bf657310666`, tree
`ab1121d06dfcb063c04a1bedca7a6fd02fc78aa4`. Qualified implementation:
`d86f816c51f7014e1c7656b0c1ea7fbc3df63314`, tree
`6292fa63973e1c644eeb32601544edcad3c58fa2`.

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

## Qualification — frozen implementation

Linux x86-64; GCC/GNAT 14.2.0, Clang 19.1.7, Python 3.13.5, Rust 1.98.1,
Alire 2.1.1. Logs, exit markers, exact commands and driver scripts are under
`/tmp/py-mel-050.rS9yRB` (`logs/` for the qualified candidate, `round1/` for
the pre-merge campaign). Changed implementation: `python/ams_mel/_stacked.py`,
`_session.py` and `ir.py`. Tests: `test_ir_stacked_headers.py`, one surface
assertion in `test_ir_stacked_foundation.py`, the Python reference regression
and the test-only mock variant. Also the workflows page, the example, this note
and one coverage record. Production native, Ada and Rust sources, raw ctypes,
vendored headers, pins and CI are unchanged.

### Focused evidence and negative controls

Compiled mock (`test_ir_stacked_headers.StackedHeaderTests`): capacity 1 and 64
with exact config/identity forwarding (`lifecycle051:stacked-listener:success`),
one attachment, no implicit Enable or Buffer registration; refusal and rollback
(`stacked-not-advertised`, `stacked-attach-null`, `stack-listener-refused`,
releasing `stacked-wrong-concrete`); every field and both labels including
non-ASCII, uint8/uint16/uint32 extremes, zeros, independent bit/pixel depth and
two distinct headers (`stack-listener:rich`); poll, bounded timeout, FIFO,
full-queue drop, Disable/drain/`STREAM_STOPPED`, the native 64-Buffer limit
and Enabled registration refusal (`stack-listener-thread:fifo`, `:rich`);
malformed, reentrant and overflow delivery publish no extra header; Buffer
release precedes publication; common metadata coexists and is not consumed;
headers survive header, channel and Session Close and provider unload.
Retained provider graphs (`stack-listener:fail`, `:throw`,
`stacked-open-detach-fail`) run in isolated subprocesses and are never released
by Python. **Injected private boundary** fixtures
(`StackedHeaderBoundaryTests`): reentrant Session/channel closure, construction
failure before dispatch, contradictory status/handle pairs (no Close), malformed
diagnostics, View failure, null/overflow/oversized/NUL label spans, invalid
UTF-8, values beyond the mock's uint16 storage, constructor failure with and
without cleanup failure, and failed, retained or replaced header Close.

Five isolated mutations of disposable package copies (`mutations.py`) each
passed their control and failed as mutant: an omitted field (dead-pixel mask),
incorrect label copy, missing header Close, and missing final Session and
channel ownership checks. The repository never contained mutated code.

### Gates on the qualified implementation

| Command | Result |
| --- | --- |
| `CTEST_PARALLEL_LEVEL=6 make check` | Exit 0; build isolation, 22 shutdown and 1506 native CTests, Ada format/tests, newlines, whitespace |
| `make -o test-native test-python` | Exit 0; 1501 tests and package bytecode |
| `CARGO_BUILD_JOBS=8 make -o test-native test-rust` | Exit 0; 1178 passed, 19 ignored |
| `alr -n -C ada build`; `alr -n -C ada/tests run` | Exit 0 / 0 |
| `python3 -W error -m compileall -q python/ams_mel python/tests python/examples` | Exit 0 |
| `make test-policy` (includes `check-mel-api-coverage` and `check-ir-api-coverage`) | Exit 0 |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta`; `make generate-mel-api-coverage` | Exit 0 / 0 |
| `scripts/check_doc_source_integrity.py`; `scripts/check_final_newlines.py`; `git diff --check`; clean tree | Exit 0 each |
| Pinned docs build (GNAT 16.1.0, GNATdoc 26.0.0, enhancer 0.1.8) and standalone manifest verify | Exit 0 / 0; manifest `d05f5f2109e6d7698ff111656d409e065b08f41ee2912b5c2d7babffec23f7a6` |
| `scripts/qualify_python_reference.py` against the Release candidate library | Exit 0; 71 sources, 302 public module exports |

Sanitizers: separate Clang 19 Debug/Ninja tree, `-fsanitize=address,undefined
-fno-sanitize-recover=all -shared-libasan`, no suppressions. Leak-enabled
releasing lanes passed: native listener contracts 5/5, 19 Python tests and the
example. Leak detection was disabled only for retained-ownership lanes: native
`:fail`/`:throw` 2/2 and the Python retained-subprocess test.

Production ABI: main and candidate were independently configured with
`-DAMS_MEL_BUILD_TESTS=OFF -DCMAKE_BUILD_TYPE=Release`. The binaries are
byte-identical (SHA-256 `dad5b653aed0a30458868de1d030d26d5eb8cf3ddad49cada1f132e43b3fc9b6`)
with 390 `AMS_MEL_0.1` functions matching the export map, SONAME
`libams_mel_c.so.0`, unchanged NEEDED entries, no RPATH/RUNPATH and no test
exports.

### Coverage delta (against `4dc0e5b`)

Only Python layer cells change: `onImageStack` raw_binding_only → partial
(mock_profile); `StackFrameHeader` missing → partial (mock_profile, 25 facets);
the StackedImage acquisition limitation broadens within partial; and the
derived `StackedImageListener` interface roll-up becomes partial. Complete
counts are unchanged: IR operations 64/84, inherited 38/56, representations
13/117, interfaces 1/12, acquisition profiles 2/10; pooled operations 66/311,
representations 18/320. No denominators, exclusions, qualifications on other
layers, or unrelated regressions change.

### Main reconciliation and preserved failures

The first campaign on `7b146dc` (logs in `round1/`) failed `make check` and the
final-newline gate because three new files lacked final newlines; this was
corrected. Main then advanced to `4dc0e5b` (typed StackedImage detach
observations, three new exports and a mock change). After the ordinary merge,
only the coverage checkpoint for `native/tests/mock_provider.cpp` needed a new
predecessor; the cited listener/header native units are unchanged. Every gate
was rerun on the merged candidate rather than reusing pre-merge evidence.

During the focused regression run, `test_stacked_keepalive_throw` (subprocess
SIGABRT) and `test_mono8_versioned_and_legacy_keep_one_fifo` (unknown image
type instead of `TIMEOUT`) failed intermittently. Both reproduced on unchanged
`7fcc8e2` Python sources with an independently built main facade and mock
(`baseline-independent.log`). Neither is corrected here; the full Python gate
passed on the qualified candidate without changing those tests.

### Limitations

Mock-provider qualification only: no real provider, Squall or hardware. No
stack pixel acquisition, decoding, layout interpretation, multiband, or new
listener machinery. No callback quiescence, implicit unregistration or physical
teardown is promised. Complete header representation credit awaits a Common
`UCI_ID` audit.
