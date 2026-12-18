"""PY-MEL-046: opaque Image checkout ownership, hostile native outputs and compiled-mock lifetimes."""

from contextlib import contextmanager
import copy
import ctypes as c
import _ctypes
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
from ams_mel import _image_checkout, _native as n, common, ir, rf


ABSENT = 0xFFFFFFFF
UINT32_MAX = (1 << 32) - 1
UINT64_MAX = (1 << 64) - 1
SIZE_MAX = (1 << (c.sizeof(c.c_size_t) * 8)) - 1
OK, INVALID_STATUS, EXCEPTION_STATUS, TIMEOUT_STATUS, STOPPED_STATUS, FAILED_STATUS = 0, 1, 6, 9, 10, 11
INVALID, FAILED = m.ErrorKind.INVALID_ARGUMENT, m.ErrorKind.PROVIDER_FAILED
PROTOCOL, STOPPED, TIMEOUT = m.ErrorKind.PROTOCOL_INCONSISTENCY, m.ErrorKind.STREAM_STOPPED, m.ErrorKind.TIMEOUT
NAMES = ("CheckoutReleaseError", "ImageCheckoutCounters", "ImageCheckoutLease", "ImageCheckoutReceiver")
OPEN, RECEIVE = "ams_mel_ir_image_checkout_open", "ams_mel_ir_image_checkout_receive"
COUNTERS, CLOSE = "ams_mel_ir_image_checkout_get_counters", "ams_mel_ir_image_checkout_close"
LEASE_CLOSE = "ams_mel_ir_image_checkout_lease_close"
FIELDS = ("callbacks_received", "checkouts_accepted", "queue_overflow", "callbacks_rejected",
          "releases_succeeded", "releases_uncertain")
OPERATION_FAILED = "Image checkout operation failed"


def provider() -> Path:
    return Path(os.environ["AMS_MEL_TEST_PROVIDER_DIR"]) / "libmock_ir_provider.so"


def config() -> m.ImageControlConfig:
    return m.ImageControlConfig(m.UciId(bytes([1] * 16), "image"), m.UciId(bytes([2] * 16), "platform"),
                                m.ComponentLocation(0.0, 0.0, 0.0, "sensor", "platform"))


def reply(diagnostic, required, data=b"\0", size=None):
    """Write one native diagnostic record through the call's own output slots."""
    diagnostic[:len(data)] = data
    required._obj.value = len(data) if size is None else size


def fake_image(test):
    """An ImageStream over a fake handle; it can never reach a native function."""
    image = m.ImageStream._from_owner(n.IrStreamHandle(0x10))
    image._close_function = mock.Mock(side_effect=AssertionError("unexpected Image close"))
    test.addCleanup(setattr, image._owner, "value", None)
    return image


def fake_receiver(test, close=None):
    receiver = _image_checkout.ImageCheckoutReceiver._prepare()
    receiver._owner.value, receiver._state = 0x2000, "live"
    receiver._close_function = close or mock.Mock(side_effect=AssertionError("unexpected receiver close"))
    test.addCleanup(setattr, receiver._owner, "value", None)
    return receiver


def fake_lease(test, close=None):
    lease = _image_checkout.ImageCheckoutLease._prepare()
    lease._owner.value, lease._state = 0x3000, "live"
    lease._close_function = close or mock.Mock(side_effect=AssertionError("unexpected release"))
    test.addCleanup(setattr, lease._owner, "value", None)
    return lease


@contextmanager
def captured(cls):
    """Record every owner prepared by ``cls`` without changing its preparation."""
    created = []
    prepare = cls._prepare.__func__

    def capture(owner_class):
        owner = prepare(owner_class)
        # A fabricated handle must never reach a real native close, even if a
        # defective binding armed it and its finalizer later runs.
        owner._close_function = mock.Mock(side_effect=AssertionError("fabricated handle reached native close"))
        created.append(owner)
        return owner

    with mock.patch.object(cls, "_prepare", classmethod(capture)):
        yield created


class PublicSurfaceTests(unittest.TestCase):
    def test_canonical_identity_and_pickle(self):
        for name in NAMES:
            with self.subTest(name=name):
                value = getattr(_image_checkout, name)
                for module in (m, ir):
                    self.assertEqual(module.__all__.count(name), 1)
                    self.assertIs(getattr(module, name), value)
                self.assertNotIn(name, common.__all__)
                self.assertNotIn(name, rf.__all__)
                self.assertEqual(value.__module__, "ams_mel")
                self.assertIs(pickle.loads(pickle.dumps(value)), value)
        self.assertTrue(issubclass(m.CheckoutReleaseError, m.MelError))
        self.assertFalse(issubclass(m.CheckoutReleaseError, (m.HostBufferError, m.ChannelOperationError)))
        for module in (m, ir):
            self.assertEqual({name for name in dir(module) if "Checkout" in name}, set(NAMES))

    def test_safe_owners_hide_raw_mirrors_and_pixel_access(self):
        for raw in ("IrImageCheckoutHandle", "IrImageCheckoutLeaseHandle", "IrImageCheckoutCountersV1",
                    OPEN, RECEIVE, COUNTERS, CLOSE, LEASE_CLOSE, "_open_checkout_receiver"):
            self.assertFalse(hasattr(m, raw))
            self.assertFalse(hasattr(ir, raw))

        def public(cls):
            return {name for name in dir(cls) if not name.startswith("_")}

        self.assertEqual(public(m.ImageCheckoutReceiver), {"close", "counters", "is_open", "receive"})
        self.assertEqual(public(m.ImageCheckoutLease), {"close", "is_open"})
        for leaked in ("address", "data", "pixels", "view", "width", "height", "header", "buffer",
                       "read_storage", "release", "frame"):
            self.assertFalse(hasattr(m.ImageCheckoutLease, leaked), leaked)
        self.assertEqual(str(inspect.signature(m.ImageStream.open_checkout_receiver)),
                         "(self, queue_capacity: 'int', max_checkouts: 'int') -> 'ImageCheckoutReceiver'")
        self.assertEqual(str(inspect.signature(m.ImageCheckoutReceiver.receive)),
                         "(self, timeout_ms: 'int' = 0) -> 'ImageCheckoutLease'")
        self.assertEqual(str(inspect.signature(m.ImageCheckoutReceiver.counters)),
                         "(self) -> 'ImageCheckoutCounters'")
        self.assertEqual([field for field, _ in n.IrImageCheckoutCountersV1._fields_], list(FIELDS))
        self.assertEqual([field.name for field in dataclasses.fields(m.ImageCheckoutCounters)], list(FIELDS))

    def test_owners_cannot_be_constructed_copied_or_pickled(self):
        for cls in (m.ImageCheckoutReceiver, m.ImageCheckoutLease):
            with self.assertRaises(TypeError):
                cls()
        for owner in (fake_receiver(self), fake_lease(self)):
            for operation in (copy.copy, copy.deepcopy, pickle.dumps, lambda value: pickle.dumps(value, 0)):
                with self.subTest(owner=type(owner).__name__, operation=operation):
                    with self.assertRaises(TypeError):
                        operation(owner)
            self.assertTrue(owner.is_open)

    def test_counters_value_preserves_uint64_and_rejects_invalid(self):
        values = m.ImageCheckoutCounters(UINT64_MAX, 0, 1 << 63, (1 << 63) - 1, 1, UINT64_MAX - 1)
        self.assertEqual(pickle.loads(pickle.dumps(values)), values)
        self.assertEqual(copy.deepcopy(values), values)
        with self.assertRaises(dataclasses.FrozenInstanceError):
            values.queue_overflow = 1
        for field in FIELDS:
            for value in (-1, 1 << 64, True, 1.0, None):
                with self.subTest(field=field, value=value):
                    arguments = dict.fromkeys(FIELDS, 0) | {field: value}
                    with self.assertRaises(m.MelError) as caught:
                        m.ImageCheckoutCounters(**arguments)
                    self.assertIs(caught.exception.kind, INVALID)

    def test_error_preserves_independent_evidence_through_pickle(self):
        for error in (m.CheckoutReleaseError(FAILED, "refused μ", 11, 11, 0xFEDCBA98),
                      m.CheckoutReleaseError(m.ErrorKind.PROVIDER_EXCEPTION, None, 8192, 6, None),
                      m.CheckoutReleaseError(m.ErrorKind.RESOURCE_EXHAUSTED, "local")):
            restored = pickle.loads(pickle.dumps(error))
            self.assertIs(type(restored), m.CheckoutReleaseError)
            self.assertEqual((vars(restored), restored.args), (vars(error), error.args))


