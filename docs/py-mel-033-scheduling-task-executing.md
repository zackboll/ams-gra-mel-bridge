# PY-MEL-033 — Safe Python IR Scheduling TaskExecutingRep metadata reception

## Scope

Python can now receive
`SchedulingChannel::registerMetadataCallback(TaskExecutingRep)` metadata, but
only after explicitly registering for it. Reports arrive through one uniquely
owned `TaskExecutingRepStream` per typed Scheduling owner.

The change is Python-only. It reuses the six existing IRMEL-ADA-013 exports and
the private `IrTaskExecutingRepV1` ctypes mirror. There are no native
production, ABI, Ada or Rust changes. The structured IR coverage inventories
(which track Ada coverage) are unchanged.

The implementation follows PY-MEL-032 (ExecuteTaskAck), including the
corrections from that task's independent review: exact built-in integers and a
dispatch-time recheck of the parent and the one-shot.

The following remain out of scope:

- Scheduling task execution and `PrioritizedTrackListCmd` submission.
- Request correlation.
- The other Scheduling metadata families (SchedCreatedRep,
  UpdateTrackListResponse, TaskEvents, ScanPerformanceReport).
- Standalone Disable.
- Buffer registration.

Authoritative interface: vendored pinned IR MEL
`8d9224519f12b44e0b28815755c56a32a28d24a0`. `SchedulingChannel.h` declares
`Return registerMetadataCallback(std::function<void(Channel&, const TaskExecutingRep* const)>)`.
`TaskExecutingRep.h` declares the ten getters below. `CommonIR_MEL.h` declares
`Task` and `TaskCompStatus`, both as `enum class : std::uint32_t`.

## Public API

`ams_mel` and `ams_mel.ir` both export the same six new types, and
`SchedulingChannel` gains one method. The canonical `__module__` and pickle
path of each type is `ams_mel`.

| Name | Kind |
| --- | --- |
| `TaskKind` | `IntEnum` of the pinned upstream `Task`, values 0–16. |
| `TaskCompletionStatus` | `IntEnum` of the pinned upstream `TaskCompStatus`, values 0–4. |
| `TaskExecutingRep` | Frozen, pickleable dataclass with ten fields. |
| `TaskExecutingRepCounters` | Frozen dataclass of three uint64 counters. |
| `TaskExecutingRepOpenError` | `MelError` subclass with `registration: CommandReturn \| None`. |
| `TaskExecutingRepStream` | Unique owner exposing `is_open`, `receive(timeout_ms=0)`, `counters()`, `close()` and context-manager support. |
| `SchedulingChannel.open_task_executing(queue_capacity=16)` | Explicit one-shot registration. |

The stream cannot be constructed directly, copied or pickled. No ctypes
handle, native record or provider object is exported.

No public Python type represented `Task` or `TaskCompStatus` before this task.
The raw `AMS_MEL_IR_TASK_*` constants are private `_native` names. The two
enumerations are therefore new canonical types, not duplicates. A test checks
that they are the only public enumerations with these members.

## Field mapping

| Upstream getter | Pinned type | C field (offset) | Python field | Python type |
| --- | --- | --- | --- | --- |
| `getCommandID()` | `std::uint32_t` | `command_id` (0) | `command_id` | `int`, 0..2³²−1 |
| `getActivityId()` | `std::uint32_t` | `activity_id` (4) | `activity_id` | `int`, 0..2³²−1 |
| `getReqId()` | `std::uint32_t` | `request_id` (8) | `request_id` | `int`, 0..2³²−1 |
| `getTask()` | `const Task&` | `task` (12) | `task` | `TaskKind` |
| `getEstimatedDuration()` | `std::chrono::nanoseconds` | `estimated_duration_ns` (16) | `estimated_duration_ns` | `int`, −2⁶³..2⁶³−1 |
| `getTrackId()` | `std::int32_t` | `track_id` (24) | `track_id` | `int`, −2³¹..2³¹−1 |
| `getPrevActivityId()` | `std::uint32_t` | `previous_activity_id` (28) | `previous_activity_id` | `int`, 0..2³²−1 |
| `getPrevReqId()` | `std::uint32_t` | `previous_request_id` (32) | `previous_request_id` | `int`, 0..2³²−1 |
| `getPrevTask()` | `const Task&` | `previous_task` (36) | `previous_task` | `TaskKind` |
| `getPrevTaskStatus()` | `TaskCompStatus` | `previous_task_status` (40) | `previous_task_status` | `TaskCompletionStatus` |

