"""PY-MEL-032: Scheduling ExecuteTaskAck reception, hostile FFI and isolated lifetimes.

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
from ams_mel import _native as n, _scheduling_execute_task_ack as impl
from test_common_channel import HIGH, HIGH_REPORT, KEEPALIVE_SUCCESS, assert_owned_graph
from test_ir_health import provider
import test_ir_scheduling_foundation as foundation


P = "ams_mel_ir_scheduling_execute_task_ack_"
OPEN, RECEIVE, COUNTERS = P + "open", P + "receive", P + "get_counters"
CLOSE, VIEW, RELEASE = P + "close", P + "event_view", P + "event_close"
RAW = n.IrExecuteTaskAckV1
MAX = 0xFFFFFFFF
Ack, Counters = m.ExecuteTaskAck, m.ExecuteTaskAckCounters
SYNC = (Ack(0, 0), Ack(MAX, MAX), Ack(0x80000000, 0x80000001), Ack(7, 0xFFFFFFF0))
INVALID = m.ErrorKind.INVALID_ARGUMENT
PROTOCOL = m.ErrorKind.PROTOCOL_INCONSISTENCY
FAILED = m.ErrorKind.PROVIDER_FAILED
TIMEOUT = m.ErrorKind.TIMEOUT
STOPPED = m.ErrorKind.STREAM_STOPPED
NOT_ELIGIBLE = "Scheduling owner is not eligible or ExecuteTaskAck was already attempted"
OWNER_FAILED = "Scheduling channel cleanup failed; ExecuteTaskAck owner failed"
REGISTERED = "scheduling_execute_task_ack_registration_attempted"


def error(test, kind, operation, status=None, message=None):
    with test.assertRaises(m.MelError) as caught:
        operation()
    test.assertIs(caught.exception.kind, kind)
    test.assertEqual(caught.exception.native_status, status)
    if message is not None:
        test.assertEqual(caught.exception.diagnostic, message)
    return caught.exception


def open_error(test, kind, operation, status=None, message=None, registration=None):
    failure = error(test, kind, operation, status, message)
    test.assertIs(type(failure), m.ExecuteTaskAckOpenError)
    test.assertIs(failure.registration, registration)
    return failure


def write_diagnostic(output, capacity, required, message=b""):
    if output is not None and capacity:
        c.memmove(output, message + b"\0", min(capacity, len(message) + 1))
    if required is not None:
        c.cast(required, c.POINTER(c.c_size_t))[0] = len(message) + 1


@contextmanager
def scheduling_for(scenario="sched-ack-sync"):
    with m.Session.open(provider(), scenario, "") as session:
        with session.open_scheduling_channel(foundation.config()) as scheduling:
            yield session, scheduling


@contextmanager
def owners(scenario="sched-ack-sync", capacity=16):
    with scheduling_for(scenario) as (session, scheduling):
        with scheduling.open_execute_task_ack(capacity) as stream:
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
            m.SchedulingChannel.open_execute_task_ack:
                "(self, queue_capacity: 'int' = 16) -> 'ExecuteTaskAckStream'",
            m.ExecuteTaskAckStream.receive: "(self, timeout_ms: 'int' = 0) -> 'ExecuteTaskAck'",
            m.ExecuteTaskAckStream.counters: "(self) -> 'ExecuteTaskAckCounters'",
            m.ExecuteTaskAckStream.close: "(self) -> 'None'",
            Ack: "(command_id: 'int', request_id: 'int') -> None",
            Counters: "(events_received: 'int', events_dropped_queue_full: 'int', "
                      "malformed_or_unsupported: 'int') -> None",
        }
        for function, signature in signatures.items():
            self.assertEqual(str(inspect.signature(function)), signature)
        for cls in (Ack, Counters, m.ExecuteTaskAckOpenError, m.ExecuteTaskAckStream):
            self.assertIs(getattr(impl, cls.__name__), cls)
            self.assertIs(getattr(m.ir, cls.__name__), cls)
            self.assertEqual(cls.__module__, "ams_mel")
        self.assertEqual({name for name in dir(m.ExecuteTaskAckStream) if not name.startswith("_")},
                         {"is_open", "receive", "counters", "close"})
        self.assertIsInstance(inspect.getattr_static(m.ExecuteTaskAckStream, "is_open"), property)
        with self.assertRaises(TypeError):
            m.ExecuteTaskAckStream()
        for value in (*SYNC, Counters((1 << 64) - 1, 0, 1)):
            self.assertEqual(pickle.loads(pickle.dumps(value)), value)
            assert_owned_graph(self, value)
            with self.assertRaises(dataclasses.FrozenInstanceError):
                setattr(value, dataclasses.fields(value)[0].name, 1)

    def test_value_constructor_validates_full_uint32_range(self):
        self.assertEqual(Ack(MAX, 0), Ack(MAX, 0))
        self.assertNotEqual(Ack(1, 2), Ack(2, 1))
        for bad in (-1, MAX + 1, True, 1.0, None, "1"):
            for args in ((bad, 0), (0, bad)):
                with self.subTest(args=args):
                    error(self, INVALID, lambda: Ack(*args))

    def test_open_error_carries_exact_return_and_is_mel_error(self):
        failure = m.ExecuteTaskAckOpenError(FAILED, "x", 2, n.AMS_MEL_PROVIDER_FAILED,
                                            m.CommandReturn.NOT_IMPLEMENTED)
        self.assertIsInstance(failure, m.MelError)
        self.assertEqual((failure.kind, failure.diagnostic, failure.diagnostic_required,
                          failure.native_status, failure.registration),
                         (FAILED, "x", 2, n.AMS_MEL_PROVIDER_FAILED, m.CommandReturn.NOT_IMPLEMENTED))
        self.assertIsNone(m.ExecuteTaskAckOpenError(INVALID, "y").registration)


class Forged(int):
    """Hostile int subclass: every comparison claims to be in range and nonzero."""

    def __lt__(self, other):
        return False

    def __gt__(self, other):
        return False

    def __le__(self, other):
        return True

    def __ge__(self, other):
        return True

    def __eq__(self, other):
        return False

    def __ne__(self, other):
        return True

    __hash__ = int.__hash__


class Benign(int):
    """An int subclass with no overrides; still refused (exact int policy)."""


SUBCLASS_VALUES = (Forged(-1), Forged(1 << 64), Forged(1 << 32), Forged(0), Forged(1), Benign(1))


class HostileIntegerTests(unittest.TestCase):
    def test_forged_values_would_wrap_at_the_ctypes_boundary(self):
        # Establishes why validation alone is insufficient for subclasses.
        self.assertEqual(c.c_size_t(Forged(-1)).value, (1 << (8 * c.sizeof(c.c_size_t))) - 1)
        self.assertEqual(c.c_uint32(Forged(1 << 32)).value, 0)
        self.assertFalse(Forged(0) == 0)

    def test_integer_subclass_capacity_refused_without_native_call_or_one_shot(self):
        with scheduling_for() as (_, scheduling):
            with mock.patch.object(n, OPEN) as opened:
                for value in SUBCLASS_VALUES:
                    with self.subTest(value=repr(value)):
                        failure = open_error(self, INVALID, lambda: scheduling.open_execute_task_ack(value),
                                             message="queue_capacity must be an exact int")
                        self.assertIsNone(failure.registration)
                opened.assert_not_called()
            self.assertFalse(getattr(scheduling, "_execute_task_ack_attempted", False))
            with mock.patch.object(n, OPEN, wraps=getattr(n, OPEN)) as opened:
                with scheduling.open_execute_task_ack(8) as stream:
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

    def test_integer_subclass_identifiers_refused_at_construction(self):
        for value in SUBCLASS_VALUES:
            for args in ((value, 0), (0, value)):
                with self.subTest(args=tuple(map(repr, args))):
                    error(self, INVALID, lambda: Ack(*args))
        value = Ack(MAX, 0)
        self.assertIs(type(value.command_id), int)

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
                        scheduling._execute_task_ack_attempted = True
                    return real(call)
                close = mock.Mock(wraps=getattr(n, CLOSE))
                with mock.patch.object(impl, "_call_with_diagnostic", side_effect=prepare_then_interfere), \
                        mock.patch.object(n, OPEN) as opened, \
                        mock.patch.object(m.ExecuteTaskAckStream, "_close_function", staticmethod(close)):
                    open_error(self, INVALID, scheduling.open_execute_task_ack)
                    opened.assert_not_called()
                    gc.collect()
                    close.assert_not_called()  # No owner was ever published.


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
                self.assertIs(type(value), Ack)
                self.assertIs(type(value.command_id), int)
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
                        open_error(self, INVALID, lambda: scheduling.open_execute_task_ack(capacity))
                opened.assert_not_called()
            with scheduling.open_execute_task_ack(c.c_size_t(-1).value) as stream:
                self.assertEqual(stream.receive(), SYNC[0])
            with mock.patch.object(n, OPEN) as opened:
                open_error(self, INVALID, scheduling.open_execute_task_ack, message=(
                    "ExecuteTaskAck registration is one-shot"))
                opened.assert_not_called()

    def test_closed_parent_refused_without_native_call(self):
        with scheduling_for() as (_, scheduling):
            scheduling.close()
            with mock.patch.object(n, OPEN) as opened:
                open_error(self, INVALID, scheduling.open_execute_task_ack)
                opened.assert_not_called()

    def test_timeout_validation_and_exact_uint32_forwarding(self):
        with owners() as (_, _, stream):
            with mock.patch.object(n, RECEIVE) as receive:
                for timeout in (-1, 1 << 32, True, 1.5, None, "0"):
                    error(self, INVALID, lambda: stream.receive(timeout))
                receive.assert_not_called()
            with mock.patch.object(n, RECEIVE, wraps=getattr(n, RECEIVE)) as receive:
                for timeout in (0, 1, MAX):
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

    def test_all_identifier_extremes_copied_without_borrowed_storage(self):
        for command, request in ((0, 0), (MAX, MAX), (MAX, 0), (0, MAX), (0x80000000, 0x7FFFFFFF),
                                 (0x00010000, 0x0000FFFF), (0x12345678, 0x12345678)):
            raw = RAW(command, request)
            with self.subTest(command=command, request=request), owners() as (_, _, stream), \
                    inject_view(c.pointer(raw)):
                copied = stream.receive()
            c.memset(c.byref(raw), 0x5A, c.sizeof(raw))
            self.assertEqual(copied, Ack(command, request))


class HostileFFITests(unittest.TestCase):
    def test_null_misaligned_and_overflowing_event_views_release_once(self):
        backing = c.create_string_buffer(c.sizeof(RAW) + c.alignment(RAW))
        end = (1 << (8 * c.sizeof(c.c_void_p))) - c.alignment(RAW)
        for address in (None, c.addressof(backing) + 1, end):
            with self.subTest(address=address), owners() as (_, _, stream), \
                    inject_view(c.cast(address, c.POINTER(RAW))), \
                    mock.patch.object(n, RELEASE, wraps=getattr(n, RELEASE)) as release:
                error(self, PROTOCOL, stream.receive)
                self.assertEqual(release.call_count, 1)
                self.assertFalse(release.call_args.args[0]._obj.value)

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
                with mock.patch.object(impl, "_ack_from_raw", side_effect=original), \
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
                retained = n.IrSchedulingAckEventHandle()

                def release(output, diag, capacity, required):
                    if case == "retained":
                        retained.value = c.cast(output, c.POINTER(n.IrSchedulingAckEventHandle))[0]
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
        for target, name in ((impl, "_call_with_diagnostic"), (n, "IrSchedulingAckMetadataHandle"),
                             (impl.ctypes, "byref")):
            with self.subTest(name=name), scheduling_for() as (_, scheduling):
                original = MemoryError(name)
                with mock.patch.object(target, name, side_effect=original), \
                        mock.patch.object(n, OPEN) as opened:
                    with self.assertRaises(MemoryError) as caught:
                        scheduling.open_execute_task_ack()
                    self.assertIs(caught.exception, original)
                    opened.assert_not_called()
                with scheduling.open_execute_task_ack() as stream:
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
                    failure = open_error(self, FAILED, scheduling.open_execute_task_ack,
                                         n.AMS_MEL_PROVIDER_FAILED, "provider rejected", value)
                    self.assertEqual(failure.diagnostic_required, len("provider rejected") + 1)
                    open_error(self, INVALID, scheduling.open_execute_task_ack)
                    self.assertEqual(native.call_count, 1)
                self.assertTrue(scheduling.is_open)

    def test_native_open_exception_is_one_shot_without_invented_return(self):
        with scheduling_for() as (_, scheduling):
            with mock.patch.object(n, OPEN, side_effect=RuntimeError("uncertain invocation")) as native:
                with self.assertRaisesRegex(RuntimeError, "uncertain invocation"):
                    scheduling.open_execute_task_ack()
                open_error(self, INVALID, scheduling.open_execute_task_ack)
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
                            "unknown": 77, "unpublished": MAX, "rejection": int(m.CommandReturn.FAIL)}[case]
                    if case == "failure":
                        return n.AMS_MEL_PROVIDER_FAILED
                    if case == "diagnostic":
                        c.cast(required, c.POINTER(c.c_size_t))[0] = 0
                    return status
                close = mock.Mock(wraps=getattr(n, CLOSE))
                with mock.patch.object(n, OPEN, side_effect=opened), \
                        mock.patch.object(m.ExecuteTaskAckStream, "_close_function", staticmethod(close)):
                    failure = error(self, FAILED if case == "failure" else PROTOCOL,
                                    scheduling.open_execute_task_ack,
                                    n.AMS_MEL_PROVIDER_FAILED if case == "failure" else None)
                    self.assertIs(type(failure), m.ExecuteTaskAckOpenError)
                    self.assertIs(failure.registration,
                                  None if case in ("unknown", "unpublished") else
                                  m.CommandReturn.FAIL if case == "rejection" else m.CommandReturn.SUCCESS)
                    gc.collect()
                    # A real owner published before the fault is released exactly once.
                    self.assertEqual(close.call_count, 0 if case == "no-owner" else 1)
                open_error(self, INVALID, scheduling.open_execute_task_ack)

    def test_failed_open_unexpected_owner_cleanup_once_preserving_details(self):
        with scheduling_for() as (_, scheduling):
            native, native_close = getattr(n, OPEN), getattr(n, CLOSE)
            retained = n.IrSchedulingAckMetadataHandle()

            def opened(*args):
                native(*args)
                write_diagnostic(args[-3], args[-2], args[-1], b"primary")
                return n.AMS_MEL_PROVIDER_FAILED

            def close(output, *args):
                retained.value = c.cast(output, c.POINTER(n.IrSchedulingAckMetadataHandle))[0]
                raise RuntimeError("secondary")
            cleanup = mock.Mock(side_effect=close)
            try:
                with mock.patch.object(n, OPEN, side_effect=opened), \
                        mock.patch.object(m.ExecuteTaskAckStream, "_close_function", staticmethod(cleanup)):
                    failure = open_error(self, FAILED, scheduling.open_execute_task_ack,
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
                stream = scheduling.open_execute_task_ack()
                native = getattr(n, CLOSE)
                retained = n.IrSchedulingAckMetadataHandle()

                def close(output, diag, capacity, required):
                    if case == "retained":
                        retained.value = c.cast(output, c.POINTER(n.IrSchedulingAckMetadataHandle))[0]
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
            stream = scheduling.open_execute_task_ack()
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
            stream = scheduling.open_execute_task_ack()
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
        path = Path(__file__).resolve().parents[2] / "docs/py-mel-032-scheduling-execute-task-ack.md"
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


def probe(operation, value=0):
    """Test-facade ExecuteTaskAck failpoints; compiled out of production builds."""
    return foundation.bind(n._LIBRARY, "ams_mel_test_scheduling_execute_task_ack_probe",
                           c.c_uint, c.c_size_t)(operation, value)


REGISTRATION = {
    "not-supported": ("sched-basic", FAILED, n.AMS_MEL_PROVIDER_FAILED, m.CommandReturn.NOT_SUPPORTED,
                      "provider does not support ExecuteTaskAck callback"),
    "fail": ("sched-ack-register-fail", FAILED, n.AMS_MEL_PROVIDER_FAILED, m.CommandReturn.FAIL,
             "ExecuteTaskAck callback registration failed"),
    "not-implemented": ("sched-ack-register-not-implemented", FAILED, n.AMS_MEL_PROVIDER_FAILED,
                        m.CommandReturn.NOT_IMPLEMENTED, "ExecuteTaskAck callback registration failed"),
    "unknown": ("sched-ack-register-unknown", FAILED, n.AMS_MEL_PROVIDER_FAILED, None,
                "provider returned an unknown ExecuteTaskAck registration result"),
    "throw": ("sched-ack-register-throw", m.ErrorKind.PROVIDER_EXCEPTION, n.AMS_MEL_PROVIDER_EXCEPTION,
              None, "provider exception during ExecuteTaskAck registration"),
}
UNRELATED_HOOKS = ("mock_scheduling_specific_calls", "mock_scheduling_rep_registrations",
                   "mock_scheduling_stare_calls", "mock_scheduling_scan_calls",
                   "mock_scheduling_track_calls", "mock_scheduling_abort_calls", "mock_prioritized_calls")


class Scenario(foundation.MockScenario):
    """Only executed in fresh subprocesses: provider globals and unload are process-local."""

    attempts = 1

    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory(prefix="py-sched-ack-"))
        self.log = Path(directory) / "events"
        self.enterContext(mock.patch.dict(os.environ, AMS_MEL_TEST_LIFETIME_LOG=str(self.log)))
        # Every other Scheduling-specific native operation stays unreachable.
        self.spies = [self.enterContext(mock.patch.object(n, name, side_effect=AssertionError(name)))
                      for name in foundation.FORBIDDEN_FFI if name != OPEN]
        self.addCleanup(self.check_scope)

    def check_scope(self):
        events = self.events()
        self.assertTrue((foundation.FORBIDDEN_EVENTS - {REGISTERED}).isdisjoint(events), events)
        self.assertEqual(events.count(REGISTERED), self.attempts)
        for spy in self.spies:
            spy.assert_not_called()

    def scope(self):
        """Provider-side negative controls, read while the provider is resident."""
        with self.pin() as library:
            for name in UNRELATED_HOOKS:
                self.assertEqual(foundation.bind(library, name, result=c.c_uint)(), 0, name)
            self.assertEqual(foundation.bind(library, "mock_scheduling_ack_registrations",
                                             result=c.c_uint)(), self.attempts)

    def deliver(self, command, request, mode=0):
        with self.pin() as library:
            hook = foundation.bind(library, "mock_scheduling_ack_deliver", c.c_uint32, c.c_uint32, c.c_uint)
            return hook(command, request, mode)

    def mark(self, event):
        with self.log.open("a", encoding="utf-8") as log:
            log.write(event + "\n")

    def counters(self, stream, *expected):
        self.assertEqual(stream.counters(), Counters(*expected))

    def stopped(self, stream, timeout=0):
        error(self, STOPPED, lambda: stream.receive(timeout), n.AMS_MEL_STREAM_STOPPED)

    def owners(self, scenario, capacity, limit=4):
        session = self.open(scenario, limit)
        scheduling = session.open_scheduling_channel(foundation.config())
        return session, scheduling, scheduling.open_execute_task_ack(capacity)

    def fidelity(self):
        """Full-width, duplicate and FIFO values outlive every owner and provider unload."""
        values = ((0, 0), (MAX, MAX), (0x80000000, 1), (0x00010000, 0x0000FFFF),
                  (0x12345678, 0x9ABCDEF0), (0xFFFE0001, 0x0001FFFE), (0x12345678, 0x9ABCDEF0),
                  (0x12345678, 0x9ABCDEF0), (7, 7))
        session, scheduling, stream = self.owners("sched-ack-basic", len(values))
        self.counters(stream, 0, 0, 0)
        error(self, TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
        for value in values:
            # The mock overwrites and destroys its payload after callback return.
            self.assertEqual(self.deliver(*value), 1)
        self.counters(stream, len(values), 0, 0)
        received = tuple(stream.receive() for _ in values)
        error(self, TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
        self.scope()
        stream.close()
        scheduling.close()
        session.close()
        self.check_unloaded()
        self.assertEqual(received, tuple(Ack(*value) for value in values))
        for value in received:
            assert_owned_graph(self, value)
            self.assertEqual(pickle.loads(pickle.dumps(value)), value)

    def attached_sync(self):
        """Attached registration with synchronous delivery; one shot after success."""
        session, scheduling, stream = self.owners("sched-ack-sync", 8)
        self.assertEqual(self.count("scheduling_execute_task_ack_sync_delivered"), 1)
        self.assertEqual(self.count("scheduling_enabled"), 0)
        self.counters(stream, 4, 0, 0)
        with mock.patch.object(n, OPEN, wraps=getattr(n, OPEN)) as opened:
            open_error(self, INVALID, scheduling.open_execute_task_ack)
            opened.assert_not_called()
        scheduling.enable()
        self.assertEqual(tuple(stream.receive() for _ in SYNC), SYNC)
        self.assertEqual(self.deliver(0xDEADBEEF, 0x00C0FFEE), 1)
        self.assertEqual(stream.receive(), Ack(0xDEADBEEF, 0x00C0FFEE))
        self.counters(stream, 5, 0, 0)
        self.scope()
        with stream, scheduling, session:
            pass
        self.order("scheduling_enabled", "scheduling_disabled", *foundation.DESTROY)
        self.check_unloaded()

    def enabled(self):
        """Registration on an Enabled owner is permitted and never re-enables."""
        with self.open("sched-ack-basic") as session, \
                session.open_scheduling_channel(foundation.config()) as scheduling:
            scheduling.enable()
            with scheduling.open_execute_task_ack(2) as stream:
                self.assertEqual(self.deliver(1, MAX), 1)
                self.assertEqual(stream.receive(), Ack(1, MAX))
                self.scope()
        self.assertEqual(self.count("scheduling_enabled"), 1)
        self.check_unloaded()

    def registration(self, name):
        """Refusal, exception and unknown results consume the attempt; Scheduling stays usable."""
        scenario, kind, status, value, message = REGISTRATION[name]
        with self.open(scenario) as session, \
                session.open_scheduling_channel(foundation.config()) as scheduling:
            failure = open_error(self, kind, scheduling.open_execute_task_ack, status, message, value)
            self.assertEqual(failure.diagnostic_required, len(message) + 1)
            self.assertEqual(self.count(REGISTERED), 1)
            with mock.patch.object(n, OPEN, wraps=getattr(n, OPEN)) as opened:
                open_error(self, INVALID, scheduling.open_execute_task_ack)
                opened.assert_not_called()
            self.assertIn(self.deliver(5, 6), (0, 1))  # A retained callback cannot enqueue.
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
            open_error(self, INVALID, scheduling.open_execute_task_ack,
                       n.AMS_MEL_INVALID_ARGUMENT, NOT_ELIGIBLE)
            self.scope()
        self.check_unloaded()

    def capacity_one(self):
        """DROP-INCOMING, null payloads, copy failure, counter preservation and wake by delivery."""
        session, scheduling, stream = self.owners("sched-ack-basic", 1)
        self.assertEqual(self.deliver(0x10000001, 0x20000002), 1)
        self.counters(stream, 1, 0, 0)
        copies = probe(4)
        self.assertEqual(probe(5, 1), 1)  # Arm one native snapshot allocation failure.
        self.assertEqual(self.deliver(0x30000003, 0x40000004), 1)
        self.counters(stream, 2, 1, 0)
        self.assertEqual(self.deliver(0, 0, 1), 1)  # Null payload while full: malformed.
        self.counters(stream, 3, 1, 1)
        self.assertEqual(self.deliver(MAX, MAX), 1)
        self.counters(stream, 4, 2, 1)
        self.assertEqual((probe(6), probe(4)), (1, copies))  # Full queue allocates nothing.
        self.assertEqual(stream.receive(), Ack(0x10000001, 0x20000002))  # Earliest retained.
        self.assertEqual(self.deliver(0, 0, 1), 1)  # Null with space: still no allocation.
        self.counters(stream, 5, 2, 2)
        self.assertEqual(self.deliver(0x50000005, 0x60000006), 1)  # Armed copy failure.
        self.assertEqual((probe(6), probe(4)), (0, copies + 1))
        self.counters(stream, 6, 2, 3)
        error(self, TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
        self.assertEqual(self.deliver(0x50000005, 0x60000006), 1)
        self.assertEqual(stream.receive(), Ack(0x50000005, 0x60000006))
        self.counters(stream, 7, 2, 3)
        error(self, TIMEOUT, lambda: stream.receive(20), n.AMS_MEL_TIMEOUT)
        # A blocked native Receive (asynchronous producer thread) is woken by delivery.
        self.assertEqual(probe(8), 1)
        results = []

        def producer():
            results.append(probe(7))
            results.append(self.deliver(0x0000F00D, 0xFFFF0FF2))
        thread = threading.Thread(target=producer)
        thread.start()
        value = stream.receive(30000)
        thread.join(30)
        self.assertFalse(thread.is_alive())
        self.assertEqual((results, value), ([1, 1], Ack(0x0000F00D, 0xFFFF0FF2)))
        self.counters(stream, 8, 2, 3)  # Receive never resets counters.
        self.scope()
        stream.close()
        scheduling.close()
        session.close()
        self.check_unloaded()

    def fifo(self):
        """Larger queue keeps arrival order up to capacity and drops only the excess."""
        session, scheduling, stream = self.owners("sched-ack-basic", 3)
        copies = probe(4)
        for tag in range(40, 45):
            self.assertEqual(self.deliver(tag, 0x80000000 | tag), 1)
        self.counters(stream, 5, 2, 0)
        self.assertEqual(probe(4), copies + 3)
        self.assertEqual([stream.receive() for _ in range(3)],
                         [Ack(tag, 0x80000000 | tag) for tag in range(40, 43)])
        error(self, TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
        stream.close()  # Consumption ends; the provider keeps its callback.
        self.assertEqual(self.deliver(1, 1), 1)
        self.assertTrue(scheduling.is_open)
        scheduling.enable()
        self.scope()
        scheduling.close()
        session.close()
        self.order("scheduling_enabled", "scheduling_disabled", *foundation.DESTROY)
        self.check_unloaded()

    def close_wakes(self):
        """Scheduling Close wakes a blocked Receive with STREAM_STOPPED, long before timeout."""
        session, scheduling, stream = self.owners("sched-ack-basic", 2)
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
        """Scheduling and Session Close stop admission; queued values still drain in order."""
        session, scheduling, stream = self.owners("sched-ack-sync", 8)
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
        session, scheduling, stream = self.owners("sched-ack-basic", 4)
        reference = weakref.ref(session)
        if not collect:
            session.close()
        del session
        gc.collect()
        self.assertIsNone(reference())
        self.assertEqual(self.count("control_destroyed") + self.count("scheduling_channel_destroyed"), 0)
        self.assertEqual(self.deliver(0xCAFEF00D, 0x0000BEEF), 1)
        self.assertEqual(stream.receive(), Ack(0xCAFEF00D, 0x0000BEEF))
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
        session, scheduling, stream = self.owners("sched-ack-late-closed", 8)
        first = stream.receive()
        stream.close()
        stream.close()
        self.mark("ack_owner_closed")
        self.assertEqual(self.deliver(9, 10), 1)  # Still registered: counted nowhere visible.
        self.assertTrue(scheduling.is_open)
        scheduling.enable()
        self.assertEqual(scheduling.capabilities(), foundation.expected_capability())
        self.scope()
        scheduling.close()
        session.close()
        self.order("ack_owner_closed", "late_ack_callback_invoked", "late_ack_callback_returned",
                   "scheduling_channel_destroyed", "control_destroyed", "library_unloaded")
        self.check_unloaded()
        self.assertEqual(first, SYNC[0])

    def late(self):
        """A late callback during channel destruction is counted, never queued."""
        session, scheduling, stream = self.owners("sched-ack-late", 8)
        self.scope()
        scheduling.close()
        self.assertEqual(self.count("late_ack_callback_returned"), 1)
        self.counters(stream, 5, 0, 0)
        self.assertEqual(tuple(stream.receive() for _ in SYNC), SYNC)
        self.stopped(stream)
        session.close()
        stream.close()
        self.order("late_ack_callback_invoked", "late_ack_callback_returned",
                   "scheduling_channel_destroyed", "control_destroyed", "library_unloaded")
        self.check_unloaded()

    def gc_parents(self):
        """Collecting the public Scheduling owner and Session runs cleanup; the stream retains neither."""
        session, scheduling, stream = self.owners("sched-ack-sync", 8)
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
        """Inherited requests and ChannelCommsTestRep reception neither register nor consume acks."""
        with self.open("sched-ack-basic") as session, \
                session.open_scheduling_channel(foundation.config()) as scheduling, \
                scheduling.channel_view() as view:
            scheduling.enable()
            error(self, FAILED, view.open_comms_metadata, n.AMS_MEL_PROVIDER_FAILED,
                  "ChannelCommsTestRep registration NotSupported")
            self.assertEqual(self.count(REGISTERED), 0)
            with scheduling.open_execute_task_ack(4) as stream:
                self.assertEqual(self.requests(scheduling), 0)  # Registration is not a request.
                with closing(view.send_keepalive()) as keepalive, \
                        closing(view.submit_comms_test(HIGH)) as comms:
                    self.assertEqual(self.requests(scheduling), 2)
                    # An acknowledgement carrying the CommsTest identifiers is only data.
                    self.assertEqual(self.deliver(HIGH.command_id, HIGH.request_id), 1)
                    self.counters(stream, 1, 0, 0)
                    self.release(1)
                    self.release(2)
                    self.assertEqual(keepalive.wait(15000), KEEPALIVE_SUCCESS)
                    self.assertEqual(comms.wait(15000), HIGH_REPORT)
                    self.reclaimed(1, 1)
                    self.reclaimed(2, 1)
                    self.assertEqual(self.requests(scheduling), 0)
                self.counters(stream, 1, 0, 0)
                self.assertEqual(stream.receive(), Ack(HIGH.command_id, HIGH.request_id))
                self.scope()
        self.assertEqual(self.count("common_comms_registration"), 1)
        self.check_unloaded()

    def seven_independent(self):
        """With working inherited reception, each family receives only its own metadata."""
        with self.open("common-meta-scheduling-seven") as session, \
                session.open_scheduling_channel(foundation.config()) as scheduling, \
                scheduling.channel_view() as view:
            with view.open_comms_metadata(8) as comms:
                self.assertEqual(self.count(REGISTERED), 0)
                with scheduling.open_execute_task_ack(8) as stream:
                    self.counters(stream, 4, 0, 0)
                    self.assertEqual(comms.counters(), m.CommsMetadataCounters(0, 0, 0))
                    scheduling.enable()
                    self.counters(stream, 5, 0, 0)
                    self.assertEqual(comms.counters(), m.CommsMetadataCounters(1, 0, 0))
                    self.assertEqual(tuple(stream.receive() for _ in range(5)), SYNC + (Ack(71, 72),))
                    self.assertEqual(comms.receive(), m.CommsTestReport(71, 72))
                    error(self, TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
                    error(self, TIMEOUT, comms.receive, n.AMS_MEL_TIMEOUT)
        self.assertEqual(self.count("common_comms_registration"), 1)

    def pending(self, detach_fails):
        """Pending common request defers teardown; logical stop is immediate; reclamation unloads."""
        scenario = "sched-ack-deferred-detach-fail" if detach_fails else "sched-ack-basic"
        session = self.open(scenario, 1)
        scheduling = session.open_scheduling_channel(foundation.config())
        scheduling.enable()
        stream = scheduling.open_execute_task_ack(4)
        view = scheduling.channel_view()
        request = view.send_keepalive()
        self.wait_probe(1, 4, 1)
        self.assertEqual(self.deliver(0x00000ABC, 0x00000DEF), 1)
        self.scope()
        view.close()
        scheduling.close()
        session.close()
        for event in ("scheduling_disabled", "channel_detached", "scheduling_channel_destroyed",
                      "control_destroyed"):
            self.assertEqual(self.count(event), 0, event)
        self.assertEqual(stream.receive(), Ack(0x00000ABC, 0x00000DEF))
        self.stopped(stream)
        self.assertEqual(self.deliver(0x123, 0x456), 1)  # Still registered: counted, never queued.
        self.counters(stream, 2, 0, 0)
        self.stopped(stream)
        error(self, TIMEOUT, lambda: request.wait(0), n.AMS_MEL_TIMEOUT)
        self.release(1)
        if detach_fails:
            error(self, FAILED, lambda: request.wait(15000), n.AMS_MEL_PROVIDER_FAILED)
            self.reclaimed(1, 1)
            self.assertEqual(self.count("channel_detach_failed"), 1)
            self.assertEqual(self.count("scheduling_channel_destroyed"), 0)
            self.assertEqual(self.deliver(7, 8), 1)  # Permanently retained graph stays memory-safe.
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
        session, scheduling, stream = self.owners("sched-ack-detach-fail", 4)
        error(self, FAILED, scheduling.close, n.AMS_MEL_PROVIDER_FAILED, foundation.RETAINED)
        self.assertEqual(self.count("scheduling_channel_destroyed"), 0)
        self.assertEqual(stream.receive(), Ack(0x11111111, 0x22222222))
        self.assertEqual(stream.receive(), Ack(0x33333333, 0x44444444))
        error(self, FAILED, lambda: stream.receive(10), n.AMS_MEL_PROVIDER_FAILED, OWNER_FAILED)
        self.assertEqual(self.deliver(5, 6), 1)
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
        session, scheduling, stream = self.owners("sched-ack-in-flight", 2)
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
            self.mark("ack_teardown_waiting_for_callback")
            self.assertTrue(thread.is_alive())
            self.assertEqual(self.count("control_destroyed"), 0)
            self.mark("ack_callback_released")
        finally:
            self.assertEqual(probe(2), 1)
            thread.join(30)
        self.assertFalse(thread.is_alive())
        self.assertEqual(outcome, [None])
        self.assertFalse(scheduling.is_open)
        self.assertEqual(self.count("control_destroyed"), 1)
        self.check_unloaded()
        self.order("ack_in_flight_callback_entered", "scheduling_channel_destroyed",
                   "ack_teardown_waiting_for_callback", "ack_callback_released", "control_destroyed")
        self.order("ack_in_flight_callback_entered", "ack_in_flight_callback_returned", "library_unloaded")

    def foundation_zero(self):
        """Foundation operations never register ExecuteTaskAck or reach unrelated operations."""
        self.attempts = 0
        with self.open("sched-ack-sync") as session, \
                session.open_scheduling_channel(foundation.config()) as scheduling, \
                scheduling.channel_view() as view:
            scheduling.capabilities()
            scheduling.enable()
            view.capabilities()
            error(self, FAILED, view.open_comms_metadata, n.AMS_MEL_PROVIDER_FAILED)
            self.scope()
        self.assertEqual(self.count("scheduling_execute_task_ack_sync_delivered"), 0)
        self.check_unloaded()


CASES = {
    "fidelity": ("fidelity",),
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
}


class CompiledMockTests(unittest.TestCase):
    def isolated(self, *cases):
        for case in cases:
            with self.subTest(case=case):
                result = subprocess.run([sys.executable, "-W", "error", __file__, case],
                                        capture_output=True, text=True, timeout=90)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_fidelity_registration_and_one_shot(self):
        self.isolated("fidelity", "attached-sync", "enabled", "failed-owner", "foundation-zero")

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


if __name__ == "__main__":
    method, *arguments = CASES[sys.argv[1]]
    scenario = Scenario(method)
    operation = getattr(scenario, method)
    setattr(scenario, method, lambda: operation(*arguments))
    result = unittest.TextTestRunner().run(scenario)
    sys.exit(0 if result.wasSuccessful() else 1)
