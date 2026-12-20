# IRMEL-ADA-056E — Typed Scheduling detach outcomes

`AMS.MEL.IR.Scheduling.Close_With_Result` observes the same teardown as legacy
`Close`. It reuses the [shared detach contract](irmel-ada-056-detach-outcomes.md)
and its Ada `Detach_Result`, `Detach_Attempt`, `Detach_Observation`, `Poll`, and
`Wait`. Qualification is mock-provider only.

## Pinned contract and supported profiles

IR MEL commit `8d9224519f12b44e0b28815755c56a32a28d24a0` (tree
`bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`) declares
`Control::detachChannel(std::shared_ptr<Channel>)` in `Control.h` (blob
`3f0bb20294374e37d88ea636c089d92bfab1d7a8`). The bridge passes the original
attached Channel to the original Control, including after parent-first Session
Close. `Return : uint32_t` in `CommonIR_MEL.h` (blob
`0fc9bd51b6b4b08b58be85b65cd925d7d133f3a3`) defines Success=0, BadPointer=1,
Fail=2, NotSupported=3 and NotImplemented=4. Every bit of a Return is preserved,
including `UINT32_MAX`; a thrown exception has no Return. The enum names do not
prove provider side effects or retry safety.

The pinned `@RequiredIfIRSTTrackTasking` `SchedulingChannel.h` (blob
`f11932ac09f2644aa47b00ed7623bb3b8ca9ddf2`) virtually inherits Channel.
The existing typed attachment requires advertised Scheduling capability, a
Scheduling concrete cast, and Scheduling capability on the returned channel.
The bridge supplies no image listener and both attachment flags remain false.
Attached, Enabled, and failed lifecycle paths use the same Close policy as
before. Failure to validate an attachment still uses the original rollback.

Inherited KeepAlive and CommsTest, four `exec` futures (AbortTask,
IRSTStareTask, IRSTScanTask, IRSTTrackTask), `send(PrioritizedTrackListCmd)`
(`RequestFor<TrackListResponse>`), and admitted Enable and Disable all use the
same Scheduling claim counter. Logical Close blocks new claims; the last
admitted claim may perform cleanup. Metadata delivery never retires a claim.
Outstanding Buffer registration obligations or in-flight Buffer operations
reject Close before changing admission or stopping receivers.

Logical Close stops the six independent Scheduling receivers (ExecuteTaskAck,
TaskExecutingRep, SchedCreatedRep, UpdateTrackListResponse, TaskEvents,
ScanPerformanceReport) and the inherited CommsTest receiver. Already queued
values can drain. Physical cleanup preserves Scheduling's existing ordering:
drain admitted payload reads for SchedCreated, UpdateTrackList, TaskEvents and
ScanPerformance; attempt any outstanding Disable; detach; release the two
provider channel references; drain admitted ExecuteTaskAck, TaskExecuting and
CommsTest work. On refusal/exception, receiver failure and graph retention
remain unchanged. A synchronous refusal leaves an owner for explicit retry;
deferred refusal retains the orphan graph. Scheduling consumes the Close-only
Disable obligation before provider entry, so retry never repeats Disable or
replays its outcome. An earlier standalone Disable failure remains observable
as before. Successful detach consumes the owner even if that attempt's
aggregate cleanup reports failed Disable. The non-raising finalizer still
uses legacy Close.

## Ownership and limits

The snapshot independently describes disposition, attempt, aggregate cleanup
and observed Disable failure. A deferred ticket can report Pending, In_Progress,
a known Return or exception before cleanup finishes, and terminal cleanup.
Loss of provable claim bookkeeping makes cleanup Uncertain, including when
that loss precedes the handoff. A known Return is not erased by later cleanup
uncertainty. Empty or disposed observations report Unavailable. Earlier
snapshots are values and never change as a result of retry or completion.

The ticket owns result data and synchronization only; it owns no provider,
Session, channel, request or receiver. Polling, bounded waiting, disposal and
finalization neither cancel nor retry work. A wait may expire with nonterminal
data. Serialize owner use as before and observer access against observation
Close/finalization. Do not wait from a provider call that itself defers the
work. A never-completing claim can leave a ticket pending. Terminal data can
outlive provider teardown, but does not attest physical effects, provider
unload, callback quiescence or runtime shutdown.

## ABI and coverage

One additive C entry point, `ams_mel_ir_scheduling_close_with_result_v1`, uses
the existing `AMS_MEL_0.1` symbol version, detach record and observation
handle. Ada imports it privately; Python ctypes and Rust sys mirror it
without adding safe Python or Rust operations. The SONAME and existing
record layouts and signatures are unchanged.

The native and Ada `Control::detachChannel` decisions stay partial with
mock-profile qualification. The observed families are StackedImage, C2,
Health, Instrumentation and Scheduling. Track and ordinary Image remain
aggregate-only and are outside this task. No attachment, payload or command
semantics are expanded.
