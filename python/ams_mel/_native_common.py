"""Private ctypes declarations shared by IR and RF: native library, status, session and shared values.

Loads AMS_MEL_NATIVE_LIB exactly once. Never imports an IR or RF partition.
"""

from __future__ import annotations

import ctypes
import os
from pathlib import Path


AMS_MEL_OK = 0
AMS_MEL_INVALID_ARGUMENT = 1
AMS_MEL_LIBRARY_LOAD_FAILED = 2
AMS_MEL_SYMBOL_NOT_FOUND = 3
AMS_MEL_FACTORY_FAILED = 4
AMS_MEL_INITIALIZATION_FAILED = 5
AMS_MEL_PROVIDER_EXCEPTION = 6
AMS_MEL_BUFFER_TOO_SMALL = 7
AMS_MEL_INTERNAL_ERROR = 8
AMS_MEL_TIMEOUT = 9
AMS_MEL_STREAM_STOPPED = 10
AMS_MEL_PROVIDER_FAILED = 11
AMS_MEL_COMMAND_REJECTED = 12
AMS_MEL_RESOURCE_EXHAUSTED = 13


class SessionOptionsV1(ctypes.Structure):
    _fields_ = [("max_async_requests", ctypes.c_uint32)]

AMS_MEL_STATE_TRANSITION_NOT_SET, AMS_MEL_STATE_TRANSITION_NOT_TRANSITIONING, AMS_MEL_STATE_TRANSITION_SHUTTING_DOWN, AMS_MEL_STATE_TRANSITION_TRANSITIONING = range(4)
AMS_MEL_COMPONENT_STATE_NOT_SET, AMS_MEL_COMPONENT_STATE_UNKNOWN, AMS_MEL_COMPONENT_STATE_NOT_INSTALLED, AMS_MEL_COMPONENT_STATE_OFF, AMS_MEL_COMPONENT_STATE_INITIALIZING, AMS_MEL_COMPONENT_STATE_OPERATIONAL, AMS_MEL_COMPONENT_STATE_DEGRADED, AMS_MEL_COMPONENT_STATE_DISABLED, AMS_MEL_COMPONENT_STATE_FAULTED = range(9)
AMS_MEL_TEMPERATURE_STATE_NOT_SET, AMS_MEL_TEMPERATURE_STATE_UNDER_TEMP, AMS_MEL_TEMPERATURE_STATE_NORMAL, AMS_MEL_TEMPERATURE_STATE_OVER_TEMP_WARNING, AMS_MEL_TEMPERATURE_STATE_OVER_TEMP_DEGRADED, AMS_MEL_TEMPERATURE_STATE_OVER_TEMP_SHUTDOWN = range(6)

AMS_MEL_SECURITY_EVENT_NONE, AMS_MEL_SECURITY_EVENT_AUTHENTICATION, AMS_MEL_SECURITY_EVENT_INTEGRITY, AMS_MEL_SECURITY_EVENT_FILE_MANAGEMENT, AMS_MEL_SECURITY_EVENT_KEY_MANAGEMENT, AMS_MEL_SECURITY_EVENT_SYSTEM, AMS_MEL_SECURITY_EVENT_SANITIZATION = range(7)
AMS_MEL_SECURITY_OUTCOME_NOT_SET, AMS_MEL_SECURITY_OUTCOME_FAILURE, AMS_MEL_SECURITY_OUTCOME_SUCCESS = range(3)
AMS_MEL_SECURITY_SEVERITY_NOT_SET, AMS_MEL_SECURITY_SEVERITY_CRITICAL, AMS_MEL_SECURITY_SEVERITY_ERROR, AMS_MEL_SECURITY_SEVERITY_INFORMATIONAL, AMS_MEL_SECURITY_SEVERITY_WARNING = range(5)

