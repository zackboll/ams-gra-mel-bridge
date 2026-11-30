"""Owned values for the conditionally required TrackDataUpdate send."""

from __future__ import annotations

from dataclasses import dataclass, fields
from enum import IntEnum

from . import _native
from ._errors import ErrorKind, _local_error
from ._track_types import Directional
from ._types import UciId
from ._validation import _validate_double, _validate_uint32


class TrackStatus(IntEnum):
    """Published operations on the submitted record; no sentinel."""

    CREATE = _native.AMS_MEL_IR_TRACK_STATUS_CREATE
    UPDATE = _native.AMS_MEL_IR_TRACK_STATUS_UPDATE
    PREDICT = _native.AMS_MEL_IR_TRACK_STATUS_PREDICT
    DELETE = _native.AMS_MEL_IR_TRACK_STATUS_DELETE


@dataclass(frozen=True)
class TrackCovariance:
    """The 21 independent published Track covariance terms, not a matrix."""

    xx: float
    xy: float
    xz: float
    x_vx: float
    x_vy: float
    x_vz: float
    yy: float
    yz: float
    y_vx: float
    y_vy: float
    y_vz: float
    zz: float
    z_vx: float
    z_vy: float
    z_vz: float
    vx_vx: float
    vx_vy: float
    vx_vz: float
    vy_vy: float
    vy_vz: float
    vz_vz: float

    def __post_init__(self) -> None:
        captured = _fields(self, TrackCovariance, "covariance")
        validated = {name: _validate_double(value, f"covariance.{name}")
                     for name, value in captured.items()}
        for name, value in validated.items():
            object.__setattr__(self, name, value)


@dataclass(frozen=True)
class TrackDataUpdate:
    """Complete outgoing record; times are double epoch seconds, not nanoseconds.

    Both vectors are ECEF. Construction validates and owns the input values
    without sending anything or performing physical or geometric calculations.
    """

    platform_id: int
    capability_uuid: UciId
    activity_uuid: UciId
    track_id: int
    entity_uuid: UciId
    track_status: TrackStatus
    time_of_validity_seconds: float
    time_of_last_update_seconds: float
    track_position_ecef: Directional
    track_velocity_ecef: Directional
    covariance: TrackCovariance
    maneuver_probability: float
    track_quality: float

    def __post_init__(self) -> None:
        for name, value in _update_fields(self).items():
            object.__setattr__(self, name, value)


def _fields(value, cls, name: str) -> dict:
    if type(value) is not cls:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} must be {cls.__name__}")
    try:
        return {field.name: getattr(value, field.name) for field in fields(cls)}
    except AttributeError as error:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, f"incomplete {name}") from error


def _identity(value: UciId, name: str) -> UciId:
    captured = _fields(value, UciId, name)
    uuid, label = captured["uuid"], captured["descriptive_label"]
    if not issubclass(type(uuid), bytes) or not issubclass(type(label), str):
        raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} requires bytes and a str label")
    # As in TrackConfig, use the base implementations before validation. Neither
    # the UUID length nor UTF-8/NUL checks may run primitive subclass hooks.
    return UciId(bytes.__bytes__(uuid), str.__str__(label))


def _update_fields(update: TrackDataUpdate) -> dict:
    captured = _fields(update, TrackDataUpdate, "update")
    for name in ("platform_id", "track_id"):
        value = captured[name]
        if type(value) is not int:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} must be an exact int")
        _validate_uint32(value, name)

    status = captured["track_status"]
    if not any(status is member for member in TrackStatus):
        raise _local_error(ErrorKind.INVALID_ARGUMENT, "track_status must be a canonical TrackStatus member")
    for name in ("capability_uuid", "activity_uuid", "entity_uuid"):
        captured[name] = _identity(captured[name], name)

    # Capture all nested fields before the first numeric conversion. The
    # returned record contains only private copies and validated primitives.
    vectors = {
        name: _fields(captured[name], Directional, name)
        for name in ("track_position_ecef", "track_velocity_ecef")
    }
    covariance = _fields(captured["covariance"], TrackCovariance, "covariance")
    for name in ("time_of_validity_seconds", "time_of_last_update_seconds",
                 "maneuver_probability", "track_quality"):
        captured[name] = _validate_double(captured[name], name)
    for name, components in vectors.items():
        captured[name] = Directional(**{
            axis: _validate_double(value, f"{name}.{axis}") for axis, value in components.items()
        })
    captured["covariance"] = TrackCovariance(**covariance)
    return captured
