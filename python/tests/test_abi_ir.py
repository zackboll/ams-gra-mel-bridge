"""Domain-owned IR ctypes ABI tests.

Changes to IR raw bindings edit only this module, abi_probe_ir.c and
_native_ir.py. The expected inventory and layouts are derived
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
from ams_mel import _native, _native_ir


class AbiTests(unittest.TestCase):
    def test_frame_storage_bounds_abi(self) -> None:
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "frame_storage_bounds_layout"
            subprocess.run(
                [os.environ.get("CC", "cc"), "-std=c11", "-pedantic-errors", "-Wall", "-Wextra",
                 "-Werror", "-I" + str(root / "native/include"),
                 str(root / "native/tests/frame_storage_bounds_layout_probe.c"), "-o", str(executable)],
                check=True,
            )
            actual = list(map(int, subprocess.check_output([str(executable)], text=True).split()))
        raw = _native_ir.IrFrameStorageBoundsV1
        self.assertEqual(actual, [ctypes.sizeof(raw), ctypes.alignment(raw)] +
                         [getattr(raw, field).offset for field, _ in raw._fields_])
        fn = _native_ir.ams_mel_ir_frame_snapshot_storage_bounds_v1
        self.assertEqual(fn.argtypes, [_native_ir.IrFrameSnapshotHandle, ctypes.POINTER(raw)])
        self.assertIs(fn.restype, ctypes.c_int32)

    def test_detach_result_abi(self) -> None:
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "detach_result_layout"
            subprocess.run(
                [os.environ.get("CC", "cc"), "-std=c11", "-pedantic-errors", "-Wall", "-Wextra",
                 "-Werror", "-I" + str(root / "native/include"),
                 str(root / "native/tests/detach_result_layout_probe.c"), "-o", str(executable)],
                check=True,
            )
            actual = list(map(int, subprocess.check_output([str(executable)], text=True).split()))
        raw = _native_ir.IrDetachResultV1
        handle = _native_ir.IrDetachObservationHandle
        pointer = ctypes.POINTER
        self.assertEqual(actual, [ctypes.sizeof(raw), ctypes.alignment(raw)] +
                         [getattr(raw, field).offset for field, _ in raw._fields_])
        for fn, args in (
            (_native_ir.ams_mel_ir_stacked_close_with_result_v1,
             [pointer(_native_ir.IrStackedHandle), pointer(raw), pointer(handle)]),
            (_native_ir.ams_mel_ir_c2_close_with_result_v1,
             [pointer(_native_ir.IrC2Handle), pointer(raw), pointer(handle)]),
            (_native_ir.ams_mel_ir_health_close_with_result_v1,
             [pointer(_native_ir.IrHealthHandle), pointer(raw), pointer(handle)]),
            (_native_ir.ams_mel_ir_instrumentation_close_with_result_v1,
             [pointer(_native_ir.IrInstrumentationHandle), pointer(raw), pointer(handle)]),
            (_native_ir.ams_mel_ir_scheduling_close_with_result_v1,
             [pointer(_native_ir.IrSchedulingHandle), pointer(raw), pointer(handle)]),
            (_native_ir.ams_mel_ir_track_close_with_result_v1,
             [pointer(_native_ir.IrTrackHandle), pointer(raw), pointer(handle)]),
            (_native_ir.ams_mel_ir_stream_close_with_result_v1,
             [pointer(_native_ir.IrStreamHandle), pointer(raw), pointer(handle)]),
            (_native_ir.ams_mel_ir_stream_stop_with_result_v1,
             [_native_ir.IrStreamHandle, pointer(raw), pointer(handle)]),
            (_native_ir.ams_mel_ir_detach_observation_read_v1, [handle, ctypes.c_uint32, pointer(raw)]),
            (_native_ir.ams_mel_ir_detach_observation_close_v1, [pointer(handle)]),
        ):
            self.assertEqual(fn.argtypes, args)
            self.assertIs(fn.restype, ctypes.c_int32)

    def test_release_result_abi(self) -> None:
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "release_result_layout"
            subprocess.run(
                [os.environ.get("CC", "cc"), "-std=c11", "-pedantic-errors", "-Wall", "-Wextra",
                 "-Werror", "-I" + str(root / "native/include"),
                 str(root / "native/tests/release_result_layout_probe.c"), "-o", str(executable)],
                check=True,
            )
            actual = list(map(int, subprocess.check_output([str(executable)], text=True).split()))
        raw = _native_ir.IrReleaseResultV1
        tags = [getattr(_native_ir, "AMS_MEL_IR_RELEASE_" + suffix) for suffix in (
            "NO_OPERATION", "SUCCEEDED", "REFUSED", "EXCEPTION", "UNCERTAIN",
            "CLEANUP_NOT_OBSERVED", "CLEANUP_DEFERRED", "CLEANUP_SUCCEEDED", "CLEANUP_FAILED")]
        self.assertEqual(actual, [ctypes.sizeof(raw), ctypes.alignment(raw)] +
                         [getattr(raw, field).offset for field, _ in raw._fields_] + tags)
        for fn, handle in (
            (_native_ir.ams_mel_ir_image_checkout_lease_close_v1, _native_ir.IrImageCheckoutLeaseHandle),
            (_native_ir.ams_mel_ir_frame_snapshot_close_v1, _native_ir.IrFrameSnapshotHandle),
        ):
            self.assertEqual(fn.argtypes, [ctypes.POINTER(handle), ctypes.POINTER(raw),
                                          _native.CharPointer, ctypes.c_size_t, _native.SizePointer])
            self.assertIs(fn.restype, ctypes.c_int32)

    def test_image_release_observer_abi(self) -> None:
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "image_release_observer_layout"
            subprocess.run(
                [os.environ.get("CC", "cc"), "-std=c11", "-pedantic-errors", "-Wall", "-Wextra",
                 "-Werror", "-I" + str(root / "native/include"),
                 str(root / "native/tests/image_release_observer_layout_probe.c"),
                 "-o", str(executable)], check=True,
            )
            actual = list(map(int, subprocess.check_output([str(executable)], text=True).split()))
        raw = _native_ir.IrImageReleaseEventV1
        tags = [getattr(_native_ir, "AMS_MEL_IR_IMAGE_RELEASE_" + suffix) for suffix in (
            "OWNED_COPY", "SNAPSHOT_CLEANUP", "CALLBACK_REJECTED", "MALFORMED", "QUEUE_OVERFLOW",
            "ADMISSION_STOPPED", "QUEUE_DRAIN", "LEASE_FINALIZED")]
        self.assertEqual(actual, [ctypes.sizeof(raw), ctypes.alignment(raw)] +
                         [getattr(raw, field).offset for field, _ in raw._fields_] + tags)
        handle = _native_ir.IrImageReleaseObserverHandle
        pointer = ctypes.POINTER
        for fn, args in (
            (_native_ir.ams_mel_ir_image_release_observer_open_v1,
             [_native_ir.IrStreamHandle, ctypes.c_size_t, pointer(handle)]),
            (_native_ir.ams_mel_ir_image_release_observer_poll_v1,
             [handle, pointer(raw), pointer(ctypes.c_uint64)]),
            (_native_ir.ams_mel_ir_image_release_observer_close_v1, [pointer(handle)]),
            (_native_ir.ams_mel_ir_frame_snapshot_return_v1,
             [pointer(_native_ir.IrFrameSnapshotHandle), ctypes.c_uint32]),
            (_native_ir.ams_mel_ir_image_checkout_lease_finalize_v1,
             [pointer(_native_ir.IrImageCheckoutLeaseHandle)]),
        ):
            self.assertEqual(fn.argtypes, args)
            self.assertIs(fn.restype, ctypes.c_int32)

    def test_stacked_release_observer_abi(self) -> None:
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "stacked_release_observer_layout"
            subprocess.run(
                [os.environ.get("CC", "cc"), "-std=c11", "-pedantic-errors", "-Wall", "-Wextra",
                 "-Werror", "-I" + str(root / "native/include"),
                 str(root / "native/tests/stacked_release_observer_layout_probe.c"),
                 "-o", str(executable)], check=True,
            )
            actual = list(map(int, subprocess.check_output([str(executable)], text=True).split()))
        raw = _native_ir.IrStackedReleaseEventV1
        reasons = [getattr(_native_ir, "AMS_MEL_IR_STACKED_RELEASE_" + name) for name in (
            "HEADER_ACCEPTED", "HEADER_COPY_REJECTED", "HEADER_QUEUE_FULL", "INACTIVE_OR_MISMATCHED",
            "NULL_BUFFER", "DEFERRED", "UNSAFE_ADMISSION", "HEADER_NOT_PUBLISHED")]
        self.assertEqual(actual, [ctypes.sizeof(raw), ctypes.alignment(raw)] +
                         [getattr(raw, field).offset for field, _ in raw._fields_] + reasons)
        handle = _native_ir.IrStackedReleaseObserverHandle
        pointer = ctypes.POINTER
        for fn, args in (
            (_native_ir.ams_mel_ir_stacked_release_observer_open_v1,
             [_native_ir.IrStackedHandle, ctypes.c_size_t, pointer(handle),
              _native.CharPointer, ctypes.c_size_t, _native.SizePointer]),
            (_native_ir.ams_mel_ir_stacked_release_observer_poll_v1,
             [handle, pointer(raw), pointer(ctypes.c_uint64)]),
            (_native_ir.ams_mel_ir_stacked_release_observer_close_v1, [pointer(handle)]),
        ):
            self.assertEqual(fn.argtypes, args)
            self.assertIs(fn.restype, ctypes.c_int32)

    def test_buffer_addresses_layout(self) -> None:
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "buffer_layout"
            subprocess.run(
                [os.environ.get("CC", "cc"), "-std=c11", "-pedantic-errors", "-Wall", "-Wextra",
                 "-Werror", "-DAMS_MEL_PROBE_BUFFER_ADDRESSES", "-I" + str(root / "native/include"),
                 str(root / "native/tests/buffer_layout_probe.c"), "-o", str(executable)], check=True,
            )
            _, addresses = subprocess.check_output([str(executable)], text=True).splitlines()
        raw = _native_ir.IrBufferAddressesV1
        self.assertEqual(list(map(int, addresses.split())), [
            ctypes.sizeof(raw), ctypes.alignment(raw), raw.buffer_offset.offset, raw.image_offset.offset,
            raw.buffer_location.offset, raw.image_location.offset, _native_ir.AMS_MEL_IR_BUFFER_ADDRESS_NULL,
            _native_ir.AMS_MEL_IR_BUFFER_ADDRESS_IN_STORAGE, _native_ir.AMS_MEL_IR_BUFFER_ADDRESS_OUTSIDE_STORAGE,
        ])
        fn = _native_ir.ams_mel_ir_buffer_observe_addresses_v1
        self.assertEqual(fn.argtypes, [_native_ir.IrBufferHandle, ctypes.POINTER(raw),
                                      _native.CharPointer, ctypes.c_size_t, _native.SizePointer])
        self.assertIs(fn.restype, ctypes.c_int32)

    def test_private_stack_listener_signatures(self) -> None:
        ptr = ctypes.POINTER
        hdr = _native.IrStackHeaderHandle
        owner = _native.IrStackedHandle
        diagnostic = [_native.CharPointer, ctypes.c_size_t, _native.SizePointer]
        for fn, args in (
            (_native.ams_mel_ir_stacked_open_listener,
             [_native.SessionHandle, ptr(_native.IrStackedConfigV1), ctypes.c_size_t, ptr(owner), *diagnostic]),
            (_native.ams_mel_ir_stacked_receive_header,
             [owner, ctypes.c_uint32, ptr(hdr), *diagnostic]),
            (_native.ams_mel_ir_stack_header_view, [hdr, ptr(_native.IrStackHeaderV1)]),
            (_native.ams_mel_ir_stack_header_close, [ptr(hdr)]),
        ):
            self.assertEqual(fn.argtypes, args)
            self.assertIs(fn.restype, ctypes.c_int32)

    def test_partition_binds_exactly_its_domain_exports(self) -> None:
        abi_support.check_partition(self, _native_ir, "ir")

    def test_selective_image_metadata_open_signature(self) -> None:
        function = _native_ir.ams_mel_ir_image_metadata_open_v2
        self.assertEqual(function.argtypes, [
            _native.IrStreamHandle, ctypes.c_size_t, ctypes.c_uint32,
            ctypes.POINTER(_native.IrImageMetadataHandle),
            _native.CharPointer, ctypes.c_size_t, _native.SizePointer])
        self.assertIs(function.restype, ctypes.c_int32)

    def test_selective_health_metadata_open_signature(self) -> None:
        function = _native_ir.ams_mel_ir_health_metadata_open_v2
        self.assertEqual(function.argtypes, [
            _native.IrHealthHandle, ctypes.c_size_t, ctypes.c_uint32,
            ctypes.POINTER(_native.IrHealthMetadataHandle),
            _native.CharPointer, ctypes.c_size_t, _native.SizePointer])
        self.assertIs(function.restype, ctypes.c_int32)

    def test_selective_c2_metadata_open_signature(self) -> None:
        function = _native_ir.ams_mel_ir_c2_metadata_open_v2
        self.assertEqual(function.argtypes, [
            _native.IrC2Handle, ctypes.c_size_t, ctypes.c_uint32,
            ctypes.POINTER(_native.IrC2MetadataHandle),
            _native.CharPointer, ctypes.c_size_t, _native.SizePointer])
        self.assertIs(function.restype, ctypes.c_int32)

    def test_lf_status_layout(self) -> None:
        view = _native.IrLfStatusV1
        self.assertEqual(ctypes.sizeof(view), 32)
        self.assertEqual(ctypes.alignment(view), 8)
        self.assertEqual((view.lf_id.offset, view.status.offset, view.fault.offset), (16, 20, 24))
        pointer = ctypes.POINTER
        owner = _native.IrLfStatusMetadataHandle
        event = _native.IrLfStatusEventHandle
        signatures = {
            "health_lf_status_open": [_native.IrHealthHandle, ctypes.c_size_t, pointer(owner), pointer(ctypes.c_uint32)],
            "lf_status_receive": [owner, ctypes.c_uint32, pointer(event)],
            "lf_status_get_counters": [owner, pointer(_native.IrC2MetadataCountersV1)],
            "lf_status_close": [pointer(owner)],
            "lf_status_event_view": [event, pointer(pointer(view))],
            "lf_status_event_close": [pointer(event)],
        }
        for suffix, args in signatures.items():
            function = getattr(_native, "ams_mel_ir_" + suffix)
            self.assertEqual(function.argtypes, args + [
                _native.CharPointer, ctypes.c_size_t, _native.SizePointer])
            self.assertIs(function.restype, ctypes.c_int32)

    def test_los3d_layout(self) -> None:
        self.assertEqual(ctypes.sizeof(_native.IrLos3dV1), 152)
        self.assertEqual(_native.IrLos3dV1.reference_frame.offset, 144)
        self.assertEqual(_native.IrLos3dV1.azimuth.offset, 88)
        pointer = ctypes.POINTER
        owner = _native.IrLos3dHandle
        registration = [ctypes.c_size_t, pointer(owner), pointer(ctypes.c_uint32)]
        signatures = {
            "image_los3d_open": [_native.IrStreamHandle, *registration],
            "stacked_los3d_open": [_native.IrStackedHandle, *registration],
            "los3d_receive": [owner, ctypes.c_uint32, pointer(_native.IrLos3dV1)],
            "los3d_get_counters": [owner, pointer(_native.IrC2MetadataCountersV1)],
            "los3d_close": [pointer(owner)],
        }
        for suffix, args in signatures.items():
            function = getattr(_native, "ams_mel_ir_" + suffix)
            self.assertEqual(function.argtypes, args + [
                _native.CharPointer, ctypes.c_size_t, _native.SizePointer])
            self.assertIs(function.restype, ctypes.c_int32)

    def test_track_update_reuses_private_abi(self) -> None:
        from dataclasses import fields

        import ams_mel
        from ams_mel import _track_data_update

        for public, raw in ((ams_mel.TrackDataUpdate, _native.IrTrackDataUpdateV1),
                            (ams_mel.TrackCovariance, _native.IrTrackCovarianceV1)):
            self.assertEqual([field.name for field in fields(public)], [name for name, _ in raw._fields_])
        self.assertEqual(list(ams_mel.TrackStatus), [
            _native.AMS_MEL_IR_TRACK_STATUS_CREATE, _native.AMS_MEL_IR_TRACK_STATUS_UPDATE,
            _native.AMS_MEL_IR_TRACK_STATUS_PREDICT, _native.AMS_MEL_IR_TRACK_STATUS_DELETE,
        ])
        owner = _native.IrTrackUpdateRequestHandle
        diagnostic = [_native.CharPointer, ctypes.c_size_t, _native.SizePointer]
        for name, prefix in (
            ('ams_mel_ir_track_submit_update', [_native.IrTrackHandle,
                ctypes.POINTER(_native.IrTrackDataUpdateV1), ctypes.POINTER(owner)]),
            ('ams_mel_ir_track_update_request_wait', [owner, ctypes.c_uint32,
                ctypes.POINTER(_native.IrTrackUpdateResultV1)]),
            ('ams_mel_ir_track_update_request_close', [ctypes.POINTER(owner)]),
        ):
            with self.subTest(name=name):
                self.assertEqual(_native.BOUND_FUNCTION_NAMES.count(name), 1)
                self.assertFalse(hasattr(ams_mel, name))
                self.assertEqual(getattr(_native, name).argtypes, [*prefix, *diagnostic])
        self.assertIs(_track_data_update._native, _native)

    def test_calibration_status_command_reuses_private_request_abi(self) -> None:
        import ams_mel
        from ams_mel import _calibration_status, _calibration_status_command

        # Layouts and signatures are checked against the C probe below. The
        # command layer must use those exact bindings and the reception model.
        for name in ("ams_mel_ir_c2_submit_calibration_status",
                     "ams_mel_ir_calibration_status_request_wait",
                     "ams_mel_ir_calibration_status_request_close"):
            with self.subTest(name=name):
                self.assertEqual(_native.BOUND_FUNCTION_NAMES.count(name), 1)
                self.assertFalse(hasattr(ams_mel, name))
        self.assertIs(_calibration_status_command._native, _native)
        self.assertIs(_calibration_status_command._status_from_raw, _calibration_status._status_from_raw)
        self.assertIs(_calibration_status_command.CalibrationStatus, ams_mel.CalibrationStatus)

    def test_calibration_status_reuses_existing_receiver_abi(self) -> None:
        import ams_mel
        from ams_mel import _calibration_status

        pointer = ctypes.POINTER
        owner = _native.IrCalibrationStatusMetadataHandle
        event = _native.IrCalibrationStatusEventHandle
        signatures = {
            "ams_mel_ir_c2_calibration_status_open": [
                _native.IrC2Handle, ctypes.c_size_t, pointer(owner), pointer(ctypes.c_uint32)],
            "ams_mel_ir_calibration_status_receive": [owner, ctypes.c_uint32, pointer(event)],
            "ams_mel_ir_calibration_status_get_counters": [owner, pointer(_native.IrC2MetadataCountersV1)],
            "ams_mel_ir_calibration_status_close": [pointer(owner)],
            "ams_mel_ir_calibration_status_event_view": [
                event, pointer(pointer(_native.IrCalibrationStatusV1))],
            "ams_mel_ir_calibration_status_event_close": [pointer(event)],
        }
        for name, arguments in signatures.items():
            with self.subTest(name=name):
                function = getattr(_native, name)
                self.assertEqual(function.argtypes, arguments + [
                    _native.CharPointer, ctypes.c_size_t, _native.SizePointer])
                self.assertIs(function.restype, ctypes.c_int32)
                self.assertEqual(_native.BOUND_FUNCTION_NAMES.count(name), 1)
                self.assertFalse(hasattr(ams_mel, name))
        self.assertIs(dict(_native.IrCompletedCalibrationV1._fields_)["time_tag_ns"], ctypes.c_int64)
        self.assertIs(_calibration_status.C2MetadataCounters, ams_mel.C2MetadataCounters)
        self.assertEqual(tuple((member.name, member.value) for member in ams_mel.SubsystemCalibrationResult), (
            ("NOT_SET", _native.AMS_MEL_IR_CALIBRATION_RESULT_NOT_SET),
            ("COMPLETED", _native.AMS_MEL_IR_CALIBRATION_RESULT_COMPLETED),
            ("FAILED", _native.AMS_MEL_IR_CALIBRATION_RESULT_FAILED),
            ("INTERRUPTED", _native.AMS_MEL_IR_CALIBRATION_RESULT_INTERRUPTED),
            ("NOT_CALIBRATED", _native.AMS_MEL_IR_CALIBRATION_RESULT_NOT_CALIBRATED),
        ))

    def test_calibration_configuration_reuses_six_existing_operations(self) -> None:
        import ams_mel
        from ams_mel import ir, _calibration_configuration
        self.assertIs(ams_mel.CalibrationConfiguration, ir.CalibrationConfiguration)
        self.assertIs(_calibration_configuration.C2MetadataCounters, ir.C2MetadataCounters)
        self.assertTrue(callable(ams_mel.ControlChannel.submit_calibration_configuration))
        pointer = ctypes.POINTER
        owner = _native.IrCalibrationConfigurationMetadataHandle
        event = _native.IrCalibrationConfigurationEventHandle
        signatures = {
            "ams_mel_ir_c2_submit_calibration_configuration": [
                _native.IrC2Handle, pointer(_native.IrCalibrationConfigurationCommandV1),
                pointer(_native.IrCalibrationConfigurationRequestHandle)],
            "ams_mel_ir_calibration_configuration_request_wait": [
                _native.IrCalibrationConfigurationRequestHandle, ctypes.c_uint32,
                pointer(_native.IrCalibrationConfigurationResultV1)],
            "ams_mel_ir_calibration_configuration_request_close": [
                pointer(_native.IrCalibrationConfigurationRequestHandle)],
            "ams_mel_ir_c2_calibration_configuration_open": [
                _native.IrC2Handle, ctypes.c_size_t, pointer(owner), pointer(ctypes.c_uint32)],
            "ams_mel_ir_calibration_configuration_receive": [owner, ctypes.c_uint32, pointer(event)],
            "ams_mel_ir_calibration_configuration_get_counters": [owner, pointer(_native.IrC2MetadataCountersV1)],
            "ams_mel_ir_calibration_configuration_close": [pointer(owner)],
            "ams_mel_ir_calibration_configuration_event_view": [
                event, pointer(pointer(_native.IrCalibrationConfigurationV1))],
            "ams_mel_ir_calibration_configuration_event_close": [pointer(event)],
        }
        for name, arguments in signatures.items():
            function = getattr(_native, name)
            self.assertEqual(function.argtypes, arguments + [
                _native.CharPointer, ctypes.c_size_t, _native.SizePointer])
            self.assertIs(function.restype, ctypes.c_int32)
            self.assertEqual(_native.BOUND_FUNCTION_NAMES.count(name), 1)
            self.assertFalse(hasattr(ams_mel, name))

    def test_camera_protect_response_reuses_private_abi(self) -> None:
        import ams_mel
        from ams_mel import ir, _camera_protect_response
        self.assertIs(ams_mel.CameraProtectResponse, ir.CameraProtectResponse)
        self.assertIs(_camera_protect_response.C2MetadataCounters, ir.C2MetadataCounters)
        self.assertTrue(callable(ams_mel.ControlChannel.submit_camera_protect))
        pointer = ctypes.POINTER
        signatures = {
            "ams_mel_ir_c2_submit_camera_protect": [
                _native.IrC2Handle, pointer(_native.IrCameraProtectCommandV1),
                pointer(_native.IrCameraProtectRequestHandle)],
            "ams_mel_ir_camera_protect_request_wait": [
                _native.IrCameraProtectRequestHandle, ctypes.c_uint32,
                pointer(_native.IrCameraProtectResultV1)],
            "ams_mel_ir_camera_protect_request_close": [
                pointer(_native.IrCameraProtectRequestHandle)],
            "ams_mel_ir_c2_camera_protect_open": [
                _native.IrC2Handle, ctypes.c_size_t,
                pointer(_native.IrCameraProtectMetadataHandle), pointer(ctypes.c_uint32)],
            "ams_mel_ir_camera_protect_receive": [
                _native.IrCameraProtectMetadataHandle, ctypes.c_uint32,
                pointer(_native.IrCameraProtectEventHandle)],
            "ams_mel_ir_camera_protect_get_counters": [
                _native.IrCameraProtectMetadataHandle, pointer(_native.IrC2MetadataCountersV1)],
            "ams_mel_ir_camera_protect_close": [pointer(_native.IrCameraProtectMetadataHandle)],
            "ams_mel_ir_camera_protect_event_view": [
                _native.IrCameraProtectEventHandle, pointer(pointer(_native.IrCameraProtectResponseV1))],
            "ams_mel_ir_camera_protect_event_close": [pointer(_native.IrCameraProtectEventHandle)],
        }
        for name, args in signatures.items():
            function = getattr(_native, name)
            self.assertEqual(function.argtypes, args + [
                _native.CharPointer, ctypes.c_size_t, _native.SizePointer])
            self.assertIs(function.restype, ctypes.c_int32)
            self.assertEqual(_native.BOUND_FUNCTION_NAMES.count(name), 1)
            self.assertFalse(hasattr(ams_mel, name))

    def test_private_common_comms_metadata_signatures(self) -> None:
        pointer = ctypes.POINTER
        owner = _native.IrChannelCommsMetadataHandle
        signatures = {
            "open": [_native.IrChannelHandle, ctypes.c_size_t, pointer(owner),
                     pointer(ctypes.c_uint32)],
            "receive": [owner, ctypes.c_uint32, pointer(_native.IrChannelCommsTestReportV1)],
            "get_counters": [owner, pointer(_native.IrC2MetadataCountersV1)],
            "close": [pointer(owner)],
        }
        import ams_mel
        for suffix, arguments in signatures.items():
            name = "ams_mel_ir_channel_comms_metadata_" + suffix
            function = getattr(_native, name)
            self.assertEqual(function.argtypes, arguments + [
                _native.CharPointer, ctypes.c_size_t, _native.SizePointer])
            self.assertIs(function.restype, ctypes.c_int32)
            self.assertEqual(_native.BOUND_FUNCTION_NAMES.count(name), 1)
            self.assertFalse(hasattr(ams_mel, name))
        self.assertFalse(hasattr(ams_mel, "IrChannelCommsMetadataHandle"))

    def test_private_track_metadata_signatures(self) -> None:
        pointer = ctypes.POINTER
        owner, event = _native.IrTrackMetadataHandle, _native.IrTrackMetadataEventHandle
        signatures = {
            "open": [_native.IrTrackHandle, ctypes.c_size_t, pointer(owner)],
            "open_v2": [_native.IrTrackHandle, ctypes.c_size_t, ctypes.c_uint32, pointer(owner)],
            "receive": [owner, ctypes.c_uint32, pointer(event)],
            "get_counters": [owner, pointer(_native.IrC2MetadataCountersV1)],
            "event_view_v3": [event, pointer(pointer(_native.IrTrackMetadataEventV3))],
            "event_close": [pointer(event)],
            "close": [pointer(owner)],
        }
        import ams_mel
        for suffix, arguments in signatures.items():
            name = "ams_mel_ir_track_metadata_" + suffix
            function = getattr(_native, name)
            self.assertEqual(function.argtypes, arguments + [
                _native.CharPointer, ctypes.c_size_t, _native.SizePointer])
            self.assertIs(function.restype, ctypes.c_int32)
            self.assertEqual(_native.BOUND_FUNCTION_NAMES.count(name), 1)
            self.assertFalse(hasattr(ams_mel, name))
        self.assertFalse(hasattr(ams_mel, "IrTrackMetadataEventV3"))

    def test_private_image_control_abi(self) -> None:
        """Identity-only raw mirror; no public Python attachment API."""
        config = _native.IrImageControlConfigV1
        self.assertEqual(config._fields_, [
            ("channel_type", ctypes.c_uint32),
            ("channel_id", _native.UciIdV1),
            ("platform_id", _native.UciIdV1),
            ("sensor_location", _native.ComponentLocationV1),
        ])
        function = _native.ams_mel_ir_image_control_open
        self.assertEqual(function.argtypes, [
            _native.SessionHandle, ctypes.POINTER(config),
            ctypes.POINTER(_native.IrStreamHandle), _native.CharPointer,
            ctypes.c_size_t, _native.SizePointer,
        ])
        self.assertIs(function.restype, ctypes.c_int32)
        self.assertEqual(_native.BOUND_FUNCTION_NAMES.count(function.__name__), 1)
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([
                os.environ.get("CC", "cc"), "-std=c11", "-pedantic-errors",
                "-Wall", "-Wextra", "-Werror", "-I" + str(root / "native/include"),
                str(root / "native/tests/image_control_layout_probe.c"),
                "-o", str(executable),
            ], check=True)
            actual = [int(v) for v in subprocess.check_output([str(executable)], text=True).split()]
        self.assertEqual(actual, self._layout(
            config, "channel_type", "channel_id", "platform_id", "sensor_location"))
        import ams_mel
        self.assertFalse(hasattr(ams_mel, "IrImageControlConfigV1"))
        self.assertFalse(hasattr(ams_mel, "ams_mel_ir_image_control_open"))

    def test_private_capability_list_signatures_are_exact(self) -> None:
        """IRMEL-ADA-014-R1: private discovery mirror, not a public API."""
        pointer = ctypes.POINTER
        owner = _native.IrCapabilityListHandle
        self.assertIs(owner, ctypes.c_void_p)
        signatures = {
            "ams_mel_ir_capability_list_create": [_native.SessionHandle, pointer(owner)],
            "ams_mel_ir_capability_list_count": [owner, pointer(ctypes.c_size_t)],
            "ams_mel_ir_capability_list_get": [
                owner, ctypes.c_size_t, pointer(_native.IrChannelCapabilityHandle)
            ],
            "ams_mel_ir_capability_list_close": [pointer(owner)],
        }
        for name, arguments in signatures.items():
            function = getattr(_native, name)
            self.assertEqual(_native.BOUND_FUNCTION_NAMES.count(name), 1)
            self.assertEqual(function.argtypes, arguments + [
                _native.CharPointer, ctypes.c_size_t, _native.SizePointer
            ])
            self.assertIs(function.restype, ctypes.c_int32)
        import ams_mel
        self.assertFalse(hasattr(ams_mel, "IrCapabilityListHandle"))
        for name in signatures:
            self.assertFalse(hasattr(ams_mel, name))

    def test_private_stacked_foundation_abi(self) -> None:
        """IRMEL-ADA-016: private raw StackedChannel foundation mirror only."""
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-I" + str(root / "native/include"),
                            str(root / "native/tests/stacked_layout_probe.c"), "-o",
                            str(executable)],
                           check=True)
            actual = [int(v) for v in subprocess.check_output([str(executable)], text=True).split()]
        expected = self._layout(_native.IrStackedConfigV1, "channel_id", "channel_type",
                                "platform_id", "sensor_location")
        expected += [ctypes.sizeof(_native.IrStackedHandle), _native.AMS_MEL_IR_CHANNEL_STACKED_IMAGE]
        self.assertEqual(actual, expected)
        self.assertEqual(_native.AMS_MEL_IR_CHANNEL_STACKED_IMAGE, 6)
        # Same reused record members as every other typed channel configuration.
        self.assertEqual(_native.IrStackedConfigV1._fields_, _native.IrTrackConfigV1._fields_)
        pointer = ctypes.POINTER
        owner = _native.IrStackedHandle
        signatures = {
            "ams_mel_ir_stacked_open": [_native.SessionHandle,
                                           pointer(_native.IrStackedConfigV1), pointer(owner)],
            "ams_mel_ir_stacked_enable": [owner],
            "ams_mel_ir_stacked_get_capabilities": [owner,
                                                       pointer(_native.IrChannelCapabilityHandle)],
            "ams_mel_ir_stacked_close": [pointer(owner)],
            "ams_mel_ir_channel_from_stacked": [owner, pointer(_native.IrChannelHandle)],
        }
        for name, arguments in signatures.items():
            function = getattr(_native, name)
            self.assertEqual(_native.BOUND_FUNCTION_NAMES.count(name), 1)
            self.assertEqual(function.argtypes, arguments + [_native.CharPointer, ctypes.c_size_t, _native.SizePointer])
            self.assertIs(function.restype, ctypes.c_int32)
        import ams_mel
        for name in signatures:
            self.assertFalse(hasattr(ams_mel, name))

    def test_track_uses_existing_private_foundation_abi(self) -> None:
        import ams_mel
        from ams_mel import ir

        pointer = ctypes.POINTER
        owner = _native.IrTrackHandle
        self.assertEqual(_native.AMS_MEL_IR_CHANNEL_IRST_TRACK, 0)
        self.assertEqual(_native.IrTrackConfigV1._fields_, [
            ("channel_id", _native.UciIdV1), ("channel_type", ctypes.c_uint32),
            ("platform_id", _native.UciIdV1), ("sensor_location", _native.ComponentLocationV1),
        ])
        signatures = {
            "ams_mel_ir_track_open": [_native.SessionHandle,
                                      pointer(_native.IrTrackConfigV1), pointer(owner)],
            "ams_mel_ir_track_enable": [owner],
            "ams_mel_ir_track_get_capabilities": [owner, pointer(_native.IrChannelCapabilityHandle)],
            "ams_mel_ir_track_close": [pointer(owner)],
            "ams_mel_ir_channel_from_track": [owner, pointer(_native.IrChannelHandle)],
        }
        for name, arguments in signatures.items():
            with self.subTest(name=name):
                fn = getattr(_native, name)
                self.assertEqual(_native.BOUND_FUNCTION_NAMES.count(name), 1)
                self.assertEqual(fn.argtypes, arguments + [
                    _native.CharPointer, ctypes.c_size_t, _native.SizePointer])
                self.assertIs(fn.restype, ctypes.c_int32)
                self.assertFalse(hasattr(ams_mel, name))
                self.assertFalse(hasattr(ir, name))

    def test_private_scheduling_foundation_abi(self) -> None:
        """Scheduling reuses the private ABI without exporting raw bindings."""
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-I" + str(root / "native/include"),
                            str(root / "native/tests/scheduling_layout_probe.c"), "-o",
                            str(executable)],
                           check=True)
            actual = [int(v) for v in subprocess.check_output([str(executable)], text=True).split()]
        expected = self._layout(_native.IrSchedulingConfigV1, "channel_id", "channel_type",
                                "platform_id", "sensor_location")
        expected += [ctypes.sizeof(_native.IrSchedulingHandle), _native.AMS_MEL_IR_CHANNEL_SCHEDULING]
        self.assertEqual(actual, expected)
        self.assertEqual(_native.AMS_MEL_IR_CHANNEL_SCHEDULING, 3)
        # Same reused record members as every other typed channel configuration.
        self.assertEqual(_native.IrSchedulingConfigV1._fields_, _native.IrTrackConfigV1._fields_)
        pointer = ctypes.POINTER
        owner = _native.IrSchedulingHandle
        signatures = {
            "ams_mel_ir_scheduling_open": [_native.SessionHandle,
                                           pointer(_native.IrSchedulingConfigV1), pointer(owner)],
            "ams_mel_ir_scheduling_enable": [owner],
            "ams_mel_ir_scheduling_get_capabilities": [owner,
                                                       pointer(_native.IrChannelCapabilityHandle)],
            "ams_mel_ir_scheduling_exec_track": [owner, pointer(_native.IrTrackTaskV1),
                pointer(_native.IrReturnRequestHandle)],
            "ams_mel_ir_scheduling_send_prioritized_tracks": [owner, pointer(_native.IrPrioritizedTrackListCmdV1),
                pointer(_native.IrTrackListRequestHandle)],
            "ams_mel_ir_track_list_request_wait": [_native.IrTrackListRequestHandle, ctypes.c_uint32,
                pointer(_native.IrTrackListResultV1)],
            "ams_mel_ir_track_list_request_close": [pointer(_native.IrTrackListRequestHandle)],
            "ams_mel_ir_scheduling_exec_scan": [owner, pointer(_native.IrScanTaskV1),
                                                   pointer(_native.IrReturnRequestHandle)],
            "ams_mel_ir_scheduling_exec_stare": [owner, pointer(_native.IrStareTaskV1),
                                                   pointer(_native.IrReturnRequestHandle)],
            "ams_mel_ir_scheduling_exec_abort": [owner, pointer(_native.IrTaskInfoV1),
                                                   pointer(_native.IrReturnRequestHandle)],
            "ams_mel_ir_scheduling_close": [pointer(owner)],
            "ams_mel_ir_channel_from_scheduling": [owner, pointer(_native.IrChannelHandle)],
        }
        for name, arguments in signatures.items():
            function = getattr(_native, name)
            self.assertEqual(_native.BOUND_FUNCTION_NAMES.count(name), 1)
            self.assertEqual(function.argtypes, arguments + [_native.CharPointer, ctypes.c_size_t, _native.SizePointer])
            self.assertIs(function.restype, ctypes.c_int32)
        # Outside the diagnostic-taking functions, allow exactly the raw
        # metadata families and the result-bearing close signature above.
        self.assertEqual(sorted(n for n in _native.BOUND_FUNCTION_NAMES
                                if "scheduling" in n and n not in signatures),
                         sorted(["ams_mel_ir_scheduling_close_with_result_v1"] +
                                ["ams_mel_ir_scheduling_" + family + "_" + suffix
                                 for family in ("execute_task_ack", "task_executing", "schedule_created",
                                                "update_track_list", "task_events", "scan_performance")
                                 for suffix in ("open", "receive", "get_counters", "close", "event_view", "event_close")]))
        import ams_mel
        from ams_mel import ir
        for module in (ams_mel, ir):
            self.assertEqual({name for name in dir(module)
                              if not name.startswith("_") and "schedul" in name.lower()},
                             {"SchedulingConfig", "SchedulingChannel", "SchedulingTaskInfo",
                              "SchedulingScanTask", "SchedulingStareParameters", "SchedulingStareTask",
                              "SchedulingTrackTarget", "SchedulingTrackParameters", "SchedulingTrackTask",
                              "SchedulingTrackData", "SchedulingPrioritizedTrackListCommand",
                              "SCHEDULING_TRACK_TARGET_CAPACITY",
                              "ScheduleCreatedCounters",
                              "ScheduleCreatedOpenError", "ScheduleCreatedStream"})

    def test_private_scheduling_track_layout(self) -> None:
        """Existing TrackTask ABI checked against a strict compiled C11 probe."""
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-pedantic-errors",
                            "-Wall", "-Wextra", "-Werror", "-I" + str(root / "native/include"),
                            str(root / "native/tests/scheduling_track_layout_probe.c"),
                            "-o", str(executable)], check=True)
            actual = [int(v) for v in subprocess.check_output([str(executable)], text=True).split()]
        expected = self._layout(_native.IrTrackTaskDataV1, "target_id",
                                "location_azimuth_rad", "location_elevation_rad",
                                "rate_azimuth_rad_per_second", "rate_elevation_rad_per_second")
        expected.extend(self._layout(_native.IrTrackTaskParamV1, "duration_ns", "count", "targets"))
        expected.extend(self._layout(_native.IrTrackTaskV1, "track_parameters", "task_info", "command_id"))
        self.assertEqual(actual, expected)
        from ams_mel import SCHEDULING_TRACK_TARGET_CAPACITY
        self.assertEqual(SCHEDULING_TRACK_TARGET_CAPACITY, 255)
        target = _native.IrTrackTaskDataV1
        parameters = _native.IrTrackTaskParamV1
        self.assertEqual(target._fields_, [
            ("target_id", ctypes.c_int32), ("location_azimuth_rad", ctypes.c_double),
            ("location_elevation_rad", ctypes.c_double), ("rate_azimuth_rad_per_second", ctypes.c_double),
            ("rate_elevation_rad_per_second", ctypes.c_double),
        ])
        self.assertEqual(parameters._fields_, [
            ("duration_ns", ctypes.c_int64), ("count", ctypes.c_uint32),
            ("targets", target * SCHEDULING_TRACK_TARGET_CAPACITY),
        ])
        self.assertEqual(_native.IrTrackTaskV1._fields_, [
            ("track_parameters", parameters), ("task_info", _native.IrTaskInfoV1), ("command_id", ctypes.c_uint32),
        ])

    def test_private_scheduling_prioritized_layout(self) -> None:
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-pedantic-errors",
                            "-Wall", "-Wextra", "-Werror", "-I" + str(root / "native/include"),
                            str(root / "native/tests/scheduling_prioritized_layout_probe.c"),
                            "-o", str(executable)], check=True)
            actual = [int(v) for v in subprocess.check_output([str(executable)], text=True).split()]
        expected = []
        for record, fields in (
            (_native.IrRangeAzElV1, "range_m azimuth_rad elevation_rad range_rate_mps"),
            (_native.IrTrackDataV1, "timestamp_ns track_id irst_priority reserved_priority irst_precedence "
             "reserved_precedence is_skippable maintain_outside_fos irst_track_id position velocity task command_id"),
            (_native.IrTrackDataSpanV1, "data size"),
            (_native.IrPrioritizedTrackListCmdV1, "schedule_time_ns time_to_live_ns command_id track_count tracks"),
            (_native.IrTrackListResultV1, "value error_code"),
        ):
            expected.extend(self._layout(record, *fields.split()))
        self.assertEqual(actual, expected)

        rae = _native.IrRangeAzElV1
        track = _native.IrTrackDataV1
        span = _native.IrTrackDataSpanV1
        u32, i32, i64 = ctypes.c_uint32, ctypes.c_int32, ctypes.c_int64
        self.assertEqual(rae._fields_, [(name, ctypes.c_double) for name in (
            "range_m", "azimuth_rad", "elevation_rad", "range_rate_mps")])
        self.assertEqual(track._fields_, [
            ("timestamp_ns", i64), ("track_id", i32), ("irst_priority", u32), ("reserved_priority", u32),
            ("irst_precedence", u32), ("reserved_precedence", u32), ("is_skippable", u32),
            ("maintain_outside_fos", u32), ("irst_track_id", i32), ("position", rae), ("velocity", rae),
            ("task", u32), ("command_id", u32),
        ])
        self.assertEqual(span._fields_, [("data", ctypes.POINTER(track)), ("size", ctypes.c_size_t)])
        self.assertEqual(_native.IrPrioritizedTrackListCmdV1._fields_, [
            ("schedule_time_ns", i64), ("time_to_live_ns", i64), ("command_id", u32),
            ("track_count", u32), ("tracks", span),
        ])
        self.assertEqual(_native.IrTrackListResultV1._fields_, [("value", u32), ("error_code", u32)])
        handle = _native.IrTrackListRequestHandle
        self.assertIs(handle, ctypes.POINTER(handle._type_))
        self.assertFalse(handle())
        self.assertIsNot(handle, _native.IrReturnRequestHandle)

    def test_private_scheduling_scan_layout(self) -> None:
        """ScanTask ABI checked against a strict compiled C11 probe."""
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-pedantic-errors",
                            "-Wall", "-Wextra", "-Werror", "-I" + str(root / "native/include"),
                            str(root / "native/tests/scheduling_scan_layout_probe.c"),
                            "-o", str(executable)], check=True)
            actual = [int(v) for v in subprocess.check_output([str(executable)], text=True).split()]
        self.assertEqual(actual, self._layout(_native.IrScanTaskV1,
                                             "scan_parameters", "task_info", "command_id"))
        # The general-mode and AbortTask probes cover these exact nested records.
        self.assertEqual(_native.IrScanTaskV1._fields_, [
            ("scan_parameters", _native.IrScanParamV1), ("task_info", _native.IrTaskInfoV1),
            ("command_id", ctypes.c_uint32),
        ])

    def test_private_scheduling_stare_layout(self) -> None:
        """StareTask ABI checked against a strict compiled C11 probe."""
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-pedantic-errors",
                            "-Wall", "-Wextra", "-Werror", "-I" + str(root / "native/include"),
                            str(root / "native/tests/scheduling_stare_layout_probe.c"),
                            "-o", str(executable)], check=True)
            actual = [int(v) for v in subprocess.check_output([str(executable)], text=True).split()]
        self.assertEqual(actual, self._layout(_native.IrStareTaskV1,
                                             "center_azimuth_rad", "center_elevation_rad", "duration_ns",
                                             "elevation_frame", "azimuth_frame", "command_id", "task_info"))
        # The AbortTask C11 probe checks the full layout of this exact nested type.
        self.assertEqual(_native.IrStareTaskV1._fields_, [
            ("center_azimuth_rad", ctypes.c_double), ("center_elevation_rad", ctypes.c_double),
            ("duration_ns", ctypes.c_int64), ("elevation_frame", ctypes.c_uint32),
            ("azimuth_frame", ctypes.c_uint32), ("command_id", ctypes.c_uint32),
            ("task_info", _native.IrTaskInfoV1),
        ])

    def test_private_scheduling_abort_layout(self) -> None:
        """Raw AbortTask ABI only, checked against a strict compiled C11 probe."""
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-pedantic-errors",
                            "-Wall", "-Wextra", "-Werror", "-I" + str(root / "native/include"),
                            str(root / "native/tests/scheduling_abort_layout_probe.c"),
                            "-o", str(executable)], check=True)
            actual = [int(v) for v in subprocess.check_output([str(executable)], text=True).split()]
        self.assertEqual(actual, self._layout(_native.IrTaskInfoV1, "system_time_ns", "request_id",
                                             "action", "precedence_within_priority", "priority"))

    def test_private_scheduling_schedule_created_abi(self) -> None:
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-pedantic-errors",
                            "-Wall", "-Wextra", "-Werror", "-I", str(root / "native/include"),
                            str(root / "native/tests/scheduling_schedule_created_layout_probe.c"),
                            "-o", str(executable)], check=True)
            actual = list(map(int, subprocess.check_output([executable]).split()))
        activity, span, report = (_native.IrActivityRecordV1, _native.IrActivitySpanV1,
                                  _native.IrSchedCreatedRepV1)
        self.assertEqual(actual,
                         self._layout(_native.IrRangeAzElV1, "range_m", "azimuth_rad",
                                      "elevation_rad", "range_rate_mps")
                         + self._layout(activity, "activity_id", "task_id", "track_id",
                                        "position", "duration_ns")
                         + self._layout(span, "data", "size")
                         + self._layout(report, "command_id", "scan_id", "estimated_duration_ns",
                                        "activity_count", "activities"))
        pointer = ctypes.POINTER
        self.assertEqual(span._fields_, [("data", pointer(activity)), ("size", ctypes.c_size_t)])
        self.assertEqual(dict(activity._fields_)["track_id"], ctypes.c_int32)
        self.assertEqual(dict(activity._fields_)["duration_ns"], ctypes.c_int64)
        self.assertEqual(dict(report._fields_)["estimated_duration_ns"], ctypes.c_int64)
        owner, event = _native.IrSchedulingCreatedMetadataHandle, _native.IrSchedulingCreatedEventHandle
        signatures = {
            "open": [_native.IrSchedulingHandle, ctypes.c_size_t, pointer(owner), pointer(ctypes.c_uint32)],
            "receive": [owner, ctypes.c_uint32, pointer(event)],
            "get_counters": [owner, pointer(_native.IrC2MetadataCountersV1)],
            "close": [pointer(owner)],
            "event_view": [event, pointer(pointer(report))],
            "event_close": [pointer(event)],
        }
        for suffix, arguments in signatures.items():
            function = getattr(_native, "ams_mel_ir_scheduling_schedule_created_" + suffix)
            self.assertEqual(function.argtypes, arguments + [_native.CharPointer, ctypes.c_size_t,
                                                             _native.SizePointer])
            self.assertEqual(function.restype, ctypes.c_int32)

    def test_private_scheduling_update_track_list_abi(self) -> None:
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-pedantic-errors",
                            "-Wall", "-Wextra", "-Werror", "-I" + str(root / "native/include"),
                            str(root / "native/tests/scheduling_update_track_list_layout_probe.c"),
                            "-o", str(executable)], check=True)
            actual = list(map(int, subprocess.check_output([executable]).split()))
        from ams_mel import TrackListResponse

        record = _native.IrUpdateTrackListResponseV1
        owner = _native.IrSchedulingUpdateTrackListMetadataHandle
        event = _native.IrSchedulingUpdateTrackListEventHandle
        self.assertEqual(record._fields_, [("command_id", ctypes.c_uint32), ("response", ctypes.c_uint32)])
        expected = self._layout(record, "command_id", "response")
        self.assertEqual(expected, [8, 4, 0, 4])
        for handle in (owner, event):
            expected += [ctypes.sizeof(handle), ctypes.alignment(handle)]
        expected += [getattr(_native, "AMS_MEL_IR_TRACK_LIST_RESPONSE_" + suffix)
                     for suffix in ("NONE", "REJECTED", "REJECTED_EXPIRED", "ACCEPTED")]
        expected += [_native.AMS_MEL_IR_METADATA_UPDATE_TRACK_LIST_RESPONSE]
        self.assertEqual(actual, expected)
        self.assertEqual(actual[8:12], [0, 1, 2, 3])
        self.assertEqual([value.value for value in TrackListResponse], actual[8:12])
        pointer = ctypes.POINTER
        signatures = {
            "open": [_native.IrSchedulingHandle, ctypes.c_size_t, pointer(owner), pointer(ctypes.c_uint32)],
            "receive": [owner, ctypes.c_uint32, pointer(event)],
            "get_counters": [owner, pointer(_native.IrC2MetadataCountersV1)],
            "close": [pointer(owner)],
            "event_view": [event, pointer(pointer(record))],
            "event_close": [pointer(event)],
        }
        for suffix, arguments in signatures.items():
            function = getattr(_native, "ams_mel_ir_scheduling_update_track_list_" + suffix)
            self.assertEqual(function.argtypes, arguments + [_native.CharPointer, ctypes.c_size_t,
                                                             _native.SizePointer])
            self.assertIs(function.restype, ctypes.c_int32)

    def test_private_scheduling_task_events_abi(self) -> None:
        from ams_mel import TaskEventType

        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-pedantic-errors",
                            "-Wall", "-Wextra", "-Werror", "-I" + str(root / "native/include"),
                            str(root / "native/tests/scheduling_task_events_layout_probe.c"),
                            "-o", str(executable)], check=True)
            actual = list(map(int, subprocess.check_output([executable]).split()))
        record = _native.IrTaskEventsV1
        owner = _native.IrSchedulingTaskEventsMetadataHandle
        event = _native.IrSchedulingTaskEventsEventHandle
        self.assertEqual(record._fields_, [
            ("event_type", ctypes.c_uint32),
            ("scan_bar", ctypes.c_uint32),
            ("stop_number", ctypes.c_uint32),
            ("system_time_ns", ctypes.c_int64),
            ("track_id", ctypes.c_uint32),
        ])
        expected = self._layout(record, "event_type", "scan_bar", "stop_number", "system_time_ns", "track_id")
        for handle in (owner, event):
            expected += [ctypes.sizeof(handle), ctypes.alignment(handle)]
        expected += [getattr(_native, "AMS_MEL_IR_TASK_EVENT_" + suffix)
                     for suffix in (
                         "NOT_SET", "SLEW_START", "SCAN_START", "BREAK_SCAN", "RESERVED_11",
                         "RESERVED_12", "ACCEL_START", "ACCEL_COMPLETE")]
        expected += [_native.AMS_MEL_IR_METADATA_TASK_EVENTS]
        self.assertEqual(actual, expected)
        self.assertEqual(actual[:7], [32, 8, 0, 4, 8, 16, 24])
        self.assertEqual([value.value for value in TaskEventType], actual[11:19])
        pointer = ctypes.POINTER
        signatures = {
            "open": [_native.IrSchedulingHandle, ctypes.c_size_t, pointer(owner), pointer(ctypes.c_uint32)],
            "receive": [owner, ctypes.c_uint32, pointer(event)],
            "get_counters": [owner, pointer(_native.IrC2MetadataCountersV1)],
            "close": [pointer(owner)],
            "event_view": [event, pointer(pointer(record))],
            "event_close": [pointer(event)],
        }
        for suffix, arguments in signatures.items():
            function = getattr(_native, "ams_mel_ir_scheduling_task_events_" + suffix)
            self.assertEqual(function.argtypes, arguments + [_native.CharPointer, ctypes.c_size_t,
                                                             _native.SizePointer])
            self.assertIs(function.restype, ctypes.c_int32)

    def test_private_scheduling_scan_performance_abi(self) -> None:
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-pedantic-errors",
                            "-Wall", "-Wextra", "-Werror", "-I" + str(root / "native/include"),
                            str(root / "native/tests/scheduling_scan_performance_layout_probe.c"),
                            "-o", str(executable)], check=True)
            actual = list(map(int, subprocess.check_output([executable]).split()))
        record = _native.IrScanPerformanceReportV1
        owner = _native.IrSchedulingScanPerformanceMetadataHandle
        event = _native.IrSchedulingScanPerformanceEventHandle
        self.assertEqual(record._fields_, [("commanded", _native.IrScanParamV1),
                                          ("achieved", _native.IrScanParamV1)])
        expected = self._layout(record, "commanded", "achieved")
        expected += self._layout(_native.IrScanParamV1,
            "elevation_defined_with_range_and_altitude",
            "center_az_rad",
            "center_el_rad",
            "center_frame_ref_el",
            "center_frame_ref_az",
            "scan_width_rad",
            "scan_height_rad",
            "scan_type",
            "scan_id",
            "scan_rate_rad_per_second",
            "preferred_revisit_interval_seconds",
            "required_revisit_interval_seconds",
            "max_range_of_interest_m",
            "min_range_of_interest_m",
            "elevation_scan_center_altitude_m",
            "elevation_scan_center_range_m",
            "degradation_method",
        )
        expected += self._layout(_native.IrScanTypeV1,
            "continuous_scan",
            "returning",
            "agile_scan",
        )
        for handle in (owner, event):
            expected += [ctypes.sizeof(handle), ctypes.alignment(handle)]
        expected += [_native.AMS_MEL_IR_METADATA_SCAN_PERFORMANCE_REPORT]
        self.assertEqual(actual, expected)
        pointer = ctypes.POINTER
        signatures = {
            "open": [_native.IrSchedulingHandle, ctypes.c_size_t, pointer(owner), pointer(ctypes.c_uint32)],
            "receive": [owner, ctypes.c_uint32, pointer(event)],
            "get_counters": [owner, pointer(_native.IrC2MetadataCountersV1)],
            "close": [pointer(owner)],
            "event_view": [event, pointer(pointer(record))],
            "event_close": [pointer(event)],
        }
        for suffix, arguments in signatures.items():
            function = getattr(_native, "ams_mel_ir_scheduling_scan_performance_" + suffix)
            self.assertEqual(function.argtypes, arguments + [_native.CharPointer, ctypes.c_size_t,
                                                             _native.SizePointer])
            self.assertIs(function.restype, ctypes.c_int32)

    def test_private_scheduling_task_executing_abi(self) -> None:
        """IRMEL-ADA-013: private raw Scheduling TaskExecutingRep mirror only."""
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-I" + str(root / "native/include"),
                            str(root / "native/tests/scheduling_task_executing_layout_probe.c"), "-o",
                            str(executable)],
                           check=True)
            actual = [int(v) for v in subprocess.check_output([str(executable)], text=True).split()]
        fields = ("command_id", "activity_id", "request_id", "task", "estimated_duration_ns", "track_id",
                  "previous_activity_id", "previous_request_id", "previous_task", "previous_task_status")
        expected = self._layout(_native.IrTaskExecutingRepV1, *fields)
        tasks = ("NO_TASK", "ABORT_TASK", "IRST_CAM_CAL", "CAM_CAL", "IRST_BORESIGHT", "IDLE", "IRST_SCAN",
                 "IRST_POSITION", "IRST_STT", "IRST_MTT", "IRST_UPDATE") + tuple(
                     "RESERVED_%d" % n for n in range(1, 7))
        expected += [getattr(_native, "AMS_MEL_IR_TASK_" + name) for name in tasks]
        expected += [getattr(_native, "AMS_MEL_IR_TASK_COMP_STATUS_" + name)
                     for name in ("NO_TASK", "COMPLETE", "TIMEOUT", "ABORT", "SKIPPED")]
        expected += [_native.AMS_MEL_IR_METADATA_TASK_EXECUTING_REP]
        self.assertEqual(actual, expected)
        self.assertEqual(actual[:2], [48, 8])
        self.assertEqual([name for name, _ in _native.IrTaskExecutingRepV1._fields_], list(fields))
        self.assertEqual(dict(_native.IrTaskExecutingRepV1._fields_)["estimated_duration_ns"], ctypes.c_int64)
        self.assertEqual(dict(_native.IrTaskExecutingRepV1._fields_)["track_id"], ctypes.c_int32)
        pointer = ctypes.POINTER
        owner = _native.IrSchedulingRepMetadataHandle
        event = _native.IrSchedulingRepEventHandle
        signatures = {
            "ams_mel_ir_scheduling_task_executing_open": [_native.IrSchedulingHandle, ctypes.c_size_t,
                                                          pointer(owner), pointer(ctypes.c_uint32)],
            "ams_mel_ir_scheduling_task_executing_receive": [owner, ctypes.c_uint32, pointer(event)],
            "ams_mel_ir_scheduling_task_executing_get_counters": [owner,
                                                                  pointer(_native.IrC2MetadataCountersV1)],
            "ams_mel_ir_scheduling_task_executing_close": [pointer(owner)],
            "ams_mel_ir_scheduling_task_executing_event_view": [
                event, pointer(pointer(_native.IrTaskExecutingRepV1))],
            "ams_mel_ir_scheduling_task_executing_event_close": [pointer(event)],
        }
        for name, arguments in signatures.items():
            function = getattr(_native, name)
            self.assertEqual(_native.BOUND_FUNCTION_NAMES.count(name), 1)
            self.assertEqual(function.argtypes, arguments + [_native.CharPointer, ctypes.c_size_t, _native.SizePointer])
            self.assertIs(function.restype, ctypes.c_int32)
        # PY-MEL-033 adds safe reception (in the private _scheduling_task_executing
        # module) over these unchanged raw mirrors; raw functions, handles, the
        # record and AMS_MEL_IR_TASK_* constants never become public names.
        import ams_mel
        from ams_mel import ir
        for module in (ams_mel, ir):
            public = [n for n in dir(module) if not n.startswith("_")]
            self.assertFalse([n for n in public if "task_executing" in n.lower()])
            self.assertFalse([n for n in public if n.startswith(("Ir", "ams_mel_", "AMS_MEL_"))])

    def test_private_scheduling_ack_abi(self) -> None:
        """IRMEL-ADA-012: private raw Scheduling ExecuteTaskAck mirror only."""
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-I" + str(root / "native/include"),
                            str(root / "native/tests/scheduling_execute_task_ack_layout_probe.c"), "-o",
                            str(executable)],
                           check=True)
            actual = [int(v) for v in subprocess.check_output([str(executable)], text=True).split()]
        expected = self._layout(_native.IrExecuteTaskAckV1, "command_id", "request_id")
        expected += [ctypes.sizeof(_native.IrC2MetadataCountersV1),
                     _native.IrC2MetadataCountersV1.events_received.offset,
                     _native.IrC2MetadataCountersV1.events_dropped_queue_full.offset,
                     _native.IrC2MetadataCountersV1.malformed_or_unsupported.offset,
                     ctypes.alignment(_native.IrC2MetadataCountersV1), 14]
        self.assertEqual(actual, expected)
        self.assertEqual(ctypes.sizeof(_native.IrExecuteTaskAckV1), 8)
        self.assertEqual(dict(_native.IrExecuteTaskAckV1._fields_),
                         {"command_id": ctypes.c_uint32, "request_id": ctypes.c_uint32})
        pointer = ctypes.POINTER
        owner = _native.IrSchedulingAckMetadataHandle
        event = _native.IrSchedulingAckEventHandle
        signatures = {
            "ams_mel_ir_scheduling_execute_task_ack_open": [_native.IrSchedulingHandle, ctypes.c_size_t,
                                                     pointer(owner), pointer(ctypes.c_uint32)],
            "ams_mel_ir_scheduling_execute_task_ack_receive": [owner, ctypes.c_uint32, pointer(event)],
            "ams_mel_ir_scheduling_execute_task_ack_get_counters": [owner,
                                                             pointer(_native.IrC2MetadataCountersV1)],
            "ams_mel_ir_scheduling_execute_task_ack_close": [pointer(owner)],
            "ams_mel_ir_scheduling_execute_task_ack_event_view": [
                event, pointer(pointer(_native.IrExecuteTaskAckV1))],
            "ams_mel_ir_scheduling_execute_task_ack_event_close": [pointer(event)],
        }
        for name, arguments in signatures.items():
            function = getattr(_native, name)
            self.assertEqual(_native.BOUND_FUNCTION_NAMES.count(name), 1)
            self.assertEqual(function.argtypes, arguments + [_native.CharPointer, ctypes.c_size_t, _native.SizePointer])
            self.assertIs(function.restype, ctypes.c_int32)
        # PY-MEL-032 adds safe reception (in the private _scheduling_execute_task_ack
        # module) over these unchanged raw mirrors; raw functions, handles and the
        # record never become public names.
        import ams_mel
        from ams_mel import ir
        for module in (ams_mel, ir):
            public = [n for n in dir(module) if not n.startswith("_")]
            self.assertFalse([n for n in public if "execute_task_ack" in n.lower()])
            self.assertFalse([n for n in public if n.startswith(("Ir", "ams_mel_"))])

    def test_private_image_los_quaternion_abi(self) -> None:
        """PY-MEL-018 reuses the unchanged IRMEL-ADA-010 raw mirror."""
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-I" + str(root / "native/include"),
                            str(root / "native/tests/image_los_quaternion_layout_probe.c"), "-o",
                            str(executable)],
                           check=True)
            actual = [int(v) for v in subprocess.check_output([str(executable)], text=True).split()]
        expected = self._layout(_native.IrLineOfSightQuaternionV1, "system_time_ns", "q_xyzw", "pqr_rps")
        expected += [ctypes.sizeof(_native.IrQuaternionV1)]
        expected += [getattr(_native.IrQuaternionV1, f).offset for f in ("x", "y", "z", "w")]
        expected += [ctypes.sizeof(_native.IrForwardRightDownV1)]
        expected += [getattr(_native.IrForwardRightDownV1, f).offset for f in ("forward", "right", "down")]
        expected += [ctypes.sizeof(_native.IrC2MetadataCountersV1),
                     _native.IrC2MetadataCountersV1.events_received.offset,
                     _native.IrC2MetadataCountersV1.events_dropped_queue_full.offset,
                     _native.IrC2MetadataCountersV1.malformed_or_unsupported.offset,
                     ctypes.alignment(_native.IrC2MetadataCountersV1)]
        self.assertEqual(actual, expected)
        # The record reuses the one canonical quaternion and FRD mirrors.
        fields = dict(_native.IrLineOfSightQuaternionV1._fields_)
        self.assertIs(fields["system_time_ns"], ctypes.c_int64)
        self.assertIs(fields["q_xyzw"], _native.IrQuaternionV1)
        self.assertIs(fields["pqr_rps"], _native.IrForwardRightDownV1)
        pointer = ctypes.POINTER
        owner = _native.IrImageLosQuaternionMetadataHandle
        event = _native.IrImageLosQuaternionEventHandle
        signatures = {
            "ams_mel_ir_image_los_quaternion_open": [_native.IrStreamHandle, ctypes.c_size_t,
                                                     pointer(owner), pointer(ctypes.c_uint32)],
            "ams_mel_ir_image_los_quaternion_receive": [owner, ctypes.c_uint32, pointer(event)],
            "ams_mel_ir_image_los_quaternion_get_counters": [owner,
                                                             pointer(_native.IrC2MetadataCountersV1)],
            "ams_mel_ir_image_los_quaternion_close": [pointer(owner)],
            "ams_mel_ir_image_los_quaternion_event_view": [
                event, pointer(pointer(_native.IrLineOfSightQuaternionV1))],
            "ams_mel_ir_image_los_quaternion_event_close": [pointer(event)],
        }
        for name, arguments in signatures.items():
            function = getattr(_native, name)
            self.assertEqual(_native.BOUND_FUNCTION_NAMES.count(name), 1)
            self.assertEqual(function.argtypes, arguments + [_native.CharPointer, ctypes.c_size_t, _native.SizePointer])
            self.assertIs(function.restype, ctypes.c_int32)
        # Public reception adds no second raw quaternion or FRD representation.
        import ams_mel
        from ams_mel import _los_quaternion, _optical_distortion_map
        self.assertIs(ams_mel.Quaternion, _los_quaternion.Quaternion)
        self.assertIs(_los_quaternion.ForwardRightDown,
                      _optical_distortion_map.ForwardRightDown)

    def test_private_image_odm_abi(self) -> None:
        """IRMEL-ADA-009 raw layout/signatures remain unchanged by PY-MEL-017."""
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-I" + str(root / "native/include"),
                            str(root / "native/tests/image_odm_layout_probe.c"), "-o", str(executable)],
                           check=True)
            actual = [int(v) for v in subprocess.check_output([str(executable)], text=True).split()]
        expected = self._layout(_native.IrForwardRightDownV1, "forward", "right", "down")
        expected += [ctypes.sizeof(_native.IrForwardRightDownSpanV1), _native.IrForwardRightDownSpanV1.size.offset]
        expected += [ctypes.sizeof(_native.IrRowColSpanV1), _native.IrRowColSpanV1.size.offset]
        expected += self._layout(_native.IrOpticalDistortionMapV1, "width", "height", "right_size",
                                 "down_size", "pixels_per_odm", "right_min", "right_max", "down_min",
                                 "down_max", "frd", "row_col")
        expected += [ctypes.sizeof(_native.IrRowColV1), _native.IrRowColV1.column.offset]
        expected += [ctypes.sizeof(_native.IrC2MetadataCountersV1),
                     _native.IrC2MetadataCountersV1.events_dropped_queue_full.offset,
                     _native.IrC2MetadataCountersV1.malformed_or_unsupported.offset]
        self.assertEqual(actual, expected)
        # The RowCol span reuses the one canonical RowCol mirror.
        self.assertIs(dict(_native.IrRowColSpanV1._fields_)["data"]._type_, _native.IrRowColV1)
        self.assertIs(dict(_native.IrForwardRightDownSpanV1._fields_)["data"]._type_,
                      _native.IrForwardRightDownV1)
        pointer = ctypes.POINTER
        owner = _native.IrImageOdmMetadataHandle
        event = _native.IrImageOdmEventHandle
        signatures = {
            "ams_mel_ir_image_odm_open": [_native.IrStreamHandle, ctypes.c_size_t, pointer(owner),
                                          pointer(ctypes.c_uint32)],
            "ams_mel_ir_image_odm_receive": [owner, ctypes.c_uint32, pointer(event)],
            "ams_mel_ir_image_odm_get_counters": [owner, pointer(_native.IrC2MetadataCountersV1)],
            "ams_mel_ir_image_odm_close": [pointer(owner)],
            "ams_mel_ir_image_odm_event_view": [event, pointer(pointer(_native.IrOpticalDistortionMapV1))],
            "ams_mel_ir_image_odm_event_close": [pointer(event)],
        }
        for name, arguments in signatures.items():
            function = getattr(_native, name)
            self.assertEqual(_native.BOUND_FUNCTION_NAMES.count(name), 1)
            self.assertEqual(function.argtypes, arguments + [_native.CharPointer, ctypes.c_size_t, _native.SizePointer])
            self.assertIs(function.restype, ctypes.c_int32)
        # PY-MEL-017 adds safe reception without changing this raw ABI.
        import ams_mel
        self.assertTrue({"OpticalDistortionMap", "OpticalDistortionMapOpenError",
                         "OpticalDistortionMapStream"}.issubset(ams_mel.__all__))

    def test_private_c2_system_response_abi(self) -> None:
        import ams_mel

        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-I" + str(root / "native/include"),
                            str(root / "native/tests/c2_system_response_layout_probe.c"), "-o", str(executable)],
                           check=True)
            actual = [int(v) for v in subprocess.check_output([str(executable)], text=True).split()]
        expected = self._layout(_native.IrSystemTrackDataResponseV1, "system_time_ns", "command_id",
                                "request_id", "track_id", "range_m", "range_rate_mps", "range_error_m",
                                "range_rate_error_mps", "az_el_valid", "range_valid", "inertial_az_el",
                                "az_el_error")
        expected += self._layout(_native.IrC2SystemResponseResultV1, "status", "error_code")
        expected += [ctypes.sizeof(_native.IrCommandStatusV1), _native.IrCommandStatusV1.reason_description.offset]
        self.assertEqual(actual, expected)
        # Distinct from the Track overload result type, same generic status.
        self.assertIsNot(_native.IrC2SystemResponseResultV1, _native.IrTrackSystemResponseResultV1)
        pointer = ctypes.POINTER
        request = _native.IrC2SystemResponseRequestHandle
        signatures = {
            "ams_mel_ir_c2_submit_system_track_data_response": [
                _native.IrC2Handle, pointer(_native.IrSystemTrackDataResponseV1), pointer(request)],
            "ams_mel_ir_c2_system_response_request_wait": [
                request, ctypes.c_uint32, pointer(_native.IrC2SystemResponseResultV1)],
            "ams_mel_ir_c2_system_response_request_close": [pointer(request)],
        }
        for name, arguments in signatures.items():
            function = getattr(_native, name)
            self.assertEqual(_native.BOUND_FUNCTION_NAMES.count(name), 1)
            self.assertFalse(hasattr(ams_mel, name))
            self.assertFalse(hasattr(ams_mel.ir, name))
            self.assertEqual(function.argtypes, arguments + [_native.CharPointer, ctypes.c_size_t, _native.SizePointer])
            self.assertIs(function.restype, ctypes.c_int32)

    def test_private_track_system_response_signatures(self) -> None:
        import ams_mel

        pointer = ctypes.POINTER
        request = _native.IrTrackSystemResponseRequestHandle
        # Opaque handle typedefs map to c_void_p in ctypes. The function
        # and result types, not Python pointer identity, select the family.
        self.assertIsNot(_native.IrTrackSystemResponseResultV1, _native.IrC2SystemResponseResultV1)
        self.assertEqual(_native.IrTrackSystemResponseResultV1._fields_,
                         _native.IrC2SystemResponseResultV1._fields_)
        signatures = {
            "ams_mel_ir_track_submit_system_track_data_response": [
                _native.IrTrackHandle, pointer(_native.IrSystemTrackDataResponseV1), pointer(request)],
            "ams_mel_ir_track_system_response_request_wait": [
                request, ctypes.c_uint32, pointer(_native.IrTrackSystemResponseResultV1)],
            "ams_mel_ir_track_system_response_request_close": [pointer(request)],
        }
        for name, arguments in signatures.items():
            with self.subTest(name=name):
                function = getattr(_native, name)
                self.assertEqual(_native.BOUND_FUNCTION_NAMES.count(name), 1)
                self.assertFalse(hasattr(ams_mel, name))
                self.assertFalse(hasattr(ams_mel.ir, name))
                self.assertEqual(function.argtypes,
                                 arguments + [_native.CharPointer, ctypes.c_size_t, _native.SizePointer])
                self.assertIs(function.restype, ctypes.c_int32)

    def test_private_erase_abi(self) -> None:
        import ams_mel
        from ams_mel import _erase_command

        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-I" + str(root / "native/include"),
                            str(root / "native/tests/erase_layout_probe.c"), "-o", str(executable)], check=True)
            actual = [int(v) for v in subprocess.check_output([str(executable)], text=True).split()]
        expected = self._layout(_native.IrEraseCommandV1, "command_id", "erase_type")
        expected += self._layout(_native.IrEraseResultV1, "erase_type", "error_code")
        self.assertEqual(actual, expected)
        alternatives = {
            "ZEROIZE": _native.AMS_MEL_IR_ERASE_ZEROIZE,
            "CLASSIFIED_DATA_ERASE": _native.AMS_MEL_IR_ERASE_CLASSIFIED_DATA_ERASE,
            "DISABLE": _native.AMS_MEL_IR_ERASE_DISABLE,
            "CDE_AND_ZEROIZE": _native.AMS_MEL_IR_ERASE_CDE_AND_ZEROIZE,
        }
        self.assertEqual(list(alternatives.values()), list(range(4)))
        self.assertEqual(dict(ams_mel.EraseCommandType.__members__), alternatives)
        self.assertIs(_erase_command._native, _native)
        pointer = ctypes.POINTER
        request = _native.IrEraseRequestHandle
        signatures = {
            "ams_mel_ir_c2_submit_erase": [_native.IrC2Handle, pointer(_native.IrEraseCommandV1), pointer(request)],
            "ams_mel_ir_erase_request_wait": [request, ctypes.c_uint32, pointer(_native.IrEraseResultV1)],
            "ams_mel_ir_erase_request_close": [pointer(request)],
        }
        for name, arguments in signatures.items():
            function = getattr(_native, name)
            self.assertEqual(_native.BOUND_FUNCTION_NAMES.count(name), 1)
            self.assertFalse(hasattr(ams_mel, name))
            self.assertFalse(hasattr(ams_mel.ir, name))
            self.assertEqual(function.argtypes, arguments + [_native.CharPointer, ctypes.c_size_t, _native.SizePointer])
            self.assertIs(function.restype, ctypes.c_int32)

    def test_private_calibration_configuration_abi(self) -> None:
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-I" + str(root / "native/include"),
                            str(root / "native/tests/calibration_configuration_layout_probe.c"),
                            "-o", str(executable)], check=True)
            actual = [int(value) for value in subprocess.check_output([str(executable)], text=True).split()]
        expected = []
        expected.extend(self._layout(_native.IrCalibrationConfigurationCommandV1, 'command_id', 'request_id'))
        expected.extend(self._layout(_native.IrSubsystemCalibrationV1, 'calibration_id', 'accepted_interface', 'calibration_item_names', 'subsystem_component_ids', 'capability_ids'))
        expected.extend(self._layout(_native.IrCalibrationConfigurationV1, 'data', 'size'))
        expected.extend(self._layout(_native.IrCalibrationConfigurationResultV1, 'configuration', 'error_code'))
        expected.extend([_native.AMS_MEL_IR_CALIBRATION_NOT_SET,
                         _native.AMS_MEL_IR_CALIBRATION_COMMAND,
                         _native.AMS_MEL_IR_CALIBRATION_STATE_COMMAND])
        self.assertEqual(actual, expected)
        request = _native.IrCalibrationConfigurationRequestHandle
        metadata = _native.IrCalibrationConfigurationMetadataHandle
        event = _native.IrCalibrationConfigurationEventHandle
        pointer = ctypes.POINTER
        signatures = {
            "ams_mel_ir_c2_submit_calibration_configuration":
                [_native.IrC2Handle, pointer(_native.IrCalibrationConfigurationCommandV1), pointer(request)],
            "ams_mel_ir_calibration_configuration_request_wait":
                [request, ctypes.c_uint32, pointer(_native.IrCalibrationConfigurationResultV1)],
            "ams_mel_ir_calibration_configuration_request_close": [pointer(request)],
            "ams_mel_ir_c2_calibration_configuration_open":
                [_native.IrC2Handle, ctypes.c_size_t, pointer(metadata), pointer(ctypes.c_uint32)],
            "ams_mel_ir_calibration_configuration_receive":
                [metadata, ctypes.c_uint32, pointer(event)],
            "ams_mel_ir_calibration_configuration_get_counters":
                [metadata, pointer(_native.IrC2MetadataCountersV1)],
            "ams_mel_ir_calibration_configuration_close": [pointer(metadata)],
            "ams_mel_ir_calibration_configuration_event_view":
                [event, pointer(pointer(_native.IrCalibrationConfigurationV1))],
            "ams_mel_ir_calibration_configuration_event_close": [pointer(event)],
        }
        self.assertEqual(len(signatures), 9)
        diagnostic = [_native.CharPointer, ctypes.c_size_t, _native.SizePointer]
        for name, arguments in signatures.items():
            with self.subTest(binding=name):
                function = getattr(_native, name)
                self.assertEqual(_native.BOUND_FUNCTION_NAMES.count(name), 1)
                self.assertEqual(function.argtypes, arguments + diagnostic)
                self.assertIs(function.restype, ctypes.c_int32)

    def test_private_calibration_status_abi(self) -> None:
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "layout"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-I" + str(root / "native/include"),
                            str(root / "native/tests/calibration_status_layout_probe.c"),
                            "-o", str(executable)], check=True)
            actual = [int(value) for value in subprocess.check_output([str(executable)], text=True).split()]
        expected = []
        expected.extend(self._layout(_native.IrCalibrationStatusCommandV1, 'command_id', 'request_id'))
        expected.extend(self._layout(_native.IrCompletedCalibrationItemV1, 'item_name', 'result', 'fail_reason'))
        expected.extend(self._layout(_native.IrCompletedCalibrationItemSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.IrCompletedCalibrationV1, 'calibration_id', 'time_tag_ns', 'result',
                                     'fail_reason', 'calibration_items'))
        expected.extend(self._layout(_native.IrCompletedCalibrationSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.IrCalibrationStatusV1, 'active_calibration_ids', 'completed_calibrations'))
        expected.extend(self._layout(_native.IrCalibrationStatusResultV1, 'status', 'error_code'))
        expected.extend([_native.AMS_MEL_IR_CALIBRATION_RESULT_NOT_SET,
                         _native.AMS_MEL_IR_CALIBRATION_RESULT_COMPLETED,
                         _native.AMS_MEL_IR_CALIBRATION_RESULT_FAILED,
                         _native.AMS_MEL_IR_CALIBRATION_RESULT_INTERRUPTED,
                         _native.AMS_MEL_IR_CALIBRATION_RESULT_NOT_CALIBRATED])
        self.assertEqual(actual, expected)
        request = _native.IrCalibrationStatusRequestHandle
        metadata = _native.IrCalibrationStatusMetadataHandle
        event = _native.IrCalibrationStatusEventHandle
        pointer = ctypes.POINTER
        signatures = {
            "ams_mel_ir_c2_submit_calibration_status":
                [_native.IrC2Handle, pointer(_native.IrCalibrationStatusCommandV1), pointer(request)],
            "ams_mel_ir_calibration_status_request_wait":
                [request, ctypes.c_uint32, pointer(_native.IrCalibrationStatusResultV1)],
            "ams_mel_ir_calibration_status_request_close": [pointer(request)],
            "ams_mel_ir_c2_calibration_status_open":
                [_native.IrC2Handle, ctypes.c_size_t, pointer(metadata), pointer(ctypes.c_uint32)],
            "ams_mel_ir_calibration_status_receive": [metadata, ctypes.c_uint32, pointer(event)],
            "ams_mel_ir_calibration_status_get_counters": [metadata, pointer(_native.IrC2MetadataCountersV1)],
            "ams_mel_ir_calibration_status_close": [pointer(metadata)],
            "ams_mel_ir_calibration_status_event_view": [event, pointer(pointer(_native.IrCalibrationStatusV1))],
            "ams_mel_ir_calibration_status_event_close": [pointer(event)],
        }
        self.assertEqual(len(signatures), 9)
        diagnostic = [_native.CharPointer, ctypes.c_size_t, _native.SizePointer]
        for name, arguments in signatures.items():
            with self.subTest(binding=name):
                function = getattr(_native, name)
                self.assertEqual(_native.BOUND_FUNCTION_NAMES.count(name), 1)
                self.assertEqual(function.argtypes, arguments + diagnostic)
                self.assertIs(function.restype, ctypes.c_int32)

    def test_private_common_channel_signatures_are_exact(self) -> None:
        """Task 032B1: private raw ctypes shapes of the nine Channel exports."""
        diagnostic = [
            _native.CharPointer, ctypes.c_size_t, _native.SizePointer
        ]
        handle = _native.IrChannelHandle
        expected = {
            "ams_mel_ir_channel_from_c2": [_native.IrC2Handle],
            "ams_mel_ir_channel_from_stream": [_native.IrStreamHandle],
            "ams_mel_ir_channel_from_health": [_native.IrHealthHandle],
            "ams_mel_ir_channel_from_instrumentation": [
                _native.IrInstrumentationHandle
            ],
            "ams_mel_ir_channel_from_track": [_native.IrTrackHandle],
            "ams_mel_ir_channel_from_stacked": [_native.IrStackedHandle],
            "ams_mel_ir_channel_from_scheduling": [_native.IrSchedulingHandle],
        }
        for name, source in expected.items():
            function = getattr(_native, name)
            self.assertEqual(
                function.argtypes,
                [*source, ctypes.POINTER(handle), *diagnostic],
                name,
            )
            self.assertIs(function.restype, ctypes.c_int32)
        self.assertEqual(
            _native.ams_mel_ir_channel_send_keepalive.argtypes,
            [handle, ctypes.POINTER(_native.IrReturnRequestHandle), *diagnostic],
        )
        self.assertEqual(
            _native.ams_mel_ir_channel_submit_comms_test.argtypes,
            [
                handle,
                ctypes.POINTER(_native.IrChannelCommsTestRequestV1),
                ctypes.POINTER(_native.IrChannelCommsRequestHandle),
                *diagnostic,
            ],
        )
        self.assertEqual(
            _native.ams_mel_ir_channel_get_capabilities.argtypes,
            [
                handle,
                ctypes.POINTER(_native.IrChannelCapabilityHandle),
                *diagnostic,
            ],
        )
        self.assertEqual(
            _native.ams_mel_ir_channel_close.argtypes,
            [ctypes.POINTER(handle), *diagnostic],
        )
        self.assertEqual(
            _native.ams_mel_ir_channel_disable.argtypes,
            [handle, ctypes.POINTER(ctypes.c_uint32), *diagnostic],
        )
        for name in ("ams_mel_ir_channel_register_buffer", "ams_mel_ir_channel_unregister_buffer"):
            self.assertEqual(getattr(_native, name).argtypes,
                             [handle, _native.IrBufferHandle, ctypes.POINTER(ctypes.c_uint32), *diagnostic])
        for name in (
            "ams_mel_ir_channel_send_keepalive",
            "ams_mel_ir_channel_submit_comms_test",
            "ams_mel_ir_channel_get_capabilities",
            "ams_mel_ir_channel_disable",
            "ams_mel_ir_channel_register_buffer",
            "ams_mel_ir_channel_unregister_buffer",
            "ams_mel_ir_channel_close",
        ):
            self.assertIs(getattr(_native, name).restype, ctypes.c_int32)

    def test_channel_disable_c11_and_ctypes_agree(self) -> None:
        source = """
