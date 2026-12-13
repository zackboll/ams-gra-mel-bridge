# PY-MEL-036 — Safe Python Scheduling TaskEvents reception

Python now exposes only passive reception of the pinned optional
`SchedulingChannel::registerMetadataCallback(TaskEvents)` overload. This adds
no Scheduling command submission, request futures or correlation, event-driven
control, standalone Disable, or ScanPerformanceReport reception. The native
facade, C ABI, Ada and Rust APIs and coverage inventories are unchanged.

## Public API and field mapping

`SchedulingChannel.open_task_events(queue_capacity=16)` returns a unique
`TaskEventsStream`, with `is_open`, `receive(timeout_ms=0)`, `counters()`,
`close()` and context management. `TaskEventType`, `TaskEvents`,
`TaskEventsCounters`, `TaskEventsOpenError` and `TaskEventsStream` are the same
objects in `ams_mel` and `ams_mel.ir`; their canonical module is `ams_mel`.
Owned values and open errors support pickle; stream owners cannot be directly
constructed, copied or pickled.

| Pinned getter | Python field | Exact representation |
| --- | --- | --- |
| `getEventType()` | `event_type` | `TaskEventType` |
| `getScanBar()` | `scan_bar` | uint32 |
| `getStopNumber()` | `stop_number` | uint32 |
| `getSystemTime()` | `system_time_ns` | signed int64 nanoseconds |
| `getTrackId()` | `track_id` | uint32 |

The report is immutable and fully Python-owned. All four numeric fields
require exact built-in `int` values. The three unsigned fields are independent
and preserve zero, high bits and `UINT32_MAX`. The track identifier is not the
signed Track ID of TaskExecutingRep. Time preserves `INT64_MIN`, `INT64_MAX`
and negative counts without using an epoch, floating point or a datetime type.
Duplicate and non-monotonic reports are valid and remain in FIFO order. No
physical behavior, timing accuracy, task success or request association can be
inferred from receipt.

| Pinned EventType | Python `TaskEventType` | Value |
| --- | --- | ---: |
| `enumNotSet` | `NOT_SET` | 0 |
| `SLEW_START` | `SLEW_START` | 1 |
| `SCAN_START` | `SCAN_START` | 2 |
| `BREAK_SCAN` | `BREAK_SCAN` | 3 |
| `Reserved11` | `RESERVED_11` | 4 |
| `Reserved12` | `RESERVED_12` | 5 |
| `ACCEL_START` | `ACCEL_START` | 6 |
| `ACCEL_COMPLETE` | `ACCEL_COMPLETE` | 7 |

`NOT_SET` is valid metadata, not absence. Both reserved values are valid and
uninterpreted. `TaskEventType` is a distinct `IntEnum`, not `TaskKind` or
`TaskCompletionStatus`; the report constructor requires the exact enum type.
An unknown discriminator is malformed at callback admission. If an unknown
value reaches the Python fixed view, `receive()` rejects the entire report with
`PROTOCOL_INCONSISTENCY` rather than remapping it to `NOT_SET`.

## Registration, errors and lifetime

- Explicit opt-in works while Attached or Enabled, without implicit Enable or
  capability-derived eligibility. Queue capacity is a positive `size_t` and
  timeout a uint32 millisecond count; capacities, timeouts and all counters
  reject `bool` and integer subclasses. Zero timeout polls; waiting does not
  cancel work. Synchronous delivery and native capability-query reentry work
  without a Python callback worker or secondary queue.
- Python rechecks parent openness and the independent one-shot immediately
  before native dispatch, after argument and diagnostic preparation. Local
  validation and preparation failures do not consume it. Invocation does,
  including refusal, exception or uncertainty. Optional-family refusal does
  not invalidate the Scheduling owner.
- `TaskEventsOpenError` retains `kind`, `native_status`, `diagnostic`,
  `diagnostic_required` and `registration` (`CommandReturn | None`). A published
  `NOT_SUPPORTED` is distinct from `FAIL`, `NOT_IMPLEMENTED` and `BAD_POINTER`.
  Unknown or unpublished Returns become `None`; diagnostic text is never used
  to infer one. Unexpected output owners get one best-effort release without
  replacing the primary exception. Non-`MelError` exceptions are preserved.
- Receive validates the complete fixed record before reading it (non-null,
  aligned, representable extent), copies all five fields and only returns the
  report after native event release succeeds and consumes the owner. These
  structural checks cannot prove mapped memory or provenance: the native ABI
  must provide valid event-owned backing until release. A conversion failure
  produces no partial report; an invoked release is never retried.
- The bounded native FIFO uses DROP-INCOMING and exposes three saturating
  uint64 counters: `events_received`, `events_dropped_queue_full`, and
  `malformed_or_unsupported`. Received counts callback arrivals, not successful
  Python receives. Null and unknown payloads are malformed even at capacity.
  Stream Close discards its own unread reports but neither unregisters the
  callback nor closes Scheduling. Uncertain stream close failures are sticky;
  finalization is non-raising and does not retry an invoked release.
