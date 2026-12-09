# IRMEL-ADA-038 — Safe Ada Track standalone Disable

## Scope and baseline

PR #286 merged at `ab24e0f0729b14c61b2e4ea15ce3c134fa911728`. Fetched main
was `4db4c3c9e498dc04efd7060b5db290213c2bd16a` (tree
`90e06e3a46aaf03f10b09baab3e6489af661191e`), one merge ahead with only Python
Scheduling changes. No open PR or remote Track lifecycle branch overlapped this
work. The pinned `TrackChannel` virtually inherits `Channel` and declares no
separate Disable. The upstream pins and vendor bytes are unchanged.

```ada
declare
   View : AMS.MEL.IR.Channel.View := AMS.MEL.IR.Track.As_Channel (Channel);
begin
   AMS.MEL.IR.Track.Enable (Channel);
   AMS.MEL.IR.Channel.Disable (View);
   AMS.MEL.IR.Track.Enable (Channel);
end;
```

The existing weak view dispatches `ams_mel_ir_channel_disable` through the
Track adapter and `disable_attached`. No new public Ada declaration, ABI
export, request engine or provider abstraction is needed. Python's safe Track
owner has a common view but no safe Disable method; Rust has a safe common
Disable but no safe Track owner. No new language API is introduced. Existing
raw bindings dispatch the same C operation qualified by the native tests.

## Lifecycle and failure

- Attached Disable and duplicate Enabled Enable are successful local no-ops.
  Actual Enable/Disable calls publish Enabling/Disabling, take one temporary
  claim retaining the channel and Session, and call the provider without the
  lifecycle mutex. Incompatible reentry rejects immediately. Terminal Close
  wins publication. Public owners and their Close still require external
  serialization; separately owned weak views can race typed Close.
- An actual Enable attempt owes cleanup Disable even if Enable fails. Only
  actual standalone provider Success returns the owner to Attached. Every
  standalone attempt consumes its cycle; refusal or exception makes the owner
  Failed and must never be replayed. Explicit re-enable starts a new cycle.
- The existing C output distinguishes Success, Fail, NotSupported,
  NotImplemented, BadPointer and unknown numeric Return. `UINT32_MAX` means
  no Return, including local no-op and provider exception. Ada refusal raises
  `Provider_Error`. Sticky Disable failure remains reportable after detach.
- Close still attempts detach after Disable failure. Failed synchronous detach
  keeps the owner for Close retry; failed deferred detach retains the orphaned
  graph. Only a Close-only Disable obligation can be retried after failed
  detach. A subsequent successful detach does not erase the earlier cleanup
  failure. Finalization is non-raising.

## Request and metadata boundaries

TrackDataUpdate, SystemTrackDataResponse, KeepAlive and CommsTest share one
Track claim count but have independent futures and result owners. Standalone
Disable, metadata delivery and observer Close do not cancel or resolve them.
Both typed sends require Enabled; Attached still admits both common sends,
capability queries and eligible Track registration. Both typed sends drop the
temporary provider reference before worker publication or exceptional claim
release, so immediately completing futures cannot overtake channel destruction.

IRSTTrackReport, advertised CandidateObjectMessage, optional
RequestSystemTrackData and optional CandidateObjectPreProcMessage still feed
the same bounded drop-incoming FIFO in successful enqueue order. The four
owned representations, existing versioned views, nested vectors and spans,
registration order and one-shot refusal policy, and counters are unchanged.
Successful Disable leaves the receiver and accepted events intact; re-enable
does not re-register. Required and advertised refusal is fatal; for the two
optional registrations only NotSupported is non-fatal. No unregister is
invented.

Track distinguishes the provider invocation frame, the bridge callback entry,
and an admitted payload copy. All four builders recheck Active at the payload
gate, then copy outside the leaf mutex while counted. This preserves concurrent
variable-size copies and enqueue-order FIFO behavior. Deactivation closes the
gate and wakes receivers under that mutex, then waits only for admitted copies.
The final copy notifies under the same mutex; bridge frame drainage uses atomic
wait/notification after channel destruction. This is not a guarantee of
quiescence for arbitrary provider-owned invocation frames, nor does standalone
Disable establish callback quiescence.

Terminal Close publishes Closed, snapshots metadata, stops payload admission
and waits for the admitted copies outside the lifecycle lock. Only then does
it decide synchronous versus deferred cleanup. A last claim finishing before
the handoff leaves teardown to Close. Session and provider code stay retained
through provider channel destruction and the remaining bridge callback drain.
Accepted events drain before stopped or failed status. Native tests separately
pause pre-admission fixed and variable payloads until detach retires their
storage, pause a variable copy between collections, and prove channel
destruction can complete while each typed submission is still returning.

## Coverage and ABI

| Measure | Before | After |
|---|---:|---:|
| Track-specific | 6/6 | 6/6 |
| Track inherited | 4/8 | 5/8 |
| Track consumer total | 10/14 | 11/14 |
| Instrumentation consumer total | 10/10 | 10/10 |
| Scheduling consumer total | 19/19 | 19/19 |
| Unique safe Ada operations | 66 | 66 |
| Production ABI exports | 362 | 362 |

`TrackChannel|ir:operation:ams::iface::irmel::Channel::disable()` moves
`partial → safe_ada`. All seven families have a qualified standalone Disable
profile. Unique `Channel::disable()` remains `partial`: acquisition Image
still rejects that operation and has only terminal Stop. Track remains
`partial` because inherited CommsTest metadata registration and both
application Buffer operations remain unsupported.

Qualification uses compiled mock providers and deterministic fixtures, not
tracking calculations, real hardware or an operational provider. No
ThreadSanitizer claim is made.
