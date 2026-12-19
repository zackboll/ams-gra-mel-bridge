"""Private types implementation; import public names from ams_mel."""

from __future__ import annotations

import ctypes as _ctypes
from dataclasses import dataclass, field
from enum import Enum
from enum import IntEnum
from typing import Any

from . import _native
from ._errors import (
    ErrorKind,
    _local_error,
)
from ._validation import (
    _INT64_MAX,
    _UINT32_MAX,
    _utf8_input,
    _validate_double,
    _validate_int64,
    _validate_size_t,
    _validate_uint32,
)


@dataclass(frozen=True)
class AbiVersion:
    """Major and minor version of the loaded C facade, independent of a provider."""

    major: int
    minor: int


@dataclass(frozen=True)
class ConfigSetCommand:
    """Opaque configuration text and exact ID/time; no clock domain is inferred."""

    command_id: int
    system_time_ns: int = 0
    config: str = ""

    def __post_init__(self) -> None:
        _validate_uint32(self.command_id, "command_id")
        _validate_int64(self.system_time_ns, "system_time_ns")
        _utf8_input(self.config, "config")


@dataclass(frozen=True)
class ProviderVersion:
    """Owned provider API/library numbers and complete UTF-8 vendor and description text."""

    api_version: int
    library_version: int
    vendor: str
    description: str


@dataclass(frozen=True)
class UciId:
    """Owned, immutable value for Common MEL ``UCI_ID`` (``UCI_ID.h``).

    ``uuid`` accepts exactly 16 bytes in their supplied order, without integer
    conversion or version/variant checks. ``descriptive_label`` accepts a str
    encodable as strict UTF-8 without NUL, including the empty string. Subclasses
    of bytes and str are accepted by their underlying contents. Other types,
    wrong UUID lengths, embedded NUL and lone surrogates raise MelError with
    INVALID_ARGUMENT. Unlike the pinned C++ std::string, this profile does not
    carry arbitrary label bytes. Labels are never trimmed or normalized.

    Equality and hashing use both fields. As in the pinned declaration, ``<``
    requires both fields to be strictly less (not tuple order or a total order).
    Copying or replacing the value does not share mutable or provider-owned data.
    """

    uuid: bytes
    descriptive_label: str

    def __post_init__(self) -> None:
        uuid, label = self.uuid, self.descriptive_label
        if not issubclass(type(uuid), bytes) or bytes.__len__(uuid) != 16:
            raise _local_error(
                ErrorKind.INVALID_ARGUMENT, "uuid must be exactly 16 bytes"
            )
        if not issubclass(type(label), str):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "descriptive_label must be str")
        text = str.__str__(label)
        _utf8_input(text, "descriptive_label")
        # Store exact primitives so custom equality, hashing and encoding hooks
        # cannot change the meaning of a validated value after construction.
        if type(uuid) is not bytes:
            object.__setattr__(self, "uuid", bytes.__bytes__(uuid))
        if type(label) is not str:
            object.__setattr__(self, "descriptive_label", text)

    def __lt__(self, other: UciId) -> bool:
        if type(other) is not type(self):
            return NotImplemented
        # On the strict UTF-8 domain, code-point order is UTF-8 byte order.
        return self.uuid < other.uuid and self.descriptive_label < other.descriptive_label


@dataclass(frozen=True)
class ComponentLocation:
    """Attachment offsets in metres with the provider-defined location key and system name."""

    offset_x_m: float
    offset_y_m: float
    offset_z_m: float
    key: str
    system_name: str

    def __post_init__(self) -> None:
        _utf8_input(self.key, "key")
        _utf8_input(self.system_name, "system_name")


@dataclass(frozen=True)
class StackedConfig:
    """StackedImage attachment identities only; no acquisition or stack geometry."""

    channel_id: UciId
    platform_id: UciId
    sensor_location: ComponentLocation

    def __post_init__(self) -> None:
        # Reused before submission: frozen records can be deliberately mutated.
        try:
            for name in ("channel_id", "platform_id"):
                value = getattr(self, name)
                if type(value) is not UciId:
                    raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} must be UciId")
                UciId.__post_init__(value)
            location = self.sensor_location
            if type(location) is not ComponentLocation:
                raise _local_error(
                    ErrorKind.INVALID_ARGUMENT, "sensor_location must be ComponentLocation"
                )
            ComponentLocation.__post_init__(location)
            for name in ("offset_x_m", "offset_y_m", "offset_z_m"):
                _validate_double(getattr(location, name), name)
        except AttributeError as error:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "incomplete StackedConfig") from error


def _attachment_text(value: str, name: str) -> str:
    if not isinstance(value, str):
        raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} must be str")
    return str.__str__(value)  # Do not use a subclass's encode/contains hooks.