The Python field order is the upstream getter order, which is also the C
record order. `ams_mel_ir_task_executing_rep_v1` is 48 bytes with 8-byte
alignment. `test_abi.py` checks the size, alignment and all ten offsets against
the compiled C11 layout probe; this task does not change that check.

Every value keeps its full width:

- Zero, high-bit and `UINT32_MAX` identifiers are valid.
- Negative and extreme durations (`INT64_MIN`, `INT64_MAX`) are valid.
- Negative and extreme track identifiers (`INT32_MIN`, `INT32_MAX`) are valid.
- Current and previous values are independent. No equality, ordering or
  relationship is inferred.

`estimated_duration_ns` is the exact signed `std::chrono::nanoseconds::count()`.
It is never converted to seconds, a timestamp or a `timedelta`.

A report describes what the provider says is executing. It does not show that
a task completed or succeeded, and it is never matched to a local request,
including a CommsTest or an ExecuteTaskAck with the same identifiers.

## Enumerations

`TaskKind` (upstream `Task`):

| Value | Upstream | `TaskKind` member | Note |
| ---: | --- | --- | --- |
| 0 | `NoTask` | `NO_TASK` | |
| 1 | `AbortTask` | `ABORT_TASK` | |
| 2 | `IRSTCamCal` | `IRST_CAMERA_CALIBRATION` | |
| 3 | `CamCal` | `CAMERA_CALIBRATION` | |
| 4 | `IRSTBoresight` | `IRST_BORESIGHT` | |
| 5 | `Idle` | `IDLE` | |
| 6 | `IRSTScan` | `IRST_SCAN` | |
| 7 | `IRSTPosition` | `IRST_POSITION` | |
| 8 | `IRSTSTT` | `IRST_SINGLE_TARGET_TRACK` | |
| 9 | `IRSTMTT` | `IRST_MULTIPLE_TARGET_TRACK` | |
| 10 | `IRSTUpdate` | `IRST_UPDATE` | |
| 11–16 | `Reserved1`–`Reserved6` | `RESERVED_1`–`RESERVED_6` | Preserved exactly; no operational meaning is assigned. |
| 17 | `NumTaskTypes` | — | Count sentinel. Rejected. |
| > 17 | — | — | Rejected. |

`TaskCompletionStatus` (upstream `TaskCompStatus`):

| Value | Upstream | `TaskCompletionStatus` member |
| ---: | --- | --- |
| 0 | `NoTask` | `NO_TASK` |
| 1 | `Complete` | `COMPLETE` |
| 2 | `Timeout` | `TIMEOUT` |
| 3 | `Abort` | `ABORT` |
| 4 | `Skipped` | `SKIPPED` |

Any other status is rejected; upstream declares no sentinel. The status
belongs only to the previous task. It says nothing about the current task.

The two enumerations are separate types. Neither subclasses the other, and a
`TaskCompletionStatus` is never accepted where a `TaskKind` is required.

**Unknown values from native code.** The facade already validates both
enumerations in the provider callback. A report with an unknown current task,
previous task or previous-task status is counted as malformed and never
queued. Python checks again during conversion: an out-of-domain value in a
received event view raises `PROTOCOL_INCONSISTENCY`. The event is still
released exactly once, no `TaskExecutingRep` is constructed, and the next
queued report remains receivable.

## Input validation

**Exact integers.** `queue_capacity`, `timeout_ms` and all seven integer report
fields must have type exactly `int`. Bool and every `int` subclass are refused
with `INVALID_ARGUMENT` before any conversion or native call. This carries
forward the PY-MEL-032 P2 correction. The reason: ctypes converts an integer
modulo the C width, while a subclass's comparison hooks could pass a range
check (for example, `c_size_t` of a forged `-1` becomes `SIZE_MAX`).

