"""PY-MEL-041: fixed-storage TrackTask values and asynchronous mock ownership."""

from contextlib import ExitStack, closing
import ctypes as c
from dataclasses import FrozenInstanceError, fields, replace
import gc
import os
from pathlib import Path
import pickle
import subprocess
import sys
import tempfile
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


SUBMIT = "ams_mel_ir_scheduling_exec_track"
CLOSE = "ams_mel_ir_return_request_close"
EVENT = "scheduling_track_task_exec"
RETURN_FAMILY, TRACK_FAMILY = 1, 18
INVALID, FAILED = m.ErrorKind.INVALID_ARGUMENT, m.ErrorKind.PROVIDER_FAILED
PROTOCOL, TIMEOUT = m.ErrorKind.PROTOCOL_INCONSISTENCY, m.ErrorKind.TIMEOUT
SUCCESS = m.ReturnCompleted(m.CommandReturn.SUCCESS)
CAPACITY = 255
I32_MIN, I32_MAX = -(1 << 31), (1 << 31) - 1
ANGLES = ("location_azimuth_rad", "location_elevation_rad",
          "rate_azimuth_rad_per_second", "rate_elevation_rad_per_second")
TARGETS = (
    m.SchedulingTrackTarget(I32_MIN, -0.0, from_bits(1), from_bits(0x7FF8000000000042), float("inf")),
    m.SchedulingTrackTarget(I32_MAX, from_bits(0x7FEFFFFFFFFFFFFF), float("-inf"),
                            from_bits(0x3FF3C0CA428C59DD), from_bits(0x8000000000000001)),
    *(m.SchedulingTrackTarget(-1 if i % 2 else i, i + 0.125, -i - 0.25, i + 0.375, -i - 0.5)
      for i in range(2, CAPACITY)),
)
PARAMETERS = m.SchedulingTrackParameters(I64_MIN, 1, TARGETS)
TASK = m.SchedulingTrackTask(U32_MAX, PARAMETERS, INFO)


def task_words(task, parameters):
    info = task.task_info
    words = [task.command_id, parameters.duration_ns % (1 << 64), parameters.count,
             info.system_time_ns % (1 << 64), *(int(getattr(info, name)) for name in INFO_FIELDS[1:])]
    for target in parameters.targets:
        words.extend((target.target_id % (1 << 64), *(float_bits(getattr(target, field)) for field in ANGLES)))
    return words


class ValueTests(foundation.SchedulingCase):
    def test_canonical_inventory_and_pickle(self):
        for obj, names in (
            (TARGETS[0], ("target_id", *ANGLES)),
            (PARAMETERS, ("duration_ns", "count", "targets")),
            (TASK, ("command_id", "parameters", "task_info")),
        ):
            cls = type(obj)
            self.assertIs(getattr(ir, cls.__name__), cls)
            self.assertIs(getattr(m, cls.__name__), cls)
            self.assertEqual(tuple(field.name for field in fields(cls)), names)
            self.assertIs(type(pickle.loads(pickle.dumps(obj))), cls)
            with self.assertRaises(FrozenInstanceError):
                setattr(obj, names[0], 0)
        roundtrip = pickle.loads(pickle.dumps(TASK))
        self.assertEqual(task_words(roundtrip, roundtrip.parameters), task_words(TASK, TASK.parameters))
        self.assertIs(type(roundtrip.parameters.targets), tuple)
        self.assertIs(type(roundtrip.task_info), m.SchedulingTaskInfo)
        self.assertIs(type(roundtrip.task_info.action), m.TaskListAction)
        for module in (ir, m):
            self.assertEqual(module.__all__.count("SCHEDULING_TRACK_TARGET_CAPACITY"), 1)
            self.assertEqual(module.SCHEDULING_TRACK_TARGET_CAPACITY, CAPACITY)

    def test_fixed_storage_and_independent_count(self):
        for count in (0, 1, CAPACITY):
            parameters = m.SchedulingTrackParameters(0, count, list(TARGETS))
            self.assertEqual(parameters.count, count)
            self.assertIs(type(parameters.targets), tuple)
            self.assertEqual(len(parameters.targets), CAPACITY)
            self.assertEqual([row.target_id for row in parameters.targets], [row.target_id for row in TARGETS])
        for entries in ((), TARGETS[:-1], TARGETS + TARGETS, list(TARGETS) + [None], iter(TARGETS)):
            self.error(INVALID, lambda: m.SchedulingTrackParameters(0, 0, entries))
        for count in (-1, CAPACITY + 1, U32_MAX, U32_MAX + 1, True, 1.0, m.TaskListAction.NEXT):
            self.error(INVALID, lambda: m.SchedulingTrackParameters(0, count, TARGETS))

    def test_owned_snapshots_isolate_nested_sources(self):
        target = replace(TARGETS[-1])
        mutable = [*TARGETS[:-1], target]
        parameters = m.SchedulingTrackParameters(19, 0, mutable)
        info = replace(INFO)
        task = m.SchedulingTrackTask(0, parameters, info)
        mutable.clear()
        object.__setattr__(target, "target_id", 5)
        self.assertEqual(parameters.targets[-1].target_id, TARGETS[-1].target_id)
        object.__setattr__(parameters.targets[-1], "target_id", 6)
        object.__setattr__(parameters, "count", 200)
        object.__setattr__(info, "priority", 0)
        self.assertEqual(task.parameters.targets[-1].target_id, TARGETS[-1].target_id)
        self.assertEqual(task.parameters.count, 0)
        self.assertEqual(task.task_info, INFO)


