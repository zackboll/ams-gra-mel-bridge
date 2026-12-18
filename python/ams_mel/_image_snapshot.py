"""Copy the v1 Mono8 view while its private native snapshot is alive."""

from __future__ import annotations

import ctypes as _ctypes
from dataclasses import dataclass
from enum import IntEnum
from typing import TYPE_CHECKING

from . import _native
from ._errors import (
    ErrorKind, MelError, _DIAGNOSTIC_CAPACITY, _decode_complete_buffer,
    _error_from_status, _local_error,
)
from ._ffi import _checked_span, _checked_span_address, _copy_string_view
from ._health_types import Euler
from ._los_quaternion import Quaternion
from ._track_convert import _directional, _inertial_state, _quaternion
from ._track_types import Directional, SensorInertialState
from ._types import ComponentLocation, CoordinateSystem, ImageFlip, PixelFormat

if TYPE_CHECKING:
    from ._image import ImageStream


class SnapshotImageType(IntEnum):
    """Native frame classifications, including the published Reserved13 value.

    Unlike the legacy :class:`ImageType`, this is the full snapshot enum.
    The reserved value is reported without assigning it an interpretation.
    """

    STARING = _native.AMS_MEL_IR_IMAGE_STARING
    SCANNING = _native.AMS_MEL_IR_IMAGE_SCANNING
    RESERVED13 = _native.AMS_MEL_IR_IMAGE_RESERVED13


class ImageFlag(IntEnum):
    """One reported frame flag, not a bit mask; see :class:`FrameSnapshot`."""

    SCAN_FIRST = _native.AMS_MEL_IR_IMAGE_FLAG_SCAN_FIRST
    SCAN_LAST = _native.AMS_MEL_IR_IMAGE_FLAG_SCAN_LAST
    STARE_SNAPSHOT = _native.AMS_MEL_IR_IMAGE_FLAG_STARE_SNAPSHOT
    STARE_ROLLING = _native.AMS_MEL_IR_IMAGE_FLAG_STARE_ROLLING


@dataclass(frozen=True)
class ContributingSensor:
    """Reported sensor identity: a complete :class:`ComponentLocation` and unsigned sensor ID."""

    location: ComponentLocation
    sensor_id: int


@dataclass(frozen=True)
class NavError:
    """Four independent navigation error components; copied without reinterpreting units."""

    x: float
    y: float
    z: float
    w: float


@dataclass(frozen=True)
class SensorNavState:
    """Reported navigation state and all six error vectors in its original coordinate system.

    Each of the three angular values independently holds the reported Euler
    or quaternion alternative. No conversion or normalization is performed.
    """

    position: Directional
    position_error: NavError
    velocity: Directional
    velocity_error: NavError
    acceleration: Directional
    acceleration_error: NavError
    orientation: Euler | Quaternion
    orientation_error: NavError
    orientation_velocity: Euler | Quaternion
    orientation_velocity_error: NavError
    orientation_acceleration: Euler | Quaternion
    orientation_acceleration_error: NavError
    coordinate_system: CoordinateSystem


@dataclass(frozen=True)
class FrameSnapshot:
    """Immutable Python-owned Mono8 pixels and complete native snapshot metadata.

    Times are unchanged signed nanosecond counts, dimensions are in pixels,
    and both fields of view are in radians. IDs, offsets, dithers, band index,
    sensor data and flip are the reported values. The independent tuples of
    :class:`ImageFlag`, :class:`SensorInertialState` and :class:`SensorNavState`
    preserve order and repeats;
    an empty collection is an empty tuple. Unlike legacy :class:`Frame`, the
    flags are not reduced to a bit mask.

    Pixels are immutable ``bytes``: one byte per pixel in tight rows, with
    no padding or image transformations. No native handle or memory is kept.
    Unlike an opaque :class:`ImageCheckoutLease`, this value requires no Close
    and remains usable after Image, Session and provider cleanup.
    """

    system_time_ns: int
    integration_time_ns: int
    width: int
    height: int
    bits_per_pixel: int
    number_of_bands: int
    horizontal_fov_rad: float
    vertical_fov_rad: float
    contributing_sensor: ContributingSensor
    pixel_format: PixelFormat
    frame_id: int
    subframe_id: int
    subframe_total: int
    image_type: SnapshotImageType
    image_flip: ImageFlip
    image_flags: tuple[ImageFlag, ...]
    dither_row: float
    dither_column: float
    row_offset: int
    column_offset: int
    sensor_inertial_states: tuple[SensorInertialState, ...]
    sensor_nav_states: tuple[SensorNavState, ...]
    band_index: int
    pixels: bytes


