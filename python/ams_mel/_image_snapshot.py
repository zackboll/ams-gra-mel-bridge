"""Copy Image views while their private native snapshots are alive."""

from __future__ import annotations

import ctypes as _ctypes
from dataclasses import dataclass
from enum import IntEnum
from functools import partial
from typing import Any, Callable, TypeVar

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


class PixelStorageProfile(IntEnum):
    """Tight, single-band monochrome storage: unsigned U8/U16 or IEEE 754 binary32.

    These are bridge storage profiles, not MEL pixel formats.
    """

    TIGHT_U8 = _native.AMS_MEL_IR_TIGHT_U8
    TIGHT_U16 = _native.AMS_MEL_IR_TIGHT_U16
    TIGHT_F32 = _native.AMS_MEL_IR_TIGHT_F32


class PixelByteOrder(IntEnum):
    """Required byte order within a scalar: low byte first (LITTLE) or high byte first (BIG).

    NOT_APPLICABLE describes the one-byte legacy Mono8 representation only.
    These values are not inferred from the host or verified against pixel bytes.
    """

    NOT_APPLICABLE = 0
    LITTLE = _native.AMS_MEL_IR_ORDER_LITTLE
    BIG = _native.AMS_MEL_IR_ORDER_BIG


class PixelBitAlignment(IntEnum):
    """Position of significant bits within the stored scalar.

    LSB anchors them at the low end; MSB at the high end. FULL means all
    stored bits are significant. This is independent of byte order.
    """

    FULL = _native.AMS_MEL_IR_ALIGN_FULL
    LSB = _native.AMS_MEL_IR_ALIGN_LSB
    MSB = _native.AMS_MEL_IR_ALIGN_MSB


@dataclass(frozen=True)
class ImageAcquisitionAgreement:
    """Required storage profile, significant bit depth, byte order and bit alignment.

    Explicit acquisition requires :class:`PixelStorageProfile` TIGHT_U16 or
    TIGHT_F32 with LITTLE or BIG :class:`PixelByteOrder`. For TIGHT_U16, depths
    10, 12 and 14 require LSB or MSB :class:`PixelBitAlignment`, and depth 16
    requires FULL. TIGHT_F32 requires depth 32 and FULL alignment: all 32 bits
    store the IEEE 754 binary32 encoding, not 32 bits of significand precision.
    TIGHT_U8 with depth 8, NOT_APPLICABLE and FULL describes an admitted legacy
    stream, not an explicit open request.
    Other combinations raise ``MelError`` (``INVALID_ARGUMENT``).

    The agreement describes the required representation; it is not proof
    that the provider emits that encoding. No packed formats or arbitrary strides.
    """

    profile: PixelStorageProfile
    bit_depth: int
    byte_order: PixelByteOrder
    alignment: PixelBitAlignment

    def __post_init__(self) -> None:
        if (type(self.profile) is not PixelStorageProfile or type(self.bit_depth) is not int
                or type(self.byte_order) is not PixelByteOrder or type(self.alignment) is not PixelBitAlignment):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "invalid image acquisition agreement field types")
        if self.profile is PixelStorageProfile.TIGHT_U8:
            valid = (self.bit_depth == 8 and self.byte_order is PixelByteOrder.NOT_APPLICABLE
                     and self.alignment is PixelBitAlignment.FULL)
        elif self.profile is PixelStorageProfile.TIGHT_U16:
            valid = self.byte_order in (PixelByteOrder.LITTLE, PixelByteOrder.BIG) and (
                (self.bit_depth in (10, 12, 14) and self.alignment in (PixelBitAlignment.LSB, PixelBitAlignment.MSB))
                or (self.bit_depth == 16 and self.alignment is PixelBitAlignment.FULL))
        elif self.profile is PixelStorageProfile.TIGHT_F32:
            valid = (self.bit_depth == 32 and self.byte_order in (PixelByteOrder.LITTLE, PixelByteOrder.BIG)
                     and self.alignment is PixelBitAlignment.FULL)
        else:
            valid = False
        if not valid:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "unsupported image acquisition agreement")

    @property
    def storage_bits(self) -> int:
        """Bits of storage per scalar, independent of significant bit depth."""
        return {
            PixelStorageProfile.TIGHT_U8: 8,
            PixelStorageProfile.TIGHT_U16: 16,
            PixelStorageProfile.TIGHT_F32: 32,
        }[self.profile]


@dataclass(frozen=True)
class ImageRepresentation:
    """Native-admitted agreement and tight row pitch in bytes for the actual frame width."""

    admitted: ImageAcquisitionAgreement
    row_pitch_bytes: int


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


