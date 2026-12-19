"""Compiled-mock header delivery and separate, deterministic ABI-boundary faults."""

from contextlib import ExitStack
import ctypes as c
from dataclasses import FrozenInstanceError, astuple, fields
import os
import pickle
import subprocess
import sys
import unittest
from unittest import mock
import weakref

from ams_mel import _native as n, _session, _stacked, common, ir
from test_common_channel import assert_owned_graph
from test_ir_health import _HealthTestCase, provider
from test_ir_stacked_foundation import config, no_acquisition


OPEN = "ams_mel_ir_stacked_open_listener"
RECEIVE = "ams_mel_ir_stacked_receive_header"
VIEW = "ams_mel_ir_stack_header_view"
CLOSE = "ams_mel_ir_stack_header_close"
K = common.ErrorKind
U32 = (1 << 32) - 1
FIELDS = (
    "capability_id", "activity_id", "stack_id", "packed_pixels_size", "width", "height",
    "dead_pixel_mask", "platform_id", "stack_depth", "txa_fom", "bit_depth", "pixel_depth",
)


def expected_header(stack_id):
    return ir.StackFrameHeader(
        common.UciId(bytes([0x80, 0x7F]) + bytes(14), "cap-μ"),
        common.UciId(bytes([0, 0xFF]) + bytes(14), ""),
        stack_id, 0xFEDCBA98, 0xFFFF, 0x8000, 0x80000001, 0xFEDC, 0xABCD, 9, 24, 17,
    )


