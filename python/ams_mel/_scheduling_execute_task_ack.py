"""Opt-in Scheduling ExecuteTaskAck reception over the existing native FIFO."""

from __future__ import annotations

import ctypes
from dataclasses import dataclass

from . import _native
from ._common import _NativeOwner
from ._errors import ErrorKind, MelError, _call_with_diagnostic, _local_error
from ._ffi import _checked_span_address
from ._types import CommandReturn
from ._validation import _validate_size_t, _validate_timeout, _validate_uint32


@dataclass(frozen=True)
class ExecuteTaskAck:
    """Owned acknowledgement metadata with both complete uint32 identifiers.

    ``command_id`` is ``getCommandID()`` and ``request_id`` is ``getReqId()``.
    Zero, UINT32_MAX, unequal and duplicate values are all valid. Receipt means
    the provider delivered an acknowledgement; it does not establish task
    completion or success, and it is never correlated with a local request.
    """

    command_id: int
    request_id: int

    def __post_init__(self) -> None:
        _exact_uint32(self.command_id, "command_id")
        _exact_uint32(self.request_id, "request_id")


def _exact_int(value: object, name: str) -> None:
    # Exclude int subclasses: their comparison or conversion hooks could pass a
    # check that ctypes would not honour (it converts modulo the C width).
    if type(value) is not int:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} must be an exact int")


def _exact_uint32(value: object, name: str) -> None:
    _exact_int(value, name)
    _validate_uint32(value, name)


def _exact_timeout(timeout_ms: object) -> None:
    _exact_int(timeout_ms, "timeout_ms")
    _validate_timeout(timeout_ms)


@dataclass(frozen=True)
class ExecuteTaskAckCounters:
    """Complete saturating uint64 callback counters, independent of Receive."""

    events_received: int
    events_dropped_queue_full: int
    malformed_or_unsupported: int


class ExecuteTaskAckOpenError(MelError):
    """Registration failure with the separately published provider Return, if any.

    ``registration`` is the exact known :class:`CommandReturn` (for example
    ``FAIL``, ``NOT_IMPLEMENTED`` or ``NOT_SUPPORTED``) or ``None`` when no valid
    Return was published: local validation, a repeated attempt, a provider
    exception or an unknown provider result.
    """

    def __init__(self, kind: ErrorKind, diagnostic: str | None,
                 diagnostic_required: int | None = None, native_status: int | None = None,
                 registration: CommandReturn | None = None) -> None:
        super().__init__(kind, diagnostic, diagnostic_required, native_status)
        self.registration = registration


def _ack_from_raw(raw: _native.IrExecuteTaskAckV1) -> ExecuteTaskAck:
    # The caller validated the complete fixed record address before this read.
    return ExecuteTaskAck(int(raw.command_id), int(raw.request_id))


def _open_execute_task_ack(parent, queue_capacity: int) -> ExecuteTaskAckStream:
    registration = ctypes.c_uint32(0xFFFFFFFF)  # Not a published MEL Return.
    stream = None
    try:
        parent._require_open()
        _exact_int(queue_capacity, "queue_capacity")
        _validate_size_t(queue_capacity, "queue_capacity")
        if queue_capacity == 0:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "queue_capacity must be positive")
        if getattr(parent, "_execute_task_ack_attempted", False):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "ExecuteTaskAck registration is one-shot")
        # Own the output slot before registration can synchronously deliver.
        stream = ExecuteTaskAckStream._from_owner(_native.IrSchedulingAckMetadataHandle())
        owner, output = parent._owner, stream._owner_pointer
        registration_pointer = ctypes.byref(registration)
        open_native = _native.ams_mel_ir_scheduling_execute_task_ack_open

        def register(diagnostic, required):
            capacity, required_pointer = len(diagnostic), ctypes.byref(required)
            # Recheck after final argument and diagnostic preparation, then mark
            # the attempt immediately before dispatch; no Python runs in between.
            parent._require_open()
            if getattr(parent, "_execute_task_ack_attempted", False):
                raise _local_error(ErrorKind.INVALID_ARGUMENT, "ExecuteTaskAck registration is one-shot")
            parent._execute_task_ack_attempted = True
            return open_native(owner, queue_capacity, output, registration_pointer,
                               diagnostic, capacity, required_pointer)

        _call_with_diagnostic(register)
        if not stream.is_open or registration.value != int(CommandReturn.SUCCESS):
            raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                               "ExecuteTaskAck open needs an owner and SUCCESS registration")
    except BaseException as error:
        if stream is not None:
            stream.__del__()  # One attempt even for unexpected failed-call output.
        if isinstance(error, MelError):
            # Never infer a Return from a status or diagnostic.
            try:
                result = CommandReturn(registration.value)
            except ValueError:
                result = None
            raise ExecuteTaskAckOpenError(error.kind, error.diagnostic, error.diagnostic_required,
                                          error.native_status, result) from error
        raise
    return stream


