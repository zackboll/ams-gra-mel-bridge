"""PY-MEL-039: StareTask values, publication and compiled-mock observation."""

from contextlib import ExitStack, closing
import ctypes as c
from dataclasses import FrozenInstanceError, fields, replace
import inspect
import os
from pathlib import Path
import pickle
import struct
import subprocess
import sys
import tempfile
from typing import get_type_hints
import unittest
from unittest import mock

import ams_mel as m
import ams_mel.ir as ir
from ams_mel import _errors, _native as n, _scheduling_stare
import test_ir_scheduling_foundation as foundation
from test_ir_navigation import diagnostic
from test_ir_scheduling_abort import FIELDS as INFO_FIELDS, INFO, I64_MIN, I64_MAX, U32_MAX, invalid_inputs
from test_ir_scheduling_scan_performance import FAMILIES


SUBMIT = "ams_mel_ir_scheduling_exec_stare"
CLOSE = "ams_mel_ir_return_request_close"
EVENT = "scheduling_stare_task_exec"
RETURN_FAMILY, STARE_FAMILY = 1, 16
INVALID = m.ErrorKind.INVALID_ARGUMENT
PROTOCOL = m.ErrorKind.PROTOCOL_INCONSISTENCY
FAILED = m.ErrorKind.PROVIDER_FAILED
TIMEOUT = m.ErrorKind.TIMEOUT
SUCCESS = m.ReturnCompleted(m.CommandReturn.SUCCESS)
FRAME = m.CoordinateFrameReference
PARAMETERS = m.SchedulingStareParameters(-0.0, 1.23456789012345, FRAME.INERTIAL, FRAME.AIRCRAFT, I64_MIN)
TASK = m.SchedulingStareTask(U32_MAX, PARAMETERS, INFO)
PARAMETER_TYPES = {"center_azimuth_rad": float, "center_elevation_rad": float,
                   "elevation_frame": FRAME, "azimuth_frame": FRAME, "duration_ns": int}
TASK_TYPES = {"command_id": int, "parameters": m.SchedulingStareParameters, "task_info": m.SchedulingTaskInfo}


def float_bits(value):
    return struct.unpack("=Q", struct.pack("=d", value))[0]


def from_bits(bits):
    return struct.unpack("=d", struct.pack("=Q", bits))[0]


def invalid_parameters():
    for name in ("center_azimuth_rad", "center_elevation_rad"):
        yield name, (True, "0", None, 1j, 1 << 2000)
    for name in ("elevation_frame", "azimuth_frame"):
        yield name, (0, 1, 2, -1, False, m.TaskListAction.NEXT, "AIRCRAFT", None)
    yield "duration_ns", (I64_MIN - 1, I64_MAX + 1, True, 1.0, m.TaskListAction.NEXT)


def invalid_task_fields():
    yield "command_id", (-1, U32_MAX + 1, True, 1.0, m.TaskListAction.NEXT)
    yield "parameters", (None, INFO, vars(PARAMETERS), object.__new__(m.SchedulingStareParameters))
    yield "task_info", (None, PARAMETERS, vars(INFO), object.__new__(m.SchedulingTaskInfo))


def corrupted(value, field, replacement):
    copy = replace(value)
    object.__setattr__(copy, field, replacement)
    return copy