def _attachment_identity(value: UciId, name: str) -> UciId:
    if type(value) is not UciId:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} must be UciId")
    uuid = value.uuid
    if not isinstance(uuid, bytes):
        raise _local_error(ErrorKind.INVALID_ARGUMENT, "uuid must be exactly 16 bytes")
    return UciId(bytes.__bytes__(uuid), _attachment_text(value.descriptive_label, "descriptive_label"))


@dataclass(frozen=True)
class TrackConfig:
    """IRST Track attachment identities and sensor location; no provider work."""

    channel_id: UciId
    platform_id: UciId
    sensor_location: ComponentLocation

    def __post_init__(self) -> None:
        channel, platform, location = self._validated_values()
        object.__setattr__(self, "channel_id", channel)
        object.__setattr__(self, "platform_id", platform)
        object.__setattr__(self, "sensor_location", location)

    @classmethod
    def new(cls, channel_id: UciId, platform_id: UciId,
            sensor_location: ComponentLocation) -> "TrackConfig":
        """Create a validated, immutable Track attachment configuration."""
        return cls(channel_id, platform_id, sensor_location)

    def _validated_values(self) -> tuple[UciId, UciId, ComponentLocation]:
        # Read each input field once, then validate and encode only the private
        # copies. A forced mutation cannot replace a value after validation.
        try:
            channel = _attachment_identity(self.channel_id, "channel_id")
            platform = _attachment_identity(self.platform_id, "platform_id")
            location = self.sensor_location
            if type(location) is not ComponentLocation:
                raise _local_error(ErrorKind.INVALID_ARGUMENT,
                                   "sensor_location must be ComponentLocation")
            return channel, platform, ComponentLocation(
                _validate_double(location.offset_x_m, "offset_x_m"),
                _validate_double(location.offset_y_m, "offset_y_m"),
                _validate_double(location.offset_z_m, "offset_z_m"),
                _attachment_text(location.key, "key"),
                _attachment_text(location.system_name, "system_name"),
            )
        except AttributeError as error:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "incomplete TrackConfig") from error


@dataclass(frozen=True)
class SchedulingConfig:
    """Scheduling attachment identities and sensor location; no provider work."""

    channel_id: UciId
    platform_id: UciId
    sensor_location: ComponentLocation

    def __post_init__(self) -> None:
        channel, platform, location = SchedulingConfig._validated_values(self)
        object.__setattr__(self, "channel_id", channel)
        object.__setattr__(self, "platform_id", platform)
        object.__setattr__(self, "sensor_location", location)

    @classmethod
    def new(cls, channel_id: UciId, platform_id: UciId,
            sensor_location: ComponentLocation) -> "SchedulingConfig":
        """Create a validated, immutable Scheduling attachment configuration."""
        return cls(channel_id, platform_id, sensor_location)

    def _validated_values(self) -> tuple[UciId, UciId, ComponentLocation]:
        try:
            channel = _attachment_identity(self.channel_id, "channel_id")
            platform = _attachment_identity(self.platform_id, "platform_id")
            location = self.sensor_location
            if type(location) is not ComponentLocation:
                raise _local_error(ErrorKind.INVALID_ARGUMENT,
                                   "sensor_location must be ComponentLocation")
            # Capture every field before float() can run caller code. Encode
            # only the resulting private values, never reread the caller's config.
            x, y, z = location.offset_x_m, location.offset_y_m, location.offset_z_m
            key = _attachment_text(location.key, "key")
            system = _attachment_text(location.system_name, "system_name")
            return channel, platform, ComponentLocation(
                _validate_double(x, "offset_x_m"),
                _validate_double(y, "offset_y_m"),
                _validate_double(z, "offset_z_m"),
                key, system,
            )
        except AttributeError as error:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "incomplete SchedulingConfig") from error


@dataclass(frozen=True)
class ImageControlConfig:
    """Image command/metadata attachment, without acquisition geometry or storage."""

    channel_id: UciId
    platform_id: UciId
    sensor_location: ComponentLocation

    def __post_init__(self) -> None:
        try:
            for name in ("channel_id", "platform_id"):
                value = getattr(self, name)
                if not isinstance(value, UciId):
                    raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} must be UciId")
                UciId.__post_init__(value)
            location = self.sensor_location
            if not isinstance(location, ComponentLocation):
                raise _local_error(
                    ErrorKind.INVALID_ARGUMENT, "sensor_location must be ComponentLocation"
                )
            ComponentLocation.__post_init__(location)
            for name in ("offset_x_m", "offset_y_m", "offset_z_m"):
                _validate_double(getattr(location, name), name)
        except AttributeError as error:
            raise _local_error(
                ErrorKind.INVALID_ARGUMENT, "incomplete ImageControlConfig"
            ) from error