def _contributing_sensor(raw: _native.IrContributingSensorV1) -> ContributingSensor:
    location = raw.location
    return ContributingSensor(ComponentLocation(
        location.offset_x_m, location.offset_y_m, location.offset_z_m,
        _copy_string_view(location.key, "contributing sensor location key"),
        _copy_string_view(location.system_name, "contributing sensor system name"),
    ), raw.sensor_id)


def _nav_error(raw: _native.IrNavErrorV1) -> NavError:
    return NavError(raw.x, raw.y, raw.z, raw.w)


def _orientation(raw: _native.IrOrientationV1) -> Euler | Quaternion:
    if raw.kind == _native.AMS_MEL_IR_ORIENTATION_EULER:
        return Euler(raw.euler.roll, raw.euler.pitch, raw.euler.yaw)
    if raw.kind == _native.AMS_MEL_IR_ORIENTATION_QUATERNION:
        return _quaternion(raw.quaternion)
    raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY, "native snapshot has an unknown orientation kind")


def _nav_state(raw: _native.IrSensorNavStateV1) -> SensorNavState:
    # Unlike capability advertisements, the snapshot ABI admits only these four codes.
    coordinate = raw.coordinate_system
    if not _native.AMS_MEL_IR_COORDINATE_LLA <= coordinate <= _native.AMS_MEL_IR_COORDINATE_NED_SENSOR:
        raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY, "native snapshot has an unknown coordinate system")
    return SensorNavState(
        _directional(raw.position), _nav_error(raw.position_error),
        _directional(raw.velocity), _nav_error(raw.velocity_error),
        _directional(raw.acceleration), _nav_error(raw.acceleration_error),
        _orientation(raw.orientation), _nav_error(raw.orientation_error),
        _orientation(raw.orientation_velocity), _nav_error(raw.orientation_velocity_error),
        _orientation(raw.orientation_acceleration), _nav_error(raw.orientation_acceleration_error),
        CoordinateSystem(coordinate),
    )


def _image_flag(value: int) -> ImageFlag:
    try:
        return ImageFlag(value)
    except ValueError as error:
        raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY, "native snapshot has an unknown image flag") from error


def _copy_snapshot(raw: _native.IrFrameSnapshotV1) -> FrameSnapshot:
    if (raw.pixel_format != _native.AMS_MEL_IR_PIXEL_MONO
            or raw.bits_per_pixel != 8 or raw.number_of_bands != 1):
        raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY, "native snapshot violates the Mono8 profile")
    if not raw.width or not raw.height:
        raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY, "native snapshot dimensions must be positive")
    if raw.pixels.size != raw.width * raw.height:
        raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY, "native snapshot dimensions do not match pixel count")
    address = _checked_span_address(raw.pixels.data, raw.pixels.size, _ctypes.c_uint8, "frame pixels")
    flips = {
        _native.AMS_MEL_IR_FLIP_NONE: ImageFlip.NONE,
        _native.AMS_MEL_IR_FLIP_VERTICAL: ImageFlip.VERTICAL,
        _native.AMS_MEL_IR_FLIP_HORIZONTAL: ImageFlip.HORIZONTAL,
        _native.AMS_MEL_IR_FLIP_BOTH: ImageFlip.BOTH,
    }
    try:
        image_type, image_flip = SnapshotImageType(raw.image_type), flips[raw.image_flip]
    except (ValueError, KeyError) as error:
        raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY, "native snapshot has an unknown image type or flip") from error
    return FrameSnapshot(
        system_time_ns=raw.system_time_ns, integration_time_ns=raw.integration_time_ns,
        width=raw.width, height=raw.height, bits_per_pixel=raw.bits_per_pixel,
        number_of_bands=raw.number_of_bands, horizontal_fov_rad=raw.horizontal_fov_rad,
        vertical_fov_rad=raw.vertical_fov_rad, contributing_sensor=_contributing_sensor(raw.contributing_sensor),
        pixel_format=PixelFormat.MONO, frame_id=raw.frame_id, subframe_id=raw.subframe_id,
        subframe_total=raw.subframe_total, image_type=image_type, image_flip=image_flip,
        image_flags=_checked_span(raw.image_flags.data, raw.image_flags.size, _ctypes.c_uint32,
                                  _image_flag, "frame flags"),
        dither_row=raw.dither_row, dither_column=raw.dither_column,
        row_offset=raw.row_offset, column_offset=raw.column_offset,
        sensor_inertial_states=_checked_span(raw.sensor_inertial_states.data, raw.sensor_inertial_states.size,
                                             _native.IrSensorInertialStateV1, _inertial_state, "frame inertial states"),
        sensor_nav_states=_checked_span(raw.sensor_nav_states.data, raw.sensor_nav_states.size,
                                        _native.IrSensorNavStateV1, _nav_state, "frame navigation states"),
        band_index=raw.band_index,
        pixels=bytes((_ctypes.c_uint8 * raw.pixels.size).from_address(address)),
    )


