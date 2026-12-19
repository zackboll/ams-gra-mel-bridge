"""Compiled mock and boundary qualification of versioned Python IR acquisition."""

from contextlib import contextmanager
import ctypes as c
from dataclasses import FrozenInstanceError, fields, replace
import os
from pathlib import Path
import pickle
import tempfile
import unittest
from unittest import mock

from ams_mel import common, ir
from ams_mel import _image_snapshot as impl, _native as n, _session
import test_image_stream as legacy
from test_ir_image_control import config as control_config
from test_ir_image_metadata import bad as bad_pixel_event
from test_ir_image_snapshot import assert_owned, expect_error, reply, rich_value


OPEN = "ams_mel_ir_stream_open_v2"
RECEIVE = "ams_mel_ir_stream_receive_snapshot_v2"
PROTOCOL = common.ErrorKind.PROTOCOL_INCONSISTENCY
INVALID = common.ErrorKind.INVALID_ARGUMENT
INIT = common.ErrorKind.INITIALIZATION_FAILED
LITTLE, BIG = ir.PixelByteOrder.LITTLE, ir.PixelByteOrder.BIG
FULL, LSB, MSB = ir.PixelBitAlignment.FULL, ir.PixelBitAlignment.LSB, ir.PixelBitAlignment.MSB
U8, U16 = ir.PixelStorageProfile.TIGHT_U8, ir.PixelStorageProfile.TIGHT_U16
MONO8 = ir.ImageAcquisitionAgreement(U8, 8, ir.PixelByteOrder.NOT_APPLICABLE, FULL)
MONO12 = ir.ImageAcquisitionAgreement(U16, 12, BIG, MSB)
MATRIX = tuple(ir.ImageAcquisitionAgreement(U16, depth, order, alignment)
               for depth in (10, 12, 14, 16) for order in (LITTLE, BIG)
               for alignment in ((FULL,) if depth == 16 else (LSB, MSB)))


def config(size=16):
    return replace(legacy.ImageStreamTests.config(), buffer_count=1, buffer_size=size)


def open_mock(scenario):
    provider = Path(os.environ["AMS_MEL_TEST_PROVIDER_DIR"]) / "libmock_ir_provider.so"
    return ir.Session.open(provider, scenario, "")


def expected(agreement, frame_id, width):
    return ir.RepresentationFrameSnapshot(
        1, 2, width, 2, 16, 1, 0.25, 0.125,
        ir.ContributingSensor(common.ComponentLocation(0, 0, 0, "", ""), 0),
        ir.PixelFormat.MONO, frame_id, 2, 4, ir.SnapshotImageType.STARING, ir.ImageFlip.HORIZONTAL,
        (), 0.5, -0.25, 7, 9, (), (), 3, bytes(range(frame_id, frame_id + 4 * width)),
        ir.ImageRepresentation(agreement, width * 2),
    )


