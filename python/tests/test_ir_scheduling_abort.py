"""PY-MEL-038: AbortTask marshaling, publication and compiled-mock ownership."""

from contextlib import ExitStack, closing
import ctypes as c
from dataclasses import FrozenInstanceError, fields, replace
import inspect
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
from ams_mel import _errors, _native as n, _scheduling, _scheduling_task_info
import test_ir_scheduling_foundation as foundation
from test_ir_navigation import diagnostic
from test_ir_scheduling_scan_performance import FAMILIES


SUBMIT = "ams_mel_ir_scheduling_exec_abort"
CLOSE = "ams_mel_ir_return_request_close"
ABORT_EVENT = "scheduling_abort_task_exec"
RETURN_PROBE_FAMILY = 1
MOCK_ABORT_FAMILY = 15
INVALID = m.ErrorKind.INVALID_ARGUMENT
PROTOCOL = m.ErrorKind.PROTOCOL_INCONSISTENCY
FAILED = m.ErrorKind.PROVIDER_FAILED
TIMEOUT = m.ErrorKind.TIMEOUT
SUCCESS = m.ReturnCompleted(m.CommandReturn.SUCCESS)
I64_MIN, I64_MAX, U32_MAX = -(1 << 63), (1 << 63) - 1, (1 << 32) - 1
INFO = m.SchedulingTaskInfo(I64_MIN, 0xF1234567, m.TaskListAction.NORMAL, U32_MAX, 0x80000001)
FIELDS = ("system_time_ns", "request_id", "action", "precedence_within_priority", "priority")


def invalid_inputs():
    yield "system_time_ns", (I64_MIN - 1, I64_MAX + 1, True, 1.0, m.TaskListAction.NEXT)
    for field in ("request_id", "precedence_within_priority", "priority"):
        yield field, (-1, U32_MAX + 1, False, 0.0, m.CommandReturn.SUCCESS)
    yield "action", (-1, 0, 3, 4, True, m.CommandReturn.SUCCESS, "NORMAL", None)


class ValueTests(foundation.SchedulingCase):
    def test_canonical_frozen_value_and_pickle(self):
        for value in (m.SchedulingTaskInfo, m.TaskListAction):
            self.assertIs(getattr(ir, value.__name__), value)
            self.assertIn(value.__name__, m.__all__)
            self.assertIn(value.__name__, ir.__all__)
            self.assertEqual(value.__module__, "ams_mel")
        self.assertEqual(str(inspect.signature(m.SchedulingChannel.exec_abort)),
                         "(self, info: 'SchedulingTaskInfo') -> 'ReturnRequest'")
        self.assertEqual(tuple(field.name for field in fields(INFO)), FIELDS)
        self.assertEqual([(action.name, action.value) for action in m.TaskListAction],
                         [("NORMAL", 0), ("NEXT", 1), ("IMMEDIATE", 2), ("ABORT", 3)])
        with self.assertRaises(FrozenInstanceError):
            INFO.priority = 0
        self.assertEqual(pickle.loads(pickle.dumps(INFO)), INFO)
        for action in m.TaskListAction:
            self.assertIs(pickle.loads(pickle.dumps(action)), action)

    def test_invalid_construction(self):
        for field, values in invalid_inputs():
            for value in values:
                with self.subTest(field=field, value=value):
                    self.error(INVALID, lambda: replace(INFO, **{field: value}))


