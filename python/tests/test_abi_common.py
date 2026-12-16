"""Domain-owned Common (status, session, ABI version and shared values) ctypes ABI tests.

Changes to Common raw bindings edit only this module, abi_probe_common.c and
_native_common.py. The expected inventory and layouts are derived
independently from the C header, the production version script and a compiled
C11 probe, never from the declarations under test.
"""
from __future__ import annotations

import unittest

import abi_support
from ams_mel import AbiVersion, abi_version
from ams_mel import _native, _native_common


class CommonAbiTests(unittest.TestCase):
    def test_partition_binds_exactly_its_domain_exports(self) -> None:
        abi_support.check_partition(self, _native_common, "common")

    def test_reports_exact_facade_version(self) -> None:
        self.assertEqual(abi_version(), AbiVersion(major=0, minor=1))

    def test_ctypes_declarations_match_compiled_common_header(self) -> None:
        actual = abi_support.compiled_probe(self, "abi_probe_common.c")
        expected = []
        expected.extend([
            _native.AMS_MEL_OK,
            _native.AMS_MEL_INVALID_ARGUMENT,
            _native.AMS_MEL_LIBRARY_LOAD_FAILED,
            _native.AMS_MEL_SYMBOL_NOT_FOUND,
            _native.AMS_MEL_FACTORY_FAILED,
            _native.AMS_MEL_INITIALIZATION_FAILED,
            _native.AMS_MEL_PROVIDER_EXCEPTION,
            _native.AMS_MEL_BUFFER_TOO_SMALL,
            _native.AMS_MEL_INTERNAL_ERROR,
            _native.AMS_MEL_TIMEOUT,
            _native.AMS_MEL_STREAM_STOPPED,
            _native.AMS_MEL_PROVIDER_FAILED,
            _native.AMS_MEL_COMMAND_REJECTED,
            _native.AMS_MEL_RESOURCE_EXHAUSTED,
            _native.AMS_MEL_ERROR_NONE,
            _native.AMS_MEL_ERROR_INVALID_ID,
            _native.AMS_MEL_ERROR_INVALID_STATE,
            _native.AMS_MEL_ERROR_INVALID_PARAMETERS,
            _native.AMS_MEL_ERROR_INSUFFICIENT_PERMISSIONS,
            _native.AMS_MEL_ERROR_INSUFFICIENT_RESOURCES,
            _native.AMS_MEL_ERROR_INSUFFICIENT_LOCAL_RESOURCES,
            _native.AMS_MEL_ERROR_INSUFFICIENT_REMOTE_RESOURCES,
            _native.AMS_MEL_ERROR_UNSUPPORTED,
        ])
        expected.extend(self._layout(_native.AbiVersionV1, "major", "minor"))
        expected.extend(self._layout(_native.SessionOptionsV1, "max_async_requests"))
        expected.extend(
            self._layout(
                _native.ProviderVersionV1,
                "api_version",
                "library_version",
                "vendor",
                "vendor_capacity",
                "vendor_required",
                "description",
                "description_capacity",
                "description_required",
            )
        )
        expected.extend(
            self._layout(_native.StringViewV1, "data", "size")
        )
        expected.extend(self._layout(_native.U32SpanV1, "data", "size"))
        expected.extend(self._layout(_native.StringViewSpanV1, "data", "size"))
        expected.extend(self._layout(_native.UciIdV1, "uuid", "descriptive_label"))
        expected.extend(
            self._layout(
                _native.ComponentLocationV1,
                "offset_x_m", "offset_y_m", "offset_z_m", "key", "system_name",
            )
        )
        expected.extend(self._layout(_native.U8SpanV1, 'data', 'size'))
        expected.extend([
            _native.AMS_MEL_BIT_CONTROL_NOT_SET,
            _native.AMS_MEL_BIT_CONTROL_SUBSYSTEM_BIT_COMMAND,
            _native.AMS_MEL_BIT_CONTROL_SUBSYSTEM_STATE_COMMAND,
            _native.AMS_MEL_BIT_CONTROL_SUBSYSTEM_INITIATED,
            _native.AMS_MEL_BIT_RESULT_NOT_SET,
            _native.AMS_MEL_BIT_RESULT_PASS,
            _native.AMS_MEL_BIT_RESULT_FAIL,
            _native.AMS_MEL_BIT_RESULT_INTERRUPTED,
            _native.AMS_MEL_BIT_RESULT_NOT_TESTED,
            _native.AMS_MEL_FAULT_SEVERITY_NOT_SET,
            _native.AMS_MEL_FAULT_SEVERITY_NOMINAL,
            _native.AMS_MEL_FAULT_SEVERITY_CAUTION,
            _native.AMS_MEL_FAULT_SEVERITY_WARNING,
            _native.AMS_MEL_FAULT_SEVERITY_FAILED,
            _native.AMS_MEL_FAULT_STATE_NOT_SET,
            _native.AMS_MEL_FAULT_STATE_SET,
            _native.AMS_MEL_FAULT_STATE_CLEARED,
            _native.AMS_MEL_FAULT_STATE_UNKNOWN,
        ])
        expected.extend(self._layout(_native.UciIdSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.BitTypeV1, 'bit_id', 'accepted_interface', 'bit_item_names', 'subsystem_component_ids', 'expected_duration_ns'))
        expected.extend(self._layout(_native.BitTypeSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.BitConfigurationV1, 'bit_types'))
        expected.extend(self._layout(_native.ActiveBitV1, 'bit_id', 'estimated_completion_time_ns', 'estimated_percent_complete'))
        expected.extend(self._layout(_native.ActiveBitSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.CompletedBitItemV1, 'bit_item_name', 'result', 'fail_reason'))
        expected.extend(self._layout(_native.CompletedBitItemSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.CompletedBitV1, 'bit_id', 'time_tag_ns', 'result', 'fail_reason', 'bit_items'))
        expected.extend(self._layout(_native.CompletedBitSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.FaultDataV1, 'key', 'value', 'format', 'units'))
        expected.extend(self._layout(_native.FaultDataSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.FaultAmbiguityGroupV1, 'diagnostic_test_ids', 'component_ids'))
        expected.extend(self._layout(_native.FaultAmbiguityGroupSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.FaultV1, 'fault_id', 'severity', 'state', 'fault_data', 'detection_time_ns', 'fault_code', 'fault_description', 'component_ids', 'ambiguity_groups'))
        expected.extend(self._layout(_native.FaultSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.BitStatusV1, 'active_bits', 'completed_bits', 'faults'))
        expected.extend(self._layout(_native.EulerV1, 'roll', 'pitch', 'yaw'))
        expected.extend(self._layout(_native.ForeignKeyV1, 'key', 'system_name'))
        expected.extend(self._layout(_native.InstallationDetailsV1, 'location', 'orientation', 'boresight'))
        expected.extend(self._layout(_native.TemperatureStatusV1, 'temperature_c', 'state'))
        expected.extend(self._layout(_native.MfaComponentV1, 'component_id', 'state', 'temperature', 'installation_location_id', 'installation_details'))
        expected.extend(self._layout(_native.MfaComponentSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.AboutV1, 'model', 'serial_number', 'software_version', 'bootloader_software_version', 'hardware_version'))
        expected.extend(self._layout(_native.MfaStatusV1, 'state', 'state_description', 'mode_description', 'transition_status', 'about', 'components'))
        expected.extend(self._layout(_native.NameValuePairV1, 'name', 'value'))
        expected.extend(self._layout(_native.NameValuePairSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.SecurityArtifactV1, 'component_id', 'associated_id'))
        expected.extend(self._layout(_native.SecurityArtifactSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.SecurityEventV1, 'kind', 'category', 'details', 'subsystem_id', 'service_id', 'mdf_id'))
        expected.extend(self._layout(_native.SecurityAuditRecordV1, 'security_event_id', 'event_timestamp_ns', 'subsystem_id', 'artifacts', 'event', 'outcome', 'severity'))
        expected.extend([
            _native.AMS_MEL_POSITION_SOLUTION_NOT_SET,
            _native.AMS_MEL_POSITION_SOLUTION_ALIGNING,
            _native.AMS_MEL_POSITION_SOLUTION_FREE_INERTIAL,
            _native.AMS_MEL_POSITION_SOLUTION_GPS,
            _native.AMS_MEL_POSITION_SOLUTION_BLENDED,
            _native.AMS_MEL_POSITION_SOLUTION_MAX_EXCLUSIVE,
        ])
        expected.extend(self._layout(_native.NorthEastDownV1, 'north', 'east', 'down'))
        expected.extend(self._layout(_native.AttitudeRateV1, 'attitude_rate', 'attitude_rate_time_ns'))
        expected.extend(
            self._layout(
                _native.PositionVelocityCovarianceV1,
                'position_position_pn_pn',
                'position_position_pn_pe',
                'position_position_pn_pd',
                'position_position_pe_pe',
                'position_position_pe_pd',
                'position_position_pd_pd',
                'position_velocity_pn_vn',
                'position_velocity_pn_ve',
                'position_velocity_pn_vd',
                'position_velocity_pe_ve',
                'position_velocity_pe_vd',
                'position_velocity_pd_vd',
                'velocity_velocity_vn_vn',
                'velocity_velocity_vn_ve',
                'velocity_velocity_vn_vd',
                'velocity_velocity_ve_ve',
                'velocity_velocity_ve_vd',
                'velocity_velocity_vd_vd',
            )
        )
        expected.extend(
            self._layout(
                _native.NavigationReportV1,
                'system_time_ns',
                'state',
                'latitude_rad',
                'longitude_rad',
                'altitude_m',
                'attitude',
                'attitude_rate',
                'speed',
                'acceleration',
                'wander_angle_rad',
                'magnetic_heading',
                'altitude_msl',
                'position_velocity_covariance_uncertainty',
            )
        )
        expected.extend(self._layout(_native.U64SpanV1, 'data', 'size'))
        expected.extend([
            _native.AMS_MEL_OK,
            _native.AMS_MEL_ABI_VERSION_MAJOR,
            _native.AMS_MEL_ABI_VERSION_MINOR,
            _native.AMS_MEL_ABI_VERSION_MAJOR,
            _native.AMS_MEL_ABI_VERSION_MINOR,
        ])
        self.assertEqual(actual, expected)

    _layout = staticmethod(abi_support.layout)


if __name__ == "__main__":
    unittest.main()
