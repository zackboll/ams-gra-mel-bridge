# IRMEL-ADA-056D — Typed Instrumentation detach outcomes

`AMS.MEL.IR.Instrumentation.Close_With_Result` applies the shared
[detach contract](irmel-ada-056-detach-outcomes.md) to the same typed owner as
legacy `Close`. No Instrumentation-specific result, observer, or teardown
implementation is introduced. Scope is mock-provider qualification only.

## Pinned contract and lifecycle

IR MEL commit `8d9224519f12b44e0b28815755c56a32a28d24a0` (tree
`bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`) declares
`Control::detachChannel(std::shared_ptr<Channel>)` (`Control.h` blob
`3f0bb20294374e37d88ea636c089d92bfab1d7a8`). The original attached Channel is
passed to the original Control, including after parent-first Session Close.
`Return : uint32_t` (`CommonIR_MEL.h` blob
`0fc9bd51b6b4b08b58be85b65cd925d7d133f3a3`) defines Success=0, BadPointer=1,
Fail=2, NotSupported=3, NotImplemented=4. All bits, including unknown values
and `UINT32_MAX`, are preserved; the names do not specify provider effects or
retry safety. Unlike Health, Instrumentation (`InstrumentationChannel.h` blob
`6662431fab66d516cffb78a8ae3fc28fdc0318f2`) has one family-specific future,
`send(InstrumentationLevelCmd) -> RequestFor<InstrumentationReport>`, as well
as an independent InstrumentationReport callback registration. The inherited
KeepAlive and CommsTest requests, the level command, and admitted lifecycle
calls share Instrumentation's existing request accounting. Callback delivery
does not finish any request.

Attached, Enabled and failed lifecycle states keep the legacy Close behavior.
Outstanding or in-flight application Buffer registration rejects Close before
closing admission or stopping either receiver. Instrumentation and common
CommsTest queues stop accepting new payloads and can drain queued values. Only
then does Close hand cleanup to the final admitted claim, if any. Cleanup still
disables an outstanding enable cycle, detaches, releases both provider channel
references, then drains admitted bridge callback work. If detach is refused or
throws, both receiver paths are failed and the provider graph is kept instead
of waiting for quiescence. The immediate owner can explicitly retry; a deferred
refusal or exception retains the orphan graph. A failed standalone Disable is
not repeated; an outstanding Close-only Disable obligation keeps its existing
retry behavior, and observed failure is sticky. Legacy Close and Ada's
non-raising finalizer continue to use the same lifecycle and diagnostics.

## Observations

The result separates owner disposition, attempt, aggregate cleanup, and
observed Disable failure. Already closed means no attempt; a Buffer guard means
rejected and no attempt. Immediate refusal or exception retains the owner.
Successful detach can consume it and still report failed cleanup if Disable
failed. Retrying never changes the earlier snapshot. A deferred ticket reports
`Pending`, `In_Progress` at provider entry, and exact `Returned` or
`Provider_Exception` before terminal cleanup. A bookkeeping failure can make
cleanup `Uncertain`; an empty or closed observer is `Unavailable`. A known
Return is not erased by later cleanup uncertainty.

Only deferral fills the initially empty observation. Its shared cell owns
values and synchronization, never provider, channel, Session, request, or
receiver resources. `Poll` and bounded `Wait` read that cell; timeout may
return a nonterminal snapshot. Neither reads, disposal, nor finalization
cancel or retry work. A provider reentry must not wait for its own return;
work that never finishes can leave an observer pending. Serialize owner use
as before, and serialize observer access against its Close/finalization.
Terminal data remains readable after provider teardown. Neither success nor
cleanup completion guarantees physical effects, provider unload, callback
quiescence, or Session shutdown.

## ABI and coverage

One additive export, `ams_mel_ir_instrumentation_close_with_result_v1` at
`AMS_MEL_0.1`, reuses the existing five-`uint32_t` result and opaque observation
handle. Ada imports it privately; Python ctypes and Rust sys add raw
declarations only. No change to the observation ABI or `libams_mel_c.so.0`
SONAME. The compiled Ada example uses only public operations, including
parent-first Close, refusal/retry, pending and terminal observations, and
non-cancelling observation finalization.

The [coverage record](coverage/changes/ada/ir/irmel-ada-056d.json) identifies
StackedImage, C2, Health and Instrumentation in the native and Ada
`Control::detachChannel` limitations. It stays partial. Scheduling, Track and
ordinary Image (control-only and existing acquisition profiles) still need
their own implementation and qualification. No historical record or frozen
inventory is edited.

## Qualification

Intake main was `111f16f83c82def1054195770ec60afc9e60950b`, including #360
(Health), #351 (NATIVE-QA-006) and #361 (Rust Track metadata). No PRs were open
at intake. Logs are kept outside the tree at `/tmp/irmel-ada-056d-qa/`.

The first focused Release run passed all 23 Instrumentation C11 cases and
the shared signature/layout test (24/24). Held futures and provider barriers
check phase boundaries, bounded waits, disposal, receiver coexistence, legacy
behavior, exact Return values and call counts; tests also read terminal values
after observed mock library unload.
