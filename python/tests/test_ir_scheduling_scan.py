"""PY-MEL-040: ScanTask values, publication, and compiled-mock ownership."""

from contextlib import ExitStack, closing
import ctypes as c
from dataclasses import FrozenInstanceError, fields, replace
from decimal import Decimal
from fractions import Fraction
import inspect
import os
from pathlib import Path
import pickle
import subprocess
import sys
import tempfile
from typing import get_type_hints
import unittest
from unittest import mock

import ams_mel as m
import ams_mel.ir as ir
from ams_mel import _errors, _native as n
import test_ir_scheduling_foundation as foundation
from test_ir_navigation import diagnostic
from test_ir_scheduling_abort import FIELDS as INFO_FIELDS, INFO, I64_MIN, I64_MAX, U32_MAX, invalid_inputs
from test_ir_scheduling_scan_performance import FAMILIES
from test_ir_scheduling_stare import corrupted, float_bits, from_bits


SUBMIT = "ams_mel_ir_scheduling_exec_scan"
CLOSE = "ams_mel_ir_return_request_close"
EVENT = "scheduling_scan_task_exec"
RETURN_FAMILY, SCAN_FAMILY = 1, 17
INVALID = m.ErrorKind.INVALID_ARGUMENT
FAILED = m.ErrorKind.PROVIDER_FAILED
PROTOCOL = m.ErrorKind.PROTOCOL_INCONSISTENCY
TIMEOUT = m.ErrorKind.TIMEOUT
SUCCESS = m.ReturnCompleted(m.CommandReturn.SUCCESS)
FRAME, DEGRADATION = m.CoordinateFrameReference, m.DegradationMethod
TASK_TYPES = {"command_id": int, "parameters": m.ScanParameters, "task_info": m.SchedulingTaskInfo}
SCAN_TYPES = {
    "elevation_defined_with_range_and_altitude": bool,
    "center_az_rad": float, "center_el_rad": float,
    "center_frame_ref_el": FRAME, "center_frame_ref_az": FRAME,
    "scan_width_rad": float, "scan_height_rad": float,
    "scan_type": m.ScanType, "scan_id": int,
    "scan_rate_rad_per_second": float, "preferred_revisit_interval_seconds": float,
    "required_revisit_interval_seconds": float, "max_range_of_interest_m": int,
    "min_range_of_interest_m": int, "elevation_scan_center_altitude_m": int,
    "elevation_scan_center_range_m": int, "degradation_method": DEGRADATION,
}
CONTROL_FIELDS = ("continuous_scan", "returning", "agile_scan")
PARAMETERS = m.ScanParameters(
    False, -0.0, from_bits(0x3FF3C0CA428C59DD), FRAME.INERTIAL, FRAME.AIRCRAFT,
    from_bits(1), from_bits(0x7FEFFFFFFFFFFFFF), m.ScanType(0x80000001, U32_MAX, 0xF1234567),
    0xFEDCBA98, from_bits(0x7FF8000000000042), float("-inf"), float("inf"),
    U32_MAX, 0xE0000002, 0xC0000003, 0xA0000004, DEGRADATION.REVISIT,
)
TASK = m.SchedulingScanTask(U32_MAX, PARAMETERS, INFO)


def scan_words(scan):
    words = []
    for name, kind in SCAN_TYPES.items():
        value = getattr(scan, name)
        if kind is float:
            words.append(float_bits(value))
        elif kind is m.ScanType:
            words.extend(getattr(value, control) for control in CONTROL_FIELDS)
        else:
            words.append(int(value))
    return tuple(words)


def task_words(task, scan):
    info = task.task_info
    return (task.command_id, *scan_words(scan), info.system_time_ns % (1 << 64),
            *(int(getattr(info, name)) for name in INFO_FIELDS[1:]))


