# PY-MEL-029: Track SystemTrackDataResponse submission

## Scope and public contract

`TrackChannel.submit_system_track_data_response(response)` exposes the optional
IR MEL `TrackChannel::send(SystemTrackDataResponse)` overload. It uses the same
input as `ControlChannel.submit_system_track_data_response`, but the channel
claims, native calls, request owners and result wrappers are separate. The new
`TrackSystemTrackDataRequest`, `TrackSystemTrackDataCompleted` and
`TrackSystemTrackDataRejected` are available from both `ams_mel` and `ams_mel.ir`.
No new ABI operations, metadata registration, automatic response, track
processing, or TrackDataUpdate submission is introduced.

| Shared input field(s) | Units and encoding |
| --- | --- |
| `system_time_ns` | Exact signed int64 nanoseconds; no epoch or clock is inferred |
| `command_id`, `request_id`, `track_id` | Three independent exact uint32 integers |
| `range_m`, `range_error_m` | C doubles in meters |
| `range_rate_mps`, `range_rate_error_mps` | C doubles in meters per second |
| `az_el_valid`, `range_valid` | Exact Python `bool`, encoded as uint8 0 or 1 |
| `inertial_az_el`, `az_el_error` | Canonical `AzimuthElevation` pairs; two C doubles in radians per pair |

The shared encoder revalidates the frozen input (including nested fields) at
submission and encodes the validated snapshot. It rejects invalid types and
numeric overflow. All eight double components are preserved, including signed
zero, subnormals, signed infinities and NaN classification (not NaN payload
identity). False validity flags do not zero, normalize or omit numeric fields.

Explicitly enable Track before submitting. An attached-only channel is refused
by native Enabled admission, and a logically closed Track is refused even if
its native handle was retained after detach failure. Each valid call dispatches
the Track ABI once. There is no automatic Enable, capability query, or retry.
A failure after native send does not imply that provider work never started.

## Wait, ownership and metadata

`wait()` polls; a positive exact uint32 millisecond value waits for a finite
interval. Timeout raises `MelError` without consuming or cancelling the request.
Repeated terminal Wait reads the native cache, not another provider send:

- `TrackSystemTrackDataCompleted` holds the owned canonical `C2CommandStatus`
  with the **provider-returned** command ID, five possible `C2CommandState`
  values, 47 possible `C2CannotComply` values, and the complete reason text.
  `C2CommandState.REJECTED` is still a completed result. Even `ACCEPTED` does
  not show that the data was incorporated operationally.
- Only native `COMMAND_REJECTED` returns `TrackSystemTrackDataRejected` with
  `MelErrorCode` and complete diagnostic text. Unknown uint32 codes at the
  Python ABI boundary are represented as `UNKNOWN_0xXXXXXXXX`. Provider
  failures and malformed output raise structured `MelError` instead.

On success the outer diagnostic must be exactly empty and complete; the
borrowed status reason is copied with strict UTF-8 before returning. On MEL
rejection only the active code and diagnostic are examined. If a terminal error
diagnostic is oversized, a zero-time cached Wait reads the full text and must
agree on native status, required size (including NUL), and any active result
fields. Timeout is not reread for diagnostics. Allocation or decoding failure
does not close the request. Pointer checks validate metadata, not arbitrary
native memory readability.

The request is a unique, noncopyable, nonpickleable observer; it retains no
Python Track or Session parent. Externally serialize Wait with Close and submit
with other operations on the Track owner. Prefer explicit Close or a context
manager. A failed Close preparation is retryable; once native Close is invoked,
uncertain consumption disarms the observer and must not trigger another native
Close. Finalization is non-raising and cleanup does not mask application errors.

Timeout and observer Close do not cancel the future or release admission early.
Native work participates in the same Track pending-request domain as
TrackDataUpdate and inherited common operations, and shares the Session's
admission limit with other channels including C2. While work is pending, native
retains the Track/Session/provider graph even after the public owners close.
Deferred detach failure is reported by Wait and can retain the provider graph;
native post-send allocation or launch failure can deliberately retain it
permanently. No recovery from emergency retention is promised.

`track.open_metadata()` remains a separate opt-in four-family FIFO. An
`IRSTTrackReport` delivered synchronously from inside provider send is queued
normally; Wait neither reads it nor uses it as a completion signal. Inbound
`RequestSystemTrackData` does not auto-submit anything.

## Runnable compiled-mock example

From the repository root after `make test-native`:

```sh
export PYTHONPATH="$PWD/python"
export AMS_MEL_NATIVE_LIB="$PWD/native/build-tests/lib/libams_mel_c.so.0"
export AMS_MEL_TEST_MOCK_PROVIDER="$PWD/native/build-tests/test-providers/libmock_ir_provider.so"
```