AMS_MEL_ERROR_NONE = 0
AMS_MEL_ERROR_INVALID_ID = 1
AMS_MEL_ERROR_INVALID_STATE = 2
AMS_MEL_ERROR_INVALID_PARAMETERS = 3
AMS_MEL_ERROR_INSUFFICIENT_PERMISSIONS = 4
AMS_MEL_ERROR_INSUFFICIENT_RESOURCES = 5
AMS_MEL_ERROR_INSUFFICIENT_LOCAL_RESOURCES = 6
AMS_MEL_ERROR_INSUFFICIENT_REMOTE_RESOURCES = 7
AMS_MEL_ERROR_UNSUPPORTED = 8

AMS_MEL_POSITION_SOLUTION_NOT_SET = 0
AMS_MEL_POSITION_SOLUTION_ALIGNING = 1
AMS_MEL_POSITION_SOLUTION_FREE_INERTIAL = 2
AMS_MEL_POSITION_SOLUTION_GPS = 3
AMS_MEL_POSITION_SOLUTION_BLENDED = 4
AMS_MEL_POSITION_SOLUTION_MAX_EXCLUSIVE = 5

AMS_MEL_BIT_CONTROL_NOT_SET, AMS_MEL_BIT_CONTROL_SUBSYSTEM_BIT_COMMAND, AMS_MEL_BIT_CONTROL_SUBSYSTEM_STATE_COMMAND, AMS_MEL_BIT_CONTROL_SUBSYSTEM_INITIATED = range(4)
AMS_MEL_BIT_RESULT_NOT_SET, AMS_MEL_BIT_RESULT_PASS, AMS_MEL_BIT_RESULT_FAIL, AMS_MEL_BIT_RESULT_INTERRUPTED, AMS_MEL_BIT_RESULT_NOT_TESTED = range(5)
AMS_MEL_FAULT_SEVERITY_NOT_SET, AMS_MEL_FAULT_SEVERITY_NOMINAL, AMS_MEL_FAULT_SEVERITY_CAUTION, AMS_MEL_FAULT_SEVERITY_WARNING, AMS_MEL_FAULT_SEVERITY_FAILED = range(5)
AMS_MEL_FAULT_STATE_NOT_SET, AMS_MEL_FAULT_STATE_SET, AMS_MEL_FAULT_STATE_CLEARED, AMS_MEL_FAULT_STATE_UNKNOWN = range(4)

AMS_MEL_ABI_VERSION_MAJOR = 0
AMS_MEL_ABI_VERSION_MINOR = 1


class AbiVersionV1(ctypes.Structure):
    _fields_ = [
        ("major", ctypes.c_uint32),
        ("minor", ctypes.c_uint32),
    ]


class ProviderVersionV1(ctypes.Structure):
    _fields_ = [
        ("api_version", ctypes.c_uint32),
        ("library_version", ctypes.c_uint32),
        ("vendor", ctypes.POINTER(ctypes.c_char)),
        ("vendor_capacity", ctypes.c_size_t),
        ("vendor_required", ctypes.c_size_t),
        ("description", ctypes.POINTER(ctypes.c_char)),
        ("description_capacity", ctypes.c_size_t),
        ("description_required", ctypes.c_size_t),
    ]


class StringViewV1(ctypes.Structure):
    _fields_ = [
        ("data", ctypes.POINTER(ctypes.c_char)),
        ("size", ctypes.c_size_t),
    ]

class U32SpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(ctypes.c_uint32)), ("size", ctypes.c_size_t)]
class U64SpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(ctypes.c_uint64)), ("size", ctypes.c_size_t)]
class StringViewSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(StringViewV1)), ("size", ctypes.c_size_t)]

class UciIdV1(ctypes.Structure):
    _fields_ = [
        ("uuid", ctypes.c_uint8 * 16),
        ("descriptive_label", StringViewV1),
    ]

class UciIdSpanV1(ctypes.Structure): _fields_ = [("data", ctypes.POINTER(UciIdV1)), ("size", ctypes.c_size_t)]

