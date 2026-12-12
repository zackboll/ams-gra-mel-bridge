"""Python ownership and protocol tests for Scheduling SchedCreatedRep."""

from contextlib import ExitStack, closing, contextmanager
import copy
import ctypes as c
import dataclasses
import inspect
import os
from pathlib import Path
import pickle
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock
import weakref

import ams_mel as m
from ams_mel import _ffi, _native as n, _scheduling_schedule_created as impl, ir
import test_ir_scheduling_foundation as foundation


PREFIX = "ams_mel_ir_scheduling_schedule_created_"
View, Activity, Span = n.IrSchedCreatedRepV1, n.IrActivityRecordV1, n.IrActivitySpanV1
EVENT, OWNER = n.IrSchedulingCreatedEventHandle, n.IrSchedulingCreatedMetadataHandle
INVALID = m.ErrorKind.INVALID_ARGUMENT
PROTOCOL = m.ErrorKind.PROTOCOL_INCONSISTENCY
FAILED = m.ErrorKind.PROVIDER_FAILED
STOPPED = m.ErrorKind.STREAM_STOPPED
TIMEOUT = m.ErrorKind.TIMEOUT
U32 = (1 << 32) - 1
I64_MIN, I64_MAX = -(1 << 63), (1 << 63) - 1
I32_MIN, I32_MAX = -(1 << 31), (1 << 31) - 1
SIZE_MAX = (1 << (c.sizeof(c.c_size_t) * 8)) - 1
POINTER_LIMIT = 1 << (c.sizeof(c.c_void_p) * 8)
POSITION_FIELDS = ("range_m", "azimuth_rad", "elevation_rad", "range_rate_mps")
MOCK_BITS = (0x8000000000000000, 0x7FF0000000000000, 0xFFF0000000000000,
             0x7FF8000000000ABC, 0x7FF0000000000DEF, 1, 0x3FF0000000000001, 0)
EXTRA_BITS = (0xBFF4000000000000, 0x7FEFFFFFFFFFFFFF, 0xFFEFFFFFFFFFFFFF,
              0x8000000000000001, 0xFFF800000000BEEF, 0x7FF800000000CAFE,
              0xFFF0000000000001, 0x4006000000000000)


def float_bits(value):
    return struct.unpack("=Q", struct.pack("=d", value))[0]


def position_bits(position):
    return tuple(float_bits(getattr(position, name)) for name in POSITION_FIELDS)


def diag(buffer, capacity, required, text=b""):
    if required:
        c.cast(required, n.SizePointer)[0] = len(text) + 1
    if buffer and capacity:
        c.memmove(buffer, text + b"\0", min(len(text) + 1, capacity))


def expect_error(test, kind, call):
    with test.assertRaises(m.MelError) as captured:
        call()
    test.assertIs(captured.exception.kind, kind)
    return captured.exception


class HostileInt(int):
    def __lt__(self, other):
        raise AssertionError("validation invoked a hostile comparison")

    __gt__ = __lt__
    __le__ = __lt__

    def __int__(self):
        raise AssertionError("validation coerced a hostile int")


