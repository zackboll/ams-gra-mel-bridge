"""Private IR ctypes declarations; depends only on the Common partition."""

from __future__ import annotations

import ctypes

from ._native_common import (
    BitConfigurationV1,
    BitStatusV1,
    CharPointer,
    ComponentLocationV1,
    EulerV1,
    MfaStatusV1,
    NameValuePairSpanV1,
    NavigationReportV1,
    NorthEastDownV1,
    SecurityAuditRecordV1,
    SessionHandle,
    SizePointer,
    StringViewSpanV1,
    StringViewV1,
    U32SpanV1,
    U8SpanV1,
    UciIdSpanV1,
    UciIdV1,
    _CHANNEL_DIAGNOSTIC,
    _LIBRARY,
)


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

AMS_MEL_IR_FAILURE_NA, AMS_MEL_IR_FAILURE_CRITICAL, AMS_MEL_IR_FAILURE_MAJOR, AMS_MEL_IR_FAILURE_PARAMETRIC, AMS_MEL_IR_FAILURE_INFORMATIONAL, AMS_MEL_IR_FAILURE_AVAILABLE, AMS_MEL_IR_FAILURE_NOT_PRESENT = range(7)
AMS_MEL_IR_CSCI_MODE_UNKNOWN, AMS_MEL_IR_CSCI_MODE_UNUSED, AMS_MEL_IR_CSCI_MODE_INITIALIZATION, AMS_MEL_IR_CSCI_MODE_MAINTENANCE, AMS_MEL_IR_CSCI_MODE_IDLE, AMS_MEL_IR_CSCI_MODE_OPERATIONAL, AMS_MEL_IR_CSCI_MODE_VSA, AMS_MEL_IR_CSCI_MODE_QUICK_LOOK, AMS_MEL_IR_CSCI_MODE_TRACK, AMS_MEL_IR_CSCI_MODE_IMAGING, AMS_MEL_IR_CSCI_MODE_NOISE = range(11)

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
AMS_MEL_IR_IMAGE_RESERVED13 = 2
AMS_MEL_IR_IMAGE_FLAG_SCAN_FIRST, AMS_MEL_IR_IMAGE_FLAG_SCAN_LAST, AMS_MEL_IR_IMAGE_FLAG_STARE_SNAPSHOT, AMS_MEL_IR_IMAGE_FLAG_STARE_ROLLING = range(4)
AMS_MEL_IR_ORIENTATION_EULER, AMS_MEL_IR_ORIENTATION_QUATERNION = range(2)
AMS_MEL_IR_FLIP_NONE = 0
AMS_MEL_IR_FLIP_VERTICAL = 1
AMS_MEL_IR_FLIP_HORIZONTAL = 2
AMS_MEL_IR_FLIP_BOTH = 3
AMS_MEL_IR_C2_METADATA_COMMAND_STATUS = 1
AMS_MEL_IR_C2_METADATA_BIT_CONFIGURATION = 2
AMS_MEL_IR_C2_METADATA_BIT_STATUS = 3
AMS_MEL_IR_C2_METADATA_CHANNEL_COMMS_TEST = 4
AMS_MEL_IR_C2_SELECT_BIT_CONFIGURATION = 1
AMS_MEL_IR_C2_SELECT_COMMAND_STATUS = 2
AMS_MEL_IR_C2_SELECT_BIT_STATUS = 4
AMS_MEL_IR_TRACK_SELECT_IRST_TRACK_REPORT = 1
AMS_MEL_IR_TRACK_SELECT_CANDIDATE_OBJECT_MESSAGE = 2
AMS_MEL_IR_TRACK_SELECT_REQUEST_SYSTEM_TRACK_DATA = 4
AMS_MEL_IR_TRACK_SELECT_CANDIDATE_OBJECT_PREPROC_MESSAGE = 8
AMS_MEL_IR_IMAGE_METADATA_BAD_PIXEL_LIST = 1
AMS_MEL_IR_IMAGE_METADATA_LINE_OF_SIGHT_REPORT = 2
AMS_MEL_IR_IMAGE_METADATA_LINE_OF_SIGHT_EULER = 3
AMS_MEL_IR_IMAGE_METADATA_NAVIGATION_RESPONSE = 4
AMS_MEL_IR_IMAGE_SELECT_BAD_PIXEL_LIST = 1
AMS_MEL_IR_IMAGE_SELECT_LINE_OF_SIGHT_REPORT = 2
AMS_MEL_IR_IMAGE_SELECT_LINE_OF_SIGHT_EULER = 4
AMS_MEL_IR_IMAGE_SELECT_NAVIGATION_RESPONSE = 8

