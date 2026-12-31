/* Compiled IR declarations for python/tests/test_abi_ir.py. */
#include "abi_probe.h"

/* These are uint32_t ABI carriers, including the widened upstream BandType.
 * In particular, the legacy flags word and the snapshot ordinal span differ. */
_Static_assert(_Generic((ams_mel_ir_pixel_format_t)0, uint32_t: 1, default: 0), "pixel format");
_Static_assert(_Generic((ams_mel_ir_band_type_t)0, uint32_t: 1, default: 0), "band type");
_Static_assert(_Generic((ams_mel_ir_image_type_t)0, uint32_t: 1, default: 0), "image type");
_Static_assert(_Generic((ams_mel_ir_image_flip_t)0, uint32_t: 1, default: 0), "image flip");
_Static_assert(_Generic((ams_mel_ir_image_flag_t)0, uint32_t: 1, default: 0), "image flag");
_Static_assert(_Generic((ams_mel_ir_bad_pixel_reason_t)0, uint32_t: 1, default: 0), "bad pixel reason");
_Static_assert(_Generic(((ams_mel_ir_frame_v1){0}).image_flags, uint32_t: 1, default: 0), "legacy flags");
_Static_assert(_Generic(((ams_mel_ir_frame_snapshot_v1){0}).image_flags,
                        ams_mel_u32_span_v1: 1, default: 0), "snapshot flags");

