"""Domain-owned RF ctypes ABI tests.

Changes to RF raw bindings edit only this module, abi_probe_rf.c and
_native_rf.py. The expected inventory and layouts are derived
independently from the C header, the production version script and a compiled
C11 probe, never from the declarations under test.
"""
from __future__ import annotations

import ctypes
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import abi_support
from ams_mel import _native, _native_rf


class RfAbiTests(unittest.TestCase):
    def test_partition_binds_exactly_its_domain_exports(self) -> None:
        abi_support.check_partition(self, _native_rf, "rf")

    def test_private_product_rx_v5_abi(self) -> None:
        self.assertEqual(_native.ams_mel_rf_data_submit_product_rx_v5.argtypes,
                         _native.ams_mel_rf_data_submit_product_rx.argtypes)
        self.assertEqual(_native.ams_mel_rf_product_rx_event_view_v5.argtypes,
                         [_native.RfProductRxEventHandle,
                          ctypes.POINTER(ctypes.POINTER(_native.RfProductRxEventV5)),
                          *_native._CHANNEL_DIAGNOSTIC])
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-I" + str(root / "native/include"),
                            str(root / "native/tests/product_rx_v5_layout_probe.c"),
                            "-o", str(executable)], check=True)
            actual = [int(value) for value in subprocess.check_output([str(executable)], text=True).split()]
        expected = self._layout(_native.RfVitaMediumPacketV1, 'serialized_bytes')
        expected.extend(self._layout(_native.RfVitaMediumPacketSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfProductRxEventV5, 'event', 'vita_medium_packets'))
        self.assertEqual(actual, expected)

    def test_private_product_rx_v6_abi(self) -> None:
        self.assertEqual(_native.ams_mel_rf_data_submit_product_rx_v6.argtypes,
                         _native.ams_mel_rf_data_submit_product_rx.argtypes)
        self.assertEqual(_native.ams_mel_rf_product_rx_event_view_v6.argtypes,
                         [_native.RfProductRxEventHandle,
                          ctypes.POINTER(ctypes.POINTER(_native.RfProductRxEventV6)),
                          *_native._CHANNEL_DIAGNOSTIC])
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-I" + str(root / "native/include"),
                            str(root / "native/tests/product_rx_v6_layout_probe.c"),
                            "-o", str(executable)], check=True)
            actual = [int(value) for value in subprocess.check_output([str(executable)], text=True).split()]
        expected = self._layout(_native.RfVitaLargePacketV1, 'serialized_bytes')
        expected.extend(self._layout(_native.RfVitaLargePacketSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfProductRxEventV6, 'event', 'vita_large_packets'))
        self.assertEqual(actual, expected)

    def test_private_product_rx_v7_abi(self) -> None:
        self.assertEqual(_native.ams_mel_rf_data_submit_product_rx_v7.argtypes,
                         _native.ams_mel_rf_data_submit_product_rx.argtypes)
        self.assertEqual(_native.ams_mel_rf_product_rx_event_view_v7.argtypes,
                         [_native.RfProductRxEventHandle,
                          ctypes.POINTER(ctypes.POINTER(_native.RfProductRxEventV7)),
                          *_native._CHANNEL_DIAGNOSTIC])
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-I" + str(root / "native/include"),
                            str(root / "native/tests/product_rx_v7_layout_probe.c"),
                            "-o", str(executable)], check=True)
            actual = [int(value) for value in subprocess.check_output([str(executable)], text=True).split()]
        expected = self._layout(_native.RfVitaExtraLargePacketV1, 'serialized_bytes')
        expected.extend(self._layout(_native.RfVitaExtraLargePacketSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfProductRxEventV7, 'event', 'vita_extra_large_packets'))
        self.assertEqual(actual, expected)

    def test_private_product_rx_v8_abi(self) -> None:
        self.assertEqual(_native.ams_mel_rf_data_submit_product_rx_v8.argtypes,
                         _native.ams_mel_rf_data_submit_product_rx.argtypes)
        self.assertEqual(_native.ams_mel_rf_product_rx_event_view_v8.argtypes,
                         [_native.RfProductRxEventHandle,
                          ctypes.POINTER(ctypes.POINTER(_native.RfProductRxEventV8)),
                          *_native._CHANNEL_DIAGNOSTIC])
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-I" + str(root / "native/include"),
                            str(root / "native/tests/product_rx_v8_layout_probe.c"),
                            "-o", str(executable)], check=True)
            actual = [int(value) for value in subprocess.check_output([str(executable)], text=True).split()]
        expected = self._layout(_native.RfReceiveEventAssociationsV1, 'present', 'event_ids')
        expected.extend(self._layout(_native.U32SpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfProductRxEventV8, 'event', 'receive_event_associations'))
        expected.extend([ctypes.sizeof(ctypes.c_uint32), ctypes.alignment(ctypes.c_uint32)])
        self.assertEqual(actual, expected)

    def test_private_product_rx_v9_abi(self) -> None:
        self.assertEqual(_native.ams_mel_rf_data_submit_product_rx_v9.argtypes,
                         _native.ams_mel_rf_data_submit_product_rx.argtypes)
        self.assertEqual(_native.ams_mel_rf_product_rx_event_view_v9.argtypes,
                         [_native.RfProductRxEventHandle,
                          ctypes.POINTER(ctypes.POINTER(_native.RfProductRxEventV9)),
                          *_native._CHANNEL_DIAGNOSTIC])
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-I" + str(root / "native/include"),
                            str(root / "native/tests/product_rx_v9_layout_probe.c"),
                            "-o", str(executable)], check=True)
            actual = [int(value) for value in subprocess.check_output([str(executable)], text=True).split()]
        expected = self._layout(_native.RfProductRxEventV9, 'event', 'stabilization_points')
        expected.extend(self._layout(_native.RfPointingSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfPointingV1, 'kind', 'ecef', 'lla',
                                    'platform_relative', 'face_relative', 'baseline_relative_conic_rad'))
        self.assertEqual(actual, expected)

    def test_private_product_rx_v4_abi(self) -> None:
        self.assertEqual(_native.ams_mel_rf_data_submit_product_rx_v4.argtypes,
                         _native.ams_mel_rf_data_submit_product_rx.argtypes)
        self.assertEqual(_native.ams_mel_rf_product_rx_event_view_v4.argtypes,
                         [_native.RfProductRxEventHandle,
                          ctypes.POINTER(ctypes.POINTER(_native.RfProductRxEventV4)),
                          *_native._CHANNEL_DIAGNOSTIC])
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-I" + str(root / "native/include"),
                            str(root / "native/tests/product_rx_v4_layout_probe.c"),
                            "-o", str(executable)], check=True)
            actual = [int(value) for value in subprocess.check_output([str(executable)], text=True).split()]
        expected = self._layout(_native.RfVitaSmallPacketV1, 'serialized_bytes')
        expected.extend(self._layout(_native.RfVitaSmallPacketSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfProductRxEventV4, 'event', 'vita_small_packets'))
        self.assertEqual(actual, expected)

    def test_private_product_rx_v3_abi(self) -> None:
        self.assertEqual(_native.ams_mel_rf_data_submit_product_rx_v3.argtypes,
                         _native.ams_mel_rf_data_submit_product_rx.argtypes)
        self.assertEqual(_native.ams_mel_rf_product_rx_event_view_v3.argtypes,
                         [_native.RfProductRxEventHandle,
                          ctypes.POINTER(ctypes.POINTER(_native.RfProductRxEventV3)),
                          *_native._CHANNEL_DIAGNOSTIC])
        self.assertIs(_native.ams_mel_rf_data_submit_product_rx_v3.restype, ctypes.c_int32)
        self.assertIs(_native.ams_mel_rf_product_rx_event_view_v3.restype, ctypes.c_int32)
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-I" + str(root / "native/include"),
                            str(root / "native/tests/product_rx_v3_layout_probe.c"),
                            "-o", str(executable)], check=True)
            actual = [int(value) for value in subprocess.check_output([str(executable)], text=True).split()]
        expected = self._layout(_native.RfProductRxEventV3, 'endpoint_id', 'data_format',
                                'direct_samples_i8', 'direct_samples_i16', 'complex_samples_i8', 'complex_samples_i16', 'metadata')
        expected.extend(self._layout(_native.RfDirectI8SpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfDirectI16SpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfProductRxMetadataV1,
                                    *[name for name, _ in _native.RfProductRxMetadataV1._fields_]))
        expected.extend(self._layout(_native.RfComplexI8V1, 'real', 'imag'))
        self.assertEqual(actual, expected)

    def test_private_product_rx_v2_abi(self) -> None:
        self.assertEqual(_native.ams_mel_rf_data_submit_product_rx_v2.argtypes,
                         _native.ams_mel_rf_data_submit_product_rx.argtypes)
        self.assertEqual(_native.ams_mel_rf_product_rx_event_view_v2.argtypes,
                         [_native.RfProductRxEventHandle,
                          ctypes.POINTER(ctypes.POINTER(_native.RfProductRxEventV2)),
                          *_native._CHANNEL_DIAGNOSTIC])
        self.assertIs(_native.ams_mel_rf_data_submit_product_rx_v2.restype, ctypes.c_int32)
        self.assertIs(_native.ams_mel_rf_product_rx_event_view_v2.restype, ctypes.c_int32)
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-I" + str(root / "native/include"),
                            str(root / "native/tests/product_rx_v2_layout_probe.c"),
                            "-o", str(executable)], check=True)
            actual = [int(value) for value in subprocess.check_output([str(executable)], text=True).split()]
        expected = self._layout(_native.RfProductRxEventV2, 'endpoint_id', 'data_format',
                                'samples_i8', 'samples_i16', 'metadata')
        expected.extend(self._layout(_native.RfComplexI8SpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfComplexI16SpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfProductRxMetadataV1,
                                    *[name for name, _ in _native.RfProductRxMetadataV1._fields_]))
        expected.extend(self._layout(_native.RfComplexI8V1, 'real', 'imag'))
        self.assertEqual(actual, expected)

    def test_private_user_context_abi(self) -> None:
        function = _native.ams_mel_rf_job_add_intervals_v16
        self.assertEqual(function.argtypes, [_native.RfJobHandle, _native.RfJobIntervalConfigSpanV16, _native.CharPointer, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)])
        self.assertIs(function.restype, ctypes.c_int32)
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror", "-I" + str(root / "native/include"), str(root / "native/tests/user_context_layout_probe.c"), "-o", str(executable)], check=True)
            actual = [int(value) for value in subprocess.check_output([str(executable)], text=True).split()]
        expected = []
        expected.extend(self._layout(_native.RfJobIntervalConfigV16, 'interval', 'has_transmit_events', 'transmit_events', 'has_modulations', 'modulations', 'has_user_context', 'user_context'))
        expected.extend(self._layout(_native.RfJobIntervalConfigSpanV16, 'data', 'size'))
        self.assertEqual(actual, expected)

    def test_private_waveform_stream_abi(self) -> None:
        function = _native.ams_mel_rf_job_add_intervals_v15
        self.assertEqual(function.argtypes, [_native.RfJobHandle, _native.RfJobIntervalConfigSpanV15, _native.CharPointer, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)])
        self.assertIs(function.restype, ctypes.c_int32)
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror", "-I" + str(root / "native/include"), str(root / "native/tests/waveform_stream_layout_probe.c"), "-o", str(executable)], check=True)
            actual = [int(value) for value in subprocess.check_output([str(executable)], text=True).split()]
        expected = []
        expected.extend(self._layout(_native.RfWaveformStreamConfigV1, 'endpoint_id', 'start_address', 'num_bytes', 'sample_format', 'item_format', 'repeat_mode'))
        expected.extend(self._layout(_native.RfModulationConfigV5, 'modulation', 'waveform_stream'))
        expected.extend(self._layout(_native.RfModulationConfigSpanV5, 'data', 'size'))
        expected.extend(self._layout(_native.RfJobIntervalConfigV15, 'interval', 'has_transmit_events', 'transmit_events', 'has_modulations', 'modulations'))
        expected.extend(self._layout(_native.RfJobIntervalConfigSpanV15, 'data', 'size'))
        self.assertEqual(actual, expected)

    def test_private_waveform_buffer_abi(self) -> None:
        function = _native.ams_mel_rf_job_add_intervals_v14
        self.assertEqual(function.argtypes, [_native.RfJobHandle, _native.RfJobIntervalConfigSpanV14, _native.CharPointer, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)])
        self.assertIs(function.restype, ctypes.c_int32)
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror", "-I" + str(root / "native/include"), str(root / "native/tests/waveform_buffer_layout_probe.c"), "-o", str(executable)], check=True)
            actual = [int(value) for value in subprocess.check_output([str(executable)], text=True).split()]
        expected = []
        expected.extend(self._layout(_native.RfComplexI8V1, 'real', 'imag'))
        expected.extend(self._layout(_native.RfComplexI8SpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfWaveformBufferConfigV1, 'data_format', 'samples_i8', 'samples_i16'))
        expected.extend(self._layout(_native.RfModulationConfigV4, 'modulation', 'waveform_buffer'))
        expected.extend(self._layout(_native.RfModulationConfigSpanV4, 'data', 'size'))
        expected.extend(self._layout(_native.RfJobIntervalConfigV14, 'interval', 'has_transmit_events', 'transmit_events', 'has_modulations', 'modulations'))
        expected.extend(self._layout(_native.RfJobIntervalConfigSpanV14, 'data', 'size'))
        self.assertEqual(actual, expected)

    def test_private_custom_waveform_abi(self) -> None:
        function = _native.ams_mel_rf_job_add_intervals_v13
        self.assertEqual(function.argtypes, [_native.RfJobHandle, _native.RfJobIntervalConfigSpanV13, _native.CharPointer, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)])
        self.assertIs(function.restype, ctypes.c_int32)
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror", "-I" + str(root / "native/include"), str(root / "native/tests/custom_waveform_layout_probe.c"), "-o", str(executable)], check=True)
            actual = [int(value) for value in subprocess.check_output([str(executable)], text=True).split()]
        expected = []
        expected.extend(self._layout(_native.RfWaveformProfileParamsV1, 'chip_duration_femtoseconds', 'update_phase', 'update_delta_phase', 'update_frequency_offset', 'update_delta_frequency', 'update_frequency_slope', 'update_amplitude_factor', 'phase_deg', 'delta_phase_deg', 'frequency_offset_hz', 'delta_frequency_hz', 'frequency_slope_hz_sec', 'amplitude_factor'))
        expected.extend(self._layout(_native.RfWaveformProfileParamsSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfWaveformProfileIterationsV1, 'num_chip_iterations', 'waveform_profile_index'))
        expected.extend(self._layout(_native.RfWaveformProfileIterationsSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfEventWaveformProfilePatternV1, 'steps'))
        expected.extend(self._layout(_native.RfEventWaveformProfilePatternSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfCustomWaveformConfigV1, 'profiles', 'patterns'))
        expected.extend(self._layout(_native.RfModulationConfigV3, 'modulation', 'custom_waveform'))
        expected.extend(self._layout(_native.RfModulationConfigSpanV3, 'data', 'size'))
        expected.extend(self._layout(_native.RfJobIntervalConfigV13, 'interval', 'has_transmit_events', 'transmit_events', 'has_modulations', 'modulations'))
        expected.extend(self._layout(_native.RfJobIntervalConfigSpanV13, 'data', 'size'))
        self.assertEqual(actual, expected)

    def test_private_tx_events_abi(self) -> None:
        function = _native.ams_mel_rf_job_add_intervals_v9
        self.assertEqual(function.argtypes, [_native.RfJobHandle, _native.RfJobIntervalConfigSpanV9, _native.CharPointer, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)])
        self.assertIs(function.restype, ctypes.c_int32)
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror", "-I" + str(root / "native/include"), str(root / "native/tests/tx_events_layout_probe.c"), "-o", str(executable)], check=True)
            actual = [int(value) for value in subprocess.check_output([str(executable)], text=True).split()]
        expected = []
        expected.extend(self._layout(_native.RfTxEventConfigV1, 'event_id', 'element_group_label', 'start_femtoseconds', 'duration_femtoseconds', 'center_frequency_hz', 'stab_point_index', 'applicable_tx_element_groups', 'tx_attenuation_db', 'rise_duration_femtoseconds', 'fall_duration_femtoseconds'))
        expected.extend(self._layout(_native.RfTxEventConfigSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfJobIntervalConfigV9, 'interval', 'has_transmit_events', 'transmit_events'))
        expected.extend(self._layout(_native.RfJobIntervalConfigSpanV9, 'data', 'size'))
        self.assertEqual(actual, expected)

    def test_private_modulations_abi(self) -> None:
        function = _native.ams_mel_rf_job_add_intervals_v11
        self.assertEqual(function.argtypes, [_native.RfJobHandle, _native.RfJobIntervalConfigSpanV11, _native.CharPointer, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)])
        self.assertIs(function.restype, ctypes.c_int32)
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror", "-I" + str(root / "native/include"), str(root / "native/tests/modulations_layout_probe.c"), "-o", str(executable)], check=True)
            actual = [int(value) for value in subprocess.check_output([str(executable)], text=True).split()]
        expected = []
        expected.extend(self._layout(_native.DoubleSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.I32SpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfModulationConfigV1, 'kind', 'chip_duration_femtoseconds', 'phase_chips_rad', 'frequency_extent_hz'))
        expected.extend(self._layout(_native.RfModulationConfigSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfTxEventConfigV3, 'event', 'has_modulation_indices', 'modulation_indices'))
        expected.extend(self._layout(_native.RfTxEventConfigSpanV3, 'data', 'size'))
        expected.extend(self._layout(_native.RfJobIntervalConfigV11, 'interval', 'has_transmit_events', 'transmit_events', 'has_modulations', 'modulations'))
        expected.extend(self._layout(_native.RfJobIntervalConfigSpanV11, 'data', 'size'))
        self.assertEqual(actual, expected)

    def test_private_binary_modulations_abi(self) -> None:
        function = _native.ams_mel_rf_job_add_intervals_v12
        self.assertEqual(function.argtypes, [_native.RfJobHandle, _native.RfJobIntervalConfigSpanV12, _native.CharPointer, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)])
        self.assertIs(function.restype, ctypes.c_int32)
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror", "-I" + str(root / "native/include"), str(root / "native/tests/binary_modulations_layout_probe.c"), "-o", str(executable)], check=True)
            actual = [int(value) for value in subprocess.check_output([str(executable)], text=True).split()]
        expected = []
        expected.extend(self._layout(_native.RfModulationConfigV2, 'modulation', 'binary_data', 'pulse_duration_femtoseconds', 'frequency_offset_hz'))
        expected.extend(self._layout(_native.RfModulationConfigSpanV2, 'data', 'size'))
        expected.extend(self._layout(_native.RfJobIntervalConfigV12, 'interval', 'has_transmit_events', 'transmit_events', 'has_modulations', 'modulations'))
        expected.extend(self._layout(_native.RfJobIntervalConfigSpanV12, 'data', 'size'))
        self.assertEqual(actual, expected)

    def test_private_tx_controls_abi(self) -> None:
        function = _native.ams_mel_rf_job_add_intervals_v10
        self.assertEqual(function.argtypes, [_native.RfJobHandle, _native.RfJobIntervalConfigSpanV10, _native.CharPointer, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)])
        self.assertIs(function.restype, ctypes.c_int32)
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror", "-I" + str(root / "native/include"), str(root / "native/tests/tx_controls_layout_probe.c"), "-o", str(executable)], check=True)
            actual = [int(value) for value in subprocess.check_output([str(executable)], text=True).split()]
        expected = []
        expected.extend(self._layout(_native.RfTxEventConfigV2, 'event', 'polarization', 'polarization_beam_steer_correction', 'phase_offset_rad', 'execution_type', 'termination_type', 'allow_delay_start', 'iteration_hold_count', 'iteration_termination_count', 'channelization_enabled'))
        expected.extend(self._layout(_native.RfTxEventConfigSpanV2, 'data', 'size'))
        expected.extend(self._layout(_native.RfJobIntervalConfigV10, 'interval', 'has_transmit_events', 'transmit_events'))
        expected.extend(self._layout(_native.RfJobIntervalConfigSpanV10, 'data', 'size'))
        self.assertEqual(actual, expected)

    def test_private_endpoint_map_abi(self) -> None:
        function = _native.ams_mel_rf_job_add_rx_intervals_v8
        self.assertEqual(function.argtypes, [_native.RfJobHandle, _native.RfJobIntervalConfigSpanV8, _native.CharPointer, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)])
        self.assertIs(function.restype, ctypes.c_int32)
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror", "-I" + str(root / "native/include"), str(root / "native/tests/endpoint_map_layout_probe.c"), "-o", str(executable)], check=True)
            actual = [int(value) for value in subprocess.check_output([str(executable)], text=True).split()]
        expected = []
        expected.extend(self._layout(_native.RfIntervalEndpointConnectionV1, 'element_group_label', 'data_pipe_label', 'endpoint_id'))
        expected.extend(self._layout(_native.RfIntervalEndpointConnectionSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfJobIntervalConfigV8, 'interval', 'has_endpoint_connections', 'endpoint_connections'))
        expected.extend(self._layout(_native.RfJobIntervalConfigSpanV8, 'data', 'size'))
        self.assertEqual(actual, expected)

    def test_private_product_stream_abi(self) -> None:
        function = _native.ams_mel_rf_job_add_rx_intervals_v7
        self.assertEqual(function.argtypes, [_native.RfJobHandle, _native.RfJobIntervalConfigSpanV7, _native.CharPointer, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)])
        self.assertIs(function.restype, ctypes.c_int32)
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror", "-I" + str(root / "native/include"), str(root / "native/tests/product_stream_layout_probe.c"), "-o", str(executable)], check=True)
            actual = [int(value) for value in subprocess.check_output([str(executable)], text=True).split()]
        expected = []
        expected.extend(self._layout(_native.RfProductStreamEndpointV1, 'endpoint_id', 'start_address', 'max_bytes'))
        expected.extend(self._layout(_native.RfProductStreamEndpointSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfProductStreamParamsV1, 'applicable_rx_element_groups', 'endpoints'))
        expected.extend(self._layout(_native.RfJobIntervalConfigV7, 'interval', 'has_product_stream_params', 'product_stream_params'))
        expected.extend(self._layout(_native.RfJobIntervalConfigSpanV7, 'data', 'size'))
        self.assertEqual(actual, expected)

    def test_private_lf_commands_abi(self) -> None:
        function = _native.ams_mel_rf_job_add_rx_intervals_v6
        self.assertEqual(function.argtypes, [_native.RfJobHandle, _native.RfJobIntervalConfigSpanV6, _native.CharPointer, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)])
        self.assertIs(function.restype, ctypes.c_int32)
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror", "-I" + str(root / "native/include"), str(root / "native/tests/lf_layout_probe.c"), "-o", str(executable)], check=True)
            actual = [int(value) for value in subprocess.check_output([str(executable)], text=True).split()]
        expected = []
        expected.extend(self._layout(_native.RfLfAddressValueV1, 'address', 'value'))
        expected.extend(self._layout(_native.RfLfAddressValueSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfLfCommandV1, 'local_function_type_id', 'local_function_instance', 'address_values'))
        expected.extend(self._layout(_native.RfLfCommandSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfJobIntervalConfigV6, 'interval', 'local_function_commands'))
        expected.extend(self._layout(_native.RfJobIntervalConfigSpanV6, 'data', 'size'))
        self.assertEqual(actual, expected)

    def test_private_pulse_detection_signature(self) -> None:
        function = _native.ams_mel_rf_job_add_rx_intervals_v5
        self.assertEqual(function.argtypes, [_native.RfJobHandle, _native.RfJobIntervalConfigSpanV5, _native.CharPointer, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)])
        self.assertIs(function.restype, ctypes.c_int32)
        self.assertEqual([_native.RF_PD_REFERENCE_DBQ, _native.RF_PD_REFERENCE_DB_ABOVE_NOISE, _native.RF_PD_REFERENCE_DB_BELOW_SATURATION, _native.RF_PD_TIMETAG_50_PERCENT, _native.RF_PD_TIMETAG_90_PERCENT], [0, 1, 2, 0, 1])

    def test_private_event_controls_signature(self) -> None:
        function = _native.ams_mel_rf_job_add_rx_intervals_v4
        self.assertEqual(function.argtypes, [_native.RfJobHandle, _native.RfJobIntervalConfigSpanV4, _native.CharPointer, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)])
        self.assertIs(function.restype, ctypes.c_int32)
        self.assertEqual([_native.RF_EXECUTION_NORMAL, _native.RF_EXECUTION_CONDITIONAL, _native.RF_EVENT_TERMINATION_INHIBIT, _native.RF_EVENT_TERMINATION_CANCEL], [0, 1, 0, 1])

    def test_private_interval_spatial_signature(self) -> None:
        function = _native.ams_mel_rf_job_add_rx_intervals_v3
        self.assertEqual(function.argtypes, [
            _native.RfJobHandle, _native.RfJobIntervalConfigSpanV3,
            _native.CharPointer, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)])
        self.assertIs(function.restype, ctypes.c_int32)
        import ams_mel
        for name in ("ams_mel_rf_job_add_rx_intervals_v3", "RfJobIntervalConfigV3",
                     "RfJobIntervalConfigSpanV3", "RfReceiveEventConfigV2",
                     "RfReceiveEventConfigSpanV2"):
            self.assertNotIn(name, ams_mel.__all__)

    def test_private_job_request_v2_signature(self) -> None:
        function = _native.ams_mel_rf_virtual_aperture_submit_job_v2
        self.assertEqual(function.argtypes, [
            _native.RfVaHandle, ctypes.POINTER(_native.RfJobRequestConfigV2),
            ctypes.POINTER(_native.RfJobRequestHandle), _native.CharPointer,
            ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)])
        self.assertIs(function.restype, ctypes.c_int32)
        import ams_mel
        for name in ("ams_mel_rf_virtual_aperture_submit_job_v2", "RfJobRequestConfigV2",
                     "RfUtcTimeV1", "RfRxElementGroupConfigV2", "RfRxElementGroupConfigSpanV2",
                     "RfRxDataPipeEndpointConfigV1", "RfRxDataPipeEndpointConfigSpanV1"):
            self.assertNotIn(name, ams_mel.__all__)

    def test_private_job_request_v3_signature(self) -> None:
        function = _native.ams_mel_rf_virtual_aperture_submit_job_v3
        self.assertEqual(function.argtypes, [
            _native.RfVaHandle, ctypes.POINTER(_native.RfJobRequestConfigV3),
            ctypes.POINTER(_native.RfJobRequestHandle), _native.CharPointer,
            ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)])
        self.assertIs(function.restype, ctypes.c_int32)
        import ams_mel
        for name in ("ams_mel_rf_virtual_aperture_submit_job_v3", "RfJobRequestConfigV3",
                     "RfUtcTimeV1", "RfRxElementGroupConfigV3", "RfRxElementGroupConfigSpanV3",
                     "RfPointingV1", "RfPointingSpanV1", "RfVector3V1", "RfAzElV1",
                     "RfEcefPointingV1", "RfLlaPointingV1", "RfPointingKind"):
            self.assertNotIn(name, ams_mel.__all__)
        self.assertEqual([_native.RF_POINTING_ECEF, _native.RF_POINTING_LLA,
                          _native.RF_POINTING_PLATFORM_RELATIVE, _native.RF_POINTING_FACE_RELATIVE,
                          _native.RF_POINTING_BASELINE_RELATIVE], list(range(5)))

    def test_private_job_request_v4_signature(self) -> None:
        function = _native.ams_mel_rf_virtual_aperture_submit_job_v4
        self.assertEqual(function.argtypes, [
            _native.RfVaHandle, ctypes.POINTER(_native.RfJobRequestConfigV4),
            ctypes.POINTER(_native.RfJobRequestHandle), _native.CharPointer,
            ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)])
        self.assertIs(function.restype, ctypes.c_int32)
        import ams_mel
        for name in ("ams_mel_rf_virtual_aperture_submit_job_v4", "RfJobRequestConfigV4",
                     "RfUtcTimeV1", "RfTxElementGroupConfigV1", "RfJobElementGroupConfigV4", "RfJobElementGroupConfigSpanV4",
                     "RfPointingV1", "RfPointingSpanV1", "RfVector3V1", "RfAzElV1",
                     "RfEcefPointingV1", "RfLlaPointingV1", "RfPointingKind"):
            self.assertNotIn(name, ams_mel.__all__)

    def test_private_transmit_power_signatures(self) -> None:
        diagnostic = [_native.CharPointer, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
        va, u64, u32, f64 = _native.RfVaHandle, ctypes.c_uint64, ctypes.c_uint32, ctypes.c_double
        output = ctypes.POINTER(f64)
        expected = {
            "ams_mel_rf_virtual_aperture_get_tx_radiated_power": [va, u64, u32, f64, u64, f64, f64, f64, u32, output],
            "ams_mel_rf_virtual_aperture_get_tx_peak_radiated_power": [va, u64, u32, f64, f64, u32, output],
            "ams_mel_rf_virtual_aperture_get_tx_aperture_gain": [va, u64, u32, u64, f64, f64, f64, u32, output],
            "ams_mel_rf_virtual_aperture_get_max_tx_attenuation": [va, u64, u32, u32, output],
        }
        import ams_mel
        for name, prefix in expected.items():
            function = getattr(_native, name)
            self.assertEqual(function.argtypes, [*prefix, *diagnostic])
            self.assertIs(function.restype, ctypes.c_int32)
            self.assertNotIn(name, ams_mel.__all__)

    def test_private_va_data_pipe_signatures(self) -> None:
        diagnostic = [_native.CharPointer, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
        owner = _native.RfVaDataPipeConnectionsSnapshotHandle
        expected = {
            "ams_mel_rf_virtual_aperture_get_data_pipes": [_native.RfVaHandle, ctypes.POINTER(owner)],
            "ams_mel_rf_va_data_pipe_connections_snapshot_view": [owner, ctypes.POINTER(ctypes.POINTER(_native.RfVaDataPipeConnectionsSnapshotV1))],
            "ams_mel_rf_va_data_pipe_connections_snapshot_close": [ctypes.POINTER(owner)],
            "ams_mel_rf_virtual_aperture_associate_data_pipe_endpoint": [_native.RfVaHandle, _native.StringViewV1, _native.StringViewV1, ctypes.c_uint64, ctypes.POINTER(ctypes.c_uint32)],
            "ams_mel_rf_virtual_aperture_associate_data_pipe_endpoints": [_native.RfVaHandle, _native.StringViewV1, _native.StringViewV1, _native.U64SpanV1, ctypes.POINTER(ctypes.c_uint32)],
        }
        import ams_mel
        for name, prefix in expected.items():
            function = getattr(_native, name)
            self.assertEqual(function.argtypes, [*prefix, *diagnostic])
            self.assertIs(function.restype, ctypes.c_int32)
            self.assertNotIn(name, ams_mel.__all__)
        for name in ("RfVaDataPipeConnectionsSnapshotHandle", "RfVaDataPipeGroupV1",
                     "RfVaDataPipeGroupSpanV1", "RfVaDataPipeConnectionsSnapshotV1"):
            self.assertNotIn(name, ams_mel.__all__)

    def test_private_local_function_signatures(self) -> None:
        diagnostic = [_native.CharPointer, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
        l = _native.RfVaLocalFunctionListHandle
        s = _native.RfVaLocalFunctionStatusHandle
        expected = {
            "ams_mel_rf_virtual_aperture_is_cached_waveform_supported": [_native.RfVaHandle, ctypes.POINTER(ctypes.c_uint32)],
            "ams_mel_rf_virtual_aperture_dynamic_weights_supported": [_native.RfVaHandle, ctypes.POINTER(ctypes.c_uint32)],
            "ams_mel_rf_virtual_aperture_get_local_functions": [_native.RfVaHandle, ctypes.POINTER(l)],
            "ams_mel_rf_va_local_function_list_view": [l, ctypes.POINTER(_native.RfVaLocalFunctionInfoSpanV1)],
            "ams_mel_rf_va_local_function_list_close": [ctypes.POINTER(l)],
            "ams_mel_rf_virtual_aperture_get_local_function_status": [_native.RfVaHandle, ctypes.c_uint32, ctypes.c_uint32, ctypes.POINTER(s)],
            "ams_mel_rf_va_local_function_status_view": [s, ctypes.POINTER(_native.U32SpanV1)],
            "ams_mel_rf_va_local_function_status_close": [ctypes.POINTER(s)],
        }
        import ams_mel
        for name, prefix in expected.items():
            function = getattr(_native, name)
            self.assertEqual(function.argtypes, [*prefix, *diagnostic])
            self.assertIs(function.restype, ctypes.c_int32)
            self.assertNotIn(name, ams_mel.__all__)
        for name in ("RfVaLocalFunctionListHandle", "RfVaLocalFunctionStatusHandle",
                     "RfVaLocalFunctionInfoV1", "RfVaLocalFunctionInfoSpanV1"):
            self.assertNotIn(name, ams_mel.__all__)

    def test_private_element_group_signatures(self) -> None:
        diagnostic = [_native.CharPointer, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
        owner = _native.RfElementGroupSnapshotHandle
        expected = {
            "ams_mel_rf_virtual_aperture_get_element_groups": [_native.RfVaHandle, ctypes.POINTER(_native.RfElementGroupSnapshotOptionsV1), ctypes.POINTER(owner)],
            "ams_mel_rf_element_group_snapshot_view": [owner, ctypes.POINTER(ctypes.POINTER(_native.RfElementGroupSnapshotV1))],
            "ams_mel_rf_element_group_snapshot_close": [ctypes.POINTER(owner)],
        }
        import ams_mel
        for name, prefix in expected.items():
            function = getattr(_native, name)
            self.assertEqual(function.argtypes, [*prefix, *diagnostic])
            self.assertIs(function.restype, ctypes.c_int32)
            self.assertNotIn(name, ams_mel.__all__)
        self.assertEqual([_native.RF_ELEMENT_GROUP_MODE_RX, _native.RF_ELEMENT_GROUP_MODE_TX], [0, 1])
        for name in ("RfElementGroupSnapshotHandle", "RfElementGroupMode",
                     "RfElementGroupSnapshotOptionsV1", "RfDataPipeInfoV1",
                     "RfDataPipeInfoSpanV1", "RfElementGroupDescriptorV1",
                     "RfElementGroupDescriptorSpanV1", "RfElementGroupSnapshotV1"):
            self.assertNotIn(name, ams_mel.__all__)

    def test_private_va_notification_signatures(self) -> None:
        diagnostic = [_native.CharPointer, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
        s = _native.RfVaSubscriptionHandle
        expected = {
            "ams_mel_rf_va_status_subscription_open": [_native.RfVaHandle, ctypes.POINTER(s)],
            "ams_mel_rf_va_status_subscription_wait": [s, ctypes.c_uint32],
            "ams_mel_rf_va_status_subscription_get_statistics": [s, ctypes.POINTER(_native.RfVaSubscriptionStatisticsV1)],
            "ams_mel_rf_va_status_subscription_unsubscribe": [_native.RfVaHandle, s],
            "ams_mel_rf_va_status_subscription_close": [ctypes.POINTER(s)],
        }
        import ams_mel
        for name, prefix in expected.items():
            function = getattr(_native, name)
            self.assertEqual(function.argtypes, [*prefix, *diagnostic])
            self.assertIs(function.restype, ctypes.c_int32)
            self.assertNotIn(name, ams_mel.__all__)
        for name in ("RfVaSubscriptionHandle", "RfVaSubscriptionStatisticsV1"):
            self.assertNotIn(name, ams_mel.__all__)

    def test_private_va_query_signatures(self) -> None:
        diagnostic = [_native.CharPointer, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
        va = _native.RfVaHandle
        owner = ctypes.POINTER(_native.RfVaInstanceListHandle)
        report = ctypes.POINTER(_native.RfVaInstanceStatusReportHandle)
        scalar = ctypes.POINTER(ctypes.c_uint32)
        expected = {
            "ams_mel_rf_virtual_aperture_get_id": [va, scalar],
            "ams_mel_rf_virtual_aperture_get_status": [va, scalar],
            "ams_mel_rf_virtual_aperture_get_instance_status": [va, ctypes.c_uint32, scalar],
            "ams_mel_rf_virtual_aperture_get_all_instances": [va, owner],
            "ams_mel_rf_virtual_aperture_get_instances": [va, ctypes.c_uint32, owner],
            "ams_mel_rf_va_instance_list_view": [_native.RfVaInstanceListHandle, ctypes.POINTER(_native.U32SpanV1)],
            "ams_mel_rf_va_instance_list_close": [owner],
            "ams_mel_rf_virtual_aperture_get_instance_status_report": [va, ctypes.c_uint32, report],
            "ams_mel_rf_va_instance_status_report_view": [_native.RfVaInstanceStatusReportHandle, ctypes.POINTER(ctypes.POINTER(_native.RfVaInstanceStatusReportV1))],
            "ams_mel_rf_va_instance_status_report_close": [report],
        }
        import ams_mel
        for name, prefix in expected.items():
            function = getattr(_native, name)
            self.assertEqual(function.argtypes, [*prefix, *diagnostic], name)
            self.assertIs(function.restype, ctypes.c_int32)
            self.assertNotIn(name, ams_mel.__all__)
        for name in ("RfVaInstanceListHandle", "RfVaInstanceStatusReportHandle",
                     "RfVirtualApertureStatus", "RfVaLocalFunctionStatusV1",
                     "RfVaLocalFunctionStatusSpanV1", "RfVaInstanceStatusReportV1"):
            self.assertNotIn(name, ams_mel.__all__)
        self.assertEqual([_native.RF_VA_STATUS_NONE, _native.RF_VA_STATUS_OPERATIONAL,
                          _native.RF_VA_STATUS_DEGRADED, _native.RF_VA_STATUS_FAILED], [0, 1, 2, 3])

    def test_private_job_extension_signature(self) -> None:
        diagnostic = [ctypes.POINTER(ctypes.c_char), ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
        self.assertEqual(_native.ams_mel_rf_job_extend_event.argtypes,
                         [_native.RfJobHandle, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_int64, *diagnostic])
        self.assertIs(_native.ams_mel_rf_job_extend_event.restype, ctypes.c_int32)

    def test_private_interval_status_signatures(self) -> None:
        diagnostic = [ctypes.POINTER(ctypes.c_char), ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
        self.assertEqual(_native.ams_mel_rf_job_interval_status_open.argtypes, [_native.RfJobHandle, ctypes.POINTER(_native.RfJobIntervalStatusOptionsV1), ctypes.POINTER(_native.RfJobIntervalStatusHandle), *diagnostic])
        self.assertIs(_native.ams_mel_rf_job_interval_status_open.restype, ctypes.c_int32)
        self.assertEqual(_native.ams_mel_rf_job_interval_status_receive.argtypes, [_native.RfJobIntervalStatusHandle, ctypes.c_uint32, ctypes.POINTER(_native.RfJobIntervalStatusEventHandle), *diagnostic])
        self.assertIs(_native.ams_mel_rf_job_interval_status_receive.restype, ctypes.c_int32)
        self.assertEqual(_native.ams_mel_rf_job_interval_status_get_counters.argtypes, [_native.RfJobIntervalStatusHandle, ctypes.POINTER(_native.RfJobIntervalStatusCountersV1), *diagnostic])
        self.assertIs(_native.ams_mel_rf_job_interval_status_get_counters.restype, ctypes.c_int32)
        self.assertEqual(_native.ams_mel_rf_job_interval_status_close.argtypes, [ctypes.POINTER(_native.RfJobIntervalStatusHandle), *diagnostic])
        self.assertIs(_native.ams_mel_rf_job_interval_status_close.restype, ctypes.c_int32)
        self.assertEqual(_native.ams_mel_rf_job_interval_status_event_view.argtypes, [_native.RfJobIntervalStatusEventHandle, ctypes.POINTER(ctypes.POINTER(_native.RfJobIntervalStatusV1)), *diagnostic])
        self.assertIs(_native.ams_mel_rf_job_interval_status_event_view.restype, ctypes.c_int32)
        self.assertEqual(_native.ams_mel_rf_job_interval_status_event_close.argtypes, [ctypes.POINTER(_native.RfJobIntervalStatusEventHandle), *diagnostic])
        self.assertIs(_native.ams_mel_rf_job_interval_status_event_close.restype, ctypes.c_int32)
        self.assertEqual(_native.ams_mel_rf_job_add_rx_intervals_v2.argtypes, [_native.RfJobHandle, _native.RfJobIntervalConfigSpanV2, *diagnostic])
        self.assertIs(_native.ams_mel_rf_job_add_rx_intervals_v2.restype, ctypes.c_int32)

    def test_private_tx_power_mode_signatures(self) -> None:
        diagnostic = [ctypes.POINTER(ctypes.c_char), ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
        owner = ctypes.POINTER(_native.RfTxPowerModeSnapshotHandle)
        self.assertEqual(_native.ams_mel_rf_data_get_tx_power_modes.argtypes,
                         [_native.RfDataHandle, ctypes.c_uint32, owner, *diagnostic])
        self.assertEqual(_native.ams_mel_rf_data_get_tx_power_mode.argtypes,
                         [_native.RfDataHandle, ctypes.c_uint32, ctypes.c_uint32, owner, *diagnostic])
        self.assertEqual(_native.ams_mel_rf_tx_power_mode_snapshot_view.argtypes,
                         [_native.RfTxPowerModeSnapshotHandle, ctypes.POINTER(_native.RfTxPowerModeSpanV1), *diagnostic])
        self.assertEqual(_native.ams_mel_rf_tx_power_mode_snapshot_close.argtypes, [owner, *diagnostic])
        for operation in (_native.ams_mel_rf_data_get_tx_power_modes, _native.ams_mel_rf_data_get_tx_power_mode,
                          _native.ams_mel_rf_tx_power_mode_snapshot_view, _native.ams_mel_rf_tx_power_mode_snapshot_close):
            self.assertIs(operation.restype, ctypes.c_int32)

    def test_private_physical_data_signatures(self) -> None:
        self.assertEqual(_native.ams_mel_rf_data_get_physical_data.argtypes,
                         [_native.RfDataHandle, ctypes.c_uint32,
                          ctypes.POINTER(_native.RfPhysicalDataHandle), ctypes.POINTER(ctypes.c_char),
                          ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)])
        self.assertEqual(_native.ams_mel_rf_physical_data_view.argtypes,
                         [_native.RfPhysicalDataHandle,
                          ctypes.POINTER(ctypes.POINTER(_native.RfPhysicalDataV1)), ctypes.POINTER(ctypes.c_char),
                          ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)])
        self.assertEqual(_native.ams_mel_rf_physical_data_close.argtypes,
                         [ctypes.POINTER(_native.RfPhysicalDataHandle), ctypes.POINTER(ctypes.c_char),
                          ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)])
        for operation in (_native.ams_mel_rf_data_get_physical_data,
                          _native.ams_mel_rf_physical_data_view,
                          _native.ams_mel_rf_physical_data_close):
            self.assertEqual(operation.restype, ctypes.c_int32)

    def test_private_rf_admin_signatures_are_exact(self) -> None:
        diagnostic = [_native.CharPointer, ctypes.c_size_t, _native.SizePointer]
        handle = _native.RfAdminHandle
        expected = {
            "ams_mel_rf_admin_get_provider_version": [
                handle, ctypes.POINTER(_native.ProviderVersionV1)
            ],
            "ams_mel_rf_admin_open": [ctypes.c_char_p, ctypes.c_char_p,
                                        ctypes.POINTER(handle)],
            "ams_mel_rf_admin_command_state": [handle, ctypes.c_uint32,
                                                 ctypes.POINTER(ctypes.c_uint32)],
            "ams_mel_rf_admin_close": [ctypes.POINTER(handle)],
        }
        for name, prefix in expected.items():
            function = getattr(_native, name)
            self.assertEqual(function.argtypes, [*prefix, *diagnostic], name)
            self.assertIs(function.restype, ctypes.c_int32)

    def test_private_rf_c2_signatures_are_exact(self) -> None:
        diagnostic = [_native.CharPointer, ctypes.c_size_t, _native.SizePointer]
        handle = _native.RfC2Handle
        expected = {
            "ams_mel_rf_c2_get_provider_version": [
                handle, ctypes.POINTER(_native.ProviderVersionV1)
            ],
            "ams_mel_rf_c2_open": [ctypes.c_char_p, ctypes.c_char_p,
                                    ctypes.POINTER(handle)],
            "ams_mel_rf_c2_close": [ctypes.POINTER(handle)],
        }
        for name, prefix in expected.items():
            function = getattr(_native, name)
            self.assertEqual(function.argtypes, [*prefix, *diagnostic], name)
            self.assertIs(function.restype, ctypes.c_int32)

    def test_private_rf_va_signatures_are_exact(self) -> None:
        diagnostic = [_native.CharPointer, ctypes.c_size_t, _native.SizePointer]
        request = _native.RfVaRequestHandle
        va = _native.RfVaHandle
        expected = {
            "ams_mel_rf_c2_submit_virtual_aperture": [_native.RfC2Handle,
                ctypes.POINTER(_native.RfVaConfigV1), ctypes.POINTER(request)],
            "ams_mel_rf_virtual_aperture_request_wait": [request, ctypes.c_uint32,
                ctypes.POINTER(_native.RfVaResultV1)],
            "ams_mel_rf_virtual_aperture_request_claim": [request, ctypes.POINTER(va)],
            "ams_mel_rf_virtual_aperture_request_close": [ctypes.POINTER(request)],
            "ams_mel_rf_virtual_aperture_view": [va, ctypes.POINTER(ctypes.POINTER(_native.RfVaInfoV1))],
            "ams_mel_rf_virtual_aperture_close": [ctypes.POINTER(va)],
        }
        for name, prefix in expected.items():
            function = getattr(_native, name)
            self.assertEqual(function.argtypes, [*prefix, *diagnostic], name)
            self.assertIs(function.restype, ctypes.c_int32)

    def test_private_rf_job_signatures_are_exact(self) -> None:
        diagnostic = [_native.CharPointer, ctypes.c_size_t, _native.SizePointer]
        request, job = _native.RfJobRequestHandle, _native.RfJobHandle
        expected = {
            "ams_mel_rf_virtual_aperture_submit_job": [_native.RfVaHandle,
                ctypes.POINTER(_native.RfJobRequestConfigV1), ctypes.POINTER(request)],
            "ams_mel_rf_job_request_wait": [request, ctypes.c_uint32,
                ctypes.POINTER(_native.RfJobResultV1)],
            "ams_mel_rf_job_request_claim": [request, ctypes.POINTER(job)],
            "ams_mel_rf_job_request_close": [ctypes.POINTER(request)],
            "ams_mel_rf_job_view": [job, ctypes.POINTER(ctypes.POINTER(_native.RfJobInfoV1))],
            "ams_mel_rf_job_add_rx_intervals": [job, _native.RfJobIntervalConfigSpanV1],
            "ams_mel_rf_job_flush": [job],
            "ams_mel_rf_job_cancel_remaining_intervals": [job],
            "ams_mel_rf_job_finalize": [job],
            "ams_mel_rf_job_wait_status": [job, ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32)],
            "ams_mel_rf_job_cancel": [job, ctypes.POINTER(_native.RfJobCancelResultV1)],
            "ams_mel_rf_job_close": [ctypes.POINTER(job)],
        }
        for name, prefix in expected.items():
            function = getattr(_native, name)
            self.assertEqual(function.argtypes, [*prefix, *diagnostic], name)
            self.assertIs(function.restype, ctypes.c_int32)

    def test_private_rf_data_signatures_are_exact(self) -> None:
        """Task 033B: private raw ctypes shapes of the six RF DataMEL exports."""
        diagnostic = [
            _native.CharPointer, ctypes.c_size_t, _native.SizePointer
        ]
        data = _native.RfDataHandle
        info = _native.RfMfaInfoHandle
        expected = {
            "ams_mel_rf_data_open": [
                ctypes.c_char_p, ctypes.c_char_p, ctypes.POINTER(data)
            ],
            "ams_mel_rf_data_get_provider_version": [
                data, ctypes.POINTER(_native.ProviderVersionV1)
            ],
            "ams_mel_rf_data_get_mfa_info": [data, ctypes.POINTER(info)],
            "ams_mel_rf_data_quantize_duration": [
                data, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)
            ],
            "ams_mel_rf_mfa_info_view": [
                info, ctypes.POINTER(ctypes.POINTER(_native.RfMfaInfoV1))
            ],
            "ams_mel_rf_mfa_info_close": [ctypes.POINTER(info)],
            "ams_mel_rf_data_close": [ctypes.POINTER(data)],
        }
        for name, prefix in expected.items():
            function = getattr(_native, name)
            self.assertEqual(function.argtypes, [*prefix, *diagnostic], name)
            self.assertIs(function.restype, ctypes.c_int32)
        self.assertEqual(
            [
                getattr(_native, f"AMS_MEL_RF_JOB_DATA_FORMAT_{suffix}")
                for suffix in (
                    "DIRECT_INT8", "DIRECT_INT16", "COMPLEX_INT8", "COMPLEX_INT16",
                    "AMS_VITA_SMALL", "AMS_VITA_MEDIUM", "AMS_VITA_LARGE",
                    "AMS_VITA_EXTRA_LARGE", "PDW_TYPE1", "PDW_TYPE2", "PDW_TYPE3",
                    "LF_TYPE1", "LF_TYPE2", "LF_TYPE3",
                )
            ],
            list(range(14)),
        )

    def test_private_rf_product_rx_signatures_are_exact(self) -> None:
        """Task 033D: private raw ctypes shapes of the nine ProductRx exports."""
        diagnostic = [
            _native.CharPointer, ctypes.c_size_t, _native.SizePointer
        ]
        data = _native.RfDataHandle
        request = _native.RfProductRxRequestHandle
        endpoint = _native.RfProductRxHandle
        event = _native.RfProductRxEventHandle
        expected = {
            "ams_mel_rf_data_submit_product_rx": [
                data, ctypes.POINTER(_native.RfProductRxConfigV1), ctypes.POINTER(request)
            ],
            "ams_mel_rf_product_rx_request_wait": [
                request, ctypes.c_uint32, ctypes.POINTER(_native.RfProductRxRequestResultV1)
            ],
            "ams_mel_rf_product_rx_request_claim": [
                request, ctypes.POINTER(endpoint), ctypes.POINTER(_native.RfProductRxInfoV1)
            ],
            "ams_mel_rf_product_rx_request_close": [ctypes.POINTER(request)],
            "ams_mel_rf_product_rx_receive": [
                endpoint, ctypes.c_uint32, ctypes.POINTER(event)
            ],
            "ams_mel_rf_product_rx_get_counters": [
                endpoint, ctypes.POINTER(_native.RfProductRxCountersV1)
            ],
            "ams_mel_rf_product_rx_close": [ctypes.POINTER(endpoint)],
            "ams_mel_rf_product_rx_event_view": [
                event, ctypes.POINTER(ctypes.POINTER(_native.RfProductRxEventV1))
            ],
            "ams_mel_rf_product_rx_event_close": [ctypes.POINTER(event)],
        }
        for name, prefix in expected.items():
            function = getattr(_native, name)
            self.assertEqual(function.argtypes, [*prefix, *diagnostic], name)
            self.assertIs(function.restype, ctypes.c_int32)

    def test_private_rf_product_rx_null_preconditions(self) -> None:
        request = _native.RfProductRxRequestHandle()
        endpoint = _native.RfProductRxHandle()
        event = _native.RfProductRxEventHandle()
        config = _native.RfProductRxConfigV1(
            _native.AMS_MEL_RF_JOB_DATA_FORMAT_COMPLEX_INT16, 4096, 4, 64
        )
        self.assertEqual(
            _native.ams_mel_rf_data_submit_product_rx(
                None, ctypes.byref(config), ctypes.byref(request), None, 0, None
            ),
            _native.AMS_MEL_INVALID_ARGUMENT,
        )
        self.assertIsNone(request.value)
        self.assertEqual(
            _native.ams_mel_rf_product_rx_receive(None, 0, ctypes.byref(event), None, 0, None),
            _native.AMS_MEL_INVALID_ARGUMENT,
        )
        self.assertIsNone(event.value)
        for close in (
            (_native.ams_mel_rf_product_rx_request_close, request),
            (_native.ams_mel_rf_product_rx_close, endpoint),
            (_native.ams_mel_rf_product_rx_event_close, event),
        ):
            self.assertEqual(close[0](ctypes.byref(close[1]), None, 0, None), _native.AMS_MEL_OK)

    def test_private_rf_data_null_preconditions(self) -> None:
        data = _native.RfDataHandle()
        info = _native.RfMfaInfoHandle()
        self.assertEqual(
            _native.ams_mel_rf_data_open(None, b"", ctypes.byref(data), None, 0, None),
            _native.AMS_MEL_INVALID_ARGUMENT,
        )
        self.assertIsNone(data.value)
        self.assertEqual(
            _native.ams_mel_rf_data_get_mfa_info(None, ctypes.byref(info), None, 0, None),
            _native.AMS_MEL_INVALID_ARGUMENT,
        )
        self.assertIsNone(info.value)
        self.assertEqual(
            _native.ams_mel_rf_mfa_info_close(ctypes.byref(info), None, 0, None),
            _native.AMS_MEL_OK,
        )
        self.assertEqual(
            _native.ams_mel_rf_data_close(ctypes.byref(data), None, 0, None),
            _native.AMS_MEL_OK,
        )

    def test_ctypes_declarations_match_compiled_rf_header(self) -> None:
        actual = abi_support.compiled_probe(self, "abi_probe_rf.c")
        expected = []
        for handle in (_native.RfAdminHandle, _native.RfC2Handle,
                       _native.RfVaRequestHandle, _native.RfVaHandle):
            expected.extend([ctypes.sizeof(handle), ctypes.alignment(handle)])
        expected.extend(self._layout(_native.RfVaConfigV1, 'va_definition_id', 'priority',
                                     'local_function_info', 'va_definition_file_info', 'capability_ids'))
        expected.extend(self._layout(_native.RfVaResultV1, 'error_code'))
        expected.extend(self._layout(_native.RfVaInfoV1, 'va_instance_ids', 'element_group_labels',
                                     'is_single_group'))
        expected.extend([
            ctypes.sizeof(_native.RfVirtualApertureStatus),
            ctypes.alignment(_native.RfVirtualApertureStatus),
        ])
        for handle in (_native.RfVaInstanceListHandle, _native.RfVaInstanceStatusReportHandle):
            expected.extend([ctypes.sizeof(handle), ctypes.alignment(handle)])
        expected.extend(self._layout(_native.RfVaLocalFunctionStatusV1, 'local_function_type_id', 'statuses'))
        expected.extend(self._layout(_native.RfVaLocalFunctionStatusSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfVaInstanceStatusReportV1, 'va_instance_id', 'status', 'local_functions'))
        for handle in (_native.RfJobRequestHandle, _native.RfJobHandle):
            expected.extend([ctypes.sizeof(handle), ctypes.alignment(handle)])
        expected.extend(self._layout(_native.RfRxElementGroupConfigV1,
                                     'label', 'desired_duty_factor', 'expected_center_frequencies',
                                     'endpoint_ids', 'data_pipe_label'))
        expected.extend(self._layout(_native.RfJobRequestConfigV1,
                                     'request_id', 'priority', 'precedence_within_priority',
                                     'is_interruptable', 'instance_selection', 'rx_group'))
        expected.extend(self._layout(_native.RfUtcTimeV1, 'seconds', 'fractional_femtoseconds'))
        expected.extend(self._layout(_native.RfRxDataPipeEndpointConfigV1, 'data_pipe_label', 'endpoint_ids'))
        expected.extend(self._layout(_native.RfRxDataPipeEndpointConfigSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfRxElementGroupConfigV2, 'label', 'desired_duty_factor', 'expected_center_frequencies', 'data_pipe_endpoint_configs'))
        expected.extend(self._layout(_native.RfRxElementGroupConfigSpanV2, 'data', 'size'))
        expected.extend(self._layout(_native.RfJobRequestConfigV2, 'request_id', 'priority', 'precedence_within_priority', 'is_interruptable', 'instance_selection', 'rx_groups', 'min_start_time', 'max_complete_time', 'duration_femtoseconds', 'capability_id', 'activity_id', 'tx_power_mode_ids', 'lookahead_femtoseconds'))
        expected.extend([
            ctypes.sizeof(_native.RfPointingKind),
            ctypes.alignment(_native.RfPointingKind),
            _native.RF_POINTING_ECEF,
            _native.RF_POINTING_LLA,
            _native.RF_POINTING_PLATFORM_RELATIVE,
            _native.RF_POINTING_FACE_RELATIVE,
            _native.RF_POINTING_BASELINE_RELATIVE,
        ])
        expected.extend(self._layout(_native.RfVector3V1, 'x', 'y', 'z'))
        expected.extend(self._layout(_native.RfAzElV1, 'azimuth_rad', 'elevation_rad'))
        expected.extend(self._layout(_native.RfEcefPointingV1, 'location_m', 'velocity_mps', 'time_of_validity'))
        expected.extend(self._layout(_native.RfLlaPointingV1, 'latitude_rad', 'longitude_rad', 'altitude_m', 'velocity_north_mps', 'velocity_east_mps', 'velocity_down_mps', 'time_of_validity'))
        expected.extend(self._layout(_native.RfPointingV1, 'kind', 'ecef', 'lla', 'platform_relative', 'face_relative', 'baseline_relative_conic_rad'))
        expected.extend(self._layout(_native.RfPointingSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfRxElementGroupConfigV3, 'group', 'expected_pointing_angles'))
        expected.extend(self._layout(_native.RfRxElementGroupConfigSpanV3, 'data', 'size'))
        expected.extend(self._layout(_native.RfJobRequestConfigV3, 'request_id', 'priority', 'precedence_within_priority', 'is_interruptable', 'instance_selection', 'rx_groups', 'min_start_time', 'max_complete_time', 'duration_femtoseconds', 'capability_id', 'activity_id', 'tx_power_mode_ids', 'lookahead_femtoseconds', 'has_estimated_stab_point', 'estimated_stab_point'))
        expected.extend(self._layout(_native.RfTxElementGroupConfigV1, 'label', 'tx_power_level', 'desired_duty_factor', 'expected_center_frequencies'))
        expected.extend(self._layout(_native.RfJobElementGroupConfigV4, 'mode', 'rx', 'tx'))
        expected.extend(self._layout(_native.RfJobElementGroupConfigSpanV4, 'data', 'size'))
        expected.extend(self._layout(_native.RfJobRequestConfigV4, 'request_id', 'priority', 'precedence_within_priority', 'is_interruptable', 'instance_selection', 'element_groups', 'min_start_time', 'max_complete_time', 'duration_femtoseconds', 'capability_id', 'activity_id', 'tx_power_mode_ids', 'lookahead_femtoseconds', 'has_estimated_stab_point', 'estimated_stab_point'))
        expected.extend(self._layout(_native.RfJobResultV1, 'error_code'))
        expected.extend(self._layout(_native.RfJobInfoV1,
                                     'actual_start_seconds', 'actual_start_femtoseconds',
                                     'total_job_duration_femtoseconds', 'va_instance_id',
                                     'va_definition_id', 'job_details_id', 'job_request_id',
                                     'lookahead_femtoseconds', 'rx_stream_ids'))
        expected.extend([ctypes.sizeof(ctypes.c_uint32), ctypes.alignment(ctypes.c_uint32)] * 2)
        expected.extend(range(6))
        expected.append(_native.AMS_MEL_RF_CANCEL_ERROR_NONE)
        expected.append(_native.AMS_MEL_RF_JOB_INTERVAL_CONTINUE_FROM_PREVIOUS_FS)
        expected.extend(self._layout(_native.RfReceiveEventConfigV1, 'event_id', 'element_group_label', 'start_femtoseconds', 'duration_femtoseconds', 'center_frequency_hz', 'sample_frequency_hz', 'agc_processing_iterations', 'ignored_post_agc_iterations', 'max_extension_femtoseconds'))
        expected.extend(self._layout(_native.RfReceiveEventConfigSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfJobIntervalConfigV1, 'interval_start_femtoseconds', 'interval_id', 'interval_starting_gap_femtoseconds', 'sequence_duration_femtoseconds', 'sequence_repeat_count', 'calibration_duration_femtoseconds', 'interval_ending_gap_femtoseconds', 'phase_coherence_with_prior', 'iterations_per_signal', 'max_data_rate_bps', 'max_sample_rate_hz', 'job_details_id', 'receive_events'))
        expected.extend(self._layout(_native.RfJobIntervalConfigSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfJobCancelResultV1, 'cancelled', 'error_code'))
        for handle in (ctypes.c_uint32, _native.RfDataHandle, _native.RfMfaInfoHandle,
                       ctypes.c_uint32):
            expected.extend([ctypes.sizeof(handle), ctypes.alignment(handle)])
        expected.extend(range(14))
        expected.extend(self._layout(_native.RfFrequencyRangeV1, 'min_hz', 'max_hz'))
        expected.extend(self._layout(_native.RfFrequencyRangeSpanV1, 'data', 'size'))
        expected.extend(
            self._layout(
                _native.RfFaceInfoV1,
                'face_id',
                'supports_receive',
                'supports_transmit',
                'requires_endpoint_association',
                'agc_processing_time_fs',
                'min_job_request_lead_time_fs',
                'max_job_request_lead_time_fs',
                'min_job_detail_lead_time_fs',
                'tx_rx_switching_time_fs',
                'rx_tx_switching_time_fs',
                'tx_tx_switching_time_fs',
                'rx_rx_switching_time_fs',
                'rx_frequency_ranges',
                'tx_frequency_ranges',
                'sample_frequency_ranges',
            )
        )
        expected.extend(self._layout(_native.RfFaceInfoSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfEulerV1, 'roll_rad', 'pitch_rad', 'yaw_rad'))
        expected.extend(self._layout(_native.RfComponentLocationV1, 'offset_x_m', 'offset_y_m', 'offset_z_m', 'key', 'system_name'))
        expected.extend(self._layout(_native.RfPhysicalDataV1, 'antenna_height_m', 'antenna_width_m', 'lattice_angle_rad', 'location', 'orientation', 'boresight'))
        expected.extend(self._layout(_native.RfTxPowerModeV1, 'tx_power_mode_id', 'is_linear_operation', 'tx_power_level', 'tx_frequency_ranges', 'max_tx_duty_factor', 'max_tx_pulse_width_ns', 'max_tx_atten', 'tx_atten_step_size'))
        expected.extend(self._layout(_native.RfTxPowerModeSpanV1, 'data', 'size'))
        expected.extend(
            self._layout(
                _native.RfMfaInfoV1,
                'reported_num_faces',
                'contains_open_additions',
                'scheduler_resolution_fs',
                'max_user_defined_context_bytes',
                'supported_data_formats',
                'faces',
            )
        )
        for handle in (
            _native.RfProductRxRequestHandle,
            _native.RfProductRxHandle,
            _native.RfProductRxEventHandle,
        ):
            expected.extend([ctypes.sizeof(handle), ctypes.alignment(handle)])
        expected.extend(
            self._layout(
                _native.RfProductRxConfigV1,
                'data_format',
                'region_size_bytes',
                'queue_capacity',
                'max_samples_per_event',
            )
        )
        expected.extend(self._layout(_native.RfComplexI16V1, 'real', 'imag'))
        expected.extend(self._layout(_native.RfComplexI16SpanV1, 'data', 'size'))
        expected.extend(
            self._layout(
                _native.RfProductRxMetadataV1,
                'mel_protocol_version_id',
                'va_definition_id',
                'va_instance_id',
                'job_details_id',
                'job_interval_id',
                'lf_type_id',
                'lf_instance_id',
                'phase_coherence_with_prior',
                'first_rx_event_start_s',
                'first_rx_event_start_fs',
                'rx_stream_ids',
            )
        )
        expected.extend(
            self._layout(
                _native.RfProductRxEventV1, 'endpoint_id', 'data_format', 'samples', 'metadata'
            )
        )
        expected.extend(
            self._layout(_native.RfProductRxInfoV1, 'endpoint_id', 'assigned_data_format')
        )
        expected.extend(self._layout(_native.RfProductRxRequestResultV1, 'error_code'))
        expected.extend(
            self._layout(
                _native.RfProductRxCountersV1,
                'callbacks_received',
                'products_queued',
                'products_dropped_queue_full',
                'malformed_or_unsupported',
                'allocation_failures',
                'callbacks_after_close',
            )
        )
        expected.extend(self._layout(_native.RfJobIntervalConfigV2, 'interval', 'status_enable'))
        expected.extend(self._layout(_native.RfJobIntervalConfigSpanV2, 'data', 'size'))
        expected.extend(self._layout(_native.RfReceiveEventConfigV2, 'event', 'stab_point_index', 'applicable_rx_element_groups'))
        expected.extend(self._layout(_native.RfReceiveEventConfigSpanV2, 'data', 'size'))
        expected.extend(self._layout(_native.RfJobIntervalConfigV3, 'interval_start_femtoseconds', 'interval_id', 'interval_starting_gap_femtoseconds', 'sequence_duration_femtoseconds', 'sequence_repeat_count', 'calibration_duration_femtoseconds', 'interval_ending_gap_femtoseconds', 'phase_coherence_with_prior', 'iterations_per_signal', 'max_data_rate_bps', 'max_sample_rate_hz', 'job_details_id', 'status_enable', 'stab_points', 'receive_events'))
        expected.extend(self._layout(_native.RfJobIntervalConfigSpanV3, 'data', 'size'))
        expected.extend(self._layout(_native.RfStokesVectorV1, 's0', 's1', 's2', 's3'))
        expected.extend(self._layout(_native.RfStokesVectorSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfReceiveEventConfigV3, 'event', 'polarization', 'polarization_beam_steer_correction', 'phase_offset_rad', 'execution_type', 'termination_type', 'allow_delay_start', 'iteration_hold_count', 'iteration_termination_count', 'channelization_enabled'))
        expected.extend(self._layout(_native.RfReceiveEventConfigSpanV3, 'data', 'size'))
        expected.extend(self._layout(_native.RfJobIntervalConfigV4, 'interval_start_femtoseconds', 'interval_id', 'interval_starting_gap_femtoseconds', 'sequence_duration_femtoseconds', 'sequence_repeat_count', 'calibration_duration_femtoseconds', 'interval_ending_gap_femtoseconds', 'phase_coherence_with_prior', 'iterations_per_signal', 'max_data_rate_bps', 'max_sample_rate_hz', 'job_details_id', 'status_enable', 'stab_points', 'receive_events', 'tx_power_mode_id', 'activity_id', 'execution_type'))
        expected.extend(self._layout(_native.RfJobIntervalConfigSpanV4, 'data', 'size'))
        expected.extend(self._layout(_native.RfPulseMOfNV1, 'm', 'n'))
        expected.extend(self._layout(_native.RfPulseThresholdV1, 'leading_edge_db', 'trailing_edge_db'))
        expected.extend(self._layout(_native.RfPulseThresholdSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfPulseDetectionSettingsV1, 'reference', 'leading_edge_m_of_n', 'trailing_edge_m_of_n', 'min_pulse_width_femtoseconds', 'timetag_amplitude_threshold', 'thresholds'))
        expected.extend(self._layout(_native.RfReceiveEventConfigV4, 'event', 'has_pulse_detection_settings', 'pulse_detection_settings'))
        expected.extend(self._layout(_native.RfReceiveEventConfigSpanV4, 'data', 'size'))
        expected.extend(self._layout(_native.RfJobIntervalConfigV5, 'interval_start_femtoseconds', 'interval_id', 'interval_starting_gap_femtoseconds', 'sequence_duration_femtoseconds', 'sequence_repeat_count', 'calibration_duration_femtoseconds', 'interval_ending_gap_femtoseconds', 'phase_coherence_with_prior', 'iterations_per_signal', 'max_data_rate_bps', 'max_sample_rate_hz', 'job_details_id', 'status_enable', 'stab_points', 'receive_events', 'tx_power_mode_id', 'activity_id', 'execution_type'))
        expected.extend(self._layout(_native.RfJobIntervalConfigSpanV5, 'data', 'size'))
        expected.extend(self._layout(_native.RfJobEventLogEntryV1, 'event_id', 'trigger', 'time_seconds', 'time_fractional_femtoseconds'))
        expected.extend(self._layout(_native.RfJobEventLogSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.RfJobIntervalStatusV1, 'interval_id', 'completion_status', 'event_log', 'activity_id'))
        expected.extend(self._layout(_native.RfJobIntervalStatusOptionsV1, 'queue_capacity', 'max_event_log_entries', 'max_activity_id_bytes'))
        expected.extend(self._layout(_native.RfJobIntervalStatusCountersV1, 'callback_entries', 'events_queued', 'events_delivered', 'queue_full_drops', 'malformed_drops', 'oversize_drops', 'allocation_failures', 'callbacks_after_close'))
        expected.append(_native.AMS_MEL_RF_INTERVAL_STATUS_NEVER)
        expected.append(_native.AMS_MEL_RF_INTERVAL_STATUS_ALWAYS)
        expected.append(_native.AMS_MEL_RF_INTERVAL_STATUS_ON_EXCEPTION)
        expected.append(_native.AMS_MEL_RF_INTERVAL_COMPLETION_NONE)
        expected.append(_native.AMS_MEL_RF_INTERVAL_COMPLETION_READY_FOR_NEXT_JOB_INTERVAL)
        expected.append(_native.AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INTERRUPTED)
        expected.append(_native.AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_TX_EVENT_SPATIAL_DATA)
        expected.append(_native.AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_TX_EVENT_SIGNAL_DATA)
        expected.append(_native.AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_TX_EVENT_TEMPORAL_DATA)
        expected.append(_native.AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_TX_EVENT_IDENTIFIER_DATA)
        expected.append(_native.AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_RX_EVENT_SPATIAL_DATA)
        expected.append(_native.AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_RX_EVENT_SIGNAL_DATA)
        expected.append(_native.AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_RX_EVENT_TEMPORAL_DATA)
        expected.append(_native.AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_RX_EVENT_IDENTIFIER_DATA)
        expected.append(_native.AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_SEQUENCE_TEMPORAL_DATA)
        expected.append(_native.AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_INTERVAL_SPATIAL_DATA)
        expected.append(_native.AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_INTERVAL_EVENT_SIGNAL_DATA)
        expected.append(_native.AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_INTERVAL_EVENT_TEMPORAL_DATA)
        expected.append(_native.AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_INTERVAL_EVENT_IDENTIFIER_DATA)
        expected.append(_native.AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_TEMPORAL_DATA)
        expected.append(_native.AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_IDENTIFIER_DATA)
        expected.append(_native.AMS_MEL_RF_INTERVAL_COMPLETION_COMPLETED)
        expected.append(_native.AMS_MEL_RF_INTERVAL_COMPLETION_CANCELLED)
        expected.append(_native.AMS_MEL_RF_INTERVAL_COMPLETION_LATE_CONTROLS)
        expected.append(_native.AMS_MEL_RF_INTERVAL_COMPLETION_INVALID_CONTROLS)
        expected.append(_native.AMS_MEL_RF_INTERVAL_COMPLETION_ANTENNA_FOV_ERROR)
        expected.append(_native.AMS_MEL_RF_INTERVAL_COMPLETION_TRANSMIT_RF_INHIBITED)
        expected.append(_native.AMS_MEL_RF_INTERVAL_COMPLETION_STARTED)
        expected.append(_native.AMS_MEL_RF_LOG_TRIGGER_NONE)
        expected.append(_native.AMS_MEL_RF_LOG_TRIGGER_EVENT_EXTENDED)
        expected.append(_native.AMS_MEL_RF_LOG_TRIGGER_EVENT_TRIGGERED)
        expected.append(_native.AMS_MEL_RF_LOG_TRIGGER_EVENT_RESUMED)
        expected.append(_native.AMS_MEL_RF_LOG_TRIGGER_EVENT_CANCELLED)
        expected.append(_native.AMS_MEL_RF_LOG_TRIGGER_EVENT_INHIBITED)
        expected.append(_native.AMS_MEL_RF_LOG_TRIGGER_EVENT_DELAYED_START)
        expected.append(_native.AMS_MEL_RF_LOG_TRIGGER_EVENT_TYPE_NOT_SUPPORTED)
        expected.extend([
            ctypes.sizeof(_native.RfVaSubscriptionHandle),
            ctypes.alignment(_native.RfVaSubscriptionHandle),
            *self._layout(_native.RfVaSubscriptionStatisticsV1, 'callback_entries',
                                          'callbacks_coalesced', 'notifications_delivered',
                                          'callbacks_after_stop', 'pending', 'stopped'),
            ctypes.sizeof(_native.RfElementGroupSnapshotHandle),
            ctypes.alignment(_native.RfElementGroupSnapshotHandle),
            ctypes.sizeof(_native.RfElementGroupMode),
            ctypes.alignment(_native.RfElementGroupMode),
            _native.RF_ELEMENT_GROUP_MODE_RX,
            _native.RF_ELEMENT_GROUP_MODE_TX,
            *self._layout(_native.RfElementGroupSnapshotOptionsV1, 'include_data_pipes'),
            *self._layout(_native.RfDataPipeInfoV1, 'lookup_label', 'label', 'associated_endpoint_ids'),
            *self._layout(_native.RfDataPipeInfoSpanV1, 'data', 'size'),
            *self._layout(_native.RfElementGroupDescriptorV1, 'lookup_label', 'label', 'mode', 'max_rf_bandwidth_hz', 'max_sample_rate_samples_per_second', 'max_data_rate_bits_per_second', 'max_duty_factor', 'data_pipes'),
            *self._layout(_native.RfElementGroupDescriptorSpanV1, 'data', 'size'),
            *self._layout(_native.RfElementGroupSnapshotV1, 'data_pipes_included', 'descriptors'),
            ctypes.sizeof(_native.RfVaLocalFunctionListHandle),
            ctypes.alignment(_native.RfVaLocalFunctionListHandle),
            ctypes.sizeof(_native.RfVaLocalFunctionStatusHandle),
            ctypes.alignment(_native.RfVaLocalFunctionStatusHandle),
            *self._layout(_native.RfVaLocalFunctionInfoV1, 'local_function_type_id', 'instance_count'),
            *self._layout(_native.RfVaLocalFunctionInfoSpanV1, 'data', 'size'),
            ctypes.sizeof(_native.RfVaDataPipeConnectionsSnapshotHandle),
            ctypes.alignment(_native.RfVaDataPipeConnectionsSnapshotHandle),
            *self._layout(_native.RfVaDataPipeGroupV1, 'element_group_lookup_label', 'data_pipes'),
            *self._layout(_native.RfVaDataPipeGroupSpanV1, 'data', 'size'),
            *self._layout(_native.RfVaDataPipeConnectionsSnapshotV1, 'groups'),
        ])
        self.assertEqual(actual, expected)

    _layout = staticmethod(abi_support.layout)


if __name__ == "__main__":
    unittest.main()
