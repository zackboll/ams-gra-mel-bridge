"""Owned dynamic Scheduling TrackData, typed ABI boundaries and mock lifetimes."""

from contextlib import closing
import copy
import ctypes as c
from dataclasses import FrozenInstanceError, fields, replace
import gc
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
from ams_mel import _native as n, _scheduling_prioritized as conversion, _track_list_request as typed
import test_ir_scheduling_foundation as foundation
from test_ir_health import provider
from test_ir_navigation import diagnostic
from test_ir_scheduling_abort import I64_MIN, I64_MAX, U32_MAX
from test_ir_scheduling_stare import float_bits, from_bits


SEND = "ams_mel_ir_scheduling_send_prioritized_tracks"
WAIT = "ams_mel_ir_track_list_request_wait"
CLOSE = "ams_mel_ir_track_list_request_close"
SENT = "scheduling_prioritized_track_list_sent"
REGISTER = "scheduling_update_track_list_registered"
FAMILY, MOCK_FAMILY = 12, 19
INVALID, PROTOCOL = m.ErrorKind.INVALID_ARGUMENT, m.ErrorKind.PROTOCOL_INCONSISTENCY
FAILED, TIMEOUT = m.ErrorKind.PROVIDER_FAILED, m.ErrorKind.TIMEOUT
I32_MIN, I32_MAX = -(1 << 31), (1 << 31) - 1
POINT = ("range_m", "azimuth_rad", "elevation_rad", "range_rate_mps")
TRACK = ("timestamp_ns", "track_id", "irst_priority", "reserved_priority", "irst_precedence",
         "reserved_precedence", "is_skippable", "maintain_outside_fos", "irst_track_id",
         "position", "velocity", "task", "command_id")
COMMAND = ("schedule_time_ns", "time_to_live_ns", "command_id", "track_count", "tracks")
POSITION = m.RangeAzimuthElevation(-0.0, from_bits(1), from_bits(0x7FF8000000000042), float("inf"))
VELOCITY = m.RangeAzimuthElevation(from_bits(0x7FEFFFFFFFFFFFFF), float("-inf"),
                                   from_bits(0x8000000000000001), 4.125)
ROW = m.SchedulingTrackData(I64_MIN, I32_MIN, U32_MAX, 0, 0x80000001, 345, True, False,
                            I32_MAX, POSITION, VELOCITY, m.TaskKind.RESERVED_6, 0xF1234567)
ROWS = tuple(replace(ROW, timestamp_ns=I64_MIN if index % 2 else I64_MAX,
                     track_id=I32_MIN + index, irst_track_id=I32_MAX - index,
                     is_skippable=bool(index % 2), maintain_outside_fos=not index % 2,
                     task=task) for index, task in enumerate(m.TaskKind))
R = m.TrackListResponse
ACCEPTED = m.TrackListCompleted(R.ACCEPTED)
BINARY = b"err\0\xff" + b"x" * 1024
REJECTION = m.TrackListRejected(m.MelErrorCode.INVALID_STATE, BINARY)


def command(tracks=(), count=U32_MAX):
    return m.SchedulingPrioritizedTrackListCommand(I64_MIN, I64_MAX, 0x80000001, count, tracks)


def words(value, rows):
    u64 = (1 << 64) - 1
    result = [value.schedule_time_ns & u64, value.time_to_live_ns & u64,
              value.command_id, value.track_count, len(rows)]
    for row in rows:
        result.extend(int(getattr(row, name)) & u64 for name in TRACK[:9])
        result.extend(float_bits(getattr(point, name)) for point in (row.position, row.velocity) for name in POINT)
        result.extend((int(row.task), row.command_id))
    return result


def damaged(value, name, corrupt):
    value = copy.copy(value)
    object.__setattr__(value, name, corrupt)
    return value


