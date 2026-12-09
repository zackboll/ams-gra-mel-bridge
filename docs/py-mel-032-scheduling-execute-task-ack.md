# PY-MEL-032 — Safe Python IR Scheduling ExecuteTaskAck metadata reception

## Scope

Python can now receive `SchedulingChannel::registerMetadataCallback(ExecuteTaskAck)`
metadata, but only after explicitly registering for it. Values arrive through
one uniquely owned `ExecuteTaskAckStream` per typed Scheduling owner.

The change is Python-only. It reuses the six existing IRMEL-ADA-012 exports and
the private `IrExecuteTaskAckV1` ctypes mirror. There are no native production,
ABI, Ada or Rust changes, and the structured IR coverage inventories are
unchanged.

The following remain out of scope:

- Scheduling task execution and `PrioritizedTrackListCmd` submission.
- Request correlation.
- The other Scheduling metadata families.
- Standalone Disable.
- Buffer registration.

Authoritative interface: vendored pinned IR MEL
`8d9224519f12b44e0b28815755c56a32a28d24a0`. `SchedulingChannel.h` declares
`Return registerMetadataCallback(std::function<void(Channel&, const ExecuteTaskAck* const)>)`.
`ExecuteTaskAck.h` declares exactly two `std::uint32_t` getters.

## Public API

`ams_mel` and `ams_mel.ir` both export the same five objects. Their canonical
`__module__` and pickle path is `ams_mel`.

| Name | Kind |
| --- | --- |
| `ExecuteTaskAck` | Frozen, pickleable dataclass value. |
| `ExecuteTaskAckCounters` | Frozen dataclass of three uint64 counters. |
| `ExecuteTaskAckOpenError` | `MelError` subclass with `registration: CommandReturn \| None`. |
| `ExecuteTaskAckStream` | Unique owner exposing `is_open`, `receive(timeout_ms=0)`, `counters()`, `close()` and context-manager support. |
| `SchedulingChannel.open_execute_task_ack(queue_capacity=16)` | Explicit one-shot registration. |

The stream cannot be constructed directly, copied or pickled. No ctypes
handle, native record or provider object is exported. The added error and
counter types follow the existing Camera, LineOfSightQuaternion and ODM
reception pattern. The Track and Comms metadata error APIs are unchanged.

## Field mapping

| Upstream getter | Pinned type | C field | Python field |
| --- | --- | --- | --- |
| `getCommandID()` | `std::uint32_t` | `command_id : uint32_t` | `command_id : int` |
| `getReqId()` | `std::uint32_t` | `request_id : uint32_t` | `request_id : int` |

Both identifiers keep all 32 bits. Zero, `UINT32_MAX`, high-bit, unequal and
duplicate values are all valid and are preserved exactly. No nonzero, equality
or uniqueness rule is applied.

Constructing `ExecuteTaskAck` directly checks that each field is a non-bool
`int` in `[0, UINT32_MAX]`.

An acknowledgement only shows that the provider delivered metadata. It does
not show that a task completed or succeeded, and it is never matched to a
local request. That includes a CommsTest with the same identifiers.

## Registration

`open_execute_task_ack` is allowed while the owner is Attached or Enabled. It
never calls Enable.

The capacity must be a positive integer (not bool) that fits in `size_t`.
Before marking the attempt, Python validates the input and prepares:

- the stream owner;
- the output and registration slots;
- the diagnostic storage.

Each typed Scheduling owner gets one attempt. Python failures before the
native call leave that attempt available: local validation failures, a closed
parent, and preparation failures such as allocation. The attempt is marked
immediately before the native call. A refusal, exception or unknown result
after that point uses it up. Native consumes its own one-shot inside the same
call, so a natively ineligible owner (for example after Enable failed) is
refused with `INVALID_ARGUMENT` before any provider call.

There is no capability-based gate. Registration covers only the ExecuteTaskAck
overload: no Scheduling foundation operation (Open, capabilities, Enable,
Close, views) registers it implicitly. The provider may deliver synchronously
during registration; those values are queued before Open returns.

| Outcome | Python result |
| --- | --- |
| Success | A stream, after checking for a published owner and `registration == SUCCESS`. |
| Provider `NotSupported` | `ExecuteTaskAckOpenError(PROVIDER_FAILED, registration=NOT_SUPPORTED)`, diagnostic `provider does not support ExecuteTaskAck callback`. |
| Provider `Fail` | `registration=FAIL`, diagnostic `ExecuteTaskAck callback registration failed`. |
| Provider `NotImplemented` | `registration=NOT_IMPLEMENTED`, with the same diagnostic as `Fail`. The Return value is what tells them apart. |
| Unknown provider Return | `PROVIDER_FAILED`, `registration=None`. |
| Provider exception | `PROVIDER_EXCEPTION`, `registration=None`. |
| Repeated or ineligible attempt | `INVALID_ARGUMENT`, `registration=None`, no provider call. |
| Inconsistent success (no owner or non-SUCCESS Return) | `PROTOCOL_INCONSISTENCY`. Any published owner is closed exactly once. |

