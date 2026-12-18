"""Compiled mock and failure-atomic tests for the public Mono8 snapshot path."""

from __future__ import annotations

from contextlib import contextmanager
import ctypes as c
from dataclasses import FrozenInstanceError, fields, is_dataclass
from enum import Enum
import os
from pathlib import Path
import pickle
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

from ams_mel import _image_snapshot as impl, _native as n
from ams_mel import common, ir
import test_image_stream as legacy_frames
import test_ir_image_checkout as checkout
from test_ir_image_control import config as control_config
from test_ir_image_metadata import bad as bad_pixel_event


RECEIVE = "ams_mel_ir_stream_receive_snapshot"
VIEW = "ams_mel_ir_frame_snapshot_view"
CLOSE = "ams_mel_ir_frame_snapshot_close"
PROTOCOL = common.ErrorKind.PROTOCOL_INCONSISTENCY


def rich_value():
    q, d, e, error = ir.Quaternion, ir.Directional, ir.Euler, ir.NavError
    return ir.FrameSnapshot(
        -123456789, 987654321, 4, 3, 8, 1, 1.25, 2.5,
        ir.ContributingSensor(common.ComponentLocation(1.25, -2.5, 3.75, "face-α", "system-€"), 0xf1234567),
        ir.PixelFormat.MONO, 0xfedcba98, 17, 19, ir.SnapshotImageType.RESERVED13, ir.ImageFlip.BOTH,
        (ir.ImageFlag.STARE_SNAPSHOT, ir.ImageFlag.SCAN_FIRST, ir.ImageFlag.STARE_SNAPSHOT, ir.ImageFlag.SCAN_LAST),
        -.75, .625, 23, 29,
        (ir.SensorInertialState(-101, q(1, 2, 3, 4), q(5, 6, 7, 8), d(9, 10, 11), d(12, 13, 14),
                                ir.Uncertainty(0x81234567, 0xfedcba98)),
         ir.SensorInertialState(202, q(15, 16, 17, 18), q(19, 20, 21, 22), d(23, 24, 25), d(26, 27, 28),
                                ir.Uncertainty(29, 30))),
        (ir.SensorNavState(d(31, 32, 33), error(34, 35, 36, 37), d(38, 39, 40), error(41, 42, 43, 44),
                           d(45, 46, 47), error(48, 49, 50, 51), e(52, 53, 54), error(55, 56, 57, 58),
                           q(59, 60, 61, 62), error(63, 64, 65, 66), e(67, 68, 69), error(70, 71, 72, 73),
                           ir.CoordinateSystem.NED_PLATFORM),
         ir.SensorNavState(d(74, 75, 76), error(77, 78, 79, 80), d(81, 82, 83), error(84, 85, 86, 87),
                           d(88, 89, 90), error(91, 92, 93, 94), q(95, 96, 97, 98), error(99, 100, 101, 102),
                           e(103, 104, 105), error(106, 107, 108, 109), q(110, 111, 112, 113),
                           error(114, 115, 116, 117), ir.CoordinateSystem.NED_SENSOR)),
        31, bytes(range(0xa0, 0xac)),
    )


def assert_owned(test, value):
    if is_dataclass(value):
        test.assertTrue(value.__dataclass_params__.frozen)
        for field in fields(value):
            assert_owned(test, getattr(value, field.name))
    elif type(value) is tuple:
        for item in value:
            assert_owned(test, item)
    else:
        test.assertTrue(type(value) in (int, float, str, bytes) or isinstance(value, Enum), repr(value))


def expect_error(test, kind, operation, *, status=None, diagnostic=None, required=None):
    with test.assertRaises(common.MelError) as caught:
        operation()
    error = caught.exception
    test.assertEqual((error.kind, error.native_status, error.diagnostic, error.diagnostic_required),
                     (kind, status, diagnostic, required))
    return error


