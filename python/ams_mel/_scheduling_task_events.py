"""Opt-in Scheduling TaskEvents reception over the native FIFO."""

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


class TaskEventType(IntEnum):
    """Pinned IR event type; NOT_SET and both reserved values are valid metadata."""

    NOT_SET = _native.AMS_MEL_IR_TASK_EVENT_NOT_SET
    SLEW_START = _native.AMS_MEL_IR_TASK_EVENT_SLEW_START
    SCAN_START = _native.AMS_MEL_IR_TASK_EVENT_SCAN_START
    BREAK_SCAN = _native.AMS_MEL_IR_TASK_EVENT_BREAK_SCAN
    RESERVED_11 = _native.AMS_MEL_IR_TASK_EVENT_RESERVED_11
    RESERVED_12 = _native.AMS_MEL_IR_TASK_EVENT_RESERVED_12
    ACCEL_START = _native.AMS_MEL_IR_TASK_EVENT_ACCEL_START
    ACCEL_COMPLETE = _native.AMS_MEL_IR_TASK_EVENT_ACCEL_COMPLETE


@dataclass(frozen=True, slots=True)
class TaskEvents:
    """Owned TaskEvents report, without inferred timing or request correlation.

    The scan bar, stop number and track identifier are independent uint32
    integers. System time is the exact signed int64 nanosecond count from the
    provider, with no epoch assumed. All four integers require exact ``int``.
    """

    event_type: TaskEventType
    scan_bar: int
    stop_number: int
    system_time_ns: int
    track_id: int

    def __post_init__(self) -> None:
        if type(self.event_type) is not TaskEventType:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "event_type must be a TaskEventType")
        _exact_uint32(self.scan_bar, "scan_bar")
        _exact_uint32(self.stop_number, "stop_number")
        _exact_int(self.system_time_ns, "system_time_ns")
        if not -(1 << 63) <= self.system_time_ns < (1 << 63):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "system_time_ns must be representable in int64_t")
        _exact_uint32(self.track_id, "track_id")


@dataclass(frozen=True)
class TaskEventsCounters:
    """Snapshot of all three saturating uint64 callback counters."""

    events_received: int
    events_dropped_queue_full: int
    malformed_or_unsupported: int

    def __post_init__(self) -> None:
        for name in ("events_received", "events_dropped_queue_full", "malformed_or_unsupported"):
            value = getattr(self, name)
            _exact_int(value, name)
            if not 0 <= value <= (1 << 64) - 1:
                raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} must be representable in uint64_t")


class TaskEventsOpenError(MelError):
    """Registration failure with the exact published provider Return, or None."""

    def __init__(self, kind: ErrorKind, diagnostic: str | None,
                 diagnostic_required: int | None = None, native_status: int | None = None,
                 registration: CommandReturn | None = None) -> None:
        super().__init__(kind, diagnostic, diagnostic_required, native_status)
        self.registration = registration

    def __reduce__(self):
        return (type(self), (self.kind, self.diagnostic, self.diagnostic_required,
                             self.native_status, self.registration))


def _report_from_raw(raw: _native.IrTaskEventsV1) -> TaskEvents:
    discriminator = raw.event_type
    try:
        event_type = TaskEventType(discriminator)
    except ValueError as error:
        raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                           f"TaskEvents view has unknown event type {discriminator}") from error
    return TaskEvents(event_type, raw.scan_bar, raw.stop_number, raw.system_time_ns, raw.track_id)


def _open_task_events(parent, queue_capacity: int) -> TaskEventsStream:
    registration = ctypes.c_uint32(0xFFFFFFFF)  # Not a published MEL Return.
    stream = None
    try:
        parent._require_open()
        _exact_int(queue_capacity, "queue_capacity")
        _validate_size_t(queue_capacity, "queue_capacity")
        if queue_capacity == 0:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "queue_capacity must be positive")
        if getattr(parent, "_task_events_attempted", False):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "TaskEvents registration is one-shot")
        # Own the output slot before registration can synchronously deliver.
        stream = TaskEventsStream._from_owner(_native.IrSchedulingTaskEventsMetadataHandle())
        owner, output = parent._owner, stream._owner_pointer
        registration_pointer = ctypes.byref(registration)
        open_native = _native.ams_mel_ir_scheduling_task_events_open

        def register(diagnostic, required):
            capacity, required_pointer = len(diagnostic), ctypes.byref(required)
            # Recheck after preparing final arguments, then claim the one-shot
            # immediately before dispatch.
            parent._require_open()
            if getattr(parent, "_task_events_attempted", False):
                raise _local_error(ErrorKind.INVALID_ARGUMENT, "TaskEvents registration is one-shot")
            parent._task_events_attempted = True
            return open_native(owner, queue_capacity, output, registration_pointer,
                               diagnostic, capacity, required_pointer)

        _call_with_diagnostic(register)
        if not stream.is_open or registration.value != int(CommandReturn.SUCCESS):
            raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                               "TaskEvents open needs an owner and SUCCESS registration")
    except BaseException as error:
        if stream is not None:
            stream.__del__()  # One attempt even for unexpected failed-call output.
        if isinstance(error, MelError):
            try:
                result = CommandReturn(registration.value)
            except ValueError:
                result = None
            raise TaskEventsOpenError(error.kind, error.diagnostic, error.diagnostic_required,
                                      error.native_status, result) from error
        raise
    return stream


