"""PY-MEL-037: checked owned copies, failure atomicity and native coexistence."""

from contextlib import ExitStack, closing
import copy
import ctypes as c
from dataclasses import FrozenInstanceError, fields
import inspect
import os
from pathlib import Path
import pickle
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import ams_mel as m
from ams_mel import _native as n, _scheduling_scan_performance as impl
import test_ir_scheduling_foundation as foundation
import test_ir_scheduling_task_events as events
from test_ir_general_mode import CONTROLS, FLOATS, UINTS, diagnostic


PREFIX = "ams_mel_ir_scheduling_scan_performance_"
OWNER, EVENT = n.IrSchedulingScanPerformanceMetadataHandle, n.IrSchedulingScanPerformanceEventHandle
RAW, VIEW = n.IrScanPerformanceReportV1, c.POINTER(n.IrScanPerformanceReportV1)
Counts = m.ScanPerformanceCounters
INVALID, FAILED, PROTOCOL = foundation.INVALID, foundation.FAILED, foundation.PROTOCOL
INVALID_UTF8 = m.ErrorKind.INVALID_UTF8
TIMEOUT, STOPPED = m.ErrorKind.TIMEOUT, m.ErrorKind.STREAM_STOPPED
U64 = (1 << 64) - 1
SIZE_MAX = (1 << (8 * c.sizeof(c.c_size_t))) - 1
DISCRIMINATORS = ("elevation_defined_with_range_and_altitude", "center_frame_ref_el",
                  "center_frame_ref_az", "degradation_method")
SIDES = ("commanded", "achieved")
FAMILIES = (*events.FAMILIES, ("open_scan_performance", "scan_performance_open",
                             "scheduling_scan_performance_registered", Counts))

# Independent expectations for the compiled scan_performance_fixture.h.
BITS = (0, 0x8000000000000000, 0x3FF123456789ABCD, 0xC004123456789ABC, 1, 0x8000000000000067,
        0x7FF0000000000000, 0xFFF0000000000000, 0x7FF8000000001234, 0xFFF8000000054321,
        0x7FF0000000005678, 0x4009000000000000, 0x0010000000000000, 0xC032000000000000)
UNSIGNED = (0, 0xFFFFFFFF, 0x80000000, 17, 0x80000027, 103, 0xF0000003, 0x7FFFFFFF, 8001, 123456789)
FRAMES = (m.CoordinateFrameReference.INERTIAL, m.CoordinateFrameReference.AIRCRAFT)
DEGRADATION = (m.DegradationMethod.CAPACITY, m.DegradationMethod.VOLUME,
               m.DegradationMethod.RANGE, m.DegradationMethod.REVISIT)