def check_compiled(case):
    test = unittest.TestCase()
    provider = Path(os.environ["AMS_MEL_TEST_PROVIDER_DIR"]) / "libmock_ir_provider.so"
    if case == "checkout":
        check_checkout()
        return
    scenario = {"rich": "full-frame-rich", "drain": "overflow", "idle": "idle",
                "metadata": "image-metadata-four-mixed", "control": "image-control-zero",
                "malformed": "success"}[case]
    log = Path(os.environ["AMS_MEL_TEST_LIFETIME_LOG"])
    # Also used directly by the sanitizer runs, before any provider is loaded.
    if case == "malformed":
        os.environ["AMS_MEL_TEST_SNAPSHOT_PIXEL_SPAN"] = "null-nonzero"
    with ir.Session.open(provider, scenario, "") as session:
        if case == "control":
            with session.open_image_control(control_config()) as image:
                image.start()
                text = "image receive unavailable on control-only attachment"
                expect_error(test, common.ErrorKind.INITIALIZATION_FAILED, lambda: image.receive_snapshot(0),
                             status=n.AMS_MEL_INITIALIZATION_FAILED, diagnostic=text, required=len(text) + 1)
        else:
            with session.open_image_stream(legacy_frames.ImageStreamTests.config(2 if case == "drain" else 4)) as image:
                if case in ("rich", "idle"):
                    expect_error(test, common.ErrorKind.TIMEOUT, lambda: image.receive_snapshot(0),
                                 status=n.AMS_MEL_TIMEOUT, required=1)
                if case == "metadata":
                    with image.open_metadata() as metadata:
                        image.start()
                        test.assertEqual(metadata.receive(1000), bad_pixel_event())
                        test.assertEqual(image.receive_snapshot(1000).pixels, bytes(range(16, 28)))
                else:
                    image.start()
                if case == "rich":
                    snapshot = image.receive_snapshot(1000)
                    second = image.receive_snapshot(1000)
                    test.assertIsNot(snapshot, second)
                    test.assertEqual(snapshot, rich_value())
                    test.assertEqual(second, rich_value())
                    assert_owned(test, snapshot)
                if case == "idle":
                    expect_error(test, common.ErrorKind.TIMEOUT, lambda: image.receive_snapshot(2),
                                 status=n.AMS_MEL_TIMEOUT, required=1)
                    image.stop()
                    expect_error(test, common.ErrorKind.STREAM_STOPPED, lambda: image.receive_snapshot(0),
                                 status=n.AMS_MEL_STREAM_STOPPED, required=1)
                if case == "drain":
                    deadline = time.monotonic() + 3
                    while image.counters().frames_received < 20 and time.monotonic() < deadline:
                        time.sleep(.005)
                    test.assertEqual(image.counters(), ir.StreamCounters(20, 18, 0))
                    image.stop()
                    legacy = image.receive(0)
                    test.assertIs(type(legacy), ir.Frame)
                    test.assertEqual((legacy.frame_id, legacy.pixels, legacy.image_flags), (1, bytes(range(16, 28)), 4))
                    snapshot = image.receive_snapshot(0)
                    test.assertEqual((snapshot.frame_id, snapshot.pixels, snapshot.image_flags),
                                     (2, bytes(range(32, 44)), (ir.ImageFlag.STARE_SNAPSHOT,)))
                    test.assertEqual((snapshot.sensor_inertial_states, snapshot.sensor_nav_states), ((), ()))
                    expect_error(test, common.ErrorKind.STREAM_STOPPED, lambda: image.receive_snapshot(0),
                                 status=n.AMS_MEL_STREAM_STOPPED, required=1)
                if case == "malformed":
                    expect_error(test, PROTOCOL, lambda: image.receive_snapshot(1000),
                                 diagnostic="native frame pixels span has a NULL pointer with non-zero size")
                    test.assertEqual(image.receive(1000).pixels, bytes(range(32, 44)))
            expect_error(test, common.ErrorKind.INVALID_ARGUMENT, lambda: image.receive_snapshot(0),
                         diagnostic="ImageStream is closed")
            if case == "rich":
                test.assertEqual(snapshot, rich_value())
    common.shutdown(5000)
    lines = log.read_text().splitlines()
    test.assertIn("library_unloaded", lines)
    test.assertEqual(lines.count("buffer_released"), lines.count("callback_entered"))
    if case == "rich":
        test.assertEqual(snapshot, rich_value())
        test.assertEqual(pickle.loads(pickle.dumps(snapshot)), snapshot)
        with test.assertRaises(FrozenInstanceError):
            snapshot.sensor_nav_states[0].orientation_error.w = 0
        with test.assertRaises(TypeError):
            snapshot.pixels[0] = 0