```python
import os
from ams_mel import (
    AzimuthElevation, C2CannotComply, C2CommandState, C2CommandStatus,
    ComponentLocation, Session, SystemTrackDataResponse, TrackConfig,
    TrackSystemTrackDataCompleted, UciId,
)

config = TrackConfig.new(
    UciId(bytes(range(16)), "IR track channel"),
    UciId(bytes(range(0xF0, 0x100)), "test platform"),
    ComponentLocation(1.25, -2.5, 3.75, "station-1", "mock-aircraft"),
)
response = SystemTrackDataResponse(
    -8765432109876, 0xF1234567, 0xE2345678, 0xD3456789,
    123456.75, -456.125, 12.5, -0.875, True, True,
    AzimuthElevation(-1.25, 0.625), AzimuthElevation(0.03125, -0.015625),
)
with Session.open(os.environ["AMS_MEL_TEST_MOCK_PROVIDER"], "track-response-rich", "") as session:
    with session.open_track_channel(config) as track:
        track.enable()
        with track.submit_system_track_data_response(response) as request:
            result = request.wait(5000)
            request.close()

assert not request.is_open and not track.is_open and not session.is_open
assert result == TrackSystemTrackDataCompleted(C2CommandStatus(
    0xA1B2C3D4, C2CommandState.ACCEPTED, C2CannotComply.NOT_SET,
    "Track system response accepted µ",
))
assert result.status.command_id != response.command_id
```

## Qualification boundaries

All positive functional qualification uses the compiled mock only. The rich
and false-flags fixtures verify actual Track delivery. IEEE checks capture the
ctypes input record before dispatch; the arbitrary-input Track fixture does
not expose C2's raw-bit observation hook. The existing native conversion tests
remain unchanged. Lifecycle tests use deterministic promise release, completion
and owner-reclamation barriers, with permanent retention isolated in child
processes. Track uses release/probe family 5; C2 uses release family 12 and
probe family 11. No real provider or operational behavior is qualified.

The dedicated worktree started at `af80237c9e6fa5eeca40687e8c579de89dbb9c4b`,
tree `1cff5fe30fc11772a5db4d0ddb48709924dde0a4`. Fresh fetches through final
local qualification found the same incorporated `origin/main`; no intervening
merge was needed. Exact delivery identity, hosted checks, and independent
review status are recorded on the PR, not in this commit's own contents.

| Local campaign | Exit | Observed result |
| --- | ---: | --- |
| `make native` (feature and separate clean main worktree) | 0 | Both production facades built |
| `make test-native` | 0 | 1,026 passed; focused `ctest --test-dir native/build-tests -R 'ir_(track\|c2)_system_response'` also passed 5/5 |
| `make test-python` | 0 | 954 passed, plus the native prerequisite |
| `make test-rust` | 0 | 761 passed, 16 ignored, 0 failed across 60 harness reports, plus the native prerequisite |
| `make test-policy` | 0 | 333 Python test executions including nested docs CI |
| `make test-docs-ci` | 0 | 129 passed |
| `make check-ir-api-coverage` | 0 | Inventory audit and 90 regression tests passed |
| `make check` | 2 | Build isolation, native tests, Ada formatting and mock Ada tests/examples completed; final-newline gate failed on the unchanged main baseline |
| `python3 scripts/check_doc_source_integrity.py` | 0 | Passed |
| `python3 scripts/check_final_newlines.py` | 1 | Same eight unrelated documentation/workflow files on both feature and main; no feature file reported |
| `python3 -W error -m compileall -q python/ams_mel python/tests` | 0 | Passed |
| `git diff origin/main --check`; `git diff --check` | 0 | Both passed |
| Focused Python `unittest -v` | 0 | 260 passed: Track and C2 responses, Track metadata/foundation, common ChannelView, CalibrationStatus, EraseCommand, ABI and public exports |
| Repeated `test_ir_track_system_response.LifetimeTests` | 0 | Five passes of 12 isolated child cases each (60 child executions) |
| `python3 -W error docs/tools/python_api_reference.py --output <fresh-dir>` | 0 | Rendered the three new public types and the TrackChannel method |

Production ABI comparison used `nm -D --defined-only --format=posix` on the
separate production facades, then sorted symbol names (with versions) and
types. `diff -u` returned 0: both inventories contained 356 `ams_mel_*`
symbols and one version marker. The normalized inventories had the same SHA-256:
`1ceef9ead5e849ca1ca086cc3d16f596b878ed97213b53578d4f5ceccb90ba3a`.