# (status, written handle, diagnostic bytes, declared size, expected kind, adopted)
ACQUISITION = (
    (OK, 0x4000, b"\0", None, None, True),
    (OK, None, b"\0", None, PROTOCOL, False),
    (TIMEOUT_STATUS, None, b"timed out\0", None, TIMEOUT, False),
    (TIMEOUT_STATUS, 0x4000, b"timed out\0", None, PROTOCOL, False),
    (STOPPED_STATUS, 0x4000, b"stopped\0", None, PROTOCOL, False),
    (OK, 0x4000, b"\xff\0", None, m.ErrorKind.INVALID_UTF8, False),
    (OK, 0x4000, b"x", None, PROTOCOL, False),
    (OK, 0x4000, b"a\0b\0", None, PROTOCOL, False),
    (OK, 0x4000, b"unexpected\0", None, PROTOCOL, False),
    (OK, 0x4000, b"\0", 0, PROTOCOL, False),
    (OK, 0x4000, b"\0", 8192, PROTOCOL, False),
    (FAILED_STATUS, None, b"prefix", 8192, FAILED, False),
    (-37, None, b"unknown \xce\xbc\0", None, m.ErrorKind.UNKNOWN, False),
    (-37, 0x4000, b"unknown\0", None, PROTOCOL, False),
)


