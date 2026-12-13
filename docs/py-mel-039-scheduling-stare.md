# PY-MEL-039 — Safe Python Scheduling StareTask binding

`SchedulingChannel.exec_stare(task)` exposes the published
`SchedulingChannel::exec(IRSTStareTask)` overload using the existing C facade.
Scheduling-specific Python interface coverage advances **7/11 → 8/11**; the
six Scheduling-specific metadata receivers remain **6/6**. The inherited
communications receiver is unchanged and is not counted among those six. Scan,
Track and PrioritizedTrackList submission remain outside the Python surface.
The reviewed native/Ada inventory and its classifications are unchanged.

## Values and ABI

`ams_mel` and `ams_mel.ir` export the same frozen owned dataclasses,
`SchedulingStareParameters` and `SchedulingStareTask`. Their fields match the
[Rust binding](rust-ir-024-scheduling-stare.md), the
[native/Ada binding](irmel-ada-023-scheduling-stare-task.md) and the published
`IRSTStareTask`, `StareTaskParam` and `TaskInfo` at IR MEL revision
`8d9224519f12b44e0b28815755c56a32a28d24a0`.

| Public field | C representation | LP64 offset |
| --- | --- | ---: |
| `parameters.center_azimuth_rad` | binary64 radians | 0 |
| `parameters.center_elevation_rad` | binary64 radians | 8 |
| `parameters.duration_ns` | signed int64 nanosecond count | 16 |
| `parameters.elevation_frame` | uint32, `INERTIAL=0` or `AIRCRAFT=1` | 24 |
| `parameters.azimuth_frame` | independent uint32 frame | 28 |
| `command_id` | unsigned uint32 | 32 |
| `task_info` | unchanged 24-byte `SchedulingTaskInfo` mirror | 40 |

The existing `IrStareTaskV1` is 64 bytes with alignment 8. The C11 Stare and
TaskInfo probes verify the signature and offsets, including the nested relative
offsets 0, 8, 12, 16 and 20. The angles are stored as plain Python floats using
the existing numeric-to-double validation. Binary64 inputs pass without angle
normalization; qualification includes signed zero, subnormal, finite extreme,
infinity and quiet NaN test patterns on the tested platform. Duration and
command ID require plain integers of the indicated widths; Booleans, integer
subclasses and enum substitutions are rejected. Both frame fields require
members of the canonical `CoordinateFrameReference` enum independently. The
canonical `SchedulingTaskInfo` and `TaskListAction` are reused. Construction and
submission reject malformed or incomplete values. Submission marshals the
validated snapshot rather than rereading the public values. No unit or frame
conversion, epoch, inferred identifiers, or physical feasibility checks are
introduced. The production ABI delta is zero.

## Submission, metadata and ownership

Enable explicitly before submission. Serialize operations and Close on the same
owner. Stare and Abort share a private publication helper, not a new completion
engine. It prepares the Python request owner before dispatch, checks the channel
again after argument and diagnostic preparation, and rejects success without an
owner. An unexpected output owner is offered once to best-effort cleanup without
replacing the primary failure. There is no automatic retry; a submission error
does not prove the provider did no work.

`ReturnRequest.wait(timeout_ms)` observes completion separately from submission.
A completed `CommandReturn` (including non-success Return values) is distinct
from a structured `ReturnRejected` with the full MEL diagnostic. A zero timeout
polls. A finite timeout does not cancel; terminal waits observe the cached
outcome. Observer Close does not cancel admitted work. An admitted request can
outlive the public channel, weak view and Session. Existing native semantics
govern deferred cleanup and provider residency: successful retirement can unload
the provider after the final owner releases, while a failed deferred detach can
leave the provider retained and report a completion error.

Submission and observation neither register nor consume metadata, fabricate a
report, nor correlate identifiers. Even an independently delivered matching
acknowledgement does not complete the future. Metadata observer closure does not
cancel it, and the other registered receivers remain independent.

## Compiled mock example

This public-only example requires `AMS_MEL_TEST_PROVIDER_DIR` to name the
repository's compiled test-provider directory. Use it only with that mock. A
mock completion does not establish physical execution, pointing accuracy or
image acquisition. No hardware, operational scheduling algorithm or real
provider is used or qualified here.

```python
from contextlib import closing
from os import environ
from pathlib import Path

from ams_mel import (
    CommandReturn, ComponentLocation, CoordinateFrameReference, ReturnCompleted,
    SchedulingConfig, SchedulingStareParameters, SchedulingStareTask,
    SchedulingTaskInfo, Session, TaskListAction, UciId,
)

mock = Path(environ["AMS_MEL_TEST_PROVIDER_DIR"]) / "libmock_ir_provider.so"
config = SchedulingConfig.new(
    UciId(bytes(range(16)), "mock channel"),
    UciId(bytes(range(16, 32)), "mock platform"),
    ComponentLocation(0.0, 0.0, 0.0, "mock location", "mock system"),
)
task = SchedulingStareTask(
    command_id=0xFFFFFFFF,
    parameters=SchedulingStareParameters(
        -0.0, 1.25, CoordinateFrameReference.INERTIAL, CoordinateFrameReference.AIRCRAFT, -17,
    ),
    task_info=SchedulingTaskInfo(-1, 0xF1234567, TaskListAction.NORMAL, 0, 0x80000001),
)
with closing(Session.open(mock, "sched-stare-success", "")) as session:
    with closing(session.open_scheduling_channel(config)) as channel:
        channel.enable()
        with closing(channel.exec_stare(task)) as request:
            channel.close()
            session.close()
            result = request.wait(timeout_ms=5000)

assert result == ReturnCompleted(CommandReturn.SUCCESS)
print(f"Mock StareTask Return: {result.value.name}")
```
