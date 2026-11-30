# IRMEL-ADA-032 — Scheduling inherited communications metadata

Use `AMS.MEL.IR.Scheduling.As_Channel` to obtain a weak view of a
Scheduling owner, then call `AMS.MEL.IR.Channel.Metadata.Open`. The returned
limited stream uses the existing `Receive`, `Counters`, `Is_Open` and `Close`.
No new C export, Ada entry point, payload type or request engine is involved.
The C entry points remain `ams_mel_ir_channel_comms_metadata_{open,receive,
get_counters,close}`.

## Reports, registration and delivery

| Pinned getter | Existing C field (`uint32_t`) | Existing Ada field |
| --- | --- | --- |
| `getCommandID()` | `command_id` | `Command_ID` |
| `getRequestID()` | `request_id` | `Request_ID` |

Both IDs are copied into `ams_mel_ir_channel_comms_test_report_v1` and exposed
as the owned `AMS.MEL.IR.Channel.Comms_Test_Report`. Zero, high bits, duplicate
IDs and out-of-order IDs survive. The receiving stream identifies the channel;
the report has no channel-ID field. A request's numeric selector is not a
universal channel identity. In the fixture a direct send invokes Scheduling's
callback, whereas a C2 send can route to it via the mock provider's destination
table. The bridge does not route, fabricate or correlate reports. Completing a
future does not enqueue, delivering a report does not resolve a future, and a
report cannot change an already cached future result.

Registration is explicit, legal while Attached or Enabled, and independent of
metadata capability advertisement. The attempt belongs to the typed owner,
not the view. Argument rejection, allocation failure and callback preparation
failure do not consume it. An actual provider call does, including `Fail`,
`NotSupported`, `NotImplemented`, `BadPointer`, unknown Return and exception.
Known normal Returns map as before; unknown Return and exception leave the
native Return output untouched. The bridge holds a temporary family claim,
but no Scheduling lock, across the provider call. A synchronous callback or
capability reentry is legal; reentrant duplicate registration is not. If the
provider partially installs a callback on failure, the captured queue is safe
but inactive; no stream is returned and the typed owner remains usable.

The preallocated FIFO drops the incoming report when full. Receive polls at
zero timeout, and a finite timeout does not cancel anything. Synchronous and
asynchronous provider callbacks run no Ada application code. All three
counters saturate: `Events_Received` counts callback observations, including
inactive ones; `Malformed_Or_Unsupported` counts null reports, even after
stop; `Events_Dropped_Queue_Full` counts valid incoming reports rejected by a
full active queue. Copies do not retain provider payloads.

## Shared payload admission correction

The IRMEL-ADA-017 queue previously read both getters under its leaf mutex
before checking `active`. Now callback entry is still counted separately,
but the `active` test under the leaf mutex gates both getters. A completed
deactivation excludes all subsequent reads and implies that a copy already
holding the lock has finished. This is not a wait for provider invocation
frames or for a hook paused before admission. No application/provider code is
called with that lock held: only the two pinned value getters are read. The
test-only guarded-payload fixture uses a condition-variable entry barrier and
inaccessible storage to distinguish callback entry from getter access. It
also checks the established inactive-null diagnostic and that physical
detach is reached without waiting for a blocked pre-admission callback.

## Scheduling lifetime and coexistence

The inherited queue has its own one-shot, storage, counters and stop state,
separate from ExecuteTaskAck, TaskExecutingRep, SchedCreatedRep,
UpdateTrackListResponse, TaskEvents and ScanPerformanceReport. Closing any
receiver only deactivates that receiver; there is no upstream unregister.
Receiver Close does not cancel a request. Successful standalone Disable stops
neither admissions to existing metadata streams nor admitted futures; the
registration, queue and counters survive, including delivery during Enable,
Disable, Attached and subsequent re-enable. Disable is not quiescence.