def check_checkout():
    test = checkout.Scenario()
    test.setUp()
    test.addCleanup(common.shutdown, 5000)
    try:
        session, image = test.open("metadata")
        with session, image:
            with image.channel_view() as view, session.open_host_buffer(16, -20) as buffer:
                receiver = image.open_checkout_receiver(2, 3)
                view.register_buffer(buffer)
                try:
                    with receiver:
                        image.start()
                        test.deliver(1)
                        test.unpin()
                        before = ir.ImageCheckoutCounters(1, 1, 0, 0, 0, 0)
                        test.assertEqual(receiver.counters(), before)
                        text = "image receive unavailable on control-only attachment"
                        expect_error(test, common.ErrorKind.INITIALIZATION_FAILED, lambda: image.receive_snapshot(0),
                                     status=n.AMS_MEL_INITIALIZATION_FAILED, diagnostic=text, required=len(text) + 1)
                        test.assertEqual(receiver.counters(), before)
                        with receiver.receive(0) as lease:
                            test.assertIs(type(lease), ir.ImageCheckoutLease)
                        test.assertEqual(receiver.counters(), ir.ImageCheckoutCounters(1, 1, 0, 0, 1, 0))
                finally:
                    view.disable()
                    view.unregister_buffer(buffer)
        test.retired()
    finally:
        test.doCleanups()


