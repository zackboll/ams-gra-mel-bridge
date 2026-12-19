"""Compiled-mock and private boundary qualification of owned Float32 Image frames."""

from contextlib import contextmanager
import ctypes as c
from dataclasses import replace
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from ams_mel import _image_snapshot as impl, _native as n, _session, common, ir
from test_ir_image_control import config as control_config
from test_ir_image_metadata import bad as bad_pixel_event
from test_ir_image_representation import BIG, FULL, INIT, INVALID, LITTLE, LSB, MSB, OPEN, PROTOCOL, RECEIVE, config, open_mock
from test_ir_image_snapshot import CLOSE, VIEW, assert_owned, expect_error, reply


F32 = ir.PixelStorageProfile.TIGHT_F32
PREFIX = "registration020-acquisition-f32-pixel-"
LITTLE_BYTES = bytes.fromhex(
    "0000c03f 000010c0 00000000 00000080 01000000 ffff7f80 ffff7f7f ffff7fff "
    "0000807f 000080ff 4523c17f 2143c5ff"
)
BIG_BYTES = bytes.fromhex(
    "3fc00000 c0100000 00000000 80000000 00000001 807fffff 7f7fffff ff7fffff "
    "7f800000 ff800000 7fc12345 ffc54321"
)


def agreement(order=LITTLE):
    return ir.ImageAcquisitionAgreement(F32, 32, order, FULL)


def expected_frame(admitted, payload, frame_id=32, width=4):
    return ir.RepresentationFrameSnapshot(
        1, 2, width, 3, 32, 1, 0.25, 0.125,
        ir.ContributingSensor(common.ComponentLocation(0, 0, 0, "", ""), 0),
        ir.PixelFormat.MONO, frame_id, 2, 4, ir.SnapshotImageType.STARING, ir.ImageFlip.HORIZONTAL,
        (), 0.5, -0.25, 7, 9, (), (), 3, payload, ir.ImageRepresentation(admitted, width * 4),
    )