@dataclass(frozen=True)
class ImageConfig:
    """Image attachment identities and positive host-buffer/FIFO capacities for monochrome acquisition."""

    channel_id: UciId
    platform_id: UciId
    sensor_location: ComponentLocation
    buffer_count: int = 3
    buffer_size: int = 1_048_576
    queue_capacity: int = 4

    def __post_init__(self) -> None:
        if not isinstance(self.channel_id, UciId):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "channel_id must be UciId")
        if not isinstance(self.platform_id, UciId):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "platform_id must be UciId")
        if not isinstance(self.sensor_location, ComponentLocation):
            raise _local_error(
                ErrorKind.INVALID_ARGUMENT,
                "sensor_location must be ComponentLocation",
            )
        for value, name in (
            (self.buffer_count, "buffer_count"),
            (self.buffer_size, "buffer_size"),
            (self.queue_capacity, "queue_capacity"),
        ):
            _validate_size_t(value, name)
            if value == 0:
                raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} must be positive")
        if self.buffer_size > _INT64_MAX:
            raise _local_error(
                ErrorKind.INVALID_ARGUMENT, "buffer_size must not exceed INT64_MAX"
            )
        if self.buffer_count - 1 > _INT64_MAX:
            raise _local_error(
                ErrorKind.INVALID_ARGUMENT,
                "buffer_count - 1 must not exceed INT64_MAX",
            )

    @classmethod
    def new(
        cls,
        channel_id: UciId,
        platform_id: UciId,
        sensor_location: ComponentLocation,
        buffer_count: int = 3,
        buffer_size: int = 1_048_576,
        queue_capacity: int = 4,
    ) -> ImageConfig:
        """Construct validated Image attachment identities and host-buffer/FIFO capacities."""

        return cls(
            channel_id,
            platform_id,
            sensor_location,
            buffer_count,
            buffer_size,
            queue_capacity,
        )


@dataclass(frozen=True)
class ControlConfig:
    """C2 attachment identities; constructing the record performs no provider operation."""

    channel_id: UciId
    platform_id: UciId
    sensor_location: ComponentLocation

    def __post_init__(self) -> None:
        if not isinstance(self.channel_id, UciId):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "channel_id must be UciId")
        if not isinstance(self.platform_id, UciId):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "platform_id must be UciId")
        if not isinstance(self.sensor_location, ComponentLocation):
            raise _local_error(
                ErrorKind.INVALID_ARGUMENT,
                "sensor_location must be ComponentLocation",
            )

    @classmethod
    def new(
        cls,
        channel_id: UciId,
        platform_id: UciId,
        sensor_location: ComponentLocation,
    ) -> ControlConfig:
        """Construct validated attachment identities without opening or enabling C2."""

        return cls(channel_id, platform_id, sensor_location)


@dataclass(frozen=True)
class InstrumentationConfig:
    """Complete attachment input; construction performs no provider work."""

    channel_id: UciId
    platform_id: UciId
    sensor_location: ComponentLocation

    def __post_init__(self) -> None:
        _validate_attachment_config(self)

    @classmethod
    def new(
        cls, channel_id: UciId, platform_id: UciId,
        sensor_location: ComponentLocation,
    ) -> InstrumentationConfig:
        """Construct validated Instrumentation attachment identities without invoking a provider."""

        return cls(channel_id, platform_id, sensor_location)


@dataclass(frozen=True)
class HealthConfig:
    """Complete HealthAndStatus attachment input; no provider work at construction."""

    channel_id: UciId
    platform_id: UciId
    sensor_location: ComponentLocation

    def __post_init__(self) -> None:
        _validate_attachment_config(self)

    @classmethod
    def new(
        cls, channel_id: UciId, platform_id: UciId,
        sensor_location: ComponentLocation,
    ) -> HealthConfig:
        """Construct validated Health attachment identities without invoking a provider."""

        return cls(channel_id, platform_id, sensor_location)


def _validate_attachment_config(config: InstrumentationConfig | HealthConfig) -> None:
    ControlConfig.__post_init__(config)
    location = config.sensor_location
    for name in ("offset_x_m", "offset_y_m", "offset_z_m"):
        value = getattr(location, name)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} must be numeric")
        try:
            _ctypes.c_double(value)
        except (OverflowError, TypeError, ValueError) as error:
            raise _local_error(
                ErrorKind.INVALID_ARGUMENT, f"{name} must fit a C double"
            ) from error
    # Reuse validation even for values supplied by subclasses.
    UciId.__post_init__(config.channel_id)
    UciId.__post_init__(config.platform_id)
    _utf8_input(location.key, "key")
    _utf8_input(location.system_name, "system_name")


class InstrumentationPriority(IntEnum):
    """Published NORMAL and DEBUG recording priorities accepted by Instrumentation commands."""

    NORMAL = _native.AMS_MEL_IR_PRIORITY_NORMAL
    DEBUG = _native.AMS_MEL_IR_PRIORITY_DEBUG


