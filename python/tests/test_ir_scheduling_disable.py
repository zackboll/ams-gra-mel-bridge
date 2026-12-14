"""Standalone Disable: hostile ABI records and isolated compiled-mock lifetimes."""

from contextlib import closing
import ctypes as c
from dataclasses import replace
import gc
import os
from pathlib import Path
import pickle
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import weakref

import ams_mel as m
from ams_mel import _common, _native as n, common, ir
import test_common_channel as channel_tests
import test_ir_scheduling_foundation as foundation
from test_ir_scheduling_abort import INFO
from test_ir_scheduling_stare import TASK as STARE
from test_ir_scheduling_scan import TASK as SCAN
from test_ir_scheduling_scan_performance import check_report
from test_ir_scheduling_track import TASK as TRACK
from test_ir_scheduling_prioritized import command, ACCEPTED


DISABLE = "ams_mel_ir_channel_disable"
ABSENT = 0xFFFFFFFF
FAILED = m.ErrorKind.PROVIDER_FAILED
PROTOCOL = m.ErrorKind.PROTOCOL_INCONSISTENCY
KEEPALIVE_SUCCESS = channel_tests.KEEPALIVE_SUCCESS


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.view = m.ChannelView._from_owner(n.IrChannelHandle(0x1000))
        self.addCleanup(setattr, self.view._owner, "value", None)

    @staticmethod
    def record(status, returned, data, size=None):
        def call(owner, output, diagnostic, capacity, required):
            assert owner.value == 0x1000
            assert len(data) <= capacity
            assert c.cast(output, c.POINTER(c.c_uint32))[0] == ABSENT
            if returned is not None:
                c.cast(output, c.POINTER(c.c_uint32))[0] = returned
            c.memmove(diagnostic, data, len(data))
            c.cast(required, c.POINTER(c.c_size_t))[0] = len(data) if size is None else size
            return status
        return call

    def error(self, status, returned, data, size=None):
        with mock.patch.object(n, DISABLE, side_effect=self.record(status, returned, data, size)) as call:
            with self.assertRaises(m.ChannelOperationError) as caught:
                self.view.disable()
            call.assert_called_once()
        self.assertTrue(self.view.is_open)
        return caught.exception

    def test_exact_raw_return(self):
        error = self.error(11, 0xF1234567, "refused μ\0".encode())
        self.assertEqual(error.provider_return, 0xF1234567, "exact raw provider Return")
        self.assertEqual((error.native_status, error.diagnostic, error.diagnostic_required),
                         (11, "refused μ", 11))
        self.assertIs(type(error.provider_return), int)
        self.assertEqual(self.error(11, 3, b"refused\0").provider_return, 3)
        # A successful provider Return can accompany a failed native cleanup.
        self.assertEqual(self.error(11, 0, b"cleanup\0").provider_return, 0)

    def test_absence_sentinel(self):
        for returned in (None, ABSENT):
            error = self.error(6, returned, b"exception\0")
            self.assertIsNone(error.provider_return, "absence sentinel is not a provider Return")

    def test_status_category(self):
        for status, kind in ((6, m.ErrorKind.PROVIDER_EXCEPTION), (11, FAILED),
                             (1, m.ErrorKind.INVALID_ARGUMENT), (-37, m.ErrorKind.UNKNOWN)):
            with self.subTest(status=status):
                error = self.error(status, ABSENT, b"native\0")
                self.assertIs(error.kind, kind, "native status category")
                self.assertEqual(error.native_status, status)

    def test_canonical_pickle(self):
        self.assertIs(common.ChannelOperationError, m.ChannelOperationError)
        self.assertIs(ir.ChannelOperationError, m.ChannelOperationError)
        self.assertEqual(m.ChannelOperationError.__module__, "ams_mel")
        for error in (self.error(11, 77, b"unknown\0"), self.error(6, ABSENT, b"thrown\0")):
            self.assertIsInstance(error, m.MelError)
            restored = pickle.loads(pickle.dumps(error))
            self.assertIs(type(restored), m.ChannelOperationError)
            self.assertEqual((vars(restored), restored.args), (vars(error), error.args))

    def test_contradictory_success(self):
        for returned, data, size in ((2, b"\0", 1), (77, b"\0", 1),
                                    (0, b"nonempty\0", 9), (0, b"\0", 5000)):
            with self.subTest(returned=returned, data=data, size=size):
                with mock.patch.object(n, DISABLE, side_effect=self.record(0, returned, data, size)) as call:
                    with self.assertRaises(m.ChannelOperationError, msg="contradictory success must be rejected") as caught:
                        self.view.disable()
                    call.assert_called_once()
                error = caught.exception
                self.assertIs(error.kind, PROTOCOL)
                self.assertEqual((error.native_status, error.provider_return, error.diagnostic_required),
                                 (0, returned, size))
                if data == b"nonempty\0":
                    self.assertEqual(error.diagnostic, "nonempty")

    def test_success_and_no_op(self):
        for returned in (0, ABSENT):
            with mock.patch.object(n, DISABLE, side_effect=self.record(0, returned, b"\0")) as call:
                self.assertIsNone(self.view.disable())
                call.assert_called_once()

    def test_malformed_diagnostics_keep_native_evidence(self):
        for payload, size, kind in ((b"", 0, PROTOCOL), (b"unterminated", 12, PROTOCOL),
                                    (b"a\0b\0", 4, PROTOCOL), (b"\xff\0", 2, m.ErrorKind.INVALID_UTF8)):
            for status in (0, 11):
                with self.subTest(payload=payload, status=status):
                    error = self.error(status, 77, payload, size)
                    self.assertIs(error.kind, kind)
                    self.assertEqual((error.native_status, error.provider_return, error.diagnostic_required),
                                     (status, 77, size))

    def test_oversized_failure_is_not_replayed(self):
        error = self.error(11, 4, b"prefix", 8192)
        self.assertEqual((error.kind, error.native_status, error.provider_return,
                          error.diagnostic, error.diagnostic_required), (FAILED, 11, 4, None, 8192))

    def test_preparation_failure_and_invocation_boundary(self):
        for name in ("c_uint32", "create_string_buffer", "memset", "c_size_t", "byref"):
            with self.subTest(name=name), mock.patch.object(n, DISABLE) as call:
                with mock.patch.object(_common._ctypes, name, side_effect=MemoryError):
                    with self.assertRaises(m.ChannelOperationError) as caught:
                        self.view.disable()
                error = caught.exception
                self.assertEqual((error.kind, error.native_status, error.provider_return,
                                  error.diagnostic_required), (m.ErrorKind.INTERNAL_ERROR, None, None, None))
                call.assert_not_called()
                self.assertTrue(self.view.is_open)
        failure = MemoryError("after dispatch")
        with mock.patch.object(n, DISABLE, side_effect=failure) as call:
            with self.assertRaises(MemoryError) as caught:
                self.view.disable()
            self.assertIs(caught.exception, failure)
            call.assert_called_once()

    def test_final_view_validation(self):
        byref = c.byref

        def close_during_last_argument(value):
            if isinstance(value, c.c_size_t):
                self.view._owner.value = None
            return byref(value)

        with mock.patch.object(c, "byref", side_effect=close_during_last_argument):
            with mock.patch.object(n, DISABLE, return_value=11) as call:
                with self.assertRaises(m.ChannelOperationError, msg="final weak-view validation") as caught:
                    self.view.disable()
                call.assert_not_called()
        error = caught.exception
        self.assertEqual((error.kind, error.native_status, error.provider_return, error.diagnostic_required),
                         (FAILED, None, None, None), "final weak-view validation")
        self.assertEqual(error.diagnostic, "disable on a closed channel view")

    def test_closed_view_rejected_locally(self):
        self.view._owner.value = None
        with mock.patch.object(n, DISABLE) as call:
            with self.assertRaises(m.ChannelOperationError) as caught:
                self.view.disable()
            self.assertEqual((caught.exception.kind, caught.exception.native_status), (FAILED, None))
            call.assert_not_called()