class AcquisitionBoundaryTests(unittest.TestCase):
    """Hostile native outputs are validated before any owner is armed."""

    def outputs(self, symbol, call, created_class):
        for status, written, data, size, kind, adopted in ACQUISITION:
            def native(*arguments):
                slot, diagnostic, capacity, required = arguments[-4:]
                self.assertIsNone(slot.contents.value)  # creation slot starts null
                self.assertEqual(capacity, len(diagnostic))
                slot.contents.value = written
                reply(diagnostic, required, data, size)
                return status

            with self.subTest(symbol=symbol, status=status, written=written, data=data, size=size), \
                    captured(created_class) as created, mock.patch.object(n, symbol, side_effect=native):
                if adopted:
                    owner = call()
                    self.assertIs(owner, created[0])
                    self.assertTrue(owner.is_open)
                    owner._owner.value = None  # never finalize a fabricated handle
                    continue
                with self.assertRaises(m.MelError) as caught:
                    call()
                error = caught.exception
                self.assertIs(type(error), m.MelError)
                self.assertEqual((error.kind, error.native_status), (kind, status), "adopted contradictory output")
                self.assertEqual(error.diagnostic_required, len(data) if size is None else size)
                if size == 8192 and status:
                    self.assertIsNone(error.diagnostic)
                owner, = created
                self.assertFalse(owner.is_open, "adopted an untrusted handle")
                self.assertIsNone(owner._owner.value)  # disowned, never closed

    def test_open_outputs(self):
        image = fake_image(self)
        self.outputs(OPEN, lambda: image.open_checkout_receiver(1, 1), _image_checkout.ImageCheckoutReceiver)

    def test_receive_outputs(self):
        receiver = fake_receiver(self)
        self.outputs(RECEIVE, lambda: receiver.receive(0), _image_checkout.ImageCheckoutLease)
        self.assertTrue(receiver.is_open)
        receiver._close_function.assert_not_called()

    def test_untrusted_output_is_never_closed_or_finalized(self):
        close = mock.Mock(side_effect=AssertionError("closed an untrusted handle"))

        def native(owner, timeout, slot, diagnostic, capacity, required):
            slot.contents.value = 0x4000
            reply(diagnostic, required, b"busy\0")
            return FAILED_STATUS

        receiver = fake_receiver(self)
        with captured(_image_checkout.ImageCheckoutLease) as created, mock.patch.object(n, RECEIVE, side_effect=native):
            with self.assertRaises(m.MelError):
                receiver.receive(0)
        lease, = created
        lease._close_function = close
        lease.close()
        lease.__del__()
        del lease, created[:]
        gc.collect()
        close.assert_not_called()

    def test_capacity_validation_precedes_dispatch(self):
        image = fake_image(self)

        class Hooked(int):
            def __le__(self, other):
                return True

        cases = [(0, 0), (0, 1), (1, 0), (2, 1), (-1, 1), (1, -1), (True, 1), (1, True), (1.0, 1),
                 (1, SIZE_MAX), (1, SIZE_MAX - 1), (SIZE_MAX + 1, SIZE_MAX), (1, 1 << 64), (None, 1),
                 (Hooked(5), 1)]
        with mock.patch.object(n, OPEN, side_effect=AssertionError("dispatched")) as dispatch:
            for queue, limit in cases:
                with self.subTest(queue=queue, limit=limit), self.assertRaises(m.MelError) as caught:
                    image.open_checkout_receiver(queue, limit)
                self.assertEqual((caught.exception.kind, caught.exception.native_status), (INVALID, None))
            image._owner.value = None
            with self.assertRaises(m.MelError) as caught:
                image.open_checkout_receiver(1, 1)
            self.assertEqual((caught.exception.kind, caught.exception.native_status), (INVALID, None))
            dispatch.assert_not_called()

    def test_capacity_boundaries_reach_native_without_narrowing(self):
        image = fake_image(self)
        seen = []

        def native(owner, queue, limit, slot, diagnostic, capacity, required):
            seen.append((queue, limit))
            reply(diagnostic, required, b"refused\0")
            return INVALID_STATUS

        with mock.patch.object(n, OPEN, side_effect=native):
            for queue, limit in ((1, 1), (1, SIZE_MAX - 2), (SIZE_MAX - 2, SIZE_MAX - 2)):
                with self.assertRaises(m.MelError) as caught:
                    image.open_checkout_receiver(queue, limit)
                self.assertEqual((caught.exception.kind, caught.exception.native_status), (INVALID, 1))
        self.assertEqual(seen, [(1, 1), (1, SIZE_MAX - 2), (SIZE_MAX - 2, SIZE_MAX - 2)])

    def test_timeout_validation_and_full_uint32_range(self):
        receiver = fake_receiver(self)
        with mock.patch.object(n, RECEIVE, side_effect=AssertionError("dispatched")) as dispatch:
            for value in (-1, UINT32_MAX + 1, True, False, 1.0, None, "0"):
                with self.subTest(timeout=value), self.assertRaises(m.MelError) as caught:
                    receiver.receive(value)
                self.assertEqual((caught.exception.kind, caught.exception.native_status), (INVALID, None))
            dispatch.assert_not_called()
        seen = []

        def native(owner, timeout, slot, diagnostic, capacity, required):
            seen.append(timeout)
            reply(diagnostic, required, b"timed out\0")
            return TIMEOUT_STATUS

        with mock.patch.object(n, RECEIVE, side_effect=native):
            for value in (0, 1, UINT32_MAX):
                with self.assertRaises(m.MelError) as caught:
                    receiver.receive(value)
                self.assertIs(caught.exception.kind, TIMEOUT)
            with self.assertRaises(m.MelError):
                receiver.receive()
        self.assertEqual(seen, [0, 1, UINT32_MAX, 0], "exact timeout reached native")
        self.assertTrue(receiver.is_open)

    def test_reentrant_preparation_rechecks_owners_before_dispatch(self):
        real = c.create_string_buffer
        for target in ("image", "receiver"):
            image, receiver = fake_image(self), fake_receiver(self)
            owner = image if target == "image" else receiver

            def preparation(*arguments):
                owner._owner.value = None  # arbitrary Python code closed the owner
                return real(*arguments)

            symbol = OPEN if target == "image" else RECEIVE
            with self.subTest(target=target), \
                    mock.patch.object(_image_checkout._ctypes, "create_string_buffer", side_effect=preparation), \
                    mock.patch.object(n, symbol, side_effect=AssertionError("dispatched")) as dispatch:
                with self.assertRaises(m.MelError) as caught:
                    if target == "image":
                        image.open_checkout_receiver(1, 1)
                    else:
                        receiver.receive(0)
                self.assertIsNone(caught.exception.native_status)
                dispatch.assert_not_called()

    def test_closed_receiver_rejects_operations_without_dispatch(self):
        receiver = fake_receiver(self)
        receiver._owner.value = None
        with mock.patch.object(n, RECEIVE) as receive, mock.patch.object(n, COUNTERS) as counters:
            for operation in (receiver.receive, receiver.counters, receiver.__enter__):
                with self.assertRaises(m.MelError) as caught:
                    operation()
                self.assertEqual((caught.exception.kind, caught.exception.native_status), (STOPPED, None))
            receive.assert_not_called()
            counters.assert_not_called()
        receiver.close()  # already closed: no native call

    def test_preparation_failure_is_local(self):
        receiver = fake_receiver(self)
        with mock.patch.object(_image_checkout._ctypes, "create_string_buffer", side_effect=MemoryError), \
                mock.patch.object(n, RECEIVE) as dispatch:
            with self.assertRaises(m.MelError) as caught:
                receiver.receive(0)
            self.assertEqual((caught.exception.kind, caught.exception.native_status),
                             (m.ErrorKind.RESOURCE_EXHAUSTED, None))
            dispatch.assert_not_called()
        lease = fake_lease(self)
        with mock.patch.object(_image_checkout._ctypes, "create_string_buffer", side_effect=MemoryError):
            with self.assertRaises(m.CheckoutReleaseError) as caught:
                lease.close()
        error = caught.exception
        self.assertEqual((error.kind, error.native_status, error.provider_return),
                         (m.ErrorKind.RESOURCE_EXHAUSTED, None, None))
        self.assertTrue(lease.is_open)
        lease._close_function.assert_not_called()


ORIGINAL, REPLACEMENT, CONSUMED = "original", "replacement", None
# (output slot, status, Return, diagnostic, remains open, kind)
RELEASES = (
    (CONSUMED, FAILED_STATUS, 3, b"refused\0", False, FAILED),          # provider NotSupported
    (CONSUMED, FAILED_STATUS, 2, b"failure\0", False, FAILED),          # provider Fail
    (CONSUMED, FAILED_STATUS, 0, b"failure\0", False, FAILED),          # Success Return, bridge failure
    (CONSUMED, EXCEPTION_STATUS, ABSENT, b"thrown\0", False, m.ErrorKind.PROVIDER_EXCEPTION),
    (CONSUMED, -123, 0xFEDCBA98, b"\xff\0", False, m.ErrorKind.INVALID_UTF8),
    (CONSUMED, -123, 77, b"unknown\0", False, m.ErrorKind.UNKNOWN),
    (CONSUMED, OK, 0, b"x", False, PROTOCOL),                           # malformed + consumed
    (CONSUMED, OK, ABSENT, b"\0", False, PROTOCOL),                     # success without Return
    (CONSUMED, OK, 3, b"\0", False, PROTOCOL),                          # success without provider Success
    (CONSUMED, INVALID_STATUS, ABSENT, b"invalid\0", False, INVALID),
    (ORIGINAL, INVALID_STATUS, ABSENT, b"\xff\0", True, m.ErrorKind.INVALID_UTF8),  # refusal, bad text
    (ORIGINAL, INVALID_STATUS, ABSENT, b"invalid\0", True, INVALID),    # exact pre-admission refusal
    (ORIGINAL, FAILED_STATUS, ABSENT, b"failure\0", False, PROTOCOL),
    (ORIGINAL, INVALID_STATUS, 3, b"invalid\0", False, PROTOCOL),
    (ORIGINAL, OK, 0, b"\0", False, PROTOCOL),                          # success without consumption
    (REPLACEMENT, INVALID_STATUS, ABSENT, b"invalid\0", False, PROTOCOL),
    (REPLACEMENT, OK, 0, b"\0", False, PROTOCOL),
)


