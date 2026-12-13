# PY-MEL-037 — Safe Python Scheduling ScanPerformanceReport metadata reception

`SchedulingChannel.open_scan_performance(queue_capacity=16)` explicitly opts in
to the existing optional `ScanPerformanceReport` callback. Python now exposes
**six of six Scheduling-specific metadata families**: ExecuteTaskAck,
TaskExecutingRep, SchedCreatedRep, UpdateTrackListResponse, TaskEvents and
ScanPerformanceReport. Each registration, capacity, queue, counter snapshot and
stream close is independent. This is not whole-channel or 11/11 coverage: the
five Scheduling-specific command operations remain separate work. No command
submission, request correlation, lifecycle control, algorithm, or native ABI
change is introduced. Authoritative Ada classifications are unchanged.

## Owned snapshots and field fidelity

`ScanPerformanceReport`, `ScanPerformanceStream`, `ScanPerformanceCounters` and
`ScanPerformanceOpenError` are canonical in `ams_mel` and also available from
`ams_mel.ir`. A report holds independent `commanded` and `achieved` scans, both
the existing `ScanParameters` type. Each contains these 19 leaf fields:

| Field | Representation |
| --- | --- |
| `elevation_defined_with_range_and_altitude` | `bool` |
| `center_az_rad` | binary64 radians |
| `center_el_rad` | binary64 radians |
| `center_frame_ref_el` | `CoordinateFrameReference` |
| `center_frame_ref_az` | `CoordinateFrameReference` |
| `scan_width_rad` | binary64 radians |
| `scan_height_rad` | binary64 radians |
| `scan_type.continuous_scan` | uint32 |
| `scan_type.returning` | uint32 |
| `scan_type.agile_scan` | uint32 |
| `scan_id` | uint32 |
| `scan_rate_rad_per_second` | binary64 radians per second |
| `preferred_revisit_interval_seconds` | binary64 seconds |
| `required_revisit_interval_seconds` | binary64 seconds |
| `max_range_of_interest_m` | uint32 meters |
| `min_range_of_interest_m` | uint32 meters |
| `elevation_scan_center_altitude_m` | uint32 meters |
| `elevation_scan_center_range_m` | uint32 meters |
| `degradation_method` | `DegradationMethod` |

The three `ScanType` controls are raw integers, not flags. All eight uint32
scalars per scan retain zero, high bits and `UINT32_MAX`. The elevation flag
must be 0 or 1; the two frames must be INERTIAL or AIRCRAFT; degradation must
be CAPACITY, VOLUME, RANGE or REVISIT. An invalid discriminator in either
fixed view rejects the entire report with `PROTOCOL_INCONSISTENCY`. All
fourteen binary64 slots preserve signed zeros, signed subnormals, finite
values, infinities and quiet/signaling NaN payload bits on the qualified
CPython target. Tests write and compare their representations, not float
equality. This does not make guarantees about later floating-point arithmetic.
Inactive fields survive without interpretation, unit conversion, normalization
or checks of physical feasibility. Existing C2 ModeCommand construction and
outbound conversion are unchanged.

## Registration, errors and ownership

- Registration is explicit, one-shot while Attached or Enabled, and may
  deliver synchronously. It does not Enable or gate on advertised metadata
  capability. Capacity is a positive `size_t`; `receive(timeout_ms=0)` takes a
  uint32 millisecond count (zero polls, timeout does not cancel). Capacities,
  timeouts and counters require exact built-in integers, not `bool` or
  integer subclasses. Local Python preparation failure does not consume the
  attempt. Python rechecks parent openness and the one-shot immediately
  before native dispatch; it does not retry a dispatched call. Native provider
  entry consumes its family attempt, even on refusal or exception.
- `ScanPerformanceOpenError` preserves the native/safe error independently of
  `registration`, a recognized `CommandReturn` or `None` for unknown or
  unpublished Returns. `NOT_SUPPORTED` is distinct from the other refusals.
  A contradictory success is a protocol error. Unexpected owners are released
  once on failure without replacing the primary error; non-`MelError`
  exceptions propagate unchanged.
- `receive()` checks the entire fixed view before dereference (non-null,
  alignment, representable extent). On LP64 the C/ctypes report is 224 bytes,
  alignment 8, nested offsets 0 and 112. Structural checks do not establish
  mapped-memory provenance; the native ABI must provide live backing until
  event release. Both scans are copied while that storage is live. No result
  is returned before successful event release and owner consumption. A
  failing or uncertain release is not retried. Owned immutable reports and
  counter snapshots survive all native owners and DSO unload and support
  pickle, as does the open error. Unique stream owners cannot be constructed
  directly, copied or pickled.
- `counters()` returns a snapshot of `events_received`,
  `events_dropped_queue_full` and `malformed_or_unsupported`. The native
  counters saturate at `UINT64_MAX` and count callbacks, not Python receive
  calls. Invalid data is classified even at capacity. The bounded FIFO drops
  valid incoming reports when full; allocation failure rejects the whole event.
- `close()` or context exit discards only that stream's unread reports; it
  does not unregister, affect the other receivers or cancel requests. An
  uncertain stream-close failure stays sticky. Finalization is non-raising
  and never repeats an invoked release. `is_open` describes local handle
  ownership, not provider health. Parent close stops admission and allows the
  queue to drain before `STREAM_STOPPED` or (on failed cleanup)
  `PROVIDER_FAILED`. The stream retains neither the Python parent nor Session.
  Externally serialize same-stream receive, counters, and close, and serialize
  registration with other operations on the parent owner. The GIL is not a
  serialization or ownership guarantee. Close does not promise provider
  callback quiescence.

