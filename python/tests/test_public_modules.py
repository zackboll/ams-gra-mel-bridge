"""Domain imports preserve the existing Python API and provider boundary."""

import importlib
import itertools
import os
from pathlib import Path
import pickle
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import ams_mel
from ams_mel import common, ir, rf


class PublicModuleTests(unittest.TestCase):
    def test_domains_partition_the_flat_api_with_identical_objects(self):
        classified = set()
        self.assertEqual(len(ams_mel.__all__), len(set(ams_mel.__all__)))
        for module in (common, ir, rf):
            self.assertIs(getattr(ams_mel, module.__name__.rsplit('.', 1)[1]), module)
            self.assertIs(importlib.import_module(module.__name__), module)
            self.assertEqual(len(module.__all__), len(set(module.__all__)))
            shared = {'ChannelOperationError'} if module is ir else set()
            self.assertEqual(classified.intersection(module.__all__), shared)
            classified.update(module.__all__)
            for name in module.__all__:
                with self.subTest(module=module.__name__, export=name):
                    value = getattr(module, name)
                    self.assertIs(value, getattr(ams_mel, name))
                    if name == 'SCHEDULING_TRACK_TARGET_CAPACITY':
                        self.assertIs(type(value), int)
                        self.assertEqual(value, 255)
                    else:
                        self.assertEqual(value.__module__, 'ams_mel')
        self.assertEqual(classified, set(ams_mel.__all__))
        self.assertTrue({'common', 'ir', 'rf'}.isdisjoint(ams_mel.__all__))

    def test_shared_and_domain_specific_contracts_have_unambiguous_homes(self):
        self.assertEqual(set(common.__all__), {
            'AbiVersion', 'ProviderVersion', 'UciId', 'ComponentLocation',
            'ChannelOperationError', 'ErrorKind', 'MelError', 'MFAState', 'abi_version', 'shutdown',
        })
        self.assertIs(ir.ChannelOperationError, common.ChannelOperationError)
        self.assertIs(common.ChannelOperationError, ams_mel.ChannelOperationError)
        self.assertNotIn('ChannelOperationError', rf.__all__)
        self.assertIn('RFAdmin', rf.__all__)
        self.assertNotIn('Session', rf.__all__)
        for name in ('Session', 'ChannelView', 'CommandReturn', 'MelErrorCode',
                     'CalibrationControlInterface', 'SubsystemCalibration', 'CalibrationConfiguration',
                     'CalibrationConfigurationOpenError', 'CalibrationConfigurationStream',
                     'CalibrationConfigurationCommand', 'CalibrationConfigurationCompleted',
                     'CalibrationConfigurationRejected', 'CalibrationConfigurationRequest',
                     'CalibrationStatus', 'CalibrationStatusOpenError', 'CalibrationStatusStream',
                     'CalibrationStatusCommand', 'CalibrationStatusCompleted',
                     'CalibrationStatusRejected', 'CalibrationStatusRequest',
                     'CompletedCalibration', 'CompletedCalibrationItem', 'SubsystemCalibrationResult',
                     'ImageStream', 'HealthStatusChannel', 'ControlChannel',
                     'CameraProtectStatus', 'CameraProtectResponse',
                     'CameraProtectCommand', 'CameraProtectCompleted',
                     'CameraProtectRejected', 'CameraProtectRequest',
                     'CameraProtectResponseOpenError', 'CameraProtectResponseStream',
                     'EraseCommandType', 'EraseCommand', 'EraseCompleted', 'EraseRejected', 'EraseRequest',
                     'AzimuthElevation', 'SystemTrackDataResponse', 'C2SystemTrackDataCompleted',
                     'C2SystemTrackDataRejected', 'C2SystemTrackDataRequest',
                     'TrackSystemTrackDataCompleted', 'TrackSystemTrackDataRejected', 'TrackSystemTrackDataRequest',
                     'Quaternion', 'LineOfSightQuaternion',
                     'LineOfSightQuaternionOpenError', 'LineOfSightQuaternionStream'):
            self.assertIn(name, ir.__all__)
        # These are the same shared value objects used by implementation code,
        # including code that requires exact types instead of subclass matches.
        config = ir.StackedConfig(
            common.UciId(bytes(16), 'channel'),
            common.UciId(bytes(16), 'platform'),
            common.ComponentLocation(0.0, 0.0, 0.0, 'key', 'system'),
        )
        self.assertIs(type(config.channel_id), ams_mel.UciId)
        self.assertIs(type(config.sensor_location), ams_mel.ComponentLocation)

    def test_scheduling_identity_and_canonical_shared_values(self):
        from ams_mel import _scheduling, _scheduling_prioritized, _scheduling_scan, _scheduling_track
        from ams_mel import _track_list_request, _types

        for value in (_types.SchedulingConfig, _scheduling.SchedulingChannel, _scheduling_scan.SchedulingScanTask,
                      _scheduling_track.SchedulingTrackTarget, _scheduling_track.SchedulingTrackParameters,
                      _scheduling_track.SchedulingTrackTask, _scheduling_prioritized.SchedulingTrackData,
                      _scheduling_prioritized.SchedulingPrioritizedTrackListCommand,
                      _track_list_request.TrackListRequest, _track_list_request.TrackListCompleted,
                      _track_list_request.TrackListRejected):
            name = value.__name__
            for module in (ams_mel, ir):
                self.assertIn(name, module.__all__)
                self.assertIs(getattr(module, name), value)
            self.assertEqual(value.__module__, "ams_mel")
            self.assertIs(pickle.loads(pickle.dumps(value)), value)
        config = ir.SchedulingConfig.new(common.UciId(bytes(16), "Scheduling"),
                                         common.UciId(bytes(16), "Platform"),
                                         common.ComponentLocation(0.0, 0.0, 0.0, "", ""))
        self.assertIs(type(config.channel_id), common.UciId)
        self.assertIs(type(config.sensor_location), common.ComponentLocation)
        self.assertEqual(pickle.loads(pickle.dumps(config)), config)
        self.assertIs(_scheduling.ChannelCapability, ir.ChannelCapability)
        self.assertIs(_scheduling.ChannelView, ir.ChannelView)
        self.assertIs(ir.Session, ams_mel.Session)

    def test_scheduling_execute_task_ack_identity_and_pickle(self):
        from ams_mel import _scheduling, _scheduling_execute_task_ack as impl

        for name in ("ExecuteTaskAck", "ExecuteTaskAckCounters", "ExecuteTaskAckOpenError",
                     "ExecuteTaskAckStream"):
            with self.subTest(name=name):
                value = getattr(impl, name)
                for module in (ams_mel, ir):
                    self.assertEqual(module.__all__.count(name), 1)
                    self.assertIs(getattr(module, name), value)
                self.assertNotIn(name, common.__all__)
                self.assertNotIn(name, rf.__all__)
                self.assertEqual(value.__module__, "ams_mel")
                self.assertIs(pickle.loads(pickle.dumps(value)), value)
        self.assertIs(_scheduling.ExecuteTaskAckStream, ir.ExecuteTaskAckStream)
        self.assertTrue(issubclass(ir.ExecuteTaskAckOpenError, ams_mel.MelError))
        for value in (ir.ExecuteTaskAck(0, 0xFFFFFFFF),
                      ir.ExecuteTaskAckCounters((1 << 64) - 1, 0, 1)):
            restored = pickle.loads(pickle.dumps(value))
            self.assertIs(type(restored), type(value))
            self.assertEqual(restored, value)

    def test_scheduling_task_executing_identity_and_pickle(self):
        from ams_mel import _scheduling, _scheduling_task_executing as impl

        for name in ("TaskKind", "TaskCompletionStatus", "TaskExecutingRep", "TaskExecutingRepCounters",
                     "TaskExecutingRepOpenError", "TaskExecutingRepStream"):
            with self.subTest(name=name):
                value = getattr(impl, name)
                for module in (ams_mel, ir):
                    self.assertEqual(module.__all__.count(name), 1)
                    self.assertIs(getattr(module, name), value)
                self.assertNotIn(name, common.__all__)
                self.assertNotIn(name, rf.__all__)
                self.assertEqual(value.__module__, "ams_mel")
                self.assertIs(pickle.loads(pickle.dumps(value)), value)
        self.assertIs(_scheduling.TaskExecutingRepStream, ir.TaskExecutingRepStream)
        self.assertTrue(issubclass(ir.TaskExecutingRepOpenError, ams_mel.MelError))
        self.assertIsNot(ir.TaskExecutingRepOpenError, ir.ExecuteTaskAckOpenError)
        report = ir.TaskExecutingRep(0xFFFFFFFF, 0, 0x80000000, ir.TaskKind.RESERVED_6, -(1 << 63),
                                     -(1 << 31), 1, 2, ir.TaskKind.IRST_SCAN,
                                     ir.TaskCompletionStatus.SKIPPED)
        for value in (report, ir.TaskExecutingRepCounters((1 << 64) - 1, 0, 1),
                      ir.TaskKind.NO_TASK, ir.TaskCompletionStatus.ABORT):
            restored = pickle.loads(pickle.dumps(value))
            self.assertIs(type(restored), type(value))
            self.assertEqual(restored, value)

    def test_scheduling_update_track_list_identity_and_private_boundary(self):
        from ams_mel import _scheduling_update_track_list as impl

        for name in ("TrackListResponse", "UpdateTrackListResponse", "UpdateTrackListCounters",
                     "UpdateTrackListOpenError", "UpdateTrackListStream"):
            with self.subTest(name=name):
                value = getattr(impl, name)
                for module in (ams_mel, ir):
                    self.assertEqual(module.__all__.count(name), 1)
                    self.assertIs(getattr(module, name), value)
                self.assertNotIn(name, common.__all__)
                self.assertNotIn(name, rf.__all__)
                self.assertEqual(value.__module__, "ams_mel")
                self.assertIs(pickle.loads(pickle.dumps(value)), value)
        for module in (ams_mel, ir):
            self.assertEqual({name for name in dir(module) if not name.startswith("_")
                              and ("TrackList" in name or "PrioritizedTrack" in name)},
                             {"TrackListResponse", "UpdateTrackListResponse", "UpdateTrackListCounters",
                              "UpdateTrackListOpenError", "UpdateTrackListStream",
                              "SchedulingPrioritizedTrackListCommand", "TrackListRequest",
                              "TrackListCompleted", "TrackListRejected"})

    def test_scheduling_task_events_identity_and_private_boundary(self):
        from ams_mel import _scheduling_task_events as impl

        names = {"TaskEventType", "TaskEvents", "TaskEventsCounters", "TaskEventsOpenError", "TaskEventsStream"}
        for name in names:
            with self.subTest(name=name):
                value = getattr(impl, name)
                for module in (ams_mel, ir):
                    self.assertEqual(module.__all__.count(name), 1)
                    self.assertIs(getattr(module, name), value)
                self.assertNotIn(name, common.__all__)
                self.assertNotIn(name, rf.__all__)
                self.assertEqual(value.__module__, "ams_mel")
                self.assertIs(pickle.loads(pickle.dumps(value)), value)
        for module in (ams_mel, ir):
            self.assertEqual({name for name in dir(module) if name.startswith("TaskEvent")}, names)

    def test_scheduling_scan_performance_identity_and_private_boundary(self):
        from ams_mel import _scheduling_scan_performance as impl

        names = {"ScanPerformanceReport", "ScanPerformanceCounters", "ScanPerformanceOpenError",
                 "ScanPerformanceStream"}
        for name in names:
            with self.subTest(name=name):
                value = getattr(impl, name)
                for module in (ams_mel, ir):
                    self.assertEqual(module.__all__.count(name), 1)
                    self.assertIs(getattr(module, name), value)
                self.assertNotIn(name, common.__all__)
                self.assertNotIn(name, rf.__all__)
                self.assertEqual(value.__module__, "ams_mel")
                self.assertIs(pickle.loads(pickle.dumps(value)), value)
        for module in (ams_mel, ir):
            self.assertEqual({name for name in dir(module) if name.startswith("ScanPerformance")}, names)

    def test_host_buffer_identity_and_private_boundary(self):
        from ams_mel import _buffer as impl

        names = {"HostBuffer", "HostBufferError", "BufferInfo", "BufferFlag", "BufferImageLocation"}
        for name in names:
            with self.subTest(name=name):
                value = getattr(impl, name)
                for module in (ams_mel, ir):
                    self.assertEqual(module.__all__.count(name), 1)
                    self.assertIs(getattr(module, name), value)
                self.assertNotIn(name, common.__all__)
                self.assertNotIn(name, rf.__all__)
                self.assertEqual(value.__module__, "ams_mel")
                self.assertIs(pickle.loads(pickle.dumps(value)), value)
        for module in (ams_mel, ir):
            self.assertEqual({name for name in dir(module) if "Buffer" in name and not name.startswith("_")},
                             names)
        self.assertTrue(issubclass(ir.HostBufferError, common.MelError))
        for value in (ir.BufferInfo(1, -1, -42, -(1 << 63), False, ir.BufferImageLocation.NULL),
                      ir.BufferFlag.RDMA, ir.BufferImageLocation.OUTSIDE_STORAGE,
                      ir.HostBufferError(common.ErrorKind.PROVIDER_FAILED, "μ", 3, 11, 0)):
            restored = pickle.loads(pickle.dumps(value))
            self.assertIs(type(restored), type(value))
            self.assertEqual(type(restored).__module__, "ams_mel")
            if isinstance(value, Exception):
                self.assertEqual(vars(restored), vars(value))
            else:
                self.assertEqual(restored, value)

    def test_track_identity_and_canonical_shared_values(self):
        from ams_mel import _track, _types

        for name, value in (("TrackConfig", _types.TrackConfig),
                            ("TrackChannel", _track.TrackChannel)):
            self.assertIn(name, ir.__all__)
            self.assertIs(getattr(ir, name), value)
            self.assertIs(getattr(ams_mel, name), value)
            self.assertIs(pickle.loads(pickle.dumps(value)), value)
        config = ir.TrackConfig.new(common.UciId(bytes(16), "Track"),
                                    common.UciId(bytes(16), "Platform"),
                                    common.ComponentLocation(0.0, 0.0, 0.0, "", ""))
        self.assertIs(type(config.channel_id), common.UciId)
        self.assertIs(type(config.sensor_location), common.ComponentLocation)
        self.assertEqual(pickle.loads(pickle.dumps(config)), config)
        self.assertIs(_track.ChannelCapability, ir.ChannelCapability)
        self.assertIs(_track.ChannelView, ir.ChannelView)

    def test_track_system_response_exports_and_pickle_compatibility(self):
        from ams_mel import _track_system_response as track

        for suffix in ('Completed', 'Rejected', 'Request'):
            name = 'TrackSystemTrackData' + suffix
            value = getattr(track, name)
            self.assertIs(getattr(ir, name), value)
            self.assertIs(getattr(ams_mel, name), value)
            self.assertIs(pickle.loads(pickle.dumps(value)), value)
            self.assertIsNot(value, getattr(ir, 'C2SystemTrackData' + suffix))
        status = ir.C2CommandStatus(0xA1B2C3D4, ir.C2CommandState.ACCEPTED, ir.C2CannotComply.NOT_SET, 'µ')
        for value in (ir.TrackSystemTrackDataCompleted(status),
                      ir.TrackSystemTrackDataRejected(ir.MelErrorCode.INVALID_PARAMETERS, '€')):
            self.assertEqual(pickle.loads(pickle.dumps(value)), value)

    def test_track_update_exports_and_pickle_compatibility(self):
        from ams_mel import _track_data_update, _track_update_types

        for module, names in (
            (_track_update_types, ('TrackStatus', 'TrackCovariance', 'TrackDataUpdate')),
            (_track_data_update, ('TrackDataUpdateCompleted', 'TrackDataUpdateRejected', 'TrackDataUpdateRequest')),
        ):
            for name in names:
                with self.subTest(name=name):
                    value = getattr(module, name)
                    self.assertIn(name, ir.__all__)
                    self.assertIn(name, ams_mel.__all__)
                    self.assertIs(getattr(ir, name), value)
                    self.assertIs(getattr(ams_mel, name), value)
                    self.assertEqual(value.__module__, 'ams_mel')
                    self.assertIs(pickle.loads(pickle.dumps(value)), value)
        self.assertIs(_track_update_types.Directional, ir.Directional)
        self.assertIs(_track_update_types.UciId, common.UciId)
        self.assertIs(_track_data_update.C2CommandStatus, ir.C2CommandStatus)
        for owner in (ir.TrackSystemTrackDataRequest, ir.C2SystemTrackDataRequest, ir.ReturnRequest):
            self.assertFalse(issubclass(ir.TrackDataUpdateRequest, owner))

    def test_track_metadata_exports(self):
        from ams_mel import _los_quaternion, _navigation_types, _optical_distortion_map
        from ams_mel import _track_metadata, _track_types

        for name in (
            "TrackMetadataStream", "TrackMetadataCounters", "TrackMetadataEvent", "TrackMetadataKind",
            "IRSTTrackReport", "IRSTTrackMode", "IRSTTrackState", "RequestSystemTrackData",
            "Directional", "Uncertainty", "SensorInertialState", "HotRegionType", "HotRegion",
            "CandidateObjectHeader", "CandidateObject", "CandidateObjectMessage",
            "CandidateObjectPreProc", "CandidateObjectPreProcMessage",
        ):
            with self.subTest(name=name):
                module = _track_metadata if name == "TrackMetadataStream" else _track_types
                value = getattr(module, name)
                self.assertIn(name, ir.__all__)
                self.assertIn(name, ams_mel.__all__)
                self.assertIs(getattr(ir, name), value)
                self.assertIs(getattr(ams_mel, name), value)
                self.assertEqual(value.__module__, "ams_mel")
                self.assertIs(pickle.loads(pickle.dumps(value)), value)
        self.assertIs(_track_types.NorthEastDown, _navigation_types.NorthEastDown)
        self.assertIs(_track_types.Quaternion, _los_quaternion.Quaternion)
        self.assertIs(_track_types.RowCol, _optical_distortion_map.RowCol)

    def test_calibration_status_request_and_receiver_are_separate(self):
        self.assertTrue(callable(ir.ControlChannel.open_calibration_status))
        self.assertTrue(callable(ir.ControlChannel.open_calibration_configuration))
        self.assertTrue(callable(ir.ControlChannel.submit_calibration_configuration))
        self.assertTrue(callable(ir.ControlChannel.submit_calibration_status))
        self.assertFalse(hasattr(ir.CalibrationStatusStream, 'wait'))
        self.assertFalse(hasattr(ir.CalibrationStatusRequest, 'receive'))
        self.assertTrue(issubclass(ir.CalibrationStatusOpenError, common.MelError))
        self.assertIsNot(ir.SubsystemCalibrationResult, ir.CalibrationControlInterface)
        for module in (ams_mel, ir):
            self.assertFalse(hasattr(module, 'submit_calibration_status'))

    def test_erase_is_only_an_explicit_control_channel_submission(self):
        self.assertTrue(callable(ir.ControlChannel.submit_erase))
        self.assertTrue(callable(ir.ControlChannel.submit_camera_protect))
        self.assertTrue(callable(ir.ControlChannel.open_camera_protect_response))
        self.assertFalse(hasattr(ir.EraseRequest, 'receive'))
        for module in (ams_mel, ir):
            self.assertFalse(hasattr(module, 'submit_erase'))

    def test_system_track_data_response_is_only_an_explicit_c2_or_track_operation(self):
        name = 'submit_system_track_data_response'
        self.assertTrue(callable(getattr(ir.ControlChannel, name)))
        self.assertTrue(callable(getattr(ir.TrackChannel, name)))
        self.assertFalse(hasattr(ir.C2SystemTrackDataRequest, 'receive'))
        self.assertFalse(hasattr(ir.TrackSystemTrackDataRequest, 'receive'))
        for other in (ams_mel, ir, ir.Session, ir.ChannelView, ir.ImageStream):
            self.assertFalse(hasattr(other, name))

    def test_domain_values_keep_legacy_pickle_paths(self):
        az_el = ir.AzimuthElevation(-0.25, 0.5)
        values = (
            az_el,
            ir.SystemTrackDataResponse(0, 1, 2, 3, 4.0, 5.0, 6.0, 7.0, True, False, az_el, az_el),
            ir.C2SystemTrackDataCompleted(ir.C2CommandStatus(
                8, ir.C2CommandState.REJECTED, ir.C2CannotComply.NOT_SET, 'reason µ')),
            ir.C2SystemTrackDataRejected(ir.MelErrorCode(0xF1234567), 'rejected €'),
            *ir.EraseCommandType,
            ir.EraseCommand(0x80000001, ir.EraseCommandType.CDE_AND_ZEROIZE),
            ir.EraseCompleted(ir.EraseCommandType.CLASSIFIED_DATA_ERASE),
            ir.EraseRejected(ir.MelErrorCode(0xF1234567), 'erase rejected €'),
            ir.CalibrationConfigurationCommand(0xFFFFFFFF, 0),
            ir.CalibrationConfigurationCompleted(ir.CalibrationConfiguration(())),
            ir.CalibrationConfigurationRejected(ir.MelErrorCode.INVALID_PARAMETERS, '校正'),
            ir.CalibrationStatusCommand(42, 7),
            ir.CalibrationStatusCompleted(ir.CalibrationStatus((), ())),
            ir.CalibrationStatusRejected(ir.MelErrorCode(0xF1234567), '校正'),
            ir.CalibrationStatus((common.UciId(bytes(16), 'active'),), (ir.CompletedCalibration(
                common.UciId(bytes(range(16)), '校正'), -(1 << 63),
                ir.SubsystemCalibrationResult.COMPLETED, '',
                (ir.CompletedCalibrationItem('gain', ir.SubsystemCalibrationResult.FAILED, '原因'),)),)),
            ir.CalibrationConfiguration((ir.SubsystemCalibration(
                common.UciId(bytes(range(16)), 'calibration µ'),
                ir.CalibrationControlInterface.CALIBRATION_STATE_COMMAND,
                ('', '校正'), (), (common.UciId(bytes(16), ''),)),)),
            common.AbiVersion(0, 1), common.UciId(bytes(16), 'label µ'),
            common.MFAState.STANDBY, common.ErrorKind.TIMEOUT,
            ir.CommsCompleted(ir.CommsTestReport(1, 2)),
            ir.SensorType(0xFFFFFFFF),
            ir.CameraProtectResponse(0xFFFFFFFF, -(1 << 63), ir.CameraProtectStatus.UNAVAILABLE),
            ir.CameraProtectCommand(0xFFFFFFFF, -(1 << 63), True),
            ir.CameraProtectCompleted(ir.CameraProtectResponse(0, -1, ir.CameraProtectStatus.UNSUPPORTED)),
            ir.CameraProtectRejected(ir.MelErrorCode(99), 'complete UTF-8 €'),
            ir.Quaternion(1.0, -0.0, 2.0, -3.0),
            ir.LineOfSightQuaternion(
                -(1 << 63), ir.Quaternion(1.0, -0.0, 2.0, -3.0),
                ir.ForwardRightDown(4.0, 5.0, 6.0)),
        )
        for value in values:
            with self.subTest(value=value):
                restored = pickle.loads(pickle.dumps(value))
                self.assertIs(type(restored), type(value))
                self.assertEqual(restored, value)
                self.assertEqual(type(restored).__module__, 'ams_mel')
        for symbol in (ir.Session, ir.ChannelView, rf.RFAdmin, common.abi_version):
            self.assertIs(pickle.loads(pickle.dumps(symbol)), symbol)

    def test_fresh_import_orders_expose_the_same_facade(self):
        for order in itertools.permutations(('common', 'ir', 'rf')):
            script = '\n'.join(f'import ams_mel.{name}' for name in order) + '''
import ams_mel
from ams_mel import common, ir, rf
assert ams_mel.Session is ir.Session
assert ams_mel.RFAdmin is rf.RFAdmin
assert ams_mel.MFAState is common.MFAState
assert ams_mel.abi_version is common.abi_version
assert ams_mel.Quaternion is ir.Quaternion
assert ams_mel.CameraProtectResponse is ir.CameraProtectResponse
assert ams_mel.CameraProtectStatus is ir.CameraProtectStatus
assert ams_mel.CameraProtectResponseStream is ir.CameraProtectResponseStream
assert ams_mel.CameraProtectResponseOpenError is ir.CameraProtectResponseOpenError
assert ams_mel.CalibrationConfiguration is ir.CalibrationConfiguration
assert ams_mel.CalibrationConfigurationCommand is ir.CalibrationConfigurationCommand
assert ams_mel.CalibrationConfigurationCompleted is ir.CalibrationConfigurationCompleted
assert ams_mel.CalibrationConfigurationRejected is ir.CalibrationConfigurationRejected
assert ams_mel.CalibrationConfigurationRequest is ir.CalibrationConfigurationRequest
assert ams_mel.SubsystemCalibration is ir.SubsystemCalibration
assert ams_mel.CalibrationControlInterface is ir.CalibrationControlInterface
assert ams_mel.CalibrationConfigurationStream is ir.CalibrationConfigurationStream
assert ams_mel.CalibrationConfigurationOpenError is ir.CalibrationConfigurationOpenError
assert ams_mel.CalibrationStatusStream is ir.CalibrationStatusStream
assert ams_mel.CalibrationStatus is ir.CalibrationStatus
assert ams_mel.CalibrationStatusCommand is ir.CalibrationStatusCommand
assert ams_mel.CalibrationStatusCompleted is ir.CalibrationStatusCompleted
assert ams_mel.CalibrationStatusRejected is ir.CalibrationStatusRejected
assert ams_mel.CalibrationStatusRequest is ir.CalibrationStatusRequest
assert ams_mel.LineOfSightQuaternion is ir.LineOfSightQuaternion
assert ir.ForwardRightDown is ams_mel.ForwardRightDown
assert ir.SCHEDULING_TRACK_TARGET_CAPACITY is ams_mel.SCHEDULING_TRACK_TARGET_CAPACITY
assert type(ams_mel.SCHEDULING_TRACK_TARGET_CAPACITY) is int
assert ams_mel.SCHEDULING_TRACK_TARGET_CAPACITY == 255
assert all(getattr(ams_mel, name).__module__ == 'ams_mel'
           for name in ams_mel.__all__ if name != 'SCHEDULING_TRACK_TARGET_CAPACITY')
'''
            with self.subTest(order=order):
                result = subprocess.run(
                    [sys.executable, '-W', 'error', '-c', script],
                    capture_output=True, text=True, timeout=30,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_each_namespace_retains_the_explicit_native_library_requirement(self):
        environment = dict(os.environ)
        environment.pop('AMS_MEL_NATIVE_LIB', None)
        for name in ('common', 'ir', 'rf'):
            with self.subTest(module=name):
                result = subprocess.run(
                    [sys.executable, '-W', 'error', '-c', f'import ams_mel.{name}'],
                    env=environment, capture_output=True, text=True, timeout=30,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('ImportError', result.stderr)
                self.assertIn('AMS_MEL_NATIVE_LIB', result.stderr)

    def test_domain_consumers_share_values_and_errors_with_native_owners(self):
        providers = Path(os.environ['AMS_MEL_TEST_PROVIDER_DIR'])
        with tempfile.TemporaryDirectory(prefix='ams-mel-python-modules-') as folder:
            log = Path(folder) / 'lifetime.log'
            log.touch()
            with mock.patch.dict(os.environ, {'AMS_MEL_TEST_LIFETIME_LOG': str(log)}):
                self.assertIs(type(common.abi_version()), common.AbiVersion)
                with ir.Session.open(providers / 'libmock_ir_provider.so',
                                     'success', 'aperture-A') as session:
                    self.assertIs(type(session.provider_version()), common.ProviderVersion)
                with self.assertRaises(common.MelError) as caught:
                    session.provider_version()
                self.assertIs(caught.exception.kind, common.ErrorKind.INVALID_ARGUMENT)
                with rf.RFAdmin.open(providers / 'libmock_rf_provider.so',
                                     'admin:ok') as admin:
                    self.assertIs(admin.command_state(common.MFAState.STANDBY), True)
                self.assertFalse(session.is_open)
                self.assertFalse(admin.is_open)


if __name__ == '__main__':
    unittest.main()