class ReleaseBoundaryTests(unittest.TestCase):
    """Ownership is reconciled before status, diagnostic and Return are interpreted."""

    def native(self, output, status, returned, data, size=None):
        def release(slot, result, diagnostic, capacity, required):
            self.assertEqual(slot.contents.value, 0x3000)
            self.assertEqual(result.contents.value, ABSENT, "Return slot starts at the ABI sentinel")
            self.assertEqual(capacity, len(diagnostic))
            slot.contents.value = {ORIGINAL: 0x3000, REPLACEMENT: 0x8, CONSUMED: None}[output]
            result.contents.value = returned
            reply(diagnostic, required, data, size)
            return status
        return release

    def test_success_consumes_exactly_once(self):
        lease = fake_lease(self)
        lease._close_function = mock.Mock(side_effect=self.native(CONSUMED, OK, 0, b"\0"))
        lease.close()
        self.assertFalse(lease.is_open)
        lease.close()
        lease.__del__()
        self.assertEqual(lease._close_function.call_count, 1)

    def test_reconciliation_matrix(self):
        for output, status, returned, data, remains_open, kind in RELEASES:
            with self.subTest(output=output, status=status, returned=returned, data=data):
                lease = fake_lease(self)
                lease._close_function = mock.Mock(side_effect=self.native(output, status, returned, data))
                with self.assertRaises(m.CheckoutReleaseError) as caught:
                    lease.close()
                error = caught.exception
                self.assertEqual(lease.is_open, remains_open, "exact ownership outcome")
                self.assertIs(error.kind, kind)
                self.assertEqual(error.native_status, status)
                self.assertEqual(error.provider_return, None if returned == ABSENT else returned,
                                 "exact provider Return")
                self.assertEqual(error.diagnostic_required, len(data))
                if remains_open:
                    lease._close_function = mock.Mock(side_effect=self.native(CONSUMED, OK, 0, b"\0"))
                    lease.close()
                    self.assertFalse(lease.is_open)
                lease._close_function = mock.Mock(side_effect=AssertionError("attempted another release"))
                lease.close()
                lease.__del__()
                lease._close_function.assert_not_called()

    def test_interrupted_close_is_uncertain_and_never_retried(self):
        for owner in (fake_lease(self), fake_receiver(self)):
            with self.subTest(owner=type(owner).__name__):
                owner._close_function = mock.Mock(side_effect=KeyboardInterrupt)
                with self.assertRaises(KeyboardInterrupt):
                    owner.close()
                self.assertFalse(owner.is_open, "interrupted release retried")
                owner.close()
                owner.__del__()
                self.assertEqual(owner._close_function.call_count, 1, "interrupted release retried")

    def test_reentrant_close_preparation_rechecks_both_owners(self):
        real_create = c.create_string_buffer
        for make_owner, handle, has_return in ((fake_receiver, 0x2000, False), (fake_lease, 0x3000, True)):
            for interrupted in (False, True):
                with self.subTest(owner=make_owner.__name__, interrupted=interrupted):
                    calls = []
                    entered = False

                    def dispatch(slot, *outputs):
                        calls.append(slot.contents.value)
                        if interrupted and len(calls) == 1:
                            # Leave a non-null slot but no usable owner.
                            raise KeyboardInterrupt
                        slot.contents.value = None
                        diagnostic, _, required = outputs[-3:]
                        if has_return:
                            outputs[0].contents.value = 0
                        if diagnostic is not None:
                            reply(diagnostic, required)
                        # Even a duplicate dispatch returns a coherent result,
                        # so the explicit call-count assertion detects it.
                        return OK

                    owner = make_owner(self, mock.Mock(side_effect=dispatch))

                    def prepare(*args):
                        nonlocal entered
                        diagnostic = real_create(*args)
                        if not entered:
                            entered = True
                            if interrupted:
                                with self.assertRaises(KeyboardInterrupt):
                                    owner.close()
                            else:
                                owner.close()
                        return diagnostic

                    with mock.patch.object(_image_checkout._ctypes, "create_string_buffer", side_effect=prepare):
                        owner.close()
                    self.assertEqual(calls, [handle], "native Close dispatched after reentrant Close")
                    self.assertFalse(owner.is_open)
                    if has_return:
                        self.assertEqual(owner._result.value, ABSENT if interrupted else 0)
                    owner.close()
                    owner.__del__()
                    self.assertEqual(calls, [handle], "closed owner dispatched again")

    def test_oversized_failure_diagnostic_is_never_replayed(self):
        lease = fake_lease(self)
        lease._close_function = mock.Mock(side_effect=self.native(CONSUMED, FAILED_STATUS, 2, b"prefix", 8192))
        with self.assertRaises(m.CheckoutReleaseError) as caught:
            lease.close()
        error = caught.exception
        self.assertEqual((error.kind, error.diagnostic, error.diagnostic_required, error.native_status,
                          error.provider_return), (FAILED, None, 8192, FAILED_STATUS, 2))
        self.assertEqual(lease._close_function.call_count, 1)

    def test_finalizer_cannot_release_after_a_consuming_failure(self):
        calls = []

        def release(slot, result, diagnostic, capacity, required):
            calls.append(slot.contents.value)
            slot.contents.value = None
            result.contents.value = 2
            reply(diagnostic, required, b"failure\0")
            return FAILED_STATUS

        lease = fake_lease(self, mock.Mock(side_effect=release))
        with self.assertRaises(m.CheckoutReleaseError):
            lease.close()
        with mock.patch.object(sys, "unraisablehook") as unraisable:
            del lease
            gc.collect()
        self.assertEqual(calls, [0x3000], "finalization performed a second release")
        unraisable.assert_not_called()

    def test_finalizer_attempts_one_silent_release(self):
        calls = []

        def release(slot, result, diagnostic, capacity, required):
            calls.append((slot.contents.value, result.contents.value, diagnostic, capacity, required))
            slot.contents.value = None
            raise KeyboardInterrupt  # even a raising call cannot escape finalization

        lease = fake_lease(self, mock.Mock(side_effect=release))
        with mock.patch.object(sys, "unraisablehook") as unraisable:
            del lease
            gc.collect()
        self.assertEqual(calls, [(0x3000, ABSENT, None, 0, None)])
        unraisable.assert_not_called()

    def test_context_manager_preserves_body_exception_and_surfaces_clean_failure(self):
        lease = fake_lease(self, mock.Mock(side_effect=self.native(CONSUMED, FAILED_STATUS, 2, b"failure\0")))
        with self.assertRaisesRegex(KeyError, "body"):
            with lease:
                raise KeyError("body")
        self.assertFalse(lease.is_open)
        lease = fake_lease(self, mock.Mock(side_effect=self.native(CONSUMED, FAILED_STATUS, 2, b"failure\0")))
        with self.assertRaises(m.CheckoutReleaseError) as caught:
            with lease:
                pass
        self.assertEqual(caught.exception.provider_return, 2)
        with self.assertRaises(m.MelError):
            lease.__enter__()