@dataclass(frozen=True)
class RepresentationFrameSnapshot:
    """Immutable Python-owned frame bytes, complete metadata and admitted representation.

    Metadata has the same fields and units as :class:`FrameSnapshot`, except
    ``bits_per_pixel`` is the scalar storage width (16 for Mono10/12/14/16,
    32 for IEEE 754 binary32, 8 for legacy Mono8). Depth, order, alignment and
    tight row pitch for the actual frame width are reported by
    :class:`ImageRepresentation`. Pixels are exact, copied ``bytes`` with no
    decoding, shifts, scaling or byte swapping; signed zeros, infinities and
    NaN payloads are preserved byte for byte. The agreement describes storage,
    not verified provider encoding.

    Unlike :class:`ImageCheckoutLease`, this value has no Close obligation or
    native memory and remains usable after Image, Session and provider cleanup.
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
    representation: ImageRepresentation


_Snapshot = TypeVar("_Snapshot", FrameSnapshot, RepresentationFrameSnapshot)
_MONO8 = ImageAcquisitionAgreement(PixelStorageProfile.TIGHT_U8, 8, PixelByteOrder.NOT_APPLICABLE, PixelBitAlignment.FULL)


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
    return _copy_snapshot_fields(raw, FrameSnapshot, 8)


def _copy_representation_snapshot(
    raw: _native.IrFrameSnapshotV1,
    representation: _native.IrRepresentationV1,
    expected: ImageAcquisitionAgreement,
) -> RepresentationFrameSnapshot:
    admitted = representation.admitted
    # Comparison to the validated agreement checks every ABI code before using
    # the representation. Do not infer it from the generic MONO format or bpp.
    if (admitted.profile, admitted.bit_depth, admitted.byte_order, admitted.alignment) != (
            expected.profile, expected.bit_depth, expected.byte_order, expected.alignment):
        raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY, "native snapshot representation disagrees with acquisition")
    pitch = representation.row_pitch_bytes
    if pitch != raw.width * (expected.storage_bits // 8):
        raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY, "native snapshot has an invalid tight row pitch")
    return _copy_snapshot_fields(
        raw, partial(RepresentationFrameSnapshot, representation=ImageRepresentation(expected, pitch)),
        expected.storage_bits,
    )


def _copy_snapshot_fields(
    raw: _native.IrFrameSnapshotV1, construct: Callable[..., _Snapshot], storage_bits: int,
) -> _Snapshot:
    if (raw.pixel_format != _native.AMS_MEL_IR_PIXEL_MONO
            or raw.bits_per_pixel != storage_bits or raw.number_of_bands != 1):
        profile = {8: "Mono8", 16: "TIGHT_U16", 32: "TIGHT_F32"}[storage_bits]
        raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY, f"native snapshot violates the {profile} profile")
    if not raw.width or not raw.height:
        raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY, "native snapshot dimensions must be positive")
    if raw.pixels.size != raw.width * raw.height * (storage_bits // 8):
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
    return construct(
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


def _receive_snapshot(image: Any, timeout_ms: int) -> FrameSnapshot:
    return _receive_owned_snapshot(image, timeout_ms, _native.ams_mel_ir_stream_receive_snapshot, (), _copy_snapshot)


def _receive_representation_snapshot(image: Any, timeout_ms: int) -> RepresentationFrameSnapshot:
    representation = _native.IrRepresentationV1()
    expected = image._acquisition_agreement or _MONO8
    return _receive_owned_snapshot(
        image, timeout_ms, _native.ams_mel_ir_stream_receive_snapshot_v2, (_ctypes.byref(representation),),
        lambda view: _copy_representation_snapshot(view, representation, expected),
    )


def _receive_owned_snapshot(
    image: Any, timeout_ms: int, receive_native: Callable[..., int], receive_extra: tuple,
    copy: Callable[[_native.IrFrameSnapshotV1], _Snapshot],
) -> _Snapshot:
    owner = _native.IrFrameSnapshotHandle()
    owner_pointer = _ctypes.byref(owner)
    view = _ctypes.POINTER(_native.IrFrameSnapshotV1)()
    view_pointer = _ctypes.byref(view)
    receive_diagnostic, view_diagnostic, close_diagnostic = (_SnapshotDiagnostic() for _ in range(3))
    status = None
    primary = None
    # Preparation can run Python code; check the live Image at dispatch.
    image._require_open()
    try:
        status = receive_native(image._owner, timeout_ms, owner_pointer, *receive_extra, *receive_diagnostic.args)
        if (status == _native.AMS_MEL_OK) != bool(owner):
            # Contradictory ownership: no trustworthy transfer, do not Close.
            raise receive_diagnostic.ownership_error(status, "snapshot receive status and handle disagree")
        receive_diagnostic.check(status)
        view_status = _native.ams_mel_ir_frame_snapshot_view(owner, view_pointer, *view_diagnostic.args)
        view_diagnostic.check(view_status)
        _checked_span_address(view, 1, _native.IrFrameSnapshotV1, "frame snapshot view")
        return copy(view.contents)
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