class ExecuteTaskAckStream(_NativeOwner):
    """Unique consumer of the native bounded ExecuteTaskAck FIFO.

    The FIFO uses DROP-INCOMING overflow. No Python Scheduling owner, Session
    or provider object is retained. Scheduling Close stops admission; already
    queued values remain drainable before STREAM_STOPPED (or PROVIDER_FAILED
    after uncertain provider cleanup). Close ends consumption only: it neither
    closes Scheduling, unregisters the provider callback (upstream has no
    unregister) nor promises callback quiescence.

    Externally serialize receive, counters and close on this owner, and
    registration versus operations on the parent Scheduling owner. The GIL is
    not a native ownership lock.
    """

    _close_function = staticmethod(_native.ams_mel_ir_scheduling_execute_task_ack_close)

    def __init__(self) -> None:
        raise TypeError("use SchedulingChannel.open_execute_task_ack")

    def __copy__(self):
        raise TypeError("ExecuteTaskAckStream is a unique native owner")

    def __deepcopy__(self, memo):
        raise TypeError("ExecuteTaskAckStream is a unique native owner")

    def __reduce_ex__(self, protocol):
        raise TypeError("ExecuteTaskAckStream has unique ownership and cannot be pickled")

    def _require_open(self) -> None:
        error = getattr(self, "_close_error", None)
        if error is not None:
            raise error
        super()._require_open()
        if getattr(self, "_close_attempted", False):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "ExecuteTaskAck owner has uncertain closure")

    def receive(self, timeout_ms: int = 0) -> ExecuteTaskAck:
        """Receive once, copy both identifiers, release the event, then publish.

        Zero polls; positive timeouts are finite uint32 milliseconds. TIMEOUT
        never cancels registration or provider work. Queued values drain
        before a native STREAM_STOPPED or PROVIDER_FAILED status is reported.
        """
        self._require_open()
        _exact_timeout(timeout_ms)
        event = _native.IrSchedulingAckEventHandle()
        output = ctypes.byref(event)
        close_native = _native.ams_mel_ir_scheduling_execute_task_ack_event_close
        close_attempted = False

        def close_event(diagnostic, required):
            nonlocal close_attempted
            capacity, required_pointer = len(diagnostic), ctypes.byref(required)
            close_attempted = True
            return close_native(output, diagnostic, capacity, required_pointer)

        try:
            _call_with_diagnostic(
                lambda diagnostic, required: _native.ams_mel_ir_scheduling_execute_task_ack_receive(
                    self._owner, timeout_ms, output, diagnostic, len(diagnostic), ctypes.byref(required)))
            if not event.value:
                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                                   "ExecuteTaskAck receive succeeded without an event")
            view = ctypes.POINTER(_native.IrExecuteTaskAckV1)()
            _call_with_diagnostic(
                lambda diagnostic, required: _native.ams_mel_ir_scheduling_execute_task_ack_event_view(
                    event, ctypes.byref(view), diagnostic, len(diagnostic), ctypes.byref(required)))
            _checked_span_address(view, 1, _native.IrExecuteTaskAckV1, "ExecuteTaskAck event view")
            result = _ack_from_raw(view.contents)
            _call_with_diagnostic(close_event)
            if event.value:
                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                                   "ExecuteTaskAck event close did not consume its owner")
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

    def counters(self) -> ExecuteTaskAckCounters:
        """Snapshot all three uint64 callback counters without resetting them."""
        self._require_open()
        raw = _native.IrC2MetadataCountersV1()  # Shared native counter layout.
        _call_with_diagnostic(
            lambda diagnostic, required: _native.ams_mel_ir_scheduling_execute_task_ack_get_counters(
                self._owner, ctypes.byref(raw), diagnostic, len(diagnostic), ctypes.byref(required)))
        return ExecuteTaskAckCounters(int(raw.events_received), int(raw.events_dropped_queue_full),
                                      int(raw.malformed_or_unsupported))

    def close(self) -> None:
        """Close only this consumer; idempotent after release, never retried when uncertain."""
        error = getattr(self, "_close_error", None)
        if error is not None:
            raise error
        if not self.is_open:
            return
        if getattr(self, "_close_attempted", False):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "ExecuteTaskAck owner has uncertain closure")
        close_native, output = self._close_function, self._owner_pointer

        def close_owner(diagnostic, required):
            capacity, required_pointer = len(diagnostic), ctypes.byref(required)
            self._close_attempted = True
            return close_native(output, diagnostic, capacity, required_pointer)

        try:
            _call_with_diagnostic(close_owner)
            if self.is_open:
                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                                   "ExecuteTaskAck close did not consume its owner")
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
