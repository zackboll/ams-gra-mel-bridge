# PY-MEL-041 — Safe Python Scheduling TrackTask binding

`SchedulingChannel.exec_track` exposes the existing `exec(IRSTTrackTask)`
overload. The public `ams_mel` and `ams_mel.ir` imports share the same classes
and capacity constant. Scheduling-specific Python coverage advances from
**9/11 to 10/11**: four task overloads and six metadata streams. The metadata
coverage stays **6/6**, and inherited communications reception is unchanged.
PrioritizedTrackListCmd is not exposed by the safe Python API. This feature
does not change native declarations or authoritative Ada coverage.

## Owned values and validation

- `SchedulingTrackTarget` holds a signed 32-bit `target_id`, location azimuth
  and elevation in radians, and azimuth and elevation rates in radians per
  second. Each angle or rate is an independent binary64 value.
- `SchedulingTrackParameters` holds a signed 64-bit `duration_ns`, an active
  `count` in 0..255, and `targets`. Supply exactly
  `SCHEDULING_TRACK_TARGET_CAPACITY` (255) entries as a tuple or list. The
  owned tuple preserves order and duplicates, including inactive entries.
  A zero count still requires 255 valid stored entries; nothing is inferred,
  padded, sorted, deduplicated or truncated.
- `SchedulingTrackTask` holds an unsigned 32-bit `command_id`, owned
  parameters and the existing `SchedulingTaskInfo`. The command, request and
  target identifiers are independent. `TaskListAction` is not rewritten.

Construction owns the nested values. Submission revalidates and copies them,
even if frozen objects have been deliberately changed. The converter captures
the complete set of fields before converting numeric inputs that could run
Python code. It passes those validated values to the existing ctypes records.
No arithmetic, unit or coordinate conversion, tracking, target association,
physical feasibility check or scheduling policy is added. Binary64 signed
zero, subnormals, infinities and quiet NaN payloads are preserved on the
qualified target.

## Submission and request ownership

Enable the channel explicitly. `exec_track` prepares a `ReturnRequest`, checks
the parent again immediately before dispatch, and attempts submission once.
The existing shared helper validates native diagnostics and rejects success
without an owner. Unexpected publication gets at most one best-effort cleanup
without replacing the primary error. A submission error is not proof that
the provider did no work.

`wait(0)` polls; timeout and observer close do not cancel. Completion is
separate from submission, and terminal outcomes are cached. A completed
`CommandReturn` is distinct from a structured MEL rejection. Native admission,
provider and deferred-cleanup failures are errors, not Return values. Pending
native work retains its parent and provider independently of the observer or
public parent owners. Serialize operations, including close, on each owner.

Submission and observation do not register, consume or fabricate metadata.
Even a separately delivered acknowledgement with matching identifiers cannot
complete the request. No new completion engine, worker or dispatcher is added.

## Compiled mock example

Set `AMS_MEL_TEST_PROVIDER_DIR` to the repository's compiled test-provider
directory. This example uses only the public API and the existing mock.

```python
from contextlib import closing
from os import environ
from pathlib import Path

from ams_mel import (
    CommandReturn, ComponentLocation, ReturnCompleted, SCHEDULING_TRACK_TARGET_CAPACITY,
    SchedulingConfig, SchedulingTaskInfo, SchedulingTrackParameters, SchedulingTrackTarget,
    SchedulingTrackTask, Session, TaskListAction, UciId,
)

mock = Path(environ["AMS_MEL_TEST_PROVIDER_DIR"]) / "libmock_ir_provider.so"
config = SchedulingConfig.new(
    UciId(bytes(range(16)), "mock channel"),
    UciId(bytes(range(16, 32)), "mock platform"),
    ComponentLocation(0.0, 0.0, 0.0, "mock location", "mock system"),
)
target = SchedulingTrackTarget(-42, -0.0, 0.125, 0.25, -0.5)
task = SchedulingTrackTask(
    command_id=0xFFFFFFFF,
    parameters=SchedulingTrackParameters(0, 1, (target,) * SCHEDULING_TRACK_TARGET_CAPACITY),
    task_info=SchedulingTaskInfo(-1, 0xF1234567, TaskListAction.NORMAL, 0, 0x80000001),
)
with Session.open(mock, "sched-track-success", "") as session:
    with session.open_scheduling_channel(config) as channel:
        channel.enable()
        with closing(channel.exec_track(task)) as request:
            channel.close()
            session.close()
            result = request.wait(timeout_ms=5000)

assert result == ReturnCompleted(CommandReturn.SUCCESS)
print("Mock TrackTask Return:", result.value.name)
```

Qualification is for the compiled mock on Linux LP64; mock success does not
establish real-provider interoperability, physical execution, or tracking
performance.
