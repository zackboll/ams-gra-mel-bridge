# IRMEL-ADA-031 — Safe Ada Scheduling standalone Disable

## Baseline and scope

Fetched `origin/main` at `f15c87dbf139d5827d5fb6083a8c8c57cf9e6012` (tree
`4bda11208c7c5ff94f79da68a74d1b5b3bf48ae4`). GitHub confirmed that this is
the merge of PR #268 and matches the planning baseline. All five Scheduling
commands and six Scheduling-specific metadata registrations are present. The
open Scheduling PR #269 changes Rust only; open PRs #270 and #271 and the
remote Scheduling/Disable branches showed no overlapping lifecycle work.

Use `AMS.MEL.IR.Channel.Disable` with `Scheduling.As_Channel`. No typed
Disable, new ABI symbol/record, request engine, provider abstraction, or vendor
modification is needed. The view remains weak. This does not implement inherited
ChannelCommsTestRep metadata or application buffer registration/unregistration
for Scheduling, and does not change Instrumentation, Track or acquisition Image
standalone Disable eligibility.

## Lifecycle and ownership

- Attached (never enabled or already disabled) is a successful no-op. Enabled
  Disable calls the pinned `Channel::disable()` through IRMEL-ADA-019's
  `disable_attached`, without detach. Success publishes Attached and permits a
  new explicit Enable. An actual Return, even an unknown value, is preserved;
  `UINT32_MAX` means no Return was obtained. Provider exceptions cannot cross C.
- Enable and Disable claim their transient state and retain the channel and
  graph before invoking provider code without the family lock. Incompatible
  reentry refuses rather than waiting. Close is terminal and wins publication.
  Serialize operations on a shared public owner against its Close; distinct
  weak views do not require serialization with one another.
- An Enable attempt owes one Disable, including failed Enable. Standalone
  Disable consumes the obligation even on refusal or exception. Failure rejects
  new work, is not retried, and remains reportable by Close and final deferred
  cleanup even if detach succeeds. Only an uncertain synchronous detach keeps
  the owner for Close retry. An uncertain deferred detach retains the graph
  without a public owner. Finalization is non-raising.
- Close first closes admission, then stops/wakes all six streams, then either
  cleans up itself or hands cleanup to the last outstanding claim. Teardown
  cannot overtake stop publication or an admitted lifecycle call. Pending
  futures and existing callback drains retain their prior contracts. Disable
  itself does not stop, clear, reset or re-register streams, make a callback
  quiescence promise, or synthesize/cancel a request or event. Attached still
  admits common KeepAlive and CommsTest; all five typed commands require Enabled.

## Coverage and qualification boundary

Scheduling inherited `Channel::disable()` goes `partial → safe_ada`. Unique
`Channel::disable()` remains `partial` (Instrumentation and Track), unique
safe Ada operations remain **66**, and Scheduling remains `partial` overall
with **11/11** Scheduling-specific operations implemented. The reviewed
mapping and generated report are updated without changing the upstream catalog.
Qualification uses mock providers only; neither real providers nor hardware
were exercised. Successful bridge return is not evidence of physical execution,
provider callback quiescence, or guaranteed success on a subsequent Enable.