class BitTypeV1(ctypes.Structure): _fields_ = [("bit_id",UciIdV1),("accepted_interface",ctypes.c_uint32),("bit_item_names",StringViewSpanV1),("subsystem_component_ids",UciIdSpanV1),("expected_duration_ns",ctypes.c_int64)]
class BitTypeSpanV1(ctypes.Structure): _fields_ = [("data",ctypes.POINTER(BitTypeV1)),("size",ctypes.c_size_t)]
class BitConfigurationV1(ctypes.Structure): _fields_ = [("bit_types",BitTypeSpanV1)]
class ActiveBitV1(ctypes.Structure): _fields_ = [("bit_id",UciIdV1),("estimated_completion_time_ns",ctypes.c_int64),("estimated_percent_complete",ctypes.c_double)]
class ActiveBitSpanV1(ctypes.Structure): _fields_ = [("data",ctypes.POINTER(ActiveBitV1)),("size",ctypes.c_size_t)]
class CompletedBitItemV1(ctypes.Structure): _fields_ = [("bit_item_name",StringViewV1),("result",ctypes.c_uint32),("fail_reason",StringViewV1)]
class CompletedBitItemSpanV1(ctypes.Structure): _fields_ = [("data",ctypes.POINTER(CompletedBitItemV1)),("size",ctypes.c_size_t)]
class CompletedBitV1(ctypes.Structure): _fields_ = [("bit_id",UciIdV1),("time_tag_ns",ctypes.c_int64),("result",ctypes.c_uint32),("fail_reason",StringViewV1),("bit_items",CompletedBitItemSpanV1)]
class CompletedBitSpanV1(ctypes.Structure): _fields_ = [("data",ctypes.POINTER(CompletedBitV1)),("size",ctypes.c_size_t)]
class FaultDataV1(ctypes.Structure): _fields_ = [("key",StringViewV1),("value",StringViewV1),("format",StringViewV1),("units",StringViewV1)]
class FaultDataSpanV1(ctypes.Structure): _fields_ = [("data",ctypes.POINTER(FaultDataV1)),("size",ctypes.c_size_t)]
class FaultAmbiguityGroupV1(ctypes.Structure): _fields_ = [("diagnostic_test_ids",UciIdSpanV1),("component_ids",UciIdSpanV1)]
class FaultAmbiguityGroupSpanV1(ctypes.Structure): _fields_ = [("data",ctypes.POINTER(FaultAmbiguityGroupV1)),("size",ctypes.c_size_t)]
class FaultV1(ctypes.Structure): _fields_ = [("fault_id",UciIdV1),("severity",ctypes.c_uint32),("state",ctypes.c_uint32),("fault_data",FaultDataSpanV1),("detection_time_ns",ctypes.c_int64),("fault_code",StringViewV1),("fault_description",StringViewV1),("component_ids",UciIdSpanV1),("ambiguity_groups",FaultAmbiguityGroupSpanV1)]
class FaultSpanV1(ctypes.Structure): _fields_ = [("data",ctypes.POINTER(FaultV1)),("size",ctypes.c_size_t)]
class BitStatusV1(ctypes.Structure): _fields_ = [("active_bits",ActiveBitSpanV1),("completed_bits",CompletedBitSpanV1),("faults",FaultSpanV1)]

class ComponentLocationV1(ctypes.Structure):
    _fields_ = [
        ("offset_x_m", ctypes.c_double),
        ("offset_y_m", ctypes.c_double),
        ("offset_z_m", ctypes.c_double),
        ("key", StringViewV1),
        ("system_name", StringViewV1),
    ]

class EulerV1(ctypes.Structure): _fields_ = [("roll", ctypes.c_double), ("pitch", ctypes.c_double), ("yaw", ctypes.c_double)]

