"""Owned TrackTask values and private conversion to the existing Scheduling ABI."""

from __future__ import annotations

from dataclasses import dataclass, fields

from . import _native
from ._errors import ErrorKind, _local_error
from ._scheduling_task_info import SchedulingTaskInfo, TaskListAction, _validated_fields
from ._validation import _validate_double, _validate_int64, _validate_uint32


SCHEDULING_TRACK_TARGET_CAPACITY = 255


@dataclass(frozen=True)
class SchedulingTrackTarget:
    """One stored target: signed 32-bit ID and four independent binary64 values.

    Locations are in radians; rates are in radians per second. No coordinate
    conversion or interpretation is performed.
    """

    target_id: int
    location_azimuth_rad: float
    location_elevation_rad: float
    rate_azimuth_rad_per_second: float
    rate_elevation_rad_per_second: float

    def __post_init__(self) -> None:
        values = _target_values(_snapshot(self, SchedulingTrackTarget, "target"))
        for field, value in zip(fields(SchedulingTrackTarget), values):
            object.__setattr__(self, field.name, value)


@dataclass(frozen=True)
class SchedulingTrackParameters:
    """Signed 64-bit nanosecond duration, active count and fixed target storage.

    Supply a tuple or list of :data:`SCHEDULING_TRACK_TARGET_CAPACITY` entries.
    The owned tuple preserves order and duplicates, including entries outside
    ``count``. Count is independent of storage length and must be in 0..255.
    """

    duration_ns: int
    count: int
    targets: tuple[SchedulingTrackTarget, ...]

    def __post_init__(self) -> None:
        _, _, snapshots = _capture_parameters(self)
        object.__setattr__(self, "targets", tuple(SchedulingTrackTarget(*target) for target in snapshots))


@dataclass(frozen=True)
class SchedulingTrackTask:
    """Owned TrackTask with independent command and request IDs.

    Copies the complete :class:`SchedulingTrackParameters` and
    :class:`SchedulingTaskInfo`.
    """

    command_id: int
    parameters: SchedulingTrackParameters
    task_info: SchedulingTaskInfo

    def __post_init__(self) -> None:
        _, parameters, info = _task_fields(self)
        time, request, action, precedence, priority = info
        owned_info = SchedulingTaskInfo(time, request, TaskListAction(action), precedence, priority)
        owned_parameters = SchedulingTrackParameters(*_snapshot(parameters, SchedulingTrackParameters, "parameters"))
        object.__setattr__(self, "parameters", owned_parameters)
        object.__setattr__(self, "task_info", owned_info)


def _snapshot(value, model: type, name: str) -> tuple:
    if type(value) is not model:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} must be {model.__name__}")
    source = vars(value)
    try:
        # Copy only the published fields, requiring even defaulted fields to
        # have been initialized on this instance.
        return tuple(source[field.name] for field in fields(model))
    except KeyError as error:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, f"incomplete {model.__name__}") from error


def _plain_int(value: int, name: str) -> None:
    if type(value) is not int:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} must be an integer")


def _target_values(snapshot: tuple) -> tuple[int, float, float, float, float]:
    target_id, az, el, az_rate, el_rate = snapshot
    _plain_int(target_id, "target_id")
    if not -(1 << 31) <= target_id < (1 << 31):
        raise _local_error(ErrorKind.INVALID_ARGUMENT, "target_id must be representable in int32_t")
    return (target_id, _validate_double(az, "location_azimuth_rad"),
            _validate_double(el, "location_elevation_rad"),
            _validate_double(az_rate, "rate_azimuth_rad_per_second"),
            _validate_double(el_rate, "rate_elevation_rad_per_second"))


def _capture_parameters(parameters: SchedulingTrackParameters) -> tuple[int, int, tuple[tuple, ...]]:
    duration, count, targets = _snapshot(parameters, SchedulingTrackParameters, "parameters")
    _plain_int(duration, "duration_ns")
    _validate_int64(duration, "duration_ns")
    _plain_int(count, "count")
    if not 0 <= count <= SCHEDULING_TRACK_TARGET_CAPACITY:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, "count must be in 0..255")
    if type(targets) is not tuple and type(targets) is not list:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, "targets must be a tuple or list")
    # Limit copying even if a caller has replaced storage with an oversized list.
    stored = targets[:SCHEDULING_TRACK_TARGET_CAPACITY + 1]
    if len(stored) != SCHEDULING_TRACK_TARGET_CAPACITY:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, "targets must contain exactly 255 stored entries")
    # Capture every nested record before any call to float() can reenter Python.
    return duration, count, tuple(_snapshot(target, SchedulingTrackTarget, "target") for target in stored)


def _task_fields(task: SchedulingTrackTask) -> tuple[int, SchedulingTrackParameters, tuple[int, int, int, int, int]]:
    command, parameters, info = _snapshot(task, SchedulingTrackTask, "task")
    _plain_int(command, "command_id")
    _validate_uint32(command, "command_id")
    return command, parameters, _validated_fields(info)


def _marshal_track_task(task: SchedulingTrackTask) -> _native.IrTrackTaskV1:
    command, parameters, info = _task_fields(task)
    duration, count, snapshots = _capture_parameters(parameters)
    raw = _native.IrTrackTaskV1()
    raw.command_id = command
    raw.task_info = _native.IrTaskInfoV1(*info)
    raw.track_parameters.duration_ns = duration
    raw.track_parameters.count = count
    targets = raw.track_parameters.targets
    for index, snapshot in enumerate(snapshots):
        targets[index] = _native.IrTrackTaskDataV1(*_target_values(snapshot))
    return raw