AMS_MEL_IR_BAD_PIXEL_REASON_UNKNOWN = 0
AMS_MEL_IR_HEALTH_METADATA_MFA_STATUS, AMS_MEL_IR_HEALTH_METADATA_BIT_STATUS, AMS_MEL_IR_HEALTH_METADATA_SUBSYSTEM_STATUS, AMS_MEL_IR_HEALTH_METADATA_DISCRETE_STATUS, AMS_MEL_IR_HEALTH_METADATA_SECURITY_AUDIT, AMS_MEL_IR_HEALTH_METADATA_MFA_STATUS_DETAILED = range(1, 7)
AMS_MEL_IR_HEALTH_SELECT_MFA_STATUS, AMS_MEL_IR_HEALTH_SELECT_BIT_STATUS, AMS_MEL_IR_HEALTH_SELECT_SUBSYSTEM_STATUS, AMS_MEL_IR_HEALTH_SELECT_DISCRETE_STATUS, AMS_MEL_IR_HEALTH_SELECT_SECURITY_AUDIT, AMS_MEL_IR_HEALTH_SELECT_MFA_STATUS_DETAILED = (1, 2, 4, 8, 16, 32)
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

class IrCommandStatusV1(ctypes.Structure): _fields_ = [("command_id",ctypes.c_uint32),("state",ctypes.c_uint32),("reason_id",ctypes.c_uint32),("reason_description",StringViewV1)]

class IrChannelCommsTestReportV1(ctypes.Structure): _fields_ = [("command_id",ctypes.c_uint32),("request_id",ctypes.c_uint32)]
class IrC2MetadataEventV1(ctypes.Structure): _fields_ = [("kind",ctypes.c_uint32),("command_status",IrCommandStatusV1),("bit_configuration",BitConfigurationV1),("bit_status",BitStatusV1),("channel_comms_test",IrChannelCommsTestReportV1)]
class IrC2MetadataCountersV1(ctypes.Structure): _fields_ = [("events_received",ctypes.c_uint64),("events_dropped_queue_full",ctypes.c_uint64),("malformed_or_unsupported",ctypes.c_uint64)]
class IrBadPixelV1(ctypes.Structure): _fields_ = [("row",ctypes.c_uint32),("column",ctypes.c_uint32),("reason",ctypes.c_uint32)]
class IrBadPixelSpanV1(ctypes.Structure): _fields_ = [("data",ctypes.POINTER(IrBadPixelV1)),("size",ctypes.c_size_t)]
class IrBadPixelListV1(ctypes.Structure): _fields_ = [("reported_size",ctypes.c_uint32),("reported_count",ctypes.c_uint32),("pixels",IrBadPixelSpanV1)]
class IrImageMetadataEventV1(ctypes.Structure): pass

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