class MockScenario(foundation.MockScenario):
    def setUp(self):
        # Reuse only the compiled-mock lifetime/notification infrastructure;
        # the foundation suite retains its independent negative dispatch guards.
        directory = self.enterContext(tempfile.TemporaryDirectory(prefix="py-disable-"))
        self.log = Path(directory) / "events"
        self.enterContext(mock.patch.dict(os.environ, AMS_MEL_TEST_LIFETIME_LOG=str(self.log)))

    def scheduling(self, case):
        session = self.enterContext(self.open("sched-disable031-" + case, limit=16))
        channel = self.enterContext(session.open_scheduling_channel(foundation.config()))
        return session, channel

    def operation_error(self, action, status=11, returned=None, kind=FAILED,
                        message="Scheduling Disable failed or unavailable"):
        with self.assertRaises(m.ChannelOperationError) as caught:
            action()
        error = caught.exception
        self.assertEqual((error.kind, error.native_status, error.provider_return, error.diagnostic),
                         (kind, status, returned, message))
        self.assertEqual(error.diagnostic_required, len(message.encode()) + 1)

    def cycles(self):
        session, channel = self.scheduling("cycles")
        a = self.enterContext(channel.channel_view())
        b = self.enterContext(channel.channel_view())
        expected = b.capabilities()
        a.disable()
        b.disable()
        self.assertEqual(self.count("scheduling_disabled"), 0)
        a.close()
        self.assertTrue(b.is_open)
        session.close()
        for cycle in range(1, 4):
            channel.enable()
            channel.enable()
            b.disable()
            b.disable()
            self.assertEqual(b.capabilities(), expected)
            self.assertEqual(self.count("scheduling_enabled"), cycle)
            self.assertEqual(self.count("scheduling_disabled"), cycle)
            self.assertEqual(self.count("channel_detached"), 0)
        channel.enable()  # terminal Close owes exactly this last cycle's Disable
        channel.close()
        self.assertFalse(channel.is_open)
        self.assertTrue(b.is_open)
        self.operation_error(b.disable, message="channel is expired, ineligible, or standalone Disable is unsupported")
        self.assertEqual((self.count("scheduling_enabled"), self.count("scheduling_disabled"),
                          self.count("scheduling_attach_requested"), self.count("channel_detached")), (4, 4, 1, 1))
        self.check_unloaded()

    def collected(self):
        session = self.open("sched-disable031-never")
        channel = session.open_scheduling_channel(foundation.config())
        first, second = channel.channel_view(), channel.channel_view()
        with first, second:
            owners = weakref.ref(session), weakref.ref(channel)
            del session, channel
            gc.collect()
            self.assertEqual(tuple(owner() for owner in owners), (None, None))
            self.check_unloaded()
            self.operation_error(first.disable,
                                 message="channel is expired, ineligible, or standalone Disable is unsupported")
            first.close()
            self.assertTrue(second.is_open)
            self.assertEqual(self.count("scheduling_disabled"), 0)

    def failure(self, case, returned, detach_failure=False):
        session, channel = self.scheduling(case)
        a = self.enterContext(channel.channel_view())
        b = self.enterContext(channel.channel_view())
        channel.enable()
        if case == "throw":
            self.operation_error(a.disable, 6, kind=m.ErrorKind.PROVIDER_EXCEPTION)
        else:
            self.operation_error(a.disable, returned=returned)
        a.close()
        self.operation_error(b.disable)
        self.error(FAILED, channel.enable, 11)
        if detach_failure:
            self.error(FAILED, channel.close, 11, foundation.RETAINED)
            self.assertFalse(channel.is_open)  # Terminal admission; the Close retry handle remains.
            self.error(m.ErrorKind.INVALID_ARGUMENT, channel.enable)
            self.assertEqual(self.count("channel_detach_failed"), 1)
            self.assertEqual(self.count("scheduling_channel_destroyed"), 0)
        self.error(FAILED, channel.close, 11, "Scheduling disable failed")
        self.assertFalse(channel.is_open)
        self.operation_error(b.disable, message="channel is expired, ineligible, or standalone Disable is unsupported")
        self.assertEqual((self.count("scheduling_disabled"), self.count("scheduling_disable_leaving"),
                          self.count("channel_detached")), (1, 1, 1))
        session.close()
        self.check_unloaded()

    def deferred(self):
        session, channel = self.scheduling("pending-failed-detach")
        view = self.enterContext(channel.channel_view())
        observer = self.enterContext(closing(view.send_keepalive()))
        self.wait_probe(1, 4, 1)
        channel.enable()
        self.operation_error(view.disable, returned=2)
        self.error(FAILED, channel.close, 11, "Scheduling disable failed")
        self.assertFalse(channel.is_open)
        session.close()
        self.assertEqual(self.count("channel_detach_failed"), 0)
        self.error(m.ErrorKind.TIMEOUT, lambda: observer.wait(0), n.AMS_MEL_TIMEOUT)
        self.release(1)
        self.error(FAILED, lambda: observer.wait(5000), 11)
        self.error(FAILED, lambda: observer.wait(0), 11)
        self.reclaimed(1, 1)
        self.assertEqual(tuple(self.count(event) for event in (
            "scheduling_disabled", "channel_detach_failed", "channel_detached",
            "scheduling_channel_destroyed", "library_unloaded")), (1, 1, 0, 0, 0))
        channel.close()  # No public retry owner after deferred teardown.
        self.assertEqual(self.count("channel_detach_failed"), 1)

    def continuity(self):
        session, channel = self.scheduling("metadata")
        view = self.enterContext(channel.channel_view())
        names = ("execute_task_ack", "task_executing", "schedule_created",
                 "update_track_list", "task_events", "scan_performance")
        streams = [self.enterContext(getattr(channel, "open_" + name)(2)) for name in names]
        registration = ("execute_task_ack_registration_attempted", "task_executing_registration_attempted",
                        "sched_created_registered", "update_track_list_registered", "task_events_registered",
                        "scan_performance_registered")
        submissions = (
            (channel.exec_abort, replace(INFO, request_id=8001)),
            (channel.exec_stare, replace(STARE, command_id=8001)),
            (channel.exec_scan, replace(SCAN, command_id=8001)),
            (channel.exec_track, replace(TRACK, command_id=8001)),
            (channel.send_prioritized_tracks, replace(command(), command_id=8001)),
        )

        def submit_all():
            return [self.enterContext(closing(submit(value))) for submit, value in submissions]

        retired = [0, 0]

        def finish_all(requests):
            for family, request in enumerate(requests, 15):
                self.release(family)
                expected = ACCEPTED if family == 19 else KEEPALIVE_SUCCESS
                self.assertEqual(request.wait(5000), expected)
                index = int(family == 19)
                retired[index] += 1
                self.reclaimed((1, 12)[index], retired[index])
                self.assertEqual(request.wait(0), expected)

        initial_scan = streams[5].receive(0)
        channel.enable()
        requests = submit_all()
        original_scan = streams[5].receive(0)
        for _ in range(2):
            streams[4].receive(0)  # Leave room for the Disable TaskEvents report.
        self.assertEqual(self.requests(channel), 5)
        view.disable()
        self.assertEqual(self.requests(channel), 5)
        for request in requests:
            self.error(m.ErrorKind.TIMEOUT, lambda: request.wait(0), n.AMS_MEL_TIMEOUT)
        for submit, value in submissions:
            self.error(FAILED, lambda: submit(value), 11)
        retired = [4, 1]  # Refused submissions create and retire unused completion owners.
        for name in names:
            with self.subTest(duplicate=name), self.assertRaises(m.MelError) as caught:
                getattr(channel, "open_" + name)(2)
            self.assertIs(caught.exception.kind, m.ErrorKind.INVALID_ARGUMENT)
        self.assertEqual(tuple(self.count("scheduling_" + event) for event in registration), (1,) * 6)
        counters = [(value.events_received, value.events_dropped_queue_full,
                     value.malformed_or_unsupported) for value in (s.counters() for s in streams)]
        self.assertEqual(counters, [(6, 4, 0), (6, 4, 0), (5, 3, 0),
                                    (6, 4, 0), (10, 7, 0), (4, 0, 0)])
        drained = []
        for stream, queued in zip(streams, (2, 2, 2, 2, 1, 2), strict=True):
            drained.append([stream.receive(0) for _ in range(queued)])
            self.error(m.ErrorKind.TIMEOUT, lambda: stream.receive(0), n.AMS_MEL_TIMEOUT)
        check_report(self, drained[5][0], 1)
        check_report(self, drained[5][1], 2)
        self.assertEqual(drained[2][1].activity_count, 7)
        finish_all(requests)

        channel.enable()
        second = submit_all()
        for request in second:
            self.error(m.ErrorKind.TIMEOUT, lambda: request.wait(0), n.AMS_MEL_TIMEOUT)
        streams[5].close()
        with self.pin() as library:
            emit_ack = foundation.bind(library, "mock_scheduling_ack_deliver", c.c_uint32, c.c_uint32, c.c_uint)
            self.assertEqual(emit_ack(99, 100, 0), 1)
        self.assertEqual(streams[0].counters().events_received, 8)
        # Closing ScanPerformance did not stop delivery to Ack. Terminal
        # owner Close stops all five remaining queues but lets them drain.
        channel.close()
        session.close()
        self.assertEqual(self.count("channel_detached"), 0)
        for stream, queued in zip(streams[:5], (2, 1, 1, 1, 1), strict=True):
            reports = [stream.receive(0) for _ in range(queued)]
            if stream is streams[0]:
                self.assertEqual([report.command_id for report in reports], [71, 99])
            self.error(m.ErrorKind.STREAM_STOPPED, lambda: stream.receive(0), n.AMS_MEL_STREAM_STOPPED)
        for request in second:
            self.error(m.ErrorKind.TIMEOUT, lambda: request.wait(0), n.AMS_MEL_TIMEOUT)
        finish_all(second)
        self.check_unloaded()
        self.assertEqual(self.count("scheduling_disabled"), 2)
        self.assertEqual(self.count("channel_detached"), 1)
        self.assertEqual(tuple(self.count("scheduling_" + event) for event in (
            "abort_task_exec", "stare_task_exec", "scan_task_exec", "track_task_exec",
            "prioritized_track_list_sent")), (2,) * 5)
        check_report(self, initial_scan, 0)
        check_report(self, original_scan, 1)
        # Keep the observers and stream wrappers alive through provider unload.
        for request, expected in zip(requests, [KEEPALIVE_SUCCESS] * 4 + [ACCEPTED], strict=True):
            self.assertEqual(request.wait(0), expected)

    def communications(self):
        session = self.enterContext(self.open("common-meta-scheduling-seven"))
        channel = self.enterContext(session.open_scheduling_channel(foundation.config()))
        view = self.enterContext(channel.channel_view())
        comms = self.enterContext(view.open_comms_metadata(4))
        channel.enable()
        view.disable()
        self.assertEqual(comms.receive(0), m.CommsTestReport(71, 72))
        self.assertEqual(comms.receive(0), m.CommsTestReport(72, 73))
        self.error(m.ErrorKind.TIMEOUT, lambda: comms.receive(0), n.AMS_MEL_TIMEOUT)
        self.assertEqual(self.count("common_comms_registration"), 1)
        self.assertEqual(comms.counters().events_received, 2)
        view.close()
        channel.enable()
        channel.close()
        self.assertEqual(comms.receive(0), m.CommsTestReport(71, 72))
        self.error(m.ErrorKind.STREAM_STOPPED, lambda: comms.receive(0), n.AMS_MEL_STREAM_STOPPED)
        session.close()
        self.check_unloaded()

    def compatibility(self, family):
        acquire = family == "acquisition"
        names = {
            "c2": ("open_control_channel", m.ControlConfig),
            "health": ("open_health_channel", m.HealthConfig),
            "instrumentation": ("open_instrumentation_channel", m.InstrumentationConfig),
            "track": ("open_track_channel", m.TrackConfig),
            "stacked": ("open_stacked_channel", m.StackedConfig),
            "image": ("open_image_control", m.ImageControlConfig),
        }
        scenario = "image-disable041-cycles" if acquire else "common-meta-disable019-once"
        session = self.enterContext(self.open(scenario))
        if acquire:
            config = replace(channel_tests.CommonChannelTests.image_config(), buffer_count=3, queue_capacity=4)
            channel = self.enterContext(session.open_image_stream(config))
            enable = channel.start
        else:
            factory, configuration = names[family]
            channel = self.enterContext(getattr(session, factory)(configuration(**vars(foundation.config()))))
            enable = channel.start if family == "image" else channel.enable
        view = self.enterContext(channel.channel_view())
        if acquire:
            self.operation_error(view.disable, message="Image Disable failed or unavailable")
        else:
            view.disable()  # Other profiles accept Attached as a no-op.
        for _ in range(2):
            enable()
            view.disable()
            if acquire:
                self.operation_error(view.disable, message="Image Disable failed or unavailable")
                self.assertEqual(len(channel.receive(0).pixels), 12)
                self.error(m.ErrorKind.TIMEOUT, lambda: channel.receive(0), n.AMS_MEL_TIMEOUT)
            else:
                view.disable()
            self.assertEqual(self.count("channel_detached"), 0)
        channel.close()
        self.assertEqual(self.count("channel_detached"), 1)
        if acquire:
            self.assertEqual(self.count("channel_disabled"), 2)
        session.close()
        self.check_unloaded()


