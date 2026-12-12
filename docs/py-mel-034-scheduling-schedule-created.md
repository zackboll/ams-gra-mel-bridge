# PY-MEL-034 — Safe Python Scheduling SchedCreatedRep reception

Python exposes the pinned `SchedulingChannel::registerMetadataCallback(SchedCreatedRep)`
overload through the six existing IRMEL-ADA-027 C ABI functions. Only this
metadata reception is added: no task execution, schedule generation, request
correlation, inferred task outcome, or other metadata family. There is no native,
Ada, Rust, vendored source or structured Ada coverage change.

## Public API and representation

`SchedulingChannel.open_schedule_created(queue_capacity=16)` returns a unique
`ScheduleCreatedStream`. It supports `is_open`, `receive(timeout_ms=0)`,
`counters()`, `close()` and context management. The two public modules `ams_mel`
and `ams_mel.ir` expose the same six classes, canonically named in `ams_mel`.
The stream cannot be constructed directly, copied or pickled. The owned value
types and typed open error can be pickled; provider ownership is never serialized.

| Pinned getter or member | Python field | Representation |
| --- | --- | --- |
| `SchedCreatedRep::getCommandID()` | `command_id` | uint32 |
| `getScanId()` | `scan_id` | uint32 |
| `getEstDuration().count()` | `estimated_duration_ns` | int64 |
| `getActivityCount()` | `activity_count` | uint32 |
| `getActivity()` | `activities` | `tuple[ActivityRecord, ...]` |
| `ActivityRecord::getActivityId()` | `activity_id` | uint32 |
| `getTaskId()` | `task_id` | existing `TaskKind` |
| `getTrackId()` | `track_id` | int32 |
| `getPosition()` | `position` | `RangeAzimuthElevation` |
| `getDuration().count()` | `duration_ns` | int64 |
| `RangeAzEl::range` | `range_m` | binary64, metres |
| `RangeAzEl::az` | `azimuth_rad` | binary64, radians |
| `RangeAzEl::el` | `elevation_rad` | binary64, radians |
| `RangeAzEl::rangerate` | `range_rate_mps` | binary64, metres per second |

Both durations stay in signed nanoseconds. `TaskKind` preserves all 17
published alternatives, including the six reserved values, without assigning
operational meaning to them. `NumTaskTypes` (17) and unknown values are rejected.

`SchedCreatedRep`, `ActivityRecord` and `RangeAzimuthElevation` are frozen Python
values, with no native pointers or owners. Direct construction accepts only an
**exact tuple** of exact `ActivityRecord` objects (not lists, other iterables or
tuple subclasses), an exact `RangeAzimuthElevation`, the exact canonical enum
and built-in `float` position components. Integer fields, queue capacity and
timeout require exact built-in `int`, not `bool` or an `int` subclass, and are
range-checked. `activity_count` and `len(activities)` are independent. The
tuple preserves upstream order and duplicate records, without truncation,
padding or a 255-entry bound. The fixtures cover `UINT32_MAX`/0, 7/1, and 0/300.

The four ctypes `c_double` fields become Python `float` values directly. No
arithmetic, normalization, finite check or unit conversion runs. Tests compare
raw binary64 representations, including signed zero, finite extrema, signed
subnormals, infinities and distinct NaN payloads, including signaling NaNs on
the qualified Linux x86-64 CPython runtime. Other architectures, FP calling
conventions and Python implementations are not qualified for NaN bit fidelity;
subsequent arithmetic or conversions by callers may quiet or canonicalize NaNs.

## Registration, copying and lifetime

- Registration is opt-in on an Attached or Enabled owner, with no implicit
  Enable or capability gate. Capacity is a positive `size_t`. It bounds the
  native **number of reports**, not their total activity-vector bytes. After
  preparing diagnostics and arguments, the wrapper rechecks parent openness
  and the family one-shot. Local failures do not consume it; invocation does,
  even on refusal or exception. Synchronous provider delivery is supported.
- `ScheduleCreatedOpenError` retains the native error kind, status, diagnostic,
  diagnostic capacity and exact recognized `CommandReturn` in `registration`.
  Unknown or unpublished Returns are `None`; diagnostic text is never used to
  infer a Return. Inconsistent success and unexpected output owners fail closed.
- `receive` polls at zero or waits for up to the specified uint32 milliseconds.
  Timeout does not cancel provider work. Python validates the fixed event view
  and then the span's count, pointer, alignment, native address extent and
  Python collection representability. Empty spans do not dereference their
  pointer. The checks cannot prove mapped-memory validity or pointer provenance;
  the native event must supply live, initialized backing until release.