def _instrumentation_priority(value: int) -> InstrumentationPriority:
    _validate_uint32(value, "priority")
    try:
        return InstrumentationPriority(value)
    except ValueError as error:
        raise _local_error(
            ErrorKind.INVALID_ARGUMENT, "priority must be NORMAL (0) or DEBUG (1)"
        ) from error


@dataclass(frozen=True)
class InstrumentationLevelCommand:
    """Recording-level command with an exact uint32 command ID and a published priority."""

    command_id: int
    priority: InstrumentationPriority

    def __post_init__(self) -> None:
        _validate_uint32(self.command_id, "command_id")
        object.__setattr__(self, "priority", _instrumentation_priority(self.priority))


@dataclass(frozen=True)
class InstrumentationReport:
    """Owned report; size and signed nanosecond timestamp are not interpreted."""

    command_id: int
    size: int
    timestamp_ns: int
    priority: InstrumentationPriority

    def __post_init__(self) -> None:
        _validate_uint32(self.command_id, "command_id")
        _validate_uint32(self.size, "size")
        if (isinstance(self.timestamp_ns, bool)
                or not isinstance(self.timestamp_ns, int)
                or not -(_INT64_MAX + 1) <= self.timestamp_ns <= _INT64_MAX):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "timestamp_ns must be int64")
        object.__setattr__(self, "priority", _instrumentation_priority(self.priority))


@dataclass(frozen=True)
class InstrumentationMetadataCounters:
    """Saturating callback activity counters, not successful receive counts."""

    events_received: int
    events_dropped_queue_full: int
    malformed_or_unsupported: int


@dataclass(frozen=True)
class InstrumentationCompleted:
    """Terminal Instrumentation result containing the owned provider report."""

    report: InstrumentationReport

    def __post_init__(self) -> None:
        if not isinstance(self.report, InstrumentationReport):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "report must be InstrumentationReport")


@dataclass(frozen=True)
class InstrumentationRejected:
    """Terminal Instrumentation MEL rejection with a published code and complete description."""

    code: MelErrorCode
    description: str

    def __post_init__(self) -> None:
        _validate_uint32(self.code, "code")
        if self.code > 8:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "Instrumentation error code must be 0..8")
        object.__setattr__(self, "code", MelErrorCode(self.code))
        _utf8_input(self.description, "description")


class MFAState(IntEnum):
    """Common MEL MFA state identifiers, not a provider transition model."""

    NOT_SET = _native.AMS_MEL_IR_MFA_STATE_NOT_SET
    UNKNOWN = _native.AMS_MEL_IR_MFA_STATE_UNKNOWN
    NOT_INSTALLED = _native.AMS_MEL_IR_MFA_STATE_NOT_INSTALLED
    OFF = _native.AMS_MEL_IR_MFA_STATE_OFF
    PRE_INITIALIZATION = _native.AMS_MEL_IR_MFA_STATE_PRE_INITIALIZATION
    INITIALIZATION = _native.AMS_MEL_IR_MFA_STATE_INITIALIZATION
    STANDBY = _native.AMS_MEL_IR_MFA_STATE_STANDBY
    OPERATE = _native.AMS_MEL_IR_MFA_STATE_OPERATE
    OPERATE_RX_ONLY = _native.AMS_MEL_IR_MFA_STATE_OPERATE_RX_ONLY
    OPERATE_TX_ONLY = _native.AMS_MEL_IR_MFA_STATE_OPERATE_TX_ONLY
    MAINTENANCE = _native.AMS_MEL_IR_MFA_STATE_MAINTENANCE
    CALIBRATION = _native.AMS_MEL_IR_MFA_STATE_CALIBRATION
    INITIATED_BIT = _native.AMS_MEL_IR_MFA_STATE_INITIATED_BIT
    SHUTDOWN = _native.AMS_MEL_IR_MFA_STATE_SHUTDOWN
    DEGRADED = _native.AMS_MEL_IR_MFA_STATE_DEGRADED


class MfaMode(IntEnum):
    """Published mode identifiers used by ModeCommand and ModeSuccess; no scheduling owner is implied."""

    UNUSED = _native.AMS_MEL_IR_MFA_MODE_UNUSED
    TASK_SCHED = _native.AMS_MEL_IR_MFA_MODE_TASK_SCHED
    SCAN_VOLUME_SCHED = _native.AMS_MEL_IR_MFA_MODE_SCAN_VOLUME_SCHED
    SCAN_BAR_SCHED = _native.AMS_MEL_IR_MFA_MODE_SCAN_BAR_SCHED


class CoordinateFrameReference(IntEnum):
    """Inertial or aircraft reference for the corresponding scan or stare centre angle."""

    INERTIAL = _native.AMS_MEL_IR_COORD_FRAME_INERTIAL
    AIRCRAFT = _native.AMS_MEL_IR_COORD_FRAME_AIRCRAFT