class Float32MockTests(unittest.TestCase):
    def test_both_orders_preserve_every_byte_and_release_before_return(self):
        for suffix, order, payload in (("binary32", LITTLE, LITTLE_BYTES), ("big", BIG, BIG_BYTES)):
            with self.subTest(order=order), tempfile.TemporaryDirectory() as directory:
                log = Path(directory) / "lifetime.log"

                def events():
                    return log.read_text().splitlines()

                admitted = agreement(order)
                with mock.patch.dict(os.environ, AMS_MEL_TEST_LIFETIME_LOG=str(log)):
                    with open_mock(PREFIX + suffix) as session:
                        with session.open_image_stream_with_agreement(config(49), admitted) as image:
                            self.assertNotIn("internal_registered", events())
                            for timeout in (0, 2):
                                expect_error(self, common.ErrorKind.TIMEOUT, lambda: image.receive_representation_snapshot(timeout),
                                             status=n.AMS_MEL_TIMEOUT, required=1)
                            with (image.channel_view() as view, session.open_host_buffer(49, -20) as buffer,
                                  image.open_metadata() as metadata):
                                view.register_buffer(buffer)
                                try:
                                    image.start()
                                    self.assertEqual(image.counters(), ir.StreamCounters(2, 0, 0))
                                    self.assertEqual(metadata.receive(0), bad_pixel_event())
                                    text = "use stream_receive_snapshot_v2 for this profile"
                                    for legacy in (image.receive, image.receive_snapshot):
                                        expect_error(self, INIT, lambda: legacy(0), status=n.AMS_MEL_INITIALIZATION_FAILED,
                                                     diagnostic=text, required=len(text) + 1)
                                    self.assertNotIn("pixel_released", events())
                                    first = image.receive_representation_snapshot(0)
                                    self.assertEqual(events().count("pixel_released"), 1)
                                    second = image.receive_representation_snapshot(0)
                                    self.assertEqual(events().count("pixel_released"), 2)
                                    self.assertEqual(image.counters(), ir.StreamCounters(2, 0, 0))
                                finally:
                                    view.disable()
                                    view.unregister_buffer(buffer)
                            image.stop()
                    self.assertEqual(events().count("pixel_delivered"), 2)
                    self.assertEqual(events().count("pixel_released"), 2)
                    self.assertEqual(events().count("library_unloaded"), 1)
                    self.assertGreater(events().index("library_unloaded"), events().index("pixel_released"))
                self.assertEqual(first, expected_frame(admitted, payload, frame_id=33))
                self.assertEqual(second, expected_frame(admitted, payload, frame_id=32))
                self.assertIsNot(first, second)
                self.assertIsNot(first.pixels, second.pixels)
                self.assertIs(type(first.pixels), bytes)
                self.assertFalse(hasattr(first, "close"))
                assert_owned(self, first)

    def test_subframe_pitch_and_stop_drain(self):
        admitted = agreement()
        with open_mock(PREFIX + "subframe") as session:
            with session.open_image_stream_with_agreement(config(49), admitted) as image:
                image.start()
                image.stop()
                snapshot = image.receive_representation_snapshot(0)
                expect_error(self, common.ErrorKind.STREAM_STOPPED, lambda: image.receive_representation_snapshot(0),
                             status=n.AMS_MEL_STREAM_STOPPED, required=1)
        # The mock advertises width 4 and pitch 16 but reports width 2 here.
        self.assertEqual(snapshot, expected_frame(admitted, LITTLE_BYTES[:24], width=2))

    def test_native_capability_and_capacity_refusals(self):
        cases = [(suffix, 49) for suffix in ("padded", "narrow", "cap-bands", "wrong-id")]
        for suffix, capacity in (*cases, ("binary32", 47)):
            with self.subTest(suffix=suffix, capacity=capacity), open_mock(PREFIX + suffix) as session:
                text = "incompatible monochrome channel, capability, pitch or buffer size"
                expect_error(self, INIT, lambda: session.open_image_stream_with_agreement(config(capacity), agreement()),
                             status=n.AMS_MEL_INITIALIZATION_FAILED, diagnostic=text, required=len(text) + 1)
                self.assertTrue(session.is_open)

    def test_native_malformed_frames_do_not_publish(self):
        for suffix in ("short", "bands", "integer", "overflow", "zero", "rgb"):
            with self.subTest(suffix=suffix), open_mock(PREFIX + suffix) as session:
                with session.open_image_stream_with_agreement(config(49), agreement()) as image:
                    image.start()
                    self.assertEqual(image.counters(), ir.StreamCounters(1, 0, 1))
                    expect_error(self, common.ErrorKind.TIMEOUT, lambda: image.receive_representation_snapshot(0),
                                 status=n.AMS_MEL_TIMEOUT, required=1)

    def test_control_only_cannot_receive_pixels(self):
        with open_mock("image-control-zero") as session, session.open_image_control(control_config()) as image:
            image.start()
            text = "image receive unavailable on control-only attachment"
            for receive in (image.receive, image.receive_snapshot, image.receive_representation_snapshot):
                expect_error(self, INIT, lambda: receive(0), status=n.AMS_MEL_INITIALIZATION_FAILED,
                             diagnostic=text, required=len(text) + 1)