**Ranges.** Unsigned identifiers must fit in `uint32_t`.
`estimated_duration_ns` must fit in `int64_t` and `track_id` in `int32_t`.
`queue_capacity` must be positive and fit in `size_t`. `timeout_ms` must fit in
`uint32_t`.

**Enum fields.** Constructing a `TaskExecutingRep` directly requires the exact
canonical type: `task` and `previous_task` must be `TaskKind` members, and
`previous_task_status` must be a `TaskCompletionStatus` member. Plain integers,
bools and members of other enumerations are refused with `INVALID_ARGUMENT`.

## Registration

`open_task_executing` is allowed while the owner is Attached or Enabled. It
never calls Enable.

Before marking the attempt, Python validates the input and prepares:

- the stream owner;
- the output and registration slots;
- the diagnostic storage.

Each typed Scheduling owner gets one TaskExecutingRep attempt, separate from
its ExecuteTaskAck attempt. Python failures before the native call leave the
attempt available. That covers local validation failures, a closed parent, and
preparation failures such as allocation.

After all argument and diagnostic preparation, Python rechecks that the parent
is open and the attempt is unused, then marks the attempt immediately before
the native call. A refusal, exception or unknown result after that point uses
it up.

Native code also consumes its own one-shot inside the same call. A natively
ineligible owner (for example after Enable failed) is therefore refused with
`INVALID_ARGUMENT` before any provider call.

There is no capability-based gate. Registration covers only the
TaskExecutingRep overload. No Scheduling foundation operation (Open,
capabilities, Enable, Close, views) registers it implicitly, and neither does
`open_execute_task_ack`. The provider may deliver synchronously during
registration; those reports are queued before Open returns.

| Outcome | Python result |
| --- | --- |
| Success | A stream, after checking for a published owner and `registration == SUCCESS`. |
| Provider `NotSupported` | `TaskExecutingRepOpenError(PROVIDER_FAILED, registration=NOT_SUPPORTED)`, diagnostic `provider does not support TaskExecutingRep callback`. |
| Provider `Fail` | `registration=FAIL`, diagnostic `TaskExecutingRep callback registration failed`. |
| Provider `NotImplemented` | `registration=NOT_IMPLEMENTED`, with the same diagnostic as `Fail`. The Return value is what tells them apart. |
| Provider `BadPointer` | `registration=BAD_POINTER`, with the same diagnostic as `Fail`. Native code publishes this mapping, but the mock provider has no `BadPointer` scenario, so Python qualifies it only at the FFI boundary. |
| Unknown provider Return | `PROVIDER_FAILED`, `registration=None`. |
| Provider exception | `PROVIDER_EXCEPTION`, `registration=None`. |
| Repeated or ineligible attempt | `INVALID_ARGUMENT`, `registration=None`, no provider call. |
| Inconsistent success (no owner or non-SUCCESS Return) | `PROTOCOL_INCONSISTENCY`. Any published owner is closed exactly once. |

`registration` is never inferred from a status or a diagnostic. The native
status, diagnostic and `diagnostic_required` are kept as returned. Only
`MelError`s are wrapped as `TaskExecutingRepOpenError`. Any other exception
from preparation or invocation (for example `MemoryError`, `RuntimeError` or
`KeyboardInterrupt`) propagates unchanged after the single cleanup attempt.

## Reception, counters and errors

Each native owner has one bounded FIFO, filled in successful-enqueue order with
DROP-INCOMING overflow. There is no Python thread and no secondary queue.

`receive(timeout_ms)` validates the timeout as an exact `int` in `uint32_t`.
Zero means poll. Then it:

1. Receives one event owner.
2. Requests the event view.
3. Checks that the view is non-null, 8-byte aligned and representable before
   dereferencing it.
4. Copies all ten fields and validates the three enumerations.
5. Closes the event.

A report is returned only after the event close has succeeded and consumed the
event.

