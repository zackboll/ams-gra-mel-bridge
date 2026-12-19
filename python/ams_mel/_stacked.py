"""Private StackedImage ownership and copied header acquisition."""

from __future__ import annotations

import ctypes as _ctypes
from dataclasses import dataclass

from . import _native
from ._common import ChannelView, _open_channel_view
from ._errors import ErrorKind, MelError, _call_with_diagnostic, _error_from_status, _local_error
from ._ffi import _channel_capabilities, _copy_uci_id
from ._image_snapshot import _SnapshotDiagnostic
from ._types import ChannelCapability, UciId
from ._validation import _validate_timeout


@dataclass(frozen=True, slots=True)
class StackFrameHeader:
    """Complete copied StackedImage header, valid after all owners close.

    Both :class:`UciId` values own their UUID bytes and UTF-8 labels. The unsigned scalars
    preserve the native fields as-is. Packed size and dead-pixel mask are
    header fields, not validated storage descriptors. Stack depth is not an
    Image band count, and bit depth and pixel depth are independent. No pixels,
    addresses or strides are exposed, and the value has no Close obligation.
    """

    capability_id: UciId
    activity_id: UciId
    stack_id: int
    packed_pixels_size: int
    width: int
    height: int
    dead_pixel_mask: int
    platform_id: int
    stack_depth: int
    txa_fom: int
    bit_depth: int
    pixel_depth: int


def _copy_stack_header(raw: _native.IrStackHeaderV1) -> StackFrameHeader:
    return StackFrameHeader(
        capability_id=_copy_uci_id(raw.capability_id, "stack capability ID"),
        activity_id=_copy_uci_id(raw.activity_id, "stack activity ID"),
        stack_id=raw.stack_id,
        packed_pixels_size=raw.packed_pixels_size,
        width=raw.width,
        height=raw.height,
        dead_pixel_mask=raw.dead_pixel_mask,
        platform_id=raw.platform_id,
        stack_depth=raw.stack_depth,
        txa_fom=raw.txa_fom,
        bit_depth=raw.bit_depth,
        pixel_depth=raw.pixel_depth,
    )


