"""Opt-in Scheduling SchedCreatedRep reception over the existing native FIFO."""

from __future__ import annotations

import ctypes
from dataclasses import dataclass

from . import _native
from ._common import _NativeOwner
from ._errors import ErrorKind, MelError, _call_with_diagnostic, _local_error
from ._ffi import _checked_span, _checked_span_address
from ._scheduling_execute_task_ack import _exact_int, _exact_timeout, _exact_uint32
from ._scheduling_task_executing import (
    TaskKind, _exact_enum, _exact_signed, _INT32_MIN, _INT32_MAX, _INT64_MIN, _INT64_MAX,
)
from ._types import CommandReturn
from ._validation import _validate_size_t


@dataclass(frozen=True, slots=True)
class RangeAzimuthElevation:
    """Four independent binary64 position components, without unit conversion.

    Each field requires a built-in float; non-finite values are allowed.
    """

    range_m: float
    azimuth_rad: float
    elevation_rad: float
    range_rate_mps: float

    def __post_init__(self) -> None:
        for name in ("range_m", "azimuth_rad", "elevation_rad", "range_rate_mps"):
            if type(getattr(self, name)) is not float:
                raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} must be an exact float")


@dataclass(frozen=True, slots=True)
class ActivityRecord:
    """Owned activity record with a canonical task kind and signed nanoseconds."""

    activity_id: int
    task_id: TaskKind
    track_id: int
    position: RangeAzimuthElevation
    duration_ns: int

    def __post_init__(self) -> None:
        _exact_uint32(self.activity_id, "activity_id")
        _exact_enum(self.task_id, TaskKind, "task_id")
        _exact_signed(self.track_id, "track_id", _INT32_MIN, _INT32_MAX, "int32_t")
        if type(self.position) is not RangeAzimuthElevation:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "position must be a RangeAzimuthElevation")
        _exact_signed(self.duration_ns, "duration_ns", _INT64_MIN, _INT64_MAX, "int64_t")


@dataclass(frozen=True, slots=True)
class SchedCreatedRep:
    """Owned copy of a schedule-created report, not proof of schedule execution.

    The constructor accepts only an exact tuple of exact ActivityRecord values.
    The provider's scalar activity_count is independent of the tuple's length.
    Neither is inferred from the other; order and duplicates are preserved.
    """

    command_id: int
    scan_id: int
    estimated_duration_ns: int
    activity_count: int
    activities: tuple[ActivityRecord, ...]

    def __post_init__(self) -> None:
        _exact_uint32(self.command_id, "command_id")
        _exact_uint32(self.scan_id, "scan_id")
        _exact_signed(self.estimated_duration_ns, "estimated_duration_ns", _INT64_MIN, _INT64_MAX,
                      "int64_t")
        _exact_uint32(self.activity_count, "activity_count")
        if type(self.activities) is not tuple or any(type(value) is not ActivityRecord
                                                     for value in self.activities):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "activities must be a tuple of ActivityRecord values")


@dataclass(frozen=True)
class ScheduleCreatedCounters:
    """Complete saturating uint64 callback counters, independent of Receive."""

    events_received: int
    events_dropped_queue_full: int
    malformed_or_unsupported: int

    def __post_init__(self) -> None:
        for name in ("events_received", "events_dropped_queue_full", "malformed_or_unsupported"):
            value = getattr(self, name)
            _exact_int(value, name)
            if not 0 <= value <= (1 << 64) - 1:
                raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} must be representable in uint64_t")


class ScheduleCreatedOpenError(MelError):
    """Registration failure with the exact published provider Return, or None."""

    def __init__(self, kind: ErrorKind, diagnostic: str | None,
                 diagnostic_required: int | None = None, native_status: int | None = None,
                 registration: CommandReturn | None = None) -> None:
        super().__init__(kind, diagnostic, diagnostic_required, native_status)
        self.registration = registration

    def __reduce__(self):
        return (type(self), (self.kind, self.diagnostic, self.diagnostic_required,
                             self.native_status, self.registration))


