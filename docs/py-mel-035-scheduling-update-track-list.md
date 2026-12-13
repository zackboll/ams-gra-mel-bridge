# PY-MEL-035 — Safe Python Scheduling UpdateTrackListResponse reception

Python now exposes the pinned `SchedulingChannel::registerMetadataCallback(UpdateTrackListResponse)`
overload. This slice adds only metadata reception. It leaves native production
code, the C ABI, Rust, Ada and the authoritative Ada inventory unchanged.
`TaskEvents` and `ScanPerformanceReport` remain outside this Python slice, as do
Scheduling execution and `PrioritizedTrackListCmd` submission.

## Public API and payload

`SchedulingChannel.open_update_track_list(queue_capacity=16)` returns a unique
`UpdateTrackListStream`. It supports `is_open`, `receive(timeout_ms=0)`,
`counters()`, `close()` and context management. Both `ams_mel` and `ams_mel.ir`
export the same `TrackListResponse`, `UpdateTrackListResponse`,
`UpdateTrackListCounters`, `UpdateTrackListOpenError` and `UpdateTrackListStream`.
Their canonical import and pickle module is `ams_mel`. Values and the open
error can be pickled; stream owners cannot be directly constructed, copied or
pickled.

| Pinned getter | C field | Python field |
| --- | --- | --- |
| `getCommandID()` | `uint32_t command_id` | `command_id`: exact built-in `int`, 0 through `UINT32_MAX` |
| `getTrackListResponse()` | `uint32_t response` | `response`: exact `TrackListResponse` |

The immutable report holds only Python values. The identifier keeps all 32
bits; zero, high bits, duplicate IDs and numerically out-of-order IDs are all
valid. Delivery order is FIFO, never sorted or deduplicated by command ID.

| Pinned alternative | `TrackListResponse` (`IntEnum`) | Value |
| --- | --- | ---: |
| `None` | `NONE` | 0 |
| `Rejected` | `REJECTED` | 1 |
| `RejectedExpired` | `REJECTED_EXPIRED` | 2 |
| `Accepted` | `ACCEPTED` | 3 |

`NONE` is not Python `None`. Both rejections are ordinary reports, not MEL
errors or timeouts. `ACCEPTED` is not independent evidence of scheduling
success or task execution. `TrackListResponse` is the canonical Python receipt
enum to reuse in any future safe prioritized-request API; there is no second
enum for metadata. Unknown receipts are not mapped to `NONE`.

## Registration, errors and lifetime

- Explicit registration is allowed while Attached or Enabled. It never
  enables, infers eligibility from capabilities, or registers any other
  callback. It supports synchronous delivery and the existing native
  capability-query reentry contract. Capacity must be a positive `size_t`;
  timeout must be a uint32 count of milliseconds. Capacity, timeout, identifier
  and each uint64 counter field require exact `int` (not `bool` or subclasses).
- The family has one attempt per Scheduling owner. Python rechecks parent
  openness and the family one-shot after preparing the final arguments and
  diagnostics. Local validation and preparation failures do not consume the
  attempt; native invocation does, including refusal, exception or uncertainty.
- `UpdateTrackListOpenError` carries `kind`, `native_status`, `diagnostic`,
  `diagnostic_required` and `registration` (`CommandReturn | None`). It
  distinguishes `FAIL`, `NOT_IMPLEMENTED`, `NOT_SUPPORTED` and `BAD_POINTER`.
  Unpublished or unknown Returns give `None`, never a guess from text. A failed
  or inconsistent publication gets one best-effort owner cleanup, without
  replacing the primary exception. Non-`MelError` failures are not wrapped.
- `receive(0)` polls. Positive timeouts bound only the wait and do not cancel
  provider work. Python validates the complete fixed event view (non-null,
  aligned, representable extent) before reading it. An unknown receipt in that
  view rejects the whole report with `PROTOCOL_INCONSISTENCY`. These checks
  cannot prove address provenance or mapped memory; the native ABI must supply
  valid storage until release. The wrapper copies both fields, releases the
  event, and returns the value only after successful release and consumption.
  Cleanup preserves the primary failure and never retries an invoked release.
- The native bounded FIFO drops incoming valid events when full rather than
  evicting queued reports. `UpdateTrackListCounters` snapshots `events_received`,
  `events_dropped_queue_full` and `malformed_or_unsupported` as saturating
  uint64 values. Native null/unknown payloads count as malformed even when full;
  native snapshot allocation failure also counts as malformed. A Python view
  or conversion failure does not alter native counters.
- The stream has no Python worker or secondary queue, and retains neither the
  Python Scheduling owner nor Session. Close stops consumption and discards
  unread reports without unregistering or guaranteeing callback quiescence.
  It is idempotent after a known release. Uncertain Close failures are sticky,
  including on subsequent operations, and are never retried. Finalization is
  non-raising. `is_open` reports local ownership, not operational usability.