class ValueTests(foundation.SchedulingCase):
    def test_canonical_frozen_values_and_pickle(self):
        for value, types in ((PARAMETERS, PARAMETER_TYPES), (TASK, TASK_TYPES)):
            cls = type(value)
            for module in (m, ir):
                self.assertIs(getattr(module, cls.__name__), cls)
                self.assertEqual(module.__all__.count(cls.__name__), 1)
            self.assertNotIn(cls.__name__, m.common.__all__)
            self.assertNotIn(cls.__name__, m.rf.__all__)
            self.assertEqual(cls.__module__, "ams_mel")
            self.assertEqual(tuple(field.name for field in fields(value)), tuple(types))
            self.assertEqual(get_type_hints(cls), types)
            with self.assertRaises(FrozenInstanceError):
                setattr(value, next(iter(types)), None)
            with self.assertRaises(TypeError):
                cls()
            restored = pickle.loads(pickle.dumps(value))
            self.assertIs(type(restored), cls)
            self.assertEqual(restored, value)
        self.assertIs(type(TASK.task_info), ir.SchedulingTaskInfo)
        self.assertIs(TASK.task_info.action, ir.TaskListAction.NORMAL)
        self.assertIs(PARAMETERS.elevation_frame, ir.CoordinateFrameReference.INERTIAL)
        self.assertIs(PARAMETERS.azimuth_frame, ir.CoordinateFrameReference.AIRCRAFT)
        self.assertEqual(str(inspect.signature(m.SchedulingChannel.exec_stare)),
                         "(self, task: 'SchedulingStareTask') -> 'ReturnRequest'")

    def test_owned_angle_is_a_plain_float(self):
        class Angle(float):
            pass

        source = Angle(-0.0)
        value = replace(PARAMETERS, center_azimuth_rad=source, center_elevation_rad=2)
        self.assertIs(type(value.center_azimuth_rad), float)
        self.assertIs(type(value.center_elevation_rad), float)
        self.assertEqual(float_bits(value.center_azimuth_rad), 0x8000000000000000)

    def test_invalid_construction(self):
        for original, invalid in ((PARAMETERS, invalid_parameters()), (TASK, invalid_task_fields())):
            for field, values in invalid:
                for value in values:
                    with self.subTest(field=field, value=value):
                        self.error(INVALID, lambda: replace(original, **{field: value}))
        self.error(INVALID, lambda: replace(TASK, parameters=corrupted(PARAMETERS, "duration_ns", True)))
        self.error(INVALID, lambda: replace(TASK, task_info=corrupted(INFO, "action", 0)))


