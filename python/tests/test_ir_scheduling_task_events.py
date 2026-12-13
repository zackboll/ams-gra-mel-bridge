"""PY-MEL-036: owned TaskEvents, compiled-mock queues and hostile ABI outputs."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing
import copy
import ctypes as c
from dataclasses import FrozenInstanceError, astuple, fields, replace
import inspect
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
from ams_mel import _native as n, _scheduling_task_events as impl
from ams_mel._errors import _call_with_diagnostic
import test_ir_scheduling_foundation as foundation
from test_ir_scheduling_update_track_list import FAMILIES as PREVIOUS_FAMILIES
from test_ir_scheduling_update_track_list import HostileInt, SIZE_MAX, U32, U64, diagnostic
from test_ir_scheduling_update_track_list import Scenario as PreviousMockScenario


PREFIX = "ams_mel_ir_scheduling_task_events_"
OWNER, EVENT = n.IrSchedulingTaskEventsMetadataHandle, n.IrSchedulingTaskEventsEventHandle
VIEW = c.POINTER(n.IrTaskEventsV1)
K, Report, Counts = m.TaskEventType, m.TaskEvents, m.TaskEventsCounters
INVALID, FAILED, PROTOCOL = foundation.INVALID, foundation.FAILED, foundation.PROTOCOL
TIMEOUT, STOPPED = m.ErrorKind.TIMEOUT, m.ErrorKind.STREAM_STOPPED
I64_MIN, I64_MAX = -(1 << 63), (1 << 63) - 1
UNKNOWN = (8, 11, 12, 0x80000000, U32)
SYNC = tuple(Report(kind, U32 if i == 1 else 19 * i, U32 if i == 2 else 7 * i,
                    I64_MIN if i == 0 else I64_MAX if i == 1 else -3 * i,
                    U32 if i % 2 else 0) for i, kind in enumerate((
                        K.NOT_SET, K.SLEW_START, K.SCAN_START, K.BREAK_SCAN, K.RESERVED_11,
                        K.RESERVED_12, K.ACCEL_START, K.ACCEL_COMPLETE)))
HIGH = Report(K.ACCEL_COMPLETE, 0x80000003, 0xFFFFFFFD, -0x100000002, 0x80000001)
FAMILIES = (*PREVIOUS_FAMILIES, ("open_task_events", "task_events_open", "scheduling_task_events_registered", Counts))


class ValueTests(foundation.SchedulingCase):
    def test_public_enum_and_signatures(self):
        self.assertEqual([(item.name, item.value) for item in K], [
            ("NOT_SET", 0), ("SLEW_START", 1), ("SCAN_START", 2), ("BREAK_SCAN", 3),
            ("RESERVED_11", 4), ("RESERVED_12", 5), ("ACCEL_START", 6), ("ACCEL_COMPLETE", 7)])
        self.assertEqual({name for name in dir(m.TaskEventsStream) if not name.startswith("_")},
                         {"is_open", "receive", "counters", "close"})
        for method, signature in (
            (m.SchedulingChannel.open_task_events, "(self, queue_capacity: 'int' = 16) -> 'TaskEventsStream'"),
            (m.TaskEventsStream.receive, "(self, timeout_ms: 'int' = 0) -> 'TaskEvents'"),
            (m.TaskEventsStream.counters, "(self) -> 'TaskEventsCounters'"),
            (m.TaskEventsStream.close, "(self) -> 'None'"),
        ):
            self.assertEqual(str(inspect.signature(method)), signature)
        self.assertEqual([f.name for f in fields(Report)],
                         ["event_type", "scan_bar", "stop_number", "system_time_ns", "track_id"])
        with self.assertRaises(TypeError):
            m.TaskEventsStream()

    def test_owned_value_and_open_error_pickle(self):
        for value in (*SYNC, HIGH, *K, Counts(U64, 0, 1)):
            restored = pickle.loads(pickle.dumps(value))
            self.assertIs(type(restored), type(value))
            self.assertEqual(restored, value)
        for registration in (None, m.CommandReturn.NOT_SUPPORTED):
            error = m.TaskEventsOpenError(FAILED, "diagnostic µ", 99, n.AMS_MEL_PROVIDER_FAILED, registration)
            restored = pickle.loads(pickle.dumps(error))
            self.assertIs(type(restored), type(error))
            self.assertEqual(vars(restored), vars(error))
        with self.assertRaises(FrozenInstanceError):
            HIGH.track_id = 0
        self.assertIs(SYNC[0].event_type, K.NOT_SET)

    def test_strict_constructor_validation(self):
        bad_type = (False, True, HostileInt(1), 1.0, None, K.NOT_SET)
        for name in ("scan_bar", "stop_number", "track_id", "system_time_ns"):
            bounds = (I64_MIN - 1, I64_MAX + 1) if name == "system_time_ns" else (-1, U32 + 1)
            for value in (*bad_type, *bounds):
                with self.subTest(field=name, type=type(value)):
                    self.error(INVALID, lambda: replace(HIGH, **{name: value}))
        for value in (0, True, HostileInt(0), m.TaskKind.NO_TASK, m.TaskCompletionStatus.ABORT, None):
            self.error(INVALID, lambda: replace(HIGH, event_type=value))
        for field in fields(Counts):
            for value in (*bad_type, -1, U64 + 1):
                self.error(INVALID, lambda: replace(Counts(1, 2, 3), **{field.name: value}))


class OwnerTests(foundation.SchedulingCase):
    def setUp(self):
        self.session = self.enterContext(m.Session.open(foundation.provider(), "sched-events-sync", ""))
        self.parent = self.enterContext(self.session.open_scheduling_channel(foundation.config()))

    def test_bad_capacity_and_preparation_do_not_consume_one_shot(self):
        with mock.patch.object(n, PREFIX + "open", wraps=getattr(n, PREFIX + "open")) as called:
            for capacity in (True, K.NOT_SET, HostileInt(-1), HostileInt(1), -1, 0, SIZE_MAX + 1, 1.0, None):
                self.error(INVALID, lambda: self.parent.open_task_events(capacity))
            for attribute in ("create_string_buffer", "pointer", "byref"):
                original = MemoryError(attribute)
                with mock.patch.object(c, attribute, side_effect=original), self.assertRaises(MemoryError) as raised:
                    self.parent.open_task_events()
                self.assertIs(raised.exception, original)
            called.assert_not_called()
            with self.parent.open_task_events(SIZE_MAX) as stream:
                self.assertEqual(stream.receive(), SYNC[0])
            self.assertEqual(called.call_args.args[1], SIZE_MAX)
            self.error(INVALID, self.parent.open_task_events)
            called.assert_called_once()

    def test_parent_rechecked_after_final_argument_preparation(self):
        byref = c.byref

        def close_during_preparation(value):
            if type(value) is c.c_size_t:
                with mock.patch.object(c, "byref", byref):
                    self.parent.close()
            return byref(value)

        with mock.patch.object(c, "byref", side_effect=close_during_preparation), \
                mock.patch.object(n, PREFIX + "open") as called:
            self.error(INVALID, self.parent.open_task_events)
            called.assert_not_called()
        self.assertFalse(getattr(self.parent, "_task_events_attempted", False))

    def test_one_shot_rechecked_after_final_argument_preparation(self):
        byref = c.byref
        nested = []

        def register_during_preparation(value):
            if type(value) is c.c_size_t:
                with mock.patch.object(c, "byref", byref):
                    nested.append(self.enterContext(self.parent.open_task_events()))
            return byref(value)

        with mock.patch.object(c, "byref", side_effect=register_during_preparation), \
                mock.patch.object(n, PREFIX + "open", wraps=getattr(n, PREFIX + "open")) as called:
            # A second native dispatch would have INVALID's native status, not None.
            self.error(INVALID, self.parent.open_task_events, message="TaskEvents registration is one-shot")
            called.assert_called_once()
        self.assertEqual(nested[0].receive(), SYNC[0])

    def test_unexpected_stream_outputs_and_non_mel_exceptions(self):
        real_open, real_close = getattr(n, PREFIX + "open"), getattr(n, PREFIX + "close")
        original = KeyboardInterrupt("native dispatch interrupted")
        for mode in ("raise", "refuse", "unknown", "missing-owner", "missing-return"):
            with self.subTest(mode=mode), self.session.open_scheduling_channel(foundation.config()) as parent:
                def opening(owner, capacity, output, registration, *args):
                    if mode == "missing-owner":
                        c.cast(registration, c.POINTER(c.c_uint32))[0] = int(m.CommandReturn.SUCCESS)
                        return diagnostic(args)
                    self.assertEqual(real_open(owner, capacity, output, registration, *args), n.AMS_MEL_OK)
                    if mode == "raise":
                        raise original
                    c.cast(registration, c.POINTER(c.c_uint32))[0] = {
                        "refuse": int(m.CommandReturn.BAD_POINTER), "unknown": 77, "missing-return": U32,
                    }[mode]
                    if mode == "missing-return":
                        return diagnostic(args)
                    return diagnostic(args, n.AMS_MEL_PROVIDER_FAILED, b"text claims NotSupported")

                def cleanup(*args):
                    real_close(*args)
                    raise RuntimeError("secondary cleanup exception")

                with mock.patch.object(n, PREFIX + "open", side_effect=opening) as called, \
                        mock.patch.object(m.TaskEventsStream, "_close_function", side_effect=cleanup) as closed:
                    if mode == "raise":
                        with self.assertRaises(KeyboardInterrupt) as raised:
                            parent.open_task_events()
                        self.assertIs(raised.exception, original)
                    else:
                        with self.assertRaises(m.TaskEventsOpenError) as raised:
                            parent.open_task_events()
                        error = raised.exception
                        self.assertIs(error.registration, {"missing-owner": m.CommandReturn.SUCCESS,
                                                           "refuse": m.CommandReturn.BAD_POINTER}.get(mode))
                        if mode in ("unknown", "refuse"):
                            self.assertEqual((error.kind, error.native_status, error.diagnostic,
                                              error.diagnostic_required),
                                             (FAILED, n.AMS_MEL_PROVIDER_FAILED, "text claims NotSupported", 25))
                        else:
                            self.assertIs(error.kind, PROTOCOL)
                    self.assertTrue(parent.is_open)
                    self.error(INVALID, parent.open_task_events)
                    called.assert_called_once()
                    self.assertEqual(closed.call_count, int(mode != "missing-owner"))


class ViewTests(foundation.SchedulingCase):
    def setUp(self):
        session = self.enterContext(m.Session.open(foundation.provider(), "sched-events-sync", ""))
        parent = self.enterContext(session.open_scheduling_channel(foundation.config()))
        self.stream = self.enterContext(parent.open_task_events())

    def replace_view(self, address):
        def set_view(event, output, *args):
            c.cast(output, c.POINTER(VIEW))[0] = c.cast(address, VIEW)
            return diagnostic(args)
        return mock.patch.object(n, PREFIX + "event_view", side_effect=set_view)

    def test_timeout_bounds_and_unique_owner(self):
        for operation in (copy.copy, copy.deepcopy, pickle.dumps):
            with self.assertRaises(TypeError):
                operation(self.stream)
        with mock.patch.object(n, PREFIX + "receive", wraps=getattr(n, PREFIX + "receive")) as called:
            for timeout in (True, K.NOT_SET, HostileInt(1), HostileInt(-1), -1, U32 + 1, 1.0, None):
                self.error(INVALID, lambda: self.stream.receive(timeout))
            called.assert_not_called()
            self.assertEqual(self.stream.receive(U32), SYNC[0])
            self.assertEqual(called.call_args.args[1], U32)

    def test_unknown_native_event_type_rejects_whole_report(self):
        real_close = getattr(n, PREFIX + "event_close")
        for value in UNKNOWN:
            raw = n.IrTaskEventsV1(value, 1, 2, -3, U32)
            with self.subTest(discriminator=value), self.replace_view(c.addressof(raw)), \
                    mock.patch.object(n, PREFIX + "event_close", wraps=real_close) as closed:
                self.error(PROTOCOL, self.stream.receive, message=f"TaskEvents view has unknown event type {value}")
                closed.assert_called_once()
        self.assertEqual(self.stream.receive(), SYNC[len(UNKNOWN)])

    def test_fixed_view_checked_before_read(self):
        # Misaligned but backed by live bytes: the mutation must fail an assertion,
        # not dereference the unmapped overflow address.
        backing = (n.IrTaskEventsV1 * 2)()
        for address, reason in ((c.addressof(backing) + 1, "misaligned"), (0, "NULL"),
                                (SIZE_MAX - 7, "overflows")):
            with self.replace_view(address), \
                    mock.patch.object(n, PREFIX + "event_close", wraps=getattr(n, PREFIX + "event_close")) as closed, \
                    self.assertRaises(m.MelError) as raised:
                self.stream.receive()
            self.assertIs(raised.exception.kind, PROTOCOL)
            self.assertIn(reason, raised.exception.diagnostic)
            closed.assert_called_once()

    def test_success_releases_event_before_returning_report(self):
        real_close = getattr(n, PREFIX + "event_close")
        remaining = EVENT()

        def view(event, *args):
            remaining.value = event.value
            return real_view(event, *args)

        def release(*args):
            result = real_close(*args)
            remaining.value = None
            return result

        real_view = getattr(n, PREFIX + "event_view")
        try:
            with mock.patch.object(n, PREFIX + "event_view", side_effect=view), \
                    mock.patch.object(n, PREFIX + "event_close", side_effect=release) as closed:
                self.assertEqual(self.stream.receive(), SYNC[0])
                closed.assert_called_once()
        finally:
            if remaining.value:
                real_close(c.byref(remaining), None, 0, None)

    def test_conversion_failure_preserves_primary_and_releases_event(self):
        real_close = getattr(n, PREFIX + "event_close")
        original = KeyboardInterrupt("conversion interrupted")

        def release(*args):
            real_close(*args)
            raise RuntimeError("cleanup interrupted")

        with mock.patch.object(impl, "_report_from_raw", side_effect=original), \
                mock.patch.object(n, PREFIX + "event_close", side_effect=release) as closed, \
                self.assertRaises(KeyboardInterrupt) as raised:
            self.stream.receive()
        self.assertIs(raised.exception, original)
        closed.assert_called_once()
        with mock.patch.object(impl, "_report_from_raw", side_effect=MemoryError), \
                mock.patch.object(n, PREFIX + "event_close", wraps=real_close) as closed:
            self.error(m.ErrorKind.INTERNAL_ERROR, self.stream.receive)
            closed.assert_called_once()
        self.assertEqual(self.stream.receive(), SYNC[2])

    def test_receive_failure_with_unexpected_event_releases_it(self):
        real_receive = getattr(n, PREFIX + "receive")

        def fail_after_publication(owner, timeout, output, *args):
            self.assertEqual(real_receive(owner, timeout, output, *args), n.AMS_MEL_OK)
            return diagnostic(args, n.AMS_MEL_PROVIDER_FAILED, b"unexpected event output")

        with mock.patch.object(n, PREFIX + "receive", side_effect=fail_after_publication), \
                mock.patch.object(n, PREFIX + "event_close", wraps=getattr(n, PREFIX + "event_close")) as released:
            self.error(FAILED, self.stream.receive, n.AMS_MEL_PROVIDER_FAILED, "unexpected event output")
            released.assert_called_once()
        self.assertEqual(self.stream.receive(), SYNC[1])

    def test_uncertain_event_release_is_not_retried(self):
        real_close = getattr(n, PREFIX + "event_close")
        for mode in ("failed", "raised", "unconsumed", "consumed-then-failed"):
            remaining = EVENT()

            def release(output, *args):
                if mode == "consumed-then-failed":
                    real_close(output, *args)
                else:
                    remaining.value = c.cast(output, c.POINTER(EVENT))[0]
                if mode == "raised":
                    raise KeyboardInterrupt("release interrupted")
                return diagnostic(args, n.AMS_MEL_OK if mode == "unconsumed" else n.AMS_MEL_PROVIDER_FAILED)

            with self.subTest(mode=mode), mock.patch.object(n, PREFIX + "event_close", side_effect=release) as closed:
                try:
                    if mode == "raised":
                        with self.assertRaisesRegex(KeyboardInterrupt, "release interrupted"):
                            self.stream.receive()
                    elif mode == "unconsumed":
                        self.error(PROTOCOL, self.stream.receive)
                    else:
                        self.error(FAILED, self.stream.receive, n.AMS_MEL_PROVIDER_FAILED)
                    closed.assert_called_once()
                finally:
                    if remaining.value:  # The test shim provably did not call C.
                        real_close(c.byref(remaining), None, 0, None)

    def test_sticky_stream_close_and_nonraising_finalization(self):
        stream = self.stream
        original = KeyboardInterrupt("stream close interrupted")
        real_close = stream._close_function
        with mock.patch.object(c, "create_string_buffer", side_effect=MemoryError):
            with self.assertRaises(MemoryError):
                stream.close()
        self.assertEqual(stream.receive(), SYNC[0])
        try:
            with mock.patch.object(stream, "_close_function", side_effect=original) as closed:
                for action in (stream.close, stream.close, stream.receive, stream.counters, stream.__enter__):
                    with self.assertRaises(KeyboardInterrupt) as raised:
                        action()
                    self.assertIs(raised.exception, original)
                self.assertTrue(stream.is_open)
                stream.__del__()
                closed.assert_called_once()
        finally:
            real_close(stream._owner_pointer, None, 0, None)
            # The normal context teardown would correctly repeat the sticky error.
            stream._close_error = None

    def test_context_close_does_not_replace_body_error(self):
        real_close = self.stream._close_function

        def release(*args):
            real_close(*args)
            raise RuntimeError("cleanup failure")

        with mock.patch.object(self.stream, "_close_function", side_effect=release) as closed:
            with self.assertRaisesRegex(ValueError, "body failure"), self.stream:
                raise ValueError("body failure")
            self.stream.__del__()
            closed.assert_called_once()
        self.assertFalse(self.stream.is_open)
        self.stream._close_error = None  # Allow the fixture's outer context to exit.


class Scenario(foundation.MockScenario):
    """One fresh process per scenario for mock registers, probes and DSO lifetime."""

    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory(prefix="py-task-events-"))
        self.log = Path(directory) / "events"
        self.enterContext(mock.patch.dict(os.environ, AMS_MEL_TEST_LIFETIME_LOG=str(self.log)))
        allowed = FAMILIES if self.scenario.startswith("five-") else FAMILIES[-1:]
        allowed_calls = {"ams_mel_ir_scheduling_" + suffix for _, suffix, _, _ in allowed}
        self.allowed_events = {marker for _, _, marker, _ in allowed}
        if self.scenario == "typed-future":
            allowed_calls.add("ams_mel_ir_scheduling_send_prioritized_tracks")
            self.allowed_events.add("scheduling_prioritized_track_list_sent")
        self.spies = [self.enterContext(mock.patch.object(n, name, side_effect=AssertionError(name)))
                      for name in foundation.FORBIDDEN_FFI if name not in allowed_calls]
        self.addCleanup(self.check_scope)

    def check_scope(self):
        self.assertTrue((foundation.FORBIDDEN_EVENTS - self.allowed_events).isdisjoint(self.events()), self.events())
        self.assertEqual(self.count("common_comms_registration"), int(self.scenario == "common-comms"))
        for spy in self.spies:
            spy.assert_not_called()

    def registrations(self, opened):
        self.assertEqual(tuple(self.count(marker) for _, _, marker, _ in FAMILIES),
                         tuple(int(i in opened) for i in range(len(FAMILIES))))

    def deliver(self, report=HIGH, *, discriminator=None, null=False):
        kind, bar, stop, time_ns, track = astuple(report)
        with self.pin() as library:
            send = foundation.bind(library, "mock_scheduling_events_deliver", c.c_uint32, c.c_uint32,
                                   c.c_uint32, c.c_int64, c.c_uint32, c.c_int)
            self.assertEqual(send(kind if discriminator is None else discriminator, bar, stop, time_ns, track, null), 1)

    def probe(self, stream, operation):
        probe = foundation.bind(n._LIBRARY, "ams_mel_test_task_events_probe", OWNER, c.c_uint)
        self.assertEqual(probe(None if stream is None else stream._owner, operation), 1)

    def fidelity(self):
        with self.open("sched-events-sync") as session, \
                session.open_scheduling_channel(foundation.config()) as parent:
            self.registrations(())
            calls = []
            callback_type = c.CFUNCTYPE(None)

            @callback_type
            def reenter():
                try:
                    calls.append(parent.capabilities())
                except BaseException as error:
                    calls.append(error)

            with self.pin() as library:
                install = foundation.bind(library, "mock_scheduling_events_reentry", callback_type, result=None)
                install(reenter)
                try:
                    stream = parent.open_task_events()
                finally:
                    install(callback_type())
            with stream:
                self.assertEqual(calls, [foundation.expected_capability()])
                self.registrations((4,))
                self.assertEqual(self.count("scheduling_enabled"), 0)
                reports = tuple(stream.receive(1000) for _ in range(8))
                self.assertEqual(stream.counters(), Counts(11, 0, 3))
                self.error(TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
        self.check_unloaded()
        for got, expected in zip(reports, SYNC, strict=True):
            for field in fields(Report):
                self.assertEqual(getattr(got, field.name), getattr(expected, field.name), field.name)
            self.assertIs(got.event_type, expected.event_type)

    def fifo(self):
        with self.open("sched-events-basic") as session, \
                session.open_scheduling_channel(foundation.config()) as parent:
            parent.enable()
            with parent.open_task_events(3) as stream:
                self.assertEqual(self.count("scheduling_enabled"), 1)
                for report in (HIGH, SYNC[0], HIGH):
                    self.deliver(report)
                self.probe(stream, 0)  # The next attempted allocation must fail, not a full-queue drop.
                self.deliver(SYNC[2])
                self.deliver(null=True)
                for discriminator in UNKNOWN:
                    self.deliver(discriminator=discriminator)
                self.assertEqual(stream.counters(), Counts(10, 1, 6))
                self.assertEqual(stream.receive(), HIGH)
                self.deliver(SYNC[3])
                self.assertEqual(stream.counters(), Counts(11, 1, 7))
                self.deliver(SYNC[4])
                self.assertEqual(tuple(stream.receive() for _ in range(3)), (SYNC[0], HIGH, SYNC[4]))
                self.assertEqual(stream.counters(), Counts(12, 1, 7))
                self.error(TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
        self.check_unloaded()

    def saturation(self):
        with self.open("sched-events-saturate") as session, \
                session.open_scheduling_channel(foundation.config()) as parent, parent.open_task_events(1) as stream:
            self.probe(stream, 1)
            for _ in range(3):
                self.deliver()
                self.deliver(null=True)
            self.assertEqual(stream.counters(), Counts(U64, U64, U64))
            self.assertEqual(stream.receive(), HIGH)
            self.error(TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
        self.check_unloaded()

    def registration(self, outcome):
        expected = {"fail": m.CommandReturn.FAIL, "not-supported": m.CommandReturn.NOT_SUPPORTED,
                    "not-implemented": m.CommandReturn.NOT_IMPLEMENTED, "bad-pointer": m.CommandReturn.BAD_POINTER}
        with self.open("sched-events-" + outcome) as session, \
                session.open_scheduling_channel(foundation.config()) as parent, \
                mock.patch.object(n, PREFIX + "open", wraps=getattr(n, PREFIX + "open")) as opened:
            with self.assertRaises(m.TaskEventsOpenError) as raised:
                parent.open_task_events()
            error = raised.exception
            kind, status = ((m.ErrorKind.PROVIDER_EXCEPTION, n.AMS_MEL_PROVIDER_EXCEPTION)
                            if outcome == "throw" else (FAILED, n.AMS_MEL_PROVIDER_FAILED))
            message = {"throw": "provider exception during TaskEvents registration",
                       "unknown": "unknown TaskEvents registration result"}.get(
                           outcome, "provider refused TaskEvents registration")
            self.assertIs(error.kind, kind)
            self.assertIs(error.registration, expected.get(outcome))
            self.assertEqual((error.native_status, error.diagnostic, error.diagnostic_required),
                             (status, message, len(message) + 1))
            self.error(INVALID, parent.open_task_events)
            opened.assert_called_once()
            self.deliver()  # The mock kept its callback despite the refusal.
            self.registrations((4,))
            self.assertEqual(parent.capabilities(), foundation.expected_capability())
            parent.enable()
            if outcome == "not-supported":
                with parent.channel_view() as view, closing(view.send_keepalive()) as keepalive:
                    self.assertEqual(keepalive.wait(15000), foundation.KEEPALIVE_SUCCESS)
                    self.reclaimed(1, 1)
        self.check_unloaded()

    def wake(self, close_parent):
        with self.open("sched-events-wake") as session, \
                session.open_scheduling_channel(foundation.config()) as parent, parent.open_task_events() as stream:
            with ThreadPoolExecutor(max_workers=1) as worker:
                received = worker.submit(stream.receive, 15000)
                self.probe(stream, 5)  # Native wait boundary, not an elapsed-time guess.
                if close_parent:
                    parent.close()
                    self.error(STOPPED, lambda: received.result(5), n.AMS_MEL_STREAM_STOPPED)
                else:
                    self.deliver()
                    self.assertEqual(received.result(5), HIGH)
        self.check_unloaded()

    def unpin(self):
        session = self.open("sched-events-unpin")
        parent = session.open_scheduling_channel(foundation.config())
        session_ref, parent_ref = weakref.ref(session), weakref.ref(parent)
        with parent.open_task_events() as stream:
            self.assertEqual(stream.receive(15000), Report(K.RESERVED_11, 13, 27, -19, U32))
            session.close()
            del session
            self.assertIsNone(session_ref())
            parent.close()
            del parent
            self.assertIsNone(parent_ref())
            self.assertEqual(self.count("task_events_producer_returned"), 1)
            self.check_unloaded()  # Live Python stream does not pin provider code.
            self.error(STOPPED, stream.receive, n.AMS_MEL_STREAM_STOPPED)

    def detach(self, mode):
        fixture = "sched-events-sync" if mode == "deferred-success" else "sched-events-detach-fail"
        with self.open(fixture) as session, session.open_scheduling_channel(foundation.config()) as parent, \
                parent.open_task_events(2) as stream, ExitStack() as requests:
            if mode == "retained":
                self.error(FAILED, parent.close, n.AMS_MEL_PROVIDER_FAILED, foundation.RETAINED)
            else:
                parent.enable()
                with parent.channel_view() as view:
                    request = requests.enter_context(closing(view.send_keepalive()))
                self.wait_probe(1, 4, 1)
                parent.close()
                self.assertEqual(self.count("channel_detached"), 0)
                self.assertEqual(self.count("channel_detach_failed"), 0)
            session.close()
            self.assertEqual(self.count("library_unloaded"), 0)
            self.assertEqual(tuple(stream.receive() for _ in range(2)), SYNC[:2])
            if mode != "retained":
                self.error(STOPPED, stream.receive, n.AMS_MEL_STREAM_STOPPED)
                self.error(TIMEOUT, lambda: request.wait(0), n.AMS_MEL_TIMEOUT)
                self.release(1)
                if mode == "deferred-success":
                    self.assertEqual(request.wait(15000), foundation.KEEPALIVE_SUCCESS)
                else:
                    self.error(FAILED, lambda: request.wait(15000), n.AMS_MEL_PROVIDER_FAILED)
                self.reclaimed(1, 1)
            if mode != "deferred-success":
                self.error(FAILED, stream.receive, n.AMS_MEL_PROVIDER_FAILED,
                           "Scheduling cleanup failed; TaskEvents stream failed")
                self.assertEqual(self.count("channel_detach_failed"), 1)
                with self.pin():
                    pass
                if mode == "retained":
                    parent.close()
        if mode != "deferred-failure":
            self.check_unloaded()

    def inject_family(self, index, valid=True):
        if index == 4:
            self.deliver(discriminator=None if valid else 11)
        else:
            PreviousMockScenario.inject_family(self, index, valid)

    def five_families(self, close_first):
        with self.open("sched-both-all-events") as session, \
                session.open_scheduling_channel(foundation.config()) as parent, ExitStack() as owners:
            self.registrations(())
            capacity = (1, 2, 3, 4, 5)
            order = (0, 3, 2, 1, 4) if close_first != 0 else (4, 1, 0, 3, 2)
            streams = {}
            for index in order:
                method = getattr(parent, FAMILIES[index][0])
                try:
                    streams[index] = owners.enter_context(method(capacity[index]))
                except m.MelError as error:
                    self.fail(f"family {FAMILIES[index][0]} rejected its first independent open: {error}")
                self.registrations(streams)
                self.error(INVALID, method)

            sent = (4, 4, 3, 4, 8)
            expected = [kind(sent[i], sent[i] - capacity[i], 0) for i, (*_, kind) in enumerate(FAMILIES)]

            def check_counts():
                self.assertEqual([streams[i].counters() for i in range(5)], expected)

            check_counts()
            for i in range(5):
                self.inject_family(i)
                self.inject_family(i, valid=False)
                expected[i] = FAMILIES[i][3](sent[i] + 2, sent[i] - capacity[i] + 1, 1)
                check_counts()

            streams.pop(close_first).close()  # Discards this family's original queue only.
            self.error(INVALID, getattr(parent, FAMILIES[close_first][0]))
            self.assertTrue(parent.is_open)
            self.inject_family(close_first)  # A late provider delivery cannot affect other families.
            ids = ([0], [0, U32], [0, 0x80000001, U32], [0, U32, 0x80000001, U32])
            fresh_ids = (101, 103, 0x80000001, 104)
            for i, stream in streams.items():
                self.assertEqual(stream.counters(), expected[i])
                reports = tuple(stream.receive() for _ in range(capacity[i]))
                if i == 4:
                    self.assertEqual(reports, SYNC[:capacity[i]])
                else:
                    self.assertEqual([item.command_id for item in reports], ids[i])
                self.inject_family(i)
            parent.close()
            for i, stream in streams.items():
                report = stream.receive()
                if i == 4:
                    self.assertEqual(report, HIGH)
                else:
                    self.assertEqual(report.command_id, fresh_ids[i])
                self.error(STOPPED, stream.receive, n.AMS_MEL_STREAM_STOPPED)
        self.check_unloaded()

    def five_drain(self):
        with self.open("sched-both-events-drain") as session, \
                session.open_scheduling_channel(foundation.config()) as parent, ExitStack() as owners:
            streams = [owners.enter_context(getattr(parent, method)()) for method, *_ in FAMILIES]
            self.registrations(range(5))
            self.assertEqual(streams[2].receive(15000).command_id, U32)
            self.assertEqual(streams[4].receive(15000), Report(K.RESERVED_11, 13, 27, -19, U32))
            for i in range(5):
                self.inject_family(i)
            session.close()
            parent.close()
            self.check_unloaded()
            for i, stream in enumerate(streams):
                report = stream.receive()
                self.assertEqual(report if i == 4 else report.command_id, (101, 103, 0x80000001, 104, HIGH)[i])
                self.error(STOPPED, stream.receive, n.AMS_MEL_STREAM_STOPPED)

    def common_comms(self):
        with self.open("common-meta-scheduling-seven") as session, \
                session.open_scheduling_channel(foundation.config()) as parent, parent.channel_view() as view, \
                view.open_comms_metadata(8) as comms, parent.open_task_events() as stream:
            self.registrations((4,))
            parent.enable()
            self.assertEqual(comms.receive(), m.CommsTestReport(71, 72))
            self.assertEqual(tuple(stream.receive() for _ in range(9)),
                             (*SYNC, Report(K.SLEW_START, 71, 72, -17, 8)))
            self.deliver()
            self.assertEqual(stream.receive(), HIGH)
            self.error(TIMEOUT, comms.receive, n.AMS_MEL_TIMEOUT)
            self.assertEqual(stream.counters(), Counts(10, 0, 0))
            self.assertEqual(comms.counters(), m.CommsMetadataCounters(1, 0, 0))
        self.check_unloaded()

    def common_requests(self):
        with self.open("sched-events-sync") as session, \
                session.open_scheduling_channel(foundation.config()) as parent, parent.channel_view() as view, \
                parent.open_task_events() as stream:
            parent.enable()
            with closing(view.send_keepalive()) as keepalive, closing(view.submit_comms_test(foundation.HIGH)) as comms:
                self.wait_probe(1, 4, 1)
                self.wait_probe(2, 4, 1)
                self.assertEqual(tuple(stream.receive() for _ in range(8)), SYNC)
                self.deliver(replace(HIGH, track_id=foundation.HIGH.command_id))
                self.assertEqual(stream.receive().track_id, foundation.HIGH.command_id)
                for request in (keepalive, comms):
                    self.error(TIMEOUT, lambda: request.wait(0), n.AMS_MEL_TIMEOUT)
                self.release(1)
                self.release(2)
                self.assertEqual(keepalive.wait(15000), foundation.KEEPALIVE_SUCCESS)
                self.assertEqual(comms.wait(15000), foundation.HIGH_REPORT)
                self.reclaimed(1, 1)
                self.reclaimed(2, 1)
                self.error(TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
        self.check_unloaded()

    def typed_future(self):
        # One representative raw binding. Native and Rust cover the four exec futures too.
        with self.open("sched-events-commands") as session, \
                session.open_scheduling_channel(foundation.config()) as parent, ExitStack() as requests:
            parent.enable()
            command = n.IrPrioritizedTrackListCmdV1(command_id=42)
            request = n.IrTrackListRequestHandle()
            requests.callback(n.ams_mel_ir_track_list_request_close, c.byref(request), None, 0, None)
            _call_with_diagnostic(lambda d, r: n.ams_mel_ir_scheduling_send_prioritized_tracks(
                parent._owner, c.byref(command), c.byref(request), d, len(d), c.byref(r)))
            self.registrations(())

            def wait(timeout=0):
                result = n.IrTrackListResultV1()
                _call_with_diagnostic(lambda d, r: n.ams_mel_ir_track_list_request_wait(
                    request, timeout, c.byref(result), d, len(d), c.byref(r)))
                return m.TrackListResponse(result.value)

            with parent.open_task_events() as stream:
                self.error(TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
                report = replace(HIGH, track_id=42)
                self.deliver(report)
                self.assertEqual(stream.receive(), report)
                self.error(TIMEOUT, wait, n.AMS_MEL_TIMEOUT)
            self.error(TIMEOUT, wait, n.AMS_MEL_TIMEOUT)
            self.release(19)
            self.assertIs(wait(15000), m.TrackListResponse.ACCEPTED)
            self.reclaimed(12, 1)
        self.check_unloaded()


CASES = {
    "fidelity": ("fidelity",), "fifo": ("fifo",), "saturation": ("saturation",), "unpin": ("unpin",),
    "wake-report": ("wake", False), "wake-stop": ("wake", True),
    "five-close-events": ("five_families", 4), "five-close-ack": ("five_families", 0),
    "five-drain": ("five_drain",), "common-comms": ("common_comms",),
    "common-requests": ("common_requests",), "typed-future": ("typed_future",),
    **{key: ("detach", key) for key in ("retained", "deferred-success", "deferred-failure")},
    **{key: ("registration", key) for key in ("fail", "not-supported", "not-implemented", "bad-pointer", "unknown", "throw")},
}


class CompiledMockTests(unittest.TestCase):
    def isolated(self, *cases):
        for case in cases:
            with self.subTest(scenario=case):
                result = subprocess.run([sys.executable, "-W", "error", __file__, case],
                                        text=True, capture_output=True, timeout=40)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_fidelity_after_provider_unload(self):
        self.isolated("fidelity")

    def test_fifo_overflow_malformed_allocation_and_saturation(self):
        self.isolated("fifo", "saturation")

    def test_registration_returns_and_exceptions(self):
        self.isolated("fail", "not-supported", "not-implemented", "bad-pointer", "unknown", "throw")

    def test_five_families_can_close_task_events_or_ack_independently(self):
        self.isolated("five-close-events", "five-close-ack")

    def test_five_family_queues_drain_after_parent_and_provider_close(self):
        self.isolated("five-drain")

    def test_blocked_receive_and_provider_unpin(self):
        self.isolated("wake-report", "wake-stop", "unpin")

    def test_retained_detach_and_deferred_cleanup(self):
        self.isolated("retained", "deferred-success", "deferred-failure")

    def test_comms_and_command_future_independence(self):
        self.isolated("common-comms", "common-requests", "typed-future")

    def test_documented_example(self):
        root = Path(__file__).resolve().parents[2]
        doc = (root / "docs/py-mel-036-scheduling-task-events.md").read_text(encoding="utf-8")
        example = doc.split("```python\n", 1)[1].split("```", 1)[0]
        result = subprocess.run([sys.executable, "-W", "error", "-c", example], cwd=root,
                                env={**os.environ, "AMS_MEL_TEST_PROVIDER_DIR": str(foundation.provider().parent)},
                                text=True, capture_output=True, timeout=40)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.splitlines(), ["8 owned reports; 11 received, 0 dropped, 3 malformed"])


if __name__ == "__main__":
    key = sys.argv[1]
    method, *args = CASES[key]
    case = Scenario()
    case.scenario = key
    case.runTest = lambda: getattr(case, method)(*args)
    result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([case]))
    sys.exit(not result.wasSuccessful())
