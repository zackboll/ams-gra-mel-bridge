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
