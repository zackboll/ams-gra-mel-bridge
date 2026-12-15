"""Private ctypes declarations for the complete current ``ams_mel_c`` façade."""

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


AMS_MEL_IR_CHANNEL_IRST_TRACK = 0
AMS_MEL_IR_CHANNEL_IRST_IMAGE = 1
AMS_MEL_IR_CHANNEL_COMMAND_AND_CONTROL = 2
AMS_MEL_IR_CHANNEL_SCHEDULING, AMS_MEL_IR_CHANNEL_HEALTH_AND_STATUS, AMS_MEL_IR_CHANNEL_INSTRUMENTATION, AMS_MEL_IR_CHANNEL_STACKED_IMAGE, AMS_MEL_IR_CHANNEL_RESERVED_1, AMS_MEL_IR_CHANNEL_RESERVED_2 = range(3, 9)
# Upstream Priority defines exactly Normal and Debug; no MaxExclusive value.
AMS_MEL_IR_PRIORITY_NORMAL, AMS_MEL_IR_PRIORITY_DEBUG = 0, 1
AMS_MEL_IR_INSTRUMENTATION_METADATA_REPORT = 1
AMS_MEL_IR_MFA_MODE_UNUSED = 0
AMS_MEL_IR_MFA_MODE_TASK_SCHED = 1
AMS_MEL_IR_MFA_MODE_SCAN_VOLUME_SCHED = 2
AMS_MEL_IR_MFA_MODE_SCAN_BAR_SCHED = 3
AMS_MEL_IR_MFA_STATE_NOT_SET = 0
AMS_MEL_IR_MFA_STATE_UNKNOWN = 1
AMS_MEL_IR_MFA_STATE_NOT_INSTALLED = 2
AMS_MEL_IR_MFA_STATE_OFF = 3
AMS_MEL_IR_MFA_STATE_PRE_INITIALIZATION = 4
AMS_MEL_IR_MFA_STATE_INITIALIZATION = 5
AMS_MEL_IR_MFA_STATE_STANDBY = 6
AMS_MEL_IR_MFA_STATE_OPERATE = 7
AMS_MEL_IR_MFA_STATE_OPERATE_RX_ONLY = 8
AMS_MEL_IR_MFA_STATE_OPERATE_TX_ONLY = 9
AMS_MEL_IR_MFA_STATE_MAINTENANCE = 10
AMS_MEL_IR_MFA_STATE_CALIBRATION = 11
AMS_MEL_IR_MFA_STATE_INITIATED_BIT = 12
AMS_MEL_IR_MFA_STATE_SHUTDOWN = 13
AMS_MEL_IR_MFA_STATE_DEGRADED = 14
AMS_MEL_IR_MFA_STATE_MAX_EXCLUSIVE = 15
AMS_MEL_STATE_TRANSITION_NOT_SET, AMS_MEL_STATE_TRANSITION_NOT_TRANSITIONING, AMS_MEL_STATE_TRANSITION_SHUTTING_DOWN, AMS_MEL_STATE_TRANSITION_TRANSITIONING = range(4)
AMS_MEL_COMPONENT_STATE_NOT_SET, AMS_MEL_COMPONENT_STATE_UNKNOWN, AMS_MEL_COMPONENT_STATE_NOT_INSTALLED, AMS_MEL_COMPONENT_STATE_OFF, AMS_MEL_COMPONENT_STATE_INITIALIZING, AMS_MEL_COMPONENT_STATE_OPERATIONAL, AMS_MEL_COMPONENT_STATE_DEGRADED, AMS_MEL_COMPONENT_STATE_DISABLED, AMS_MEL_COMPONENT_STATE_FAULTED = range(9)
AMS_MEL_TEMPERATURE_STATE_NOT_SET, AMS_MEL_TEMPERATURE_STATE_UNDER_TEMP, AMS_MEL_TEMPERATURE_STATE_NORMAL, AMS_MEL_TEMPERATURE_STATE_OVER_TEMP_WARNING, AMS_MEL_TEMPERATURE_STATE_OVER_TEMP_DEGRADED, AMS_MEL_TEMPERATURE_STATE_OVER_TEMP_SHUTDOWN = range(6)
AMS_MEL_IR_FAILURE_NA, AMS_MEL_IR_FAILURE_CRITICAL, AMS_MEL_IR_FAILURE_MAJOR, AMS_MEL_IR_FAILURE_PARAMETRIC, AMS_MEL_IR_FAILURE_INFORMATIONAL, AMS_MEL_IR_FAILURE_AVAILABLE, AMS_MEL_IR_FAILURE_NOT_PRESENT = range(7)
AMS_MEL_IR_CSCI_MODE_UNKNOWN, AMS_MEL_IR_CSCI_MODE_UNUSED, AMS_MEL_IR_CSCI_MODE_INITIALIZATION, AMS_MEL_IR_CSCI_MODE_MAINTENANCE, AMS_MEL_IR_CSCI_MODE_IDLE, AMS_MEL_IR_CSCI_MODE_OPERATIONAL, AMS_MEL_IR_CSCI_MODE_VSA, AMS_MEL_IR_CSCI_MODE_QUICK_LOOK, AMS_MEL_IR_CSCI_MODE_TRACK, AMS_MEL_IR_CSCI_MODE_IMAGING, AMS_MEL_IR_CSCI_MODE_NOISE = range(11)
AMS_MEL_SECURITY_EVENT_NONE, AMS_MEL_SECURITY_EVENT_AUTHENTICATION, AMS_MEL_SECURITY_EVENT_INTEGRITY, AMS_MEL_SECURITY_EVENT_FILE_MANAGEMENT, AMS_MEL_SECURITY_EVENT_KEY_MANAGEMENT, AMS_MEL_SECURITY_EVENT_SYSTEM, AMS_MEL_SECURITY_EVENT_SANITIZATION = range(7)
AMS_MEL_SECURITY_OUTCOME_NOT_SET, AMS_MEL_SECURITY_OUTCOME_FAILURE, AMS_MEL_SECURITY_OUTCOME_SUCCESS = range(3)
AMS_MEL_SECURITY_SEVERITY_NOT_SET, AMS_MEL_SECURITY_SEVERITY_CRITICAL, AMS_MEL_SECURITY_SEVERITY_ERROR, AMS_MEL_SECURITY_SEVERITY_INFORMATIONAL, AMS_MEL_SECURITY_SEVERITY_WARNING = range(5)
AMS_MEL_IR_COORD_FRAME_INERTIAL = 0
AMS_MEL_IR_COORD_FRAME_AIRCRAFT = 1
AMS_MEL_IR_DEGRADATION_CAPACITY = 0
AMS_MEL_IR_DEGRADATION_VOLUME = 1
AMS_MEL_IR_DEGRADATION_RANGE = 2
AMS_MEL_IR_DEGRADATION_REVISIT = 3
AMS_MEL_IR_RETURN_SUCCESS = 0
AMS_MEL_IR_RETURN_BAD_POINTER = 1
AMS_MEL_IR_RETURN_FAIL = 2
AMS_MEL_IR_RETURN_NOT_SUPPORTED = 3
AMS_MEL_IR_RETURN_NOT_IMPLEMENTED = 4
AMS_MEL_ERROR_NONE = 0
AMS_MEL_ERROR_INVALID_ID = 1
AMS_MEL_ERROR_INVALID_STATE = 2
AMS_MEL_ERROR_INVALID_PARAMETERS = 3
AMS_MEL_ERROR_INSUFFICIENT_PERMISSIONS = 4
AMS_MEL_ERROR_INSUFFICIENT_RESOURCES = 5
AMS_MEL_ERROR_INSUFFICIENT_LOCAL_RESOURCES = 6
AMS_MEL_ERROR_INSUFFICIENT_REMOTE_RESOURCES = 7
AMS_MEL_ERROR_UNSUPPORTED = 8
AMS_MEL_IR_PIXEL_MONO = 0
AMS_MEL_IR_PIXEL_RGB = 1
AMS_MEL_IR_PIXEL_BAYER = 2
AMS_MEL_IR_SENSOR_UNSPECIFIED, AMS_MEL_IR_SENSOR_GIMBAL_HORIZONTAL, AMS_MEL_IR_SENSOR_GIMBAL_VERTICAL, AMS_MEL_IR_SENSOR_GIMBAL_ROTATION, AMS_MEL_IR_SENSOR_STEP_STARE = range(5)
AMS_MEL_IR_BAND_INVALID, AMS_MEL_IR_BAND_MULTIBAND, AMS_MEL_IR_BAND_IR_FAR, AMS_MEL_IR_BAND_IR_NEAR, AMS_MEL_IR_BAND_IR_LONGWAVE, AMS_MEL_IR_BAND_IR_MIDWAVE, AMS_MEL_IR_BAND_IR_SHORTWAVE, AMS_MEL_IR_BAND_VISIBLE_WHITE, AMS_MEL_IR_BAND_VISIBLE_RED, AMS_MEL_IR_BAND_VISIBLE_GREEN, AMS_MEL_IR_BAND_VISIBLE_BLUE, AMS_MEL_IR_BAND_UVA, AMS_MEL_IR_BAND_UVB, AMS_MEL_IR_BAND_UVC, AMS_MEL_IR_BAND_UV_VACUUM = range(15)
AMS_MEL_IR_COORDINATE_LLA, AMS_MEL_IR_COORDINATE_ECEF, AMS_MEL_IR_COORDINATE_NED_PLATFORM, AMS_MEL_IR_COORDINATE_NED_SENSOR = range(4)
AMS_MEL_IR_METADATA_BAD_PIXEL_LIST = 0
AMS_MEL_IR_METADATA_OPTICAL_DISTORTION_MAP, AMS_MEL_IR_METADATA_LF_STATUS, AMS_MEL_IR_METADATA_LINE_OF_SIGHT_REPORT, AMS_MEL_IR_METADATA_LINE_OF_SIGHT_QUATERNION, AMS_MEL_IR_METADATA_LINE_OF_SIGHT_EULER, AMS_MEL_IR_METADATA_MFA_STATUS, AMS_MEL_IR_METADATA_MFA_STATUS_DETAILED, AMS_MEL_IR_METADATA_BIT_CONFIGURATION, AMS_MEL_IR_METADATA_COMMAND_STATUS, AMS_MEL_IR_METADATA_BIT_STATUS, AMS_MEL_IR_METADATA_CANDIDATE_OBJECT_MESSAGE, AMS_MEL_IR_METADATA_TASK_EXECUTING_REP, AMS_MEL_IR_METADATA_SUBSYSTEM_STATUS_RESP, AMS_MEL_IR_METADATA_EXECUTE_TASK_ACK, AMS_MEL_IR_METADATA_SCHED_CREATED_REP, AMS_MEL_IR_METADATA_IRST_TRACK_REPORT, AMS_MEL_IR_METADATA_CHANNEL_COMMS_TEST_REP, AMS_MEL_IR_METADATA_CAMERA_COMMAND_RESP, AMS_MEL_IR_METADATA_CAMERA_PROTECT_CMD_RESP, AMS_MEL_IR_METADATA_INSTRUMENTATION_REPORT, AMS_MEL_IR_METADATA_NAVIGATION_REPORT_RESP, AMS_MEL_IR_METADATA_REQUEST_SYSTEM_TRACK_DATA, AMS_MEL_IR_METADATA_UPDATE_TRACK_LIST_RESPONSE, AMS_MEL_IR_METADATA_LOS_3D_KINEMATICS_TYPE, AMS_MEL_IR_METADATA_CANDIDATE_OBJECT_PREPROC_MESSAGE, AMS_MEL_IR_METADATA_TASK_EVENTS, AMS_MEL_IR_METADATA_SCAN_PERFORMANCE_REPORT, AMS_MEL_IR_METADATA_RESERVED_3, AMS_MEL_IR_METADATA_RESERVED_5, AMS_MEL_IR_METADATA_RESERVED_9 = range(1, 31)
AMS_MEL_IR_METADATA_RESERVED_10 = 31
AMS_MEL_IR_IMAGE_STARING = 0
AMS_MEL_IR_IMAGE_SCANNING = 1
AMS_MEL_IR_FLIP_NONE = 0
AMS_MEL_IR_FLIP_VERTICAL = 1
AMS_MEL_IR_FLIP_HORIZONTAL = 2
AMS_MEL_IR_FLIP_BOTH = 3
AMS_MEL_IR_C2_METADATA_COMMAND_STATUS = 1
AMS_MEL_IR_C2_METADATA_BIT_CONFIGURATION = 2
AMS_MEL_IR_C2_METADATA_BIT_STATUS = 3
AMS_MEL_IR_C2_METADATA_CHANNEL_COMMS_TEST = 4
AMS_MEL_IR_IMAGE_METADATA_BAD_PIXEL_LIST = 1
AMS_MEL_IR_IMAGE_METADATA_LINE_OF_SIGHT_REPORT = 2
AMS_MEL_IR_IMAGE_METADATA_LINE_OF_SIGHT_EULER = 3
AMS_MEL_IR_IMAGE_METADATA_NAVIGATION_RESPONSE = 4
AMS_MEL_POSITION_SOLUTION_NOT_SET = 0
AMS_MEL_POSITION_SOLUTION_ALIGNING = 1
AMS_MEL_POSITION_SOLUTION_FREE_INERTIAL = 2
AMS_MEL_POSITION_SOLUTION_GPS = 3
AMS_MEL_POSITION_SOLUTION_BLENDED = 4
AMS_MEL_POSITION_SOLUTION_MAX_EXCLUSIVE = 5
AMS_MEL_IR_BAD_PIXEL_REASON_UNKNOWN = 0
AMS_MEL_IR_HEALTH_METADATA_MFA_STATUS, AMS_MEL_IR_HEALTH_METADATA_BIT_STATUS, AMS_MEL_IR_HEALTH_METADATA_SUBSYSTEM_STATUS, AMS_MEL_IR_HEALTH_METADATA_DISCRETE_STATUS, AMS_MEL_IR_HEALTH_METADATA_SECURITY_AUDIT, AMS_MEL_IR_HEALTH_METADATA_MFA_STATUS_DETAILED = range(1, 7)
AMS_MEL_IR_COMMAND_NOT_SET, AMS_MEL_IR_COMMAND_RECEIVED, AMS_MEL_IR_COMMAND_ACCEPTED, AMS_MEL_IR_COMMAND_REJECTED, AMS_MEL_IR_COMMAND_CANCELLED = range(5)
(
    AMS_MEL_IR_CANNOT_COMPLY_NOT_SET, AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_ATTEMPTS,
    AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_ENDURANCE, AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_CLASSIFICATION,
    AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_FOR_FOV_LIMIT, AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_GATING,
    AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_MANEUVER_LIMIT, AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_OP,
    AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_OCCLUSION, AMS_MEL_IR_CANNOT_COMPLY_CAPABILITY_RANGE,
    AMS_MEL_IR_CANNOT_COMPLY_CAPABILITY_PERFORMANCE, AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_RF,
    AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_ROUTE, AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_SAFETY,
    AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_TARGET_ANGLE, AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_TIME,
    AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_SYSTEM, AMS_MEL_IR_CANNOT_COMPLY_INFEASIBLE_ROUTE,
    AMS_MEL_IR_CANNOT_COMPLY_MISSION_EVENT, AMS_MEL_IR_CANNOT_COMPLY_STATE_OR_SETTINGS,
    AMS_MEL_IR_CANNOT_COMPLY_STATE_OR_SETTINGS_CHANGE, AMS_MEL_IR_CANNOT_COMPLY_SYSTEM_UNAVAILABLE,
    AMS_MEL_IR_CANNOT_COMPLY_SYSTEM_FAULT, AMS_MEL_IR_CANNOT_COMPLY_SYSTEM_CONFLICT,
    AMS_MEL_IR_CANNOT_COMPLY_SUBSYSTEM_UNAVAILABLE, AMS_MEL_IR_CANNOT_COMPLY_SUBSYSTEM_FAULT,
    AMS_MEL_IR_CANNOT_COMPLY_CAPABILITY_FAULT, AMS_MEL_IR_CANNOT_COMPLY_CAPABILITY_PRECEDENCE,
    AMS_MEL_IR_CANNOT_COMPLY_CAPABILITY_UNAVAILABLE, AMS_MEL_IR_CANNOT_COMPLY_INSUFFICIENT_RESOURCES,
    AMS_MEL_IR_CANNOT_COMPLY_RANKING, AMS_MEL_IR_CANNOT_COMPLY_WEATHER,
    AMS_MEL_IR_CANNOT_COMPLY_INELIGIBLE_CONTROL_SOURCE, AMS_MEL_IR_CANNOT_COMPLY_DEPENDENCY_PREDECESSOR,
    AMS_MEL_IR_CANNOT_COMPLY_DEPENDENCY_ALL_OR_NOTHING, AMS_MEL_IR_CANNOT_COMPLY_DEPENDENCY_EITHER_OR,
    AMS_MEL_IR_CANNOT_COMPLY_INIT_CRITERIA_NOT_MET, AMS_MEL_IR_CANNOT_COMPLY_UNKNOWN_ID,
    AMS_MEL_IR_CANNOT_COMPLY_INVALID_INPUT_PARAMETER, AMS_MEL_IR_CANNOT_COMPLY_INPUT_OTHER,
    AMS_MEL_IR_CANNOT_COMPLY_MDF_ACTIVATION_ERROR, AMS_MEL_IR_CANNOT_COMPLY_MULTIPLE,
    AMS_MEL_IR_CANNOT_COMPLY_CANCELLED, AMS_MEL_IR_CANNOT_COMPLY_OTHER,
    AMS_MEL_IR_CANNOT_COMPLY_UNKNOWN, AMS_MEL_IR_CANNOT_COMPLY_ABORTED,
    AMS_MEL_IR_CANNOT_COMPLY_ALIGNMENT_MANEUVER,
) = range(47)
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
class IrScanTypeV1(ctypes.Structure):
    _fields_ = [("continuous_scan", ctypes.c_uint32), ("returning", ctypes.c_uint32),
                ("agile_scan", ctypes.c_uint32)]
class IrScanParamV1(ctypes.Structure):
    _fields_ = [("elevation_defined_with_range_and_altitude", ctypes.c_uint32),
        ("center_az_rad", ctypes.c_double), ("center_el_rad", ctypes.c_double),
        ("center_frame_ref_el", ctypes.c_uint32), ("center_frame_ref_az", ctypes.c_uint32),
        ("scan_width_rad", ctypes.c_double), ("scan_height_rad", ctypes.c_double),
        ("scan_type", IrScanTypeV1), ("scan_id", ctypes.c_uint32),
        ("scan_rate_rad_per_second", ctypes.c_double),
        ("preferred_revisit_interval_seconds", ctypes.c_double),
        ("required_revisit_interval_seconds", ctypes.c_double),
        ("max_range_of_interest_m", ctypes.c_uint32),
        ("min_range_of_interest_m", ctypes.c_uint32),
        ("elevation_scan_center_altitude_m", ctypes.c_uint32),
        ("elevation_scan_center_range_m", ctypes.c_uint32),
        ("degradation_method", ctypes.c_uint32)]
class IrModeCommandV1(ctypes.Structure):
    _fields_ = [("command_id", ctypes.c_uint32), ("state", ctypes.c_uint32),
                ("mode", ctypes.c_uint32), ("scan_parameters", IrScanParamV1)]
class IrBitCommandV1(ctypes.Structure):
    _fields_ = [("command_id", ctypes.c_uint32), ("initiate_bit_ids", U32SpanV1),
                ("cancel_bit_ids", U32SpanV1), ("clear_fault_codes", StringViewSpanV1)]
class IrConfigSetCommandV1(ctypes.Structure):
    _fields_ = [("command_id", ctypes.c_uint32), ("system_time_ns", ctypes.c_int64),
                ("config", StringViewV1)]


class UciIdV1(ctypes.Structure):
    _fields_ = [
        ("uuid", ctypes.c_uint8 * 16),
        ("descriptive_label", StringViewV1),
    ]

class UciIdSpanV1(ctypes.Structure): _fields_ = [("data", ctypes.POINTER(UciIdV1)), ("size", ctypes.c_size_t)]
class IrCommandStatusV1(ctypes.Structure): _fields_ = [("command_id",ctypes.c_uint32),("state",ctypes.c_uint32),("reason_id",ctypes.c_uint32),("reason_description",StringViewV1)]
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
class IrChannelCommsTestReportV1(ctypes.Structure): _fields_ = [("command_id",ctypes.c_uint32),("request_id",ctypes.c_uint32)]
class IrC2MetadataEventV1(ctypes.Structure): _fields_ = [("kind",ctypes.c_uint32),("command_status",IrCommandStatusV1),("bit_configuration",BitConfigurationV1),("bit_status",BitStatusV1),("channel_comms_test",IrChannelCommsTestReportV1)]
class IrC2MetadataCountersV1(ctypes.Structure): _fields_ = [("events_received",ctypes.c_uint64),("events_dropped_queue_full",ctypes.c_uint64),("malformed_or_unsupported",ctypes.c_uint64)]
class IrBadPixelV1(ctypes.Structure): _fields_ = [("row",ctypes.c_uint32),("column",ctypes.c_uint32),("reason",ctypes.c_uint32)]
class IrBadPixelSpanV1(ctypes.Structure): _fields_ = [("data",ctypes.POINTER(IrBadPixelV1)),("size",ctypes.c_size_t)]
class IrBadPixelListV1(ctypes.Structure): _fields_ = [("reported_size",ctypes.c_uint32),("reported_count",ctypes.c_uint32),("pixels",IrBadPixelSpanV1)]
class IrImageMetadataEventV1(ctypes.Structure): pass


class ComponentLocationV1(ctypes.Structure):
    _fields_ = [
        ("offset_x_m", ctypes.c_double),
        ("offset_y_m", ctypes.c_double),
        ("offset_z_m", ctypes.c_double),
        ("key", StringViewV1),
        ("system_name", StringViewV1),
    ]
class IrChannelCommsTestRequestV1(ctypes.Structure): _fields_ = [("command_id",ctypes.c_uint32),("channel_id",ctypes.c_uint32),("request_id",ctypes.c_uint32)]
class IrChannelCommsTestResultV1(ctypes.Structure): _fields_ = [("command_id",ctypes.c_uint32),("request_id",ctypes.c_uint32),("error_code",ctypes.c_uint32)]
class IrBandInfoV1(ctypes.Structure): _fields_ = [("kind",ctypes.c_uint32),("min_wavelength_m",ctypes.c_double),("max_wavelength_m",ctypes.c_double)]
class IrBandInfoSpanV1(ctypes.Structure): pass
IrBandInfoSpanV1._fields_ = [("data",ctypes.POINTER(IrBandInfoV1)),("size",ctypes.c_size_t)]
class IrImageBandV1(ctypes.Structure): _fields_ = [("band_index",ctypes.c_uint32),("bands",IrBandInfoSpanV1)]
class IrImageBandSpanV1(ctypes.Structure): pass
IrImageBandSpanV1._fields_ = [("data",ctypes.POINTER(IrImageBandV1)),("size",ctypes.c_size_t)]
class IrChannelCapabilityV1(ctypes.Structure): _fields_ = [("channel_id",UciIdV1),("height",ctypes.c_uint32),("width",ctypes.c_uint32),("bit_depth",ctypes.c_uint32),("row_pitch",ctypes.c_uint32),("buffer_size",ctypes.c_uint32),("image_size",ctypes.c_uint32),("number_of_bands",ctypes.c_uint32),("pixel_format",ctypes.c_uint32),("sensor_types",U32SpanV1),("platform_id",UciIdV1),("sensor_location",ComponentLocationV1),("channel_types",U32SpanV1),("task_schedule_depth",ctypes.c_uint32),("odc_available",ctypes.c_uint32),("nuc_available",ctypes.c_uint32),("metadata_capabilities",U32SpanV1),("image_bands",IrImageBandSpanV1),("nav_frames",U32SpanV1)]


class IrStreamConfigV1(ctypes.Structure):
    _fields_ = [
        ("channel_type", ctypes.c_uint32),
        ("channel_id", UciIdV1),
        ("platform_id", UciIdV1),
        ("sensor_location", ComponentLocationV1),
        ("buffer_count", ctypes.c_size_t),
        ("buffer_size", ctypes.c_size_t),
        ("queue_capacity", ctypes.c_size_t),
    ]


class IrImageControlConfigV1(ctypes.Structure):
    _fields_ = [
        ("channel_type", ctypes.c_uint32),
        ("channel_id", UciIdV1),
        ("platform_id", UciIdV1),
        ("sensor_location", ComponentLocationV1),
    ]


class IrC2ConfigV1(ctypes.Structure):
    _fields_ = [
        ("channel_type", ctypes.c_uint32),
        ("channel_id", UciIdV1),
        ("platform_id", UciIdV1),
        ("sensor_location", ComponentLocationV1),
    ]


class IrHealthConfigV1(ctypes.Structure):
    _fields_ = [("channel_id", UciIdV1), ("channel_type", ctypes.c_uint32), ("platform_id", UciIdV1), ("sensor_location", ComponentLocationV1)]
class EulerV1(ctypes.Structure): _fields_ = [("roll", ctypes.c_double), ("pitch", ctypes.c_double), ("yaw", ctypes.c_double)]
class IrAzElV1(ctypes.Structure): _fields_ = [("azimuth_rad",ctypes.c_double),("elevation_rad",ctypes.c_double)]
class IrLineOfSightReportV1(ctypes.Structure): _fields_ = [("system_time_ns",ctypes.c_int64),("pointing_angle",IrAzElV1),("pointing_angle_rates",IrAzElV1),("at_speed",ctypes.c_uint8),("in_tolerance",ctypes.c_uint8),("platform_attitude",EulerV1),("validity_flag_bitfield",ctypes.c_uint32),("image_rotation_rad",ctypes.c_double)]
class IrLineOfSightEulerV1(ctypes.Structure): _fields_ = [("system_time_ns",ctypes.c_int64),("attitude",EulerV1),("attitude_rates",EulerV1)]
class IrNavigationResponseV1(ctypes.Structure): _fields_ = [("system_time_ns",ctypes.c_int64),("command_id",ctypes.c_uint32),("request_id",ctypes.c_uint32)]
IrImageMetadataEventV1._fields_ = [("kind",ctypes.c_uint32),("bad_pixel_list",IrBadPixelListV1),("line_of_sight_report",IrLineOfSightReportV1),("line_of_sight_euler",IrLineOfSightEulerV1),("navigation_response",IrNavigationResponseV1)]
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
class IrNavigationResultV1(ctypes.Structure): _fields_ = [("response",IrNavigationResponseV1),("error_code",ctypes.c_uint32)]
class IrInstrumentationConfigV1(ctypes.Structure):
    _fields_ = [("channel_id", UciIdV1), ("channel_type", ctypes.c_uint32), ("platform_id", UciIdV1), ("sensor_location", ComponentLocationV1)]
class IrTrackConfigV1(ctypes.Structure):
    _fields_ = [("channel_id", UciIdV1), ("channel_type", ctypes.c_uint32), ("platform_id", UciIdV1), ("sensor_location", ComponentLocationV1)]
# Complete IRSTTrackReport. Reuses the one canonical NorthEastDownV1 for both
# NED vectors. Upstream IrstTrackState/IrstTrackMode declare no MaxExclusive
# value, so anything above Dropped/Stare is malformed.
AMS_MEL_IR_TRACK_STATE_IDLE = 0
AMS_MEL_IR_TRACK_STATE_DETECTED = 1
AMS_MEL_IR_TRACK_STATE_COAST = 2
AMS_MEL_IR_TRACK_STATE_DROPPED = 3
AMS_MEL_IR_TRACK_MODE_IDLE = 0
AMS_MEL_IR_TRACK_MODE_SCAN = 1
AMS_MEL_IR_TRACK_MODE_STARE = 2
AMS_MEL_IR_TRACK_METADATA_IRST_TRACK_REPORT = 1
AMS_MEL_IR_TRACK_METADATA_REQUEST_SYSTEM_TRACK_DATA = 2
AMS_MEL_IR_TRACK_METADATA_CANDIDATE_OBJECT_MESSAGE = 3
AMS_MEL_IR_TRACK_METADATA_CANDIDATE_OBJECT_PREPROC_MESSAGE = 4
# Upstream MAX_CANDIDATE_OBJECTS: the fixed storage length of the published
# std::array<CandidateObject, 900>. numberOfCOs selects the meaningful prefix;
# a larger count is malformed.
AMS_MEL_IR_MAX_CANDIDATE_OBJECTS = 900
# Upstream HotRegionTypeEnum; no MaxExclusive value exists upstream.
AMS_MEL_IR_HOT_REGION_INVALID = 0
AMS_MEL_IR_HOT_REGION_FLARE = 1
AMS_MEL_IR_HOT_REGION_SOLAR = 2
AMS_MEL_IR_HOT_REGION_MASK = 3
# The canonical IR XYZ, quaternion, uncertainty, and SensorInertialState
# records, declared here so the Track metadata event can reuse them exactly as
# the C header does. No layout changed and no duplicate exists.
class IrDirectionalV1(ctypes.Structure): _fields_ = [("x",ctypes.c_double),("y",ctypes.c_double),("z",ctypes.c_double)]
class IrQuaternionV1(ctypes.Structure): _fields_ = [("x",ctypes.c_double),("y",ctypes.c_double),("z",ctypes.c_double),("w",ctypes.c_double)]
class IrUncertaintyV1(ctypes.Structure): _fields_ = [("sensor_uncertainties",ctypes.c_uint32),("platform_uncertainties",ctypes.c_uint32)]
class IrSensorInertialStateV1(ctypes.Structure): _fields_ = [("system_time_ns",ctypes.c_int64),("q_xyzw",IrQuaternionV1),("q_ecef_xyzw",IrQuaternionV1),("sensor_position",IrDirectionalV1),("sensor_velocity",IrDirectionalV1),("uncertainties",IrUncertaintyV1)]
# The one canonical row/column pair, matching upstream RowCol; deliberately not
# an XYZ triple with a meaningless third component.
class IrRowColV1(ctypes.Structure): _fields_ = [("row",ctypes.c_double),("column",ctypes.c_double)]
# Complete HotRegion; the geometry keeps its upstream uint16_t width.
class IrHotRegionV1(ctypes.Structure): _fields_ = [
    ("kind",ctypes.c_uint32),("size",ctypes.c_uint16),("top",ctypes.c_uint16),
    ("left",ctypes.c_uint16),("right",ctypes.c_uint16),("bottom",ctypes.c_uint16)]
class IrHotRegionSpanV1(ctypes.Structure): _fields_ = [("data",ctypes.POINTER(IrHotRegionV1)),("size",ctypes.c_size_t)]
# Complete CandidateObjectHeader. cfar is upstream float and stays binary32; it
# is deliberately not widened to double, and the validity bitfield is carried
# verbatim rather than decoded.
class IrCandidateObjectHeaderV1(ctypes.Structure): _fields_ = [
    ("number_of_cos",ctypes.c_uint16),("stack_frame_index",ctypes.c_uint16),
    ("cfar",ctypes.c_float),("validity_flag_bitfield",ctypes.c_uint16),
    ("tov_utc_ns",ctypes.c_int64)]
# Complete CandidateObject; reuses the canonical row/column and XYZ records.
class IrCandidateObjectV1(ctypes.Structure): _fields_ = [
    ("system_time_ns",ctypes.c_int64),("detection_category",ctypes.c_uint32),
    ("sensor_index",ctypes.c_uint32),("subpixel",IrRowColV1),
    ("intensity",ctypes.c_double),("sensor_relative_unit",IrDirectionalV1),
    ("signal_to_interference_ratio",ctypes.c_double),
    ("signal_to_noise_ratio",ctypes.c_double)]
class IrCandidateObjectSpanV1(ctypes.Structure): _fields_ = [("data",ctypes.POINTER(IrCandidateObjectV1)),("size",ctypes.c_size_t)]
# Complete CandidateObjectMessage. Upstream declares no send and no
# RequestFor, so this is inbound callback metadata. Both spans borrow storage
# owned by the native event owner and stay valid until event close.
class IrCandidateObjectMessageV1(ctypes.Structure): _fields_ = [
    ("header",IrCandidateObjectHeaderV1),("inertial_state",IrSensorInertialStateV1),
    ("hot_regions",IrHotRegionSpanV1),("candidate_objects",IrCandidateObjectSpanV1)]
# Upstream RequestSystemTrackData is an inbound @Optional request delivered
# through the Track metadata callback; TrackChannel declares no matching send.
class IrRequestSystemTrackDataV1(ctypes.Structure): _fields_ = [
    ("system_time_ns",ctypes.c_int64),("command_id",ctypes.c_uint32),
    ("request_id",ctypes.c_uint32),("track_id",ctypes.c_uint32)]
class IrTrackReportV1(ctypes.Structure): _fields_ = [
    ("system_time_ns",ctypes.c_int64),("activity_id",ctypes.c_uint32),
    ("measured_ned",NorthEastDownV1),("measured_intensity",ctypes.c_double),("measured_snr",ctypes.c_double),
    ("filtered_ned",NorthEastDownV1),("filtered_intensity",ctypes.c_double),("filtered_snr",ctypes.c_double),
    ("range_m",ctypes.c_double),("range_error_m",ctypes.c_double),("spatial_extent_rad",ctypes.c_double),
    ("track_quality",ctypes.c_double),("clutter",ctypes.c_double),("age_ns",ctypes.c_int64),
    ("state",ctypes.c_uint32),("mode",ctypes.c_uint32)]
# FROZEN Track metadata event v1: exactly these three members. Nothing may be
# appended again; later Track metadata payloads use a new version record.
class IrTrackMetadataEventV1(ctypes.Structure): _fields_ = [("kind",ctypes.c_uint32),("track_report",IrTrackReportV1),("request_system_track_data",IrRequestSystemTrackDataV1)]
# Track metadata event v2: the complete frozen v1 record first, then the
# additive CandidateObjectMessage payload. base.kind stays the discriminator.
class IrTrackMetadataEventV2(ctypes.Structure): _fields_ = [("base",IrTrackMetadataEventV1),("candidate_object_message",IrCandidateObjectMessageV1)]
# Upstream candidateObjectWithBackground is std::array<std::array<int16_t,3>,3>;
# the one fixed representation is row-major samples[row * 3 + column].
AMS_MEL_IR_CANDIDATE_BACKGROUND_SIDE = 3
AMS_MEL_IR_CANDIDATE_BACKGROUND_SAMPLES = 9
class IrCandidateBackgroundV1(ctypes.Structure): _fields_ = [
    ("samples",ctypes.c_int16 * 9)]
