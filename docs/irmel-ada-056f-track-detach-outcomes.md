# IRMEL-ADA-056F — Typed Track detach outcomes

`AMS.MEL.IR.Track.Close_With_Result` observes the same physical teardown as
legacy `Close`. It reuses the [shared detach result and observation contract](irmel-ada-056-detach-outcomes.md).
The result separates owner disposition, detach attempt, aggregate cleanup,
and Disable failure. A provider Return preserves all 32 unsigned bits. An
exception does not have a Return. A Buffer guard reports rejection without
changing admission; an absent owner reports no attempt.

## Track lifecycle

The adapter uses the original attached Track channel and Control, including
after parent-first Session Close. An immediate detach refusal or exception
leaves the Track owner available for explicit Close retry. Unlike Scheduling,
Track retains the outstanding Close Disable obligation until successful
detach. A retry therefore repeats an owed Close Disable; any observed Close
Disable failure remains sticky across a detach retry. Standalone Disable
consumes its obligation before calling the provider and is not replayed, even
if it failed. Successful detach can consume the owner while aggregate cleanup
reports Disable failure. Legacy Close status, diagnostics and Ada finalization
still use the same path.

Logical Close stops the Track and inherited CommsTest receivers and awaits
admitted Track payload copies before permitting deferred detach. Queued
metadata remains available. TrackDataUpdate, SystemTrackDataResponse,
inherited KeepAlive and CommsTest, and temporary lifecycle calls share the
existing Track claim counter. The last admitted claim may finish this Close
attempt. Metadata delivery does not retire a request claim. Teardown still
disables when owed, detaches, releases the provider channel references, and
drains admitted callbacks. The observation can report progress before that
drain completes; it does not certify any provider-owned callback frame.

An observation owns only synchronization and result data. It neither retains
provider resources nor cancels, retries, or takes over teardown. A deferred
refusal or exception leaves the original orphan graph intentionally retained;
lost claim bookkeeping reports Uncertain and preserves the existing safety
retention. A later cleanup error does not overwrite a known Return or
exception. Polling after disposal reports Unavailable, and earlier snapshots
remain readable after owner consumption and provider unload.

## ABI and coverage scope

The only new export is `ams_mel_ir_track_close_with_result_v1@@AMS_MEL_0.1`.
Ada imports the existing result and observation layouts privately. Python
ctypes and Rust sys mirror the prototype only; neither gains a safe API.
Neither the existing ABI nor the SONAME changes.

The [task record](coverage/changes/ada/ir/irmel-ada-056f.json) advances the
native and Ada `Control::detachChannel` limitations from IRMEL-ADA-056E.
Both remain partial and mock-qualified: ordinary Image still exposes only
aggregate Close results. Existing denominator, qualification, and unrelated
operation, representation, and inherited-exposure decisions are unchanged.
No real-provider or hardware behavior, unload guarantee, or provider-wide
callback quiescence is established by these tests.