class PublicAndViewTests(foundation.SchedulingCase):
    def test_public_identity_signatures_and_pickle(self):
        for name in ("RangeAzimuthElevation", "ActivityRecord", "SchedCreatedRep",
                     "ScheduleCreatedCounters", "ScheduleCreatedOpenError", "ScheduleCreatedStream"):
            cls = getattr(impl, name)
            for module in (m, ir):
                self.assertEqual(module.__all__.count(name), 1)
                self.assertIs(getattr(module, name), cls)
            self.assertEqual(cls.__module__, "ams_mel")
            self.assertIs(pickle.loads(pickle.dumps(cls)), cls)
        self.assertIs(impl.TaskKind, m.TaskKind)
        for method, parameters, result in (
                (m.SchedulingChannel.open_schedule_created, "self, queue_capacity: 'int' = 16",
                 "'ScheduleCreatedStream'"),
                (m.ScheduleCreatedStream.receive, "self, timeout_ms: 'int' = 0", "'SchedCreatedRep'"),
                (m.ScheduleCreatedStream.counters, "self", "'ScheduleCreatedCounters'"),
                (m.ScheduleCreatedStream.close, "self", "'None'")):
            self.assertEqual(str(inspect.signature(method)), f"({parameters}) -> {result}")
        position = m.RangeAzimuthElevation(1.25, -2.5, -0.0, 4.0)
        activity = m.ActivityRecord(U32, m.TaskKind.RESERVED_6, I32_MIN, position, I64_MAX)
        report = m.SchedCreatedRep(U32, 0, I64_MIN, 7, (activity, activity))
        with self.assertRaises(dataclasses.FrozenInstanceError):
            report.activities = ()
        with self.assertRaises(dataclasses.FrozenInstanceError):
            report.activities[0].position.range_m = 0.0
        for value in (position, activity, report, m.ScheduleCreatedCounters((1 << 64) - 1, 1, 2)):
            self.assertEqual(pickle.loads(pickle.dumps(value)), value)
        error = m.ScheduleCreatedOpenError(FAILED, "refusal", 8, n.AMS_MEL_PROVIDER_FAILED,
                                           m.CommandReturn.BAD_POINTER)
        restored = pickle.loads(pickle.dumps(error))
        self.assertIs(type(restored), type(error))
        self.assertEqual(vars(restored), vars(error))
        with self.assertRaises(TypeError):
            m.ScheduleCreatedStream()
        stream = m.ScheduleCreatedStream._from_owner(OWNER())
        for operation in (copy.copy, copy.deepcopy, pickle.dumps):
            with self.assertRaises(TypeError):
                operation(stream)

    def test_constructor_requires_exact_and_bounded_values(self):
        position = m.RangeAzimuthElevation(-0.0, 1.0, 2.0, 3.0)
        activity = m.ActivityRecord(U32, m.TaskKind.NO_TASK, I32_MIN, position, I64_MAX)
        report = m.SchedCreatedRep(U32, 0, I64_MIN, 7, (activity,))
        counters = m.ScheduleCreatedCounters(0, 0, 0)
        for value, name, bounds in (
                (report, "command_id", (-1, U32 + 1)), (report, "scan_id", (-1, U32 + 1)),
                (report, "activity_count", (-1, U32 + 1)), (activity, "activity_id", (-1, U32 + 1)),
                (report, "estimated_duration_ns", (I64_MIN - 1, I64_MAX + 1)),
                (activity, "duration_ns", (I64_MIN - 1, I64_MAX + 1)),
                (activity, "track_id", (I32_MIN - 1, I32_MAX + 1)),
                *((counters, f.name, (-1, 1 << 64)) for f in dataclasses.fields(counters))):
            for bad in (True, HostileInt(0), HostileInt(-1), *bounds):
                with self.subTest(field=name, bad=bad):
                    self.error(INVALID, lambda: dataclasses.replace(value, **{name: bad}))

        class TupleSubclass(tuple):
            pass

        class PositionSubclass(m.RangeAzimuthElevation):
            pass

        class ActivitySubclass(m.ActivityRecord):
            pass

        for bad in ([activity], TupleSubclass((activity,)), ((activity,),),
                    (ActivitySubclass(1, m.TaskKind.NO_TASK, 0, position, 0),)):
            self.error(INVALID, lambda: dataclasses.replace(report, activities=bad))
        for bad in (None, (0.0,) * 4, PositionSubclass(0.0, 0.0, 0.0, 0.0)):
            self.error(INVALID, lambda: dataclasses.replace(activity, position=bad))
        for bad in (0, 17, U32, False, m.TaskCompletionStatus.NO_TASK):
            self.error(INVALID, lambda: dataclasses.replace(activity, task_id=bad))
        for field in POSITION_FIELDS:
            self.error(INVALID, lambda: dataclasses.replace(position, **{field: 0}))

    @contextmanager
    def scripted(self, address, *, release_action="success"):
        stream = m.ScheduleCreatedStream._from_owner(OWNER(41))

        def receive(owner, timeout, output, *diagnostic):
            c.cast(output, c.POINTER(EVENT))[0] = EVENT(42)
            diag(*diagnostic)
            return n.AMS_MEL_OK

        def view(owner, output, *diagnostic):
            c.cast(output, c.POINTER(c.c_void_p))[0] = address
            diag(*diagnostic)
            return n.AMS_MEL_OK

        def release(output, *diagnostic):
            self.assertEqual(c.cast(output, c.POINTER(EVENT))[0], 42)
            if release_action == "raise":
                raise RuntimeError("uncertain release")
            if release_action != "retain":
                c.cast(output, c.POINTER(EVENT))[0] = EVENT()
            if release_action == "fail":
                diag(*diagnostic, b"release failed")
                return n.AMS_MEL_PROVIDER_FAILED
            diag(*diagnostic)
            return n.AMS_MEL_OK

        with mock.patch.object(n, PREFIX + "receive", side_effect=receive) as received, \
                mock.patch.object(n, PREFIX + "event_view", side_effect=view), \
                mock.patch.object(n, PREFIX + "event_close", side_effect=release) as released:
            try:
                yield stream, received, released
            finally:
                stream._owner.value = None

    @staticmethod
    def raw(bits=MOCK_BITS, count=4):
        data = (Activity * count)()
        for index, activity in enumerate(data):
            activity.activity_id = U32 - index
            activity.task_id = index % 17
            activity.track_id = -index - 123
            activity.duration_ns = -9 - index
            raw_bits = struct.pack("=4Q", *(bits[(index + f) % len(bits)] for f in range(4)))
            c.memmove(c.addressof(activity.position), raw_bits, len(raw_bits))
        return View(123, 456, -321, 0, Span(data, count)), data

    def test_actual_ctypes_binary64_bits_and_owned_storage(self):
        for patterns in (MOCK_BITS, EXTRA_BITS):
            raw, data = self.raw(patterns, count=len(patterns))
            with self.scripted(c.addressof(raw)) as (stream, _, released):
                report = stream.receive()
                released.assert_called_once()
            # Poison the former backing before comparing; not just a pointer identity check.
            c.memset(c.addressof(data), 0, c.sizeof(data))
            self.assertIs(type(report.activities), tuple)
            self.assertEqual((report.command_id, report.scan_id, report.estimated_duration_ns,
                              report.activity_count, len(report.activities)), (123, 456, -321, 0, len(patterns)))
            for i, activity in enumerate(report.activities):
                self.assertIs(type(activity), m.ActivityRecord)
                self.assertIs(type(activity.position), m.RangeAzimuthElevation)
                self.assertEqual((activity.activity_id, activity.task_id, activity.track_id, activity.duration_ns),
                                 (U32-i, m.TaskKind(i), -i-123, -9-i))
                self.assertEqual(position_bits(activity.position), tuple(patterns[(i+j) % len(patterns)]
                                                                         for j in range(4)))

    def test_empty_span_ignores_pointer_and_scalar_count(self):
        raw = View(1, 2, -3, U32, Span(c.cast(1, c.POINTER(Activity)), 0))
        with self.scripted(c.addressof(raw)) as (stream, _, released):
            self.assertEqual(stream.receive(), m.SchedCreatedRep(1, 2, -3, U32, ()))
            released.assert_called_once()

    def test_duplicate_activities_preserve_positions(self):
        raw, data = self.raw(count=5)
        data[3] = data[0]
        with self.scripted(c.addressof(raw)) as (stream, _, released):
            report = stream.receive()
            released.assert_called_once()
        self.assertEqual([record.activity_id for record in report.activities],
                         [U32, U32-1, U32-2, U32, U32-4])
        first, duplicate = report.activities[0], report.activities[3]
        self.assertEqual((first.task_id, first.track_id, position_bits(first.position), first.duration_ns),
                         (duplicate.task_id, duplicate.track_id, position_bits(duplicate.position),
                          duplicate.duration_ns))

    def test_invalid_fixed_view(self):
        for pointer, message in ((0, "NULL"), (1, "misaligned"), (POINTER_LIMIT - c.alignment(View), "overflows")):
            with self.subTest(pointer=pointer), self.scripted(pointer) as (stream, _, released):
                error = expect_error(self, PROTOCOL, stream.receive)
                self.assertIn(message, error.diagnostic)
                released.assert_called_once()

    def test_invalid_activity_span(self):
        raw, data = self.raw()
        aligned = c.addressof(data)
        for address, count, message in (
                (0, 1, "NULL"), (aligned + 1, 1, "misaligned"),
                (aligned, SIZE_MAX, "not representable"),
                (aligned, sys.maxsize // c.sizeof(Activity) + 1, "not representable"),
                (POINTER_LIMIT - c.alignment(Activity), 1, "overflows")):
            with self.subTest(address=address, count=count):
                raw.activities = Span(c.cast(address, c.POINTER(Activity)), count)
                # A separate readable misaligned fixture is used by the mutation
                # control, so it does not depend on a crash for detection.
                with self.scripted(c.addressof(raw)) as (stream, _, released):
                    error = expect_error(self, PROTOCOL, stream.receive)
                    self.assertIn(message, error.diagnostic)
                    released.assert_called_once()

    def test_misaligned_span_rejected_before_conversion(self):
        # Mutation control: the address is readable but not naturally aligned.
        # Copy a valid Task record into it so skipping validation would succeed.
        raw, data = self.raw(count=2)
        address = c.addressof(data) + 1
        c.memmove(address, c.addressof(data), c.sizeof(Activity))
        raw.activities = Span(c.cast(address, c.POINTER(Activity)), 1)
        with self.scripted(c.addressof(raw)) as (stream, _, released):
            self.error(PROTOCOL, stream.receive)
            released.assert_called_once()

    def test_unknown_nested_task_rejects_whole_report(self):
        for index in (0, 2, 4):
            for bad in (17, U32):
                with self.subTest(index=index, discriminator=bad):
                    raw, data = self.raw(count=5)
                    data[index].task_id = bad
                    with self.scripted(c.addressof(raw)) as (stream, _, released):
                        error = expect_error(self, PROTOCOL, stream.receive)
                        self.assertIn(f"unknown activity task_id {bad}", error.diagnostic)
                        released.assert_called_once()

    def test_python_tuple_allocation_and_late_conversion_failure(self):
        raw, _data = self.raw()
        convert = impl._activity_from_raw
        for fault in (MemoryError("tuple allocation"), RuntimeError("late conversion")):
            converted = []

            def copy_activity(value):
                if len(converted) == 3 and not isinstance(fault, MemoryError):
                    raise fault
                result = convert(value)
                converted.append(result)
                return result

            def allocate(values):
                tuple(values)
                raise fault  # Emulate a failed tuple allocation/final resize.

            with ExitStack() as stack:
                stream, _, released = stack.enter_context(self.scripted(c.addressof(raw), release_action="raise"))
                stack.enter_context(mock.patch.object(impl, "_activity_from_raw", side_effect=copy_activity))
                if isinstance(fault, MemoryError):
                    stack.enter_context(mock.patch.object(_ffi, "tuple", create=True, side_effect=allocate))
                    error = expect_error(self, m.ErrorKind.INTERNAL_ERROR, stream.receive)
                    self.assertIn("unable to allocate owned storage", error.diagnostic)
                    self.assertEqual(len(converted), 4)
                else:
                    with self.assertRaises(RuntimeError) as error:
                        stream.receive()
                    self.assertIs(error.exception, fault)
                    self.assertEqual(len(converted), 3)
                released.assert_called_once()

    def test_event_release_required_and_not_retried(self):
        raw, _data = self.raw()
        for action, kind in (("fail", FAILED), ("retain", PROTOCOL), ("raise", None)):
            with self.subTest(action=action), self.scripted(c.addressof(raw), release_action=action) as (s, _, release):
                if kind is None:
                    with self.assertRaisesRegex(RuntimeError, "uncertain release"):
                        s.receive()
                else:
                    self.error(kind, s.receive, n.AMS_MEL_PROVIDER_FAILED if action == "fail" else None)
                release.assert_called_once()

    def test_receive_failure_releases_unexpected_event_and_preserves_status(self):
        for event_value in (None, 42):
            def receive(owner, timeout, output, *diagnostic):
                c.cast(output, c.POINTER(EVENT))[0] = event_value
                diag(*diagnostic, b"failed receive" if event_value else b"")
                return n.AMS_MEL_PROVIDER_FAILED if event_value else n.AMS_MEL_OK

            with self.scripted(0, release_action="raise") as (stream, callback, release):
                callback.side_effect = receive
                error = expect_error(self, FAILED if event_value else PROTOCOL, stream.receive)
                self.assertEqual(release.call_count, int(event_value is not None))
                if event_value:
                    self.assertEqual((error.native_status, error.diagnostic, error.diagnostic_required),
                                     (n.AMS_MEL_PROVIDER_FAILED, "failed receive", 15))

    def test_invalid_timeout_never_dispatches(self):
        with self.scripted(0) as (stream, receive, release):
            for bad in (-1, U32 + 1, False, HostileInt(0), HostileInt(-1)):
                self.error(INVALID, lambda: stream.receive(bad))
            receive.assert_not_called()
            release.assert_not_called()


class RegistrationAndCloseTests(foundation.SchedulingCase):
    def setUp(self):
        self.parent = m.SchedulingChannel._prepare_open()
        self.parent._owner.value = 31
        self.parent._publish_open()
        self.addCleanup(setattr, self.parent._owner, "value", None)

    def open_error(self, kind, call, registration=None):
        error = expect_error(self, kind, call)
        self.assertIs(type(error), m.ScheduleCreatedOpenError)
        self.assertIs(error.registration, registration)
        return error

    def test_invalid_capacity_never_dispatches_or_consumes(self):
        with mock.patch.object(n, PREFIX + "open", side_effect=RuntimeError("invoked")) as opened:
            for bad in (0, -1, SIZE_MAX + 1, True, HostileInt(16), HostileInt(-1)):
                self.open_error(INVALID, lambda: self.parent.open_schedule_created(bad))
            opened.assert_not_called()
            with self.assertRaisesRegex(RuntimeError, "invoked"):
                self.parent.open_schedule_created(SIZE_MAX)
            self.assertEqual(opened.call_args.args[1], SIZE_MAX)
            self.open_error(INVALID, self.parent.open_schedule_created)
            opened.assert_called_once()

    def test_preparation_failure_leaves_attempt_retryable(self):
        with mock.patch.object(n, PREFIX + "open", side_effect=RuntimeError("invoked")) as opened:
            with mock.patch.object(impl, "_call_with_diagnostic", side_effect=MemoryError):
                with self.assertRaises(MemoryError):
                    self.parent.open_schedule_created()
            opened.assert_not_called()
            with self.assertRaisesRegex(RuntimeError, "invoked"):
                self.parent.open_schedule_created()
            opened.assert_called_once()

    def test_final_preparation_rechecks_parent_and_one_shot(self):
        call_with_diag = impl._call_with_diagnostic
        for attribute, update in (("_close_state", "consumed"), ("_schedule_created_attempted", True)):
            previous = getattr(self.parent, attribute, False)

            def prepare(call):
                def invoke(buffer, required):
                    setattr(self.parent, attribute, update)
                    return call(buffer, required)
                call_with_diag(invoke)

            with mock.patch.object(impl, "_call_with_diagnostic", side_effect=prepare), \
                    mock.patch.object(n, PREFIX + "open") as opened:
                self.open_error(INVALID, self.parent.open_schedule_created)
                opened.assert_not_called()
            setattr(self.parent, attribute, previous)

    def test_inconsistent_open_and_unexpected_failed_output_close_once(self):
        for owner, registration, status, kind in (
                (None, m.CommandReturn.SUCCESS, n.AMS_MEL_OK, PROTOCOL),
                (41, 77, n.AMS_MEL_OK, PROTOCOL),
                (41, m.CommandReturn.BAD_POINTER, n.AMS_MEL_PROVIDER_FAILED, FAILED)):
            with self.subTest(owner=owner, registration=registration):
                self.parent._schedule_created_attempted = False

                def opened(parent, capacity, output, result, *diagnostic):
                    c.cast(output, c.POINTER(OWNER))[0] = owner
                    c.cast(result, c.POINTER(c.c_uint32))[0] = registration
                    diag(*diagnostic, b"diagnostic")
                    return status

                with mock.patch.object(n, PREFIX + "open", side_effect=opened), \
                        mock.patch.object(m.ScheduleCreatedStream, "_close_function",
                                          side_effect=RuntimeError("cleanup")) as release:
                    expected = registration if type(registration) is m.CommandReturn else None
                    error = self.open_error(kind, self.parent.open_schedule_created, expected)
                    if status:
                        self.assertEqual((error.native_status, error.diagnostic, error.diagnostic_required),
                                         (status, "diagnostic", 11))
                    self.open_error(INVALID, self.parent.open_schedule_created)
                    self.assertEqual(release.call_count, int(owner is not None))

    def test_stream_close_uncertainty_sticky_and_finalization_not_retried(self):
        for action in ("consume-then-error", "retain-on-success", "raise"):
            with self.subTest(action=action):
                stream = m.ScheduleCreatedStream._from_owner(OWNER(41))

                def close(output, *diagnostic):
                    if action == "raise":
                        raise RuntimeError("uncertain close")
                    if action == "consume-then-error":
                        output[0] = None
                        diag(*diagnostic, b"close failed")
                        return n.AMS_MEL_PROVIDER_FAILED
                    diag(*diagnostic)
                    return n.AMS_MEL_OK

                with mock.patch.object(m.ScheduleCreatedStream, "_close_function", side_effect=close) as released:
                    with mock.patch.object(impl, "_call_with_diagnostic", side_effect=MemoryError):
                        with self.assertRaises(MemoryError):
                            stream.close()
                    released.assert_not_called()
                    with self.assertRaises((m.MelError, RuntimeError)) as original:
                        stream.close()
                    for operation in (stream.close, stream.receive, stream.counters, stream.__enter__):
                        with self.assertRaises(type(original.exception)) as repeated:
                            operation()
                        self.assertIs(repeated.exception, original.exception)
                    stream.__del__()
                    released.assert_called_once()

    def test_context_preserves_primary_error_and_finalizes_once(self):
        stream = m.ScheduleCreatedStream._from_owner(OWNER(41))
        with mock.patch.object(m.ScheduleCreatedStream, "_close_function", side_effect=MemoryError) as released:
            with self.assertRaisesRegex(RuntimeError, "body"):
                with stream:
                    raise RuntimeError("body")
            stream.__del__()
            released.assert_called_once()


FAMILIES = (
    ("open_execute_task_ack", "execute_task_ack_open", "scheduling_execute_task_ack_registration_attempted"),
    ("open_task_executing", "task_executing_open", "scheduling_task_executing_registration_attempted"),
    ("open_schedule_created", "schedule_created_open", "scheduling_sched_created_registered"),
)


class Scenario(foundation.MockScenario):
    """Each scenario gets an isolated process (provider globals and DSO lifecycle)."""

    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory(prefix="py-schedule-created-"))
        self.log = Path(directory) / "events"
        # Set once before opening any provider. Worker teardown completes before
        # this context restores the process environment.
        self.enterContext(mock.patch.dict(os.environ, AMS_MEL_TEST_LIFETIME_LOG=str(self.log)))
        allowed = {"ams_mel_ir_scheduling_" + ffi for _, ffi, _ in FAMILIES}
        self.spies = [self.enterContext(mock.patch.object(n, name, side_effect=AssertionError(name)))
                      for name in foundation.FORBIDDEN_FFI if name not in allowed]
        self.addCleanup(self.check_scope)

    def check_scope(self):
        allowed = {event for _, _, event in FAMILIES}
        self.assertTrue((foundation.FORBIDDEN_EVENTS - allowed).isdisjoint(self.events()), self.events())
        for spy in self.spies:
            spy.assert_not_called()

    def registrations(self, *expected):
        self.assertEqual(tuple(self.count(event) for _, _, event in FAMILIES), expected)

    def deliver(self, fixture):
        with self.pin() as library:
            deliver = foundation.bind(library, "mock_scheduling_created_deliver", c.c_uint)
            self.assertEqual(deliver(fixture), 1)

    def probe(self, operation, stream=None):
        probe = foundation.bind(n._LIBRARY, "ams_mel_test_schedule_created_probe", OWNER, c.c_uint)
        self.assertEqual(probe(None if stream is None else stream._owner, operation), 1)

    def check_report(self, report, fixture):
        expected = ((0, U32, I64_MAX, U32, 0), (0x80000001, 0, -1, 7, 1),
                    (U32, 0x80000002, I64_MIN, 0, 300))[fixture]
        self.assertIs(type(report), m.SchedCreatedRep)
        self.assertIs(type(report.activities), tuple)
        self.assertEqual((report.command_id, report.scan_id, report.estimated_duration_ns,
                          report.activity_count, len(report.activities)), expected)
        for i, value in enumerate(report.activities):
            self.assertIs(type(value), m.ActivityRecord)
            self.assertIs(type(value.position), m.RangeAzimuthElevation)
            self.assertEqual(value.activity_id, (U32, 0, 0x80000004)[i % 3])
            self.assertIs(value.task_id, m.TaskKind(i % 17))
            self.assertEqual(value.track_id, (I32_MIN, I32_MAX)[i % 2])
            self.assertEqual(value.duration_ns, (I64_MIN, I64_MAX)[i % 2])
            self.assertEqual(position_bits(value.position), tuple(MOCK_BITS[(i+j) % 8] for j in range(4)))
        if fixture == 2:
            self.assertEqual({entry.task_id for entry in report.activities}, set(m.TaskKind))

    def fidelity(self):
        with self.open("sched-created-sync") as session, \
                session.open_scheduling_channel(foundation.config()) as scheduling:
            self.registrations(0, 0, 0)
            with scheduling.open_schedule_created() as stream:
                self.registrations(0, 0, 1)
                self.assertEqual(self.count("scheduling_enabled"), 0)
                self.assertEqual(stream.counters(), m.ScheduleCreatedCounters(3, 0, 0))
                report_values = tuple(stream.receive(1000) for _ in range(3))
                self.error(TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
        self.check_unloaded()
        for fixture, report in enumerate(report_values):
            self.check_report(report, fixture)
        self.check_report(pickle.loads(pickle.dumps(report_values[2])), 2)

    def fifo(self):
        with self.open("sched-created-basic") as session, \
                session.open_scheduling_channel(foundation.config()) as scheduling:
            scheduling.enable()
            with scheduling.open_schedule_created(3) as stream:
                self.deliver(1)
                self.deliver(2)
                self.deliver(1)
                self.probe(0)  # A full queue must not consume the snapshot failpoint.
                for fixture in (0, 3, 4, 5):
                    self.deliver(fixture)
                self.assertEqual(stream.counters(), m.ScheduleCreatedCounters(7, 1, 3))
                first, large, duplicate = (stream.receive() for _ in range(3))
                self.check_report(first, 1)
                self.check_report(large, 2)
                self.check_report(duplicate, 1)
                self.deliver(2)  # Now consume the failpoint; publish nothing.
                self.error(TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
                self.deliver(2)
                self.check_report(stream.receive(), 2)
                self.assertEqual(stream.counters(), m.ScheduleCreatedCounters(9, 1, 4))
                self.probe(1, stream)
                for fixture in (0, 1, 2, 0, 0, 3, 4):
                    self.deliver(fixture)
                self.assertEqual(stream.counters(), m.ScheduleCreatedCounters(*([(1 << 64) - 1] * 3)))
            self.assertTrue(scheduling.is_open)
            self.error(INVALID, scheduling.open_schedule_created)
            self.registrations(0, 0, 1)
        self.check_unloaded()

    def registration(self, outcome):
        registration = {
            "not-supported": m.CommandReturn.NOT_SUPPORTED, "fail": m.CommandReturn.FAIL,
            "not-implemented": m.CommandReturn.NOT_IMPLEMENTED, "bad-pointer": m.CommandReturn.BAD_POINTER,
            "unknown": None, "throw": None,
        }[outcome]
        with self.open("sched-created-" + outcome) as session, \
                session.open_scheduling_channel(foundation.config()) as scheduling:
            kind, status = ((m.ErrorKind.PROVIDER_EXCEPTION, n.AMS_MEL_PROVIDER_EXCEPTION)
                            if outcome == "throw" else (FAILED, n.AMS_MEL_PROVIDER_FAILED))
            error = expect_error(self, kind, scheduling.open_schedule_created)
            self.assertIs(type(error), m.ScheduleCreatedOpenError)
            self.assertIs(error.registration, registration)
            self.assertEqual(error.native_status, status)
            message = {"throw": "provider exception during SchedCreatedRep registration",
                       "unknown": "unknown SchedCreatedRep registration result"}.get(
                           outcome, "provider refused SchedCreatedRep registration")
            self.assertEqual((error.diagnostic, error.diagnostic_required), (message, len(message) + 1))
            self.error(INVALID, scheduling.open_schedule_created)
            self.registrations(0, 0, 1)
        self.check_unloaded()

    def three_families(self, order, close_first):
        session = self.open("sched-both-sync")
        scheduling = session.open_scheduling_channel(foundation.config())
        self.registrations(0, 0, 0)
        with ExitStack() as streams:
            opened = {}
            for i in order:
                method = getattr(scheduling, FAMILIES[i][0])
                opened[i] = streams.enter_context(method((2, 3, 1)[i]))
                self.registrations(*(int(j in opened) for j in range(3)))
                self.error(INVALID, method)
            ack, rep, created = (opened[i] for i in range(3))
            self.assertEqual(ack.counters(), m.ExecuteTaskAckCounters(4, 2, 0))
            self.assertEqual(rep.counters(), m.TaskExecutingRepCounters(4, 1, 0))
            self.assertEqual(created.counters(), m.ScheduleCreatedCounters(3, 2, 0))
            self.deliver(3)  # invalid nested Task while the Created queue is full
            self.assertEqual(created.counters(), m.ScheduleCreatedCounters(4, 2, 1))
            self.assertEqual(ack.counters(), m.ExecuteTaskAckCounters(4, 2, 0))
            self.assertEqual(rep.counters(), m.TaskExecutingRepCounters(4, 1, 0))
            with self.pin() as library:
                ack_input = foundation.bind(library, "mock_scheduling_ack_deliver", c.c_uint32, c.c_uint32, c.c_uint)
                rep_input = foundation.bind(library, "mock_scheduling_rep_deliver",
                                            c.POINTER(n.IrTaskExecutingRepV1), c.c_uint)
                self.assertEqual(ack_input(0, 0, 1), 1)
                self.assertEqual(rep_input(c.byref(n.IrTaskExecutingRepV1(task=17)), 0), 1)
            self.assertEqual(ack.counters(), m.ExecuteTaskAckCounters(5, 2, 1))
            self.assertEqual(rep.counters(), m.TaskExecutingRepCounters(5, 1, 1))
            self.assertEqual(created.counters(), m.ScheduleCreatedCounters(4, 2, 1))
            if close_first is not None:
                opened.pop(close_first).close()
                self.error(INVALID, getattr(scheduling, FAMILIES[close_first][0]))
                self.assertTrue(scheduling.is_open)
                if close_first != 2:
                    self.check_report(created.receive(), 0)
                    self.deliver(2)
                if close_first != 0:
                    self.assertEqual(ack.receive(), m.ExecuteTaskAck(0, 0))
                    with self.pin() as library:
                        send = foundation.bind(library, "mock_scheduling_ack_deliver", c.c_uint32, c.c_uint32, c.c_uint)
                        self.assertEqual(send(91, 92, 0), 1)
                if close_first != 1:
                    self.assertEqual(rep.receive().command_id, 0)
                    with self.pin() as library:
                        send = foundation.bind(library, "mock_scheduling_rep_deliver",
                                               c.POINTER(n.IrTaskExecutingRepV1), c.c_uint)
                        self.assertEqual(send(c.byref(n.IrTaskExecutingRepV1(command_id=93)), 0), 1)
            scheduling.close()
            session.close()
            self.check_unloaded()
            for i, stream in opened.items():
                if i == 2:
                    self.check_report(stream.receive(), 0 if close_first is None else 2)
                elif i == 0:
                    if close_first is None:
                        self.assertEqual(stream.receive(), m.ExecuteTaskAck(0, 0))
                    self.assertEqual(stream.receive(), m.ExecuteTaskAck(U32, U32))
                    if close_first is not None:
                        self.assertEqual(stream.receive(), m.ExecuteTaskAck(91, 92))
                else:
                    expected = (0, U32, 0x80000001) if close_first is None else (U32, 0x80000001, 93)
                    self.assertEqual(tuple(stream.receive().command_id for _ in range(3)), expected)
                self.error(STOPPED, stream.receive, n.AMS_MEL_STREAM_STOPPED)
        self.registrations(1, 1, 1)

    def wake_and_teardown(self, park_copy):
        session = self.open("sched-created-unpin" if park_copy else "sched-created-basic")
        scheduling = session.open_scheduling_channel(foundation.config())
        if park_copy:
            self.probe(2)
        stream = scheduling.open_schedule_created()
        if park_copy:
            self.probe(3)
        result = []

        def receive():
            try:
                result.append(stream.receive(15000))
            except BaseException as error:
                result.append(error)

        receiver = threading.Thread(target=receive)
        receiver.start()
        self.probe(5)
        session.close()
        close_result = []
        closer = threading.Thread(target=lambda: close_result.append(scheduling.close()))
        closer.start()
        try:
            if park_copy:
                self.probe(6)
                self.assertTrue(closer.is_alive())
                self.assertEqual(self.count("created_producer_returned"), 0)
                self.assertEqual(self.count("library_unloaded"), 0)
            receiver.join(15)
            self.assertFalse(receiver.is_alive())
            self.assertEqual(len(result), 1)
            self.assertIsInstance(result[0], m.MelError)
            self.assertIs(result[0].kind, STOPPED)
        finally:
            if park_copy:
                self.probe(4)
            closer.join(15)
            receiver.join(15)
        self.assertEqual(close_result, [None])
        self.check_unloaded()
        if park_copy:
            self.assertEqual(self.count("created_producer_returned"), 1)
        stream.close()

    def async_receive(self):
        session = self.open("sched-created-unpin")
        scheduling = session.open_scheduling_channel(foundation.config())
        parent_ref, session_ref = weakref.ref(scheduling), weakref.ref(session)
        with scheduling.open_schedule_created(1) as stream:
            owned = stream.receive(15000)
            session.close()
            del session
            self.assertIsNone(session_ref())
            scheduling.close()
            del scheduling
            self.assertIsNone(parent_ref())
            self.error(STOPPED, stream.receive, n.AMS_MEL_STREAM_STOPPED)
        self.check_unloaded()
        self.check_report(owned, 2)

    def detach(self, deferred):
        session = self.open("sched-created-detach-fail")
        scheduling = session.open_scheduling_channel(foundation.config())
        stream = scheduling.open_schedule_created()
        request = None
        if deferred:
            scheduling.enable()
            with scheduling.channel_view() as view:
                request = view.send_keepalive()
            self.wait_probe(1, 4, 1)
            scheduling.close()
            self.assertEqual(self.count("channel_detach_failed"), 0)
        else:
            self.error(FAILED, scheduling.close, n.AMS_MEL_PROVIDER_FAILED, foundation.RETAINED)
        session.close()
        values = tuple(stream.receive() for _ in range(3))
        if deferred:
            self.error(STOPPED, stream.receive, n.AMS_MEL_STREAM_STOPPED)
            self.error(TIMEOUT, lambda: request.wait(0), n.AMS_MEL_TIMEOUT)
            self.release(1)
            self.error(FAILED, lambda: request.wait(15000), n.AMS_MEL_PROVIDER_FAILED)
            self.reclaimed(1, 1)
        self.error(FAILED, stream.receive, n.AMS_MEL_PROVIDER_FAILED,
                   "Scheduling cleanup failed; SchedCreatedRep stream failed")
        self.assertEqual(self.count("channel_detach_failed"), 1)
        with self.pin():
            pass
        if deferred:
            request.close()
        else:
            scheduling.close()  # The explicitly retained owner permits retry.
            self.check_unloaded()
        stream.close()
        self.check_report(values[2], 2)

    def common_metadata(self):
        with self.open("common-meta-scheduling-seven") as session, \
                session.open_scheduling_channel(foundation.config()) as scheduling, \
                scheduling.channel_view() as view, view.open_comms_metadata(8) as metadata:
            self.registrations(0, 0, 0)
            with scheduling.open_schedule_created(8) as stream:
                self.registrations(0, 0, 1)
                scheduling.enable()
                self.assertEqual(metadata.receive(), m.CommsTestReport(71, 72))
                for i in (0, 1, 2, 1):
                    self.check_report(stream.receive(), i)
                self.deliver(2)
                self.check_report(stream.receive(), 2)
                self.error(TIMEOUT, metadata.receive, n.AMS_MEL_TIMEOUT)
                self.assertEqual(stream.counters(), m.ScheduleCreatedCounters(5, 0, 0))
                self.assertEqual(metadata.counters(), m.CommsMetadataCounters(1, 0, 0))
        self.check_unloaded()

    def common_requests(self):
        with self.open("sched-created-sync") as session, \
                session.open_scheduling_channel(foundation.config()) as scheduling, \
                scheduling.channel_view() as view:
            scheduling.enable()
            with scheduling.open_schedule_created(8) as stream:
                with closing(view.send_keepalive()) as keepalive, \
                        closing(view.submit_comms_test(foundation.HIGH)) as comms:
                    self.wait_probe(1, 4, 1)
                    self.wait_probe(2, 4, 1)
                    self.assertEqual(self.requests(scheduling), 2)
                    self.check_report(stream.receive(), 0)
                    matching = stream.receive()
                    self.check_report(matching, 1)
                    self.assertEqual(matching.command_id, foundation.HIGH.command_id)
                    self.assertEqual(self.requests(scheduling), 2)
                    for request in (keepalive, comms):
                        self.error(TIMEOUT, lambda: request.wait(0), n.AMS_MEL_TIMEOUT)
                    self.release(1)
                    self.release(2)
                    self.assertEqual(keepalive.wait(15000), foundation.KEEPALIVE_SUCCESS)
                    self.assertEqual(comms.wait(15000), foundation.HIGH_REPORT)
                    self.reclaimed(1, 1)
                    self.reclaimed(2, 1)
                self.assertEqual(stream.counters(), m.ScheduleCreatedCounters(3, 0, 0))
        self.check_unloaded()

    def failed_enable(self):
        with self.open("sched-enable-fail") as session, \
                session.open_scheduling_channel(foundation.config()) as scheduling:
            self.error(FAILED, scheduling.enable, n.AMS_MEL_PROVIDER_FAILED)
            error = expect_error(self, INVALID, scheduling.open_schedule_created)
            self.assertIs(type(error), m.ScheduleCreatedOpenError)
            self.assertIsNone(error.registration)
            self.assertEqual(error.native_status, n.AMS_MEL_INVALID_ARGUMENT)
            self.error(INVALID, scheduling.open_schedule_created)
            self.registrations(0, 0, 0)
        self.check_unloaded()


CASES = {
    "fidelity": ("fidelity",), "fifo": ("fifo",), "failed-enable": ("failed_enable",),
    "three-forward": ("three_families", (0, 1, 2), None), "three-reverse": ("three_families", (2, 1, 0), None),
    **{f"close-family-{i}": ("three_families", (1, 2, 0), i) for i in range(3)},
    "wake": ("wake_and_teardown", False), "admitted-copy": ("wake_and_teardown", True),
    "async-receive": ("async_receive",),
    "retained-detach": ("detach", False), "deferred-detach": ("detach", True),
    "common-metadata": ("common_metadata",), "common-requests": ("common_requests",),
    **{f"register-{result}": ("registration", result) for result in
       ("not-supported", "fail", "not-implemented", "bad-pointer", "unknown", "throw")},
}


class CompiledMockTests(unittest.TestCase):
    def isolated(self, *cases):
        for case in cases:
            with self.subTest(case=case):
                result = subprocess.run([sys.executable, "-W", "error", __file__, case],
                                        capture_output=True, text=True, timeout=60)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_fidelity_after_native_release_and_provider_unload(self):
        self.isolated("fidelity")

    def test_fifo_malformed_allocation_recovery_and_saturation(self):
        self.isolated("fifo")

    def test_registration_results_and_one_shot(self):
        self.isolated("failed-enable", *(key for key in CASES if key.startswith("register-")))

    def test_three_independent_registration_states_and_drain(self):
        self.isolated("three-forward", "three-reverse")

    def test_each_stream_closes_independently(self):
        self.isolated(*(f"close-family-{i}" for i in range(3)))

    def test_blocked_receive_and_admitted_copy_teardown(self):
        self.isolated("wake", "admitted-copy", "async-receive")

    def test_retained_and_deferred_detach(self):
        self.isolated("retained-detach", "deferred-detach")

    def test_requests_and_comms_metadata_independence(self):
        self.isolated("common-metadata", "common-requests")

    def test_documented_example(self):
        source = Path(__file__).resolve().parents[2] / "docs/py-mel-034-scheduling-schedule-created.md"
        example = source.read_text(encoding="utf-8").split("```python\n", 1)[1].split("```", 1)[0]
        provider = foundation.provider()
        result = subprocess.run([sys.executable, "-W", "error", "-c", example],
                                env={**os.environ, "AMS_MEL_TEST_PROVIDER_DIR": str(provider.parent)},
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("scalar count 0, vector length 300", result.stdout)


if __name__ == "__main__":
    method, *args = CASES[sys.argv[1]]
    case = Scenario()
    case.runTest = lambda: getattr(case, method)(*args)
    result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([case]))
    sys.exit(not result.wasSuccessful())
