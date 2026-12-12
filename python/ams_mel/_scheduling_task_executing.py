"""Opt-in Scheduling TaskExecutingRep reception over the existing native FIFO."""

from __future__ import annotations

import ctypes
from dataclasses import dataclass
from enum import IntEnum

from . import _native
from ._common import _NativeOwner
from ._errors import ErrorKind, MelError, _call_with_diagnostic, _local_error
from ._ffi import _checked_span_address
from ._scheduling_execute_task_ack import _exact_int, _exact_timeout, _exact_uint32
from ._types import CommandReturn
from ._validation import _validate_size_t

_INT32_MIN, _INT32_MAX = -(1 << 31), (1 << 31) - 1
_INT64_MIN, _INT64_MAX = -(1 << 63), (1 << 63) - 1


class TaskKind(IntEnum):
    """Pinned upstream ``Task``, values 0 through 16.

    ``RESERVED_1`` through ``RESERVED_6`` are preserved exactly as reported but
    carry no operational meaning. The upstream ``NumTaskTypes`` count sentinel
    (17) and every other value are not members and are rejected.
    """

    NO_TASK = _native.AMS_MEL_IR_TASK_NO_TASK
    ABORT_TASK = _native.AMS_MEL_IR_TASK_ABORT_TASK
    IRST_CAMERA_CALIBRATION = _native.AMS_MEL_IR_TASK_IRST_CAM_CAL
    CAMERA_CALIBRATION = _native.AMS_MEL_IR_TASK_CAM_CAL
    IRST_BORESIGHT = _native.AMS_MEL_IR_TASK_IRST_BORESIGHT
    IDLE = _native.AMS_MEL_IR_TASK_IDLE
    IRST_SCAN = _native.AMS_MEL_IR_TASK_IRST_SCAN
    IRST_POSITION = _native.AMS_MEL_IR_TASK_IRST_POSITION
    IRST_SINGLE_TARGET_TRACK = _native.AMS_MEL_IR_TASK_IRST_STT
    IRST_MULTIPLE_TARGET_TRACK = _native.AMS_MEL_IR_TASK_IRST_MTT
    IRST_UPDATE = _native.AMS_MEL_IR_TASK_IRST_UPDATE
    RESERVED_1 = _native.AMS_MEL_IR_TASK_RESERVED_1
    RESERVED_2 = _native.AMS_MEL_IR_TASK_RESERVED_2
    RESERVED_3 = _native.AMS_MEL_IR_TASK_RESERVED_3
    RESERVED_4 = _native.AMS_MEL_IR_TASK_RESERVED_4
    RESERVED_5 = _native.AMS_MEL_IR_TASK_RESERVED_5
    RESERVED_6 = _native.AMS_MEL_IR_TASK_RESERVED_6


class TaskCompletionStatus(IntEnum):
    """Pinned upstream ``TaskCompStatus``, values 0 through 4; nothing else is accepted.

    In a :class:`TaskExecutingRep` it describes only the previous task.
    """

    NO_TASK = _native.AMS_MEL_IR_TASK_COMP_STATUS_NO_TASK
    COMPLETE = _native.AMS_MEL_IR_TASK_COMP_STATUS_COMPLETE
    TIMEOUT = _native.AMS_MEL_IR_TASK_COMP_STATUS_TIMEOUT
    ABORT = _native.AMS_MEL_IR_TASK_COMP_STATUS_ABORT
    SKIPPED = _native.AMS_MEL_IR_TASK_COMP_STATUS_SKIPPED


def _exact_signed(value: object, name: str, low: int, high: int, width: str) -> None:
    _exact_int(value, name)
    if value < low or value > high:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} must be representable in {width}")


def _exact_enum(value: object, enum: type[IntEnum], name: str) -> None:
    # Exact canonical member only: plain ints, bools and other enums are refused.
    if type(value) is not enum:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} must be a {enum.__name__}")


@dataclass(frozen=True)
class TaskExecutingRep:
    """Owned report of what the provider says is executing, all ten getters.

    Fields follow upstream getter order: ``getCommandID``, ``getActivityId``,
    ``getReqId``, ``getTask``, ``getEstimatedDuration`` (the exact signed
    nanosecond count, never converted), ``getTrackId`` (signed),
    ``getPrevActivityId``, ``getPrevReqId``, ``getPrevTask`` and
    ``getPrevTaskStatus``. Current and previous values are independent, and
    ``previous_task_status`` belongs to the previous task only. A report does
    not establish task completion or success, and it is never correlated with
    a local request.
    """

    command_id: int
    activity_id: int
    request_id: int
    task: TaskKind
    estimated_duration_ns: int
    track_id: int
    previous_activity_id: int
    previous_request_id: int
    previous_task: TaskKind
    previous_task_status: TaskCompletionStatus

    def __post_init__(self) -> None:
        _exact_uint32(self.command_id, "command_id")
        _exact_uint32(self.activity_id, "activity_id")
        _exact_uint32(self.request_id, "request_id")
        _exact_enum(self.task, TaskKind, "task")
        _exact_signed(self.estimated_duration_ns, "estimated_duration_ns", _INT64_MIN, _INT64_MAX,
                      "int64_t")
        _exact_signed(self.track_id, "track_id", _INT32_MIN, _INT32_MAX, "int32_t")
        _exact_uint32(self.previous_activity_id, "previous_activity_id")
        _exact_uint32(self.previous_request_id, "previous_request_id")
        _exact_enum(self.previous_task, TaskKind, "previous_task")
        _exact_enum(self.previous_task_status, TaskCompletionStatus, "previous_task_status")


