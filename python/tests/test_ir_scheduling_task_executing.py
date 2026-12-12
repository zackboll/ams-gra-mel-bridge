"""PY-MEL-033: Scheduling TaskExecutingRep reception, hostile FFI and isolated lifetimes.

In-process tests use the compiled mock and inject faults only at the private
ctypes boundary; every dereferenced address and released handle has native
provenance. Provider globals, unload, probes and teardown barriers are only
asserted in fresh child processes.
"""

from contextlib import closing, contextmanager
import copy
import ctypes as c
import dataclasses
import gc
import inspect
import os
from pathlib import Path
import pickle
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock
import weakref

import ams_mel as m
from ams_mel import _native as n, _scheduling_task_executing as impl
from test_common_channel import HIGH, HIGH_REPORT, KEEPALIVE_SUCCESS, assert_owned_graph
from test_ir_health import provider
import test_ir_scheduling_foundation as foundation
from test_ir_scheduling_execute_task_ack import SUBCLASS_VALUES, Benign, Forged, error, write_diagnostic


P = "ams_mel_ir_scheduling_task_executing_"
OPEN, RECEIVE, COUNTERS = P + "open", P + "receive", P + "get_counters"
CLOSE, VIEW, RELEASE = P + "close", P + "event_view", P + "event_close"
ACK_OPEN = "ams_mel_ir_scheduling_execute_task_ack_open"
RAW = n.IrTaskExecutingRepV1
U32 = 0xFFFFFFFF
I32_MIN, I32_MAX = -(1 << 31), (1 << 31) - 1
I64_MIN, I64_MAX = -(1 << 63), (1 << 63) - 1
Rep, Counters = m.TaskExecutingRep, m.TaskExecutingRepCounters
Task, Status = m.TaskKind, m.TaskCompletionStatus
Ack, AckCounters = m.ExecuteTaskAck, m.ExecuteTaskAckCounters
FIELDS = tuple(field.name for field in dataclasses.fields(Rep))
INVALID = m.ErrorKind.INVALID_ARGUMENT
PROTOCOL = m.ErrorKind.PROTOCOL_INCONSISTENCY
FAILED = m.ErrorKind.PROVIDER_FAILED
TIMEOUT = m.ErrorKind.TIMEOUT
STOPPED = m.ErrorKind.STREAM_STOPPED
NOT_ELIGIBLE = "Scheduling owner is not eligible or TaskExecutingRep was already attempted"
OWNER_FAILED = "Scheduling channel cleanup failed; TaskExecutingRep owner failed"
REGISTERED = "scheduling_task_executing_registration_attempted"
ACK_REGISTERED = "scheduling_execute_task_ack_registration_attempted"

# Pinned upstream Task and TaskCompStatus, in declaration order.
TASKS = (("NO_TASK", 0), ("ABORT_TASK", 1), ("IRST_CAMERA_CALIBRATION", 2), ("CAMERA_CALIBRATION", 3),
         ("IRST_BORESIGHT", 4), ("IDLE", 5), ("IRST_SCAN", 6), ("IRST_POSITION", 7),
         ("IRST_SINGLE_TARGET_TRACK", 8), ("IRST_MULTIPLE_TARGET_TRACK", 9), ("IRST_UPDATE", 10),
         *(("RESERVED_%d" % index, 10 + index) for index in range(1, 7)))
STATUSES = (("NO_TASK", 0), ("COMPLETE", 1), ("TIMEOUT", 2), ("ABORT", 3), ("SKIPPED", 4))
BAD_TASKS = (17, 18, 0x80000000, U32)  # 17 is the NumTaskTypes count sentinel.
BAD_STATUSES = (5, 99, 0x80000000, U32)


def rep(*values):
    """A report from ten raw values in upstream getter order."""
    command, activity, request, task, duration, track, previous_activity, previous_request, \
        previous_task, status = values
    return Rep(command, activity, request, Task(task), duration, track, previous_activity,
               previous_request, Task(previous_task), Status(status))


def raw_of(value):
    return RAW(*(int(getattr(value, name)) for name in FIELDS))


def valid(tag):
    """Every field distinct and in range; mirrors the C contract's template."""
    return rep(tag, tag ^ 0x01010101, tag ^ 0x80000000, 8, tag * -1000, (tag & 0x7FFF) - 0x4000,
               ~tag & U32, tag ^ 0x00FF00FF, 6, 2)


