"""TrackDataUpdate-only dispatch and unique request ownership."""

from __future__ import annotations

import ctypes
from dataclasses import dataclass

from . import _native
from ._c2_convert import _copy_command_status
from ._c2_types import C2CommandStatus
from ._errors import ErrorKind, _call_with_diagnostic, _local_error
from ._track_request import _TrackCommandRequest, _wait_track_command
from ._track_update_types import TrackDataUpdate, _update_fields
from ._types import MelErrorCode, UciId
from ._validation import _validate_timeout


@dataclass(frozen=True)
class TrackDataUpdateCompleted:
    """Owned CommandStatus, including a status whose own state is REJECTED.

    Completion does not establish operational incorporation of the update.
    """

    status: C2CommandStatus


@dataclass(frozen=True)
class TrackDataUpdateRejected:
    """MEL rejection with its code and complete owned diagnostic."""

    code: MelErrorCode
    description: str


class TrackDataUpdateRequest(_TrackCommandRequest):
    """Unique observer, with no Python Track or Session parent.

    Externally serialize Wait and Close. Neither timeout nor Close cancels
    admitted provider work or releases its native admission early.
    """

    def __init__(self) -> None:
        raise TypeError("use TrackChannel.submit_track_data_update")

    @classmethod
    def _from_owner(cls, owner: _native.IrTrackUpdateRequestHandle) -> TrackDataUpdateRequest:
        return cls._prepare_owner(owner, _native.ams_mel_ir_track_update_request_close, "Track update")

    def wait(self, timeout_ms: int = 0) -> TrackDataUpdateCompleted | TrackDataUpdateRejected:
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
                self._owner, timeout_ms, _native.ams_mel_ir_track_update_request_wait,
                _native.IrTrackUpdateResultV1, TrackDataUpdateCompleted, TrackDataUpdateRejected,
                _copy_command_status, self._label)
        except (MemoryError, OverflowError) as error:
            raise _local_error(ErrorKind.INTERNAL_ERROR,
                               "unable to allocate Track update result storage") from error


class _RawTrackDataUpdate:
    """Validated ABI record and all label backing borrowed through Submit."""

    def __init__(self, update: TrackDataUpdate) -> None:
        fields = _update_fields(update)
        self._labels = []
        for name in ("capability_uuid", "activity_uuid", "entity_uuid"):
            fields[name] = self._id(fields[name])
        for name in ("track_position_ecef", "track_velocity_ecef"):
            vector = fields[name]
            fields[name] = _native.IrDirectionalV1(vector.x, vector.y, vector.z)
        fields["covariance"] = _native.IrTrackCovarianceV1(**vars(fields["covariance"]))
        fields["track_status"] = int(fields["track_status"])
        self.raw = _native.IrTrackDataUpdateV1(**fields)

    def _id(self, value: UciId) -> _native.UciIdV1:
        label = value.descriptive_label.encode("utf-8", errors="strict")
        backing = ctypes.create_string_buffer(label)
        self._labels.append(backing)
        return _native.UciIdV1(
            (ctypes.c_uint8 * 16).from_buffer_copy(value.uuid),
            _native.StringViewV1(ctypes.cast(backing, _native.CharPointer), len(label)))


def _submit_track_data_update(parent, update: TrackDataUpdate) -> TrackDataUpdateRequest:
    parent._require_open()
    request = None
    try:
        raw = _RawTrackDataUpdate(update)
        raw_pointer = ctypes.byref(raw.raw)
        request = TrackDataUpdateRequest._from_owner(_native.IrTrackUpdateRequestHandle())

        def submit(diagnostic, required):
            capacity, required_pointer = len(diagnostic), ctypes.byref(required)
            # Conversion and call preparation can run Python code.
            parent._require_open()
            return _native.ams_mel_ir_track_submit_update(
                parent._owner, raw_pointer, request._owner_pointer,
                diagnostic, capacity, required_pointer)

        _call_with_diagnostic(submit)
        if not request.is_open:
            raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                               "Track update submission succeeded without a request owner")
    except BaseException as error:
        if request is not None and request.is_open:
            request._abandon()
        elif isinstance(error, (MemoryError, OverflowError)):
            raise _local_error(ErrorKind.INTERNAL_ERROR,
                               "unable to allocate Track update submission storage") from error
        raise
    return request