# (output slot, status, diagnostic, remains open, kind)
RECEIVER_CLOSES = (
    (CONSUMED, OK, b"\0", False, None),
    (CONSUMED, FAILED_STATUS, b"drain failed\0", False, FAILED),
    (CONSUMED, OK, b"x", False, PROTOCOL),
    (CONSUMED, -9, b"\xff\0", False, m.ErrorKind.INVALID_UTF8),
    (ORIGINAL, INVALID_STATUS, b"invalid\0", True, INVALID),
    (ORIGINAL, INVALID_STATUS, b"\xff\0", True, m.ErrorKind.INVALID_UTF8),
    (ORIGINAL, FAILED_STATUS, b"failure\0", False, PROTOCOL),
    (ORIGINAL, OK, b"\0", False, PROTOCOL),
    (REPLACEMENT, INVALID_STATUS, b"invalid\0", False, PROTOCOL),
)


class ReceiverCloseBoundaryTests(unittest.TestCase):
    def test_reconciliation_matrix(self):
        for output, status, data, remains_open, kind in RECEIVER_CLOSES:
            def close(slot, diagnostic, capacity, required):
                self.assertEqual(slot.contents.value, 0x2000)
                slot.contents.value = {ORIGINAL: 0x2000, REPLACEMENT: 0x8, CONSUMED: None}[output]
                reply(diagnostic, required, data)
                return status

            with self.subTest(output=output, status=status, data=data):
                receiver = fake_receiver(self, mock.Mock(side_effect=close))
                if kind is None:
                    receiver.close()
                else:
                    with self.assertRaises(m.MelError) as caught:
                        receiver.close()
                self.assertEqual(receiver.is_open, remains_open, "exact ownership outcome")
                if kind is not None:
                    self.assertIs(type(caught.exception), m.MelError)
                    self.assertEqual((caught.exception.kind, caught.exception.native_status), (kind, status))
                self.assertEqual(receiver._close_function.call_count, 1)
                if not remains_open:
                    receiver._close_function = mock.Mock(side_effect=AssertionError("attempted another drain"))
                    receiver.close()
                    receiver.__del__()
                    receiver._close_function.assert_not_called()

    def test_finalization_and_context_manager(self):
        calls = []

        def close(slot, diagnostic, capacity, required):
            calls.append((slot.contents.value, diagnostic, capacity, required))
            slot.contents.value = None
            raise KeyboardInterrupt

        receiver = fake_receiver(self, mock.Mock(side_effect=close))
        with mock.patch.object(sys, "unraisablehook") as unraisable:
            del receiver
            gc.collect()
        self.assertEqual(calls, [(0x2000, None, 0, None)])
        unraisable.assert_not_called()

        def failing(slot, diagnostic, capacity, required):
            slot.contents.value = None
            reply(diagnostic, required, b"drain failed\0")
            return FAILED_STATUS

        receiver = fake_receiver(self, mock.Mock(side_effect=failing))
        with self.assertRaisesRegex(KeyError, "body"):
            with receiver:
                raise KeyError("body")
        self.assertFalse(receiver.is_open)
        self.assertEqual(receiver._close_function.call_count, 1)

    def test_counters_preserve_uint64_and_do_not_invent_values(self):
        receiver = fake_receiver(self)
        values = (UINT64_MAX, 0, 1 << 63, UINT64_MAX - 1, 1, (1 << 64) - 2)

        def native(owner, output, diagnostic, capacity, required):
            for name, value in zip(FIELDS, values, strict=True):
                setattr(output._obj, name, value)
            reply(diagnostic, required)
            return OK

        with mock.patch.object(n, COUNTERS, side_effect=native) as dispatch:
            first = receiver.counters()
            second = receiver.counters()
        self.assertEqual(dataclasses.astuple(first), values, "exact counter conversion")
        self.assertEqual(first, second)
        self.assertEqual(dispatch.call_count, 2)

        def failing(owner, output, diagnostic, capacity, required):
            reply(diagnostic, required, b"failed\0")
            return FAILED_STATUS

        with mock.patch.object(n, COUNTERS, side_effect=failing):
            with self.assertRaises(m.MelError) as caught:
                receiver.counters()
        self.assertIs(type(caught.exception), m.MelError)
        self.assertEqual((caught.exception.kind, caught.exception.native_status), (FAILED, FAILED_STATUS))
        self.assertFalse(hasattr(caught.exception, "provider_return"), "invented a Return")


def bind(library, name, *args, result=None):
    function = getattr(library, name)
    function.argtypes = list(args)
    function.restype = result
    return function