class _SnapshotDiagnostic:
    """Prepared before acquisition so conversion failure cannot block Close setup."""

    def __init__(self) -> None:
        self.buffer = _ctypes.create_string_buffer(_DIAGNOSTIC_CAPACITY)
        _ctypes.memset(self.buffer, 0xFF, len(self.buffer))
        self.required = _ctypes.c_size_t()
        self.args = (self.buffer, len(self.buffer), _ctypes.byref(self.required))

    def check(self, status: int) -> None:
        size = self.required.value
        if size == 0:
            raise MelError(ErrorKind.PROTOCOL_INCONSISTENCY, "native diagnostic requires invalid capacity 0", size, status)
        message = None
        if size <= len(self.buffer):
            try:
                message = _decode_complete_buffer(self.buffer.raw[:size], "diagnostic")
            except MelError as error:
                raise MelError(error.kind, error.diagnostic, size, status) from error
        if status != _native.AMS_MEL_OK:
            raise _error_from_status(status, message or None, size)
        if size != 1:
            raise MelError(ErrorKind.PROTOCOL_INCONSISTENCY, "successful native call returned a diagnostic", size, status)

    def ownership_error(self, status: int, message: str) -> MelError:
        error = MelError(ErrorKind.PROTOCOL_INCONSISTENCY, message, self.required.value, status)
        try:
            self.check(status)
        except MelError as diagnostic_error:
            error.__cause__ = diagnostic_error
        return error


def _close_snapshot(owner: _native.IrFrameSnapshotHandle, owner_pointer, diagnostic: _SnapshotDiagnostic) -> None:
    status = _native.ams_mel_ir_frame_snapshot_close(owner_pointer, *diagnostic.args)
    # A valid Close consumes the handle even on release failure. An unexpected
    # retained/replaced handle is not safe to use or retry.
    if owner:
        raise diagnostic.ownership_error(status, "snapshot Close did not consume its handle")
    diagnostic.check(status)


def _receive_snapshot(image: ImageStream, timeout_ms: int) -> FrameSnapshot:
    owner = _native.IrFrameSnapshotHandle()
    owner_pointer = _ctypes.byref(owner)
    view = _ctypes.POINTER(_native.IrFrameSnapshotV1)()
    view_pointer = _ctypes.byref(view)
    receive_diagnostic, view_diagnostic, close_diagnostic = (_SnapshotDiagnostic() for _ in range(3))
    receive_native = _native.ams_mel_ir_stream_receive_snapshot
    status = None
    primary = None
    # Preparation can run Python code; check the live Image at dispatch.
    image._require_open()
    try:
        status = receive_native(image._owner, timeout_ms, owner_pointer, *receive_diagnostic.args)
        if (status == _native.AMS_MEL_OK) != bool(owner):
            # Contradictory ownership: no trustworthy transfer, do not Close.
            raise receive_diagnostic.ownership_error(status, "snapshot receive status and handle disagree")
        receive_diagnostic.check(status)
        view_status = _native.ams_mel_ir_frame_snapshot_view(owner, view_pointer, *view_diagnostic.args)
        view_diagnostic.check(view_status)
        _checked_span_address(view, 1, _native.IrFrameSnapshotV1, "frame snapshot view")
        return _copy_snapshot(view.contents)
    except BaseException as error:
        primary = error
        raise
    finally:
        if status == _native.AMS_MEL_OK and owner:
            try:
                _close_snapshot(owner, owner_pointer, close_diagnostic)
            except BaseException as cleanup:
                if primary is None:
                    raise
                raise primary from cleanup
