"""Private RF ctypes declarations; depends only on the Common partition."""

from __future__ import annotations

import ctypes

from ._native_common import (
    CharPointer,
    DoubleSpanV1,
    I32SpanV1,
    ProviderVersionV1,
    StringViewSpanV1,
    StringViewV1,
    U32SpanV1,
    U64SpanV1,
    U8SpanV1,
    UciIdSpanV1,
    _CHANNEL_DIAGNOSTIC,
    _LIBRARY,
)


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


# Domain-owned ABI inventory: exactly the functions bound by this partition.
BOUND_FUNCTION_NAMES = (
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