class BoundaryTests(foundation.MockScenario):
    def setUp(self):
        session = self.enterContext(self.open("sched-track-success"))
        self.parent = self.enterContext(session.open_scheduling_channel(foundation.config()))
        self.parent.enable()

    def test_exact_ctypes_and_mock_fields(self):
        real = getattr(n, SUBMIT)

        def forward(parent, record, output, *args):
            raw = c.cast(record, c.POINTER(n.IrTrackTaskV1)).contents
            self.assertEqual(task_words(raw, raw.track_parameters), expected, "TrackTask ctypes fields")
            self.assertIsNone(output.contents.value)
            return real(parent, record, output, *args)

        with self.pin() as library, mock.patch.object(n, SUBMIT, side_effect=forward) as submit:
            getter_values = foundation.bind(library, "mock_scheduling_track_values", c.POINTER(c.c_uint64), result=None)
            output = (c.c_uint64 * (8 + CAPACITY * 5))()
            for index, action in enumerate(m.TaskListAction):
                info = m.SchedulingTaskInfo((I64_MIN, I64_MAX, -17, 0)[index], (U32_MAX, 0, 97, 9)[index],
                                            action, (0, U32_MAX, 77, 0x80000001)[index],
                                            (U32_MAX, 0, 89, 0xF1234567)[index])
                task = m.SchedulingTrackTask((0, U32_MAX, 0x80000000, 12)[index],
                    m.SchedulingTrackParameters((I64_MIN, I64_MAX, 0, -1)[index], (0, 1, 254, 255)[index], TARGETS), info)
                expected = task_words(task, task.parameters)
                # Use the original inputs as the independent oracle, including
                # any binary64 bits lost during public construction.
                self.assertEqual(expected[:8], [task.command_id, (I64_MIN, I64_MAX, 0, -1)[index] % (1 << 64),
                                               (0, 1, 254, 255)[index], info.system_time_ns % (1 << 64),
                                               info.request_id, int(action), info.precedence_within_priority, info.priority])
                self.assertEqual(expected[8:], [word for row in TARGETS for word in
                                                (row.target_id % (1 << 64),
                                                 *(float_bits(getattr(row, field)) for field in ANGLES))])
                self.assertEqual(expected[9], 0x8000000000000000)
                self.assertEqual(expected[11], 0x7FF8000000000042)
                with closing(self.parent.exec_track(task)) as request:
                    self.assertIs(type(request), m.ReturnRequest)
                    self.assertEqual(request.wait(5000), SUCCESS)
                getter_values(output)
                self.assertEqual(list(output), expected, "TrackTask published getters")
            self.assertEqual(submit.call_count, 4)

    def test_rejects_invalid_inactive_entries(self):
        bad_entries = [None, INFO, vars(TARGETS[-1]), object.__new__(m.SchedulingTrackTarget)]
        for field, values in (("target_id", (I32_MIN - 1, I32_MAX + 1, True, 1.0, m.TaskListAction.NEXT)),
                              *((name, (None, "0", False, 1j, 1 << 2000)) for name in ANGLES)):
            bad_entries.extend(corrupted(TARGETS[-1], field, value) for value in values)
        with mock.patch.object(n, SUBMIT, side_effect=AssertionError("invalid inactive entry reached native dispatch")) as submit:
            for entry in bad_entries:
                entries = (*TARGETS[:-1], entry)
                self.error(INVALID, lambda: m.SchedulingTrackParameters(0, 0, entries))
                parameters = corrupted(PARAMETERS, "targets", list(entries))
                task = corrupted(TASK, "parameters", parameters)
                self.error(INVALID, lambda: self.parent.exec_track(task))
            submit.assert_not_called()

    def test_revalidates_nested_task_info(self):
        with mock.patch.object(n, SUBMIT, side_effect=AssertionError("invalid TaskInfo reached native dispatch")) as submit:
            for field, values in invalid_inputs():
                for value in values:
                    with self.subTest(info=field):
                        task = corrupted(TASK, "task_info", corrupted(INFO, field, value))
                        self.error(INVALID, lambda: self.parent.exec_track(task))
            submit.assert_not_called()

    def test_revalidates_mutated_and_incomplete_tasks(self):
        with mock.patch.object(n, SUBMIT) as submit:
            for field, values in (
                ("command_id", (-1, U32_MAX + 1, True, 1.0, m.TaskListAction.NEXT)),
                ("parameters", (None, vars(PARAMETERS), object.__new__(m.SchedulingTrackParameters))),
                ("task_info", (None, vars(INFO), object.__new__(m.SchedulingTaskInfo))),
            ):
                for value in values:
                    self.error(INVALID, lambda: replace(TASK, **{field: value}))
                    self.error(INVALID, lambda: self.parent.exec_track(corrupted(TASK, field, value)))
            for field, values in (("duration_ns", (I64_MIN - 1, I64_MAX + 1, 0.0, True)),
                                  ("count", (-1, 256, U32_MAX + 1, 0.0, True)),
                                  ("targets", ((), TARGETS + TARGETS, iter(TARGETS)))):
                for value in values:
                    self.error(INVALID, lambda: replace(PARAMETERS, **{field: value}))
                    task = corrupted(TASK, "parameters", corrupted(PARAMETERS, field, value))
                    self.error(INVALID, lambda: self.parent.exec_track(task))
            for value in (None, PARAMETERS, vars(TASK), object.__new__(m.SchedulingTrackTask)):
                self.error(INVALID, lambda: self.parent.exec_track(value))
            submit.assert_not_called()

    def test_numeric_conversion_uses_one_validated_snapshot(self):
        task = replace(TASK)
        parameters, info = task.parameters, task.task_info
        expected = task_words(task, parameters)
        first, last = parameters.targets[0], parameters.targets[-1]
        storage = list(parameters.targets)
        object.__setattr__(parameters, "targets", storage)
        conversions = []

        class MutatingFloat(float):
            def __float__(self):
                conversions.append(True)
                object.__setattr__(task, "command_id", -1)
                object.__setattr__(info, "priority", -1)
                object.__setattr__(parameters, "count", 256)
                object.__setattr__(first, "location_elevation_rad", "bad")
                object.__setattr__(last, "target_id", -2)
                storage.clear()
                return -0.0

        object.__setattr__(first, "location_azimuth_rad", MutatingFloat(-0.0))
        real = getattr(n, SUBMIT)

        def forward(parent, record, *args):
            raw = c.cast(record, c.POINTER(n.IrTrackTaskV1)).contents
            self.assertEqual(task_words(raw, raw.track_parameters), expected, "TrackTask reentry snapshot")
            return real(parent, record, *args)

        with mock.patch.object(n, SUBMIT, side_effect=forward) as submit:
            with closing(self.parent.exec_track(task)) as request:
                self.assertEqual(request.wait(5000), SUCCESS)
            self.assertEqual(conversions, [True])
            self.error(INVALID, lambda: self.parent.exec_track(task))
            submit.assert_called_once()

    def test_preparation_failures_do_not_dispatch(self):
        for module, name in ((n, "IrTrackTaskV1"), (n, "IrTrackTaskDataV1"), (n, "IrTaskInfoV1"),
                             (m.ReturnRequest, "_from_owner"), (_errors._ctypes, "create_string_buffer"), (c, "byref")):
            with self.subTest(name=name), mock.patch.object(module, name, side_effect=MemoryError), \
                    mock.patch.object(n, SUBMIT) as submit, mock.patch.object(n, CLOSE) as close:
                with self.assertRaises(MemoryError):
                    self.parent.exec_track(TASK)
                submit.assert_not_called()
                close.assert_not_called()
        with closing(self.parent.exec_track(TASK)) as request:
            self.assertEqual(request.wait(5000), SUCCESS)

    def test_final_parent_validation(self):
        real = c.byref

        def close_at_boundary(value):
            if type(value) is n.IrTrackTaskV1:
                self.parent.close()
            return real(value)

        with mock.patch.object(c, "byref", side_effect=close_at_boundary), mock.patch.object(n, SUBMIT) as submit:
            self.error(INVALID, lambda: self.parent.exec_track(TASK))
            self.assertFalse(self.parent.is_open)
            submit.assert_not_called()

    def test_success_without_owner(self):
        with mock.patch.object(n, SUBMIT, side_effect=lambda *args: diagnostic(args)) as submit, \
                mock.patch.object(n, CLOSE) as close:
            self.error(PROTOCOL, lambda: self.parent.exec_track(TASK),
                       message="TrackTask submission succeeded without returning a request owner")
            submit.assert_called_once()
            close.assert_not_called()

    def test_unexpected_owner_cleanup_preserves_primary_error(self):
        for mode in ("native failure", "contradictory success", "exception"):
            with self.subTest(mode=mode):
                primary = KeyboardInterrupt("after publication")
                cleaned = []

                def publish(*args):
                    args[2].contents.value = 0xCAFE
                    if mode == "exception":
                        raise primary
                    status = n.AMS_MEL_OK if mode == "contradictory success" else n.AMS_MEL_PROVIDER_FAILED
                    return diagnostic(args, status, mode.encode())

                def cleanup(output, buffer, capacity, required):
                    cleaned.append((output.contents.value, buffer, capacity, required))
                    raise SystemExit("uncertain consumption")

                with mock.patch.object(n, SUBMIT, side_effect=publish) as submit, \
                        mock.patch.object(n, CLOSE, side_effect=cleanup) as close:
                    if mode == "exception":
                        with self.assertRaises(KeyboardInterrupt) as raised:
                            self.parent.exec_track(TASK)
                        self.assertIs(raised.exception, primary)
                        del raised, primary
                    elif mode == "contradictory success":
                        self.error(PROTOCOL, lambda: self.parent.exec_track(TASK))
                    else:
                        self.error(FAILED, lambda: self.parent.exec_track(TASK), n.AMS_MEL_PROVIDER_FAILED, mode)
                    gc.collect()
                    submit.assert_called_once()
                    close.assert_called_once()
                    self.assertEqual(cleaned, [(0xCAFE, None, 0, None)])
                    self.assertIsNone(close.call_args.args[0].contents.value)