class BoundaryTests(foundation.SchedulingCase):
    def setUp(self):
        session = self.enterContext(m.Session.open(foundation.provider(), "sched-abort-success", ""))
        self.parent = self.enterContext(session.open_scheduling_channel(foundation.config()))
        self.parent.enable()

    def test_exact_ctypes_fields(self):
        real = getattr(n, SUBMIT)
        seen = []

        def forward(parent, record, output, *args):
            raw = c.cast(record, c.POINTER(n.IrTaskInfoV1)).contents
            seen.append(tuple(getattr(raw, field) for field in FIELDS))
            self.assertIsNone(output.contents.value)
            return real(parent, record, output, *args)

        with mock.patch.object(n, SUBMIT, side_effect=forward) as submit:
            cases = [(I64_MIN, 0xF1234567, 0, U32_MAX, 0x80000001),
                     (I64_MAX, 0, 1, 0x80000001, U32_MAX),
                     (-17, U32_MAX, 2, 0, 0xF0000003), (0, 3, 3, 2, 0)]
            for time, request, action, precedence, priority in cases:
                info = m.SchedulingTaskInfo(time, request, m.TaskListAction(action), precedence, priority)
                with closing(self.parent.exec_abort(info)) as observer:
                    self.assertIs(type(observer), m.ReturnRequest)
                    self.assertEqual(observer.wait(5000), SUCCESS)
            self.assertEqual(seen, cases)
            self.assertEqual(submit.call_count, len(cases))

    def test_bad_pointer_is_a_completed_return_at_the_abi_boundary(self):
        # The AbortTask mock has no BadPointer scenario. Use an actual admitted
        # owner, then vary only the cached Return payload presented to Python.
        real = n.ams_mel_ir_return_request_wait

        def bad_pointer(owner, timeout, result, *args):
            status = real(owner, timeout, result, *args)
            self.assertEqual(status, n.AMS_MEL_OK)
            c.cast(result, c.POINTER(n.IrReturnResultV1)).contents.value = n.AMS_MEL_IR_RETURN_BAD_POINTER
            return status

        with closing(self.parent.exec_abort(INFO)) as observer, \
                mock.patch.object(n, "ams_mel_ir_return_request_wait", side_effect=bad_pointer):
            expected = m.ReturnCompleted(m.CommandReturn.BAD_POINTER)
            self.assertEqual(observer.wait(5000), expected)
            self.assertEqual(observer.wait(0), expected)

    def test_revalidates_mutated_and_incomplete_values_before_native_entry(self):
        with mock.patch.object(n, SUBMIT) as submit:
            for field, values in invalid_inputs():
                for value in values:
                    with self.subTest(field=field, value=value):
                        corrupted = replace(INFO)
                        object.__setattr__(corrupted, field, value)
                        self.error(INVALID, lambda: self.parent.exec_abort(corrupted))
            for value in (None, vars(INFO), object.__new__(m.SchedulingTaskInfo)):
                self.error(INVALID, lambda: self.parent.exec_abort(value))
            submit.assert_not_called()

    def test_rejects_mutated_integer_that_ctypes_would_truncate(self):
        corrupted = replace(INFO)
        object.__setattr__(corrupted, "request_id", U32_MAX + 1)
        with mock.patch.object(n, SUBMIT) as submit:
            self.error(INVALID, lambda: self.parent.exec_abort(corrupted))
            submit.assert_not_called()

    def test_preparation_failure_does_not_dispatch(self):
        for module, name in ((_scheduling_task_info._native, "IrTaskInfoV1"),
                             (m.ReturnRequest, "_from_owner"),
                             (_errors._ctypes, "create_string_buffer"),
                             (_scheduling._ctypes, "byref")):
            with self.subTest(name=name), mock.patch.object(module, name, side_effect=MemoryError), \
                    mock.patch.object(n, SUBMIT) as submit, mock.patch.object(n, CLOSE) as close:
                with self.assertRaises(MemoryError):
                    self.parent.exec_abort(INFO)
                submit.assert_not_called()
                close.assert_not_called()
        with closing(self.parent.exec_abort(INFO)) as observer:
            self.assertEqual(observer.wait(5000), SUCCESS)

    def test_parent_checked_after_final_argument_preparation(self):
        real_byref = c.byref
        owner = self.parent._owner

        def close_during_arguments(value):
            if isinstance(value, n.IrTaskInfoV1):
                self.parent.close()
            return real_byref(value)

        with mock.patch.object(c, "byref", side_effect=close_during_arguments), \
                mock.patch.object(n, SUBMIT) as submit:
            self.error(INVALID, lambda: self.parent.exec_abort(INFO))
            self.assertFalse(self.parent.is_open)
            self.assertIsNone(owner.value)
            self.error(INVALID, lambda: self.parent.exec_abort(INFO))
            submit.assert_not_called()

    def test_success_without_owner_and_failure_without_publication(self):
        for status, kind, text in ((n.AMS_MEL_OK, PROTOCOL, b""),
                                   (n.AMS_MEL_PROVIDER_FAILED, FAILED, b"native failure")):
            with self.subTest(status=status), mock.patch.object(n, CLOSE) as close, \
                    mock.patch.object(n, SUBMIT, side_effect=lambda *args: diagnostic(args, status, text)) as submit:
                self.error(kind, lambda: self.parent.exec_abort(INFO), None if not status else status)
                submit.assert_called_once()
                close.assert_not_called()

    def test_unexpected_publication_gets_one_cleanup_and_preserves_original_error(self):
        for mode in ("failure", "malformed-success", "exception"):
            for cleanup_raises in (False, True):
                with self.subTest(mode=mode, cleanup_raises=cleanup_raises):
                    failure = KeyboardInterrupt("after publication")
                    value = 0xCAFE
                    cleanup_args = []

                    def publish(*args):
                        args[2].contents.value = value
                        if mode == "exception":
                            raise failure
                        if mode == "malformed-success":
                            return diagnostic(args, n.AMS_MEL_OK, b"contradictory success")
                        return diagnostic(args, n.AMS_MEL_PROVIDER_FAILED, b"original diagnostic")

                    def cleanup(output, buffer, capacity, required):
                        cleanup_args.append((output.contents.value, buffer, capacity, required))
                        if cleanup_raises:
                            raise SystemExit("cleanup failed")
                        # Also exercise native failure that leaves the pointer assigned.
                        return n.AMS_MEL_PROVIDER_FAILED

                    with mock.patch.object(n, SUBMIT, side_effect=publish) as submit, \
                            mock.patch.object(n, CLOSE, side_effect=cleanup) as close:
                        if mode == "exception":
                            with self.assertRaises(KeyboardInterrupt) as raised:
                                self.parent.exec_abort(INFO)
                            self.assertIs(raised.exception, failure)
                            del failure, raised
                        elif mode == "malformed-success":
                            self.error(PROTOCOL, lambda: self.parent.exec_abort(INFO))
                        else:
                            self.error(FAILED, lambda: self.parent.exec_abort(INFO), n.AMS_MEL_PROVIDER_FAILED,
                                       "original diagnostic")
                        submit.assert_called_once()
                        close.assert_called_once()
                        self.assertEqual(cleanup_args, [(value, None, 0, None)])
                        self.assertIsNone(close.call_args.args[0].contents.value)