- The stream retains neither the Python Scheduling owner nor Session.
  Scheduling Close stops admission, wakes waiters and allows queued reports to
  drain before `STREAM_STOPPED` or, on cleanup failure, `PROVIDER_FAILED`. The
  GIL is not a serialization contract: externally serialize same-stream
  receive, counters and close, and serialize registration with other operations
  on the parent owner. Closing the parent may wake a separate stream's receive;
  do not race a stream's own close against that stream's receive.

## Independence and verification boundary

ExecuteTaskAck, TaskExecutingRep, SchedCreatedRep, UpdateTrackListResponse and
TaskEvents have separate opt-ins, attempts, capacities, queues and counters.
The compiled mock tests exercise two registration orders, isolated overflow
and malformed input, closing TaskEvents or ExecuteTaskAck without closing the
other streams, and independent drainage after parent Close. They also exercise
inherited ChannelCommsTestRep, KeepAlive and CommsTest and a test-only raw
PrioritizedTrackList future with an overlapping numeric identifier. No request
API is added. Native and Rust tests cover independence from all four exec
futures and PrioritizedTrackList, as well as native overlapping callbacks and
admitted-copy teardown. Python tests use deterministic native wait/completion
probes and provider unload logs rather than reimplementing those native races.

The existing strict C11 probe checks `IrTaskEventsV1` against the five offsets
0/4/8/16/24, size 32, alignment 8, all six signatures and all eight constants.
The Python test also checks the public enum against the C probe. Qualification
uses the compiled mock on Linux x86-64; it does not qualify real providers,
Squall, hardware, 32-bit targets, or ThreadSanitizer.

## Runnable mock-only example

Run `make test-native`, then run the example from the repository root with
`PYTHONPATH=python AMS_MEL_NATIVE_LIB="$PWD/native/build-tests/lib/libams_mel_c.so.0"`
set for the Python command only. The fixture is the same one qualified in the
[native/Ada slice](irmel-ada-029-task-events-metadata.md) and
[Rust slice](rust-ir-032-scheduling-task-events.md).

```python
import os
from pathlib import Path

from ams_mel import ComponentLocation, Session, UciId
from ams_mel.ir import SchedulingConfig, TaskEventType, TaskEventsCounters

providers = Path(os.environ.get("AMS_MEL_TEST_PROVIDER_DIR", "native/build-tests/test-providers"))
provider = (providers / "libmock_ir_provider.so").resolve()
config = SchedulingConfig.new(
    UciId(bytes(range(0xA0, 0xB0)), "IR Scheduling channel"),
    UciId(bytes(range(0xF0, 0x100)), "test platform"),
    ComponentLocation(1.25, -2.5, 3.75, "station-1", "mock-aircraft"),
)
with Session.open(provider, "sched-events-sync", "") as session:
    with session.open_scheduling_channel(config) as scheduling:
        with scheduling.open_task_events() as stream:
            reports = tuple(stream.receive(timeout_ms=1000) for _ in TaskEventType)
            counters = stream.counters()

# Every native owner has closed; both reports and the counter snapshot are owned.
assert tuple(report.event_type for report in reports) == tuple(TaskEventType)
assert reports[0].system_time_ns == -(1 << 63)
assert reports[1].system_time_ns == (1 << 63) - 1
assert reports[1].track_id == 0xFFFFFFFF
assert counters == TaskEventsCounters(11, 0, 3)
print(f"{len(reports)} owned reports; {counters.events_received} received, "
      f"{counters.events_dropped_queue_full} dropped, {counters.malformed_or_unsupported} malformed")
```

## Qualification

Created directly from fetched main at `e8240d55f9267daeb94ac7867f0da38d5db0d1dd`
(merge of PR #300), tree `2245a507e16b70deabef56f6234b50b41516407a`.
Preflight found no competing PY-MEL-036 PR or branch. The pinned IR MEL
revision is `8d9224519f12b44e0b28815755c56a32a28d24a0`.

Development checks passed: `make native`, `make test-native` (1,284 tests),
the focused Python feature/public-module/C11 ABI run (44 tests), and
`python3 -W error scripts/test_scheduling_task_events_python_mutations.py`
(eight unmodified controls, ten mutants rejected by the expected assertions,
eight restored controls). The pull request ledger records exact-HEAD commands,
artifact identities, and results.

Baseline Clang ASan/UBSan reproduced six unrelated native failures: one Track
metadata invalid-enum fixture and five RF ProductRx protected-page cases.
These are not Scheduling passes or suppressed findings. See the pull request
ledger for exact test identities and the candidate comparison.