def _activity_from_raw(raw: _native.IrActivityRecordV1) -> ActivityRecord:
    try:
        task_id = TaskKind(raw.task_id)
    except ValueError as error:
        raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                           f"SchedCreatedRep view has unknown activity task_id {raw.task_id}") from error
    position = raw.position
    # ctypes c_double field access already produces a Python float. Copy those
    # values directly: no arithmetic, finite checks, or float coercion.
    return ActivityRecord(raw.activity_id, task_id, raw.track_id,
                          RangeAzimuthElevation(position.range_m, position.azimuth_rad,
                                                position.elevation_rad, position.range_rate_mps),
                          raw.duration_ns)


def _report_from_raw(raw: _native.IrSchedCreatedRepV1) -> SchedCreatedRep:
    # The caller has validated the fixed report. The span's own size, never
    # activity_count, controls how many elements are validated and copied.
    span = raw.activities
    activities = _checked_span(span.data, span.size, _native.IrActivityRecordV1,
                               _activity_from_raw, "SchedCreatedRep activities")
    return SchedCreatedRep(raw.command_id, raw.scan_id, raw.estimated_duration_ns,
                           raw.activity_count, activities)


def _open_schedule_created(parent, queue_capacity: int) -> ScheduleCreatedStream:
    registration = ctypes.c_uint32(0xFFFFFFFF)  # Not a published MEL Return.
    stream = None
    try:
        parent._require_open()
        _exact_int(queue_capacity, "queue_capacity")
        _validate_size_t(queue_capacity, "queue_capacity")
        if queue_capacity == 0:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "queue_capacity must be positive")
        if getattr(parent, "_schedule_created_attempted", False):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "SchedCreatedRep registration is one-shot")
        # Own the output slot before registration can synchronously deliver.
        stream = ScheduleCreatedStream._from_owner(_native.IrSchedulingCreatedMetadataHandle())
        owner, output = parent._owner, stream._owner_pointer
        registration_pointer = ctypes.byref(registration)
        open_native = _native.ams_mel_ir_scheduling_schedule_created_open

        def register(diagnostic, required):
            capacity, required_pointer = len(diagnostic), ctypes.byref(required)
            # Recheck after final argument and diagnostic preparation, then mark
            # the attempt immediately before dispatch; no Python runs in between.
            parent._require_open()
            if getattr(parent, "_schedule_created_attempted", False):
                raise _local_error(ErrorKind.INVALID_ARGUMENT, "SchedCreatedRep registration is one-shot")
            parent._schedule_created_attempted = True
            return open_native(owner, queue_capacity, output, registration_pointer,
                               diagnostic, capacity, required_pointer)

        _call_with_diagnostic(register)
        if not stream.is_open or registration.value != int(CommandReturn.SUCCESS):
            raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                               "SchedCreatedRep open needs an owner and SUCCESS registration")
    except BaseException as error:
        if stream is not None:
            stream.__del__()  # One attempt even for unexpected failed-call output.
        if isinstance(error, MelError):
            # Never infer a Return from a status or diagnostic.
            try:
                result = CommandReturn(registration.value)
            except ValueError:
                result = None
            raise ScheduleCreatedOpenError(error.kind, error.diagnostic, error.diagnostic_required,
                                            error.native_status, result) from error
        raise
    return stream


