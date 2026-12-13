# PY-MEL-040 — Safe Python Scheduling ScanTask binding

`ams_mel.SchedulingScanTask` and `ams_mel.ir.SchedulingScanTask` are the same
frozen, pickleable value type. `SchedulingChannel.exec_scan(task)` submits the
existing ScanTask overload. Scheduling-specific Python coverage goes from 8/11
to 9/11; all six Scheduling metadata families and inherited communications
metadata are unchanged. TrackTask and PrioritizedTrackListCmd remain outside
the safe Python API. No native declaration, export, raw binding, provider code,
or Ada coverage classification changes.

## Representation

The fields are `command_id: int`, `parameters: ScanParameters`, and
`task_info: SchedulingTaskInfo`, matching [Rust](rust-ir-025-scheduling-scan.md)
and the [existing Ada and C contract](irmel-ada-024-scheduling-scan-task.md).
The task owns copies of both nested values, including `ScanType`. Command,
scan and request IDs are independent. Command ID, scan ID, range and altitude,
the three scan controls, request ID, precedence and priority are exact unsigned
32-bit integers; TaskInfo time is signed 64-bit nanoseconds. The elevation
selector is a Boolean and does not suppress range or altitude. Both frames,
degradation method and task-list action are independently validated enum
members. Floating fields convert to binary64, preserving signed zero,
subnormals, infinities and quiet NaN payloads on the qualified target. No
units, angles, frames, IDs, timestamps or operational constraints are inferred
or changed.

Construction rejects missing and invalid nested fields and owns plain float
values rather than numeric subclass instances. Submission revalidates the
complete graph, including values deliberately changed after construction. It
marshals only the captured, validated fields: conversion of a numeric input
may call Python code, so it never rereads the source after conversion starts.
The 144-byte, alignment-8 LP64 `IrScanTaskV1` has the existing scan record at
offset 0, TaskInfo at 112 and command ID at 136.

Scheduling uses a private converter rather than extracting C2's outbound
converter: C2 validates through the existing dataclass hooks and then reads
and converts fields again during packing. Sharing the Scheduling snapshot
validation there would change C2's conversion order, accepted inputs, or
diagnostics. The published scan field mapping is the same. Both C2 and the
inbound ScanPerformanceReport converter are unchanged.

## Submission and ownership

Enable explicitly before submitting. `exec_scan` validates and prepares the
request owner before the shared publication helper dispatches once. The helper
rechecks the parent immediately before dispatch, validates native diagnostics
and rejects success without an owner. It attempts unexpected owner cleanup at
most once without masking the primary failure or retrying submission.

Submission success is not completion. The shared `ReturnRequest` can outlive
the channel and Session. `wait(0)` polls; finite timeout does not cancel, and
terminal results are cached. Completed Return codes are `ReturnCompleted`;
structured rejections preserve the error code and description in
`ReturnRejected`. Provider errors and failed deferred cleanup are errors, not
Return values. Closing the observer does not retire native work; the native
owner graph retains the provider until retirement, or conservatively retains
it if deferred detach fails. Serialize operations and close on each owner.

The request does not register, consume or synthesize metadata. Even a matching
ExecuteTaskAck delivered by a separately registered mock observer cannot
complete the request. No worker, callback dispatcher or scheduling policy is
added.

## Compiled mock example

Set `AMS_MEL_TEST_PROVIDER_DIR` to the repository's compiled test-provider
directory. This example uses only the public API and the existing mock. A
mock completion does not establish sensor performance or physical execution.

```python
from contextlib import closing
from os import environ
from pathlib import Path

from ams_mel import (
    CommandReturn, ComponentLocation, ReturnCompleted, ScanParameters, ScanType,
    SchedulingConfig, SchedulingScanTask, SchedulingTaskInfo, Session,
    TaskListAction, UciId,
)

mock = Path(environ["AMS_MEL_TEST_PROVIDER_DIR"]) / "libmock_ir_provider.so"
config = SchedulingConfig.new(
    UciId(bytes(range(16)), "mock channel"),
    UciId(bytes(range(16, 32)), "mock platform"),
    ComponentLocation(0.0, 0.0, 0.0, "mock location", "mock system"),
)
task = SchedulingScanTask(
    command_id=0xFFFFFFFF,
    parameters=ScanParameters(center_az_rad=-0.0, scan_type=ScanType(2, 7, 0xFFFFFFFF)),
    task_info=SchedulingTaskInfo(-1, 0xF1234567, TaskListAction.NORMAL, 0, 0x80000001),
)
with Session.open(mock, "sched-scan-success", "") as session:
    with session.open_scheduling_channel(config) as channel:
        channel.enable()
        with closing(channel.exec_scan(task)) as request:
            channel.close()
            session.close()
            result = request.wait(timeout_ms=5000)

assert result == ReturnCompleted(CommandReturn.SUCCESS)
print(f"Mock ScanTask Return: {result.value.name}")
```