class BoundaryTests(foundation.SchedulingCase):
    def setUp(self):
        session = self.enterContext(m.Session.open(foundation.provider(), "sched-stare-success", ""))
        self.parent = self.enterContext(session.open_scheduling_channel(foundation.config()))
        self.parent.enable()

    def test_exact_ctypes_fields(self):
        real = getattr(n, SUBMIT)
        seen = []

        def forward(parent, record, output, *args):
            raw = c.cast(record, c.POINTER(n.IrStareTaskV1)).contents
            seen.append((float_bits(raw.center_azimuth_rad), float_bits(raw.center_elevation_rad),
                         raw.duration_ns, raw.elevation_frame, raw.azimuth_frame, raw.command_id,
                         tuple(getattr(raw.task_info, name) for name in INFO_FIELDS)))
            self.assertIsNone(output.contents.value)
            return real(parent, record, output, *args)

        cases = (
            (0x8000000000000000, 0x3FF3C0CA428C59DD, I64_MIN, 0, 1, U32_MAX,
             (I64_MAX, 0xF1234567, 0, U32_MAX, 0x80000001)),
            (0x0000000000000001, 0x7FEFFFFFFFFFFFFF, I64_MAX, 1, 0, 0x80000000,
             (I64_MIN, 0, 1, 0x80000001, U32_MAX)),
            (0x7FF8000000000042, 0xFFF0000000000000, -17, 0, 0, 0, (0, U32_MAX, 2, 0, 3)),
            (0x7FF0000000000000, 0x0000000000000000, 0, 1, 1, 7, (-17, 7, 3, 2, 0)),
        )
        with mock.patch.object(n, SUBMIT, side_effect=forward) as submit:
            for az, el, duration, el_frame, az_frame, command, info in cases:
                time, request, action, precedence, priority = info
                task = m.SchedulingStareTask(
                    command, m.SchedulingStareParameters(from_bits(az), from_bits(el), FRAME(el_frame),
                                                         FRAME(az_frame), duration),
                    m.SchedulingTaskInfo(time, request, m.TaskListAction(action), precedence, priority),
                )
                with closing(self.parent.exec_stare(task)) as observer:
                    self.assertIs(type(observer), m.ReturnRequest)
                    self.assertEqual(observer.wait(5000), SUCCESS)
            self.assertEqual(seen, list(cases))
            self.assertEqual(submit.call_count, len(cases))

    def test_revalidates_mutated_and_incomplete_values(self):
        with mock.patch.object(n, SUBMIT) as submit:
            for field, values in invalid_parameters():
                for value in values:
                    with self.subTest(parameters=field):
                        task = corrupted(TASK, "parameters", corrupted(PARAMETERS, field, value))
                        self.error(INVALID, lambda: self.parent.exec_stare(task))
            for field, values in invalid_inputs():
                for value in values:
                    with self.subTest(task_info=field):
                        task = corrupted(TASK, "task_info", corrupted(INFO, field, value))
                        self.error(INVALID, lambda: self.parent.exec_stare(task))
            for field, values in invalid_task_fields():
                for value in values:
                    with self.subTest(task_field=field):
                        self.error(INVALID, lambda: self.parent.exec_stare(corrupted(TASK, field, value)))
            for value in (None, PARAMETERS, vars(TASK), object.__new__(m.SchedulingStareTask)):
                self.error(INVALID, lambda: self.parent.exec_stare(value))
            submit.assert_not_called()

    def test_marshals_the_validated_snapshot(self):
        parameters = replace(PARAMETERS)
        task = replace(TASK, parameters=parameters)
        convert = _scheduling_stare._validate_double

        def change_source(value, name):
            object.__setattr__(parameters, "center_elevation_rad", None)
            object.__setattr__(parameters, "duration_ns", I64_MAX + 1)
            object.__setattr__(task, "command_id", -1)
            return convert(value, name)

        dispatch = getattr(n, SUBMIT)

        def forward(parent, record, *args):
            raw = c.cast(record, c.POINTER(n.IrStareTaskV1)).contents
            self.assertEqual(raw.center_elevation_rad, PARAMETERS.center_elevation_rad)
            self.assertEqual(raw.duration_ns, I64_MIN)
            self.assertEqual(raw.command_id, U32_MAX)
            return dispatch(parent, record, *args)

        with mock.patch.object(_scheduling_stare, "_validate_double", side_effect=change_source), \
                mock.patch.object(n, SUBMIT, side_effect=forward) as submit, \
                closing(self.parent.exec_stare(task)) as request:
            self.assertEqual(request.wait(5000), SUCCESS)
            submit.assert_called_once()

    def test_preparation_failure_does_not_dispatch(self):
        for module, name in ((n, "IrStareTaskV1"), (n, "IrTaskInfoV1"),
                             (m.ReturnRequest, "_from_owner"), (_errors._ctypes, "create_string_buffer"),
                             (c, "byref")):
            with self.subTest(name=name), mock.patch.object(module, name, side_effect=MemoryError), \
                    mock.patch.object(n, SUBMIT) as submit, mock.patch.object(n, CLOSE) as close:
                with self.assertRaises(MemoryError):
                    self.parent.exec_stare(TASK)
                submit.assert_not_called()
                close.assert_not_called()
        with closing(self.parent.exec_stare(TASK)) as observer:
            self.assertEqual(observer.wait(5000), SUCCESS)

    def test_final_parent_validation(self):
        real = c.byref

        def close_during_arguments(value):
            if type(value) is n.IrStareTaskV1:
                self.parent.close()
            return real(value)

        with mock.patch.object(c, "byref", side_effect=close_during_arguments), mock.patch.object(n, SUBMIT) as submit:
            self.error(INVALID, lambda: self.parent.exec_stare(TASK))
            self.assertFalse(self.parent.is_open)
            self.error(INVALID, lambda: self.parent.exec_stare(TASK))
            submit.assert_not_called()

    def test_success_without_owner(self):
        with mock.patch.object(n, SUBMIT, side_effect=lambda *args: diagnostic(args)) as submit, \
                mock.patch.object(n, CLOSE) as close:
            self.error(PROTOCOL, lambda: self.parent.exec_stare(TASK),
                       message="StareTask submission succeeded without returning a request owner")
            submit.assert_called_once()
            close.assert_not_called()

    def test_unexpected_owner_cleanup_preserves_primary_error(self):
        for mode in ("native failure", "contradictory success", "exception"):
            with self.subTest(mode=mode):
                failure = KeyboardInterrupt("after publication")
                cleaned = []

                def publish(*args):
                    args[2].contents.value = 0xCAFE
                    if mode == "exception":
                        raise failure
                    status = n.AMS_MEL_OK if mode == "contradictory success" else n.AMS_MEL_PROVIDER_FAILED
                    return diagnostic(args, status, mode.encode())

                def cleanup(output, buffer, capacity, required):
                    cleaned.append((output.contents.value, buffer, capacity, required))
                    # Consumption is uncertain, even though the slot still looks live.
                    raise SystemExit("injected cleanup exception")

                with mock.patch.object(n, SUBMIT, side_effect=publish) as submit, \
                        mock.patch.object(n, CLOSE, side_effect=cleanup) as close:
                    if mode == "exception":
                        with self.assertRaises(KeyboardInterrupt) as raised:
                            self.parent.exec_stare(TASK)
                        self.assertIs(raised.exception, failure)
                        del failure, raised
                    elif mode == "contradictory success":
                        self.error(PROTOCOL, lambda: self.parent.exec_stare(TASK))
                    else:
                        self.error(FAILED, lambda: self.parent.exec_stare(TASK), n.AMS_MEL_PROVIDER_FAILED, mode)
                    submit.assert_called_once()
                    close.assert_called_once()
                    self.assertEqual(cleaned, [(0xCAFE, None, 0, None)])
                    self.assertIsNone(close.call_args.args[0].contents.value)