If a failure happens before the event close was attempted, including an
unknown enumeration, Python makes one cleanup attempt and preserves the
primary exception. Once event close has been attempted, it is never retried.
That covers a failing status, a raise, a malformed diagnostic or an unconsumed
slot.

When the queue is empty, the native status is reported unchanged:

| Native status | Meaning |
| --- | --- |
| `TIMEOUT` | Registration active. Timeout does not cancel provider work. |
| `STREAM_STOPPED` | Scheduling closed or logically stopped. |
| `PROVIDER_FAILED` | Uncertain provider cleanup, with diagnostic `Scheduling channel cleanup failed; TaskExecutingRep owner failed`. |

`counters()` returns the three native saturating uint64 counters:
`events_received`, `events_dropped_queue_full` and `malformed_or_unsupported`.

- A Receive never resets them.
- Native validation runs before the queue-full decision. A null payload or any
  unknown enumeration counts as malformed even while the queue is full.
- A valid report arriving while the queue is full counts as queue-full, without
  allocating a snapshot.
- A failed snapshot allocation counts as malformed. It publishes nothing,
  preserves queued reports, and later reception recovers.
- Callbacks after stop are counted but not queued.

## Ownership and closure

The stream retains neither the public `SchedulingChannel` nor the `Session` nor
the provider library. Native callback state alone controls provider retention.

| Event | Effect on the stream |
| --- | --- |
| Scheduling Close | Stops admission and wakes a blocked Receive. Queued reports still drain, then `STREAM_STOPPED`. |
| Public Session Close or collection first | The independently owned Scheduling channel keeps the native graph, so reception continues. |
| Stream Close | Ends consumption only. Scheduling stays open and usable, and any ExecuteTaskAck stream keeps receiving. The provider callback stays registered (upstream has no unregister). No callback quiescence is promised. |
| Pending inherited KeepAlive during Scheduling Close | Physical teardown is deferred until reclamation. Logical stop is immediate. |
| Uncertain deferred detach | The graph is retained permanently, and Receive reports `PROVIDER_FAILED` after draining. |
| Retained Scheduling detach failure | Reports drain, then `PROVIDER_FAILED`. Only an explicit Scheduling Close retry releases the graph. |
| Provider unload | Already received reports are plain Python values and remain valid. |

`is_open` reports only that a non-null local handle is held. After an
uncertain Close it can stay `True` while every operation re-raises the
remembered error.

Stream Close is idempotent after a release that is known to have succeeded.
If a Close attempt fails, raises or leaves the slot unconsumed, Python
remembers the exception and re-raises it from `close`, `receive`, `counters`
and `__enter__`. It never invokes native Close again.

A preparation failure before the native call leaves the stream open and
retryable. Context exit preserves a body exception. Finalization makes at most
one attempt and never raises.

**Serialization.** Callers must externally serialize:

- `receive`, `counters` and `close` on one stream;
- registration against other operations (including Close) on the same
  `SchedulingChannel`.

The GIL is not a native ownership lock, and no Python lock is added.

## Independence from ExecuteTaskAck

TaskExecutingRep and ExecuteTaskAck share one Scheduling owner but nothing
else:

- **Registration.** Separate Python one-shot flags (`_task_executing_attempted`,
  `_execute_task_ack_attempted`) and separate native one-shots. Either family
  may be opened first. Failure or success of one never consumes or implies the
  other.
- **Queues and counters.** Separate native FIFOs and counters. Overflow,
  malformed input, null payloads and armed allocation failures in one family
  are invisible to the other.
- **Closure.** Closing either stream leaves the other stream and the Scheduling
  owner untouched.
- **Scheduling Close.** Wakes a blocked receiver of each family. Both streams
  drain their own queued values, in either closing order.
- **Teardown.** Physical teardown waits for the in-flight callbacks of both
  families in turn.
- **Retained detach.** Fails both owners. Each drains, then reports
  `PROVIDER_FAILED`.

Neither family is affected by inherited `ChannelCommsTestRep` reception or by
KeepAlive and CommsTest request completion. No unrelated callback registration,
Scheduling execution or command submission occurs.