class RepresentationMockTests(unittest.TestCase):
    def test_all_integer_profiles_copy_and_release(self):
        self.assertEqual(len(set(MATRIX)), 14)
        for agreement in MATRIX:
            with self.subTest(agreement=agreement), tempfile.TemporaryDirectory() as directory:
                log = Path(directory) / "lifetime.log"
                with mock.patch.dict(os.environ, AMS_MEL_TEST_LIFETIME_LOG=str(log)):
                    self.check_profile(agreement, log)

    def check_profile(self, agreement, log):
        # Existing subframe fixture advertises 3 columns but publishes 2.
        width = 2 if agreement == MONO12 else 3
        mode = "subframe" if width == 2 else "cycles"
        with open_mock(f"registration020-acquisition-u{agreement.bit_depth}-pixel-{mode}") as session:
            with session.open_image_stream_with_agreement(config(), agreement) as image:
                self.assertNotIn("internal_registered", log.read_text().splitlines())
                for timeout in (0, 2):
                    expect_error(self, common.ErrorKind.TIMEOUT, lambda: image.receive_representation_snapshot(timeout),
                                 status=n.AMS_MEL_TIMEOUT, required=1)
                with image.channel_view() as view, session.open_host_buffer(16, -20) as buffer, image.open_metadata() as metadata:
                    view.register_buffer(buffer)
                    try:
                        image.start()
                        self.assertEqual(metadata.receive(0), bad_pixel_event())
                        self.assertEqual(image.counters(), ir.StreamCounters(2, 0, 0))
                        text = "use stream_receive_snapshot_v2 for this profile"
                        for legacy_receive in (image.receive, image.receive_snapshot):
                            expect_error(self, INIT, lambda: legacy_receive(0), status=n.AMS_MEL_INITIALIZATION_FAILED,
                                         diagnostic=text, required=len(text) + 1)
                        self.assertEqual(log.read_text().splitlines().count("pixel_released"), 0)
                        first = image.receive_representation_snapshot(0)
                        self.assertEqual(log.read_text().splitlines().count("pixel_released"), 1)
                        second = image.receive_representation_snapshot(1000)
                        self.assertEqual(log.read_text().splitlines().count("pixel_released"), 2)
                        self.assertEqual(image.counters(), ir.StreamCounters(2, 0, 0))
                    finally:
                        view.disable()
                        view.unregister_buffer(buffer)
                image.stop()
        events = log.read_text().splitlines()
        for event in ("internal_registered", "channel_enabled", "channel_disabled", "library_unloaded"):
            self.assertEqual(events.count(event), 1, events)
        self.assertEqual(events.count("pixel_delivered"), 2)
        self.assertLess(events.index("pixel_released"), events.index("library_unloaded"))
        self.assertEqual(first, expected(agreement, 33, width))
        self.assertEqual(second, expected(agreement, 32, width))
        self.assertEqual(first.representation.admitted.storage_bits, 16)
        self.assertNotIsInstance(first, ir.FrameSnapshot)
        self.assertEqual(pickle.loads(pickle.dumps(first)), first)
        self.assertFalse(hasattr(first, "close"))
        assert_owned(self, first)
        for value, field in ((first, "pixels"), (first.representation, "row_pitch_bytes"),
                             (first.representation.admitted, "bit_depth")):
            with self.assertRaises(FrozenInstanceError):
                setattr(value, field, None)

    def test_native_capability_rejection(self):
        for suffix, size, agreement in (
            *((bad, 16, MONO12) for bad in ("padded", "narrow", "cap-zero", "cap-bands", "cap-rgb")),
            ("exact", 11, MONO12),
            ("exact", 12, replace(MONO12, bit_depth=10)),
        ):
            with self.subTest(suffix=suffix, size=size, agreement=agreement):
                with open_mock(f"registration020-acquisition-u12-pixel-{suffix}") as session:
                    message = "incompatible monochrome channel, capability, pitch or buffer size"
                    expect_error(self, INIT, lambda: session.open_image_stream_with_agreement(config(size), agreement),
                                 status=n.AMS_MEL_INITIALIZATION_FAILED, diagnostic=message, required=len(message) + 1)
                    self.assertTrue(session.is_open)

    def test_stopped_stream_drains_queued_pixels(self):
        with open_mock("registration020-acquisition-u12-pixel-exact") as session:
            with session.open_image_stream_with_agreement(config(12), MONO12) as image:
                image.start()
                image.stop()
                self.assertEqual(image.receive_representation_snapshot(0), expected(MONO12, 32, 3))
                expect_error(self, common.ErrorKind.STREAM_STOPPED, lambda: image.receive_representation_snapshot(0),
                             status=n.AMS_MEL_STREAM_STOPPED, required=1)

    def test_control_only_refuses_new_receive(self):
        with open_mock("image-control-zero") as session, session.open_image_control(control_config()) as image:
            text = "image receive unavailable on control-only attachment"
            for started in (False, True):
                if started:
                    image.start()
                expect_error(self, INIT, lambda: image.receive_representation_snapshot(0),
                             status=n.AMS_MEL_INITIALIZATION_FAILED, diagnostic=text, required=len(text) + 1)

    def test_mono8_versioned_and_legacy_keep_one_fifo(self):
        with open_mock("full-frame-rich") as session, session.open_image_stream(legacy.ImageStreamTests.config()) as image:
            image.start()
            frame = image.receive_representation_snapshot(1000)
            second = image.receive_snapshot(1000)
            expect_error(self, common.ErrorKind.TIMEOUT, lambda: image.receive(0), status=n.AMS_MEL_TIMEOUT, required=1)
        self.assertEqual(second, rich_value())
        values = {f.name: getattr(second, f.name) for f in fields(second)}
        self.assertEqual(frame, ir.RepresentationFrameSnapshot(**values, representation=ir.ImageRepresentation(MONO8, 4)))
        self.assertEqual(frame.representation.admitted.storage_bits, 8)


class AgreementBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.session = ir.Session._from_owner(n.SessionHandle(0x1234))
        self.addCleanup(setattr, self.session._owner, "value", None)

    def test_agreement_type_and_combination_validation(self):
        for profile, depth, order, alignment in (
            (2, 12, BIG, MSB), (U16, True, BIG, MSB), (U16, 12.0, BIG, MSB),
            (U16, 12, 2, MSB), (U16, 12, BIG, 2), (3, 32, BIG, FULL),
            (U16, 8, BIG, MSB), (U16, 32, LITTLE, FULL), (U16, 11, LITTLE, MSB),
            (U16, 12, BIG, FULL), (U16, 16, BIG, LSB), (U16, 16, LITTLE, MSB),
            (U16, 14, ir.PixelByteOrder.NOT_APPLICABLE, MSB), (U8, 8, LITTLE, FULL),
        ):
            with self.subTest(profile=profile, depth=depth, order=order, alignment=alignment):
                message = ("invalid image acquisition agreement field types"
                           if (type(profile), type(depth), type(order), type(alignment)) !=
                           (ir.PixelStorageProfile, int, ir.PixelByteOrder, ir.PixelBitAlignment)
                           else "unsupported image acquisition agreement")
                expect_error(self, INVALID, lambda: ir.ImageAcquisitionAgreement(profile, depth, order, alignment),
                             diagnostic=message)
        with mock.patch.object(n, OPEN) as native:
            for agreement in (None, MONO8, (U16, 12, BIG, MSB)):
                expect_error(self, INVALID, lambda: self.session.open_image_stream_with_agreement(config(), agreement),
                             diagnostic=("explicit Image acquisition requires TIGHT_U16 or TIGHT_F32" if agreement is MONO8
                                         else "agreement must be ImageAcquisitionAgreement"))
            expect_error(self, INVALID, lambda: self.session.open_image_stream_with_agreement(None, MONO12),
                         diagnostic="config must be ImageConfig")
            native.assert_not_called()

    def test_open_preparation_and_construction_precede_live_admission(self):
        with mock.patch.object(n, OPEN) as native:
            with mock.patch.object(ir.ImageStream, "_from_owner", side_effect=MemoryError("construction")):
                with self.assertRaisesRegex(MemoryError, "construction"):
                    self.session.open_image_stream_with_agreement(config(), MONO12)
            prepare = _session._SnapshotDiagnostic

            def prepare_after_close():
                self.session._owner.value = None
                return prepare()

            with mock.patch.object(_session, "_SnapshotDiagnostic", side_effect=prepare_after_close):
                expect_error(self, INVALID, lambda: self.session.open_image_stream_with_agreement(config(), MONO12),
                             diagnostic="Session is closed")
            native.assert_not_called()

    def test_open_ownership_diagnostic_and_cleanup(self):
        for status, handle, text, required, kind in (
            (n.AMS_MEL_INITIALIZATION_FAILED, None, "échec".encode(), 7, INIT),
            (n.AMS_MEL_INITIALIZATION_FAILED, None, b"", 10000, INIT),
            (n.AMS_MEL_PROVIDER_FAILED, 0x2468, b"failed", 7, PROTOCOL),
            (n.AMS_MEL_OK, None, b"", 1, PROTOCOL),
            (n.AMS_MEL_OK, 0x2468, b"\xff", 2, common.ErrorKind.INVALID_UTF8),
            (n.AMS_MEL_OK, 0x2468, b"", 1, None),
        ):
            def open_native(session, raw_config, raw_agreement, out, *diag):
                self.assertEqual(session.value, 0x1234)
                raw = c.cast(raw_agreement, c.POINTER(n.IrAcquisitionV1)).contents
                self.assertEqual((raw.profile, raw.bit_depth, raw.byte_order, raw.alignment), (2, 12, 2, 2))
                cfg = c.cast(raw_config, c.POINTER(n.IrStreamConfigV1)).contents
                self.assertEqual((cfg.buffer_count, cfg.buffer_size, cfg.queue_capacity), (1, 16, 4))
                c.cast(out, c.POINTER(n.IrStreamHandle))[0] = handle
                return reply(diag, status, text, required)

            def close_native(out, *diag):
                pointer = c.cast(out, c.POINTER(n.IrStreamHandle))
                self.assertEqual(pointer[0], 0x2468)
                pointer[0] = None
                if kind is not None:
                    return reply(diag, n.AMS_MEL_PROVIDER_FAILED, b"close refused")
                return reply(diag)

            with (self.subTest(status=status, handle=handle, text=text),
                  mock.patch.object(n, OPEN, side_effect=open_native) as opened,
                  mock.patch.object(n, "ams_mel_ir_stream_close", side_effect=close_native) as closed):
                if kind is None:
                    with self.session.open_image_stream_with_agreement(config(), MONO12) as image:
                        self.assertTrue(image.is_open)
                    self.assertFalse(image.is_open)
                else:
                    diagnostic = ("échec" if text == "échec".encode() else
                                  "stream open status and handle disagree" if (status == n.AMS_MEL_OK) != bool(handle) else
                                  "native provider returned invalid UTF-8 in diagnostic" if text == b"\xff" else None)
                    error = expect_error(self, kind, lambda: self.session.open_image_stream_with_agreement(config(), MONO12),
                                         status=status, diagnostic=diagnostic, required=required)
                    if status == n.AMS_MEL_OK and handle:
                        self.assertEqual(error.__cause__.diagnostic, "close refused")
                opened.assert_called_once()
                self.assertEqual(closed.call_count, int(status == n.AMS_MEL_OK and handle is not None))


class RepresentationBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.image = ir.ImageStream._from_owner(n.IrStreamHandle(0x1234), MONO12)
        self.addCleanup(setattr, self.image._owner, "value", None)
        self.pixels = (c.c_uint8 * 4)(128, 1, 255, 16)
        self.raw = n.IrFrameSnapshotV1(width=2, height=1, bits_per_pixel=16, number_of_bands=1,
                                      pixels=n.U8SpanV1(self.pixels, 4))
        self.representation = n.IrRepresentationV1(n.IrAcquisitionV1(2, 12, 2, 2), 4)

    @contextmanager
    def abi(self, *, status=n.AMS_MEL_OK, handle=0x4567, text=b"", close_failure=False, consume=True):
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
                self.pixels[:] = (0, 0, 0, 0)
            return reply(diag, n.AMS_MEL_PROVIDER_FAILED, b"release failed") if close_failure else reply(diag)

        with (mock.patch.object(n, RECEIVE, side_effect=receive) as acquired,
              mock.patch.object(n, "ams_mel_ir_frame_snapshot_view", side_effect=view) as viewed,
              mock.patch.object(n, "ams_mel_ir_frame_snapshot_close", side_effect=close) as closed):
            yield acquired, viewed, closed

    def test_timeout_validation_and_copy_before_release(self):
        with self.abi() as (receive, view, close):
            for timeout in (True, 3.5, "0", None, -1, 1 << 32):
                expect_error(self, INVALID, lambda: self.image.receive_representation_snapshot(timeout),
                             diagnostic=("timeout_ms must be an integer" if type(timeout) is not int else
                                         "timeout_ms must be representable in uint32_t"))
            receive.assert_not_called()
            result = self.image.receive_representation_snapshot(0xffffffff)
            receive.assert_called_once()
            self.assertEqual(receive.call_args.args[1], 0xffffffff)
            view.assert_called_once()
            close.assert_called_once()
        self.assertEqual(bytes(self.pixels), b"\x00" * 4)
        self.assertEqual(result.pixels, b"\x80\x01\xff\x10")

    def test_live_image_is_rechecked_after_versioned_preparation(self):
        prepare = impl._SnapshotDiagnostic

        def prepare_after_close():
            self.image._owner.value = None
            return prepare()

        with self.abi() as calls, mock.patch.object(impl, "_SnapshotDiagnostic", side_effect=prepare_after_close):
            expect_error(self, INVALID, lambda: self.image.receive_representation_snapshot(0), diagnostic="ImageStream is closed")
            for call in calls:
                call.assert_not_called()

    def test_representation_and_storage_mismatches_fail_closed(self):
        cases = (
            (self.representation.admitted, "profile", 3), (self.representation.admitted, "bit_depth", 14),
            (self.representation.admitted, "byte_order", 1), (self.representation.admitted, "alignment", 1),
            (self.representation, "row_pitch_bytes", 0), (self.representation, "row_pitch_bytes", 5),
            (self.raw, "width", 0), (self.raw, "height", 0), (self.raw, "height", 0xffffffff),
            (self.raw, "bits_per_pixel", 12), (self.raw, "number_of_bands", 2), (self.raw, "pixel_format", 99),
            (self.raw, "pixels", n.U8SpanV1(None, 4)), (self.raw, "pixels", n.U8SpanV1(self.pixels, 3)),
            (self.raw, "pixels", n.U8SpanV1(self.pixels, 5)),
        )
        for struct, field, bad in cases:
            original = bytes(struct)
            setattr(struct, field, bad)
            try:
                with self.subTest(field=field, bad=bad), self.abi() as (receive, view, close):
                    with self.assertRaises(common.MelError) as caught:
                        self.image.receive_representation_snapshot(0)
                    self.assertIs(caught.exception.kind, PROTOCOL)
                    self.assertIsNone(caught.exception.native_status)
                    receive.assert_called_once()
                    view.assert_called_once()
                    close.assert_called_once()
            finally:
                c.memmove(c.byref(struct), original, len(original))

    def test_receive_status_and_ownership_control_cleanup(self):
        for status, handle, text, cleanup in (
            (n.AMS_MEL_OK, None, b"", False), (n.AMS_MEL_TIMEOUT, 0x4567, b"", False),
            (n.AMS_MEL_OK, 0x4567, b"\xff", True),
        ):
            with self.subTest(status=status, handle=handle), self.abi(status=status, handle=handle, text=text) as (receive, view, close):
                expect_error(self, common.ErrorKind.INVALID_UTF8 if cleanup else PROTOCOL,
                             lambda: self.image.receive_representation_snapshot(0), status=status,
                             diagnostic=("native provider returned invalid UTF-8 in diagnostic" if cleanup else
                                         "snapshot receive status and handle disagree"),
                             required=len(text) + 1)
                receive.assert_called_once()
                view.assert_not_called()
                self.assertEqual(close.call_count, int(cleanup))

    def test_cleanup_failure_and_primary_exception_precedence(self):
        with self.abi(close_failure=True, consume=False) as (_, _, close):
            error = expect_error(self, PROTOCOL, lambda: self.image.receive_representation_snapshot(0),
                                 status=n.AMS_MEL_PROVIDER_FAILED, diagnostic="snapshot Close did not consume its handle", required=15)
            self.assertEqual(error.__cause__.diagnostic, "release failed")
            close.assert_called_once()
        primary = MemoryError("copy allocation")
        with (self.abi(close_failure=True) as (_, _, close),
              mock.patch.object(impl, "_copy_representation_snapshot", side_effect=primary)):
            with self.assertRaises(MemoryError) as caught:
                self.image.receive_representation_snapshot(0)
            self.assertIs(caught.exception, primary)
            self.assertEqual((primary.__cause__.native_status, primary.__cause__.diagnostic),
                             (n.AMS_MEL_PROVIDER_FAILED, "release failed"))
            close.assert_called_once()


if __name__ == "__main__":
    unittest.main(defaultTest="RepresentationMockTests")