class StackedHeaderTests(_HealthTestCase):
    """Actual Stacked owners and C facade; mocks here only spy on real calls."""

    def session(self, scenario):
        session = ir.Session.open(provider(), scenario, "")
        self.addCleanup(session.close)
        return session

    def setup_stack(self, stack, scenario, depth, ids):
        session = stack.enter_context(self.session(scenario))
        channel = stack.enter_context(session.open_stacked_channel_with_listener(config(), depth))
        view = stack.enter_context(channel.channel_view())
        buffers = [stack.enter_context(session.open_host_buffer(32, ident)) for ident in ids]
        for buffer in buffers:
            view.register_buffer(buffer)
            stack.callback(view.unregister_buffer, buffer)
        stack.callback(view.disable)
        return session, channel, view

    def test_factory_boundaries_and_identity_forwarding(self):
        # The native lifecycle fixture verifies both UUIDs, all labels, type,
        # location, disabled flags and the exact listener alternative.
        cfg = ir.StackedConfig(
            common.UciId(bytes(range(0xA0, 0xB0)), "consumer channel"),
            common.UciId(bytes(range(0xF0, 0x100)), "consumer platform"),
            common.ComponentLocation(1.25, -2.5, 3.75, "station", "platform"),
        )
        for depth in (1, 64):
            with self.subTest(depth=depth), self.session("lifecycle051:stacked-listener:success") as session:
                before = self.events().count("stacked_attach_requested")
                with mock.patch.object(n, OPEN, wraps=getattr(n, OPEN)) as native:
                    with session.open_stacked_channel_with_listener(cfg, depth) as channel:
                        self.assertIs(type(channel), ir.StackedChannel)
                        native.assert_called_once()
                        self.assertEqual(native.call_args.args[2], depth)
                        self.assertEqual(self.events().count("stacked_attach_requested"), before + 1)
                        self.error(K.STREAM_STOPPED, lambda: channel.receive_header(0),
                                   n.AMS_MEL_STREAM_STOPPED)
                        self.error(K.PROVIDER_FAILED, channel.enable, n.AMS_MEL_PROVIDER_FAILED)
                self.assertEqual(self.events().count("lifecycle_config_verified"), before + 1)
        self.assertNotIn("stacked_enabled", self.events())
        no_acquisition(self, self.events())

    def test_invalid_arguments_and_listener_free_receive(self):
        class IntSubclass(int):
            pass

        with self.session("stacked-config") as session, mock.patch.object(n, OPEN) as native:
            for capacity in (True, False, 1.0, -1, 0, 65, 1 << 100, IntSubclass(1), "1", None):
                with self.subTest(capacity=capacity):
                    self.error(K.INVALID_ARGUMENT,
                               lambda: session.open_stacked_channel_with_listener(config(), capacity))
            self.error(K.INVALID_ARGUMENT, lambda: session.open_stacked_channel_with_listener(None, 1))
            damaged = config()
            object.__setattr__(damaged, "platform_id", None)
            self.error(K.INVALID_ARGUMENT, lambda: session.open_stacked_channel_with_listener(damaged, 1))
            native.assert_not_called()
            with session.open_stacked_channel(config()) as channel:
                self.assertIn("stacked_config_verified", self.events())
                self.error(K.INVALID_ARGUMENT, lambda: channel.receive_header(0), n.AMS_MEL_INVALID_ARGUMENT)
                with mock.patch.object(n, RECEIVE) as receive:
                    for timeout in (True, -1, 1 << 32, 0.0, None):
                        self.error(K.INVALID_ARGUMENT, lambda: channel.receive_header(timeout))
                    receive.assert_not_called()
            with mock.patch.object(n, RECEIVE) as receive:
                self.error(K.INVALID_ARGUMENT, lambda: channel.receive_header(0))
                receive.assert_not_called()

    def test_provider_refusal_and_releasing_rollback(self):
        for scenario, kind, status, diagnostic, attached, detached in (
            ("stacked-not-advertised", K.INITIALIZATION_FAILED, n.AMS_MEL_INITIALIZATION_FAILED,
             "provider does not advertise Stacked", 0, 0),
            ("stacked-attach-null", K.FACTORY_FAILED, n.AMS_MEL_FACTORY_FAILED,
             "attachChannel returned null", 1, 0),
            ("stack-listener-refused", K.FACTORY_FAILED, n.AMS_MEL_FACTORY_FAILED,
             "attachChannel returned null", 1, 0),
            ("stacked-wrong-concrete", K.INITIALIZATION_FAILED, n.AMS_MEL_INITIALIZATION_FAILED,
             "attached channel is not a StackedImageChannel", 1, 1),
        ):
            with self.subTest(scenario=scenario), self.session(scenario) as session:
                before = self.events()
                self.error(kind, lambda: session.open_stacked_channel_with_listener(config(), 1),
                           status, diagnostic)
                self.assertTrue(session.is_open)
                new = self.events()[len(before):]
                self.assertEqual(new.count("stacked_attach_requested"), attached)
                self.assertEqual(new.count("channel_detached"), detached)
                if scenario == "stack-listener-refused":
                    with session.open_stacked_channel(config()):
                        pass

    def test_complete_copied_headers_and_common_metadata(self):
        self.assertEqual(tuple(field.name for field in fields(ir.StackFrameHeader)), FIELDS)
        with ExitStack() as stack:
            session, channel, view = self.setup_stack(stack, "stack-listener:rich", 2, (U32, 0))
            view_ref = weakref.ref(channel)
            report_stream = stack.enter_context(view.open_comms_metadata(1))
            expected_counts = ir.CommsMetadataCounters(1, 0, 0)
            self.assertEqual(report_stream.counters(), expected_counts)
            session.close()  # The typed owner and its Buffers keep the provider graph.
            channel.enable()
            self.assertEqual(self.events().count("buffer_released"), 2)
            close = getattr(n, CLOSE)
            with mock.patch.object(n, CLOSE, wraps=close) as closed:
                first = channel.receive_header(U32)
                closed.assert_called_once()
                second = channel.receive_header(0)
                self.assertEqual(closed.call_count, 2)
                self.error(K.TIMEOUT, lambda: channel.receive_header(2), n.AMS_MEL_TIMEOUT)
                self.assertEqual(closed.call_count, 2)
            self.assertEqual(report_stream.counters(), expected_counts)
            self.assertEqual(report_stream.receive(0), ir.CommsTestReport(0xABCDEF01, 0xFEDCBA98))
            self.error(K.TIMEOUT, lambda: report_stream.receive(0), n.AMS_MEL_TIMEOUT)
        self.assertEqual(self.events().count("buffer_released"), 2)
        self.assertEqual(self.events().count("buffer_destroyed"), 2)
        self.assertIn("library_unloaded", self.events())
        del channel
        self.assertIsNone(view_ref())
        self.assertEqual(astuple(first), (
            (bytes([0x80, 0x7F]) + bytes(14), "cap-μ"),
            (bytes([0, 0xFF]) + bytes(14), "activity-雪-🌍"),
            U32, U32, 0xFFFF, 0x8000, U32, 0xFFFF, 0xFFFF, 0xFF, 0xFF, 0,
        ))
        self.assertEqual(astuple(second), (
            (bytes([0x81, 0x7E]) + bytes(14), "cap-β"),
            (bytes([1, 0xFE]) + bytes(14), "activity-é"),
            0, 0, 0, 0xFFFF, 0, 0, 0, 0, 0, 0xFF,
        ))
        assert_owned_graph(self, first)
        assert_owned_graph(self, second)
        self.assertEqual(pickle.loads(pickle.dumps(first)), first)
        self.assertFalse(hasattr(first, "close"))
        with self.assertRaises(FrozenInstanceError):
            first.stack_id = 10
        with self.assertRaises(FrozenInstanceError):
            first.activity_id.descriptive_label = "changed"

    def test_enable_fifo_overflow_disable_and_drain(self):
        with ExitStack() as stack:
            _, channel, view = self.setup_stack(stack, "stack-listener-thread:fifo", 2, (40, 7, 90))
            self.error(K.STREAM_STOPPED, lambda: channel.receive_header(0), n.AMS_MEL_STREAM_STOPPED)
            channel.enable()
            self.assertEqual(self.events().count("buffer_released"), 3)
            self.error(K.PROVIDER_FAILED, channel.close, n.AMS_MEL_PROVIDER_FAILED)
            self.assertTrue(channel.is_open)
            view.disable()
            self.assertEqual(channel.receive_header(0), expected_header(40))
            self.assertEqual(channel.receive_header(100), expected_header(7))
            self.error(K.STREAM_STOPPED, lambda: channel.receive_header(0), n.AMS_MEL_STREAM_STOPPED)
        self.assertEqual(self.events().count("buffer_released"), 3)

    def test_native_registration_limit_and_enabled_lifecycle(self):
        with ExitStack() as stack:
            session, channel, view = self.setup_stack(stack, "stack-listener:rich", 64, range(64))
            with session.open_host_buffer(32, 64) as extra:
                self.error(K.PROVIDER_FAILED, lambda: view.register_buffer(extra), n.AMS_MEL_PROVIDER_FAILED)
                channel.enable()
                self.error(K.PROVIDER_FAILED, lambda: view.register_buffer(extra), n.AMS_MEL_PROVIDER_FAILED)
                for index in range(64):
                    self.assertEqual(channel.receive_header(0).stack_id, index)
                self.error(K.TIMEOUT, lambda: channel.receive_header(0), n.AMS_MEL_TIMEOUT)
        self.assertEqual(self.events().count("buffer_released"), 64)

    def test_invalid_and_reentrant_callbacks_do_not_publish_extra_headers(self):
        for scenario, published in (("stack-listener:malformed", False), ("stack-listener:reentrant", True),
                                    ("stack-listener-thread:overflow", True)):
            with self.subTest(scenario=scenario), ExitStack() as stack:
                _, channel, _ = self.setup_stack(stack, scenario, 1, (11,))
                channel.enable()
                if published:
                    self.assertEqual(channel.receive_header(0), expected_header(11))
                for timeout in (0, 5):
                    self.error(K.TIMEOUT, lambda: channel.receive_header(timeout), n.AMS_MEL_TIMEOUT)

    def test_retained_return_failures_are_isolated(self):
        for scenario in ("stack-listener:fail", "stack-listener:throw", "stacked-open-detach-fail"):
            with self.subTest(scenario=scenario):
                result = subprocess.run([sys.executable, "-W", "error", __file__, scenario],
                                        capture_output=True, text=True, timeout=20)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