class StackedChannel:
    """Unique Attached/Enabled owner; externally serialize all operations.

    Views are weak and share the same serialization requirement. Session
    closure does not invalidate this channel and Close never cancels admitted
    requests. Neither factory registers Buffers or enables the channel. Only
    :meth:`Session.open_stacked_channel_with_listener` installs a header listener.
    After a native Close attempt only a documented retained detach failure may
    be explicitly retried. Automatic cleanup never retries, even that failure.
    Uncertain ownership deliberately retains resources rather than risking a
    double release or unloading code still used by provider objects.
    """

    def __init__(self) -> None:
        raise TypeError("use Session.open_stacked_channel")

    @classmethod
    def _from_owner(cls, owner: _native.IrStackedHandle) -> StackedChannel:
        # Complete potentially raising preparation before transferring ownership.
        pointer = _ctypes.pointer(owner)
        result = cls.__new__(cls)
        result._owner_pointer = pointer
        result._close_function = _native.ams_mel_ir_stacked_close
        result._close_state = "live"
        result._owner = owner
        return result

    @property
    def is_open(self) -> bool:
        """Local handle presence only, not enablement, health or usability."""
        return bool(self._owner.value)

    def _require_open(self) -> None:
        if not self.is_open or self._close_state != "live":
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "StackedChannel is logically closed")

    def enable(self) -> None:
        """Explicit idempotent Enable; native refusal/exception fails the lifecycle."""
        self._require_open()
        _call_with_diagnostic(
            lambda diagnostic, required: _native.ams_mel_ir_stacked_enable(
                self._owner, diagnostic, len(diagnostic), _ctypes.byref(required)))

    def capabilities(self) -> ChannelCapability:
        """Complete immutable Python-owned snapshot, including zero stack layouts."""
        self._require_open()
        return _channel_capabilities(self._owner, _native.ams_mel_ir_stacked_get_capabilities)

    def channel_view(self) -> ChannelView:
        """Existing common services; retains neither this Python owner nor Session."""
        self._require_open()
        return _open_channel_view(_native.ams_mel_ir_channel_from_stacked, self._owner)

    def receive_header(self, timeout_ms: int) -> StackFrameHeader:
        """Receive one copied :class:`StackFrameHeader`, never pixels.

        Register application Buffers through the common view before explicit
        Enable. A header is queued only after successful provider Buffer return.
        Receive is FIFO; a full queue drops incoming events. A uint32 timeout
        of zero polls; expiry reports ``TIMEOUT``. After common Disable, drain
        queued headers until ``STREAM_STOPPED``. A listener-free owner is
        refused. A failed Buffer return follows the native retention policy.
        Serialize with all operations on the channel and its associated views.
        """
        self._require_open()
        _validate_timeout(timeout_ms)
        timeout = _ctypes.c_uint32(timeout_ms)
        owner = _native.IrStackHeaderHandle()
        owner_pointer = _ctypes.byref(owner)
        raw = _native.IrStackHeaderV1()
        raw_pointer = _ctypes.byref(raw)
        diagnostic = _SnapshotDiagnostic()
        receive_native = _native.ams_mel_ir_stacked_receive_header
        view_native = _native.ams_mel_ir_stack_header_view
        close_native = _native.ams_mel_ir_stack_header_close
        args = (timeout, owner_pointer, *diagnostic.args)
        self._require_open()
        status = receive_native(self._owner, *args)
        if (status == _native.AMS_MEL_OK) != bool(owner):
            raise diagnostic.ownership_error(status, "stack header receive status and handle disagree")
        if status != _native.AMS_MEL_OK:
            diagnostic.check(status)

        primary = None
        try:
            diagnostic.check(status)
            view_status = view_native(owner, raw_pointer)
            if view_status != _native.AMS_MEL_OK:
                raise _error_from_status(view_status, None, None)
            return _copy_stack_header(raw)
        except BaseException as error:
            primary = error
            raise
        finally:
            try:
                close_status = close_native(owner_pointer)
                if owner:
                    inconsistency = MelError(
                        ErrorKind.PROTOCOL_INCONSISTENCY,
                        "stack header Close did not consume its handle", native_status=close_status,
                    )
                    if close_status != _native.AMS_MEL_OK:
                        raise inconsistency from _error_from_status(close_status, None, None)
                    raise inconsistency
                if close_status != _native.AMS_MEL_OK:
                    raise _error_from_status(close_status, None, None)
            except BaseException as cleanup:
                if primary is None:
                    raise
                raise primary from cleanup

    def close(self) -> None:
        """Close once, or explicitly retry only a proven retained detach failure.

        Outstanding Buffer obligations refuse Close without closing the owner.
        Disable failure may consume the owner despite reporting an error. An
        exception, malformed diagnostic or unexpected output disarms cleanup.
        Preparation failures before native invocation leave ownership unchanged.
        """
        if self._close_state == "uncertain":
            raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                               "Stacked ownership unresolved after Close")
        if not self.is_open:
            return
        was_live = self._close_state == "live"
        original = self._owner.value
        status = None

        def close_owner(diagnostic, required):
            nonlocal status
            # Prepare arguments before changing state: no native call means no
            # ownership uncertainty. Once entered, only the exact contract below
            # can restore explicit retry permission.
            pointer = self._owner_pointer
            capacity = len(diagnostic)
            required_pointer = _ctypes.byref(required)
            close_function = self._close_function
            self._close_state = "uncertain"
            status = int(close_function(pointer, diagnostic, capacity, required_pointer))
            return status

        try:
            _call_with_diagnostic(close_owner)
        except MelError as error:
            if self._close_state == "uncertain":
                if not self._owner.value:
                    self._close_state = "consumed"
                elif (self._owner.value == original
                      and status == _native.AMS_MEL_PROVIDER_FAILED
                      and error.native_status == _native.AMS_MEL_PROVIDER_FAILED
                      and error.kind is ErrorKind.PROVIDER_FAILED):
                    if error.diagnostic == "Stacked detach failed; provider state retained":
                        self._close_state = "retry"
                    elif was_live and error.diagnostic_required == 1 and error.diagnostic is None:
                        # The native preterminal Buffer refusal leaves the
                        # initial, validated empty diagnostic intact.
                        self._close_state = "live"
            raise
        if self._owner.value:
            raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                               "Stacked Close succeeded without consuming the owner")
        self._close_state = "consumed"

    def __enter__(self) -> StackedChannel:
        """Return this existing open owner without starting or enabling provider work."""

        self._require_open()
        return self

    def __exit__(self, exception_type: object, exception: object, traceback: object) -> bool:
        # Context cleanup is automatic, not an explicit detach retry request.
        """Close on context exit, preserving an exception raised by the with body."""

        if self._close_state == "live":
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
            if self._close_state == "live" and self.is_open:
                self._close_state = "uncertain"
                self._close_function(self._owner_pointer, None, 0, None)
        except BaseException:
            pass