`registration` is never inferred from a status or a diagnostic. The native
status, diagnostic and `diagnostic_required` are kept as returned.

## Reception, counters and errors

Each native owner has one bounded FIFO, filled in successful-enqueue order with
DROP-INCOMING overflow. There is no Python thread and no secondary queue.

`receive(timeout_ms)` validates the timeout with the existing uint32 policy.
Zero means poll. Then it:

1. Receives one event owner.
2. Requests the event view.
3. Checks that the view is non-null, aligned and representable before
   dereferencing it.
4. Copies both identifiers into an `ExecuteTaskAck`.
5. Closes the event.

A value is returned only after the event close has succeeded and consumed the
event.

If a failure happens before the event close was attempted, Python makes one
cleanup attempt and preserves the primary exception. Once event close has been
attempted, it is never retried. That covers a failing status, a raise, a
malformed diagnostic or an unconsumed slot.

When the queue is empty, the native status is reported unchanged:

| Native status | Meaning |
| --- | --- |
| `TIMEOUT` | Registration active. Timeout does not cancel provider work. |
| `STREAM_STOPPED` | Scheduling closed or logically stopped. |
| `PROVIDER_FAILED` | Uncertain provider cleanup, with diagnostic `Scheduling channel cleanup failed; ExecuteTaskAck owner failed`. |

`counters()` returns the three native saturating uint64 counters. Field names
follow the established metadata counter fields: `events_received`,
`events_dropped_queue_full` and `malformed_or_unsupported`.

- A Receive never resets them.
- A null provider payload counts as malformed.
- A failed snapshot allocation also counts as malformed and publishes nothing.
- Callbacks after stop are counted but not queued.

## Ownership and closure

The stream retains neither the public `SchedulingChannel` nor the `Session` nor
the provider library. Native callback state alone controls provider retention.

| Event | Effect on the stream |
| --- | --- |
| Scheduling Close | Stops admission and wakes a blocked Receive. Queued values still drain, then `STREAM_STOPPED`. |
| Public Session Close or collection first | The independently owned Scheduling channel keeps the native graph, so reception continues. |
| Stream Close | Ends consumption only. Scheduling stays open and usable; the provider callback stays registered (upstream has no unregister). No callback quiescence is promised. |
| Pending inherited KeepAlive during Scheduling Close | Physical teardown is deferred until reclamation. Logical stop is immediate. |
| Uncertain deferred detach | The graph is retained permanently and Receive reports `PROVIDER_FAILED` after draining. |
| Retained Scheduling detach failure | Values drain, then `PROVIDER_FAILED`. Only an explicit Scheduling Close retry releases the graph. |
| Provider unload | Already received `ExecuteTaskAck` values are plain Python ints and remain valid. |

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

## Compiled-mock example

Build the test facade and mock with `make test-native`. Run from the checkout
root with `PYTHONPATH=python` and
`AMS_MEL_NATIVE_LIB="$PWD/native/build-tests/lib/libams_mel_c.so.0"`.
`python/tests/test_ir_scheduling_execute_task_ack.py` executes this example.

```python
from pathlib import Path

from ams_mel import ComponentLocation, UciId
from ams_mel.ir import ExecuteTaskAck, SchedulingConfig, Session

mock_provider = Path("native/build-tests/test-providers/libmock_ir_provider.so").resolve()
config = SchedulingConfig.new(
    UciId(bytes(range(0xA0, 0xB0)), "IR scheduling channel"),
    UciId(bytes(range(0xF0, 0x100)), "test platform"),
    ComponentLocation(1.25, -2.5, 3.75, "station-1", "mock-aircraft"),
)

# "sched-ack-sync" delivers four acknowledgements synchronously during registration.
with Session.open(mock_provider, "sched-ack-sync", "") as session:
    with session.open_scheduling_channel(config) as scheduling:
        with scheduling.open_execute_task_ack(queue_capacity=8) as acks:
            scheduling.enable()  # Explicit; registration never enables.
            received = tuple(acks.receive(timeout_ms=1000) for _ in range(4))
            counters = acks.counters()

# Owned values outlive the stream, Scheduling owner, Session and provider.
assert received[1] == ExecuteTaskAck(command_id=0xFFFFFFFF, request_id=0xFFFFFFFF)
assert counters.events_received == 4
for ack in received:
    print(f"command {ack.command_id:#010x} request {ack.request_id:#010x}")
```

## Qualification

QUALIFICATION_PLACEHOLDER

## Limitations

- Qualification uses only the compiled mock provider. No real provider, Squall
  or hardware run is claimed.
- No callback quiescence is promised after stream Close, and no unregister
  exists upstream.
- Event-view validation checks null, alignment and representable extent. It
  cannot prove that a structurally valid address is mapped memory; the native
  ABI contract stays responsible for that.
- `ExecuteTaskAck` is not correlated with any request and does not report task
  success.
- The other Scheduling metadata families, task execution, standalone Disable
  and Buffer registration remain Python parity gaps.