class Float32AgreementTests(unittest.TestCase):
    def setUp(self):
        self.session = ir.Session._from_owner(n.SessionHandle(0x1234))
        self.addCleanup(setattr, self.session._owner, "value", None)

    def test_explicit_orders_and_storage_width(self):
        self.assertEqual(int(F32), n.AMS_MEL_IR_TIGHT_F32)
        for order in (LITTLE, BIG):
            with self.subTest(order=order):
                self.assertEqual(agreement(order).storage_bits, 32)

    def test_invalid_fields_and_revalidation_prevent_dispatch(self):
        fields = (
            ("bit_depth", 0), ("bit_depth", 16), ("bit_depth", 64),
            ("alignment", LSB), ("alignment", MSB), ("byte_order", ir.PixelByteOrder.NOT_APPLICABLE),
            ("profile", 3), ("profile", "TIGHT_F32"), ("bit_depth", True), ("bit_depth", 32.0),
            ("byte_order", 1), ("byte_order", "BIG"), ("alignment", 0), ("alignment", None),
        )
        with mock.patch.object(n, OPEN) as opened:
            for field, value in fields:
                with self.subTest(field=field, value=value):
                    good = agreement()
                    message = ("invalid image acquisition agreement field types" if type(getattr(good, field)) is not type(value)
                               else "unsupported image acquisition agreement")
                    expect_error(self, INVALID, lambda: replace(good, **{field: value}), diagnostic=message)
                    # The factory also checks a real dataclass whose immutability was bypassed.
                    object.__setattr__(good, field, value)
                    expect_error(self, INVALID, lambda: self.session.open_image_stream_with_agreement(config(49), good),
                                 diagnostic=message)
            opened.assert_not_called()

    def test_open_construction_and_final_owner_check_precede_dispatch(self):
        prepare = _session._SnapshotDiagnostic

        def prepare_after_close():
            self.session._owner.value = None
            return prepare()

        with mock.patch.object(n, OPEN) as opened:
            with mock.patch.object(ir.ImageStream, "_from_owner", side_effect=MemoryError("construction")):
                with self.assertRaisesRegex(MemoryError, "construction"):
                    self.session.open_image_stream_with_agreement(config(49), agreement())
            with mock.patch.object(_session, "_SnapshotDiagnostic", side_effect=prepare_after_close):
                expect_error(self, INVALID, lambda: self.session.open_image_stream_with_agreement(config(49), agreement()),
                             diagnostic="Session is closed")
            opened.assert_not_called()


