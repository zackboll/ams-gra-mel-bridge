# PY-MEL-030 — Safe Python IR TrackDataUpdate

`TrackChannel.submit_track_data_update(update)` binds exactly
`TrackChannel::send(TrackDataUpdate)`. The pinned `@RequiredIfTrackUpdate`
condition applies to providers that allow track updates; it is distinct from
the `@RequiredIfTrack` channel foundation and the optional
`send(SystemTrackDataResponse)`. This completes the Track-specific send and
receive bindings in Python without changing native, Ada, or Rust coverage.
It does not implement track management, prediction, frame transformation,
covariance estimation, operational processing, or automatic responses.

## Input and submission

All 13 fields of the frozen `TrackDataUpdate` are required:

| Fields | Representation |
| --- | --- |
| `platform_id`, `track_id` | Independent exact Python ints, 0 through 2³²−1 |
| `capability_uuid`, `activity_uuid`, `entity_uuid` | Three canonical `UciId` values; 16 bytes and full UTF-8 label each |
| `track_status` | A canonical `TrackStatus` member: `CREATE=0`, `UPDATE=1`, `PREDICT=2`, `DELETE=3`; no sentinel or integer coercion |
| `time_of_validity_seconds`, `time_of_last_update_seconds` | Native doubles in upstream epoch seconds, including negative and fractional values; no inferred epoch or nanosecond conversion |
| `track_position_ecef`, `track_velocity_ecef` | Independent canonical `Directional` XYZ triples in ECEF; no stronger component units inferred |
| `covariance` | `TrackCovariance`: `xx`, `xy`, `xz`, `x_vx`, `x_vy`, `x_vz`, `yy`, `yz`, `y_vx`, `y_vy`, `y_vz`, `zz`, `z_vx`, `z_vy`, `z_vz`, `vx_vx`, `vx_vy`, `vx_vz`, `vy_vy`, `vy_vz`, `vz_vz` |
| `maneuver_probability`, `track_quality` | Independent native doubles, not clamped to descriptive ranges |

The 21 covariance terms are not the navigation covariance type. They pass
independently and do not imply a matrix, missing terms, or positive
semidefiniteness. All 31 doubles use the existing numeric policy: conversion
overflow is refused; signed zero, subnormals, signed infinities and NaN
classification survive (not necessarily NaN payload bits).

Construction has no provider side effects. It and submission both validate
the complete record. UUID bytes and labels are canonicalized without primitive
subclass hooks; labels may be empty but must be strict UTF-8 without NUL.
Fields are captured before numeric conversion can run caller code. Native
encoding uses only validated captures and retains all three label buffers
through the synchronous submit call.

Open Track, then explicitly enable it. An Attached-only channel is refused by
native admission; a logically closed channel is refused in Python, including
one retained after a detach failure. The parent is rechecked after preparing
the call. Submit dispatches once, with no implicit Enable, capability query,
metadata registration, or retry. An error after native send does not imply
that work was never admitted.

## Wait, rejection and ownership

The six public types are available from `ams_mel` and `ams_mel.ir`. The unique
`TrackDataUpdateRequest` is distinct from both SystemTrackDataResponse owners
and the common `ReturnRequest`. It cannot be copied or pickled and retains no
Python Track or Session parent. `wait(0)` polls; a positive exact uint32
millisecond timeout bounds the native wait. Timeout is not cancellation.

- `TrackDataUpdateCompleted` owns the shared `C2CommandStatus`, with the
  provider's command ID, exact state and reason, and complete reason text.
  A CommandStatus whose own state is `REJECTED` is still completed. A
  successful Wait does not prove operational incorporation or physical action.
- Only native `COMMAND_REJECTED` produces `TrackDataUpdateRejected`. It owns
  the `MelErrorCode` and complete description. Unknown uint32 rejection codes
  from the ABI use `UNKNOWN_0xXXXXXXXX`; malformed upstream error codes may
  instead be reported by native as provider failures.

Success requires an empty complete diagnostic and no error code. Terminal
results are cached in native code, not obtained by resending. An oversized
terminal diagnostic is reread with zero timeout using the required byte count
including NUL, then checked against the original status, length, and active
result fields. Rejection does not read inactive CommandStatus fields; timeout
does not trigger a diagnostic reread. Malformed data fails closed. A Python
allocation or conversion failure does not consume the native request. Pointer
checks validate metadata, not arbitrary native memory readability.

Use explicit `close()` or a context manager and serialize Wait and Close on
the same observer. Successful Close is idempotent and finalization is
non-raising. A preparation error can leave Close retryable; after invocation,
uncertain ownership is disarmed and never released twice. Context exit does not
replace a body exception with a cleanup failure.