## Runnable mock-only example

After `make test-native`, run the following from the repository root with
`PYTHONPATH=python AMS_MEL_NATIVE_LIB="$PWD/native/build-tests/lib/libams_mel_c.so.0"`
set for the Python command:

```python
import os
from pathlib import Path

from ams_mel import ComponentLocation, Session, UciId
from ams_mel.ir import ScanPerformanceCounters, SchedulingConfig

providers = Path(os.environ.get("AMS_MEL_TEST_PROVIDER_DIR", "native/build-tests/test-providers"))
provider = (providers / "libmock_ir_provider.so").resolve()
config = SchedulingConfig.new(
    UciId(bytes(range(0xA0, 0xB0)), "IR Scheduling channel"),
    UciId(bytes(range(0xF0, 0x100)), "test platform"),
    ComponentLocation(1.25, -2.5, 3.75, "station-1", "mock-aircraft"),
)
with Session.open(provider, "sched-performance-sync", "") as session:
    with session.open_scheduling_channel(config) as scheduling:
        with scheduling.open_scan_performance() as stream:
            report = stream.receive(timeout_ms=1000)
            counts = stream.counters()

assert (report.commanded.scan_id, report.achieved.scan_id) == (17, 0xF0000003)
assert counts == ScanPerformanceCounters(21, 0, 7)
print(f"{report.commanded.scan_id} {report.achieved.scan_id}; {counts.events_received} received, "
      f"{counts.events_dropped_queue_full} dropped, {counts.malformed_or_unsupported} malformed")
```

## Qualification boundary

Starting main was `05220a0b3b5322a6b08538ecabc592f6906acfce` (including PR
#303 at `35d8bd595adb965a7264e07100cd99b7074dfd8f`). During preflight and
implementation PR #305 merged; the incorporated base is
`76a3f72b19f2fbe6aae8c37878bec048758f52b1`. Its native shutdown and ownership
changes prevent reusing the PY-MEL-036-R1 native artifacts. The production
comparison for this Python-only change uses the incorporated base, not the
362-export inventory before #305. Qualification is compiled-mock only on Linux
x86-64 with CPython 3.13.5; no Squall, real provider, hardware, ThreadSanitizer,
or 32-bit qualification is claimed.

The implementation and tests were qualified on `11991bc39c3d1ed1a1c28cd3bacd50911c8c127e`
(tree `d2cef2b206368b5802dcda9f6db38c7b74b7fa68`). The delivery ledger on PR
#306 tracks the final HEAD and trial merge separately from the tested source.

| Local check | Result |
| --- | --- |
| `make check` (Unix Makefiles) | Exit 0: build-tree isolation, 11 production shutdown cases, 1,306 native cases, Ada formatting, smoke suite and public examples. |
| `ctest --test-dir native/build-tests -R '^ir_scheduling_performance_' --no-tests=error --output-on-failure` | Exit 0; 18/18, including the C11 layout test. Related native regression selection: 361/361. |
| Focused `python3 -W error -m unittest -v` | Exit 0; 317 tests including the 24 new tests, existing Scheduling, C2 general-mode, public modules, ABI and shutdown. ScanPerformance C11/ctypes probe also passed with `CC=clang-19`. |
| `make test-python` | Exit 0; native prerequisite passed 1,306/1,306, all 1,195 Python tests passed, and `compileall` passed. |
| `python3 -W error scripts/test_scheduling_scan_performance_python_mutations.py` | Exit 0; 4 original controls, 10 intended assertion failures, 4 restored controls. Also passed against the instrumented facade. |
| Clang 19 ASan/UBSan, focused CTest and Python | Exit 0: 18/18 ScanPerformance, 158/158 related native, 239/239 focused Python and 1/1 shutdown after building the additional RF mock. No suppressions; leak checks off for retention scenarios. A non-retaining, leak-enabled native selection passed 9/9. |
| Deterministic lifetime repetitions | Exit 0; 80/80 ordinary and 80/80 instrumented Python subprocesses; 60/60 instrumented native executions. |
| `make test-policy`; `make check-ir-api-coverage` | Both exit 0; 339 policy unittest executions and 96 coverage controls. Audit: 127 headers, 148 operations, 68 `safe_ada`. |
| Pinned `docs/tools/docs_ci.py build`; production-backed `scripts/qualify_python_reference.py` | Both exit 0 using GNATdoc 26.0.0 and enhancer 0.1.8. The generated Scheduling method and all four type pages are present. |
| Final-newline, source-integrity, `compileall` and `git diff --check` | Exit 0; 825 vendor files unchanged, no native, Ada or Rust delta. |
| Production ABI | 363 unchanged `AMS_MEL_0.1` exports, no test hooks; SONAME `libams_mel_c.so.0`. The public example also passed using the production facade. |

The complete sanitizer campaign was not repeated. The five RF protected-page
failures and the Track invalid-enum UBSan failure remain unresolved, as do the
separate RF interval-event timeout and historical lifetime/teardown findings.
See the [PY-MEL-036-R1 ledger](https://github.com/zackboll/ams-gra-mel-bridge/pull/303#issuecomment-7665176964)
and the [RUST-IR-030 sanitizer findings](rust-ir-030-scheduling-schedule-created.md#sanitizer-findings).
