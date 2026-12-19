# IRMEL-ADA-056B — Typed C2 detach outcomes

This is a C2 ownership slice, not new command delivery. It applies the
[IRMEL-ADA-056 contract](irmel-ada-056-detach-outcomes.md) to the existing
typed `AMS.MEL.IR.C2.Control_Channel` owner. It reuses the shared
`Detach_Result`, `Detach_Attempt`, `Detach_Observation`, `Poll` and `Wait`;
there is no C2 result type, no second observation interface, and no change to
any other channel family's lifecycle.

## Supported C2 lifecycle profiles

The single C2 owner, in every state its legacy `Close` already handles:

- Attached (never enabled) and Enabled.
- Admitted inherited common requests (KeepAlive, CommsTest, Disable, capability
  and Buffer registration claims) and C2-specific asynchronous requests (Mode,
  BIT, ConfigSet, CameraCommand, CameraProtect, Erase, Calibration, System
  track response). All share the one C2 request count.
- Existing base metadata, CommsTest, CameraProtect and calibration receivers.
- A registered application Buffer, which rejects Close as before.

## Pinned contract

Unchanged from IRMEL-ADA-056: IR MEL
[`8d9224519f12b44e0b28815755c56a32a28d24a0`](https://github.com/open-arsenal/ams-gra-hello-world-sk-interfaces-ir-mel/tree/8d9224519f12b44e0b28815755c56a32a28d24a0),
`irmel-types/Control.h` (`3f0bb20294374e37d88ea636c089d92bfab1d7a8`) declares
required `Return detachChannel(std::shared_ptr<Channel>)`, and
`irmel-types/CommonIR_MEL.h` (`0fc9bd51b6b4b08b58be85b65cd925d7d133f3a3`)
defines `Return : uint32_t` (Success=0, BadPointer=1, Fail=2, NotSupported=3,
NotImplemented=4). The C2 owner reaches `Control::detachChannel` with the same
`Channel` it attached. The names do not specify provider side effects or
retry safety.

## Observation semantics

`C2.Close_With_Result (Channel, Result, Observation)` follows `C2.Close`
exactly, but reports instead of raising for provider refusal, provider throw,
Disable failure or a registered-Buffer rejection:

| Case | `Disposition` | `Attempt` | `Cleanup` |
| --- | --- | --- | --- |
| Already closed owner | `Owner_Absent` | `Not_Attempted` | `Not_Observed` |
| Registered application Buffer | `Owner_Rejected`; admission unchanged | `Not_Attempted` | `Not_Observed` |
| Detach returned Success | `Owner_Consumed` | `Returned(0)` | `Cleanup_Succeeded`, or `Cleanup_Failed` with `Disable_Failed` |
| Detach returned any other `uint32_t` | `Owner_Retained` for explicit retry | `Returned(code)`, including `UINT32_MAX` | `Cleanup_Retained` |
| Detach threw | `Owner_Retained` | `Provider_Exception`, no Return | `Cleanup_Retained` |
| Admitted work pending | `Owner_Consumed` | `Pending`, `In_Progress`, then `Returned` or `Provider_Exception` | `Cleanup_Pending`, then terminal |
| Bridge internal failure around cleanup | unchanged | `Uncertain` | `Cleanup_Uncertain` |

Only deferral populates the initially empty observation. Close reserves it
before closing admission and hands the cell to the existing final claim under
the same C2 state mutex, so the last request cannot race the handoff. The
final claim (`finish_channel`, then `cleanup`) publishes `In_Progress` right
before `Control::detachChannel`, `Returned` or `Provider_Exception` with
`Cleanup_Pending` after it returns, and the terminal value only after the
receiver drains complete. If claim bookkeeping itself throws, the existing
emergency retention runs and the cell reports `Uncertain`, not pending.

The observation describes the identified Close attempt, never a historical
result. An explicit retry is a new attempt with a new value; the earlier
snapshot is a copy and does not change. `Poll` never waits. `Wait` blocks at
most the given milliseconds and returns the latest snapshot, which may still
be `Cleanup_Pending`. Neither they nor observation `Close` or finalization
cancel, retry, run provider code or affect cleanup. Do not wait from a
provider reentry that must return for cleanup to proceed. If admitted work
never completes, the observation can remain pending indefinitely.

## Ownership limitations

The observation owns only result values and their synchronization. It refers
to no C2 channel, channel state, Session, Control, provider library, metadata
receiver or request, so it never extends provider-resource lifetime. Terminal
snapshots stay readable after the channel, Session and provider library are
gone; the C11 regressions read them after the mock DSO unload is observed.
Keep the existing externally serialized owner contract and serialize
observation access against observation `Close`.

`Returned(0)` reports what the provider call returned. It does not establish
callback quiescence, provider destruction or unload, or Session shutdown.
`Cleanup_Succeeded` describes only this bridge teardown path.

## Existing behavior preserved

The C2 teardown order is unchanged; the result is a passive recorder threaded
through it. Legacy `ams_mel_ir_c2_close` and Ada `C2.Close` call the same
`close_c2` without a recorder and keep their diagnostics, status codes and
retention. Finalization still calls the legacy export and never raises.
Disable is still attempted at most once per enable cycle, and failure stays
sticky. Pending Mode, Return and Comms completions still report "deferred C2
cleanup failed" when the final claim cannot detach. Metadata receivers still
become Inactive and then Stopped or Failed as before. No locks, ownership
policy, attachment flags, Buffer semantics or provider interfaces changed.

The shared observation is still defined in `ir_stacked.cpp`. The private
header `native/src/internal/ir_detach_observation.hpp` exposes three helpers
that reserve, discard and publish the same cell for other families. The
StackedImage path is behaviorally untouched and its regressions are unchanged.
