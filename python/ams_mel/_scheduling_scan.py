"""Owned ScanTask values and their private Scheduling ABI conversion."""

from __future__ import annotations

from dataclasses import dataclass, fields
from enum import IntEnum

from . import _native
from ._errors import ErrorKind, _local_error
from ._scheduling_task_info import SchedulingTaskInfo, TaskListAction, _marshal_task_info
from ._scheduling_task_info import _validated_fields as _validated_info_fields
from ._types import CoordinateFrameReference, DegradationMethod, ScanParameters, ScanType
from ._validation import _validate_double, _validate_uint32


@dataclass(frozen=True)
class SchedulingScanTask:
    """Owned ScanTask with complete scan parameters and independent command and task IDs.

    Reuses :class:`ScanParameters` and :class:`SchedulingTaskInfo`.
    The scan's numeric fields are copied as binary64 or exact unsigned 32-bit
    values, in their published units. No physical feasibility is inferred.
    """

    command_id: int
    parameters: ScanParameters
    task_info: SchedulingTaskInfo

    def __post_init__(self) -> None:
        command_id, scan, info = _task_fields(self)
        time, request, action, precedence, priority = _validated_info_fields(info)
        owned_info = SchedulingTaskInfo(time, request, TaskListAction(action), precedence, priority)
        parameters, controls = _validated_scan(scan)
        object.__setattr__(self, "command_id", command_id)
        object.__setattr__(self, "parameters", ScanParameters(**parameters, scan_type=ScanType(**controls)))
        object.__setattr__(self, "task_info", owned_info)


def _snapshot(value, model: type, name: str) -> dict:
    if type(value) is not model:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} must be {model.__name__}")
    # Dataclass defaults can still be visible as class attributes on an
    # incomplete instance. Require every value to be present on the instance.
    source = vars(value).copy()
    try:
        return {field.name: source[field.name] for field in fields(model)}
    except KeyError as error:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, f"incomplete {model.__name__}") from error


def _uint32(value: int, name: str) -> None:
    if type(value) is not int:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} must be an integer")
    _validate_uint32(value, name)


def _enum(value: IntEnum, kind: type[IntEnum], name: str) -> None:
    if not any(value is member for member in kind):
        raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} must be a published {kind.__name__}")


def _task_fields(task: SchedulingScanTask) -> tuple[int, ScanParameters, SchedulingTaskInfo]:
    values = _snapshot(task, SchedulingScanTask, "task")
    command_id = values["command_id"]
    _uint32(command_id, "command_id")
    return command_id, values["parameters"], values["task_info"]


def _validated_scan(scan: ScanParameters) -> tuple[dict, dict]:
    values = _snapshot(scan, ScanParameters, "parameters")
    controls = _snapshot(values.pop("scan_type"), ScanType, "scan_type")
    if type(values["elevation_defined_with_range_and_altitude"]) is not bool:
        raise _local_error(ErrorKind.INVALID_ARGUMENT,
                           "elevation_defined_with_range_and_altitude must be bool")
    _enum(values["center_frame_ref_el"], CoordinateFrameReference, "center_frame_ref_el")
    _enum(values["center_frame_ref_az"], CoordinateFrameReference, "center_frame_ref_az")
    _enum(values["degradation_method"], DegradationMethod, "degradation_method")
    for name in ("scan_id", "max_range_of_interest_m", "min_range_of_interest_m",
                 "elevation_scan_center_altitude_m", "elevation_scan_center_range_m"):
        _uint32(values[name], name)
    for name, value in controls.items():
        _uint32(value, name)
    # Converting a Number may run Python code. Use only the previously
    # captured fields, and pass the converted values (not the inputs) to ctypes.
    for name in ("center_az_rad", "center_el_rad", "scan_width_rad", "scan_height_rad",
                 "scan_rate_rad_per_second", "preferred_revisit_interval_seconds",
                 "required_revisit_interval_seconds"):
        values[name] = _validate_double(values[name], name)
    return values, controls


def _marshal_scan_task(task: SchedulingScanTask) -> _native.IrScanTaskV1:
    command_id, scan, info = _task_fields(task)
    raw_info = _marshal_task_info(info)
    parameters, controls = _validated_scan(scan)
    raw_scan = _native.IrScanParamV1(**parameters, scan_type=_native.IrScanTypeV1(**controls))
    return _native.IrScanTaskV1(raw_scan, raw_info, command_id)