def write_diagnostic(buffer, required, data=b"\0"):
    c.cast(required, n.SizePointer)[0] = len(data)
    c.memmove(buffer, data, len(data))


def set_output(pointer, handle, value):
    c.cast(pointer, c.POINTER(handle)).contents.value = value


class StackedHeaderBoundaryTests(_HealthTestCase):
    """Inject broken outputs only at the private ctypes boundary."""

    def session(self):
        session = ir.Session.open(provider(), "stacked-basic", "")
        self.addCleanup(session.close)
        return session

    def channel(self):
        channel = self.session().open_stacked_channel(config())
        self.addCleanup(channel.close)
        return channel

    def test_factory_rechecks_session_after_preparation(self):
        session = self.session()
        diagnostic = _session._SnapshotDiagnostic

        def preparing():
            session.close()
            return diagnostic()

        with mock.patch.object(_session, "_SnapshotDiagnostic", side_effect=preparing), \
                mock.patch.object(n, OPEN, return_value=n.AMS_MEL_INVALID_ARGUMENT) as native:
            self.error(K.INVALID_ARGUMENT, lambda: session.open_stacked_channel_with_listener(config(), 1),
                       diagnostic="Session is closed")
            native.assert_not_called()

    def test_receive_rechecks_channel_after_preparation(self):
        channel = self.channel()
        diagnostic = _stacked._SnapshotDiagnostic

        def preparing():
            channel.close()
            return diagnostic()

        with mock.patch.object(_stacked, "_SnapshotDiagnostic", side_effect=preparing), \
                mock.patch.object(n, RECEIVE, return_value=n.AMS_MEL_INVALID_ARGUMENT) as native:
            self.error(K.INVALID_ARGUMENT, lambda: channel.receive_header(0),
                       diagnostic="StackedChannel is logically closed")
            native.assert_not_called()

    def test_owner_construction_failure_precedes_attachment(self):
        session = self.session()
        with mock.patch.object(_stacked.StackedChannel, "_from_owner", side_effect=MemoryError), \
                mock.patch.object(n, OPEN) as native:
            with self.assertRaises(MemoryError):
                session.open_stacked_channel_with_listener(config(), 1)
            native.assert_not_called()

    def test_factory_contradictory_ownership_is_not_closed(self):
        session = self.session()
        for status, handle, text in ((n.AMS_MEL_OK, None, b"\0"),
                                     (n.AMS_MEL_FACTORY_FAILED, 13, b"refused\0")):
            with self.subTest(status=status):
                def opened(session_handle, config_pointer, capacity, owner, diagnostic, size, required):
                    set_output(owner, n.IrStackedHandle, handle)
                    write_diagnostic(diagnostic, required, text)
                    return status

                with mock.patch.object(n, OPEN, side_effect=opened) as native, \
                        mock.patch.object(n, "ams_mel_ir_stacked_close") as closed:
                    error = self.error(K.PROTOCOL_INCONSISTENCY,
                                       lambda: session.open_stacked_channel_with_listener(config(), 1), status)
                    native.assert_called_once()
                    closed.assert_not_called()
                if handle:
                    self.assertEqual(error.__cause__.native_status, status)
                    self.assertEqual(error.__cause__.diagnostic, "refused")

    def test_factory_malformed_diagnostic_closes_real_transferred_owner(self):
        session = self.session()
        real_open = getattr(n, OPEN)

        def opened(*args):
            status = real_open(*args)
            self.assertEqual(status, n.AMS_MEL_OK)
            write_diagnostic(args[-3], args[-1], b"\xff\0")
            return status

        with mock.patch.object(n, OPEN, side_effect=opened) as native, \
                mock.patch.object(n, "ams_mel_ir_stacked_close", wraps=n.ams_mel_ir_stacked_close) as close:
            self.error(K.INVALID_UTF8,
                       lambda: session.open_stacked_channel_with_listener(config(), 1), n.AMS_MEL_OK)
            native.assert_called_once()
            close.assert_called_once()
        self.assertEqual(self.events().count("channel_detached"), 1)

    def test_factory_preserves_primary_over_failed_rollback(self):
        session = self.session()

        def opened(session_handle, config_pointer, capacity, owner, diagnostic, size, required):
            set_output(owner, n.IrStackedHandle, 13)
            write_diagnostic(diagnostic, required, b"bad success\0")
            return n.AMS_MEL_OK

        def close(owner, diagnostic, size, required):
            write_diagnostic(diagnostic, required, b"detach refused\0")
            return n.AMS_MEL_PROVIDER_FAILED

        with mock.patch.object(n, OPEN, side_effect=opened), \
                mock.patch.object(n, "ams_mel_ir_stacked_close", side_effect=close) as native_close:
            result = self.error(K.PROTOCOL_INCONSISTENCY,
                                lambda: session.open_stacked_channel_with_listener(config(), 1), n.AMS_MEL_OK)
            native_close.assert_called_once()
        self.assertIs(result.__cause__.kind, K.PROTOCOL_INCONSISTENCY)
        self.assertEqual(result.__cause__.native_status, n.AMS_MEL_PROVIDER_FAILED)
        self.assertEqual(result.__cause__.__cause__.diagnostic, "detach refused")

    def inject_header(self, stack, *, receive_status=n.AMS_MEL_OK, handle=13, diagnostic=b"\0",
                      view_status=n.AMS_MEL_OK, raw=None, close_status=n.AMS_MEL_OK, after_close=None):
        if raw is None:
            raw = n.IrStackHeaderV1()

        def receive(channel, timeout, output, buffer, capacity, required):
            set_output(output, n.IrStackHeaderHandle, handle)
            write_diagnostic(buffer, required, diagnostic)
            return receive_status

        def view(owner, output):
            self.assertEqual(owner.value, handle)
            c.memmove(output, c.byref(raw), c.sizeof(raw))
            return view_status

        def close(owner):
            self.assertEqual(c.cast(owner, c.POINTER(n.IrStackHeaderHandle)).contents.value, handle)
            set_output(owner, n.IrStackHeaderHandle, after_close)
            return close_status

        return tuple(stack.enter_context(mock.patch.object(n, name, side_effect=fn))
                     for name, fn in ((RECEIVE, receive), (VIEW, view), (CLOSE, close)))

    def test_receive_contradictory_ownership_is_not_viewed_or_closed(self):
        channel = self.channel()
        for status, handle, diagnostic in ((n.AMS_MEL_OK, None, b"\0"),
                                            (n.AMS_MEL_TIMEOUT, 13, b"native timeout\0")):
            with self.subTest(status=status), ExitStack() as stack:
                receive, view, close = self.inject_header(stack, receive_status=status, handle=handle,
                                                          diagnostic=diagnostic)
                error = self.error(K.PROTOCOL_INCONSISTENCY, lambda: channel.receive_header(0), status)
                receive.assert_called_once()
                view.assert_not_called()
                close.assert_not_called()
                if handle:
                    self.assertIs(error.__cause__.kind, K.TIMEOUT)
                    self.assertEqual(error.__cause__.diagnostic, "native timeout")

    def test_receive_bad_diagnostic_and_view_failure_cleanup(self):
        channel = self.channel()
        for args, kind, status in ((dict(diagnostic=b""), K.PROTOCOL_INCONSISTENCY, n.AMS_MEL_OK),
                                   (dict(view_status=n.AMS_MEL_INVALID_ARGUMENT),
                                    K.INVALID_ARGUMENT, n.AMS_MEL_INVALID_ARGUMENT)):
            with self.subTest(args=args), ExitStack() as stack:
                receive, view, close = self.inject_header(stack, **args)
                error = self.error(kind, lambda: channel.receive_header(0), status)
                receive.assert_called_once()
                close.assert_called_once()
                if "view_status" in args:
                    view.assert_called_once()
                    self.assertIsNone(error.diagnostic)
                    self.assertIsNone(error.diagnostic_required)
                else:
                    view.assert_not_called()

    def test_invalid_label_spans_and_utf8_close_exactly_once(self):
        channel = self.channel()
        for identity in ("capability_id", "activity_id"):
            for mode in ("null", "overflow", "too large", "utf-8", "embedded NUL"):
                with self.subTest(identity=identity, mode=mode), ExitStack() as stack:
                    raw = n.IrStackHeaderV1()
                    native_bytes = c.create_string_buffer(b"\xff" if mode == "utf-8" else b"a\0b")
                    address, size = {
                        "null": (None, 1),
                        "overflow": (c.c_void_p(-1).value, 2),
                        "too large": (c.addressof(native_bytes), sys.maxsize + 1),
                        "utf-8": (c.addressof(native_bytes), 1),
                        "embedded NUL": (c.addressof(native_bytes), 3),
                    }[mode]
                    label = getattr(raw, identity).descriptive_label
                    label.data, label.size = c.cast(address, n.CharPointer), size
                    _, view, close = self.inject_header(stack, raw=raw)
                    self.error(K.INVALID_UTF8 if mode == "utf-8" else K.PROTOCOL_INCONSISTENCY,
                               lambda: channel.receive_header(0))
                    view.assert_called_once()
                    close.assert_called_once()

    def test_uint32_header_extents_and_copy_before_close(self):
        channel = self.channel()
        raw = n.IrStackHeaderV1()
        raw.width, raw.height = U32, 0x80000002
        label = c.create_string_buffer("long-能力".encode())
        raw.capability_id.descriptive_label.data = c.cast(label, n.CharPointer)
        raw.capability_id.descriptive_label.size = len(label) - 1
        with ExitStack() as stack:
            _, _, close = self.inject_header(stack, raw=raw)
            release = close.side_effect

            def invalidate(pointer):
                result = release(pointer)
                c.memset(label, 0xFF, len(label))
                return result

            close.side_effect = invalidate
            result = channel.receive_header(0)
            close.assert_called_once()
        self.assertEqual(result.capability_id.descriptive_label, "long-能力")
        self.assertEqual((result.width, result.height), (U32, 0x80000002))
        assert_owned_graph(self, result)

    def test_constructor_failure_is_primary_when_cleanup_also_fails(self):
        channel = self.channel()
        primary = MemoryError("cannot construct header")
        for status in (n.AMS_MEL_OK, n.AMS_MEL_INTERNAL_ERROR):
            with self.subTest(status=status), ExitStack() as stack:
                _, _, close = self.inject_header(stack, close_status=status)
                with mock.patch.object(_stacked, "StackFrameHeader", side_effect=primary):
                    with self.assertRaises(MemoryError) as caught:
                        channel.receive_header(0)
                self.assertIs(caught.exception, primary)
                close.assert_called_once()
                if status != n.AMS_MEL_OK:
                    self.assertIs(primary.__cause__.kind, K.INTERNAL_ERROR)
                    self.assertEqual(primary.__cause__.native_status, status)
                    self.assertIsNone(primary.__cause__.diagnostic)
                else:
                    self.assertIsNone(primary.__cause__)

    def test_failed_retained_or_replaced_close_never_publishes_or_retries(self):
        channel = self.channel()
        for status, retained in ((n.AMS_MEL_INTERNAL_ERROR, None), (n.AMS_MEL_OK, 13),
                                 (n.AMS_MEL_INTERNAL_ERROR, 13), (n.AMS_MEL_INTERNAL_ERROR, 14)):
            with self.subTest(status=status, retained=retained), ExitStack() as stack:
                _, _, close = self.inject_header(stack, close_status=status, after_close=retained)
                error = self.error(K.PROTOCOL_INCONSISTENCY if retained else K.INTERNAL_ERROR,
                                   lambda: channel.receive_header(0), status)
                self.assertIsNone(error.diagnostic_required)
                if not retained:
                    self.assertIsNone(error.diagnostic)
                elif status != n.AMS_MEL_OK:
                    self.assertIs(error.__cause__.kind, K.INTERNAL_ERROR)
                    self.assertIsNone(error.__cause__.diagnostic)
                close.assert_called_once()