class Scenario(unittest.TestCase):
    """Compiled-mock lifetimes; only executed in a fresh subprocess with a fixed environment."""

    def setUp(self):
        # The parent fixed the environment before start; never mutate it while
        # native or provider threads may read it (NATIVE-QA-001).
        self.log = Path(os.environ["AMS_MEL_TEST_LIFETIME_LOG"])
        self.pins = []
        self.addCleanup(self.unpin)

    def events(self):
        return self.log.read_text(encoding="utf-8").splitlines() if self.log.exists() else []

    def count(self, event):
        return self.events().count(event)

    def ordered(self, *expected):
        remaining = iter(self.events())
        for event in expected:
            self.assertTrue(any(line == event for line in remaining), f"missing ordered {event}: {self.events()}")

    def pin(self):
        """Observation pin on the already loaded provider; never loads it."""
        library = c.CDLL(str(provider()), mode=os.RTLD_NOW | os.RTLD_NOLOAD)
        self.pins.append(library)
        return library

    def unpin(self):
        while self.pins:
            _ctypes.dlclose(self.pins.pop()._handle)

    def deliver(self, count, null=False):
        library = self.pins[-1] if self.pins else self.pin()
        bind(library, "mock_checkout_deliver", c.c_uint, c.c_int)(count, int(null))

    def open(self, case):
        session = m.Session.open(provider(), "checkout021-" + case, "")
        return session, session.open_image_control(config())

    def registered(self, session, image):
        view = image.channel_view()
        buffer = session.open_host_buffer(16, -20)
        buffer.write_storage(0, bytes((0, 127, 128, 255)))
        view.register_buffer(buffer)
        return view, buffer

    def error(self, operation, kind, status=None, error_type=m.MelError):
        with self.assertRaises(error_type) as caught:
            operation()
        self.assertEqual((caught.exception.kind, caught.exception.native_status), (kind, status))
        return caught.exception

    def blocked(self, view, buffer):
        error = self.error(lambda: view.unregister_buffer(buffer), FAILED, FAILED_STATUS, m.ChannelOperationError)
        self.assertIsNone(error.provider_return)
        self.assertEqual(self.count("application_unregister_entered"), 0)

    def snapshot(self, receiver, *values):
        self.assertEqual(dataclasses.astuple(receiver.counters()), values or (0,) * 6, "native counter snapshot")

    def retired(self, unloads=1):
        """Wait for native completion workers, then prove the provider is unloaded."""
        self.unpin()
        wait = bind(n._LIBRARY, "ams_mel_test_unload_quiescence", c.c_uint, c.c_uint, c.POINTER(c.c_uint64),
                    result=c.c_int)
        counters = (c.c_uint64 * 5)()
        self.assertEqual(wait(1, 5000, counters), 1, list(counters))
        self.assertEqual(self.count("library_unloaded"), unloads)
        with self.assertRaises(OSError):
            c.CDLL(str(provider()), mode=os.RTLD_NOW | os.RTLD_NOLOAD)

    def retained(self):
        """Uncertain ownership deliberately keeps the native graph and provider."""
        for event in ("application_unregister_entered", "application_checkout_destroyed",
                      "foundation_buffer_destroyed_with_storage", "library_unloaded"):
            self.assertEqual(self.count(event), 0, event)

    def tearDown(self):
        self.assertEqual(self.count("foundation_release_forbidden"), 0)
        self.assertEqual(self.count("frame_produced"), 0)

    def installation(self):
        session, image = self.open("installation")
        for queue, limit in ((0, 0), (0, 1), (1, 0), (2, 1), (1, SIZE_MAX)):
            self.error(lambda: image.open_checkout_receiver(queue, limit), INVALID)
        before = self.events()
        receiver = image.open_checkout_receiver(1, 1)
        # No provider call at all: no Start, listener, allocation or registration.
        self.assertEqual(self.events(), before)
        self.error(lambda: image.open_checkout_receiver(1, 1), FAILED, FAILED_STATUS)
        receiver.close()
        self.error(lambda: image.open_checkout_receiver(1, 1), FAILED, FAILED_STATUS)
        image.close()
        self.error(lambda: image.open_checkout_receiver(1, 1), INVALID)  # closed Python owner
        session.close()

        session, image = self.open("after-start")
        image.start()
        self.error(lambda: image.open_checkout_receiver(1, 1), FAILED, FAILED_STATUS)
        view = image.channel_view()
        view.disable()  # Attached again, but no longer before the first Start
        self.error(lambda: image.open_checkout_receiver(1, 1), FAILED, FAILED_STATUS)
        view.close()
        image.close()
        session.close()

        session, image = self.open("after-stop")
        image.stop()
        self.error(lambda: image.open_checkout_receiver(1, 1), FAILED, FAILED_STATUS)
        image.close()
        session.close()

        session = m.Session.open(provider(), "valid", "")
        value = config()
        acquisition = session.open_image_stream(m.ImageConfig(
            value.channel_id, value.platform_id, value.sensor_location,
            buffer_count=1, buffer_size=16, queue_capacity=1))
        self.error(lambda: acquisition.open_checkout_receiver(1, 1), FAILED, FAILED_STATUS)
        acquisition.close()
        session.close()
        self.retired(4)

    def fifo(self):
        session, image = self.open("enable-callback")
        receiver = image.open_checkout_receiver(2, 3)
        self.snapshot(receiver)
        for timeout in (0, 15):
            self.error(lambda: receiver.receive(timeout), TIMEOUT, TIMEOUT_STATUS)
            self.assertTrue(receiver.is_open)
            self.snapshot(receiver)
        self.pin()
        self.deliver(1)  # id 1: attached and unregistered, rejected
        view, buffer = self.registered(session, image)
        image.start()  # id 2: synchronous enable callback, rejected while Starting
        self.snapshot(receiver, 2, 0, 0, 2, 2, 0)
        self.error(lambda: receiver.receive(0), TIMEOUT, TIMEOUT_STATUS)
        self.deliver(3)  # ids 3 and 4 accepted, id 5 overflows the FIFO
        self.deliver(1, null=True)  # null on a full queue is rejected, not overflow
        self.snapshot(receiver, 6, 2, 1, 4, 3, 0)
        first = receiver.receive(0)
        second = receiver.receive(20)
        self.deliver(2)  # id 6 accepted; id 7 exceeds max_checkouts while the FIFO has room
        self.snapshot(receiver, 8, 3, 2, 5, 4, 0)
        for identity in (3, 4, 6):
            self.assertEqual(self.count(f"checkout_released_{identity}"), 0)
        view.disable()
        self.blocked(view, buffer)
        first.close()
        self.assertFalse(first.is_open)
        first.close()
        self.assertEqual((self.count("checkout_released_3"), self.count("checkout_released_4")), (1, 0),
                         "FIFO order or exact release")
        del second  # best-effort finalizer releases id 4 exactly once
        gc.collect()
        self.snapshot(receiver, 8, 3, 2, 5, 6, 0)
        self.blocked(view, buffer)  # queued id 6 is still an obligation
        receiver.close()  # drains id 6; not Disable or unregister
        receiver.close()
        self.assertFalse(receiver.is_open)
        self.error(lambda: receiver.receive(0), STOPPED)
        self.error(receiver.counters, STOPPED)
        self.deliver(1)  # id 8 after receiver Close: never accepted
        self.unpin()
        view.unregister_buffer(buffer)
        self.assertEqual(buffer.read_storage(0, 4), bytes((0, 127, 128, 255)))
        buffer.close()
        image.close()
        session.close()
        self.ordered("checkout_released_3", "checkout_destroyed_3", "checkout_released_4", "checkout_destroyed_4",
                     "checkout_released_6", "checkout_destroyed_6", "checkout_destroyed_8",
                     "application_unregister_entered", "foundation_buffer_destroyed_with_storage",
                     "library_unloaded")
        self.assertEqual([self.count("application_checkout_" + event) for event in
                          ("delivered", "released", "destroyed")], [9, 8, 8])
        view.close()  # the weak view never pins the provider
        self.retired()

    def closure_order(self, case):
        session, image = self.open(case)
        receiver = image.open_checkout_receiver(2, 3)
        view, buffer = self.registered(session, image)
        image.start()
        self.pin()
        self.deliver(2 if case == "receiver-first" else 1)
        self.unpin()  # no test pin masks native provider residency below
        lease = receiver.receive(0)
        if case == "receiver-first":
            receiver.close()  # drains queued id 2 only; the lease survives
            self.ordered("checkout_released_2", "checkout_destroyed_2")
            self.assertEqual(self.count("checkout_released_1"), 0)
            self.blocked(view, buffer)  # receiver Close neither disables nor unregisters
            self.assertEqual(self.count("channel_disabled"), 0)
        elif case == "image-first":
            self.error(image.close, FAILED, FAILED_STATUS)  # registered Buffer refuses Image Close
            self.assertTrue(image.is_open)
            self.snapshot(receiver, 1, 1, 0, 0, 0, 0)
        elif case == "session-first":
            session.close()
            self.snapshot(receiver, 1, 1, 0, 0, 0, 0)
        else:  # parent-gc: native retention, not a Python reference, keeps the lease valid
            parents = [weakref.ref(value) for value in (session, receiver)]
            del session, receiver
            gc.collect()
            self.assertEqual([ref() for ref in parents], [None, None], "a Python parent was retained")
            self.assertEqual(self.count("checkout_released_1"), 0, "lease released with its Python parent")
        self.assertTrue(lease.is_open)
        self.assertEqual(self.count("library_unloaded"), 0)
        view.disable()
        self.blocked(view, buffer)
        lease.close()
        lease.close()
        self.assertEqual((self.count("checkout_released_1"), self.count("checkout_destroyed_1")), (1, 1))
        view.unregister_buffer(buffer)
        buffer.close()
        if case == "parent-gc":
            # Image Close is refused while a Buffer is registered, so the Image
            # is collected only once the registration has been removed.
            reference = weakref.ref(image)
            del image
            gc.collect()
            self.assertIsNone(reference())
        else:
            image.close()
            receiver.close()
            if case != "session-first":
                session.close()
        self.ordered("checkout_destroyed_1", "application_unregister_entered",
                     "foundation_buffer_destroyed_with_storage", "library_unloaded")
        view.close()
        self.retired()

    def receiver_last(self):
        session, image = self.open("receiver-last")
        receiver = image.open_checkout_receiver(1, 1)
        image.close()
        self.assertFalse(image.is_open)
        session.close()
        self.assertTrue(receiver.is_open)
        self.assertEqual(self.count("library_unloaded"), 0)  # native receiver retains the graph
        self.error(lambda: receiver.receive(20), STOPPED, STOPPED_STATUS)
        self.snapshot(receiver)
        reference = weakref.ref(receiver)
        del receiver
        gc.collect()
        self.assertIsNone(reference())
        self.retired()

    def context_exit(self):
        session, image = self.open("context")
        view, buffer = self.registered(session, image)
        with self.assertRaisesRegex(KeyError, "body"):
            with image.open_checkout_receiver(2, 3) as receiver:
                image.start()
                self.deliver(2)
                with receiver.receive(0) as lease:
                    self.assertTrue(lease.is_open)
                    raise KeyError("body")
        self.assertFalse(lease.is_open)
        # Exit drained queued id 2 and preserved the body exception.
        self.assertEqual([self.count(f"checkout_released_{i}") for i in (1, 2)], [1, 1], "exit did not drain")
        self.assertFalse(receiver.is_open)
        view.disable()
        view.unregister_buffer(buffer)
        for owner in (buffer, image, session, view):
            owner.close()
        self.retired()

    def uncertain(self, case):
        session, image = self.open("fail" if case in ("finalize-failure", "explicit-then-gc") else case)
        receiver = image.open_checkout_receiver(2, 3)
        view, buffer = self.registered(session, image)
        image.start()
        self.pin()
        self.deliver(1)
        lease = receiver.receive(0)
        if case == "drain-provider-fail":
            self.deliver(2)
        self.unpin()
        view.disable()
        self.blocked(view, buffer)
        if case == "drain-provider-fail":
            with self.assertRaises(m.MelError) as caught:
                receiver.close()
            error = caught.exception
            self.assertEqual((error.kind, error.native_status, error.diagnostic),
                             (FAILED, FAILED_STATUS, OPERATION_FAILED), "drain failure misreported")
            self.assertFalse(receiver.is_open)  # consumed even though draining failed
            receiver.close()
            self.assertEqual(self.count("application_checkout_released"), 2)
            self.assertTrue(lease.is_open)
        if case == "finalize-failure":
            with mock.patch.object(sys, "unraisablehook") as unraisable:
                del lease
                gc.collect()
            unraisable.assert_not_called()
        else:
            self.assertEqual(self.count("checkout_released_1"), 0)
            kind, status, returned = {
                "throw": (m.ErrorKind.PROVIDER_EXCEPTION, EXCEPTION_STATUS, None),
                "not-supported": (FAILED, FAILED_STATUS, n.AMS_MEL_IR_RETURN_NOT_SUPPORTED),
            }.get(case, (FAILED, FAILED_STATUS, n.AMS_MEL_IR_RETURN_FAIL))
            error = self.error(lease.close, kind, status, m.CheckoutReleaseError)
            self.assertEqual((error.diagnostic, error.provider_return), (OPERATION_FAILED, returned),
                             "exact provider Return")
            self.assertFalse(lease.is_open)
            lease.close()
            if case == "explicit-then-gc":
                del lease
                gc.collect()
        self.assertEqual(self.count("checkout_released_1"), 1, "uncertain release was retried")
        if receiver.is_open:
            self.snapshot(receiver, 1, 1, 0, 0, 0, 1)
        self.blocked(view, buffer)
        self.error(buffer.close, FAILED, FAILED_STATUS, m.HostBufferError)
        self.error(image.close, FAILED, FAILED_STATUS)
        receiver.close()
        session.close()
        del view, image, buffer, receiver
        gc.collect()
        self.assertEqual(self.count("checkout_released_1"), 1)
        self.assertEqual(self.count("application_checkout_released"), 3 if case == "drain-provider-fail" else 1)
        self.retained()

    def reentry(self):
        session, image = self.open("reentry")
        receiver = image.open_checkout_receiver(1, 1)
        view, buffer = self.registered(session, image)
        image.start()
        library = self.pin()
        self.deliver(1)
        first = receiver.receive(0)
        deliver = bind(library, "mock_checkout_deliver", c.c_uint, c.c_int)
        entered = []

        @c.CFUNCTYPE(None)
        def reenter():
            entered.append(threading.get_ident())
            deliver(2, 0)

        bind(library, "mock_checkout_release_hook", type(reenter))(reenter)
        first.close()
        self.assertEqual(entered, [threading.get_ident()])
        # The first reentered callback takes the freed slot (id 2); id 3 is
        # rejected and released only after the outer release destroyed id 1.
        self.snapshot(receiver, 3, 2, 1, 1, 2, 0)
        self.ordered("checkout_released_1", "application_checkout_delivered", "application_checkout_returned",
                     "application_checkout_delivered", "application_checkout_returned", "checkout_destroyed_1",
                     "checkout_released_3", "checkout_destroyed_3")
        self.assertEqual(self.count("checkout_released_2"), 0)
        second = receiver.receive(0)
        view.disable()
        self.blocked(view, buffer)
        second.close()
        self.snapshot(receiver, 3, 2, 1, 1, 3, 0)
        receiver.close()
        del deliver, library
        self.unpin()  # the test's own pin must not mask provider unload
        view.unregister_buffer(buffer)
        for owner in (buffer, image, session, view):
            owner.close()
        self.ordered("checkout_destroyed_3", "checkout_released_2", "checkout_destroyed_2", "library_unloaded")
        self.retired()

    def stop_drain(self):
        session, image = self.open("stop-drain")
        receiver = image.open_checkout_receiver(2, 3)
        view, buffer = self.registered(session, image)
        image.start()
        self.deliver(3)  # ids 1, 2 queued; id 3 overflows the FIFO
        self.unpin()
        lease = receiver.receive(0)
        view.disable()
        self.error(image.stop, FAILED, FAILED_STATUS)  # Stop is refused while a Buffer is registered
        self.error(lambda: view.unregister_buffer(buffer), FAILED, FAILED_STATUS, m.ChannelOperationError)
        lease.close()
        self.blocked(view, buffer)  # queued id 2 still blocks
        second = receiver.receive(0)  # FIFO drains after Disable
        self.error(lambda: receiver.receive(0), TIMEOUT, TIMEOUT_STATUS)
        second.close()
        view.unregister_buffer(buffer)
        image.stop()  # terminal Stop with no queued obligation
        self.error(lambda: receiver.receive(0), STOPPED, STOPPED_STATUS)
        self.error(lambda: receiver.receive(UINT32_MAX), STOPPED, STOPPED_STATUS)  # wakes immediately
        self.snapshot(receiver, 3, 2, 1, 1, 3, 0)
        receiver.close()
        for owner in (buffer, image, session, view):
            owner.close()
        self.assertEqual([self.count(f"checkout_released_{i}") for i in (1, 2, 3)], [1, 1, 1])
        self.retired()

    def coexistence(self):
        """Optional metadata neither opens nor consumes checkout; copied Mono8 is unchanged."""
        session, image = self.open("metadata")
        metadata = image.open_metadata(4)
        self.assertEqual(self.count("application_checkout_delivered"), 0)  # no implicit checkout
        receiver = image.open_checkout_receiver(2, 3)
        self.error(lambda: image.receive(0), m.ErrorKind.INITIALIZATION_FAILED, n.AMS_MEL_INITIALIZATION_FAILED)
        before = metadata.counters()
        view, buffer = self.registered(session, image)
        image.start()
        self.deliver(1)
        self.unpin()
        self.assertEqual(metadata.counters(), before, "checkout consumed unrelated metadata")
        with receiver.receive(0):
            pass
        self.assertEqual(metadata.counters(), before)
        self.error(lambda: metadata.receive(0), TIMEOUT, TIMEOUT_STATUS)
        view.disable()
        view.unregister_buffer(buffer)
        for owner in (receiver, metadata, buffer, image, session, view):
            owner.close()
        self.retired()

        session = m.Session.open(provider(), "success", "")
        stream = session.open_image_stream(m.ImageConfig.new(  # test_image_stream acquisition profile
            m.UciId(bytes(range(16)), "IR image channel"), m.UciId(bytes(range(0xF0, 0x100)), "test platform"),
            m.ComponentLocation(1.25, -2.5, 3.75, "station-1", "mock-aircraft"),
            buffer_count=3, buffer_size=64, queue_capacity=4))
        self.error(lambda: stream.open_checkout_receiver(1, 1), FAILED, FAILED_STATUS)
        stream.start()
        frame = stream.receive(1000)
        self.assertEqual((frame.width, frame.height, frame.pixels), (4, 3, bytes(range(16, 28))))
        stream.close()
        session.close()

    def example(self):
        example = Path(__file__).resolve().parents[1] / "examples" / "image_checkout.py"
        result = subprocess.run([sys.executable, "-W", "error", str(example)], capture_output=True, text=True,
                                timeout=45)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("checkout released; application Buffer unregistered", result.stdout)