class DegradationMethod(IntEnum):
    """Published capacity, volume, range or revisit choice carried in scan parameters."""

    CAPACITY = _native.AMS_MEL_IR_DEGRADATION_CAPACITY
    VOLUME = _native.AMS_MEL_IR_DEGRADATION_VOLUME
    RANGE = _native.AMS_MEL_IR_DEGRADATION_RANGE
    REVISIT = _native.AMS_MEL_IR_DEGRADATION_REVISIT


def _validate_mode_enum(value: IntEnum, enum: type[IntEnum], name: str) -> None:
    if type(value) is not enum or value.value not in enum._value2member_map_:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} must be a published {enum.__name__}")


@dataclass(frozen=True)
class ScanType:
    """Exact uint32 scan controls, not Boolean flags."""

    continuous_scan: int = 0
    returning: int = 0
    agile_scan: int = 0

    def __post_init__(self) -> None:
        _validate_uint32(self.continuous_scan, "continuous_scan")
        _validate_uint32(self.returning, "returning")
        _validate_uint32(self.agile_scan, "agile_scan")


@dataclass(frozen=True)
class ScanParameters:
    """Complete ScanParam values; units are explicit, physical feasibility is not checked."""

    elevation_defined_with_range_and_altitude: bool = False
    center_az_rad: float = 0.0
    center_el_rad: float = 0.0
    center_frame_ref_el: CoordinateFrameReference = CoordinateFrameReference.INERTIAL
    center_frame_ref_az: CoordinateFrameReference = CoordinateFrameReference.AIRCRAFT
    scan_width_rad: float = 0.0
    scan_height_rad: float = 0.0
    scan_type: ScanType = field(default_factory=ScanType)
    scan_id: int = 0
    scan_rate_rad_per_second: float = 0.0
    preferred_revisit_interval_seconds: float = 0.0
    required_revisit_interval_seconds: float = 0.0
    max_range_of_interest_m: int = 0
    min_range_of_interest_m: int = 0
    elevation_scan_center_altitude_m: int = 0
    elevation_scan_center_range_m: int = 0
    degradation_method: DegradationMethod = DegradationMethod.CAPACITY

    def __post_init__(self) -> None:
        if type(self.elevation_defined_with_range_and_altitude) is not bool:
            raise _local_error(ErrorKind.INVALID_ARGUMENT,
                               "elevation_defined_with_range_and_altitude must be bool")
        _validate_mode_enum(self.center_frame_ref_el, CoordinateFrameReference, "center_frame_ref_el")
        _validate_mode_enum(self.center_frame_ref_az, CoordinateFrameReference, "center_frame_ref_az")
        _validate_mode_enum(self.degradation_method, DegradationMethod, "degradation_method")
        if not isinstance(self.scan_type, ScanType):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "scan_type must be ScanType")
        ScanType.__post_init__(self.scan_type)
        for name in ("scan_id", "max_range_of_interest_m", "min_range_of_interest_m",
                     "elevation_scan_center_altitude_m", "elevation_scan_center_range_m"):
            _validate_uint32(getattr(self, name), name)
        for name in ("center_az_rad", "center_el_rad", "scan_width_rad", "scan_height_rad",
                     "scan_rate_rad_per_second", "preferred_revisit_interval_seconds",
                     "required_revisit_interval_seconds"):
            _validate_double(getattr(self, name), name)


@dataclass(frozen=True)
class ModeCommand:
    """Published MFA state/mode and complete scan payload, without compatibility inference."""

    command_id: int
    state: MFAState
    mode: MfaMode
    scan_parameters: ScanParameters = field(default_factory=ScanParameters)

    def __post_init__(self) -> None:
        _validate_uint32(self.command_id, "command_id")
        _validate_mode_enum(self.state, MFAState, "state")
        _validate_mode_enum(self.mode, MfaMode, "mode")
        if not isinstance(self.scan_parameters, ScanParameters):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "scan_parameters must be ScanParameters")
        ScanParameters.__post_init__(self.scan_parameters)


class CommandReturn(IntEnum):
    """Provider Return values; FAIL is a completed result, distinct from a bridge exception."""

    SUCCESS = _native.AMS_MEL_IR_RETURN_SUCCESS
    BAD_POINTER = _native.AMS_MEL_IR_RETURN_BAD_POINTER
    FAIL = _native.AMS_MEL_IR_RETURN_FAIL
    NOT_SUPPORTED = _native.AMS_MEL_IR_RETURN_NOT_SUPPORTED
    NOT_IMPLEMENTED = _native.AMS_MEL_IR_RETURN_NOT_IMPLEMENTED


