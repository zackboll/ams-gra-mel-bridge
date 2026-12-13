"""Owned StareTask values and their private Scheduling ABI conversion."""

from __future__ import annotations

from dataclasses import dataclass

from . import _native
from ._errors import ErrorKind, _local_error
from ._scheduling_task_info import SchedulingTaskInfo, _marshal_task_info
from ._scheduling_task_info import _validated_fields as _validated_info_fields
from ._types import CoordinateFrameReference
from ._validation import _validate_double, _validate_int64, _validate_uint32


@dataclass(frozen=True)
class SchedulingStareParameters:
    """Binary64 centre angles in radians, independent frames and int64 nanoseconds.

    Numeric angles are stored as Python floats; there is no unit or frame
    conversion, angle normalization or physical feasibility check.
    """

    center_azimuth_rad: float
    center_elevation_rad: float
    elevation_frame: CoordinateFrameReference
    azimuth_frame: CoordinateFrameReference
    duration_ns: int

    def __post_init__(self) -> None:
        azimuth, elevation, _, _, _ = _validated_parameters(self)
        object.__setattr__(self, "center_azimuth_rad", azimuth)
        object.__setattr__(self, "center_elevation_rad", elevation)


@dataclass(frozen=True)
class SchedulingStareTask:
    """Complete owned StareTask with a uint32 command ID independent of TaskInfo."""

    command_id: int
    parameters: SchedulingStareParameters
    task_info: SchedulingTaskInfo

    def __post_init__(self) -> None:
        _, parameters, info = _validated_task_fields(self)
        _validated_parameters(parameters)
        _validated_info_fields(info)


def _validated_parameters(
    parameters: SchedulingStareParameters,
) -> tuple[float, float, int, int, int]:
    if type(parameters) is not SchedulingStareParameters:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, "parameters must be SchedulingStareParameters")
    try:
        azimuth, elevation, duration, el_frame, az_frame = (
            parameters.center_azimuth_rad, parameters.center_elevation_rad, parameters.duration_ns,
            parameters.elevation_frame, parameters.azimuth_frame,
        )
    except AttributeError as error:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, "incomplete SchedulingStareParameters") from error
    if type(duration) is not int:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, "duration_ns must be an integer")
    _validate_int64(duration, "duration_ns")
    for frame, name in ((el_frame, "elevation_frame"), (az_frame, "azimuth_frame")):
        if not any(frame is member for member in CoordinateFrameReference):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} must be CoordinateFrameReference")
    return (_validate_double(azimuth, "center_azimuth_rad"),
            _validate_double(elevation, "center_elevation_rad"), duration, int(el_frame), int(az_frame))


def _validated_task_fields(task: SchedulingStareTask) -> tuple[int, SchedulingStareParameters, SchedulingTaskInfo]:
    if type(task) is not SchedulingStareTask:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, "task must be SchedulingStareTask")
    try:
        command_id, parameters, info = task.command_id, task.parameters, task.task_info
    except AttributeError as error:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, "incomplete SchedulingStareTask") from error
    if type(command_id) is not int:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, "command_id must be an integer")
    _validate_uint32(command_id, "command_id")
    return command_id, parameters, info


def _marshal_stare_task(task: SchedulingStareTask) -> _native.IrStareTaskV1:
    # Validate and marshal local snapshots, not a second read of the public objects.
    command_id, parameters, info = _validated_task_fields(task)
    return _native.IrStareTaskV1(*_validated_parameters(parameters), command_id, _marshal_task_info(info))
