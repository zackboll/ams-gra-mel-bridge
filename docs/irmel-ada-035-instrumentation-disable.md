# IRMEL-ADA-035 — Safe Ada Instrumentation standalone Disable

## Scope

PR #281 merged at `22161e28144e130d9ccf7fdc8e6b97e7446c86fb`.
Development started from fetched main `33d3a6ff0c75ed43517a3026c0c4e5507a245edc`
(tree `d400ca65af31348b7e84cea0248ffbb561c60955`), which also contains the Rust-only
Scheduling slice #282. The open-PR and remote-branch preflight found no overlapping
Instrumentation lifecycle work. The upstream pins and vendored bytes are unchanged.

```ada
declare
   View : AMS.MEL.IR.Channel.View := AMS.MEL.IR.Instrumentation.As_Channel (Channel);
begin
   AMS.MEL.IR.Instrumentation.Enable (Channel);
   AMS.MEL.IR.Channel.Disable (View);
   AMS.MEL.IR.Instrumentation.Enable (Channel);
end;
```

The existing weak view and `ams_mel_ir_channel_disable` dispatch through the
Instrumentation adapter and the existing `disable_attached` helper to the pinned
virtual `Channel::disable()`. No typed Disable, new declaration or export, request
engine or provider abstraction is added. Python exposes the same weak common view
but no safe Disable method; Rust has common Disable but no safe Instrumentation
owner. The existing private Python ctypes and raw Rust sys bindings can dispatch
the same native operation; the compiled C regression qualifies that shared path.
Track and acquisition Image still reject standalone Disable. Instrumentation's
inherited CommsTest metadata registration and both application Buffer transitions
remain unsupported.

## Lifecycle and failure

Attached Disable is a no-op (including after a successful Disable); duplicate Enable
while Enabled is also a no-op. An actual Enable attempt moves Attached → Enabling
and owes one cleanup Disable. Enabled → Disabling consumes that obligation even if
the provider refuses or throws. Only actual provider Success publishes Attached;
all other outcomes fail the lifecycle. Re-enable starts a new cycle. Both provider
calls run outside the family mutex with a retained channel and a counted Session
graph claim. Incompatible reentry rejects during transient states. Provider outcome
publication cannot undo terminal Close. Keep the existing external serialization
of a public wrapper against its own Close; distinct weak views can race typed Close.

An actual provider Return, including an unrecognized value, is preserved separately
from bridge status. `UINT32_MAX` is the no-Return sentinel (including no-op and
exception); a local no-op does not manufacture provider Success. Provider refusal
maps to Ada `Provider_Error`. A failed standalone attempt is sticky and never
replayed by Close. If detach succeeds, Close consumes the owner but still reports
the earlier failure. Close-only Disable retains its existing retry behavior after
failed detach; its earlier failure is now reported even when a retry later disables
and detaches successfully. This is an error-reporting correction, not a retry-policy
change. Failed detach retains the synchronous owner for explicit retry or permanently
retains the orphaned deferred graph. Metadata failure survives a successful retry.
Finalization remains non-raising and is not a substitute for explicit cleanup.

## Requests, metadata and teardown

The three genuine provider futures (InstrumentationLevelCmd, KeepAlive, CommsTest)
keep independent claims. Attached still admits both common sends, capabilities and
an eligible InstrumentationReport registration. Typed submission requires Enabled.
Standalone Disable neither cancels nor completes futures; closing a request observer
does not cancel it either. Completion and metadata use independent paths. The existing
report, explicit rejection, timeout and native/provider error outcomes are unchanged.

The callback still copies Command_ID and Size as unsigned 32-bit, Timestamp_NS as
signed 64-bit nanoseconds, and Normal/Debug Priority. Its one-shot registration,
FIFO, counters and independently returned reports survive successful Disable.
Mock Enable and Disable synchronously deliver distinct reports through the actual
provider callback; the registration is not repeated on re-enable.

Metadata counts observed bridge entries, including inactive entries. After any
pre-admission pause the callback checks Active again under the leaf lock and holds
that lock across the four scalar reads and queue publication. Close acquires the
same lock, so admitted copies finish and subsequent frames do not read provider
payloads. It does not wait for unadmitted frames before detach. Bridge callback
completion uses atomic wait/notification, not a condition-variable predicate
updated outside its mutex. Admission, bridge frame accounting and the enclosing
provider invocation frame are distinct. Standalone Disable promises no quiescence.

Close publishes Closed and snapshots metadata under the lifecycle lock; it
deactivates metadata and wakes receivers outside that lock before handing deferred
cleanup to the last counted claim. A final release during the handoff leaves cleanup
to Close. Queued copies drain before stopped/failed status. Session and provider code
stay retained through channel destruction and the remaining bridge callback drain.
The native handoff fixture pauses a callback before its payload read, completes the
last request while Close is paused, and retires the original payload at detach before
releasing the callback. Test-side provider controls retain a loader reference for each
invocation, releasing it before unload assertions.

## Coverage

Only `InstrumentationChannel|ir:operation:ams::iface::irmel::Channel::disable()`
changes classification (`partial → safe_ada`). Instrumentation-specific operations
stay **2/2**, inherited **4/8 → 5/8**, total **6/10 → 7/10**. Instrumentation remains
partial for the three unsupported inherited registrations/transitions. Unique
Channel Disable remains partial (Track still lacks standalone Disable), Scheduling
remains **19/19**, unique safe Ada operations remain **66**, and production exports
remain **362**. No duplicate unique-operation credit is added.

## Qualification boundary

The tests use compiled mock providers. They do not establish real-provider or hardware
behavior, callback quiescence on Disable, or success of a subsequent real Enable.
Provider C++ ABI compatibility remains necessary. No ThreadSanitizer claim is made.