- Every nested activity and all four position values are copied before event
  release. A bad span or unknown nested task raises `PROTOCOL_INCONSISTENCY`;
  failure to allocate the Python copy raises `INTERNAL_ERROR`. Neither error
  publishes a partial report or modifies the native callback counters. Cleanup
  preserves the primary error and never repeats a release after invocation.
  Successful receipt requires successful release and consumption of the event.
- The native FIFO uses DROP-INCOMING. `ScheduleCreatedCounters` snapshots
  `events_received`, `events_dropped_queue_full` and `malformed_or_unsupported`
  as saturating uint64 values. Invalid nested tasks and null payloads count as
  malformed even while full; failed native snapshots also count as malformed.
- The stream retains neither Scheduling nor Session and adds no Python callback
  worker or secondary queue. Close stops consumption only; it neither closes
  Scheduling nor unregisters or guarantees provider callback quiescence.
  Close is idempotent after success; uncertain Close failures are sticky and
  never retried, including during non-raising finalization. `is_open` reports
  local handle ownership. Externally serialize operations on one stream and
  registration against other operations on its parent.
- Scheduling Close stops admission, wakes receivers and permits drain before
  `STREAM_STOPPED` (or `PROVIDER_FAILED` for uncertain cleanup). Native teardown
  waits for admitted payload copies. Direct detach failure retains the channel
  for explicit Close retry. Deferred detach failure retains the native graph
  and provider. Copied reports remain usable after all owners and the provider
  go away.
- ExecuteTaskAck, TaskExecutingRep and SchedCreatedRep have independent opt-in
  one-shots, FIFOs, counters, overflow, malformed-report handling and closure.
  No receive is correlated with inherited ChannelCommsTestRep, KeepAlive or
  CommsTest, even if identifiers match.

## Runnable mock example

From the repository root after `make test-native`, set `PYTHONPATH=python` and
`AMS_MEL_NATIVE_LIB="$PWD/native/build-tests/lib/libams_mel_c.so.0"` for Python.
The fixture needs no Enable, no request and no real provider.

```python
import os
from pathlib import Path

from ams_mel import ComponentLocation, UciId
from ams_mel.ir import SchedulingConfig, Session, TaskKind

providers = Path(os.environ.get("AMS_MEL_TEST_PROVIDER_DIR", "native/build-tests/test-providers"))
mock_provider = (providers / "libmock_ir_provider.so").resolve()
config = SchedulingConfig.new(
    UciId(bytes(range(0xA0, 0xB0)), "IR scheduling channel"),
    UciId(bytes(range(0xF0, 0x100)), "test platform"),
    ComponentLocation(1.25, -2.5, 3.75, "station-1", "mock-aircraft"),
)
with Session.open(mock_provider, "sched-created-sync", "") as session:
    with session.open_scheduling_channel(config) as scheduling:
        with scheduling.open_schedule_created() as reports:
            empty, single, large = (reports.receive(timeout_ms=1000) for _ in range(3))

# Only Python values remain. Scalar count and vector length are independent.
assert empty.activity_count == 0xFFFFFFFF and not empty.activities
assert single.activity_count == 7 and len(single.activities) == 1
assert large.activity_count == 0 and len(large.activities) == 300
assert large.activities[16].task_id is TaskKind.RESERVED_6
print(f"scalar count {large.activity_count}, vector length {len(large.activities)}")
```

## Qualification scope

Started directly from fetched `origin/main`, incorporating PR #290 at
`de1cc45f21b0decc280101eb8fec02f8dc56c8b3` (tree
`53fd21e07f527c4f677411bbc39f1d388fc18f9c`). Preflight found no competing
PY-MEL-034 branch or PR. The existing strict C11 layout probe compares all
four ctypes structures, including sizes, alignments and every offset. The
Python qualification adds scripted native-view faults and process-isolated,
compiled-mock scenarios. The existing native tests additionally cover queue
and callback internals below the Python boundary. No Squall, real provider,
hardware or non-LP64 qualification is claimed.

Focused local commands (after `make test-native`):

```sh
PYTHONPATH=python:python/tests \
  AMS_MEL_NATIVE_LIB="$PWD/native/build-tests/lib/libams_mel_c.so.0" \
  AMS_MEL_TEST_PROVIDER_DIR="$PWD/native/build-tests/test-providers" \
  python3 -W error -m unittest -v test_ir_scheduling_schedule_created \
    test_abi.AbiTests.test_private_scheduling_schedule_created_abi
python3 -W error scripts/test_scheduling_schedule_created_python_mutations.py
```

In development, the focused Python, layout and public-module run passed 53
tests (exit 0), and the mutation run rejected all 12 mutants at their named
checks (exit 0). The unmodified native test configuration passed 1,284 CTest
cases (exit 0). See the PR's exact-HEAD ledger for the committed candidate's
full qualification and the independent baseline/candidate sanitizer results.
