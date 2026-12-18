"""Private implementation of the safe IR Track channel."""

from __future__ import annotations

import ctypes as _ctypes
from typing import Any

from . import _native
from ._c2_system_track_response import SystemTrackDataResponse
from ._common import ChannelView, _open_channel_view
from ._errors import ErrorKind, MelError, _call_with_diagnostic, _local_error
from ._ffi import _channel_capabilities
from ._track_data_update import TrackDataUpdateRequest, _submit_track_data_update
from ._track_metadata import TrackMetadataStream, _open_metadata
from ._track_system_response import TrackSystemTrackDataRequest, _submit_system_track_data_response
from ._track_update_types import TrackDataUpdate
from ._types import ChannelCapability


class TrackChannel:
    """Unique Attached/Enabled Track owner, independent of the public Session.

    Unlike the owner, common views are weak. Callers must serialize operations
    and close on the same Track owner; the GIL does not provide that guarantee.
    """

    def __init__(self) -> None:
        raise TypeError("use Session.open_track_channel")

    @classmethod
    def _prepare_open(cls, owner: _native.IrTrackHandle) -> TrackChannel:
        if type(owner) is not _native.IrTrackHandle or owner.value:
            raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                               "Track open requires a valid empty owner slot")
        pointer = _ctypes.pointer(owner)
        result = cls.__new__(cls)
        result._owner_pointer = pointer
        result._close_function = _native.ams_mel_ir_track_close
        result._owner = owner
        result._close_state = "opening"
        result._metadata_attempted = False
        return result

    def _publish_open(self) -> None:
        if not self._owner.value:
            raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                               "Track open succeeded without returning an owner")
        self._close_state = "live"

    def _abandon_open(self) -> None:
        # Native Open owns rollback. An unexpected owner gets at most one
        # non-masking cleanup attempt, even if publication was interrupted.
        self._close_state = "uncertain"
        try:
            if self._owner.value:
                self._close_function(self._owner_pointer, None, 0, None)
        except BaseException:
            pass

    def __reduce_ex__(self, protocol: int) -> Any:
        raise TypeError("TrackChannel has unique ownership and cannot be copied or pickled")

    @property
    def is_open(self) -> bool:
        """Whether the owner is locally open, not whether Enable succeeded."""
        return self._close_state == "live" and bool(self._owner.value)

    def _require_open(self) -> None:
        if not self.is_open:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "TrackChannel is logically closed")

    def enable(self) -> None:
        """Explicitly Enable; already Enabled is a no-op, and failure is terminal."""
        self._require_open()
        _call_with_diagnostic(
            lambda diagnostic, required: _native.ams_mel_ir_track_enable(
                self._owner, diagnostic, len(diagnostic), _ctypes.byref(required)))

    def capabilities(self) -> ChannelCapability:
        """Copy complete capabilities while Attached or Enabled, without enabling."""
        self._require_open()
        return _channel_capabilities(self._owner, _native.ams_mel_ir_track_get_capabilities)

    def channel_view(self) -> ChannelView:
        """Return a weak common view that keeps neither this owner nor Session alive."""
        self._require_open()
        return _open_channel_view(_native.ams_mel_ir_channel_from_track, self._owner)

    def open_metadata(self, queue_capacity: int = 16) -> TrackMetadataStream:
        """Explicitly register one inbound metadata FIFO while Attached or Enabled.

        The native attempt is one-shot, even on failure. The stream is independent
        of this Python owner and does not submit responses to inbound requests.
        """
        return _open_metadata(self, queue_capacity)

    def submit_system_track_data_response(
        self, response: SystemTrackDataResponse
    ) -> TrackSystemTrackDataRequest:
        """Submit the optional Track response once; this channel must be Enabled.

        The returned observer is independent of this channel and its metadata
        stream. Neither submission nor Wait opens or consumes a metadata FIFO.
        """
        return _submit_system_track_data_response(self, response)

    def submit_track_data_update(self, update: TrackDataUpdate) -> TrackDataUpdateRequest:
        """Submit one complete update on an explicitly Enabled Track channel.

        A failure after native send does not imply that work was never admitted.
        This request is independent of metadata and does not perform tracking.
        """
        return _submit_track_data_update(self, update)

    def close(self) -> None:
        """Close the owner, or explicitly retry a documented retained detach failure.

        Outstanding Buffer obligations refuse Close without closing the owner.
        A consumed owner stays closed even when disable failed. Uncertain native
        ownership is disarmed and cannot be retried. Failures preparing the
        call, before invocation, leave ownership unchanged.
        """
        if self._close_state == "uncertain":
            raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                               "Track ownership unresolved after Close")
        if self._close_state == "consumed":
            return
        was_live = self._close_state == "live"
        original = self._owner.value
        status = None

        def close_owner(diagnostic, required):
            nonlocal status
            pointer = self._owner_pointer
            close = self._close_function
            capacity = len(diagnostic)
            required_pointer = _ctypes.byref(required)
            self._close_state = "uncertain"
            status = int(close(pointer, diagnostic, capacity, required_pointer))
            return status

        try:
            _call_with_diagnostic(close_owner)
        except MelError as error:
            if self._close_state == "uncertain":
                if not self._owner.value:
                    self._close_state = "consumed"
                elif (self._owner.value == original
                      and status == _native.AMS_MEL_PROVIDER_FAILED
                      and error.native_status == status
                      and error.kind is ErrorKind.PROVIDER_FAILED):
                    if error.diagnostic == "Track detach failed; provider state retained":
                        self._close_state = "retry"
                    elif was_live and error.diagnostic == "Track Buffer registrations outstanding":
                        self._close_state = "live"
            raise
        if self._owner.value:
            raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                               "Track Close succeeded without consuming the owner")
        self._close_state = "consumed"

    def __enter__(self) -> TrackChannel:
        """Return the open owner without enabling it."""
        self._require_open()
        return self

    def __exit__(self, exception_type: object, exception: object, traceback: object) -> bool:
        """Close once on exit, preserving an exception from the context body."""
        if self.is_open:
            if exception_type is None:
                self.close()
            else:
                try:
                    self.close()
                except BaseException:
                    pass
        return False

    def __del__(self) -> None:
        try:
            if self.is_open:
                self._close_state = "uncertain"
                self._close_function(self._owner_pointer, None, 0, None)
        except BaseException:
            pass
