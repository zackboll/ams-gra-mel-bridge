"""Private image implementation; import public names from ams_mel."""

from __future__ import annotations

import ctypes as _ctypes

from . import _native
from ._navigation import NavigationRequest, _submit_navigation_report
from ._navigation_types import NavigationReport
from ._camera_response import CameraResponseStream, _open_camera_response
from ._image_metadata import ImageMetadataStream, _open_metadata
from ._optical_distortion_map import OpticalDistortionMapStream, _open_optical_distortion_map
from ._los_quaternion import LineOfSightQuaternionStream, _open_line_of_sight_quaternion
from ._nuc import NucStream, _open_nuc
from ._image_checkout import ImageCheckoutReceiver, _open_checkout_receiver
from ._image_snapshot import (
    FrameSnapshot, ImageAcquisitionAgreement, RepresentationFrameSnapshot,
    _receive_representation_snapshot, _receive_snapshot,
)
from ._errors import (
    ErrorKind,
    MelError,
    _call_with_diagnostic,
    _local_error,
)
from ._validation import (
    _validate_timeout,
)
from ._types import (
    Frame,
    ImageFlip,
    ImageType,
    StreamCounters,
)
from ._common import (
    ChannelView,
    _open_channel_view,
)


class ImageStream:
    """Unique Image owner for tight monochrome acquisition or a control-only attachment.

    Created by :meth:`Session.open_image_stream`, :meth:`Session.open_image_stream_with_agreement`
    or :meth:`Session.open_image_control`. Start is explicit; control-only owners provide commands/metadata
    without pixel buffers. Externally serialize operations on this owner.
    """

    def __init__(self) -> None:
        raise TypeError("ImageStream objects must be created by Session.open_image_stream")

    @classmethod
    def _from_owner(
        cls, owner: _native.IrStreamHandle, agreement: ImageAcquisitionAgreement | None = None,
    ) -> ImageStream:
        stream = cls.__new__(cls)
        stream._owner = owner
        stream._owner_pointer = _ctypes.pointer(owner)
        stream._close_function = _native.ams_mel_ir_stream_close
        stream._acquisition_agreement = agreement
        return stream

    @property
    def is_open(self) -> bool:
        """Local Image handle ownership, independent of Start, Stop or provider health."""

        return bool(self._owner.value)

    def _require_open(self) -> None:
        if not self.is_open:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "ImageStream is closed")

    def open_nuc(self, queue_capacity: int = 16) -> NucStream:
        """Opt into optional one-shot NUC registration, without starting Image."""
        return _open_nuc(self, queue_capacity, _native.ams_mel_ir_image_nuc_open)

    def open_metadata(self, queue_capacity: int = 16) -> ImageMetadataStream:
        """One-shot ordinary metadata registration; prefer before Image Start."""
        return _open_metadata(self, queue_capacity)

    def open_camera_response(self, queue_capacity: int = 16) -> CameraResponseStream:
        """Opt into one-shot CameraCommandResp reception, without starting Image."""
        return _open_camera_response(self, queue_capacity)

    def open_optical_distortion_map(self, queue_capacity: int = 16) -> OpticalDistortionMapStream:
        """Opt into optional one-shot ODM reception, without starting acquisition."""
        return _open_optical_distortion_map(self, queue_capacity)

    def open_line_of_sight_quaternion(self, queue_capacity: int = 16) -> LineOfSightQuaternionStream:
        """Opt into conditional one-shot quaternion reception, without Start.

        Registration requires sensor support and an Attached or Running Image.
        Externally serialize registration against parent operations.
        """
        return _open_line_of_sight_quaternion(self, queue_capacity)

    def open_checkout_receiver(self, queue_capacity: int, max_checkouts: int) -> ImageCheckoutReceiver:
        """Install the one-shot opaque checkout FIFO and return its :class:`ImageCheckoutReceiver`.

        Requires an Attached control-only owner before its first Start; a
        pixel acquisition owner, a started or stopped Image, or a second
        installation (even after the receiver is closed) raises
        ``PROVIDER_FAILED``. Both capacities are exact positive ints, with
        ``queue_capacity <= max_checkouts <= SIZE_MAX - 2``. ``queue_capacity``
        bounds queued callbacks; ``max_checkouts`` bounds queued plus leased
        checkouts. Excess callbacks are rejected and released natively.

        This neither starts the Image, allocates image buffers nor installs
        another provider listener. The receiver retains no Python parent.
        Serialize this call with other operations on this owner.
        """
        return _open_checkout_receiver(self, queue_capacity, max_checkouts)

    def start(self) -> None:
        """Explicitly start acquisition or enable a control-only Image attachment.

        A stopped stream cannot be restarted. Registration is separate; this method
        does not implicitly open metadata receivers.
        """

        self._require_open()
        _call_with_diagnostic(
            lambda diagnostic, required: _native.ams_mel_ir_stream_start(
                self._owner,
                diagnostic,
                len(diagnostic),
                _ctypes.byref(required),
            )
        )

    def submit_navigation_report(self, report: NavigationReport) -> NavigationRequest:
        """Submit once while Attached or Running; no implicit Start or metadata.

        Externally serialize with other operations on this ImageStream. The
        returned request is independent of Python parents; Close is not cancel.
        """
        return _submit_navigation_report(self, report)

    def _receive_raw(self, timeout_ms: int, raw: _native.IrFrameV1) -> None:
        _call_with_diagnostic(
            lambda diagnostic, required: _native.ams_mel_ir_stream_receive(
                self._owner,
                timeout_ms,
                _ctypes.byref(raw),
                diagnostic,
                len(diagnostic),
                _ctypes.byref(required),
            )
        )

    def receive(self, timeout_ms: int) -> Frame:
        """Receive one Python-owned Mono8 frame. A zero timeout polls."""

        self._require_open()
        _validate_timeout(timeout_ms)
        raw = _native.IrFrameV1()
        try:
            self._receive_raw(timeout_ms, raw)
        except MelError as error:
            if error.kind is not ErrorKind.BUFFER_TOO_SMALL:
                raise
        else:
            raise _local_error(
                ErrorKind.PROTOCOL_INCONSISTENCY,
                "empty receive unexpectedly succeeded",
            )

        pixel_required = int(raw.pixel_required)
        if pixel_required <= 0:
            raise _local_error(
                ErrorKind.PROTOCOL_INCONSISTENCY,
                "native frame requires zero pixel bytes",
            )
        try:
            pixel_storage = (_ctypes.c_uint8 * pixel_required)()
        except (MemoryError, OverflowError, ValueError):
            raise _local_error(
                ErrorKind.INTERNAL_ERROR,
                "unable to allocate frame pixel storage",
            ) from None
        raw.pixels = _ctypes.cast(pixel_storage, _ctypes.POINTER(_ctypes.c_uint8))
        raw.pixel_capacity = pixel_required
        try:
            self._receive_raw(0, raw)
        except MelError as error:
            if error.kind is ErrorKind.BUFFER_TOO_SMALL:
                raise _local_error(
                    ErrorKind.PROTOCOL_INCONSISTENCY,
                    "queued frame pixel requirement changed",
                ) from error
            if error.kind in (ErrorKind.TIMEOUT, ErrorKind.STREAM_STOPPED):
                raise _local_error(
                    ErrorKind.PROTOCOL_INCONSISTENCY,
                    "queued frame disappeared",
                ) from error
            raise
        if int(raw.pixel_required) != pixel_required:
            raise _local_error(
                ErrorKind.PROTOCOL_INCONSISTENCY,
                "delivered frame pixel requirement changed",
            )
        pixels = bytes(pixel_storage)
        return _frame_from_raw(raw, pixels, pixel_required)

    def receive_snapshot(self, timeout_ms: int) -> FrameSnapshot:
        """Dequeue one owned :class:`FrameSnapshot` from the same Mono8 FIFO as :meth:`receive`.

        Call :meth:`start` explicitly on an acquisition Image. Externally
        serialize Image operations, including both receive methods. Zero
        polls; a finite timeout is a queue wait in milliseconds, not a stop
        or cancellation. Queued frames drain after Stop. Control-only and
        closed Images cannot acquire pixels.

        Native failures raise ``MelError`` with the native status and available
        diagnostic. The private snapshot is closed before returning; a Close
        failure raises rather than returning a value and is never retried. If
        both copying and Close fail, the copy exception remains primary and the
        Close exception is its cause.
        """

        self._require_open()
        _validate_timeout(timeout_ms)
        return _receive_snapshot(self, timeout_ms)

    def receive_representation_snapshot(self, timeout_ms: int) -> RepresentationFrameSnapshot:
        """Dequeue one owned :class:`RepresentationFrameSnapshot` with unchanged native bytes.

        Use this method for an explicit Mono10/12/14/16 or Float32 stream. It also
        accepts legacy Mono8, from the same FIFO as :meth:`receive_snapshot`.
        :meth:`receive` and :meth:`receive_snapshot` refuse higher-depth streams
        without dequeuing. Float32 pixels are copied as IEEE 754 binary32 bytes
        in the agreed order, without decoding or byte conversion.
        Control-only Images cannot acquire pixels.

        Start explicitly and serialize operations on this Image externally.
        Zero polls; positive uint32 milliseconds bound the queue wait, not
        copying or cleanup. Queued frames drain after Stop. Timeout is not
        cancellation. As with :meth:`receive_snapshot`, the private native
        snapshot is closed before returning, with the same error precedence
        and no retry on release failure.
        """

        self._require_open()
        _validate_timeout(timeout_ms)
        return _receive_representation_snapshot(self, timeout_ms)

    def counters(self) -> StreamCounters:
        """Snapshot cumulative frame-callback counts without resetting them or consuming a frame."""

        self._require_open()
        raw = _native.IrStreamCountersV1()
        _call_with_diagnostic(
            lambda diagnostic, required: _native.ams_mel_ir_stream_get_counters(
                self._owner,
                _ctypes.byref(raw),
                diagnostic,
                len(diagnostic),
                _ctypes.byref(required),
            )
        )
        return StreamCounters(
            int(raw.frames_received),
            int(raw.frames_dropped_queue_full),
            int(raw.malformed_or_unsupported_frames),
        )

    def stop(self) -> None:
        """Stop the Image state machine while preserving queued frames for draining.

        The public handle remains owned until close; Stop is terminal for this
        attachment rather than a pause that permits restart.
        """

        self._require_open()
        _call_with_diagnostic(
            lambda diagnostic, required: _native.ams_mel_ir_stream_stop(
                self._owner,
                diagnostic,
                len(diagnostic),
                _ctypes.byref(required),
            )
        )

    def channel_view(self) -> ChannelView:
        """Create a weak common :class:`ChannelView` of this stream.

        Valid before Start. The View retains neither this object nor the
        Session; it owns only a native weak-view wrapper. Multiple independent
        Views are allowed.
        """

        if not self.is_open:
            raise _local_error(ErrorKind.PROVIDER_FAILED, "image stream is closed")
        return _open_channel_view(_native.ams_mel_ir_channel_from_stream, self._owner)

    def close(self) -> None:
        """Release this Image owner through the native close contract.

        A close failure may still consume the handle; is_open reports local
        ownership afterward. Explicit close exposes failures, while finalization
        performs best-effort non-raising cleanup.
        """

        if not self.is_open:
            return
        _call_with_diagnostic(
            lambda diagnostic, required: self._close_function(
                self._owner_pointer,
                diagnostic,
                len(diagnostic),
                _ctypes.byref(required),
            )
        )

    def __enter__(self) -> ImageStream:
        """Return this existing open owner without starting or enabling provider work."""

        self._require_open()
        return self

    def __exit__(self, exception_type: object, exception: object, traceback: object) -> bool:
        """Close on context exit, preserving an exception raised by the with body."""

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
            owner = getattr(self, "_owner", None)
            close_function = getattr(self, "_close_function", None)
            owner_pointer = getattr(self, "_owner_pointer", None)
            if owner is not None and owner.value and close_function is not None:
                close_function(owner_pointer, None, 0, None)
        except BaseException:
            pass


