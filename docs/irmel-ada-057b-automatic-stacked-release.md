# IRMEL-ADA-057B — Automatic StackedImage Buffer release observations

## Contract

`AMS.MEL.IR.Stacked_Image.Observe_Automatic_Releases` subscribes to a live
`Open_With_Listener` owner, with no provider call. A listener-free owner is
rejected with `Stacked release observation requires a stack listener`. One
observer may be active per listener. Its positive capacity is independent of
the header queue and the pre-existing 64-slot return reserve. The ring is
allocated at subscription and stores copied values only. `Poll` does not wait
for a release. It returns the oldest published observation, or empty, and a
cumulative count of incoming observations dropped on full or reader contention
(saturating at `Unsigned_64'Last`). Empty is not a quiescence assertion.

The observer has no reference to a channel, Session, Buffer, or provider DSO.
The callback holds only a weak queue reference. Results can be drained after
closing the channel and Session and after successful provider shutdown. Close
and non-raising finalization discard that observer's records, not provider
work. Serialize operations on each observer and subscription against channel
operations. A replacement starts empty; outcomes go to the subscriber at
publication. There is no replay, per-Buffer identity, timestamp or payload.

## Release-path audit

| Delivery path | Attribution and definitive result |
| --- | --- |
| Header accepted | `Header_Accepted`; the exact Buffer was released successfully before the header became visible. |
| Header copy rejected | `Header_Copy_Rejected` (including invalid copied text or copy failure); existing return still executed if safe. |
| Saturated header queue | `Header_Queue_Full`; release still executed. Observer saturation is independent and cannot change acceptance. |
| Inactive or mismatched source | `Inactive_Or_Mismatched`; release still executed if safe. Admission is rechecked after draining, as before. |
| Null delivery | `Null_Buffer`, `No_Operation`, no attempt; no checkout existed. |
| Reentrant or concurrent handoff | `Deferred_Return` travels with the exact reserved slot until its release call or definitive retention. Callback `Fail` is not a release outcome. |
| No safe release admission | `Unsafe_Admission`, `Uncertain`, no attempt. After executor failure, pending slots and later deliveries into the poisoned reserve report definitive no-attempt with their deferred attribution. |
| Copied header not published after release failure | `Header_Not_Published`. The first Buffer's result can still be `Released` if a different deferred Buffer caused the failure. |

The result reuses the Image release outcome and unsigned Return types and the
existing ABI result record, with explicit absence and a distinct provider
exception. The ABI cleanup field is always `Not_Observed` and has no Stacked
Ada accessor. Neither provider
refusal nor exception establishes hand-back. The first obligation's copied
result is published only when its header disposition is known; completed
deferred returns may therefore be published before that first result. Pending
work is never reported as an outcome. Reserve exhaustion still fails stop;
without live listener state there is no attributable observation.

There is still one existing release executor, one attempt per admitted slot,
no retry and no additional Buffer ownership. The provider call and successful
wrapper destruction still run unlocked. Publication uses the existing producer
lock and try-acquires only the observation queue lock; it never waits for a
consumer. Release still precedes accepted header publication. There are no
stack pixel reads or changes to registration, Disable, typed detach or graph
retention. Ordinary `StackedImageListener::onImage` is still the upstream no-op.

## ABI and completeness assessment

The only new entry points under `AMS_MEL_0.1` are
`ams_mel_ir_stacked_release_observer_open_v1`,
`ams_mel_ir_stacked_release_observer_poll_v1` and
`ams_mel_ir_stacked_release_observer_close_v1`. The v1 event nests the
unchanged release-result record (24 bytes, alignment 4, offsets 0/4/8 on the
qualified host). Python ctypes and Rust sys mirror only the raw ABI; no safe
observer API is added in either language.

The pinned `Buffer.h` requires the Buffer supplied by an image callback to be
returned for reuse. This is a checkout obligation, not a general operation on
a standalone `Host_Buffer`. The explicit Frame_Lease and Checkout_Lease paths
are qualified by 053; 057A covers automatic ordinary Image copies, rejected and
drained deliveries, snapshot cleanup and finalization; this task closes the
Stacked header attribution gap. Bounded observation is not a receipt for every
checkout, and keeping it disabled does not remove a release obligation.

The supported-profile contract is exercised for validated ordinary host frames,
opaque control-only Image checkout and registered Stacked headers. Keep native
and Ada **partial** for the pinned declaration: there is no established safe
callback checkout/reuse contract for the remaining acquisition profiles
(for example packed or multiband frames and provider GPU/RDMA storage), nor a
guarantee of safe admission of a genuine checkout across unproven registration
or teardown transitions. A refusal/exception is not permission to retry, and
the permanent retention branch is not a successful hand-back. The missing
contract is safe acquisition and hand-back of those actual provider callback
handles, not arbitrary release of host allocations or adding a lossless log.
No other classifications, denominators or exclusions change.

## Qualification

Qualification uses deterministic mock providers, not Squall or hardware.
Independent manual review should check slot attribution across the release
executor, and verify no new observer dependency in the teardown predicates.