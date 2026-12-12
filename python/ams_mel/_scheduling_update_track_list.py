"""Opt-in Scheduling UpdateTrackListResponse reception over the native FIFO."""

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


class TrackListResponse(IntEnum):
    """Canonical IR track-list receipt, not proof of scheduling or execution.

    All four alternatives, including both rejections, are ordinary metadata
    values. NONE is a published receipt, not Python None.
    """

    NONE = _native.AMS_MEL_IR_TRACK_LIST_RESPONSE_NONE
    REJECTED = _native.AMS_MEL_IR_TRACK_LIST_RESPONSE_REJECTED
    REJECTED_EXPIRED = _native.AMS_MEL_IR_TRACK_LIST_RESPONSE_REJECTED_EXPIRED
    ACCEPTED = _native.AMS_MEL_IR_TRACK_LIST_RESPONSE_ACCEPTED


@dataclass(frozen=True, slots=True)
class UpdateTrackListResponse:
    """Owned copy of getCommandID() and getTrackListResponse().

    The identifier is an exact built-in uint32 int. Its value does not imply
    ordering, uniqueness, or correlation with any request.
    """

    command_id: int
    response: TrackListResponse

    def __post_init__(self) -> None:
        _exact_uint32(self.command_id, "command_id")
        if type(self.response) is not TrackListResponse:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "response must be a TrackListResponse")


@dataclass(frozen=True)
class UpdateTrackListCounters:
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


class UpdateTrackListOpenError(MelError):
    """Registration failure with the exact published provider Return, or None."""

    def __init__(self, kind: ErrorKind, diagnostic: str | None,
                 diagnostic_required: int | None = None, native_status: int | None = None,
                 registration: CommandReturn | None = None) -> None:
        super().__init__(kind, diagnostic, diagnostic_required, native_status)
        self.registration = registration

    def __reduce__(self):
        return (type(self), (self.kind, self.diagnostic, self.diagnostic_required,
                             self.native_status, self.registration))


def _report_from_raw(raw: _native.IrUpdateTrackListResponseV1) -> UpdateTrackListResponse:
    receipt = raw.response
    try:
        response = TrackListResponse(receipt)
    except ValueError as error:
        raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                           f"UpdateTrackListResponse view has unknown receipt {receipt}") from error
    return UpdateTrackListResponse(raw.command_id, response)


def _open_update_track_list(parent, queue_capacity: int) -> UpdateTrackListStream:
    registration = ctypes.c_uint32(0xFFFFFFFF)  # Not a published MEL Return.
    stream = None
    try:
        parent._require_open()
        _exact_int(queue_capacity, "queue_capacity")
        _validate_size_t(queue_capacity, "queue_capacity")
        if queue_capacity == 0:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "queue_capacity must be positive")
        if getattr(parent, "_update_track_list_attempted", False):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "UpdateTrackListResponse registration is one-shot")
        # Own the output slot before registration can synchronously deliver.
        stream = UpdateTrackListStream._from_owner(_native.IrSchedulingUpdateTrackListMetadataHandle())
        owner, output = parent._owner, stream._owner_pointer
        registration_pointer = ctypes.byref(registration)
        open_native = _native.ams_mel_ir_scheduling_update_track_list_open

        def register(diagnostic, required):
            capacity, required_pointer = len(diagnostic), ctypes.byref(required)
            # Check again after preparing all arguments, then consume the attempt
            # immediately before dispatch.
            parent._require_open()
            if getattr(parent, "_update_track_list_attempted", False):
                raise _local_error(ErrorKind.INVALID_ARGUMENT, "UpdateTrackListResponse registration is one-shot")
            parent._update_track_list_attempted = True
            return open_native(owner, queue_capacity, output, registration_pointer,
                               diagnostic, capacity, required_pointer)

        _call_with_diagnostic(register)
        if not stream.is_open or registration.value != int(CommandReturn.SUCCESS):
            raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                               "UpdateTrackListResponse open needs an owner and SUCCESS registration")
    except BaseException as error:
        if stream is not None:
            stream.__del__()  # One attempt even for unexpected failed-call output.
        if isinstance(error, MelError):
            try:
                result = CommandReturn(registration.value)
            except ValueError:
                result = None
            raise UpdateTrackListOpenError(error.kind, error.diagnostic, error.diagnostic_required,
                                           error.native_status, result) from error
        raise
    return stream


