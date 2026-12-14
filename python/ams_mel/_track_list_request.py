"""Typed PrioritizedTrackList observation over the existing native cache."""

from __future__ import annotations

import ctypes
from dataclasses import dataclass
import sys

from . import _native
from ._errors import (
    ErrorKind, _call_with_diagnostic, _decode_complete_buffer, _error_from_status, _local_error,
)
from ._requests import _WAIT_DIAGNOSTIC_CAPACITY
from ._scheduling_execute_task_ack import _exact_timeout
from ._scheduling_update_track_list import TrackListResponse
from ._types import MelErrorCode


@dataclass(frozen=True)
class TrackListCompleted:
    """A provider :class:`TrackListResponse`, including REJECTED and REJECTED_EXPIRED.

    This is not a MEL error or evidence of physical tracking or execution.
    """

    response: TrackListResponse


@dataclass(frozen=True)
class TrackListRejected:
    """A MEL ErrorOr rejection, distinct from a completed rejection receipt.

    ``description`` is owned bytes, excluding the ABI terminator but retaining
    any embedded NUL and non-UTF-8 bytes.
    """

    code: MelErrorCode
    description: bytes


class TrackListRequest:
    """Unique observer of an admitted Scheduling PrioritizedTrackList request.

    Created by :meth:`SchedulingChannel.send_prioritized_tracks`. Close
    explicitly when done. Native work is independent of this observer, the
    Python command and the public channel and Session owners. Serialize wait
    and close on this owner; the GIL does not provide that guarantee.
    """

    def __init__(self) -> None:
        raise TypeError("use SchedulingChannel.send_prioritized_tracks")

    def __reduce_ex__(self, protocol: int):
        raise TypeError("TrackListRequest has unique ownership and cannot be copied or pickled")

    @property
    def is_open(self) -> bool:
        """Whether this observer is locally owned and open."""
        return getattr(self, "_live", False) and bool(self._owner)

    def wait(self, timeout_ms: int) -> TrackListCompleted | TrackListRejected:
        """Observe the cached typed result, waiting at most uint32 milliseconds.

        Zero polls. Timeout raises MelError without cancelling work. A large
        diagnostic may require one cached reread, not another submission.
        No metadata is registered, correlated or consumed.
        """
        if not self.is_open:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "TrackListRequest is logically closed")
        _exact_timeout(timeout_ms)
        try:
            return _wait_for_track_list(self._owner, timeout_ms)
        except MemoryError:
            raise _local_error(ErrorKind.INTERNAL_ERROR, "unable to allocate TrackList wait storage") from None

    def close(self) -> None:
        """Release only the observer, not the work; idempotent locally.

        A failed native close is reported but never retried, since consumption
        may be uncertain.
        """
        if not self.is_open:
            return

        def consume(diagnostic, required):
            close = self._close_function
            owner_pointer = self._owner_pointer
            capacity = len(diagnostic)
            required_pointer = ctypes.byref(required)
            # Local preparation has succeeded. From the call onward, the
            # native observer may have been consumed even if Close fails.
            self._live = False
            return close(owner_pointer, diagnostic, capacity, required_pointer)

        _call_with_diagnostic(consume)
        if self._owner:
            raise _protocol("TrackList close succeeded without consuming the request owner")

    def _abandon(self) -> None:
        self._live = False
        try:
            if self._owner:
                self._close_function(self._owner_pointer, None, 0, None)
        except BaseException:
            pass

    def __del__(self) -> None:
        if self.is_open:
            self._abandon()


def _protocol(message: str):
    return _local_error(ErrorKind.PROTOCOL_INCONSISTENCY, message)


def _submit_track_list(submit) -> TrackListRequest:
    request = TrackListRequest.__new__(TrackListRequest)
    request._live = False
    request._owner = _native.IrTrackListRequestHandle()
    request._owner_pointer = ctypes.pointer(request._owner)
    request._close_function = _native.ams_mel_ir_track_list_request_close
    try:
        _call_with_diagnostic(lambda diagnostic, required: submit(request._owner_pointer, diagnostic, required))
        if not request._owner:
            raise _protocol("PrioritizedTrackList submission succeeded without returning a request owner")
        request._live = True
    except BaseException:
        # Native owns rollback. Clean up unexpected publication at most once,
        # even if close raises or does not clear the slot.
        request._abandon()
        raise
    return request


def _wait_for_track_list(owner: _native.IrTrackListRequestHandle, timeout_ms: int) -> TrackListCompleted | TrackListRejected:
    def wait(timeout: int, size: int):
        try:
            diagnostic = ctypes.create_string_buffer(size)
        except (OverflowError, ValueError):
            raise _local_error(ErrorKind.INTERNAL_ERROR, "unable to allocate TrackList diagnostic storage") from None
        ctypes.memset(diagnostic, 0xFF, size)
        result = _native.IrTrackListResultV1()
        required = ctypes.c_size_t()
        status = int(_native.ams_mel_ir_track_list_request_wait(
            owner, timeout, ctypes.byref(result), diagnostic, size, ctypes.byref(required)))
        return status, result.value, result.error_code, required.value, diagnostic

    status, receipt, code, size, diagnostic = wait(timeout_ms, _WAIT_DIAGNOSTIC_CAPACITY)
    if not 0 < size <= sys.maxsize:
        raise _protocol("TrackList wait returned an invalid diagnostic size")
    if status == _native.AMS_MEL_OK:
        if size != 1 or diagnostic[0] != b"\0":
            raise _protocol("successful TrackList wait returned a diagnostic")
        if code != _native.AMS_MEL_ERROR_NONE:
            raise _protocol("successful TrackList wait returned an error code")
        try:
            return TrackListCompleted(TrackListResponse(receipt))
        except ValueError as error:
            raise _protocol(f"TrackList wait returned unknown receipt {receipt}") from error

    rejected = status == _native.AMS_MEL_COMMAND_REJECTED
    if rejected:
        if receipt != _native.AMS_MEL_IR_TRACK_LIST_RESPONSE_NONE:
            raise _protocol("rejected TrackList wait also returned a receipt")
        error_code = MelErrorCode(code)
        if error_code.name not in MelErrorCode.__members__:
            raise _protocol(f"TrackList wait returned unknown MEL error code {code}")

    if size > len(diagnostic):
        if status == _native.AMS_MEL_TIMEOUT:
            raise _error_from_status(status, None, size)
        # Binary diagnostics fill the short buffer exactly up to an extra NUL.
        if rejected and diagnostic[-1] != b"\0":
            raise _protocol("truncated TrackList rejection description was not terminated")
        cached_status, cached_receipt, cached_code, cached_size, complete = wait(0, size)
        if (cached_status, cached_receipt, cached_code, cached_size) != (status, receipt, code, size):
            raise _protocol("terminal TrackList wait changed during diagnostic retry")
        if rejected and complete[:len(diagnostic) - 1] != diagnostic[:-1]:
            raise _protocol("TrackList rejection description changed during diagnostic retry")
        diagnostic = complete

    payload = diagnostic[:size]
    if rejected:
        if payload[-1:] != b"\0":
            raise _protocol("TrackList rejection description was not terminated")
        return TrackListRejected(error_code, payload[:-1])
    message = _decode_complete_buffer(payload, "diagnostic")
    raise _error_from_status(status, message or None, size)