- Externally serialize `receive`, `counters` and `close` on the same stream,
  and registration against other operations on its Scheduling owner. The GIL
  is not a native ownership lock. Scheduling Close can wake a blocked Receive;
  queued reports drain before `STREAM_STOPPED` or, after cleanup failure,
  `PROVIDER_FAILED`. Retained direct detach failure permits an explicit
  Scheduling Close retry; deferred detach failure retains the native graph.
  Owned reports remain valid even after the provider unloads.

## Independence and verification boundary

ExecuteTaskAck, TaskExecutingRep, SchedCreatedRep and UpdateTrackListResponse
have independent opt-in attempts, FIFOs, overflow, malformed-input counts and
closure. Python compiled-mock scenarios use two registration orders, close each
family while the others continue receiving, and drain all four after parent
Close. KeepAlive, CommsTest and inherited ChannelCommsTestRep remain independent.

The pinned `send(PrioritizedTrackListCmd)` returns a `RequestFor<TrackListResponse>`;
the callback registration is a separate upstream mechanism. The stream never
submits, creates or completes a future, modifies a cached receipt, cancels an
admitted request, correlates IDs, or enqueues a future completion. A Python
test uses the existing private request bindings with
`sched-prioritized-update-independent`: matching metadata does not complete a
pending request, future completion does not enqueue metadata, a cached receipt
does not change, and stream Close does not cancel a second pending request. No
public Python request owner or submission API is added. The existing native
and Rust tests cover the wider typed-future lifetime cases, including retained
provider state after parent-first closure with a pending prioritized request.
Native C tests, not new Python tests, exercise overlapping callbacks and
admitted-copy teardown.

## Runnable mock example

After `make test-native`, run from the repository root with `PYTHONPATH=python`
and `AMS_MEL_NATIVE_LIB="$PWD/native/build-tests/lib/libams_mel_c.so.0"`.
The compiled mock delivers all four reports during registration while Attached;
no Enable or request is needed.

```python
import os
from pathlib import Path

from ams_mel import ComponentLocation, UciId
from ams_mel.ir import SchedulingConfig, Session, TrackListResponse

providers = Path(os.environ.get("AMS_MEL_TEST_PROVIDER_DIR", "native/build-tests/test-providers"))
mock_provider = (providers / "libmock_ir_provider.so").resolve()
config = SchedulingConfig.new(
    UciId(bytes(range(0xA0, 0xB0)), "IR Scheduling channel"),
    UciId(bytes(range(0xF0, 0x100)), "test platform"),
    ComponentLocation(1.25, -2.5, 3.75, "station-1", "mock-aircraft"),
)
with Session.open(mock_provider, "sched-update-sync", "") as session:
    with session.open_scheduling_channel(config) as scheduling:
        with scheduling.open_update_track_list() as stream:
            reports = tuple(stream.receive(timeout_ms=1000) for _ in range(4))
            assert stream.counters().events_received == 4

# All native owners have closed. The reports are still ordinary Python values.
assert tuple(report.response for report in reports) == tuple(TrackListResponse)
assert tuple(report.command_id for report in reports) == (0, 0xFFFFFFFF, 0x80000001, 0xFFFFFFFF)
for report in reports:
    print(f"{report.command_id:#010x}: {report.response.name}")
```

## Qualification

Created directly from fetched `origin/main`, merge of PR #297:
`b35670987045cbb95c66083474835dbfce0e2b4e`, tree
`a9a1407b5575b8c588cc8122fddb1a82befa7624`. Preflight found no competing
PY-MEL-035 branch or PR. Pinned IR MEL: `8d9224519f12b44e0b28815755c56a32a28d24a0`.
The existing strict C11 layout probe and Python ABI test check the 8-byte
record, alignment 4, offsets 0 and 4, all four receipt constants and all six
function signatures. The test also checks the same four values on the public
enum. The existing exact Scheduling method and binding inventories continue
to reject unrelated operations.

Focused checks after `make test-native`:

```sh
export PYTHONPATH="$PWD/python:$PWD/python/tests"
export AMS_MEL_NATIVE_LIB="$PWD/native/build-tests/lib/libams_mel_c.so.0"
export AMS_MEL_TEST_PROVIDER_DIR="$PWD/native/build-tests/test-providers"
python3 -W error -m unittest -v test_ir_scheduling_update_track_list \
    test_abi.AbiTests.test_private_scheduling_update_track_list_abi
python3 -W error scripts/test_scheduling_update_track_list_python_mutations.py
```

The development run of the new module, ABI, public modules and Scheduling
foundation passed 138 tests before the documented-example test and dedicated
ordinary-rejection test were added. The exact-HEAD PR ledger records the full
local gates, mutation and lifetime campaigns, production ABI/SONAME comparison,
generated Python reference checks, and independently built sanitizer results.
Baseline ASan/UBSan reproduced six unrelated native failures: the deliberate
out-of-range IR Track metadata fixture and five RF ProductRx guard-page cases.
This qualification targets the compiled mock on Linux x86-64, not a real
provider, hardware, Squall, 32-bit targets, or ThreadSanitizer.
