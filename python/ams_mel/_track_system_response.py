"""Optional IR Track SystemTrackDataResponse submission and request ownership."""

from __future__ import annotations

import ctypes
from dataclasses import dataclass

from . import _native
from ._c2_convert import _copy_command_status
from ._c2_system_track_response import SystemTrackDataResponse, _encode_system_track_data_response
from ._c2_types import C2CommandStatus
from ._errors import ErrorKind, _call_with_diagnostic, _local_error
from ._track_request import _TrackCommandRequest, _wait_track_command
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


class TrackSystemTrackDataRequest(_TrackCommandRequest):
    """Unique Track observer; keeps neither the Python channel nor Session alive.

    Externally serialize Wait and Close on this request. Timeout and Close do
    not cancel provider work or release its native admission early.
    """

    def __init__(self) -> None:
        raise TypeError("use TrackChannel.submit_system_track_data_response")

    @classmethod
    def _from_owner(cls, owner: _native.IrTrackSystemResponseRequestHandle) -> TrackSystemTrackDataRequest:
        return cls._prepare_owner(owner, _native.ams_mel_ir_track_system_response_request_close,
                                  "Track system response")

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
            return _wait_track_command(
                self._owner, timeout_ms, _native.ams_mel_ir_track_system_response_request_wait,
                _native.IrTrackSystemResponseResultV1, TrackSystemTrackDataCompleted,
                TrackSystemTrackDataRejected, _copy_command_status, self._label)
        except (MemoryError, OverflowError) as error:
            raise _local_error(ErrorKind.INTERNAL_ERROR,
                               "unable to allocate Track system response result storage") from error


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