class Values(foundation.SchedulingCase):
    def test_canonical_inventories_ownership_and_pickle(self):
        source = [ROW, ROW]
        value = command(source, 0)
        source.clear()
        self.assertIs(type(value.tracks), tuple)
        self.assertEqual(len(value.tracks), 2)
        self.assertIsNot(value.tracks[0], value.tracks[1])
        self.assertIsNot(value.tracks[0], ROW)
        self.assertIsNot(value.tracks[0].position, ROW.position)
        self.assertIsNot(value.tracks[0].velocity, ROW.velocity)
        self.assertIsNot(ROW.position, POSITION)
        self.assertIs(type(value.tracks[0].position), m.RangeAzimuthElevation)
        self.assertIs(type(value.tracks[0].task), m.TaskKind)
        self.assertIs(type(REJECTION.code), m.MelErrorCode)
        for obj, names in ((ROW, TRACK), (value, COMMAND), (ACCEPTED, ("response",)),
                           (REJECTION, ("code", "description"))):
            cls = type(obj)
            self.assertIs(getattr(ir, cls.__name__), cls)
            self.assertIs(getattr(m, cls.__name__), cls)
            self.assertEqual(tuple(field.name for field in fields(cls)), names)
            restored = pickle.loads(pickle.dumps(obj))
            self.assertIs(type(restored), cls)
            with self.assertRaises(FrozenInstanceError):
                setattr(obj, names[0], 0)
        restored = pickle.loads(pickle.dumps(value))
        self.assertEqual(words(restored, restored.tracks), words(value, value.tracks))
        for result in (ACCEPTED, REJECTION):
            self.assertEqual(pickle.loads(pickle.dumps(result)), result)
        self.assertEqual(inspect.signature(m.SchedulingChannel.send_prioritized_tracks).parameters.keys(),
                         {"self", "command"})
        self.assertEqual(get_type_hints(m.SchedulingChannel.send_prioritized_tracks), {
            "command": m.SchedulingPrioritizedTrackListCommand, "return": m.TrackListRequest})
        self.assertEqual(get_type_hints(m.TrackListRequest.wait), {
            "timeout_ms": int, "return": m.TrackListCompleted | m.TrackListRejected})
        self.assertFalse(issubclass(m.TrackListRequest, m.ReturnRequest))
        with self.assertRaises(TypeError):
            m.TrackListRequest()


