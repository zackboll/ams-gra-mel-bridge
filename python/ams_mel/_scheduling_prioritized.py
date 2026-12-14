"""Owned PrioritizedTrackList values and private Scheduling marshaling."""

from __future__ import annotations

import ctypes
from dataclasses import dataclass, fields
import sys

from . import _native
from ._errors import ErrorKind, _local_error
from ._scheduling_execute_task_ack import _exact_uint32
from ._scheduling_schedule_created import RangeAzimuthElevation
from ._scheduling_task_executing import (
    TaskKind, _exact_enum, _exact_signed, _INT32_MIN, _INT32_MAX, _INT64_MIN, _INT64_MAX,
)
from ._validation import _SIZE_T_MAX


@dataclass(frozen=True, slots=True)
class SchedulingTrackData:
    """One complete TrackData element, not a fixed TrackTask target.

    The timestamp is signed 64-bit nanoseconds with no inferred epoch. Both
    track IDs are signed 32-bit; priorities, precedences and the command ID
    are unsigned 32-bit. Booleans and the canonical :class:`TaskKind` member
    are exact. Position and velocity each own the four independent binary64
    components of :class:`RangeAzimuthElevation`.
    """

    timestamp_ns: int
    track_id: int
    irst_priority: int
    reserved_priority: int
    irst_precedence: int
    reserved_precedence: int
    is_skippable: bool
    maintain_outside_fos: bool
    irst_track_id: int
    position: RangeAzimuthElevation
    velocity: RangeAzimuthElevation
    task: TaskKind
    command_id: int

    def __post_init__(self) -> None:
        values = _capture_track(self)
        _validate_track(values)
        object.__setattr__(self, "position", RangeAzimuthElevation(*values[9]))
        object.__setattr__(self, "velocity", RangeAzimuthElevation(*values[10]))


@dataclass(frozen=True, slots=True)
class SchedulingPrioritizedTrackListCommand:
    """Owned ordered PrioritizedTrackList command with independent count.

    Supply a tuple or list of :class:`SchedulingTrackData`. The owned tuple
    preserves empty input, order and duplicates; ``track_count`` is a uint32
    and need not equal its length. Times are signed 64-bit nanoseconds and
    ``command_id`` is a uint32, independent of the entry IDs.
    """

    schedule_time_ns: int
    time_to_live_ns: int
    command_id: int
    track_count: int
    tracks: tuple[SchedulingTrackData, ...]

    def __post_init__(self) -> None:
        _, _, _, _, tracks = _capture_command(self, constructing=True)
        object.__setattr__(self, "tracks", tuple(
            SchedulingTrackData(*row[:9], RangeAzimuthElevation(*row[9]),
                                RangeAzimuthElevation(*row[10]), *row[11:])
            for row in tracks
        ))


def _snapshot(value, model: type) -> tuple:
    if type(value) is not model:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, f"expected {model.__name__}")
    try:
        return tuple(getattr(value, field.name) for field in fields(model))
    except AttributeError as error:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, f"incomplete {model.__name__}") from error


def _capture_track(track: SchedulingTrackData) -> tuple:
    row = _snapshot(track, SchedulingTrackData)
    return (*row[:9], _snapshot(row[9], RangeAzimuthElevation),
            _snapshot(row[10], RangeAzimuthElevation), *row[11:])


def _validate_track(row: tuple) -> int:
    _exact_signed(row[0], "timestamp_ns", _INT64_MIN, _INT64_MAX, "int64_t")
    _exact_signed(row[1], "track_id", _INT32_MIN, _INT32_MAX, "int32_t")
    for name, value in zip(("irst_priority", "reserved_priority", "irst_precedence",
                            "reserved_precedence"), row[2:6]):
        _exact_uint32(value, name)
    if type(row[6]) is not bool or type(row[7]) is not bool:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, "track flags must be bool")
    _exact_signed(row[8], "irst_track_id", _INT32_MIN, _INT32_MAX, "int32_t")
    if any(type(component) is not float for point in row[9:11] for component in point):
        raise _local_error(ErrorKind.INVALID_ARGUMENT, "position and velocity require exact float components")
    task = row[11]
    _exact_enum(task, TaskKind, "task")
    raw_task = getattr(task, "value", None)
    if (type(raw_task) is not int or not 0 <= raw_task <= _native.AMS_MEL_IR_TASK_RESERVED_6
            or TaskKind(raw_task) is not task):
        raise _local_error(ErrorKind.INVALID_ARGUMENT, "task must be a published TaskKind member")
    _exact_uint32(row[12], "command_id")
    return raw_task


def _check_track_span(size: int) -> None:
    # Both ctypes/Python byte sizes and the C span must be representable.
    if size > min(sys.maxsize, _SIZE_T_MAX) // ctypes.sizeof(_native.IrTrackDataV1):
        raise _local_error(ErrorKind.INVALID_ARGUMENT, "track span size is not representable")


def _capture_command(command: SchedulingPrioritizedTrackListCommand, *, constructing: bool = False) -> tuple:
    schedule, ttl, command_id, count, tracks = _snapshot(command, SchedulingPrioritizedTrackListCommand)
    if type(tracks) is list and constructing:
        tracks = tuple(tracks)
    if type(tracks) is not tuple:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, "tracks must be an owned tuple (or list at construction)")
    _check_track_span(len(tracks))
    snapshots = tuple(_capture_track(track) for track in tracks)
    _exact_signed(schedule, "schedule_time_ns", _INT64_MIN, _INT64_MAX, "int64_t")
    _exact_signed(ttl, "time_to_live_ns", _INT64_MIN, _INT64_MAX, "int64_t")
    _exact_uint32(command_id, "command_id")
    _exact_uint32(count, "track_count")
    return schedule, ttl, command_id, count, snapshots


def _marshal_prioritized(
    command: SchedulingPrioritizedTrackListCommand,
) -> tuple[_native.IrPrioritizedTrackListCmdV1, ctypes.Array | None]:
    try:
        schedule, ttl, command_id, count, tracks = _capture_command(command)
        tasks = tuple(_validate_track(row) for row in tracks)
        storage = (_native.IrTrackDataV1 * len(tracks))() if tracks else None
        for index, (row, task) in enumerate(zip(tracks, tasks)):
            storage[index] = _native.IrTrackDataV1(
                *row[:9], _native.IrRangeAzElV1(*row[9]), _native.IrRangeAzElV1(*row[10]), task, row[12])
        span = _native.IrTrackDataSpanV1(storage, len(tracks))
        return _native.IrPrioritizedTrackListCmdV1(schedule, ttl, command_id, count, span), storage
    except MemoryError:
        raise _local_error(ErrorKind.INTERNAL_ERROR, "unable to allocate track command storage") from None
