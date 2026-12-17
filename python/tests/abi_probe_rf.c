/* Compiled RF declarations for python/tests/test_abi_rf.py. */
#include "abi_probe.h"
#include "../../native/tests/rf_local_functions_abi_probe.h"
#include "../../native/tests/rf_transmit_power_abi_probe.h"

_Static_assert(AMS_MEL_RF_PD_REFERENCE_DBQ == 0, "DBQ");
_Static_assert(AMS_MEL_RF_PD_REFERENCE_DB_ABOVE_NOISE == 1, "noise");
_Static_assert(AMS_MEL_RF_PD_REFERENCE_DB_BELOW_SATURATION == 2, "saturation");
_Static_assert(AMS_MEL_RF_PD_TIMETAG_50_PERCENT == 0, "50 percent");
_Static_assert(AMS_MEL_RF_PD_TIMETAG_90_PERCENT == 1, "90 percent");

int main(void)
{
    check_rf_local_function_signatures();
    check_rf_transmit_power_signatures();
    ams_mel_status_t (*submit_v4)(ams_mel_rf_virtual_aperture *,
        const ams_mel_rf_job_request_config_v4 *, ams_mel_rf_job_request **,
        char *, size_t, size_t *) = ams_mel_rf_virtual_aperture_submit_job_v4;
    (void)submit_v4;

    /* Task 033B RF DataMEL. */
    LAYOUT(ams_mel_rf_admin *);
    LAYOUT(ams_mel_rf_c2 *);
    LAYOUT(ams_mel_rf_virtual_aperture_request *);
    LAYOUT(ams_mel_rf_virtual_aperture *);
    RECORD(ams_mel_rf_virtual_aperture_config_v1,
        FIELD(ams_mel_rf_virtual_aperture_config_v1,va_definition_id);
        FIELD(ams_mel_rf_virtual_aperture_config_v1,priority);
        FIELD(ams_mel_rf_virtual_aperture_config_v1,local_function_info);
        FIELD(ams_mel_rf_virtual_aperture_config_v1,va_definition_file_info);
        FIELD(ams_mel_rf_virtual_aperture_config_v1,capability_ids));
    RECORD(ams_mel_rf_virtual_aperture_result_v1,
        FIELD(ams_mel_rf_virtual_aperture_result_v1,error_code));
    RECORD(ams_mel_rf_virtual_aperture_info_v1,
        FIELD(ams_mel_rf_virtual_aperture_info_v1,va_instance_ids);
        FIELD(ams_mel_rf_virtual_aperture_info_v1,element_group_labels);
        FIELD(ams_mel_rf_virtual_aperture_info_v1,is_single_group));
    LAYOUT(ams_mel_rf_virtual_aperture_status_t);
    LAYOUT(ams_mel_rf_va_instance_list *);
    LAYOUT(ams_mel_rf_va_instance_status_report *);
    RECORD(ams_mel_rf_va_local_function_status_v1,
        FIELD(ams_mel_rf_va_local_function_status_v1,local_function_type_id);
        FIELD(ams_mel_rf_va_local_function_status_v1,statuses));
    RECORD(ams_mel_rf_va_local_function_status_span_v1,
        FIELD(ams_mel_rf_va_local_function_status_span_v1,data);
        FIELD(ams_mel_rf_va_local_function_status_span_v1,size));
    RECORD(ams_mel_rf_va_instance_status_report_v1,
        FIELD(ams_mel_rf_va_instance_status_report_v1,va_instance_id);
        FIELD(ams_mel_rf_va_instance_status_report_v1,status);
        FIELD(ams_mel_rf_va_instance_status_report_v1,local_functions));
    LAYOUT(ams_mel_rf_job_request *);
    LAYOUT(ams_mel_rf_job *);
    RECORD(ams_mel_rf_rx_element_group_config_v1,
        FIELD(ams_mel_rf_rx_element_group_config_v1,label);
        FIELD(ams_mel_rf_rx_element_group_config_v1,desired_duty_factor);
        FIELD(ams_mel_rf_rx_element_group_config_v1,expected_center_frequencies);
        FIELD(ams_mel_rf_rx_element_group_config_v1,endpoint_ids);
        FIELD(ams_mel_rf_rx_element_group_config_v1,data_pipe_label));
    RECORD(ams_mel_rf_job_request_config_v1,
        FIELD(ams_mel_rf_job_request_config_v1,request_id);
        FIELD(ams_mel_rf_job_request_config_v1,priority);
        FIELD(ams_mel_rf_job_request_config_v1,precedence_within_priority);
        FIELD(ams_mel_rf_job_request_config_v1,is_interruptable);
        FIELD(ams_mel_rf_job_request_config_v1,instance_selection);
        FIELD(ams_mel_rf_job_request_config_v1,rx_group));
    RECORD(ams_mel_rf_utc_time_v1,
        FIELD(ams_mel_rf_utc_time_v1,seconds);
        FIELD(ams_mel_rf_utc_time_v1,fractional_femtoseconds));
    RECORD(ams_mel_rf_rx_data_pipe_endpoint_config_v1,
        FIELD(ams_mel_rf_rx_data_pipe_endpoint_config_v1,data_pipe_label);
        FIELD(ams_mel_rf_rx_data_pipe_endpoint_config_v1,endpoint_ids));
    RECORD(ams_mel_rf_rx_data_pipe_endpoint_config_span_v1,
        FIELD(ams_mel_rf_rx_data_pipe_endpoint_config_span_v1,data);
        FIELD(ams_mel_rf_rx_data_pipe_endpoint_config_span_v1,size));
    RECORD(ams_mel_rf_rx_element_group_config_v2,
        FIELD(ams_mel_rf_rx_element_group_config_v2,label);
        FIELD(ams_mel_rf_rx_element_group_config_v2,desired_duty_factor);
        FIELD(ams_mel_rf_rx_element_group_config_v2,expected_center_frequencies);
        FIELD(ams_mel_rf_rx_element_group_config_v2,data_pipe_endpoint_configs));
    RECORD(ams_mel_rf_rx_element_group_config_span_v2,
        FIELD(ams_mel_rf_rx_element_group_config_span_v2,data);
        FIELD(ams_mel_rf_rx_element_group_config_span_v2,size));
    RECORD(ams_mel_rf_job_request_config_v2,
        FIELD(ams_mel_rf_job_request_config_v2,request_id);
        FIELD(ams_mel_rf_job_request_config_v2,priority);
        FIELD(ams_mel_rf_job_request_config_v2,precedence_within_priority);
        FIELD(ams_mel_rf_job_request_config_v2,is_interruptable);
        FIELD(ams_mel_rf_job_request_config_v2,instance_selection);
        FIELD(ams_mel_rf_job_request_config_v2,rx_groups);
        FIELD(ams_mel_rf_job_request_config_v2,min_start_time);
        FIELD(ams_mel_rf_job_request_config_v2,max_complete_time);
        FIELD(ams_mel_rf_job_request_config_v2,duration_femtoseconds);
        FIELD(ams_mel_rf_job_request_config_v2,capability_id);
        FIELD(ams_mel_rf_job_request_config_v2,activity_id);
        FIELD(ams_mel_rf_job_request_config_v2,tx_power_mode_ids);
        FIELD(ams_mel_rf_job_request_config_v2,lookahead_femtoseconds));
    LAYOUT(ams_mel_rf_pointing_kind_t);
    VALUE(AMS_MEL_RF_POINTING_ECEF);
    VALUE(AMS_MEL_RF_POINTING_LLA);
    VALUE(AMS_MEL_RF_POINTING_PLATFORM_RELATIVE);
    VALUE(AMS_MEL_RF_POINTING_FACE_RELATIVE);
    VALUE(AMS_MEL_RF_POINTING_BASELINE_RELATIVE);
    RECORD(ams_mel_rf_vector3_v1,
        FIELD(ams_mel_rf_vector3_v1,x);
        FIELD(ams_mel_rf_vector3_v1,y);
        FIELD(ams_mel_rf_vector3_v1,z));
    RECORD(ams_mel_rf_az_el_v1,
        FIELD(ams_mel_rf_az_el_v1,azimuth_rad);
        FIELD(ams_mel_rf_az_el_v1,elevation_rad));
    RECORD(ams_mel_rf_ecef_pointing_v1,
        FIELD(ams_mel_rf_ecef_pointing_v1,location_m);
        FIELD(ams_mel_rf_ecef_pointing_v1,velocity_mps);
        FIELD(ams_mel_rf_ecef_pointing_v1,time_of_validity));
    RECORD(ams_mel_rf_lla_pointing_v1,
        FIELD(ams_mel_rf_lla_pointing_v1,latitude_rad);
        FIELD(ams_mel_rf_lla_pointing_v1,longitude_rad);
        FIELD(ams_mel_rf_lla_pointing_v1,altitude_m);
        FIELD(ams_mel_rf_lla_pointing_v1,velocity_north_mps);
        FIELD(ams_mel_rf_lla_pointing_v1,velocity_east_mps);
        FIELD(ams_mel_rf_lla_pointing_v1,velocity_down_mps);
        FIELD(ams_mel_rf_lla_pointing_v1,time_of_validity));
    RECORD(ams_mel_rf_pointing_v1,
        FIELD(ams_mel_rf_pointing_v1,kind);
        FIELD(ams_mel_rf_pointing_v1,ecef);
        FIELD(ams_mel_rf_pointing_v1,lla);
        FIELD(ams_mel_rf_pointing_v1,platform_relative);
        FIELD(ams_mel_rf_pointing_v1,face_relative);
        FIELD(ams_mel_rf_pointing_v1,baseline_relative_conic_rad));
    RECORD(ams_mel_rf_pointing_span_v1,
        FIELD(ams_mel_rf_pointing_span_v1,data);
        FIELD(ams_mel_rf_pointing_span_v1,size));
    RECORD(ams_mel_rf_rx_element_group_config_v3,
        FIELD(ams_mel_rf_rx_element_group_config_v3,group);
        FIELD(ams_mel_rf_rx_element_group_config_v3,expected_pointing_angles));
    RECORD(ams_mel_rf_rx_element_group_config_span_v3,
        FIELD(ams_mel_rf_rx_element_group_config_span_v3,data);
        FIELD(ams_mel_rf_rx_element_group_config_span_v3,size));
    RECORD(ams_mel_rf_job_request_config_v3,
        FIELD(ams_mel_rf_job_request_config_v3,request_id);
        FIELD(ams_mel_rf_job_request_config_v3,priority);
        FIELD(ams_mel_rf_job_request_config_v3,precedence_within_priority);
        FIELD(ams_mel_rf_job_request_config_v3,is_interruptable);
        FIELD(ams_mel_rf_job_request_config_v3,instance_selection);
        FIELD(ams_mel_rf_job_request_config_v3,rx_groups);
        FIELD(ams_mel_rf_job_request_config_v3,min_start_time);
        FIELD(ams_mel_rf_job_request_config_v3,max_complete_time);
        FIELD(ams_mel_rf_job_request_config_v3,duration_femtoseconds);
        FIELD(ams_mel_rf_job_request_config_v3,capability_id);
        FIELD(ams_mel_rf_job_request_config_v3,activity_id);
        FIELD(ams_mel_rf_job_request_config_v3,tx_power_mode_ids);
        FIELD(ams_mel_rf_job_request_config_v3,lookahead_femtoseconds);
        FIELD(ams_mel_rf_job_request_config_v3,has_estimated_stab_point);
        FIELD(ams_mel_rf_job_request_config_v3,estimated_stab_point));
    RECORD(ams_mel_rf_tx_element_group_config_v1,
        FIELD(ams_mel_rf_tx_element_group_config_v1,label);
        FIELD(ams_mel_rf_tx_element_group_config_v1,tx_power_level);
        FIELD(ams_mel_rf_tx_element_group_config_v1,desired_duty_factor);
        FIELD(ams_mel_rf_tx_element_group_config_v1,expected_center_frequencies));
    RECORD(ams_mel_rf_job_element_group_config_v4,
        FIELD(ams_mel_rf_job_element_group_config_v4,mode);
        FIELD(ams_mel_rf_job_element_group_config_v4,rx);
        FIELD(ams_mel_rf_job_element_group_config_v4,tx));
    RECORD(ams_mel_rf_job_element_group_config_span_v4,
        FIELD(ams_mel_rf_job_element_group_config_span_v4,data);
        FIELD(ams_mel_rf_job_element_group_config_span_v4,size));
    RECORD(ams_mel_rf_job_request_config_v4,
        FIELD(ams_mel_rf_job_request_config_v4,request_id);
        FIELD(ams_mel_rf_job_request_config_v4,priority);
        FIELD(ams_mel_rf_job_request_config_v4,precedence_within_priority);
        FIELD(ams_mel_rf_job_request_config_v4,is_interruptable);
        FIELD(ams_mel_rf_job_request_config_v4,instance_selection);
        FIELD(ams_mel_rf_job_request_config_v4,element_groups);
        FIELD(ams_mel_rf_job_request_config_v4,min_start_time);
        FIELD(ams_mel_rf_job_request_config_v4,max_complete_time);
        FIELD(ams_mel_rf_job_request_config_v4,duration_femtoseconds);
        FIELD(ams_mel_rf_job_request_config_v4,capability_id);
        FIELD(ams_mel_rf_job_request_config_v4,activity_id);
        FIELD(ams_mel_rf_job_request_config_v4,tx_power_mode_ids);
        FIELD(ams_mel_rf_job_request_config_v4,lookahead_femtoseconds);
        FIELD(ams_mel_rf_job_request_config_v4,has_estimated_stab_point);
        FIELD(ams_mel_rf_job_request_config_v4,estimated_stab_point));
    RECORD(ams_mel_rf_job_result_v1,
        FIELD(ams_mel_rf_job_result_v1,error_code));
    RECORD(ams_mel_rf_job_info_v1,
        FIELD(ams_mel_rf_job_info_v1,actual_start_seconds);
        FIELD(ams_mel_rf_job_info_v1,actual_start_femtoseconds);
        FIELD(ams_mel_rf_job_info_v1,total_job_duration_femtoseconds);
        FIELD(ams_mel_rf_job_info_v1,va_instance_id);
        FIELD(ams_mel_rf_job_info_v1,va_definition_id);
        FIELD(ams_mel_rf_job_info_v1,job_details_id);
        FIELD(ams_mel_rf_job_info_v1,job_request_id);
        FIELD(ams_mel_rf_job_info_v1,lookahead_femtoseconds);
        FIELD(ams_mel_rf_job_info_v1,rx_stream_ids));
    LAYOUT(ams_mel_rf_job_status_t);
    LAYOUT(ams_mel_rf_cancel_error_t);
    VALUE(AMS_MEL_RF_JOB_STATUS_NONE);
    VALUE(AMS_MEL_RF_JOB_STATUS_IN_PROGRESS);
    VALUE(AMS_MEL_RF_JOB_STATUS_COMPLETE);
    VALUE(AMS_MEL_RF_JOB_STATUS_FAILED_INVALID_ID);
    VALUE(AMS_MEL_RF_JOB_STATUS_FAILED_INTERRUPTED);
    VALUE(AMS_MEL_RF_JOB_STATUS_FAILED_INVALID_STATE);
    VALUE(AMS_MEL_RF_CANCEL_ERROR_NONE);
    VALUE(AMS_MEL_RF_JOB_INTERVAL_CONTINUE_FROM_PREVIOUS_FS);
    RECORD(ams_mel_rf_receive_event_config_v1,
        FIELD(ams_mel_rf_receive_event_config_v1,event_id);
        FIELD(ams_mel_rf_receive_event_config_v1,element_group_label);
        FIELD(ams_mel_rf_receive_event_config_v1,start_femtoseconds);
        FIELD(ams_mel_rf_receive_event_config_v1,duration_femtoseconds);
        FIELD(ams_mel_rf_receive_event_config_v1,center_frequency_hz);
        FIELD(ams_mel_rf_receive_event_config_v1,sample_frequency_hz);
        FIELD(ams_mel_rf_receive_event_config_v1,agc_processing_iterations);
        FIELD(ams_mel_rf_receive_event_config_v1,ignored_post_agc_iterations);
        FIELD(ams_mel_rf_receive_event_config_v1,max_extension_femtoseconds));
    RECORD(ams_mel_rf_receive_event_config_span_v1,
        FIELD(ams_mel_rf_receive_event_config_span_v1,data);
        FIELD(ams_mel_rf_receive_event_config_span_v1,size));
    RECORD(ams_mel_rf_job_interval_config_v1,
        FIELD(ams_mel_rf_job_interval_config_v1,interval_start_femtoseconds);
        FIELD(ams_mel_rf_job_interval_config_v1,interval_id);
        FIELD(ams_mel_rf_job_interval_config_v1,interval_starting_gap_femtoseconds);
        FIELD(ams_mel_rf_job_interval_config_v1,sequence_duration_femtoseconds);
        FIELD(ams_mel_rf_job_interval_config_v1,sequence_repeat_count);
        FIELD(ams_mel_rf_job_interval_config_v1,calibration_duration_femtoseconds);
        FIELD(ams_mel_rf_job_interval_config_v1,interval_ending_gap_femtoseconds);
        FIELD(ams_mel_rf_job_interval_config_v1,phase_coherence_with_prior);
        FIELD(ams_mel_rf_job_interval_config_v1,iterations_per_signal);
        FIELD(ams_mel_rf_job_interval_config_v1,max_data_rate_bps);
        FIELD(ams_mel_rf_job_interval_config_v1,max_sample_rate_hz);
        FIELD(ams_mel_rf_job_interval_config_v1,job_details_id);
        FIELD(ams_mel_rf_job_interval_config_v1,receive_events));
    RECORD(ams_mel_rf_job_interval_config_span_v1,
        FIELD(ams_mel_rf_job_interval_config_span_v1,data);
        FIELD(ams_mel_rf_job_interval_config_span_v1,size));
    {
        ams_mel_status_t (*add)(ams_mel_rf_job *, ams_mel_rf_job_interval_config_span_v1, char *, size_t, size_t *) = ams_mel_rf_job_add_rx_intervals;
        ams_mel_status_t (*flush)(ams_mel_rf_job *, char *, size_t, size_t *) = ams_mel_rf_job_flush;
        ams_mel_status_t (*remaining)(ams_mel_rf_job *, char *, size_t, size_t *) = ams_mel_rf_job_cancel_remaining_intervals;
        ams_mel_status_t (*extend)(ams_mel_rf_job *, uint32_t, uint32_t, int64_t, char *, size_t, size_t *) = ams_mel_rf_job_extend_event;
        (void)add; (void)flush; (void)remaining; (void)extend;
    }
    RECORD(ams_mel_rf_job_cancel_result_v1,
        FIELD(ams_mel_rf_job_cancel_result_v1,cancelled);
        FIELD(ams_mel_rf_job_cancel_result_v1,error_code));
    LAYOUT(ams_mel_rf_mfa_state_t);
    LAYOUT(ams_mel_rf_data *);
    LAYOUT(ams_mel_rf_mfa_info *);
    LAYOUT(ams_mel_rf_job_data_format_t);
    VALUE(AMS_MEL_RF_JOB_DATA_FORMAT_DIRECT_INT8);
    VALUE(AMS_MEL_RF_JOB_DATA_FORMAT_DIRECT_INT16);
    VALUE(AMS_MEL_RF_JOB_DATA_FORMAT_COMPLEX_INT8);
    VALUE(AMS_MEL_RF_JOB_DATA_FORMAT_COMPLEX_INT16);
    VALUE(AMS_MEL_RF_JOB_DATA_FORMAT_AMS_VITA_SMALL);
    VALUE(AMS_MEL_RF_JOB_DATA_FORMAT_AMS_VITA_MEDIUM);
    VALUE(AMS_MEL_RF_JOB_DATA_FORMAT_AMS_VITA_LARGE);
    VALUE(AMS_MEL_RF_JOB_DATA_FORMAT_AMS_VITA_EXTRA_LARGE);
    VALUE(AMS_MEL_RF_JOB_DATA_FORMAT_PDW_TYPE1);
    VALUE(AMS_MEL_RF_JOB_DATA_FORMAT_PDW_TYPE2);
    VALUE(AMS_MEL_RF_JOB_DATA_FORMAT_PDW_TYPE3);
    VALUE(AMS_MEL_RF_JOB_DATA_FORMAT_LF_TYPE1);
    VALUE(AMS_MEL_RF_JOB_DATA_FORMAT_LF_TYPE2);
    VALUE(AMS_MEL_RF_JOB_DATA_FORMAT_LF_TYPE3);
    RECORD(ams_mel_rf_frequency_range_v1,
        FIELD(ams_mel_rf_frequency_range_v1,min_hz);
        FIELD(ams_mel_rf_frequency_range_v1,max_hz));
    RECORD(ams_mel_rf_frequency_range_span_v1,
        FIELD(ams_mel_rf_frequency_range_span_v1,data);
        FIELD(ams_mel_rf_frequency_range_span_v1,size));
    RECORD(ams_mel_rf_face_info_v1,
        FIELD(ams_mel_rf_face_info_v1,face_id);
        FIELD(ams_mel_rf_face_info_v1,supports_receive);
        FIELD(ams_mel_rf_face_info_v1,supports_transmit);
        FIELD(ams_mel_rf_face_info_v1,requires_endpoint_association);
        FIELD(ams_mel_rf_face_info_v1,agc_processing_time_fs);
        FIELD(ams_mel_rf_face_info_v1,min_job_request_lead_time_fs);
        FIELD(ams_mel_rf_face_info_v1,max_job_request_lead_time_fs);
        FIELD(ams_mel_rf_face_info_v1,min_job_detail_lead_time_fs);
        FIELD(ams_mel_rf_face_info_v1,tx_rx_switching_time_fs);
        FIELD(ams_mel_rf_face_info_v1,rx_tx_switching_time_fs);
        FIELD(ams_mel_rf_face_info_v1,tx_tx_switching_time_fs);
        FIELD(ams_mel_rf_face_info_v1,rx_rx_switching_time_fs);
        FIELD(ams_mel_rf_face_info_v1,rx_frequency_ranges);
        FIELD(ams_mel_rf_face_info_v1,tx_frequency_ranges);
        FIELD(ams_mel_rf_face_info_v1,sample_frequency_ranges));
    RECORD(ams_mel_rf_face_info_span_v1,
        FIELD(ams_mel_rf_face_info_span_v1,data);
        FIELD(ams_mel_rf_face_info_span_v1,size));
    RECORD(ams_mel_rf_euler_v1,
        FIELD(ams_mel_rf_euler_v1,roll_rad);
        FIELD(ams_mel_rf_euler_v1,pitch_rad);
        FIELD(ams_mel_rf_euler_v1,yaw_rad));
    RECORD(ams_mel_rf_component_location_v1,
        FIELD(ams_mel_rf_component_location_v1,offset_x_m);
        FIELD(ams_mel_rf_component_location_v1,offset_y_m);
        FIELD(ams_mel_rf_component_location_v1,offset_z_m);
        FIELD(ams_mel_rf_component_location_v1,key);
        FIELD(ams_mel_rf_component_location_v1,system_name));
    RECORD(ams_mel_rf_physical_data_v1,
        FIELD(ams_mel_rf_physical_data_v1,antenna_height_m);
        FIELD(ams_mel_rf_physical_data_v1,antenna_width_m);
        FIELD(ams_mel_rf_physical_data_v1,lattice_angle_rad);
        FIELD(ams_mel_rf_physical_data_v1,location);
        FIELD(ams_mel_rf_physical_data_v1,orientation);
        FIELD(ams_mel_rf_physical_data_v1,boresight));
    RECORD(ams_mel_rf_tx_power_mode_v1,
        FIELD(ams_mel_rf_tx_power_mode_v1,tx_power_mode_id);
        FIELD(ams_mel_rf_tx_power_mode_v1,is_linear_operation);
        FIELD(ams_mel_rf_tx_power_mode_v1,tx_power_level);
        FIELD(ams_mel_rf_tx_power_mode_v1,tx_frequency_ranges);
        FIELD(ams_mel_rf_tx_power_mode_v1,max_tx_duty_factor);
        FIELD(ams_mel_rf_tx_power_mode_v1,max_tx_pulse_width_ns);
        FIELD(ams_mel_rf_tx_power_mode_v1,max_tx_atten);
        FIELD(ams_mel_rf_tx_power_mode_v1,tx_atten_step_size));
    RECORD(ams_mel_rf_tx_power_mode_span_v1,
        FIELD(ams_mel_rf_tx_power_mode_span_v1,data);
        FIELD(ams_mel_rf_tx_power_mode_span_v1,size));
    RECORD(ams_mel_rf_mfa_info_v1,
        FIELD(ams_mel_rf_mfa_info_v1,reported_num_faces);
        FIELD(ams_mel_rf_mfa_info_v1,contains_open_additions);
        FIELD(ams_mel_rf_mfa_info_v1,scheduler_resolution_fs);
        FIELD(ams_mel_rf_mfa_info_v1,max_user_defined_context_bytes);
        FIELD(ams_mel_rf_mfa_info_v1,supported_data_formats);
        FIELD(ams_mel_rf_mfa_info_v1,faces));
    {
        ams_mel_status_t (*admin_open)(const char *, const char *, ams_mel_rf_admin **, char *, size_t, size_t *) = ams_mel_rf_admin_open;
        ams_mel_status_t (*admin_command)(ams_mel_rf_admin *, ams_mel_rf_mfa_state_t, uint32_t *, char *, size_t, size_t *) = ams_mel_rf_admin_command_state;
        ams_mel_status_t (*admin_close)(ams_mel_rf_admin **, char *, size_t, size_t *) = ams_mel_rf_admin_close;
        (void)admin_open; (void)admin_command; (void)admin_close;
        ams_mel_status_t (*rf_open)(const char *, const char *, ams_mel_rf_data **, char *, size_t, size_t *) = ams_mel_rf_data_open;
        ams_mel_status_t (*admin_version)(const ams_mel_rf_admin *, ams_mel_provider_version_v1 *, char *, size_t, size_t *) = ams_mel_rf_admin_get_provider_version;
        (void)admin_version;
        ams_mel_status_t (*c2_version)(const ams_mel_rf_c2 *, ams_mel_provider_version_v1 *, char *, size_t, size_t *) = ams_mel_rf_c2_get_provider_version;
        (void)c2_version;
        ams_mel_status_t (*rf_version)(const ams_mel_rf_data *, ams_mel_provider_version_v1 *, char *, size_t, size_t *) = ams_mel_rf_data_get_provider_version;
        ams_mel_status_t (*rf_mfa)(const ams_mel_rf_data *, ams_mel_rf_mfa_info **, char *, size_t, size_t *) = ams_mel_rf_data_get_mfa_info;
        ams_mel_status_t (*rf_view)(const ams_mel_rf_mfa_info *, const ams_mel_rf_mfa_info_v1 **, char *, size_t, size_t *) = ams_mel_rf_mfa_info_view;
        ams_mel_status_t (*rf_info_close)(ams_mel_rf_mfa_info **, char *, size_t, size_t *) = ams_mel_rf_mfa_info_close;
        ams_mel_status_t (*rf_close)(ams_mel_rf_data **, char *, size_t, size_t *) = ams_mel_rf_data_close;
        (void)rf_open; (void)rf_version; (void)rf_mfa; (void)rf_view; (void)rf_info_close; (void)rf_close;
    }

    /* Task 033D RF ProductRxEndpoint ComplexINT16 receive. */
    LAYOUT(ams_mel_rf_product_rx_request *);
    LAYOUT(ams_mel_rf_product_rx *);
    LAYOUT(ams_mel_rf_product_rx_event *);
    RECORD(ams_mel_rf_product_rx_config_v1,
        FIELD(ams_mel_rf_product_rx_config_v1,data_format);
        FIELD(ams_mel_rf_product_rx_config_v1,region_size_bytes);
        FIELD(ams_mel_rf_product_rx_config_v1,queue_capacity);
        FIELD(ams_mel_rf_product_rx_config_v1,max_samples_per_event));
    RECORD(ams_mel_rf_complex_i16_v1,
        FIELD(ams_mel_rf_complex_i16_v1,real);
        FIELD(ams_mel_rf_complex_i16_v1,imag));
    RECORD(ams_mel_rf_complex_i16_span_v1,
        FIELD(ams_mel_rf_complex_i16_span_v1,data);
        FIELD(ams_mel_rf_complex_i16_span_v1,size));
    RECORD(ams_mel_rf_product_rx_metadata_v1,
        FIELD(ams_mel_rf_product_rx_metadata_v1,mel_protocol_version_id);
        FIELD(ams_mel_rf_product_rx_metadata_v1,va_definition_id);
        FIELD(ams_mel_rf_product_rx_metadata_v1,va_instance_id);
        FIELD(ams_mel_rf_product_rx_metadata_v1,job_details_id);
        FIELD(ams_mel_rf_product_rx_metadata_v1,job_interval_id);
        FIELD(ams_mel_rf_product_rx_metadata_v1,lf_type_id);
        FIELD(ams_mel_rf_product_rx_metadata_v1,lf_instance_id);
        FIELD(ams_mel_rf_product_rx_metadata_v1,phase_coherence_with_prior);
        FIELD(ams_mel_rf_product_rx_metadata_v1,first_rx_event_start_s);
        FIELD(ams_mel_rf_product_rx_metadata_v1,first_rx_event_start_fs);
        FIELD(ams_mel_rf_product_rx_metadata_v1,rx_stream_ids));
    RECORD(ams_mel_rf_product_rx_event_v1,
        FIELD(ams_mel_rf_product_rx_event_v1,endpoint_id);
        FIELD(ams_mel_rf_product_rx_event_v1,data_format);
        FIELD(ams_mel_rf_product_rx_event_v1,samples);
        FIELD(ams_mel_rf_product_rx_event_v1,metadata));
    RECORD(ams_mel_rf_product_rx_info_v1,
        FIELD(ams_mel_rf_product_rx_info_v1,endpoint_id);
        FIELD(ams_mel_rf_product_rx_info_v1,assigned_data_format));
    RECORD(ams_mel_rf_product_rx_request_result_v1,
        FIELD(ams_mel_rf_product_rx_request_result_v1,error_code));
    RECORD(ams_mel_rf_product_rx_counters_v1,
        FIELD(ams_mel_rf_product_rx_counters_v1,callbacks_received);
        FIELD(ams_mel_rf_product_rx_counters_v1,products_queued);
        FIELD(ams_mel_rf_product_rx_counters_v1,products_dropped_queue_full);
        FIELD(ams_mel_rf_product_rx_counters_v1,malformed_or_unsupported);
        FIELD(ams_mel_rf_product_rx_counters_v1,allocation_failures);
        FIELD(ams_mel_rf_product_rx_counters_v1,callbacks_after_close));
    {
        ams_mel_status_t (*rx_submit)(ams_mel_rf_data *, const ams_mel_rf_product_rx_config_v1 *, ams_mel_rf_product_rx_request **, char *, size_t, size_t *) = ams_mel_rf_data_submit_product_rx;
        ams_mel_status_t (*rx_wait)(const ams_mel_rf_product_rx_request *, uint32_t, ams_mel_rf_product_rx_request_result_v1 *, char *, size_t, size_t *) = ams_mel_rf_product_rx_request_wait;
        ams_mel_status_t (*rx_claim)(ams_mel_rf_product_rx_request *, ams_mel_rf_product_rx **, ams_mel_rf_product_rx_info_v1 *, char *, size_t, size_t *) = ams_mel_rf_product_rx_request_claim;
        ams_mel_status_t (*rx_request_close)(ams_mel_rf_product_rx_request **, char *, size_t, size_t *) = ams_mel_rf_product_rx_request_close;
        ams_mel_status_t (*rx_receive)(ams_mel_rf_product_rx *, uint32_t, ams_mel_rf_product_rx_event **, char *, size_t, size_t *) = ams_mel_rf_product_rx_receive;
        ams_mel_status_t (*rx_counters)(const ams_mel_rf_product_rx *, ams_mel_rf_product_rx_counters_v1 *, char *, size_t, size_t *) = ams_mel_rf_product_rx_get_counters;
        ams_mel_status_t (*rx_close)(ams_mel_rf_product_rx **, char *, size_t, size_t *) = ams_mel_rf_product_rx_close;
        ams_mel_status_t (*rx_view)(const ams_mel_rf_product_rx_event *, const ams_mel_rf_product_rx_event_v1 **, char *, size_t, size_t *) = ams_mel_rf_product_rx_event_view;
        ams_mel_status_t (*rx_event_close)(ams_mel_rf_product_rx_event **, char *, size_t, size_t *) = ams_mel_rf_product_rx_event_close;
        (void)rx_submit; (void)rx_wait; (void)rx_claim; (void)rx_request_close; (void)rx_receive;
        (void)rx_counters; (void)rx_close; (void)rx_view; (void)rx_event_close;
    }

    {
        ams_mel_status_t (*get)(const ams_mel_rf_data *, uint32_t, ams_mel_rf_physical_data **, char *, size_t, size_t *) = ams_mel_rf_data_get_physical_data;
        ams_mel_status_t (*view)(const ams_mel_rf_physical_data *, const ams_mel_rf_physical_data_v1 **, char *, size_t, size_t *) = ams_mel_rf_physical_data_view;
        ams_mel_status_t (*close_snapshot)(ams_mel_rf_physical_data **, char *, size_t, size_t *) = ams_mel_rf_physical_data_close;
        (void)get; (void)view; (void)close_snapshot;
    }
    RECORD(ams_mel_rf_job_interval_config_v2,
        FIELD(ams_mel_rf_job_interval_config_v2,interval);
        FIELD(ams_mel_rf_job_interval_config_v2,status_enable));
    RECORD(ams_mel_rf_job_interval_config_span_v2,
        FIELD(ams_mel_rf_job_interval_config_span_v2,data);
        FIELD(ams_mel_rf_job_interval_config_span_v2,size));
    RECORD(ams_mel_rf_receive_event_config_v2,
        FIELD(ams_mel_rf_receive_event_config_v2,event);
        FIELD(ams_mel_rf_receive_event_config_v2,stab_point_index);
        FIELD(ams_mel_rf_receive_event_config_v2,applicable_rx_element_groups));
    RECORD(ams_mel_rf_receive_event_config_span_v2,
        FIELD(ams_mel_rf_receive_event_config_span_v2,data);
        FIELD(ams_mel_rf_receive_event_config_span_v2,size));
    RECORD(ams_mel_rf_job_interval_config_v3,
        FIELD(ams_mel_rf_job_interval_config_v3,interval_start_femtoseconds);
        FIELD(ams_mel_rf_job_interval_config_v3,interval_id);
        FIELD(ams_mel_rf_job_interval_config_v3,interval_starting_gap_femtoseconds);
        FIELD(ams_mel_rf_job_interval_config_v3,sequence_duration_femtoseconds);
        FIELD(ams_mel_rf_job_interval_config_v3,sequence_repeat_count);
        FIELD(ams_mel_rf_job_interval_config_v3,calibration_duration_femtoseconds);
        FIELD(ams_mel_rf_job_interval_config_v3,interval_ending_gap_femtoseconds);
        FIELD(ams_mel_rf_job_interval_config_v3,phase_coherence_with_prior);
        FIELD(ams_mel_rf_job_interval_config_v3,iterations_per_signal);
        FIELD(ams_mel_rf_job_interval_config_v3,max_data_rate_bps);
        FIELD(ams_mel_rf_job_interval_config_v3,max_sample_rate_hz);
        FIELD(ams_mel_rf_job_interval_config_v3,job_details_id);
        FIELD(ams_mel_rf_job_interval_config_v3,status_enable);
        FIELD(ams_mel_rf_job_interval_config_v3,stab_points);
        FIELD(ams_mel_rf_job_interval_config_v3,receive_events));
    RECORD(ams_mel_rf_job_interval_config_span_v3,
        FIELD(ams_mel_rf_job_interval_config_span_v3,data);
        FIELD(ams_mel_rf_job_interval_config_span_v3,size));
    { ams_mel_status_t (*add_v3)(ams_mel_rf_job *, ams_mel_rf_job_interval_config_span_v3, char *, size_t, size_t *) = ams_mel_rf_job_add_rx_intervals_v3; (void)add_v3; }

    RECORD(ams_mel_rf_stokes_vector_v1,
        FIELD(ams_mel_rf_stokes_vector_v1,s0);
        FIELD(ams_mel_rf_stokes_vector_v1,s1);
        FIELD(ams_mel_rf_stokes_vector_v1,s2);
        FIELD(ams_mel_rf_stokes_vector_v1,s3));
    RECORD(ams_mel_rf_stokes_vector_span_v1,
        FIELD(ams_mel_rf_stokes_vector_span_v1,data);
        FIELD(ams_mel_rf_stokes_vector_span_v1,size));
    RECORD(ams_mel_rf_receive_event_config_v3,
        FIELD(ams_mel_rf_receive_event_config_v3,event);
        FIELD(ams_mel_rf_receive_event_config_v3,polarization);
        FIELD(ams_mel_rf_receive_event_config_v3,polarization_beam_steer_correction);
        FIELD(ams_mel_rf_receive_event_config_v3,phase_offset_rad);
        FIELD(ams_mel_rf_receive_event_config_v3,execution_type);
        FIELD(ams_mel_rf_receive_event_config_v3,termination_type);
        FIELD(ams_mel_rf_receive_event_config_v3,allow_delay_start);
        FIELD(ams_mel_rf_receive_event_config_v3,iteration_hold_count);
        FIELD(ams_mel_rf_receive_event_config_v3,iteration_termination_count);
        FIELD(ams_mel_rf_receive_event_config_v3,channelization_enabled));
    RECORD(ams_mel_rf_receive_event_config_span_v3,
        FIELD(ams_mel_rf_receive_event_config_span_v3,data);
        FIELD(ams_mel_rf_receive_event_config_span_v3,size));
    RECORD(ams_mel_rf_job_interval_config_v4,
        FIELD(ams_mel_rf_job_interval_config_v4,interval_start_femtoseconds);
        FIELD(ams_mel_rf_job_interval_config_v4,interval_id);
        FIELD(ams_mel_rf_job_interval_config_v4,interval_starting_gap_femtoseconds);
        FIELD(ams_mel_rf_job_interval_config_v4,sequence_duration_femtoseconds);
        FIELD(ams_mel_rf_job_interval_config_v4,sequence_repeat_count);
        FIELD(ams_mel_rf_job_interval_config_v4,calibration_duration_femtoseconds);
        FIELD(ams_mel_rf_job_interval_config_v4,interval_ending_gap_femtoseconds);
        FIELD(ams_mel_rf_job_interval_config_v4,phase_coherence_with_prior);
        FIELD(ams_mel_rf_job_interval_config_v4,iterations_per_signal);
        FIELD(ams_mel_rf_job_interval_config_v4,max_data_rate_bps);
        FIELD(ams_mel_rf_job_interval_config_v4,max_sample_rate_hz);
        FIELD(ams_mel_rf_job_interval_config_v4,job_details_id);
        FIELD(ams_mel_rf_job_interval_config_v4,status_enable);
        FIELD(ams_mel_rf_job_interval_config_v4,stab_points);
        FIELD(ams_mel_rf_job_interval_config_v4,receive_events);
        FIELD(ams_mel_rf_job_interval_config_v4,tx_power_mode_id);
        FIELD(ams_mel_rf_job_interval_config_v4,activity_id);
        FIELD(ams_mel_rf_job_interval_config_v4,execution_type));
    RECORD(ams_mel_rf_job_interval_config_span_v4,
        FIELD(ams_mel_rf_job_interval_config_span_v4,data);
        FIELD(ams_mel_rf_job_interval_config_span_v4,size));
    { ams_mel_status_t (*add_v4)(ams_mel_rf_job *, ams_mel_rf_job_interval_config_span_v4, char *, size_t, size_t *) = ams_mel_rf_job_add_rx_intervals_v4; (void)add_v4; }
    RECORD(ams_mel_rf_pulse_m_of_n_v1,
        FIELD(ams_mel_rf_pulse_m_of_n_v1,m);
        FIELD(ams_mel_rf_pulse_m_of_n_v1,n));
    RECORD(ams_mel_rf_pulse_threshold_v1,
        FIELD(ams_mel_rf_pulse_threshold_v1,leading_edge_db);
        FIELD(ams_mel_rf_pulse_threshold_v1,trailing_edge_db));
    RECORD(ams_mel_rf_pulse_threshold_span_v1,
        FIELD(ams_mel_rf_pulse_threshold_span_v1,data);
        FIELD(ams_mel_rf_pulse_threshold_span_v1,size));
    RECORD(ams_mel_rf_pulse_detection_settings_v1,
        FIELD(ams_mel_rf_pulse_detection_settings_v1,reference);
        FIELD(ams_mel_rf_pulse_detection_settings_v1,leading_edge_m_of_n);
        FIELD(ams_mel_rf_pulse_detection_settings_v1,trailing_edge_m_of_n);
        FIELD(ams_mel_rf_pulse_detection_settings_v1,min_pulse_width_femtoseconds);
        FIELD(ams_mel_rf_pulse_detection_settings_v1,timetag_amplitude_threshold);
        FIELD(ams_mel_rf_pulse_detection_settings_v1,thresholds));
    RECORD(ams_mel_rf_receive_event_config_v4,
        FIELD(ams_mel_rf_receive_event_config_v4,event);
        FIELD(ams_mel_rf_receive_event_config_v4,has_pulse_detection_settings);
        FIELD(ams_mel_rf_receive_event_config_v4,pulse_detection_settings));
    RECORD(ams_mel_rf_receive_event_config_span_v4,
        FIELD(ams_mel_rf_receive_event_config_span_v4,data);
        FIELD(ams_mel_rf_receive_event_config_span_v4,size));
    RECORD(ams_mel_rf_job_interval_config_v5,
        FIELD(ams_mel_rf_job_interval_config_v5,interval_start_femtoseconds);
        FIELD(ams_mel_rf_job_interval_config_v5,interval_id);
        FIELD(ams_mel_rf_job_interval_config_v5,interval_starting_gap_femtoseconds);
        FIELD(ams_mel_rf_job_interval_config_v5,sequence_duration_femtoseconds);
        FIELD(ams_mel_rf_job_interval_config_v5,sequence_repeat_count);
        FIELD(ams_mel_rf_job_interval_config_v5,calibration_duration_femtoseconds);
        FIELD(ams_mel_rf_job_interval_config_v5,interval_ending_gap_femtoseconds);
        FIELD(ams_mel_rf_job_interval_config_v5,phase_coherence_with_prior);
        FIELD(ams_mel_rf_job_interval_config_v5,iterations_per_signal);
        FIELD(ams_mel_rf_job_interval_config_v5,max_data_rate_bps);
        FIELD(ams_mel_rf_job_interval_config_v5,max_sample_rate_hz);
        FIELD(ams_mel_rf_job_interval_config_v5,job_details_id);
        FIELD(ams_mel_rf_job_interval_config_v5,status_enable);
        FIELD(ams_mel_rf_job_interval_config_v5,stab_points);
        FIELD(ams_mel_rf_job_interval_config_v5,receive_events);
        FIELD(ams_mel_rf_job_interval_config_v5,tx_power_mode_id);
        FIELD(ams_mel_rf_job_interval_config_v5,activity_id);
        FIELD(ams_mel_rf_job_interval_config_v5,execution_type));
    RECORD(ams_mel_rf_job_interval_config_span_v5,
        FIELD(ams_mel_rf_job_interval_config_span_v5,data);
        FIELD(ams_mel_rf_job_interval_config_span_v5,size));
    { ams_mel_status_t (*add_v5)(ams_mel_rf_job *, ams_mel_rf_job_interval_config_span_v5, char *, size_t, size_t *) = ams_mel_rf_job_add_rx_intervals_v5; (void)add_v5; }

    RECORD(ams_mel_rf_job_event_log_entry_v1,
        FIELD(ams_mel_rf_job_event_log_entry_v1,event_id);
        FIELD(ams_mel_rf_job_event_log_entry_v1,trigger);
        FIELD(ams_mel_rf_job_event_log_entry_v1,time_seconds);
        FIELD(ams_mel_rf_job_event_log_entry_v1,time_fractional_femtoseconds));
    RECORD(ams_mel_rf_job_event_log_span_v1,
        FIELD(ams_mel_rf_job_event_log_span_v1,data);
        FIELD(ams_mel_rf_job_event_log_span_v1,size));
    RECORD(ams_mel_rf_job_interval_status_v1,
        FIELD(ams_mel_rf_job_interval_status_v1,interval_id);
        FIELD(ams_mel_rf_job_interval_status_v1,completion_status);
        FIELD(ams_mel_rf_job_interval_status_v1,event_log);
        FIELD(ams_mel_rf_job_interval_status_v1,activity_id));
    RECORD(ams_mel_rf_job_interval_status_options_v1,
        FIELD(ams_mel_rf_job_interval_status_options_v1,queue_capacity);
        FIELD(ams_mel_rf_job_interval_status_options_v1,max_event_log_entries);
        FIELD(ams_mel_rf_job_interval_status_options_v1,max_activity_id_bytes));
    RECORD(ams_mel_rf_job_interval_status_counters_v1,
        FIELD(ams_mel_rf_job_interval_status_counters_v1,callback_entries);
        FIELD(ams_mel_rf_job_interval_status_counters_v1,events_queued);
        FIELD(ams_mel_rf_job_interval_status_counters_v1,events_delivered);
        FIELD(ams_mel_rf_job_interval_status_counters_v1,queue_full_drops);
        FIELD(ams_mel_rf_job_interval_status_counters_v1,malformed_drops);
        FIELD(ams_mel_rf_job_interval_status_counters_v1,oversize_drops);
        FIELD(ams_mel_rf_job_interval_status_counters_v1,allocation_failures);
        FIELD(ams_mel_rf_job_interval_status_counters_v1,callbacks_after_close));
    VALUE(AMS_MEL_RF_INTERVAL_STATUS_NEVER);
    VALUE(AMS_MEL_RF_INTERVAL_STATUS_ALWAYS);
    VALUE(AMS_MEL_RF_INTERVAL_STATUS_ON_EXCEPTION);
    VALUE(AMS_MEL_RF_INTERVAL_COMPLETION_NONE);
    VALUE(AMS_MEL_RF_INTERVAL_COMPLETION_READY_FOR_NEXT_JOB_INTERVAL);
    VALUE(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INTERRUPTED);
    VALUE(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_TX_EVENT_SPATIAL_DATA);
    VALUE(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_TX_EVENT_SIGNAL_DATA);
    VALUE(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_TX_EVENT_TEMPORAL_DATA);
    VALUE(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_TX_EVENT_IDENTIFIER_DATA);
    VALUE(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_RX_EVENT_SPATIAL_DATA);
    VALUE(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_RX_EVENT_SIGNAL_DATA);
    VALUE(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_RX_EVENT_TEMPORAL_DATA);
    VALUE(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_RX_EVENT_IDENTIFIER_DATA);
    VALUE(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_SEQUENCE_TEMPORAL_DATA);
    VALUE(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_INTERVAL_SPATIAL_DATA);
    VALUE(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_INTERVAL_EVENT_SIGNAL_DATA);
    VALUE(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_INTERVAL_EVENT_TEMPORAL_DATA);
    VALUE(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_INTERVAL_EVENT_IDENTIFIER_DATA);
    VALUE(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_TEMPORAL_DATA);
    VALUE(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_IDENTIFIER_DATA);
    VALUE(AMS_MEL_RF_INTERVAL_COMPLETION_COMPLETED);
    VALUE(AMS_MEL_RF_INTERVAL_COMPLETION_CANCELLED);
    VALUE(AMS_MEL_RF_INTERVAL_COMPLETION_LATE_CONTROLS);
    VALUE(AMS_MEL_RF_INTERVAL_COMPLETION_INVALID_CONTROLS);
    VALUE(AMS_MEL_RF_INTERVAL_COMPLETION_ANTENNA_FOV_ERROR);
    VALUE(AMS_MEL_RF_INTERVAL_COMPLETION_TRANSMIT_RF_INHIBITED);
    VALUE(AMS_MEL_RF_INTERVAL_COMPLETION_STARTED);
    VALUE(AMS_MEL_RF_LOG_TRIGGER_NONE);
    VALUE(AMS_MEL_RF_LOG_TRIGGER_EVENT_EXTENDED);
    VALUE(AMS_MEL_RF_LOG_TRIGGER_EVENT_TRIGGERED);
    VALUE(AMS_MEL_RF_LOG_TRIGGER_EVENT_RESUMED);
    VALUE(AMS_MEL_RF_LOG_TRIGGER_EVENT_CANCELLED);
    VALUE(AMS_MEL_RF_LOG_TRIGGER_EVENT_INHIBITED);
    VALUE(AMS_MEL_RF_LOG_TRIGGER_EVENT_DELAYED_START);
    VALUE(AMS_MEL_RF_LOG_TRIGGER_EVENT_TYPE_NOT_SUPPORTED);
    {
        ams_mel_status_t (*probe_ams_mel_rf_job_interval_status_open)(
    ams_mel_rf_job *job, const ams_mel_rf_job_interval_status_options_v1 *options,
    ams_mel_rf_job_interval_status **out_stream, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) = ams_mel_rf_job_interval_status_open;
        (void)probe_ams_mel_rf_job_interval_status_open;
        ams_mel_status_t (*probe_ams_mel_rf_job_interval_status_receive)(
    ams_mel_rf_job_interval_status *stream, uint32_t timeout_ms,
    ams_mel_rf_job_interval_status_event **out_event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) = ams_mel_rf_job_interval_status_receive;
        (void)probe_ams_mel_rf_job_interval_status_receive;
        ams_mel_status_t (*probe_ams_mel_rf_job_interval_status_get_counters)(
    const ams_mel_rf_job_interval_status *stream,
    ams_mel_rf_job_interval_status_counters_v1 *out_counters, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) = ams_mel_rf_job_interval_status_get_counters;
        (void)probe_ams_mel_rf_job_interval_status_get_counters;
        ams_mel_status_t (*probe_ams_mel_rf_job_interval_status_close)(
    ams_mel_rf_job_interval_status **stream, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) = ams_mel_rf_job_interval_status_close;
        (void)probe_ams_mel_rf_job_interval_status_close;
        ams_mel_status_t (*probe_ams_mel_rf_job_interval_status_event_view)(
    const ams_mel_rf_job_interval_status_event *event,
    const ams_mel_rf_job_interval_status_v1 **out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) = ams_mel_rf_job_interval_status_event_view;
        (void)probe_ams_mel_rf_job_interval_status_event_view;
        ams_mel_status_t (*probe_ams_mel_rf_job_interval_status_event_close)(
    ams_mel_rf_job_interval_status_event **event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) = ams_mel_rf_job_interval_status_event_close;
        (void)probe_ams_mel_rf_job_interval_status_event_close;
        ams_mel_status_t (*probe_ams_mel_rf_job_add_rx_intervals_v2)(
    ams_mel_rf_job *job, ams_mel_rf_job_interval_config_span_v2 intervals,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) = ams_mel_rf_job_add_rx_intervals_v2;
        (void)probe_ams_mel_rf_job_add_rx_intervals_v2;
    }
    {
        ams_mel_status_t (*id)(const ams_mel_rf_virtual_aperture *, uint32_t *, char *, size_t, size_t *) = ams_mel_rf_virtual_aperture_get_id;
        ams_mel_status_t (*status)(const ams_mel_rf_virtual_aperture *, ams_mel_rf_virtual_aperture_status_t *, char *, size_t, size_t *) = ams_mel_rf_virtual_aperture_get_status;
        ams_mel_status_t (*instance)(const ams_mel_rf_virtual_aperture *, uint32_t, ams_mel_rf_virtual_aperture_status_t *, char *, size_t, size_t *) = ams_mel_rf_virtual_aperture_get_instance_status;
        ams_mel_status_t (*all)(const ams_mel_rf_virtual_aperture *, ams_mel_rf_va_instance_list **, char *, size_t, size_t *) = ams_mel_rf_virtual_aperture_get_all_instances;
        ams_mel_status_t (*face)(const ams_mel_rf_virtual_aperture *, uint32_t, ams_mel_rf_va_instance_list **, char *, size_t, size_t *) = ams_mel_rf_virtual_aperture_get_instances;
        ams_mel_status_t (*list_view)(const ams_mel_rf_va_instance_list *, ams_mel_u32_span_v1 *, char *, size_t, size_t *) = ams_mel_rf_va_instance_list_view;
        ams_mel_status_t (*list_close)(ams_mel_rf_va_instance_list **, char *, size_t, size_t *) = ams_mel_rf_va_instance_list_close;
        ams_mel_status_t (*report)(const ams_mel_rf_virtual_aperture *, uint32_t, ams_mel_rf_va_instance_status_report **, char *, size_t, size_t *) = ams_mel_rf_virtual_aperture_get_instance_status_report;
        ams_mel_status_t (*report_view)(const ams_mel_rf_va_instance_status_report *, const ams_mel_rf_va_instance_status_report_v1 **, char *, size_t, size_t *) = ams_mel_rf_va_instance_status_report_view;
        ams_mel_status_t (*report_close)(ams_mel_rf_va_instance_status_report **, char *, size_t, size_t *) = ams_mel_rf_va_instance_status_report_close;
        (void)id; (void)status; (void)instance; (void)all; (void)face;
        (void)list_view; (void)list_close; (void)report; (void)report_view; (void)report_close;
    }
    LAYOUT(ams_mel_rf_va_status_subscription *);
    RECORD(ams_mel_rf_va_status_subscription_statistics_v1,
        FIELD(ams_mel_rf_va_status_subscription_statistics_v1,callback_entries);
        FIELD(ams_mel_rf_va_status_subscription_statistics_v1,callbacks_coalesced);
        FIELD(ams_mel_rf_va_status_subscription_statistics_v1,notifications_delivered);
        FIELD(ams_mel_rf_va_status_subscription_statistics_v1,callbacks_after_stop);
        FIELD(ams_mel_rf_va_status_subscription_statistics_v1,pending);
        FIELD(ams_mel_rf_va_status_subscription_statistics_v1,stopped));
    {
        ams_mel_status_t (*open)(ams_mel_rf_virtual_aperture *, ams_mel_rf_va_status_subscription **, char *, size_t, size_t *) = ams_mel_rf_va_status_subscription_open;
        ams_mel_status_t (*wait)(ams_mel_rf_va_status_subscription *, uint32_t, char *, size_t, size_t *) = ams_mel_rf_va_status_subscription_wait;
        ams_mel_status_t (*statistics)(const ams_mel_rf_va_status_subscription *, ams_mel_rf_va_status_subscription_statistics_v1 *, char *, size_t, size_t *) = ams_mel_rf_va_status_subscription_get_statistics;
        ams_mel_status_t (*unsubscribe)(ams_mel_rf_virtual_aperture *, ams_mel_rf_va_status_subscription *, char *, size_t, size_t *) = ams_mel_rf_va_status_subscription_unsubscribe;
        ams_mel_status_t (*close)(ams_mel_rf_va_status_subscription **, char *, size_t, size_t *) = ams_mel_rf_va_status_subscription_close;
        (void)open; (void)wait; (void)statistics; (void)unsubscribe; (void)close;
    }
    LAYOUT(ams_mel_rf_element_group_snapshot *);
    LAYOUT(ams_mel_rf_element_group_mode_t);
    VALUE(AMS_MEL_RF_ELEMENT_GROUP_MODE_RX); VALUE(AMS_MEL_RF_ELEMENT_GROUP_MODE_TX);
    RECORD(ams_mel_rf_element_group_snapshot_options_v1,
        FIELD(ams_mel_rf_element_group_snapshot_options_v1,include_data_pipes));
    RECORD(ams_mel_rf_data_pipe_info_v1,
        FIELD(ams_mel_rf_data_pipe_info_v1,lookup_label);
        FIELD(ams_mel_rf_data_pipe_info_v1,label);
        FIELD(ams_mel_rf_data_pipe_info_v1,associated_endpoint_ids));
    RECORD(ams_mel_rf_data_pipe_info_span_v1,
        FIELD(ams_mel_rf_data_pipe_info_span_v1,data);
        FIELD(ams_mel_rf_data_pipe_info_span_v1,size));
    RECORD(ams_mel_rf_element_group_descriptor_v1,
        FIELD(ams_mel_rf_element_group_descriptor_v1,lookup_label);
        FIELD(ams_mel_rf_element_group_descriptor_v1,label);
        FIELD(ams_mel_rf_element_group_descriptor_v1,mode);
        FIELD(ams_mel_rf_element_group_descriptor_v1,max_rf_bandwidth_hz);
        FIELD(ams_mel_rf_element_group_descriptor_v1,max_sample_rate_samples_per_second);
        FIELD(ams_mel_rf_element_group_descriptor_v1,max_data_rate_bits_per_second);
        FIELD(ams_mel_rf_element_group_descriptor_v1,max_duty_factor);
        FIELD(ams_mel_rf_element_group_descriptor_v1,data_pipes));
    RECORD(ams_mel_rf_element_group_descriptor_span_v1,
        FIELD(ams_mel_rf_element_group_descriptor_span_v1,data);
        FIELD(ams_mel_rf_element_group_descriptor_span_v1,size));
    RECORD(ams_mel_rf_element_group_snapshot_v1,
        FIELD(ams_mel_rf_element_group_snapshot_v1,data_pipes_included);
        FIELD(ams_mel_rf_element_group_snapshot_v1,descriptors));
    {
        ams_mel_status_t (*create)(const ams_mel_rf_virtual_aperture *, const ams_mel_rf_element_group_snapshot_options_v1 *, ams_mel_rf_element_group_snapshot **, char *, size_t, size_t *) = ams_mel_rf_virtual_aperture_get_element_groups;
        ams_mel_status_t (*view)(const ams_mel_rf_element_group_snapshot *, const ams_mel_rf_element_group_snapshot_v1 **, char *, size_t, size_t *) = ams_mel_rf_element_group_snapshot_view;
        ams_mel_status_t (*close)(ams_mel_rf_element_group_snapshot **, char *, size_t, size_t *) = ams_mel_rf_element_group_snapshot_close;
        (void)create; (void)view; (void)close;
    }
    LAYOUT(ams_mel_rf_va_local_function_list *);
    LAYOUT(ams_mel_rf_va_local_function_status *);
    LAYOUT(ams_mel_rf_va_local_function_info_v1);
    FIELD(ams_mel_rf_va_local_function_info_v1,local_function_type_id);
    FIELD(ams_mel_rf_va_local_function_info_v1,instance_count);
    LAYOUT(ams_mel_rf_va_local_function_info_span_v1);
    FIELD(ams_mel_rf_va_local_function_info_span_v1,data);
    FIELD(ams_mel_rf_va_local_function_info_span_v1,size);
    LAYOUT(ams_mel_rf_va_data_pipe_connections_snapshot *);
    RECORD(ams_mel_rf_va_data_pipe_group_v1,
        FIELD(ams_mel_rf_va_data_pipe_group_v1,element_group_lookup_label);
        FIELD(ams_mel_rf_va_data_pipe_group_v1,data_pipes));
    RECORD(ams_mel_rf_va_data_pipe_group_span_v1,
        FIELD(ams_mel_rf_va_data_pipe_group_span_v1,data);
        FIELD(ams_mel_rf_va_data_pipe_group_span_v1,size));
    RECORD(ams_mel_rf_va_data_pipe_connections_snapshot_v1,
        FIELD(ams_mel_rf_va_data_pipe_connections_snapshot_v1,groups));
    {
        ams_mel_status_t (*create)(const ams_mel_rf_virtual_aperture *, ams_mel_rf_va_data_pipe_connections_snapshot **, char *, size_t, size_t *) = ams_mel_rf_virtual_aperture_get_data_pipes;
        ams_mel_status_t (*view)(const ams_mel_rf_va_data_pipe_connections_snapshot *, const ams_mel_rf_va_data_pipe_connections_snapshot_v1 **, char *, size_t, size_t *) = ams_mel_rf_va_data_pipe_connections_snapshot_view;
        ams_mel_status_t (*close)(ams_mel_rf_va_data_pipe_connections_snapshot **, char *, size_t, size_t *) = ams_mel_rf_va_data_pipe_connections_snapshot_close;
        ams_mel_status_t (*single)(ams_mel_rf_virtual_aperture *, ams_mel_string_view_v1, ams_mel_string_view_v1, uint64_t, uint32_t *, char *, size_t, size_t *) = ams_mel_rf_virtual_aperture_associate_data_pipe_endpoint;
        ams_mel_status_t (*many)(ams_mel_rf_virtual_aperture *, ams_mel_string_view_v1, ams_mel_string_view_v1, ams_mel_u64_span_v1, uint32_t *, char *, size_t, size_t *) = ams_mel_rf_virtual_aperture_associate_data_pipe_endpoints;
        (void)create; (void)view; (void)close; (void)single; (void)many;
    }
    return 0;
}