class Boundary(foundation.SchedulingCase):
    def setUp(self):
        self.session = self.enterContext(m.Session.open(provider(), "sched-prioritized-accepted", ""))
        self.parent = self.enterContext(self.session.open_scheduling_channel(foundation.config()))
        self.parent.enable()

    def test_exact_ctypes_and_provider_getters(self):
        native_send = getattr(n, SEND)

        def check(parent, record, out, *diag):
            raw = c.cast(record, c.POINTER(n.IrPrioritizedTrackListCmdV1)).contents
            self.assertEqual(bool(raw.tracks.data), bool(raw.tracks.size))
            self.assertFalse(out.contents)
            self.assertEqual(words(raw, [raw.tracks.data[i] for i in range(raw.tracks.size)]), expected,
                             "prioritized ctypes fields")
            return native_send(parent, record, out, *diag)

        with foundation.MockScenario.pin(self) as library, mock.patch.object(n, SEND, side_effect=check) as submit:
            getter = foundation.bind(library, "mock_prioritized_values", c.POINTER(c.c_uint64), c.c_size_t,
                                     result=c.c_size_t)
            for tracks, count in (((), U32_MAX), ([ROW, ROW], 0), (ROWS * 16, 7), ((ROWS[-1], ROWS[0]), U32_MAX)):
                value = command(tracks, count)
                expected = words(value, tracks)
                expected[3] = count
                with closing(self.parent.send_prioritized_tracks(value)) as request:
                    self.assertEqual(request.wait(5000), ACCEPTED)
                output = (c.c_uint64 * len(expected))()
                self.assertEqual(getter(output, len(output)), len(output))
                self.assertEqual(list(output), expected, "prioritized published getters")
            self.assertEqual(submit.call_count, 4)

    def test_rejects_invalid_discriminators(self):
        forged = int.__new__(m.TaskKind, 17)
        forged._value_ = 17
        for name, values in (("task", (17, 0, False, m.CommandReturn.SUCCESS, None, forged)),
                             ("is_skippable", (0, 2)), ("maintain_outside_fos", (1, 2))):
            for value in values:
                with self.subTest(name=name, value=int(value) if value is forged else value), \
                        mock.patch.object(n, SEND) as send:
                    with self.assertRaises(m.MelError, msg="invalid discriminator was accepted") as error:
                        self.parent.send_prioritized_tracks(damaged(command((ROW,)), "tracks",
                                                                    (damaged(ROW, name, value),)))
                    self.assertIs(error.exception.kind, INVALID, "invalid discriminator was accepted")
                    send.assert_not_called()

    def test_malformed_and_incomplete_objects(self):
        class HostileInt(int):
            def __index__(self):
                raise AssertionError("must not convert")

        with mock.patch.object(n, SEND) as send:
            for field, bounds in (("timestamp_ns", (I64_MIN - 1, I64_MAX + 1)),
                                  ("track_id", (I32_MIN - 1, I32_MAX + 1)),
                                  ("irst_track_id", (I32_MIN - 1, I32_MAX + 1)),
                                  *((name, (-1, U32_MAX + 1)) for name in (*TRACK[2:6], "command_id"))):
                for bad in (*bounds, False, 1.0, HostileInt(1)):
                    with self.subTest(field=field, bad=bad):
                        self.error(INVALID, lambda: replace(ROW, **{field: bad}))
                        self.error(INVALID, lambda: self.parent.send_prioritized_tracks(
                            damaged(command(), "tracks", (damaged(ROW, field, bad),))))
            for field, bounds in (("schedule_time_ns", (I64_MIN - 1, I64_MAX + 1)),
                                  ("time_to_live_ns", (I64_MIN - 1, I64_MAX + 1)),
                                  ("command_id", (-1, U32_MAX + 1)), ("track_count", (-1, U32_MAX + 1))):
                for bad in (*bounds, True, 1.0, HostileInt(1)):
                    self.error(INVALID, lambda: self.parent.send_prioritized_tracks(damaged(command(), field, bad)))
            for bad in (None, {}, object.__new__(m.SchedulingPrioritizedTrackListCommand),
                        damaged(command(), "tracks", [ROW]), damaged(command(), "tracks", (None,)),
                        damaged(command(), "tracks", (object.__new__(m.SchedulingTrackData),))):
                self.error(INVALID, lambda: self.parent.send_prioritized_tracks(bad))
            for name in ("position", "velocity"):
                for bad in (None, object.__new__(m.RangeAzimuthElevation),
                            damaged(POSITION, "elevation_rad", HostileInt(1))):
                    self.error(INVALID, lambda: self.parent.send_prioritized_tracks(
                        damaged(command(), "tracks", (damaged(ROW, name, bad),))))
            send.assert_not_called()

    def test_snapshot_is_not_reread_during_allocation(self):
        value = command((ROW, ROWS[1]), 17)
        expected = words(value, value.tracks)
        second = value.tracks[1]
        validate = conversion._validate_track
        span_factory = n.IrTrackDataSpanV1

        def first_validation(row):
            object.__setattr__(second, "track_id", 999)
            return validate(row)

        def mutate(*args):
            object.__setattr__(value.tracks[0].position, "range_m", 333.0)
            object.__setattr__(value, "track_count", False)
            object.__setattr__(value, "tracks", ())
            return span_factory(*args)

        def submit(parent, record, out, *diag):
            raw = c.cast(record, c.POINTER(n.IrPrioritizedTrackListCmdV1)).contents
            self.assertEqual(words(raw, [raw.tracks.data[i] for i in range(raw.tracks.size)]), expected,
                             "prioritized reentry snapshot")
            return real(parent, record, out, *diag)

        real = getattr(n, SEND)
        with mock.patch.object(conversion, "_validate_track", side_effect=first_validation), \
                mock.patch.object(n, "IrTrackDataSpanV1", side_effect=mutate), \
                mock.patch.object(n, SEND, side_effect=submit):
            request = self.parent.send_prioritized_tracks(value)
        with closing(request):
            self.assertEqual(request.wait(5000), ACCEPTED)

    def test_span_allocation_and_final_parent_validation(self):
        with mock.patch.object(n, SEND) as send:
            value = command((ROW,))
            with mock.patch.object(conversion, "_SIZE_T_MAX", 0):
                self.error(INVALID, lambda: self.parent.send_prioritized_tracks(value))
            with mock.patch.object(n, "IrTrackDataSpanV1", side_effect=MemoryError):
                self.error(m.ErrorKind.INTERNAL_ERROR, lambda: self.parent.send_prioritized_tracks(value))

            def close_parent(*args):
                self.parent.close()
                return factory(*args)

            factory = n.IrTrackListRequestHandle
            with mock.patch.object(n, "IrTrackListRequestHandle", side_effect=close_parent):
                self.error(INVALID, lambda: self.parent.send_prioritized_tracks(value))
            send.assert_not_called()

    def test_publication_errors_and_at_most_once_cleanup(self):
        def unexpected(mode):
            def submit(parent, cmd, out, *diag):
                self.assertFalse(out.contents)
                if mode != "missing":
                    out[0] = c.cast(c.c_void_p(1), n.IrTrackListRequestHandle)
                if mode == "raised":
                    raise primary
                if mode == "failure":
                    return diagnostic(diag, n.AMS_MEL_PROVIDER_FAILED, b"primary")
                return diagnostic(diag, text=b"invalid success" if mode == "diagnostic" else b"")
            return submit

        primary = RuntimeError("primary interruption")
        for mode in ("missing", "failure", "diagnostic", "raised"):
            with self.subTest(mode=mode), mock.patch.object(n, SEND, side_effect=unexpected(mode)) as send, \
                    mock.patch.object(n, CLOSE, side_effect=RuntimeError("cleanup")) as cleanup:
                if mode == "raised":
                    with self.assertRaises(RuntimeError) as error:
                        self.parent.send_prioritized_tracks(command())
                    self.assertIs(error.exception, primary)
                    primary.__traceback__ = None
                elif mode == "failure":
                    self.error(FAILED, lambda: self.parent.send_prioritized_tracks(command()),
                               n.AMS_MEL_PROVIDER_FAILED, "primary")
                else:
                    self.error(PROTOCOL, lambda: self.parent.send_prioritized_tracks(command()))
                gc.collect()
                send.assert_called_once()
                self.assertEqual(cleanup.call_count, int(mode != "missing"), "publication cleanup count")

    def test_no_retained_command_or_channel_and_unique_owner(self):
        source = [ROW]
        value = command(source)
        objects = (self.parent, self.session, source, value, value.tracks, *value.tracks)
        counts = [sys.getrefcount(item) for item in objects]
        request = self.parent.send_prioritized_tracks(value)
        self.assertEqual([sys.getrefcount(item) for item in objects], counts)
        for copy_owner in (copy.copy, copy.deepcopy, pickle.dumps):
            with self.assertRaises(TypeError):
                copy_owner(request)
        self.assertIs(type(request), m.TrackListRequest)
        self.assertFalse(isinstance(request, m.ReturnRequest))
        with closing(request):
            self.assertEqual(request.wait(5000), ACCEPTED)
        self.assertFalse(request.is_open)
        request.close()
        self.error(INVALID, lambda: request.wait(0))

    def fail_close_preparation(self, request, close):
        primary = MemoryError("close diagnostic pointer preparation")
        with mock.patch.object(c, "byref", side_effect=primary) as prepare:
            with self.assertRaises(MemoryError) as error:
                request.close()
            self.assertIs(error.exception, primary)
        prepare.assert_called_once()
        close.assert_not_called()

    def test_close_preparation_failure_keeps_owner_for_explicit_close(self):
        real = getattr(n, CLOSE)
        with mock.patch.object(n, CLOSE, wraps=real) as close:
            request = self.parent.send_prioritized_tracks(command())
            owner_pointer = request._owner_pointer
            try:
                self.fail_close_preparation(request, close)
                self.assertTrue(request.is_open, "close preparation must preserve live ownership")
                self.assertEqual(request.wait(5000), ACCEPTED)
                request.close()
                self.assertFalse(owner_pointer.contents)
                self.assertFalse(request.is_open)
                request.close()
                close.assert_called_once()
            finally:
                # A regression must not leak the real handle in this test.
                if owner_pointer.contents:
                    real(owner_pointer, None, 0, None)

    def test_close_preparation_failure_keeps_owner_for_finalization(self):
        real = getattr(n, CLOSE)
        with mock.patch.object(n, CLOSE, wraps=real) as close:
            request = self.parent.send_prioritized_tracks(command())
            owner_pointer = request._owner_pointer
            try:
                self.assertEqual(request.wait(5000), ACCEPTED)
                self.fail_close_preparation(request, close)
                del request
                gc.collect()
                close.assert_called_once_with(owner_pointer, None, 0, None)
                self.assertFalse(owner_pointer.contents)
            finally:
                if owner_pointer.contents:
                    real(owner_pointer, None, 0, None)

    def test_close_consumption_uncertainty_is_sticky(self):
        real = getattr(n, CLOSE)
        primary = RuntimeError("interrupted after native close")

        def consume_then_raise(*args):
            self.assertEqual(real(*args), n.AMS_MEL_OK)
            raise primary

        for result, side_effect in (
            ("success-without-consumption", lambda *args: diagnostic(args)),
            ("failure-with-diagnostic", lambda *args: diagnostic(args, n.AMS_MEL_PROVIDER_FAILED, b"close failed")),
            ("interrupted-after-consumption", consume_then_raise),
        ):
            with self.subTest(result=result), mock.patch.object(n, CLOSE, side_effect=side_effect) as close:
                request = self.parent.send_prioritized_tracks(command())
                owner_pointer = request._owner_pointer
                try:
                    self.assertEqual(request.wait(5000), ACCEPTED)
                    if result == "success-without-consumption":
                        self.error(PROTOCOL, request.close,
                                   message="TrackList close succeeded without consuming the request owner")
                    elif result == "failure-with-diagnostic":
                        self.error(FAILED, request.close, n.AMS_MEL_PROVIDER_FAILED, "close failed")
                    else:
                        with self.assertRaises(RuntimeError) as error:
                            request.close()
                        self.assertIs(error.exception, primary)
                        self.assertFalse(owner_pointer.contents)
                    self.assertFalse(request.is_open)
                    self.error(INVALID, lambda: request.wait(0))
                    request.close()
                    del request
                    gc.collect()
                    close.assert_called_once()
                finally:
                    if owner_pointer.contents:
                        real(owner_pointer, None, 0, None)