class MelErrorCode(IntEnum):
    """MEL rejection codes, preserving unknown uint32 values as UNKNOWN_0xXXXXXXXX members."""

    NONE = _native.AMS_MEL_ERROR_NONE
    INVALID_ID = _native.AMS_MEL_ERROR_INVALID_ID
    INVALID_STATE = _native.AMS_MEL_ERROR_INVALID_STATE
    INVALID_PARAMETERS = _native.AMS_MEL_ERROR_INVALID_PARAMETERS
    INSUFFICIENT_PERMISSIONS = _native.AMS_MEL_ERROR_INSUFFICIENT_PERMISSIONS
    INSUFFICIENT_RESOURCES = _native.AMS_MEL_ERROR_INSUFFICIENT_RESOURCES
    INSUFFICIENT_LOCAL_RESOURCES = _native.AMS_MEL_ERROR_INSUFFICIENT_LOCAL_RESOURCES
    INSUFFICIENT_REMOTE_RESOURCES = _native.AMS_MEL_ERROR_INSUFFICIENT_REMOTE_RESOURCES
    UNSUPPORTED = _native.AMS_MEL_ERROR_UNSUPPORTED

    @classmethod
    def _missing_(cls, value: object) -> MelErrorCode | None:
        if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= _UINT32_MAX:
            unknown = int.__new__(cls, value)
            unknown._name_ = f"UNKNOWN_0x{value:08X}"
            unknown._value_ = value
            return unknown
        return None


@dataclass(frozen=True)
class ModeSuccess:
    """Terminal Mode response containing the provider-returned mode, not proof of a physical transition."""

    mode: MfaMode


@dataclass(frozen=True)
class ModeRejected:
    """Terminal Mode MEL rejection with its exact code and complete UTF-8 description."""

    code: MelErrorCode
    description: str


@dataclass(frozen=True)
class ReturnCompleted:
    """Terminal Return result, including normal non-success values such as CommandReturn.FAIL."""

    value: CommandReturn


@dataclass(frozen=True)
class ReturnRejected:
    """Terminal MEL rejection from a Return request, separate from its completed Return values."""

    code: MelErrorCode
    description: str


@dataclass(frozen=True)
class CommsTestRequest:
    """Inherited CommsTest input; all three uint32 IDs are sent exactly."""

    command_id: int
    channel_id: int
    request_id: int

    def __post_init__(self) -> None:
        _validate_uint32(self.command_id, "command_id")
        _validate_uint32(self.channel_id, "channel_id")
        _validate_uint32(self.request_id, "request_id")


@dataclass(frozen=True)
class CommsTestReport:
    """CommsTest reply; the upstream reply carries no channel ID."""

    command_id: int
    request_id: int


@dataclass(frozen=True)
class CommsCompleted:
    """Terminal CommsTest result carrying the returned command and request IDs."""

    report: CommsTestReport


@dataclass(frozen=True)
class CommsRejected:
    """Terminal CommsTest MEL rejection with its exact code and complete description."""

    code: MelErrorCode
    description: str


class _Uint32PreservingEnum(IntEnum):
    """Private base: unknown uint32 values become ``UNKNOWN_0x...`` members.

    This mirrors :meth:`MelErrorCode._missing_`, so a future native value is
    preserved (value and a descriptive name) rather than discarded or raised.
    """

    @classmethod
    def _missing_(cls, value: object) -> Any:
        if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= _UINT32_MAX:
            unknown = int.__new__(cls, value)
            unknown._name_ = f"UNKNOWN_0x{value:08X}"
            unknown._value_ = value
            return unknown
        return None


class PixelFormat(_Uint32PreservingEnum):
    """Advertised pixel-format vocabulary; unknown uint32 values are preserved, while receive supports Mono8."""

    MONO = _native.AMS_MEL_IR_PIXEL_MONO
    RGB = _native.AMS_MEL_IR_PIXEL_RGB
    BAYER = _native.AMS_MEL_IR_PIXEL_BAYER


class SensorType(_Uint32PreservingEnum):
    """Advertised sensor classifications, preserving unknown uint32 values."""

    UNSPECIFIED = _native.AMS_MEL_IR_SENSOR_UNSPECIFIED
    GIMBAL_HORIZONTAL = _native.AMS_MEL_IR_SENSOR_GIMBAL_HORIZONTAL
    GIMBAL_VERTICAL = _native.AMS_MEL_IR_SENSOR_GIMBAL_VERTICAL
    GIMBAL_ROTATION = _native.AMS_MEL_IR_SENSOR_GIMBAL_ROTATION
    STEP_STARE = _native.AMS_MEL_IR_SENSOR_STEP_STARE