class NorthEastDownV1(ctypes.Structure): _fields_ = [("north",ctypes.c_double),("east",ctypes.c_double),("down",ctypes.c_double)]
class AttitudeRateV1(ctypes.Structure): _fields_ = [("attitude_rate",EulerV1),("attitude_rate_time_ns",ctypes.c_int64)]
class PositionVelocityCovarianceV1(ctypes.Structure): _fields_ = [
    ("position_position_pn_pn",ctypes.c_double),("position_position_pn_pe",ctypes.c_double),
    ("position_position_pn_pd",ctypes.c_double),("position_position_pe_pe",ctypes.c_double),
    ("position_position_pe_pd",ctypes.c_double),("position_position_pd_pd",ctypes.c_double),
    ("position_velocity_pn_vn",ctypes.c_double),("position_velocity_pn_ve",ctypes.c_double),
    ("position_velocity_pn_vd",ctypes.c_double),("position_velocity_pe_ve",ctypes.c_double),
    ("position_velocity_pe_vd",ctypes.c_double),("position_velocity_pd_vd",ctypes.c_double),
    ("velocity_velocity_vn_vn",ctypes.c_double),("velocity_velocity_vn_ve",ctypes.c_double),
    ("velocity_velocity_vn_vd",ctypes.c_double),("velocity_velocity_ve_ve",ctypes.c_double),
    ("velocity_velocity_ve_vd",ctypes.c_double),("velocity_velocity_vd_vd",ctypes.c_double)]
class NavigationReportV1(ctypes.Structure): _fields_ = [
    ("system_time_ns",ctypes.c_int64),("state",ctypes.c_uint32),
    ("latitude_rad",ctypes.c_double),("longitude_rad",ctypes.c_double),("altitude_m",ctypes.c_double),
    ("attitude",EulerV1),("attitude_rate",AttitudeRateV1),
    ("speed",NorthEastDownV1),("acceleration",NorthEastDownV1),
    ("wander_angle_rad",ctypes.c_double),("magnetic_heading",ctypes.c_double),("altitude_msl",ctypes.c_double),
    ("position_velocity_covariance_uncertainty",PositionVelocityCovarianceV1)]

class U8SpanV1(ctypes.Structure): _fields_ = [("data",ctypes.POINTER(ctypes.c_uint8)),("size",ctypes.c_size_t)]

class ForeignKeyV1(ctypes.Structure): _fields_ = [("key", StringViewV1), ("system_name", StringViewV1)]
class InstallationDetailsV1(ctypes.Structure): _fields_ = [("location", ComponentLocationV1), ("orientation", EulerV1), ("boresight", EulerV1)]
class TemperatureStatusV1(ctypes.Structure): _fields_ = [("temperature_c", ctypes.c_double), ("state", ctypes.c_uint32)]
class MfaComponentV1(ctypes.Structure): _fields_ = [("component_id", UciIdV1), ("state", ctypes.c_uint32), ("temperature", TemperatureStatusV1), ("installation_location_id", ForeignKeyV1), ("installation_details", InstallationDetailsV1)]
class MfaComponentSpanV1(ctypes.Structure): _fields_ = [("data", ctypes.POINTER(MfaComponentV1)), ("size", ctypes.c_size_t)]
class AboutV1(ctypes.Structure): _fields_ = [("model", StringViewV1), ("serial_number", StringViewV1), ("software_version", StringViewV1), ("bootloader_software_version", StringViewV1), ("hardware_version", StringViewV1)]
class MfaStatusV1(ctypes.Structure): _fields_ = [("state", ctypes.c_uint32), ("state_description", StringViewV1), ("mode_description", StringViewV1), ("transition_status", ctypes.c_uint32), ("about", AboutV1), ("components", MfaComponentSpanV1)]

class NameValuePairV1(ctypes.Structure): _fields_ = [("name", StringViewV1), ("value", StringViewV1)]
class NameValuePairSpanV1(ctypes.Structure): _fields_ = [("data", ctypes.POINTER(NameValuePairV1)), ("size", ctypes.c_size_t)]
class SecurityArtifactV1(ctypes.Structure): _fields_ = [("component_id", UciIdV1), ("associated_id", UciIdV1)]
class SecurityArtifactSpanV1(ctypes.Structure): _fields_ = [("data", ctypes.POINTER(SecurityArtifactV1)), ("size", ctypes.c_size_t)]
class SecurityEventV1(ctypes.Structure): _fields_ = [("kind", ctypes.c_uint32), ("category", ctypes.c_uint32), ("details", StringViewV1), ("subsystem_id", UciIdV1), ("service_id", UciIdV1), ("mdf_id", UciIdV1)]
class SecurityAuditRecordV1(ctypes.Structure): _fields_ = [("security_event_id", UciIdV1), ("event_timestamp_ns", ctypes.c_int64), ("subsystem_id", UciIdV1), ("artifacts", SecurityArtifactSpanV1), ("event", SecurityEventV1), ("outcome", ctypes.c_uint32), ("severity", ctypes.c_uint32)]

