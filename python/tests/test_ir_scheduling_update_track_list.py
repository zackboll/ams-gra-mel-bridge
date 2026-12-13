"""PY-MEL-035: compiled-mock reception and hostile private FFI results."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing
import copy
import ctypes as c
from dataclasses import FrozenInstanceError, fields, replace
from enum import IntEnum
import gc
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
from ams_mel import _native as n, _scheduling_update_track_list as impl
from ams_mel._errors import _call_with_diagnostic
import test_ir_scheduling_foundation as foundation


PREFIX = "ams_mel_ir_scheduling_update_track_list_"
OWNER = n.IrSchedulingUpdateTrackListMetadataHandle
EVENT = n.IrSchedulingUpdateTrackListEventHandle
VIEW = c.POINTER(n.IrUpdateTrackListResponseV1)
U32 = (1 << 32) - 1
U64 = (1 << 64) - 1
SIZE_MAX = c.c_size_t(-1).value
INVALID, FAILED, PROTOCOL = foundation.INVALID, foundation.FAILED, foundation.PROTOCOL
TIMEOUT, STOPPED = m.ErrorKind.TIMEOUT, m.ErrorKind.STREAM_STOPPED
R = m.TrackListResponse
Report = m.UpdateTrackListResponse
Counts = m.UpdateTrackListCounters
SYNC = (Report(0, R.NONE), Report(U32, R.REJECTED), Report(0x80000001, R.REJECTED_EXPIRED),
        Report(U32, R.ACCEPTED))
UNKNOWN = (4, 5, 0x80000000, U32)


def diagnostic(args, status=n.AMS_MEL_OK, text=b""):
    buffer, capacity, required = args
    if required:
        c.cast(required, n.SizePointer)[0] = len(text) + 1
    if buffer and capacity:
        payload = text[:capacity - 1] + b"\0"
        c.memmove(buffer, payload, len(payload))
    return status


class HostileInt(int):
    def __lt__(self, other):
        raise AssertionError("validation invoked a hostile integer hook")

    __gt__ = __le__ = __ge__ = __eq__ = __int__ = __index__ = __lt__


class ValueAndViewTests(foundation.SchedulingCase):
    def test_signatures_owned_values_and_pickle(self):
        self.assertTrue(issubclass(R, IntEnum))
        self.assertEqual([(item.name, item.value) for item in R],
                         [("NONE", 0), ("REJECTED", 1), ("REJECTED_EXPIRED", 2), ("ACCEPTED", 3)])
        self.assertEqual({name for name in dir(m.UpdateTrackListStream) if not name.startswith("_")},
                         {"is_open", "receive", "counters", "close"})
        for method, signature in (
            (m.SchedulingChannel.open_update_track_list, "(self, queue_capacity: 'int' = 16) -> 'UpdateTrackListStream'"),
            (m.UpdateTrackListStream.receive, "(self, timeout_ms: 'int' = 0) -> 'UpdateTrackListResponse'"),
            (m.UpdateTrackListStream.counters, "(self) -> 'UpdateTrackListCounters'"),
            (m.UpdateTrackListStream.close, "(self) -> 'None'"),
        ):
            self.assertEqual(str(inspect.signature(method)), signature)
        self.assertEqual([f.name for f in fields(Report)], ["command_id", "response"])
        for value in (*SYNC, *R, Counts(U64, 0, 1)):
            restored = pickle.loads(pickle.dumps(value))
            self.assertIs(type(restored), type(value))
            self.assertEqual(restored, value)
        with self.assertRaises(FrozenInstanceError):
            SYNC[0].response = None
        self.assertIs(SYNC[0].response, R.NONE)
        self.assertIsNot(R.NONE, None)
        error = m.UpdateTrackListOpenError(FAILED, "bad pointer", 12, n.AMS_MEL_PROVIDER_FAILED,
                                           m.CommandReturn.BAD_POINTER)
        restored = pickle.loads(pickle.dumps(error))
        self.assertIs(type(restored), type(error))
        self.assertEqual(vars(restored), vars(error))
        with self.assertRaises(TypeError):
            m.UpdateTrackListStream()

    def test_strict_constructor_validation(self):
        bad_int = (True, False, HostileInt(-1), HostileInt(1), R.NONE, 1.0, None, -1)
        for value in (*bad_int, U32 + 1):
            self.error(INVALID, lambda: Report(value, R.ACCEPTED))
        for value in (None, True, 0, 1, "ACCEPTED", HostileInt(3), m.CommandReturn.SUCCESS, *UNKNOWN):
            self.error(INVALID, lambda: Report(0, value))
        for value in UNKNOWN:
            with self.assertRaises(ValueError):
                R(value)
        counts = Counts(0, 1, U64)
        for field in fields(counts):
            for value in (*bad_int, U64 + 1):
                self.error(INVALID, lambda: replace(counts, **{field.name: value}))

    def setUp(self):
        self.session = self.enterContext(m.Session.open(foundation.provider(), "sched-update-sync", ""))
        self.parent = self.enterContext(self.session.open_scheduling_channel(foundation.config()))
        self.stream = self.enterContext(self.parent.open_update_track_list())

    def test_all_receipts_and_full_width_ids_require_event_release(self):
        real_close = getattr(n, PREFIX + "event_close")
        with mock.patch.object(n, PREFIX + "event_close", wraps=real_close) as released:
            for i, expected in enumerate(SYNC, 1):
                report = self.stream.receive()
                self.assertEqual(report.command_id, expected.command_id, "full-width command identifier")
                self.assertIs(report.response, expected.response, "exact receipt mapping")
                self.assertEqual(released.call_count, i, "event must be released before publication")
        self.error(TIMEOUT, self.stream.receive, n.AMS_MEL_TIMEOUT)
        for operation in (copy.copy, copy.deepcopy, pickle.dumps):
            with self.assertRaises(TypeError):
                operation(self.stream)

    def test_rejections_are_reports_not_errors(self):
        self.assertIs(self.stream.receive().response, R.NONE)
        for expected in (R.REJECTED, R.REJECTED_EXPIRED):
            try:
                report = self.stream.receive()
            except m.MelError as error:
                self.fail(f"{expected.name} must be ordinary metadata, not {error.kind.name}")
            self.assertIs(report.response, expected)

    def replace_view(self, address):
        def set_view(event, output, *args):
            c.cast(output, c.POINTER(VIEW))[0] = c.cast(address, VIEW)
            return diagnostic(args)
        return mock.patch.object(n, PREFIX + "event_view", side_effect=set_view)

    def test_unknown_receipt_rejects_report_and_releases_once(self):
        real_close = getattr(n, PREFIX + "event_close")
        for receipt in UNKNOWN:
            with self.subTest(receipt=receipt):
                raw = n.IrUpdateTrackListResponseV1(U32, receipt)
                with self.replace_view(c.addressof(raw)), \
                        mock.patch.object(n, PREFIX + "event_close", wraps=real_close) as closed:
                    self.error(PROTOCOL, self.stream.receive,
                               message=f"UpdateTrackListResponse view has unknown receipt {receipt}")
                    closed.assert_called_once()
        self.assertEqual(self.stream.counters(), Counts(4, 0, 0))

    def test_fixed_view_checked_before_read(self):
        # Back misaligned input with live bytes so bypassing validation fails at
        # the assertion, not by dereferencing unmapped memory in a mutant.
        backing = (n.IrUpdateTrackListResponseV1 * 2)()
        for address, reason in ((c.addressof(backing) + 1, "misaligned"), (0, "NULL"),
                                (SIZE_MAX - 3, "overflows")):
            # The mutation stops at the safe misaligned case's assertion.
            with self.replace_view(address), self.assertRaises(m.MelError) as raised:
                self.stream.receive()
            self.assertIs(raised.exception.kind, PROTOCOL)
            self.assertIn(reason, raised.exception.diagnostic)

    def test_conversion_failure_keeps_primary_even_when_cleanup_raises(self):
        original = KeyboardInterrupt("copy interrupted")
        real_close = getattr(n, PREFIX + "event_close")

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
        real_close = getattr(n, PREFIX + "event_close")

        def fail_after_publication(owner, timeout, output, *args):
            self.assertEqual(real_receive(owner, timeout, output, *args), n.AMS_MEL_OK)
            return diagnostic(args, n.AMS_MEL_PROVIDER_FAILED, b"unexpected event output")

        with mock.patch.object(n, PREFIX + "receive", side_effect=fail_after_publication), \
                mock.patch.object(n, PREFIX + "event_close", wraps=real_close) as released:
            self.error(FAILED, self.stream.receive, n.AMS_MEL_PROVIDER_FAILED, "unexpected event output")
            released.assert_called_once()
        self.assertEqual(self.stream.receive(), SYNC[1])

    def test_uncertain_event_release_is_not_retried(self):
        real_close = getattr(n, PREFIX + "event_close")
        for mode in ("failure", "raised", "unconsumed", "consumed-then-failed"):
            remaining = EVENT()

            def release(output, *args):
                remaining.value = c.cast(output, c.POINTER(EVENT))[0]
                if mode == "raised":
                    raise KeyboardInterrupt("release interrupted")
                if mode == "consumed-then-failed":
                    real_close(output, None, 0, None)
                    remaining.value = None
                if mode == "unconsumed":
                    return diagnostic(args)
                return diagnostic(args, n.AMS_MEL_PROVIDER_FAILED, b"uncertain event release")

            with self.subTest(mode=mode), \
                    mock.patch.object(n, PREFIX + "event_close", side_effect=release) as closed:
                try:
                    if mode == "raised":
                        with self.assertRaisesRegex(KeyboardInterrupt, "release interrupted"):
                            self.stream.receive()
                    elif mode == "unconsumed":
                        self.error(PROTOCOL, self.stream.receive)
                    else:
                        self.error(FAILED, self.stream.receive, n.AMS_MEL_PROVIDER_FAILED,
                                   "uncertain event release")
                    closed.assert_called_once()
                finally:
                    # Test-only: release when the shim provably did not call C.
                    if remaining.value:
                        real_close(c.byref(remaining), None, 0, None)

    def test_timeout_validation_and_full_uint32_dispatch(self):
        with mock.patch.object(n, PREFIX + "receive", wraps=getattr(n, PREFIX + "receive")) as called:
            for timeout in (True, R.ACCEPTED, HostileInt(1), HostileInt(-1), -1, U32 + 1, 1.0, None):
                self.error(INVALID, lambda: self.stream.receive(timeout))
            called.assert_not_called()
            self.assertEqual(self.stream.receive(U32), SYNC[0])
            self.assertEqual(called.call_args.args[1], U32)


class RegistrationAndCloseTests(foundation.SchedulingCase):
    def setUp(self):
        session = self.enterContext(m.Session.open(foundation.provider(), "sched-update-sync", ""))
        self.parent = self.enterContext(session.open_scheduling_channel(foundation.config()))

    def open_error(self, call, kind=INVALID, registration=None):
        with self.assertRaises(m.UpdateTrackListOpenError) as raised:
            call()
        error = raised.exception
        self.assertIs(error.kind, kind)
        self.assertIs(error.registration, registration)
        return error

    def test_bad_capacity_and_preparation_do_not_consume_one_shot(self):
        with mock.patch.object(n, PREFIX + "open", wraps=getattr(n, PREFIX + "open")) as called:
            for capacity in (True, R.REJECTED, HostileInt(-1), HostileInt(1), -1, 0, SIZE_MAX + 1, 1.0, None):
                self.open_error(lambda: self.parent.open_update_track_list(capacity))
            for attribute in ("create_string_buffer", "pointer", "byref"):
                original = MemoryError(attribute)
                with mock.patch.object(c, attribute, side_effect=original), self.assertRaises(MemoryError) as raised:
                    self.parent.open_update_track_list()
                self.assertIs(raised.exception, original)
            called.assert_not_called()
            with self.parent.open_update_track_list(SIZE_MAX) as stream:
                self.assertEqual(stream.receive(), SYNC[0])
            self.assertEqual(called.call_args.args[1], SIZE_MAX)
            self.open_error(self.parent.open_update_track_list)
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
            self.open_error(self.parent.open_update_track_list)
            called.assert_not_called()
        self.assertFalse(getattr(self.parent, "_update_track_list_attempted", False))

    def test_dispatch_time_one_shot_rechecked(self):
        byref = c.byref
        inner = []

        def reenter(value):
            if type(value) is c.c_size_t:
                with mock.patch.object(c, "byref", byref):
                    inner.append(self.enterContext(self.parent.open_update_track_list()))
            return byref(value)

        with mock.patch.object(c, "byref", side_effect=reenter), \
                mock.patch.object(n, PREFIX + "open", wraps=getattr(n, PREFIX + "open")) as called:
            self.open_error(self.parent.open_update_track_list)
            called.assert_called_once()
        self.assertEqual(inner[0].receive(), SYNC[0])

    def test_unexpected_open_owners_single_cleanup_preserves_error(self):
        # Each outcome needs a fresh Scheduling owner and no real provider open
        # for the stream. C is never given the synthetic owner.
        backing = c.c_byte()
        for mode in ("success-without-owner", "wrong-return", "native-failure", "interrupted"):
            with self.subTest(mode=mode), self.session_channel() as parent:
                interruption = KeyboardInterrupt("registration interrupted")

                def publish(owner, capacity, output, registration, *args):
                    if mode != "success-without-owner":
                        output.contents.value = c.addressof(backing)
                    c.cast(registration, c.POINTER(c.c_uint32))[0] = (
                        n.AMS_MEL_IR_RETURN_SUCCESS if mode == "success-without-owner" else 99)
                    if mode == "interrupted":
                        raise interruption
                    if mode == "native-failure":
                        return diagnostic(args, n.AMS_MEL_PROVIDER_FAILED, b"NotSupported is only text")
                    return diagnostic(args)

                with mock.patch.object(n, PREFIX + "open", side_effect=publish) as called, \
                        mock.patch.object(m.UpdateTrackListStream, "_close_function",
                                          side_effect=RuntimeError("uncertain cleanup")) as closed:
                    if mode == "interrupted":
                        with self.assertRaises(KeyboardInterrupt) as raised:
                            parent.open_update_track_list()
                        self.assertIs(raised.exception, interruption)
                    elif mode == "native-failure":
                        error = self.open_error(parent.open_update_track_list, FAILED)
                        self.assertEqual(error.diagnostic, "NotSupported is only text")
                        self.assertEqual(error.native_status, n.AMS_MEL_PROVIDER_FAILED)
                        self.assertEqual(error.diagnostic_required, len(error.diagnostic) + 1)
                    else:
                        self.open_error(parent.open_update_track_list, PROTOCOL,
                                        m.CommandReturn.SUCCESS if mode == "success-without-owner" else None)
                    self.open_error(parent.open_update_track_list)
                    gc.collect()
                    called.assert_called_once()
                    self.assertEqual(closed.call_count, int(mode != "success-without-owner"))

    def session_channel(self):
        session = self.enterContext(m.Session.open(foundation.provider(), "sched-update-sync", ""))
        return session.open_scheduling_channel(foundation.config())

    def test_sticky_stream_close_and_nonraising_finalization(self):
        stream = self.parent.open_update_track_list()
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
            real_close(stream._owner_pointer, None, 0, None)  # Shim provably did not invoke C.

    def test_context_cleanup_does_not_replace_body_error(self):
        stream = self.parent.open_update_track_list()
        real_close = stream._close_function

        def release(*args):
            real_close(*args)
            raise RuntimeError("cleanup failure")

        with mock.patch.object(stream, "_close_function", side_effect=release) as closed:
            with self.assertRaisesRegex(ValueError, "body failure"), stream as entered:
                self.assertIs(entered, stream)
                raise ValueError("body failure")
            stream.__del__()
            closed.assert_called_once()
        self.assertFalse(stream.is_open)

    def test_close_success_without_consumption_is_sticky(self):
        stream = self.parent.open_update_track_list()
        real_close = stream._close_function
        try:
            with mock.patch.object(stream, "_close_function", side_effect=lambda _, *args: diagnostic(args)) as close:
                with self.assertRaises(m.MelError) as first:
                    stream.close()
                self.assertIs(first.exception.kind, PROTOCOL)
                self.assertTrue(stream.is_open)
                with self.assertRaises(m.MelError) as repeated:
                    stream.close()
                self.assertIs(first.exception, repeated.exception)
                stream.__del__()
                close.assert_called_once()
        finally:
            real_close(stream._owner_pointer, None, 0, None)


# Method, native Open suffix, provider log marker, counter type.
FAMILIES = (
    ("open_execute_task_ack", "execute_task_ack_open", "scheduling_execute_task_ack_registration_attempted",
     m.ExecuteTaskAckCounters),
    ("open_task_executing", "task_executing_open", "scheduling_task_executing_registration_attempted",
     m.TaskExecutingRepCounters),
    ("open_schedule_created", "schedule_created_open", "scheduling_sched_created_registered",
     m.ScheduleCreatedCounters),
    ("open_update_track_list", "update_track_list_open", "scheduling_update_track_list_registered", Counts),
)


class Scenario(foundation.MockScenario):
    """Fresh process per scenario for provider registry, failpoints and unload."""

    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory(prefix="py-update-track-list-"))
        self.log = Path(directory) / "events"
        self.enterContext(mock.patch.dict(os.environ, AMS_MEL_TEST_LIFETIME_LOG=str(self.log)))
        allowed = {PREFIX + "open"}
        self.allowed_events = {FAMILIES[3][2]}
        if self.scenario == "four" or self.scenario.startswith("close-"):
            allowed.update("ams_mel_ir_scheduling_" + suffix for _, suffix, _, _ in FAMILIES)
            self.allowed_events.update(event for _, _, event, _ in FAMILIES)
        if self.scenario == "typed-future":
            allowed.add("ams_mel_ir_scheduling_send_prioritized_tracks")
            self.allowed_events.add("scheduling_prioritized_track_list_sent")
        self.spies = [self.enterContext(mock.patch.object(n, name, side_effect=AssertionError(name)))
                      for name in foundation.FORBIDDEN_FFI if name not in allowed]
        self.addCleanup(self.check_scope)

    def check_scope(self):
        self.assertTrue((foundation.FORBIDDEN_EVENTS - self.allowed_events).isdisjoint(self.events()), self.events())
        for spy in self.spies:
            spy.assert_not_called()

    def registrations(self, opened):
        self.assertEqual(tuple(self.count(event) for _, _, event, _ in FAMILIES),
                         tuple(int(i in opened) for i in range(4)))

    def deliver(self, command_id, response, null=False):
        with self.pin() as library:
            deliver = foundation.bind(library, "mock_scheduling_update_deliver", c.c_uint32, c.c_uint32, c.c_int)
            self.assertEqual(deliver(command_id, response, null), 1)

    def probe(self, stream, operation):
        probe = foundation.bind(n._LIBRARY, "ams_mel_test_update_track_list_probe", OWNER, c.c_uint)
        self.assertEqual(probe(stream._owner, operation), 1)

    def fidelity(self):
        with self.open("sched-update-sync") as session, \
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
                install = foundation.bind(library, "mock_scheduling_update_reentry", callback_type, result=None)
                install(reenter)
                try:
                    stream = parent.open_update_track_list()
                finally:
                    install(callback_type())
            with stream:
                self.assertEqual(len(calls), 1)
                self.assertEqual(calls[0], foundation.expected_capability())
                self.registrations((3,))
                self.assertEqual(self.count("scheduling_enabled"), 0)
                reports = tuple(stream.receive(1000) for _ in range(4))
                self.assertEqual(stream.counters(), Counts(4, 0, 0))
                self.error(TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
        self.check_unloaded()
        self.assertEqual(reports, SYNC)
        self.assertIs(reports[0].response, R.NONE)

    def fifo(self):
        with self.open("sched-update-basic") as session, \
                session.open_scheduling_channel(foundation.config()) as parent:
            parent.enable()
            with parent.open_update_track_list(3) as stream:
                self.assertEqual(self.count("scheduling_enabled"), 1)
                for report in (SYNC[1], SYNC[2], SYNC[1]):
                    self.deliver(report.command_id, report.response)
                self.probe(stream, 0)  # Fail the next attempted snapshot allocation.
                self.deliver(5, R.ACCEPTED)
                for receipt in UNKNOWN:
                    self.deliver(0, receipt)
                self.deliver(0, R.NONE, null=True)
                self.assertEqual(stream.counters(), Counts(9, 1, 5))
                self.assertEqual(stream.receive(), SYNC[1])
                self.deliver(6, R.ACCEPTED)  # Full/invalid inputs didn't consume the armed failpoint.
                self.assertEqual(stream.counters(), Counts(10, 1, 6))
                self.deliver(7, R.ACCEPTED)
                self.assertEqual(tuple(stream.receive() for _ in range(3)),
                                 (SYNC[2], SYNC[1], Report(7, R.ACCEPTED)))
                self.error(TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
                self.assertEqual(stream.counters(), Counts(11, 1, 6))
                self.probe(stream, 1)  # Seed all three counters at UINT64_MAX-1.
                for command_id in range(6):
                    self.deliver(command_id, R.REJECTED)
                self.deliver(0, 4)
                self.deliver(0, 0, null=True)
                self.assertEqual(stream.counters(), Counts(U64, U64, U64))
                self.assertEqual([stream.receive().command_id for _ in range(3)], [0, 1, 2])
                self.error(TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
            self.assertTrue(parent.is_open)
            self.deliver(9, R.NONE)  # Retained callback accepts no more reports after stream Close.
            self.error(INVALID, parent.open_update_track_list)
            self.registrations((3,))
        self.check_unloaded()

    def registration(self, outcome):
        registration = {
            "fail": m.CommandReturn.FAIL, "not-supported": m.CommandReturn.NOT_SUPPORTED,
            "not-implemented": m.CommandReturn.NOT_IMPLEMENTED, "bad-pointer": m.CommandReturn.BAD_POINTER,
        }.get(outcome)
        with self.open("sched-update-" + outcome) as session, \
                session.open_scheduling_channel(foundation.config()) as parent, \
                mock.patch.object(n, PREFIX + "open", wraps=getattr(n, PREFIX + "open")) as opened:
            with self.assertRaises(m.UpdateTrackListOpenError) as raised:
                parent.open_update_track_list()
            error = raised.exception
            kind, status = ((m.ErrorKind.PROVIDER_EXCEPTION, n.AMS_MEL_PROVIDER_EXCEPTION)
                            if outcome == "throw" else (FAILED, n.AMS_MEL_PROVIDER_FAILED))
            message = {"throw": "provider exception during UpdateTrackListResponse registration",
                       "unknown": "unknown UpdateTrackListResponse registration result"}.get(
                           outcome, "provider refused UpdateTrackListResponse registration")
            self.assertIs(error.kind, kind)
            self.assertIs(error.registration, registration)
            self.assertEqual((error.native_status, error.diagnostic, error.diagnostic_required),
                             (status, message, len(message) + 1))
            self.error(INVALID, parent.open_update_track_list)
            opened.assert_called_once()
            self.deliver(1, R.ACCEPTED)  # Mock retains its callback even after refusing.
            self.registrations((3,))
        self.check_unloaded()

    def inject_family(self, family, valid):
        with self.pin() as library:
            if family == 0:
                send = foundation.bind(library, "mock_scheduling_ack_deliver", c.c_uint32, c.c_uint32, c.c_uint)
                status = send(101, 102, 0 if valid else 1)
            elif family == 1:
                send = foundation.bind(library, "mock_scheduling_rep_deliver",
                                       c.POINTER(n.IrTaskExecutingRepV1), c.c_uint)
                status = send(c.byref(n.IrTaskExecutingRepV1(command_id=103, task=0 if valid else 17)), 0)
            elif family == 2:
                send = foundation.bind(library, "mock_scheduling_created_deliver", c.c_uint)
                status = send(1 if valid else 3)
            else:
                send = foundation.bind(library, "mock_scheduling_update_deliver", c.c_uint32, c.c_uint32, c.c_int)
                status = send(104, R.REJECTED_EXPIRED if valid else 4, 0)
            self.assertEqual(status, 1)

    def four_families(self, close_first):
        with self.open("sched-both-sync") as session, \
                session.open_scheduling_channel(foundation.config()) as parent, ExitStack() as owners:
            self.registrations(())
            order = (0, 3, 2, 1) if close_first in (None, 0, 2) else (3, 1, 0, 2)
            capacity = (2, 3, 1, 4)
            opened = {}
            for i in order:
                method = getattr(parent, FAMILIES[i][0])
                opened[i] = owners.enter_context(method(capacity[i]))
                self.registrations(opened)
                self.error(INVALID, method)
            totals = ((4, 2, 0), (4, 1, 0), (3, 2, 0), (4, 0, 0))
            expected = [FAMILIES[i][3](*totals[i]) for i in range(4)]

            def check_counts():
                self.assertEqual([opened[i].counters() for i in range(4)], expected)

            check_counts()
            self.inject_family(3, True)  # Only Update's overflow count changes.
            expected[3] = Counts(5, 1, 0)
            check_counts()
            for i in range(4):
                self.inject_family(i, False)
                expected[i] = replace(expected[i], events_received=expected[i].events_received + 1,
                                      malformed_or_unsupported=1)
                check_counts()

            identifiers = ([0, U32], [0, U32, 0x80000001], [0], [r.command_id for r in SYNC])
            if close_first is not None:
                opened.pop(close_first).close()
                self.error(INVALID, getattr(parent, FAMILIES[close_first][0]))
                self.assertTrue(parent.is_open)
                for i, stream in opened.items():
                    self.assertEqual(stream.receive().command_id, identifiers[i].pop(0))
                    self.inject_family(i, True)
                    identifiers[i].append((101, 103, 0x80000001, 104)[i])
            parent.close()
            session.close()
            self.check_unloaded()
            for i, stream in opened.items():
                self.assertTrue(stream.is_open)
                self.assertEqual([stream.receive().command_id for _ in identifiers[i]], identifiers[i])
                self.error(STOPPED, stream.receive, n.AMS_MEL_STREAM_STOPPED)

    def wake(self, stop):
        with self.open("sched-update-basic") as session, \
                session.open_scheduling_channel(foundation.config()) as parent, \
                parent.open_update_track_list() as stream, ThreadPoolExecutor(max_workers=1) as worker:
            receive = worker.submit(stream.receive, 60000)
            self.probe(stream, 5)  # Native has entered its blocking wait.
            if stop:
                parent.close()
                self.error(STOPPED, lambda: receive.result(5), n.AMS_MEL_STREAM_STOPPED)
            else:
                self.deliver(U32, R.REJECTED_EXPIRED)
                self.assertEqual(receive.result(5), Report(U32, R.REJECTED_EXPIRED))
        self.check_unloaded()

    def detach(self, mode):
        fixture = "sched-update-sync" if mode == "deferred-success" else "sched-update-detach-fail"
        session = self.open(fixture)
        parent = session.open_scheduling_channel(foundation.config())
        with parent.open_update_track_list() as stream, ExitStack() as requests:
            session_ref, parent_ref = weakref.ref(session), weakref.ref(parent)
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
            del session
            self.assertIsNone(session_ref())
            self.assertEqual(self.count("library_unloaded"), 0)
            reports = tuple(stream.receive() for _ in range(4))
            if mode != "retained":
                del parent
                self.assertIsNone(parent_ref())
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
                           "Scheduling cleanup failed; UpdateTrackListResponse stream failed")
                self.assertEqual(self.count("channel_detach_failed"), 1)
                with self.pin():
                    pass
                if mode == "retained":
                    parent.close()
        if mode != "deferred-failure":
            self.check_unloaded()
        self.assertEqual(reports, SYNC)

    def common_comms(self):
        with self.open("common-meta-scheduling-seven") as session, \
                session.open_scheduling_channel(foundation.config()) as parent, \
                parent.channel_view() as view, view.open_comms_metadata(8) as comms, \
                parent.open_update_track_list(8) as stream:
            self.registrations((3,))
            parent.enable()
            self.assertEqual(comms.receive(), m.CommsTestReport(71, 72))
            self.assertEqual(tuple(stream.receive() for _ in range(5)), (*SYNC, Report(71, R.REJECTED)))
            self.deliver(foundation.HIGH.command_id, R.ACCEPTED)
            self.assertEqual(stream.receive(), Report(foundation.HIGH.command_id, R.ACCEPTED))
            self.error(TIMEOUT, comms.receive, n.AMS_MEL_TIMEOUT)
            self.assertEqual((stream.counters(), comms.counters()), (Counts(6, 0, 0), m.CommsMetadataCounters(1, 0, 0)))
        self.check_unloaded()

    def common_requests(self):
        with self.open("sched-update-sync") as session, \
                session.open_scheduling_channel(foundation.config()) as parent, parent.channel_view() as view, \
                parent.open_update_track_list() as stream:
            parent.enable()
            with closing(view.send_keepalive()) as keepalive, closing(view.submit_comms_test(foundation.HIGH)) as comms:
                self.wait_probe(1, 4, 1)
                self.wait_probe(2, 4, 1)
                reports = tuple(stream.receive() for _ in range(4))
                self.assertEqual(reports[2].command_id, foundation.HIGH.command_id)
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
        # Raw request bindings are test-only. The stream uses only public APIs.
        with self.open("sched-prioritized-update-independent") as session, \
                session.open_scheduling_channel(foundation.config()) as parent:
            parent.enable()
            command = n.IrPrioritizedTrackListCmdV1(command_id=42)

            def submit(stack):
                request = n.IrTrackListRequestHandle()
                stack.callback(n.ams_mel_ir_track_list_request_close, c.byref(request), None, 0, None)
                _call_with_diagnostic(lambda d, r: n.ams_mel_ir_scheduling_send_prioritized_tracks(
                    parent._owner, c.byref(command), c.byref(request), d, len(d), c.byref(r)))
                self.assertTrue(request)
                return request

            def wait(request, timeout=0):
                result = n.IrTrackListResultV1()
                _call_with_diagnostic(lambda d, r: n.ams_mel_ir_track_list_request_wait(
                    request, timeout, c.byref(result), d, len(d), c.byref(r)))
                return R(result.value)

            with ExitStack() as requests:
                request = submit(requests)
                self.registrations(())
                with parent.open_update_track_list() as stream:
                    self.assertEqual(self.count("scheduling_prioritized_track_list_sent"), 1)
                    self.error(TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
                    self.deliver(42, R.ACCEPTED)
                    self.assertEqual(stream.receive(), Report(42, R.ACCEPTED))
                    self.error(TIMEOUT, lambda: wait(request), n.AMS_MEL_TIMEOUT)
                    self.release(19)  # Provider fixture's prioritized-requests family.
                    self.assertIs(wait(request, 15000), R.REJECTED)
                    self.error(TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
                    self.deliver(42, R.REJECTED_EXPIRED)
                    self.assertEqual(stream.receive(), Report(42, R.REJECTED_EXPIRED))
                    self.assertIs(wait(request), R.REJECTED)
                    later = submit(requests)
                self.error(TIMEOUT, lambda: wait(later), n.AMS_MEL_TIMEOUT)
                self.release(19)
                self.assertIs(wait(later, 15000), R.REJECTED)
            self.reclaimed(12, 2)  # Bridge completion family TrackList.
        self.check_unloaded()


CASES = {
    "fidelity": ("fidelity",), "fifo": ("fifo",), "four": ("four_families", None),
    "wake-report": ("wake", False), "wake-stop": ("wake", True),
    "common-comms": ("common_comms",), "common-requests": ("common_requests",),
    "typed-future": ("typed_future",),
    **{f"close-{i}": ("four_families", i) for i in range(4)},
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
        self.isolated("fifo")

    def test_registration_returns_and_exceptions(self):
        self.isolated("fail", "not-supported", "not-implemented", "bad-pointer", "unknown", "throw")

    def test_four_family_registration_and_independent_parent_drain(self):
        self.isolated("four")

    def test_close_each_family_without_stopping_others(self):
        self.isolated("close-0", "close-1", "close-2", "close-3")

    def test_blocked_receive_wakes_for_report_and_parent_close(self):
        self.isolated("wake-report", "wake-stop")

    def test_retained_detach_and_deferred_cleanup(self):
        self.isolated("retained", "deferred-success", "deferred-failure")

    def test_comms_metadata_and_inherited_requests_are_independent(self):
        self.isolated("common-comms", "common-requests")

    def test_prioritized_typed_future_is_independent(self):
        self.isolated("typed-future")

    def test_documented_example(self):
        root = Path(__file__).resolve().parents[2]
        doc = (root / "docs/py-mel-035-scheduling-update-track-list.md").read_text(encoding="utf-8")
        example = doc.split("```python\n", 1)[1].split("```", 1)[0]
        result = subprocess.run([sys.executable, "-W", "error", "-c", example], cwd=root,
                                env={**os.environ, "AMS_MEL_TEST_PROVIDER_DIR": str(foundation.provider().parent)},
                                text=True, capture_output=True, timeout=40)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.splitlines(), ["0x00000000: NONE", "0xffffffff: REJECTED",
                                                     "0x80000001: REJECTED_EXPIRED", "0xffffffff: ACCEPTED"])


if __name__ == "__main__":
    key = sys.argv[1]
    method, *args = CASES[key]
    case = Scenario()
    case.scenario = key
    case.runTest = lambda: getattr(case, method)(*args)
    result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([case]))
    sys.exit(not result.wasSuccessful())