def invalid_scans():
    class FalseComparison(int):
        def __lt__(self, other):
            return False

        def __gt__(self, other):
            return False

    common = (-1, U32_MAX + 1, False, 1.0, m.TaskListAction.NEXT, FalseComparison(U32_MAX + 1))
    for name, kind in SCAN_TYPES.items():
        values = {
            float: (True, "0", None, 1j, 1 << 2000),
            int: common,
            bool: (0, 1, 2, None),
            FRAME: (0, 1, DEGRADATION.VOLUME, False, "INERTIAL", None),
            DEGRADATION: (0, 3, FRAME.AIRCRAFT, True, None),
            m.ScanType: (None, PARAMETERS, vars(PARAMETERS.scan_type), object.__new__(m.ScanType)),
        }[kind]
        for value in values:
            yield name, corrupted(PARAMETERS, name, value)
    for name in CONTROL_FIELDS:
        for value in common:
            yield name, corrupted(PARAMETERS, "scan_type", corrupted(PARAMETERS.scan_type, name, value))
    for value in (PARAMETERS, PARAMETERS.scan_type):
        incomplete = replace(value)
        # Both missing fields have class-level defaults; those are not evidence of initialization.
        name = "scan_id" if type(value) is m.ScanParameters else "agile_scan"
        object.__delattr__(incomplete, name)
        yield name, (incomplete if type(value) is m.ScanParameters else
                     corrupted(PARAMETERS, "scan_type", incomplete))


class ValueTests(foundation.SchedulingCase):
    def test_canonical_frozen_values_and_pickle(self):
        for module in (m, ir):
            self.assertIs(module.SchedulingScanTask, type(TASK))
            self.assertEqual(module.__all__.count("SchedulingScanTask"), 1)
        for module in (m.common, m.rf):
            self.assertNotIn("SchedulingScanTask", module.__all__)
        self.assertEqual(type(TASK).__module__, "ams_mel")
        self.assertEqual(str(inspect.signature(m.SchedulingChannel.exec_scan)),
                         "(self, task: 'SchedulingScanTask') -> 'ReturnRequest'")
        for value, inventory in ((TASK, TASK_TYPES), (TASK.parameters, SCAN_TYPES),
                                 (TASK.parameters.scan_type, dict.fromkeys(CONTROL_FIELDS, int))):
            self.assertEqual(tuple(field.name for field in fields(value)), tuple(inventory))
            self.assertEqual(get_type_hints(type(value)), inventory)
            with self.assertRaises(FrozenInstanceError):
                setattr(value, next(iter(inventory)), None)
        with self.assertRaises(TypeError):
            m.SchedulingScanTask()
        restored = pickle.loads(pickle.dumps(TASK))
        self.assertIs(type(restored), m.SchedulingScanTask)
        self.assertIs(type(restored.parameters), ir.ScanParameters)
        self.assertIs(type(restored.parameters.scan_type), ir.ScanType)
        self.assertIs(type(restored.task_info), ir.SchedulingTaskInfo)
        self.assertIs(restored.parameters.center_frame_ref_el, ir.CoordinateFrameReference.INERTIAL)
        self.assertIs(restored.parameters.degradation_method, ir.DegradationMethod.REVISIT)
        self.assertIs(restored.task_info.action, ir.TaskListAction.NORMAL)
        self.assertEqual(task_words(restored, restored.parameters), task_words(TASK, TASK.parameters))

    def test_owns_nested_values_and_plain_floats(self):
        controls = m.ScanType(2, 3, U32_MAX)
        scan = m.ScanParameters(center_az_rad=Decimal("0.25"), center_el_rad=Fraction(1, 8), scan_type=controls)
        info = replace(INFO)
        task = m.SchedulingScanTask(0, scan, info)
        object.__setattr__(scan, "center_az_rad", 0)
        object.__setattr__(controls, "agile_scan", 0)
        object.__setattr__(info, "request_id", 0)
        self.assertIs(type(task.parameters.center_az_rad), float)
        self.assertIs(type(task.parameters.center_el_rad), float)
        self.assertEqual(task.parameters.center_az_rad, 0.25)
        self.assertEqual(task.parameters.center_el_rad, 0.125)
        self.assertEqual(task.parameters.scan_type.agile_scan, U32_MAX)
        self.assertEqual(task.task_info.request_id, INFO.request_id)

    def test_rejects_invalid_nested_sources(self):
        for name, scan in invalid_scans():
            with self.subTest(field=name):
                self.error(INVALID, lambda: replace(TASK, parameters=scan))
        self.error(INVALID, lambda: replace(TASK, task_info=corrupted(INFO, "action", 0)))