class Float32BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.admitted = agreement()
        self.image = ir.ImageStream._from_owner(n.IrStreamHandle(0x1234), self.admitted)
        self.addCleanup(setattr, self.image._owner, "value", None)
        # Two distinct signaling NaNs supplement the compiled fixture's quiet NaNs.
        self.payload = bytes.fromhex("0100807f 230180ff")
        self.pixels = (c.c_uint8 * len(self.payload)).from_buffer_copy(self.payload)
        self.raw = n.IrFrameSnapshotV1(width=2, height=1, bits_per_pixel=32, number_of_bands=1,
                                      pixels=n.U8SpanV1(self.pixels, len(self.payload)))
        self.representation = n.IrRepresentationV1(n.IrAcquisitionV1(3, 32, 1, 0), 8)

    @contextmanager
    def abi(self, *, status=n.AMS_MEL_OK, handle=0x4567, text=b"", close_status=n.AMS_MEL_OK, consume=True):
        def receive(stream, timeout, out, representation, *diag):
            self.assertEqual(stream.value, 0x1234)
            c.cast(out, c.POINTER(n.IrFrameSnapshotHandle))[0] = handle
            c.cast(representation, c.POINTER(n.IrRepresentationV1))[0] = self.representation
            return reply(diag, status, text)

        def view(owner, out, *diag):
            self.assertEqual(owner.value, 0x4567)
            c.cast(out, c.POINTER(c.POINTER(n.IrFrameSnapshotV1)))[0] = c.pointer(self.raw)
            return reply(diag)

        def close(out, *diag):
            pointer = c.cast(out, c.POINTER(n.IrFrameSnapshotHandle))
            self.assertEqual(pointer[0], 0x4567)
            if consume:
                pointer[0] = None
                self.pixels[:] = bytes(len(self.pixels))
            return reply(diag, close_status, b"release failed" if close_status != n.AMS_MEL_OK else b"")

        with (mock.patch.object(n, RECEIVE, side_effect=receive) as acquired,
              mock.patch.object(n, VIEW, side_effect=view) as viewed,
              mock.patch.object(n, CLOSE, side_effect=close) as closed):
            yield acquired, viewed, closed

    def test_copy_before_close_and_timeout_contract(self):
        with self.abi() as calls:
            for timeout in (True, "0", -1, 1 << 32):
                expect_error(self, INVALID, lambda: self.image.receive_representation_snapshot(timeout),
                             diagnostic=("timeout_ms must be an integer" if type(timeout) is not int else
                                         "timeout_ms must be representable in uint32_t"))
            for call in calls:
                call.assert_not_called()
            result = self.image.receive_representation_snapshot(0xffffffff)
            self.assertEqual(calls[0].call_args.args[1], 0xffffffff)
            for call in calls:
                call.assert_called_once()
        self.assertEqual(bytes(self.pixels), bytes(len(self.payload)))
        self.assertIs(type(result.pixels), bytes)
        self.assertEqual(result.pixels, self.payload)
        self.assertEqual(result.representation, ir.ImageRepresentation(self.admitted, 8))

    def test_populated_metadata_is_copied_with_float32_pixels(self):
        label = c.create_string_buffer("face-α".encode())
        flags = (c.c_uint32 * 3)(n.AMS_MEL_IR_IMAGE_FLAG_SCAN_FIRST, n.AMS_MEL_IR_IMAGE_FLAG_SCAN_LAST,
                                 n.AMS_MEL_IR_IMAGE_FLAG_SCAN_FIRST)
        inertial = (n.IrSensorInertialStateV1 * 1)()
        navigation = (n.IrSensorNavStateV1 * 1)()
        inertial[0].system_time_ns = -101
        inertial[0].q_xyzw = n.IrQuaternionV1(1, 2, 3, 4)
        navigation[0].coordinate_system = n.AMS_MEL_IR_COORDINATE_NED_PLATFORM
        navigation[0].orientation.kind = n.AMS_MEL_IR_ORIENTATION_QUATERNION
        navigation[0].orientation.quaternion = n.IrQuaternionV1(5, 6, 7, 8)
        self.raw.contributing_sensor.location.key = n.StringViewV1(label, len(label) - 1)
        self.raw.contributing_sensor.sensor_id = 0xf1234567
        self.raw.image_flags = n.U32SpanV1(flags, len(flags))
        self.raw.sensor_inertial_states = n.IrSensorInertialStateSpanV1(inertial, len(inertial))
        self.raw.sensor_nav_states = n.IrSensorNavStateSpanV1(navigation, len(navigation))
        with self.abi() as (_, _, close):
            frame = self.image.receive_representation_snapshot(0)
            close.assert_called_once()
        for backing in (label, flags, inertial, navigation):
            c.memset(c.addressof(backing), 0, c.sizeof(backing))
        self.assertEqual(frame.contributing_sensor, ir.ContributingSensor(
            common.ComponentLocation(0, 0, 0, "face-α", ""), 0xf1234567))
        self.assertEqual(frame.image_flags, (ir.ImageFlag.SCAN_FIRST, ir.ImageFlag.SCAN_LAST, ir.ImageFlag.SCAN_FIRST))
        nav_error = ir.NavError(0, 0, 0, 0)
        vector = ir.Directional(0, 0, 0)
        euler = ir.Euler(0, 0, 0)
        self.assertEqual(frame.sensor_inertial_states, (ir.SensorInertialState(
            -101, ir.Quaternion(1, 2, 3, 4), ir.Quaternion(0, 0, 0, 0), vector, vector, ir.Uncertainty(0, 0)),))
        self.assertEqual(frame.sensor_nav_states, (ir.SensorNavState(
            vector, nav_error, vector, nav_error, vector, nav_error, ir.Quaternion(5, 6, 7, 8), nav_error,
            euler, nav_error, euler, nav_error, ir.CoordinateSystem.NED_PLATFORM),))
        self.assertEqual(frame.pixels, self.payload)
        assert_owned(self, frame)

    def test_live_image_rechecked_after_private_preparation(self):
        prepare = impl._SnapshotDiagnostic

        def prepare_after_close():
            self.image._owner.value = None
            return prepare()

        with self.abi() as calls, mock.patch.object(impl, "_SnapshotDiagnostic", side_effect=prepare_after_close):
            expect_error(self, INVALID, lambda: self.image.receive_representation_snapshot(0), diagnostic="ImageStream is closed")
            for call in calls:
                call.assert_not_called()

    def test_each_contradictory_descriptor_or_span_releases_once(self):
        overflow_address = c.cast(c.c_void_p(-4), c.POINTER(c.c_uint8))
        cases = (
            (self.representation.admitted, "profile", 2, "representation disagrees"),
            (self.representation.admitted, "bit_depth", 16, "representation disagrees"),
            (self.representation.admitted, "byte_order", 2, "representation disagrees"),
            (self.representation.admitted, "alignment", 1, "representation disagrees"),
            (self.representation, "row_pitch_bytes", 4, "invalid tight row pitch"),
            (self.raw, "bits_per_pixel", 16, "violates the TIGHT_F32 profile"),
            (self.raw, "number_of_bands", 2, "violates the TIGHT_F32 profile"),
            (self.raw, "pixel_format", 99, "violates the TIGHT_F32 profile"),
            (self.raw, "height", 0, "dimensions must be positive"),
            (self.raw, "height", 0xffffffff, "dimensions do not match pixel count"),
            (self.raw, "pixels", n.U8SpanV1(self.pixels, 7), "dimensions do not match pixel count"),
            (self.raw, "pixels", n.U8SpanV1(self.pixels, 9), "dimensions do not match pixel count"),
            (self.raw, "pixels", n.U8SpanV1(None, 8), "NULL pointer"),
            (self.raw, "pixels", n.U8SpanV1(overflow_address, 8), "address overflows"),
        )
        for record, field, value, message in cases:
            original = bytes(record)
            setattr(record, field, value)
            try:
                with self.subTest(field=field, value=value), self.abi() as calls:
                    with self.assertRaisesRegex(common.MelError, message) as error:
                        self.image.receive_representation_snapshot(0)
                    self.assertIs(error.exception.kind, PROTOCOL)
                    self.assertIsNone(error.exception.native_status)
                    for call in calls:
                        call.assert_called_once()
            finally:
                c.memmove(c.byref(record), original, len(original))
        # Width zero with a consistent pitch must fail even before inspecting pixels.
        self.raw.width = self.representation.row_pitch_bytes = 0
        with self.abi() as (_, _, close):
            expect_error(self, PROTOCOL, lambda: self.image.receive_representation_snapshot(0),
                         diagnostic="native snapshot dimensions must be positive")
            close.assert_called_once()

    def test_status_handle_and_diagnostic_checks(self):
        for status, handle, text in ((n.AMS_MEL_OK, None, b""), (n.AMS_MEL_TIMEOUT, 0x4567, b""),
                                     (n.AMS_MEL_OK, 0x4567, b"\xff")):
            with self.subTest(status=status, handle=handle), self.abi(status=status, handle=handle, text=text) as (receive, view, close):
                expect_error(self, common.ErrorKind.INVALID_UTF8 if text else PROTOCOL,
                             lambda: self.image.receive_representation_snapshot(0), status=status,
                             diagnostic=("native provider returned invalid UTF-8 in diagnostic" if text else
                                         "snapshot receive status and handle disagree"), required=len(text) + 1)
                receive.assert_called_once()
                view.assert_not_called()
                self.assertEqual(close.call_count, bool(text))

    def test_close_failure_never_publishes_or_retries(self):
        for consume in (True, False):
            with (self.subTest(consume=consume),
                  self.abi(close_status=n.AMS_MEL_PROVIDER_FAILED, consume=consume) as (_, view, close)):
                error = expect_error(self, common.ErrorKind.PROVIDER_FAILED if consume else PROTOCOL,
                                     lambda: self.image.receive_representation_snapshot(0), status=n.AMS_MEL_PROVIDER_FAILED,
                                     diagnostic="release failed" if consume else "snapshot Close did not consume its handle",
                                     required=15)
                if not consume:
                    self.assertEqual(error.__cause__.diagnostic, "release failed")
                view.assert_called_once()
                close.assert_called_once()

    def test_conversion_exception_remains_primary_if_close_also_fails(self):
        self.raw.bits_per_pixel = 16
        with self.abi(close_status=n.AMS_MEL_PROVIDER_FAILED) as (_, _, close):
            error = expect_error(self, PROTOCOL, lambda: self.image.receive_representation_snapshot(0),
                                 diagnostic="native snapshot violates the TIGHT_F32 profile")
            self.assertIs(error.__cause__.kind, common.ErrorKind.PROVIDER_FAILED)
            self.assertEqual(error.__cause__.diagnostic, "release failed")
            close.assert_called_once()