# Complete CandidateObjectPreProc. Each entry carries its OWN nested inertial
# state. No value is clamped or normalized; edge is normalized to exactly 0/1.
class IrCandidateObjectPreProcV1(ctypes.Structure): _fields_ = [
    ("system_time_ns",ctypes.c_int64),("detection_category",ctypes.c_uint32),
    ("sensor_index",ctypes.c_uint32),("subpixel",IrRowColV1),
    ("intensity",ctypes.c_double),("sensor_relative_unit",IrDirectionalV1),
    ("signal_to_interference_ratio",ctypes.c_double),
    ("signal_to_noise_ratio",ctypes.c_double),
    ("candidate_object_with_background",IrCandidateBackgroundV1),
    ("clutter",ctypes.c_double),("candidate_object_quality",ctypes.c_double),
    ("sir_delta",ctypes.c_double),("inertial_state",IrSensorInertialStateV1),
    ("edge",ctypes.c_uint8),("az_sigma",ctypes.c_double),
    ("el_sigma",ctypes.c_double),("background_normalizer",ctypes.c_double)]
class IrCandidateObjectPreProcSpanV1(ctypes.Structure): _fields_ = [("data",ctypes.POINTER(IrCandidateObjectPreProcV1)),("size",ctypes.c_size_t)]
# Complete CandidateObjectPreProcMessage. The delivering callback is @Optional;
# upstream declares no send and no RequestFor. The PreProc container is a
# std::vector, so the span size is the vector's own size and number_of_cos is
# deliberately not used to truncate it: no such invariant is published.
class IrCandidateObjectPreProcMessageV1(ctypes.Structure): _fields_ = [
    ("header",IrCandidateObjectHeaderV1),("inertial_state",IrSensorInertialStateV1),
    ("hot_regions",IrHotRegionSpanV1),
    ("candidate_object_preprocs",IrCandidateObjectPreProcSpanV1)]
# Track metadata event v3: the complete frozen v2 record first, then the
# additive CandidateObjectPreProcMessage payload. base.base.kind stays the one
# discriminator.
class IrTrackMetadataEventV3(ctypes.Structure): _fields_ = [("base",IrTrackMetadataEventV2),("candidate_object_preproc_message",IrCandidateObjectPreProcMessageV1)]
class IrInstrumentationLevelCommandV1(ctypes.Structure): _fields_ = [("command_id",ctypes.c_uint32),("priority",ctypes.c_uint32)]
class IrInstrumentationReportV1(ctypes.Structure): _fields_ = [("command_id",ctypes.c_uint32),("size",ctypes.c_uint32),("timestamp_ns",ctypes.c_int64),("priority",ctypes.c_uint32)]
class IrInstrumentationResultV1(ctypes.Structure): _fields_ = [("report",IrInstrumentationReportV1),("error_code",ctypes.c_uint32)]
class IrInstrumentationMetadataEventV1(ctypes.Structure): _fields_ = [("kind",ctypes.c_uint32),("report",IrInstrumentationReportV1)]
class U8SpanV1(ctypes.Structure): _fields_ = [("data",ctypes.POINTER(ctypes.c_uint8)),("size",ctypes.c_size_t)]
class IrContributingSensorV1(ctypes.Structure): _fields_ = [("location",ComponentLocationV1),("sensor_id",ctypes.c_uint32)]
class IrNavErrorV1(ctypes.Structure): _fields_ = [("x",ctypes.c_double),("y",ctypes.c_double),("z",ctypes.c_double),("w",ctypes.c_double)]
class IrOrientationV1(ctypes.Structure): _fields_ = [("kind",ctypes.c_uint32),("euler",EulerV1),("quaternion",IrQuaternionV1)]
class IrSensorNavStateV1(ctypes.Structure): _fields_ = [("position",IrDirectionalV1),("position_error",IrNavErrorV1),("velocity",IrDirectionalV1),("velocity_error",IrNavErrorV1),("acceleration",IrDirectionalV1),("acceleration_error",IrNavErrorV1),("orientation",IrOrientationV1),("orientation_error",IrNavErrorV1),("orientation_velocity",IrOrientationV1),("orientation_velocity_error",IrNavErrorV1),("orientation_acceleration",IrOrientationV1),("orientation_acceleration_error",IrNavErrorV1),("coordinate_system",ctypes.c_uint32)]
# Conditionally required TrackDataUpdate (@RequiredIfTrackUpdate). Upstream
# TrackStatus declares no MaxExclusive value, so any input above Delete is
# INVALID_ARGUMENT. The two times stay in upstream epoch seconds and the one
# canonical IrDirectionalV1 is reused for both ECEF vectors.
AMS_MEL_IR_TRACK_STATUS_CREATE = 0
AMS_MEL_IR_TRACK_STATUS_UPDATE = 1
AMS_MEL_IR_TRACK_STATUS_PREDICT = 2
AMS_MEL_IR_TRACK_STATUS_DELETE = 3
class IrTrackCovarianceV1(ctypes.Structure): _fields_ = [
    ("xx",ctypes.c_double),("xy",ctypes.c_double),("xz",ctypes.c_double),
    ("x_vx",ctypes.c_double),("x_vy",ctypes.c_double),("x_vz",ctypes.c_double),
    ("yy",ctypes.c_double),("yz",ctypes.c_double),
    ("y_vx",ctypes.c_double),("y_vy",ctypes.c_double),("y_vz",ctypes.c_double),
    ("zz",ctypes.c_double),
    ("z_vx",ctypes.c_double),("z_vy",ctypes.c_double),("z_vz",ctypes.c_double),
    ("vx_vx",ctypes.c_double),("vx_vy",ctypes.c_double),("vx_vz",ctypes.c_double),
    ("vy_vy",ctypes.c_double),("vy_vz",ctypes.c_double),
    ("vz_vz",ctypes.c_double)]
class IrTrackDataUpdateV1(ctypes.Structure): _fields_ = [
    ("platform_id",ctypes.c_uint32),("capability_uuid",UciIdV1),("activity_uuid",UciIdV1),
    ("track_id",ctypes.c_uint32),("entity_uuid",UciIdV1),("track_status",ctypes.c_uint32),
    ("time_of_validity_seconds",ctypes.c_double),("time_of_last_update_seconds",ctypes.c_double),
    ("track_position_ecef",IrDirectionalV1),("track_velocity_ecef",IrDirectionalV1),
    ("covariance",IrTrackCovarianceV1),
    ("maneuver_probability",ctypes.c_double),("track_quality",ctypes.c_double)]
# Reuses the one generic IrCommandStatusV1 layout. A successful CommandStatus
# whose own state is Rejected is still AMS_MEL_OK.
class IrTrackUpdateResultV1(ctypes.Structure): _fields_ = [("status",IrCommandStatusV1),("error_code",ctypes.c_uint32)]
# Complete @Optional SystemTrackDataResponse input. system_time_ns stays signed
# nanoseconds, the ranges/rates stay in upstream meters and meters/second, and
# the angles stay in radians; nothing is clamped or normalized. az_el_valid and
# range_valid use the established uint8 bool representation and accept only 0
# or 1. The canonical IrAzElV1 is reused for both angle pairs.
class IrSystemTrackDataResponseV1(ctypes.Structure): _fields_ = [
    ("system_time_ns",ctypes.c_int64),
    ("command_id",ctypes.c_uint32),("request_id",ctypes.c_uint32),("track_id",ctypes.c_uint32),
    ("range_m",ctypes.c_double),("range_rate_mps",ctypes.c_double),
    ("range_error_m",ctypes.c_double),("range_rate_error_mps",ctypes.c_double),
    ("az_el_valid",ctypes.c_uint8),("range_valid",ctypes.c_uint8),
    ("inertial_az_el",IrAzElV1),("az_el_error",IrAzElV1)]
# Semantically distinct from IrTrackUpdateResultV1 while reusing the one
# generic IrCommandStatusV1 layout.
class IrTrackSystemResponseResultV1(ctypes.Structure): _fields_ = [("status",IrCommandStatusV1),("error_code",ctypes.c_uint32)]
class IrSensorInertialStateSpanV1(ctypes.Structure): _fields_ = [("data",ctypes.POINTER(IrSensorInertialStateV1)),("size",ctypes.c_size_t)]
class IrSensorNavStateSpanV1(ctypes.Structure): _fields_ = [("data",ctypes.POINTER(IrSensorNavStateV1)),("size",ctypes.c_size_t)]
class IrFrameSnapshotV1(ctypes.Structure): _fields_ = [("system_time_ns",ctypes.c_int64),("integration_time_ns",ctypes.c_int64),("width",ctypes.c_uint32),("height",ctypes.c_uint32),("bits_per_pixel",ctypes.c_uint32),("number_of_bands",ctypes.c_uint32),("horizontal_fov_rad",ctypes.c_double),("vertical_fov_rad",ctypes.c_double),("contributing_sensor",IrContributingSensorV1),("pixel_format",ctypes.c_uint32),("frame_id",ctypes.c_uint32),("subframe_id",ctypes.c_uint32),("subframe_total",ctypes.c_uint32),("image_type",ctypes.c_uint32),("image_flip",ctypes.c_uint32),("image_flags",U32SpanV1),("dither_row",ctypes.c_double),("dither_column",ctypes.c_double),("row_offset",ctypes.c_uint32),("column_offset",ctypes.c_uint32),("sensor_inertial_states",IrSensorInertialStateSpanV1),("sensor_nav_states",IrSensorNavStateSpanV1),("band_index",ctypes.c_uint8),("pixels",U8SpanV1)]
class ForeignKeyV1(ctypes.Structure): _fields_ = [("key", StringViewV1), ("system_name", StringViewV1)]
class InstallationDetailsV1(ctypes.Structure): _fields_ = [("location", ComponentLocationV1), ("orientation", EulerV1), ("boresight", EulerV1)]
class TemperatureStatusV1(ctypes.Structure): _fields_ = [("temperature_c", ctypes.c_double), ("state", ctypes.c_uint32)]
class MfaComponentV1(ctypes.Structure): _fields_ = [("component_id", UciIdV1), ("state", ctypes.c_uint32), ("temperature", TemperatureStatusV1), ("installation_location_id", ForeignKeyV1), ("installation_details", InstallationDetailsV1)]
class MfaComponentSpanV1(ctypes.Structure): _fields_ = [("data", ctypes.POINTER(MfaComponentV1)), ("size", ctypes.c_size_t)]
class AboutV1(ctypes.Structure): _fields_ = [("model", StringViewV1), ("serial_number", StringViewV1), ("software_version", StringViewV1), ("bootloader_software_version", StringViewV1), ("hardware_version", StringViewV1)]
class MfaStatusV1(ctypes.Structure): _fields_ = [("state", ctypes.c_uint32), ("state_description", StringViewV1), ("mode_description", StringViewV1), ("transition_status", ctypes.c_uint32), ("about", AboutV1), ("components", MfaComponentSpanV1)]
class IrSubsystemDepInfoV1(ctypes.Structure): _fields_ = [("subsystem_id", ctypes.c_uint32), ("criticality", ctypes.c_uint32), ("failure", ctypes.c_uint32)]
class IrSubsystemDepInfoSpanV1(ctypes.Structure): _fields_ = [("data", ctypes.POINTER(IrSubsystemDepInfoV1)), ("size", ctypes.c_size_t)]
class IrVersionV1(ctypes.Structure): _fields_ = [("source", ctypes.c_uint32), ("major_revision", ctypes.c_uint32), ("minor_revision", ctypes.c_uint32), ("engineering_revision", ctypes.c_uint32)]
class IrSubsystemCsciInfoV1(ctypes.Structure): _fields_ = [("csci", StringViewV1), ("mode", ctypes.c_uint32), ("version", IrVersionV1), ("criticality", ctypes.c_uint32), ("failure", ctypes.c_uint32), ("bit_report", ctypes.c_uint32), ("connection_established", ctypes.c_uint32)]
class IrSubsystemCsciInfoSpanV1(ctypes.Structure): _fields_ = [("data", ctypes.POINTER(IrSubsystemCsciInfoV1)), ("size", ctypes.c_size_t)]
class IrSubsystemStatusV1(ctypes.Structure): _fields_ = [("subsystem_id", ctypes.c_uint32), ("criticality", ctypes.c_uint32), ("status_sequence_number", ctypes.c_uint32), ("failure", ctypes.c_uint32), ("subsystem_count", ctypes.c_uint32), ("subsystems", IrSubsystemDepInfoSpanV1), ("csci_count", ctypes.c_uint32), ("csci", IrSubsystemCsciInfoSpanV1)]
class NameValuePairV1(ctypes.Structure): _fields_ = [("name", StringViewV1), ("value", StringViewV1)]
class NameValuePairSpanV1(ctypes.Structure): _fields_ = [("data", ctypes.POINTER(NameValuePairV1)), ("size", ctypes.c_size_t)]
class SecurityArtifactV1(ctypes.Structure): _fields_ = [("component_id", UciIdV1), ("associated_id", UciIdV1)]
class SecurityArtifactSpanV1(ctypes.Structure): _fields_ = [("data", ctypes.POINTER(SecurityArtifactV1)), ("size", ctypes.c_size_t)]
class SecurityEventV1(ctypes.Structure): _fields_ = [("kind", ctypes.c_uint32), ("category", ctypes.c_uint32), ("details", StringViewV1), ("subsystem_id", UciIdV1), ("service_id", UciIdV1), ("mdf_id", UciIdV1)]
class SecurityAuditRecordV1(ctypes.Structure): _fields_ = [("security_event_id", UciIdV1), ("event_timestamp_ns", ctypes.c_int64), ("subsystem_id", UciIdV1), ("artifacts", SecurityArtifactSpanV1), ("event", SecurityEventV1), ("outcome", ctypes.c_uint32), ("severity", ctypes.c_uint32)]
class IrHealthMetadataEventV1(ctypes.Structure): _fields_ = [("kind", ctypes.c_uint32), ("mfa_status", MfaStatusV1), ("bit_status", BitStatusV1), ("subsystem_status", IrSubsystemStatusV1), ("discrete_status", NameValuePairSpanV1), ("security_audit", SecurityAuditRecordV1), ("mfa_status_detailed", NameValuePairSpanV1)]


class IrModeResultV1(ctypes.Structure):
    _fields_ = [
        ("mode", ctypes.c_uint32),
        ("error_code", ctypes.c_uint32),
    ]


class IrReturnResultV1(ctypes.Structure):
    _fields_ = [
        ("value", ctypes.c_uint32),
        ("error_code", ctypes.c_uint32),
    ]


class IrFrameV1(ctypes.Structure):
    _fields_ = [
        ("system_time_ns", ctypes.c_int64),
        ("integration_time_ns", ctypes.c_int64),
        ("width", ctypes.c_uint32),
        ("height", ctypes.c_uint32),
        ("bits_per_pixel", ctypes.c_uint32),
        ("number_of_bands", ctypes.c_uint32),
        ("horizontal_fov_rad", ctypes.c_double),
        ("vertical_fov_rad", ctypes.c_double),
        ("pixel_format", ctypes.c_uint32),
        ("frame_id", ctypes.c_uint32),
        ("subframe_id", ctypes.c_uint32),
        ("subframe_total", ctypes.c_uint32),
        ("image_type", ctypes.c_uint32),
        ("image_flip", ctypes.c_uint32),
        ("image_flags", ctypes.c_uint32),
        ("dither_row", ctypes.c_double),
        ("dither_column", ctypes.c_double),
        ("row_offset", ctypes.c_uint32),
        ("column_offset", ctypes.c_uint32),
        ("band_index", ctypes.c_uint8),
        ("reserved", ctypes.c_uint8 * 7),
        ("pixels", ctypes.POINTER(ctypes.c_uint8)),
        ("pixel_capacity", ctypes.c_size_t),
        ("pixel_required", ctypes.c_size_t),
    ]


class IrStreamCountersV1(ctypes.Structure):
    _fields_ = [
        ("frames_received", ctypes.c_uint64),
        ("frames_dropped_queue_full", ctypes.c_uint64),
        ("malformed_or_unsupported_frames", ctypes.c_uint64),
    ]


SessionHandle = ctypes.c_void_p
IrStreamHandle = ctypes.c_void_p
IrFrameSnapshotHandle = ctypes.c_void_p
IrImageMetadataHandle = ctypes.c_void_p
IrImageMetadataEventHandle = ctypes.c_void_p
IrC2Handle = ctypes.c_void_p
IrModeRequestHandle = ctypes.c_void_p
IrReturnRequestHandle = ctypes.c_void_p
IrChannelCommsRequestHandle = ctypes.c_void_p
IrChannelCapabilityHandle = ctypes.c_void_p
IrCapabilityListHandle = ctypes.c_void_p
# Task 032B1: private raw weak common Channel view (ams_mel_ir_channel *).
# No public Python Channel API uses it yet.
IrChannelHandle = ctypes.c_void_p
IrC2MetadataHandle = ctypes.c_void_p
IrC2MetadataEventHandle = ctypes.c_void_p
IrHealthHandle = ctypes.c_void_p
IrHealthMetadataHandle = ctypes.c_void_p
IrHealthMetadataEventHandle = ctypes.c_void_p
IrNavigationRequestHandle = ctypes.c_void_p
IrInstrumentationHandle = ctypes.c_void_p
IrInstrumentationRequestHandle = ctypes.c_void_p
IrInstrumentationMetadataHandle = ctypes.c_void_p
IrInstrumentationMetadataEventHandle = ctypes.c_void_p
# Track channel ownership/lifecycle foundation, the @RequiredIfTrack
# IRSTTrackReport callback, and the @RequiredIfTrackUpdate TrackDataUpdate send.
IrTrackHandle = ctypes.c_void_p
IrTrackMetadataHandle = ctypes.c_void_p
IrTrackMetadataEventHandle = ctypes.c_void_p
IrTrackUpdateRequestHandle = ctypes.c_void_p
# A deliberately distinct handle for the @Optional SystemTrackDataResponse
# request family.
IrTrackSystemResponseRequestHandle = ctypes.c_void_p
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

AMS_MEL_IR_TIGHT_U8 = 1
AMS_MEL_IR_TIGHT_U16 = 2
AMS_MEL_IR_ORDER_LITTLE = 1
AMS_MEL_IR_ORDER_BIG = 2
AMS_MEL_IR_ALIGN_FULL = 0
AMS_MEL_IR_ALIGN_LSB = 1
AMS_MEL_IR_ALIGN_MSB = 2


class IrAcquisitionV1(ctypes.Structure):
    _fields_ = [(name, ctypes.c_uint32) for name in ("profile", "bit_depth", "byte_order", "alignment")]


class IrRepresentationV1(ctypes.Structure):
    _fields_ = [("admitted", IrAcquisitionV1), ("row_pitch_bytes", ctypes.c_size_t)]


ams_mel_ir_stream_open = _LIBRARY.ams_mel_ir_stream_open
ams_mel_ir_stream_open.argtypes = [
    SessionHandle,
    ctypes.POINTER(IrStreamConfigV1),
    ctypes.POINTER(IrStreamHandle),
    CharPointer,
    ctypes.c_size_t,
    SizePointer,
]
ams_mel_ir_stream_open.restype = ctypes.c_int32
ams_mel_ir_stream_open_v2 = _LIBRARY.ams_mel_ir_stream_open_v2
ams_mel_ir_stream_open_v2.argtypes = [
    SessionHandle,
    ctypes.POINTER(IrStreamConfigV1),
    ctypes.POINTER(IrAcquisitionV1),
    ctypes.POINTER(IrStreamHandle),
    CharPointer,
    ctypes.c_size_t,
    SizePointer,
]
ams_mel_ir_stream_open_v2.restype = ctypes.c_int32

# ctypes has no const-qualified pointer type; both inputs are borrowed/read-only.
ams_mel_ir_image_control_open = _LIBRARY.ams_mel_ir_image_control_open
ams_mel_ir_image_control_open.argtypes = [
    SessionHandle,
    ctypes.POINTER(IrImageControlConfigV1),
    ctypes.POINTER(IrStreamHandle),
    CharPointer,
    ctypes.c_size_t,
    SizePointer,
]
ams_mel_ir_image_control_open.restype = ctypes.c_int32

ams_mel_ir_stream_start = _LIBRARY.ams_mel_ir_stream_start
ams_mel_ir_stream_start.argtypes = [
    IrStreamHandle,
    CharPointer,
    ctypes.c_size_t,
    SizePointer,
]
ams_mel_ir_stream_start.restype = ctypes.c_int32