def wait_record(status, receipt=0, code=0, data=b"\0", required=None):
    def provide(owner, timeout, out, buffer, capacity, size):
        result = c.cast(out, c.POINTER(n.IrTrackListResultV1)).contents
        result.value, result.error_code = receipt, code
        c.cast(size, c.POINTER(c.c_size_t))[0] = len(data) if required is None else required
        c.memmove(buffer, data, min(len(data), capacity))
        return status
    return provide


class Results(foundation.SchedulingCase):
    def setUp(self):
        # No native wait or close may run with the test pointer.
        def publish(out, buffer, size):
            out[0] = c.cast(c.c_void_p(1), n.IrTrackListRequestHandle)
            return diagnostic((buffer, len(buffer), c.byref(size)))

        def consume(out, *args):
            out[0] = n.IrTrackListRequestHandle()
            return diagnostic(args)

        with mock.patch.object(n, CLOSE, side_effect=consume):
            self.request = self.enterContext(closing(typed._submit_track_list(publish)))

    def test_all_receipts_are_completed(self):
        for response in R:
            with self.subTest(response=response), mock.patch.object(n, WAIT, side_effect=wait_record(
                    n.AMS_MEL_OK, response)) as wait:
                self.assertEqual(self.request.wait(U32_MAX), m.TrackListCompleted(response), "typed receipt kind")
                self.assertEqual(wait.call_args.args[1], U32_MAX)
        with mock.patch.object(n, WAIT) as wait:
            for bad in (True, -1, U32_MAX + 1, None, 1.0, R.ACCEPTED):
                self.error(INVALID, lambda: self.request.wait(bad))
            wait.assert_not_called()

    def test_binary_is_never_decoded_or_split_at_nul(self):
        for code in m.MelErrorCode:
            for data in (b"", b"\0\xff\0", b"binary\0tail\0"):
                with self.subTest(code=code, data=data), mock.patch.object(n, WAIT, side_effect=wait_record(
                        n.AMS_MEL_COMMAND_REJECTED, code=code, data=data + b"\0")) as wait:
                    self.assertEqual(self.request.wait(0), m.TrackListRejected(code, data), "exact binary bytes")
                    wait.assert_called_once()

    def test_timeout_and_nonrejection_diagnostics_are_utf8(self):
        for status, kind in ((n.AMS_MEL_TIMEOUT, TIMEOUT), (n.AMS_MEL_PROVIDER_FAILED, FAILED),
                             (n.AMS_MEL_PROVIDER_EXCEPTION, m.ErrorKind.PROVIDER_EXCEPTION),
                             (n.AMS_MEL_INTERNAL_ERROR, m.ErrorKind.INTERNAL_ERROR), (99, m.ErrorKind.UNKNOWN)):
            with self.subTest(status=status), mock.patch.object(n, WAIT, side_effect=wait_record(
                    status, data="reason μ\0".encode())):
                self.error(kind, lambda: self.request.wait(9), status, "reason μ")
        with mock.patch.object(n, WAIT, side_effect=wait_record(n.AMS_MEL_PROVIDER_FAILED, data=b"\xff\0")):
            self.error(m.ErrorKind.INVALID_UTF8, lambda: self.request.wait(0))

    def test_contradictory_results_and_invalid_diagnostic_sizes(self):
        for result in (
            wait_record(n.AMS_MEL_OK, 4),
            wait_record(n.AMS_MEL_OK, 3, 1),
            wait_record(n.AMS_MEL_OK, 3, data=b"bad\0"),
            wait_record(n.AMS_MEL_OK, 3, data=b""),
            wait_record(n.AMS_MEL_OK, 3, data=b"?"),
            wait_record(n.AMS_MEL_OK, 3, required=513),
            wait_record(n.AMS_MEL_COMMAND_REJECTED, 3, 1),
            wait_record(n.AMS_MEL_COMMAND_REJECTED, code=U32_MAX),
            wait_record(n.AMS_MEL_COMMAND_REJECTED, code=1, data=b"bad"),
            wait_record(n.AMS_MEL_COMMAND_REJECTED, code=1, data=b"?", required=sys.maxsize + 1),
            wait_record(n.AMS_MEL_COMMAND_REJECTED, code=1, data=b"", required=513),
        ):
            with mock.patch.object(n, WAIT, side_effect=result) as wait:
                self.error(PROTOCOL, lambda: self.request.wait(15))
                wait.assert_called_once()

    def test_oversized_diagnostics_use_one_cached_zero_timeout_wait(self):
        short = BINARY[:511] + b"\0"
        cases = (
            (n.AMS_MEL_COMMAND_REJECTED, 2, short, BINARY + b"\0", REJECTION),
            (n.AMS_MEL_PROVIDER_EXCEPTION, 0, b"m" * 511 + b"\0", b"m" * 1029 + b"\0", None),
        )
        for status, code, initial, complete, expected in cases:
            first = wait_record(status, code=code, data=initial, required=len(complete))
            second = wait_record(status, code=code, data=complete)
            with mock.patch.object(n, WAIT, side_effect=lambda *args: (first if args[1] else second)(*args)) as wait:
                if expected is None:
                    self.error(m.ErrorKind.PROVIDER_EXCEPTION, lambda: self.request.wait(17), status, "m" * 1029)
                else:
                    self.assertEqual(self.request.wait(17), expected)
                self.assertEqual([(call.args[1], call.args[-2]) for call in wait.call_args_list],
                                 [(17, 512), (0, 1030)])

    def test_cached_reread_must_agree(self):
        status, code = n.AMS_MEL_COMMAND_REJECTED, n.AMS_MEL_ERROR_INVALID_STATE
        size = len(BINARY) + 1
        first = wait_record(status, code=code, data=BINARY[:511] + b"\0", required=size)
        for name, second in (
            ("status", wait_record(n.AMS_MEL_TIMEOUT, code=code, data=BINARY + b"\0")),
            ("value", wait_record(status, 1, code, BINARY + b"\0")),
            ("code", wait_record(status, code=1, data=BINARY + b"\0")),
            ("size", wait_record(status, code=code, data=BINARY + b"\0", required=size - 1)),
            ("prefix", wait_record(status, code=code, data=b"?" + BINARY[1:] + b"\0")),
            ("unterminated", wait_record(status, code=code, data=BINARY + b"?")),
        ):
            with self.subTest(name=name), mock.patch.object(
                    n, WAIT, side_effect=lambda *args: (first if args[1] else second)(*args)) as wait:
                with self.assertRaises(m.MelError, msg=f"inconsistent cached reread: {name}") as error:
                    self.request.wait(4)
                self.assertIs(error.exception.kind, PROTOCOL)
                self.assertEqual([item.args[1] for item in wait.call_args_list], [4, 0])

    def test_diagnostic_allocation_failure_does_not_retry(self):
        status = n.AMS_MEL_COMMAND_REJECTED
        real = c.create_string_buffer

        def buffer(size):
            if size == 1030:
                raise MemoryError
            return real(size)

        with mock.patch.object(c, "create_string_buffer", side_effect=buffer), mock.patch.object(
                n, WAIT, side_effect=wait_record(status, code=2, data=BINARY[:511] + b"\0", required=1030)) as wait:
            self.error(m.ErrorKind.INTERNAL_ERROR, lambda: self.request.wait(8))
            wait.assert_called_once()


