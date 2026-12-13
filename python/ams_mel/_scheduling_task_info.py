"""Private representation shared by Scheduling task submissions."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum

from . import _native
from ._errors import ErrorKind, _local_error
from ._validation import _validate_int64, _validate_uint32


class TaskListAction(IntEnum):
    """Published IR TaskListAction alternatives, independent of the overload."""

    NORMAL = 0
    NEXT = 1
    IMMEDIATE = 2
    ABORT = 3


@dataclass(frozen=True)
class SchedulingTaskInfo:
    """Owned TaskInfo values from the published IR interface.

    ``system_time_ns`` is a signed 64-bit nanosecond count with no epoch
    conversion. ``request_id``, ``precedence_within_priority`` and ``priority``
    are independent unsigned 32-bit values. ``action`` is a TaskListAction.
    """

    system_time_ns: int
    request_id: int
    action: TaskListAction
    precedence_within_priority: int
    priority: int

    def __post_init__(self) -> None:
        _validated_fields(self)


def _validated_fields(info: SchedulingTaskInfo) -> tuple[int, int, int, int, int]:
    if type(info) is not SchedulingTaskInfo:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, "info must be SchedulingTaskInfo")
    try:
        time, request, action, precedence, priority = (
            info.system_time_ns, info.request_id, info.action,
            info.precedence_within_priority, info.priority,
        )
    except AttributeError as error:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, "incomplete SchedulingTaskInfo") from error
    # Plain ints prevent Boolean/IntEnum substitution and overridden integer
    # comparisons. Validate the same snapshot that will be passed to ctypes.
    if type(time) is not int:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, "system_time_ns must be an integer")
    _validate_int64(time, "system_time_ns")
    if not any(action is member for member in TaskListAction):
        raise _local_error(ErrorKind.INVALID_ARGUMENT, "action must be TaskListAction")
    for value, name in ((request, "request_id"), (precedence, "precedence_within_priority"),
                        (priority, "priority")):
        if type(value) is not int:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} must be an integer")
        _validate_uint32(value, name)
    return time, request, int(action), precedence, priority


def _marshal_task_info(info: SchedulingTaskInfo) -> _native.IrTaskInfoV1:
    # Frozen dataclasses can still be deliberately mutated or reconstructed.
    return _native.IrTaskInfoV1(*_validated_fields(info))
