# PY-MEL-042 — Safe Python Scheduling PrioritizedTrackList binding

`SchedulingChannel.send_prioritized_tracks(command)` binds only the existing
Enabled-only `SchedulingChannel::send(PrioritizedTrackListCmd)` overload. The
command and the distinct typed request use the existing five C records and
three native functions; there is no change to the production C ABI, native
completion engine, or provider. Scheduling-specific Python coverage advances
from **10/11 to 11/11**. The six Scheduling-specific metadata receivers and
the inherited communications receiver are unchanged. This is **not** full
Python parity for all 19 Scheduling operations; inherited-interface
qualification remains outstanding. The Ada-only inventory is unchanged.

## Command and result contracts

`SchedulingPrioritizedTrackListCommand` accepts a tuple or list of
`SchedulingTrackData` and owns a tuple of independently copied values. The
collection may be empty or have more than 255 entries. Order and duplicates
are preserved. The unsigned 32-bit `track_count` is supplied independently:
it is never inferred from the collection or used to truncate it. Schedule
time, TTL, and track timestamps are signed 64-bit nanoseconds; no epoch is
inferred. Both track IDs are signed 32-bit. Priorities, precedences and
command IDs are unsigned 32-bit. The flags are exact Booleans. Each of the
position and velocity fields is the canonical `RangeAzimuthElevation`, with
four independent exact Python floats, including signed zeros, infinities and
NaNs. All 17 canonical `TaskKind` members are supported, not the count sentinel.
No numeric normalization, physical validation or association is performed.

Submission validates one complete snapshot before building the ctypes
records and calls native at most once. All backing storage lives through
that synchronous call. `TrackListRequest` holds neither the Python input nor
the public channel or Session. Serialize operations on each owner. The
request cannot be copied, pickled or directly constructed; close releases
only observation and an uncertain cleanup is not repeated. Waits are finite
uint32 milliseconds, with zero polling. Timeout is not cancellation.

`TrackListCompleted(response)` represents **all four** `TrackListResponse`
values, including `REJECTED` and `REJECTED_EXPIRED`. A MEL ErrorOr rejection
instead returns `TrackListRejected(code, description)` with a canonical
`MelErrorCode` and exact `bytes` (embedded NUL and invalid UTF-8 included;
the ABI's final terminator is excluded). Other failure paths still raise
`MelError` with ordinary UTF-8 diagnostics. A larger diagnostic is obtained
via one zero-timeout read of the same terminal cache, not by submitting again.
Malformed or inconsistent outputs are refused. The owned result values can
be pickled. `UpdateTrackListResponse` is a different output: observing the
request never registers, consumes or correlates callbacks, and a matching
metadata ID cannot complete or change a request. No receipt demonstrates
physical tracking or schedule execution.

## Runnable compiled-mock example

After the normal native test build, run from the repository root with
`PYTHONPATH="$PWD/python"`,
`AMS_MEL_NATIVE_LIB="$PWD/native/build-tests/lib/libams_mel_c.so.0"` and
`AMS_MEL_TEST_PROVIDER_DIR="$PWD/native/build-tests/test-providers"`.
Use only the repository's compiled mock fixtures, not a real provider.

```python
from contextlib import closing
import os
from pathlib import Path

from ams_mel.common import ComponentLocation, UciId
from ams_mel.ir import (
    MelErrorCode, RangeAzimuthElevation, SchedulingConfig,
    SchedulingPrioritizedTrackListCommand, SchedulingTrackData, Session,
    TaskKind, TrackListCompleted, TrackListRejected, TrackListResponse,
)

mock = Path(os.environ["AMS_MEL_TEST_PROVIDER_DIR"]) / "libmock_ir_provider.so"
config = SchedulingConfig.new(
    UciId(bytes(16), "mock channel"), UciId(bytes(range(16)), "mock platform"),
    ComponentLocation(0.0, 0.0, 0.0, "", ""),
)
sample = RangeAzimuthElevation(0.0, -0.0, 0.0, 0.0)
row = SchedulingTrackData(0, -1, 0, 0, 0, 0, False, False, 2,
                          sample, sample, TaskKind.NO_TASK, 11)
command = SchedulingPrioritizedTrackListCommand(0, -1, 42, 7, (row, row))

def observe(scenario):
    with Session.open(mock, scenario, "") as session:
        with session.open_scheduling_channel(config) as channel:
            channel.enable()
            request = channel.send_prioritized_tracks(command)
    with closing(request):
        return request.wait(5000)

receipt = observe("sched-prioritized-rejected")
if receipt != TrackListCompleted(TrackListResponse.REJECTED):
    raise RuntimeError("unexpected mock receipt")
rejection = observe("sched-prioritized-mel-error")
if rejection != TrackListRejected(MelErrorCode.INVALID_STATE, b"err\0\xff" + b"x" * 1024):
    raise RuntimeError("unexpected mock MEL rejection")
print("Mock completed receipt: REJECTED; exact MEL rejection: 1029 bytes")
```