class Scenario(foundation.MockScenario):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory(prefix="py-scheduling-track-"))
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

    def retired(self, expected):
        notify = foundation.bind(n._LIBRARY, "ams_mel_test_completion_owner_notify",
                                 c.c_uint, c.c_uint, c.c_uint64, c.POINTER(c.c_uint64))
        observed = c.c_uint64()
        self.assertEqual(notify(RETURN_FAMILY, 0, 0, c.byref(observed)), 1)
        self.assertEqual(observed.value, expected)

    def check_teardown(self, dispatches=1):
        self.check_unloaded()
        self.order("scheduling_disabled", *foundation.DESTROY)
        self.assertEqual(self.count(EVENT), dispatches)

    def result(self):
        case = self.scenario
        with self.open("sched-track-" + case) as session, session.open_scheduling_channel(foundation.config()) as parent:
            self.error(FAILED, lambda: parent.exec_track(TASK), n.AMS_MEL_PROVIDER_FAILED)
            self.assertEqual(self.count(EVENT), 0)
            self.retired(1)
            parent.enable()
            if case == "exec-throw":
                self.error(m.ErrorKind.PROVIDER_EXCEPTION, lambda: parent.exec_track(TASK), n.AMS_MEL_PROVIDER_EXCEPTION)
            elif case == "invalid-future":
                self.error(FAILED, lambda: parent.exec_track(TASK), n.AMS_MEL_PROVIDER_FAILED)
            else:
                with closing(parent.exec_track(TASK)) as request:
                    for timeout in (5000, 0):
                        if case == "future-throw":
                            self.error(m.ErrorKind.PROVIDER_EXCEPTION, lambda: request.wait(timeout),
                                       n.AMS_MEL_PROVIDER_EXCEPTION)
                        elif case in ("invalid-return", "null", "malformed"):
                            self.error(FAILED, lambda: request.wait(timeout), n.AMS_MEL_PROVIDER_FAILED)
                        else:
                            member = case.upper().replace("-", "_")
                            expected = (m.ReturnRejected(m.MelErrorCode[member], "TrackTask rejection: " + "x" * 1024)
                                        if case in ("unsupported", "invalid-state") else
                                        m.ReturnCompleted(m.CommandReturn[member]))
                            self.assertEqual(request.wait(timeout), expected)
            self.retired(2)
        self.check_teardown()

    def lifetime(self):
        fail = self.scenario == "detach-fail"
        with self.open("sched-track-detach-fail" if fail else "sched-track-delayed") as session, \
                session.open_scheduling_channel(foundation.config()) as parent:
            parent.enable()
            with closing(parent.exec_track(TASK)) as request:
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
                self.error(INVALID, lambda: parent.exec_track(TASK))
                self.assertEqual(self.count("scheduling_disabled"), 0)
                self.assertEqual(self.count("library_unloaded"), 0)
                self.release(TRACK_FAMILY)
                if fail:
                    for timeout in (5000, 0):
                        self.error(FAILED, lambda: request.wait(timeout), n.AMS_MEL_PROVIDER_FAILED,
                                   "deferred Scheduling cleanup failed")
                elif request.is_open:
                    self.assertEqual(request.wait(5000), SUCCESS)
                    self.assertEqual(request.wait(0), SUCCESS)
            self.retired(1)
            if fail:
                self.assertEqual(self.count("channel_detach_failed"), 1)
                self.assertEqual(self.count("scheduling_disabled"), 1)
                self.assertEqual(self.count("scheduling_channel_destroyed"), 0)
                with self.pin():
                    self.assertEqual(self.count("library_unloaded"), 0)
                self.assertEqual(self.count(EVENT), 1)
            else:
                self.check_teardown()

    def resource(self):
        with self.open("sched-track-delayed", limit=1) as session, \
                session.open_scheduling_channel(foundation.config()) as parent:
            parent.enable()
            with closing(parent.exec_track(TASK)) as request:
                self.wait_probe(RETURN_FAMILY, 4, 1)
                request.close()
                self.error(m.ErrorKind.RESOURCE_EXHAUSTED, lambda: parent.exec_track(TASK),
                           n.AMS_MEL_RESOURCE_EXHAUSTED)
                self.assertEqual(self.count(EVENT), 1)
                self.assertEqual(self.requests(parent), 1)
                self.release(TRACK_FAMILY)
            # Also counts the native owner prepared for the rejected admission.
            self.retired(2)
            self.assertEqual(self.requests(parent), 0)
            with closing(parent.exec_track(TASK)) as request:
                self.wait_probe(RETURN_FAMILY, 4, 2)
                self.release(TRACK_FAMILY)
                self.assertEqual(request.wait(5000), SUCCESS)
            self.retired(3)
        self.check_teardown(2)

    def metadata(self):
        with self.open("common-meta-scheduling-seven") as session, \
                session.open_scheduling_channel(foundation.config()) as parent, \
                parent.channel_view() as view, ExitStack() as owners:
            self.assertEqual([self.count(family[2]) for family in FAMILIES], [0] * 6)
            comms = owners.enter_context(view.open_comms_metadata())
            parent.enable()
            streams = [owners.enter_context(getattr(parent, family[0])()) for family in FAMILIES]
            counts = [stream.counters() for stream in streams]
            self.assertTrue(all(count.events_received > 0 for count in counts))
            request = owners.enter_context(closing(parent.exec_track(TASK)))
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
            self.release(TRACK_FAMILY)
            self.assertEqual(request.wait(5000), SUCCESS)
            request.close()
            self.retired(1)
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
        self.isolated("exec-throw", "invalid-future", "future-throw", "invalid-return", "null", "malformed")

    def test_close_orders_and_deferred_cleanup(self):
        self.isolated("parent-first", "observer-first", "detach-fail")

    def test_native_admission_exhaustion_and_retirement(self):
        self.isolated("resource")

    def test_metadata_and_observation_are_independent(self):
        self.isolated("metadata")

    def test_documented_example(self):
        root = Path(__file__).resolve().parents[2]
        doc = (root / "docs/py-mel-041-scheduling-track.md").read_text(encoding="utf-8")
        example = doc.split("```python\n", 1)[1].split("```", 1)[0]
        result = subprocess.run([sys.executable, "-W", "error", "-c", example], cwd=root,
                                env={**os.environ, "AMS_MEL_TEST_PROVIDER_DIR": str(foundation.provider().parent)},
                                text=True, capture_output=True, timeout=40)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.splitlines(), ["Mock TrackTask Return: SUCCESS"])


if __name__ == "__main__":
    case = Scenario()
    case.scenario = sys.argv[1]
    case.runTest = (case.metadata if case.scenario == "metadata" else
                    case.resource if case.scenario == "resource" else
                    case.lifetime if case.scenario in ("parent-first", "observer-first", "detach-fail") else case.result)
    result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([case]))
    sys.exit(not result.wasSuccessful())