class Scenario(foundation.MockScenario):
    """Use fresh processes for per-family retirement counters and DSO checks."""

    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory(prefix="py-scheduling-abort-"))
        self.log = Path(directory) / "events"
        self.enterContext(mock.patch.dict(os.environ, AMS_MEL_TEST_LIFETIME_LOG=str(self.log)))
        families = FAMILIES if self.scenario == "metadata" else ()
        permitted = {SUBMIT, *("ams_mel_ir_scheduling_" + family[1] for family in families)}
        self.forbidden_events = foundation.FORBIDDEN_EVENTS - {ABORT_EVENT, *(f[2] for f in families)}
        self.spies = [self.enterContext(mock.patch.object(n, name, side_effect=AssertionError(name)))
                      for name in foundation.FORBIDDEN_FFI if name not in permitted]
        if self.scenario != "metadata":
            name = "ams_mel_ir_channel_comms_metadata_open"
            self.spies.append(self.enterContext(mock.patch.object(n, name, side_effect=AssertionError(name))))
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
        self.assertEqual(wait(RETURN_PROBE_FAMILY, 0, 0, c.byref(observed)), 1)
        self.assertEqual(observed.value, expected)

    def check_teardown(self):
        self.check_unloaded()
        self.order("scheduling_disabled", *foundation.DESTROY)

    def result(self):
        case = self.scenario
        with self.open("sched-abort-" + case) as session, \
                session.open_scheduling_channel(foundation.config()) as parent:
            self.error(FAILED, lambda: parent.exec_abort(INFO), n.AMS_MEL_PROVIDER_FAILED)
            self.assertEqual(self.count(ABORT_EVENT), 0)
            self.retired()  # ABI allocates then retires the refused request state.
            parent.enable()
            if case == "exec-throw":
                self.error(m.ErrorKind.PROVIDER_EXCEPTION, lambda: parent.exec_abort(INFO),
                           n.AMS_MEL_PROVIDER_EXCEPTION)
            else:
                with closing(parent.exec_abort(INFO)) as request:
                    self.assertTrue(request.is_open)
                    if case == "future-throw":
                        self.error(m.ErrorKind.PROVIDER_EXCEPTION, lambda: request.wait(5000),
                                   n.AMS_MEL_PROVIDER_EXCEPTION)
                    elif case in ("invalid-return", "null"):
                        self.error(FAILED, lambda: request.wait(5000), n.AMS_MEL_PROVIDER_FAILED)
                    else:
                        if case in ("unsupported", "invalid-state"):
                            code = (m.MelErrorCode.UNSUPPORTED if case == "unsupported"
                                    else m.MelErrorCode.INVALID_STATE)
                            expected = m.ReturnRejected(code, "AbortTask rejection: " + "x" * 1024)
                        else:
                            expected = m.ReturnCompleted(m.CommandReturn[case.upper().replace("-", "_")])
                        self.assertEqual(request.wait(5000), expected)
                        self.assertEqual(request.wait(0), expected)
            self.retired(2)
            self.assertEqual(self.count(ABORT_EVENT), 1)
        self.check_teardown()

    def lifetime(self):
        with self.open("sched-abort-delayed") as session, \
                session.open_scheduling_channel(foundation.config()) as parent, parent.channel_view() as view:
            parent.enable()
            with closing(parent.exec_abort(INFO)) as request:
                self.wait_probe(RETURN_PROBE_FAMILY, 4, 1)
                self.error(TIMEOUT, lambda: request.wait(0), n.AMS_MEL_TIMEOUT)
                self.error(TIMEOUT, lambda: request.wait(1), n.AMS_MEL_TIMEOUT)
                self.assertTrue(request.is_open)
                if self.scenario == "observer-first":
                    request.close()
                    self.error(INVALID, lambda: request.wait(0))
                view.close()
                session.close()
                parent.close()
                self.error(INVALID, lambda: parent.exec_abort(INFO))
                self.assertEqual(self.count("scheduling_disabled"), 0)
                self.assertEqual(self.count("library_unloaded"), 0)
                self.release(MOCK_ABORT_FAMILY)
                if request.is_open:
                    cached = request.wait(5000)
                    self.assertEqual(cached, SUCCESS)
                    self.assertEqual(request.wait(0), cached)
            self.retired()
            self.check_teardown()
            if self.scenario == "parent-first":
                self.assertEqual(cached, SUCCESS)
                self.assertEqual(pickle.loads(pickle.dumps(cached)), cached)
        self.assertEqual(self.count(ABORT_EVENT), 1)

    def metadata(self):
        with self.open("common-meta-scheduling-seven") as session, \
                session.open_scheduling_channel(foundation.config()) as parent, \
                parent.channel_view() as view, ExitStack() as owners:
            # This fixture publishes the synthetic common report during Enable.
            comms = owners.enter_context(view.open_comms_metadata())
            parent.enable()
            request = owners.enter_context(closing(parent.exec_abort(INFO)))
            self.wait_probe(RETURN_PROBE_FAMILY, 4, 1)
            self.assertEqual([self.count(f[2]) for f in FAMILIES], [0] * 6)
            self.assertEqual(self.count("common_comms_registration"), 1)
            streams = [owners.enter_context(getattr(parent, family[0])()) for family in FAMILIES]
            counts = [stream.counters() for stream in streams]
            self.assertTrue(all(count.events_received > 0 for count in counts))
            self.error(TIMEOUT, lambda: request.wait(0), n.AMS_MEL_TIMEOUT)
            self.assertEqual([stream.counters() for stream in streams], counts)
            self.assertNotEqual(streams[0].receive().command_id, INFO.request_id)
            streams[0].close()
            self.error(TIMEOUT, lambda: request.wait(0), n.AMS_MEL_TIMEOUT)
            self.release(MOCK_ABORT_FAMILY)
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
            self.assertEqual([self.count(f[2]) for f in FAMILIES], [1] * 6)
            self.assertEqual(self.count(ABORT_EVENT), 1)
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
        self.isolated("exec-throw", "future-throw", "null", "invalid-return")

    def test_close_orders_and_cached_completion(self):
        self.isolated("parent-first", "observer-first")

    def test_metadata_and_observation_are_independent(self):
        self.isolated("metadata")

    def test_documented_example(self):
        root = Path(__file__).resolve().parents[2]
        doc = (root / "docs/py-mel-038-scheduling-abort.md").read_text(encoding="utf-8")
        example = doc.split("```python\n", 1)[1].split("```", 1)[0]
        result = subprocess.run([sys.executable, "-W", "error", "-c", example], cwd=root,
                                env={**os.environ, "AMS_MEL_TEST_PROVIDER_DIR": str(foundation.provider().parent)},
                                text=True, capture_output=True, timeout=40)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.splitlines(), ["Mock AbortTask Return: SUCCESS"])


if __name__ == "__main__":
    case = Scenario()
    case.scenario = sys.argv[1]
    case.runTest = (case.metadata if case.scenario == "metadata" else
                    case.lifetime if case.scenario in ("parent-first", "observer-first") else case.result)
    result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([case]))
    sys.exit(not result.wasSuccessful())