class Scenario(foundation.MockScenario):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory(prefix="py-prioritized-"))
        self.log = Path(directory) / "events"
        self.enterContext(mock.patch.dict(os.environ, AMS_MEL_TEST_LIFETIME_LOG=str(self.log)))
        permitted = {SEND}
        self.forbidden_events = foundation.FORBIDDEN_EVENTS - {SENT}
        if self.scenario == "metadata":
            permitted.add("ams_mel_ir_scheduling_update_track_list_open")
            self.forbidden_events -= {REGISTER}
        forbidden = set(foundation.FORBIDDEN_FFI) - permitted | {"ams_mel_ir_channel_comms_metadata_open"}
        self.spies = [self.enterContext(mock.patch.object(n, name, side_effect=AssertionError(name)))
                      for name in sorted(forbidden)]
        self.addCleanup(self.check_scope)

    def check_scope(self):
        self.assertTrue(self.forbidden_events.isdisjoint(self.events()), self.events())
        for spy in self.spies:
            spy.assert_not_called()

    def retired(self, target):
        notify = foundation.bind(n._LIBRARY, "ams_mel_test_completion_owner_notify",
                                 c.c_uint, c.c_uint, c.c_uint64, c.POINTER(c.c_uint64))
        observed = c.c_uint64()
        self.assertEqual(notify(FAMILY, 0, 0, c.byref(observed)), 1)
        self.assertEqual(observed.value, target)

    def check_teardown(self, sends=1):
        self.check_unloaded()
        self.order("scheduling_disabled", *foundation.DESTROY)
        self.assertEqual(self.count(SENT), sends)

    def results(self):
        mode = self.scenario
        with self.open("sched-prioritized-" + mode) as session, session.open_scheduling_channel(foundation.config()) as parent:
            self.error(FAILED, lambda: parent.send_prioritized_tracks(command()), n.AMS_MEL_PROVIDER_FAILED)
            self.assertEqual(self.count(SENT), 0)
            parent.enable()
            if mode in ("send-throw", "invalid-future"):
                exception = mode == "send-throw"
                self.error(m.ErrorKind.PROVIDER_EXCEPTION if exception else FAILED,
                           lambda: parent.send_prioritized_tracks(command()),
                           n.AMS_MEL_PROVIDER_EXCEPTION if exception else n.AMS_MEL_PROVIDER_FAILED)
            else:
                with closing(parent.send_prioritized_tracks(command())) as request:
                    for timeout in (5000, 0):
                        if mode in ("null", "unowned", "bad-enum"):
                            self.error(FAILED, lambda: request.wait(timeout), n.AMS_MEL_PROVIDER_FAILED)
                        elif mode == "future-throw":
                            self.error(m.ErrorKind.PROVIDER_EXCEPTION, lambda: request.wait(timeout),
                                       n.AMS_MEL_PROVIDER_EXCEPTION, "mock prioritized future exception")
                        else:
                            response = {"none": R.NONE, "rejected": R.REJECTED, "expired": R.REJECTED_EXPIRED,
                                        "accepted": R.ACCEPTED}.get(mode)
                            expect = REJECTION if mode == "mel-error" else m.TrackListCompleted(response)
                            self.assertEqual(request.wait(timeout), expect)
            self.retired(2)
        self.check_teardown()

    def lifetime(self):
        fail = self.scenario == "detach-fail"
        scenario = "sched-prioritized-detach-fail" if fail else "sched-prioritized-delayed"
        with self.open(scenario) as session, session.open_scheduling_channel(foundation.config()) as parent:
            parent.enable()
            with closing(parent.send_prioritized_tracks(command())) as request:
                self.wait_probe(FAMILY, 4, 1)
                self.error(TIMEOUT, lambda: request.wait(1), n.AMS_MEL_TIMEOUT)
                self.assertTrue(request.is_open)
                if self.scenario == "observer-first":
                    request.close()
                    self.error(INVALID, lambda: request.wait(0))
                else:
                    session.close()
                parent.close()
                session.close()
                self.assertEqual(self.count("channel_detached"), 0)
                self.assertEqual(self.count("library_unloaded"), 0)
                self.release(MOCK_FAMILY)
                for timeout in (5000, 0):
                    if fail:
                        self.error(FAILED, lambda: request.wait(timeout), n.AMS_MEL_PROVIDER_FAILED,
                                   "deferred Scheduling cleanup failed")
                    elif request.is_open:
                        self.assertEqual(request.wait(timeout), ACCEPTED)
            self.retired(1)
            if fail:
                self.assertEqual(self.count("channel_detach_failed"), 1)
                self.assertEqual(self.count("scheduling_channel_destroyed"), 0)
                with self.pin():
                    self.assertEqual(self.count("library_unloaded"), 0)
            else:
                self.check_teardown()

    def resource(self):
        with self.open("sched-prioritized-delayed", limit=1) as session, \
                session.open_scheduling_channel(foundation.config()) as parent:
            parent.enable()
            request = parent.send_prioritized_tracks(command())
            self.wait_probe(FAMILY, 4, 1)
            del request  # Non-raising finalization, not cancellation.
            gc.collect()
            self.error(m.ErrorKind.RESOURCE_EXHAUSTED, lambda: parent.send_prioritized_tracks(command()),
                       n.AMS_MEL_RESOURCE_EXHAUSTED)
            self.assertEqual(self.count(SENT), 1)
            self.assertEqual(self.requests(parent), 1)
            self.release(MOCK_FAMILY)
            self.retired(2)
            self.assertEqual(self.requests(parent), 0)
            with closing(parent.send_prioritized_tracks(command())) as request:
                self.wait_probe(FAMILY, 4, 2)
                self.release(MOCK_FAMILY)
                self.assertEqual(request.wait(5000), ACCEPTED)
            self.retired(3)
        self.check_teardown(2)

    def deliver(self, command_id, response):
        with self.pin() as library:
            deliver = foundation.bind(library, "mock_scheduling_update_deliver", c.c_uint32, c.c_uint32, c.c_int)
            self.assertEqual(deliver(command_id, response, False), 1)

    def metadata(self):
        with self.open("sched-prioritized-update-independent") as session, \
                session.open_scheduling_channel(foundation.config()) as parent:
            parent.enable()
            with closing(parent.send_prioritized_tracks(command())) as request:
                self.assertEqual(self.count(REGISTER), 0)
                with parent.open_update_track_list() as stream:
                    for ident in (7, command().command_id):
                        self.deliver(ident, R.ACCEPTED)
                        self.assertEqual(stream.receive(), m.UpdateTrackListResponse(ident, R.ACCEPTED))
                        self.error(TIMEOUT, lambda: request.wait(0), n.AMS_MEL_TIMEOUT)
                    self.release(MOCK_FAMILY)
                    receipt = m.TrackListCompleted(R.REJECTED)
                    self.assertEqual(request.wait(5000), receipt)
                    self.error(TIMEOUT, stream.receive, n.AMS_MEL_TIMEOUT)
                    self.deliver(command().command_id, R.REJECTED_EXPIRED)
                    self.assertEqual(stream.receive().response, R.REJECTED_EXPIRED)
                    self.assertEqual(request.wait(0), receipt)
                    later = parent.send_prioritized_tracks(command())
                with closing(later):
                    self.error(TIMEOUT, lambda: later.wait(0), n.AMS_MEL_TIMEOUT)
                    self.release(MOCK_FAMILY)
                    self.assertEqual(later.wait(5000), receipt)
            self.retired(2)
        self.assertEqual(self.count(REGISTER), 1)
        self.check_teardown(2)