class BoundaryTests(foundation.MockScenario):
    def setUp(self):
        session = self.enterContext(m.Session.open(foundation.provider(), "sched-scan-success", ""))
        self.parent = self.enterContext(session.open_scheduling_channel(foundation.config()))
        self.parent.enable()

    def test_exact_ctypes_and_mock_fields(self):
        real = getattr(n, SUBMIT)
        seen = []

        def forward(parent, record, output, *args):
            raw = c.cast(record, c.POINTER(n.IrScanTaskV1)).contents
            seen.append(task_words(raw, raw.scan_parameters))
            self.assertIsNone(output.contents.value)
            return real(parent, record, output, *args)

        with self.pin() as library, mock.patch.object(n, SUBMIT, side_effect=forward) as submit:
            copy_words = foundation.bind(library, "mock_scheduling_scan_values", c.POINTER(c.c_uint64), result=None)
            expected = []
            for index, method in enumerate(DEGRADATION):
                scan = replace(PARAMETERS, degradation_method=method,
                               elevation_defined_with_range_and_altitude=bool(index % 2),
                               center_frame_ref_el=FRAME(index // 2), center_frame_ref_az=FRAME(index % 2))
                info = m.SchedulingTaskInfo((I64_MIN, I64_MAX, -17, 0)[index], 0xF0000005,
                                            m.TaskListAction(index), U32_MAX, 0x80000006)
                task = m.SchedulingScanTask((0, 0x80000000, 0xDEADBEEF, U32_MAX)[index], scan, info)
                words = task_words(task, scan)
                expected.append(words)
                with closing(self.parent.exec_scan(task)) as request:
                    self.assertIs(type(request), m.ReturnRequest)
                    self.assertEqual(request.wait(5000), SUCCESS)
                # Existing mock captures the native provider-facing getters.
                output = (c.c_uint64 * 26)()
                copy_words(output)
                self.assertEqual(list(output), [*words, 0])
            self.assertEqual(seen, expected)
            self.assertEqual(submit.call_count, len(expected))

    def test_revalidates_mutated_and_incomplete_values(self):
        with mock.patch.object(n, SUBMIT) as submit:
            for name, scan in invalid_scans():
                with self.subTest(field=name):
                    self.error(INVALID, lambda: self.parent.exec_scan(corrupted(TASK, "parameters", scan)))
            for name, values in invalid_inputs():
                for value in values:
                    with self.subTest(info=name):
                        task = corrupted(TASK, "task_info", corrupted(INFO, name, value))
                        self.error(INVALID, lambda: self.parent.exec_scan(task))
            for name, values in (
                ("command_id", (True, 1.0, -1, U32_MAX + 1, m.TaskListAction.NEXT)),
                ("parameters", (None, INFO, vars(PARAMETERS), object.__new__(m.ScanParameters))),
                ("task_info", (None, PARAMETERS, vars(INFO), object.__new__(m.SchedulingTaskInfo))),
            ):
                for value in values:
                    with self.subTest(task=name):
                        self.error(INVALID, lambda: replace(TASK, **{name: value}))
                        self.error(INVALID, lambda: self.parent.exec_scan(corrupted(TASK, name, value)))
            for value in (None, PARAMETERS, vars(TASK), object.__new__(m.SchedulingScanTask)):
                self.error(INVALID, lambda: self.parent.exec_scan(value))
            submit.assert_not_called()

    def test_numeric_conversion_uses_one_validated_snapshot(self):
        task = replace(TASK)
        scan, info = task.parameters, task.task_info
        expected = task_words(task, scan)
        conversions = []

        class MutatingFloat(float):
            def __float__(self):
                conversions.append(True)
                object.__setattr__(task, "command_id", -1)
                object.__setattr__(info, "priority", U32_MAX + 1)
                object.__setattr__(scan, "center_az_rad", 48.0)
                object.__setattr__(scan, "center_el_rad", "bad angle")
                object.__setattr__(scan, "center_frame_ref_az", 27)
                object.__setattr__(scan, "scan_id", -1)
                object.__setattr__(scan.scan_type, "returning", -2)
                return -0.0

        object.__setattr__(scan, "center_az_rad", MutatingFloat(-0.0))
        real = getattr(n, SUBMIT)

        def forward(parent, record, *args):
            raw = c.cast(record, c.POINTER(n.IrScanTaskV1)).contents
            self.assertEqual(task_words(raw, raw.scan_parameters), expected)
            return real(parent, record, *args)

        with mock.patch.object(n, SUBMIT, side_effect=forward) as submit:
            with closing(self.parent.exec_scan(task)) as request:
                self.assertEqual(request.wait(5000), SUCCESS)
            self.assertEqual(conversions, [True])
            self.error(INVALID, lambda: self.parent.exec_scan(task))
            submit.assert_called_once()

    def test_preparation_failures_do_not_dispatch(self):
        for module, name in ((n, "IrScanParamV1"), (n, "IrScanTypeV1"), (n, "IrScanTaskV1"),
                             (n, "IrTaskInfoV1"), (m.ReturnRequest, "_from_owner"),
                             (_errors._ctypes, "create_string_buffer"), (c, "byref")):
            with self.subTest(name=name), mock.patch.object(module, name, side_effect=MemoryError), \
                    mock.patch.object(n, SUBMIT) as submit, mock.patch.object(n, CLOSE) as close:
                with self.assertRaises(MemoryError):
                    self.parent.exec_scan(TASK)
                submit.assert_not_called()
                close.assert_not_called()
        with closing(self.parent.exec_scan(TASK)) as request:
            self.assertEqual(request.wait(5000), SUCCESS)

    def test_final_parent_validation(self):
        real = c.byref

        def close_at_boundary(value):
            if type(value) is n.IrScanTaskV1:
                self.parent.close()
            return real(value)

        with mock.patch.object(c, "byref", side_effect=close_at_boundary), mock.patch.object(n, SUBMIT) as submit:
            self.error(INVALID, lambda: self.parent.exec_scan(TASK))
            self.assertFalse(self.parent.is_open)
            submit.assert_not_called()

    def test_success_without_owner(self):
        with mock.patch.object(n, SUBMIT, side_effect=lambda *args: diagnostic(args)) as submit, \
                mock.patch.object(n, CLOSE) as close:
            self.error(PROTOCOL, lambda: self.parent.exec_scan(TASK),
                       message="ScanTask submission succeeded without returning a request owner")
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
                    raise SystemExit("uncertain consumption")

                with mock.patch.object(n, SUBMIT, side_effect=publish) as submit, \
                        mock.patch.object(n, CLOSE, side_effect=cleanup) as close:
                    if mode == "exception":
                        with self.assertRaises(KeyboardInterrupt) as raised:
                            self.parent.exec_scan(TASK)
                        self.assertIs(raised.exception, failure)
                        del raised, failure
                    elif mode == "contradictory success":
                        self.error(PROTOCOL, lambda: self.parent.exec_scan(TASK))
                    else:
                        self.error(FAILED, lambda: self.parent.exec_scan(TASK), n.AMS_MEL_PROVIDER_FAILED, mode)
                    submit.assert_called_once()
                    close.assert_called_once()
                    self.assertEqual(cleaned, [(0xCAFE, None, 0, None)])
                    self.assertIsNone(close.call_args.args[0].contents.value)


class Scenario(foundation.MockScenario):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory(prefix="py-scheduling-scan-"))
        self.log = Path(directory) / "events"
        self.enterContext(mock.patch.dict(os.environ, AMS_MEL_TEST_LIFETIME_LOG=str(self.log)))
        families = FAMILIES if self.scenario == "metadata" else ()
        permitted = {SUBMIT, *("ams_mel_ir_scheduling_" + family[1] for family in families)}
        self.forbidden_events = foundation.FORBIDDEN_EVENTS - {EVENT, *(family[2] for family in families)}
        forbidden = set(foundation.FORBIDDEN_FFI) - permitted
        if not families:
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
        notify = foundation.bind(n._LIBRARY, "ams_mel_test_completion_owner_notify",
                                 c.c_uint, c.c_uint, c.c_uint64, c.POINTER(c.c_uint64))
        observed = c.c_uint64()
        self.assertEqual(notify(RETURN_FAMILY, 0, 0, c.byref(observed)), 1)
        self.assertEqual(observed.value, expected)

    def check_teardown(self):
        self.check_unloaded()
        self.order("scheduling_disabled", *foundation.DESTROY)
        self.assertEqual(self.count(EVENT), 1)

    def result(self):
        case = self.scenario
        with self.open("sched-scan-" + case) as session, session.open_scheduling_channel(foundation.config()) as parent:
            self.error(FAILED, lambda: parent.exec_scan(TASK), n.AMS_MEL_PROVIDER_FAILED)
            self.assertEqual(self.count(EVENT), 0)
            self.retired()
            parent.enable()
            if case == "exec-throw":
                self.error(m.ErrorKind.PROVIDER_EXCEPTION, lambda: parent.exec_scan(TASK), n.AMS_MEL_PROVIDER_EXCEPTION)
            elif case == "invalid-future":
                self.error(FAILED, lambda: parent.exec_scan(TASK), n.AMS_MEL_PROVIDER_FAILED)
            else:
                with closing(parent.exec_scan(TASK)) as request:
                    for timeout in (5000, 0):
                        if case == "future-throw":
                            self.error(m.ErrorKind.PROVIDER_EXCEPTION, lambda: request.wait(timeout),
                                       n.AMS_MEL_PROVIDER_EXCEPTION)
                        elif case == "invalid-return":
                            self.error(FAILED, lambda: request.wait(timeout), n.AMS_MEL_PROVIDER_FAILED)
                        else:
                            member = case.upper().replace("-", "_")
                            expected = (m.ReturnRejected(m.MelErrorCode[member], "ScanTask rejection: " + "x" * 1024)
                                        if case in ("unsupported", "invalid-state") else
                                        m.ReturnCompleted(m.CommandReturn[member]))
                            self.assertEqual(request.wait(timeout), expected)
            self.retired(2)
        self.check_teardown()

    def lifetime(self):
        fail = self.scenario == "detach-fail"
        with self.open("sched-scan-detach-fail" if fail else "sched-scan-delayed") as session, \
                session.open_scheduling_channel(foundation.config()) as parent:
            parent.enable()
            with closing(parent.exec_scan(TASK)) as request:
                self.wait_probe(RETURN_FAMILY, 4, 1)
                for timeout in (0, 1):
                    self.error(TIMEOUT, lambda: request.wait(timeout), n.AMS_MEL_TIMEOUT)
                self.assertTrue(request.is_open)
                if self.scenario == "observer-first":
                    request.close()
                    self.error(INVALID, lambda: request.wait(0))
                else:
                    session.close()
                parent.close()
                session.close()
                self.error(INVALID, lambda: parent.exec_scan(TASK))
                self.assertEqual(self.count("scheduling_disabled"), 0)
                self.assertEqual(self.count("library_unloaded"), 0)
                self.release(SCAN_FAMILY)
                if fail:
                    for timeout in (5000, 0):
                        self.error(FAILED, lambda: request.wait(timeout), n.AMS_MEL_PROVIDER_FAILED,
                                   "deferred Scheduling cleanup failed")
                elif request.is_open:
                    self.assertEqual(request.wait(5000), SUCCESS)
                    self.assertEqual(request.wait(0), SUCCESS)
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

    def metadata(self):
        with self.open("common-meta-scheduling-seven") as session, \
                session.open_scheduling_channel(foundation.config()) as parent, \
                parent.channel_view() as view, ExitStack() as owners:
            comms = owners.enter_context(view.open_comms_metadata())
            parent.enable()
            self.assertEqual([self.count(family[2]) for family in FAMILIES], [0] * 6)
            streams = [owners.enter_context(getattr(parent, family[0])()) for family in FAMILIES]
            counts = [stream.counters() for stream in streams]
            self.assertTrue(all(count.events_received > 0 for count in counts))
            request = owners.enter_context(closing(parent.exec_scan(TASK)))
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
            self.release(SCAN_FAMILY)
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
        self.isolated("exec-throw", "invalid-future", "future-throw", "invalid-return")

    def test_close_orders_and_deferred_cleanup(self):
        self.isolated("parent-first", "observer-first", "detach-fail")

    def test_metadata_and_observation_are_independent(self):
        self.isolated("metadata")

    def test_documented_example(self):
        root = Path(__file__).resolve().parents[2]
        doc = (root / "docs/py-mel-040-scheduling-scan.md").read_text(encoding="utf-8")
        example = doc.split("```python\n", 1)[1].split("```", 1)[0]
        result = subprocess.run([sys.executable, "-W", "error", "-c", example], cwd=root,
                                env={**os.environ, "AMS_MEL_TEST_PROVIDER_DIR": str(foundation.provider().parent)},
                                text=True, capture_output=True, timeout=40)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.splitlines(), ["Mock ScanTask Return: SUCCESS"])


if __name__ == "__main__":
    case = Scenario()
    case.scenario = sys.argv[1]
    case.runTest = (case.metadata if case.scenario == "metadata" else
                    case.lifetime if case.scenario in ("parent-first", "observer-first", "detach-fail") else case.result)
    result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([case]))
    sys.exit(not result.wasSuccessful())