def _frame_from_raw(
    raw: _native.IrFrameV1, pixels: bytes, pixel_required: int
) -> Frame:
    if (
        int(raw.pixel_format) != _native.AMS_MEL_IR_PIXEL_MONO
        or int(raw.bits_per_pixel) != 8
        or int(raw.number_of_bands) != 1
    ):
        raise _local_error(
            ErrorKind.PROTOCOL_INCONSISTENCY,
            "native frame violates the Mono8 profile",
        )
    width = int(raw.width)
    height = int(raw.height)
    expected_bytes = width * height
    if width <= 0 or height <= 0:
        raise _local_error(
            ErrorKind.PROTOCOL_INCONSISTENCY,
            "native frame dimensions must be positive",
        )
    if expected_bytes != pixel_required or expected_bytes != len(pixels):
        raise _local_error(
            ErrorKind.PROTOCOL_INCONSISTENCY,
            "native frame dimensions do not match pixel count",
        )
    image_types = {
        _native.AMS_MEL_IR_IMAGE_STARING: ImageType.STARING,
        _native.AMS_MEL_IR_IMAGE_SCANNING: ImageType.SCANNING,
    }
    image_flips = {
        _native.AMS_MEL_IR_FLIP_NONE: ImageFlip.NONE,
        _native.AMS_MEL_IR_FLIP_VERTICAL: ImageFlip.VERTICAL,
        _native.AMS_MEL_IR_FLIP_HORIZONTAL: ImageFlip.HORIZONTAL,
        _native.AMS_MEL_IR_FLIP_BOTH: ImageFlip.BOTH,
    }
    try:
        image_type = image_types[int(raw.image_type)]
        image_flip = image_flips[int(raw.image_flip)]
    except KeyError as error:
        raise _local_error(
            ErrorKind.PROTOCOL_INCONSISTENCY,
            "native frame contains an unknown image type or flip",
        ) from error
    return Frame(
        int(raw.system_time_ns),
        int(raw.integration_time_ns),
        width,
        height,
        int(raw.bits_per_pixel),
        int(raw.number_of_bands),
        float(raw.horizontal_fov_rad),
        float(raw.vertical_fov_rad),
        int(raw.frame_id),
        int(raw.subframe_id),
        int(raw.subframe_total),
        image_type,
        image_flip,
        int(raw.image_flags),
        float(raw.dither_row),
        float(raw.dither_column),
        int(raw.row_offset),
        int(raw.column_offset),
        int(raw.band_index),
        pixels,
    )
