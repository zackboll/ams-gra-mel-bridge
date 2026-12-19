# IRMEL-ADA-056C — Typed Health detach outcomes

`AMS.MEL.IR.Health_Status.Close_With_Result` extends the existing Health
owner. It uses the [shared StackedImage contract](irmel-ada-056-detach-outcomes.md)
and the [C2 extension](irmel-ada-056b-c2-detach-outcomes.md), with no new
result type, observer interface, synchronization implementation, attachment
profile, or Health report semantics.

## Pinned contract and lifecycle

The IR MEL pin is `8d9224519f12b44e0b28815755c56a32a28d24a0` (tree
`bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`). `Control.h` (blob
`3f0bb20294374e37d88ea636c089d92bfab1d7a8`) declares required
`Return detachChannel(std::shared_ptr<Channel>)`. Health uses the original
base shared owner and Control from attachment. `CommonIR_MEL.h` (blob
`0fc9bd51b6b4b08b58be85b65cd925d7d133f3a3`) defines `Return : uint32_t`:
Success=0, BadPointer=1, Fail=2, NotSupported=3, NotImplemented=4. These values
do not define physical side effects or retry safety. See the
[Control audit](irmel-ada-054-control-contract.md) and the
[completeness audit](irmel-ada-055-completeness-audit.md).

The single typed Health profile covers Attached and Enabled owners, failed
lifecycle transitions, parent-first Session closure, inherited common requests,
and Health report receivers. The pinned `HealthStatusChannel` adds report
registrations, not future-returning requests: inherited KeepAlive and CommsTest
use the common future engine. In particular LFStatus registration holds a
Health claim across the unlocked provider call and can defer cleanup during
provider reentry. Report delivery is not a request completion.

Health Close stops LFStatus and CommsTest receive admission under its state
lock, then deactivates base and NUC receivers. Cleanup waits for an admitted
LFStatus copy before provider Disable and detach. On success it releases the
typed and base provider channel references, then drains Health's base, LFStatus,
NUC and CommsTest bridge receiver state. Refusal or throw marks the receivers
failed without waiting for a callback that may still depend on the live channel.
The immediate owner can explicitly retry; deferred refusal/throw retains the
orphan graph. The existing Disable obligation and recorded failure are separate
from detach. The registration guard, legacy Close diagnostics/statuses and
non-raising finalization are preserved.

## Snapshots and observation ownership

| Situation | Owner disposition | Detach attempt | Aggregate cleanup |
| --- | --- | --- | --- |
| Empty owner | `Owner_Absent` | `Not_Attempted` | `Not_Observed` |
| Registered Buffer | `Owner_Rejected` | `Not_Attempted` | `Not_Observed` |
| Immediate success | `Owner_Consumed` | `Returned(0)` | `Cleanup_Succeeded`, or `Cleanup_Failed` with failed Disable |
| Immediate refusal or throw | `Owner_Retained` | Exact `Returned(code)` or `Provider_Exception` without a Return | `Cleanup_Retained` |
| Admitted work still holds a claim | `Owner_Consumed` | `Pending`, then `In_Progress` on provider entry | `Cleanup_Pending` |
| Deferred provider returns/throws | `Owner_Consumed` | Exact `Returned(code)` or `Provider_Exception` | May still be `Cleanup_Pending`; terminal success, failure or retention follows |
| Bridge cannot reliably attribute cleanup | Independent of attempt | `Uncertain` when no reliable attempt outcome exists | `Cleanup_Uncertain` |
| Empty/closed observation | `Owner_Unknown` | `Unavailable` | `Not_Observed` |

Unknown codes, including `UINT32_MAX`, are not absence sentinels. A retry
creates a new snapshot and cannot overwrite a previous attempt. The observation
slot must be empty, and the bridge reserves a deferred ticket before closing
admission. The final claim obtains the cell under the Health mutex. The cell
owns only values and synchronization; it contains no pointer back to the
provider graph. `Poll`, bounded `Wait`, observer Close and finalization do not
run, cancel or retry provider work. An expired wait returns the latest snapshot;
if admitted work never finishes, the observation may remain pending. Do not
wait from provider reentry that must itself return for cleanup to proceed.
If result publication itself is unavailable, the cell can retain its last
snapshot; publication does not interrupt teardown. Continue to externally
serialize owner use and serialize observation access against observer closure.

`Returned(0)` reports the provider's answer, not callback quiescence, shutdown,
library unload, or hardware state. This task qualifies only synthetic mocks.

## ABI and coverage boundaries

The only new production export is `ams_mel_ir_health_close_with_result_v1`
at `AMS_MEL_0.1`, using the existing five-`uint32_t` record and observation
handle. SONAME remains `libams_mel_c.so.0`. Python ctypes and Rust sys mirror
the signature; there are no new Python or safe Rust operations.

The [task record](coverage/changes/ada/ir/irmel-ada-056c.json) keeps native
and Ada `Control::detachChannel` partial and identifies the StackedImage,
C2 and Health typed paths. It joins the competing mock-provider source tips
from #357 and #358 without modifying their records. Instrumentation,
Scheduling, Track and ordinary Image (including control-only and acquisition
profiles) remain to be implemented and independently qualified. No operation,
representation, exposure, denominator, exclusion or qualification promotion
is claimed.