@dataclass(frozen=True)
class TaskExecutingRepCounters:
    """Complete saturating uint64 callback counters, independent of Receive."""

    events_received: int
    events_dropped_queue_full: int
    malformed_or_unsupported: int


class TaskExecutingRepOpenError(MelError):
    """Registration failure with the separately published provider Return, if any.

    ``registration`` is the exact known :class:`CommandReturn` (for example
    ``FAIL``, ``NOT_IMPLEMENTED``, ``NOT_SUPPORTED`` or ``BAD_POINTER``) or
    ``None`` when no valid Return was published: local validation, a repeated
    attempt, a provider exception or an unknown provider result.
    """

    def __init__(self, kind: ErrorKind, diagnostic: str | None,
                 diagnostic_required: int | None = None, native_status: int | None = None,
                 registration: CommandReturn | None = None) -> None:
        super().__init__(kind, diagnostic, diagnostic_required, native_status)
        self.registration = registration


def _enum_from_raw(enum: type[IntEnum], value: int, name: str) -> IntEnum:
    try:
        return enum(value)
    except ValueError as error:
        raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                           f"unknown TaskExecutingRep {name} {value}") from error


def _report_from_raw(raw: _native.IrTaskExecutingRepV1) -> TaskExecutingRep:
    # The caller validated the complete fixed record address before this read.
    # All three enums are checked before anything is published.
    return TaskExecutingRep(
        int(raw.command_id), int(raw.activity_id), int(raw.request_id),
        _enum_from_raw(TaskKind, int(raw.task), "task"),
        int(raw.estimated_duration_ns), int(raw.track_id),
        int(raw.previous_activity_id), int(raw.previous_request_id),
        _enum_from_raw(TaskKind, int(raw.previous_task), "previous_task"),
        _enum_from_raw(TaskCompletionStatus, int(raw.previous_task_status), "previous_task_status"))


def _open_task_executing(parent, queue_capacity: int) -> TaskExecutingRepStream:
    registration = ctypes.c_uint32(0xFFFFFFFF)  # Not a published MEL Return.
    stream = None
    try:
        parent._require_open()
        _exact_int(queue_capacity, "queue_capacity")
        _validate_size_t(queue_capacity, "queue_capacity")
        if queue_capacity == 0:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "queue_capacity must be positive")
        if getattr(parent, "_task_executing_attempted", False):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "TaskExecutingRep registration is one-shot")
        # Own the output slot before registration can synchronously deliver.
        stream = TaskExecutingRepStream._from_owner(_native.IrSchedulingRepMetadataHandle())
        owner, output = parent._owner, stream._owner_pointer
        registration_pointer = ctypes.byref(registration)
        open_native = _native.ams_mel_ir_scheduling_task_executing_open

        def register(diagnostic, required):
            capacity, required_pointer = len(diagnostic), ctypes.byref(required)
            # Recheck after final argument and diagnostic preparation, then mark
            # the attempt immediately before dispatch; no Python runs in between.
            parent._require_open()
            if getattr(parent, "_task_executing_attempted", False):
                raise _local_error(ErrorKind.INVALID_ARGUMENT, "TaskExecutingRep registration is one-shot")
            parent._task_executing_attempted = True
            return open_native(owner, queue_capacity, output, registration_pointer,
                               diagnostic, capacity, required_pointer)

        _call_with_diagnostic(register)
        if not stream.is_open or registration.value != int(CommandReturn.SUCCESS):
            raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                               "TaskExecutingRep open needs an owner and SUCCESS registration")
    except BaseException as error:
        if stream is not None:
            stream.__del__()  # One attempt even for unexpected failed-call output.
        if isinstance(error, MelError):
            # Never infer a Return from a status or diagnostic.
            try:
                result = CommandReturn(registration.value)
            except ValueError:
                result = None
            raise TaskExecutingRepOpenError(error.kind, error.diagnostic, error.diagnostic_required,
                                            error.native_status, result) from error
        raise
    return stream