int main(void)
{
    ams_mel_status_t (*stream_open)(const ams_mel_session *,
        const ams_mel_ir_stream_config_v1 *, ams_mel_ir_stream **, char *,
        size_t, size_t *) = ams_mel_ir_stream_open;
    ams_mel_status_t (*stream_open_v2)(const ams_mel_session *,
        const ams_mel_ir_stream_config_v1 *, const ams_mel_ir_acquisition_v1 *,
        ams_mel_ir_stream **, char *, size_t, size_t *) = ams_mel_ir_stream_open_v2;
    (void)stream_open_v2;
    ams_mel_status_t (*stream_start)(ams_mel_ir_stream *, char *, size_t,
        size_t *) = ams_mel_ir_stream_start;
    ams_mel_status_t (*stream_receive)(ams_mel_ir_stream *, uint32_t,
        ams_mel_ir_frame_v1 *, char *, size_t, size_t *) =
        ams_mel_ir_stream_receive;
    ams_mel_status_t (*stream_cap)(ams_mel_ir_stream *, ams_mel_ir_channel_capability **, char *, size_t, size_t *) = ams_mel_ir_stream_get_capabilities;
    ams_mel_status_t (*image_open)(ams_mel_ir_stream *, size_t, ams_mel_ir_image_metadata **, char *, size_t, size_t *) = ams_mel_ir_image_metadata_open;
    ams_mel_status_t (*c2_metadata_open_v2)(ams_mel_ir_c2 *, size_t, uint32_t, ams_mel_ir_c2_metadata **, char *, size_t, size_t *) = ams_mel_ir_c2_metadata_open_v2;
    (void)c2_metadata_open_v2;
    ams_mel_status_t (*image_receive)(ams_mel_ir_image_metadata *, uint32_t, ams_mel_ir_image_metadata_event **, char *, size_t, size_t *) = ams_mel_ir_image_metadata_receive;
    ams_mel_status_t (*image_counters)(const ams_mel_ir_image_metadata *, ams_mel_ir_metadata_counters_v1 *, char *, size_t, size_t *) = ams_mel_ir_image_metadata_get_counters;
    ams_mel_status_t (*image_close)(ams_mel_ir_image_metadata **, char *, size_t, size_t *) = ams_mel_ir_image_metadata_close;
    ams_mel_status_t (*image_view)(const ams_mel_ir_image_metadata_event *, const ams_mel_ir_image_metadata_event_v1 **, char *, size_t, size_t *) = ams_mel_ir_image_metadata_event_view;
    ams_mel_status_t (*image_event_close)(ams_mel_ir_image_metadata_event **, char *, size_t, size_t *) = ams_mel_ir_image_metadata_event_close;
    ams_mel_status_t (*navigation_submit)(ams_mel_ir_stream *, const ams_mel_navigation_report_v1 *, ams_mel_ir_navigation_request **, char *, size_t, size_t *) = ams_mel_ir_stream_submit_navigation_report;
    ams_mel_status_t (*navigation_wait)(const ams_mel_ir_navigation_request *, uint32_t, ams_mel_ir_navigation_result_v1 *, char *, size_t, size_t *) = ams_mel_ir_navigation_request_wait;
    ams_mel_status_t (*navigation_close)(ams_mel_ir_navigation_request **, char *, size_t, size_t *) = ams_mel_ir_navigation_request_close;
    (void)navigation_submit; (void)navigation_wait; (void)navigation_close;
    ams_mel_status_t (*snapshot_receive)(ams_mel_ir_stream *, uint32_t,
        ams_mel_ir_frame_snapshot **, char *, size_t, size_t *) = ams_mel_ir_stream_receive_snapshot;
    ams_mel_status_t (*snapshot_receive_v2)(ams_mel_ir_stream *, uint32_t,
        ams_mel_ir_frame_snapshot **, ams_mel_ir_representation_v1 *, char *, size_t, size_t *) =
        ams_mel_ir_stream_receive_snapshot_v2;
    (void)snapshot_receive_v2;
    ams_mel_status_t (*snapshot_view)(const ams_mel_ir_frame_snapshot *,
        const ams_mel_ir_frame_snapshot_v1 **, char *, size_t, size_t *) = ams_mel_ir_frame_snapshot_view;
    ams_mel_status_t (*snapshot_close)(ams_mel_ir_frame_snapshot **, char *, size_t, size_t *) = ams_mel_ir_frame_snapshot_close;
    (void)snapshot_receive; (void)snapshot_view; (void)snapshot_close;
    ams_mel_status_t (*stream_get_counters)(const ams_mel_ir_stream *,
        ams_mel_ir_stream_counters_v1 *, char *, size_t, size_t *) =
        ams_mel_ir_stream_get_counters;
    ams_mel_status_t (*stream_stop)(ams_mel_ir_stream *, char *, size_t,
        size_t *) = ams_mel_ir_stream_stop;
    ams_mel_status_t (*stream_close)(ams_mel_ir_stream **, char *, size_t,
        size_t *) = ams_mel_ir_stream_close;
    ams_mel_status_t (*c2_open)(const ams_mel_session *,
        const ams_mel_ir_c2_config_v1 *, ams_mel_ir_c2 **, char *, size_t,
        size_t *) = ams_mel_ir_c2_open;
    ams_mel_status_t (*c2_enable)(ams_mel_ir_c2 *, char *, size_t, size_t *) =
        ams_mel_ir_c2_enable;
    ams_mel_status_t (*c2_submit_operate)(ams_mel_ir_c2 *, uint32_t,
        ams_mel_ir_mode_request **, char *, size_t, size_t *) =
        ams_mel_ir_c2_submit_operate;
    ams_mel_status_t (*c2_submit_mode)(ams_mel_ir_c2 *, const ams_mel_ir_mode_command_v1 *, ams_mel_ir_mode_request **, char *, size_t, size_t *) = ams_mel_ir_c2_submit_mode;
    ams_mel_status_t (*c2_submit_full_bit)(ams_mel_ir_c2 *, const ams_mel_ir_bit_command_v1 *, ams_mel_ir_return_request **, char *, size_t, size_t *) = ams_mel_ir_c2_submit_bit;
    ams_mel_status_t (*c2_submit_config)(ams_mel_ir_c2 *, const ams_mel_ir_config_set_command_v1 *, ams_mel_ir_return_request **, char *, size_t, size_t *) = ams_mel_ir_c2_submit_config_set;
    ams_mel_status_t (*mode_request_wait)(const ams_mel_ir_mode_request *,
        uint32_t, ams_mel_ir_mode_result_v1 *, char *, size_t, size_t *) =
        ams_mel_ir_mode_request_wait;
    ams_mel_status_t (*mode_request_close)(ams_mel_ir_mode_request **, char *,
        size_t, size_t *) = ams_mel_ir_mode_request_close;
    ams_mel_status_t (*c2_submit_bit_noop)(ams_mel_ir_c2 *, uint32_t,
        ams_mel_ir_return_request **, char *, size_t, size_t *) =
        ams_mel_ir_c2_submit_bit_noop;
    ams_mel_status_t (*return_request_wait)(const ams_mel_ir_return_request *,
        uint32_t, ams_mel_ir_return_result_v1 *, char *, size_t, size_t *) =
        ams_mel_ir_return_request_wait;
    ams_mel_status_t (*return_request_close)(ams_mel_ir_return_request **,
        char *, size_t, size_t *) = ams_mel_ir_return_request_close;
    ams_mel_status_t (*c2_close)(ams_mel_ir_c2 **, char *, size_t, size_t *) =
        ams_mel_ir_c2_close;
    ams_mel_status_t (*keepalive)(ams_mel_ir_c2 *, ams_mel_ir_return_request **, char *, size_t, size_t *) = ams_mel_ir_c2_send_keepalive;
    ams_mel_status_t (*submit_comms)(ams_mel_ir_c2 *, const ams_mel_ir_channel_comms_test_request_v1 *, ams_mel_ir_channel_comms_request **, char *, size_t, size_t *) = ams_mel_ir_c2_submit_comms_test;
    ams_mel_status_t (*wait_comms)(const ams_mel_ir_channel_comms_request *, uint32_t, ams_mel_ir_channel_comms_test_result_v1 *, char *, size_t, size_t *) = ams_mel_ir_channel_comms_request_wait;
    ams_mel_status_t (*close_comms)(ams_mel_ir_channel_comms_request **, char *, size_t, size_t *) = ams_mel_ir_channel_comms_request_close;
    ams_mel_status_t (*register_comms)(ams_mel_ir_c2_metadata *, char *, size_t, size_t *) = ams_mel_ir_c2_metadata_register_comms_test;
    ams_mel_status_t (*get_cap)(ams_mel_ir_c2 *, ams_mel_ir_channel_capability **, char *, size_t, size_t *) = ams_mel_ir_c2_get_capabilities;
    ams_mel_status_t (*view_cap)(const ams_mel_ir_channel_capability *, const ams_mel_ir_channel_capability_v1 **, char *, size_t, size_t *) = ams_mel_ir_channel_capability_view;
    ams_mel_status_t (*close_cap)(ams_mel_ir_channel_capability **, char *, size_t, size_t *) = ams_mel_ir_channel_capability_close;
    ams_mel_status_t (*health_open)(const ams_mel_session *, const ams_mel_ir_health_config_v1 *, ams_mel_ir_health **, char *, size_t, size_t *) = ams_mel_ir_health_open;
    ams_mel_status_t (*health_enable)(ams_mel_ir_health *, char *, size_t, size_t *) = ams_mel_ir_health_enable;
    ams_mel_status_t (*health_cap)(ams_mel_ir_health *, ams_mel_ir_channel_capability **, char *, size_t, size_t *) = ams_mel_ir_health_get_capabilities;
    ams_mel_status_t (*health_close)(ams_mel_ir_health **, char *, size_t, size_t *) = ams_mel_ir_health_close;
    ams_mel_status_t (*health_metadata_open)(ams_mel_ir_health *, size_t, ams_mel_ir_health_metadata **, char *, size_t, size_t *) = ams_mel_ir_health_metadata_open;
    ams_mel_status_t (*health_receive)(ams_mel_ir_health_metadata *, uint32_t, ams_mel_ir_health_metadata_event **, char *, size_t, size_t *) = ams_mel_ir_health_metadata_receive;
    ams_mel_status_t (*health_counters)(const ams_mel_ir_health_metadata *, ams_mel_ir_metadata_counters_v1 *, char *, size_t, size_t *) = ams_mel_ir_health_metadata_get_counters;
    ams_mel_status_t (*health_metadata_close)(ams_mel_ir_health_metadata **, char *, size_t, size_t *) = ams_mel_ir_health_metadata_close;
    ams_mel_status_t (*health_view)(const ams_mel_ir_health_metadata_event *, const ams_mel_ir_health_metadata_event_v1 **, char *, size_t, size_t *) = ams_mel_ir_health_metadata_event_view;
    ams_mel_status_t (*health_event_close)(ams_mel_ir_health_metadata_event **, char *, size_t, size_t *) = ams_mel_ir_health_metadata_event_close;
    (void)stream_cap; (void)image_open; (void)image_receive; (void)image_counters; (void)image_close; (void)image_view; (void)image_event_close;
    (void)stream_open;
    (void)stream_start;
    (void)stream_receive;
    (void)stream_get_counters;
    (void)stream_stop;
    (void)stream_close;
    (void)c2_open;
    (void)c2_enable;
    (void)c2_submit_operate;
    (void)c2_submit_mode; (void)c2_submit_full_bit; (void)c2_submit_config;
    (void)mode_request_wait;
    (void)mode_request_close;
    (void)c2_submit_bit_noop;
    (void)return_request_wait;
    (void)return_request_close;
    (void)c2_close;
    (void)keepalive; (void)submit_comms; (void)wait_comms; (void)close_comms;
    (void)register_comms; (void)get_cap; (void)view_cap; (void)close_cap;
    (void)health_open; (void)health_enable; (void)health_cap; (void)health_close;
    (void)health_metadata_open; (void)health_receive; (void)health_counters;
    (void)health_metadata_close; (void)health_view; (void)health_event_close;
    VALUE(AMS_MEL_IR_CHANNEL_IRST_IMAGE);
    VALUE(AMS_MEL_IR_CHANNEL_COMMAND_AND_CONTROL);
    VALUE(AMS_MEL_IR_MFA_MODE_UNUSED);
    VALUE(AMS_MEL_IR_MFA_MODE_TASK_SCHED);
    VALUE(AMS_MEL_IR_MFA_MODE_SCAN_VOLUME_SCHED);
    VALUE(AMS_MEL_IR_MFA_MODE_SCAN_BAR_SCHED);
    VALUE(AMS_MEL_IR_MFA_STATE_NOT_SET); VALUE(AMS_MEL_IR_MFA_STATE_UNKNOWN); VALUE(AMS_MEL_IR_MFA_STATE_NOT_INSTALLED); VALUE(AMS_MEL_IR_MFA_STATE_OFF); VALUE(AMS_MEL_IR_MFA_STATE_PRE_INITIALIZATION); VALUE(AMS_MEL_IR_MFA_STATE_INITIALIZATION); VALUE(AMS_MEL_IR_MFA_STATE_STANDBY); VALUE(AMS_MEL_IR_MFA_STATE_OPERATE); VALUE(AMS_MEL_IR_MFA_STATE_OPERATE_RX_ONLY); VALUE(AMS_MEL_IR_MFA_STATE_OPERATE_TX_ONLY); VALUE(AMS_MEL_IR_MFA_STATE_MAINTENANCE); VALUE(AMS_MEL_IR_MFA_STATE_CALIBRATION); VALUE(AMS_MEL_IR_MFA_STATE_INITIATED_BIT); VALUE(AMS_MEL_IR_MFA_STATE_SHUTDOWN); VALUE(AMS_MEL_IR_MFA_STATE_DEGRADED); VALUE(AMS_MEL_IR_MFA_STATE_MAX_EXCLUSIVE); VALUE(AMS_MEL_IR_COORD_FRAME_INERTIAL); VALUE(AMS_MEL_IR_COORD_FRAME_AIRCRAFT); VALUE(AMS_MEL_IR_DEGRADATION_CAPACITY); VALUE(AMS_MEL_IR_DEGRADATION_VOLUME); VALUE(AMS_MEL_IR_DEGRADATION_RANGE); VALUE(AMS_MEL_IR_DEGRADATION_REVISIT);
    VALUE(AMS_MEL_IR_RETURN_SUCCESS);
    VALUE(AMS_MEL_IR_RETURN_BAD_POINTER);
    VALUE(AMS_MEL_IR_RETURN_FAIL);
    VALUE(AMS_MEL_IR_RETURN_NOT_SUPPORTED);
    VALUE(AMS_MEL_IR_RETURN_NOT_IMPLEMENTED);
    VALUE(AMS_MEL_IR_PIXEL_MONO);
    VALUE(AMS_MEL_IR_PIXEL_RGB);
    VALUE(AMS_MEL_IR_PIXEL_BAYER);
    VALUE(AMS_MEL_IR_BAND_INVALID);
    VALUE(AMS_MEL_IR_BAND_MULTIBAND);
    VALUE(AMS_MEL_IR_BAND_IR_FAR);
    VALUE(AMS_MEL_IR_BAND_IR_NEAR);
    VALUE(AMS_MEL_IR_BAND_IR_LONGWAVE);
    VALUE(AMS_MEL_IR_BAND_IR_MIDWAVE);
    VALUE(AMS_MEL_IR_BAND_IR_SHORTWAVE);
    VALUE(AMS_MEL_IR_BAND_VISIBLE_WHITE);
    VALUE(AMS_MEL_IR_BAND_VISIBLE_RED);
    VALUE(AMS_MEL_IR_BAND_VISIBLE_GREEN);
    VALUE(AMS_MEL_IR_BAND_VISIBLE_BLUE);
    VALUE(AMS_MEL_IR_BAND_UVA);
    VALUE(AMS_MEL_IR_BAND_UVB);
    VALUE(AMS_MEL_IR_BAND_UVC);
    VALUE(AMS_MEL_IR_BAND_UV_VACUUM);
    VALUE(AMS_MEL_IR_IMAGE_STARING);
    VALUE(AMS_MEL_IR_IMAGE_SCANNING);
    VALUE(AMS_MEL_IR_IMAGE_RESERVED13);
    VALUE(AMS_MEL_IR_IMAGE_FLAG_SCAN_FIRST);
    VALUE(AMS_MEL_IR_IMAGE_FLAG_SCAN_LAST);
    VALUE(AMS_MEL_IR_IMAGE_FLAG_STARE_SNAPSHOT);
    VALUE(AMS_MEL_IR_IMAGE_FLAG_STARE_ROLLING);
    VALUE(AMS_MEL_IR_ORIENTATION_EULER);
    VALUE(AMS_MEL_IR_ORIENTATION_QUATERNION);
    VALUE(AMS_MEL_IR_FLIP_NONE);
    VALUE(AMS_MEL_IR_FLIP_VERTICAL);
    VALUE(AMS_MEL_IR_FLIP_HORIZONTAL);
    VALUE(AMS_MEL_IR_FLIP_BOTH);
    LAYOUT(ams_mel_ir_scan_type_v1); FIELD(ams_mel_ir_scan_type_v1, continuous_scan); FIELD(ams_mel_ir_scan_type_v1, returning); FIELD(ams_mel_ir_scan_type_v1, agile_scan);
    LAYOUT(ams_mel_ir_scan_param_v1); FIELD(ams_mel_ir_scan_param_v1, elevation_defined_with_range_and_altitude); FIELD(ams_mel_ir_scan_param_v1, center_az_rad); FIELD(ams_mel_ir_scan_param_v1, center_el_rad); FIELD(ams_mel_ir_scan_param_v1, center_frame_ref_el); FIELD(ams_mel_ir_scan_param_v1, center_frame_ref_az); FIELD(ams_mel_ir_scan_param_v1, scan_width_rad); FIELD(ams_mel_ir_scan_param_v1, scan_height_rad); FIELD(ams_mel_ir_scan_param_v1, scan_type); FIELD(ams_mel_ir_scan_param_v1, scan_id); FIELD(ams_mel_ir_scan_param_v1, scan_rate_rad_per_second); FIELD(ams_mel_ir_scan_param_v1, preferred_revisit_interval_seconds); FIELD(ams_mel_ir_scan_param_v1, required_revisit_interval_seconds); FIELD(ams_mel_ir_scan_param_v1, max_range_of_interest_m); FIELD(ams_mel_ir_scan_param_v1, min_range_of_interest_m); FIELD(ams_mel_ir_scan_param_v1, elevation_scan_center_altitude_m); FIELD(ams_mel_ir_scan_param_v1, elevation_scan_center_range_m); FIELD(ams_mel_ir_scan_param_v1, degradation_method);
    LAYOUT(ams_mel_ir_mode_command_v1); FIELD(ams_mel_ir_mode_command_v1, command_id); FIELD(ams_mel_ir_mode_command_v1, state); FIELD(ams_mel_ir_mode_command_v1, mode); FIELD(ams_mel_ir_mode_command_v1, scan_parameters);
    LAYOUT(ams_mel_ir_bit_command_v1); FIELD(ams_mel_ir_bit_command_v1, command_id); FIELD(ams_mel_ir_bit_command_v1, initiate_bit_ids); FIELD(ams_mel_ir_bit_command_v1, cancel_bit_ids); FIELD(ams_mel_ir_bit_command_v1, clear_fault_codes);
    LAYOUT(ams_mel_ir_config_set_command_v1); FIELD(ams_mel_ir_config_set_command_v1, command_id); FIELD(ams_mel_ir_config_set_command_v1, system_time_ns); FIELD(ams_mel_ir_config_set_command_v1, config);
    LAYOUT(ams_mel_ir_stream_config_v1);
    FIELD(ams_mel_ir_stream_config_v1, channel_type);
    FIELD(ams_mel_ir_stream_config_v1, channel_id);
    FIELD(ams_mel_ir_stream_config_v1, platform_id);
    FIELD(ams_mel_ir_stream_config_v1, sensor_location);
    FIELD(ams_mel_ir_stream_config_v1, buffer_count);
    FIELD(ams_mel_ir_stream_config_v1, buffer_size);
    FIELD(ams_mel_ir_stream_config_v1, queue_capacity);
    LAYOUT(ams_mel_ir_c2_config_v1);
    FIELD(ams_mel_ir_c2_config_v1, channel_type);
    FIELD(ams_mel_ir_c2_config_v1, channel_id);
    FIELD(ams_mel_ir_c2_config_v1, platform_id);
    FIELD(ams_mel_ir_c2_config_v1, sensor_location);
    LAYOUT(ams_mel_ir_mode_result_v1);
    FIELD(ams_mel_ir_mode_result_v1, mode);
    FIELD(ams_mel_ir_mode_result_v1, error_code);
    LAYOUT(ams_mel_ir_return_result_v1);
    FIELD(ams_mel_ir_return_result_v1, value);
    FIELD(ams_mel_ir_return_result_v1, error_code);
    LAYOUT(ams_mel_ir_frame_v1);
    FIELD(ams_mel_ir_frame_v1, system_time_ns);
    FIELD(ams_mel_ir_frame_v1, integration_time_ns);
    FIELD(ams_mel_ir_frame_v1, width);
    FIELD(ams_mel_ir_frame_v1, height);
    FIELD(ams_mel_ir_frame_v1, bits_per_pixel);
    FIELD(ams_mel_ir_frame_v1, number_of_bands);
    FIELD(ams_mel_ir_frame_v1, horizontal_fov_rad);
    FIELD(ams_mel_ir_frame_v1, vertical_fov_rad);
    FIELD(ams_mel_ir_frame_v1, pixel_format);
    FIELD(ams_mel_ir_frame_v1, frame_id);
    FIELD(ams_mel_ir_frame_v1, subframe_id);
    FIELD(ams_mel_ir_frame_v1, subframe_total);
    FIELD(ams_mel_ir_frame_v1, image_type);
    FIELD(ams_mel_ir_frame_v1, image_flip);
    FIELD(ams_mel_ir_frame_v1, image_flags);
    FIELD(ams_mel_ir_frame_v1, dither_row);
    FIELD(ams_mel_ir_frame_v1, dither_column);
    FIELD(ams_mel_ir_frame_v1, row_offset);
    FIELD(ams_mel_ir_frame_v1, column_offset);
    FIELD(ams_mel_ir_frame_v1, band_index);
    FIELD(ams_mel_ir_frame_v1, reserved);
    FIELD(ams_mel_ir_frame_v1, pixels);
    FIELD(ams_mel_ir_frame_v1, pixel_capacity);
    FIELD(ams_mel_ir_frame_v1, pixel_required);
    LAYOUT(ams_mel_ir_stream_counters_v1);
    FIELD(ams_mel_ir_stream_counters_v1, frames_received);
    FIELD(ams_mel_ir_stream_counters_v1, frames_dropped_queue_full);
    FIELD(ams_mel_ir_stream_counters_v1, malformed_or_unsupported_frames);
    ams_mel_status_t (*instr_open)(const ams_mel_session *, const ams_mel_ir_instrumentation_config_v1 *, ams_mel_ir_instrumentation **, char *, size_t, size_t *) = ams_mel_ir_instrumentation_open;
    ams_mel_status_t (*instr_enable)(ams_mel_ir_instrumentation *, char *, size_t, size_t *) = ams_mel_ir_instrumentation_enable;
    ams_mel_status_t (*instr_cap)(ams_mel_ir_instrumentation *, ams_mel_ir_channel_capability **, char *, size_t, size_t *) = ams_mel_ir_instrumentation_get_capabilities;
    ams_mel_status_t (*instr_submit)(ams_mel_ir_instrumentation *, const ams_mel_ir_instrumentation_level_command_v1 *, ams_mel_ir_instrumentation_request **, char *, size_t, size_t *) = ams_mel_ir_instrumentation_submit_level;
    ams_mel_status_t (*instr_wait)(const ams_mel_ir_instrumentation_request *, uint32_t, ams_mel_ir_instrumentation_result_v1 *, char *, size_t, size_t *) = ams_mel_ir_instrumentation_request_wait;
    ams_mel_status_t (*instr_req_close)(ams_mel_ir_instrumentation_request **, char *, size_t, size_t *) = ams_mel_ir_instrumentation_request_close;
    ams_mel_status_t (*instr_meta_open)(ams_mel_ir_instrumentation *, size_t, ams_mel_ir_instrumentation_metadata **, char *, size_t, size_t *) = ams_mel_ir_instrumentation_metadata_open;
    ams_mel_status_t (*instr_meta_recv)(ams_mel_ir_instrumentation_metadata *, uint32_t, ams_mel_ir_instrumentation_metadata_event **, char *, size_t, size_t *) = ams_mel_ir_instrumentation_metadata_receive;
    ams_mel_status_t (*instr_meta_counters)(const ams_mel_ir_instrumentation_metadata *, ams_mel_ir_metadata_counters_v1 *, char *, size_t, size_t *) = ams_mel_ir_instrumentation_metadata_get_counters;
    ams_mel_status_t (*instr_meta_close)(ams_mel_ir_instrumentation_metadata **, char *, size_t, size_t *) = ams_mel_ir_instrumentation_metadata_close;
    ams_mel_status_t (*instr_ev_view)(const ams_mel_ir_instrumentation_metadata_event *, const ams_mel_ir_instrumentation_metadata_event_v1 **, char *, size_t, size_t *) = ams_mel_ir_instrumentation_metadata_event_view;
    ams_mel_status_t (*instr_ev_close)(ams_mel_ir_instrumentation_metadata_event **, char *, size_t, size_t *) = ams_mel_ir_instrumentation_metadata_event_close;
    ams_mel_status_t (*instr_close)(ams_mel_ir_instrumentation **, char *, size_t, size_t *) = ams_mel_ir_instrumentation_close;
    ams_mel_status_t (*track_open)(const ams_mel_session *, const ams_mel_ir_track_config_v1 *, ams_mel_ir_track **, char *, size_t, size_t *) = ams_mel_ir_track_open;
    ams_mel_status_t (*track_enable)(ams_mel_ir_track *, char *, size_t, size_t *) = ams_mel_ir_track_enable;
    ams_mel_status_t (*track_caps)(ams_mel_ir_track *, ams_mel_ir_channel_capability **, char *, size_t, size_t *) = ams_mel_ir_track_get_capabilities;
    ams_mel_status_t (*track_close)(ams_mel_ir_track **, char *, size_t, size_t *) = ams_mel_ir_track_close;
    (void)track_open; (void)track_enable; (void)track_caps; (void)track_close;
    /* Task 032B1: the nine public common Channel functions (no output). */
    ams_mel_status_t (*channel_from_c2)(const ams_mel_ir_c2 *, ams_mel_ir_channel **, char *, size_t, size_t *) = ams_mel_ir_channel_from_c2;
    ams_mel_status_t (*channel_from_stream)(const ams_mel_ir_stream *, ams_mel_ir_channel **, char *, size_t, size_t *) = ams_mel_ir_channel_from_stream;
    ams_mel_status_t (*channel_from_health)(const ams_mel_ir_health *, ams_mel_ir_channel **, char *, size_t, size_t *) = ams_mel_ir_channel_from_health;
    ams_mel_status_t (*channel_from_instr)(const ams_mel_ir_instrumentation *, ams_mel_ir_channel **, char *, size_t, size_t *) = ams_mel_ir_channel_from_instrumentation;
    ams_mel_status_t (*channel_from_track)(const ams_mel_ir_track *, ams_mel_ir_channel **, char *, size_t, size_t *) = ams_mel_ir_channel_from_track;
    ams_mel_status_t (*channel_keepalive)(const ams_mel_ir_channel *, ams_mel_ir_return_request **, char *, size_t, size_t *) = ams_mel_ir_channel_send_keepalive;
    ams_mel_status_t (*channel_comms)(const ams_mel_ir_channel *, const ams_mel_ir_channel_comms_test_request_v1 *, ams_mel_ir_channel_comms_request **, char *, size_t, size_t *) = ams_mel_ir_channel_submit_comms_test;
    ams_mel_status_t (*channel_caps)(const ams_mel_ir_channel *, ams_mel_ir_channel_capability **, char *, size_t, size_t *) = ams_mel_ir_channel_get_capabilities;
    ams_mel_status_t (*channel_close)(ams_mel_ir_channel **, char *, size_t, size_t *) = ams_mel_ir_channel_close;
    (void)channel_from_c2; (void)channel_from_stream; (void)channel_from_health; (void)channel_from_instr;
    (void)channel_from_track; (void)channel_keepalive; (void)channel_comms; (void)channel_caps; (void)channel_close;
    ams_mel_status_t (*track_meta_open)(ams_mel_ir_track *, size_t, ams_mel_ir_track_metadata **, char *, size_t, size_t *) = ams_mel_ir_track_metadata_open;
    ams_mel_status_t (*track_meta_open_v2)(ams_mel_ir_track *, size_t, uint32_t, ams_mel_ir_track_metadata **, char *, size_t, size_t *) = ams_mel_ir_track_metadata_open_v2;
    ams_mel_status_t (*track_meta_recv)(ams_mel_ir_track_metadata *, uint32_t, ams_mel_ir_track_metadata_event **, char *, size_t, size_t *) = ams_mel_ir_track_metadata_receive;
    ams_mel_status_t (*track_meta_counters)(const ams_mel_ir_track_metadata *, ams_mel_ir_metadata_counters_v1 *, char *, size_t, size_t *) = ams_mel_ir_track_metadata_get_counters;
    ams_mel_status_t (*track_meta_close)(ams_mel_ir_track_metadata **, char *, size_t, size_t *) = ams_mel_ir_track_metadata_close;
    ams_mel_status_t (*track_ev_view)(const ams_mel_ir_track_metadata_event *, const ams_mel_ir_track_metadata_event_v1 **, char *, size_t, size_t *) = ams_mel_ir_track_metadata_event_view;
    ams_mel_status_t (*track_ev_view2)(const ams_mel_ir_track_metadata_event *, const ams_mel_ir_track_metadata_event_v2 **, char *, size_t, size_t *) = ams_mel_ir_track_metadata_event_view_v2;
    ams_mel_status_t (*track_ev_view3)(const ams_mel_ir_track_metadata_event *, const ams_mel_ir_track_metadata_event_v3 **, char *, size_t, size_t *) = ams_mel_ir_track_metadata_event_view_v3;
    ams_mel_status_t (*track_ev_close)(ams_mel_ir_track_metadata_event **, char *, size_t, size_t *) = ams_mel_ir_track_metadata_event_close;
    (void)track_ev_view2; (void)track_ev_view3;
    (void)track_meta_open; (void)track_meta_open_v2; (void)track_meta_recv; (void)track_meta_counters;
    (void)track_meta_close; (void)track_ev_view; (void)track_ev_close;
    ams_mel_status_t (*track_submit)(ams_mel_ir_track *, const ams_mel_ir_track_data_update_v1 *, ams_mel_ir_track_update_request **, char *, size_t, size_t *) = ams_mel_ir_track_submit_update;
    ams_mel_status_t (*track_upd_wait)(const ams_mel_ir_track_update_request *, uint32_t, ams_mel_ir_track_update_result_v1 *, char *, size_t, size_t *) = ams_mel_ir_track_update_request_wait;
    ams_mel_status_t (*track_upd_close)(ams_mel_ir_track_update_request **, char *, size_t, size_t *) = ams_mel_ir_track_update_request_close;
    (void)track_submit; (void)track_upd_wait; (void)track_upd_close;
    ams_mel_status_t (*track_rsp_submit)(ams_mel_ir_track *, const ams_mel_ir_system_track_data_response_v1 *, ams_mel_ir_track_system_response_request **, char *, size_t, size_t *) = ams_mel_ir_track_submit_system_track_data_response;
    ams_mel_status_t (*track_rsp_wait)(const ams_mel_ir_track_system_response_request *, uint32_t, ams_mel_ir_track_system_response_result_v1 *, char *, size_t, size_t *) = ams_mel_ir_track_system_response_request_wait;
    ams_mel_status_t (*track_rsp_close)(ams_mel_ir_track_system_response_request **, char *, size_t, size_t *) = ams_mel_ir_track_system_response_request_close;
    (void)track_rsp_submit; (void)track_rsp_wait; (void)track_rsp_close;
    (void)instr_open; (void)instr_enable; (void)instr_cap; (void)instr_submit;
    (void)instr_wait; (void)instr_req_close; (void)instr_meta_open; (void)instr_meta_recv;
    (void)instr_meta_counters; (void)instr_meta_close; (void)instr_ev_view;
    (void)instr_ev_close; (void)instr_close;
    RECORD(ams_mel_ir_contributing_sensor_v1, FIELD(ams_mel_ir_contributing_sensor_v1,location); FIELD(ams_mel_ir_contributing_sensor_v1,sensor_id));
    RECORD(ams_mel_ir_directional_v1, FIELD(ams_mel_ir_directional_v1,x); FIELD(ams_mel_ir_directional_v1,y); FIELD(ams_mel_ir_directional_v1,z));
    RECORD(ams_mel_ir_quaternion_v1, FIELD(ams_mel_ir_quaternion_v1,x); FIELD(ams_mel_ir_quaternion_v1,y); FIELD(ams_mel_ir_quaternion_v1,z); FIELD(ams_mel_ir_quaternion_v1,w));
    RECORD(ams_mel_ir_nav_error_v1, FIELD(ams_mel_ir_nav_error_v1,x); FIELD(ams_mel_ir_nav_error_v1,y); FIELD(ams_mel_ir_nav_error_v1,z); FIELD(ams_mel_ir_nav_error_v1,w));
    RECORD(ams_mel_ir_uncertainty_v1, FIELD(ams_mel_ir_uncertainty_v1,sensor_uncertainties); FIELD(ams_mel_ir_uncertainty_v1,platform_uncertainties));
    RECORD(ams_mel_ir_orientation_v1, FIELD(ams_mel_ir_orientation_v1,kind); FIELD(ams_mel_ir_orientation_v1,euler); FIELD(ams_mel_ir_orientation_v1,quaternion));
    RECORD(ams_mel_ir_sensor_inertial_state_v1, FIELD(ams_mel_ir_sensor_inertial_state_v1,system_time_ns); FIELD(ams_mel_ir_sensor_inertial_state_v1,q_xyzw); FIELD(ams_mel_ir_sensor_inertial_state_v1,q_ecef_xyzw); FIELD(ams_mel_ir_sensor_inertial_state_v1,sensor_position); FIELD(ams_mel_ir_sensor_inertial_state_v1,sensor_velocity); FIELD(ams_mel_ir_sensor_inertial_state_v1,uncertainties));
    RECORD(ams_mel_ir_sensor_inertial_state_span_v1, FIELD(ams_mel_ir_sensor_inertial_state_span_v1,data); FIELD(ams_mel_ir_sensor_inertial_state_span_v1,size));
    RECORD(ams_mel_ir_sensor_nav_state_v1, FIELD(ams_mel_ir_sensor_nav_state_v1,position); FIELD(ams_mel_ir_sensor_nav_state_v1,position_error); FIELD(ams_mel_ir_sensor_nav_state_v1,velocity); FIELD(ams_mel_ir_sensor_nav_state_v1,velocity_error); FIELD(ams_mel_ir_sensor_nav_state_v1,acceleration); FIELD(ams_mel_ir_sensor_nav_state_v1,acceleration_error); FIELD(ams_mel_ir_sensor_nav_state_v1,orientation); FIELD(ams_mel_ir_sensor_nav_state_v1,orientation_error); FIELD(ams_mel_ir_sensor_nav_state_v1,orientation_velocity); FIELD(ams_mel_ir_sensor_nav_state_v1,orientation_velocity_error); FIELD(ams_mel_ir_sensor_nav_state_v1,orientation_acceleration); FIELD(ams_mel_ir_sensor_nav_state_v1,orientation_acceleration_error); FIELD(ams_mel_ir_sensor_nav_state_v1,coordinate_system));
    RECORD(ams_mel_ir_sensor_nav_state_span_v1, FIELD(ams_mel_ir_sensor_nav_state_span_v1,data); FIELD(ams_mel_ir_sensor_nav_state_span_v1,size));
    RECORD(ams_mel_ir_acquisition_v1, FIELD(ams_mel_ir_acquisition_v1,profile); FIELD(ams_mel_ir_acquisition_v1,bit_depth); FIELD(ams_mel_ir_acquisition_v1,byte_order); FIELD(ams_mel_ir_acquisition_v1,alignment));
    RECORD(ams_mel_ir_representation_v1, FIELD(ams_mel_ir_representation_v1,admitted); FIELD(ams_mel_ir_representation_v1,row_pitch_bytes));
    VALUE(AMS_MEL_IR_TIGHT_F32);
    VALUE(AMS_MEL_IR_TIGHT_U8); VALUE(AMS_MEL_IR_TIGHT_U16);
    VALUE(AMS_MEL_IR_ORDER_LITTLE); VALUE(AMS_MEL_IR_ORDER_BIG);
    VALUE(AMS_MEL_IR_ALIGN_FULL); VALUE(AMS_MEL_IR_ALIGN_LSB); VALUE(AMS_MEL_IR_ALIGN_MSB);
    RECORD(ams_mel_ir_frame_snapshot_v1, FIELD(ams_mel_ir_frame_snapshot_v1,system_time_ns); FIELD(ams_mel_ir_frame_snapshot_v1,integration_time_ns); FIELD(ams_mel_ir_frame_snapshot_v1,width); FIELD(ams_mel_ir_frame_snapshot_v1,height); FIELD(ams_mel_ir_frame_snapshot_v1,bits_per_pixel); FIELD(ams_mel_ir_frame_snapshot_v1,number_of_bands); FIELD(ams_mel_ir_frame_snapshot_v1,horizontal_fov_rad); FIELD(ams_mel_ir_frame_snapshot_v1,vertical_fov_rad); FIELD(ams_mel_ir_frame_snapshot_v1,contributing_sensor); FIELD(ams_mel_ir_frame_snapshot_v1,pixel_format); FIELD(ams_mel_ir_frame_snapshot_v1,frame_id); FIELD(ams_mel_ir_frame_snapshot_v1,subframe_id); FIELD(ams_mel_ir_frame_snapshot_v1,subframe_total); FIELD(ams_mel_ir_frame_snapshot_v1,image_type); FIELD(ams_mel_ir_frame_snapshot_v1,image_flip); FIELD(ams_mel_ir_frame_snapshot_v1,image_flags); FIELD(ams_mel_ir_frame_snapshot_v1,dither_row); FIELD(ams_mel_ir_frame_snapshot_v1,dither_column); FIELD(ams_mel_ir_frame_snapshot_v1,row_offset); FIELD(ams_mel_ir_frame_snapshot_v1,column_offset); FIELD(ams_mel_ir_frame_snapshot_v1,sensor_inertial_states); FIELD(ams_mel_ir_frame_snapshot_v1,sensor_nav_states); FIELD(ams_mel_ir_frame_snapshot_v1,band_index); FIELD(ams_mel_ir_frame_snapshot_v1,pixels));
    LAYOUT(ams_mel_ir_frame_snapshot *);
    VALUE(AMS_MEL_IR_C2_METADATA_COMMAND_STATUS); VALUE(AMS_MEL_IR_C2_METADATA_BIT_CONFIGURATION); VALUE(AMS_MEL_IR_C2_METADATA_BIT_STATUS);
    VALUE(AMS_MEL_IR_C2_SELECT_BIT_CONFIGURATION); VALUE(AMS_MEL_IR_C2_SELECT_COMMAND_STATUS); VALUE(AMS_MEL_IR_C2_SELECT_BIT_STATUS);
    VALUE(AMS_MEL_IR_TRACK_SELECT_IRST_TRACK_REPORT);
    VALUE(AMS_MEL_IR_TRACK_SELECT_CANDIDATE_OBJECT_MESSAGE);
    VALUE(AMS_MEL_IR_TRACK_SELECT_REQUEST_SYSTEM_TRACK_DATA);
    VALUE(AMS_MEL_IR_TRACK_SELECT_CANDIDATE_OBJECT_PREPROC_MESSAGE);
    VALUE(AMS_MEL_IR_IMAGE_METADATA_BAD_PIXEL_LIST); VALUE(AMS_MEL_IR_IMAGE_METADATA_LINE_OF_SIGHT_REPORT); VALUE(AMS_MEL_IR_IMAGE_METADATA_LINE_OF_SIGHT_EULER); VALUE(AMS_MEL_IR_IMAGE_METADATA_NAVIGATION_RESPONSE); VALUE(AMS_MEL_IR_BAD_PIXEL_REASON_UNKNOWN);
    VALUE(AMS_MEL_IR_IMAGE_SELECT_BAD_PIXEL_LIST); VALUE(AMS_MEL_IR_IMAGE_SELECT_LINE_OF_SIGHT_REPORT);
    VALUE(AMS_MEL_IR_IMAGE_SELECT_LINE_OF_SIGHT_EULER); VALUE(AMS_MEL_IR_IMAGE_SELECT_NAVIGATION_RESPONSE);
    VALUE(AMS_MEL_IR_HEALTH_SELECT_MFA_STATUS); VALUE(AMS_MEL_IR_HEALTH_SELECT_BIT_STATUS);
    VALUE(AMS_MEL_IR_HEALTH_SELECT_SUBSYSTEM_STATUS); VALUE(AMS_MEL_IR_HEALTH_SELECT_DISCRETE_STATUS);
    VALUE(AMS_MEL_IR_HEALTH_SELECT_SECURITY_AUDIT); VALUE(AMS_MEL_IR_HEALTH_SELECT_MFA_STATUS_DETAILED);
    VALUE(AMS_MEL_IR_COMMAND_NOT_SET); VALUE(AMS_MEL_IR_COMMAND_RECEIVED); VALUE(AMS_MEL_IR_COMMAND_ACCEPTED); VALUE(AMS_MEL_IR_COMMAND_REJECTED); VALUE(AMS_MEL_IR_COMMAND_CANCELLED);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_NOT_SET);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_ATTEMPTS);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_ENDURANCE);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_CLASSIFICATION);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_FOR_FOV_LIMIT);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_GATING);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_MANEUVER_LIMIT);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_OP);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_OCCLUSION);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_CAPABILITY_RANGE);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_CAPABILITY_PERFORMANCE);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_RF);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_ROUTE);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_SAFETY);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_TARGET_ANGLE);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_TIME);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_SYSTEM);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_INFEASIBLE_ROUTE);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_MISSION_EVENT);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_STATE_OR_SETTINGS);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_STATE_OR_SETTINGS_CHANGE);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_SYSTEM_UNAVAILABLE);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_SYSTEM_FAULT);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_SYSTEM_CONFLICT);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_SUBSYSTEM_UNAVAILABLE);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_SUBSYSTEM_FAULT);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_CAPABILITY_FAULT);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_CAPABILITY_PRECEDENCE);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_CAPABILITY_UNAVAILABLE);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_INSUFFICIENT_RESOURCES);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_RANKING);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_WEATHER);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_INELIGIBLE_CONTROL_SOURCE);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_DEPENDENCY_PREDECESSOR);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_DEPENDENCY_ALL_OR_NOTHING);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_DEPENDENCY_EITHER_OR);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_INIT_CRITERIA_NOT_MET);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_UNKNOWN_ID);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_INVALID_INPUT_PARAMETER);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_INPUT_OTHER);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_MDF_ACTIVATION_ERROR);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_MULTIPLE);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_CANCELLED);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_OTHER);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_UNKNOWN);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_ABORTED);
    VALUE(AMS_MEL_IR_CANNOT_COMPLY_ALIGNMENT_MANEUVER);
    RECORD(ams_mel_ir_command_status_v1, FIELD(ams_mel_ir_command_status_v1,command_id); FIELD(ams_mel_ir_command_status_v1,state); FIELD(ams_mel_ir_command_status_v1,reason_id); FIELD(ams_mel_ir_command_status_v1,reason_description)); RECORD(ams_mel_ir_c2_metadata_event_v1, FIELD(ams_mel_ir_c2_metadata_event_v1,kind); FIELD(ams_mel_ir_c2_metadata_event_v1,command_status); FIELD(ams_mel_ir_c2_metadata_event_v1,bit_configuration); FIELD(ams_mel_ir_c2_metadata_event_v1,bit_status); FIELD(ams_mel_ir_c2_metadata_event_v1,channel_comms_test)); RECORD(ams_mel_ir_c2_metadata_counters_v1, FIELD(ams_mel_ir_c2_metadata_counters_v1,events_received); FIELD(ams_mel_ir_c2_metadata_counters_v1,events_dropped_queue_full); FIELD(ams_mel_ir_c2_metadata_counters_v1,malformed_or_unsupported));
    RECORD(ams_mel_ir_bad_pixel_v1, FIELD(ams_mel_ir_bad_pixel_v1,row); FIELD(ams_mel_ir_bad_pixel_v1,column); FIELD(ams_mel_ir_bad_pixel_v1,reason)); RECORD(ams_mel_ir_bad_pixel_span_v1, FIELD(ams_mel_ir_bad_pixel_span_v1,data); FIELD(ams_mel_ir_bad_pixel_span_v1,size)); RECORD(ams_mel_ir_bad_pixel_list_v1, FIELD(ams_mel_ir_bad_pixel_list_v1,reported_size); FIELD(ams_mel_ir_bad_pixel_list_v1,reported_count); FIELD(ams_mel_ir_bad_pixel_list_v1,pixels)); RECORD(ams_mel_ir_az_el_v1, FIELD(ams_mel_ir_az_el_v1,azimuth_rad); FIELD(ams_mel_ir_az_el_v1,elevation_rad)); RECORD(ams_mel_ir_line_of_sight_report_v1, FIELD(ams_mel_ir_line_of_sight_report_v1,system_time_ns); FIELD(ams_mel_ir_line_of_sight_report_v1,pointing_angle); FIELD(ams_mel_ir_line_of_sight_report_v1,pointing_angle_rates); FIELD(ams_mel_ir_line_of_sight_report_v1,at_speed); FIELD(ams_mel_ir_line_of_sight_report_v1,in_tolerance); FIELD(ams_mel_ir_line_of_sight_report_v1,platform_attitude); FIELD(ams_mel_ir_line_of_sight_report_v1,validity_flag_bitfield); FIELD(ams_mel_ir_line_of_sight_report_v1,image_rotation_rad)); RECORD(ams_mel_ir_line_of_sight_euler_v1, FIELD(ams_mel_ir_line_of_sight_euler_v1,system_time_ns); FIELD(ams_mel_ir_line_of_sight_euler_v1,attitude); FIELD(ams_mel_ir_line_of_sight_euler_v1,attitude_rates)); RECORD(ams_mel_ir_navigation_response_v1, FIELD(ams_mel_ir_navigation_response_v1,system_time_ns); FIELD(ams_mel_ir_navigation_response_v1,command_id); FIELD(ams_mel_ir_navigation_response_v1,request_id)); RECORD(ams_mel_ir_image_metadata_event_v1, FIELD(ams_mel_ir_image_metadata_event_v1,kind); FIELD(ams_mel_ir_image_metadata_event_v1,bad_pixel_list); FIELD(ams_mel_ir_image_metadata_event_v1,line_of_sight_report); FIELD(ams_mel_ir_image_metadata_event_v1,line_of_sight_euler); FIELD(ams_mel_ir_image_metadata_event_v1,navigation_response));
    RECORD(ams_mel_ir_channel_comms_test_report_v1, FIELD(ams_mel_ir_channel_comms_test_report_v1,command_id); FIELD(ams_mel_ir_channel_comms_test_report_v1,request_id));
    RECORD(ams_mel_ir_channel_comms_test_request_v1, FIELD(ams_mel_ir_channel_comms_test_request_v1,command_id); FIELD(ams_mel_ir_channel_comms_test_request_v1,channel_id); FIELD(ams_mel_ir_channel_comms_test_request_v1,request_id));
    RECORD(ams_mel_ir_channel_comms_test_result_v1, FIELD(ams_mel_ir_channel_comms_test_result_v1,command_id); FIELD(ams_mel_ir_channel_comms_test_result_v1,request_id); FIELD(ams_mel_ir_channel_comms_test_result_v1,error_code));
    RECORD(ams_mel_ir_band_info_v1, FIELD(ams_mel_ir_band_info_v1,type); FIELD(ams_mel_ir_band_info_v1,min_wavelength_m); FIELD(ams_mel_ir_band_info_v1,max_wavelength_m));
    RECORD(ams_mel_ir_band_info_span_v1, FIELD(ams_mel_ir_band_info_span_v1,data); FIELD(ams_mel_ir_band_info_span_v1,size));
    RECORD(ams_mel_ir_image_band_v1, FIELD(ams_mel_ir_image_band_v1,band_index); FIELD(ams_mel_ir_image_band_v1,bands));
    RECORD(ams_mel_ir_image_band_span_v1, FIELD(ams_mel_ir_image_band_span_v1,data); FIELD(ams_mel_ir_image_band_span_v1,size));
    RECORD(ams_mel_ir_channel_capability_v1, FIELD(ams_mel_ir_channel_capability_v1,channel_id); FIELD(ams_mel_ir_channel_capability_v1,height); FIELD(ams_mel_ir_channel_capability_v1,width); FIELD(ams_mel_ir_channel_capability_v1,bit_depth); FIELD(ams_mel_ir_channel_capability_v1,row_pitch); FIELD(ams_mel_ir_channel_capability_v1,buffer_size); FIELD(ams_mel_ir_channel_capability_v1,image_size); FIELD(ams_mel_ir_channel_capability_v1,number_of_bands); FIELD(ams_mel_ir_channel_capability_v1,pixel_format); FIELD(ams_mel_ir_channel_capability_v1,sensor_types); FIELD(ams_mel_ir_channel_capability_v1,platform_id); FIELD(ams_mel_ir_channel_capability_v1,sensor_location); FIELD(ams_mel_ir_channel_capability_v1,channel_types); FIELD(ams_mel_ir_channel_capability_v1,task_schedule_depth); FIELD(ams_mel_ir_channel_capability_v1,odc_available); FIELD(ams_mel_ir_channel_capability_v1,nuc_available); FIELD(ams_mel_ir_channel_capability_v1,metadata_capabilities); FIELD(ams_mel_ir_channel_capability_v1,image_bands); FIELD(ams_mel_ir_channel_capability_v1,nav_frames));
    RECORD(ams_mel_ir_health_config_v1, FIELD(ams_mel_ir_health_config_v1,channel_id); FIELD(ams_mel_ir_health_config_v1,channel_type); FIELD(ams_mel_ir_health_config_v1,platform_id); FIELD(ams_mel_ir_health_config_v1,sensor_location));
    RECORD(ams_mel_ir_subsystem_dep_info_v1, FIELD(ams_mel_ir_subsystem_dep_info_v1,subsystem_id); FIELD(ams_mel_ir_subsystem_dep_info_v1,criticality); FIELD(ams_mel_ir_subsystem_dep_info_v1,failure)); RECORD(ams_mel_ir_subsystem_dep_info_span_v1, FIELD(ams_mel_ir_subsystem_dep_info_span_v1,data); FIELD(ams_mel_ir_subsystem_dep_info_span_v1,size));
    RECORD(ams_mel_ir_version_v1, FIELD(ams_mel_ir_version_v1,source); FIELD(ams_mel_ir_version_v1,major_revision); FIELD(ams_mel_ir_version_v1,minor_revision); FIELD(ams_mel_ir_version_v1,engineering_revision)); RECORD(ams_mel_ir_subsystem_csci_info_v1, FIELD(ams_mel_ir_subsystem_csci_info_v1,csci); FIELD(ams_mel_ir_subsystem_csci_info_v1,mode); FIELD(ams_mel_ir_subsystem_csci_info_v1,version); FIELD(ams_mel_ir_subsystem_csci_info_v1,criticality); FIELD(ams_mel_ir_subsystem_csci_info_v1,failure); FIELD(ams_mel_ir_subsystem_csci_info_v1,bit_report); FIELD(ams_mel_ir_subsystem_csci_info_v1,connection_established)); RECORD(ams_mel_ir_subsystem_csci_info_span_v1, FIELD(ams_mel_ir_subsystem_csci_info_span_v1,data); FIELD(ams_mel_ir_subsystem_csci_info_span_v1,size));
    RECORD(ams_mel_ir_subsystem_status_v1, FIELD(ams_mel_ir_subsystem_status_v1,subsystem_id); FIELD(ams_mel_ir_subsystem_status_v1,criticality); FIELD(ams_mel_ir_subsystem_status_v1,status_sequence_number); FIELD(ams_mel_ir_subsystem_status_v1,failure); FIELD(ams_mel_ir_subsystem_status_v1,subsystem_count); FIELD(ams_mel_ir_subsystem_status_v1,subsystems); FIELD(ams_mel_ir_subsystem_status_v1,csci_count); FIELD(ams_mel_ir_subsystem_status_v1,csci)); RECORD(ams_mel_ir_health_metadata_event_v1, FIELD(ams_mel_ir_health_metadata_event_v1,kind); FIELD(ams_mel_ir_health_metadata_event_v1,mfa_status); FIELD(ams_mel_ir_health_metadata_event_v1,bit_status); FIELD(ams_mel_ir_health_metadata_event_v1,subsystem_status); FIELD(ams_mel_ir_health_metadata_event_v1,discrete_status); FIELD(ams_mel_ir_health_metadata_event_v1,security_audit); FIELD(ams_mel_ir_health_metadata_event_v1,mfa_status_detailed));
    LAYOUT(ams_mel_ir_c2_metadata *); LAYOUT(ams_mel_ir_c2_metadata_event *);
    LAYOUT(ams_mel_ir_image_metadata *); LAYOUT(ams_mel_ir_image_metadata_event *);
    LAYOUT(ams_mel_ir_channel_comms_request *); LAYOUT(ams_mel_ir_channel_capability *);
    LAYOUT(ams_mel_ir_health *); LAYOUT(ams_mel_ir_health_metadata *); LAYOUT(ams_mel_ir_health_metadata_event *);
    LAYOUT(ams_mel_ir_navigation_request *);
    RECORD(ams_mel_ir_navigation_result_v1, FIELD(ams_mel_ir_navigation_result_v1,response); FIELD(ams_mel_ir_navigation_result_v1,error_code));
    LAYOUT(ams_mel_ir_instrumentation *); LAYOUT(ams_mel_ir_instrumentation_request *);
    LAYOUT(ams_mel_ir_instrumentation_metadata *);
    LAYOUT(ams_mel_ir_instrumentation_metadata_event *);
    VALUE(AMS_MEL_IR_PRIORITY_NORMAL); VALUE(AMS_MEL_IR_PRIORITY_DEBUG);
    VALUE(AMS_MEL_IR_INSTRUMENTATION_METADATA_REPORT);
    VALUE(AMS_MEL_IR_CHANNEL_INSTRUMENTATION);
    RECORD(ams_mel_ir_instrumentation_config_v1,
        FIELD(ams_mel_ir_instrumentation_config_v1,channel_id);
        FIELD(ams_mel_ir_instrumentation_config_v1,channel_type);
        FIELD(ams_mel_ir_instrumentation_config_v1,platform_id);
        FIELD(ams_mel_ir_instrumentation_config_v1,sensor_location));
    RECORD(ams_mel_ir_instrumentation_level_command_v1,
        FIELD(ams_mel_ir_instrumentation_level_command_v1,command_id);
        FIELD(ams_mel_ir_instrumentation_level_command_v1,priority));
    RECORD(ams_mel_ir_instrumentation_report_v1,
        FIELD(ams_mel_ir_instrumentation_report_v1,command_id);
        FIELD(ams_mel_ir_instrumentation_report_v1,size);
        FIELD(ams_mel_ir_instrumentation_report_v1,timestamp_ns);
        FIELD(ams_mel_ir_instrumentation_report_v1,priority));
    RECORD(ams_mel_ir_instrumentation_result_v1,
        FIELD(ams_mel_ir_instrumentation_result_v1,report);
        FIELD(ams_mel_ir_instrumentation_result_v1,error_code));
    RECORD(ams_mel_ir_instrumentation_metadata_event_v1,
        FIELD(ams_mel_ir_instrumentation_metadata_event_v1,kind);
        FIELD(ams_mel_ir_instrumentation_metadata_event_v1,report));

    LAYOUT(ams_mel_ir_track *);
    VALUE(AMS_MEL_IR_CHANNEL_IRST_TRACK);
    RECORD(ams_mel_ir_track_config_v1,
        FIELD(ams_mel_ir_track_config_v1,channel_id);
        FIELD(ams_mel_ir_track_config_v1,channel_type);
        FIELD(ams_mel_ir_track_config_v1,platform_id);
        FIELD(ams_mel_ir_track_config_v1,sensor_location));

    LAYOUT(ams_mel_ir_track_metadata *);
    LAYOUT(ams_mel_ir_track_metadata_event *);
    VALUE(AMS_MEL_IR_TRACK_STATE_IDLE); VALUE(AMS_MEL_IR_TRACK_STATE_DETECTED);
    VALUE(AMS_MEL_IR_TRACK_STATE_COAST); VALUE(AMS_MEL_IR_TRACK_STATE_DROPPED);
    VALUE(AMS_MEL_IR_TRACK_MODE_IDLE); VALUE(AMS_MEL_IR_TRACK_MODE_SCAN);
    VALUE(AMS_MEL_IR_TRACK_MODE_STARE);
    VALUE(AMS_MEL_IR_TRACK_METADATA_IRST_TRACK_REPORT);
    VALUE(AMS_MEL_IR_TRACK_METADATA_REQUEST_SYSTEM_TRACK_DATA);
    VALUE(AMS_MEL_IR_TRACK_METADATA_CANDIDATE_OBJECT_MESSAGE);
    VALUE(AMS_MEL_IR_TRACK_METADATA_CANDIDATE_OBJECT_PREPROC_MESSAGE);
    VALUE(AMS_MEL_IR_MAX_CANDIDATE_OBJECTS);
    VALUE(AMS_MEL_IR_CANDIDATE_BACKGROUND_SIDE);
    VALUE(AMS_MEL_IR_CANDIDATE_BACKGROUND_SAMPLES);
    VALUE(AMS_MEL_IR_HOT_REGION_INVALID); VALUE(AMS_MEL_IR_HOT_REGION_FLARE);
    VALUE(AMS_MEL_IR_HOT_REGION_SOLAR); VALUE(AMS_MEL_IR_HOT_REGION_MASK);
    RECORD(ams_mel_ir_row_col_v1, FIELD(ams_mel_ir_row_col_v1,row); FIELD(ams_mel_ir_row_col_v1,column));
    RECORD(ams_mel_ir_hot_region_v1, FIELD(ams_mel_ir_hot_region_v1,type); FIELD(ams_mel_ir_hot_region_v1,size); FIELD(ams_mel_ir_hot_region_v1,top); FIELD(ams_mel_ir_hot_region_v1,left); FIELD(ams_mel_ir_hot_region_v1,right); FIELD(ams_mel_ir_hot_region_v1,bottom));
    RECORD(ams_mel_ir_hot_region_span_v1, FIELD(ams_mel_ir_hot_region_span_v1,data); FIELD(ams_mel_ir_hot_region_span_v1,size));
    RECORD(ams_mel_ir_candidate_object_header_v1, FIELD(ams_mel_ir_candidate_object_header_v1,number_of_cos); FIELD(ams_mel_ir_candidate_object_header_v1,stack_frame_index); FIELD(ams_mel_ir_candidate_object_header_v1,cfar); FIELD(ams_mel_ir_candidate_object_header_v1,validity_flag_bitfield); FIELD(ams_mel_ir_candidate_object_header_v1,tov_utc_ns));
    RECORD(ams_mel_ir_candidate_object_v1, FIELD(ams_mel_ir_candidate_object_v1,system_time_ns); FIELD(ams_mel_ir_candidate_object_v1,detection_category); FIELD(ams_mel_ir_candidate_object_v1,sensor_index); FIELD(ams_mel_ir_candidate_object_v1,subpixel); FIELD(ams_mel_ir_candidate_object_v1,intensity); FIELD(ams_mel_ir_candidate_object_v1,sensor_relative_unit); FIELD(ams_mel_ir_candidate_object_v1,signal_to_interference_ratio); FIELD(ams_mel_ir_candidate_object_v1,signal_to_noise_ratio));
    RECORD(ams_mel_ir_candidate_object_span_v1, FIELD(ams_mel_ir_candidate_object_span_v1,data); FIELD(ams_mel_ir_candidate_object_span_v1,size));
    RECORD(ams_mel_ir_candidate_object_message_v1, FIELD(ams_mel_ir_candidate_object_message_v1,header); FIELD(ams_mel_ir_candidate_object_message_v1,inertial_state); FIELD(ams_mel_ir_candidate_object_message_v1,hot_regions); FIELD(ams_mel_ir_candidate_object_message_v1,candidate_objects));
    RECORD(ams_mel_ir_track_report_v1,
        FIELD(ams_mel_ir_track_report_v1,system_time_ns);
        FIELD(ams_mel_ir_track_report_v1,activity_id);
        FIELD(ams_mel_ir_track_report_v1,measured_ned);
        FIELD(ams_mel_ir_track_report_v1,measured_intensity);
        FIELD(ams_mel_ir_track_report_v1,measured_snr);
        FIELD(ams_mel_ir_track_report_v1,filtered_ned);
        FIELD(ams_mel_ir_track_report_v1,filtered_intensity);
        FIELD(ams_mel_ir_track_report_v1,filtered_snr);
        FIELD(ams_mel_ir_track_report_v1,range_m);
        FIELD(ams_mel_ir_track_report_v1,range_error_m);
        FIELD(ams_mel_ir_track_report_v1,spatial_extent_rad);
        FIELD(ams_mel_ir_track_report_v1,track_quality);
        FIELD(ams_mel_ir_track_report_v1,clutter);
        FIELD(ams_mel_ir_track_report_v1,age_ns);
        FIELD(ams_mel_ir_track_report_v1,state);
        FIELD(ams_mel_ir_track_report_v1,mode));
    RECORD(ams_mel_ir_request_system_track_data_v1,
        FIELD(ams_mel_ir_request_system_track_data_v1,system_time_ns);
        FIELD(ams_mel_ir_request_system_track_data_v1,command_id);
        FIELD(ams_mel_ir_request_system_track_data_v1,request_id);
        FIELD(ams_mel_ir_request_system_track_data_v1,track_id));
    /* Frozen v1: exactly kind, track_report, request_system_track_data. */
    RECORD(ams_mel_ir_track_metadata_event_v1,
        FIELD(ams_mel_ir_track_metadata_event_v1,kind);
        FIELD(ams_mel_ir_track_metadata_event_v1,track_report);
        FIELD(ams_mel_ir_track_metadata_event_v1,request_system_track_data));
    /* Frozen v2: exactly base and candidate_object_message. */
    RECORD(ams_mel_ir_track_metadata_event_v2,
        FIELD(ams_mel_ir_track_metadata_event_v2,base);
        FIELD(ams_mel_ir_track_metadata_event_v2,candidate_object_message));
    RECORD(ams_mel_ir_candidate_background_v1, FIELD(ams_mel_ir_candidate_background_v1,samples));
    RECORD(ams_mel_ir_candidate_object_preproc_v1, FIELD(ams_mel_ir_candidate_object_preproc_v1,system_time_ns); FIELD(ams_mel_ir_candidate_object_preproc_v1,detection_category); FIELD(ams_mel_ir_candidate_object_preproc_v1,sensor_index); FIELD(ams_mel_ir_candidate_object_preproc_v1,subpixel); FIELD(ams_mel_ir_candidate_object_preproc_v1,intensity); FIELD(ams_mel_ir_candidate_object_preproc_v1,sensor_relative_unit); FIELD(ams_mel_ir_candidate_object_preproc_v1,signal_to_interference_ratio); FIELD(ams_mel_ir_candidate_object_preproc_v1,signal_to_noise_ratio); FIELD(ams_mel_ir_candidate_object_preproc_v1,candidate_object_with_background); FIELD(ams_mel_ir_candidate_object_preproc_v1,clutter); FIELD(ams_mel_ir_candidate_object_preproc_v1,candidate_object_quality); FIELD(ams_mel_ir_candidate_object_preproc_v1,sir_delta); FIELD(ams_mel_ir_candidate_object_preproc_v1,inertial_state); FIELD(ams_mel_ir_candidate_object_preproc_v1,edge); FIELD(ams_mel_ir_candidate_object_preproc_v1,az_sigma); FIELD(ams_mel_ir_candidate_object_preproc_v1,el_sigma); FIELD(ams_mel_ir_candidate_object_preproc_v1,background_normalizer));
    RECORD(ams_mel_ir_candidate_object_preproc_span_v1, FIELD(ams_mel_ir_candidate_object_preproc_span_v1,data); FIELD(ams_mel_ir_candidate_object_preproc_span_v1,size));
    RECORD(ams_mel_ir_candidate_object_preproc_message_v1, FIELD(ams_mel_ir_candidate_object_preproc_message_v1,header); FIELD(ams_mel_ir_candidate_object_preproc_message_v1,inertial_state); FIELD(ams_mel_ir_candidate_object_preproc_message_v1,hot_regions); FIELD(ams_mel_ir_candidate_object_preproc_message_v1,candidate_object_preprocs));
    RECORD(ams_mel_ir_track_metadata_event_v3,
        FIELD(ams_mel_ir_track_metadata_event_v3,base);
        FIELD(ams_mel_ir_track_metadata_event_v3,candidate_object_preproc_message));

    LAYOUT(ams_mel_ir_track_update_request *);
    VALUE(AMS_MEL_IR_TRACK_STATUS_CREATE); VALUE(AMS_MEL_IR_TRACK_STATUS_UPDATE);
    VALUE(AMS_MEL_IR_TRACK_STATUS_PREDICT); VALUE(AMS_MEL_IR_TRACK_STATUS_DELETE);
    RECORD(ams_mel_ir_track_covariance_v1,
        FIELD(ams_mel_ir_track_covariance_v1,xx);
        FIELD(ams_mel_ir_track_covariance_v1,xy);
        FIELD(ams_mel_ir_track_covariance_v1,xz);
        FIELD(ams_mel_ir_track_covariance_v1,x_vx);
        FIELD(ams_mel_ir_track_covariance_v1,x_vy);
        FIELD(ams_mel_ir_track_covariance_v1,x_vz);
        FIELD(ams_mel_ir_track_covariance_v1,yy);
        FIELD(ams_mel_ir_track_covariance_v1,yz);
        FIELD(ams_mel_ir_track_covariance_v1,y_vx);
        FIELD(ams_mel_ir_track_covariance_v1,y_vy);
        FIELD(ams_mel_ir_track_covariance_v1,y_vz);
        FIELD(ams_mel_ir_track_covariance_v1,zz);
        FIELD(ams_mel_ir_track_covariance_v1,z_vx);
        FIELD(ams_mel_ir_track_covariance_v1,z_vy);
        FIELD(ams_mel_ir_track_covariance_v1,z_vz);
        FIELD(ams_mel_ir_track_covariance_v1,vx_vx);
        FIELD(ams_mel_ir_track_covariance_v1,vx_vy);
        FIELD(ams_mel_ir_track_covariance_v1,vx_vz);
        FIELD(ams_mel_ir_track_covariance_v1,vy_vy);
        FIELD(ams_mel_ir_track_covariance_v1,vy_vz);
        FIELD(ams_mel_ir_track_covariance_v1,vz_vz));
    RECORD(ams_mel_ir_track_data_update_v1,
        FIELD(ams_mel_ir_track_data_update_v1,platform_id);
        FIELD(ams_mel_ir_track_data_update_v1,capability_uuid);
        FIELD(ams_mel_ir_track_data_update_v1,activity_uuid);
        FIELD(ams_mel_ir_track_data_update_v1,track_id);
        FIELD(ams_mel_ir_track_data_update_v1,entity_uuid);
        FIELD(ams_mel_ir_track_data_update_v1,track_status);
        FIELD(ams_mel_ir_track_data_update_v1,time_of_validity_seconds);
        FIELD(ams_mel_ir_track_data_update_v1,time_of_last_update_seconds);
        FIELD(ams_mel_ir_track_data_update_v1,track_position_ecef);
        FIELD(ams_mel_ir_track_data_update_v1,track_velocity_ecef);
        FIELD(ams_mel_ir_track_data_update_v1,covariance);
        FIELD(ams_mel_ir_track_data_update_v1,maneuver_probability);
        FIELD(ams_mel_ir_track_data_update_v1,track_quality));
    RECORD(ams_mel_ir_track_update_result_v1,
        FIELD(ams_mel_ir_track_update_result_v1,status);
        FIELD(ams_mel_ir_track_update_result_v1,error_code));

    LAYOUT(ams_mel_ir_track_system_response_request *);
    RECORD(ams_mel_ir_system_track_data_response_v1,
        FIELD(ams_mel_ir_system_track_data_response_v1,system_time_ns);
        FIELD(ams_mel_ir_system_track_data_response_v1,command_id);
        FIELD(ams_mel_ir_system_track_data_response_v1,request_id);
        FIELD(ams_mel_ir_system_track_data_response_v1,track_id);
        FIELD(ams_mel_ir_system_track_data_response_v1,range_m);
        FIELD(ams_mel_ir_system_track_data_response_v1,range_rate_mps);
        FIELD(ams_mel_ir_system_track_data_response_v1,range_error_m);
        FIELD(ams_mel_ir_system_track_data_response_v1,range_rate_error_mps);
        FIELD(ams_mel_ir_system_track_data_response_v1,az_el_valid);
        FIELD(ams_mel_ir_system_track_data_response_v1,range_valid);
        FIELD(ams_mel_ir_system_track_data_response_v1,inertial_az_el);
        FIELD(ams_mel_ir_system_track_data_response_v1,az_el_error));
    RECORD(ams_mel_ir_track_system_response_result_v1,
        FIELD(ams_mel_ir_track_system_response_result_v1,status);
        FIELD(ams_mel_ir_track_system_response_result_v1,error_code));
    RECORD(ams_mel_ir_camera_command_v1,
        FIELD(ams_mel_ir_camera_command_v1,command_id); FIELD(ams_mel_ir_camera_command_v1,system_time_ns);
        FIELD(ams_mel_ir_camera_command_v1,image_type); FIELD(ams_mel_ir_camera_command_v1,width);
        FIELD(ams_mel_ir_camera_command_v1,height); FIELD(ams_mel_ir_camera_command_v1,frame_rate_hz);
        FIELD(ams_mel_ir_camera_command_v1,integration_time_ns); FIELD(ams_mel_ir_camera_command_v1,row_offset);
        FIELD(ams_mel_ir_camera_command_v1,column_offset); FIELD(ams_mel_ir_camera_command_v1,direction);
        FIELD(ams_mel_ir_camera_command_v1,number_of_stages));
    RECORD(ams_mel_ir_camera_command_response_v1,
        FIELD(ams_mel_ir_camera_command_response_v1,command_id); FIELD(ams_mel_ir_camera_command_response_v1,size);
        FIELD(ams_mel_ir_camera_command_response_v1,timestamp_ns); FIELD(ams_mel_ir_camera_command_response_v1,command_success));
    RECORD(ams_mel_ir_camera_command_result_v1,
        FIELD(ams_mel_ir_camera_command_result_v1,response); FIELD(ams_mel_ir_camera_command_result_v1,error_code));
    VALUE(AMS_MEL_IR_SCAN_DIR_NEG_TO_POS_AZ); VALUE(AMS_MEL_IR_SCAN_DIR_POS_TO_NEG_AZ);
    {
        ams_mel_status_t (*c2_submit)(ams_mel_ir_c2 *, const ams_mel_ir_camera_command_v1 *, ams_mel_ir_camera_command_request **, char *, size_t, size_t *) = ams_mel_ir_c2_submit_camera_command;
        ams_mel_status_t (*stream_submit)(ams_mel_ir_stream *, const ams_mel_ir_camera_command_v1 *, ams_mel_ir_camera_command_request **, char *, size_t, size_t *) = ams_mel_ir_stream_submit_camera_command;
        ams_mel_status_t (*wait)(const ams_mel_ir_camera_command_request *, uint32_t, ams_mel_ir_camera_command_result_v1 *, char *, size_t, size_t *) = ams_mel_ir_camera_command_request_wait;
        ams_mel_status_t (*close)(ams_mel_ir_camera_command_request **, char *, size_t, size_t *) = ams_mel_ir_camera_command_request_close;
        ams_mel_status_t (*open)(ams_mel_ir_stream *, size_t, ams_mel_ir_camera_response_metadata **, ams_mel_ir_return_t *, char *, size_t, size_t *) = ams_mel_ir_image_camera_response_open;
        ams_mel_status_t (*receive)(ams_mel_ir_camera_response_metadata *, uint32_t, ams_mel_ir_camera_response_event **, char *, size_t, size_t *) = ams_mel_ir_camera_response_receive;
        ams_mel_status_t (*counters)(const ams_mel_ir_camera_response_metadata *, ams_mel_ir_metadata_counters_v1 *, char *, size_t, size_t *) = ams_mel_ir_camera_response_get_counters;
        ams_mel_status_t (*owner_close)(ams_mel_ir_camera_response_metadata **, char *, size_t, size_t *) = ams_mel_ir_camera_response_close;
        ams_mel_status_t (*view)(const ams_mel_ir_camera_response_event *, const ams_mel_ir_camera_command_response_v1 **, char *, size_t, size_t *) = ams_mel_ir_camera_response_event_view;
        ams_mel_status_t (*event_close)(ams_mel_ir_camera_response_event **, char *, size_t, size_t *) = ams_mel_ir_camera_response_event_close;
        (void)c2_submit; (void)stream_submit; (void)wait; (void)close; (void)open; (void)receive;
        (void)counters; (void)owner_close; (void)view; (void)event_close;
    }
    RECORD(ams_mel_ir_camera_protect_command_v1,
        FIELD(ams_mel_ir_camera_protect_command_v1,command_id); FIELD(ams_mel_ir_camera_protect_command_v1,response_time_ns);
        FIELD(ams_mel_ir_camera_protect_command_v1,protect_flag));
    RECORD(ams_mel_ir_camera_protect_response_v1,
        FIELD(ams_mel_ir_camera_protect_response_v1,command_id); FIELD(ams_mel_ir_camera_protect_response_v1,response_time_ns);
        FIELD(ams_mel_ir_camera_protect_response_v1,command_response));
    RECORD(ams_mel_ir_camera_protect_result_v1,
        FIELD(ams_mel_ir_camera_protect_result_v1,response); FIELD(ams_mel_ir_camera_protect_result_v1,error_code));
    VALUE(AMS_MEL_IR_CAMERA_PROTECT_OK); VALUE(AMS_MEL_IR_CAMERA_PROTECT_UNAVAILABLE);
    VALUE(AMS_MEL_IR_CAMERA_PROTECT_UNSUPPORTED);
    {
        ams_mel_status_t (*submit)(ams_mel_ir_c2 *, const ams_mel_ir_camera_protect_command_v1 *, ams_mel_ir_camera_protect_request **, char *, size_t, size_t *) = ams_mel_ir_c2_submit_camera_protect;
        ams_mel_status_t (*wait)(const ams_mel_ir_camera_protect_request *, uint32_t, ams_mel_ir_camera_protect_result_v1 *, char *, size_t, size_t *) = ams_mel_ir_camera_protect_request_wait;
        ams_mel_status_t (*close)(ams_mel_ir_camera_protect_request **, char *, size_t, size_t *) = ams_mel_ir_camera_protect_request_close;
        ams_mel_status_t (*open)(ams_mel_ir_c2 *, size_t, ams_mel_ir_camera_protect_metadata **, ams_mel_ir_return_t *, char *, size_t, size_t *) = ams_mel_ir_c2_camera_protect_open;
        ams_mel_status_t (*receive)(ams_mel_ir_camera_protect_metadata *, uint32_t, ams_mel_ir_camera_protect_event **, char *, size_t, size_t *) = ams_mel_ir_camera_protect_receive;
        ams_mel_status_t (*counters)(const ams_mel_ir_camera_protect_metadata *, ams_mel_ir_metadata_counters_v1 *, char *, size_t, size_t *) = ams_mel_ir_camera_protect_get_counters;
        ams_mel_status_t (*owner_close)(ams_mel_ir_camera_protect_metadata **, char *, size_t, size_t *) = ams_mel_ir_camera_protect_close;
        ams_mel_status_t (*view)(const ams_mel_ir_camera_protect_event *, const ams_mel_ir_camera_protect_response_v1 **, char *, size_t, size_t *) = ams_mel_ir_camera_protect_event_view;
        ams_mel_status_t (*event_close)(ams_mel_ir_camera_protect_event **, char *, size_t, size_t *) = ams_mel_ir_camera_protect_event_close;
        (void)submit; (void)wait; (void)close; (void)open; (void)receive;
        (void)counters; (void)owner_close; (void)view; (void)event_close;
    }
    {
        typedef ams_mel_ir_stack_header_v1 stack;
        ams_mel_status_t (*open)(const ams_mel_session *, const ams_mel_ir_stacked_config_v1 *, size_t, ams_mel_ir_stacked **, char *, size_t, size_t *) = ams_mel_ir_stacked_open_listener;
        ams_mel_status_t (*receive)(ams_mel_ir_stacked *, uint32_t, ams_mel_ir_stack_header **, char *, size_t, size_t *) = ams_mel_ir_stacked_receive_header;
        ams_mel_status_t (*view)(const ams_mel_ir_stack_header *, stack *) = ams_mel_ir_stack_header_view;
        ams_mel_status_t (*close)(ams_mel_ir_stack_header **) = ams_mel_ir_stack_header_close;
        (void)open; (void)receive; (void)view; (void)close;
        RECORD(stack, FIELD(stack, capability_id); FIELD(stack, activity_id);
               FIELD(stack, stack_id); FIELD(stack, packed_pixels_size); FIELD(stack, width);
               FIELD(stack, height); FIELD(stack, dead_pixel_mask); FIELD(stack, platform_id);
               FIELD(stack, stack_depth); FIELD(stack, txa_fom); FIELD(stack, bit_depth);
               FIELD(stack, pixel_depth));
    }
    return 0;
}