class Scenario(foundation.MockScenario):
    """New process per fixture: completion notifications and DSO residency are local."""

    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory(prefix="py-scheduling-stare-"))
        self.log = Path(directory) / "events"
        self.enterContext(mock.patch.dict(os.environ, AMS_MEL_TEST_LIFETIME_LOG=str(self.log)))
        families = FAMILIES if self.scenario == "metadata" else ()
        permitted = {SUBMIT, *("ams_mel_ir_scheduling_" + family[1] for family in families)}
        self.forbidden_events = foundation.FORBIDDEN_EVENTS - {EVENT, *(family[2] for family in families)}
        forbidden = set(foundation.FORBIDDEN_FFI) - permitted
        if self.scenario != "metadata":
            forbidden.add("ams_mel_ir_channel_comms_metadata_open")
        self.spies = [self.enterContext(mock.patch.object(n, name, side_effect=AssertionError(name)))
                      for name in sorted(forbidden)]
        self.addCleanup(self.check_scope)

    def check_scope(self):
        self.assertTrue(self.forbidden_events.isdisjoint(self.events()), self.events())
        self.assertEqual(self.count("common_comms_registration"), int(self.scenario == "metadata"))
        for spy in self.spies:
            spy.assert_not_called()

    def retired(self, expected=1):
        wait = foundation.bind(n._LIBRARY, "ams_mel_test_completion_owner_notify",
                               c.c_uint, c.c_uint, c.c_uint64, c.POINTER(c.c_uint64))
        observed = c.c_uint64()
        self.assertEqual(wait(RETURN_FAMILY, 0, 0, c.byref(observed)), 1)
        self.assertEqual(observed.value, expected)

    def check_teardown(self):
        self.check_unloaded()
        self.order("scheduling_disabled", *foundation.DESTROY)
        self.assertEqual(self.count(EVENT), 1)

    def result(self):
        case = self.scenario
        with self.open("sched-stare-" + case) as session, \
                session.open_scheduling_channel(foundation.config()) as parent:
            self.error(FAILED, lambda: parent.exec_stare(TASK), n.AMS_MEL_PROVIDER_FAILED)
            self.assertEqual(self.count(EVENT), 0)
            self.retired()
            parent.enable()
            if case == "exec-throw":
                self.error(m.ErrorKind.PROVIDER_EXCEPTION, lambda: parent.exec_stare(TASK), n.AMS_MEL_PROVIDER_EXCEPTION)
            elif case == "invalid-future":
                self.error(FAILED, lambda: parent.exec_stare(TASK), n.AMS_MEL_PROVIDER_FAILED)
            else:
                with closing(parent.exec_stare(TASK)) as request:
                    for timeout in (5000, 0):
                        if case == "future-throw":
                            self.error(m.ErrorKind.PROVIDER_EXCEPTION, lambda: request.wait(timeout),
                                       n.AMS_MEL_PROVIDER_EXCEPTION)
                        elif case in ("invalid-return", "null", "malformed"):
                            self.error(FAILED, lambda: request.wait(timeout), n.AMS_MEL_PROVIDER_FAILED)
                        else:
                            if case in ("unsupported", "invalid-state"):
                                code = m.MelErrorCode[case.upper().replace("-", "_")]
                                expected = m.ReturnRejected(code, "StareTask rejection: " + "x" * 1024)
                            else:
                                expected = m.ReturnCompleted(m.CommandReturn[case.upper().replace("-", "_")])
                            self.assertEqual(request.wait(timeout), expected)
            self.retired(2)
        self.check_teardown()

    def lifetime(self):
        fail = self.scenario == "detach-fail"
        with self.open("sched-stare-detach-fail" if fail else "sched-stare-delayed") as session, \
                session.open_scheduling_channel(foundation.config()) as parent, parent.channel_view() as view:
            parent.enable()
            with closing(parent.exec_stare(TASK)) as request:
                self.wait_probe(RETURN_FAMILY, 4, 1)
                self.error(TIMEOUT, lambda: request.wait(0), n.AMS_MEL_TIMEOUT)
                self.error(TIMEOUT, lambda: request.wait(1), n.AMS_MEL_TIMEOUT)
                self.assertTrue(request.is_open)
                if self.scenario == "observer-first":
                    request.close()
                    self.error(INVALID, lambda: request.wait(0))
                view.close()
                session.close()
                parent.close()
                self.error(INVALID, lambda: parent.exec_stare(TASK))
                self.assertEqual(self.count("scheduling_disabled"), 0)
                self.assertEqual(self.count("library_unloaded"), 0)
                self.release(STARE_FAMILY)
                if fail:
                    for timeout in (5000, 0):
                        self.error(FAILED, lambda: request.wait(timeout), n.AMS_MEL_PROVIDER_FAILED,
                                   "deferred Scheduling cleanup failed")
                elif request.is_open:
                    cached = request.wait(5000)
                    self.assertEqual(cached, SUCCESS)
                    self.assertEqual(request.wait(0), cached)
            self.retired()
            if fail:
                self.assertEqual(self.count("channel_detach_failed"), 1)
                self.assertEqual(self.count("scheduling_disabled"), 1)
                self.assertEqual(self.count("scheduling_channel_destroyed"), 0)
                with self.pin():
                    self.assertEqual(self.count("library_unloaded"), 0)
                self.assertEqual(self.count(EVENT), 1)
            else:
                self.check_teardown()
                if self.scenario == "parent-first":
                    self.assertEqual(pickle.loads(pickle.dumps(cached)), SUCCESS)

    def metadata(self):
        with self.open("common-meta-scheduling-seven") as session, \
                session.open_scheduling_channel(foundation.config()) as parent, \
                parent.channel_view() as view, ExitStack() as owners:
            comms = owners.enter_context(view.open_comms_metadata())
            parent.enable()  # The mock publishes its independent common report here.
            self.assertEqual([self.count(family[2]) for family in FAMILIES], [0] * 6)
            streams = [owners.enter_context(getattr(parent, family[0])()) for family in FAMILIES]
            counts = [stream.counters() for stream in streams]
            self.assertTrue(all(count.events_received > 0 for count in counts))
            request = owners.enter_context(closing(parent.exec_stare(TASK)))
            self.wait_probe(RETURN_FAMILY, 4, 1)
            self.assertEqual([stream.counters() for stream in streams], counts)
            with self.pin() as library:
                deliver = foundation.bind(library, "mock_scheduling_ack_deliver", c.c_uint32, c.c_uint32, c.c_uint)
                self.assertEqual(deliver(TASK.command_id, INFO.request_id, 0), 1)
            self.error(TIMEOUT, lambda: request.wait(0), n.AMS_MEL_TIMEOUT)
            ack = streams[0]
            for _ in range(counts[0].events_received):
                self.assertNotEqual(ack.receive(0), m.ExecuteTaskAck(TASK.command_id, INFO.request_id))
            self.assertEqual(ack.receive(0), m.ExecuteTaskAck(TASK.command_id, INFO.request_id))
            self.error(TIMEOUT, lambda: ack.receive(0), n.AMS_MEL_TIMEOUT)
            ack.close()
            self.error(TIMEOUT, lambda: request.wait(1), n.AMS_MEL_TIMEOUT)
            self.release(STARE_FAMILY)
            self.assertEqual(request.wait(5000), SUCCESS)
            request.close()
            self.retired()
            for stream, count in zip(streams[1:], counts[1:], strict=True):
                self.assertEqual(stream.counters(), count)
                for _ in range(count.events_received):
                    stream.receive(0)
                self.error(TIMEOUT, lambda: stream.receive(0), n.AMS_MEL_TIMEOUT)
            self.assertEqual(comms.receive(0), m.CommsTestReport(71, 72))
            self.error(TIMEOUT, lambda: comms.receive(0), n.AMS_MEL_TIMEOUT)
            self.assertEqual([self.count(family[2]) for family in FAMILIES], [1] * 6)
        self.check_teardown()