class ScheduleCreatedStream(_NativeOwner):
    """Unique consumer of a native bounded SchedCreatedRep FIFO.

    Closing this consumer discards unread reports; it does not close Scheduling,
    unregister the callback or affect any other family. The stream retains no
    Python Scheduling owner or Session. Scheduling Close stops admission, wakes
    receivers and leaves already queued reports drainable.

    Externally serialize receive, counters and close on this owner, and
    registration versus operations on the parent Scheduling owner.
    """

    _close_function = staticmethod(_native.ams_mel_ir_scheduling_schedule_created_close)

    def __init__(self) -> None:
        raise TypeError("use SchedulingChannel.open_schedule_created")

    def __copy__(self):
        raise TypeError("ScheduleCreatedStream is a unique native owner")

    def __deepcopy__(self, memo):
        raise TypeError("ScheduleCreatedStream is a unique native owner")

    def __reduce_ex__(self, protocol):
        raise TypeError("ScheduleCreatedStream has unique ownership and cannot be pickled")

    def _require_open(self) -> None:
        error = getattr(self, "_close_error", None)
        if error is not None:
            raise error
        super()._require_open()
        if getattr(self, "_close_attempted", False):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "SchedCreatedRep owner has uncertain closure")

    def receive(self, timeout_ms: int = 0) -> SchedCreatedRep:
        """Copy the oldest queued report and release its event before returning.

        Zero polls; positive timeouts are uint32 milliseconds and never cancel
        provider work. Invalid native views fail atomically. Queued reports drain
        before STREAM_STOPPED or PROVIDER_FAILED following Scheduling Close.
        """
        self._require_open()
        _exact_timeout(timeout_ms)
        event = _native.IrSchedulingCreatedEventHandle()
        output = ctypes.byref(event)
        close_native = _native.ams_mel_ir_scheduling_schedule_created_event_close
        close_attempted = False

        def close_event(diagnostic, required):
            nonlocal close_attempted
            capacity, required_pointer = len(diagnostic), ctypes.byref(required)
            close_attempted = True
            return close_native(output, diagnostic, capacity, required_pointer)

        try:
            _call_with_diagnostic(
                lambda diagnostic, required: _native.ams_mel_ir_scheduling_schedule_created_receive(
                    self._owner, timeout_ms, output, diagnostic, len(diagnostic), ctypes.byref(required)))
            if not event.value:
                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                                   "SchedCreatedRep receive succeeded without an event")
            view = ctypes.POINTER(_native.IrSchedCreatedRepV1)()
            _call_with_diagnostic(
                lambda diagnostic, required: _native.ams_mel_ir_scheduling_schedule_created_event_view(
                    event, ctypes.byref(view), diagnostic, len(diagnostic), ctypes.byref(required)))
            _checked_span_address(view, 1, _native.IrSchedCreatedRepV1, "SchedCreatedRep event view")
            try:
                result = _report_from_raw(view.contents)
            except MemoryError:
                raise _local_error(ErrorKind.INTERNAL_ERROR,
                                   "unable to allocate owned storage for SchedCreatedRep") from None
            _call_with_diagnostic(close_event)
            if event.value:
                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                                   "SchedCreatedRep event close did not consume its owner")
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

    def counters(self) -> ScheduleCreatedCounters:
        """Snapshot all three uint64 callback counters without resetting them."""
        self._require_open()
        raw = _native.IrC2MetadataCountersV1()  # Shared native counter layout.
        _call_with_diagnostic(
            lambda diagnostic, required: _native.ams_mel_ir_scheduling_schedule_created_get_counters(
                self._owner, ctypes.byref(raw), diagnostic, len(diagnostic), ctypes.byref(required)))
        return ScheduleCreatedCounters(int(raw.events_received), int(raw.events_dropped_queue_full),
                                        int(raw.malformed_or_unsupported))

    def close(self) -> None:
        """Close only this consumer; idempotent after release, never retried when uncertain."""
        error = getattr(self, "_close_error", None)
        if error is not None:
            raise error
        if not self.is_open:
            return
        if getattr(self, "_close_attempted", False):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "SchedCreatedRep owner has uncertain closure")
        close_native, output = self._close_function, self._owner_pointer

        def close_owner(diagnostic, required):
            capacity, required_pointer = len(diagnostic), ctypes.byref(required)
            self._close_attempted = True
            return close_native(output, diagnostic, capacity, required_pointer)

        try:
            _call_with_diagnostic(close_owner)
            if self.is_open:
                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                                   "SchedCreatedRep close did not consume its owner")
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