class ChannelType(_Uint32PreservingEnum):
    """Advertised channel vocabulary, preserving unknown uint32 values without implying Python owner support."""

    IRST_TRACK = _native.AMS_MEL_IR_CHANNEL_IRST_TRACK
    IRST_IMAGE = _native.AMS_MEL_IR_CHANNEL_IRST_IMAGE
    COMMAND_AND_CONTROL = _native.AMS_MEL_IR_CHANNEL_COMMAND_AND_CONTROL
    SCHEDULING = _native.AMS_MEL_IR_CHANNEL_SCHEDULING
    HEALTH_AND_STATUS = _native.AMS_MEL_IR_CHANNEL_HEALTH_AND_STATUS
    INSTRUMENTATION = _native.AMS_MEL_IR_CHANNEL_INSTRUMENTATION
    STACKED_IMAGE = _native.AMS_MEL_IR_CHANNEL_STACKED_IMAGE
    RESERVED_1 = _native.AMS_MEL_IR_CHANNEL_RESERVED_1
    RESERVED_2 = _native.AMS_MEL_IR_CHANNEL_RESERVED_2


class MetadataCapability(_Uint32PreservingEnum):
    """Advertised metadata vocabulary; unknown uint32 values survive even for families without Python receivers."""

    BAD_PIXEL_LIST = _native.AMS_MEL_IR_METADATA_BAD_PIXEL_LIST
    OPTICAL_DISTORTION_MAP = _native.AMS_MEL_IR_METADATA_OPTICAL_DISTORTION_MAP
    LF_STATUS = _native.AMS_MEL_IR_METADATA_LF_STATUS
    LINE_OF_SIGHT_REPORT = _native.AMS_MEL_IR_METADATA_LINE_OF_SIGHT_REPORT
    LINE_OF_SIGHT_QUATERNION = _native.AMS_MEL_IR_METADATA_LINE_OF_SIGHT_QUATERNION
    LINE_OF_SIGHT_EULER = _native.AMS_MEL_IR_METADATA_LINE_OF_SIGHT_EULER
    MFA_STATUS = _native.AMS_MEL_IR_METADATA_MFA_STATUS
    MFA_STATUS_DETAILED = _native.AMS_MEL_IR_METADATA_MFA_STATUS_DETAILED
    BIT_CONFIGURATION = _native.AMS_MEL_IR_METADATA_BIT_CONFIGURATION
    COMMAND_STATUS = _native.AMS_MEL_IR_METADATA_COMMAND_STATUS
    BIT_STATUS = _native.AMS_MEL_IR_METADATA_BIT_STATUS
    CANDIDATE_OBJECT_MESSAGE = _native.AMS_MEL_IR_METADATA_CANDIDATE_OBJECT_MESSAGE
    TASK_EXECUTING_REP = _native.AMS_MEL_IR_METADATA_TASK_EXECUTING_REP
    SUBSYSTEM_STATUS_RESP = _native.AMS_MEL_IR_METADATA_SUBSYSTEM_STATUS_RESP
    EXECUTE_TASK_ACK = _native.AMS_MEL_IR_METADATA_EXECUTE_TASK_ACK
    SCHED_CREATED_REP = _native.AMS_MEL_IR_METADATA_SCHED_CREATED_REP
    IRST_TRACK_REPORT = _native.AMS_MEL_IR_METADATA_IRST_TRACK_REPORT
    CHANNEL_COMMS_TEST_REP = _native.AMS_MEL_IR_METADATA_CHANNEL_COMMS_TEST_REP
    CAMERA_COMMAND_RESP = _native.AMS_MEL_IR_METADATA_CAMERA_COMMAND_RESP
    CAMERA_PROTECT_CMD_RESP = _native.AMS_MEL_IR_METADATA_CAMERA_PROTECT_CMD_RESP
    INSTRUMENTATION_REPORT = _native.AMS_MEL_IR_METADATA_INSTRUMENTATION_REPORT
    NAVIGATION_REPORT_RESP = _native.AMS_MEL_IR_METADATA_NAVIGATION_REPORT_RESP
    REQUEST_SYSTEM_TRACK_DATA = _native.AMS_MEL_IR_METADATA_REQUEST_SYSTEM_TRACK_DATA
    UPDATE_TRACK_LIST_RESPONSE = _native.AMS_MEL_IR_METADATA_UPDATE_TRACK_LIST_RESPONSE
    LOS_3D_KINEMATICS_TYPE = _native.AMS_MEL_IR_METADATA_LOS_3D_KINEMATICS_TYPE
    CANDIDATE_OBJECT_PREPROC_MESSAGE = (
        _native.AMS_MEL_IR_METADATA_CANDIDATE_OBJECT_PREPROC_MESSAGE
    )
    TASK_EVENTS = _native.AMS_MEL_IR_METADATA_TASK_EVENTS
    SCAN_PERFORMANCE_REPORT = _native.AMS_MEL_IR_METADATA_SCAN_PERFORMANCE_REPORT
    RESERVED_3 = _native.AMS_MEL_IR_METADATA_RESERVED_3
    RESERVED_5 = _native.AMS_MEL_IR_METADATA_RESERVED_5
    RESERVED_9 = _native.AMS_MEL_IR_METADATA_RESERVED_9
    RESERVED_10 = _native.AMS_MEL_IR_METADATA_RESERVED_10