def retained_child(scenario):
    test = StackedHeaderTests()
    test.setUp()
    try:
        session = test.session(scenario)
        if scenario == "stacked-open-detach-fail":
            test.error(K.PROVIDER_FAILED, lambda: session.open_stacked_channel_with_listener(config(), 1),
                       n.AMS_MEL_PROVIDER_FAILED, "incompatible Stacked channel and detach failed")
            test.assertEqual(test.events().count("stacked_attach_requested"), 1)
        else:
            channel = session.open_stacked_channel_with_listener(config(), 1)
            view = channel.channel_view()
            buffer = session.open_host_buffer(32, 11)
            view.register_buffer(buffer)
            test.error(K.PROVIDER_FAILED, channel.enable, n.AMS_MEL_PROVIDER_FAILED)
            test.error(K.PROVIDER_FAILED, lambda: channel.receive_header(0), n.AMS_MEL_PROVIDER_FAILED,
                       "Stacked Buffer ownership uncertain")
            test.error(K.PROVIDER_FAILED, lambda: view.unregister_buffer(buffer), n.AMS_MEL_PROVIDER_FAILED)
            test.error(K.PROVIDER_FAILED, buffer.close, n.AMS_MEL_PROVIDER_FAILED)
            test.error(K.PROVIDER_FAILED, channel.close, n.AMS_MEL_PROVIDER_FAILED)
            view.close()
            test.assertEqual(test.events().count("buffer_released"), 1)
        session.close()
        test.error(K.TIMEOUT, lambda: common.shutdown(0), n.AMS_MEL_TIMEOUT)
        for event in ("channel_detached", "buffer_destroyed", "stacked_channel_destroyed", "library_unloaded"):
            test.assertNotIn(event, test.events())
    finally:
        test.doCleanups()


if __name__ == "__main__":
    retained_child(sys.argv[1])