Terminal typed Close first denies new typed admission and snapshots all seven
queues. It stops and wakes them outside the Scheduling mutex, including the
leaf-mutex copy boundary, before handing physical teardown to Close itself
or the final outstanding claim. Physical cleanup runs the existing
Disable/detach sequence. The graph retains the provider through channel
destruction and the remaining bridge callback drain. Provider invocation
threads and frames outside the bridge remain the provider's responsibility.
Queued reports drain after logical Close, followed by `Stream_Stopped`, or
`Provider_Error` after cleanup failure has been published. Failed standalone
Disable remains sticky, even when detach succeeds. Failed synchronous detach
retains the owner for retry; failed deferred detach conservatively retains
the graph. Successful cleanup has no new ownership cycle.

C2 continues using its dedicated metadata registration and shared C2 queue.
Health, Image (including zero-layout control-only Image) and StackedImage
continue using the common receiver; Instrumentation and Track remain
unsupported for this operation. The Rust safe `SchedulingChannel::channel_view`
already returns a `ChannelView` whose `open_comms_metadata` delegates to native;
it can now succeed for an accepting provider. Python has no public Scheduling
owner or view; its private raw ABI can observe the adapter. No Python or Rust
interface or eligibility check was added or changed in this slice.

## Coverage and ABI

| Item | Before | After |
| --- | --- | --- |
| Scheduling-specific operations | 11/11 | 11/11 |
| Scheduling inherited operations | 5/8 | 6/8 |
| Total Scheduling consumer operations | 16/19 | 17/19 |
| Common CommsTest metadata operation, unique | partial | partial |
| Unique `safe_ada` operations | 66 | 66 |
| SchedulingChannel | partial | partial |
| Production exports | 362 | 362 |

Only the Scheduling inherited `Channel::registerMetadataCallback` overload
for `ChannelCommsTestRep` moves from `missing` to `safe_ada`. Buffer
registration and unregistration remain missing. There is no new credit for
the two-field payload or existing communications future, and no layout,
signature, symbol version or SONAME change.

## Local qualification

Planning baseline `b2096409b35eff2040efb37ef84ab5ee95373f76` (tree
`355886543211b828a6bde731e1c8d0ca3c9c4dcc`) is the merge of #273. It
already had standalone Disable and all eleven Scheduling-specific operations,
including six metadata families. There was no overlapping feature branch or
PR. Main then advanced through Python-only #275 to
`06609423bc5c19d6e6683f818e6a17742e06092c`; the feature was rebased cleanly.
The final compiled-source candidate is
`c9e238f56a642cf12a012bcb6bd77e9c7fd7132d`, tree
`447e034a0dba55a623abd78ccbead0c3f8eafe60`. The subsequent qualification
record changes only this document.

- `make test-native` (GCC 14.2 Debug), plus independent GCC Release, Clang
  19.1 Debug and Clang Release CMake trees: **1,093/1,093 each**. This
  includes all **114** common metadata tests, Scheduling metadata/lifecycle
  and command tests, and all common Disable tests. The two seven-family
  runs cover closing common and ScanPerformance receivers respectively,
  lifecycle publication to the remaining queues, both inherited requests,
  and all five Scheduling-specific futures.
- Strict C11 and C++20 with both compiler families (`-pedantic-errors
  -Wall -Wextra -Werror`) passed for the public header, changed C tests and
  changed native C++ receiver and adapter sources.
- Clang ASan/UBSan (`-fsanitize=address,undefined -shared-libsan
  -fno-sanitize-recover=all -fno-omit-frame-pointer`, leak detection enabled):
  **327/327** common metadata, common Disable, Scheduling foundation and six
  Scheduling metadata-family cases. A separate repeat of 39 parity,
  callback/Close, failed registration, deferred cleanup and ownership cases
  (`ctest --repeat until-fail:30`) passed **1,170/1,170**. The focused test
  selection does not claim full-suite sanitizer qualification; unrelated
  Scheduling command fixture corrections are tracked separately in #274.