class IrAzElV1(ctypes.Structure): _fields_ = [("azimuth_rad",ctypes.c_double),("elevation_rad",ctypes.c_double)]
class IrLineOfSightReportV1(ctypes.Structure): _fields_ = [("system_time_ns",ctypes.c_int64),("pointing_angle",IrAzElV1),("pointing_angle_rates",IrAzElV1),("at_speed",ctypes.c_uint8),("in_tolerance",ctypes.c_uint8),("platform_attitude",EulerV1),("validity_flag_bitfield",ctypes.c_uint32),("image_rotation_rad",ctypes.c_double)]
class IrLineOfSightEulerV1(ctypes.Structure): _fields_ = [("system_time_ns",ctypes.c_int64),("attitude",EulerV1),("attitude_rates",EulerV1)]
class IrNavigationResponseV1(ctypes.Structure): _fields_ = [("system_time_ns",ctypes.c_int64),("command_id",ctypes.c_uint32),("request_id",ctypes.c_uint32)]
IrImageMetadataEventV1._fields_ = [("kind",ctypes.c_uint32),("bad_pixel_list",IrBadPixelListV1),("line_of_sight_report",IrLineOfSightReportV1),("line_of_sight_euler",IrLineOfSightEulerV1),("navigation_response",IrNavigationResponseV1)]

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

class IrSubsystemDepInfoV1(ctypes.Structure): _fields_ = [("subsystem_id", ctypes.c_uint32), ("criticality", ctypes.c_uint32), ("failure", ctypes.c_uint32)]
class IrSubsystemDepInfoSpanV1(ctypes.Structure): _fields_ = [("data", ctypes.POINTER(IrSubsystemDepInfoV1)), ("size", ctypes.c_size_t)]
class IrVersionV1(ctypes.Structure): _fields_ = [("source", ctypes.c_uint32), ("major_revision", ctypes.c_uint32), ("minor_revision", ctypes.c_uint32), ("engineering_revision", ctypes.c_uint32)]
class IrSubsystemCsciInfoV1(ctypes.Structure): _fields_ = [("csci", StringViewV1), ("mode", ctypes.c_uint32), ("version", IrVersionV1), ("criticality", ctypes.c_uint32), ("failure", ctypes.c_uint32), ("bit_report", ctypes.c_uint32), ("connection_established", ctypes.c_uint32)]
class IrSubsystemCsciInfoSpanV1(ctypes.Structure): _fields_ = [("data", ctypes.POINTER(IrSubsystemCsciInfoV1)), ("size", ctypes.c_size_t)]
class IrSubsystemStatusV1(ctypes.Structure): _fields_ = [("subsystem_id", ctypes.c_uint32), ("criticality", ctypes.c_uint32), ("status_sequence_number", ctypes.c_uint32), ("failure", ctypes.c_uint32), ("subsystem_count", ctypes.c_uint32), ("subsystems", IrSubsystemDepInfoSpanV1), ("csci_count", ctypes.c_uint32), ("csci", IrSubsystemCsciInfoSpanV1)]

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