#include <ams_mel/abi.h>
typedef ams_mel_status_t (*disable_signature)(const ams_mel_ir_channel *,
    uint32_t *, char *, size_t, size_t *);
_Static_assert(_Generic(&ams_mel_ir_channel_disable, disable_signature: 1, default: 0),
    "standalone Disable signature changed");
"""
        root = Path(__file__).resolve().parents[2]
        subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                        "-pedantic-errors", "-fsyntax-only", "-I", str(root / "native/include"),
                        "-x", "c", "-"], input=source, text=True, check=True)
        disable = _native.ams_mel_ir_channel_disable
        self.assertEqual(disable.argtypes, [_native.IrChannelHandle, ctypes.POINTER(ctypes.c_uint32),
                                           _native.CharPointer, ctypes.c_size_t, _native.SizePointer])
        self.assertIs(disable.restype, ctypes.c_int32)

    def test_private_common_channel_null_preconditions(self) -> None:
        channel = _native.IrChannelHandle()
        self.assertEqual(
            _native.ams_mel_ir_channel_from_c2(
                None, ctypes.byref(channel), None, 0, None
            ),
            _native.AMS_MEL_INVALID_ARGUMENT,
        )
        self.assertIsNone(channel.value)
        self.assertEqual(
            _native.ams_mel_ir_channel_close(
                ctypes.byref(channel), None, 0, None
            ),
            _native.AMS_MEL_OK,
        )
        self.assertIsNone(channel.value)

    def test_mono8_snapshot_signatures(self) -> None:
        from ctypes import POINTER, c_char, c_int32, c_size_t, c_uint32

        owner = _native.IrFrameSnapshotHandle
        diagnostics = [POINTER(c_char), c_size_t, POINTER(c_size_t)]
        for function, args in (
            (_native.ams_mel_ir_stream_receive_snapshot, [_native.IrStreamHandle, c_uint32, POINTER(owner)]),
            (_native.ams_mel_ir_frame_snapshot_view, [owner, POINTER(POINTER(_native.IrFrameSnapshotV1))]),
            (_native.ams_mel_ir_frame_snapshot_close, [POINTER(owner)]),
        ):
            self.assertEqual(function.argtypes, args + diagnostics)
            self.assertIs(function.restype, c_int32)

    def test_versioned_image_acquisition_signatures(self) -> None:
        from ctypes import POINTER, c_char, c_int32, c_size_t, c_uint32

        diagnostics = [POINTER(c_char), c_size_t, POINTER(c_size_t)]
        for function, args in (
            (_native.ams_mel_ir_stream_open_v2, [_native.SessionHandle, POINTER(_native.IrStreamConfigV1),
                                               POINTER(_native.IrAcquisitionV1), POINTER(_native.IrStreamHandle)]),
            (_native.ams_mel_ir_stream_receive_snapshot_v2, [
                _native.IrStreamHandle, c_uint32, POINTER(_native.IrFrameSnapshotHandle),
                POINTER(_native.IrRepresentationV1),
            ]),
        ):
            self.assertEqual(function.argtypes, args + diagnostics)
            self.assertIs(function.restype, c_int32)

    def test_ctypes_declarations_match_compiled_ir_header(self) -> None:
        actual = abi_support.compiled_probe(self, "abi_probe_ir.c")
        expected = []
        expected.extend([
            _native.AMS_MEL_IR_CHANNEL_IRST_IMAGE,
            _native.AMS_MEL_IR_CHANNEL_COMMAND_AND_CONTROL,
            _native.AMS_MEL_IR_MFA_MODE_UNUSED,
            _native.AMS_MEL_IR_MFA_MODE_TASK_SCHED,
            _native.AMS_MEL_IR_MFA_MODE_SCAN_VOLUME_SCHED,
            _native.AMS_MEL_IR_MFA_MODE_SCAN_BAR_SCHED,
            *range(_native.AMS_MEL_IR_MFA_STATE_NOT_SET,
                               _native.AMS_MEL_IR_MFA_STATE_MAX_EXCLUSIVE + 1),
            _native.AMS_MEL_IR_COORD_FRAME_INERTIAL,
            _native.AMS_MEL_IR_COORD_FRAME_AIRCRAFT,
            _native.AMS_MEL_IR_DEGRADATION_CAPACITY,
            _native.AMS_MEL_IR_DEGRADATION_VOLUME,
            _native.AMS_MEL_IR_DEGRADATION_RANGE,
            _native.AMS_MEL_IR_DEGRADATION_REVISIT,
            _native.AMS_MEL_IR_RETURN_SUCCESS,
            _native.AMS_MEL_IR_RETURN_BAD_POINTER,
            _native.AMS_MEL_IR_RETURN_FAIL,
            _native.AMS_MEL_IR_RETURN_NOT_SUPPORTED,
            _native.AMS_MEL_IR_RETURN_NOT_IMPLEMENTED,
            _native.AMS_MEL_IR_PIXEL_MONO,
            _native.AMS_MEL_IR_PIXEL_RGB,
            _native.AMS_MEL_IR_PIXEL_BAYER,
            _native.AMS_MEL_IR_BAND_INVALID,
            _native.AMS_MEL_IR_BAND_MULTIBAND,
            _native.AMS_MEL_IR_BAND_IR_FAR,
            _native.AMS_MEL_IR_BAND_IR_NEAR,
            _native.AMS_MEL_IR_BAND_IR_LONGWAVE,
            _native.AMS_MEL_IR_BAND_IR_MIDWAVE,
            _native.AMS_MEL_IR_BAND_IR_SHORTWAVE,
            _native.AMS_MEL_IR_BAND_VISIBLE_WHITE,
            _native.AMS_MEL_IR_BAND_VISIBLE_RED,
            _native.AMS_MEL_IR_BAND_VISIBLE_GREEN,
            _native.AMS_MEL_IR_BAND_VISIBLE_BLUE,
            _native.AMS_MEL_IR_BAND_UVA,
            _native.AMS_MEL_IR_BAND_UVB,
            _native.AMS_MEL_IR_BAND_UVC,
            _native.AMS_MEL_IR_BAND_UV_VACUUM,
            _native.AMS_MEL_IR_IMAGE_STARING,
            _native.AMS_MEL_IR_IMAGE_SCANNING,
            _native.AMS_MEL_IR_IMAGE_RESERVED13,
            _native.AMS_MEL_IR_IMAGE_FLAG_SCAN_FIRST,
            _native.AMS_MEL_IR_IMAGE_FLAG_SCAN_LAST,
            _native.AMS_MEL_IR_IMAGE_FLAG_STARE_SNAPSHOT,
            _native.AMS_MEL_IR_IMAGE_FLAG_STARE_ROLLING,
            _native.AMS_MEL_IR_ORIENTATION_EULER,
            _native.AMS_MEL_IR_ORIENTATION_QUATERNION,
            _native.AMS_MEL_IR_FLIP_NONE,
            _native.AMS_MEL_IR_FLIP_VERTICAL,
            _native.AMS_MEL_IR_FLIP_HORIZONTAL,
            _native.AMS_MEL_IR_FLIP_BOTH,
        ])
        expected.extend(self._layout(_native.IrScanTypeV1,
            "continuous_scan", "returning", "agile_scan"))
        expected.extend(self._layout(_native.IrScanParamV1,
            "elevation_defined_with_range_and_altitude", "center_az_rad",
            "center_el_rad", "center_frame_ref_el", "center_frame_ref_az",
            "scan_width_rad", "scan_height_rad", "scan_type", "scan_id",
            "scan_rate_rad_per_second", "preferred_revisit_interval_seconds",
            "required_revisit_interval_seconds", "max_range_of_interest_m",
            "min_range_of_interest_m", "elevation_scan_center_altitude_m",
            "elevation_scan_center_range_m", "degradation_method"))
        expected.extend(self._layout(_native.IrModeCommandV1,
            "command_id", "state", "mode", "scan_parameters"))
        expected.extend(self._layout(_native.IrBitCommandV1,
            "command_id", "initiate_bit_ids", "cancel_bit_ids", "clear_fault_codes"))
        expected.extend(self._layout(_native.IrConfigSetCommandV1,
            "command_id", "system_time_ns", "config"))
        expected.extend(
            self._layout(
                _native.IrStreamConfigV1,
                "channel_type", "channel_id", "platform_id", "sensor_location",
                "buffer_count", "buffer_size", "queue_capacity",
            )
        )
        expected.extend(
            self._layout(
                _native.IrC2ConfigV1,
                "channel_type", "channel_id", "platform_id", "sensor_location",
            )
        )
        expected.extend(
            self._layout(_native.IrModeResultV1, "mode", "error_code")
        )
        expected.extend(
            self._layout(_native.IrReturnResultV1, "value", "error_code")
        )
        expected.extend(
            self._layout(
                _native.IrFrameV1,
                "system_time_ns", "integration_time_ns", "width", "height",
                "bits_per_pixel", "number_of_bands", "horizontal_fov_rad",
                "vertical_fov_rad", "pixel_format", "frame_id", "subframe_id",
                "subframe_total", "image_type", "image_flip", "image_flags",
                "dither_row", "dither_column", "row_offset", "column_offset",
                "band_index", "reserved", "pixels", "pixel_capacity",
                "pixel_required",
            )
        )
        expected.extend(
            self._layout(
                _native.IrStreamCountersV1,
                "frames_received", "frames_dropped_queue_full",
                "malformed_or_unsupported_frames",
            )
        )
        expected.extend(self._layout(_native.IrContributingSensorV1, 'location', 'sensor_id'))
        expected.extend(self._layout(_native.IrDirectionalV1, 'x', 'y', 'z'))
        expected.extend(self._layout(_native.IrQuaternionV1, 'x', 'y', 'z', 'w'))
        expected.extend(self._layout(_native.IrNavErrorV1, 'x', 'y', 'z', 'w'))
        expected.extend(self._layout(_native.IrUncertaintyV1, 'sensor_uncertainties', 'platform_uncertainties'))
        expected.extend(self._layout(_native.IrOrientationV1, 'kind', 'euler', 'quaternion'))
        expected.extend(self._layout(_native.IrSensorInertialStateV1, 'system_time_ns', 'q_xyzw', 'q_ecef_xyzw', 'sensor_position', 'sensor_velocity', 'uncertainties'))
        expected.extend(self._layout(_native.IrSensorInertialStateSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.IrSensorNavStateV1, 'position', 'position_error', 'velocity', 'velocity_error', 'acceleration', 'acceleration_error', 'orientation', 'orientation_error', 'orientation_velocity', 'orientation_velocity_error', 'orientation_acceleration', 'orientation_acceleration_error', 'coordinate_system'))
        expected.extend(self._layout(_native.IrSensorNavStateSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.IrAcquisitionV1, 'profile', 'bit_depth', 'byte_order', 'alignment'))
        expected.extend(self._layout(_native.IrRepresentationV1, 'admitted', 'row_pitch_bytes'))
        expected.append(_native.AMS_MEL_IR_TIGHT_F32)
        expected.extend([
            _native.AMS_MEL_IR_TIGHT_U8, _native.AMS_MEL_IR_TIGHT_U16,
            _native.AMS_MEL_IR_ORDER_LITTLE, _native.AMS_MEL_IR_ORDER_BIG,
            _native.AMS_MEL_IR_ALIGN_FULL, _native.AMS_MEL_IR_ALIGN_LSB, _native.AMS_MEL_IR_ALIGN_MSB,
        ])
        expected.extend(self._layout(_native.IrFrameSnapshotV1, 'system_time_ns', 'integration_time_ns', 'width', 'height', 'bits_per_pixel', 'number_of_bands', 'horizontal_fov_rad', 'vertical_fov_rad', 'contributing_sensor', 'pixel_format', 'frame_id', 'subframe_id', 'subframe_total', 'image_type', 'image_flip', 'image_flags', 'dither_row', 'dither_column', 'row_offset', 'column_offset', 'sensor_inertial_states', 'sensor_nav_states', 'band_index', 'pixels'))
        expected.extend([
            ctypes.sizeof(_native.IrFrameSnapshotHandle),
            ctypes.alignment(_native.IrFrameSnapshotHandle),
            _native.AMS_MEL_IR_C2_METADATA_COMMAND_STATUS,
            _native.AMS_MEL_IR_C2_METADATA_BIT_CONFIGURATION,
            _native.AMS_MEL_IR_C2_METADATA_BIT_STATUS,
            _native.AMS_MEL_IR_C2_SELECT_BIT_CONFIGURATION,
            _native.AMS_MEL_IR_C2_SELECT_COMMAND_STATUS,
            _native.AMS_MEL_IR_C2_SELECT_BIT_STATUS,
            _native.AMS_MEL_IR_TRACK_SELECT_IRST_TRACK_REPORT,
            _native.AMS_MEL_IR_TRACK_SELECT_CANDIDATE_OBJECT_MESSAGE,
            _native.AMS_MEL_IR_TRACK_SELECT_REQUEST_SYSTEM_TRACK_DATA,
            _native.AMS_MEL_IR_TRACK_SELECT_CANDIDATE_OBJECT_PREPROC_MESSAGE,
            _native.AMS_MEL_IR_IMAGE_METADATA_BAD_PIXEL_LIST,
            _native.AMS_MEL_IR_IMAGE_METADATA_LINE_OF_SIGHT_REPORT,
            _native.AMS_MEL_IR_IMAGE_METADATA_LINE_OF_SIGHT_EULER,
            _native.AMS_MEL_IR_IMAGE_METADATA_NAVIGATION_RESPONSE,
            _native.AMS_MEL_IR_BAD_PIXEL_REASON_UNKNOWN,
            _native.AMS_MEL_IR_IMAGE_SELECT_BAD_PIXEL_LIST,
            _native.AMS_MEL_IR_IMAGE_SELECT_LINE_OF_SIGHT_REPORT,
            _native.AMS_MEL_IR_IMAGE_SELECT_LINE_OF_SIGHT_EULER,
            _native.AMS_MEL_IR_IMAGE_SELECT_NAVIGATION_RESPONSE,
            _native.AMS_MEL_IR_HEALTH_SELECT_MFA_STATUS,
            _native.AMS_MEL_IR_HEALTH_SELECT_BIT_STATUS,
            _native.AMS_MEL_IR_HEALTH_SELECT_SUBSYSTEM_STATUS,
            _native.AMS_MEL_IR_HEALTH_SELECT_DISCRETE_STATUS,
            _native.AMS_MEL_IR_HEALTH_SELECT_SECURITY_AUDIT,
            _native.AMS_MEL_IR_HEALTH_SELECT_MFA_STATUS_DETAILED,
            _native.AMS_MEL_IR_COMMAND_NOT_SET,
            _native.AMS_MEL_IR_COMMAND_RECEIVED,
            _native.AMS_MEL_IR_COMMAND_ACCEPTED,
            _native.AMS_MEL_IR_COMMAND_REJECTED,
            _native.AMS_MEL_IR_COMMAND_CANCELLED,
            _native.AMS_MEL_IR_CANNOT_COMPLY_NOT_SET,
            _native.AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_ATTEMPTS,
            _native.AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_ENDURANCE,
            _native.AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_CLASSIFICATION,
            _native.AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_FOR_FOV_LIMIT,
            _native.AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_GATING,
            _native.AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_MANEUVER_LIMIT,
            _native.AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_OP,
            _native.AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_OCCLUSION,
            _native.AMS_MEL_IR_CANNOT_COMPLY_CAPABILITY_RANGE,
            _native.AMS_MEL_IR_CANNOT_COMPLY_CAPABILITY_PERFORMANCE,
            _native.AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_RF,
            _native.AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_ROUTE,
            _native.AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_SAFETY,
            _native.AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_TARGET_ANGLE,
            _native.AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_TIME,
            _native.AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_SYSTEM,
            _native.AMS_MEL_IR_CANNOT_COMPLY_INFEASIBLE_ROUTE,
            _native.AMS_MEL_IR_CANNOT_COMPLY_MISSION_EVENT,
            _native.AMS_MEL_IR_CANNOT_COMPLY_STATE_OR_SETTINGS,
            _native.AMS_MEL_IR_CANNOT_COMPLY_STATE_OR_SETTINGS_CHANGE,
            _native.AMS_MEL_IR_CANNOT_COMPLY_SYSTEM_UNAVAILABLE,
            _native.AMS_MEL_IR_CANNOT_COMPLY_SYSTEM_FAULT,
            _native.AMS_MEL_IR_CANNOT_COMPLY_SYSTEM_CONFLICT,
            _native.AMS_MEL_IR_CANNOT_COMPLY_SUBSYSTEM_UNAVAILABLE,
            _native.AMS_MEL_IR_CANNOT_COMPLY_SUBSYSTEM_FAULT,
            _native.AMS_MEL_IR_CANNOT_COMPLY_CAPABILITY_FAULT,
            _native.AMS_MEL_IR_CANNOT_COMPLY_CAPABILITY_PRECEDENCE,
            _native.AMS_MEL_IR_CANNOT_COMPLY_CAPABILITY_UNAVAILABLE,
            _native.AMS_MEL_IR_CANNOT_COMPLY_INSUFFICIENT_RESOURCES,
            _native.AMS_MEL_IR_CANNOT_COMPLY_RANKING,
            _native.AMS_MEL_IR_CANNOT_COMPLY_WEATHER,
            _native.AMS_MEL_IR_CANNOT_COMPLY_INELIGIBLE_CONTROL_SOURCE,
            _native.AMS_MEL_IR_CANNOT_COMPLY_DEPENDENCY_PREDECESSOR,
            _native.AMS_MEL_IR_CANNOT_COMPLY_DEPENDENCY_ALL_OR_NOTHING,
            _native.AMS_MEL_IR_CANNOT_COMPLY_DEPENDENCY_EITHER_OR,
            _native.AMS_MEL_IR_CANNOT_COMPLY_INIT_CRITERIA_NOT_MET,
            _native.AMS_MEL_IR_CANNOT_COMPLY_UNKNOWN_ID,
            _native.AMS_MEL_IR_CANNOT_COMPLY_INVALID_INPUT_PARAMETER,
            _native.AMS_MEL_IR_CANNOT_COMPLY_INPUT_OTHER,
            _native.AMS_MEL_IR_CANNOT_COMPLY_MDF_ACTIVATION_ERROR,
            _native.AMS_MEL_IR_CANNOT_COMPLY_MULTIPLE,
            _native.AMS_MEL_IR_CANNOT_COMPLY_CANCELLED,
            _native.AMS_MEL_IR_CANNOT_COMPLY_OTHER,
            _native.AMS_MEL_IR_CANNOT_COMPLY_UNKNOWN,
            _native.AMS_MEL_IR_CANNOT_COMPLY_ABORTED,
            _native.AMS_MEL_IR_CANNOT_COMPLY_ALIGNMENT_MANEUVER,
        ])
        expected.extend(self._layout(_native.IrCommandStatusV1, 'command_id', 'state', 'reason_id', 'reason_description'))
        expected.extend(self._layout(_native.IrC2MetadataEventV1, 'kind', 'command_status', 'bit_configuration', 'bit_status', 'channel_comms_test'))
        expected.extend(self._layout(_native.IrC2MetadataCountersV1, 'events_received', 'events_dropped_queue_full', 'malformed_or_unsupported'))
        expected.extend(self._layout(_native.IrBadPixelV1, 'row', 'column', 'reason'))
        expected.extend(self._layout(_native.IrBadPixelSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.IrBadPixelListV1, 'reported_size', 'reported_count', 'pixels'))
        expected.extend(self._layout(_native.IrAzElV1, 'azimuth_rad', 'elevation_rad'))
        expected.extend(self._layout(_native.IrLineOfSightReportV1, 'system_time_ns', 'pointing_angle', 'pointing_angle_rates', 'at_speed', 'in_tolerance', 'platform_attitude', 'validity_flag_bitfield', 'image_rotation_rad'))
        expected.extend(self._layout(_native.IrLineOfSightEulerV1, 'system_time_ns', 'attitude', 'attitude_rates'))
        expected.extend(self._layout(_native.IrNavigationResponseV1, 'system_time_ns', 'command_id', 'request_id'))
        expected.extend(self._layout(_native.IrImageMetadataEventV1, 'kind', 'bad_pixel_list', 'line_of_sight_report', 'line_of_sight_euler', 'navigation_response'))
        expected.extend(self._layout(_native.IrChannelCommsTestReportV1, 'command_id', 'request_id'))
        expected.extend(self._layout(_native.IrChannelCommsTestRequestV1, 'command_id', 'channel_id', 'request_id'))
        expected.extend(self._layout(_native.IrChannelCommsTestResultV1, 'command_id', 'request_id', 'error_code'))
        expected.extend(self._layout(_native.IrBandInfoV1, 'kind', 'min_wavelength_m', 'max_wavelength_m'))
        expected.extend(self._layout(_native.IrBandInfoSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.IrImageBandV1, 'band_index', 'bands'))
        expected.extend(self._layout(_native.IrImageBandSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.IrChannelCapabilityV1, 'channel_id', 'height', 'width', 'bit_depth', 'row_pitch', 'buffer_size', 'image_size', 'number_of_bands', 'pixel_format', 'sensor_types', 'platform_id', 'sensor_location', 'channel_types', 'task_schedule_depth', 'odc_available', 'nuc_available', 'metadata_capabilities', 'image_bands', 'nav_frames'))
        expected.extend(self._layout(_native.IrHealthConfigV1, 'channel_id', 'channel_type', 'platform_id', 'sensor_location'))
        expected.extend(self._layout(_native.IrSubsystemDepInfoV1, 'subsystem_id', 'criticality', 'failure'))
        expected.extend(self._layout(_native.IrSubsystemDepInfoSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.IrVersionV1, 'source', 'major_revision', 'minor_revision', 'engineering_revision'))
        expected.extend(self._layout(_native.IrSubsystemCsciInfoV1, 'csci', 'mode', 'version', 'criticality', 'failure', 'bit_report', 'connection_established'))
        expected.extend(self._layout(_native.IrSubsystemCsciInfoSpanV1, 'data', 'size'))
        expected.extend(self._layout(_native.IrSubsystemStatusV1, 'subsystem_id', 'criticality', 'status_sequence_number', 'failure', 'subsystem_count', 'subsystems', 'csci_count', 'csci'))
        expected.extend(self._layout(_native.IrHealthMetadataEventV1, 'kind', 'mfa_status', 'bit_status', 'subsystem_status', 'discrete_status', 'security_audit', 'mfa_status_detailed'))
        expected.extend([
            ctypes.sizeof(_native.IrC2MetadataHandle),
            ctypes.alignment(_native.IrC2MetadataHandle),
            ctypes.sizeof(_native.IrC2MetadataEventHandle),
            ctypes.alignment(_native.IrC2MetadataEventHandle),
            ctypes.sizeof(_native.IrImageMetadataHandle),
            ctypes.alignment(_native.IrImageMetadataHandle),
            ctypes.sizeof(_native.IrImageMetadataEventHandle),
            ctypes.alignment(_native.IrImageMetadataEventHandle),
            ctypes.sizeof(_native.IrChannelCommsRequestHandle),
            ctypes.alignment(_native.IrChannelCommsRequestHandle),
            ctypes.sizeof(_native.IrChannelCapabilityHandle),
            ctypes.alignment(_native.IrChannelCapabilityHandle),
            ctypes.sizeof(_native.IrHealthHandle),
            ctypes.alignment(_native.IrHealthHandle),
            ctypes.sizeof(_native.IrHealthMetadataHandle),
            ctypes.alignment(_native.IrHealthMetadataHandle),
            ctypes.sizeof(_native.IrHealthMetadataEventHandle),
            ctypes.alignment(_native.IrHealthMetadataEventHandle),
            ctypes.sizeof(_native.IrNavigationRequestHandle),
            ctypes.alignment(_native.IrNavigationRequestHandle),
        ])
        expected.extend(self._layout(_native.IrNavigationResultV1, 'response', 'error_code'))
        expected.extend([
            ctypes.sizeof(_native.IrInstrumentationHandle),
            ctypes.alignment(_native.IrInstrumentationHandle),
            ctypes.sizeof(_native.IrInstrumentationRequestHandle),
            ctypes.alignment(_native.IrInstrumentationRequestHandle),
            ctypes.sizeof(_native.IrInstrumentationMetadataHandle),
            ctypes.alignment(_native.IrInstrumentationMetadataHandle),
            ctypes.sizeof(_native.IrInstrumentationMetadataEventHandle),
            ctypes.alignment(_native.IrInstrumentationMetadataEventHandle),
            _native.AMS_MEL_IR_PRIORITY_NORMAL,
            _native.AMS_MEL_IR_PRIORITY_DEBUG,
            _native.AMS_MEL_IR_INSTRUMENTATION_METADATA_REPORT,
            _native.AMS_MEL_IR_CHANNEL_INSTRUMENTATION,
        ])
        expected.extend(
            self._layout(
                _native.IrInstrumentationConfigV1,
                'channel_id',
                'channel_type',
                'platform_id',
                'sensor_location',
            )
        )
        expected.extend(self._layout(_native.IrInstrumentationLevelCommandV1, 'command_id', 'priority'))
        expected.extend(
            self._layout(
                _native.IrInstrumentationReportV1,
                'command_id',
                'size',
                'timestamp_ns',
                'priority',
            )
        )
        expected.extend(self._layout(_native.IrInstrumentationResultV1, 'report', 'error_code'))
        expected.extend(self._layout(_native.IrInstrumentationMetadataEventV1, 'kind', 'report'))
        expected.extend([
            ctypes.sizeof(_native.IrTrackHandle),
            ctypes.alignment(_native.IrTrackHandle),
            _native.AMS_MEL_IR_CHANNEL_IRST_TRACK,
        ])
        expected.extend(
            self._layout(
                _native.IrTrackConfigV1,
                'channel_id',
                'channel_type',
                'platform_id',
                'sensor_location',
            )
        )
        expected.extend([
            ctypes.sizeof(_native.IrTrackMetadataHandle),
            ctypes.alignment(_native.IrTrackMetadataHandle),
            ctypes.sizeof(_native.IrTrackMetadataEventHandle),
            ctypes.alignment(_native.IrTrackMetadataEventHandle),
            _native.AMS_MEL_IR_TRACK_STATE_IDLE,
            _native.AMS_MEL_IR_TRACK_STATE_DETECTED,
            _native.AMS_MEL_IR_TRACK_STATE_COAST,
            _native.AMS_MEL_IR_TRACK_STATE_DROPPED,
            _native.AMS_MEL_IR_TRACK_MODE_IDLE,
            _native.AMS_MEL_IR_TRACK_MODE_SCAN,
            _native.AMS_MEL_IR_TRACK_MODE_STARE,
            _native.AMS_MEL_IR_TRACK_METADATA_IRST_TRACK_REPORT,
            _native.AMS_MEL_IR_TRACK_METADATA_REQUEST_SYSTEM_TRACK_DATA,
            _native.AMS_MEL_IR_TRACK_METADATA_CANDIDATE_OBJECT_MESSAGE,
            _native.AMS_MEL_IR_TRACK_METADATA_CANDIDATE_OBJECT_PREPROC_MESSAGE,
            _native.AMS_MEL_IR_MAX_CANDIDATE_OBJECTS,
            _native.AMS_MEL_IR_CANDIDATE_BACKGROUND_SIDE,
            _native.AMS_MEL_IR_CANDIDATE_BACKGROUND_SAMPLES,
            _native.AMS_MEL_IR_HOT_REGION_INVALID,
            _native.AMS_MEL_IR_HOT_REGION_FLARE,
            _native.AMS_MEL_IR_HOT_REGION_SOLAR,
            _native.AMS_MEL_IR_HOT_REGION_MASK,
        ])
        expected.extend(self._layout(_native.IrRowColV1, 'row', 'column'))
        expected.extend(
            self._layout(
                _native.IrHotRegionV1,
                'kind',
                'size',
                'top',
                'left',
                'right',
                'bottom',
            )
        )
        expected.extend(self._layout(_native.IrHotRegionSpanV1, 'data', 'size'))
        expected.extend(
            self._layout(
                _native.IrCandidateObjectHeaderV1,
                'number_of_cos',
                'stack_frame_index',
                'cfar',
                'validity_flag_bitfield',
                'tov_utc_ns',
            )
        )
        expected.extend(
            self._layout(
                _native.IrCandidateObjectV1,
                'system_time_ns',
                'detection_category',
                'sensor_index',
                'subpixel',
                'intensity',
                'sensor_relative_unit',
                'signal_to_interference_ratio',
                'signal_to_noise_ratio',
            )
        )
        expected.extend(
            self._layout(_native.IrCandidateObjectSpanV1, 'data', 'size')
        )
        expected.extend(
            self._layout(
                _native.IrCandidateObjectMessageV1,
                'header',
                'inertial_state',
                'hot_regions',
                'candidate_objects',
            )
        )
        expected.extend(
            self._layout(
                _native.IrTrackReportV1,
                'system_time_ns',
                'activity_id',
                'measured_ned',
                'measured_intensity',
                'measured_snr',
                'filtered_ned',
                'filtered_intensity',
                'filtered_snr',
                'range_m',
                'range_error_m',
                'spatial_extent_rad',
                'track_quality',
                'clutter',
                'age_ns',
                'state',
                'mode',
            )
        )
        expected.extend(
            self._layout(
                _native.IrRequestSystemTrackDataV1,
                'system_time_ns',
                'command_id',
                'request_id',
                'track_id',
            )
        )
        expected.extend(
            self._layout(
                _native.IrTrackMetadataEventV1,
                'kind',
                'track_report',
                'request_system_track_data',
            )
        )
        expected.extend(
            self._layout(
                _native.IrTrackMetadataEventV2,
                'base',
                'candidate_object_message',
            )
        )
        expected.extend(self._layout(_native.IrCandidateBackgroundV1, 'samples'))
        expected.extend(
            self._layout(
                _native.IrCandidateObjectPreProcV1,
                'system_time_ns',
                'detection_category',
                'sensor_index',
                'subpixel',
                'intensity',
                'sensor_relative_unit',
                'signal_to_interference_ratio',
                'signal_to_noise_ratio',
                'candidate_object_with_background',
                'clutter',
                'candidate_object_quality',
                'sir_delta',
                'inertial_state',
                'edge',
                'az_sigma',
                'el_sigma',
                'background_normalizer',
            )
        )
        expected.extend(
            self._layout(_native.IrCandidateObjectPreProcSpanV1, 'data', 'size')
        )
        expected.extend(
            self._layout(
                _native.IrCandidateObjectPreProcMessageV1,
                'header',
                'inertial_state',
                'hot_regions',
                'candidate_object_preprocs',
            )
        )
        expected.extend(
            self._layout(
                _native.IrTrackMetadataEventV3,
                'base',
                'candidate_object_preproc_message',
            )
        )
        expected.extend([
            ctypes.sizeof(_native.IrTrackUpdateRequestHandle),
            ctypes.alignment(_native.IrTrackUpdateRequestHandle),
            _native.AMS_MEL_IR_TRACK_STATUS_CREATE,
            _native.AMS_MEL_IR_TRACK_STATUS_UPDATE,
            _native.AMS_MEL_IR_TRACK_STATUS_PREDICT,
            _native.AMS_MEL_IR_TRACK_STATUS_DELETE,
        ])
        expected.extend(
            self._layout(
                _native.IrTrackCovarianceV1,
                'xx',
                'xy',
                'xz',
                'x_vx',
                'x_vy',
                'x_vz',
                'yy',
                'yz',
                'y_vx',
                'y_vy',
                'y_vz',
                'zz',
                'z_vx',
                'z_vy',
                'z_vz',
                'vx_vx',
                'vx_vy',
                'vx_vz',
                'vy_vy',
                'vy_vz',
                'vz_vz',
            )
        )
        expected.extend(
            self._layout(
                _native.IrTrackDataUpdateV1,
                'platform_id',
                'capability_uuid',
                'activity_uuid',
                'track_id',
                'entity_uuid',
                'track_status',
                'time_of_validity_seconds',
                'time_of_last_update_seconds',
                'track_position_ecef',
                'track_velocity_ecef',
                'covariance',
                'maneuver_probability',
                'track_quality',
            )
        )
        expected.extend(
            self._layout(_native.IrTrackUpdateResultV1, 'status', 'error_code')
        )
        expected.extend([
            ctypes.sizeof(_native.IrTrackSystemResponseRequestHandle),
            ctypes.alignment(_native.IrTrackSystemResponseRequestHandle),
        ])
        expected.extend(
            self._layout(
                _native.IrSystemTrackDataResponseV1,
                'system_time_ns',
                'command_id',
                'request_id',
                'track_id',
                'range_m',
                'range_rate_mps',
                'range_error_m',
                'range_rate_error_mps',
                'az_el_valid',
                'range_valid',
                'inertial_az_el',
                'az_el_error',
            )
        )
        expected.extend(
            self._layout(
                _native.IrTrackSystemResponseResultV1, 'status', 'error_code'
            )
        )
        expected.extend([
            *self._layout(_native.IrCameraCommandV1, 'command_id', 'system_time_ns', 'image_type', 'width', 'height', 'frame_rate_hz', 'integration_time_ns', 'row_offset', 'column_offset', 'direction', 'number_of_stages'),
            *self._layout(_native.IrCameraCommandResponseV1, 'command_id', 'size', 'timestamp_ns', 'command_success'),
            *self._layout(_native.IrCameraCommandResultV1, 'response', 'error_code'),
            _native.AMS_MEL_IR_SCAN_DIR_NEG_TO_POS_AZ,
            _native.AMS_MEL_IR_SCAN_DIR_POS_TO_NEG_AZ,
            *self._layout(_native.IrCameraProtectCommandV1, 'command_id', 'response_time_ns', 'protect_flag'),
            *self._layout(_native.IrCameraProtectResponseV1, 'command_id', 'response_time_ns', 'command_response'),
            *self._layout(_native.IrCameraProtectResultV1, 'response', 'error_code'),
            _native.AMS_MEL_IR_CAMERA_PROTECT_OK,
            _native.AMS_MEL_IR_CAMERA_PROTECT_UNAVAILABLE,
            _native.AMS_MEL_IR_CAMERA_PROTECT_UNSUPPORTED,
        ])
        expected.extend(self._layout(
            _native.IrStackHeaderV1, 'capability_id', 'activity_id', 'stack_id',
            'packed_pixels_size', 'width', 'height', 'dead_pixel_mask', 'platform_id',
            'stack_depth', 'txa_fom', 'bit_depth', 'pixel_depth',
        ))
        self.assertEqual(actual, expected)

    _layout = staticmethod(abi_support.layout)


if __name__ == "__main__":
    unittest.main()
