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

`ams_mel` and `ams_mel.ir` both export the same four new types, and
`SchedulingChannel` gains one method. The canonical `__module__` and pickle
path of each type is `ams_mel`.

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

Constructing `ExecuteTaskAck` directly checks that each field is an exact
`int` in `[0, UINT32_MAX]`.

**Exact integers.** Each identifier, `queue_capacity` and `timeout_ms` must
have type exactly `int`. Bool and every `int` subclass are refused with
`INVALID_ARGUMENT` before any native call. The reason: ctypes converts an
integer modulo the C width, while a subclass's comparison hooks could pass a
range check (for example, `c_size_t` of a forged `-1` becomes `SIZE_MAX`). The
existing PY-MEL-024/025/029/030 operations follow the same policy.

An acknowledgement only shows that the provider delivered metadata. It does
not show that a task completed or succeeded, and it is never matched to a
local request. That includes a CommsTest with the same identifiers.

## Registration

`open_execute_task_ack` is allowed while the owner is Attached or Enabled. It
never calls Enable.

The capacity must be a positive exact `int` that fits in `size_t`.
Before marking the attempt, Python validates the input and prepares:

- the stream owner;
- the output and registration slots;
- the diagnostic storage.

Each typed Scheduling owner gets one attempt. Python failures before the
native call leave that attempt available: local validation failures, a closed
parent, and preparation failures such as allocation. The attempt is marked
immediately before the native call, after Python has rechecked, following all
argument and diagnostic preparation, that the parent is open and the attempt
is unused. A refusal, exception or unknown result after that point uses it up. Native consumes its own one-shot inside the same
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
status, diagnostic and `diagnostic_required` are kept as returned. Only
`MelError`s are wrapped as `ExecuteTaskAckOpenError`. Any other exception from
preparation or invocation (for example `MemoryError` or `KeyboardInterrupt`)
propagates unchanged after the single cleanup attempt.

## Reception, counters and errors

Each native owner has one bounded FIFO, filled in successful-enqueue order with
DROP-INCOMING overflow. There is no Python thread and no secondary queue.

`receive(timeout_ms)` validates the timeout as an exact `int` under the
existing uint32 policy.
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

### Base and prerequisite

PR #277 (PY-MEL-031) was merged before this task. Its final HEAD
`ea35f1c263aa9dda0a597c039dbae02b030e255b` was verified against the merge
commit `cd687db92544d654abab639b60caeb9519e20002`. They have the same tree
(`fe5807c27b27def81c6c98fd83ea2c850539cd53`), and the PR head is an ancestor
of `main`.

The feature branch was created from `cd687db`. A normal merge then
incorporated `main` `33d3a6ff0c75ed43517a3026c0c4e5507a245edc`, which added
#281 IRMEL-ADA-034 and #282 RUST-IR-027. There were no conflicts. The feature
diff against `main` contains only the Python sources, tests and this document.

### Tests added

`python/tests/test_ir_scheduling_execute_task_ack.py` has 36 tests. The
`CompiledMockTests` class runs 27 isolated child-process scenarios against the
compiled mock provider and the test facade's ExecuteTaskAck probes. It covers:

- full-width, duplicate and FIFO values after provider unload;
- Attached synchronous and Enabled registration;
- all five registration outcomes, the repeated attempt and the ineligible
  owner;
- DROP-INCOMING overflow, null payloads, the armed copy failure and counter
  preservation;
- Receive woken from another thread by provider delivery and by Scheduling
  Close;
- Scheduling-, Session- (Close and collection), stream- and GC-first closure,
  and late callbacks;
- independence from inherited KeepAlive, CommsTest and working
  `ChannelCommsTestRep` reception;
- a pending request with deferred and permanently retained cleanup;
- retained detach;
- the non-quiescing in-flight callback;
- zero implicit registration during foundation operations.

Every scenario checks that no other Scheduling-specific operation was reached,
using both the Python FFI spies and the provider counters.

In-process tests use the compiled mock with faults injected only at the
private ctypes boundary. They cover:

- null, misaligned and overflowing event views;
- view, receive and counter failure statuses;
- malformed diagnostics;
- event-close and stream-close ambiguity;
- open-path inconsistency and preparation failure;
- the published Return separately from the native status;
- finalization and context semantics;
- the documented example;
- forged and benign `int` subclasses for capacity, timeout and both
  identifiers (no native call and no one-shot consumption);