CASES = {case: ("failure", case, value) for case, value in (
    ("fail", 2), ("refuse", 3), ("throw", None), ("not-implemented", 4),
    ("bad-pointer", 1), ("unknown", 77),
)} | {"cycles": ("cycles",), "collected": ("collected",), "deferred": ("deferred",),
      "retained": ("failure", "failed-detach", 2, True), "continuity": ("continuity",),
      "communications": ("communications",)} | {
          family: ("compatibility", family) for family in
          ("c2", "health", "instrumentation", "track", "stacked", "image", "acquisition")
      }


class SchedulingDisableTests(unittest.TestCase):
    def isolated(self, *cases):
        for case in cases:
            with self.subTest(case=case):
                result = subprocess.run([sys.executable, "-W", "error", __file__, case],
                                        capture_output=True, text=True, timeout=45)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_cycles_and_weak_ownership(self):
        self.isolated("cycles", "collected")

    def test_provider_outcomes_and_sticky_failure(self):
        self.isolated("fail", "refuse", "throw", "not-implemented", "bad-pointer", "unknown")

    def test_cleanup_failure(self):
        self.isolated("retained", "deferred")

    def test_request_and_metadata_continuity(self):
        self.isolated("continuity", "communications")

    def test_shared_view_compatibility(self):
        self.isolated("c2", "health", "instrumentation", "track", "stacked", "image", "acquisition")

    def test_documented_mock_example(self):
        root = Path(__file__).resolve().parents[2]
        doc = (root / "docs/py-mel-043-scheduling-disable.md").read_text(encoding="utf-8")
        example = doc.split("```python\n", 1)[1].split("```", 1)[0]
        result = subprocess.run([sys.executable, "-W", "error", "-c", example], cwd=root,
                                capture_output=True, text=True, timeout=40)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.splitlines(), ["Mock Scheduling attachment re-enabled explicitly"])


if __name__ == "__main__":
    method, *args = CASES[sys.argv[1]]
    scenario = MockScenario(method)
    operation = getattr(scenario, method)
    setattr(scenario, method, lambda: operation(*args))
    result = unittest.TextTestRunner().run(scenario)
    sys.exit(0 if result.wasSuccessful() else 1)