CASES = {
    "installation": ("installation",), "fifo": ("fifo",),
    "receiver-first": ("closure_order", "receiver-first"), "image-first": ("closure_order", "image-first"),
    "session-first": ("closure_order", "session-first"), "parent-gc": ("closure_order", "parent-gc"),
    "receiver-last": ("receiver_last",), "context-exit": ("context_exit",),
    "reentry": ("reentry",), "stop-drain": ("stop_drain",), "coexistence": ("coexistence",),
    "example": ("example",),
} | {case: ("uncertain", case) for case in (
    "fail", "throw", "not-supported", "finalize-failure", "explicit-then-gc", "drain-provider-fail")}
FULLY_RELEASING = tuple(case for case, (method, *_) in CASES.items() if method != "uncertain")


def isolated(test, case, repeat=1):
    for attempt in range(repeat):
        with test.subTest(case=case, attempt=attempt), \
                tempfile.TemporaryDirectory(prefix="py-checkout-") as directory:
            # Fix the complete child environment before it starts; nothing
            # mutates it while native or provider workers may be running.
            env = dict(os.environ, AMS_MEL_TEST_LIFETIME_LOG=str(Path(directory) / "events"))
            result = subprocess.run([sys.executable, "-W", "error", __file__, case], env=env,
                                    capture_output=True, text=True, timeout=60)
            test.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class CompiledMockTests(unittest.TestCase):
    """Every scenario runs in a fresh interpreter: provider residency is process-local."""


def _add(case):
    def test(self):
        isolated(self, case, int(os.environ.get("AMS_MEL_CHECKOUT_REPEAT", "1")))
    setattr(CompiledMockTests, "test_" + case.replace("-", "_"), test)


for _case in CASES:
    _add(_case)


def _run(case):
    method, *arguments = CASES[case]

    class Selected(Scenario):
        def runTest(self):
            getattr(self, method)(*arguments)

    return not unittest.TextTestRunner(verbosity=2).run(Selected()).wasSuccessful()


if __name__ == "__main__":
    sys.exit(_run(sys.argv[1]))