- Release production builds in separate baseline/feature trees with tests
  off matched all **362** names, symbol types, bindings, visibility and
  versions. The `nm -D --defined-only` inventory of sorted `type name`
  pairs has SHA-256
  `994bfe62df711d0baee8e80345774a21900f39e916eee9516c55f7500ab46b9c`
  on both builds. `readelf` confirmed `AMS_MEL_0.1` and `libams_mel_c.so.0`
  unchanged; the export map is byte-identical and the ABI header only changed
  comments. The production source is identical between the earlier ABI build
  and the final candidate (the corrective commits changed only tests).
- `make format-ada`, `make check-ada-format`, `make check-ada-docs-changed`
  and `make check-ir-api-coverage` passed (zero annotation gaps and **92**
  inventory controls). Source integrity verified **825** vendor files and
  eight workflows; no vendor files changed. Reviewed evidence digests for
  the seven changed implementation/header paths, final-newline validation,
  and `git diff --check` passed.
- `make test-rust` passed on the final compiled-source candidate: **789**
  passed, **16** existing ignores, and **1,093/1,093** for its native
  prerequisite. `cargo fmt --manifest-path rust/Cargo.toml --all -- --check`
  and workspace all-target Clippy with `-D warnings` passed.
- `make test-ada`, `make check`, `alr -n -C ada build` and `alr -n -C ada/tests
  run` passed. The isolated public Ada smoke run also passed with GNAT
  16.1.0/GPRbuild 26.0.1 against Clang Debug.
- `make test-python` passed **981** tests and `compileall` with warnings
  treated as errors; its native prerequisite passed **1,093/1,093**. A
  separate Python run against the isolated Clang Debug tree also passed.
- The serial `make check` and Alire test reruns ran at
  `95b04aed7ea307826c7219c0f9f73ecbc3a27ab3`, tree
  `1482acc84bb2e5f71f193e9a704b5a1b71c91a0e`. This later record changes
  only this document; the compiled sources remain the same.

### Initial failures, not counted as passes

- Initial native Scheduling cases failed at typed Open because the mock's
  common-metadata discovery list omitted Scheduling. A first fixture edit
  targeted a later, unreachable discovery branch. The rerun with the
  actual discovery list corrected passed. A separate native build caught
  an incorrect ScanPerformance variable name in the new coexistence test.
- ASan exposed an early unload assertion in the new parity test: the
  duplicate-ID subcase closed request owners without awaiting completion,
  then the failing assertion exited with workers still live. The test now
  waits for each independent result before checking unload; the corrected
  sanitizer/normal matrix and sanitizer repetitions passed.
- The first `make test-ada` rejected four test objects that could be
  `constant` under warnings-as-errors. The corrected Ada smoke suite
  passed with GNAT 16.1.0/GPRbuild 26.0.1 against the isolated Clang Debug
  native facade and mock providers.
- The first `make test-python` failed three typed-close subcases because
  the legacy mock `common-meta-async-typed` scenario had been displaced by
  the guarded variant. The legacy scenario now uses an ordinary payload as
  before. All **24** focused Python common communications tests passed on
  the corrected mock; no Python sources or assertions changed.
- An additional Python run with the GCC Release facade failed only
  `stacked-keepalive-throw` (child `SIGABRT`); it is not counted as a pass.
  The same abort reproduced in 4 of 120 concurrent repetitions with both
  facade and provider built from the unchanged planning baseline. That
  KeepAlive path neither registers nor invokes the communications receiver.
- The first `make check` and `alr -n -C ada/tests run` inherited an explicit
  provider directory from the test launcher, which conflicted with Alire's
  crate environment. These attempts are not counted as passes. Both reruns
  passed without the conflicting environment override.
- The first local newline check caught a missing final newline in this
  document; the corrected check passed.

Qualification is against the mock provider only. No hardware, real-provider
or ThreadSanitizer qualification is claimed.

Local disposition: **READY_FOR_INDEPENDENT_REVIEW**. Hosted CI for the delivery
head and independent technical review are separate gates on PR #276. Auto-merge
is off.