class TaskExecutingRepStream(_NativeOwner):
    """Unique consumer of the native bounded TaskExecutingRep FIFO.

    The FIFO uses DROP-INCOMING overflow. No Python Scheduling owner, Session
    or provider object is retained. Scheduling Close stops admission; already
    queued reports remain drainable before STREAM_STOPPED (or PROVIDER_FAILED
    after uncertain provider cleanup). Close ends consumption only: it neither
    closes Scheduling, unregisters the provider callback (upstream has no
    unregister), affects an ExecuteTaskAck stream nor promises callback
    quiescence.

    Externally serialize receive, counters and close on this owner, and
    registration versus operations on the parent Scheduling owner. The GIL is
    not a native ownership lock.
    """

    _close_function = staticmethod(_native.ams_mel_ir_scheduling_task_executing_close)

    def __init__(self) -> None:
        raise TypeError("use SchedulingChannel.open_task_executing")

    def __copy__(self):
        raise TypeError("TaskExecutingRepStream is a unique native owner")

    def __deepcopy__(self, memo):
        raise TypeError("TaskExecutingRepStream is a unique native owner")

    def __reduce_ex__(self, protocol):
        raise TypeError("TaskExecutingRepStream has unique ownership and cannot be pickled")

    def _require_open(self) -> None:
        error = getattr(self, "_close_error", None)
        if error is not None:
            raise error
        super()._require_open()
        if getattr(self, "_close_attempted", False):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "TaskExecutingRep owner has uncertain closure")

    def receive(self, timeout_ms: int = 0) -> TaskExecutingRep:
        """Receive once, copy all ten fields, release the event, then publish.

        Zero polls; positive timeouts are finite uint32 milliseconds. TIMEOUT
        never cancels registration or provider work. Queued reports drain
        before a native STREAM_STOPPED or PROVIDER_FAILED status is reported.
        An unknown task or completion status raises PROTOCOL_INCONSISTENCY;
        the event is still released once and nothing is published.
        """
        self._require_open()
        _exact_timeout(timeout_ms)
        event = _native.IrSchedulingRepEventHandle()
        output = ctypes.byref(event)
        close_native = _native.ams_mel_ir_scheduling_task_executing_event_close
        close_attempted = False

        def close_event(diagnostic, required):
            nonlocal close_attempted
            capacity, required_pointer = len(diagnostic), ctypes.byref(required)
            close_attempted = True
            return close_native(output, diagnostic, capacity, required_pointer)

        try:
            _call_with_diagnostic(
                lambda diagnostic, required: _native.ams_mel_ir_scheduling_task_executing_receive(
                    self._owner, timeout_ms, output, diagnostic, len(diagnostic), ctypes.byref(required)))
            if not event.value:
                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                                   "TaskExecutingRep receive succeeded without an event")
            view = ctypes.POINTER(_native.IrTaskExecutingRepV1)()
            _call_with_diagnostic(
                lambda diagnostic, required: _native.ams_mel_ir_scheduling_task_executing_event_view(
                    event, ctypes.byref(view), diagnostic, len(diagnostic), ctypes.byref(required)))
            _checked_span_address(view, 1, _native.IrTaskExecutingRepV1, "TaskExecutingRep event view")
            result = _report_from_raw(view.contents)
            _call_with_diagnostic(close_event)
            if event.value:
                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                                   "TaskExecutingRep event close did not consume its owner")
        except BaseException:
            # Preserve the primary error. Close may consume ownership even when
            # it fails, raises or reports malformed output: never repeat it.
            if event.value and not close_attempted:
                try:
                    close_native(output, None, 0, None)
                except BaseException:
                    pass
            raise
        return result

    def counters(self) -> TaskExecutingRepCounters:
        """Snapshot all three uint64 callback counters without resetting them."""
        self._require_open()
        raw = _native.IrC2MetadataCountersV1()  # Shared native counter layout.
        _call_with_diagnostic(
            lambda diagnostic, required: _native.ams_mel_ir_scheduling_task_executing_get_counters(
                self._owner, ctypes.byref(raw), diagnostic, len(diagnostic), ctypes.byref(required)))
        return TaskExecutingRepCounters(int(raw.events_received), int(raw.events_dropped_queue_full),
                                        int(raw.malformed_or_unsupported))

    def close(self) -> None:
        """Close only this consumer; idempotent after release, never retried when uncertain."""
        error = getattr(self, "_close_error", None)
        if error is not None:
            raise error
        if not self.is_open:
            return
        if getattr(self, "_close_attempted", False):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "TaskExecutingRep owner has uncertain closure")
        close_native, output = self._close_function, self._owner_pointer

        def close_owner(diagnostic, required):
            capacity, required_pointer = len(diagnostic), ctypes.byref(required)
            self._close_attempted = True
            return close_native(output, diagnostic, capacity, required_pointer)

        try:
            _call_with_diagnostic(close_owner)
            if self.is_open:
                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                                   "TaskExecutingRep close did not consume its owner")
        except BaseException as error:
            if getattr(self, "_close_attempted", False):
                self._close_error = error
            raise

    def __del__(self) -> None:
        # Best effort and non-raising; never repeats an attempted Close.
        try:
            if getattr(self, "_close_attempted", False):
                return
            self._close_attempted = True
            super().__del__()
        except BaseException:
            pass