class CompiledMock(unittest.TestCase):
    def isolated(self, *cases):
        for case in cases:
            with self.subTest(case=case):
                result = subprocess.run([sys.executable, "-W", "error", str(Path(__file__).resolve()), case],
                                        text=True, capture_output=True, timeout=40)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_results_and_statuses(self):
        self.isolated("none", "rejected", "expired", "accepted", "mel-error", "null", "unowned", "bad-enum",
                      "invalid-future", "send-throw", "future-throw")

    def test_parent_and_observer_order_and_deferred_cleanup(self):
        self.isolated("parent-first", "observer-first", "detach-fail")

    def test_resource_admission_and_finalization(self):
        self.isolated("resource")

    def test_metadata_independence(self):
        self.isolated("metadata")

    def test_documented_example(self):
        root = Path(__file__).resolve().parents[2]
        doc = (root / "docs/py-mel-042-prioritized-track-list.md").read_text(encoding="utf-8")
        example = doc.split("```python\n", 1)[1].split("```", 1)[0]
        result = subprocess.run([sys.executable, "-W", "error", "-c", example], cwd=root,
                                text=True, capture_output=True, timeout=40)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.splitlines(),
                         ["Mock completed receipt: REJECTED; exact MEL rejection: 1029 bytes"])


if __name__ == "__main__":
    case = Scenario()
    case.scenario = sys.argv[1]
    if case.scenario in ("parent-first", "observer-first", "detach-fail"):
        case.runTest = case.lifetime
    else:
        case.runTest = {"metadata": case.metadata, "resource": case.resource}.get(case.scenario, case.results)
    result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([case]))
    sys.exit(not result.wasSuccessful())
