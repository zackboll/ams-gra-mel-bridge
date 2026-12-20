/* Compiled shared status, session and value declarations for python/tests/test_abi_common.py. */
#include "abi_probe.h"

_Static_assert(_Generic(&((ams_mel_uci_id_v1 *)0)->uuid, uint8_t (*)[16]: 1, default: 0),
               "UCI_ID UUID must be a sixteen-element uint8_t array");
_Static_assert(_Generic(((ams_mel_uci_id_v1 *)0)->descriptive_label,
                        ams_mel_string_view_v1: 1, default: 0), "UCI_ID label view type");
_Static_assert(_Generic(((ams_mel_string_view_v1 *)0)->data, const char *: 1, default: 0),
               "String view must borrow const char bytes");
_Static_assert(_Generic(((ams_mel_string_view_v1 *)0)->size, size_t: 1, default: 0),
               "String view length must be size_t");

int main(void)
{
    ams_mel_abi_version_v1 version = {0, 0};
    ams_mel_status_t (*get_abi_version)(ams_mel_abi_version_v1 *) = ams_mel_get_abi_version;
    ams_mel_status_t (*session_open)(const char *, const char *, const char *,
        ams_mel_session **, char *, size_t, size_t *) = ams_mel_session_open;
    ams_mel_status_t (*session_get_provider_version)(const ams_mel_session *,
        ams_mel_provider_version_v1 *, char *, size_t, size_t *) =
        ams_mel_session_get_provider_version;
    ams_mel_status_t (*session_close)(ams_mel_session **, char *, size_t,
        size_t *) = ams_mel_session_close;

    (void)get_abi_version;
    (void)session_open;
    (void)session_get_provider_version;
    (void)session_close;

    VALUE(AMS_MEL_OK);
    VALUE(AMS_MEL_INVALID_ARGUMENT);
    VALUE(AMS_MEL_LIBRARY_LOAD_FAILED);
    VALUE(AMS_MEL_SYMBOL_NOT_FOUND);
    VALUE(AMS_MEL_FACTORY_FAILED);
    VALUE(AMS_MEL_INITIALIZATION_FAILED);
    VALUE(AMS_MEL_PROVIDER_EXCEPTION);
    VALUE(AMS_MEL_BUFFER_TOO_SMALL);
    VALUE(AMS_MEL_INTERNAL_ERROR);
    VALUE(AMS_MEL_TIMEOUT);
    VALUE(AMS_MEL_STREAM_STOPPED);
    VALUE(AMS_MEL_PROVIDER_FAILED);
    VALUE(AMS_MEL_COMMAND_REJECTED);
    VALUE(AMS_MEL_RESOURCE_EXHAUSTED);
    VALUE(AMS_MEL_ERROR_NONE);
    VALUE(AMS_MEL_ERROR_INVALID_ID);
    VALUE(AMS_MEL_ERROR_INVALID_STATE);
    VALUE(AMS_MEL_ERROR_INVALID_PARAMETERS);
    VALUE(AMS_MEL_ERROR_INSUFFICIENT_PERMISSIONS);
    VALUE(AMS_MEL_ERROR_INSUFFICIENT_RESOURCES);
    VALUE(AMS_MEL_ERROR_INSUFFICIENT_LOCAL_RESOURCES);
    VALUE(AMS_MEL_ERROR_INSUFFICIENT_REMOTE_RESOURCES);
    VALUE(AMS_MEL_ERROR_UNSUPPORTED);

    LAYOUT(ams_mel_abi_version_v1);
    FIELD(ams_mel_abi_version_v1, major);
    FIELD(ams_mel_abi_version_v1, minor);
    LAYOUT(ams_mel_session_options_v1);
    FIELD(ams_mel_session_options_v1, max_async_requests);
    LAYOUT(ams_mel_provider_version_v1);
    FIELD(ams_mel_provider_version_v1, api_version);
    FIELD(ams_mel_provider_version_v1, library_version);
    FIELD(ams_mel_provider_version_v1, vendor);
    FIELD(ams_mel_provider_version_v1, vendor_capacity);
    FIELD(ams_mel_provider_version_v1, vendor_required);
    FIELD(ams_mel_provider_version_v1, description);
    FIELD(ams_mel_provider_version_v1, description_capacity);
    FIELD(ams_mel_provider_version_v1, description_required);
    LAYOUT(ams_mel_string_view_v1);
    FIELD(ams_mel_string_view_v1, data);
    FIELD(ams_mel_string_view_v1, size);
    LAYOUT(ams_mel_u32_span_v1); FIELD(ams_mel_u32_span_v1, data); FIELD(ams_mel_u32_span_v1, size);
    LAYOUT(ams_mel_string_view_span_v1); FIELD(ams_mel_string_view_span_v1, data); FIELD(ams_mel_string_view_span_v1, size);
    LAYOUT(ams_mel_uci_id_v1);
    FIELD(ams_mel_uci_id_v1, uuid);
    FIELD(ams_mel_uci_id_v1, descriptive_label);
    LAYOUT(ams_mel_component_location_v1);
    FIELD(ams_mel_component_location_v1, offset_x_m);
    FIELD(ams_mel_component_location_v1, offset_y_m);
    FIELD(ams_mel_component_location_v1, offset_z_m);
    FIELD(ams_mel_component_location_v1, key);
    FIELD(ams_mel_component_location_v1, system_name);    RECORD(ams_mel_u8_span_v1, FIELD(ams_mel_u8_span_v1,data); FIELD(ams_mel_u8_span_v1,size));
    VALUE(AMS_MEL_BIT_CONTROL_NOT_SET); VALUE(AMS_MEL_BIT_CONTROL_SUBSYSTEM_BIT_COMMAND); VALUE(AMS_MEL_BIT_CONTROL_SUBSYSTEM_STATE_COMMAND); VALUE(AMS_MEL_BIT_CONTROL_SUBSYSTEM_INITIATED);
    VALUE(AMS_MEL_BIT_RESULT_NOT_SET); VALUE(AMS_MEL_BIT_RESULT_PASS); VALUE(AMS_MEL_BIT_RESULT_FAIL); VALUE(AMS_MEL_BIT_RESULT_INTERRUPTED); VALUE(AMS_MEL_BIT_RESULT_NOT_TESTED);
    VALUE(AMS_MEL_FAULT_SEVERITY_NOT_SET); VALUE(AMS_MEL_FAULT_SEVERITY_NOMINAL); VALUE(AMS_MEL_FAULT_SEVERITY_CAUTION); VALUE(AMS_MEL_FAULT_SEVERITY_WARNING); VALUE(AMS_MEL_FAULT_SEVERITY_FAILED);
    VALUE(AMS_MEL_FAULT_STATE_NOT_SET); VALUE(AMS_MEL_FAULT_STATE_SET); VALUE(AMS_MEL_FAULT_STATE_CLEARED); VALUE(AMS_MEL_FAULT_STATE_UNKNOWN);
    RECORD(ams_mel_uci_id_span_v1, FIELD(ams_mel_uci_id_span_v1,data); FIELD(ams_mel_uci_id_span_v1,size));
    RECORD(ams_mel_bit_type_v1, FIELD(ams_mel_bit_type_v1,bit_id); FIELD(ams_mel_bit_type_v1,accepted_interface); FIELD(ams_mel_bit_type_v1,bit_item_names); FIELD(ams_mel_bit_type_v1,subsystem_component_ids); FIELD(ams_mel_bit_type_v1,expected_duration_ns));
    RECORD(ams_mel_bit_type_span_v1, FIELD(ams_mel_bit_type_span_v1,data); FIELD(ams_mel_bit_type_span_v1,size)); RECORD(ams_mel_bit_configuration_v1, FIELD(ams_mel_bit_configuration_v1,bit_types));
    RECORD(ams_mel_active_bit_v1, FIELD(ams_mel_active_bit_v1,bit_id); FIELD(ams_mel_active_bit_v1,estimated_completion_time_ns); FIELD(ams_mel_active_bit_v1,estimated_percent_complete)); RECORD(ams_mel_active_bit_span_v1, FIELD(ams_mel_active_bit_span_v1,data); FIELD(ams_mel_active_bit_span_v1,size));
    RECORD(ams_mel_completed_bit_item_v1, FIELD(ams_mel_completed_bit_item_v1,bit_item_name); FIELD(ams_mel_completed_bit_item_v1,result); FIELD(ams_mel_completed_bit_item_v1,fail_reason)); RECORD(ams_mel_completed_bit_item_span_v1, FIELD(ams_mel_completed_bit_item_span_v1,data); FIELD(ams_mel_completed_bit_item_span_v1,size));
    RECORD(ams_mel_completed_bit_v1, FIELD(ams_mel_completed_bit_v1,bit_id); FIELD(ams_mel_completed_bit_v1,time_tag_ns); FIELD(ams_mel_completed_bit_v1,result); FIELD(ams_mel_completed_bit_v1,fail_reason); FIELD(ams_mel_completed_bit_v1,bit_items)); RECORD(ams_mel_completed_bit_span_v1, FIELD(ams_mel_completed_bit_span_v1,data); FIELD(ams_mel_completed_bit_span_v1,size));
    RECORD(ams_mel_fault_data_v1, FIELD(ams_mel_fault_data_v1,key); FIELD(ams_mel_fault_data_v1,value); FIELD(ams_mel_fault_data_v1,format); FIELD(ams_mel_fault_data_v1,units)); RECORD(ams_mel_fault_data_span_v1, FIELD(ams_mel_fault_data_span_v1,data); FIELD(ams_mel_fault_data_span_v1,size));
    RECORD(ams_mel_fault_ambiguity_group_v1, FIELD(ams_mel_fault_ambiguity_group_v1,diagnostic_test_ids); FIELD(ams_mel_fault_ambiguity_group_v1,component_ids)); RECORD(ams_mel_fault_ambiguity_group_span_v1, FIELD(ams_mel_fault_ambiguity_group_span_v1,data); FIELD(ams_mel_fault_ambiguity_group_span_v1,size));
    RECORD(ams_mel_fault_v1, FIELD(ams_mel_fault_v1,fault_id); FIELD(ams_mel_fault_v1,severity); FIELD(ams_mel_fault_v1,state); FIELD(ams_mel_fault_v1,fault_data); FIELD(ams_mel_fault_v1,detection_time_ns); FIELD(ams_mel_fault_v1,fault_code); FIELD(ams_mel_fault_v1,fault_description); FIELD(ams_mel_fault_v1,component_ids); FIELD(ams_mel_fault_v1,ambiguity_groups)); RECORD(ams_mel_fault_span_v1, FIELD(ams_mel_fault_span_v1,data); FIELD(ams_mel_fault_span_v1,size));
    RECORD(ams_mel_bit_status_v1, FIELD(ams_mel_bit_status_v1,active_bits); FIELD(ams_mel_bit_status_v1,completed_bits); FIELD(ams_mel_bit_status_v1,faults));
    RECORD(ams_mel_euler_v1, FIELD(ams_mel_euler_v1,roll); FIELD(ams_mel_euler_v1,pitch); FIELD(ams_mel_euler_v1,yaw)); RECORD(ams_mel_foreign_key_v1, FIELD(ams_mel_foreign_key_v1,key); FIELD(ams_mel_foreign_key_v1,system_name));
    RECORD(ams_mel_installation_details_v1, FIELD(ams_mel_installation_details_v1,location); FIELD(ams_mel_installation_details_v1,orientation); FIELD(ams_mel_installation_details_v1,boresight)); RECORD(ams_mel_temperature_status_v1, FIELD(ams_mel_temperature_status_v1,temperature_c); FIELD(ams_mel_temperature_status_v1,state));
    RECORD(ams_mel_mfa_component_v1, FIELD(ams_mel_mfa_component_v1,component_id); FIELD(ams_mel_mfa_component_v1,state); FIELD(ams_mel_mfa_component_v1,temperature); FIELD(ams_mel_mfa_component_v1,installation_location_id); FIELD(ams_mel_mfa_component_v1,installation_details)); RECORD(ams_mel_mfa_component_span_v1, FIELD(ams_mel_mfa_component_span_v1,data); FIELD(ams_mel_mfa_component_span_v1,size));
    RECORD(ams_mel_about_v1, FIELD(ams_mel_about_v1,model); FIELD(ams_mel_about_v1,serial_number); FIELD(ams_mel_about_v1,software_version); FIELD(ams_mel_about_v1,bootloader_software_version); FIELD(ams_mel_about_v1,hardware_version)); RECORD(ams_mel_mfa_status_v1, FIELD(ams_mel_mfa_status_v1,state); FIELD(ams_mel_mfa_status_v1,state_description); FIELD(ams_mel_mfa_status_v1,mode_description); FIELD(ams_mel_mfa_status_v1,transition_status); FIELD(ams_mel_mfa_status_v1,about); FIELD(ams_mel_mfa_status_v1,components));
    RECORD(ams_mel_name_value_pair_v1, FIELD(ams_mel_name_value_pair_v1,name); FIELD(ams_mel_name_value_pair_v1,value)); RECORD(ams_mel_name_value_pair_span_v1, FIELD(ams_mel_name_value_pair_span_v1,data); FIELD(ams_mel_name_value_pair_span_v1,size)); RECORD(ams_mel_security_artifact_v1, FIELD(ams_mel_security_artifact_v1,component_id); FIELD(ams_mel_security_artifact_v1,associated_id)); RECORD(ams_mel_security_artifact_span_v1, FIELD(ams_mel_security_artifact_span_v1,data); FIELD(ams_mel_security_artifact_span_v1,size));
    RECORD(ams_mel_security_event_v1, FIELD(ams_mel_security_event_v1,kind); FIELD(ams_mel_security_event_v1,category); FIELD(ams_mel_security_event_v1,details); FIELD(ams_mel_security_event_v1,subsystem_id); FIELD(ams_mel_security_event_v1,service_id); FIELD(ams_mel_security_event_v1,mdf_id)); RECORD(ams_mel_security_audit_record_v1, FIELD(ams_mel_security_audit_record_v1,security_event_id); FIELD(ams_mel_security_audit_record_v1,event_timestamp_ns); FIELD(ams_mel_security_audit_record_v1,subsystem_id); FIELD(ams_mel_security_audit_record_v1,artifacts); FIELD(ams_mel_security_audit_record_v1,event); FIELD(ams_mel_security_audit_record_v1,outcome); FIELD(ams_mel_security_audit_record_v1,severity));

    VALUE(AMS_MEL_POSITION_SOLUTION_NOT_SET); VALUE(AMS_MEL_POSITION_SOLUTION_ALIGNING);
    VALUE(AMS_MEL_POSITION_SOLUTION_FREE_INERTIAL); VALUE(AMS_MEL_POSITION_SOLUTION_GPS);
    VALUE(AMS_MEL_POSITION_SOLUTION_BLENDED); VALUE(AMS_MEL_POSITION_SOLUTION_MAX_EXCLUSIVE);
    RECORD(ams_mel_north_east_down_v1, FIELD(ams_mel_north_east_down_v1,north); FIELD(ams_mel_north_east_down_v1,east); FIELD(ams_mel_north_east_down_v1,down));
    RECORD(ams_mel_attitude_rate_v1, FIELD(ams_mel_attitude_rate_v1,attitude_rate); FIELD(ams_mel_attitude_rate_v1,attitude_rate_time_ns));
    RECORD(ams_mel_position_velocity_covariance_v1,
        FIELD(ams_mel_position_velocity_covariance_v1,position_position_pn_pn);
        FIELD(ams_mel_position_velocity_covariance_v1,position_position_pn_pe);
        FIELD(ams_mel_position_velocity_covariance_v1,position_position_pn_pd);
        FIELD(ams_mel_position_velocity_covariance_v1,position_position_pe_pe);
        FIELD(ams_mel_position_velocity_covariance_v1,position_position_pe_pd);
        FIELD(ams_mel_position_velocity_covariance_v1,position_position_pd_pd);
        FIELD(ams_mel_position_velocity_covariance_v1,position_velocity_pn_vn);
        FIELD(ams_mel_position_velocity_covariance_v1,position_velocity_pn_ve);
        FIELD(ams_mel_position_velocity_covariance_v1,position_velocity_pn_vd);
        FIELD(ams_mel_position_velocity_covariance_v1,position_velocity_pe_ve);
        FIELD(ams_mel_position_velocity_covariance_v1,position_velocity_pe_vd);
        FIELD(ams_mel_position_velocity_covariance_v1,position_velocity_pd_vd);
        FIELD(ams_mel_position_velocity_covariance_v1,velocity_velocity_vn_vn);
        FIELD(ams_mel_position_velocity_covariance_v1,velocity_velocity_vn_ve);
        FIELD(ams_mel_position_velocity_covariance_v1,velocity_velocity_vn_vd);
        FIELD(ams_mel_position_velocity_covariance_v1,velocity_velocity_ve_ve);
        FIELD(ams_mel_position_velocity_covariance_v1,velocity_velocity_ve_vd);
        FIELD(ams_mel_position_velocity_covariance_v1,velocity_velocity_vd_vd));
    RECORD(ams_mel_navigation_report_v1,
        FIELD(ams_mel_navigation_report_v1,system_time_ns);
        FIELD(ams_mel_navigation_report_v1,state);
        FIELD(ams_mel_navigation_report_v1,latitude_rad);
        FIELD(ams_mel_navigation_report_v1,longitude_rad);
        FIELD(ams_mel_navigation_report_v1,altitude_m);
        FIELD(ams_mel_navigation_report_v1,attitude);
        FIELD(ams_mel_navigation_report_v1,attitude_rate);
        FIELD(ams_mel_navigation_report_v1,speed);
        FIELD(ams_mel_navigation_report_v1,acceleration);
        FIELD(ams_mel_navigation_report_v1,wander_angle_rad);
        FIELD(ams_mel_navigation_report_v1,magnetic_heading);
        FIELD(ams_mel_navigation_report_v1,altitude_msl);
        FIELD(ams_mel_navigation_report_v1,position_velocity_covariance_uncertainty));
    RECORD(ams_mel_u64_span_v1,
        FIELD(ams_mel_u64_span_v1,data);
        FIELD(ams_mel_u64_span_v1,size));
    VALUE(ams_mel_get_abi_version(&version));
    VALUE(AMS_MEL_ABI_VERSION_MAJOR);
    VALUE(AMS_MEL_ABI_VERSION_MINOR);
    VALUE(version.major);
    VALUE(version.minor);
    return 0;
}