class BandType(_Uint32PreservingEnum):
    """Published spectral-band identifiers; capability snapshots also preserve unknown uint32 values."""

    INVALID = _native.AMS_MEL_IR_BAND_INVALID
    MULTIBAND = _native.AMS_MEL_IR_BAND_MULTIBAND
    IR_FAR = _native.AMS_MEL_IR_BAND_IR_FAR
    IR_NEAR = _native.AMS_MEL_IR_BAND_IR_NEAR
    IR_LONGWAVE = _native.AMS_MEL_IR_BAND_IR_LONGWAVE
    IR_MIDWAVE = _native.AMS_MEL_IR_BAND_IR_MIDWAVE
    IR_SHORTWAVE = _native.AMS_MEL_IR_BAND_IR_SHORTWAVE
    VISIBLE_WHITE = _native.AMS_MEL_IR_BAND_VISIBLE_WHITE
    VISIBLE_RED = _native.AMS_MEL_IR_BAND_VISIBLE_RED
    VISIBLE_GREEN = _native.AMS_MEL_IR_BAND_VISIBLE_GREEN
    VISIBLE_BLUE = _native.AMS_MEL_IR_BAND_VISIBLE_BLUE
    UVA = _native.AMS_MEL_IR_BAND_UVA
    UVB = _native.AMS_MEL_IR_BAND_UVB
    UVC = _native.AMS_MEL_IR_BAND_UVC
    UV_VACUUM = _native.AMS_MEL_IR_BAND_UV_VACUUM


class CoordinateSystem(_Uint32PreservingEnum):
    """Advertised navigation coordinate systems, preserving unknown uint32 values."""

    LLA = _native.AMS_MEL_IR_COORDINATE_LLA
    ECEF = _native.AMS_MEL_IR_COORDINATE_ECEF
    NED_PLATFORM = _native.AMS_MEL_IR_COORDINATE_NED_PLATFORM
    NED_SENSOR = _native.AMS_MEL_IR_COORDINATE_NED_SENSOR


@dataclass(frozen=True)
class BandInfo:
    """Owned spectral-band classification and reported minimum/maximum wavelengths in metres."""

    kind: BandType
    min_wavelength_m: float
    max_wavelength_m: float


@dataclass(frozen=True)
class ImageBand:
    """Owned band index and ordered spectral descriptions from a capability snapshot."""

    band_index: int
    bands: tuple[BandInfo, ...]


@dataclass(frozen=True)
class ChannelCapability:
    """Complete Python-owned copy of the native ChannelCapability record.

    Every string, UUID, span, and nested band span is copied before the native
    snapshot closes; nothing in this graph refers to native memory, so it stays
    valid after the View, typed owner, Session, and provider library are gone.
    """

    channel_id: UciId
    height: int
    width: int
    bit_depth: int
    row_pitch: int
    buffer_size: int
    image_size: int
    number_of_bands: int
    pixel_format: PixelFormat
    sensor_types: tuple[SensorType, ...]
    platform_id: UciId
    sensor_location: ComponentLocation
    channel_types: tuple[ChannelType, ...]
    task_schedule_depth: int
    odc_available: bool
    nuc_available: bool
    metadata_capabilities: tuple[MetadataCapability, ...]
    image_bands: tuple[ImageBand, ...]
    nav_frames: tuple[CoordinateSystem, ...]


class ImageType(Enum):
    """Staring or scanning image classification carried by an owned Frame."""

    STARING = "staring"
    SCANNING = "scanning"


class ImageFlip(Enum):
    """Provider-reported image flip; the binding does not apply this orientation to pixel bytes."""

    NONE = "none"
    VERTICAL = "vertical"
    HORIZONTAL = "horizontal"
    BOTH = "both"


@dataclass(frozen=True)
class Frame:
    """Owned Mono8 frame with tightly packed pixel bytes and copied image metadata.

    Timestamps and metadata retain the provider values; receiving a frame does
    not apply flips, offsets, optical correction or a clock-domain conversion.
    """

    system_time_ns: int
    integration_time_ns: int
    width: int
    height: int
    bits_per_pixel: int
    number_of_bands: int
    horizontal_fov_rad: float
    vertical_fov_rad: float
    frame_id: int
    subframe_id: int
    subframe_total: int
    image_type: ImageType
    image_flip: ImageFlip
    image_flags: int
    dither_row: float
    dither_column: float
    row_offset: int
    column_offset: int
    band_index: int
    pixels: bytes


@dataclass(frozen=True)
class StreamCounters:
    """Cumulative frame-callback counts, including incoming overflow drops and malformed/unsupported frames."""

    frames_received: int
    frames_dropped_queue_full: int
    malformed_or_unsupported: int