class CompiledMockTests(unittest.TestCase):
    def isolated(self, *cases):
        for case in cases:
            with self.subTest(case=case):
                result = subprocess.run([sys.executable, "-W", "error", __file__, case],
                                        text=True, capture_output=True, timeout=40)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_completed_and_rejected_returns(self):
        self.isolated("success", "fail", "not-supported", "not-implemented", "unsupported", "invalid-state")

    def test_submission_and_completion_failures(self):
        self.isolated("exec-throw", "invalid-future", "future-throw", "null", "malformed", "invalid-return")

    def test_close_orders_and_deferred_cleanup(self):
        self.isolated("parent-first", "observer-first", "detach-fail")

    def test_metadata_and_observation_are_independent(self):
        self.isolated("metadata")

    def test_documented_example(self):
        root = Path(__file__).resolve().parents[2]
        doc = (root / "docs/py-mel-039-scheduling-stare.md").read_text(encoding="utf-8")
        example = doc.split("```python\n", 1)[1].split("```", 1)[0]
        result = subprocess.run([sys.executable, "-W", "error", "-c", example], cwd=root,
                                env={**os.environ, "AMS_MEL_TEST_PROVIDER_DIR": str(foundation.provider().parent)},
                                text=True, capture_output=True, timeout=40)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.splitlines(), ["Mock StareTask Return: SUCCESS"])


if __name__ == "__main__":
    case = Scenario()
    case.scenario = sys.argv[1]
    case.runTest = (case.metadata if case.scenario == "metadata" else
                    case.lifetime if case.scenario in ("parent-first", "observer-first", "detach-fail") else case.result)
    result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([case]))
    sys.exit(not result.wasSuccessful())