ams_mel_ir_stream_receive = _LIBRARY.ams_mel_ir_stream_receive
ams_mel_ir_stream_receive.argtypes = [
    IrStreamHandle,
    ctypes.c_uint32,
    ctypes.POINTER(IrFrameV1),
    CharPointer,
    ctypes.c_size_t,
    SizePointer,
]
ams_mel_ir_stream_receive.restype = ctypes.c_int32
ams_mel_ir_stream_get_capabilities = _LIBRARY.ams_mel_ir_stream_get_capabilities
ams_mel_ir_stream_get_capabilities.argtypes = [IrStreamHandle,ctypes.POINTER(IrChannelCapabilityHandle),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_stream_get_capabilities.restype = ctypes.c_int32
ams_mel_ir_image_metadata_open = _LIBRARY.ams_mel_ir_image_metadata_open
ams_mel_ir_image_metadata_open.argtypes = [IrStreamHandle,ctypes.c_size_t,ctypes.POINTER(IrImageMetadataHandle),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_image_metadata_open.restype = ctypes.c_int32
ams_mel_ir_image_metadata_receive = _LIBRARY.ams_mel_ir_image_metadata_receive
ams_mel_ir_image_metadata_receive.argtypes = [IrImageMetadataHandle,ctypes.c_uint32,ctypes.POINTER(IrImageMetadataEventHandle),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_image_metadata_receive.restype = ctypes.c_int32
ams_mel_ir_image_metadata_get_counters = _LIBRARY.ams_mel_ir_image_metadata_get_counters
ams_mel_ir_image_metadata_get_counters.argtypes = [IrImageMetadataHandle,ctypes.POINTER(IrC2MetadataCountersV1),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_image_metadata_get_counters.restype = ctypes.c_int32
ams_mel_ir_image_metadata_close = _LIBRARY.ams_mel_ir_image_metadata_close
ams_mel_ir_image_metadata_close.argtypes = [ctypes.POINTER(IrImageMetadataHandle),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_image_metadata_close.restype = ctypes.c_int32
ams_mel_ir_image_metadata_event_view = _LIBRARY.ams_mel_ir_image_metadata_event_view
ams_mel_ir_image_metadata_event_view.argtypes = [IrImageMetadataEventHandle,ctypes.POINTER(ctypes.POINTER(IrImageMetadataEventV1)),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_image_metadata_event_view.restype = ctypes.c_int32
ams_mel_ir_image_metadata_event_close = _LIBRARY.ams_mel_ir_image_metadata_event_close
ams_mel_ir_image_metadata_event_close.argtypes = [ctypes.POINTER(IrImageMetadataEventHandle),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_image_metadata_event_close.restype = ctypes.c_int32

ams_mel_ir_stream_submit_navigation_report = _LIBRARY.ams_mel_ir_stream_submit_navigation_report
ams_mel_ir_stream_submit_navigation_report.argtypes = [IrStreamHandle,ctypes.POINTER(NavigationReportV1),ctypes.POINTER(IrNavigationRequestHandle),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_stream_submit_navigation_report.restype = ctypes.c_int32

ams_mel_ir_navigation_request_wait = _LIBRARY.ams_mel_ir_navigation_request_wait
ams_mel_ir_navigation_request_wait.argtypes = [IrNavigationRequestHandle,ctypes.c_uint32,ctypes.POINTER(IrNavigationResultV1),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_navigation_request_wait.restype = ctypes.c_int32

ams_mel_ir_navigation_request_close = _LIBRARY.ams_mel_ir_navigation_request_close
ams_mel_ir_navigation_request_close.argtypes = [ctypes.POINTER(IrNavigationRequestHandle),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_navigation_request_close.restype = ctypes.c_int32
ams_mel_ir_stream_receive_snapshot = _LIBRARY.ams_mel_ir_stream_receive_snapshot
ams_mel_ir_stream_receive_snapshot.argtypes = [IrStreamHandle,ctypes.c_uint32,ctypes.POINTER(IrFrameSnapshotHandle),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_stream_receive_snapshot.restype = ctypes.c_int32
ams_mel_ir_stream_receive_snapshot_v2 = _LIBRARY.ams_mel_ir_stream_receive_snapshot_v2
ams_mel_ir_stream_receive_snapshot_v2.argtypes = [IrStreamHandle,ctypes.c_uint32,ctypes.POINTER(IrFrameSnapshotHandle),ctypes.POINTER(IrRepresentationV1),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_stream_receive_snapshot_v2.restype = ctypes.c_int32
ams_mel_ir_frame_snapshot_view = _LIBRARY.ams_mel_ir_frame_snapshot_view
ams_mel_ir_frame_snapshot_view.argtypes = [IrFrameSnapshotHandle,ctypes.POINTER(ctypes.POINTER(IrFrameSnapshotV1)),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_frame_snapshot_view.restype = ctypes.c_int32
ams_mel_ir_frame_snapshot_close = _LIBRARY.ams_mel_ir_frame_snapshot_close
ams_mel_ir_frame_snapshot_close.argtypes = [ctypes.POINTER(IrFrameSnapshotHandle),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_frame_snapshot_close.restype = ctypes.c_int32

ams_mel_ir_stream_get_counters = _LIBRARY.ams_mel_ir_stream_get_counters
ams_mel_ir_stream_get_counters.argtypes = [
    IrStreamHandle,
    ctypes.POINTER(IrStreamCountersV1),
    CharPointer,
    ctypes.c_size_t,
    SizePointer,
]
ams_mel_ir_stream_get_counters.restype = ctypes.c_int32

ams_mel_ir_stream_stop = _LIBRARY.ams_mel_ir_stream_stop
ams_mel_ir_stream_stop.argtypes = [
    IrStreamHandle,
    CharPointer,
    ctypes.c_size_t,
    SizePointer,
]
ams_mel_ir_stream_stop.restype = ctypes.c_int32

ams_mel_ir_stream_close = _LIBRARY.ams_mel_ir_stream_close
ams_mel_ir_stream_close.argtypes = [
    ctypes.POINTER(IrStreamHandle),
    CharPointer,
    ctypes.c_size_t,
    SizePointer,
]
ams_mel_ir_stream_close.restype = ctypes.c_int32

ams_mel_ir_c2_open = _LIBRARY.ams_mel_ir_c2_open
ams_mel_ir_c2_open.argtypes = [
    SessionHandle,
    ctypes.POINTER(IrC2ConfigV1),
    ctypes.POINTER(IrC2Handle),
    CharPointer,
    ctypes.c_size_t,
    SizePointer,
]
ams_mel_ir_c2_open.restype = ctypes.c_int32

ams_mel_ir_c2_enable = _LIBRARY.ams_mel_ir_c2_enable
ams_mel_ir_c2_enable.argtypes = [
    IrC2Handle,
    CharPointer,
    ctypes.c_size_t,
    SizePointer,
]
ams_mel_ir_c2_enable.restype = ctypes.c_int32

ams_mel_ir_c2_submit_operate = _LIBRARY.ams_mel_ir_c2_submit_operate
ams_mel_ir_c2_submit_operate.argtypes = [
    IrC2Handle,
    ctypes.c_uint32,
    ctypes.POINTER(IrModeRequestHandle),
    CharPointer,
    ctypes.c_size_t,
    SizePointer,
]
ams_mel_ir_c2_submit_operate.restype = ctypes.c_int32

ams_mel_ir_c2_submit_mode = _LIBRARY.ams_mel_ir_c2_submit_mode
ams_mel_ir_c2_submit_mode.argtypes = [IrC2Handle, ctypes.POINTER(IrModeCommandV1),
    ctypes.POINTER(IrModeRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_c2_submit_mode.restype = ctypes.c_int32

ams_mel_ir_mode_request_wait = _LIBRARY.ams_mel_ir_mode_request_wait
ams_mel_ir_mode_request_wait.argtypes = [
    IrModeRequestHandle,
    ctypes.c_uint32,
    ctypes.POINTER(IrModeResultV1),
    CharPointer,
    ctypes.c_size_t,
    SizePointer,
]
ams_mel_ir_mode_request_wait.restype = ctypes.c_int32

ams_mel_ir_mode_request_close = _LIBRARY.ams_mel_ir_mode_request_close
ams_mel_ir_mode_request_close.argtypes = [
    ctypes.POINTER(IrModeRequestHandle),
    CharPointer,
    ctypes.c_size_t,
    SizePointer,
]
ams_mel_ir_mode_request_close.restype = ctypes.c_int32

ams_mel_ir_c2_submit_bit_noop = _LIBRARY.ams_mel_ir_c2_submit_bit_noop
ams_mel_ir_c2_submit_bit_noop.argtypes = [
    IrC2Handle,
    ctypes.c_uint32,
    ctypes.POINTER(IrReturnRequestHandle),
    CharPointer,
    ctypes.c_size_t,
    SizePointer,
]
ams_mel_ir_c2_submit_bit_noop.restype = ctypes.c_int32

ams_mel_ir_c2_submit_bit = _LIBRARY.ams_mel_ir_c2_submit_bit
ams_mel_ir_c2_submit_bit.argtypes = [IrC2Handle, ctypes.POINTER(IrBitCommandV1),
    ctypes.POINTER(IrReturnRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_c2_submit_bit.restype = ctypes.c_int32
ams_mel_ir_c2_submit_config_set = _LIBRARY.ams_mel_ir_c2_submit_config_set
ams_mel_ir_c2_submit_config_set.argtypes = [IrC2Handle,
    ctypes.POINTER(IrConfigSetCommandV1), ctypes.POINTER(IrReturnRequestHandle),
    CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_c2_submit_config_set.restype = ctypes.c_int32
ams_mel_ir_c2_send_keepalive = _LIBRARY.ams_mel_ir_c2_send_keepalive
ams_mel_ir_c2_send_keepalive.argtypes = [IrC2Handle,ctypes.POINTER(IrReturnRequestHandle),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_c2_send_keepalive.restype = ctypes.c_int32
ams_mel_ir_c2_submit_comms_test = _LIBRARY.ams_mel_ir_c2_submit_comms_test
ams_mel_ir_c2_submit_comms_test.argtypes = [IrC2Handle,ctypes.POINTER(IrChannelCommsTestRequestV1),ctypes.POINTER(IrChannelCommsRequestHandle),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_c2_submit_comms_test.restype = ctypes.c_int32
ams_mel_ir_channel_comms_request_wait = _LIBRARY.ams_mel_ir_channel_comms_request_wait
ams_mel_ir_channel_comms_request_wait.argtypes = [IrChannelCommsRequestHandle,ctypes.c_uint32,ctypes.POINTER(IrChannelCommsTestResultV1),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_channel_comms_request_wait.restype = ctypes.c_int32
ams_mel_ir_channel_comms_request_close = _LIBRARY.ams_mel_ir_channel_comms_request_close
ams_mel_ir_channel_comms_request_close.argtypes = [ctypes.POINTER(IrChannelCommsRequestHandle),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_channel_comms_request_close.restype = ctypes.c_int32
ams_mel_ir_c2_get_capabilities = _LIBRARY.ams_mel_ir_c2_get_capabilities
ams_mel_ir_c2_get_capabilities.argtypes = [IrC2Handle,ctypes.POINTER(IrChannelCapabilityHandle),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_c2_get_capabilities.restype = ctypes.c_int32
ams_mel_ir_capability_list_create = _LIBRARY.ams_mel_ir_capability_list_create
ams_mel_ir_capability_list_create.argtypes = [SessionHandle, ctypes.POINTER(IrCapabilityListHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_capability_list_create.restype = ctypes.c_int32
ams_mel_ir_capability_list_count = _LIBRARY.ams_mel_ir_capability_list_count
ams_mel_ir_capability_list_count.argtypes = [IrCapabilityListHandle, SizePointer, CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_capability_list_count.restype = ctypes.c_int32
ams_mel_ir_capability_list_get = _LIBRARY.ams_mel_ir_capability_list_get
ams_mel_ir_capability_list_get.argtypes = [IrCapabilityListHandle, ctypes.c_size_t, ctypes.POINTER(IrChannelCapabilityHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_capability_list_get.restype = ctypes.c_int32
ams_mel_ir_capability_list_close = _LIBRARY.ams_mel_ir_capability_list_close
ams_mel_ir_capability_list_close.argtypes = [ctypes.POINTER(IrCapabilityListHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_capability_list_close.restype = ctypes.c_int32
ams_mel_ir_channel_capability_view = _LIBRARY.ams_mel_ir_channel_capability_view
ams_mel_ir_channel_capability_view.argtypes = [IrChannelCapabilityHandle,ctypes.POINTER(ctypes.POINTER(IrChannelCapabilityV1)),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_channel_capability_view.restype = ctypes.c_int32
ams_mel_ir_channel_capability_close = _LIBRARY.ams_mel_ir_channel_capability_close
ams_mel_ir_channel_capability_close.argtypes = [ctypes.POINTER(IrChannelCapabilityHandle),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_channel_capability_close.restype = ctypes.c_int32

ams_mel_ir_return_request_wait = _LIBRARY.ams_mel_ir_return_request_wait
ams_mel_ir_return_request_wait.argtypes = [
    IrReturnRequestHandle,
    ctypes.c_uint32,
    ctypes.POINTER(IrReturnResultV1),
    CharPointer,
    ctypes.c_size_t,
    SizePointer,
]
ams_mel_ir_return_request_wait.restype = ctypes.c_int32

ams_mel_ir_return_request_close = _LIBRARY.ams_mel_ir_return_request_close
ams_mel_ir_return_request_close.argtypes = [
    ctypes.POINTER(IrReturnRequestHandle),
    CharPointer,
    ctypes.c_size_t,
    SizePointer,
]
ams_mel_ir_return_request_close.restype = ctypes.c_int32

ams_mel_ir_c2_close = _LIBRARY.ams_mel_ir_c2_close
ams_mel_ir_c2_close.argtypes = [
    ctypes.POINTER(IrC2Handle),
    CharPointer,
    ctypes.c_size_t,
    SizePointer,
]
ams_mel_ir_c2_close.restype = ctypes.c_int32

ams_mel_ir_c2_metadata_open = _LIBRARY.ams_mel_ir_c2_metadata_open
ams_mel_ir_c2_metadata_open.argtypes = [IrC2Handle,ctypes.c_size_t,ctypes.POINTER(IrC2MetadataHandle),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_c2_metadata_open.restype = ctypes.c_int32
ams_mel_ir_c2_metadata_register_comms_test = _LIBRARY.ams_mel_ir_c2_metadata_register_comms_test
ams_mel_ir_c2_metadata_register_comms_test.argtypes = [IrC2MetadataHandle,CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_c2_metadata_register_comms_test.restype = ctypes.c_int32
ams_mel_ir_c2_metadata_receive = _LIBRARY.ams_mel_ir_c2_metadata_receive
ams_mel_ir_c2_metadata_receive.argtypes = [IrC2MetadataHandle,ctypes.c_uint32,ctypes.POINTER(IrC2MetadataEventHandle),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_c2_metadata_receive.restype = ctypes.c_int32
ams_mel_ir_c2_metadata_get_counters = _LIBRARY.ams_mel_ir_c2_metadata_get_counters
ams_mel_ir_c2_metadata_get_counters.argtypes = [IrC2MetadataHandle,ctypes.POINTER(IrC2MetadataCountersV1),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_c2_metadata_get_counters.restype = ctypes.c_int32
ams_mel_ir_c2_metadata_close = _LIBRARY.ams_mel_ir_c2_metadata_close
ams_mel_ir_c2_metadata_close.argtypes = [ctypes.POINTER(IrC2MetadataHandle),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_c2_metadata_close.restype = ctypes.c_int32
ams_mel_ir_c2_metadata_event_view = _LIBRARY.ams_mel_ir_c2_metadata_event_view
ams_mel_ir_c2_metadata_event_view.argtypes = [IrC2MetadataEventHandle,ctypes.POINTER(ctypes.POINTER(IrC2MetadataEventV1)),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_c2_metadata_event_view.restype = ctypes.c_int32
ams_mel_ir_c2_metadata_event_close = _LIBRARY.ams_mel_ir_c2_metadata_event_close
ams_mel_ir_c2_metadata_event_close.argtypes = [ctypes.POINTER(IrC2MetadataEventHandle),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_c2_metadata_event_close.restype = ctypes.c_int32

ams_mel_ir_health_open = _LIBRARY.ams_mel_ir_health_open
ams_mel_ir_health_open.argtypes = [SessionHandle, ctypes.POINTER(IrHealthConfigV1), ctypes.POINTER(IrHealthHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_health_open.restype = ctypes.c_int32
ams_mel_ir_health_enable = _LIBRARY.ams_mel_ir_health_enable
ams_mel_ir_health_enable.argtypes = [IrHealthHandle, CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_health_enable.restype = ctypes.c_int32
ams_mel_ir_health_get_capabilities = _LIBRARY.ams_mel_ir_health_get_capabilities
ams_mel_ir_health_get_capabilities.argtypes = [IrHealthHandle, ctypes.POINTER(IrChannelCapabilityHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_health_get_capabilities.restype = ctypes.c_int32
ams_mel_ir_health_close = _LIBRARY.ams_mel_ir_health_close
ams_mel_ir_health_close.argtypes = [ctypes.POINTER(IrHealthHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_health_close.restype = ctypes.c_int32
ams_mel_ir_health_metadata_open = _LIBRARY.ams_mel_ir_health_metadata_open
ams_mel_ir_health_metadata_open.argtypes = [IrHealthHandle, ctypes.c_size_t, ctypes.POINTER(IrHealthMetadataHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_health_metadata_open.restype = ctypes.c_int32
ams_mel_ir_health_metadata_receive = _LIBRARY.ams_mel_ir_health_metadata_receive
ams_mel_ir_health_metadata_receive.argtypes = [IrHealthMetadataHandle, ctypes.c_uint32, ctypes.POINTER(IrHealthMetadataEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_health_metadata_receive.restype = ctypes.c_int32
ams_mel_ir_health_metadata_get_counters = _LIBRARY.ams_mel_ir_health_metadata_get_counters
ams_mel_ir_health_metadata_get_counters.argtypes = [IrHealthMetadataHandle, ctypes.POINTER(IrC2MetadataCountersV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_health_metadata_get_counters.restype = ctypes.c_int32
ams_mel_ir_health_metadata_close = _LIBRARY.ams_mel_ir_health_metadata_close
ams_mel_ir_health_metadata_close.argtypes = [ctypes.POINTER(IrHealthMetadataHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_health_metadata_close.restype = ctypes.c_int32
ams_mel_ir_health_metadata_event_view = _LIBRARY.ams_mel_ir_health_metadata_event_view
ams_mel_ir_health_metadata_event_view.argtypes = [IrHealthMetadataEventHandle, ctypes.POINTER(ctypes.POINTER(IrHealthMetadataEventV1)), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_health_metadata_event_view.restype = ctypes.c_int32
ams_mel_ir_health_metadata_event_close = _LIBRARY.ams_mel_ir_health_metadata_event_close
ams_mel_ir_health_metadata_event_close.argtypes = [ctypes.POINTER(IrHealthMetadataEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_health_metadata_event_close.restype = ctypes.c_int32
# IRMEL-ADA-002 private raw mirror of opt-in NUC_TempData reception; no public Python API.
class IrPixelValueV1(ctypes.Structure): _fields_ = [("kind", ctypes.c_uint32), ("value", ctypes.c_uint32)]
class IrTempPointV1(ctypes.Structure): _fields_ = [("timestamp_ns", ctypes.c_int64), ("frame_band", IrBandInfoV1), ("pixel_value", IrPixelValueV1), ("temperature_k", ctypes.c_double), ("point_type", ctypes.c_uint32)]
class IrTempPointSpanV1(ctypes.Structure): _fields_ = [("data", ctypes.POINTER(IrTempPointV1)), ("size", ctypes.c_size_t)]
class IrNucTempDataEventV1(ctypes.Structure): _fields_ = [("temp_points", IrTempPointSpanV1)]
IrNucMetadataHandle = ctypes.c_void_p
IrNucEventHandle = ctypes.c_void_p
ams_mel_ir_image_nuc_open = _LIBRARY.ams_mel_ir_image_nuc_open
ams_mel_ir_image_nuc_open.argtypes = [IrStreamHandle, ctypes.c_size_t, ctypes.POINTER(IrNucMetadataHandle), ctypes.POINTER(ctypes.c_uint32), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_image_nuc_open.restype = ctypes.c_int32
ams_mel_ir_health_nuc_open = _LIBRARY.ams_mel_ir_health_nuc_open
ams_mel_ir_health_nuc_open.argtypes = [IrHealthHandle, ctypes.c_size_t, ctypes.POINTER(IrNucMetadataHandle), ctypes.POINTER(ctypes.c_uint32), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_health_nuc_open.restype = ctypes.c_int32
ams_mel_ir_nuc_receive = _LIBRARY.ams_mel_ir_nuc_receive
ams_mel_ir_nuc_receive.argtypes = [IrNucMetadataHandle, ctypes.c_uint32, ctypes.POINTER(IrNucEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_nuc_receive.restype = ctypes.c_int32
ams_mel_ir_nuc_get_counters = _LIBRARY.ams_mel_ir_nuc_get_counters
ams_mel_ir_nuc_get_counters.argtypes = [IrNucMetadataHandle, ctypes.POINTER(IrC2MetadataCountersV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_nuc_get_counters.restype = ctypes.c_int32
ams_mel_ir_nuc_close = _LIBRARY.ams_mel_ir_nuc_close
ams_mel_ir_nuc_close.argtypes = [ctypes.POINTER(IrNucMetadataHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_nuc_close.restype = ctypes.c_int32
ams_mel_ir_nuc_event_view = _LIBRARY.ams_mel_ir_nuc_event_view
ams_mel_ir_nuc_event_view.argtypes = [IrNucEventHandle, ctypes.POINTER(ctypes.POINTER(IrNucTempDataEventV1)), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_nuc_event_view.restype = ctypes.c_int32
ams_mel_ir_nuc_event_close = _LIBRARY.ams_mel_ir_nuc_event_close
ams_mel_ir_nuc_event_close.argtypes = [ctypes.POINTER(IrNucEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_nuc_event_close.restype = ctypes.c_int32
# IRMEL-ADA-009 private raw mirror of opt-in Image OpticalDistortionMap
# reception; deliberately no safe Python ODM API. Reuses IrRowColV1.
class IrForwardRightDownV1(ctypes.Structure): _fields_ = [("forward", ctypes.c_double), ("right", ctypes.c_double), ("down", ctypes.c_double)]
class IrForwardRightDownSpanV1(ctypes.Structure): _fields_ = [("data", ctypes.POINTER(IrForwardRightDownV1)), ("size", ctypes.c_size_t)]
class IrRowColSpanV1(ctypes.Structure): _fields_ = [("data", ctypes.POINTER(IrRowColV1)), ("size", ctypes.c_size_t)]
class IrOpticalDistortionMapV1(ctypes.Structure): _fields_ = [("width", ctypes.c_uint32), ("height", ctypes.c_uint32), ("right_size", ctypes.c_uint32), ("down_size", ctypes.c_uint32), ("pixels_per_odm", ctypes.c_uint32), ("right_min", ctypes.c_double), ("right_max", ctypes.c_double), ("down_min", ctypes.c_double), ("down_max", ctypes.c_double), ("frd", IrForwardRightDownSpanV1), ("row_col", IrRowColSpanV1)]
IrImageOdmMetadataHandle = ctypes.c_void_p
IrImageOdmEventHandle = ctypes.c_void_p
ams_mel_ir_image_odm_open = _LIBRARY.ams_mel_ir_image_odm_open
ams_mel_ir_image_odm_open.argtypes = [IrStreamHandle, ctypes.c_size_t, ctypes.POINTER(IrImageOdmMetadataHandle), ctypes.POINTER(ctypes.c_uint32), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_image_odm_open.restype = ctypes.c_int32
ams_mel_ir_image_odm_receive = _LIBRARY.ams_mel_ir_image_odm_receive
ams_mel_ir_image_odm_receive.argtypes = [IrImageOdmMetadataHandle, ctypes.c_uint32, ctypes.POINTER(IrImageOdmEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_image_odm_receive.restype = ctypes.c_int32
ams_mel_ir_image_odm_get_counters = _LIBRARY.ams_mel_ir_image_odm_get_counters
ams_mel_ir_image_odm_get_counters.argtypes = [IrImageOdmMetadataHandle, ctypes.POINTER(IrC2MetadataCountersV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_image_odm_get_counters.restype = ctypes.c_int32
ams_mel_ir_image_odm_close = _LIBRARY.ams_mel_ir_image_odm_close
ams_mel_ir_image_odm_close.argtypes = [ctypes.POINTER(IrImageOdmMetadataHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_image_odm_close.restype = ctypes.c_int32
ams_mel_ir_image_odm_event_view = _LIBRARY.ams_mel_ir_image_odm_event_view
ams_mel_ir_image_odm_event_view.argtypes = [IrImageOdmEventHandle, ctypes.POINTER(ctypes.POINTER(IrOpticalDistortionMapV1)), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_image_odm_event_view.restype = ctypes.c_int32
ams_mel_ir_image_odm_event_close = _LIBRARY.ams_mel_ir_image_odm_event_close
ams_mel_ir_image_odm_event_close.argtypes = [ctypes.POINTER(IrImageOdmEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_image_odm_event_close.restype = ctypes.c_int32
# IRMEL-ADA-010 private raw mirror of opt-in Image LineOfSightQuaternion
# reception; deliberately no safe Python quaternion API. Reuses the canonical
# IrQuaternionV1 and IrForwardRightDownV1 mirrors.
class IrLineOfSightQuaternionV1(ctypes.Structure): _fields_ = [("system_time_ns", ctypes.c_int64), ("q_xyzw", IrQuaternionV1), ("pqr_rps", IrForwardRightDownV1)]
IrImageLosQuaternionMetadataHandle = ctypes.c_void_p
IrImageLosQuaternionEventHandle = ctypes.c_void_p
ams_mel_ir_image_los_quaternion_open = _LIBRARY.ams_mel_ir_image_los_quaternion_open
ams_mel_ir_image_los_quaternion_open.argtypes = [IrStreamHandle, ctypes.c_size_t, ctypes.POINTER(IrImageLosQuaternionMetadataHandle), ctypes.POINTER(ctypes.c_uint32), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_image_los_quaternion_open.restype = ctypes.c_int32
ams_mel_ir_image_los_quaternion_receive = _LIBRARY.ams_mel_ir_image_los_quaternion_receive
ams_mel_ir_image_los_quaternion_receive.argtypes = [IrImageLosQuaternionMetadataHandle, ctypes.c_uint32, ctypes.POINTER(IrImageLosQuaternionEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_image_los_quaternion_receive.restype = ctypes.c_int32
ams_mel_ir_image_los_quaternion_get_counters = _LIBRARY.ams_mel_ir_image_los_quaternion_get_counters
ams_mel_ir_image_los_quaternion_get_counters.argtypes = [IrImageLosQuaternionMetadataHandle, ctypes.POINTER(IrC2MetadataCountersV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_image_los_quaternion_get_counters.restype = ctypes.c_int32
ams_mel_ir_image_los_quaternion_close = _LIBRARY.ams_mel_ir_image_los_quaternion_close
ams_mel_ir_image_los_quaternion_close.argtypes = [ctypes.POINTER(IrImageLosQuaternionMetadataHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_image_los_quaternion_close.restype = ctypes.c_int32
ams_mel_ir_image_los_quaternion_event_view = _LIBRARY.ams_mel_ir_image_los_quaternion_event_view
ams_mel_ir_image_los_quaternion_event_view.argtypes = [IrImageLosQuaternionEventHandle, ctypes.POINTER(ctypes.POINTER(IrLineOfSightQuaternionV1)), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_image_los_quaternion_event_view.restype = ctypes.c_int32
ams_mel_ir_image_los_quaternion_event_close = _LIBRARY.ams_mel_ir_image_los_quaternion_event_close
ams_mel_ir_image_los_quaternion_event_close.argtypes = [ctypes.POINTER(IrImageLosQuaternionEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_image_los_quaternion_event_close.restype = ctypes.c_int32
# IRMEL-ADA-003 private raw mirror of C2/Image CameraCommand and opt-in Image
# CameraCommandResp reception; no public Python API.
AMS_MEL_IR_SCAN_DIR_NEG_TO_POS_AZ = 0
AMS_MEL_IR_SCAN_DIR_POS_TO_NEG_AZ = 1
class IrCameraCommandV1(ctypes.Structure): _fields_ = [("command_id", ctypes.c_uint32), ("system_time_ns", ctypes.c_int64), ("image_type", ctypes.c_uint32), ("width", ctypes.c_uint32), ("height", ctypes.c_uint32), ("frame_rate_hz", ctypes.c_uint32), ("integration_time_ns", ctypes.c_int64), ("row_offset", ctypes.c_uint32), ("column_offset", ctypes.c_uint32), ("direction", ctypes.c_uint32), ("number_of_stages", ctypes.c_uint32)]
class IrCameraCommandResponseV1(ctypes.Structure): _fields_ = [("command_id", ctypes.c_uint32), ("size", ctypes.c_uint32), ("timestamp_ns", ctypes.c_int64), ("command_success", ctypes.c_uint32)]
class IrCameraCommandResultV1(ctypes.Structure): _fields_ = [("response", IrCameraCommandResponseV1), ("error_code", ctypes.c_uint32)]
IrCameraCommandRequestHandle = ctypes.c_void_p
IrCameraResponseMetadataHandle = ctypes.c_void_p
IrCameraResponseEventHandle = ctypes.c_void_p
ams_mel_ir_c2_submit_camera_command = _LIBRARY.ams_mel_ir_c2_submit_camera_command
ams_mel_ir_c2_submit_camera_command.argtypes = [IrC2Handle, ctypes.POINTER(IrCameraCommandV1), ctypes.POINTER(IrCameraCommandRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_c2_submit_camera_command.restype = ctypes.c_int32
ams_mel_ir_stream_submit_camera_command = _LIBRARY.ams_mel_ir_stream_submit_camera_command
ams_mel_ir_stream_submit_camera_command.argtypes = [IrStreamHandle, ctypes.POINTER(IrCameraCommandV1), ctypes.POINTER(IrCameraCommandRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_stream_submit_camera_command.restype = ctypes.c_int32
ams_mel_ir_camera_command_request_wait = _LIBRARY.ams_mel_ir_camera_command_request_wait
ams_mel_ir_camera_command_request_wait.argtypes = [IrCameraCommandRequestHandle, ctypes.c_uint32, ctypes.POINTER(IrCameraCommandResultV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_camera_command_request_wait.restype = ctypes.c_int32
ams_mel_ir_camera_command_request_close = _LIBRARY.ams_mel_ir_camera_command_request_close
ams_mel_ir_camera_command_request_close.argtypes = [ctypes.POINTER(IrCameraCommandRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_camera_command_request_close.restype = ctypes.c_int32
ams_mel_ir_image_camera_response_open = _LIBRARY.ams_mel_ir_image_camera_response_open
ams_mel_ir_image_camera_response_open.argtypes = [IrStreamHandle, ctypes.c_size_t, ctypes.POINTER(IrCameraResponseMetadataHandle), ctypes.POINTER(ctypes.c_uint32), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_image_camera_response_open.restype = ctypes.c_int32
ams_mel_ir_camera_response_receive = _LIBRARY.ams_mel_ir_camera_response_receive
ams_mel_ir_camera_response_receive.argtypes = [IrCameraResponseMetadataHandle, ctypes.c_uint32, ctypes.POINTER(IrCameraResponseEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_camera_response_receive.restype = ctypes.c_int32
ams_mel_ir_camera_response_get_counters = _LIBRARY.ams_mel_ir_camera_response_get_counters
ams_mel_ir_camera_response_get_counters.argtypes = [IrCameraResponseMetadataHandle, ctypes.POINTER(IrC2MetadataCountersV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_camera_response_get_counters.restype = ctypes.c_int32
ams_mel_ir_camera_response_close = _LIBRARY.ams_mel_ir_camera_response_close
ams_mel_ir_camera_response_close.argtypes = [ctypes.POINTER(IrCameraResponseMetadataHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_camera_response_close.restype = ctypes.c_int32
ams_mel_ir_camera_response_event_view = _LIBRARY.ams_mel_ir_camera_response_event_view
ams_mel_ir_camera_response_event_view.argtypes = [IrCameraResponseEventHandle, ctypes.POINTER(ctypes.POINTER(IrCameraCommandResponseV1)), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_camera_response_event_view.restype = ctypes.c_int32
ams_mel_ir_camera_response_event_close = _LIBRARY.ams_mel_ir_camera_response_event_close
ams_mel_ir_camera_response_event_close.argtypes = [ctypes.POINTER(IrCameraResponseEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_camera_response_event_close.restype = ctypes.c_int32
# IRMEL-ADA-004 private raw mirror of C2 CameraProtectCmd and opt-in C2
# CameraProtectCmdResp reception; no public Python API.
AMS_MEL_IR_CAMERA_PROTECT_OK = 0
AMS_MEL_IR_CAMERA_PROTECT_UNAVAILABLE = 1
AMS_MEL_IR_CAMERA_PROTECT_UNSUPPORTED = 2
class IrCameraProtectCommandV1(ctypes.Structure): _fields_ = [("command_id", ctypes.c_uint32), ("response_time_ns", ctypes.c_int64), ("protect_flag", ctypes.c_uint32)]
class IrCameraProtectResponseV1(ctypes.Structure): _fields_ = [("command_id", ctypes.c_uint32), ("response_time_ns", ctypes.c_int64), ("command_response", ctypes.c_uint32)]
class IrCameraProtectResultV1(ctypes.Structure): _fields_ = [("response", IrCameraProtectResponseV1), ("error_code", ctypes.c_uint32)]
IrCameraProtectRequestHandle = ctypes.c_void_p
IrCameraProtectMetadataHandle = ctypes.c_void_p
IrCameraProtectEventHandle = ctypes.c_void_p
ams_mel_ir_c2_submit_camera_protect = _LIBRARY.ams_mel_ir_c2_submit_camera_protect
ams_mel_ir_c2_submit_camera_protect.argtypes = [IrC2Handle, ctypes.POINTER(IrCameraProtectCommandV1), ctypes.POINTER(IrCameraProtectRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_c2_submit_camera_protect.restype = ctypes.c_int32
ams_mel_ir_camera_protect_request_wait = _LIBRARY.ams_mel_ir_camera_protect_request_wait
ams_mel_ir_camera_protect_request_wait.argtypes = [IrCameraProtectRequestHandle, ctypes.c_uint32, ctypes.POINTER(IrCameraProtectResultV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_camera_protect_request_wait.restype = ctypes.c_int32
ams_mel_ir_camera_protect_request_close = _LIBRARY.ams_mel_ir_camera_protect_request_close
ams_mel_ir_camera_protect_request_close.argtypes = [ctypes.POINTER(IrCameraProtectRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_camera_protect_request_close.restype = ctypes.c_int32
ams_mel_ir_c2_camera_protect_open = _LIBRARY.ams_mel_ir_c2_camera_protect_open
ams_mel_ir_c2_camera_protect_open.argtypes = [IrC2Handle, ctypes.c_size_t, ctypes.POINTER(IrCameraProtectMetadataHandle), ctypes.POINTER(ctypes.c_uint32), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_c2_camera_protect_open.restype = ctypes.c_int32
ams_mel_ir_camera_protect_receive = _LIBRARY.ams_mel_ir_camera_protect_receive
ams_mel_ir_camera_protect_receive.argtypes = [IrCameraProtectMetadataHandle, ctypes.c_uint32, ctypes.POINTER(IrCameraProtectEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_camera_protect_receive.restype = ctypes.c_int32
ams_mel_ir_camera_protect_get_counters = _LIBRARY.ams_mel_ir_camera_protect_get_counters
ams_mel_ir_camera_protect_get_counters.argtypes = [IrCameraProtectMetadataHandle, ctypes.POINTER(IrC2MetadataCountersV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_camera_protect_get_counters.restype = ctypes.c_int32
ams_mel_ir_camera_protect_close = _LIBRARY.ams_mel_ir_camera_protect_close
ams_mel_ir_camera_protect_close.argtypes = [ctypes.POINTER(IrCameraProtectMetadataHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_camera_protect_close.restype = ctypes.c_int32
ams_mel_ir_camera_protect_event_view = _LIBRARY.ams_mel_ir_camera_protect_event_view
ams_mel_ir_camera_protect_event_view.argtypes = [IrCameraProtectEventHandle, ctypes.POINTER(ctypes.POINTER(IrCameraProtectResponseV1)), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_camera_protect_event_view.restype = ctypes.c_int32
ams_mel_ir_camera_protect_event_close = _LIBRARY.ams_mel_ir_camera_protect_event_close
ams_mel_ir_camera_protect_event_close.argtypes = [ctypes.POINTER(IrCameraProtectEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_camera_protect_event_close.restype = ctypes.c_int32

# IRMEL-ADA-005 private ABI mirrors only; no new safe Python API.
AMS_MEL_IR_CALIBRATION_NOT_SET = 0
AMS_MEL_IR_CALIBRATION_COMMAND = 1
AMS_MEL_IR_CALIBRATION_STATE_COMMAND = 2
class IrCalibrationConfigurationCommandV1(ctypes.Structure):
    _fields_ = [("command_id", ctypes.c_uint32), ("request_id", ctypes.c_uint32)]
class IrSubsystemCalibrationV1(ctypes.Structure):
    _fields_ = [("calibration_id", UciIdV1), ("accepted_interface", ctypes.c_uint32),
                ("calibration_item_names", StringViewSpanV1), ("subsystem_component_ids", UciIdSpanV1),
                ("capability_ids", UciIdSpanV1)]
class IrCalibrationConfigurationV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(IrSubsystemCalibrationV1)), ("size", ctypes.c_size_t)]
class IrCalibrationConfigurationResultV1(ctypes.Structure):
    _fields_ = [("configuration", IrCalibrationConfigurationV1), ("error_code", ctypes.c_uint32)]
IrCalibrationConfigurationRequestHandle = ctypes.c_void_p
IrCalibrationConfigurationMetadataHandle = ctypes.c_void_p
IrCalibrationConfigurationEventHandle = ctypes.c_void_p
ams_mel_ir_c2_submit_calibration_configuration = _LIBRARY.ams_mel_ir_c2_submit_calibration_configuration
ams_mel_ir_c2_submit_calibration_configuration.argtypes = [IrC2Handle, ctypes.POINTER(IrCalibrationConfigurationCommandV1), ctypes.POINTER(IrCalibrationConfigurationRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_c2_submit_calibration_configuration.restype = ctypes.c_int32
ams_mel_ir_calibration_configuration_request_wait = _LIBRARY.ams_mel_ir_calibration_configuration_request_wait
ams_mel_ir_calibration_configuration_request_wait.argtypes = [IrCalibrationConfigurationRequestHandle, ctypes.c_uint32, ctypes.POINTER(IrCalibrationConfigurationResultV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_calibration_configuration_request_wait.restype = ctypes.c_int32
ams_mel_ir_calibration_configuration_request_close = _LIBRARY.ams_mel_ir_calibration_configuration_request_close
ams_mel_ir_calibration_configuration_request_close.argtypes = [ctypes.POINTER(IrCalibrationConfigurationRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_calibration_configuration_request_close.restype = ctypes.c_int32
ams_mel_ir_c2_calibration_configuration_open = _LIBRARY.ams_mel_ir_c2_calibration_configuration_open
ams_mel_ir_c2_calibration_configuration_open.argtypes = [IrC2Handle, ctypes.c_size_t, ctypes.POINTER(IrCalibrationConfigurationMetadataHandle), ctypes.POINTER(ctypes.c_uint32), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_c2_calibration_configuration_open.restype = ctypes.c_int32
ams_mel_ir_calibration_configuration_receive = _LIBRARY.ams_mel_ir_calibration_configuration_receive
ams_mel_ir_calibration_configuration_receive.argtypes = [IrCalibrationConfigurationMetadataHandle, ctypes.c_uint32, ctypes.POINTER(IrCalibrationConfigurationEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_calibration_configuration_receive.restype = ctypes.c_int32
ams_mel_ir_calibration_configuration_get_counters = _LIBRARY.ams_mel_ir_calibration_configuration_get_counters
ams_mel_ir_calibration_configuration_get_counters.argtypes = [IrCalibrationConfigurationMetadataHandle, ctypes.POINTER(IrC2MetadataCountersV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_calibration_configuration_get_counters.restype = ctypes.c_int32
ams_mel_ir_calibration_configuration_close = _LIBRARY.ams_mel_ir_calibration_configuration_close
ams_mel_ir_calibration_configuration_close.argtypes = [ctypes.POINTER(IrCalibrationConfigurationMetadataHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_calibration_configuration_close.restype = ctypes.c_int32
ams_mel_ir_calibration_configuration_event_view = _LIBRARY.ams_mel_ir_calibration_configuration_event_view
ams_mel_ir_calibration_configuration_event_view.argtypes = [IrCalibrationConfigurationEventHandle, ctypes.POINTER(ctypes.POINTER(IrCalibrationConfigurationV1)), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_calibration_configuration_event_view.restype = ctypes.c_int32
ams_mel_ir_calibration_configuration_event_close = _LIBRARY.ams_mel_ir_calibration_configuration_event_close
ams_mel_ir_calibration_configuration_event_close.argtypes = [ctypes.POINTER(IrCalibrationConfigurationEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_calibration_configuration_event_close.restype = ctypes.c_int32

# IRMEL-ADA-007 private ABI only; deliberately no safe Python erase API.
AMS_MEL_IR_ERASE_ZEROIZE = 0
AMS_MEL_IR_ERASE_CLASSIFIED_DATA_ERASE = 1
AMS_MEL_IR_ERASE_DISABLE = 2
AMS_MEL_IR_ERASE_CDE_AND_ZEROIZE = 3
class IrEraseCommandV1(ctypes.Structure):
    _fields_ = [("command_id", ctypes.c_uint32), ("erase_type", ctypes.c_uint32)]
class IrEraseResultV1(ctypes.Structure):
    _fields_ = [("erase_type", ctypes.c_uint32), ("error_code", ctypes.c_uint32)]
IrEraseRequestHandle = ctypes.c_void_p
ams_mel_ir_c2_submit_erase = _LIBRARY.ams_mel_ir_c2_submit_erase
ams_mel_ir_c2_submit_erase.argtypes = [IrC2Handle, ctypes.POINTER(IrEraseCommandV1), ctypes.POINTER(IrEraseRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_c2_submit_erase.restype = ctypes.c_int32
ams_mel_ir_erase_request_wait = _LIBRARY.ams_mel_ir_erase_request_wait
ams_mel_ir_erase_request_wait.argtypes = [IrEraseRequestHandle, ctypes.c_uint32, ctypes.POINTER(IrEraseResultV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_erase_request_wait.restype = ctypes.c_int32
ams_mel_ir_erase_request_close = _LIBRARY.ams_mel_ir_erase_request_close
ams_mel_ir_erase_request_close.argtypes = [ctypes.POINTER(IrEraseRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_erase_request_close.restype = ctypes.c_int32

# C2 SystemTrackDataResponse private ABI (IRMEL-ADA-008, PY-MEL-026).
# Reuses IrSystemTrackDataResponseV1 and IrCommandStatusV1; the C2 result and
# request handle are distinct from the Track ones.
class IrC2SystemResponseResultV1(ctypes.Structure):
    _fields_ = [("status", IrCommandStatusV1), ("error_code", ctypes.c_uint32)]
IrC2SystemResponseRequestHandle = ctypes.c_void_p
ams_mel_ir_c2_submit_system_track_data_response = _LIBRARY.ams_mel_ir_c2_submit_system_track_data_response
ams_mel_ir_c2_submit_system_track_data_response.argtypes = [IrC2Handle, ctypes.POINTER(IrSystemTrackDataResponseV1), ctypes.POINTER(IrC2SystemResponseRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_c2_submit_system_track_data_response.restype = ctypes.c_int32
ams_mel_ir_c2_system_response_request_wait = _LIBRARY.ams_mel_ir_c2_system_response_request_wait
ams_mel_ir_c2_system_response_request_wait.argtypes = [IrC2SystemResponseRequestHandle, ctypes.c_uint32, ctypes.POINTER(IrC2SystemResponseResultV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_c2_system_response_request_wait.restype = ctypes.c_int32
ams_mel_ir_c2_system_response_request_close = _LIBRARY.ams_mel_ir_c2_system_response_request_close
ams_mel_ir_c2_system_response_request_close.argtypes = [ctypes.POINTER(IrC2SystemResponseRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_c2_system_response_request_close.restype = ctypes.c_int32

# IRMEL-ADA-006 private ABI mirrors only; no new safe Python API.
AMS_MEL_IR_CALIBRATION_RESULT_NOT_SET = 0
AMS_MEL_IR_CALIBRATION_RESULT_COMPLETED = 1
AMS_MEL_IR_CALIBRATION_RESULT_FAILED = 2
AMS_MEL_IR_CALIBRATION_RESULT_INTERRUPTED = 3
AMS_MEL_IR_CALIBRATION_RESULT_NOT_CALIBRATED = 4
class IrCalibrationStatusCommandV1(ctypes.Structure):
    _fields_ = [("command_id", ctypes.c_uint32), ("request_id", ctypes.c_uint32)]
class IrCompletedCalibrationItemV1(ctypes.Structure):
    _fields_ = [("item_name", StringViewV1), ("result", ctypes.c_uint32), ("fail_reason", StringViewV1)]
class IrCompletedCalibrationItemSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(IrCompletedCalibrationItemV1)), ("size", ctypes.c_size_t)]
class IrCompletedCalibrationV1(ctypes.Structure):
    _fields_ = [("calibration_id", UciIdV1), ("time_tag_ns", ctypes.c_int64), ("result", ctypes.c_uint32),
                ("fail_reason", StringViewV1), ("calibration_items", IrCompletedCalibrationItemSpanV1)]
class IrCompletedCalibrationSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(IrCompletedCalibrationV1)), ("size", ctypes.c_size_t)]
class IrCalibrationStatusV1(ctypes.Structure):
    _fields_ = [("active_calibration_ids", UciIdSpanV1), ("completed_calibrations", IrCompletedCalibrationSpanV1)]
class IrCalibrationStatusResultV1(ctypes.Structure):
    _fields_ = [("status", IrCalibrationStatusV1), ("error_code", ctypes.c_uint32)]
IrCalibrationStatusRequestHandle = ctypes.c_void_p
IrCalibrationStatusMetadataHandle = ctypes.c_void_p
IrCalibrationStatusEventHandle = ctypes.c_void_p
ams_mel_ir_c2_submit_calibration_status = _LIBRARY.ams_mel_ir_c2_submit_calibration_status
ams_mel_ir_c2_submit_calibration_status.argtypes = [IrC2Handle, ctypes.POINTER(IrCalibrationStatusCommandV1), ctypes.POINTER(IrCalibrationStatusRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_c2_submit_calibration_status.restype = ctypes.c_int32
ams_mel_ir_calibration_status_request_wait = _LIBRARY.ams_mel_ir_calibration_status_request_wait
ams_mel_ir_calibration_status_request_wait.argtypes = [IrCalibrationStatusRequestHandle, ctypes.c_uint32, ctypes.POINTER(IrCalibrationStatusResultV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_calibration_status_request_wait.restype = ctypes.c_int32
ams_mel_ir_calibration_status_request_close = _LIBRARY.ams_mel_ir_calibration_status_request_close
ams_mel_ir_calibration_status_request_close.argtypes = [ctypes.POINTER(IrCalibrationStatusRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_calibration_status_request_close.restype = ctypes.c_int32
ams_mel_ir_c2_calibration_status_open = _LIBRARY.ams_mel_ir_c2_calibration_status_open
ams_mel_ir_c2_calibration_status_open.argtypes = [IrC2Handle, ctypes.c_size_t, ctypes.POINTER(IrCalibrationStatusMetadataHandle), ctypes.POINTER(ctypes.c_uint32), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_c2_calibration_status_open.restype = ctypes.c_int32
ams_mel_ir_calibration_status_receive = _LIBRARY.ams_mel_ir_calibration_status_receive
ams_mel_ir_calibration_status_receive.argtypes = [IrCalibrationStatusMetadataHandle, ctypes.c_uint32, ctypes.POINTER(IrCalibrationStatusEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_calibration_status_receive.restype = ctypes.c_int32
ams_mel_ir_calibration_status_get_counters = _LIBRARY.ams_mel_ir_calibration_status_get_counters
ams_mel_ir_calibration_status_get_counters.argtypes = [IrCalibrationStatusMetadataHandle, ctypes.POINTER(IrC2MetadataCountersV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_calibration_status_get_counters.restype = ctypes.c_int32
ams_mel_ir_calibration_status_close = _LIBRARY.ams_mel_ir_calibration_status_close
ams_mel_ir_calibration_status_close.argtypes = [ctypes.POINTER(IrCalibrationStatusMetadataHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_calibration_status_close.restype = ctypes.c_int32
ams_mel_ir_calibration_status_event_view = _LIBRARY.ams_mel_ir_calibration_status_event_view
ams_mel_ir_calibration_status_event_view.argtypes = [IrCalibrationStatusEventHandle, ctypes.POINTER(ctypes.POINTER(IrCalibrationStatusV1)), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_calibration_status_event_view.restype = ctypes.c_int32
ams_mel_ir_calibration_status_event_close = _LIBRARY.ams_mel_ir_calibration_status_event_close
ams_mel_ir_calibration_status_event_close.argtypes = [ctypes.POINTER(IrCalibrationStatusEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_calibration_status_event_close.restype = ctypes.c_int32

ams_mel_ir_instrumentation_open = _LIBRARY.ams_mel_ir_instrumentation_open
ams_mel_ir_instrumentation_open.argtypes = [SessionHandle, ctypes.POINTER(IrInstrumentationConfigV1), ctypes.POINTER(IrInstrumentationHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_instrumentation_open.restype = ctypes.c_int32
ams_mel_ir_instrumentation_enable = _LIBRARY.ams_mel_ir_instrumentation_enable
ams_mel_ir_instrumentation_enable.argtypes = [IrInstrumentationHandle, CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_instrumentation_enable.restype = ctypes.c_int32
ams_mel_ir_instrumentation_get_capabilities = _LIBRARY.ams_mel_ir_instrumentation_get_capabilities
ams_mel_ir_instrumentation_get_capabilities.argtypes = [IrInstrumentationHandle, ctypes.POINTER(IrChannelCapabilityHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_instrumentation_get_capabilities.restype = ctypes.c_int32
ams_mel_ir_instrumentation_submit_level = _LIBRARY.ams_mel_ir_instrumentation_submit_level
ams_mel_ir_instrumentation_submit_level.argtypes = [IrInstrumentationHandle, ctypes.POINTER(IrInstrumentationLevelCommandV1), ctypes.POINTER(IrInstrumentationRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_instrumentation_submit_level.restype = ctypes.c_int32
ams_mel_ir_instrumentation_request_wait = _LIBRARY.ams_mel_ir_instrumentation_request_wait
ams_mel_ir_instrumentation_request_wait.argtypes = [IrInstrumentationRequestHandle, ctypes.c_uint32, ctypes.POINTER(IrInstrumentationResultV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_instrumentation_request_wait.restype = ctypes.c_int32
ams_mel_ir_instrumentation_request_close = _LIBRARY.ams_mel_ir_instrumentation_request_close
ams_mel_ir_instrumentation_request_close.argtypes = [ctypes.POINTER(IrInstrumentationRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_instrumentation_request_close.restype = ctypes.c_int32
ams_mel_ir_instrumentation_metadata_open = _LIBRARY.ams_mel_ir_instrumentation_metadata_open
ams_mel_ir_instrumentation_metadata_open.argtypes = [IrInstrumentationHandle, ctypes.c_size_t, ctypes.POINTER(IrInstrumentationMetadataHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_instrumentation_metadata_open.restype = ctypes.c_int32
ams_mel_ir_instrumentation_metadata_receive = _LIBRARY.ams_mel_ir_instrumentation_metadata_receive
ams_mel_ir_instrumentation_metadata_receive.argtypes = [IrInstrumentationMetadataHandle, ctypes.c_uint32, ctypes.POINTER(IrInstrumentationMetadataEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_instrumentation_metadata_receive.restype = ctypes.c_int32
ams_mel_ir_instrumentation_metadata_get_counters = _LIBRARY.ams_mel_ir_instrumentation_metadata_get_counters
ams_mel_ir_instrumentation_metadata_get_counters.argtypes = [IrInstrumentationMetadataHandle, ctypes.POINTER(IrC2MetadataCountersV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_instrumentation_metadata_get_counters.restype = ctypes.c_int32
ams_mel_ir_instrumentation_metadata_close = _LIBRARY.ams_mel_ir_instrumentation_metadata_close
ams_mel_ir_instrumentation_metadata_close.argtypes = [ctypes.POINTER(IrInstrumentationMetadataHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_instrumentation_metadata_close.restype = ctypes.c_int32
ams_mel_ir_instrumentation_metadata_event_view = _LIBRARY.ams_mel_ir_instrumentation_metadata_event_view
ams_mel_ir_instrumentation_metadata_event_view.argtypes = [IrInstrumentationMetadataEventHandle, ctypes.POINTER(ctypes.POINTER(IrInstrumentationMetadataEventV1)), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_instrumentation_metadata_event_view.restype = ctypes.c_int32
ams_mel_ir_instrumentation_metadata_event_close = _LIBRARY.ams_mel_ir_instrumentation_metadata_event_close
ams_mel_ir_instrumentation_metadata_event_close.argtypes = [ctypes.POINTER(IrInstrumentationMetadataEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_instrumentation_metadata_event_close.restype = ctypes.c_int32
ams_mel_ir_instrumentation_close = _LIBRARY.ams_mel_ir_instrumentation_close
ams_mel_ir_instrumentation_close.argtypes = [ctypes.POINTER(IrInstrumentationHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_instrumentation_close.restype = ctypes.c_int32
ams_mel_ir_track_open = _LIBRARY.ams_mel_ir_track_open
ams_mel_ir_track_open.argtypes = [SessionHandle, ctypes.POINTER(IrTrackConfigV1), ctypes.POINTER(IrTrackHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_track_open.restype = ctypes.c_int32
ams_mel_ir_track_enable = _LIBRARY.ams_mel_ir_track_enable
ams_mel_ir_track_enable.argtypes = [IrTrackHandle, CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_track_enable.restype = ctypes.c_int32
ams_mel_ir_track_get_capabilities = _LIBRARY.ams_mel_ir_track_get_capabilities
ams_mel_ir_track_get_capabilities.argtypes = [IrTrackHandle, ctypes.POINTER(IrChannelCapabilityHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_track_get_capabilities.restype = ctypes.c_int32
ams_mel_ir_track_close = _LIBRARY.ams_mel_ir_track_close
ams_mel_ir_track_close.argtypes = [ctypes.POINTER(IrTrackHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_track_close.restype = ctypes.c_int32
# IRMEL-ADA-016 private raw ownership mirror only; no safe Python StackedImage API.
class IrStackedConfigV1(ctypes.Structure):
    _fields_ = [("channel_id", UciIdV1), ("channel_type", ctypes.c_uint32), ("platform_id", UciIdV1), ("sensor_location", ComponentLocationV1)]
IrStackedHandle = ctypes.c_void_p
ams_mel_ir_stacked_open = _LIBRARY.ams_mel_ir_stacked_open
ams_mel_ir_stacked_open.argtypes = [SessionHandle, ctypes.POINTER(IrStackedConfigV1), ctypes.POINTER(IrStackedHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_stacked_open.restype = ctypes.c_int32
ams_mel_ir_stacked_enable = _LIBRARY.ams_mel_ir_stacked_enable
ams_mel_ir_stacked_enable.argtypes = [IrStackedHandle, CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_stacked_enable.restype = ctypes.c_int32
ams_mel_ir_stacked_get_capabilities = _LIBRARY.ams_mel_ir_stacked_get_capabilities
ams_mel_ir_stacked_get_capabilities.argtypes = [IrStackedHandle, ctypes.POINTER(IrChannelCapabilityHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_stacked_get_capabilities.restype = ctypes.c_int32
ams_mel_ir_stacked_close = _LIBRARY.ams_mel_ir_stacked_close
ams_mel_ir_stacked_close.argtypes = [ctypes.POINTER(IrStackedHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_stacked_close.restype = ctypes.c_int32
# IRMEL-ADA-011 private raw mirror of the SchedulingChannel foundation only;
# deliberately no safe Python Scheduling API; task execution mirrors are raw only.
class IrTaskInfoV1(ctypes.Structure):
    _fields_ = [("system_time_ns", ctypes.c_int64), ("request_id", ctypes.c_uint32),
                ("action", ctypes.c_uint32), ("precedence_within_priority", ctypes.c_uint32),
                ("priority", ctypes.c_uint32)]

class IrTrackTaskDataV1(ctypes.Structure):
    _fields_ = [("target_id", ctypes.c_int32), ("location_azimuth_rad", ctypes.c_double),
                ("location_elevation_rad", ctypes.c_double),
                ("rate_azimuth_rad_per_second", ctypes.c_double),
                ("rate_elevation_rad_per_second", ctypes.c_double)]

class IrTrackTaskParamV1(ctypes.Structure):
    _fields_ = [("duration_ns", ctypes.c_int64), ("count", ctypes.c_uint32),
                ("targets", IrTrackTaskDataV1 * 255)]

class IrTrackTaskV1(ctypes.Structure):
    _fields_ = [("track_parameters", IrTrackTaskParamV1), ("task_info", IrTaskInfoV1),
                ("command_id", ctypes.c_uint32)]

class IrRangeAzElV1(ctypes.Structure):
    _fields_ = [("range_m", ctypes.c_double), ("azimuth_rad", ctypes.c_double),
                ("elevation_rad", ctypes.c_double), ("range_rate_mps", ctypes.c_double)]

class IrTrackDataV1(ctypes.Structure):
    _fields_ = [("timestamp_ns", ctypes.c_int64), ("track_id", ctypes.c_int32),
                ("irst_priority", ctypes.c_uint32), ("reserved_priority", ctypes.c_uint32),
                ("irst_precedence", ctypes.c_uint32), ("reserved_precedence", ctypes.c_uint32),
                ("is_skippable", ctypes.c_uint32), ("maintain_outside_fos", ctypes.c_uint32),
                ("irst_track_id", ctypes.c_int32), ("position", IrRangeAzElV1),
                ("velocity", IrRangeAzElV1), ("task", ctypes.c_uint32), ("command_id", ctypes.c_uint32)]

class IrTrackDataSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(IrTrackDataV1)), ("size", ctypes.c_size_t)]

class IrPrioritizedTrackListCmdV1(ctypes.Structure):
    _fields_ = [("schedule_time_ns", ctypes.c_int64), ("time_to_live_ns", ctypes.c_int64),
                ("command_id", ctypes.c_uint32), ("track_count", ctypes.c_uint32), ("tracks", IrTrackDataSpanV1)]

class IrTrackListResultV1(ctypes.Structure):
    _fields_ = [("value", ctypes.c_uint32), ("error_code", ctypes.c_uint32)]

class _IrTrackListRequest(ctypes.Structure):
    pass

IrTrackListRequestHandle = ctypes.POINTER(_IrTrackListRequest)

class IrScanTaskV1(ctypes.Structure):
    _fields_ = [("scan_parameters", IrScanParamV1), ("task_info", IrTaskInfoV1),
                ("command_id", ctypes.c_uint32)]


class IrStareTaskV1(ctypes.Structure):
    _fields_ = [("center_azimuth_rad", ctypes.c_double), ("center_elevation_rad", ctypes.c_double),
                ("duration_ns", ctypes.c_int64), ("elevation_frame", ctypes.c_uint32),
                ("azimuth_frame", ctypes.c_uint32), ("command_id", ctypes.c_uint32),
                ("task_info", IrTaskInfoV1)]

class IrSchedulingConfigV1(ctypes.Structure):
    _fields_ = [("channel_id", UciIdV1), ("channel_type", ctypes.c_uint32), ("platform_id", UciIdV1), ("sensor_location", ComponentLocationV1)]
IrSchedulingHandle = ctypes.c_void_p
ams_mel_ir_scheduling_open = _LIBRARY.ams_mel_ir_scheduling_open
ams_mel_ir_scheduling_open.argtypes = [SessionHandle, ctypes.POINTER(IrSchedulingConfigV1), ctypes.POINTER(IrSchedulingHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_open.restype = ctypes.c_int32
ams_mel_ir_scheduling_enable = _LIBRARY.ams_mel_ir_scheduling_enable
ams_mel_ir_scheduling_enable.argtypes = [IrSchedulingHandle, CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_enable.restype = ctypes.c_int32
ams_mel_ir_scheduling_get_capabilities = _LIBRARY.ams_mel_ir_scheduling_get_capabilities
ams_mel_ir_scheduling_get_capabilities.argtypes = [IrSchedulingHandle, ctypes.POINTER(IrChannelCapabilityHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_get_capabilities.restype = ctypes.c_int32
ams_mel_ir_scheduling_exec_track = _LIBRARY.ams_mel_ir_scheduling_exec_track
ams_mel_ir_scheduling_exec_track.argtypes = [IrSchedulingHandle, ctypes.POINTER(IrTrackTaskV1), ctypes.POINTER(IrReturnRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_exec_track.restype = ctypes.c_int32

ams_mel_ir_scheduling_send_prioritized_tracks = _LIBRARY.ams_mel_ir_scheduling_send_prioritized_tracks
ams_mel_ir_scheduling_send_prioritized_tracks.argtypes = [IrSchedulingHandle, ctypes.POINTER(IrPrioritizedTrackListCmdV1), ctypes.POINTER(IrTrackListRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_send_prioritized_tracks.restype = ctypes.c_int32
ams_mel_ir_track_list_request_wait = _LIBRARY.ams_mel_ir_track_list_request_wait
ams_mel_ir_track_list_request_wait.argtypes = [IrTrackListRequestHandle, ctypes.c_uint32, ctypes.POINTER(IrTrackListResultV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_track_list_request_wait.restype = ctypes.c_int32
ams_mel_ir_track_list_request_close = _LIBRARY.ams_mel_ir_track_list_request_close
ams_mel_ir_track_list_request_close.argtypes = [ctypes.POINTER(IrTrackListRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_track_list_request_close.restype = ctypes.c_int32

ams_mel_ir_scheduling_exec_scan = _LIBRARY.ams_mel_ir_scheduling_exec_scan
ams_mel_ir_scheduling_exec_scan.argtypes = [IrSchedulingHandle, ctypes.POINTER(IrScanTaskV1), ctypes.POINTER(IrReturnRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_exec_scan.restype = ctypes.c_int32

ams_mel_ir_scheduling_exec_stare = _LIBRARY.ams_mel_ir_scheduling_exec_stare
ams_mel_ir_scheduling_exec_stare.argtypes = [IrSchedulingHandle, ctypes.POINTER(IrStareTaskV1), ctypes.POINTER(IrReturnRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_exec_stare.restype = ctypes.c_int32

ams_mel_ir_scheduling_exec_abort = _LIBRARY.ams_mel_ir_scheduling_exec_abort
ams_mel_ir_scheduling_exec_abort.argtypes = [IrSchedulingHandle, ctypes.POINTER(IrTaskInfoV1), ctypes.POINTER(IrReturnRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_exec_abort.restype = ctypes.c_int32

ams_mel_ir_scheduling_close = _LIBRARY.ams_mel_ir_scheduling_close
ams_mel_ir_scheduling_close.argtypes = [ctypes.POINTER(IrSchedulingHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_close.restype = ctypes.c_int32
# IRMEL-ADA-012 private ABI mirrors only, no safe Python reception.
class IrExecuteTaskAckV1(ctypes.Structure): _fields_ = [("command_id", ctypes.c_uint32), ("request_id", ctypes.c_uint32)]
IrSchedulingAckMetadataHandle = ctypes.c_void_p
IrSchedulingAckEventHandle = ctypes.c_void_p
ams_mel_ir_scheduling_execute_task_ack_open = _LIBRARY.ams_mel_ir_scheduling_execute_task_ack_open
ams_mel_ir_scheduling_execute_task_ack_open.argtypes = [IrSchedulingHandle, ctypes.c_size_t, ctypes.POINTER(IrSchedulingAckMetadataHandle), ctypes.POINTER(ctypes.c_uint32), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_execute_task_ack_open.restype = ctypes.c_int32
ams_mel_ir_scheduling_execute_task_ack_receive = _LIBRARY.ams_mel_ir_scheduling_execute_task_ack_receive
ams_mel_ir_scheduling_execute_task_ack_receive.argtypes = [IrSchedulingAckMetadataHandle, ctypes.c_uint32, ctypes.POINTER(IrSchedulingAckEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_execute_task_ack_receive.restype = ctypes.c_int32
ams_mel_ir_scheduling_execute_task_ack_get_counters = _LIBRARY.ams_mel_ir_scheduling_execute_task_ack_get_counters
ams_mel_ir_scheduling_execute_task_ack_get_counters.argtypes = [IrSchedulingAckMetadataHandle, ctypes.POINTER(IrC2MetadataCountersV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_execute_task_ack_get_counters.restype = ctypes.c_int32
ams_mel_ir_scheduling_execute_task_ack_close = _LIBRARY.ams_mel_ir_scheduling_execute_task_ack_close
ams_mel_ir_scheduling_execute_task_ack_close.argtypes = [ctypes.POINTER(IrSchedulingAckMetadataHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_execute_task_ack_close.restype = ctypes.c_int32
ams_mel_ir_scheduling_execute_task_ack_event_view = _LIBRARY.ams_mel_ir_scheduling_execute_task_ack_event_view
ams_mel_ir_scheduling_execute_task_ack_event_view.argtypes = [IrSchedulingAckEventHandle, ctypes.POINTER(ctypes.POINTER(IrExecuteTaskAckV1)), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_execute_task_ack_event_view.restype = ctypes.c_int32
ams_mel_ir_scheduling_execute_task_ack_event_close = _LIBRARY.ams_mel_ir_scheduling_execute_task_ack_event_close
ams_mel_ir_scheduling_execute_task_ack_event_close.argtypes = [ctypes.POINTER(IrSchedulingAckEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_execute_task_ack_event_close.restype = ctypes.c_int32
# IRMEL-ADA-013 private ABI mirrors only, no safe Python reception.
AMS_MEL_IR_TASK_NO_TASK, AMS_MEL_IR_TASK_ABORT_TASK, AMS_MEL_IR_TASK_IRST_CAM_CAL, AMS_MEL_IR_TASK_CAM_CAL, AMS_MEL_IR_TASK_IRST_BORESIGHT, AMS_MEL_IR_TASK_IDLE, AMS_MEL_IR_TASK_IRST_SCAN, AMS_MEL_IR_TASK_IRST_POSITION, AMS_MEL_IR_TASK_IRST_STT, AMS_MEL_IR_TASK_IRST_MTT, AMS_MEL_IR_TASK_IRST_UPDATE, AMS_MEL_IR_TASK_RESERVED_1, AMS_MEL_IR_TASK_RESERVED_2, AMS_MEL_IR_TASK_RESERVED_3, AMS_MEL_IR_TASK_RESERVED_4, AMS_MEL_IR_TASK_RESERVED_5, AMS_MEL_IR_TASK_RESERVED_6 = range(17)
AMS_MEL_IR_TASK_COMP_STATUS_NO_TASK, AMS_MEL_IR_TASK_COMP_STATUS_COMPLETE, AMS_MEL_IR_TASK_COMP_STATUS_TIMEOUT, AMS_MEL_IR_TASK_COMP_STATUS_ABORT, AMS_MEL_IR_TASK_COMP_STATUS_SKIPPED = range(5)
class IrTaskExecutingRepV1(ctypes.Structure): _fields_ = [("command_id", ctypes.c_uint32), ("activity_id", ctypes.c_uint32), ("request_id", ctypes.c_uint32), ("task", ctypes.c_uint32), ("estimated_duration_ns", ctypes.c_int64), ("track_id", ctypes.c_int32), ("previous_activity_id", ctypes.c_uint32), ("previous_request_id", ctypes.c_uint32), ("previous_task", ctypes.c_uint32), ("previous_task_status", ctypes.c_uint32)]
IrSchedulingRepMetadataHandle = ctypes.c_void_p
IrSchedulingRepEventHandle = ctypes.c_void_p
ams_mel_ir_scheduling_task_executing_open = _LIBRARY.ams_mel_ir_scheduling_task_executing_open
ams_mel_ir_scheduling_task_executing_open.argtypes = [IrSchedulingHandle, ctypes.c_size_t, ctypes.POINTER(IrSchedulingRepMetadataHandle), ctypes.POINTER(ctypes.c_uint32), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_task_executing_open.restype = ctypes.c_int32
ams_mel_ir_scheduling_task_executing_receive = _LIBRARY.ams_mel_ir_scheduling_task_executing_receive
ams_mel_ir_scheduling_task_executing_receive.argtypes = [IrSchedulingRepMetadataHandle, ctypes.c_uint32, ctypes.POINTER(IrSchedulingRepEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_task_executing_receive.restype = ctypes.c_int32
ams_mel_ir_scheduling_task_executing_get_counters = _LIBRARY.ams_mel_ir_scheduling_task_executing_get_counters
ams_mel_ir_scheduling_task_executing_get_counters.argtypes = [IrSchedulingRepMetadataHandle, ctypes.POINTER(IrC2MetadataCountersV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_task_executing_get_counters.restype = ctypes.c_int32
ams_mel_ir_scheduling_task_executing_close = _LIBRARY.ams_mel_ir_scheduling_task_executing_close
ams_mel_ir_scheduling_task_executing_close.argtypes = [ctypes.POINTER(IrSchedulingRepMetadataHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_task_executing_close.restype = ctypes.c_int32
ams_mel_ir_scheduling_task_executing_event_view = _LIBRARY.ams_mel_ir_scheduling_task_executing_event_view
ams_mel_ir_scheduling_task_executing_event_view.argtypes = [IrSchedulingRepEventHandle, ctypes.POINTER(ctypes.POINTER(IrTaskExecutingRepV1)), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_task_executing_event_view.restype = ctypes.c_int32
ams_mel_ir_scheduling_task_executing_event_close = _LIBRARY.ams_mel_ir_scheduling_task_executing_event_close
ams_mel_ir_scheduling_task_executing_event_close.argtypes = [ctypes.POINTER(IrSchedulingRepEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_task_executing_event_close.restype = ctypes.c_int32
# IRMEL-ADA-027: private raw event and event-owned activity span.
class IrActivityRecordV1(ctypes.Structure):
    _fields_ = [("activity_id", ctypes.c_uint32), ("task_id", ctypes.c_uint32),
                ("track_id", ctypes.c_int32), ("position", IrRangeAzElV1),
                ("duration_ns", ctypes.c_int64)]


class IrActivitySpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(IrActivityRecordV1)), ("size", ctypes.c_size_t)]


class IrSchedCreatedRepV1(ctypes.Structure):
    _fields_ = [("command_id", ctypes.c_uint32), ("scan_id", ctypes.c_uint32),
                ("estimated_duration_ns", ctypes.c_int64), ("activity_count", ctypes.c_uint32),
                ("activities", IrActivitySpanV1)]


IrSchedulingCreatedMetadataHandle = ctypes.c_void_p
IrSchedulingCreatedEventHandle = ctypes.c_void_p
ams_mel_ir_scheduling_schedule_created_open = _LIBRARY.ams_mel_ir_scheduling_schedule_created_open
ams_mel_ir_scheduling_schedule_created_open.argtypes = [IrSchedulingHandle, ctypes.c_size_t, ctypes.POINTER(IrSchedulingCreatedMetadataHandle), ctypes.POINTER(ctypes.c_uint32), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_schedule_created_open.restype = ctypes.c_int32
ams_mel_ir_scheduling_schedule_created_receive = _LIBRARY.ams_mel_ir_scheduling_schedule_created_receive
ams_mel_ir_scheduling_schedule_created_receive.argtypes = [IrSchedulingCreatedMetadataHandle, ctypes.c_uint32, ctypes.POINTER(IrSchedulingCreatedEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_schedule_created_receive.restype = ctypes.c_int32
ams_mel_ir_scheduling_schedule_created_get_counters = _LIBRARY.ams_mel_ir_scheduling_schedule_created_get_counters
ams_mel_ir_scheduling_schedule_created_get_counters.argtypes = [IrSchedulingCreatedMetadataHandle, ctypes.POINTER(IrC2MetadataCountersV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_schedule_created_get_counters.restype = ctypes.c_int32
ams_mel_ir_scheduling_schedule_created_close = _LIBRARY.ams_mel_ir_scheduling_schedule_created_close
ams_mel_ir_scheduling_schedule_created_close.argtypes = [ctypes.POINTER(IrSchedulingCreatedMetadataHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_schedule_created_close.restype = ctypes.c_int32
ams_mel_ir_scheduling_schedule_created_event_view = _LIBRARY.ams_mel_ir_scheduling_schedule_created_event_view
ams_mel_ir_scheduling_schedule_created_event_view.argtypes = [IrSchedulingCreatedEventHandle, ctypes.POINTER(ctypes.POINTER(IrSchedCreatedRepV1)), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_schedule_created_event_view.restype = ctypes.c_int32
ams_mel_ir_scheduling_schedule_created_event_close = _LIBRARY.ams_mel_ir_scheduling_schedule_created_event_close
ams_mel_ir_scheduling_schedule_created_event_close.argtypes = [ctypes.POINTER(IrSchedulingCreatedEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_schedule_created_event_close.restype = ctypes.c_int32


class IrUpdateTrackListResponseV1(ctypes.Structure):
    _fields_ = [("command_id", ctypes.c_uint32), ("response", ctypes.c_uint32)]


AMS_MEL_IR_TRACK_LIST_RESPONSE_NONE = 0
AMS_MEL_IR_TRACK_LIST_RESPONSE_REJECTED = 1
AMS_MEL_IR_TRACK_LIST_RESPONSE_REJECTED_EXPIRED = 2
AMS_MEL_IR_TRACK_LIST_RESPONSE_ACCEPTED = 3

IrSchedulingUpdateTrackListMetadataHandle = ctypes.c_void_p
IrSchedulingUpdateTrackListEventHandle = ctypes.c_void_p
ams_mel_ir_scheduling_update_track_list_open = _LIBRARY.ams_mel_ir_scheduling_update_track_list_open
ams_mel_ir_scheduling_update_track_list_open.argtypes = [IrSchedulingHandle, ctypes.c_size_t, ctypes.POINTER(IrSchedulingUpdateTrackListMetadataHandle), ctypes.POINTER(ctypes.c_uint32), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_update_track_list_open.restype = ctypes.c_int32
ams_mel_ir_scheduling_update_track_list_receive = _LIBRARY.ams_mel_ir_scheduling_update_track_list_receive
ams_mel_ir_scheduling_update_track_list_receive.argtypes = [IrSchedulingUpdateTrackListMetadataHandle, ctypes.c_uint32, ctypes.POINTER(IrSchedulingUpdateTrackListEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_update_track_list_receive.restype = ctypes.c_int32
ams_mel_ir_scheduling_update_track_list_get_counters = _LIBRARY.ams_mel_ir_scheduling_update_track_list_get_counters
ams_mel_ir_scheduling_update_track_list_get_counters.argtypes = [IrSchedulingUpdateTrackListMetadataHandle, ctypes.POINTER(IrC2MetadataCountersV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_update_track_list_get_counters.restype = ctypes.c_int32
ams_mel_ir_scheduling_update_track_list_close = _LIBRARY.ams_mel_ir_scheduling_update_track_list_close
ams_mel_ir_scheduling_update_track_list_close.argtypes = [ctypes.POINTER(IrSchedulingUpdateTrackListMetadataHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_update_track_list_close.restype = ctypes.c_int32
ams_mel_ir_scheduling_update_track_list_event_view = _LIBRARY.ams_mel_ir_scheduling_update_track_list_event_view
ams_mel_ir_scheduling_update_track_list_event_view.argtypes = [IrSchedulingUpdateTrackListEventHandle, ctypes.POINTER(ctypes.POINTER(IrUpdateTrackListResponseV1)), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_update_track_list_event_view.restype = ctypes.c_int32
ams_mel_ir_scheduling_update_track_list_event_close = _LIBRARY.ams_mel_ir_scheduling_update_track_list_event_close
ams_mel_ir_scheduling_update_track_list_event_close.argtypes = [ctypes.POINTER(IrSchedulingUpdateTrackListEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_update_track_list_event_close.restype = ctypes.c_int32


class IrTaskEventsV1(ctypes.Structure):
    _fields_ = [
        ("event_type", ctypes.c_uint32),
        ("scan_bar", ctypes.c_uint32),
        ("stop_number", ctypes.c_uint32),
        ("system_time_ns", ctypes.c_int64),
        ("track_id", ctypes.c_uint32),
    ]


AMS_MEL_IR_TASK_EVENT_NOT_SET = 0
AMS_MEL_IR_TASK_EVENT_SLEW_START = 1
AMS_MEL_IR_TASK_EVENT_SCAN_START = 2
AMS_MEL_IR_TASK_EVENT_BREAK_SCAN = 3
AMS_MEL_IR_TASK_EVENT_RESERVED_11 = 4
AMS_MEL_IR_TASK_EVENT_RESERVED_12 = 5
AMS_MEL_IR_TASK_EVENT_ACCEL_START = 6
AMS_MEL_IR_TASK_EVENT_ACCEL_COMPLETE = 7

IrSchedulingTaskEventsMetadataHandle = ctypes.c_void_p
IrSchedulingTaskEventsEventHandle = ctypes.c_void_p
ams_mel_ir_scheduling_task_events_open = _LIBRARY.ams_mel_ir_scheduling_task_events_open
ams_mel_ir_scheduling_task_events_open.argtypes = [IrSchedulingHandle, ctypes.c_size_t, ctypes.POINTER(IrSchedulingTaskEventsMetadataHandle), ctypes.POINTER(ctypes.c_uint32), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_task_events_open.restype = ctypes.c_int32
ams_mel_ir_scheduling_task_events_receive = _LIBRARY.ams_mel_ir_scheduling_task_events_receive
ams_mel_ir_scheduling_task_events_receive.argtypes = [IrSchedulingTaskEventsMetadataHandle, ctypes.c_uint32, ctypes.POINTER(IrSchedulingTaskEventsEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_task_events_receive.restype = ctypes.c_int32
ams_mel_ir_scheduling_task_events_get_counters = _LIBRARY.ams_mel_ir_scheduling_task_events_get_counters
ams_mel_ir_scheduling_task_events_get_counters.argtypes = [IrSchedulingTaskEventsMetadataHandle, ctypes.POINTER(IrC2MetadataCountersV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_task_events_get_counters.restype = ctypes.c_int32
ams_mel_ir_scheduling_task_events_close = _LIBRARY.ams_mel_ir_scheduling_task_events_close
ams_mel_ir_scheduling_task_events_close.argtypes = [ctypes.POINTER(IrSchedulingTaskEventsMetadataHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_task_events_close.restype = ctypes.c_int32
ams_mel_ir_scheduling_task_events_event_view = _LIBRARY.ams_mel_ir_scheduling_task_events_event_view
ams_mel_ir_scheduling_task_events_event_view.argtypes = [IrSchedulingTaskEventsEventHandle, ctypes.POINTER(ctypes.POINTER(IrTaskEventsV1)), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_task_events_event_view.restype = ctypes.c_int32
ams_mel_ir_scheduling_task_events_event_close = _LIBRARY.ams_mel_ir_scheduling_task_events_event_close
ams_mel_ir_scheduling_task_events_event_close.argtypes = [ctypes.POINTER(IrSchedulingTaskEventsEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_task_events_event_close.restype = ctypes.c_int32

class IrScanPerformanceReportV1(ctypes.Structure):
    _fields_ = [("commanded", IrScanParamV1), ("achieved", IrScanParamV1)]

IrSchedulingScanPerformanceMetadataHandle = ctypes.c_void_p
IrSchedulingScanPerformanceEventHandle = ctypes.c_void_p
ams_mel_ir_scheduling_scan_performance_open = _LIBRARY.ams_mel_ir_scheduling_scan_performance_open
ams_mel_ir_scheduling_scan_performance_open.argtypes = [IrSchedulingHandle, ctypes.c_size_t, ctypes.POINTER(IrSchedulingScanPerformanceMetadataHandle), ctypes.POINTER(ctypes.c_uint32), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_scan_performance_open.restype = ctypes.c_int32
ams_mel_ir_scheduling_scan_performance_receive = _LIBRARY.ams_mel_ir_scheduling_scan_performance_receive
ams_mel_ir_scheduling_scan_performance_receive.argtypes = [IrSchedulingScanPerformanceMetadataHandle, ctypes.c_uint32, ctypes.POINTER(IrSchedulingScanPerformanceEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_scan_performance_receive.restype = ctypes.c_int32
ams_mel_ir_scheduling_scan_performance_get_counters = _LIBRARY.ams_mel_ir_scheduling_scan_performance_get_counters
ams_mel_ir_scheduling_scan_performance_get_counters.argtypes = [IrSchedulingScanPerformanceMetadataHandle, ctypes.POINTER(IrC2MetadataCountersV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_scan_performance_get_counters.restype = ctypes.c_int32
ams_mel_ir_scheduling_scan_performance_close = _LIBRARY.ams_mel_ir_scheduling_scan_performance_close
ams_mel_ir_scheduling_scan_performance_close.argtypes = [ctypes.POINTER(IrSchedulingScanPerformanceMetadataHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_scan_performance_close.restype = ctypes.c_int32
ams_mel_ir_scheduling_scan_performance_event_view = _LIBRARY.ams_mel_ir_scheduling_scan_performance_event_view
ams_mel_ir_scheduling_scan_performance_event_view.argtypes = [IrSchedulingScanPerformanceEventHandle, ctypes.POINTER(ctypes.POINTER(IrScanPerformanceReportV1)), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_scan_performance_event_view.restype = ctypes.c_int32
ams_mel_ir_scheduling_scan_performance_event_close = _LIBRARY.ams_mel_ir_scheduling_scan_performance_event_close
ams_mel_ir_scheduling_scan_performance_event_close.argtypes = [ctypes.POINTER(IrSchedulingScanPerformanceEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_scheduling_scan_performance_event_close.restype = ctypes.c_int32

ams_mel_ir_image_candidate_open = getattr(_LIBRARY, "ams_mel_ir_image_candidate_open", None)
if ams_mel_ir_image_candidate_open is not None:
    ams_mel_ir_image_candidate_open.argtypes = [
        IrStreamHandle, ctypes.c_size_t, ctypes.POINTER(IrTrackMetadataHandle),
        ctypes.POINTER(ctypes.c_uint32), CharPointer, ctypes.c_size_t, SizePointer,
    ]
    ams_mel_ir_image_candidate_open.restype = ctypes.c_int32
ams_mel_ir_image_candidate_preproc_open = getattr(_LIBRARY, "ams_mel_ir_image_candidate_preproc_open", None)
if ams_mel_ir_image_candidate_preproc_open is not None:
    ams_mel_ir_image_candidate_preproc_open.argtypes = [
        IrStreamHandle, ctypes.c_size_t, ctypes.POINTER(IrTrackMetadataHandle),
        ctypes.POINTER(ctypes.c_uint32), CharPointer, ctypes.c_size_t, SizePointer,
    ]
    ams_mel_ir_image_candidate_preproc_open.restype = ctypes.c_int32
ams_mel_ir_track_metadata_open = _LIBRARY.ams_mel_ir_track_metadata_open
ams_mel_ir_track_metadata_open.argtypes = [IrTrackHandle, ctypes.c_size_t, ctypes.POINTER(IrTrackMetadataHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_track_metadata_open.restype = ctypes.c_int32
ams_mel_ir_track_metadata_receive = _LIBRARY.ams_mel_ir_track_metadata_receive
ams_mel_ir_track_metadata_receive.argtypes = [IrTrackMetadataHandle, ctypes.c_uint32, ctypes.POINTER(IrTrackMetadataEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_track_metadata_receive.restype = ctypes.c_int32
ams_mel_ir_track_metadata_get_counters = _LIBRARY.ams_mel_ir_track_metadata_get_counters
ams_mel_ir_track_metadata_get_counters.argtypes = [IrTrackMetadataHandle, ctypes.POINTER(IrC2MetadataCountersV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_track_metadata_get_counters.restype = ctypes.c_int32
ams_mel_ir_track_metadata_close = _LIBRARY.ams_mel_ir_track_metadata_close
ams_mel_ir_track_metadata_close.argtypes = [ctypes.POINTER(IrTrackMetadataHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_track_metadata_close.restype = ctypes.c_int32
ams_mel_ir_track_metadata_event_view = _LIBRARY.ams_mel_ir_track_metadata_event_view
ams_mel_ir_track_metadata_event_view.argtypes = [IrTrackMetadataEventHandle, ctypes.POINTER(ctypes.POINTER(IrTrackMetadataEventV1)), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_track_metadata_event_view.restype = ctypes.c_int32
ams_mel_ir_track_metadata_event_view_v2 = _LIBRARY.ams_mel_ir_track_metadata_event_view_v2
ams_mel_ir_track_metadata_event_view_v2.argtypes = [IrTrackMetadataEventHandle, ctypes.POINTER(ctypes.POINTER(IrTrackMetadataEventV2)), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_track_metadata_event_view_v2.restype = ctypes.c_int32
ams_mel_ir_track_metadata_event_view_v3 = _LIBRARY.ams_mel_ir_track_metadata_event_view_v3
ams_mel_ir_track_metadata_event_view_v3.argtypes = [IrTrackMetadataEventHandle, ctypes.POINTER(ctypes.POINTER(IrTrackMetadataEventV3)), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_track_metadata_event_view_v3.restype = ctypes.c_int32
ams_mel_ir_track_metadata_event_close = _LIBRARY.ams_mel_ir_track_metadata_event_close
ams_mel_ir_track_metadata_event_close.argtypes = [ctypes.POINTER(IrTrackMetadataEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_track_metadata_event_close.restype = ctypes.c_int32
ams_mel_ir_track_submit_update = _LIBRARY.ams_mel_ir_track_submit_update
ams_mel_ir_track_submit_update.argtypes = [IrTrackHandle, ctypes.POINTER(IrTrackDataUpdateV1), ctypes.POINTER(IrTrackUpdateRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_track_submit_update.restype = ctypes.c_int32
ams_mel_ir_track_update_request_wait = _LIBRARY.ams_mel_ir_track_update_request_wait
ams_mel_ir_track_update_request_wait.argtypes = [IrTrackUpdateRequestHandle, ctypes.c_uint32, ctypes.POINTER(IrTrackUpdateResultV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_track_update_request_wait.restype = ctypes.c_int32
ams_mel_ir_track_update_request_close = _LIBRARY.ams_mel_ir_track_update_request_close
ams_mel_ir_track_update_request_close.argtypes = [ctypes.POINTER(IrTrackUpdateRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_track_update_request_close.restype = ctypes.c_int32
ams_mel_ir_track_submit_system_track_data_response = _LIBRARY.ams_mel_ir_track_submit_system_track_data_response
ams_mel_ir_track_submit_system_track_data_response.argtypes = [IrTrackHandle, ctypes.POINTER(IrSystemTrackDataResponseV1), ctypes.POINTER(IrTrackSystemResponseRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_track_submit_system_track_data_response.restype = ctypes.c_int32
ams_mel_ir_track_system_response_request_wait = _LIBRARY.ams_mel_ir_track_system_response_request_wait
ams_mel_ir_track_system_response_request_wait.argtypes = [IrTrackSystemResponseRequestHandle, ctypes.c_uint32, ctypes.POINTER(IrTrackSystemResponseResultV1), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_track_system_response_request_wait.restype = ctypes.c_int32
ams_mel_ir_track_system_response_request_close = _LIBRARY.ams_mel_ir_track_system_response_request_close
ams_mel_ir_track_system_response_request_close.argtypes = [ctypes.POINTER(IrTrackSystemResponseRequestHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_track_system_response_request_close.restype = ctypes.c_int32

# Task 032B1 public common Channel C ABI: private raw declarations only.
_CHANNEL_DIAGNOSTIC = [CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_channel_from_c2 = _LIBRARY.ams_mel_ir_channel_from_c2
ams_mel_ir_channel_from_c2.argtypes = [IrC2Handle, ctypes.POINTER(IrChannelHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_channel_from_c2.restype = ctypes.c_int32
ams_mel_ir_channel_from_stream = _LIBRARY.ams_mel_ir_channel_from_stream
ams_mel_ir_channel_from_stream.argtypes = [IrStreamHandle, ctypes.POINTER(IrChannelHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_channel_from_stream.restype = ctypes.c_int32
ams_mel_ir_channel_from_health = _LIBRARY.ams_mel_ir_channel_from_health
ams_mel_ir_channel_from_health.argtypes = [IrHealthHandle, ctypes.POINTER(IrChannelHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_channel_from_health.restype = ctypes.c_int32
ams_mel_ir_channel_from_instrumentation = _LIBRARY.ams_mel_ir_channel_from_instrumentation
ams_mel_ir_channel_from_instrumentation.argtypes = [IrInstrumentationHandle, ctypes.POINTER(IrChannelHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_channel_from_instrumentation.restype = ctypes.c_int32
ams_mel_ir_channel_from_track = _LIBRARY.ams_mel_ir_channel_from_track
ams_mel_ir_channel_from_track.argtypes = [IrTrackHandle, ctypes.POINTER(IrChannelHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_channel_from_track.restype = ctypes.c_int32
ams_mel_ir_channel_from_stacked = _LIBRARY.ams_mel_ir_channel_from_stacked
ams_mel_ir_channel_from_stacked.argtypes = [IrStackedHandle, ctypes.POINTER(IrChannelHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_channel_from_stacked.restype = ctypes.c_int32
ams_mel_ir_channel_from_scheduling = _LIBRARY.ams_mel_ir_channel_from_scheduling
ams_mel_ir_channel_from_scheduling.argtypes = [IrSchedulingHandle, ctypes.POINTER(IrChannelHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_channel_from_scheduling.restype = ctypes.c_int32
ams_mel_ir_channel_send_keepalive = _LIBRARY.ams_mel_ir_channel_send_keepalive
ams_mel_ir_channel_send_keepalive.argtypes = [IrChannelHandle, ctypes.POINTER(IrReturnRequestHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_channel_send_keepalive.restype = ctypes.c_int32
ams_mel_ir_channel_submit_comms_test = _LIBRARY.ams_mel_ir_channel_submit_comms_test
ams_mel_ir_channel_submit_comms_test.argtypes = [IrChannelHandle, ctypes.POINTER(IrChannelCommsTestRequestV1), ctypes.POINTER(IrChannelCommsRequestHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_channel_submit_comms_test.restype = ctypes.c_int32
ams_mel_ir_channel_get_capabilities = _LIBRARY.ams_mel_ir_channel_get_capabilities
ams_mel_ir_channel_get_capabilities.argtypes = [IrChannelHandle, ctypes.POINTER(IrChannelCapabilityHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_channel_get_capabilities.restype = ctypes.c_int32
ams_mel_ir_channel_disable = _LIBRARY.ams_mel_ir_channel_disable
ams_mel_ir_channel_disable.argtypes = [IrChannelHandle, ctypes.POINTER(ctypes.c_uint32), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_channel_disable.restype = ctypes.c_int32
ams_mel_ir_channel_close = _LIBRARY.ams_mel_ir_channel_close
ams_mel_ir_channel_close.argtypes = [ctypes.POINTER(IrChannelHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_channel_close.restype = ctypes.c_int32

IrChannelCommsMetadataHandle = ctypes.c_void_p

AMS_MEL_IR_LF_INITIALIZING = 0
AMS_MEL_IR_LF_NORMAL = 1
AMS_MEL_IR_LF_DEGRADED = 2
AMS_MEL_IR_LF_FAULT_NONE = 0
AMS_MEL_IR_LF_FAULT_CAUTION = 1
AMS_MEL_IR_LF_FAULT_WARNING = 2
AMS_MEL_IR_LF_FAULT_FAILED = 3
IrLfStatusMetadataHandle = ctypes.c_void_p
IrLfStatusEventHandle = ctypes.c_void_p


class IrLfStatusV1(ctypes.Structure):
    _fields_ = [("aperture_config_id", StringViewV1), ("lf_id", ctypes.c_uint32),
                ("status", ctypes.c_uint32), ("fault", ctypes.c_uint32)]


ams_mel_ir_health_lf_status_open = getattr(_LIBRARY, "ams_mel_ir_health_lf_status_open", None)
if ams_mel_ir_health_lf_status_open is not None:
    ams_mel_ir_health_lf_status_open.argtypes = [IrHealthHandle, ctypes.c_size_t, ctypes.POINTER(IrLfStatusMetadataHandle), ctypes.POINTER(ctypes.c_uint32), CharPointer, ctypes.c_size_t, SizePointer]
    ams_mel_ir_health_lf_status_open.restype = ctypes.c_int32
ams_mel_ir_lf_status_receive = getattr(_LIBRARY, "ams_mel_ir_lf_status_receive", None)
if ams_mel_ir_lf_status_receive is not None:
    ams_mel_ir_lf_status_receive.argtypes = [IrLfStatusMetadataHandle, ctypes.c_uint32, ctypes.POINTER(IrLfStatusEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
    ams_mel_ir_lf_status_receive.restype = ctypes.c_int32
ams_mel_ir_lf_status_get_counters = getattr(_LIBRARY, "ams_mel_ir_lf_status_get_counters", None)
if ams_mel_ir_lf_status_get_counters is not None:
    ams_mel_ir_lf_status_get_counters.argtypes = [IrLfStatusMetadataHandle, ctypes.POINTER(IrC2MetadataCountersV1), CharPointer, ctypes.c_size_t, SizePointer]
    ams_mel_ir_lf_status_get_counters.restype = ctypes.c_int32
ams_mel_ir_lf_status_close = getattr(_LIBRARY, "ams_mel_ir_lf_status_close", None)
if ams_mel_ir_lf_status_close is not None:
    ams_mel_ir_lf_status_close.argtypes = [ctypes.POINTER(IrLfStatusMetadataHandle), CharPointer, ctypes.c_size_t, SizePointer]
    ams_mel_ir_lf_status_close.restype = ctypes.c_int32
ams_mel_ir_lf_status_event_view = getattr(_LIBRARY, "ams_mel_ir_lf_status_event_view", None)
if ams_mel_ir_lf_status_event_view is not None:
    ams_mel_ir_lf_status_event_view.argtypes = [IrLfStatusEventHandle, ctypes.POINTER(ctypes.POINTER(IrLfStatusV1)), CharPointer, ctypes.c_size_t, SizePointer]
    ams_mel_ir_lf_status_event_view.restype = ctypes.c_int32
ams_mel_ir_lf_status_event_close = getattr(_LIBRARY, "ams_mel_ir_lf_status_event_close", None)
if ams_mel_ir_lf_status_event_close is not None:
    ams_mel_ir_lf_status_event_close.argtypes = [ctypes.POINTER(IrLfStatusEventHandle), CharPointer, ctypes.c_size_t, SizePointer]
    ams_mel_ir_lf_status_event_close.restype = ctypes.c_int32

IrLos3dHandle = ctypes.c_void_p
AMS_MEL_IR_LOS3D_BODY = 0
AMS_MEL_IR_LOS3D_MFA = 1
AMS_MEL_IR_LOS3D_NED = 2


class IrLos3dV1(ctypes.Structure):
    _fields_ = [
        ("timestamp_ns", ctypes.c_int64),
        ("slant_range", ctypes.c_double),
        ("slant_range_error", ctypes.c_double),
        ("slant_range_rate", ctypes.c_double),
        ("slant_range_rate_error", ctypes.c_double),
        ("rv_rv", ctypes.c_double),
        ("rv_rh", ctypes.c_double),
        ("rh_rh", ctypes.c_double),
        ("ps_rv", ctypes.c_double),
        ("ps_rh", ctypes.c_double),
        ("ps_ps", ctypes.c_double),
        ("azimuth", ctypes.c_double),
        ("elevation", ctypes.c_double),
        ("azimuth_uncertainty", ctypes.c_double),
        ("elevation_uncertainty", ctypes.c_double),
        ("latitude", ctypes.c_double),
        ("longitude", ctypes.c_double),
        ("altitude", ctypes.c_double),
        ("reference_frame", ctypes.c_uint32),
    ]


ams_mel_ir_image_los3d_open = getattr(_LIBRARY, "ams_mel_ir_image_los3d_open", None)
if ams_mel_ir_image_los3d_open is not None:
    ams_mel_ir_image_los3d_open.argtypes = [IrStreamHandle, ctypes.c_size_t, ctypes.POINTER(IrLos3dHandle), ctypes.POINTER(ctypes.c_uint32), *_CHANNEL_DIAGNOSTIC]
    ams_mel_ir_image_los3d_open.restype = ctypes.c_int32
ams_mel_ir_stacked_los3d_open = getattr(_LIBRARY, "ams_mel_ir_stacked_los3d_open", None)
if ams_mel_ir_stacked_los3d_open is not None:
    ams_mel_ir_stacked_los3d_open.argtypes = [IrStackedHandle, ctypes.c_size_t, ctypes.POINTER(IrLos3dHandle), ctypes.POINTER(ctypes.c_uint32), *_CHANNEL_DIAGNOSTIC]
    ams_mel_ir_stacked_los3d_open.restype = ctypes.c_int32
ams_mel_ir_los3d_receive = getattr(_LIBRARY, "ams_mel_ir_los3d_receive", None)
if ams_mel_ir_los3d_receive is not None:
    ams_mel_ir_los3d_receive.argtypes = [IrLos3dHandle, ctypes.c_uint32, ctypes.POINTER(IrLos3dV1), *_CHANNEL_DIAGNOSTIC]
    ams_mel_ir_los3d_receive.restype = ctypes.c_int32
ams_mel_ir_los3d_get_counters = getattr(_LIBRARY, "ams_mel_ir_los3d_get_counters", None)
if ams_mel_ir_los3d_get_counters is not None:
    ams_mel_ir_los3d_get_counters.argtypes = [IrLos3dHandle, ctypes.POINTER(IrC2MetadataCountersV1), *_CHANNEL_DIAGNOSTIC]
    ams_mel_ir_los3d_get_counters.restype = ctypes.c_int32
ams_mel_ir_los3d_close = getattr(_LIBRARY, "ams_mel_ir_los3d_close", None)
if ams_mel_ir_los3d_close is not None:
    ams_mel_ir_los3d_close.argtypes = [ctypes.POINTER(IrLos3dHandle), *_CHANNEL_DIAGNOSTIC]
    ams_mel_ir_los3d_close.restype = ctypes.c_int32

ams_mel_ir_channel_comms_metadata_open = _LIBRARY.ams_mel_ir_channel_comms_metadata_open
ams_mel_ir_channel_comms_metadata_open.argtypes = [IrChannelHandle, ctypes.c_size_t, ctypes.POINTER(IrChannelCommsMetadataHandle), ctypes.POINTER(ctypes.c_uint32), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_channel_comms_metadata_open.restype = ctypes.c_int32
ams_mel_ir_channel_comms_metadata_receive = _LIBRARY.ams_mel_ir_channel_comms_metadata_receive
ams_mel_ir_channel_comms_metadata_receive.argtypes = [IrChannelCommsMetadataHandle, ctypes.c_uint32, ctypes.POINTER(IrChannelCommsTestReportV1), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_channel_comms_metadata_receive.restype = ctypes.c_int32
ams_mel_ir_channel_comms_metadata_get_counters = _LIBRARY.ams_mel_ir_channel_comms_metadata_get_counters
ams_mel_ir_channel_comms_metadata_get_counters.argtypes = [IrChannelCommsMetadataHandle, ctypes.POINTER(IrC2MetadataCountersV1), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_channel_comms_metadata_get_counters.restype = ctypes.c_int32
ams_mel_ir_channel_comms_metadata_close = _LIBRARY.ams_mel_ir_channel_comms_metadata_close
ams_mel_ir_channel_comms_metadata_close.argtypes = [ctypes.POINTER(IrChannelCommsMetadataHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_channel_comms_metadata_close.restype = ctypes.c_int32

# Task 033B: private raw RF DataMEL declarations. No public Python RF API.
RfAdminHandle = ctypes.c_void_p
RfC2Handle = ctypes.c_void_p
RfDataHandle = ctypes.c_void_p
RfMfaInfoHandle = ctypes.c_void_p

AMS_MEL_RF_JOB_DATA_FORMAT_DIRECT_INT8 = 0
AMS_MEL_RF_JOB_DATA_FORMAT_DIRECT_INT16 = 1
AMS_MEL_RF_JOB_DATA_FORMAT_COMPLEX_INT8 = 2
AMS_MEL_RF_JOB_DATA_FORMAT_COMPLEX_INT16 = 3
AMS_MEL_RF_JOB_DATA_FORMAT_AMS_VITA_SMALL = 4
AMS_MEL_RF_JOB_DATA_FORMAT_AMS_VITA_MEDIUM = 5
AMS_MEL_RF_JOB_DATA_FORMAT_AMS_VITA_LARGE = 6
AMS_MEL_RF_JOB_DATA_FORMAT_AMS_VITA_EXTRA_LARGE = 7
AMS_MEL_RF_JOB_DATA_FORMAT_PDW_TYPE1 = 8
AMS_MEL_RF_JOB_DATA_FORMAT_PDW_TYPE2 = 9
AMS_MEL_RF_JOB_DATA_FORMAT_PDW_TYPE3 = 10
AMS_MEL_RF_JOB_DATA_FORMAT_LF_TYPE1 = 11
AMS_MEL_RF_JOB_DATA_FORMAT_LF_TYPE2 = 12
AMS_MEL_RF_JOB_DATA_FORMAT_LF_TYPE3 = 13


class RfFrequencyRangeV1(ctypes.Structure):
    _fields_ = [("min_hz", ctypes.c_double), ("max_hz", ctypes.c_double)]


class RfFrequencyRangeSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfFrequencyRangeV1)), ("size", ctypes.c_size_t)]


class RfFaceInfoV1(ctypes.Structure):
    _fields_ = [
        ("face_id", ctypes.c_uint32),
        ("supports_receive", ctypes.c_uint32),
        ("supports_transmit", ctypes.c_uint32),
        ("requires_endpoint_association", ctypes.c_uint32),
        ("agc_processing_time_fs", ctypes.c_int64),
        ("min_job_request_lead_time_fs", ctypes.c_int64),
        ("max_job_request_lead_time_fs", ctypes.c_int64),
        ("min_job_detail_lead_time_fs", ctypes.c_int64),
        ("tx_rx_switching_time_fs", ctypes.c_int64),
        ("rx_tx_switching_time_fs", ctypes.c_int64),
        ("tx_tx_switching_time_fs", ctypes.c_int64),
        ("rx_rx_switching_time_fs", ctypes.c_int64),
        ("rx_frequency_ranges", RfFrequencyRangeSpanV1),
        ("tx_frequency_ranges", RfFrequencyRangeSpanV1),
        ("sample_frequency_ranges", RfFrequencyRangeSpanV1),
    ]


class RfFaceInfoSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfFaceInfoV1)), ("size", ctypes.c_size_t)]


RfPhysicalDataHandle = ctypes.c_void_p
RfTxPowerModeSnapshotHandle = ctypes.c_void_p


class RfTxPowerModeV1(ctypes.Structure):
    _fields_ = [("tx_power_mode_id", ctypes.c_uint32), ("is_linear_operation", ctypes.c_uint32),
                ("tx_power_level", ctypes.c_uint32), ("tx_frequency_ranges", RfFrequencyRangeSpanV1),
                ("max_tx_duty_factor", ctypes.c_double), ("max_tx_pulse_width_ns", ctypes.c_int64),
                ("max_tx_atten", ctypes.c_double), ("tx_atten_step_size", ctypes.c_double)]


class RfTxPowerModeSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfTxPowerModeV1)), ("size", ctypes.c_size_t)]


class RfEulerV1(ctypes.Structure):
    _fields_ = [("roll_rad", ctypes.c_double), ("pitch_rad", ctypes.c_double), ("yaw_rad", ctypes.c_double)]


class RfComponentLocationV1(ctypes.Structure):
    _fields_ = [("offset_x_m", ctypes.c_double), ("offset_y_m", ctypes.c_double),
                ("offset_z_m", ctypes.c_double), ("key", StringViewV1), ("system_name", StringViewV1)]


class RfPhysicalDataV1(ctypes.Structure):
    _fields_ = [("antenna_height_m", ctypes.c_double), ("antenna_width_m", ctypes.c_double),
                ("lattice_angle_rad", ctypes.c_double), ("location", RfComponentLocationV1),
                ("orientation", RfEulerV1), ("boresight", RfEulerV1)]


class RfMfaInfoV1(ctypes.Structure):
    _fields_ = [
        ("reported_num_faces", ctypes.c_uint64),
        ("contains_open_additions", ctypes.c_uint32),
        ("scheduler_resolution_fs", ctypes.c_int64),
        ("max_user_defined_context_bytes", ctypes.c_uint64),
        ("supported_data_formats", U32SpanV1),
        ("faces", RfFaceInfoSpanV1),
    ]


ams_mel_rf_data_get_tx_power_modes = _LIBRARY.ams_mel_rf_data_get_tx_power_modes
ams_mel_rf_data_get_tx_power_modes.argtypes = [RfDataHandle, ctypes.c_uint32, ctypes.POINTER(RfTxPowerModeSnapshotHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_data_get_tx_power_modes.restype = ctypes.c_int32
ams_mel_rf_data_get_tx_power_mode = _LIBRARY.ams_mel_rf_data_get_tx_power_mode
ams_mel_rf_data_get_tx_power_mode.argtypes = [RfDataHandle, ctypes.c_uint32, ctypes.c_uint32, ctypes.POINTER(RfTxPowerModeSnapshotHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_data_get_tx_power_mode.restype = ctypes.c_int32
ams_mel_rf_tx_power_mode_snapshot_view = _LIBRARY.ams_mel_rf_tx_power_mode_snapshot_view
ams_mel_rf_tx_power_mode_snapshot_view.argtypes = [RfTxPowerModeSnapshotHandle, ctypes.POINTER(RfTxPowerModeSpanV1), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_tx_power_mode_snapshot_view.restype = ctypes.c_int32
ams_mel_rf_tx_power_mode_snapshot_close = _LIBRARY.ams_mel_rf_tx_power_mode_snapshot_close
ams_mel_rf_tx_power_mode_snapshot_close.argtypes = [ctypes.POINTER(RfTxPowerModeSnapshotHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_tx_power_mode_snapshot_close.restype = ctypes.c_int32

ams_mel_rf_admin_get_provider_version = getattr(_LIBRARY, "ams_mel_rf_admin_get_provider_version", None)
if ams_mel_rf_admin_get_provider_version is not None:
    ams_mel_rf_admin_get_provider_version.argtypes = [
        RfAdminHandle, ctypes.POINTER(ProviderVersionV1), *_CHANNEL_DIAGNOSTIC
    ]
    ams_mel_rf_admin_get_provider_version.restype = ctypes.c_int32
ams_mel_rf_admin_open = _LIBRARY.ams_mel_rf_admin_open
ams_mel_rf_admin_open.argtypes = [
    ctypes.c_char_p, ctypes.c_char_p, ctypes.POINTER(RfAdminHandle), *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_admin_open.restype = ctypes.c_int32
ams_mel_rf_admin_command_state = _LIBRARY.ams_mel_rf_admin_command_state
ams_mel_rf_admin_command_state.argtypes = [
    RfAdminHandle, ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32), *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_admin_command_state.restype = ctypes.c_int32
ams_mel_rf_admin_close = _LIBRARY.ams_mel_rf_admin_close
ams_mel_rf_admin_close.argtypes = [ctypes.POINTER(RfAdminHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_admin_close.restype = ctypes.c_int32
ams_mel_rf_c2_get_provider_version = getattr(_LIBRARY, "ams_mel_rf_c2_get_provider_version", None)
if ams_mel_rf_c2_get_provider_version is not None:
    ams_mel_rf_c2_get_provider_version.argtypes = [
        RfC2Handle, ctypes.POINTER(ProviderVersionV1), *_CHANNEL_DIAGNOSTIC
    ]
    ams_mel_rf_c2_get_provider_version.restype = ctypes.c_int32
ams_mel_rf_c2_open = _LIBRARY.ams_mel_rf_c2_open
ams_mel_rf_c2_open.argtypes = [
    ctypes.c_char_p, ctypes.c_char_p, ctypes.POINTER(RfC2Handle), *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_c2_open.restype = ctypes.c_int32
ams_mel_rf_c2_close = _LIBRARY.ams_mel_rf_c2_close
ams_mel_rf_c2_close.argtypes = [ctypes.POINTER(RfC2Handle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_c2_close.restype = ctypes.c_int32
RfVaRequestHandle = ctypes.c_void_p
RfVaHandle = ctypes.c_void_p
RfVaInstanceListHandle = ctypes.c_void_p
RfVaInstanceStatusReportHandle = ctypes.c_void_p
RfVirtualApertureStatus = ctypes.c_uint32
RF_VA_STATUS_NONE = 0
RF_VA_STATUS_OPERATIONAL = 1
RF_VA_STATUS_DEGRADED = 2
RF_VA_STATUS_FAILED = 3


class RfVaLocalFunctionStatusV1(ctypes.Structure):
    _fields_ = [("local_function_type_id", ctypes.c_uint32), ("statuses", U32SpanV1)]


class RfVaLocalFunctionStatusSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfVaLocalFunctionStatusV1)), ("size", ctypes.c_size_t)]


class RfVaInstanceStatusReportV1(ctypes.Structure):
    _fields_ = [("va_instance_id", ctypes.c_uint32), ("status", RfVirtualApertureStatus),
                ("local_functions", RfVaLocalFunctionStatusSpanV1)]


# Private raw ABI only: no public Python RF query API.
ams_mel_rf_virtual_aperture_get_id = _LIBRARY.ams_mel_rf_virtual_aperture_get_id
ams_mel_rf_virtual_aperture_get_id.argtypes = [RfVaHandle, ctypes.POINTER(ctypes.c_uint32), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_virtual_aperture_get_id.restype = ctypes.c_int32
ams_mel_rf_virtual_aperture_get_status = _LIBRARY.ams_mel_rf_virtual_aperture_get_status
ams_mel_rf_virtual_aperture_get_status.argtypes = [RfVaHandle, ctypes.POINTER(RfVirtualApertureStatus), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_virtual_aperture_get_status.restype = ctypes.c_int32
ams_mel_rf_virtual_aperture_get_instance_status = _LIBRARY.ams_mel_rf_virtual_aperture_get_instance_status
ams_mel_rf_virtual_aperture_get_instance_status.argtypes = [RfVaHandle, ctypes.c_uint32, ctypes.POINTER(RfVirtualApertureStatus), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_virtual_aperture_get_instance_status.restype = ctypes.c_int32
ams_mel_rf_virtual_aperture_get_all_instances = _LIBRARY.ams_mel_rf_virtual_aperture_get_all_instances
ams_mel_rf_virtual_aperture_get_all_instances.argtypes = [RfVaHandle, ctypes.POINTER(RfVaInstanceListHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_virtual_aperture_get_all_instances.restype = ctypes.c_int32
ams_mel_rf_virtual_aperture_get_instances = _LIBRARY.ams_mel_rf_virtual_aperture_get_instances
ams_mel_rf_virtual_aperture_get_instances.argtypes = [RfVaHandle, ctypes.c_uint32, ctypes.POINTER(RfVaInstanceListHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_virtual_aperture_get_instances.restype = ctypes.c_int32
ams_mel_rf_va_instance_list_view = _LIBRARY.ams_mel_rf_va_instance_list_view
ams_mel_rf_va_instance_list_view.argtypes = [RfVaInstanceListHandle, ctypes.POINTER(U32SpanV1), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_va_instance_list_view.restype = ctypes.c_int32
ams_mel_rf_va_instance_list_close = _LIBRARY.ams_mel_rf_va_instance_list_close
ams_mel_rf_va_instance_list_close.argtypes = [ctypes.POINTER(RfVaInstanceListHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_va_instance_list_close.restype = ctypes.c_int32
ams_mel_rf_virtual_aperture_get_instance_status_report = _LIBRARY.ams_mel_rf_virtual_aperture_get_instance_status_report
ams_mel_rf_virtual_aperture_get_instance_status_report.argtypes = [RfVaHandle, ctypes.c_uint32, ctypes.POINTER(RfVaInstanceStatusReportHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_virtual_aperture_get_instance_status_report.restype = ctypes.c_int32
ams_mel_rf_va_instance_status_report_view = _LIBRARY.ams_mel_rf_va_instance_status_report_view
ams_mel_rf_va_instance_status_report_view.argtypes = [RfVaInstanceStatusReportHandle, ctypes.POINTER(ctypes.POINTER(RfVaInstanceStatusReportV1)), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_va_instance_status_report_view.restype = ctypes.c_int32
ams_mel_rf_va_instance_status_report_close = _LIBRARY.ams_mel_rf_va_instance_status_report_close
ams_mel_rf_va_instance_status_report_close.argtypes = [ctypes.POINTER(RfVaInstanceStatusReportHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_va_instance_status_report_close.restype = ctypes.c_int32


class RfVaConfigV1(ctypes.Structure):
    _fields_ = [("va_definition_id", ctypes.c_uint32), ("priority", ctypes.c_uint32),
                ("local_function_info", StringViewSpanV1),
                ("va_definition_file_info", StringViewV1),
                ("capability_ids", UciIdSpanV1)]


class RfVaResultV1(ctypes.Structure):
    _fields_ = [("error_code", ctypes.c_uint32)]


class RfVaInfoV1(ctypes.Structure):
    _fields_ = [("va_instance_ids", U32SpanV1),
                ("element_group_labels", StringViewSpanV1),
                ("is_single_group", ctypes.c_uint32)]


RfJobRequestHandle = ctypes.c_void_p
RfJobHandle = ctypes.c_void_p


class RfRxElementGroupConfigV1(ctypes.Structure):
    _fields_ = [("label", StringViewV1), ("desired_duty_factor", ctypes.c_double),
                ("expected_center_frequencies", RfFrequencyRangeSpanV1),
                ("endpoint_ids", U64SpanV1), ("data_pipe_label", StringViewV1)]


class RfJobRequestConfigV1(ctypes.Structure):
    _fields_ = [("request_id", ctypes.c_uint32), ("priority", ctypes.c_uint32),
                ("precedence_within_priority", ctypes.c_uint32),
                ("is_interruptable", ctypes.c_uint32),
                ("instance_selection", U32SpanV1), ("rx_group", RfRxElementGroupConfigV1)]


class RfUtcTimeV1(ctypes.Structure):
    _fields_ = [("seconds", ctypes.c_int64), ("fractional_femtoseconds", ctypes.c_int64)]


class RfRxDataPipeEndpointConfigV1(ctypes.Structure):
    _fields_ = [("data_pipe_label", StringViewV1), ("endpoint_ids", U64SpanV1)]


class RfRxDataPipeEndpointConfigSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfRxDataPipeEndpointConfigV1)), ("size", ctypes.c_size_t)]


class RfRxElementGroupConfigV2(ctypes.Structure):
    _fields_ = [("label", StringViewV1), ("desired_duty_factor", ctypes.c_double),
                ("expected_center_frequencies", RfFrequencyRangeSpanV1),
                ("data_pipe_endpoint_configs", RfRxDataPipeEndpointConfigSpanV1)]


class RfRxElementGroupConfigSpanV2(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfRxElementGroupConfigV2)), ("size", ctypes.c_size_t)]


class RfJobRequestConfigV2(ctypes.Structure):
    _fields_ = [("request_id", ctypes.c_uint32), ("priority", ctypes.c_uint32),
                ("precedence_within_priority", ctypes.c_uint32), ("is_interruptable", ctypes.c_uint32),
                ("instance_selection", U32SpanV1), ("rx_groups", RfRxElementGroupConfigSpanV2),
                ("min_start_time", RfUtcTimeV1), ("max_complete_time", RfUtcTimeV1),
                ("duration_femtoseconds", ctypes.c_int64), ("capability_id", U8SpanV1),
                ("activity_id", U8SpanV1), ("tx_power_mode_ids", U32SpanV1),
                ("lookahead_femtoseconds", ctypes.c_int64)]


RfPointingKind = ctypes.c_uint32
RF_POINTING_ECEF = 0
RF_POINTING_LLA = 1
RF_POINTING_PLATFORM_RELATIVE = 2
RF_POINTING_FACE_RELATIVE = 3
RF_POINTING_BASELINE_RELATIVE = 4


class RfVector3V1(ctypes.Structure):
    _fields_ = [
        ("x", ctypes.c_double),
        ("y", ctypes.c_double),
        ("z", ctypes.c_double),
    ]


class RfAzElV1(ctypes.Structure):
    _fields_ = [
        ("azimuth_rad", ctypes.c_double),
        ("elevation_rad", ctypes.c_double),
    ]


class RfEcefPointingV1(ctypes.Structure):
    _fields_ = [
        ("location_m", RfVector3V1),
        ("velocity_mps", RfVector3V1),
        ("time_of_validity", RfUtcTimeV1),
    ]


class RfLlaPointingV1(ctypes.Structure):
    _fields_ = [
        ("latitude_rad", ctypes.c_double),
        ("longitude_rad", ctypes.c_double),
        ("altitude_m", ctypes.c_double),
        ("velocity_north_mps", ctypes.c_double),
        ("velocity_east_mps", ctypes.c_double),
        ("velocity_down_mps", ctypes.c_double),
        ("time_of_validity", RfUtcTimeV1),
    ]


class RfPointingV1(ctypes.Structure):
    _fields_ = [
        ("kind", RfPointingKind),
        ("ecef", RfEcefPointingV1),
        ("lla", RfLlaPointingV1),
        ("platform_relative", RfAzElV1),
        ("face_relative", RfAzElV1),
        ("baseline_relative_conic_rad", ctypes.c_double),
    ]


class RfPointingSpanV1(ctypes.Structure):
    _fields_ = [
        ("data", ctypes.POINTER(RfPointingV1)),
        ("size", ctypes.c_size_t),
    ]


class RfRxElementGroupConfigV3(ctypes.Structure):
    _fields_ = [
        ("group", RfRxElementGroupConfigV2),
        ("expected_pointing_angles", RfPointingSpanV1),
    ]


class RfRxElementGroupConfigSpanV3(ctypes.Structure):
    _fields_ = [
        ("data", ctypes.POINTER(RfRxElementGroupConfigV3)),
        ("size", ctypes.c_size_t),
    ]


class RfJobRequestConfigV3(ctypes.Structure):
    _fields_ = [
        ("request_id", ctypes.c_uint32),
        ("priority", ctypes.c_uint32),
        ("precedence_within_priority", ctypes.c_uint32),
        ("is_interruptable", ctypes.c_uint32),
        ("instance_selection", U32SpanV1),
        ("rx_groups", RfRxElementGroupConfigSpanV3),
        ("min_start_time", RfUtcTimeV1),
        ("max_complete_time", RfUtcTimeV1),
        ("duration_femtoseconds", ctypes.c_int64),
        ("capability_id", U8SpanV1),
        ("activity_id", U8SpanV1),
        ("tx_power_mode_ids", U32SpanV1),
        ("lookahead_femtoseconds", ctypes.c_int64),
        ("has_estimated_stab_point", ctypes.c_uint32),
        ("estimated_stab_point", RfPointingV1),
    ]

RfElementGroupMode = ctypes.c_uint32
RF_ELEMENT_GROUP_MODE_RX, RF_ELEMENT_GROUP_MODE_TX = 0, 1


class RfTxElementGroupConfigV1(ctypes.Structure):
    _fields_ = [("label", StringViewV1), ("tx_power_level", ctypes.c_uint32),
                ("desired_duty_factor", ctypes.c_double),
                ("expected_center_frequencies", RfFrequencyRangeSpanV1)]


class RfJobElementGroupConfigV4(ctypes.Structure):
    _fields_ = [("mode", RfElementGroupMode), ("rx", RfRxElementGroupConfigV3),
                ("tx", RfTxElementGroupConfigV1)]


class RfJobElementGroupConfigSpanV4(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfJobElementGroupConfigV4)), ("size", ctypes.c_size_t)]


class RfJobRequestConfigV4(ctypes.Structure):
    _fields_ = [("request_id", ctypes.c_uint32), ("priority", ctypes.c_uint32),
                ("precedence_within_priority", ctypes.c_uint32), ("is_interruptable", ctypes.c_uint32),
                ("instance_selection", U32SpanV1), ("element_groups", RfJobElementGroupConfigSpanV4),
                ("min_start_time", RfUtcTimeV1), ("max_complete_time", RfUtcTimeV1),
                ("duration_femtoseconds", ctypes.c_int64), ("capability_id", U8SpanV1),
                ("activity_id", U8SpanV1), ("tx_power_mode_ids", U32SpanV1),
                ("lookahead_femtoseconds", ctypes.c_int64), ("has_estimated_stab_point", ctypes.c_uint32),
                ("estimated_stab_point", RfPointingV1)]


# Pinned sentinel aliases ordinary zero relative start; not INT64_MAX.
AMS_MEL_RF_JOB_INTERVAL_CONTINUE_FROM_PREVIOUS_FS = 0

class RfReceiveEventConfigV1(ctypes.Structure):
    _fields_ = [
        ("event_id", ctypes.c_uint32),
        ("element_group_label", StringViewV1),
        ("start_femtoseconds", ctypes.c_int64),
        ("duration_femtoseconds", ctypes.c_int64),
        ("center_frequency_hz", ctypes.c_double),
        ("sample_frequency_hz", ctypes.c_double),
        ("agc_processing_iterations", ctypes.c_uint64),
        ("ignored_post_agc_iterations", ctypes.c_uint64),
        ("max_extension_femtoseconds", ctypes.c_int64),
    ]

class RfReceiveEventConfigSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfReceiveEventConfigV1)), ("size", ctypes.c_size_t)]

class RfJobIntervalConfigV1(ctypes.Structure):
    _fields_ = [
        ("interval_start_femtoseconds", ctypes.c_int64),
        ("interval_id", ctypes.c_uint32),
        ("interval_starting_gap_femtoseconds", ctypes.c_int64),
        ("sequence_duration_femtoseconds", ctypes.c_int64),
        ("sequence_repeat_count", ctypes.c_uint64),
        ("calibration_duration_femtoseconds", ctypes.c_int64),
        ("interval_ending_gap_femtoseconds", ctypes.c_int64),
        ("phase_coherence_with_prior", ctypes.c_uint32),
        ("iterations_per_signal", ctypes.c_uint64),
        ("max_data_rate_bps", ctypes.c_double),
        ("max_sample_rate_hz", ctypes.c_double),
        ("job_details_id", ctypes.c_uint32),
        ("receive_events", RfReceiveEventConfigSpanV1),
    ]

class RfJobIntervalConfigSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfJobIntervalConfigV1)), ("size", ctypes.c_size_t)]

class RfJobResultV1(ctypes.Structure):
    _fields_ = [("error_code", ctypes.c_uint32)]


class RfJobInfoV1(ctypes.Structure):
    _fields_ = [("actual_start_seconds", ctypes.c_int64),
                ("actual_start_femtoseconds", ctypes.c_int64),
                ("total_job_duration_femtoseconds", ctypes.c_int64),
                ("va_instance_id", ctypes.c_uint32),
                ("va_definition_id", ctypes.c_uint32),
                ("job_details_id", ctypes.c_uint32),
                ("job_request_id", ctypes.c_uint32),
                ("lookahead_femtoseconds", ctypes.c_int64),
                ("rx_stream_ids", U32SpanV1)]


AMS_MEL_RF_JOB_STATUS_NONE = 0
AMS_MEL_RF_JOB_STATUS_IN_PROGRESS = 1
AMS_MEL_RF_JOB_STATUS_COMPLETE = 2
AMS_MEL_RF_JOB_STATUS_FAILED_INVALID_ID = 3
AMS_MEL_RF_JOB_STATUS_FAILED_INTERRUPTED = 4
AMS_MEL_RF_JOB_STATUS_FAILED_INVALID_STATE = 5
AMS_MEL_RF_CANCEL_ERROR_NONE = 0


class RfJobCancelResultV1(ctypes.Structure):
    _fields_ = [("cancelled", ctypes.c_uint32), ("error_code", ctypes.c_uint32)]


ams_mel_rf_c2_submit_virtual_aperture = _LIBRARY.ams_mel_rf_c2_submit_virtual_aperture
ams_mel_rf_c2_submit_virtual_aperture.argtypes = [
    RfC2Handle, ctypes.POINTER(RfVaConfigV1), ctypes.POINTER(RfVaRequestHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_c2_submit_virtual_aperture.restype = ctypes.c_int32
ams_mel_rf_virtual_aperture_request_wait = _LIBRARY.ams_mel_rf_virtual_aperture_request_wait
ams_mel_rf_virtual_aperture_request_wait.argtypes = [
    RfVaRequestHandle, ctypes.c_uint32, ctypes.POINTER(RfVaResultV1), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_virtual_aperture_request_wait.restype = ctypes.c_int32
ams_mel_rf_virtual_aperture_request_claim = _LIBRARY.ams_mel_rf_virtual_aperture_request_claim
ams_mel_rf_virtual_aperture_request_claim.argtypes = [
    RfVaRequestHandle, ctypes.POINTER(RfVaHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_virtual_aperture_request_claim.restype = ctypes.c_int32
ams_mel_rf_virtual_aperture_request_close = _LIBRARY.ams_mel_rf_virtual_aperture_request_close
ams_mel_rf_virtual_aperture_request_close.argtypes = [
    ctypes.POINTER(RfVaRequestHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_virtual_aperture_request_close.restype = ctypes.c_int32
ams_mel_rf_virtual_aperture_view = _LIBRARY.ams_mel_rf_virtual_aperture_view
ams_mel_rf_virtual_aperture_view.argtypes = [
    RfVaHandle, ctypes.POINTER(ctypes.POINTER(RfVaInfoV1)), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_virtual_aperture_view.restype = ctypes.c_int32
ams_mel_rf_virtual_aperture_close = _LIBRARY.ams_mel_rf_virtual_aperture_close
ams_mel_rf_virtual_aperture_close.argtypes = [ctypes.POINTER(RfVaHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_virtual_aperture_close.restype = ctypes.c_int32

ams_mel_rf_virtual_aperture_submit_job = _LIBRARY.ams_mel_rf_virtual_aperture_submit_job
ams_mel_rf_virtual_aperture_submit_job.argtypes = [
    RfVaHandle, ctypes.POINTER(RfJobRequestConfigV1), ctypes.POINTER(RfJobRequestHandle),
    *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_virtual_aperture_submit_job.restype = ctypes.c_int32
ams_mel_rf_job_request_wait = _LIBRARY.ams_mel_rf_job_request_wait
ams_mel_rf_job_request_wait.argtypes = [
    RfJobRequestHandle, ctypes.c_uint32, ctypes.POINTER(RfJobResultV1), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_request_wait.restype = ctypes.c_int32
ams_mel_rf_job_request_claim = _LIBRARY.ams_mel_rf_job_request_claim
ams_mel_rf_job_request_claim.argtypes = [
    RfJobRequestHandle, ctypes.POINTER(RfJobHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_request_claim.restype = ctypes.c_int32
ams_mel_rf_job_request_close = _LIBRARY.ams_mel_rf_job_request_close
ams_mel_rf_job_request_close.argtypes = [ctypes.POINTER(RfJobRequestHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_request_close.restype = ctypes.c_int32
ams_mel_rf_job_view = _LIBRARY.ams_mel_rf_job_view
ams_mel_rf_job_view.argtypes = [RfJobHandle, ctypes.POINTER(ctypes.POINTER(RfJobInfoV1)),
                                *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_view.restype = ctypes.c_int32
ams_mel_rf_job_add_rx_intervals = _LIBRARY.ams_mel_rf_job_add_rx_intervals
ams_mel_rf_job_add_rx_intervals.argtypes = [RfJobHandle, RfJobIntervalConfigSpanV1, *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_add_rx_intervals.restype = ctypes.c_int32
ams_mel_rf_job_flush = _LIBRARY.ams_mel_rf_job_flush
ams_mel_rf_job_flush.argtypes = [RfJobHandle, *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_flush.restype = ctypes.c_int32
ams_mel_rf_job_cancel_remaining_intervals = _LIBRARY.ams_mel_rf_job_cancel_remaining_intervals
ams_mel_rf_job_cancel_remaining_intervals.argtypes = [RfJobHandle, *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_cancel_remaining_intervals.restype = ctypes.c_int32
ams_mel_rf_job_extend_event = _LIBRARY.ams_mel_rf_job_extend_event
ams_mel_rf_job_extend_event.argtypes = [RfJobHandle, ctypes.c_uint32, ctypes.c_uint32,
                                      ctypes.c_int64, *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_extend_event.restype = ctypes.c_int32

ams_mel_rf_job_finalize = _LIBRARY.ams_mel_rf_job_finalize
ams_mel_rf_job_finalize.argtypes = [RfJobHandle, *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_finalize.restype = ctypes.c_int32
ams_mel_rf_job_wait_status = _LIBRARY.ams_mel_rf_job_wait_status
ams_mel_rf_job_wait_status.argtypes = [RfJobHandle, ctypes.c_uint32,
                                       ctypes.POINTER(ctypes.c_uint32), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_wait_status.restype = ctypes.c_int32
ams_mel_rf_job_cancel = _LIBRARY.ams_mel_rf_job_cancel
ams_mel_rf_job_cancel.argtypes = [RfJobHandle, ctypes.POINTER(RfJobCancelResultV1),
                                  *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_cancel.restype = ctypes.c_int32
ams_mel_rf_job_close = _LIBRARY.ams_mel_rf_job_close
ams_mel_rf_job_close.argtypes = [ctypes.POINTER(RfJobHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_close.restype = ctypes.c_int32

ams_mel_rf_data_open = _LIBRARY.ams_mel_rf_data_open
ams_mel_rf_data_open.argtypes = [
    ctypes.c_char_p, ctypes.c_char_p, ctypes.POINTER(RfDataHandle), *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_data_open.restype = ctypes.c_int32
ams_mel_rf_data_get_provider_version = _LIBRARY.ams_mel_rf_data_get_provider_version
ams_mel_rf_data_get_provider_version.argtypes = [
    RfDataHandle, ctypes.POINTER(ProviderVersionV1), *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_data_get_provider_version.restype = ctypes.c_int32
ams_mel_rf_data_get_physical_data = _LIBRARY.ams_mel_rf_data_get_physical_data
ams_mel_rf_data_get_physical_data.argtypes = [
    RfDataHandle, ctypes.c_uint32, ctypes.POINTER(RfPhysicalDataHandle), *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_data_get_physical_data.restype = ctypes.c_int32
ams_mel_rf_physical_data_view = _LIBRARY.ams_mel_rf_physical_data_view
ams_mel_rf_physical_data_view.argtypes = [
    RfPhysicalDataHandle, ctypes.POINTER(ctypes.POINTER(RfPhysicalDataV1)), *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_physical_data_view.restype = ctypes.c_int32
ams_mel_rf_physical_data_close = _LIBRARY.ams_mel_rf_physical_data_close
ams_mel_rf_physical_data_close.argtypes = [ctypes.POINTER(RfPhysicalDataHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_physical_data_close.restype = ctypes.c_int32
ams_mel_rf_data_get_mfa_info = _LIBRARY.ams_mel_rf_data_get_mfa_info
ams_mel_rf_data_get_mfa_info.argtypes = [
    RfDataHandle, ctypes.POINTER(RfMfaInfoHandle), *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_data_get_mfa_info.restype = ctypes.c_int32
ams_mel_rf_data_quantize_duration = _LIBRARY.ams_mel_rf_data_quantize_duration
ams_mel_rf_data_quantize_duration.argtypes = [
    RfDataHandle, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64), *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_data_quantize_duration.restype = ctypes.c_int32
ams_mel_rf_mfa_info_view = _LIBRARY.ams_mel_rf_mfa_info_view
ams_mel_rf_mfa_info_view.argtypes = [
    RfMfaInfoHandle, ctypes.POINTER(ctypes.POINTER(RfMfaInfoV1)), *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_mfa_info_view.restype = ctypes.c_int32
ams_mel_rf_mfa_info_close = _LIBRARY.ams_mel_rf_mfa_info_close
ams_mel_rf_mfa_info_close.argtypes = [ctypes.POINTER(RfMfaInfoHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_mfa_info_close.restype = ctypes.c_int32
ams_mel_rf_data_close = _LIBRARY.ams_mel_rf_data_close
ams_mel_rf_data_close.argtypes = [ctypes.POINTER(RfDataHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_data_close.restype = ctypes.c_int32

# Task 033D: private raw RF ProductRxEndpoint ComplexINT16 receive
# declarations. No public Python RF API.
RfProductRxRequestHandle = ctypes.c_void_p
RfProductRxHandle = ctypes.c_void_p
RfProductRxEventHandle = ctypes.c_void_p


class RfProductRxConfigV1(ctypes.Structure):
    _fields_ = [
        ("data_format", ctypes.c_uint32),
        ("region_size_bytes", ctypes.c_uint64),
        ("queue_capacity", ctypes.c_size_t),
        ("max_samples_per_event", ctypes.c_size_t),
    ]


class RfComplexI16V1(ctypes.Structure):
    _fields_ = [("real", ctypes.c_int16), ("imag", ctypes.c_int16)]


class RfComplexI16SpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfComplexI16V1)), ("size", ctypes.c_size_t)]


class RfProductRxMetadataV1(ctypes.Structure):
    _fields_ = [
        ("mel_protocol_version_id", ctypes.c_uint32),
        ("va_definition_id", ctypes.c_uint32),
        ("va_instance_id", ctypes.c_uint32),
        ("job_details_id", ctypes.c_uint32),
        ("job_interval_id", ctypes.c_uint32),
        ("lf_type_id", ctypes.c_uint32),
        ("lf_instance_id", ctypes.c_uint32),
        ("phase_coherence_with_prior", ctypes.c_uint32),
        ("first_rx_event_start_s", ctypes.c_int64),
        ("first_rx_event_start_fs", ctypes.c_int64),
        ("rx_stream_ids", U32SpanV1),
    ]


class RfProductRxEventV1(ctypes.Structure):
    _fields_ = [
        ("endpoint_id", ctypes.c_uint64),
        ("data_format", ctypes.c_uint32),
        ("samples", RfComplexI16SpanV1),
        ("metadata", RfProductRxMetadataV1),
    ]


class RfProductRxInfoV1(ctypes.Structure):
    _fields_ = [("endpoint_id", ctypes.c_uint64), ("assigned_data_format", ctypes.c_uint32)]


class RfProductRxRequestResultV1(ctypes.Structure):
    _fields_ = [("error_code", ctypes.c_uint32)]


class RfProductRxCountersV1(ctypes.Structure):
    _fields_ = [
        ("callbacks_received", ctypes.c_uint64),
        ("products_queued", ctypes.c_uint64),
        ("products_dropped_queue_full", ctypes.c_uint64),
        ("malformed_or_unsupported", ctypes.c_uint64),
        ("allocation_failures", ctypes.c_uint64),
        ("callbacks_after_close", ctypes.c_uint64),
    ]


ams_mel_rf_data_submit_product_rx = _LIBRARY.ams_mel_rf_data_submit_product_rx
ams_mel_rf_data_submit_product_rx.argtypes = [
    RfDataHandle, ctypes.POINTER(RfProductRxConfigV1),
    ctypes.POINTER(RfProductRxRequestHandle), *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_data_submit_product_rx.restype = ctypes.c_int32
ams_mel_rf_product_rx_request_wait = _LIBRARY.ams_mel_rf_product_rx_request_wait
ams_mel_rf_product_rx_request_wait.argtypes = [
    RfProductRxRequestHandle, ctypes.c_uint32, ctypes.POINTER(RfProductRxRequestResultV1),
    *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_product_rx_request_wait.restype = ctypes.c_int32
ams_mel_rf_product_rx_request_claim = _LIBRARY.ams_mel_rf_product_rx_request_claim
ams_mel_rf_product_rx_request_claim.argtypes = [
    RfProductRxRequestHandle, ctypes.POINTER(RfProductRxHandle),
    ctypes.POINTER(RfProductRxInfoV1), *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_product_rx_request_claim.restype = ctypes.c_int32
ams_mel_rf_product_rx_request_close = _LIBRARY.ams_mel_rf_product_rx_request_close
ams_mel_rf_product_rx_request_close.argtypes = [
    ctypes.POINTER(RfProductRxRequestHandle), *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_product_rx_request_close.restype = ctypes.c_int32
ams_mel_rf_product_rx_receive = _LIBRARY.ams_mel_rf_product_rx_receive
ams_mel_rf_product_rx_receive.argtypes = [
    RfProductRxHandle, ctypes.c_uint32, ctypes.POINTER(RfProductRxEventHandle),
    *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_product_rx_receive.restype = ctypes.c_int32
ams_mel_rf_product_rx_get_counters = _LIBRARY.ams_mel_rf_product_rx_get_counters
ams_mel_rf_product_rx_get_counters.argtypes = [
    RfProductRxHandle, ctypes.POINTER(RfProductRxCountersV1), *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_product_rx_get_counters.restype = ctypes.c_int32
ams_mel_rf_product_rx_close = _LIBRARY.ams_mel_rf_product_rx_close
ams_mel_rf_product_rx_close.argtypes = [ctypes.POINTER(RfProductRxHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_product_rx_close.restype = ctypes.c_int32
ams_mel_rf_product_rx_event_view = _LIBRARY.ams_mel_rf_product_rx_event_view
ams_mel_rf_product_rx_event_view.argtypes = [
    RfProductRxEventHandle, ctypes.POINTER(ctypes.POINTER(RfProductRxEventV1)),
    *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_product_rx_event_view.restype = ctypes.c_int32
ams_mel_rf_product_rx_event_close = _LIBRARY.ams_mel_rf_product_rx_event_close
ams_mel_rf_product_rx_event_close.argtypes = [
    ctypes.POINTER(RfProductRxEventHandle), *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_product_rx_event_close.restype = ctypes.c_int32


# Private raw interval-status ABI only.
RfJobIntervalStatusHandle = ctypes.c_void_p
RfJobIntervalStatusEventHandle = ctypes.c_void_p
AMS_MEL_RF_INTERVAL_STATUS_NEVER = 0
AMS_MEL_RF_INTERVAL_STATUS_ALWAYS = 1
AMS_MEL_RF_INTERVAL_STATUS_ON_EXCEPTION = 2
AMS_MEL_RF_INTERVAL_COMPLETION_NONE = 0
AMS_MEL_RF_INTERVAL_COMPLETION_READY_FOR_NEXT_JOB_INTERVAL = 1
AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INTERRUPTED = 2
AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_TX_EVENT_SPATIAL_DATA = 3
AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_TX_EVENT_SIGNAL_DATA = 4
AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_TX_EVENT_TEMPORAL_DATA = 5
AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_TX_EVENT_IDENTIFIER_DATA = 6
AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_RX_EVENT_SPATIAL_DATA = 7
AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_RX_EVENT_SIGNAL_DATA = 8
AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_RX_EVENT_TEMPORAL_DATA = 9
AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_RX_EVENT_IDENTIFIER_DATA = 10
AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_SEQUENCE_TEMPORAL_DATA = 11
AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_INTERVAL_SPATIAL_DATA = 12
AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_INTERVAL_EVENT_SIGNAL_DATA = 13
AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_INTERVAL_EVENT_TEMPORAL_DATA = 14
AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_INTERVAL_EVENT_IDENTIFIER_DATA = 15
AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_TEMPORAL_DATA = 16
AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_IDENTIFIER_DATA = 17
AMS_MEL_RF_INTERVAL_COMPLETION_COMPLETED = 18
AMS_MEL_RF_INTERVAL_COMPLETION_CANCELLED = 19
AMS_MEL_RF_INTERVAL_COMPLETION_LATE_CONTROLS = 20
AMS_MEL_RF_INTERVAL_COMPLETION_INVALID_CONTROLS = 21
AMS_MEL_RF_INTERVAL_COMPLETION_ANTENNA_FOV_ERROR = 22
AMS_MEL_RF_INTERVAL_COMPLETION_TRANSMIT_RF_INHIBITED = 23
AMS_MEL_RF_INTERVAL_COMPLETION_STARTED = 24
AMS_MEL_RF_LOG_TRIGGER_NONE = 0
AMS_MEL_RF_LOG_TRIGGER_EVENT_EXTENDED = 1
AMS_MEL_RF_LOG_TRIGGER_EVENT_TRIGGERED = 2
AMS_MEL_RF_LOG_TRIGGER_EVENT_RESUMED = 3
AMS_MEL_RF_LOG_TRIGGER_EVENT_CANCELLED = 4
AMS_MEL_RF_LOG_TRIGGER_EVENT_INHIBITED = 5
AMS_MEL_RF_LOG_TRIGGER_EVENT_DELAYED_START = 6
AMS_MEL_RF_LOG_TRIGGER_EVENT_TYPE_NOT_SUPPORTED = 7

class RfJobIntervalConfigV2(ctypes.Structure):
    _fields_ = [("interval", RfJobIntervalConfigV1), ("status_enable", ctypes.c_uint32)]

class RfJobIntervalConfigSpanV2(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfJobIntervalConfigV2)), ("size", ctypes.c_size_t)]

class RfJobEventLogEntryV1(ctypes.Structure):
    _fields_ = [("event_id", ctypes.c_uint32), ("trigger", ctypes.c_uint32), ("time_seconds", ctypes.c_int64), ("time_fractional_femtoseconds", ctypes.c_int64)]

class RfJobEventLogSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfJobEventLogEntryV1)), ("size", ctypes.c_size_t)]

class RfJobIntervalStatusV1(ctypes.Structure):
    _fields_ = [("interval_id", ctypes.c_uint32), ("completion_status", ctypes.c_uint32), ("event_log", RfJobEventLogSpanV1), ("activity_id", U8SpanV1)]

class RfJobIntervalStatusOptionsV1(ctypes.Structure):
    _fields_ = [("queue_capacity", ctypes.c_size_t), ("max_event_log_entries", ctypes.c_size_t), ("max_activity_id_bytes", ctypes.c_size_t)]

class RfJobIntervalStatusCountersV1(ctypes.Structure):
    _fields_ = [("callback_entries", ctypes.c_uint64), ("events_queued", ctypes.c_uint64), ("events_delivered", ctypes.c_uint64), ("queue_full_drops", ctypes.c_uint64), ("malformed_drops", ctypes.c_uint64), ("oversize_drops", ctypes.c_uint64), ("allocation_failures", ctypes.c_uint64), ("callbacks_after_close", ctypes.c_uint64)]

ams_mel_rf_job_interval_status_open = _LIBRARY.ams_mel_rf_job_interval_status_open
ams_mel_rf_job_interval_status_open.argtypes = [RfJobHandle, ctypes.POINTER(RfJobIntervalStatusOptionsV1), ctypes.POINTER(RfJobIntervalStatusHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_interval_status_open.restype = ctypes.c_int32

ams_mel_rf_job_interval_status_receive = _LIBRARY.ams_mel_rf_job_interval_status_receive
ams_mel_rf_job_interval_status_receive.argtypes = [RfJobIntervalStatusHandle, ctypes.c_uint32, ctypes.POINTER(RfJobIntervalStatusEventHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_interval_status_receive.restype = ctypes.c_int32

ams_mel_rf_job_interval_status_get_counters = _LIBRARY.ams_mel_rf_job_interval_status_get_counters
ams_mel_rf_job_interval_status_get_counters.argtypes = [RfJobIntervalStatusHandle, ctypes.POINTER(RfJobIntervalStatusCountersV1), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_interval_status_get_counters.restype = ctypes.c_int32

ams_mel_rf_job_interval_status_close = _LIBRARY.ams_mel_rf_job_interval_status_close
ams_mel_rf_job_interval_status_close.argtypes = [ctypes.POINTER(RfJobIntervalStatusHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_interval_status_close.restype = ctypes.c_int32

ams_mel_rf_job_interval_status_event_view = _LIBRARY.ams_mel_rf_job_interval_status_event_view
ams_mel_rf_job_interval_status_event_view.argtypes = [RfJobIntervalStatusEventHandle, ctypes.POINTER(ctypes.POINTER(RfJobIntervalStatusV1)), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_interval_status_event_view.restype = ctypes.c_int32

ams_mel_rf_job_interval_status_event_close = _LIBRARY.ams_mel_rf_job_interval_status_event_close
ams_mel_rf_job_interval_status_event_close.argtypes = [ctypes.POINTER(RfJobIntervalStatusEventHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_interval_status_event_close.restype = ctypes.c_int32

ams_mel_rf_job_add_rx_intervals_v2 = _LIBRARY.ams_mel_rf_job_add_rx_intervals_v2
ams_mel_rf_job_add_rx_intervals_v2.argtypes = [RfJobHandle, RfJobIntervalConfigSpanV2, *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_add_rx_intervals_v2.restype = ctypes.c_int32

class _RfVaSubscription(ctypes.Structure):
    pass


RfVaSubscriptionHandle = ctypes.POINTER(_RfVaSubscription)


class RfVaSubscriptionStatisticsV1(ctypes.Structure):
    _fields_ = [
        ("callback_entries", ctypes.c_uint64),
        ("callbacks_coalesced", ctypes.c_uint64),
        ("notifications_delivered", ctypes.c_uint64),
        ("callbacks_after_stop", ctypes.c_uint64),
        ("pending", ctypes.c_uint32),
        ("stopped", ctypes.c_uint32),
    ]


ams_mel_rf_va_status_subscription_open = _LIBRARY.ams_mel_rf_va_status_subscription_open
ams_mel_rf_va_status_subscription_open.argtypes = [RfVaHandle, ctypes.POINTER(RfVaSubscriptionHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_va_status_subscription_open.restype = ctypes.c_int32
ams_mel_rf_va_status_subscription_wait = _LIBRARY.ams_mel_rf_va_status_subscription_wait
ams_mel_rf_va_status_subscription_wait.argtypes = [RfVaSubscriptionHandle, ctypes.c_uint32, *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_va_status_subscription_wait.restype = ctypes.c_int32
ams_mel_rf_va_status_subscription_get_statistics = _LIBRARY.ams_mel_rf_va_status_subscription_get_statistics
ams_mel_rf_va_status_subscription_get_statistics.argtypes = [RfVaSubscriptionHandle, ctypes.POINTER(RfVaSubscriptionStatisticsV1), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_va_status_subscription_get_statistics.restype = ctypes.c_int32
ams_mel_rf_va_status_subscription_unsubscribe = _LIBRARY.ams_mel_rf_va_status_subscription_unsubscribe
ams_mel_rf_va_status_subscription_unsubscribe.argtypes = [RfVaHandle, RfVaSubscriptionHandle, *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_va_status_subscription_unsubscribe.restype = ctypes.c_int32
ams_mel_rf_va_status_subscription_close = _LIBRARY.ams_mel_rf_va_status_subscription_close
ams_mel_rf_va_status_subscription_close.argtypes = [ctypes.POINTER(RfVaSubscriptionHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_va_status_subscription_close.restype = ctypes.c_int32

RfElementGroupSnapshotHandle = ctypes.c_void_p


class RfElementGroupSnapshotOptionsV1(ctypes.Structure):
    _fields_ = [("include_data_pipes", ctypes.c_uint32)]


class RfDataPipeInfoV1(ctypes.Structure):
    _fields_ = [("lookup_label", StringViewV1), ("label", StringViewV1),
                ("associated_endpoint_ids", U64SpanV1)]


class RfDataPipeInfoSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfDataPipeInfoV1)), ("size", ctypes.c_size_t)]


class RfElementGroupDescriptorV1(ctypes.Structure):
    _fields_ = [("lookup_label", StringViewV1), ("label", StringViewV1),
                ("mode", RfElementGroupMode), ("max_rf_bandwidth_hz", ctypes.c_double),
                ("max_sample_rate_samples_per_second", ctypes.c_double),
                ("max_data_rate_bits_per_second", ctypes.c_double),
                ("max_duty_factor", ctypes.c_double), ("data_pipes", RfDataPipeInfoSpanV1)]


class RfElementGroupDescriptorSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfElementGroupDescriptorV1)), ("size", ctypes.c_size_t)]


class RfElementGroupSnapshotV1(ctypes.Structure):
    _fields_ = [("data_pipes_included", ctypes.c_uint32), ("descriptors", RfElementGroupDescriptorSpanV1)]


ams_mel_rf_virtual_aperture_get_element_groups = _LIBRARY.ams_mel_rf_virtual_aperture_get_element_groups
ams_mel_rf_virtual_aperture_get_element_groups.argtypes = [RfVaHandle, ctypes.POINTER(RfElementGroupSnapshotOptionsV1), ctypes.POINTER(RfElementGroupSnapshotHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_virtual_aperture_get_element_groups.restype = ctypes.c_int32
ams_mel_rf_element_group_snapshot_view = _LIBRARY.ams_mel_rf_element_group_snapshot_view
ams_mel_rf_element_group_snapshot_view.argtypes = [RfElementGroupSnapshotHandle, ctypes.POINTER(ctypes.POINTER(RfElementGroupSnapshotV1)), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_element_group_snapshot_view.restype = ctypes.c_int32
ams_mel_rf_element_group_snapshot_close = _LIBRARY.ams_mel_rf_element_group_snapshot_close
ams_mel_rf_element_group_snapshot_close.argtypes = [ctypes.POINTER(RfElementGroupSnapshotHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_element_group_snapshot_close.restype = ctypes.c_int32

RfVaLocalFunctionListHandle = ctypes.c_void_p
RfVaLocalFunctionStatusHandle = ctypes.c_void_p


class RfVaLocalFunctionInfoV1(ctypes.Structure):
    _fields_ = [("local_function_type_id", ctypes.c_uint32), ("instance_count", ctypes.c_uint64)]


class RfVaLocalFunctionInfoSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfVaLocalFunctionInfoV1)), ("size", ctypes.c_size_t)]


ams_mel_rf_virtual_aperture_is_cached_waveform_supported = _LIBRARY.ams_mel_rf_virtual_aperture_is_cached_waveform_supported
ams_mel_rf_virtual_aperture_is_cached_waveform_supported.argtypes = [RfVaHandle, ctypes.POINTER(ctypes.c_uint32), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_virtual_aperture_is_cached_waveform_supported.restype = ctypes.c_int32
ams_mel_rf_virtual_aperture_dynamic_weights_supported = _LIBRARY.ams_mel_rf_virtual_aperture_dynamic_weights_supported
ams_mel_rf_virtual_aperture_dynamic_weights_supported.argtypes = [RfVaHandle, ctypes.POINTER(ctypes.c_uint32), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_virtual_aperture_dynamic_weights_supported.restype = ctypes.c_int32
ams_mel_rf_virtual_aperture_get_local_functions = _LIBRARY.ams_mel_rf_virtual_aperture_get_local_functions
ams_mel_rf_virtual_aperture_get_local_functions.argtypes = [RfVaHandle, ctypes.POINTER(RfVaLocalFunctionListHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_virtual_aperture_get_local_functions.restype = ctypes.c_int32
ams_mel_rf_va_local_function_list_view = _LIBRARY.ams_mel_rf_va_local_function_list_view
ams_mel_rf_va_local_function_list_view.argtypes = [RfVaLocalFunctionListHandle, ctypes.POINTER(RfVaLocalFunctionInfoSpanV1), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_va_local_function_list_view.restype = ctypes.c_int32
ams_mel_rf_va_local_function_list_close = _LIBRARY.ams_mel_rf_va_local_function_list_close
ams_mel_rf_va_local_function_list_close.argtypes = [ctypes.POINTER(RfVaLocalFunctionListHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_va_local_function_list_close.restype = ctypes.c_int32
ams_mel_rf_virtual_aperture_get_local_function_status = _LIBRARY.ams_mel_rf_virtual_aperture_get_local_function_status
ams_mel_rf_virtual_aperture_get_local_function_status.argtypes = [RfVaHandle, ctypes.c_uint32, ctypes.c_uint32, ctypes.POINTER(RfVaLocalFunctionStatusHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_virtual_aperture_get_local_function_status.restype = ctypes.c_int32
ams_mel_rf_va_local_function_status_view = _LIBRARY.ams_mel_rf_va_local_function_status_view
ams_mel_rf_va_local_function_status_view.argtypes = [RfVaLocalFunctionStatusHandle, ctypes.POINTER(U32SpanV1), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_va_local_function_status_view.restype = ctypes.c_int32
ams_mel_rf_va_local_function_status_close = _LIBRARY.ams_mel_rf_va_local_function_status_close
ams_mel_rf_va_local_function_status_close.argtypes = [ctypes.POINTER(RfVaLocalFunctionStatusHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_va_local_function_status_close.restype = ctypes.c_int32

RfVaDataPipeConnectionsSnapshotHandle = ctypes.c_void_p


class RfVaDataPipeGroupV1(ctypes.Structure):
    _fields_ = [("element_group_lookup_label", StringViewV1), ("data_pipes", RfDataPipeInfoSpanV1)]


class RfVaDataPipeGroupSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfVaDataPipeGroupV1)), ("size", ctypes.c_size_t)]


class RfVaDataPipeConnectionsSnapshotV1(ctypes.Structure):
    _fields_ = [("groups", RfVaDataPipeGroupSpanV1)]


ams_mel_rf_virtual_aperture_get_data_pipes = _LIBRARY.ams_mel_rf_virtual_aperture_get_data_pipes
ams_mel_rf_virtual_aperture_get_data_pipes.argtypes = [RfVaHandle, ctypes.POINTER(RfVaDataPipeConnectionsSnapshotHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_virtual_aperture_get_data_pipes.restype = ctypes.c_int32
ams_mel_rf_va_data_pipe_connections_snapshot_view = _LIBRARY.ams_mel_rf_va_data_pipe_connections_snapshot_view
ams_mel_rf_va_data_pipe_connections_snapshot_view.argtypes = [RfVaDataPipeConnectionsSnapshotHandle, ctypes.POINTER(ctypes.POINTER(RfVaDataPipeConnectionsSnapshotV1)), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_va_data_pipe_connections_snapshot_view.restype = ctypes.c_int32
ams_mel_rf_va_data_pipe_connections_snapshot_close = _LIBRARY.ams_mel_rf_va_data_pipe_connections_snapshot_close
ams_mel_rf_va_data_pipe_connections_snapshot_close.argtypes = [ctypes.POINTER(RfVaDataPipeConnectionsSnapshotHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_va_data_pipe_connections_snapshot_close.restype = ctypes.c_int32
ams_mel_rf_virtual_aperture_associate_data_pipe_endpoint = _LIBRARY.ams_mel_rf_virtual_aperture_associate_data_pipe_endpoint
ams_mel_rf_virtual_aperture_associate_data_pipe_endpoint.argtypes = [RfVaHandle, StringViewV1, StringViewV1, ctypes.c_uint64, ctypes.POINTER(ctypes.c_uint32), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_virtual_aperture_associate_data_pipe_endpoint.restype = ctypes.c_int32
ams_mel_rf_virtual_aperture_associate_data_pipe_endpoints = _LIBRARY.ams_mel_rf_virtual_aperture_associate_data_pipe_endpoints
ams_mel_rf_virtual_aperture_associate_data_pipe_endpoints.argtypes = [RfVaHandle, StringViewV1, StringViewV1, U64SpanV1, ctypes.POINTER(ctypes.c_uint32), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_virtual_aperture_associate_data_pipe_endpoints.restype = ctypes.c_int32

ams_mel_rf_virtual_aperture_get_tx_radiated_power = _LIBRARY.ams_mel_rf_virtual_aperture_get_tx_radiated_power
ams_mel_rf_virtual_aperture_get_tx_radiated_power.argtypes = [RfVaHandle, ctypes.c_uint64, ctypes.c_uint32, ctypes.c_double, ctypes.c_uint64, ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_uint32, ctypes.POINTER(ctypes.c_double), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_virtual_aperture_get_tx_radiated_power.restype = ctypes.c_int32
ams_mel_rf_virtual_aperture_get_tx_peak_radiated_power = _LIBRARY.ams_mel_rf_virtual_aperture_get_tx_peak_radiated_power
ams_mel_rf_virtual_aperture_get_tx_peak_radiated_power.argtypes = [RfVaHandle, ctypes.c_uint64, ctypes.c_uint32, ctypes.c_double, ctypes.c_double, ctypes.c_uint32, ctypes.POINTER(ctypes.c_double), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_virtual_aperture_get_tx_peak_radiated_power.restype = ctypes.c_int32
ams_mel_rf_virtual_aperture_get_tx_aperture_gain = _LIBRARY.ams_mel_rf_virtual_aperture_get_tx_aperture_gain
ams_mel_rf_virtual_aperture_get_tx_aperture_gain.argtypes = [RfVaHandle, ctypes.c_uint64, ctypes.c_uint32, ctypes.c_uint64, ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_uint32, ctypes.POINTER(ctypes.c_double), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_virtual_aperture_get_tx_aperture_gain.restype = ctypes.c_int32
ams_mel_rf_virtual_aperture_get_max_tx_attenuation = _LIBRARY.ams_mel_rf_virtual_aperture_get_max_tx_attenuation
ams_mel_rf_virtual_aperture_get_max_tx_attenuation.argtypes = [RfVaHandle, ctypes.c_uint64, ctypes.c_uint32, ctypes.c_uint32, ctypes.POINTER(ctypes.c_double), *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_virtual_aperture_get_max_tx_attenuation.restype = ctypes.c_int32

ams_mel_rf_virtual_aperture_submit_job_v2 = _LIBRARY.ams_mel_rf_virtual_aperture_submit_job_v2
ams_mel_rf_virtual_aperture_submit_job_v2.argtypes = [
    RfVaHandle, ctypes.POINTER(RfJobRequestConfigV2), ctypes.POINTER(RfJobRequestHandle),
    CharPointer, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
ams_mel_rf_virtual_aperture_submit_job_v2.restype = ctypes.c_int32
ams_mel_rf_virtual_aperture_submit_job_v3 = _LIBRARY.ams_mel_rf_virtual_aperture_submit_job_v3
ams_mel_rf_virtual_aperture_submit_job_v3.argtypes = [
    RfVaHandle, ctypes.POINTER(RfJobRequestConfigV3), ctypes.POINTER(RfJobRequestHandle),
    CharPointer, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
ams_mel_rf_virtual_aperture_submit_job_v3.restype = ctypes.c_int32

ams_mel_rf_virtual_aperture_submit_job_v4 = _LIBRARY.ams_mel_rf_virtual_aperture_submit_job_v4
ams_mel_rf_virtual_aperture_submit_job_v4.argtypes = [
    RfVaHandle, ctypes.POINTER(RfJobRequestConfigV4), ctypes.POINTER(RfJobRequestHandle),
    CharPointer, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
ams_mel_rf_virtual_aperture_submit_job_v4.restype = ctypes.c_int32

BOUND_FUNCTION_NAMES = (
    "ams_mel_ir_image_checkout_open",
    "ams_mel_ir_image_checkout_receive",
    "ams_mel_ir_image_checkout_get_counters",
    "ams_mel_ir_image_checkout_close",
    "ams_mel_ir_image_checkout_lease_close",
    "ams_mel_ir_buffer_open",
    "ams_mel_ir_buffer_get_info",
    "ams_mel_ir_buffer_get_flags",
    "ams_mel_ir_buffer_set_flags",
    "ams_mel_ir_buffer_add_flag",
    "ams_mel_ir_buffer_read_storage",
    "ams_mel_ir_buffer_write_storage",
    "ams_mel_ir_buffer_close",

    "ams_mel_ir_scheduling_task_executing_open",
    "ams_mel_ir_scheduling_task_executing_receive",
    "ams_mel_ir_scheduling_task_executing_get_counters",
    "ams_mel_ir_scheduling_task_executing_close",
    "ams_mel_ir_scheduling_task_executing_event_view",
    "ams_mel_ir_scheduling_task_executing_event_close",
    "ams_mel_ir_scheduling_schedule_created_open",
    "ams_mel_ir_scheduling_schedule_created_receive",
    "ams_mel_ir_scheduling_schedule_created_get_counters",
    "ams_mel_ir_scheduling_schedule_created_close",
    "ams_mel_ir_scheduling_schedule_created_event_view",
    "ams_mel_ir_scheduling_schedule_created_event_close",
    "ams_mel_ir_scheduling_update_track_list_open",
    "ams_mel_ir_scheduling_update_track_list_receive",
    "ams_mel_ir_scheduling_update_track_list_get_counters",
    "ams_mel_ir_scheduling_update_track_list_close",
    "ams_mel_ir_scheduling_update_track_list_event_view",
    "ams_mel_ir_scheduling_update_track_list_event_close",
    "ams_mel_ir_scheduling_task_events_open",
    "ams_mel_ir_scheduling_task_events_receive",
    "ams_mel_ir_scheduling_task_events_get_counters",
    "ams_mel_ir_scheduling_task_events_close",
    "ams_mel_ir_scheduling_task_events_event_view",
    "ams_mel_ir_scheduling_task_events_event_close",
    "ams_mel_ir_scheduling_scan_performance_open",
    "ams_mel_ir_scheduling_scan_performance_receive",
    "ams_mel_ir_scheduling_scan_performance_get_counters",
    "ams_mel_ir_scheduling_scan_performance_close",
    "ams_mel_ir_scheduling_scan_performance_event_view",
    "ams_mel_ir_scheduling_scan_performance_event_close",
    "ams_mel_ir_scheduling_execute_task_ack_open",
    "ams_mel_ir_scheduling_execute_task_ack_receive",
    "ams_mel_ir_scheduling_execute_task_ack_get_counters",
    "ams_mel_ir_scheduling_execute_task_ack_close",
    "ams_mel_ir_scheduling_execute_task_ack_event_view",
    "ams_mel_ir_scheduling_execute_task_ack_event_close",
    "ams_mel_ir_image_los_quaternion_open",
    "ams_mel_ir_image_los_quaternion_receive",
    "ams_mel_ir_image_los_quaternion_get_counters",
    "ams_mel_ir_image_los_quaternion_close",
    "ams_mel_ir_image_los_quaternion_event_view",
    "ams_mel_ir_image_los_quaternion_event_close",
    "ams_mel_ir_image_odm_open",
    "ams_mel_ir_image_odm_receive",
    "ams_mel_ir_image_odm_get_counters",
    "ams_mel_ir_image_odm_close",
    "ams_mel_ir_image_odm_event_view",
    "ams_mel_ir_image_odm_event_close",
    "ams_mel_ir_c2_submit_system_track_data_response",
    "ams_mel_ir_c2_system_response_request_wait",
    "ams_mel_ir_c2_system_response_request_close",
    "ams_mel_ir_c2_submit_erase",
    "ams_mel_ir_erase_request_wait",
    "ams_mel_ir_erase_request_close",
    "ams_mel_ir_c2_submit_calibration_status",
    "ams_mel_ir_calibration_status_request_wait",
    "ams_mel_ir_calibration_status_request_close",
    "ams_mel_ir_c2_calibration_status_open",
    "ams_mel_ir_calibration_status_receive",
    "ams_mel_ir_calibration_status_get_counters",
    "ams_mel_ir_calibration_status_close",
    "ams_mel_ir_calibration_status_event_view",
    "ams_mel_ir_calibration_status_event_close",

    "ams_mel_ir_c2_submit_calibration_configuration",
    "ams_mel_ir_calibration_configuration_request_wait",
    "ams_mel_ir_calibration_configuration_request_close",
    "ams_mel_ir_c2_calibration_configuration_open",
    "ams_mel_ir_calibration_configuration_receive",
    "ams_mel_ir_calibration_configuration_get_counters",
    "ams_mel_ir_calibration_configuration_close",
    "ams_mel_ir_calibration_configuration_event_view",
    "ams_mel_ir_calibration_configuration_event_close",

    "ams_mel_rf_virtual_aperture_submit_job_v4",
    "ams_mel_rf_virtual_aperture_submit_job_v3",
    "ams_mel_rf_virtual_aperture_submit_job_v2",
    "ams_mel_rf_virtual_aperture_get_tx_radiated_power",
    "ams_mel_rf_virtual_aperture_get_tx_peak_radiated_power",
    "ams_mel_rf_virtual_aperture_get_tx_aperture_gain",
    "ams_mel_rf_virtual_aperture_get_max_tx_attenuation",
    "ams_mel_rf_virtual_aperture_get_data_pipes",
    "ams_mel_rf_va_data_pipe_connections_snapshot_view",
    "ams_mel_rf_va_data_pipe_connections_snapshot_close",
    "ams_mel_rf_virtual_aperture_associate_data_pipe_endpoint",
    "ams_mel_rf_virtual_aperture_associate_data_pipe_endpoints",
    "ams_mel_rf_virtual_aperture_is_cached_waveform_supported",
    "ams_mel_rf_virtual_aperture_dynamic_weights_supported",
    "ams_mel_rf_virtual_aperture_get_local_functions",
    "ams_mel_rf_va_local_function_list_view",
    "ams_mel_rf_va_local_function_list_close",
    "ams_mel_rf_virtual_aperture_get_local_function_status",
    "ams_mel_rf_va_local_function_status_view",
    "ams_mel_rf_va_local_function_status_close",
    "ams_mel_rf_virtual_aperture_get_element_groups",
    "ams_mel_rf_element_group_snapshot_view",
    "ams_mel_rf_element_group_snapshot_close",
    "ams_mel_rf_va_status_subscription_open",
    "ams_mel_rf_va_status_subscription_wait",
    "ams_mel_rf_va_status_subscription_get_statistics",
    "ams_mel_rf_va_status_subscription_unsubscribe",
    "ams_mel_rf_va_status_subscription_close",
    "ams_mel_get_abi_version",
    "ams_mel_session_open",
    "ams_mel_session_open_with_options",
    "ams_mel_session_get_provider_version",
    "ams_mel_session_close",
    "ams_mel_shutdown",
    "ams_mel_ir_stream_open",
    "ams_mel_ir_stream_open_v2",
    "ams_mel_ir_image_control_open",
    "ams_mel_ir_stream_start",
    "ams_mel_ir_stream_receive",
    "ams_mel_ir_stream_get_capabilities",
    "ams_mel_ir_image_metadata_open",
    "ams_mel_ir_image_metadata_receive",
    "ams_mel_ir_image_metadata_get_counters",
    "ams_mel_ir_image_metadata_close",
    "ams_mel_ir_image_metadata_event_view",
    "ams_mel_ir_image_metadata_event_close",
    "ams_mel_ir_stream_submit_navigation_report",
    "ams_mel_ir_navigation_request_wait",
    "ams_mel_ir_navigation_request_close",
    "ams_mel_ir_stream_receive_snapshot",
    "ams_mel_ir_stream_receive_snapshot_v2",
    "ams_mel_ir_frame_snapshot_view",
    "ams_mel_ir_frame_snapshot_close",
    "ams_mel_ir_stream_get_counters",
    "ams_mel_ir_stream_stop",
    "ams_mel_ir_stream_close",
    "ams_mel_ir_c2_open",
    "ams_mel_ir_c2_enable",
    "ams_mel_ir_c2_submit_operate",
    "ams_mel_ir_c2_submit_mode",
    "ams_mel_ir_mode_request_wait",
    "ams_mel_ir_mode_request_close",
    "ams_mel_ir_c2_submit_bit_noop",
    "ams_mel_ir_c2_submit_bit",
    "ams_mel_ir_c2_submit_config_set",
    "ams_mel_ir_c2_send_keepalive",
    "ams_mel_ir_c2_submit_comms_test",
    "ams_mel_ir_channel_comms_request_wait",
    "ams_mel_ir_channel_comms_request_close",
    "ams_mel_ir_c2_get_capabilities",
    "ams_mel_ir_channel_capability_view",
    "ams_mel_ir_capability_list_create",
    "ams_mel_ir_capability_list_count",
    "ams_mel_ir_capability_list_get",
    "ams_mel_ir_capability_list_close",
    "ams_mel_ir_channel_capability_close",
    "ams_mel_ir_return_request_wait",
    "ams_mel_ir_return_request_close",
    "ams_mel_ir_c2_close",
    "ams_mel_ir_c2_metadata_open",
    "ams_mel_ir_c2_metadata_register_comms_test",
    "ams_mel_ir_c2_metadata_receive",
    "ams_mel_ir_c2_metadata_get_counters",
    "ams_mel_ir_c2_metadata_close",
    "ams_mel_ir_c2_metadata_event_view",
    "ams_mel_ir_c2_metadata_event_close",
    "ams_mel_ir_health_open",
    "ams_mel_ir_health_enable",
    "ams_mel_ir_health_get_capabilities",
    "ams_mel_ir_health_close",
    "ams_mel_ir_health_metadata_open",
    "ams_mel_ir_health_metadata_receive",
    "ams_mel_ir_health_metadata_get_counters",
    "ams_mel_ir_health_metadata_close",
    "ams_mel_ir_health_metadata_event_view",
    "ams_mel_ir_health_metadata_event_close",
    "ams_mel_ir_image_nuc_open",
    "ams_mel_ir_health_nuc_open",
    "ams_mel_ir_nuc_receive",
    "ams_mel_ir_nuc_get_counters",
    "ams_mel_ir_nuc_close",
    "ams_mel_ir_nuc_event_view",
    "ams_mel_ir_nuc_event_close",
    "ams_mel_ir_health_lf_status_open",
    "ams_mel_ir_lf_status_receive",
    "ams_mel_ir_lf_status_get_counters",
    "ams_mel_ir_lf_status_close",
    "ams_mel_ir_lf_status_event_view",
    "ams_mel_ir_lf_status_event_close",
    "ams_mel_ir_c2_submit_camera_command",
    "ams_mel_ir_stream_submit_camera_command",
    "ams_mel_ir_camera_command_request_wait",
    "ams_mel_ir_camera_command_request_close",
    "ams_mel_ir_image_camera_response_open",
    "ams_mel_ir_camera_response_receive",
    "ams_mel_ir_camera_response_get_counters",
    "ams_mel_ir_camera_response_close",
    "ams_mel_ir_camera_response_event_view",
    "ams_mel_ir_camera_response_event_close",
    "ams_mel_ir_c2_submit_camera_protect",
    "ams_mel_ir_camera_protect_request_wait",
    "ams_mel_ir_camera_protect_request_close",
    "ams_mel_ir_c2_camera_protect_open",
    "ams_mel_ir_camera_protect_receive",
    "ams_mel_ir_camera_protect_get_counters",
    "ams_mel_ir_camera_protect_close",
    "ams_mel_ir_camera_protect_event_view",
    "ams_mel_ir_camera_protect_event_close",
    "ams_mel_ir_instrumentation_open",
    "ams_mel_ir_instrumentation_enable",
    "ams_mel_ir_instrumentation_get_capabilities",
    "ams_mel_ir_instrumentation_submit_level",
    "ams_mel_ir_instrumentation_request_wait",
    "ams_mel_ir_instrumentation_request_close",
    "ams_mel_ir_instrumentation_metadata_open",
    "ams_mel_ir_instrumentation_metadata_receive",
    "ams_mel_ir_instrumentation_metadata_get_counters",
    "ams_mel_ir_instrumentation_metadata_close",
    "ams_mel_ir_instrumentation_metadata_event_view",
    "ams_mel_ir_instrumentation_metadata_event_close",
    "ams_mel_ir_instrumentation_close",
    "ams_mel_ir_track_open",
    "ams_mel_ir_track_enable",
    "ams_mel_ir_track_get_capabilities",
    "ams_mel_ir_track_close",
    "ams_mel_ir_stacked_open",
    "ams_mel_ir_scheduling_open",
    "ams_mel_ir_stacked_enable",
    "ams_mel_ir_scheduling_enable",
    "ams_mel_ir_stacked_get_capabilities",
    "ams_mel_ir_scheduling_get_capabilities",
    "ams_mel_ir_stacked_close",
    "ams_mel_ir_scheduling_exec_abort",
    "ams_mel_ir_scheduling_exec_stare",
    "ams_mel_ir_scheduling_exec_scan",
    "ams_mel_ir_scheduling_exec_track",
    "ams_mel_ir_scheduling_send_prioritized_tracks",
    "ams_mel_ir_track_list_request_wait",
    "ams_mel_ir_track_list_request_close",
    "ams_mel_ir_scheduling_close",
    "ams_mel_ir_image_candidate_open",
    "ams_mel_ir_image_candidate_preproc_open",
    "ams_mel_ir_image_los3d_open",
    "ams_mel_ir_stacked_los3d_open",
    "ams_mel_ir_los3d_receive",
    "ams_mel_ir_los3d_get_counters",
    "ams_mel_ir_los3d_close",
    "ams_mel_ir_track_metadata_open",
    "ams_mel_ir_track_metadata_receive",
    "ams_mel_ir_track_metadata_get_counters",
    "ams_mel_ir_track_metadata_close",
    "ams_mel_ir_track_metadata_event_view",
    "ams_mel_ir_track_metadata_event_view_v2",
    "ams_mel_ir_track_metadata_event_view_v3",
    "ams_mel_ir_track_metadata_event_close",
    "ams_mel_ir_track_submit_update",
    "ams_mel_ir_track_update_request_wait",
    "ams_mel_ir_track_update_request_close",
    "ams_mel_ir_track_submit_system_track_data_response",
    "ams_mel_ir_track_system_response_request_wait",
    "ams_mel_ir_track_system_response_request_close",
    "ams_mel_ir_channel_from_c2",
    "ams_mel_ir_channel_from_stream",
    "ams_mel_ir_channel_from_health",
    "ams_mel_ir_channel_from_instrumentation",
    "ams_mel_ir_channel_from_track",
    "ams_mel_ir_channel_from_stacked",
    "ams_mel_ir_channel_from_scheduling",
    "ams_mel_ir_channel_send_keepalive",
    "ams_mel_ir_channel_submit_comms_test",
    "ams_mel_ir_channel_get_capabilities",
    "ams_mel_ir_channel_disable",
    "ams_mel_ir_channel_register_buffer",
    "ams_mel_ir_channel_unregister_buffer",
    "ams_mel_ir_channel_comms_metadata_open",
    "ams_mel_ir_channel_comms_metadata_receive",
    "ams_mel_ir_channel_comms_metadata_get_counters",
    "ams_mel_ir_channel_comms_metadata_close",
    "ams_mel_ir_channel_close",
    "ams_mel_rf_admin_get_provider_version",
    "ams_mel_rf_admin_open",
    "ams_mel_rf_admin_command_state",
    "ams_mel_rf_admin_close",
    "ams_mel_rf_c2_get_provider_version",
    "ams_mel_rf_c2_open",
    "ams_mel_rf_c2_close",
    "ams_mel_rf_c2_submit_virtual_aperture",
    "ams_mel_rf_virtual_aperture_request_wait",
    "ams_mel_rf_virtual_aperture_request_claim",
    "ams_mel_rf_virtual_aperture_request_close",
    "ams_mel_rf_virtual_aperture_view",
    "ams_mel_rf_virtual_aperture_close",
    "ams_mel_rf_virtual_aperture_get_id",
    "ams_mel_rf_virtual_aperture_get_status",
    "ams_mel_rf_virtual_aperture_get_instance_status",
    "ams_mel_rf_virtual_aperture_get_all_instances",
    "ams_mel_rf_virtual_aperture_get_instances",
    "ams_mel_rf_va_instance_list_view",
    "ams_mel_rf_va_instance_list_close",
    "ams_mel_rf_virtual_aperture_get_instance_status_report",
    "ams_mel_rf_va_instance_status_report_view",
    "ams_mel_rf_va_instance_status_report_close",
    "ams_mel_rf_virtual_aperture_submit_job",
    "ams_mel_rf_job_request_wait",
    "ams_mel_rf_job_request_claim",
    "ams_mel_rf_job_request_close",
    "ams_mel_rf_job_view",
    "ams_mel_rf_job_add_rx_intervals",
    "ams_mel_rf_job_interval_status_open",
    "ams_mel_rf_job_interval_status_receive",
    "ams_mel_rf_job_interval_status_get_counters",
    "ams_mel_rf_job_interval_status_close",
    "ams_mel_rf_job_interval_status_event_view",
    "ams_mel_rf_job_interval_status_event_close",
    "ams_mel_rf_job_add_rx_intervals_v2",
    "ams_mel_rf_job_add_rx_intervals_v3",
    "ams_mel_rf_job_add_rx_intervals_v4",
    "ams_mel_rf_job_add_rx_intervals_v5",
    "ams_mel_rf_job_add_rx_intervals_v6",
    "ams_mel_rf_job_add_rx_intervals_v7",
    "ams_mel_rf_job_add_rx_intervals_v8",
    "ams_mel_rf_job_add_intervals_v9",
    "ams_mel_rf_job_add_intervals_v10",
    "ams_mel_rf_job_add_intervals_v11",
    "ams_mel_rf_job_add_intervals_v12",
    "ams_mel_rf_job_add_intervals_v13",
    "ams_mel_rf_job_add_intervals_v14",
    "ams_mel_rf_job_add_intervals_v15",
    "ams_mel_rf_job_add_intervals_v16",

    "ams_mel_rf_job_flush",
    "ams_mel_rf_job_cancel_remaining_intervals",
    "ams_mel_rf_job_extend_event",
    "ams_mel_rf_job_finalize",
    "ams_mel_rf_job_wait_status",
    "ams_mel_rf_job_cancel",
    "ams_mel_rf_job_close",
    "ams_mel_rf_data_open",
    "ams_mel_rf_data_get_provider_version",
    "ams_mel_rf_data_get_mfa_info",
    "ams_mel_rf_data_quantize_duration",
    "ams_mel_rf_data_get_physical_data",
    "ams_mel_rf_data_get_tx_power_modes",
    "ams_mel_rf_data_get_tx_power_mode",
    "ams_mel_rf_tx_power_mode_snapshot_view",
    "ams_mel_rf_tx_power_mode_snapshot_close",
    "ams_mel_rf_physical_data_view",
    "ams_mel_rf_physical_data_close",
    "ams_mel_rf_mfa_info_view",
    "ams_mel_rf_mfa_info_close",
    "ams_mel_rf_data_close",
    "ams_mel_rf_data_submit_product_rx",
    "ams_mel_rf_data_submit_product_rx_v2",
    "ams_mel_rf_product_rx_event_view_v2",
    "ams_mel_rf_data_submit_product_rx_v6",
    "ams_mel_rf_data_submit_product_rx_v9",
    "ams_mel_rf_product_rx_event_view_v9",
    "ams_mel_rf_data_submit_product_rx_v8",
    "ams_mel_rf_product_rx_event_view_v8",
    "ams_mel_rf_data_submit_product_rx_v7",
    "ams_mel_rf_product_rx_event_view_v7",
    "ams_mel_rf_product_rx_event_view_v6",
    "ams_mel_rf_data_submit_product_rx_v5",
    "ams_mel_rf_product_rx_event_view_v5",
    "ams_mel_rf_data_submit_product_rx_v4",
    "ams_mel_rf_product_rx_event_view_v4",
    "ams_mel_rf_data_submit_product_rx_v3",
    "ams_mel_rf_product_rx_event_view_v3",
    "ams_mel_rf_product_rx_request_wait",
    "ams_mel_rf_product_rx_request_claim",
    "ams_mel_rf_product_rx_request_close",
    "ams_mel_rf_product_rx_receive",
    "ams_mel_rf_product_rx_get_counters",
    "ams_mel_rf_product_rx_close",
    "ams_mel_rf_product_rx_event_view",
    "ams_mel_rf_product_rx_event_close",
)

class RfReceiveEventConfigV2(ctypes.Structure):
    _fields_ = [
        ("event", RfReceiveEventConfigV1),
        ("stab_point_index", ctypes.c_uint64),
        ("applicable_rx_element_groups", U64SpanV1),
    ]

class RfReceiveEventConfigSpanV2(ctypes.Structure):
    _fields_ = [
        ("data", ctypes.POINTER(RfReceiveEventConfigV2)),
        ("size", ctypes.c_size_t),
    ]

class RfJobIntervalConfigV3(ctypes.Structure):
    _fields_ = [
        ("interval_start_femtoseconds", ctypes.c_int64),
        ("interval_id", ctypes.c_uint32),
        ("interval_starting_gap_femtoseconds", ctypes.c_int64),
        ("sequence_duration_femtoseconds", ctypes.c_int64),
        ("sequence_repeat_count", ctypes.c_uint64),
        ("calibration_duration_femtoseconds", ctypes.c_int64),
        ("interval_ending_gap_femtoseconds", ctypes.c_int64),
        ("phase_coherence_with_prior", ctypes.c_uint32),
        ("iterations_per_signal", ctypes.c_uint64),
        ("max_data_rate_bps", ctypes.c_double),
        ("max_sample_rate_hz", ctypes.c_double),
        ("job_details_id", ctypes.c_uint32),
        ("status_enable", ctypes.c_uint32),
        ("stab_points", RfPointingSpanV1),
        ("receive_events", RfReceiveEventConfigSpanV2),
    ]

class RfJobIntervalConfigSpanV3(ctypes.Structure):
    _fields_ = [
        ("data", ctypes.POINTER(RfJobIntervalConfigV3)),
        ("size", ctypes.c_size_t),
    ]

ams_mel_rf_job_add_rx_intervals_v3 = _LIBRARY.ams_mel_rf_job_add_rx_intervals_v3
ams_mel_rf_job_add_rx_intervals_v3.argtypes = [RfJobHandle, RfJobIntervalConfigSpanV3, *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_add_rx_intervals_v3.restype = ctypes.c_int32

RF_EXECUTION_NORMAL = 0
RF_EXECUTION_CONDITIONAL = 1
RF_EVENT_TERMINATION_INHIBIT = 0
RF_EVENT_TERMINATION_CANCEL = 1

class RfStokesVectorV1(ctypes.Structure):
    _fields_ = [
        ("s0", ctypes.c_double),
        ("s1", ctypes.c_double),
        ("s2", ctypes.c_double),
        ("s3", ctypes.c_double),
    ]

class RfStokesVectorSpanV1(ctypes.Structure):
    _fields_ = [
        ("data", ctypes.POINTER(RfStokesVectorV1)),
        ("size", ctypes.c_size_t),
    ]

class RfReceiveEventConfigV3(ctypes.Structure):
    _fields_ = [
        ("event", RfReceiveEventConfigV2),
        ("polarization", RfStokesVectorSpanV1),
        ("polarization_beam_steer_correction", ctypes.c_uint32),
        ("phase_offset_rad", ctypes.c_double),
        ("execution_type", ctypes.c_uint32),
        ("termination_type", ctypes.c_uint32),
        ("allow_delay_start", ctypes.c_uint32),
        ("iteration_hold_count", ctypes.c_uint64),
        ("iteration_termination_count", ctypes.c_uint64),
        ("channelization_enabled", ctypes.c_uint32),
    ]

class RfReceiveEventConfigSpanV3(ctypes.Structure):
    _fields_ = [
        ("data", ctypes.POINTER(RfReceiveEventConfigV3)),
        ("size", ctypes.c_size_t),
    ]

class RfJobIntervalConfigV4(ctypes.Structure):
    _fields_ = [
        ("interval_start_femtoseconds", ctypes.c_int64),
        ("interval_id", ctypes.c_uint32),
        ("interval_starting_gap_femtoseconds", ctypes.c_int64),
        ("sequence_duration_femtoseconds", ctypes.c_int64),
        ("sequence_repeat_count", ctypes.c_uint64),
        ("calibration_duration_femtoseconds", ctypes.c_int64),
        ("interval_ending_gap_femtoseconds", ctypes.c_int64),
        ("phase_coherence_with_prior", ctypes.c_uint32),
        ("iterations_per_signal", ctypes.c_uint64),
        ("max_data_rate_bps", ctypes.c_double),
        ("max_sample_rate_hz", ctypes.c_double),
        ("job_details_id", ctypes.c_uint32),
        ("status_enable", ctypes.c_uint32),
        ("stab_points", RfPointingSpanV1),
        ("receive_events", RfReceiveEventConfigSpanV3),
        ("tx_power_mode_id", ctypes.c_uint32),
        ("activity_id", U8SpanV1),
        ("execution_type", ctypes.c_uint32),
    ]

class RfJobIntervalConfigSpanV4(ctypes.Structure):
    _fields_ = [
        ("data", ctypes.POINTER(RfJobIntervalConfigV4)),
        ("size", ctypes.c_size_t),
    ]

ams_mel_rf_job_add_rx_intervals_v4 = _LIBRARY.ams_mel_rf_job_add_rx_intervals_v4
ams_mel_rf_job_add_rx_intervals_v4.argtypes = [RfJobHandle, RfJobIntervalConfigSpanV4, *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_add_rx_intervals_v4.restype = ctypes.c_int32

RF_PD_REFERENCE_DBQ = 0
RF_PD_REFERENCE_DB_ABOVE_NOISE = 1
RF_PD_REFERENCE_DB_BELOW_SATURATION = 2
RF_PD_TIMETAG_50_PERCENT = 0
RF_PD_TIMETAG_90_PERCENT = 1
class RfPulseMOfNV1(ctypes.Structure):
    _fields_ = [("m", ctypes.c_uint8), ("n", ctypes.c_uint8)]
class RfPulseThresholdV1(ctypes.Structure):
    _fields_ = [("leading_edge_db", ctypes.c_double), ("trailing_edge_db", ctypes.c_double)]
class RfPulseThresholdSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfPulseThresholdV1)), ("size", ctypes.c_size_t)]
class RfPulseDetectionSettingsV1(ctypes.Structure):
    _fields_ = [("reference", ctypes.c_uint32),
                ("leading_edge_m_of_n", RfPulseMOfNV1),
                ("trailing_edge_m_of_n", RfPulseMOfNV1),
                ("min_pulse_width_femtoseconds", ctypes.c_int64),
                ("timetag_amplitude_threshold", ctypes.c_uint32),
                ("thresholds", RfPulseThresholdSpanV1)]
class RfReceiveEventConfigV4(ctypes.Structure):
    _fields_ = [("event", RfReceiveEventConfigV3),
                ("has_pulse_detection_settings", ctypes.c_uint32),
                ("pulse_detection_settings", RfPulseDetectionSettingsV1)]
class RfReceiveEventConfigSpanV4(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfReceiveEventConfigV4)), ("size", ctypes.c_size_t)]
class RfJobIntervalConfigV5(ctypes.Structure):
    _fields_ = [
        ("interval_start_femtoseconds", ctypes.c_int64),
        ("interval_id", ctypes.c_uint32),
        ("interval_starting_gap_femtoseconds", ctypes.c_int64),
        ("sequence_duration_femtoseconds", ctypes.c_int64),
        ("sequence_repeat_count", ctypes.c_uint64),
        ("calibration_duration_femtoseconds", ctypes.c_int64),
        ("interval_ending_gap_femtoseconds", ctypes.c_int64),
        ("phase_coherence_with_prior", ctypes.c_uint32),
        ("iterations_per_signal", ctypes.c_uint64),
        ("max_data_rate_bps", ctypes.c_double),
        ("max_sample_rate_hz", ctypes.c_double),
        ("job_details_id", ctypes.c_uint32),
        ("status_enable", ctypes.c_uint32),
        ("stab_points", RfPointingSpanV1),
        ("receive_events", RfReceiveEventConfigSpanV4),
        ("tx_power_mode_id", ctypes.c_uint32),
        ("activity_id", U8SpanV1),
        ("execution_type", ctypes.c_uint32),
    ]

class RfJobIntervalConfigSpanV5(ctypes.Structure):
    _fields_ = [
        ("data", ctypes.POINTER(RfJobIntervalConfigV5)),
        ("size", ctypes.c_size_t),
    ]

ams_mel_rf_job_add_rx_intervals_v5 = _LIBRARY.ams_mel_rf_job_add_rx_intervals_v5
ams_mel_rf_job_add_rx_intervals_v5.argtypes = [RfJobHandle, RfJobIntervalConfigSpanV5, *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_add_rx_intervals_v5.restype = ctypes.c_int32

class RfLfAddressValueV1(ctypes.Structure):
    _fields_ = [("address", ctypes.c_uint64), ("value", ctypes.c_uint64)]

class RfLfAddressValueSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfLfAddressValueV1)), ("size", ctypes.c_size_t)]

class RfLfCommandV1(ctypes.Structure):
    _fields_ = [("local_function_type_id", ctypes.c_uint32), ("local_function_instance", ctypes.c_uint64), ("address_values", RfLfAddressValueSpanV1)]

class RfLfCommandSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfLfCommandV1)), ("size", ctypes.c_size_t)]

class RfJobIntervalConfigV6(ctypes.Structure):
    _fields_ = [("interval", RfJobIntervalConfigV5), ("local_function_commands", RfLfCommandSpanV1)]

class RfJobIntervalConfigSpanV6(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfJobIntervalConfigV6)), ("size", ctypes.c_size_t)]

ams_mel_rf_job_add_rx_intervals_v6 = _LIBRARY.ams_mel_rf_job_add_rx_intervals_v6
ams_mel_rf_job_add_rx_intervals_v6.argtypes = [RfJobHandle, RfJobIntervalConfigSpanV6, *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_add_rx_intervals_v6.restype = ctypes.c_int32

class RfProductStreamEndpointV1(ctypes.Structure):
    _fields_ = [("endpoint_id", ctypes.c_uint64), ("start_address", ctypes.c_uint64), ("max_bytes", ctypes.c_uint64)]

class RfProductStreamEndpointSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfProductStreamEndpointV1)), ("size", ctypes.c_size_t)]

class RfProductStreamParamsV1(ctypes.Structure):
    _fields_ = [("applicable_rx_element_groups", U64SpanV1), ("endpoints", RfProductStreamEndpointSpanV1)]

class RfJobIntervalConfigV7(ctypes.Structure):
    _fields_ = [("interval", RfJobIntervalConfigV6), ("has_product_stream_params", ctypes.c_uint32), ("product_stream_params", RfProductStreamParamsV1)]

class RfJobIntervalConfigSpanV7(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfJobIntervalConfigV7)), ("size", ctypes.c_size_t)]

ams_mel_rf_job_add_rx_intervals_v7 = _LIBRARY.ams_mel_rf_job_add_rx_intervals_v7
ams_mel_rf_job_add_rx_intervals_v7.argtypes = [RfJobHandle, RfJobIntervalConfigSpanV7, *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_add_rx_intervals_v7.restype = ctypes.c_int32

class RfIntervalEndpointConnectionV1(ctypes.Structure):
    _fields_ = [("element_group_label", StringViewV1), ("data_pipe_label", StringViewV1), ("endpoint_id", ctypes.c_uint64)]
class RfIntervalEndpointConnectionSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfIntervalEndpointConnectionV1)), ("size", ctypes.c_size_t)]
class RfJobIntervalConfigV8(ctypes.Structure):
    _fields_ = [("interval", RfJobIntervalConfigV7), ("has_endpoint_connections", ctypes.c_uint32), ("endpoint_connections", RfIntervalEndpointConnectionSpanV1)]
class RfJobIntervalConfigSpanV8(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfJobIntervalConfigV8)), ("size", ctypes.c_size_t)]
ams_mel_rf_job_add_rx_intervals_v8 = _LIBRARY.ams_mel_rf_job_add_rx_intervals_v8
ams_mel_rf_job_add_rx_intervals_v8.argtypes = [RfJobHandle, RfJobIntervalConfigSpanV8, *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_add_rx_intervals_v8.restype = ctypes.c_int32

class RfTxEventConfigV1(ctypes.Structure):
    _fields_ = [("event_id", ctypes.c_uint32), ("element_group_label", StringViewV1),
                ("start_femtoseconds", ctypes.c_int64), ("duration_femtoseconds", ctypes.c_int64),
                ("center_frequency_hz", ctypes.c_double), ("stab_point_index", ctypes.c_uint64),
                ("applicable_tx_element_groups", U64SpanV1), ("tx_attenuation_db", ctypes.c_double),
                ("rise_duration_femtoseconds", ctypes.c_int64), ("fall_duration_femtoseconds", ctypes.c_int64)]
class RfTxEventConfigSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfTxEventConfigV1)), ("size", ctypes.c_size_t)]
class RfJobIntervalConfigV9(ctypes.Structure):
    _fields_ = [("interval", RfJobIntervalConfigV8), ("has_transmit_events", ctypes.c_uint32),
                ("transmit_events", RfTxEventConfigSpanV1)]
class RfJobIntervalConfigSpanV9(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfJobIntervalConfigV9)), ("size", ctypes.c_size_t)]
ams_mel_rf_job_add_intervals_v9 = _LIBRARY.ams_mel_rf_job_add_intervals_v9
ams_mel_rf_job_add_intervals_v9.argtypes = [RfJobHandle, RfJobIntervalConfigSpanV9, *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_add_intervals_v9.restype = ctypes.c_int32

class RfTxEventConfigV2(ctypes.Structure):
    _fields_ = [
        ("event", RfTxEventConfigV1),
        ("polarization", RfStokesVectorSpanV1),
        ("polarization_beam_steer_correction", ctypes.c_uint32),
        ("phase_offset_rad", ctypes.c_double),
        ("execution_type", ctypes.c_uint32),
        ("termination_type", ctypes.c_uint32),
        ("allow_delay_start", ctypes.c_uint32),
        ("iteration_hold_count", ctypes.c_uint64),
        ("iteration_termination_count", ctypes.c_uint64),
        ("channelization_enabled", ctypes.c_uint32),
    ]

class RfTxEventConfigSpanV2(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfTxEventConfigV2)), ("size", ctypes.c_size_t)]
class RfJobIntervalConfigV10(ctypes.Structure):
    _fields_ = [("interval", RfJobIntervalConfigV8), ("has_transmit_events", ctypes.c_uint32),
                ("transmit_events", RfTxEventConfigSpanV2)]
class RfJobIntervalConfigSpanV10(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfJobIntervalConfigV10)), ("size", ctypes.c_size_t)]
ams_mel_rf_job_add_intervals_v10 = _LIBRARY.ams_mel_rf_job_add_intervals_v10
ams_mel_rf_job_add_intervals_v10.argtypes = [RfJobHandle, RfJobIntervalConfigSpanV10, *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_add_intervals_v10.restype = ctypes.c_int32

AMS_MEL_RF_MODULATION_TONE = 0
AMS_MEL_RF_MODULATION_PHASE_CODE = 1
AMS_MEL_RF_MODULATION_LINEAR_FREQUENCY = 2
class DoubleSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(ctypes.c_double)), ("size", ctypes.c_size_t)]
class I32SpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(ctypes.c_int32)), ("size", ctypes.c_size_t)]
class RfModulationConfigV1(ctypes.Structure):
    _fields_ = [("kind", ctypes.c_uint32), ("chip_duration_femtoseconds", ctypes.c_int64),
                ("phase_chips_rad", DoubleSpanV1), ("frequency_extent_hz", ctypes.c_double)]
class RfModulationConfigSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfModulationConfigV1)), ("size", ctypes.c_size_t)]
class RfTxEventConfigV3(ctypes.Structure):
    _fields_ = [("event", RfTxEventConfigV2), ("has_modulation_indices", ctypes.c_uint32),
                ("modulation_indices", I32SpanV1)]
class RfTxEventConfigSpanV3(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfTxEventConfigV3)), ("size", ctypes.c_size_t)]
class RfJobIntervalConfigV11(ctypes.Structure):
    _fields_ = [("interval", RfJobIntervalConfigV8), ("has_transmit_events", ctypes.c_uint32),
                ("transmit_events", RfTxEventConfigSpanV3), ("has_modulations", ctypes.c_uint32),
                ("modulations", RfModulationConfigSpanV1)]
class RfJobIntervalConfigSpanV11(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfJobIntervalConfigV11)), ("size", ctypes.c_size_t)]
ams_mel_rf_job_add_intervals_v11 = _LIBRARY.ams_mel_rf_job_add_intervals_v11
ams_mel_rf_job_add_intervals_v11.argtypes = [RfJobHandle, RfJobIntervalConfigSpanV11, *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_add_intervals_v11.restype = ctypes.c_int32

AMS_MEL_RF_MODULATION_ON_OFF_KEYING = 3
AMS_MEL_RF_MODULATION_CPFSK_PULSE = 4
class RfModulationConfigV2(ctypes.Structure):
    _fields_ = [("modulation", RfModulationConfigV1), ("binary_data", U32SpanV1),
                ("pulse_duration_femtoseconds", ctypes.c_int64), ("frequency_offset_hz", ctypes.c_double)]
class RfModulationConfigSpanV2(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfModulationConfigV2)), ("size", ctypes.c_size_t)]
class RfJobIntervalConfigV12(ctypes.Structure):
    _fields_ = [("interval", RfJobIntervalConfigV8), ("has_transmit_events", ctypes.c_uint32),
                ("transmit_events", RfTxEventConfigSpanV3), ("has_modulations", ctypes.c_uint32),
                ("modulations", RfModulationConfigSpanV2)]
class RfJobIntervalConfigSpanV12(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfJobIntervalConfigV12)), ("size", ctypes.c_size_t)]
ams_mel_rf_job_add_intervals_v12 = _LIBRARY.ams_mel_rf_job_add_intervals_v12
ams_mel_rf_job_add_intervals_v12.argtypes = [RfJobHandle, RfJobIntervalConfigSpanV12, *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_add_intervals_v12.restype = ctypes.c_int32

AMS_MEL_RF_MODULATION_CUSTOM_WAVEFORM = 5
class RfWaveformProfileParamsV1(ctypes.Structure):
    _fields_ = [
        ("chip_duration_femtoseconds", ctypes.c_int64),
        ("update_phase", ctypes.c_uint32),
        ("update_delta_phase", ctypes.c_uint32),
        ("update_frequency_offset", ctypes.c_uint32),
        ("update_delta_frequency", ctypes.c_uint32),
        ("update_frequency_slope", ctypes.c_uint32),
        ("update_amplitude_factor", ctypes.c_uint32),
        ("phase_deg", ctypes.c_double),
        ("delta_phase_deg", ctypes.c_double),
        ("frequency_offset_hz", ctypes.c_double),
        ("delta_frequency_hz", ctypes.c_double),
        ("frequency_slope_hz_sec", ctypes.c_double),
        ("amplitude_factor", ctypes.c_double),
    ]
class RfWaveformProfileParamsSpanV1(ctypes.Structure):
    _fields_ = [
        ("data", ctypes.POINTER(RfWaveformProfileParamsV1)),
        ("size", ctypes.c_size_t),
    ]
class RfWaveformProfileIterationsV1(ctypes.Structure):
    _fields_ = [
        ("num_chip_iterations", ctypes.c_int32),
        ("waveform_profile_index", ctypes.c_int32),
    ]
class RfWaveformProfileIterationsSpanV1(ctypes.Structure):
    _fields_ = [
        ("data", ctypes.POINTER(RfWaveformProfileIterationsV1)),
        ("size", ctypes.c_size_t),
    ]
class RfEventWaveformProfilePatternV1(ctypes.Structure):
    _fields_ = [
        ("steps", RfWaveformProfileIterationsSpanV1),
    ]
class RfEventWaveformProfilePatternSpanV1(ctypes.Structure):
    _fields_ = [
        ("data", ctypes.POINTER(RfEventWaveformProfilePatternV1)),
        ("size", ctypes.c_size_t),
    ]
class RfCustomWaveformConfigV1(ctypes.Structure):
    _fields_ = [
        ("profiles", RfWaveformProfileParamsSpanV1),
        ("patterns", RfEventWaveformProfilePatternSpanV1),
    ]
class RfModulationConfigV3(ctypes.Structure):
    _fields_ = [
        ("modulation", RfModulationConfigV2),
        ("custom_waveform", RfCustomWaveformConfigV1),
    ]
class RfModulationConfigSpanV3(ctypes.Structure):
    _fields_ = [
        ("data", ctypes.POINTER(RfModulationConfigV3)),
        ("size", ctypes.c_size_t),
    ]
class RfJobIntervalConfigV13(ctypes.Structure):
    _fields_ = [
        ("interval", RfJobIntervalConfigV8),
        ("has_transmit_events", ctypes.c_uint32),
        ("transmit_events", RfTxEventConfigSpanV3),
        ("has_modulations", ctypes.c_uint32),
        ("modulations", RfModulationConfigSpanV3),
    ]
class RfJobIntervalConfigSpanV13(ctypes.Structure):
    _fields_ = [
        ("data", ctypes.POINTER(RfJobIntervalConfigV13)),
        ("size", ctypes.c_size_t),
    ]
ams_mel_rf_job_add_intervals_v13 = _LIBRARY.ams_mel_rf_job_add_intervals_v13
ams_mel_rf_job_add_intervals_v13.argtypes = [RfJobHandle, RfJobIntervalConfigSpanV13, *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_add_intervals_v13.restype = ctypes.c_int32

AMS_MEL_RF_MODULATION_WAVEFORM_BUFFER = 6

class RfComplexI8V1(ctypes.Structure):
    _fields_ = [("real", ctypes.c_int8), ("imag", ctypes.c_int8)]

class RfComplexI8SpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfComplexI8V1)), ("size", ctypes.c_size_t)]


class RfProductRxEventV2(ctypes.Structure):
    _fields_ = [
        ("endpoint_id", ctypes.c_uint64),
        ("data_format", ctypes.c_uint32),
        ("samples_i8", RfComplexI8SpanV1),
        ("samples_i16", RfComplexI16SpanV1),
        ("metadata", RfProductRxMetadataV1),
    ]


class RfDirectI8SpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(ctypes.c_int8)), ("size", ctypes.c_size_t)]


class RfDirectI16SpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(ctypes.c_int16)), ("size", ctypes.c_size_t)]


class RfProductRxEventV3(ctypes.Structure):
    _fields_ = [
        ("endpoint_id", ctypes.c_uint64),
        ("data_format", ctypes.c_uint32),
        ("direct_samples_i8", RfDirectI8SpanV1),
        ("direct_samples_i16", RfDirectI16SpanV1),
        ("complex_samples_i8", RfComplexI8SpanV1),
        ("complex_samples_i16", RfComplexI16SpanV1),
        ("metadata", RfProductRxMetadataV1),
    ]


ams_mel_rf_data_submit_product_rx_v2 = _LIBRARY.ams_mel_rf_data_submit_product_rx_v2
ams_mel_rf_data_submit_product_rx_v2.argtypes = [
    RfDataHandle, ctypes.POINTER(RfProductRxConfigV1),
    ctypes.POINTER(RfProductRxRequestHandle), *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_data_submit_product_rx_v2.restype = ctypes.c_int32
ams_mel_rf_product_rx_event_view_v2 = _LIBRARY.ams_mel_rf_product_rx_event_view_v2
ams_mel_rf_product_rx_event_view_v2.argtypes = [
    RfProductRxEventHandle, ctypes.POINTER(ctypes.POINTER(RfProductRxEventV2)),
    *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_product_rx_event_view_v2.restype = ctypes.c_int32

class RfVitaSmallPacketV1(ctypes.Structure):
    _fields_ = [("serialized_bytes", U8SpanV1)]


class RfVitaSmallPacketSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfVitaSmallPacketV1)), ("size", ctypes.c_size_t)]


class RfProductRxEventV4(ctypes.Structure):
    _fields_ = [("event", RfProductRxEventV3), ("vita_small_packets", RfVitaSmallPacketSpanV1)]


class RfVitaMediumPacketV1(ctypes.Structure):
    _fields_ = [("serialized_bytes", U8SpanV1)]


class RfVitaMediumPacketSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfVitaMediumPacketV1)), ("size", ctypes.c_size_t)]


class RfProductRxEventV5(ctypes.Structure):
    _fields_ = [("event", RfProductRxEventV4), ("vita_medium_packets", RfVitaMediumPacketSpanV1)]


class RfVitaLargePacketV1(ctypes.Structure):
    _fields_ = [("serialized_bytes", U8SpanV1)]


class RfVitaLargePacketSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfVitaLargePacketV1)), ("size", ctypes.c_size_t)]


class RfProductRxEventV6(ctypes.Structure):
    _fields_ = [("event", RfProductRxEventV5), ("vita_large_packets", RfVitaLargePacketSpanV1)]


class RfVitaExtraLargePacketV1(ctypes.Structure):
    _fields_ = [("serialized_bytes", U8SpanV1)]


class RfVitaExtraLargePacketSpanV1(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfVitaExtraLargePacketV1)), ("size", ctypes.c_size_t)]


class RfProductRxEventV7(ctypes.Structure):
    _fields_ = [("event", RfProductRxEventV6), ("vita_extra_large_packets", RfVitaExtraLargePacketSpanV1)]

class RfReceiveEventAssociationsV1(ctypes.Structure):
    _fields_ = [("present", ctypes.c_uint32), ("event_ids", U32SpanV1)]

class RfProductRxEventV8(ctypes.Structure):
    _fields_ = [("event", RfProductRxEventV7),
                ("receive_event_associations", RfReceiveEventAssociationsV1)]

class RfProductRxEventV9(ctypes.Structure):
    _fields_ = [("event", RfProductRxEventV8),
                ("stabilization_points", RfPointingSpanV1)]



ams_mel_rf_data_submit_product_rx_v3 = _LIBRARY.ams_mel_rf_data_submit_product_rx_v3
ams_mel_rf_data_submit_product_rx_v3.argtypes = ams_mel_rf_data_submit_product_rx_v2.argtypes
ams_mel_rf_data_submit_product_rx_v3.restype = ctypes.c_int32
ams_mel_rf_product_rx_event_view_v3 = _LIBRARY.ams_mel_rf_product_rx_event_view_v3
ams_mel_rf_product_rx_event_view_v3.argtypes = [
    RfProductRxEventHandle, ctypes.POINTER(ctypes.POINTER(RfProductRxEventV3)),
    *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_product_rx_event_view_v3.restype = ctypes.c_int32

ams_mel_rf_data_submit_product_rx_v4 = _LIBRARY.ams_mel_rf_data_submit_product_rx_v4
ams_mel_rf_data_submit_product_rx_v4.argtypes = ams_mel_rf_data_submit_product_rx_v2.argtypes
ams_mel_rf_data_submit_product_rx_v4.restype = ctypes.c_int32
ams_mel_rf_product_rx_event_view_v4 = _LIBRARY.ams_mel_rf_product_rx_event_view_v4
ams_mel_rf_product_rx_event_view_v4.argtypes = [
    RfProductRxEventHandle, ctypes.POINTER(ctypes.POINTER(RfProductRxEventV4)),
    *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_product_rx_event_view_v4.restype = ctypes.c_int32

ams_mel_rf_data_submit_product_rx_v5 = _LIBRARY.ams_mel_rf_data_submit_product_rx_v5
ams_mel_rf_data_submit_product_rx_v5.argtypes = ams_mel_rf_data_submit_product_rx_v2.argtypes
ams_mel_rf_data_submit_product_rx_v5.restype = ctypes.c_int32
ams_mel_rf_product_rx_event_view_v5 = _LIBRARY.ams_mel_rf_product_rx_event_view_v5
ams_mel_rf_product_rx_event_view_v5.argtypes = [
    RfProductRxEventHandle, ctypes.POINTER(ctypes.POINTER(RfProductRxEventV5)),
    *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_product_rx_event_view_v5.restype = ctypes.c_int32

ams_mel_rf_data_submit_product_rx_v6 = _LIBRARY.ams_mel_rf_data_submit_product_rx_v6
ams_mel_rf_data_submit_product_rx_v6.argtypes = ams_mel_rf_data_submit_product_rx_v2.argtypes
ams_mel_rf_data_submit_product_rx_v6.restype = ctypes.c_int32
ams_mel_rf_product_rx_event_view_v6 = _LIBRARY.ams_mel_rf_product_rx_event_view_v6
ams_mel_rf_product_rx_event_view_v6.argtypes = [
    RfProductRxEventHandle, ctypes.POINTER(ctypes.POINTER(RfProductRxEventV6)),
    *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_product_rx_event_view_v6.restype = ctypes.c_int32

ams_mel_rf_data_submit_product_rx_v7 = _LIBRARY.ams_mel_rf_data_submit_product_rx_v7
ams_mel_rf_data_submit_product_rx_v7.argtypes = ams_mel_rf_data_submit_product_rx_v2.argtypes
ams_mel_rf_data_submit_product_rx_v7.restype = ctypes.c_int32
ams_mel_rf_product_rx_event_view_v7 = _LIBRARY.ams_mel_rf_product_rx_event_view_v7
ams_mel_rf_product_rx_event_view_v7.argtypes = [
    RfProductRxEventHandle, ctypes.POINTER(ctypes.POINTER(RfProductRxEventV7)),
    *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_product_rx_event_view_v7.restype = ctypes.c_int32
ams_mel_rf_data_submit_product_rx_v8 = _LIBRARY.ams_mel_rf_data_submit_product_rx_v8
ams_mel_rf_data_submit_product_rx_v8.argtypes = ams_mel_rf_data_submit_product_rx_v2.argtypes
ams_mel_rf_data_submit_product_rx_v8.restype = ctypes.c_int32
ams_mel_rf_product_rx_event_view_v8 = _LIBRARY.ams_mel_rf_product_rx_event_view_v8
ams_mel_rf_product_rx_event_view_v8.argtypes = [
    RfProductRxEventHandle, ctypes.POINTER(ctypes.POINTER(RfProductRxEventV8)),
    *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_product_rx_event_view_v8.restype = ctypes.c_int32
ams_mel_rf_data_submit_product_rx_v9 = _LIBRARY.ams_mel_rf_data_submit_product_rx_v9
ams_mel_rf_data_submit_product_rx_v9.argtypes = ams_mel_rf_data_submit_product_rx_v2.argtypes
ams_mel_rf_data_submit_product_rx_v9.restype = ctypes.c_int32
ams_mel_rf_product_rx_event_view_v9 = _LIBRARY.ams_mel_rf_product_rx_event_view_v9
ams_mel_rf_product_rx_event_view_v9.argtypes = [
    RfProductRxEventHandle, ctypes.POINTER(ctypes.POINTER(RfProductRxEventV9)),
    *_CHANNEL_DIAGNOSTIC
]
ams_mel_rf_product_rx_event_view_v9.restype = ctypes.c_int32

class RfWaveformBufferConfigV1(ctypes.Structure):
    _fields_ = [
        ("data_format", ctypes.c_uint32),
        ("samples_i8", RfComplexI8SpanV1),
        ("samples_i16", RfComplexI16SpanV1),
    ]

class RfModulationConfigV4(ctypes.Structure):
    _fields_ = [("modulation", RfModulationConfigV3), ("waveform_buffer", RfWaveformBufferConfigV1)]

class RfModulationConfigSpanV4(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfModulationConfigV4)), ("size", ctypes.c_size_t)]

class RfJobIntervalConfigV14(ctypes.Structure):
    _fields_ = [
        ("interval", RfJobIntervalConfigV8),
        ("has_transmit_events", ctypes.c_uint32),
        ("transmit_events", RfTxEventConfigSpanV3),
        ("has_modulations", ctypes.c_uint32),
        ("modulations", RfModulationConfigSpanV4),
    ]

class RfJobIntervalConfigSpanV14(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfJobIntervalConfigV14)), ("size", ctypes.c_size_t)]

ams_mel_rf_job_add_intervals_v14 = _LIBRARY.ams_mel_rf_job_add_intervals_v14
ams_mel_rf_job_add_intervals_v14.argtypes = [RfJobHandle, RfJobIntervalConfigSpanV14, *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_add_intervals_v14.restype = ctypes.c_int32

class RfWaveformStreamConfigV1(ctypes.Structure):
    _fields_ = [("endpoint_id", ctypes.c_uint64), ("start_address", ctypes.c_uint64),
                ("num_bytes", ctypes.c_uint64), ("sample_format", ctypes.c_uint32),
                ("item_format", ctypes.c_uint32), ("repeat_mode", ctypes.c_uint32)]

class RfModulationConfigV5(ctypes.Structure):
    _fields_ = [("modulation", RfModulationConfigV4), ("waveform_stream", RfWaveformStreamConfigV1)]

class RfModulationConfigSpanV5(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfModulationConfigV5)), ("size", ctypes.c_size_t)]

class RfJobIntervalConfigV15(ctypes.Structure):
    _fields_ = [
        ("interval", RfJobIntervalConfigV8),
        ("has_transmit_events", ctypes.c_uint32),
        ("transmit_events", RfTxEventConfigSpanV3),
        ("has_modulations", ctypes.c_uint32),
        ("modulations", RfModulationConfigSpanV5),
    ]

class RfJobIntervalConfigSpanV15(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfJobIntervalConfigV15)), ("size", ctypes.c_size_t)]

ams_mel_rf_job_add_intervals_v15 = _LIBRARY.ams_mel_rf_job_add_intervals_v15
ams_mel_rf_job_add_intervals_v15.argtypes = [RfJobHandle, RfJobIntervalConfigSpanV15, *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_add_intervals_v15.restype = ctypes.c_int32

AMS_MEL_RF_STREAM_SAMPLE_REAL = 0
AMS_MEL_RF_STREAM_SAMPLE_COMPLEX_CARTESIAN = 1
AMS_MEL_RF_STREAM_SAMPLE_COMPLEX_POLAR = 2
AMS_MEL_RF_STREAM_ITEM_FIXED_POINT_UNSIGNED = 0
AMS_MEL_RF_STREAM_ITEM_FIXED_POINT_SIGNED = 1
AMS_MEL_RF_STREAM_ITEM_VRT_UNSIGNED_FLOAT = 2
AMS_MEL_RF_STREAM_ITEM_VRT_SIGNED_FLOAT = 3
AMS_MEL_RF_STREAM_ITEM_FLOAT32 = 4
AMS_MEL_RF_STREAM_ITEM_FLOAT64 = 5
AMS_MEL_RF_STREAM_ITEM_FLOAT16 = 6
AMS_MEL_RF_STREAM_ITEM_FIXED_POINT_UNSIGNED_NON_NORMALIZED = 7
AMS_MEL_RF_STREAM_ITEM_FIXED_POINT_SIGNED_NON_NORMALIZED = 8
AMS_MEL_RF_STREAM_REPEAT_FROM_TOP = 0
AMS_MEL_RF_STREAM_CONTINUE_FROM_PREVIOUS = 1
AMS_MEL_RF_MODULATION_WAVEFORM_STREAM = 7

class RfJobIntervalConfigV16(ctypes.Structure):
    _fields_ = [
        ("interval", RfJobIntervalConfigV8),
        ("has_transmit_events", ctypes.c_uint32),
        ("transmit_events", RfTxEventConfigSpanV3),
        ("has_modulations", ctypes.c_uint32),
        ("modulations", RfModulationConfigSpanV5),
        ("has_user_context", ctypes.c_uint32),
        ("user_context", U8SpanV1),
    ]

class RfJobIntervalConfigSpanV16(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(RfJobIntervalConfigV16)), ("size", ctypes.c_size_t)]

ams_mel_rf_job_add_intervals_v16 = _LIBRARY.ams_mel_rf_job_add_intervals_v16
ams_mel_rf_job_add_intervals_v16.argtypes = [RfJobHandle, RfJobIntervalConfigSpanV16, *_CHANNEL_DIAGNOSTIC]
ams_mel_rf_job_add_intervals_v16.restype = ctypes.c_int32

# IRMEL-ADA-018 private raw declarations; no Python Buffer owner API.
IrBufferHandle = ctypes.c_void_p
AMS_MEL_IR_BUFFER_HOST, AMS_MEL_IR_BUFFER_GPU, AMS_MEL_IR_BUFFER_RDMA = range(3)
AMS_MEL_IR_BUFFER_IMAGE_NULL, AMS_MEL_IR_BUFFER_IMAGE_IN_STORAGE, AMS_MEL_IR_BUFFER_IMAGE_OUTSIDE_STORAGE = range(3)

class IrBufferInfoV1(ctypes.Structure):
    _fields_ = [
        ("storage_size", ctypes.c_uint64),
        ("initialized_context", ctypes.c_int64),
        ("provider_size", ctypes.c_int64),
        ("provider_context", ctypes.c_int64),
        ("buffer_address_matches", ctypes.c_uint32),
        ("image_location", ctypes.c_uint32),
    ]

ams_mel_ir_buffer_open = _LIBRARY.ams_mel_ir_buffer_open
ams_mel_ir_buffer_open.argtypes = [SessionHandle, ctypes.c_uint64, ctypes.c_int64, ctypes.POINTER(IrBufferHandle), ctypes.POINTER(ctypes.c_uint32), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_buffer_open.restype = ctypes.c_int32

ams_mel_ir_buffer_get_info = _LIBRARY.ams_mel_ir_buffer_get_info
ams_mel_ir_buffer_get_info.argtypes = [IrBufferHandle, ctypes.POINTER(IrBufferInfoV1), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_buffer_get_info.restype = ctypes.c_int32

ams_mel_ir_buffer_get_flags = _LIBRARY.ams_mel_ir_buffer_get_flags
ams_mel_ir_buffer_get_flags.argtypes = [IrBufferHandle, ctypes.POINTER(ctypes.c_uint32), ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_uint32), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_buffer_get_flags.restype = ctypes.c_int32

ams_mel_ir_buffer_set_flags = _LIBRARY.ams_mel_ir_buffer_set_flags
ams_mel_ir_buffer_set_flags.argtypes = [IrBufferHandle, ctypes.POINTER(ctypes.c_uint32), ctypes.c_size_t, *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_buffer_set_flags.restype = ctypes.c_int32

ams_mel_ir_buffer_add_flag = _LIBRARY.ams_mel_ir_buffer_add_flag
ams_mel_ir_buffer_add_flag.argtypes = [IrBufferHandle, ctypes.c_uint32, *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_buffer_add_flag.restype = ctypes.c_int32

ams_mel_ir_buffer_read_storage = _LIBRARY.ams_mel_ir_buffer_read_storage
ams_mel_ir_buffer_read_storage.argtypes = [IrBufferHandle, ctypes.c_uint64, ctypes.POINTER(ctypes.c_uint8), ctypes.c_size_t, *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_buffer_read_storage.restype = ctypes.c_int32

ams_mel_ir_buffer_write_storage = _LIBRARY.ams_mel_ir_buffer_write_storage
ams_mel_ir_buffer_write_storage.argtypes = [IrBufferHandle, ctypes.c_uint64, ctypes.POINTER(ctypes.c_uint8), ctypes.c_size_t, *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_buffer_write_storage.restype = ctypes.c_int32

ams_mel_ir_buffer_close = _LIBRARY.ams_mel_ir_buffer_close
ams_mel_ir_buffer_close.argtypes = [ctypes.POINTER(IrBufferHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_buffer_close.restype = ctypes.c_int32

ams_mel_ir_channel_register_buffer = _LIBRARY.ams_mel_ir_channel_register_buffer
ams_mel_ir_channel_register_buffer.argtypes = [IrChannelHandle, IrBufferHandle, ctypes.POINTER(ctypes.c_uint32), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_channel_register_buffer.restype = ctypes.c_int32

ams_mel_ir_channel_unregister_buffer = _LIBRARY.ams_mel_ir_channel_unregister_buffer
ams_mel_ir_channel_unregister_buffer.argtypes = [IrChannelHandle, IrBufferHandle, ctypes.POINTER(ctypes.c_uint32), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_channel_unregister_buffer.restype = ctypes.c_int32

IrImageCheckoutHandle = ctypes.c_void_p
IrImageCheckoutLeaseHandle = ctypes.c_void_p


class IrImageCheckoutCountersV1(ctypes.Structure):
    _fields_ = [(name, ctypes.c_uint64) for name in (
        "callbacks_received", "checkouts_accepted", "queue_overflow",
        "callbacks_rejected", "releases_succeeded", "releases_uncertain")]


ams_mel_ir_image_checkout_open = _LIBRARY.ams_mel_ir_image_checkout_open
ams_mel_ir_image_checkout_open.argtypes = [IrStreamHandle, ctypes.c_size_t, ctypes.c_size_t, ctypes.POINTER(IrImageCheckoutHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_image_checkout_open.restype = ctypes.c_int32
ams_mel_ir_image_checkout_receive = _LIBRARY.ams_mel_ir_image_checkout_receive
ams_mel_ir_image_checkout_receive.argtypes = [IrImageCheckoutHandle, ctypes.c_uint32, ctypes.POINTER(IrImageCheckoutLeaseHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_image_checkout_receive.restype = ctypes.c_int32
ams_mel_ir_image_checkout_get_counters = _LIBRARY.ams_mel_ir_image_checkout_get_counters
ams_mel_ir_image_checkout_get_counters.argtypes = [IrImageCheckoutHandle, ctypes.POINTER(IrImageCheckoutCountersV1), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_image_checkout_get_counters.restype = ctypes.c_int32
ams_mel_ir_image_checkout_close = _LIBRARY.ams_mel_ir_image_checkout_close
ams_mel_ir_image_checkout_close.argtypes = [ctypes.POINTER(IrImageCheckoutHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_image_checkout_close.restype = ctypes.c_int32
ams_mel_ir_image_checkout_lease_close = _LIBRARY.ams_mel_ir_image_checkout_lease_close
ams_mel_ir_image_checkout_lease_close.argtypes = [ctypes.POINTER(IrImageCheckoutLeaseHandle), ctypes.POINTER(ctypes.c_uint32), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_image_checkout_lease_close.restype = ctypes.c_int32
