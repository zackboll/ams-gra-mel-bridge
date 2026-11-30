"""Optional IR Track SystemTrackDataResponse submission and request ownership."""

from __future__ import annotations

import ctypes
import sys
from dataclasses import dataclass

from . import _native
from ._c2_convert import _copy_command_status
from ._c2_system_track_response import SystemTrackDataResponse, _encode_system_track_data_response
from ._c2_types import C2CommandStatus
from ._common import _NativeOwner
from ._errors import (
    ErrorKind, _call_with_diagnostic, _decode_complete_buffer,
    _error_from_status, _local_error,
)
from ._types import MelErrorCode
from ._validation import _validate_timeout


@dataclass(frozen=True)
class TrackSystemTrackDataCompleted:
    """Owned CommandStatus, including a status whose own state is REJECTED.

    Completion does not establish operational incorporation of the input.
    """

    status: C2CommandStatus


@dataclass(frozen=True)
class TrackSystemTrackDataRejected:
    """MEL rejection with its error code and complete owned description."""

    code: MelErrorCode
    description: str


class TrackSystemTrackDataRequest(_NativeOwner):
    """Unique Track observer; keeps neither the Python channel nor Session alive.

    Externally serialize Wait and Close on this request. Timeout and Close do
    not cancel provider work or release its native admission early.
    """

    def __init__(self) -> None:
        raise TypeError("use TrackChannel.submit_system_track_data_response")

    @classmethod
    def _from_owner(cls, owner: _native.IrTrackSystemResponseRequestHandle) -> TrackSystemTrackDataRequest:
        request = super()._from_owner(owner)
        request._close_function = _native.ams_mel_ir_track_system_response_request_close
        request._close_attempted = False
        request._close_error = None
        return request

    def __reduce_ex__(self, protocol):
        raise TypeError("TrackSystemTrackDataRequest has unique ownership and cannot be copied or pickled")

    def _require_open(self) -> None:
        if self._close_error is not None:
            raise self._close_error
        super()._require_open()

    def wait(self, timeout_ms: int = 0) -> TrackSystemTrackDataCompleted | TrackSystemTrackDataRejected:
        """Poll at zero or wait for finite uint32 milliseconds without consuming.

        Timeout raises MelError and leaves the request open. Repeated terminal
        Waits read the native cache and copy any borrowed text before returning.
        """
        self._require_open()
        if type(timeout_ms) is not int:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "timeout_ms must be an exact int")
        _validate_timeout(timeout_ms)
        try:
            return _wait(self._owner, timeout_ms)
        except (MemoryError, OverflowError) as error:
            raise _local_error(ErrorKind.INTERNAL_ERROR,
                               "unable to allocate Track system response result storage") from error

    def close(self) -> None:
        """Release only the observer, not pending provider work.

        A failure before invocation leaves Close retryable. A failure after
        invocation disarms the owner; subsequent Close cannot release it again.
        """
        if self._close_error is not None:
            raise self._close_error
        if not self.is_open:
            return
        close_native, output = self._close_function, self._owner_pointer

        def close_owner(diagnostic, required):
            capacity, required_pointer = len(diagnostic), ctypes.byref(required)
            self._close_attempted = True
            return close_native(output, diagnostic, capacity, required_pointer)

        try:
            _call_with_diagnostic(close_owner)
            if self.is_open:
                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                                   "Track system response Close did not consume its owner")
        except BaseException as error:
            if self._close_attempted:
                self._close_error = error
            raise
        finally:
            if self._close_attempted:
                self._owner.value = None

    def __exit__(self, exception_type: object, exception: object, traceback: object) -> bool:
        """Close without masking an exception from the context body."""
        if exception_type is None:
            self.close()
        else:
            try:
                self.close()
            except BaseException:
                pass
        return False

    def _abandon(self) -> None:
        """At most one best-effort release, even on an interrupted submission."""
        try:
            if not self._close_attempted and self.is_open:
                self._close_attempted = True
                try:
                    self._close_function(self._owner_pointer, None, 0, None)
                finally:
                    self._owner.value = None
        except BaseException:
            pass

    def __del__(self) -> None:
        self._abandon()


def _submit_system_track_data_response(parent, response: SystemTrackDataResponse) -> TrackSystemTrackDataRequest:
    parent._require_open()
    request = None
    try:
        raw = _encode_system_track_data_response(response)
        raw_pointer = ctypes.byref(raw)
        request = TrackSystemTrackDataRequest._from_owner(_native.IrTrackSystemResponseRequestHandle())

        def submit(diagnostic, required):
            capacity, required_pointer = len(diagnostic), ctypes.byref(required)
            # Numeric conversion and call preparation can run Python code.
            parent._require_open()
            return _native.ams_mel_ir_track_submit_system_track_data_response(
                parent._owner, raw_pointer, request._owner_pointer,
                diagnostic, capacity, required_pointer)

        _call_with_diagnostic(submit)
        if not request.is_open:
            raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                               "Track system response submission succeeded without a request owner")
    except BaseException as error:
        if request is not None and request.is_open:
            request._abandon()
        elif isinstance(error, (MemoryError, OverflowError)):
            raise _local_error(ErrorKind.INTERNAL_ERROR,
                               "unable to allocate Track system response submission storage") from error
        raise
    return request


_WAIT_DIAGNOSTIC_CAPACITY = 512
_CACHED_ERROR_STATUSES = (
    _native.AMS_MEL_COMMAND_REJECTED, _native.AMS_MEL_PROVIDER_FAILED,
    _native.AMS_MEL_PROVIDER_EXCEPTION, _native.AMS_MEL_INTERNAL_ERROR,
)


def _wait(owner, timeout_ms):
    wait_native = _native.ams_mel_ir_track_system_response_request_wait

    def read(timeout, capacity):
        result = _native.IrTrackSystemResponseResultV1()
        diagnostic = ctypes.create_string_buffer(capacity)
        ctypes.memset(diagnostic, 0xFF, capacity)
        required = ctypes.c_size_t()
        status = int(wait_native(owner, timeout, ctypes.byref(result), diagnostic,
                                 capacity, ctypes.byref(required)))
        return status, required.value, diagnostic, result

    status, length, diagnostic, result = read(timeout_ms, _WAIT_DIAGNOSTIC_CAPACITY)
    if not 0 < length <= sys.maxsize:
        raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                           "native Track system response Wait returned an invalid diagnostic size")
    if status == _native.AMS_MEL_OK:
        if length != 1 or diagnostic[0] != b"\0" or result.error_code != _native.AMS_MEL_ERROR_NONE:
            raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                               "successful Track system response Wait returned an error or diagnostic")
        return TrackSystemTrackDataCompleted(
            _copy_command_status(result.status, "Track CommandStatus reason description"))

    # Only error_code is active on rejection; nothing is active on failure or timeout.
    rejected = status == _native.AMS_MEL_COMMAND_REJECTED
    code = result.error_code if rejected else None
    if length > len(diagnostic):
        if status not in _CACHED_ERROR_STATUSES:
            raise _error_from_status(status, None, length)  # Never reread a nonterminal poll.
        retry_status, retry_length, diagnostic, retry_result = read(0, length)
        if (retry_status != status or retry_length != length
                or (rejected and retry_result.error_code != code)):
            raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                               "native Track system response outcome changed during diagnostic reread")
    message = _decode_complete_buffer(diagnostic.raw[:length], "diagnostic")
    if rejected:
        return TrackSystemTrackDataRejected(MelErrorCode(code), message)
    raise _error_from_status(status, message or None, length)