def expected(index, side, patterns=BITS):
    f, u = index + 7 * side, index + 3 * side
    return ({DISCRIMINATORS[0]: (False, True)[(index + side) % 2],
             DISCRIMINATORS[1]: FRAMES[(index // 2 + side) % 2],
             DISCRIMINATORS[2]: FRAMES[(index // 4 + side) % 2],
             DISCRIMINATORS[3]: DEGRADATION[(index + 2 * side) % 4]},
            {name: patterns[(f + offset) % len(patterns)] for offset, name in enumerate(FLOATS)},
            {name: UNSIGNED[(u + offset) % len(UNSIGNED)] for offset, name in enumerate((*CONTROLS, *UINTS))})


def raw_report(index, patterns=BITS):
    result = RAW()
    for side, name in enumerate(SIDES):
        scan = getattr(result, name)
        tags, doubles, integers = expected(index, side, patterns)
        for field, value in tags.items():
            setattr(scan, field, int(value))
        for field, bits in doubles.items():
            c.memmove(c.addressof(scan) + getattr(n.IrScanParamV1, field).offset, struct.pack("=Q", bits), 8)
        for field, value in integers.items():
            setattr(scan.scan_type if field in CONTROLS else scan, field, value)
    return result


def check_report(test, report, index, patterns=BITS):
    test.assertIs(type(report), m.ScanPerformanceReport)
    for side, name in enumerate(SIDES):
        scan = getattr(report, name)
        test.assertIs(type(scan), m.ScanParameters)
        test.assertIs(type(scan.scan_type), m.ScanType)
        tags, doubles, integers = expected(index, side, patterns)
        for field, value in tags.items():
            test.assertIs(getattr(scan, field), value, f"{name}.{field}")
        for field, bits in doubles.items():
            test.assertEqual(struct.unpack("=Q", struct.pack("=d", getattr(scan, field)))[0], bits,
                             f"{name}.{field}")
        for field, value in integers.items():
            got = getattr(scan.scan_type if field in CONTROLS else scan, field)
            test.assertIs(type(got), int)
            test.assertEqual(got, value, f"{name}.{field}")


class IntSubclass(int):
    pass


class ValueTests(foundation.SchedulingCase):
    def test_public_surface_and_pickle(self):
        self.assertEqual([field.name for field in fields(m.ScanPerformanceReport)], list(SIDES))
        self.assertEqual({name for name in dir(m.ScanPerformanceStream) if not name.startswith("_")},
                         {"is_open", "receive", "counters", "close"})
        self.assertEqual(str(inspect.signature(m.SchedulingChannel.open_scan_performance)),
                         "(self, queue_capacity: 'int' = 16) -> 'ScanPerformanceStream'")
        self.assertEqual(str(inspect.signature(m.ScanPerformanceStream.receive)),
                         "(self, timeout_ms: 'int' = 0) -> 'ScanPerformanceReport'")
        with self.assertRaises(TypeError):
            m.ScanPerformanceStream()
        report = impl._report_from_raw(raw_report(0))
        for value, field in ((report, "commanded"), (report.commanded, "scan_id"),
                             (report.achieved.scan_type, "agile_scan")):
            with self.assertRaises(FrozenInstanceError):
                setattr(value, field, None)
        check_report(self, pickle.loads(pickle.dumps(report)), 0)
        snapshot = Counts(U64, 0, 1)
        self.assertEqual(pickle.loads(pickle.dumps(snapshot)), snapshot)
        for registration in (m.CommandReturn.NOT_SUPPORTED, None):
            error = m.ScanPerformanceOpenError(FAILED, "registration refused", 89, n.AMS_MEL_PROVIDER_FAILED,
                                               registration)
            restored = pickle.loads(pickle.dumps(error))
            self.assertIs(type(restored), type(error))
            self.assertEqual(vars(restored), vars(error))

    def test_counter_domains(self):
        for index in range(3):
            for value in (True, IntSubclass(1), -1, U64 + 1, 1.0, None):
                args = [0, 0, 0]
                args[index] = value
                self.error(INVALID, lambda: Counts(*args))


class OpenChecks:
    def open_error(self, kind, action, registration=None, status=None):
        with self.assertRaises(m.ScanPerformanceOpenError) as raised:
            action()
        error = raised.exception
        self.assertIs(error.kind, kind)
        self.assertEqual(error.native_status, status)
        self.assertIs(error.registration, registration)
        return error


class OwnerTests(OpenChecks, foundation.SchedulingCase):
    def setUp(self):
        session = self.enterContext(m.Session.open(foundation.provider(), "sched-performance-sync", ""))
        self.parent = self.enterContext(session.open_scheduling_channel(foundation.config()))

    def test_local_validation_and_preparation_leave_attempt_available(self):
        with mock.patch.object(n, PREFIX + "open", wraps=getattr(n, PREFIX + "open")) as called:
            for capacity in (True, IntSubclass(1), -1, 0, SIZE_MAX + 1, 1.0, None):
                self.open_error(INVALID, lambda: self.parent.open_scan_performance(capacity))
            for attr in ("create_string_buffer", "pointer", "byref"):
                original = MemoryError(attr)
                with mock.patch.object(c, attr, side_effect=original), self.assertRaises(MemoryError) as raised:
                    self.parent.open_scan_performance()
                self.assertIs(raised.exception, original)
            called.assert_not_called()
            with self.parent.open_scan_performance(SIZE_MAX) as stream:
                check_report(self, stream.receive(), 0)
            self.assertEqual(called.call_args.args[1], SIZE_MAX)
            self.error(INVALID, self.parent.open_scan_performance)
            called.assert_called_once()

    def test_late_preparation_rechecks_parent(self):
        byref = c.byref

        def prepare(value):
            if type(value) is c.c_size_t:
                with mock.patch.object(c, "byref", byref):
                    self.parent.close()
            return byref(value)

        with mock.patch.object(c, "byref", side_effect=prepare), mock.patch.object(n, PREFIX + "open") as called:
            self.error(INVALID, self.parent.open_scan_performance)
            called.assert_not_called()
        self.assertFalse(getattr(self.parent, "_scan_performance_attempted", False))

    def test_late_preparation_rechecks_attempt(self):
        byref = c.byref
        nested = []

        def prepare(value):
            if type(value) is c.c_size_t:
                with mock.patch.object(c, "byref", byref):
                    nested.append(self.enterContext(self.parent.open_scan_performance()))
            return byref(value)

        with mock.patch.object(c, "byref", side_effect=prepare), \
                mock.patch.object(n, PREFIX + "open", wraps=getattr(n, PREFIX + "open")) as called:
            self.error(INVALID, self.parent.open_scan_performance)
            called.assert_called_once()
        check_report(self, nested[0].receive(), 0)

    def test_unexpected_open_outputs_and_primary_error(self):
        real_open = getattr(n, PREFIX + "open")
        real_close = m.ScanPerformanceStream._close_function
        for mode in ("refusal", "contradictory", "missing", "unknown", "unpublished", "diagnostic", "exception"):
            with self.subTest(mode=mode), \
                    m.Session.open(foundation.provider(), "sched-performance-sync", "") as session, \
                    session.open_scheduling_channel(foundation.config()) as parent:
                original = KeyboardInterrupt("registration interrupted")

                def open_then_change(owner, capacity, output, registration, *args):
                    if mode == "missing":
                        c.cast(registration, c.POINTER(c.c_uint32))[0] = m.CommandReturn.SUCCESS
                        return diagnostic(args)
                    self.assertEqual(real_open(owner, capacity, output, registration, *args), n.AMS_MEL_OK)
                    c.cast(registration, c.POINTER(c.c_uint32))[0] = (
                        {"unknown": 77, "unpublished": 0xFFFFFFFF}.get(mode, m.CommandReturn.NOT_SUPPORTED))
                    if mode == "exception":
                        raise original
                    if mode == "diagnostic":
                        return diagnostic(args, n.AMS_MEL_PROVIDER_FAILED, b"\xff")
                    if mode in ("refusal", "unknown"):
                        return diagnostic(args, n.AMS_MEL_PROVIDER_FAILED, b"open status")
                    return diagnostic(args)

                def close_then_raise(*args):
                    real_close(*args)
                    raise RuntimeError("secondary cleanup failure")

                with mock.patch.object(n, PREFIX + "open", side_effect=open_then_change) as called, \
                        mock.patch.object(m.ScanPerformanceStream, "_close_function", side_effect=close_then_raise) as close:
                    if mode == "exception":
                        with self.assertRaises(KeyboardInterrupt) as raised:
                            parent.open_scan_performance()
                        self.assertIs(raised.exception, original)
                    else:
                        kind = {"refusal": FAILED, "unknown": FAILED, "diagnostic": INVALID_UTF8}.get(mode, PROTOCOL)
                        status = n.AMS_MEL_PROVIDER_FAILED if mode in ("refusal", "unknown") else None
                        registration = {"missing": m.CommandReturn.SUCCESS, "unknown": None, "unpublished": None}.get(
                            mode, m.CommandReturn.NOT_SUPPORTED)
                        self.open_error(kind, parent.open_scan_performance, registration, status)
                    self.error(INVALID, parent.open_scan_performance)
                    called.assert_called_once()
                    self.assertEqual(close.call_count, int(mode != "missing"))


class ViewTests(foundation.SchedulingCase):
    def setUp(self):
        session = self.enterContext(m.Session.open(foundation.provider(), "sched-performance-sync", ""))
        parent = self.enterContext(session.open_scheduling_channel(foundation.config()))
        self.stream = self.enterContext(parent.open_scan_performance())

    def replace_view(self, address):
        def view(_event, output, *args):
            c.cast(output, c.POINTER(VIEW))[0] = c.cast(address, VIEW)
            return diagnostic(args)
        return mock.patch.object(n, PREFIX + "event_view", side_effect=view)

    def test_exact_timeout_and_unique_owner(self):
        with mock.patch.object(n, PREFIX + "receive") as receive:
            for timeout in (True, IntSubclass(1), -1, 1 << 32, 1.0, None):
                self.error(INVALID, lambda: self.stream.receive(timeout))
            receive.assert_not_called()
        for operation in (copy.copy, copy.deepcopy, pickle.dumps):
            with self.assertRaises(TypeError):
                operation(self.stream)
        check_report(self, self.stream.receive(0xFFFFFFFF), 0)

    def test_every_bit_position_through_ctypes(self):
        # Add a negative signaling NaN to the native fixture classes. Do not
        # create the raw floats through ctypes float assignment.
        patterns = (*BITS[:-1], 0xFFF000000000CDEF)
        for index in range(len(patterns)):
            raw = raw_report(index, patterns)
            with self.replace_view(c.addressof(raw)):
                check_report(self, self.stream.receive(), index, patterns)

    def test_independent_malformed_discriminators_reject_whole_report(self):
        real_close = getattr(n, PREFIX + "event_close")
        for side in SIDES:
            for field in DISCRIMINATORS:
                raw = raw_report(0)
                setattr(getattr(raw, side), field, 0xFFFFFFFF)
                with self.subTest(side=side, field=field), self.replace_view(c.addressof(raw)), \
                        mock.patch.object(n, PREFIX + "event_close", wraps=real_close) as release:
                    self.error(PROTOCOL, self.stream.receive)
                    release.assert_called_once()
        check_report(self, self.stream.receive(), 8)

    def test_fixed_view_rejected_before_conversion(self):
        last_aligned = SIZE_MAX - (c.alignment(RAW) - 1)
        raw = RAW()
        for address in (None, c.addressof(raw) + 1, last_aligned - c.sizeof(n.IrScanParamV1)):
            with self.replace_view(address), mock.patch.object(impl, "_report_from_raw") as convert, \
                    mock.patch.object(n, PREFIX + "event_close", wraps=getattr(n, PREFIX + "event_close")) as release:
                self.error(PROTOCOL, self.stream.receive)
                convert.assert_not_called()
                release.assert_called_once()

    def test_success_releases_event_before_returning(self):
        raw = raw_report(0)
        real_close = getattr(n, PREFIX + "event_close")

        def clear_backing(*args):
            c.memset(c.addressof(raw), 0, c.sizeof(raw))
            return real_close(*args)

        with self.replace_view(c.addressof(raw)), mock.patch.object(n, PREFIX + "event_close", side_effect=clear_backing) as release:
            report = self.stream.receive()
            release.assert_called_once()
        check_report(self, report, 0)

    def test_failed_event_release_prevents_publication_and_is_not_retried(self):
        real_close = getattr(n, PREFIX + "event_close")
        for mode in ("failed", "raised", "unconsumed", "malformed-diagnostic"):
            outstanding = EVENT()

            def release(output, *args):
                if mode == "unconsumed":
                    outstanding.value = c.cast(output, c.POINTER(EVENT))[0]
                    return diagnostic(args)
                real_close(output, *args)
                if mode == "raised":
                    raise KeyboardInterrupt("release interrupted")
                return diagnostic(args, n.AMS_MEL_PROVIDER_FAILED, b"\xff" if mode == "malformed-diagnostic" else b"failed")

            with self.subTest(mode=mode), mock.patch.object(n, PREFIX + "event_close", side_effect=release) as close:
                try:
                    if mode == "raised":
                        with self.assertRaisesRegex(KeyboardInterrupt, "release interrupted"):
                            self.stream.receive()
                    else:
                        kind = {"failed": FAILED, "malformed-diagnostic": INVALID_UTF8}.get(mode, PROTOCOL)
                        self.error(kind, self.stream.receive, n.AMS_MEL_PROVIDER_FAILED if mode == "failed" else None)
                    close.assert_called_once()
                finally:
                    if outstanding.value:  # The shim provably never invoked native release.
                        real_close(c.byref(outstanding), None, 0, None)

    def test_receive_and_view_errors_release_unexpected_event(self):
        real_receive = getattr(n, PREFIX + "receive")
        real_view = getattr(n, PREFIX + "event_view")
        for suffix, real in (("receive", real_receive), ("event_view", real_view)):
            for text, kind in ((b"bad output", FAILED), (b"\xff", INVALID_UTF8)):
                def fail_after_output(*args):
                    self.assertEqual(real(*args), n.AMS_MEL_OK)
                    return diagnostic(args, n.AMS_MEL_PROVIDER_FAILED, text)

                with mock.patch.object(n, PREFIX + suffix, side_effect=fail_after_output), \
                        mock.patch.object(n, PREFIX + "event_close", wraps=getattr(n, PREFIX + "event_close")) as release:
                    self.error(kind, self.stream.receive, n.AMS_MEL_PROVIDER_FAILED if kind is FAILED else None)
                    release.assert_called_once()
        with mock.patch.object(n, PREFIX + "receive", side_effect=lambda *args: diagnostic(args)):
            self.error(PROTOCOL, self.stream.receive)
        check_report(self, self.stream.receive(), 4)

    def test_conversion_failure_keeps_primary_and_releases_event(self):
        real_close = getattr(n, PREFIX + "event_close")
        original = RuntimeError("conversion interrupted")

        def release(*args):
            real_close(*args)
            raise RuntimeError("secondary close failure")

        with mock.patch.object(n, PREFIX + "event_close", side_effect=release) as closed:
            with mock.patch.object(impl, "_report_from_raw", side_effect=original):
                with self.assertRaises(RuntimeError) as raised:
                    self.stream.receive()
                self.assertIs(raised.exception, original)
            with mock.patch.object(impl, "ScanPerformanceReport", side_effect=MemoryError):
                self.error(m.ErrorKind.INTERNAL_ERROR, self.stream.receive)
            self.assertEqual(closed.call_count, 2)
        check_report(self, self.stream.receive(), 2)

    def test_sticky_close_and_nonraising_finalization(self):
        stream = self.stream
        real_close, original = stream._close_function, KeyboardInterrupt("stream close interrupted")
        with mock.patch.object(c, "create_string_buffer", side_effect=MemoryError), self.assertRaises(MemoryError):
            stream.close()
        check_report(self, stream.receive(), 0)
        try:
            with mock.patch.object(stream, "_close_function", side_effect=original) as close:
                for action in (stream.close, stream.close, stream.receive, stream.counters, stream.__enter__):
                    with self.assertRaises(KeyboardInterrupt) as raised:
                        action()
                    self.assertIs(raised.exception, original)
                self.assertTrue(stream.is_open)
                stream.__del__()
                close.assert_called_once()
        finally:
            real_close(stream._owner_pointer, None, 0, None)
            stream._close_error = None  # Allow the test fixture's context to exit.

    def test_context_close_preserves_body_exception(self):
        real_close = self.stream._close_function

        def release(*args):
            real_close(*args)
            raise RuntimeError("secondary close failure")

        with mock.patch.object(self.stream, "_close_function", side_effect=release) as close:
            with self.assertRaisesRegex(ValueError, "body failure"), self.stream:
                raise ValueError("body failure")
            self.stream.__del__()
            close.assert_called_once()
        self.assertFalse(self.stream.is_open)


class Scenario(OpenChecks, events.Scenario):
    """Run with process-local probes and provider lifetime logs."""

    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory(prefix="py-scan-performance-"))
        self.log = Path(directory) / "events"
        self.enterContext(mock.patch.dict(os.environ, AMS_MEL_TEST_LIFETIME_LOG=str(self.log)))
        allowed = FAMILIES if self.scenario.startswith("six-") else FAMILIES[-1:]
        allowed_calls = {"ams_mel_ir_scheduling_" + suffix for _, suffix, _, _ in allowed}
        self.allowed_events = {marker for _, _, marker, _ in allowed}
        self.spies = [self.enterContext(mock.patch.object(n, name, side_effect=AssertionError(name)))
                      for name in foundation.FORBIDDEN_FFI if name not in allowed_calls]
        self.addCleanup(self.check_scope)

    def check_scope(self):
        self.assertTrue((foundation.FORBIDDEN_EVENTS - self.allowed_events).isdisjoint(self.events()), self.events())
        self.assertEqual(self.count("common_comms_registration"), int(self.scenario == "common"))
        for spy in self.spies:
            spy.assert_not_called()

    def deliver_scan(self, fixture=6, malformed=0):
        with self.pin() as library:
            send = foundation.bind(library, "mock_scheduling_performance_deliver", c.c_uint, c.c_uint)
            self.assertEqual(send(fixture, malformed), 1)

    def scan_probe(self, operation, stream=None):
        probe = foundation.bind(n._LIBRARY, "ams_mel_test_scan_performance_probe", OWNER, c.c_uint)
        return probe(None if stream is None else stream._owner, operation)

    def retired(self, family):
        wait = foundation.bind(n._LIBRARY, "ams_mel_test_completion_owner_notify",
                               c.c_uint, c.c_uint, c.c_uint64, c.POINTER(c.c_uint64))
        observed = c.c_uint64()
        self.assertEqual(wait(family, 0, 0, c.byref(observed)), 1)
        self.assertEqual(observed.value, 1)

    def scan_fidelity(self):
        with self.open("sched-performance-sync") as session, \
                session.open_scheduling_channel(foundation.config()) as parent:
            results = []
            callback_type = c.CFUNCTYPE(None)

            @callback_type
            def reenter():
                try:
                    results.append(parent.capabilities())
                except BaseException as error:
                    results.append(error)

            with self.pin() as library:
                install = foundation.bind(library, "mock_scheduling_performance_reentry", callback_type, result=None)
                install(reenter)
                try:
                    stream = parent.open_scan_performance()
                finally:
                    install(callback_type())
            with stream:
                self.assertEqual(results, [foundation.expected_capability()])
                self.assertEqual(self.count("scheduling_enabled"), 0)
                retained = [stream.receive(1000) for _ in BITS]
                self.assertEqual(stream.counters(), Counts(21, 0, 7))
                self.error(TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
        self.check_unloaded()
        for index, report in enumerate(retained):
            check_report(self, report, index)

    def scan_fifo(self):
        with self.open("sched-performance-saturate") as session, \
                session.open_scheduling_channel(foundation.config()) as parent:
            parent.enable()
            with parent.open_scan_performance(2) as stream:
                self.deliver_scan(1)
                self.deliver_scan(4)
                self.deliver_scan(2)  # Drop incoming, not the oldest report.
                for malformed in range(1, 8):
                    self.deliver_scan(malformed=malformed)
                self.assertEqual(stream.counters(), Counts(10, 1, 7))
                for index in (1, 4):
                    check_report(self, stream.receive(), index)
                self.assertEqual(self.scan_probe(0), 1)
                self.deliver_scan()
                self.assertEqual(stream.counters(), Counts(11, 1, 8))
                self.error(TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
                for operation in range(8, 16):
                    self.deliver_scan()
                    before = self.scan_probe(16)
                    self.assertEqual(self.scan_probe(operation), 1)
                    self.error(PROTOCOL, stream.receive)
                    self.assertEqual(self.scan_probe(16), before + 1)
                self.deliver_scan(7)
                self.deliver_scan(8)
                self.assertEqual(self.scan_probe(1, stream), 1)
                for _ in range(3):
                    self.deliver_scan(9)
                    self.deliver_scan(malformed=7)
                self.assertEqual(stream.counters(), Counts(U64, U64, U64))
                check_report(self, stream.receive(), 7)
                check_report(self, stream.receive(), 8)
        self.check_unloaded()

    def scan_refusal(self, suffix, registration):
        with self.open("sched-performance-" + suffix) as session, \
                session.open_scheduling_channel(foundation.config()) as parent:
            kind, status = ((m.ErrorKind.PROVIDER_EXCEPTION, n.AMS_MEL_PROVIDER_EXCEPTION) if suffix == "throw"
                            else (FAILED, n.AMS_MEL_PROVIDER_FAILED))
            error = self.open_error(kind, parent.open_scan_performance, registration, status)
            self.assertIn("ScanPerformanceReport", error.diagnostic)
            self.assertEqual(error.diagnostic_required, len(error.diagnostic.encode()) + 1)
            self.deliver_scan()  # A failed registration's retained callback is inert.
            self.open_error(INVALID, parent.open_scan_performance)
            self.assertEqual(self.count(FAMILIES[5][2]), 1)
            self.assertEqual(parent.capabilities(), foundation.expected_capability())
            parent.enable()
        self.check_unloaded()

    def inject_six(self, index, valid=True):
        if index == 5:
            self.deliver_scan(malformed=0 if valid else 5)
        else:
            self.inject_family(index, valid)

    def check_fresh(self, index, report):
        if index == 5:
            check_report(self, report, 6)
        elif index == 4:
            self.assertEqual(report, events.HIGH)
        else:
            self.assertEqual(report.command_id, (101, 103, 0x80000001, 104)[index])

    def six_close(self, first):
        with self.open("sched-both-all-events") as session, \
                session.open_scheduling_channel(foundation.config()) as parent, ExitStack() as owners:
            capacity, sent = (1, 2, 3, 4, 5, 6), (4, 4, 3, 4, 8, 2)
            order = (0, 3, 2, 1, 4, 5) if first == 5 else (5, 4, 1, 0, 3, 2)
            streams, counts, queued = {}, {}, {}
            for i in order:
                method = getattr(parent, FAMILIES[i][0])
                streams[i] = owners.enter_context(method(capacity[i]))
                self.error(INVALID, method)
                self.assertEqual([self.count(f[2]) for f in FAMILIES], [int(j in streams) for j in range(6)])
                queued[i] = min(sent[i], capacity[i])
                counts[i] = FAMILIES[i][3](sent[i], sent[i] - queued[i], 0)

            def check_counts():
                self.assertEqual({i: stream.counters() for i, stream in streams.items()},
                                 {i: counts[i] for i in streams})

            check_counts()
            for i in order:
                self.inject_six(i)
                self.inject_six(i, valid=False)
                overflow = int(queued[i] == capacity[i])
                queued[i] += 1 - overflow
                counts[i] = FAMILIES[i][3](sent[i] + 2, sent[i] - min(sent[i], capacity[i]) + overflow, 1)
                check_counts()

            streams.pop(first).close()
            self.error(INVALID, getattr(parent, FAMILIES[first][0]))
            self.inject_six(first)  # Discarding this queue leaves the other five unchanged.
            check_counts()
            initial_ids = ([0], [0, 0xFFFFFFFF], [0, 0x80000001, 0xFFFFFFFF], [0, 0xFFFFFFFF, 0x80000001, 0xFFFFFFFF])
            for i, stream in streams.items():
                reports = [stream.receive() for _ in range(queued[i])]
                if i == 5:
                    for report, fixture in zip(reports, (0, 1, 6), strict=True):
                        check_report(self, report, fixture)
                elif i == 4:
                    self.assertEqual(reports, list(events.SYNC[:queued[i]]))
                else:
                    self.assertEqual([report.command_id for report in reports], initial_ids[i])
                self.error(TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
                self.inject_six(i)
                self.check_fresh(i, stream.receive())
        self.check_unloaded()

    def six_drain(self):
        with self.open("sched-both-events-drain") as session, \
                session.open_scheduling_channel(foundation.config()) as parent, ExitStack() as owners:
            streams = [owners.enter_context(getattr(parent, method)()) for method, *_ in FAMILIES]
            self.assertEqual(streams[2].receive(15000).command_id, 0xFFFFFFFF)
            self.assertEqual(streams[4].receive(15000), events.Report(events.K.RESERVED_11, 13, 27, -19, 0xFFFFFFFF))
            check_report(self, streams[5].receive(15000), 6)
            for i in range(6):
                self.inject_six(i)
            parent.close()
            session.close()
            self.check_unloaded()
            for i, stream in enumerate(streams):
                self.check_fresh(i, stream.receive())
                self.error(STOPPED, stream.receive, n.AMS_MEL_STREAM_STOPPED)

    def scan_detach(self, deferred):
        with self.open("sched-performance-detach-fail") as session, \
                session.open_scheduling_channel(foundation.config()) as parent, \
                parent.open_scan_performance(2) as stream, ExitStack() as requests:
            if deferred:
                parent.enable()
                with parent.channel_view() as view:
                    request = requests.enter_context(closing(view.send_keepalive()))
                self.wait_probe(1, 4, 1)
                parent.close()
                self.assertEqual(self.count("channel_detached"), 0)
                self.assertEqual(self.count("channel_detach_failed"), 0)
            else:
                self.error(FAILED, parent.close, n.AMS_MEL_PROVIDER_FAILED, foundation.RETAINED)
            session.close()
            self.assertEqual(self.count("library_unloaded"), 0)
            for index in (0, 1):
                check_report(self, stream.receive(), index)
            if deferred:
                self.error(STOPPED, stream.receive, n.AMS_MEL_STREAM_STOPPED)
                self.error(TIMEOUT, lambda: request.wait(0), n.AMS_MEL_TIMEOUT)
                self.release(1)
                self.error(FAILED, lambda: request.wait(15000), n.AMS_MEL_PROVIDER_FAILED)
                request.close()
                self.retired(1)
            self.error(FAILED, stream.receive, n.AMS_MEL_PROVIDER_FAILED,
                       "Scheduling cleanup failed; ScanPerformanceReport stream failed")
            self.assertEqual(self.count("channel_detach_failed"), 1)
            with self.pin():
                pass
            if not deferred:
                parent.close()
                parent.close()
        if deferred:
            self.assertEqual(self.count("library_unloaded"), 0)
        else:
            self.check_unloaded()

    def common(self):
        with self.open("common-meta-scheduling-seven") as session, \
                session.open_scheduling_channel(foundation.config()) as parent, parent.channel_view() as view, \
                view.open_comms_metadata(8) as comms, parent.open_scan_performance() as stream:
            parent.enable()
            self.assertEqual(comms.receive(), m.CommsTestReport(71, 72))
            with closing(view.send_keepalive()) as keepalive, closing(view.submit_comms_test(foundation.HIGH)) as test:
                self.wait_probe(1, 4, 1)
                self.wait_probe(2, 4, 1)
                self.deliver_scan()
                self.assertEqual(stream.counters(), Counts(4, 0, 0))
                for index in (0, 1, 1, 6):
                    check_report(self, stream.receive(), index)
                stream.close()
                self.assertEqual(keepalive.wait(15000), foundation.KEEPALIVE_SUCCESS)
                self.assertEqual(test.wait(15000), foundation.HIGH_REPORT)
                self.assertEqual(comms.receive(), foundation.HIGH_REPORT.report)
            self.retired(1)
            self.retired(2)
        self.check_unloaded()

    def pending(self):
        with self.open("sched-performance-sync") as session, \
                session.open_scheduling_channel(foundation.config()) as parent, \
                parent.open_scan_performance() as stream, ExitStack() as requests:
            parent.enable()
            with parent.channel_view() as view:
                keepalive = requests.enter_context(closing(view.send_keepalive()))
                comms = requests.enter_context(closing(view.submit_comms_test(foundation.HIGH)))
            self.wait_probe(1, 4, 1)
            self.wait_probe(2, 4, 1)
            parent.close()
            session.close()
            self.assertEqual(self.count("channel_detached"), 0)
            for index in range(len(BITS)):
                check_report(self, stream.receive(), index)
            self.error(STOPPED, stream.receive, n.AMS_MEL_STREAM_STOPPED)
            stream.close()
            for request in (keepalive, comms):
                self.error(TIMEOUT, lambda: request.wait(0), n.AMS_MEL_TIMEOUT)
            self.release(1)
            self.assertEqual(keepalive.wait(15000), foundation.KEEPALIVE_SUCCESS)
            keepalive.close()
            self.retired(1)
            self.assertEqual(self.count("channel_detached"), 0)
            self.release(2)
            self.assertEqual(comms.wait(15000), foundation.HIGH_REPORT)
            comms.close()
            self.retired(2)
        self.check_unloaded()


CASES = {
    "fidelity": ("scan_fidelity",), "fifo": ("scan_fifo",),
    "six-close-scan": ("six_close", 5), "six-close-ack": ("six_close", 0), "six-drain": ("six_drain",),
    "retained": ("scan_detach", False), "deferred": ("scan_detach", True), "common": ("common",),
    "pending": ("pending",),
    "fail": ("scan_refusal", "fail", m.CommandReturn.FAIL),
    "not-supported": ("scan_refusal", "not-supported", m.CommandReturn.NOT_SUPPORTED),
    "not-implemented": ("scan_refusal", "not-implemented", m.CommandReturn.NOT_IMPLEMENTED),
    "bad-pointer": ("scan_refusal", "bad-pointer", m.CommandReturn.BAD_POINTER),
    "unknown": ("scan_refusal", "unknown", None), "throw": ("scan_refusal", "throw", None),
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

    def test_six_families_close_scan_or_ack_independently(self):
        self.isolated("six-close-scan", "six-close-ack")

    def test_six_queues_drain_after_parent_and_provider_close(self):
        self.isolated("six-drain")

    def test_retained_detach_retry_and_failed_deferred_cleanup(self):
        self.isolated("retained", "pending", "deferred")

    def test_inherited_communications_and_requests(self):
        self.isolated("common")

    def test_documented_example(self):
        root = Path(__file__).resolve().parents[2]
        doc = (root / "docs/py-mel-037-scheduling-scan-performance.md").read_text(encoding="utf-8")
        example = doc.split("```python\n", 1)[1].split("```", 1)[0]
        result = subprocess.run([sys.executable, "-W", "error", "-c", example], cwd=root,
                                env={**os.environ, "AMS_MEL_TEST_PROVIDER_DIR": str(foundation.provider().parent)},
                                text=True, capture_output=True, timeout=40)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.splitlines(), ["17 4026531843; 21 received, 0 dropped, 7 malformed"])


if __name__ == "__main__":
    method, *args = CASES[sys.argv[1]]
    case = Scenario()
    case.scenario = sys.argv[1]
    case.runTest = lambda: getattr(case, method)(*args)
    result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([case]))
    sys.exit(not result.wasSuccessful())