AMS_MEL_IR_TIGHT_U8 = 1
AMS_MEL_IR_TIGHT_U16 = 2
AMS_MEL_IR_TIGHT_F32 = 3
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
ams_mel_ir_image_metadata_open_v2 = _LIBRARY.ams_mel_ir_image_metadata_open_v2
ams_mel_ir_image_metadata_open_v2.argtypes = [IrStreamHandle,ctypes.c_size_t,ctypes.c_uint32,ctypes.POINTER(IrImageMetadataHandle),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_image_metadata_open_v2.restype = ctypes.c_int32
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

class IrFrameStorageBoundsV1(ctypes.Structure):
    _fields_ = [
        ("allocation_bytes", ctypes.c_uint64),
        ("buffer_capacity_bytes", ctypes.c_uint64),
        ("buffer_offset_bytes", ctypes.c_uint64),
        ("image_offset_bytes", ctypes.c_uint64),
        ("image_bytes", ctypes.c_uint64),
    ]

ams_mel_ir_frame_snapshot_storage_bounds_v1 = _LIBRARY.ams_mel_ir_frame_snapshot_storage_bounds_v1
ams_mel_ir_frame_snapshot_storage_bounds_v1.argtypes = [IrFrameSnapshotHandle, ctypes.POINTER(IrFrameStorageBoundsV1)]
ams_mel_ir_frame_snapshot_storage_bounds_v1.restype = ctypes.c_int32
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

ams_mel_ir_c2_metadata_open_v2 = _LIBRARY.ams_mel_ir_c2_metadata_open_v2
ams_mel_ir_c2_metadata_open_v2.argtypes = [IrC2Handle,ctypes.c_size_t,ctypes.c_uint32,ctypes.POINTER(IrC2MetadataHandle),CharPointer,ctypes.c_size_t,SizePointer]
ams_mel_ir_c2_metadata_open_v2.restype = ctypes.c_int32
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
ams_mel_ir_health_metadata_open_v2 = _LIBRARY.ams_mel_ir_health_metadata_open_v2
ams_mel_ir_health_metadata_open_v2.argtypes = [IrHealthHandle, ctypes.c_size_t, ctypes.c_uint32, ctypes.POINTER(IrHealthMetadataHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_health_metadata_open_v2.restype = ctypes.c_int32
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

IrDetachObservationHandle = ctypes.c_void_p


class IrDetachResultV1(ctypes.Structure):
    _fields_ = [
        ("owner_disposition", ctypes.c_uint32),
        ("detach_state", ctypes.c_uint32),
        ("provider_return", ctypes.c_uint32),
        ("cleanup_state", ctypes.c_uint32),
        ("disable_failed", ctypes.c_uint32),
    ]


ams_mel_ir_stacked_close_with_result_v1 = _LIBRARY.ams_mel_ir_stacked_close_with_result_v1
ams_mel_ir_stacked_close_with_result_v1.argtypes = [ctypes.POINTER(IrStackedHandle), ctypes.POINTER(IrDetachResultV1), ctypes.POINTER(IrDetachObservationHandle)]
ams_mel_ir_stacked_close_with_result_v1.restype = ctypes.c_int32
ams_mel_ir_detach_observation_read_v1 = _LIBRARY.ams_mel_ir_detach_observation_read_v1
ams_mel_ir_detach_observation_read_v1.argtypes = [IrDetachObservationHandle, ctypes.c_uint32, ctypes.POINTER(IrDetachResultV1)]
ams_mel_ir_detach_observation_read_v1.restype = ctypes.c_int32
ams_mel_ir_detach_observation_close_v1 = _LIBRARY.ams_mel_ir_detach_observation_close_v1
ams_mel_ir_detach_observation_close_v1.argtypes = [ctypes.POINTER(IrDetachObservationHandle)]
ams_mel_ir_detach_observation_close_v1.restype = ctypes.c_int32
ams_mel_ir_c2_close_with_result_v1 = _LIBRARY.ams_mel_ir_c2_close_with_result_v1
ams_mel_ir_c2_close_with_result_v1.argtypes = [ctypes.POINTER(IrC2Handle), ctypes.POINTER(IrDetachResultV1), ctypes.POINTER(IrDetachObservationHandle)]
ams_mel_ir_c2_close_with_result_v1.restype = ctypes.c_int32
ams_mel_ir_health_close_with_result_v1 = _LIBRARY.ams_mel_ir_health_close_with_result_v1
ams_mel_ir_health_close_with_result_v1.argtypes = [ctypes.POINTER(IrHealthHandle), ctypes.POINTER(IrDetachResultV1), ctypes.POINTER(IrDetachObservationHandle)]
ams_mel_ir_health_close_with_result_v1.restype = ctypes.c_int32
ams_mel_ir_instrumentation_close_with_result_v1 = _LIBRARY.ams_mel_ir_instrumentation_close_with_result_v1
ams_mel_ir_instrumentation_close_with_result_v1.argtypes = [ctypes.POINTER(IrInstrumentationHandle), ctypes.POINTER(IrDetachResultV1), ctypes.POINTER(IrDetachObservationHandle)]
ams_mel_ir_instrumentation_close_with_result_v1.restype = ctypes.c_int32
class IrStackHeaderV1(ctypes.Structure):
    _fields_ = [("capability_id", UciIdV1), ("activity_id", UciIdV1),
                ("stack_id", ctypes.c_uint32), ("packed_pixels_size", ctypes.c_uint32),
                ("width", ctypes.c_uint32), ("height", ctypes.c_uint32),
                ("dead_pixel_mask", ctypes.c_uint32), ("platform_id", ctypes.c_uint16),
                ("stack_depth", ctypes.c_uint16), ("txa_fom", ctypes.c_uint8),
                ("bit_depth", ctypes.c_uint8), ("pixel_depth", ctypes.c_uint8)]
IrStackHeaderHandle = ctypes.c_void_p
ams_mel_ir_stacked_open_listener = _LIBRARY.ams_mel_ir_stacked_open_listener
ams_mel_ir_stacked_open_listener.argtypes = [SessionHandle, ctypes.POINTER(IrStackedConfigV1), ctypes.c_size_t, ctypes.POINTER(IrStackedHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_stacked_open_listener.restype = ctypes.c_int32
ams_mel_ir_stacked_receive_header = _LIBRARY.ams_mel_ir_stacked_receive_header
ams_mel_ir_stacked_receive_header.argtypes = [IrStackedHandle, ctypes.c_uint32, ctypes.POINTER(IrStackHeaderHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_stacked_receive_header.restype = ctypes.c_int32
ams_mel_ir_stack_header_view = _LIBRARY.ams_mel_ir_stack_header_view
ams_mel_ir_stack_header_view.argtypes = [IrStackHeaderHandle, ctypes.POINTER(IrStackHeaderV1)]
ams_mel_ir_stack_header_view.restype = ctypes.c_int32
ams_mel_ir_stack_header_close = _LIBRARY.ams_mel_ir_stack_header_close
ams_mel_ir_stack_header_close.argtypes = [ctypes.POINTER(IrStackHeaderHandle)]
ams_mel_ir_stack_header_close.restype = ctypes.c_int32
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

ams_mel_ir_scheduling_close_with_result_v1 = _LIBRARY.ams_mel_ir_scheduling_close_with_result_v1
ams_mel_ir_scheduling_close_with_result_v1.argtypes = [ctypes.POINTER(IrSchedulingHandle), ctypes.POINTER(IrDetachResultV1), ctypes.POINTER(IrDetachObservationHandle)]
ams_mel_ir_scheduling_close_with_result_v1.restype = ctypes.c_int32

ams_mel_ir_track_close_with_result_v1 = _LIBRARY.ams_mel_ir_track_close_with_result_v1
ams_mel_ir_track_close_with_result_v1.argtypes = [ctypes.POINTER(IrTrackHandle), ctypes.POINTER(IrDetachResultV1), ctypes.POINTER(IrDetachObservationHandle)]
ams_mel_ir_track_close_with_result_v1.restype = ctypes.c_int32

ams_mel_ir_stream_close_with_result_v1 = _LIBRARY.ams_mel_ir_stream_close_with_result_v1
ams_mel_ir_stream_close_with_result_v1.argtypes = [ctypes.POINTER(IrStreamHandle), ctypes.POINTER(IrDetachResultV1), ctypes.POINTER(IrDetachObservationHandle)]
ams_mel_ir_stream_close_with_result_v1.restype = ctypes.c_int32
ams_mel_ir_stream_stop_with_result_v1 = _LIBRARY.ams_mel_ir_stream_stop_with_result_v1
ams_mel_ir_stream_stop_with_result_v1.argtypes = [IrStreamHandle, ctypes.POINTER(IrDetachResultV1), ctypes.POINTER(IrDetachObservationHandle)]
ams_mel_ir_stream_stop_with_result_v1.restype = ctypes.c_int32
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
ams_mel_ir_track_metadata_open_v2 = _LIBRARY.ams_mel_ir_track_metadata_open_v2
ams_mel_ir_track_metadata_open_v2.argtypes = [IrTrackHandle, ctypes.c_size_t, ctypes.c_uint32, ctypes.POINTER(IrTrackMetadataHandle), CharPointer, ctypes.c_size_t, SizePointer]
ams_mel_ir_track_metadata_open_v2.restype = ctypes.c_int32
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

AMS_MEL_IR_BUFFER_ADDRESS_NULL, AMS_MEL_IR_BUFFER_ADDRESS_IN_STORAGE, AMS_MEL_IR_BUFFER_ADDRESS_OUTSIDE_STORAGE = range(3)

class IrBufferAddressesV1(ctypes.Structure):
    _fields_ = [
        ("buffer_offset", ctypes.c_uint64),
        ("image_offset", ctypes.c_uint64),
        ("buffer_location", ctypes.c_uint32),
        ("image_location", ctypes.c_uint32),
    ]

ams_mel_ir_buffer_observe_addresses_v1 = _LIBRARY.ams_mel_ir_buffer_observe_addresses_v1
ams_mel_ir_buffer_observe_addresses_v1.argtypes = [IrBufferHandle, ctypes.POINTER(IrBufferAddressesV1), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_buffer_observe_addresses_v1.restype = ctypes.c_int32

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


AMS_MEL_IR_RELEASE_NO_OPERATION = 0
AMS_MEL_IR_RELEASE_SUCCEEDED = 1
AMS_MEL_IR_RELEASE_REFUSED = 2
AMS_MEL_IR_RELEASE_EXCEPTION = 3
AMS_MEL_IR_RELEASE_UNCERTAIN = 4
AMS_MEL_IR_RELEASE_CLEANUP_NOT_OBSERVED = 0
AMS_MEL_IR_RELEASE_CLEANUP_DEFERRED = 1
AMS_MEL_IR_RELEASE_CLEANUP_SUCCEEDED = 2
AMS_MEL_IR_RELEASE_CLEANUP_FAILED = 3


class IrReleaseResultV1(ctypes.Structure):
    _fields_ = [(name, ctypes.c_uint32) for name in (
        "release_kind", "has_provider_return", "provider_return", "image_cleanup")]


ams_mel_ir_image_checkout_lease_close_v1 = _LIBRARY.ams_mel_ir_image_checkout_lease_close_v1
ams_mel_ir_image_checkout_lease_close_v1.argtypes = [ctypes.POINTER(IrImageCheckoutLeaseHandle), ctypes.POINTER(IrReleaseResultV1), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_image_checkout_lease_close_v1.restype = ctypes.c_int32
ams_mel_ir_frame_snapshot_close_v1 = _LIBRARY.ams_mel_ir_frame_snapshot_close_v1
ams_mel_ir_frame_snapshot_close_v1.argtypes = [ctypes.POINTER(IrFrameSnapshotHandle), ctypes.POINTER(IrReleaseResultV1), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_frame_snapshot_close_v1.restype = ctypes.c_int32

IrImageReleaseObserverHandle = ctypes.c_void_p
AMS_MEL_IR_IMAGE_RELEASE_OWNED_COPY = 1
AMS_MEL_IR_IMAGE_RELEASE_SNAPSHOT_CLEANUP = 2
AMS_MEL_IR_IMAGE_RELEASE_CALLBACK_REJECTED = 3
AMS_MEL_IR_IMAGE_RELEASE_MALFORMED = 4
AMS_MEL_IR_IMAGE_RELEASE_QUEUE_OVERFLOW = 5
AMS_MEL_IR_IMAGE_RELEASE_ADMISSION_STOPPED = 6
AMS_MEL_IR_IMAGE_RELEASE_QUEUE_DRAIN = 7
AMS_MEL_IR_IMAGE_RELEASE_LEASE_FINALIZED = 8


class IrImageReleaseEventV1(ctypes.Structure):
    _fields_ = [("reason", ctypes.c_uint32), ("attempted", ctypes.c_uint32),
                ("result", IrReleaseResultV1)]


ams_mel_ir_image_release_observer_open_v1 = _LIBRARY.ams_mel_ir_image_release_observer_open_v1
ams_mel_ir_image_release_observer_open_v1.argtypes = [IrStreamHandle, ctypes.c_size_t, ctypes.POINTER(IrImageReleaseObserverHandle)]
ams_mel_ir_image_release_observer_open_v1.restype = ctypes.c_int32
ams_mel_ir_image_release_observer_poll_v1 = _LIBRARY.ams_mel_ir_image_release_observer_poll_v1
ams_mel_ir_image_release_observer_poll_v1.argtypes = [IrImageReleaseObserverHandle, ctypes.POINTER(IrImageReleaseEventV1), ctypes.POINTER(ctypes.c_uint64)]
ams_mel_ir_image_release_observer_poll_v1.restype = ctypes.c_int32
ams_mel_ir_image_release_observer_close_v1 = _LIBRARY.ams_mel_ir_image_release_observer_close_v1
ams_mel_ir_image_release_observer_close_v1.argtypes = [ctypes.POINTER(IrImageReleaseObserverHandle)]
ams_mel_ir_image_release_observer_close_v1.restype = ctypes.c_int32
ams_mel_ir_frame_snapshot_return_v1 = _LIBRARY.ams_mel_ir_frame_snapshot_return_v1
ams_mel_ir_frame_snapshot_return_v1.argtypes = [ctypes.POINTER(IrFrameSnapshotHandle), ctypes.c_uint32]
ams_mel_ir_frame_snapshot_return_v1.restype = ctypes.c_int32
ams_mel_ir_image_checkout_lease_finalize_v1 = _LIBRARY.ams_mel_ir_image_checkout_lease_finalize_v1
ams_mel_ir_image_checkout_lease_finalize_v1.argtypes = [ctypes.POINTER(IrImageCheckoutLeaseHandle)]
ams_mel_ir_image_checkout_lease_finalize_v1.restype = ctypes.c_int32

IrStackedReleaseObserverHandle = ctypes.c_void_p
AMS_MEL_IR_STACKED_RELEASE_HEADER_ACCEPTED = 1
AMS_MEL_IR_STACKED_RELEASE_HEADER_COPY_REJECTED = 2
AMS_MEL_IR_STACKED_RELEASE_HEADER_QUEUE_FULL = 3
AMS_MEL_IR_STACKED_RELEASE_INACTIVE_OR_MISMATCHED = 4
AMS_MEL_IR_STACKED_RELEASE_NULL_BUFFER = 5
AMS_MEL_IR_STACKED_RELEASE_DEFERRED = 6
AMS_MEL_IR_STACKED_RELEASE_UNSAFE_ADMISSION = 7
AMS_MEL_IR_STACKED_RELEASE_HEADER_NOT_PUBLISHED = 8


class IrStackedReleaseEventV1(ctypes.Structure):
    _fields_ = [("reason", ctypes.c_uint32), ("attempted", ctypes.c_uint32),
                ("result", IrReleaseResultV1)]


ams_mel_ir_stacked_release_observer_open_v1 = _LIBRARY.ams_mel_ir_stacked_release_observer_open_v1
ams_mel_ir_stacked_release_observer_open_v1.argtypes = [IrStackedHandle, ctypes.c_size_t, ctypes.POINTER(IrStackedReleaseObserverHandle), *_CHANNEL_DIAGNOSTIC]
ams_mel_ir_stacked_release_observer_open_v1.restype = ctypes.c_int32
ams_mel_ir_stacked_release_observer_poll_v1 = _LIBRARY.ams_mel_ir_stacked_release_observer_poll_v1
ams_mel_ir_stacked_release_observer_poll_v1.argtypes = [IrStackedReleaseObserverHandle, ctypes.POINTER(IrStackedReleaseEventV1), ctypes.POINTER(ctypes.c_uint64)]
ams_mel_ir_stacked_release_observer_poll_v1.restype = ctypes.c_int32
ams_mel_ir_stacked_release_observer_close_v1 = _LIBRARY.ams_mel_ir_stacked_release_observer_close_v1
ams_mel_ir_stacked_release_observer_close_v1.argtypes = [ctypes.POINTER(IrStackedReleaseObserverHandle)]
ams_mel_ir_stacked_release_observer_close_v1.restype = ctypes.c_int32


# Domain-owned ABI inventory: exactly the functions bound by this partition.
BOUND_FUNCTION_NAMES = (
    "ams_mel_ir_image_checkout_open",
    "ams_mel_ir_image_checkout_receive",
    "ams_mel_ir_image_checkout_get_counters",
    "ams_mel_ir_image_checkout_close",
    "ams_mel_ir_image_checkout_lease_close",
    "ams_mel_ir_image_checkout_lease_close_v1",
    "ams_mel_ir_frame_snapshot_close_v1",
    "ams_mel_ir_image_release_observer_open_v1",
    "ams_mel_ir_image_release_observer_poll_v1",
    "ams_mel_ir_image_release_observer_close_v1",
    "ams_mel_ir_frame_snapshot_return_v1",
    "ams_mel_ir_image_checkout_lease_finalize_v1",
    "ams_mel_ir_buffer_open",
    "ams_mel_ir_buffer_get_info",
    "ams_mel_ir_buffer_observe_addresses_v1",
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
    "ams_mel_ir_stream_open",
    "ams_mel_ir_stream_open_v2",
    "ams_mel_ir_image_control_open",
    "ams_mel_ir_stream_start",
    "ams_mel_ir_stream_receive",
    "ams_mel_ir_stream_get_capabilities",
    "ams_mel_ir_image_metadata_open",
    "ams_mel_ir_image_metadata_open_v2",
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
    "ams_mel_ir_frame_snapshot_storage_bounds_v1",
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
    "ams_mel_ir_c2_metadata_open_v2",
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
    "ams_mel_ir_health_metadata_open_v2",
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
    "ams_mel_ir_track_close_with_result_v1",
    "ams_mel_ir_stream_close_with_result_v1",
    "ams_mel_ir_stream_stop_with_result_v1",
    "ams_mel_ir_stacked_open",
    "ams_mel_ir_scheduling_open",
    "ams_mel_ir_stacked_enable",
    "ams_mel_ir_scheduling_enable",
    "ams_mel_ir_stacked_get_capabilities",
    "ams_mel_ir_scheduling_get_capabilities",
    "ams_mel_ir_stacked_close",
    "ams_mel_ir_stacked_close_with_result_v1",
    "ams_mel_ir_detach_observation_read_v1",
    "ams_mel_ir_detach_observation_close_v1",
    "ams_mel_ir_c2_close_with_result_v1",
    "ams_mel_ir_health_close_with_result_v1",
    "ams_mel_ir_instrumentation_close_with_result_v1",
    "ams_mel_ir_stacked_open_listener",
    "ams_mel_ir_stacked_release_observer_open_v1",
    "ams_mel_ir_stacked_release_observer_poll_v1",
    "ams_mel_ir_stacked_release_observer_close_v1",
    "ams_mel_ir_stacked_receive_header",
    "ams_mel_ir_stack_header_view",
    "ams_mel_ir_stack_header_close",
    "ams_mel_ir_scheduling_exec_abort",
    "ams_mel_ir_scheduling_exec_stare",
    "ams_mel_ir_scheduling_exec_scan",
    "ams_mel_ir_scheduling_exec_track",
    "ams_mel_ir_scheduling_send_prioritized_tracks",
    "ams_mel_ir_track_list_request_wait",
    "ams_mel_ir_track_list_request_close",
    "ams_mel_ir_scheduling_close",
    "ams_mel_ir_scheduling_close_with_result_v1",
    "ams_mel_ir_image_candidate_open",
    "ams_mel_ir_image_candidate_preproc_open",
    "ams_mel_ir_image_los3d_open",
    "ams_mel_ir_stacked_los3d_open",
    "ams_mel_ir_los3d_receive",
    "ams_mel_ir_los3d_get_counters",
    "ams_mel_ir_los3d_close",
    "ams_mel_ir_track_metadata_open",
    "ams_mel_ir_track_metadata_open_v2",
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
)