## Compiled-mock example

Build the test facade and mock with `make test-native`. Run from the checkout
root with `PYTHONPATH=python` and
`AMS_MEL_NATIVE_LIB="$PWD/native/build-tests/lib/libams_mel_c.so.0"`.
`python/tests/test_ir_scheduling_task_executing.py` executes this example.

```python
from pathlib import Path

from ams_mel import ComponentLocation, UciId
from ams_mel.ir import SchedulingConfig, Session, TaskCompletionStatus, TaskKind

mock_provider = Path("native/build-tests/test-providers/libmock_ir_provider.so").resolve()
config = SchedulingConfig.new(
    UciId(bytes(range(0xA0, 0xB0)), "IR scheduling channel"),
    UciId(bytes(range(0xF0, 0x100)), "test platform"),
    ComponentLocation(1.25, -2.5, 3.75, "station-1", "mock-aircraft"),
)

# "sched-rep-sync" delivers four reports synchronously during registration.
with Session.open(mock_provider, "sched-rep-sync", "") as session:
    with session.open_scheduling_channel(config) as scheduling:
        with scheduling.open_task_executing(queue_capacity=8) as reports:
            scheduling.enable()  # Explicit; registration never enables.
            received = tuple(reports.receive(timeout_ms=1000) for _ in range(4))
            counters = reports.counters()

# Owned values outlive the stream, Scheduling owner, Session and provider.
assert received[1].task is TaskKind.IRST_UPDATE
assert received[1].previous_task is TaskKind.RESERVED_6  # Preserved, not interpreted.
assert received[1].previous_task_status is TaskCompletionStatus.SKIPPED
assert received[2].estimated_duration_ns == -(1 << 63)  # Exact signed nanoseconds.
assert counters.events_received == 4
for report in received:
    print(f"{report.task.name}: activity {report.activity_id:#010x}, "
          f"{report.estimated_duration_ns} ns, track {report.track_id}; previous "
          f"{report.previous_task.name} {report.previous_task_status.name}")
```

## Qualification

### Base and prerequisite

PR #283 (PY-MEL-032) was merged before this task. Its final head
`ec5174ec165d94dd671bcd1c9d4b9f4cf3526d1f` is the second parent of the merge
commit `4db4c3c9e498dc04efd7060b5db290213c2bd16a` on `main`. The feature branch
was created directly from that `main` commit (tree
`90e06e3a46aaf03f10b09baab3e6489af661191e`) in an independent worktree, not
stacked on any unmerged branch. No other branch or pull request implemented
PY-MEL-033.

### Tests added

`python/tests/test_ir_scheduling_task_executing.py` holds in-process tests and
`CompiledMockTests`. `CompiledMockTests` runs isolated child-process scenarios
against the compiled mock provider and the test facade's TaskExecutingRep and
ExecuteTaskAck probes.

Public-surface tests were updated in `test_public_modules.py`, `test_abi.py`
and `test_ir_scheduling_foundation.py`.

`scripts/test_scheduling_task_executing_python_mutations.py` applies Python
mutants to an isolated copy of `python/` and requires each one to fail a named
test.

The exact-HEAD test counts, gate results, sanitizer comparison, ABI comparison
and repeated campaigns are recorded in the PR ledger and in the final revision
of this section.

## Limitations

- Qualification uses only the compiled mock provider. No real provider, Squall
  or hardware run is claimed.
- No callback quiescence is promised after stream Close, and no unregister
  exists upstream.
- Event-view validation checks null, alignment and representable extent. It
  cannot prove that a structurally valid address is mapped memory; the native
  ABI contract stays responsible for that.
- A `TaskExecutingRep` is not correlated with any request and does not report
  task success. `previous_task_status` describes only the previous task.
- Reserved `TaskKind` values are preserved but are not interpreted, supported
  or executable.
- Provider `BadPointer` registration is qualified only at the Python FFI
  boundary, because the mock provider has no `BadPointer` scenario.
- The other Scheduling metadata families, task execution, standalone Disable
  and Buffer registration remain Python parity gaps.