Native Track counts both sends and inherited common requests together; Session
admission is also shared across its channels. Observer Close releases neither
the admission slot nor the pending work. Public Track and Session can close
before a future completes. Native defers provider teardown until the final
pending operation relinquishes its claim. Deferred detach failure is cached as
`deferred Track cleanup failed`; post-send allocation or worker-launch failures
can retain the graph permanently. No recovery from emergency retention is
promised.

The opt-in four-family Track metadata FIFO is independent. Synchronous
`IRSTTrackReport` delivery inside provider send is queued normally. Waiting
does not consume metadata, metadata Close does not cancel either future, and
inbound `RequestSystemTrackData` never submits an automatic response.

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
    C2CannotComply, C2CommandState, C2CommandStatus, ComponentLocation, Session, UciId,
)
from ams_mel.ir import Directional, TrackConfig, TrackCovariance, TrackDataUpdate
from ams_mel.ir import TrackDataUpdateCompleted, TrackStatus

def identity(seed, label):
    return UciId(bytes(seed + i * 3 for i in range(16)), label)

config = TrackConfig.new(
    UciId(bytes(range(16)), "IR track channel"),
    UciId(bytes(range(0xF0, 0x100)), "test platform"),
    ComponentLocation(1.25, -2.5, 3.75, "station-1", "mock-aircraft"),
)
update = TrackDataUpdate(
    platform_id=0xF1234567,
    capability_uuid=identity(0x10, "capability-α"),
    activity_uuid=identity(0x40, "activity-β"),
    track_id=0xE2345678,
    entity_uuid=identity(0x70, "entity-€"),
    track_status=TrackStatus.PREDICT,
    time_of_validity_seconds=-12345.25,
    time_of_last_update_seconds=1700000000.875,
    track_position_ecef=Directional(-1.25, 2.5, -3.75),
    track_velocity_ecef=Directional(4.125, -5.25, 6.5),
    covariance=TrackCovariance(
        xx=1.01, xy=2.02, xz=3.03, x_vx=4.04, x_vy=5.05, x_vz=6.06,
        yy=7.07, yz=8.08, y_vx=9.09, y_vy=10.10, y_vz=11.11,
        zz=12.12, z_vx=13.13, z_vy=14.14, z_vz=15.15,
        vx_vx=16.16, vx_vy=17.17, vx_vz=18.18, vy_vy=19.19, vy_vz=20.20, vz_vz=21.21,
    ),
    maneuver_probability=0.625,
    track_quality=12.75,
)
with Session.open(os.environ["AMS_MEL_TEST_MOCK_PROVIDER"], "track-update-rich", "") as session:
    with session.open_track_channel(config) as track:
        track.enable()
        with track.submit_track_data_update(update) as request:
            result = request.wait(5000)
            request.close()

assert not request.is_open and not track.is_open and not session.is_open
assert result == TrackDataUpdateCompleted(C2CommandStatus(
    0xF0E1D2C3, C2CommandState.ACCEPTED, C2CannotComply.NOT_SET, "Track update accepted µ",
))
```

## Qualification boundary

Positive qualification uses the compiled mock only. The rich fixture verifies
all 13 fields independently in the provider. Separate ctypes-boundary tests
inspect the actual record for exhaustive IEEE and hostile-input cases; those
observations do not claim provider-side raw-bit inspection. Isolated process
tests use separate update/response barrier files for operation-specific release
and native completion and reclamation probes to establish teardown. The
`completion-scale` gate and native completion probe family 5 are shared by
both Track sends. No real provider, Squall, or hardware is qualified.

## Qualification ledger

The dedicated worktree started at freshly fetched `origin/main`
`5f224d1c932fd0ec67f335a79586cba238152a8d` (tree
`6c0412fdca7463748cdc6e9f6a5c17d54d5d1528`). PR #270 had merged; no
overlapping task was found. The branch incorporated main
`b2096409b35eff2040efb37ef84ab5ee95373f76` (tree
`355886543211b828a6bde731e1c8d0ca3c9c4dcc`, including PR #273) by ordinary
Git merge. Final commit/tree, hosted checks, and independent review are
recorded on the PR so the source need not change after exact-HEAD validation.

The feature and a separate production build of incorporated main exported
the same 362 versioned `ams_mel_*` symbols and one version marker. Comparing
sorted names (including versions) and types from `nm -D --defined-only
--format=posix` returned 0. Both inventories had SHA-256
`329485d7f1fb3738efe108e3f224e700d7e7bade97e8aa09050d18ae25a78cbb`.

`make native`, `make test-native` (1,064 tests), `make test-policy` (334 test
executions including docs CI), `make test-docs-ci` (129 tests), and
`make check-ir-api-coverage` (audit and 92 tests) returned 0. Source integrity,
final-newline, warning-as-error Python byte-compilation, and Git whitespace
checks returned 0. The Python reference generator and runtime qualification
against the production ABI also returned 0; the reference includes all six
new types and `TrackChannel.submit_track_data_update`.
