# RUST-IR-054 — Safe Rust C2 and Health detach outcomes

`ControlChannel::close_with_result(&mut self)` and
`HealthStatusChannel::close_with_result(&mut self)` extend the existing owners
without changing `close()` or `Drop`. Both return the shared
`(DetachResult, DetachObservation)` introduced by
[RUST-IR-053](rust-ir-053-track-detach-outcomes.md). They use the existing v1
native Close exports; the native adapter, provider fixtures and Rust sys
declarations are unchanged.

## Ownership and cleanup

| Native outcome | Safe Rust behavior |
| --- | --- |
| Already closed | `Absent / NotAttempted / NotObserved`; no replay. |
| Registered application Buffer | `Rejected / NotAttempted / NotObserved`; preserve the original owner and admission. |
| Immediate detach refusal or exception with retained cleanup | Preserve only the unchanged original slot for explicit Close retry. Refusal preserves the exact `u32`; exception carries no Return. |
| Successful immediate detach | `Consumed / Returned(0)`; cleanup may still report a sticky Disable failure. |
| Deferred Close | `Consumed / Pending` with a live observation. Refusal or exception can retain the native graph, but never returns a public owner for retry. |
| Uncertainty | Preserve the reported attempt and disposition, but disarm the safe owner. Never reconstruct it from an unexpected pointer. |

The common private slot helper checks the native status, owner slot, result and
observation together. A pre-admission `INTERNAL_ERROR` with untouched slots
(e.g. observation reservation failure) leaves the original owner usable. An
inconsistent output returns a protocol error, with the channel slot disarmed.
The shared decoder now permits `NotAttempted / Uncertain` for a retained C2
snapshot: C2 can fail internally before recording a detach attempt. The Close
helper does not accept that combination for Health or Track. It also distinguishes
Health's consumed immediate uncertainty without a ticket from Track's uncertain
ticket profile. The helper never retries or waits; legacy Close and Drop still
dispatch as before.

### Family-specific behavior

- **C2** uses the original Control/attachment after parent-first Session Close.
  It stops admission and defers physical cleanup behind the existing shared C2
  claim count (inherited and C2-specific requests). Base and optional receivers
  keep their native retirement behavior; cleanup releases the channel before
  waiting for in-flight callbacks on the receiver paths that drain. A deferred
  first snapshot has a clear Disable flag; the flag can become sticky in later
  snapshots. See the [native C2 contract](irmel-ada-056b-c2-detach-outcomes.md).
- **Health** also uses the original attachment. Inherited requests and admitted
  registrations can defer cleanup. Close stops LFStatus and common CommsTest
  admission and deactivates base and NUC reception; cleanup waits for an admitted
  LFStatus copy before Disable and detach. Successful detach releases the
  provider channel before the remaining bridge receiver drains. A refusal or
  exception fails the receivers without waiting for a callback that may still
  depend on the live channel. The initial pending snapshot can already report a
  sticky standalone Disable failure. See the
  [native Health contract](irmel-ada-056c-health-detach-outcomes.md).
- For both, native Close may repeat a still-owed Close Disable on explicit retry;
  a failed standalone Disable has already consumed that cycle's obligation and
  is not replayed. A nonzero `Return` or a provider exception does not establish
  that a retry is safe for an arbitrary provider; the Rust slot is kept only
  when this native owner authorizes it.

An observation owns only snapshot data and synchronization. `poll()` reads
without waiting for provider work; `wait(timeout_ms)` may return an incomplete
snapshot, including a known Return before cleanup is terminal. Observation Close
and Drop do not cancel or retry anything. Do not wait from provider reentry that
must return for cleanup to proceed. Uncompleted work may leave an observation
pending indefinitely. A terminal snapshot remains readable after successful
shutdown; neither provider Return nor cleanup alone guarantees callback
quiescence, DSO unload, Session shutdown or hardware state.

The [unsafe-forbidden example](../rust/ams-mel-ir/examples/c2_health_detach.rs)
uses existing synthetic profiles to exercise deferred Close and post-shutdown
observation in both families.

## Coverage and qualification boundary

The [append-only record](coverage/changes/rust/ir/rust-ir-054.json) updates
only the Rust `Control::detachChannel` limitation. The decision remains
`partial / mock_profile`. Track, C2 and Health have qualified typed outcomes
on their original attachments. Instrumentation, Scheduling, Image and
StackedImage typed outcomes, arbitrary Control/channel pairing, open rollback,
automatic Buffer-return observers, outbound Track, and real providers and
hardware remain out of scope. No representation or operation promotion,
denominator or exclusion change is requested.