class TaskEventsStream(_NativeOwner):
    """Unique consumer of the bounded native TaskEvents FIFO.

    The queue drops incoming reports when full. Closing this stream discards
    unread reports but neither unregisters the callback nor affects other
    families or requests. The stream retains neither Scheduling nor Session.
    Scheduling Close stops admission, wakes receivers and leaves queued
    reports drainable. ``is_open`` indicates local ownership, not usability.

    Externally serialize receive, counters and close on this stream, and
    registration versus operations on the parent Scheduling owner.
    """

    _close_function = staticmethod(_native.ams_mel_ir_scheduling_task_events_close)

    def __init__(self) -> None:
        raise TypeError("use SchedulingChannel.open_task_events")

    def __copy__(self):
        raise TypeError("TaskEventsStream is a unique native owner")

    def __deepcopy__(self, memo):
        raise TypeError("TaskEventsStream is a unique native owner")

    def __reduce_ex__(self, protocol):
        raise TypeError("TaskEventsStream has unique ownership and cannot be pickled")

    def _require_open(self) -> None:
        error = getattr(self, "_close_error", None)
        if error is not None:
            raise error
        super()._require_open()
        if getattr(self, "_close_attempted", False):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "TaskEvents owner has uncertain closure")

    def receive(self, timeout_ms: int = 0) -> TaskEvents:
        """Copy the oldest report and release its event before returning.

        Zero polls; positive timeouts are uint32 milliseconds and never cancel
        provider work. After Scheduling Close, queued reports drain before
        STREAM_STOPPED or PROVIDER_FAILED. Unknown event types fail atomically.
        """
        self._require_open()
        _exact_timeout(timeout_ms)
        event = _native.IrSchedulingTaskEventsEventHandle()
        output = ctypes.byref(event)
        close_native = _native.ams_mel_ir_scheduling_task_events_event_close
        close_attempted = False

        def close_event(diagnostic, required):
            nonlocal close_attempted
            capacity, required_pointer = len(diagnostic), ctypes.byref(required)
            close_attempted = True
            return close_native(output, diagnostic, capacity, required_pointer)

        try:
            _call_with_diagnostic(
                lambda diagnostic, required: _native.ams_mel_ir_scheduling_task_events_receive(
                    self._owner, timeout_ms, output, diagnostic, len(diagnostic), ctypes.byref(required)))
            if not event.value:
                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                                   "TaskEvents receive succeeded without an event")
            view = ctypes.POINTER(_native.IrTaskEventsV1)()
            _call_with_diagnostic(
                lambda diagnostic, required: _native.ams_mel_ir_scheduling_task_events_event_view(
                    event, ctypes.byref(view), diagnostic, len(diagnostic), ctypes.byref(required)))
            _checked_span_address(view, 1, _native.IrTaskEventsV1, "TaskEvents event view")
            try:
                result = _report_from_raw(view.contents)
            except MemoryError:
                raise _local_error(ErrorKind.INTERNAL_ERROR,
                                   "unable to allocate owned storage for TaskEvents") from None
            _call_with_diagnostic(close_event)
            if event.value:
                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                                   "TaskEvents event close did not consume its owner")
        except BaseException:
            # Preserve the primary exception; an invoked release is never retried.
            if event.value and not close_attempted:
                try:
                    close_native(output, None, 0, None)
                except BaseException:
                    pass
            raise
        return result

    def counters(self) -> TaskEventsCounters:
        """Snapshot all three native callback counters without resetting them."""
        self._require_open()
        raw = _native.IrC2MetadataCountersV1()
        _call_with_diagnostic(
            lambda diagnostic, required: _native.ams_mel_ir_scheduling_task_events_get_counters(
                self._owner, ctypes.byref(raw), diagnostic, len(diagnostic), ctypes.byref(required)))
        return TaskEventsCounters(raw.events_received, raw.events_dropped_queue_full,
                                  raw.malformed_or_unsupported)

    def close(self) -> None:
        """Close only this consumer; idempotent after release, never retried when uncertain."""
        error = getattr(self, "_close_error", None)
        if error is not None:
            raise error
        if not self.is_open:
            return
        if getattr(self, "_close_attempted", False):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "TaskEvents owner has uncertain closure")
        close_native, output = self._close_function, self._owner_pointer

        def close_owner(diagnostic, required):
            capacity, required_pointer = len(diagnostic), ctypes.byref(required)
            self._close_attempted = True
            return close_native(output, diagnostic, capacity, required_pointer)

        try:
            _call_with_diagnostic(close_owner)
            if self.is_open:
                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                                   "TaskEvents close did not consume its owner")
        except BaseException as error:
            if getattr(self, "_close_attempted", False):
                self._close_error = error
            raise

    def __del__(self) -> None:
        try:
            if getattr(self, "_close_attempted", False):
                return
            self._close_attempted = True
            super().__del__()
        except BaseException:
            pass
