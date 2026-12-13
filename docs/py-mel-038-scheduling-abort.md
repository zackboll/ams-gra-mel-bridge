# PY-MEL-038 — Safe Python Scheduling AbortTask binding

`SchedulingChannel.exec_abort(info)` exposes only the published
`SchedulingChannel::exec(AbortTask)` overload. Scheduling-specific Python
interface coverage advances from **6/11 to 7/11**. The six Scheduling metadata
receivers remain **6/6**; the inherited communications receiver is unchanged
and is not counted among those six. Stare, Scan, Track and PrioritizedTrackList
commands are outside this slice. There is no scheduling algorithm, physical
sensor behavior or real-provider qualification.

## Value and ABI mapping

`ams_mel` and `ams_mel.ir` export the same `SchedulingTaskInfo` frozen owned
dataclass and `TaskListAction` enum. The fields match the pinned `TaskInfo.h`,
`CommonIR_MEL.h`, `ams_mel_ir_task_info_v1`, and the existing Rust/Ada mapping:

| Python and C field | Published getter | Exact domain |
| --- | --- | --- |
| `system_time_ns` | `getSystemTime` | signed 64-bit nanosecond count |
| `request_id` | `getReqId` | unsigned 32-bit integer |
| `action` | `getAction` | `NORMAL=0`, `NEXT=1`, `IMMEDIATE=2`, `ABORT=3` |
| `precedence_within_priority` | `getPrecedenceWithinPriority` | unsigned 32-bit integer |
| `priority` | `getPriority` | unsigned 32-bit integer |

All five fields are explicit. There is no inferred epoch, identifier correlation
or priority normalization. The overload does not rewrite or require the `ABORT`
action. Construction and marshaling both validate the same fields; numeric fields
require plain Python integers (no Boolean or enum substitution), and the action
requires a member of the canonical enum. Marshaling validates a snapshot and passes
it through private `IrTaskInfoV1` to the existing `ams_mel_ir_scheduling_exec_abort`.
The compiled C11 check verifies the exact signature and the LP64 record layout:
size 24, alignment 8, and offsets 0, 8, 12, 16, 20. No raw declarations, provider
code, native exports or shared request-engine behavior change.

## Submission and observation

Native admission requires Enabled; Python does not enable implicitly. Serialize
operations and closure on the same owner. The Python request and output storage
are prepared before dispatch, and the channel is checked again after diagnostic
and argument preparation. A success with no owner is a protocol error. If a failed
or malformed call nevertheless publishes an owner, the binding offers it once
to best-effort close without replacing the original exception. There is no retry:
submission failure is not proof that the provider performed no work.

Submission returns the existing `ReturnRequest`, not a completed result. Wait
preserves a completed `CommandReturn` (including non-success values) separately
from a structured `ReturnRejected` with its MEL code and complete description.
A finite timeout leaves the request open; terminal waits repeat the cached
outcome. Closing the observer does not cancel admitted work. An admitted request
can outlive public channel, weak view, and Session owners. The existing native
engine controls retirement and provider residency, including deferred or uncertain
cleanup. A result is not evidence of physical execution.

Metadata registration is explicit and independent. Neither submission nor Wait
registers a receiver, drains a queue, fabricates a report, or correlates IDs.
Closing a metadata observer does not complete or cancel an AbortTask request.
The provider-defined metadata lifecycle and callback contracts are unchanged.

## Compiled mock example

Set `AMS_MEL_TEST_PROVIDER_DIR` to the repository's compiled test-provider output
directory and use this example only with that mock. The code uses public bindings
only.

```python
from contextlib import closing
from os import environ
from pathlib import Path

from ams_mel import (
    CommandReturn, ComponentLocation, ReturnCompleted, SchedulingConfig,
    SchedulingTaskInfo, Session, TaskListAction, UciId,
)

mock = Path(environ["AMS_MEL_TEST_PROVIDER_DIR"]) / "libmock_ir_provider.so"
config = SchedulingConfig.new(
    UciId(bytes(range(16)), "mock channel"),
    UciId(bytes(range(16, 32)), "mock platform"),
    ComponentLocation(0.0, 0.0, 0.0, "mock location", "mock system"),
)
info = SchedulingTaskInfo(-17, 0xF1234567, TaskListAction.NORMAL, 0xFFFFFFFF, 0x80000001)
with Session.open(mock, "sched-abort-success", "") as session:
    with session.open_scheduling_channel(config) as channel:
        channel.enable()
        with closing(channel.exec_abort(info)) as request:
            result = request.wait(timeout_ms=5000)

assert result == ReturnCompleted(CommandReturn.SUCCESS)
print(f"Mock AbortTask Return: {result.value.name}")
```