class CompiledSnapshotTests(unittest.TestCase):
    def test_compiled_mock(self):
        for case in ("rich", "drain", "idle", "metadata", "control", "malformed", "checkout"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as temp:
                result = subprocess.run([sys.executable, "-W", "error", __file__, case],
                                        env=dict(os.environ, AMS_MEL_TEST_LIFETIME_LOG=str(Path(temp) / "lifetime")),
                                        capture_output=True, text=True, timeout=15)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_public_example(self):
        example = Path(__file__).resolve().parents[1] / "examples" / "image_frame_snapshot.py"
        result = subprocess.run([sys.executable, "-W", "error", str(example)],
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.strip(), "4x3 Mono8 after cleanup: a0a1a2a3a4a5a6a7a8a9aaab")


def reply(args, status=n.AMS_MEL_OK, text=b"", required=None):
    buffer, capacity, size = args
    payload = text + b"\0"
    c.memmove(buffer, payload, min(len(payload), capacity))
    c.cast(size, c.POINTER(c.c_size_t))[0] = len(payload) if required is None else required
    return status


class SnapshotBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.image = ir.ImageStream._from_owner(n.IrStreamHandle(0x1234))
        self.addCleanup(setattr, self.image._owner, "value", None)
        self.pixels = (c.c_uint8 * 2)(17, 29)
        self.raw = n.IrFrameSnapshotV1(width=2, height=1, bits_per_pixel=8, number_of_bands=1,
                                        pixels=n.U8SpanV1(self.pixels, 2))

    def receive(self, stream, timeout, out, *diag):
        self.assertEqual(stream.value, 0x1234)
        c.cast(out, c.POINTER(n.IrFrameSnapshotHandle))[0] = 0x4567
        return reply(diag)

    def view(self, owner, out, *diag):
        self.assertEqual(owner.value, 0x4567)
        c.cast(out, c.POINTER(c.POINTER(n.IrFrameSnapshotV1)))[0] = c.pointer(self.raw)
        return reply(diag)

    def close(self, owner, *diag):
        pointer = c.cast(owner, c.POINTER(n.IrFrameSnapshotHandle))
        self.assertEqual(pointer[0], 0x4567)
        pointer[0] = None
        self.pixels[:] = (0, 0)
        return reply(diag)

    @contextmanager
    def abi(self, receive=None, view=None, close=None):
        with (mock.patch.object(n, RECEIVE, side_effect=receive or self.receive) as acquired,
              mock.patch.object(n, VIEW, side_effect=view or self.view) as viewed,
              mock.patch.object(n, CLOSE, side_effect=close or self.close) as closed):
            yield acquired, viewed, closed

    def test_exact_timeout_validation_and_forwarding(self):
        with self.abi() as (receive, _, close):
            for timeout in (True, 3.5, "0", None, -1, 1 << 32):
                with self.subTest(timeout=timeout), self.assertRaises(common.MelError) as caught:
                    self.image.receive_snapshot(timeout)
                self.assertIs(caught.exception.kind, common.ErrorKind.INVALID_ARGUMENT)
                self.assertIsNone(caught.exception.native_status)
            receive.assert_not_called()
            close.assert_not_called()
            self.assertEqual(self.image.receive_snapshot(0xffffffff).pixels, b"\x11\x1d")
            self.assertEqual(receive.call_args.args[1], 0xffffffff)
            close.assert_called_once()

    def test_empty_spans_and_no_native_backing(self):
        self.raw.image_flags.data = c.cast(1, c.POINTER(c.c_uint32))
        with self.abi() as (_, _, close):
            value = self.image.receive_snapshot(0)
            self.assertEqual((value.image_flags, value.sensor_inertial_states, value.sensor_nav_states), ((), (), ()))
            self.assertEqual(value.pixels, b"\x11\x1d")
            self.assertEqual(list(self.pixels), [0, 0])
            close.assert_called_once()
        assert_owned(self, value)
        self.assertFalse(hasattr(value, "close"))

    def test_close_during_preparation_prevents_receive_dispatch(self):
        def close_image(owner, diagnostic, capacity, required):
            self.assertEqual(owner.contents.value, 0x1234)
            owner.contents.value = None
            return reply((diagnostic, capacity, required))

        prepare = impl._SnapshotDiagnostic

        def prepare_diagnostic():
            value = prepare()
            self.image.close()
            return value

        with (self.abi() as (receive, view, close),
              mock.patch.object(self.image, "_close_function", side_effect=close_image) as image_close,
              mock.patch.object(impl, "_SnapshotDiagnostic", side_effect=prepare_diagnostic)):
            error = expect_error(self, common.ErrorKind.INVALID_ARGUMENT, lambda: self.image.receive_snapshot(0),
                                 diagnostic="ImageStream is closed")
            self.assertIsNone(error.native_status)
            self.assertFalse(self.image.is_open)
            image_close.assert_called_once()
            receive.assert_not_called()
            view.assert_not_called()
            close.assert_not_called()

    def test_receive_diagnostic_and_contradictory_outputs(self):
        for status, text, required, handle, expected, detail in (
            (n.AMS_MEL_PROVIDER_FAILED, "échec".encode(), 7, None, common.ErrorKind.PROVIDER_FAILED, "échec"),
            (n.AMS_MEL_PROVIDER_FAILED, b"", 10000, None, common.ErrorKind.PROVIDER_FAILED, None),
            (998, b"other", 6, None, common.ErrorKind.UNKNOWN, "other"),
            (n.AMS_MEL_OK, b"", 1, None, PROTOCOL, "snapshot receive status and handle disagree"),
            (n.AMS_MEL_TIMEOUT, b"", 1, 0x4567, PROTOCOL, "snapshot receive status and handle disagree"),
        ):
            def native(stream, timeout, out, *args):
                c.cast(out, c.POINTER(n.IrFrameSnapshotHandle))[0] = handle
                return reply(args, status, text, required)

            with self.subTest(status=status, required=required), self.abi(receive=native) as (acquire, view, close):
                expect_error(self, expected, lambda: self.image.receive_snapshot(0), status=status,
                             diagnostic=detail, required=required)
                acquire.assert_called_once()
                view.assert_not_called()
                close.assert_not_called()

    def test_valid_transfer_with_malformed_success_diagnostic(self):
        def native(stream, timeout, out, *args):
            self.receive(stream, timeout, out, *args)
            return reply(args, required=0)

        with self.abi(receive=native) as (_, view, close):
            expect_error(self, PROTOCOL, lambda: self.image.receive_snapshot(0), status=n.AMS_MEL_OK,
                         diagnostic="native diagnostic requires invalid capacity 0", required=0)
            view.assert_not_called()
            close.assert_called_once()

    def test_invalid_view_outputs_cleanup(self):
        for address in (None, c.addressof(self.raw) + 1, c.c_void_p(-8).value):
            def native(owner, out, *args):
                c.cast(out, c.POINTER(c.c_void_p))[0] = address
                return reply(args)

            with self.subTest(address=address), self.abi(view=native) as (_, _, close):
                with self.assertRaises(common.MelError) as caught:
                    self.image.receive_snapshot(0)
                self.assertIs(caught.exception.kind, PROTOCOL)
                close.assert_called_once()

    def test_malformed_mono8_layout_and_metadata_cleanup(self):
        for field, value in (("width", 0), ("height", 2), ("pixel_format", 1), ("number_of_bands", 2),
                             ("bits_per_pixel", 16), ("image_type", 99), ("image_flip", 99),
                             ("image_flags", n.U32SpanV1((c.c_uint32 * 1)(99), 1)),
                             ("sensor_nav_states", n.IrSensorNavStateSpanV1(c.pointer(n.IrSensorNavStateV1(
                                 orientation=n.IrOrientationV1(kind=99))), 1)),
                             ("sensor_nav_states", n.IrSensorNavStateSpanV1(c.pointer(n.IrSensorNavStateV1(
                                 coordinate_system=99)), 1)),
                             ("sensor_inertial_states", n.IrSensorInertialStateSpanV1(None, 1))):
            original = bytes(self.raw)
            setattr(self.raw, field, value)
            with self.subTest(field=field), self.abi() as (_, _, close):
                with self.assertRaises(common.MelError) as caught:
                    self.image.receive_snapshot(0)
                self.assertIs(caught.exception.kind, PROTOCOL)
                close.assert_called_once()
            c.memmove(c.byref(self.raw), original, len(original))

    def test_view_failure_and_cleanup_failure_preserve_both(self):
        def failed_view(owner, out, *args):
            return reply(args, n.AMS_MEL_INTERNAL_ERROR, b"view failed")

        def failed_close(owner, *args):
            self.close(owner, *args)
            return reply(args, n.AMS_MEL_PROVIDER_FAILED, b"release failed")

        with self.abi(view=failed_view, close=failed_close) as (_, _, close):
            error = expect_error(self, common.ErrorKind.INTERNAL_ERROR, lambda: self.image.receive_snapshot(0),
                                 status=n.AMS_MEL_INTERNAL_ERROR, diagnostic="view failed", required=12)
            self.assertEqual((error.__cause__.kind, error.__cause__.native_status, error.__cause__.diagnostic,
                              error.__cause__.diagnostic_required),
                             (common.ErrorKind.PROVIDER_FAILED, n.AMS_MEL_PROVIDER_FAILED, "release failed", 15))
            close.assert_called_once()

    def test_conversion_base_exception_closes_once_and_remains_primary(self):
        for original in (MemoryError("copy allocation"), KeyboardInterrupt()):
            with self.abi() as (_, _, close), mock.patch.object(impl, "_copy_snapshot", side_effect=original):
                with self.assertRaises(type(original)) as caught:
                    self.image.receive_snapshot(0)
                self.assertIs(caught.exception, original)
                close.assert_called_once()

    def test_cleanup_failure_never_publishes_or_retries(self):
        for consume in (True, False):
            def failed_close(owner, *args):
                if consume:
                    self.close(owner, *args)
                return reply(args, n.AMS_MEL_PROVIDER_FAILED, b"release failed")

            with self.subTest(consume=consume), self.abi(close=failed_close) as (_, _, close):
                error = expect_error(self, common.ErrorKind.PROVIDER_FAILED if consume else PROTOCOL,
                                     lambda: self.image.receive_snapshot(0), status=n.AMS_MEL_PROVIDER_FAILED,
                                     diagnostic="release failed" if consume else "snapshot Close did not consume its handle",
                                     required=15)
                if not consume:
                    self.assertEqual(error.__cause__.diagnostic, "release failed")
                close.assert_called_once()


if __name__ == "__main__":
    check_compiled(sys.argv[1])