class UpdateTrackListStream(_NativeOwner):
    """Unique consumer of the bounded native UpdateTrackListResponse FIFO.

    The queue drops incoming reports when full. Closing this stream discards
    unread reports but neither unregisters the callback nor affects other
    families or requests. The stream retains neither Scheduling nor Session.
    Scheduling Close stops admission, wakes receivers and leaves queued
    reports drainable. ``is_open`` indicates local ownership, not usability.

    Externally serialize receive, counters and close on this stream, and
    registration versus operations on the parent Scheduling owner.
    """

    _close_function = staticmethod(_native.ams_mel_ir_scheduling_update_track_list_close)

    def __init__(self) -> None:
        raise TypeError("use SchedulingChannel.open_update_track_list")

    def __copy__(self):
        raise TypeError("UpdateTrackListStream is a unique native owner")

    def __deepcopy__(self, memo):
        raise TypeError("UpdateTrackListStream is a unique native owner")

    def __reduce_ex__(self, protocol):
        raise TypeError("UpdateTrackListStream has unique ownership and cannot be pickled")

    def _require_open(self) -> None:
        error = getattr(self, "_close_error", None)
        if error is not None:
            raise error
        super()._require_open()
        if getattr(self, "_close_attempted", False):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "UpdateTrackListResponse owner has uncertain closure")

    def receive(self, timeout_ms: int = 0) -> UpdateTrackListResponse:
        """Copy the oldest queued report and release its event before returning.

        Zero polls; positive timeouts are uint32 milliseconds and never cancel
        provider work. After Scheduling Close, queued reports drain before
        STREAM_STOPPED or PROVIDER_FAILED. Unknown receipts fail atomically.
        """
        self._require_open()
        _exact_timeout(timeout_ms)
        event = _native.IrSchedulingUpdateTrackListEventHandle()
        output = ctypes.byref(event)
        close_native = _native.ams_mel_ir_scheduling_update_track_list_event_close
        close_attempted = False

        def close_event(diagnostic, required):
            nonlocal close_attempted
            capacity, required_pointer = len(diagnostic), ctypes.byref(required)
            close_attempted = True
            return close_native(output, diagnostic, capacity, required_pointer)

        try:
            _call_with_diagnostic(
                lambda diagnostic, required: _native.ams_mel_ir_scheduling_update_track_list_receive(
                    self._owner, timeout_ms, output, diagnostic, len(diagnostic), ctypes.byref(required)))
            if not event.value:
                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                                   "UpdateTrackListResponse receive succeeded without an event")
            view = ctypes.POINTER(_native.IrUpdateTrackListResponseV1)()
            _call_with_diagnostic(
                lambda diagnostic, required: _native.ams_mel_ir_scheduling_update_track_list_event_view(
                    event, ctypes.byref(view), diagnostic, len(diagnostic), ctypes.byref(required)))
            _checked_span_address(view, 1, _native.IrUpdateTrackListResponseV1,
                                  "UpdateTrackListResponse event view")
            try:
                result = _report_from_raw(view.contents)
            except MemoryError:
                raise _local_error(ErrorKind.INTERNAL_ERROR,
                                   "unable to allocate owned storage for UpdateTrackListResponse") from None
            _call_with_diagnostic(close_event)
            if event.value:
                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                                   "UpdateTrackListResponse event close did not consume its owner")
        except BaseException:
            # Preserve the primary exception; an invoked release is never retried.
            if event.value and not close_attempted:
                try:
                    close_native(output, None, 0, None)
                except BaseException:
                    pass
            raise
        return result

    def counters(self) -> UpdateTrackListCounters:
        """Snapshot all three native callback counters without resetting them."""
        self._require_open()
        raw = _native.IrC2MetadataCountersV1()
        _call_with_diagnostic(
            lambda diagnostic, required: _native.ams_mel_ir_scheduling_update_track_list_get_counters(
                self._owner, ctypes.byref(raw), diagnostic, len(diagnostic), ctypes.byref(required)))
        return UpdateTrackListCounters(raw.events_received, raw.events_dropped_queue_full,
                                       raw.malformed_or_unsupported)

    def close(self) -> None:
        """Close only this consumer; idempotent after release, never retried when uncertain."""
        error = getattr(self, "_close_error", None)
        if error is not None:
            raise error
        if not self.is_open:
            return
        if getattr(self, "_close_attempted", False):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "UpdateTrackListResponse owner has uncertain closure")
        close_native, output = self._close_function, self._owner_pointer

        def close_owner(diagnostic, required):
            capacity, required_pointer = len(diagnostic), ctypes.byref(required)
            self._close_attempted = True
            return close_native(output, diagnostic, capacity, required_pointer)

        try:
            _call_with_diagnostic(close_owner)
            if self.is_open:
                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                                   "UpdateTrackListResponse close did not consume its owner")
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