- the parent and one-shot recheck after final preparation.

Public-surface tests were updated in `test_public_modules.py`, `test_abi.py`
and `test_ir_scheduling_foundation.py`.

Seven deliberate implementation mutants were each detected by the suite:

- swapped fields;
- removed view check;
- retried event close;
- one-shot consumed before validation;
- invented Return;
- ignored registration Return;
- forgotten close error.

Four further mutants of the exact-int and dispatch-recheck guards were also
each detected. Nine high-risk child scenarios passed 225 of 225 repeated
executions.

### Local gates

Exact candidate `d331e28d91bf1d502f08f62f6544aa6cf4c2ae19`, tree
`cb806037305de48fbe4ab7ff0729de5fc5e733a5`. All gates ran sequentially and
each exit code was recorded. Ada used GNAT 16.1.0 and GPRbuild 26.0.1.

| Command | Result |
| --- | --- |
| `make native` | 0 |
| `make test-native` | 0; 1,117 / 1,117 |
| `make test-python` | 0; `Ran 1034`, `OK` |
| `make test-rust` | 0; 834 passed, 0 failed, 16 existing ignores |
| `make test-ada` | 0; 58 PASS |
| `make test-policy` | 0; 339 executions in 14 suites, including docs CI |
| `make check-ir-api-coverage` | 0; 93 tests |
| `make check` | Recorded in the PR ledger for the exact final HEAD |
| `scripts/check_doc_source_integrity.py`, `scripts/check_final_newlines.py`, `python3 -W error -m compileall -q python/ams_mel python/tests`, `git diff --check` | 0 |

Later commits made the documented-example test locate the provider through
`AMS_MEL_TEST_PROVIDER_DIR` and corrected the independent review's P2 finding
(exact-int validation and the dispatch recheck). The PR ledger records the
complete gate rerun on the final HEAD.

### Generated Python reference

`python3 -W error docs/tools/python_api_reference.py --output <dir>` exited 0.
The generated pages and inventory contain all four new types and
`SchedulingChannel.open_execute_task_ack`. The native-backed check
`scripts/qualify_python_reference.py` reported `qualified` against the test
facade, covering 53 source files.

### Production ABI

Independent Release builds were made of `main` `33d3a6f` and the feature. Both
produced identical `nm -D --defined-only --format=posix` inventories: 362
`ams_mel_*` exports plus `AMS_MEL_0.1`, with SHA-256
`cf97366155413696b62d40e3c71dcc73cf829415bdf6aaab291c94bf0f04ffeb`. Neither
contains test hooks. Both have SONAME `libams_mel_c.so.0`. The production ABI
is unchanged.

### ASan/UBSan

Configuration: Clang 19.1.7 with
`-fsanitize=address,undefined -fno-sanitize-recover=all -shared-libasan`,
`detect_leaks=0` and `halt_on_error=1`. No suppressions were used. The feature
and `main` were built independently from separate worktrees.

| Campaign | Feature | `main` |
| --- | --- | --- |
| Focused native set | 569 / 570 | 569 / 570 |
| Full native suite | 1,111 / 1,117 | 1,111 / 1,117 |
| Python against the sanitized facade (preloaded ASan runtime): ExecuteTaskAck, Scheduling foundation, public modules, ABI, common comms | all `OK`, 0 sanitizer reports | all `OK` except the new module, which does not exist there |

The failure sets on the feature and `main` are identical, with no new failure.
These are the six established unrelated failures, still present and not
suppressed:

- `ir_track_metadata_contract`: the deliberate `HotRegionTypeEnum` value-4
  fixture.
- Five `rf-product-rx-*` guard-page cases:
  `rf-product-rx-large-mid-callback-close`,
  `rf-product-rx-large-registration-throw-active`,
  `rf-product-rx-extra-large-mid-callback-close`,
  `rf-product-rx-extra-large-pages` and
  `rf-product-rx-extra-large-registration-throw-active`.

This is not a completely passing sanitizer campaign.

The first sanitized Python run of the new module hit a single fixture
error: the documented-example test resolved the provider relative to the
checkout. The test was corrected as described above, and the module then
passed 31 of 31 under the sanitized facade.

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