SessionHandle = ctypes.c_void_p

CharPointer = ctypes.POINTER(ctypes.c_char)
SizePointer = ctypes.POINTER(ctypes.c_size_t)


def _library_path() -> Path:
    value = os.environ.get("AMS_MEL_NATIVE_LIB")
    if not value:
        raise ImportError(
            "AMS_MEL_NATIVE_LIB must name the full path to libams_mel_c.so.0 "
            "or libams_mel_c.so"
        )
    path = Path(value)
    if not path.is_absolute():
        raise ImportError("AMS_MEL_NATIVE_LIB must be an absolute path")
    return path


_LIBRARY = ctypes.CDLL(str(_library_path()))

ams_mel_get_abi_version = _LIBRARY.ams_mel_get_abi_version
ams_mel_get_abi_version.argtypes = [ctypes.POINTER(AbiVersionV1)]
ams_mel_get_abi_version.restype = ctypes.c_int32

ams_mel_session_open = _LIBRARY.ams_mel_session_open
ams_mel_session_open.argtypes = [
    ctypes.c_char_p,
    ctypes.c_char_p,
    ctypes.c_char_p,
    ctypes.POINTER(SessionHandle),
    CharPointer,
    ctypes.c_size_t,
    SizePointer,
]
ams_mel_session_open.restype = ctypes.c_int32

ams_mel_session_open_with_options = _LIBRARY.ams_mel_session_open_with_options
ams_mel_session_open_with_options.argtypes = [
    ctypes.c_char_p,
    ctypes.c_char_p,
    ctypes.c_char_p,
    ctypes.POINTER(SessionOptionsV1),
    ctypes.POINTER(SessionHandle),
    CharPointer,
    ctypes.c_size_t,
    SizePointer,
]
ams_mel_session_open_with_options.restype = ctypes.c_int32

ams_mel_session_get_provider_version = (
    _LIBRARY.ams_mel_session_get_provider_version
)
ams_mel_session_get_provider_version.argtypes = [
    SessionHandle,
    ctypes.POINTER(ProviderVersionV1),
    CharPointer,
    ctypes.c_size_t,
    SizePointer,
]
ams_mel_session_get_provider_version.restype = ctypes.c_int32

ams_mel_session_close = _LIBRARY.ams_mel_session_close
ams_mel_session_close.argtypes = [
    ctypes.POINTER(SessionHandle),
    CharPointer,
    ctypes.c_size_t,
    SizePointer,
]
ams_mel_session_close.restype = ctypes.c_int32

# Keep existing consumers importable with a pre-shutdown ABI 0.1 facade.
ams_mel_shutdown = getattr(_LIBRARY, "ams_mel_shutdown", None)
if ams_mel_shutdown is not None:
    ams_mel_shutdown.argtypes = [
        ctypes.c_uint32, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)
    ]
    ams_mel_shutdown.restype = ctypes.c_int32

# Task 032B1 public common Channel C ABI: private raw declarations only.
_CHANNEL_DIAGNOSTIC = [CharPointer, ctypes.c_size_t, SizePointer]

class DoubleSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(ctypes.c_double)), ("size", ctypes.c_size_t)]
class I32SpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(ctypes.c_int32)), ("size", ctypes.c_size_t)]


# Domain-owned ABI inventory: exactly the functions bound by this partition.
BOUND_FUNCTION_NAMES = (
    "ams_mel_get_abi_version",
    "ams_mel_session_open",
    "ams_mel_session_open_with_options",
    "ams_mel_session_get_provider_version",
    "ams_mel_session_close",
    "ams_mel_shutdown",
)