# The mock provider's synchronous registration delivery (rep_sync).
SYNC = (rep(0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
        rep(U32, 0x80000000, 0x7FFFFFFF, 10, I64_MAX, I32_MAX, 0xFFFFFFFE, 0x80000001, 16, 4),
        rep(0x80000001, 0xFFFFFFFE, 0, 6, I64_MIN, I32_MIN, 1, U32, 11, 1),
        rep(7, 8, 9, 3, -1, -1, 10, 11, 2, 3))
ACK_SYNC = (Ack(0, 0), Ack(U32, U32), Ack(0x80000000, 0x80000001), Ack(7, 0xFFFFFFF0))


def open_error(test, kind, operation, status=None, message=None, registration=None):
    failure = error(test, kind, operation, status, message)
    test.assertIs(type(failure), m.TaskExecutingRepOpenError)
    test.assertIs(failure.registration, registration)
    return failure


@contextmanager
def scheduling_for(scenario="sched-rep-sync"):
    with m.Session.open(provider(), scenario, "") as session:
        with session.open_scheduling_channel(foundation.config()) as scheduling:
            yield session, scheduling


@contextmanager
def owners(scenario="sched-rep-sync", capacity=16):
    with scheduling_for(scenario) as (session, scheduling):
        with scheduling.open_task_executing(capacity) as stream:
            yield session, scheduling, stream


@contextmanager
def inject_view(pointer):
    def view(event, output, diagnostic, capacity, required):
        c.cast(output, c.POINTER(c.POINTER(RAW)))[0] = pointer
        write_diagnostic(diagnostic, capacity, required)
        return n.AMS_MEL_OK
    with mock.patch.object(n, VIEW, side_effect=view):
        yield


class SurfaceTests(unittest.TestCase):
    def test_public_signatures_identity_and_frozen_values(self):
        signatures = {
            m.SchedulingChannel.open_task_executing:
                "(self, queue_capacity: 'int' = 16) -> 'TaskExecutingRepStream'",
            m.TaskExecutingRepStream.receive: "(self, timeout_ms: 'int' = 0) -> 'TaskExecutingRep'",
            m.TaskExecutingRepStream.counters: "(self) -> 'TaskExecutingRepCounters'",
            m.TaskExecutingRepStream.close: "(self) -> 'None'",
            Rep: "(command_id: 'int', activity_id: 'int', request_id: 'int', task: 'TaskKind', "
                 "estimated_duration_ns: 'int', track_id: 'int', previous_activity_id: 'int', "
                 "previous_request_id: 'int', previous_task: 'TaskKind', "
                 "previous_task_status: 'TaskCompletionStatus') -> None",
            Counters: "(events_received: 'int', events_dropped_queue_full: 'int', "
                      "malformed_or_unsupported: 'int') -> None",
        }
        for function, signature in signatures.items():
            self.assertEqual(str(inspect.signature(function)), signature)
        for cls in (Task, Status, Rep, Counters, m.TaskExecutingRepOpenError, m.TaskExecutingRepStream):
            self.assertIs(getattr(impl, cls.__name__), cls)
            self.assertIs(getattr(m.ir, cls.__name__), cls)
            self.assertEqual(cls.__module__, "ams_mel")
            self.assertIs(pickle.loads(pickle.dumps(cls)), cls)
        self.assertEqual({name for name in dir(m.TaskExecutingRepStream) if not name.startswith("_")},
                         {"is_open", "receive", "counters", "close"})
        self.assertIsInstance(inspect.getattr_static(m.TaskExecutingRepStream, "is_open"), property)
        with self.assertRaises(TypeError):
            m.TaskExecutingRepStream()
        self.assertEqual(FIELDS, ("command_id", "activity_id", "request_id", "task", "estimated_duration_ns",
                                  "track_id", "previous_activity_id", "previous_request_id",
                                  "previous_task", "previous_task_status"))
        self.assertEqual(FIELDS, tuple(name for name, _ in RAW._fields_))  # Same order as the C record.
        for value in (*SYNC, Counters((1 << 64) - 1, 0, 1)):
            restored = pickle.loads(pickle.dumps(value))
            self.assertEqual(restored, value)
            self.assertIs(type(restored), type(value))
            assert_owned_graph(self, value)
            with self.assertRaises(dataclasses.FrozenInstanceError):
                setattr(value, dataclasses.fields(value)[0].name, 1)

    def test_enumerations_match_pinned_upstream_exactly(self):
        self.assertEqual([(member.name, member.value) for member in Task], list(TASKS))
        self.assertEqual([(member.name, member.value) for member in Status], list(STATUSES))
        natives = ("NO_TASK", "ABORT_TASK", "IRST_CAM_CAL", "CAM_CAL", "IRST_BORESIGHT", "IDLE", "IRST_SCAN",
                   "IRST_POSITION", "IRST_STT", "IRST_MTT", "IRST_UPDATE",
                   *("RESERVED_%d" % index for index in range(1, 7)))
        self.assertEqual([getattr(n, "AMS_MEL_IR_TASK_" + name) for name in natives], [v for _, v in TASKS])
        self.assertEqual([getattr(n, "AMS_MEL_IR_TASK_COMP_STATUS_" + name) for name, _ in STATUSES],
                         [v for _, v in STATUSES])
        for value in (*BAD_TASKS, -1):
            with self.assertRaises(ValueError):
                Task(value)
        for value in (*BAD_STATUSES, -1):
            with self.assertRaises(ValueError):
                Status(value)
        # Separate types: a status is never a task kind, even with an equal value.
        self.assertIsNot(Task, Status)
        self.assertFalse(issubclass(Status, Task) or issubclass(Task, Status))
        for name in ("TaskKind", "TaskCompletionStatus"):
            self.assertEqual(m.__all__.count(name), 1)
        for member in (*Task, *Status):
            self.assertIs(pickle.loads(pickle.dumps(member)), member)

    def test_reuses_no_duplicate_public_task_representation(self):
        # TaskKind and TaskCompletionStatus are the only public Task-valued enums.
        import enum
        task_like = sorted(name for name in m.__all__ if isinstance(getattr(m, name), type)
                           and issubclass(getattr(m, name), enum.Enum)
                           and {member.name for member in getattr(m, name)} & {"IRST_SCAN", "SKIPPED"})
        self.assertEqual(task_like, ["TaskCompletionStatus", "TaskKind"])

    def test_open_error_carries_exact_return_and_is_mel_error(self):
        failure = m.TaskExecutingRepOpenError(FAILED, "x", 2, n.AMS_MEL_PROVIDER_FAILED,
                                              m.CommandReturn.BAD_POINTER)
        self.assertIsInstance(failure, m.MelError)
        self.assertNotIsInstance(failure, m.ExecuteTaskAckOpenError)
        self.assertEqual((failure.kind, failure.diagnostic, failure.diagnostic_required,
                          failure.native_status, failure.registration),
                         (FAILED, "x", 2, n.AMS_MEL_PROVIDER_FAILED, m.CommandReturn.BAD_POINTER))
        self.assertIsNone(m.TaskExecutingRepOpenError(INVALID, "y").registration)


class ValueValidationTests(unittest.TestCase):
    def test_full_width_extrema_are_valid_and_fields_independent(self):
        extremes = rep(U32, 0, 0x80000000, 16, I64_MIN, I32_MIN, 0, U32, 11, 4)
        self.assertEqual(rep(*(int(getattr(extremes, name)) for name in FIELDS)), extremes)
        self.assertEqual(rep(0, 0, 0, 0, I64_MAX, I32_MAX, 0, 0, 0, 0).estimated_duration_ns, I64_MAX)
        self.assertEqual(rep(0, 0, 0, 0, -1, -1, 0, 0, 0, 0).track_id, -1)
        # Swapping any two equal-typed fields is observable.
        base = valid(0x1234)
        for left, right in (("command_id", "request_id"), ("activity_id", "previous_activity_id"),
                            ("request_id", "previous_request_id"), ("task", "previous_task")):
            swapped = dataclasses.replace(base, **{left: getattr(base, right), right: getattr(base, left)})
            self.assertNotEqual(swapped, base, (left, right))

    def test_integer_fields_reject_out_of_range_bool_and_non_int(self):
        ranges = {"command_id": (-1, U32 + 1), "activity_id": (-1, U32 + 1), "request_id": (-1, U32 + 1),
                  "estimated_duration_ns": (I64_MIN - 1, I64_MAX + 1), "track_id": (I32_MIN - 1, I32_MAX + 1),
                  "previous_activity_id": (-1, U32 + 1), "previous_request_id": (-1, U32 + 1)}
        base = valid(5)
        for name, bad_values in ranges.items():
            for bad in (*bad_values, True, False, 1.0, None, "1", *SUBCLASS_VALUES):
                with self.subTest(field=name, value=repr(bad)):
                    error(self, INVALID, lambda: dataclasses.replace(base, **{name: bad}))

    def test_enum_fields_require_the_canonical_enumeration_type(self):
        base = valid(5)
        wrong = {"task": (6, Status.TIMEOUT, m.CommandReturn.FAIL, True, None, "IRST_SCAN"),
                 "previous_task": (6, Status.TIMEOUT, Benign(6), None),
                 "previous_task_status": (2, Task.ABORT_TASK, m.CommandReturn.FAIL, Benign(2), None)}
        for name, values in wrong.items():
            for bad in values:
                with self.subTest(field=name, value=repr(bad)):
                    error(self, INVALID, lambda: dataclasses.replace(base, **{name: bad}))
        for name, value in TASKS:
            self.assertIs(dataclasses.replace(base, task=Task[name]).task, Task(value))
            self.assertIs(dataclasses.replace(base, previous_task=Task[name]).previous_task, Task(value))
        for name, value in STATUSES:
            self.assertIs(dataclasses.replace(base, previous_task_status=Status[name]).previous_task_status,
                          Status(value))


class HostileIntegerTests(unittest.TestCase):
    def test_forged_values_would_wrap_at_the_ctypes_boundary(self):
        self.assertEqual(c.c_size_t(Forged(-1)).value, (1 << (8 * c.sizeof(c.c_size_t))) - 1)
        self.assertEqual(c.c_uint32(Forged(1 << 32)).value, 0)

    def test_integer_subclass_capacity_refused_without_native_call_or_one_shot(self):
        with scheduling_for() as (_, scheduling):
            with mock.patch.object(n, OPEN) as opened:
                for value in SUBCLASS_VALUES:
                    with self.subTest(value=repr(value)):
                        open_error(self, INVALID, lambda: scheduling.open_task_executing(value),
                                   message="queue_capacity must be an exact int")
                opened.assert_not_called()
            self.assertFalse(getattr(scheduling, "_task_executing_attempted", False))
            with mock.patch.object(n, OPEN, wraps=getattr(n, OPEN)) as opened:
                with scheduling.open_task_executing(8) as stream:
                    self.assertIs(type(opened.call_args.args[1]), int)
                    self.assertEqual(opened.call_args.args[1], 8)
                    self.assertEqual(stream.receive(), SYNC[0])

    def test_integer_subclass_timeout_refused_before_native_receive(self):
        with owners() as (_, _, stream):
            with mock.patch.object(n, RECEIVE) as receive:
                for value in SUBCLASS_VALUES:
                    with self.subTest(value=repr(value)):
                        error(self, INVALID, lambda: stream.receive(value),
                              message="timeout_ms must be an exact int")
                receive.assert_not_called()
            self.assertEqual(tuple(stream.receive() for _ in SYNC), SYNC)  # Nothing consumed.

    def test_one_shot_and_parent_rechecked_after_final_preparation(self):
        for case in ("parent-closed", "attempt-marked"):
            with self.subTest(case=case), scheduling_for() as (_, scheduling):
                real = impl._call_with_diagnostic

                def prepare_then_interfere(call):
                    # Runs after the stream, slots and registration pointer exist,
                    # immediately before register() is dispatched.
                    if case == "parent-closed":
                        scheduling.close()
                    else:
                        scheduling._task_executing_attempted = True
                    return real(call)
                close = mock.Mock(wraps=getattr(n, CLOSE))
                with mock.patch.object(impl, "_call_with_diagnostic", side_effect=prepare_then_interfere), \
                        mock.patch.object(n, OPEN) as opened, \
                        mock.patch.object(m.TaskExecutingRepStream, "_close_function", staticmethod(close)):
                    open_error(self, INVALID, scheduling.open_task_executing)
                    opened.assert_not_called()
                    gc.collect()
                    close.assert_not_called()  # No owner was ever published.

    def test_execute_task_ack_attempt_never_consumes_this_one_shot(self):
        # Each attempt marks only its own family, in both directions.
        with scheduling_for("sched-both-basic") as (_, scheduling):
            with scheduling.open_task_executing(2) as stream:
                self.assertTrue(stream.is_open)
            self.assertTrue(scheduling._task_executing_attempted)
            self.assertFalse(getattr(scheduling, "_execute_task_ack_attempted", False))
            with scheduling.open_execute_task_ack(2) as stream:
                self.assertTrue(stream.is_open)
        with scheduling_for("sched-both-basic") as (_, scheduling):
            with scheduling.open_execute_task_ack(2) as stream:
                self.assertTrue(stream.is_open)
            self.assertFalse(getattr(scheduling, "_task_executing_attempted", False))
            scheduling._execute_task_ack_attempted = True  # Even a forged sibling mark is ignored.
            with scheduling.open_task_executing(2) as stream:
                self.assertTrue(stream.is_open)


class ReceptionTests(unittest.TestCase):
    def test_sync_registration_values_fifo_and_release_before_publication(self):
        with owners() as (_, scheduling, stream):
            self.assertEqual(stream.counters(), Counters(4, 0, 0))
            with mock.patch.object(n, RELEASE, wraps=getattr(n, RELEASE)) as release:
                values = tuple(stream.receive() for _ in SYNC)
                self.assertEqual(release.call_count, 4)
                self.assertTrue(all(not call.args[0]._obj.value for call in release.call_args_list))
            self.assertEqual(values, SYNC)
            for value in values:
                self.assertIs(type(value), Rep)
                for name in FIELDS:
                    self.assertIs(type(getattr(value, name)),
                                  Task if name in ("task", "previous_task") else
                                  Status if name == "previous_task_status" else int)
                assert_owned_graph(self, value)
            error(self, TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
            error(self, TIMEOUT, lambda: stream.receive(1), n.AMS_MEL_TIMEOUT)
            self.assertEqual(stream.counters(), Counters(4, 0, 0))
            self.assertTrue(scheduling.is_open)

    def test_open_does_not_enable_and_unique_owner_cannot_be_copied(self):
        with owners() as (_, scheduling, stream):
            for operation in (copy.copy, copy.deepcopy, pickle.dumps):
                with self.assertRaises(TypeError):
                    operation(stream)
            self.assertTrue(stream.is_open)
            self.assertNotIn(scheduling, vars(stream).values())
            scheduling.enable()  # Still Attached until this explicit call.
            self.assertEqual(stream.receive(), SYNC[0])

    def test_invalid_capacity_does_not_consume_one_shot_or_call_native(self):
        with scheduling_for() as (_, scheduling):
            with mock.patch.object(n, OPEN) as opened:
                for capacity in (0, -1, 1 << (8 * c.sizeof(c.c_size_t)), True, 1.5, None, "1"):
                    with self.subTest(capacity=capacity):
                        open_error(self, INVALID, lambda: scheduling.open_task_executing(capacity))
                opened.assert_not_called()
            with scheduling.open_task_executing(c.c_size_t(-1).value) as stream:
                self.assertEqual(stream.receive(), SYNC[0])
            with mock.patch.object(n, OPEN) as opened:
                open_error(self, INVALID, scheduling.open_task_executing,
                           message="TaskExecutingRep registration is one-shot")
                opened.assert_not_called()

    def test_closed_parent_refused_without_native_call(self):
        with scheduling_for() as (_, scheduling):
            scheduling.close()
            with mock.patch.object(n, OPEN) as opened:
                open_error(self, INVALID, scheduling.open_task_executing)
                opened.assert_not_called()

    def test_timeout_validation_and_exact_uint32_forwarding(self):
        with owners() as (_, _, stream):
            with mock.patch.object(n, RECEIVE) as receive:
                for timeout in (-1, 1 << 32, True, 1.5, None, "0"):
                    error(self, INVALID, lambda: stream.receive(timeout))
                receive.assert_not_called()
            with mock.patch.object(n, RECEIVE, wraps=getattr(n, RECEIVE)) as receive:
                for timeout in (0, 1, U32):
                    stream.receive(timeout)
                    self.assertEqual(receive.call_args.args[1], timeout)
                self.assertEqual(receive.call_count, 3)

    def test_full_width_counters_and_native_failure(self):
        with owners() as (_, _, stream):
            native = getattr(n, COUNTERS)

            def counters(owner, output, *args):
                native(owner, output, *args)
                raw = c.cast(output, c.POINTER(n.IrC2MetadataCountersV1)).contents
                raw.events_received, raw.events_dropped_queue_full, raw.malformed_or_unsupported = (
                    (1 << 64) - 1, (1 << 63) + 1, (1 << 63) - 1)
                return n.AMS_MEL_OK
            with mock.patch.object(n, COUNTERS, side_effect=counters):
                self.assertEqual(stream.counters(),
                                 Counters((1 << 64) - 1, (1 << 63) + 1, (1 << 63) - 1))

            def failed(*args):
                native(*args)
                return n.AMS_MEL_INTERNAL_ERROR
            with mock.patch.object(n, COUNTERS, side_effect=failed):
                error(self, m.ErrorKind.INTERNAL_ERROR, stream.counters, n.AMS_MEL_INTERNAL_ERROR)
            self.assertEqual(stream.counters(), Counters(4, 0, 0))

    def test_every_field_and_enum_copied_without_borrowed_storage(self):
        cases = [SYNC[1], SYNC[2], rep(U32, U32, U32, 0, 0, 0, U32, U32, 0, 0),
                 rep(0x80000000, 0x00010000, 0x0000FFFF, 1, -1, I32_MIN, 0x7FFFFFFF, 0x80000000, 2, 3)]
        # Every Task value in both positions (opposite orders) and every status.
        for index, (_, value) in enumerate(TASKS):
            cases.append(rep(index, 100 + index, 200 + index, value, -index, -index, 300 + index,
                             400 + index, 16 - value, STATUSES[index % 5][1]))
        for expected in cases:
            raw = raw_of(expected)
            with self.subTest(expected=expected), owners() as (_, _, stream), inject_view(c.pointer(raw)):
                copied = stream.receive()
            c.memset(c.byref(raw), 0x5A, c.sizeof(raw))
            self.assertEqual(copied, expected)
            self.assertIs(copied.task, expected.task)
            self.assertIs(copied.previous_task_status, expected.previous_task_status)

    def test_unknown_enum_values_are_protocol_errors_released_once_with_nothing_published(self):
        cases = [("task", bad) for bad in BAD_TASKS] + [("previous_task", bad) for bad in BAD_TASKS] + \
            [("previous_task_status", bad) for bad in BAD_STATUSES]
        for field, bad in cases:
            raw = raw_of(valid(0x33))
            setattr(raw, field, bad)
            with self.subTest(field=field, value=bad), owners() as (_, _, stream):
                with inject_view(c.pointer(raw)), \
                        mock.patch.object(n, RELEASE, wraps=getattr(n, RELEASE)) as release, \
                        mock.patch.object(impl, "TaskExecutingRep", wraps=Rep) as published:
                    failure = error(self, PROTOCOL, stream.receive)
                    self.assertIn(field, failure.diagnostic)
                    self.assertIn(str(bad), failure.diagnostic)
                    self.assertEqual(release.call_count, 1)
                    self.assertFalse(release.call_args.args[0]._obj.value)
                    published.assert_not_called()  # No partial report was constructed.
                # The malformed view consumed exactly one queued event.
                self.assertEqual(tuple(stream.receive() for _ in SYNC[1:]), SYNC[1:])
                error(self, TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)


class HostileFFITests(unittest.TestCase):
    def test_null_misaligned_and_overflowing_event_views_release_once(self):
        backing = c.create_string_buffer(c.sizeof(RAW) + c.alignment(RAW))
        end = (1 << (8 * c.sizeof(c.c_void_p))) - c.alignment(RAW)
        self.assertEqual(c.alignment(RAW), 8)
        for address in (None, c.addressof(backing) + 1, c.addressof(backing) + 4, end):
            with self.subTest(address=address), owners() as (_, _, stream), \
                    inject_view(c.cast(address, c.POINTER(RAW))), \
                    mock.patch.object(n, RELEASE, wraps=getattr(n, RELEASE)) as release, \
                    mock.patch.object(impl, "_report_from_raw") as convert:
                error(self, PROTOCOL, stream.receive)
                self.assertEqual(release.call_count, 1)
                self.assertFalse(release.call_args.args[0]._obj.value)
                convert.assert_not_called()  # Never dereferenced.

    def test_event_view_failure_status_preserved_and_released_once(self):
        for status in (n.AMS_MEL_PROVIDER_FAILED, n.AMS_MEL_INVALID_ARGUMENT, 0x7FFF):
            with self.subTest(status=status), owners() as (_, _, stream):
                native = getattr(n, VIEW)

                def view(*args):
                    native(*args)
                    return status
                with mock.patch.object(n, VIEW, side_effect=view), \
                        mock.patch.object(n, RELEASE, wraps=getattr(n, RELEASE)) as release:
                    kind = {n.AMS_MEL_PROVIDER_FAILED: FAILED, n.AMS_MEL_INVALID_ARGUMENT: INVALID}.get(
                        status, m.ErrorKind.UNKNOWN)
                    error(self, kind, stream.receive, status)
                    self.assertEqual(release.call_count, 1)
                self.assertEqual(stream.receive(), SYNC[1])

    def test_missing_event_failed_receive_and_malformed_diagnostics(self):
        for case in ("null", "failure", "throw", "zero", "oversized", "utf8", "unterminated",
                     "embedded", "message"):
            with self.subTest(case=case), owners() as (_, _, stream):
                native = getattr(n, RECEIVE)

                def receive(owner, timeout, output, diag, capacity, required):
                    status = native(owner, timeout, output, diag, capacity, required)
                    if case == "null":
                        getattr(n, RELEASE)(output, None, 0, None)
                    elif case == "failure":
                        return n.AMS_MEL_PROVIDER_EXCEPTION
                    elif case == "throw":
                        raise RuntimeError("native invocation uncertainty")
                    elif case in ("zero", "oversized"):
                        c.cast(required, c.POINTER(c.c_size_t))[0] = 0 if case == "zero" else capacity + 1
                    elif case == "unterminated":
                        c.memset(diag, ord("x"), capacity)
                    else:
                        write_diagnostic(diag, capacity, required, b"\xff" if case == "utf8" else
                                         b"a\0b" if case == "embedded" else b"x")
                    return status
                with mock.patch.object(n, RECEIVE, side_effect=receive) as received, \
                        mock.patch.object(n, RELEASE, wraps=getattr(n, RELEASE)) as release:
                    if case == "throw":
                        with self.assertRaisesRegex(RuntimeError, "native invocation uncertainty"):
                            stream.receive()
                    else:
                        kind = (m.ErrorKind.PROVIDER_EXCEPTION if case == "failure" else
                                m.ErrorKind.INVALID_UTF8 if case == "utf8" else PROTOCOL)
                        error(self, kind, stream.receive,
                              n.AMS_MEL_PROVIDER_EXCEPTION if case == "failure" else None)
                    self.assertEqual(received.call_count, 1)
                    # The genuine dequeued event is released exactly once, by
                    # the injector for "null" and by the stream otherwise.
                    self.assertEqual(release.call_count, 1)

    def test_conversion_and_primary_exception_preserved_over_cleanup_failure(self):
        for original in (MemoryError("snapshot"), KeyboardInterrupt("conversion")):
            with self.subTest(original=type(original)), owners() as (_, _, stream):
                native = getattr(n, RELEASE)

                def release(*args):
                    native(*args)
                    raise RuntimeError("secondary cleanup failure")
                with mock.patch.object(impl, "_report_from_raw", side_effect=original), \
                        mock.patch.object(n, RELEASE, side_effect=release) as released:
                    with self.assertRaises(type(original)) as caught:
                        stream.receive()
                    self.assertIs(caught.exception, original)
                    self.assertEqual(released.call_count, 1)
                self.assertEqual(stream.receive(), SYNC[1])

    def test_event_close_never_retried_on_uncertain_consumption(self):
        for case in ("status", "throw", "retained", "diagnostic"):
            with self.subTest(case=case), owners() as (_, _, stream):
                native = getattr(n, RELEASE)
                retained = n.IrSchedulingRepEventHandle()

                def release(output, diag, capacity, required):
                    if case == "retained":
                        retained.value = c.cast(output, c.POINTER(n.IrSchedulingRepEventHandle))[0]
                        write_diagnostic(diag, capacity, required)
                        return n.AMS_MEL_OK
                    status = native(output, diag, capacity, required)
                    if case == "throw":
                        raise RuntimeError("release uncertainty")
                    if case == "diagnostic":
                        c.cast(required, c.POINTER(c.c_size_t))[0] = 0
                    return n.AMS_MEL_INTERNAL_ERROR if case == "status" else status
                try:
                    with mock.patch.object(n, RELEASE, side_effect=release) as released:
                        if case == "throw":
                            with self.assertRaisesRegex(RuntimeError, "release uncertainty"):
                                stream.receive()
                        else:
                            error(self, m.ErrorKind.INTERNAL_ERROR if case == "status" else PROTOCOL,
                                  stream.receive, n.AMS_MEL_INTERNAL_ERROR if case == "status" else None)
                        self.assertEqual(released.call_count, 1)
                finally:
                    # Only this injector knows the retained handle was not consumed.
                    if retained.value:
                        native(c.byref(retained), None, 0, None)
                self.assertTrue(stream.is_open)
                self.assertEqual(stream.receive(), SYNC[1])


class OpenFaultTests(unittest.TestCase):
    def test_pre_native_preparation_failure_preserves_one_shot(self):
        for target, name in ((impl, "_call_with_diagnostic"), (n, "IrSchedulingRepMetadataHandle"),
                             (impl.ctypes, "byref")):
            with self.subTest(name=name), scheduling_for() as (_, scheduling):
                original = MemoryError(name)
                with mock.patch.object(target, name, side_effect=original), \
                        mock.patch.object(n, OPEN) as opened:
                    with self.assertRaises(MemoryError) as caught:
                        scheduling.open_task_executing()
                    self.assertIs(caught.exception, original)
                    opened.assert_not_called()
                with scheduling.open_task_executing() as stream:
                    self.assertEqual(stream.receive(), SYNC[0])

    def test_published_return_separate_from_native_status(self):
        for value in m.CommandReturn:
            if value is m.CommandReturn.SUCCESS:
                continue
            with self.subTest(value=value), scheduling_for() as (_, scheduling):
                def opened(parent, capacity, output, registration, diag, length, required):
                    c.cast(registration, c.POINTER(c.c_uint32))[0] = int(value)
                    write_diagnostic(diag, length, required, b"provider rejected")
                    return n.AMS_MEL_PROVIDER_FAILED
                with mock.patch.object(n, OPEN, side_effect=opened) as native:
                    failure = open_error(self, FAILED, scheduling.open_task_executing,
                                         n.AMS_MEL_PROVIDER_FAILED, "provider rejected", value)
                    self.assertEqual(failure.diagnostic_required, len("provider rejected") + 1)
                    open_error(self, INVALID, scheduling.open_task_executing)
                    self.assertEqual(native.call_count, 1)
                self.assertTrue(scheduling.is_open)

    def test_native_open_exception_is_one_shot_without_invented_return(self):
        for original in (RuntimeError("uncertain invocation"), KeyboardInterrupt("interrupted")):
            with self.subTest(original=type(original)), scheduling_for() as (_, scheduling):
                with mock.patch.object(n, OPEN, side_effect=original) as native:
                    with self.assertRaises(type(original)) as caught:
                        scheduling.open_task_executing()
                    self.assertIs(caught.exception, original)  # Unwrapped, unchanged.
                    open_error(self, INVALID, scheduling.open_task_executing)
                    self.assertEqual(native.call_count, 1)

    def test_open_success_requires_owner_and_success_registration(self):
        for case in ("no-owner", "unknown", "unpublished", "rejection", "failure", "diagnostic"):
            with self.subTest(case=case), scheduling_for() as (_, scheduling):
                native = getattr(n, OPEN)

                def opened(parent, capacity, output, registration, diag, length, required):
                    status = native(parent, capacity, output, registration, diag, length, required)
                    if case == "no-owner":
                        getattr(n, CLOSE)(output, None, 0, None)
                    if case in ("unknown", "unpublished", "rejection"):
                        c.cast(registration, c.POINTER(c.c_uint32))[0] = {
                            "unknown": 77, "unpublished": U32, "rejection": int(m.CommandReturn.FAIL)}[case]
                    if case == "failure":
                        return n.AMS_MEL_PROVIDER_FAILED
                    if case == "diagnostic":
                        c.cast(required, c.POINTER(c.c_size_t))[0] = 0
                    return status
                close = mock.Mock(wraps=getattr(n, CLOSE))
                with mock.patch.object(n, OPEN, side_effect=opened), \
                        mock.patch.object(m.TaskExecutingRepStream, "_close_function", staticmethod(close)):
                    failure = error(self, FAILED if case == "failure" else PROTOCOL,
                                    scheduling.open_task_executing,
                                    n.AMS_MEL_PROVIDER_FAILED if case == "failure" else None)
                    self.assertIs(type(failure), m.TaskExecutingRepOpenError)
                    self.assertIs(failure.registration,
                                  None if case in ("unknown", "unpublished") else
                                  m.CommandReturn.FAIL if case == "rejection" else m.CommandReturn.SUCCESS)
                    gc.collect()
                    # A real owner published before the fault is released exactly once.
                    self.assertEqual(close.call_count, 0 if case == "no-owner" else 1)
                open_error(self, INVALID, scheduling.open_task_executing)

    def test_failed_open_unexpected_owner_cleanup_once_preserving_details(self):
        with scheduling_for() as (_, scheduling):
            native, native_close = getattr(n, OPEN), getattr(n, CLOSE)
            retained = n.IrSchedulingRepMetadataHandle()

            def opened(*args):
                native(*args)
                write_diagnostic(args[-3], args[-2], args[-1], b"primary")
                return n.AMS_MEL_PROVIDER_FAILED

            def close(output, *args):
                retained.value = c.cast(output, c.POINTER(n.IrSchedulingRepMetadataHandle))[0]
                raise RuntimeError("secondary")
            cleanup = mock.Mock(side_effect=close)
            try:
                with mock.patch.object(n, OPEN, side_effect=opened), \
                        mock.patch.object(m.TaskExecutingRepStream, "_close_function", staticmethod(cleanup)):
                    failure = open_error(self, FAILED, scheduling.open_task_executing,
                                         n.AMS_MEL_PROVIDER_FAILED, "primary", m.CommandReturn.SUCCESS)
                    self.assertEqual(failure.diagnostic_required, 8)
                    del failure
                    gc.collect()
                    self.assertEqual(cleanup.call_count, 1)
            finally:
                if retained.value:
                    native_close(c.byref(retained), None, 0, None)


class StreamCloseTests(unittest.TestCase):
    def test_close_preparation_failure_leaves_owner_retryable(self):
        with owners() as (_, _, stream):
            original = MemoryError("diagnostic allocation")
            native = stream._close_function
            with mock.patch.object(impl, "_call_with_diagnostic", side_effect=original), \
                    mock.patch.object(stream, "_close_function", wraps=native) as close:
                with self.assertRaises(MemoryError):
                    stream.close()
                close.assert_not_called()
            self.assertTrue(stream.is_open)
            self.assertEqual(stream.receive(), SYNC[0])

    def test_close_failure_remembered_and_never_retried(self):
        for case in ("status", "throw", "retained", "diagnostic"):
            with self.subTest(case=case), scheduling_for() as (_, scheduling):
                stream = scheduling.open_task_executing()
                native = getattr(n, CLOSE)
                retained = n.IrSchedulingRepMetadataHandle()

                def close(output, diag, capacity, required):
                    if case == "retained":
                        retained.value = c.cast(output, c.POINTER(n.IrSchedulingRepMetadataHandle))[0]
                        write_diagnostic(diag, capacity, required)
                        return n.AMS_MEL_OK
                    status = native(output, diag, capacity, required)
                    if case == "throw":
                        raise RuntimeError("uncertain close")
                    if case == "diagnostic":
                        c.cast(required, c.POINTER(c.c_size_t))[0] = 0
                    return n.AMS_MEL_PROVIDER_FAILED if case == "status" else status
                try:
                    with mock.patch.object(stream, "_close_function", side_effect=close) as closed:
                        with self.assertRaises(RuntimeError if case == "throw" else m.MelError) as caught:
                            stream.close()
                        first = caught.exception
                        if case != "throw":
                            self.assertIs(first.kind, FAILED if case == "status" else PROTOCOL)
                        for operation in (stream.close, stream.receive, stream.counters, stream.__enter__):
                            with self.assertRaises(type(first)) as again:
                                operation()
                            self.assertIs(again.exception, first)
                        stream.__del__()
                        stream.__del__()
                        self.assertEqual(closed.call_count, 1)
                finally:
                    if retained.value:
                        native(c.byref(retained), None, 0, None)
                # Stream Close never closes or disables Scheduling.
                self.assertTrue(scheduling.is_open)
                scheduling.enable()

    def test_context_preserves_body_exception_and_finalization_once(self):
        with scheduling_for() as (session, scheduling):
            stream = scheduling.open_task_executing()
            self.assertNotIn(scheduling, vars(stream).values())
            self.assertNotIn(session, vars(stream).values())
            native = stream._close_function

            def close(*args):
                native(*args)
                raise RuntimeError("secondary finalizer")
            original = KeyboardInterrupt("application")
            with mock.patch.object(stream, "_close_function", side_effect=close) as closed, \
                    mock.patch.object(sys, "unraisablehook") as unraisable:
                with self.assertRaises(KeyboardInterrupt) as caught:
                    with stream:
                        raise original
                self.assertIs(caught.exception, original)
                stream.__del__()
                self.assertEqual(closed.call_count, 1)
                unraisable.assert_not_called()
            self.assertFalse(stream.is_open)
            self.assertTrue(scheduling.is_open)
            error(self, INVALID, stream.receive)

    def test_automatic_gc_one_attempt_and_successful_close_idempotent(self):
        with scheduling_for() as (_, scheduling):
            stream = scheduling.open_task_executing()
            reference = weakref.ref(stream)
            native, calls = stream._close_function, []

            def close(*args):
                calls.append(1)
                native(*args)
                raise RuntimeError("non-raising finalizer")
            stream._close_function = close
            with mock.patch.object(sys, "unraisablehook") as unraisable:
                del stream
                gc.collect()
                unraisable.assert_not_called()
            self.assertIsNone(reference())
            self.assertEqual(calls, [1])
            self.assertTrue(scheduling.is_open)
        with owners() as (_, _, stream):
            stream.close()
            stream.close()
            self.assertFalse(stream.is_open)
            for operation in (stream.counters, stream.receive, stream.__enter__):
                error(self, INVALID, operation)

    def test_documented_example(self):
        path = Path(__file__).resolve().parents[2] / "docs/py-mel-033-scheduling-task-executing.md"
        code = path.read_text().split("```python\n", 1)[1].split("```", 1)[0]
        documented = 'Path("native/build-tests/test-providers/libmock_ir_provider.so").resolve()'
        self.assertEqual(code.count(documented), 1)
        # Run the documented text verbatim except for the provider location, so
        # the example also qualifies against separately built (e.g. sanitized) trees.
        code = code.replace(documented, repr(str(provider())))
        namespace = {}
        with mock.patch("builtins.print") as printed:
            exec(compile(code, str(path), "exec"), namespace)
        self.assertEqual(printed.call_count, 4)
        self.assertEqual(namespace["received"], SYNC)
        self.assertEqual(namespace["counters"], Counters(4, 0, 0))


class IndependenceTests(unittest.TestCase):
    def test_both_families_in_either_order_have_separate_queues_and_closure(self):
        for first in ("report", "ack"):
            with self.subTest(first=first), scheduling_for("sched-both-sync") as (_, scheduling):
                with mock.patch.object(n, OPEN, wraps=getattr(n, OPEN)) as rep_open, \
                        mock.patch.object(n, ACK_OPEN, wraps=getattr(n, ACK_OPEN)) as ack_open:
                    if first == "report":
                        reports = scheduling.open_task_executing(8)
                        self.assertEqual((rep_open.call_count, ack_open.call_count), (1, 0))
                        acks = scheduling.open_execute_task_ack(8)
                    else:
                        acks = scheduling.open_execute_task_ack(8)
                        self.assertEqual((rep_open.call_count, ack_open.call_count), (0, 1))
                        reports = scheduling.open_task_executing(8)
                    self.assertEqual((rep_open.call_count, ack_open.call_count), (1, 1))
                    open_error(self, INVALID, scheduling.open_task_executing)
                    with self.assertRaises(m.ExecuteTaskAckOpenError):
                        scheduling.open_execute_task_ack()
                    self.assertEqual((rep_open.call_count, ack_open.call_count), (1, 1))
                self.assertEqual(reports.counters(), Counters(4, 0, 0))
                self.assertEqual(acks.counters(), AckCounters(4, 0, 0))
                self.assertEqual(reports.receive(), SYNC[0])
                # Closing either stream leaves the other and Scheduling untouched.
                if first == "report":
                    reports.close()
                    self.assertEqual(tuple(acks.receive() for _ in ACK_SYNC), ACK_SYNC)
                    error(self, INVALID, reports.receive)
                    acks.close()
                else:
                    acks.close()
                    self.assertEqual(tuple(reports.receive() for _ in SYNC[1:]), SYNC[1:])
                    error(self, INVALID, acks.receive)
                    reports.close()
                self.assertTrue(scheduling.is_open)
                scheduling.enable()

    def test_both_streams_drain_after_scheduling_close(self):
        with scheduling_for("sched-both-sync") as (_, scheduling):
            acks = scheduling.open_execute_task_ack(8)
            reports = scheduling.open_task_executing(8)
            scheduling.close()
            self.assertEqual(tuple(reports.receive() for _ in SYNC), SYNC)
            error(self, STOPPED, reports.receive, n.AMS_MEL_STREAM_STOPPED)
            self.assertEqual(tuple(acks.receive() for _ in ACK_SYNC), ACK_SYNC)
            error(self, STOPPED, acks.receive, n.AMS_MEL_STREAM_STOPPED)
            reports.close()
            acks.close()

    def test_unknown_enum_in_one_family_never_affects_the_other(self):
        with scheduling_for("sched-both-sync") as (_, scheduling):
            with scheduling.open_task_executing(8) as reports, scheduling.open_execute_task_ack(8) as acks:
                raw = raw_of(SYNC[0])
                raw.previous_task_status = 5
                with inject_view(c.pointer(raw)):
                    error(self, PROTOCOL, reports.receive)
                self.assertEqual(tuple(acks.receive() for _ in ACK_SYNC), ACK_SYNC)
                self.assertEqual(acks.counters(), AckCounters(4, 0, 0))
                self.assertEqual(reports.counters(), Counters(4, 0, 0))
                self.assertEqual(tuple(reports.receive() for _ in SYNC[1:]), SYNC[1:])


def probe(operation, value=0):
    """Test-facade TaskExecutingRep failpoints; compiled out of production builds."""
    return foundation.bind(n._LIBRARY, "ams_mel_test_scheduling_task_executing_probe",
                           c.c_uint, c.c_size_t)(operation, value)


def ack_probe(operation, value=0):
    """The independent ExecuteTaskAck failpoints of the same test facade."""
    return foundation.bind(n._LIBRARY, "ams_mel_test_scheduling_execute_task_ack_probe",
                           c.c_uint, c.c_size_t)(operation, value)


REGISTRATION = {
    # A scenario offering only ExecuteTaskAck: one family never implies the other.
    "not-supported": ("sched-ack-basic", FAILED, n.AMS_MEL_PROVIDER_FAILED, m.CommandReturn.NOT_SUPPORTED,
                      "provider does not support TaskExecutingRep callback"),
    "not-supported-explicit": ("sched-rep-register-not-supported", FAILED, n.AMS_MEL_PROVIDER_FAILED,
                               m.CommandReturn.NOT_SUPPORTED,
                               "provider does not support TaskExecutingRep callback"),
    "fail": ("sched-rep-register-fail", FAILED, n.AMS_MEL_PROVIDER_FAILED, m.CommandReturn.FAIL,
             "TaskExecutingRep callback registration failed"),
    "not-implemented": ("sched-rep-register-not-implemented", FAILED, n.AMS_MEL_PROVIDER_FAILED,
                        m.CommandReturn.NOT_IMPLEMENTED, "TaskExecutingRep callback registration failed"),
    "unknown": ("sched-rep-register-unknown", FAILED, n.AMS_MEL_PROVIDER_FAILED, None,
                "provider returned an unknown TaskExecutingRep registration result"),
    "throw": ("sched-rep-register-throw", m.ErrorKind.PROVIDER_EXCEPTION, n.AMS_MEL_PROVIDER_EXCEPTION,
              None, "provider exception during TaskExecutingRep registration"),
}
UNRELATED_HOOKS = ("mock_scheduling_specific_calls", "mock_scheduling_stare_calls",
                   "mock_scheduling_scan_calls", "mock_scheduling_track_calls",
                   "mock_scheduling_abort_calls", "mock_prioritized_calls")
ACK_OWNER_FAILED = "Scheduling channel cleanup failed; ExecuteTaskAck owner failed"


class Scenario(foundation.MockScenario):
    """Only executed in fresh subprocesses: provider globals and unload are process-local."""

    attempts = 1
    ack_attempts = 0

    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory(prefix="py-sched-rep-"))
        self.log = Path(directory) / "events"
        self.enterContext(mock.patch.dict(os.environ, AMS_MEL_TEST_LIFETIME_LOG=str(self.log)))
        # Every other Scheduling-specific native operation stays unreachable;
        # ExecuteTaskAck Open is counted and must match ack_attempts.
        self.spies = [self.enterContext(mock.patch.object(n, name, side_effect=AssertionError(name)))
                      for name in foundation.FORBIDDEN_FFI if name not in (OPEN, ACK_OPEN)]
        self.ack_spy = self.enterContext(mock.patch.object(n, ACK_OPEN, wraps=getattr(n, ACK_OPEN)))
        self.addCleanup(self.check_scope)

    def check_scope(self):
        events = self.events()
        self.assertTrue((foundation.FORBIDDEN_EVENTS - {REGISTERED, ACK_REGISTERED}).isdisjoint(events), events)
        self.assertEqual(events.count(REGISTERED), self.attempts)
        self.assertEqual(events.count(ACK_REGISTERED), self.ack_attempts)
        self.assertEqual(self.ack_spy.call_count, self.ack_attempts)
        for spy in self.spies:
            spy.assert_not_called()

    def registrations(self):
        with self.pin() as library:
            return (foundation.bind(library, "mock_scheduling_rep_registrations", result=c.c_uint)(),
                    foundation.bind(library, "mock_scheduling_ack_registrations", result=c.c_uint)())

    def scope(self):
        """Provider-side negative controls, read while the provider is resident."""
        with self.pin() as library:
            for name in UNRELATED_HOOKS:
                self.assertEqual(foundation.bind(library, name, result=c.c_uint)(), 0, name)
        self.assertEqual(self.registrations(), (self.attempts, self.ack_attempts))

    def deliver(self, value, mode=0):
        """Deliver a report (or raw record, possibly out of domain) on this thread."""
        raw = None if value is None else value if isinstance(value, RAW) else raw_of(value)
        with self.pin() as library:
            hook = foundation.bind(library, "mock_scheduling_rep_deliver", c.POINTER(RAW), c.c_uint)
            return hook(None if raw is None else c.pointer(raw), mode)

    def deliver_ack(self, command, request, mode=0):
        with self.pin() as library:
            hook = foundation.bind(library, "mock_scheduling_ack_deliver", c.c_uint32, c.c_uint32, c.c_uint)
            return hook(command, request, mode)

    def mark(self, event):
        with self.log.open("a", encoding="utf-8") as log:
            log.write(event + "\n")

    def counters(self, stream, *expected):
        cls = AckCounters if isinstance(stream, m.ExecuteTaskAckStream) else Counters
        self.assertEqual(stream.counters(), cls(*expected))

    def stopped(self, stream, timeout=0):
        error(self, STOPPED, lambda: stream.receive(timeout), n.AMS_MEL_STREAM_STOPPED)

    def owners(self, scenario, capacity, limit=4):
        session = self.open(scenario, limit)
        scheduling = session.open_scheduling_channel(foundation.config())
        return session, scheduling, scheduling.open_task_executing(capacity)

    def fidelity(self):
        """Full-width, duplicate and FIFO reports outlive every owner and provider unload."""
        values = (rep(0, 0, 0, 0, 0, 0, 0, 0, 0, 0), SYNC[1], SYNC[2], SYNC[3],
                  rep(0x80000000, 0x00010000, 0x0000FFFF, 7, 1, 1, 0xFFFE0001, 0x0001FFFE, 9, 2),
                  valid(0x12345678), valid(0x12345678), valid(0x12345678), rep(7, 7, 7, 5, 7, 7, 7, 7, 5, 0))
        session, scheduling, stream = self.owners("sched-rep-basic", len(values))
        self.counters(stream, 0, 0, 0)
        error(self, TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
        for value in values:
            # The mock overwrites and destroys its payload after callback return.
            self.assertEqual(self.deliver(value), 1)
        self.counters(stream, len(values), 0, 0)
        received = tuple(stream.receive() for _ in values)
        error(self, TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
        self.scope()
        stream.close()
        scheduling.close()
        session.close()
        self.check_unloaded()
        self.assertEqual(received, values)
        for value in received:
            assert_owned_graph(self, value)
            self.assertEqual(pickle.loads(pickle.dumps(value)), value)

    def enums(self):
        """Every Task value in both positions (opposite orders) and every status, end to end."""
        values = tuple(rep(index, 1, 2, task, -index, -index, 3, 4, 16 - task, STATUSES[index % 5][1])
                       for index, (_, task) in enumerate(TASKS))
        values += tuple(rep(100 + status, 0, 0, 11 + status, 0, 0, 0, 0, 5, status) for _, status in STATUSES)
        session, scheduling, stream = self.owners("sched-rep-basic", len(values))
        for value in values:
            self.assertEqual(self.deliver(value), 1)
        received = tuple(stream.receive() for _ in values)
        self.assertEqual(received, values)
        self.assertEqual({value.task for value in received}, set(Task))
        self.assertEqual({value.previous_task for value in received}, set(Task))
        self.assertEqual({value.previous_task_status for value in received}, set(Status))
        self.counters(stream, len(values), 0, 0)
        self.scope()
        stream.close()
        scheduling.close()
        session.close()
        self.check_unloaded()

    def invalid_enums(self):
        """Each unknown enum alone rejects the whole report natively; neighbours survive."""
        session, scheduling, stream = self.owners("sched-rep-basic", 4)
        before, after = valid(0x01), valid(0x02)
        copies, received, malformed = probe(4), 0, 0
        for index, (bad_task, bad_status) in enumerate(zip(BAD_TASKS, BAD_STATUSES)):
            self.assertEqual(self.deliver(before), 1)
            for offset, (field, bad) in enumerate((("task", bad_task), ("previous_task", bad_task),
                                                   ("previous_task_status", bad_status)), 1):
                raw = raw_of(valid(0x03 + offset))
                setattr(raw, field, bad)
                self.assertEqual(self.deliver(raw), 1)
                self.counters(stream, received + 1 + offset, 0, malformed + offset)
            self.assertEqual(self.deliver(after), 1)
            received, malformed = received + 5, malformed + 3
            self.counters(stream, received, 0, malformed)
            self.assertEqual(probe(4), copies + 2 * (index + 1))  # Only valid reports allocated.
            self.assertEqual((stream.receive(), stream.receive()), (before, after))
            error(self, TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
        self.scope()
        stream.close()
        scheduling.close()
        session.close()
        self.check_unloaded()

    def attached_sync(self):
        """Attached registration with synchronous delivery; one shot after success."""
        session, scheduling, stream = self.owners("sched-rep-sync", 8)
        self.assertEqual(self.count("scheduling_task_executing_sync_delivered"), 1)
        self.assertEqual(self.count("scheduling_enabled"), 0)
        self.counters(stream, 4, 0, 0)
        with mock.patch.object(n, OPEN, wraps=getattr(n, OPEN)) as opened:
            open_error(self, INVALID, scheduling.open_task_executing)
            opened.assert_not_called()
        scheduling.enable()
        self.assertEqual(tuple(stream.receive() for _ in SYNC), SYNC)
        self.assertEqual(self.deliver(valid(0xDEADBEEF)), 1)
        self.assertEqual(stream.receive(), valid(0xDEADBEEF))
        self.counters(stream, 5, 0, 0)
        self.scope()
        with stream, scheduling, session:
            pass
        self.order("scheduling_enabled", "scheduling_disabled", *foundation.DESTROY)
        self.check_unloaded()

    def enabled(self):
        """Registration on an Enabled owner is permitted and never re-enables."""
        with self.open("sched-rep-basic") as session, \
                session.open_scheduling_channel(foundation.config()) as scheduling:
            scheduling.enable()
            with scheduling.open_task_executing(2) as stream:
                self.assertEqual(self.deliver(valid(1)), 1)
                self.assertEqual(stream.receive(), valid(1))
                self.scope()
        self.assertEqual(self.count("scheduling_enabled"), 1)
        self.check_unloaded()

    def registration(self, name):
        """Refusal, exception and unknown results consume the attempt; Scheduling stays usable."""
        scenario, kind, status, value, message = REGISTRATION[name]
        with self.open(scenario) as session, \
                session.open_scheduling_channel(foundation.config()) as scheduling:
            failure = open_error(self, kind, scheduling.open_task_executing, status, message, value)
            self.assertEqual(failure.diagnostic_required, len(message) + 1)
            self.assertEqual(self.count(REGISTERED), 1)
            with mock.patch.object(n, OPEN, wraps=getattr(n, OPEN)) as opened:
                open_error(self, INVALID, scheduling.open_task_executing)
                opened.assert_not_called()
            self.assertIn(self.deliver(valid(5)), (0, 1))  # A retained callback cannot enqueue.
            self.assertTrue(scheduling.is_open)
            scheduling.enable()
            self.assertEqual(scheduling.capabilities().channel_types[0], m.ChannelType.SCHEDULING)
            self.scope()
        self.check_unloaded()

    def failed_owner(self):
        """A Scheduling owner whose Enable failed is natively ineligible; no provider call."""
        self.attempts = 0
        with self.open("sched-enable-fail") as session, \
                session.open_scheduling_channel(foundation.config()) as scheduling:
            error(self, FAILED, scheduling.enable, n.AMS_MEL_PROVIDER_FAILED)
            open_error(self, INVALID, scheduling.open_task_executing,
                       n.AMS_MEL_INVALID_ARGUMENT, NOT_ELIGIBLE)
            self.scope()
        self.check_unloaded()

    def capacity_one(self):
        """DROP-INCOMING, malformed-while-full, copy failure, recovery and wake by delivery."""
        session, scheduling, stream = self.owners("sched-rep-basic", 1)
        first, dropped, lost, tag = valid(0x10000001), valid(0x30000003), valid(0x50000005), valid(0xF00D)
        self.assertEqual(self.deliver(first), 1)  # Copied; the queue is now full.
        self.counters(stream, 1, 0, 0)
        copies = probe(4)
        self.assertEqual(probe(5, 1), 1)  # Arm one native snapshot allocation failure.
        self.assertEqual(self.deliver(dropped), 1)  # Valid while full: queue-full, no snapshot.
        self.counters(stream, 2, 1, 0)
        self.assertEqual(self.deliver(None, 1), 1)  # Null payload while full: malformed.
        self.counters(stream, 3, 1, 1)
        for offset, (field, bad) in enumerate((("task", 17), ("previous_task", 17),
                                               ("previous_task_status", 5)), 1):
            raw = raw_of(valid(offset))
            setattr(raw, field, bad)
            self.assertEqual(self.deliver(raw), 1)  # Malformed while full, never queue-full.
            self.counters(stream, 3 + offset, 1, 1 + offset)
        self.assertEqual((probe(6), probe(4)), (1, copies))  # Full queue allocates nothing.
        self.assertEqual(stream.receive(), first)  # Earliest retained.
        self.assertEqual(self.deliver(None, 1), 1)  # Null with space: still no allocation.
        raw = raw_of(valid(4))
        raw.task = U32
        self.assertEqual(self.deliver(raw), 1)
        self.counters(stream, 8, 1, 6)
        self.assertEqual((probe(6), probe(4)), (1, copies))
        self.assertEqual(self.deliver(lost), 1)  # Armed copy failure rejects the whole report.
        self.assertEqual((probe(6), probe(4)), (0, copies + 1))
        self.counters(stream, 9, 1, 7)
        error(self, TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)  # Nothing partial was published.
        self.assertEqual(self.deliver(lost), 1)  # Recovery: the same payload copies completely.
        self.assertEqual(stream.receive(), lost)
        self.counters(stream, 10, 1, 7)
        error(self, TIMEOUT, lambda: stream.receive(20), n.AMS_MEL_TIMEOUT)
        # A blocked native Receive (asynchronous producer thread) is woken by delivery.
        self.assertEqual(probe(8), 1)
        results = []

        def producer():
            results.append(probe(7))
            results.append(self.deliver(tag))
        thread = threading.Thread(target=producer)
        thread.start()
        value = stream.receive(30000)
        thread.join(30)
        self.assertFalse(thread.is_alive())
        self.assertEqual((results, value), ([1, 1], tag))
        self.counters(stream, 11, 1, 7)  # Receive never resets counters.
        self.scope()
        stream.close()
        scheduling.close()
        session.close()
        self.check_unloaded()

    def fifo(self):
        """Larger queue keeps arrival order up to capacity and drops only the excess."""
        session, scheduling, stream = self.owners("sched-rep-basic", 3)
        copies = probe(4)
        values = tuple(valid(tag) for tag in range(40, 45))
        for value in values:
            self.assertEqual(self.deliver(value), 1)
        self.counters(stream, 5, 2, 0)
        self.assertEqual(probe(4), copies + 3)
        self.assertEqual(tuple(stream.receive() for _ in range(3)), values[:3])
        error(self, TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
        stream.close()  # Consumption ends; the provider keeps its callback.
        self.assertEqual(self.deliver(values[0]), 1)
        self.assertTrue(scheduling.is_open)
        scheduling.enable()
        self.scope()
        scheduling.close()
        session.close()
        self.order("scheduling_enabled", "scheduling_disabled", *foundation.DESTROY)
        self.check_unloaded()

    def close_wakes(self):
        """Scheduling Close wakes a blocked Receive with STREAM_STOPPED, long before timeout."""
        session, scheduling, stream = self.owners("sched-rep-basic", 2)
        self.assertEqual(probe(8), 1)
        outcome = []

        def receiver():
            try:
                stream.receive(30000)
            except m.MelError as failure:
                outcome.append((failure.kind, failure.native_status))
        thread = threading.Thread(target=receiver)
        thread.start()
        self.assertEqual(probe(7), 1)  # Receiver is blocked in native Receive.
        self.assertTrue(thread.is_alive())
        scheduling.close()
        thread.join(30)
        self.assertFalse(thread.is_alive())
        self.assertEqual(outcome, [(STOPPED, n.AMS_MEL_STREAM_STOPPED)])
        self.stopped(stream)
        self.scope()
        stream.close()
        session.close()
        self.check_unloaded()

    def scheduling_first(self):
        """Scheduling and Session Close stop admission; queued reports still drain in order."""
        session, scheduling, stream = self.owners("sched-rep-sync", 8)
        scheduling.enable()
        self.scope()
        scheduling.close()
        self.assertEqual(self.count("scheduling_channel_destroyed"), 1)
        session.close()
        self.assertEqual(self.count("control_destroyed"), 1)
        self.check_unloaded()
        self.counters(stream, 4, 0, 0)
        self.assertEqual(tuple(stream.receive() for _ in SYNC), SYNC)
        self.stopped(stream)
        self.stopped(stream, 10)
        stream.close()

    def session_first(self, collect):
        """Public Session Close or collection leaves the independent Scheduling owner usable."""
        session, scheduling, stream = self.owners("sched-rep-basic", 4)
        reference = weakref.ref(session)
        if not collect:
            session.close()
        del session
        gc.collect()
        self.assertIsNone(reference())
        self.assertEqual(self.count("control_destroyed") + self.count("scheduling_channel_destroyed"), 0)
        self.assertEqual(self.deliver(valid(0xCAFEF00D)), 1)
        self.assertEqual(stream.receive(), valid(0xCAFEF00D))
        scheduling.enable()
        self.scope()
        scheduling.close()
        self.stopped(stream)
        self.counters(stream, 1, 0, 0)
        stream.close()
        self.order("channel_detached", "scheduling_channel_destroyed", "control_destroyed",
                   "manager_destroyed", "library_unloaded")
        self.check_unloaded()

    def stream_first(self):
        """Stream Close neither closes Scheduling nor unregisters; a late callback stays safe."""
        session, scheduling, stream = self.owners("sched-rep-late-closed", 8)
        first = stream.receive()
        stream.close()
        stream.close()
        self.mark("rep_owner_closed")
        self.assertEqual(self.deliver(valid(9)), 1)  # Still registered: counted nowhere visible.
        self.assertTrue(scheduling.is_open)
        scheduling.enable()
        self.assertEqual(scheduling.capabilities(), foundation.expected_capability())
        self.scope()
        scheduling.close()
        session.close()
        self.order("rep_owner_closed", "late_rep_callback_invoked", "late_rep_callback_returned",
                   "scheduling_channel_destroyed", "control_destroyed", "library_unloaded")
        self.check_unloaded()
        self.assertEqual(first, SYNC[0])

    def late(self):
        """A late callback during channel destruction is counted, never queued."""
        session, scheduling, stream = self.owners("sched-rep-late", 8)
        self.scope()
        scheduling.close()
        self.assertEqual(self.count("late_rep_callback_returned"), 1)
        self.counters(stream, 5, 0, 0)
        self.assertEqual(tuple(stream.receive() for _ in SYNC), SYNC)
        self.stopped(stream)
        session.close()
        stream.close()
        self.order("late_rep_callback_invoked", "late_rep_callback_returned",
                   "scheduling_channel_destroyed", "control_destroyed", "library_unloaded")
        self.check_unloaded()

    def gc_parents(self):
        """Collecting the public Scheduling owner and Session runs cleanup; the stream retains neither."""
        session, scheduling, stream = self.owners("sched-rep-sync", 8)
        references = weakref.ref(session), weakref.ref(scheduling)
        self.scope()
        del session, scheduling
        gc.collect()
        self.assertEqual([reference() for reference in references], [None, None])
        self.check_unloaded()
        self.assertEqual(tuple(stream.receive() for _ in SYNC), SYNC)
        self.stopped(stream)
        stream.close()

    def common_independence(self):
        """Inherited requests and ChannelCommsTestRep reception neither register nor consume reports."""
        with self.open("sched-rep-basic") as session, \
                session.open_scheduling_channel(foundation.config()) as scheduling, \
                scheduling.channel_view() as view:
            scheduling.enable()
            error(self, FAILED, view.open_comms_metadata, n.AMS_MEL_PROVIDER_FAILED,
                  "ChannelCommsTestRep registration NotSupported")
            self.assertEqual(self.count(REGISTERED), 0)
            value = dataclasses.replace(valid(HIGH.command_id), request_id=HIGH.request_id)
            with scheduling.open_task_executing(4) as stream:
                self.assertEqual(self.requests(scheduling), 0)  # Registration is not a request.
                with closing(view.send_keepalive()) as keepalive, \
                        closing(view.submit_comms_test(HIGH)) as comms:
                    self.assertEqual(self.requests(scheduling), 2)
                    # A report carrying the CommsTest identifiers is only data.
                    self.assertEqual(self.deliver(value), 1)
                    self.counters(stream, 1, 0, 0)
                    self.release(1)
                    self.release(2)
                    self.assertEqual(keepalive.wait(15000), KEEPALIVE_SUCCESS)
                    self.assertEqual(comms.wait(15000), HIGH_REPORT)
                    self.reclaimed(1, 1)
                    self.reclaimed(2, 1)
                    self.assertEqual(self.requests(scheduling), 0)
                self.counters(stream, 1, 0, 0)
                self.assertEqual(stream.receive(), value)
                self.scope()
        self.assertEqual(self.count("common_comms_registration"), 1)
        self.check_unloaded()

    def seven_independent(self):
        """With working inherited reception and ExecuteTaskAck, each family receives only its own."""
        self.ack_attempts = 1
        with self.open("common-meta-scheduling-seven") as session, \
                session.open_scheduling_channel(foundation.config()) as scheduling, \
                scheduling.channel_view() as view:
            with view.open_comms_metadata(8) as comms:
                self.assertEqual(self.count(REGISTERED), 0)
                with scheduling.open_task_executing(8) as reports:
                    self.assertEqual(self.count(ACK_REGISTERED), 0)
                    with scheduling.open_execute_task_ack(8) as acks:
                        self.counters(reports, 4, 0, 0)
                        self.counters(acks, 4, 0, 0)
                        self.assertEqual(comms.counters(), m.CommsMetadataCounters(0, 0, 0))
                        scheduling.enable()  # Provider lifecycle delivers one of each family.
                        self.counters(reports, 5, 0, 0)
                        self.counters(acks, 5, 0, 0)
                        self.assertEqual(comms.counters(), m.CommsMetadataCounters(1, 0, 0))
                        self.assertEqual(tuple(reports.receive() for _ in range(5)), SYNC + (SYNC[1],))
                        self.assertEqual(tuple(acks.receive() for _ in range(5)), ACK_SYNC + (Ack(71, 72),))
                        self.assertEqual(comms.receive(), m.CommsTestReport(71, 72))
                        for stream in (reports, acks, comms):
                            error(self, TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
                        self.scope()
        self.assertEqual(self.count("common_comms_registration"), 1)

    def pending(self, detach_fails):
        """Pending common request defers teardown; logical stop is immediate; reclamation unloads."""
        scenario = "sched-rep-deferred-detach-fail" if detach_fails else "sched-rep-basic"
        session = self.open(scenario, 1)
        scheduling = session.open_scheduling_channel(foundation.config())
        scheduling.enable()
        stream = scheduling.open_task_executing(4)
        view = scheduling.channel_view()
        request = view.send_keepalive()
        self.wait_probe(1, 4, 1)
        queued = valid(0x00000ABC)
        self.assertEqual(self.deliver(queued), 1)
        self.scope()
        view.close()
        scheduling.close()
        session.close()
        for event in ("scheduling_disabled", "channel_detached", "scheduling_channel_destroyed",
                      "control_destroyed"):
            self.assertEqual(self.count(event), 0, event)
        self.assertEqual(stream.receive(), queued)
        self.stopped(stream)
        self.assertEqual(self.deliver(valid(0x123)), 1)  # Still registered: counted, never queued.
        self.counters(stream, 2, 0, 0)
        self.stopped(stream)
        error(self, TIMEOUT, lambda: request.wait(0), n.AMS_MEL_TIMEOUT)
        self.release(1)
        if detach_fails:
            error(self, FAILED, lambda: request.wait(15000), n.AMS_MEL_PROVIDER_FAILED)
            self.reclaimed(1, 1)
            self.assertEqual(self.count("channel_detach_failed"), 1)
            self.assertEqual(self.count("scheduling_channel_destroyed"), 0)
            self.assertEqual(self.deliver(valid(7)), 1)  # Permanently retained graph stays memory-safe.
            self.counters(stream, 3, 0, 0)
            error(self, FAILED, stream.receive, n.AMS_MEL_PROVIDER_FAILED, OWNER_FAILED)
            request.close()
            stream.close()
            with self.pin():
                pass  # Uncertain ownership keeps the provider resident.
            return
        self.assertEqual(request.wait(15000), KEEPALIVE_SUCCESS)
        self.reclaimed(1, 1)
        self.assertEqual(self.count("scheduling_channel_destroyed"), 1)
        # Deferred cleanup ran exactly once and the provider (with its callback) is gone.
        self.check_unloaded()
        self.counters(stream, 2, 0, 0)
        self.stopped(stream)
        self.assertEqual(request.wait(0), KEEPALIVE_SUCCESS)
        request.close()
        stream.close()
        self.order("keepalive_sent", "scheduling_disabled", "channel_detached",
                   "scheduling_channel_destroyed", "control_destroyed", "library_unloaded")

    def detach_failure(self):
        """Retained detach: drain, then PROVIDER_FAILED; explicit retry releases and unloads."""
        session, scheduling, stream = self.owners("sched-rep-detach-fail", 4)
        error(self, FAILED, scheduling.close, n.AMS_MEL_PROVIDER_FAILED, foundation.RETAINED)
        self.assertEqual(self.count("scheduling_channel_destroyed"), 0)
        self.assertEqual(stream.receive(), rep(0x11111111, 1, 2, 1, 3, 4, 5, 6, 7, 2))
        self.assertEqual(stream.receive(), rep(0x33333333, 8, 9, 2, 10, 11, 12, 13, 14, 3))
        error(self, FAILED, lambda: stream.receive(10), n.AMS_MEL_PROVIDER_FAILED, OWNER_FAILED)
        self.assertEqual(self.deliver(valid(5)), 1)
        self.counters(stream, 3, 0, 0)
        self.scope()
        session.close()
        self.assertEqual(self.count("control_destroyed") + self.count("library_unloaded"), 0)
        scheduling.close()  # Only explicit Close retries the retained detach.
        self.assertEqual(self.count("scheduling_channel_destroyed"), 1)
        error(self, FAILED, stream.receive, n.AMS_MEL_PROVIDER_FAILED, OWNER_FAILED)
        stream.close()
        self.check_unloaded()

    def in_flight(self):
        """A non-quiescing provider callback inside the bridge holds physical teardown."""
        self.assertEqual(probe(0), 1)  # Park the next callback inside the bridge.
        session, scheduling, stream = self.owners("sched-rep-in-flight", 2)
        self.assertEqual(probe(1), 1)
        self.scope()
        stream.close()
        session.close()
        self.assertEqual(self.count("control_destroyed"), 0)
        outcome = []
        thread = threading.Thread(target=lambda: outcome.append(scheduling.close()))
        thread.start()
        try:
            self.assertEqual(probe(3), 1)  # Teardown is waiting in the callback drain.
            self.mark("rep_teardown_waiting_for_callback")
            self.assertTrue(thread.is_alive())
            self.assertEqual(self.count("control_destroyed"), 0)
            self.mark("rep_callback_released")
        finally:
            self.assertEqual(probe(2), 1)
            thread.join(30)
        self.assertFalse(thread.is_alive())
        self.assertEqual(outcome, [None])
        self.assertFalse(scheduling.is_open)
        self.assertEqual(self.count("control_destroyed"), 1)
        self.check_unloaded()
        self.order("rep_in_flight_callback_entered", "scheduling_channel_destroyed",
                   "rep_teardown_waiting_for_callback", "rep_callback_released", "control_destroyed")
        self.order("rep_in_flight_callback_entered", "rep_in_flight_callback_returned", "library_unloaded")

    def both_order(self, report_first):
        """Either registration order: separate one-shots, queues, counters, failpoints and closure."""
        self.ack_attempts = 1
        session = self.open("sched-both-basic")
        scheduling = session.open_scheduling_channel(foundation.config())
        if report_first:
            reports = scheduling.open_task_executing(4)
            self.assertEqual(self.registrations(), (1, 0))
            acks = scheduling.open_execute_task_ack(4)
        else:
            acks = scheduling.open_execute_task_ack(4)
            self.assertEqual(self.registrations(), (0, 1))
            reports = scheduling.open_task_executing(4)
        self.assertEqual(self.registrations(), (1, 1))
        open_error(self, INVALID, scheduling.open_task_executing)  # Python one-shot, no native call.
        with self.assertRaises(m.ExecuteTaskAckOpenError):
            scheduling.open_execute_task_ack(4)
        self.assertEqual(self.registrations(), (1, 1))
        scheduling.enable()
        a, b, lost = valid(0xA1), valid(0xB2), valid(0xC3)
        self.assertEqual(self.deliver(a), 1)
        self.assertEqual(self.deliver_ack(0x11, 0x22), 1)
        self.assertEqual(self.deliver(b), 1)
        self.assertEqual(self.deliver_ack(0x33, 0x44), 1)
        self.counters(reports, 2, 0, 0)
        self.counters(acks, 2, 0, 0)
        # An armed TaskExecutingRep allocation failure affects only that family.
        ack_copies = ack_probe(4)
        self.assertEqual(probe(5, 1), 1)
        self.assertEqual(self.deliver_ack(0x55, 0x66), 1)
        self.assertEqual((probe(6), ack_probe(4)), (1, ack_copies + 1))
        self.assertEqual(self.deliver(lost), 1)  # Rejected by the failpoint.
        self.assertEqual(probe(6), 0)
        self.counters(reports, 3, 0, 1)
        self.counters(acks, 3, 0, 0)
        # Malformed TaskExecutingRep input (null and unknown enum) never touches ExecuteTaskAck.
        self.assertEqual(self.deliver(None, 1), 1)
        raw = raw_of(valid(0xD4))
        raw.previous_task_status = 5
        self.assertEqual(self.deliver(raw), 1)
        self.counters(reports, 5, 0, 3)
        self.counters(acks, 3, 0, 0)
        # Malformed ExecuteTaskAck input never touches TaskExecutingRep.
        self.assertEqual(self.deliver_ack(0, 0, 1), 1)
        self.counters(acks, 4, 0, 1)
        self.counters(reports, 5, 0, 3)
        self.assertEqual((reports.receive(), reports.receive()), (a, b))
        error(self, TIMEOUT, reports.receive, n.AMS_MEL_TIMEOUT)
        self.assertEqual(acks.receive(), Ack(0x11, 0x22))
        self.scope()
        # Independent closure: the report stream closes first and acknowledgements continue.
        reports.close()
        self.assertEqual(self.deliver(lost), 1)  # Ignored, never queued.
        self.assertEqual(self.deliver_ack(0x77, 0x88), 1)
        self.assertEqual(tuple(acks.receive() for _ in range(3)),
                         (Ack(0x33, 0x44), Ack(0x55, 0x66), Ack(0x77, 0x88)))
        error(self, TIMEOUT, acks.receive, n.AMS_MEL_TIMEOUT)
        acks.close()
        scheduling.close()
        session.close()
        self.check_unloaded()

    def both_overflow(self):
        """Overflow in one family neither drops nor counts in the other."""
        self.ack_attempts = 1
        session = self.open("sched-both-basic")
        scheduling = session.open_scheduling_channel(foundation.config())
        reports = scheduling.open_task_executing(1)
        acks = scheduling.open_execute_task_ack(3)
        values = (valid(1), valid(2), valid(3))
        for index, value in enumerate(values):
            self.assertEqual(self.deliver(value), 1)
            self.assertEqual(self.deliver_ack(index, index), 1)
        self.counters(reports, 3, 2, 0)
        self.counters(acks, 3, 0, 0)
        self.assertEqual(reports.receive(), values[0])
        self.assertEqual(tuple(acks.receive() for _ in range(3)), tuple(Ack(i, i) for i in range(3)))
        self.assertEqual(self.deliver_ack(9, 9), 1)
        self.assertEqual(self.deliver_ack(10, 10), 1)
        self.assertEqual(self.deliver_ack(11, 11), 1)
        self.assertEqual(self.deliver_ack(12, 12), 1)  # Ack overflow: dropped in its own queue only.
        self.assertEqual(self.deliver(values[1]), 1)
        self.counters(acks, 7, 1, 0)
        self.counters(reports, 4, 2, 0)
        self.assertEqual(reports.receive(), values[1])
        self.scope()
        for owner in (reports, acks, scheduling, session):
            owner.close()
        self.check_unloaded()

    def both_sync_drain(self, ack_closed_first):
        """Both families deliver synchronously, both drain after Scheduling and Session Close."""
        self.ack_attempts = 1
        session = self.open("sched-both-sync")
        scheduling = session.open_scheduling_channel(foundation.config())
        acks = scheduling.open_execute_task_ack(8)
        reports = scheduling.open_task_executing(8)
        self.assertEqual(self.count("scheduling_execute_task_ack_sync_delivered"), 1)
        self.assertEqual(self.count("scheduling_task_executing_sync_delivered"), 1)
        self.counters(reports, 4, 0, 0)
        self.counters(acks, 4, 0, 0)
        self.scope()
        scheduling.close()
        session.close()
        self.check_unloaded()
        first, second = ((acks, ACK_SYNC), (reports, SYNC)) if ack_closed_first else \
            ((reports, SYNC), (acks, ACK_SYNC))
        self.assertEqual(tuple(first[0].receive() for _ in first[1]), first[1])
        self.stopped(first[0])
        first[0].close()
        self.assertEqual(tuple(second[0].receive() for _ in second[1]), second[1])
        self.stopped(second[0])
        second[0].close()

    def both_close_wakes(self):
        """One blocked receiver per family; one Scheduling Close wakes both."""
        self.ack_attempts = 1
        session = self.open("sched-both-basic")
        scheduling = session.open_scheduling_channel(foundation.config())
        reports = scheduling.open_task_executing(2)
        acks = scheduling.open_execute_task_ack(2)
        self.assertEqual((probe(8), ack_probe(8)), (1, 1))
        outcome = {}

        def receiver(name, stream):
            try:
                stream.receive(30000)
            except m.MelError as failure:
                outcome[name] = (failure.kind, failure.native_status)
        threads = [threading.Thread(target=receiver, args=item) for item in (("rep", reports), ("ack", acks))]
        for thread in threads:
            thread.start()
        self.assertEqual((probe(7), ack_probe(7)), (1, 1))  # Both receivers blocked natively.
        self.assertTrue(all(thread.is_alive() for thread in threads))
        self.scope()
        scheduling.close()
        for thread in threads:
            thread.join(30)
            self.assertFalse(thread.is_alive())
        self.assertEqual(outcome, {"rep": (STOPPED, n.AMS_MEL_STREAM_STOPPED),
                                   "ack": (STOPPED, n.AMS_MEL_STREAM_STOPPED)})
        for owner in (reports, acks, session):
            owner.close()
        self.check_unloaded()

    def both_in_flight(self):
        """One parked bridge callback per family; teardown waits for both drains in turn."""
        self.ack_attempts = 1
        self.assertEqual((probe(0), ack_probe(0)), (1, 1))
        session = self.open("sched-both-in-flight")
        scheduling = session.open_scheduling_channel(foundation.config())
        reports = scheduling.open_task_executing(2)
        acks = scheduling.open_execute_task_ack(2)
        self.assertEqual((probe(1), ack_probe(1)), (1, 1))  # Both inside the bridge.
        self.scope()
        reports.close()
        acks.close()
        session.close()
        outcome = []
        thread = threading.Thread(target=lambda: outcome.append(scheduling.close()))
        thread.start()
        try:
            self.assertEqual(ack_probe(3), 1)
            self.mark("ack_drain_observed")
            self.assertTrue(thread.is_alive())
            self.assertEqual(self.count("control_destroyed"), 0)
            self.mark("ack_callback_released")
            self.assertEqual(ack_probe(2), 1)
            self.assertEqual(probe(3), 1)  # Releasing one family does not finish teardown.
            self.mark("rep_drain_observed")
            self.assertTrue(thread.is_alive())
            self.assertEqual(self.count("control_destroyed"), 0)
            self.mark("rep_callback_released")
        finally:
            probe(2)
            ack_probe(2)
            thread.join(30)
        self.assertFalse(thread.is_alive())
        self.assertEqual(outcome, [None])
        self.check_unloaded()
        self.order("scheduling_channel_destroyed", "ack_drain_observed", "ack_callback_released",
                   "rep_drain_observed", "rep_callback_released", "control_destroyed")

    def both_detach_failure(self):
        """A failed detach fails both owners; each drains its own queue then PROVIDER_FAILED."""
        self.ack_attempts = 1
        session = self.open("sched-both-detach-fail")
        scheduling = session.open_scheduling_channel(foundation.config())
        reports = scheduling.open_task_executing(4)
        acks = scheduling.open_execute_task_ack(4)
        queued = valid(0x0123)
        self.assertEqual(self.deliver(queued), 1)
        self.assertEqual(self.deliver_ack(0x99, 0x98), 1)
        self.scope()
        error(self, FAILED, scheduling.close, n.AMS_MEL_PROVIDER_FAILED, foundation.RETAINED)
        self.assertEqual(reports.receive(), queued)
        error(self, FAILED, reports.receive, n.AMS_MEL_PROVIDER_FAILED, OWNER_FAILED)
        self.assertEqual(acks.receive(), Ack(0x99, 0x98))
        error(self, FAILED, acks.receive, n.AMS_MEL_PROVIDER_FAILED, ACK_OWNER_FAILED)
        self.assertEqual(self.deliver(valid(0x0456)), 1)
        self.assertEqual(self.deliver_ack(1, 2), 1)
        self.counters(reports, 2, 0, 0)
        self.counters(acks, 2, 0, 0)
        session.close()
        self.assertEqual(self.count("control_destroyed") + self.count("library_unloaded"), 0)
        scheduling.close()
        self.assertEqual(self.count("scheduling_channel_destroyed"), 1)
        error(self, FAILED, reports.receive, n.AMS_MEL_PROVIDER_FAILED, OWNER_FAILED)
        error(self, FAILED, acks.receive, n.AMS_MEL_PROVIDER_FAILED, ACK_OWNER_FAILED)
        reports.close()
        acks.close()
        self.check_unloaded()

    def foundation_zero(self):
        """Foundation and ExecuteTaskAck operations never register TaskExecutingRep."""
        self.attempts, self.ack_attempts = 0, 1
        with self.open("sched-both-sync") as session, \
                session.open_scheduling_channel(foundation.config()) as scheduling, \
                scheduling.channel_view() as view:
            scheduling.capabilities()
            with scheduling.open_execute_task_ack(8) as acks:
                scheduling.enable()
                view.capabilities()
                error(self, FAILED, view.open_comms_metadata, n.AMS_MEL_PROVIDER_FAILED)
                self.assertEqual(acks.receive(), ACK_SYNC[0])
                self.scope()
        self.assertEqual(self.count("scheduling_task_executing_sync_delivered"), 0)
        self.check_unloaded()


CASES = {
    "fidelity": ("fidelity",),
    "enums": ("enums",),
    "invalid-enums": ("invalid_enums",),
    "attached-sync": ("attached_sync",),
    "enabled": ("enabled",),
    **{"register-" + name: ("registration", name) for name in REGISTRATION},
    "failed-owner": ("failed_owner",),
    "capacity-one": ("capacity_one",),
    "fifo": ("fifo",),
    "close-wakes": ("close_wakes",),
    "scheduling-first": ("scheduling_first",),
    "session-close-first": ("session_first", False),
    "session-gc-first": ("session_first", True),
    "stream-first": ("stream_first",),
    "late": ("late",),
    "gc-parents": ("gc_parents",),
    "common": ("common_independence",),
    "seven": ("seven_independent",),
    "pending": ("pending", False),
    "pending-detach-fail": ("pending", True),
    "detach-fail": ("detach_failure",),
    "in-flight": ("in_flight",),
    "foundation-zero": ("foundation_zero",),
    "both-report-first": ("both_order", True),
    "both-ack-first": ("both_order", False),
    "both-overflow": ("both_overflow",),
    "both-sync-ack-closed-first": ("both_sync_drain", True),
    "both-sync-report-closed-first": ("both_sync_drain", False),
    "both-close-wakes": ("both_close_wakes",),
    "both-in-flight": ("both_in_flight",),
    "both-detach-fail": ("both_detach_failure",),
}


class CompiledMockTests(unittest.TestCase):
    def isolated(self, *cases):
        for case in cases:
            with self.subTest(case=case):
                result = subprocess.run([sys.executable, "-W", "error", __file__, case],
                                        capture_output=True, text=True, timeout=90)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_fidelity_enums_registration_and_one_shot(self):
        self.isolated("fidelity", "enums", "invalid-enums", "attached-sync", "enabled", "failed-owner",
                      "foundation-zero")

    def test_provider_refusal_exception_and_unknown_results(self):
        self.isolated(*("register-" + name for name in REGISTRATION))

    def test_bounded_fifo_overflow_counters_and_wake(self):
        self.isolated("capacity-one", "fifo", "close-wakes")

    def test_closure_orders_and_parent_independence(self):
        self.isolated("scheduling-first", "session-close-first", "session-gc-first", "stream-first",
                      "late", "gc-parents")

    def test_common_independence_and_pending_requests(self):
        self.isolated("common", "seven", "pending", "pending-detach-fail")

    def test_retained_detach_and_in_flight_callback(self):
        self.isolated("detach-fail", "in-flight")

    def test_execute_task_ack_independence(self):
        self.isolated("both-report-first", "both-ack-first", "both-overflow", "both-sync-ack-closed-first",
                      "both-sync-report-closed-first", "both-close-wakes", "both-in-flight",
                      "both-detach-fail")


if __name__ == "__main__":
    method, *arguments = CASES[sys.argv[1]]
    scenario = Scenario(method)
    operation = getattr(scenario, method)
    setattr(scenario, method, lambda: operation(*arguments))
    result = unittest.TextTestRunner().run(scenario)
    sys.exit(0 if result.wasSuccessful() else 1)
