"""PY-MEL-044: standalone host Buffer ownership, fidelity and hostile native outputs."""

import copy
import ctypes as c
import _ctypes
import gc
import os
from pathlib import Path
import pickle
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import ams_mel as m
from ams_mel import _buffer, _native as n, common, ir, rf


ABSENT = 0xFFFFFFFF
INT64_MIN, INT64_MAX = -(1 << 63), (1 << 63) - 1
UINT64_MAX = (1 << 64) - 1
SIZE_MAX = (1 << (c.sizeof(c.c_size_t) * 8)) - 1
OPEN, INFO, GET, SET, ADD = (f"ams_mel_ir_buffer_{name}" for name in ("open", "get_info", "get_flags",
                                                                       "set_flags", "add_flag"))
READ, WRITE, CLOSE = "ams_mel_ir_buffer_read_storage", "ams_mel_ir_buffer_write_storage", "ams_mel_ir_buffer_close"
INVALID, FAILED = m.ErrorKind.INVALID_ARGUMENT, m.ErrorKind.PROVIDER_FAILED
PROTOCOL, EXHAUSTED = m.ErrorKind.PROTOCOL_INCONSISTENCY, m.ErrorKind.RESOURCE_EXHAUSTED
NAMES = ("BufferFlag", "BufferImageLocation", "BufferInfo", "HostBuffer", "HostBufferError")


def provider() -> Path:
    return Path(os.environ["AMS_MEL_TEST_PROVIDER_DIR"]) / "libmock_ir_provider.so"


def store(pointer, ctype, value):
    c.cast(pointer, c.POINTER(ctype))[0] = value


def diagnose(diagnostic, required, data=b"\0", size=None):
    c.memmove(diagnostic, data, len(data))
    store(required, c.c_size_t, len(data) if size is None else size)


class FailingArray(type):
    """A ctypes scalar stand-in whose array type cannot be allocated."""

    def __mul__(cls, count):
        raise MemoryError("injected allocation failure")


def failing(name):
    """Patch only the Buffer module's view of one ctypes scalar, never ctypes itself."""
    scalar = getattr(c, name)

    class Scalar(metaclass=FailingArray):
        def __new__(cls, *args):
            return scalar(*args)

    class Proxy:
        def __getattr__(self, attribute):
            return Scalar if attribute == name else getattr(c, attribute)

    return mock.patch.object(_buffer, "_ctypes", Proxy())


class PublicSurfaceTests(unittest.TestCase):
    def test_canonical_identity_and_pickle(self):
        for name in NAMES:
            with self.subTest(name=name):
                value = getattr(_buffer, name)
                for module in (m, ir):
                    self.assertEqual(module.__all__.count(name), 1)
                    self.assertIs(getattr(module, name), value)
                self.assertNotIn(name, common.__all__)
                self.assertNotIn(name, rf.__all__)
                self.assertEqual(value.__module__, "ams_mel")
                self.assertIs(pickle.loads(pickle.dumps(value)), value)
        self.assertTrue(issubclass(m.HostBufferError, m.MelError))
        self.assertFalse(issubclass(m.HostBufferError, m.ChannelOperationError))
        self.assertTrue(callable(m.Session.open_host_buffer))
        for leaked in ("IrBufferHandle", "IrBufferInfoV1", "_open_host_buffer", "release", "address"):
            self.assertNotIn(leaked, m.__all__)
            self.assertFalse(hasattr(m.HostBuffer, leaked))
        public = {name for name in dir(m.HostBuffer) if not name.startswith("_")}
        self.assertEqual(public, {"add_flag", "close", "flags", "info", "is_open", "read_storage",
                                  "set_flags", "write_storage"})

    def test_enumerations_preserve_every_published_alternative(self):
        self.assertEqual([(flag.name, flag.value) for flag in m.BufferFlag],
                         [("HOST", 0), ("GPU", 1), ("RDMA", 2)])
        self.assertEqual([(int(flag)) for flag in m.BufferFlag],
                         [n.AMS_MEL_IR_BUFFER_HOST, n.AMS_MEL_IR_BUFFER_GPU, n.AMS_MEL_IR_BUFFER_RDMA])
        self.assertEqual([(item.name, item.value) for item in m.BufferImageLocation],
                         [("NULL", 0), ("IN_STORAGE", 1), ("OUTSIDE_STORAGE", 2)])
        for value in (*m.BufferFlag, *m.BufferImageLocation):
            self.assertIs(pickle.loads(pickle.dumps(value)), value)

    def test_buffer_flag_membership_and_reconstruction(self):
        self.assertIs(m.BufferFlag, ir.BufferFlag)
        self.assertIs(m.BufferFlag, _buffer.BufferFlag)
        expected = (m.BufferFlag.HOST, m.BufferFlag.GPU, m.BufferFlag.RDMA)
        self.assertEqual(tuple(m.BufferFlag), expected)
        self.assertEqual(tuple(m.BufferFlag.__members__), ("HOST", "GPU", "RDMA"))
        for name, value, abi, member in zip(
            ("HOST", "GPU", "RDMA"), (0, 1, 2),
            (n.AMS_MEL_IR_BUFFER_HOST, n.AMS_MEL_IR_BUFFER_GPU, n.AMS_MEL_IR_BUFFER_RDMA),
            expected, strict=True,
        ):
            with self.subTest(name=name):
                self.assertEqual((member.name, member.value), (name, value))
                self.assertEqual(value, abi)
                self.assertIs(m.BufferFlag[name], member)
                self.assertIs(m.BufferFlag(value), member)

    def test_buffer_flag_rejects_unknown_values(self):
        for value in (-1, 3, 0xFFFFFFFF, 1 << 32):
            with self.subTest(value=value), self.assertRaises(ValueError):
                m.BufferFlag(value)

    def test_buffer_info_is_an_immutable_validated_value(self):
        info = m.BufferInfo(UINT64_MAX, INT64_MIN, -42, INT64_MAX, False, m.BufferImageLocation.OUTSIDE_STORAGE)
        self.assertEqual(pickle.loads(pickle.dumps(info)), info)
        self.assertEqual(copy.deepcopy(info), info)
        with self.assertRaises(AttributeError):
            info.provider_size = 1
        for field, value in (("storage_size", -1), ("storage_size", 1 << 64), ("storage_size", True),
                             ("initialized_context", INT64_MAX + 1), ("provider_size", INT64_MIN - 1),
                             ("provider_context", 1.0), ("buffer_address_matches", 1),
                             ("image_location", 1)):
            with self.subTest(field=field, value=value):
                arguments = dict(storage_size=1, initialized_context=0, provider_size=0, provider_context=0,
                                 buffer_address_matches=True, image_location=m.BufferImageLocation.NULL)
                arguments[field] = value
                with self.assertRaises(m.HostBufferError) as caught:
                    m.BufferInfo(**arguments)
                self.assertIs(caught.exception.kind, INVALID)

    def test_error_preserves_independent_evidence_through_pickle(self):
        for error in (m.HostBufferError(FAILED, "refused μ", 11, 11, 0xF1234567),
                      m.HostBufferError(m.ErrorKind.PROVIDER_EXCEPTION, None, 8192, 6, None),
                      m.HostBufferError(INVALID, "local")):
            restored = pickle.loads(pickle.dumps(error))
            self.assertIs(type(restored), m.HostBufferError)
            self.assertEqual((vars(restored), restored.args), (vars(error), error.args))

    def test_owner_cannot_be_constructed_copied_or_pickled(self):
        with self.assertRaises(TypeError):
            m.HostBuffer()
        buffer = fake(self)
        for operation in (copy.copy, copy.deepcopy, pickle.dumps, lambda value: pickle.dumps(value, 0)):
            with self.assertRaises(TypeError):
                operation(buffer)
        self.assertTrue(buffer.is_open)


def fake(test, size=32, context=-7, close=None):
    """A HostBuffer over a fake handle; its native close is always injected."""
    owner = n.IrBufferHandle(0x1000)
    buffer = m.HostBuffer._from_owner(owner, c.pointer(owner), size, context)
    buffer._close_function = close or mock.Mock(side_effect=AssertionError("unexpected close"))
    test.addCleanup(setattr, owner, "value", None)
    return buffer


class FakeSession:
    def __init__(self, live=True):
        self._owner = n.SessionHandle(0x3000 if live else None)

    @property
    def is_open(self):
        return bool(self._owner.value)


class OpenBoundaryTests(unittest.TestCase):
    @staticmethod
    def native(status, owner=None, returned=None, data=b"\0", size=None):
        def call(session, size_value, context, output, result, diagnostic, capacity, required):
            assert session.value == 0x3000 and output.contents.value is None
            assert c.cast(result, c.POINTER(c.c_uint32))[0] == ABSENT
            if owner is not None:
                output.contents.value = owner
            if returned is not None:
                store(result, c.c_uint32, returned)
            diagnose(diagnostic, required, data, size)
            return status
        return call

    def open(self, call, size=16, context=-7, session=None):
        with mock.patch.object(n, OPEN, side_effect=call) as dispatch, \
                mock.patch.object(n, CLOSE, return_value=0) as cleanup:
            try:
                return _buffer._open_host_buffer(session or FakeSession(), size, context), dispatch, cleanup
            except m.HostBufferError as error:
                return error, dispatch, cleanup

    def test_success_publishes_exact_owner_once(self):
        buffer, dispatch, cleanup = self.open(self.native(0, 0x2000, 0), 16, INT64_MIN)
        self.addCleanup(setattr, buffer._owner, "value", None)
        dispatch.assert_called_once()
        self.assertEqual(dispatch.call_args.args[1:3], (16, INT64_MIN))
        cleanup.assert_not_called()
        self.assertTrue(buffer.is_open)
        self.assertEqual((buffer._owner.value, buffer._storage_size, buffer._context), (0x2000, 16, INT64_MIN))

    def test_open_failure_preserves_return(self):
        for status, returned, kind, expected in (
                (5, 3, m.ErrorKind.INITIALIZATION_FAILED, 3), (5, 0xF1234567, m.ErrorKind.INITIALIZATION_FAILED,
                                                               0xF1234567),
                (6, None, m.ErrorKind.PROVIDER_EXCEPTION, None), (6, ABSENT, m.ErrorKind.PROVIDER_EXCEPTION, None),
                (4, None, m.ErrorKind.FACTORY_FAILED, None), (3, None, m.ErrorKind.SYMBOL_NOT_FOUND, None),
                (8, None, m.ErrorKind.INTERNAL_ERROR, None), (-9, 0, m.ErrorKind.UNKNOWN, 0)):
            with self.subTest(status=status, returned=returned):
                error, dispatch, cleanup = self.open(self.native(status, None, returned, b"refused \xce\xbc\0"))
                self.assertIs(type(error), m.HostBufferError)
                self.assertEqual((error.kind, error.native_status, error.diagnostic, error.diagnostic_required),
                                 (kind, status, "refused μ", 11))
                self.assertEqual(error.provider_return, expected, "exact init Return")
                dispatch.assert_called_once()
                cleanup.assert_not_called()

    def test_unexpected_owner_receives_one_cleanup_preserving_failure(self):
        for close_effect in (None, AssertionError("cleanup raised"), lambda *args: 11):
            with self.subTest(close_effect=close_effect):
                with mock.patch.object(n, OPEN, side_effect=self.native(5, 0x2000, 3, b"refused\0")) as dispatch, \
                        mock.patch.object(n, CLOSE, side_effect=close_effect, return_value=0) as cleanup:
                    with self.assertRaises(m.HostBufferError) as caught:
                        _buffer._open_host_buffer(FakeSession(), 16, 0)
                dispatch.assert_called_once()
                cleanup.assert_called_once()
                self.assertEqual(cleanup.call_args.args[1:], (None, 0, None))
                self.assertEqual((caught.exception.native_status, caught.exception.provider_return), (5, 3))

    def test_contradictory_success_is_rejected_and_cleaned(self):
        for owner, returned in ((None, 0), (0x2000, None), (0x2000, 4), (0x2000, ABSENT), (None, None)):
            with self.subTest(owner=owner, returned=returned):
                error, dispatch, cleanup = self.open(self.native(0, owner, returned))
                self.assertIsInstance(error, m.HostBufferError, "contradictory open success")
                self.assertIs(error.kind, PROTOCOL, "contradictory open success")
                self.assertEqual((error.native_status, error.provider_return), (0, None if returned == ABSENT
                                                                               else returned))
                dispatch.assert_called_once()
                self.assertEqual(cleanup.call_count, int(owner is not None))

    def test_malformed_and_oversized_diagnostics_keep_native_evidence(self):
        for status, data, size, kind in ((5, b"", 0, PROTOCOL), (5, b"unterminated", 12, PROTOCOL),
                                         (5, b"a\0b\0", 4, PROTOCOL), (5, b"\xff\0", 2, m.ErrorKind.INVALID_UTF8),
                                         (0, b"\0", 5000, PROTOCOL), (0, b"text\0", 5, PROTOCOL),
                                         (5, b"prefix", 8192, m.ErrorKind.INITIALIZATION_FAILED)):
            with self.subTest(status=status, data=data, size=size):
                error, dispatch, cleanup = self.open(self.native(status, 0x2000, 3, data, size))
                self.assertEqual((error.kind, error.native_status, error.provider_return, error.diagnostic_required),
                                 (kind, status, 3, size))
                if size == 8192:
                    self.assertIsNone(error.diagnostic)
                dispatch.assert_called_once()  # never replayed for a larger diagnostic
                cleanup.assert_called_once()

    def test_invalid_input_and_closed_session_are_local(self):
        invalid = [(0, 0), (-1, 0), (True, 0), (16.0, 0), (INT64_MAX + 1, 0), (UINT64_MAX, 0), (1 << 64, 0),
                   (16, True), (16, INT64_MAX + 1), (16, INT64_MIN - 1), (16, "0"), (16, None)]
        for size, context in invalid:
            with self.subTest(size=size, context=context):
                error, dispatch, _ = self.open(self.native(0, 0x2000, 0), size, context)
                self.assertEqual((error.kind, error.native_status, error.provider_return), (INVALID, None, None))
                dispatch.assert_not_called()
        error, dispatch, _ = self.open(self.native(0, 0x2000, 0), session=FakeSession(False))
        self.assertEqual((error.kind, error.native_status, error.diagnostic), (INVALID, None, "Session is closed"))
        dispatch.assert_not_called()

    def test_session_closed_during_preparation_is_not_dispatched(self):
        session = FakeSession()
        original = _buffer._prepare

        def prepare(operation):
            session._owner.value = None
            return original(operation)

        with mock.patch.object(_buffer, "_prepare", side_effect=prepare):
            error, dispatch, _ = self.open(self.native(0, 0x2000, 0), session=session)
        self.assertEqual((error.kind, error.native_status), (INVALID, None))
        dispatch.assert_not_called()

    def test_extreme_valid_inputs_are_passed_unchanged(self):
        for size, context in ((1, INT64_MIN), (INT64_MAX, INT64_MAX), (4096, -1)):
            with self.subTest(size=size, context=context):
                buffer, dispatch, _ = self.open(self.native(0, 0x2000, 0), size, context)
                self.addCleanup(setattr, buffer._owner, "value", None)
                self.assertEqual(dispatch.call_args.args[1:3], (size, context))


class OperationBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.buffer = fake(self)

    def native(self, name, call):
        return mock.patch.object(n, name, side_effect=call)

    def info(self, matches=1, location=1, storage=32, context=-7, status=0, data=b"\0"):
        def call(owner, output, diagnostic, capacity, required):
            assert owner.value == 0x1000
            raw = c.cast(output, c.POINTER(n.IrBufferInfoV1))[0]
            raw.storage_size, raw.initialized_context = storage, context
            raw.provider_size, raw.provider_context = -42, INT64_MIN
            raw.buffer_address_matches, raw.image_location = matches, location
            diagnose(diagnostic, required, data)
            return status
        return call

    def test_info_preserves_signed_provider_values(self):
        with self.native(INFO, self.info(0, 2)) as call:
            info = self.buffer.info()
        call.assert_called_once()
        self.assertEqual(info, m.BufferInfo(32, -7, -42, INT64_MIN, False, m.BufferImageLocation.OUTSIDE_STORAGE))
        self.assertIs(type(info.buffer_address_matches), bool)

    def test_info_rejects_unknown_boolean_location_and_contradiction(self):
        for arguments in (dict(matches=2), dict(matches=ABSENT), dict(location=3), dict(location=ABSENT),
                          dict(storage=33), dict(context=7)):
            with self.subTest(arguments=arguments), self.native(INFO, self.info(**arguments)):
                with self.assertRaises(m.HostBufferError) as caught:
                    self.buffer.info()
                self.assertEqual((caught.exception.kind, caught.exception.native_status), (PROTOCOL, 0))

    def test_info_failure_has_no_invented_return(self):
        with self.native(INFO, self.info(status=6, data=b"getter exception\0")):
            with self.assertRaises(m.HostBufferError) as caught:
                self.buffer.info()
        error = caught.exception
        self.assertEqual((error.kind, error.native_status, error.diagnostic, error.provider_return),
                         (m.ErrorKind.PROVIDER_EXCEPTION, 6, "getter exception", None))

    def test_span_bounds(self):
        for offset, count in ((0, 33), (32, 1), (33, 0), (1, 32), (UINT64_MAX, 1), (1, SIZE_MAX), (-1, 1),
                              (0, -1), (True, 1), (0, False), (0.0, 1), (UINT64_MAX + 1, 0)):
            with self.subTest(offset=offset, count=count), mock.patch.object(n, READ) as call:
                with self.assertRaises(m.HostBufferError, msg="out-of-bounds span") as caught:
                    self.buffer.read_storage(offset, count)
                self.assertEqual((caught.exception.kind, caught.exception.native_status), (INVALID, None),
                                 "out-of-bounds span")
                self.assertFalse(call.called, "out-of-bounds span reached native")
        with mock.patch.object(n, WRITE, return_value=0) as call:
            for offset, data in ((31, b"ab"), (33, b""), (0, bytes(33))):
                with self.assertRaises(m.HostBufferError, msg="out-of-bounds span"):
                    self.buffer.write_storage(offset, data)
            self.assertFalse(call.called, "out-of-bounds span reached native")

    def test_storage_bounds_use_original_capacity_not_provider_size(self):
        seen = []

        def read(owner, offset, output, count, diagnostic, capacity, required):
            seen.append((offset, count))
            for index in range(count):
                output[index] = (offset + index) & 0xFF
            diagnose(diagnostic, required)
            return 0

        with self.native(READ, read):
            self.assertEqual(self.buffer.read_storage(0, 32), bytes(range(32)))
            self.assertEqual(self.buffer.read_storage(31, 1), b"\x1f")
            self.assertEqual(self.buffer.read_storage(32, 0), b"")
        self.assertEqual(seen, [(0, 32), (31, 1), (32, 0)])

    def test_partial_read_failure_returns_nothing(self):
        def read(owner, offset, output, count, diagnostic, capacity, required):
            output[0] = 0xAA
            diagnose(diagnostic, required, b"copy failed\0")
            return 11

        with self.native(READ, read):
            with self.assertRaises(m.HostBufferError) as caught:
                self.buffer.read_storage(0, 8)
        self.assertEqual((caught.exception.native_status, caught.exception.provider_return), (11, None))

    def test_allocation_failure_precedes_native_access(self):
        with failing("c_uint8"), mock.patch.object(n, READ) as read, mock.patch.object(n, WRITE) as write:
            for action in (lambda: self.buffer.read_storage(0, 4), lambda: self.buffer.write_storage(0, b"abc")):
                with self.assertRaises(m.HostBufferError) as caught:
                    action()
                self.assertEqual((caught.exception.kind, caught.exception.native_status), (EXHAUSTED, None))
            read.assert_not_called()
            write.assert_not_called()
        with failing("c_uint32"), mock.patch.object(n, SET) as call:
            with self.assertRaises(m.HostBufferError) as caught:
                self.buffer.set_flags([m.BufferFlag.GPU])
            self.assertIs(caught.exception.kind, EXHAUSTED)
            call.assert_not_called()
        # Empty operations allocate nothing and still reach native once.
        with failing("c_uint8"), mock.patch.object(n, READ, side_effect=lambda *a: diagnose(*a[-3::2]) or 0) as read:
            self.assertEqual(self.buffer.read_storage(32, 0), b"")
            read.assert_called_once()

    def test_write_captures_stable_input(self):
        source = bytearray(b"\x00\x01\xfe\xff")
        view = memoryview(bytearray(b"\x10\x00\x20"))
        received = []

        def write(owner, offset, data, count, diagnostic, capacity, required):
            # Mutating the caller's object during the call is not observed.
            if not received:
                source[:] = b"\xaa" * len(source)
            elif len(received) == 1:
                view[0] = 0x99
            received.append((offset, bytes(data[:count]) if count else b""))
            diagnose(diagnostic, required)
            return 0

        with self.native(WRITE, write):
            self.buffer.write_storage(1, source)
            self.buffer.write_storage(0, view)
            self.buffer.write_storage(0, b"\x00\xff")
            self.buffer.write_storage(32, b"")
            self.buffer.write_storage(32, memoryview(b""))
        self.assertEqual(received, [(1, b"\x00\x01\xfe\xff"), (0, b"\x10\x00\x20"), (0, b"\x00\xff"),
                                    (32, b""), (32, b"")])
        self.assertEqual((bytes(source), view[0]), (b"\xaa" * 4, 0x99))

    def test_write_rejects_unsupported_inputs(self):
        released = memoryview(b"abc")
        released.release()
        for data in ("text", [1, 2], 3, None, memoryview(b"abcd").cast("H"),
                     memoryview(bytearray(4)).cast("B", (2, 2)), memoryview(b"abcdef")[::2],
                     memoryview(bytearray(4)).cast("b"), released, c.create_string_buffer(2)):
            with self.subTest(data=data), mock.patch.object(n, WRITE) as call:
                with self.assertRaises(m.HostBufferError) as caught:
                    self.buffer.write_storage(0, data)
                self.assertIs(caught.exception.kind, INVALID)
                call.assert_not_called()

    def flags(self, first, second=None):
        """first/second: (status, count, returned, values) for each query."""
        calls = []

        def call(owner, values, capacity, count, result, diagnostic, cap, required):
            calls.append((values is None, capacity))
            assert c.cast(result, c.POINTER(c.c_uint32))[0] == ABSENT
            status, number, returned, items = (first, second)[len(calls) - 1]
            if number is not None:
                store(count, c.c_size_t, number)
            if returned is not None:
                store(result, c.c_uint32, returned)
            for index, item in enumerate((items or ())[:capacity]):
                values[index] = item
            diagnose(diagnostic, required, b"\0" if status == 0 else b"flags refused\0")
            return status
        return call, calls

    def flag_error(self, first, second=None):
        call, calls = self.flags(first, second)
        with self.native(GET, call):
            with self.assertRaises(m.HostBufferError, msg="invalid flags must fail") as caught:
                self.buffer.flags()
        return caught.exception, calls

    def test_flags_count_and_copy_preserve_order_and_duplicates(self):
        values = (2, 0, 1, 2, 2, 0)
        call, calls = self.flags((7, 6, 0, None), (0, 6, 0, values))
        with self.native(GET, call):
            self.assertEqual(self.buffer.flags(), tuple(m.BufferFlag(v) for v in values))
        self.assertEqual(calls, [(True, 0), (False, 6)])
        call, calls = self.flags((0, 0, 0, None))
        with self.native(GET, call):
            self.assertEqual(self.buffer.flags(), ())
        self.assertEqual(calls, [(True, 0)])

    def test_flags_shrink_is_accepted_and_growth_fails_without_retry(self):
        call, calls = self.flags((7, 3, 0, None), (0, 1, 0, (1,)))
        with self.native(GET, call):
            self.assertEqual(self.buffer.flags(), (m.BufferFlag.GPU,))
        error, calls = self.flag_error((7, 2, 0, None), (7, 5, 0, None))
        self.assertEqual((error.kind, error.native_status, error.provider_return), (m.ErrorKind.BUFFER_TOO_SMALL, 7, 0))
        self.assertEqual(len(calls), 2)

    def test_flags_count_query_failure_preserves_return(self):
        for status, returned, kind, expected in ((11, 4, FAILED, 4), (6, None, m.ErrorKind.PROVIDER_EXCEPTION, None),
                                                 (11, 0, FAILED, 0), (11, 77, FAILED, 77)):
            with self.subTest(status=status, returned=returned):
                error, calls = self.flag_error((status, 0, returned, None))
                self.assertEqual((error.kind, error.native_status, error.diagnostic), (kind, status, "flags refused"))
                self.assertEqual(error.provider_return, expected, "exact getFlags Return")
                self.assertEqual(len(calls), 1)

    def test_flags_reject_impossible_count_relationships(self):
        for first in ((0, 1, 0, None), (7, 0, 0, None), (7, 2, None, None), (7, 2, 4, None), (0, 0, None, None),
                      (0, None, 0, None), (7, SIZE_MAX, 0, None), (7, _buffer._MAX_FLAGS + 1, 0, None)):
            with self.subTest(first=first):
                error, calls = self.flag_error(first)
                self.assertIs(error.kind, PROTOCOL, "impossible count query")
                self.assertEqual(len(calls), 1)

    def test_flags_reject_bad_copies(self):
        for second in ((0, 3, 0, (0, 1, 2)), (0, 2, None, (0, 1)), (0, 2, 4, (0, 1)), (0, 2, 0, (0, 3)),
                       (0, 2, 0, (0,)), (0, None, 0, (0, 1)), (0, 2, 0, (ABSENT, 1))):
            with self.subTest(second=second):
                error, calls = self.flag_error((7, 2, 0, None), second)
                self.assertIs(error.kind, PROTOCOL, "invalid copy")
                self.assertEqual((error.native_status, len(calls)), (0, 2))
                self.assertEqual(error.provider_return, second[2])

    def test_flags_copy_failure_and_success_return_with_native_failure(self):
        error, _ = self.flag_error((7, 2, 0, None), (11, 0, 0, None))
        self.assertEqual((error.kind, error.native_status, error.provider_return), (FAILED, 11, 0))
        with failing("c_uint32"):
            error, calls = self.flag_error((7, 2, 0, None))
        self.assertEqual((error.kind, error.native_status, error.provider_return), (EXHAUSTED, 7, 0))
        self.assertEqual(len(calls), 1)

    def test_set_flags_validates_complete_input_before_dispatch(self):
        for flags in ([m.BufferFlag.HOST, 1], [0], [True], [m.BufferFlag.GPU, None], "HOST", b"\x00", 5, None,
                      [m.BufferImageLocation.NULL], [m.BufferFlag.RDMA] * 3 + [3]):
            with self.subTest(flags=flags), mock.patch.object(n, SET) as call:
                with self.assertRaises(m.HostBufferError) as caught:
                    self.buffer.set_flags(flags)
                self.assertEqual((caught.exception.kind, caught.exception.native_status), (INVALID, None))
                call.assert_not_called()
        for flag in (0, True, None, m.BufferImageLocation.IN_STORAGE, 3):
            with self.subTest(flag=flag), mock.patch.object(n, ADD) as call:
                with self.assertRaises(m.HostBufferError):
                    self.buffer.add_flag(flag)
                call.assert_not_called()

    def test_setters_pass_exact_values_without_inventing_a_return(self):
        received = []

        def set_flags(owner, values, count, diagnostic, capacity, required):
            received.append([values[index] for index in range(count)] if count else values)
            diagnose(diagnostic, required)
            return 0

        def add_flag(owner, value, diagnostic, capacity, required):
            received.append(value)
            diagnose(diagnostic, required, b"addFlag exception\0")
            return 6

        with self.native(SET, set_flags):
            self.buffer.set_flags(flag for flag in (m.BufferFlag.RDMA, m.BufferFlag.HOST, m.BufferFlag.RDMA))
            self.buffer.set_flags(())
        with self.native(ADD, add_flag):
            with self.assertRaises(m.HostBufferError) as caught:
                self.buffer.add_flag(m.BufferFlag.GPU)
        self.assertEqual(received, [[2, 0, 2], None, 1])
        self.assertEqual((caught.exception.native_status, caught.exception.provider_return), (6, None))

    def test_closed_owner_rejects_operations_without_dispatch(self):
        self.buffer._owner.value = None
        self.buffer._close_state = "consumed"
        names = (INFO, GET, SET, ADD, READ, WRITE)
        with mock.patch.multiple(n, **{name: mock.DEFAULT for name in names}) as calls:
            for action in (self.buffer.info, self.buffer.flags, lambda: self.buffer.set_flags(()),
                           lambda: self.buffer.add_flag(m.BufferFlag.HOST), lambda: self.buffer.read_storage(0, 0),
                           lambda: self.buffer.write_storage(0, b""), self.buffer.__enter__):
                with self.assertRaises(m.HostBufferError) as caught:
                    action()
                self.assertEqual((caught.exception.kind, caught.exception.native_status), (FAILED, None))
            for call in calls.values():
                call.assert_not_called()


class CloseBoundaryTests(unittest.TestCase):
    @staticmethod
    def close(*results):
        """Each result: (status, consume: True/False/other handle, diagnostic bytes, size)."""
        pending = list(results)

        def call(pointer, diagnostic, capacity, required):
            status, consume, data, size = pending.pop(0)
            if consume is True:
                pointer.contents.value = None
            elif consume:
                pointer.contents.value = consume
            if diagnostic is not None:
                diagnose(diagnostic, required, data, size)
            return status
        return mock.Mock(side_effect=call)

    def test_retained_close_retry(self):
        close = self.close((11, False, b"standalone Buffer operation refused\0", None), (0, True, b"\0", None))
        buffer = fake(self, close=close)
        with self.assertRaises(m.HostBufferError) as caught:
            buffer.close()
        self.assertEqual((caught.exception.kind, caught.exception.native_status), (FAILED, 11))
        self.assertTrue(buffer.is_open, "retained owner stays open")
        self.assertEqual(buffer._owner.value, 0x1000)
        buffer.close()
        self.assertFalse(buffer.is_open)
        buffer.close()
        self.assertEqual(close.call_count, 2)
        buffer.__del__()
        self.assertEqual(close.call_count, 2)

    def test_consumed_close_is_never_retried(self):
        for data, size, kind in ((b"unterminated", 12, PROTOCOL), (b"\xff\0", 2, m.ErrorKind.INVALID_UTF8),
                                 (b"", 0, PROTOCOL), (b"failed\0", 7, FAILED), (b"prefix", 9000, FAILED)):
            with self.subTest(data=data, size=size):
                close = self.close((11, True, data, size))
                buffer = fake(self, close=close)
                with self.assertRaises(m.HostBufferError) as caught:
                    buffer.close()
                self.assertEqual((caught.exception.kind, caught.exception.native_status), (kind, 11))
                self.assertFalse(buffer.is_open)
                buffer.close()
                buffer.__del__()
                self.assertEqual(close.call_count, 1)

    def test_contradictory_close_leaves_ownership_unresolved(self):
        for result in ((0, False, b"\0", None), (11, 0x4000, b"failed\0", None), (0, 0x4000, b"\0", None)):
            with self.subTest(result=result):
                close = self.close(result)
                buffer = fake(self, close=close)
                with self.assertRaises(m.HostBufferError):
                    buffer.close()
                self.assertFalse(buffer.is_open)
                with self.assertRaises(m.HostBufferError) as caught:
                    buffer.close()
                self.assertIs(caught.exception.kind, PROTOCOL)
                with self.assertRaises(m.HostBufferError):
                    buffer.read_storage(0, 0)
                buffer.__del__()
                self.assertEqual(close.call_count, 1)

    def test_close_dispatch_exception_is_uncertain(self):
        close = mock.Mock(side_effect=OSError("native call failed"))
        buffer = fake(self, close=close)
        with self.assertRaises(OSError):
            buffer.close()
        buffer.__del__()
        with self.assertRaises(m.HostBufferError):
            buffer.close()
        self.assertEqual(close.call_count, 1)

    def test_finalizer_makes_one_bounded_silent_attempt(self):
        for close in (self.close((11, False, b"", None)), mock.Mock(side_effect=RuntimeError("boom")),
                      self.close((0, True, b"", None))):
            buffer = fake(self, close=close)
            buffer.__del__()
            buffer.__del__()
            close.assert_called_once()
            self.assertEqual(close.call_args.args[1:], (None, 0, None))
            self.assertFalse(buffer.is_open)

    def test_context_manager_closes_and_preserves_body_exception(self):
        close = self.close((0, True, b"\0", None))
        with fake(self, close=close) as buffer:
            self.assertTrue(buffer.is_open)
        self.assertFalse(buffer.is_open)
        close = self.close((11, False, b"retained\0", None))
        buffer = fake(self, close=close)
        with self.assertRaises(KeyError):
            with buffer:
                raise KeyError("body")
        self.assertTrue(buffer.is_open)
        close = self.close((11, False, b"retained\0", None))
        with self.assertRaises(m.HostBufferError):
            with fake(self, close=close):
                pass


class Lifetime(unittest.TestCase):
    """Compiled-mock cases; each runs in a fresh subprocess with its own lifetime log."""

    def setUp(self):
        self.log = Path(os.environ["AMS_MEL_TEST_LIFETIME_LOG"])

    def events(self):
        return self.log.read_text(encoding="utf-8").splitlines() if self.log.exists() else []

    def count(self, event):
        return self.events().count(event)

    def resident(self):
        try:
            library = c.CDLL(str(provider()), mode=os.RTLD_NOW | os.RTLD_NOLOAD)
        except OSError:
            return False
        _ctypes.dlclose(library._handle)
        return True

    def session(self, scenario="foundation-normal"):
        return m.Session.open(provider(), scenario, "")

    def error(self, action, kind, status=None, returned=None):
        with self.assertRaises(m.HostBufferError) as caught:
            action()
        error = caught.exception
        self.assertEqual((error.kind, error.native_status, error.provider_return), (kind, status, returned))
        return error

    def check_teardown(self, destroyed=1):
        events = [e for e in self.events() if e in ("foundation_buffer_destroyed_with_storage", "control_destroyed",
                                                     "manager_destroyed", "library_unloaded")]
        expected = ["foundation_buffer_destroyed_with_storage"] * destroyed + [
            "control_destroyed", "manager_destroyed", "library_unloaded"]
        self.assertEqual(events, expected)
        self.assertFalse(self.resident())
        for forbidden in ("channel_attached", "buffer_registered", "buffer_released", "image_delivered"):
            self.assertNotIn(forbidden, self.events())

    def normal(self, context):
        session = self.session()
        buffer = session.open_host_buffer(64, context) if context is not None else session.open_host_buffer(64)
        context = 0 if context is None else context
        self.assertEqual([self.count(e) for e in ("buffer_factory_called", "foundation_instance_manager_verified",
                                                  "foundation_buffer_initialized")], [1, 1, 1])
        info = buffer.info()
        self.assertEqual(info, m.BufferInfo(64, context, 64, context, True, m.BufferImageLocation.IN_STORAGE))
        self.assertEqual(buffer.read_storage(0, 64), bytes(64))
        payload = bytes(range(256))[:64]
        buffer.write_storage(0, payload)
        snapshot = buffer.read_storage(0, 64)
        buffer.write_storage(0, b"\x00\xff\x00")
        buffer.write_storage(63, bytearray(b"\xfe"))
        buffer.write_storage(30, memoryview(b"\xff\x00\xff\x00"))
        self.assertEqual(snapshot, payload)  # independent of later writes
        self.assertEqual(buffer.read_storage(0, 3), b"\x00\xff\x00")
        self.assertEqual(buffer.read_storage(29, 6), bytes((29,)) + b"\xff\x00\xff\x00" + bytes((34,)))
        self.assertEqual(buffer.read_storage(63, 1), b"\xfe")
        self.assertEqual(buffer.read_storage(64, 0), b"")
        buffer.write_storage(64, b"")
        self.error(lambda: buffer.read_storage(65, 0), INVALID)
        self.error(lambda: buffer.write_storage(63, b"ab"), INVALID)
        self.assertEqual(buffer.flags(), ())
        buffer.add_flag(m.BufferFlag.HOST)
        self.assertEqual(buffer.flags(), (m.BufferFlag.HOST,))
        repeated = (m.BufferFlag.RDMA, m.BufferFlag.HOST, m.BufferFlag.GPU, m.BufferFlag.RDMA, m.BufferFlag.RDMA)
        buffer.set_flags(repeated)
        buffer.add_flag(m.BufferFlag.GPU)
        self.assertEqual(buffer.flags(), repeated + (m.BufferFlag.GPU,))
        buffer.set_flags([])
        self.assertEqual(buffer.flags(), ())
        self.error(lambda: buffer.set_flags([m.BufferFlag.HOST, 3]), INVALID)
        self.assertEqual(buffer.flags(), ())
        self.assertEqual(buffer.info().buffer_address_matches, True)
        self.assertEqual(self.count("foundation_buffer_initialized"), 1)
        buffer.close()
        buffer.close()
        self.assertEqual(self.count("foundation_buffer_destroyed_with_storage"), 1)
        self.error(buffer.info, FAILED)
        self.error(lambda: buffer.read_storage(0, 0), FAILED)
        self.assertEqual(info.storage_size, 64)  # snapshot survives Close
        self.assertTrue(self.resident())
        session.close()
        self.check_teardown()

    def properties(self, scenario, expected):
        with self.session(scenario) as session:
            with session.open_host_buffer(32, -8) as buffer:
                info = buffer.info()
        self.assertEqual(info, expected)
        self.check_teardown()

    def open_failure(self, scenario, kind, status, returned, initialized):
        with self.session(scenario) as session:
            error = self.error(lambda: session.open_host_buffer(16, -7), kind, status, returned)
            self.assertTrue(error.diagnostic)
            self.assertEqual(self.count("buffer_factory_called"), 1)
            self.assertEqual(self.count("foundation_buffer_initialized"), initialized)
        if scenario == "foundation-init-throw":
            # Native conservatively roots an init that may have retained storage.
            self.assertTrue(self.resident())
            self.assertEqual(self.count("control_destroyed"), 0)
        else:
            self.check_teardown(int(scenario == "foundation-init-refuse"))

    def operation_failure(self, scenario, operation, kind, status, returned):
        with self.session(scenario) as session, session.open_host_buffer(16, -7) as buffer:
            action = {"flags": buffer.flags, "add": lambda: buffer.add_flag(m.BufferFlag.HOST),
                      "set": lambda: buffer.set_flags([m.BufferFlag.GPU]), "info": buffer.info}[operation]
            error = self.error(action, kind, status, returned)
            self.assertTrue(error.diagnostic)
            self.assertTrue(buffer.is_open)
            self.assertEqual(buffer.read_storage(0, 16), bytes(16))
        self.check_teardown()

    def invalid_input(self):
        session = self.session()
        for size, context in ((0, 0), (-1, 0), (True, 0), (INT64_MAX + 1, 0), (UINT64_MAX, 0), (16, INT64_MAX + 1),
                              (16, False)):
            self.error(lambda: session.open_host_buffer(size, context), INVALID)
        session.close()
        self.error(lambda: session.open_host_buffer(16), INVALID)
        self.assertEqual(self.count("buffer_factory_called"), 0)
        self.check_teardown(0)

    def parent_first(self, collect):
        session = self.session()
        first = session.open_host_buffer(16, INT64_MIN)
        second = session.open_host_buffer(8, INT64_MAX)
        first.write_storage(0, b"\x01" * 16)
        if collect:
            del session
            gc.collect()
        else:
            session.close()
        self.assertEqual(self.count("control_destroyed"), 0)
        self.assertTrue(self.resident(), "provider retained while Buffers are alive")
        self.assertEqual(second.read_storage(0, 8), bytes(8))
        self.assertEqual(first.read_storage(0, 16), b"\x01" * 16)
        second.add_flag(m.BufferFlag.RDMA)
        self.assertEqual((first.flags(), second.flags()), ((), (m.BufferFlag.RDMA,)))
        first.close()
        self.assertTrue(self.resident())
        self.assertEqual(second.info().provider_context, INT64_MAX)
        del second
        gc.collect()
        self.check_teardown(2)

    def context_exit(self, raise_in_body):
        session = self.session()
        try:
            with session.open_host_buffer(16) as buffer:
                if raise_in_body:
                    raise KeyError("body")
        except KeyError:
            self.assertTrue(raise_in_body)
        self.assertFalse(buffer.is_open)
        self.assertEqual(self.count("foundation_buffer_destroyed_with_storage"), 1)
        session.close()
        self.check_teardown()

    def retained(self):
        session = self.session("foundation-retained")
        buffer = session.open_host_buffer(16, 0)
        session.close()
        for _ in range(2):
            self.error(buffer.close, FAILED, 11)
            self.assertTrue(buffer.is_open)
        buffer.write_storage(0, b"\x7f")
        self.assertEqual(buffer.read_storage(0, 1), b"\x7f")
        self.assertEqual(self.count("foundation_buffer_destroyed_with_storage"), 0)
        del buffer
        gc.collect()  # one silent bounded attempt; the graph stays retained
        self.assertEqual(self.count("control_destroyed"), 0)
        self.assertTrue(self.resident())

    def shutdown_fence(self):
        session = self.session()
        buffer = session.open_host_buffer(16)
        session.close()
        with self.assertRaises(m.MelError) as caught:
            m.shutdown(0)
        self.assertIs(caught.exception.kind, m.ErrorKind.TIMEOUT)
        buffer.write_storage(0, b"\x01")
        buffer.close()
        m.shutdown(10_000)
        self.check_teardown()
        with self.assertRaises(m.MelError) as caught:
            m.Session.open(provider(), "foundation-normal", "")
        self.assertIs(caught.exception.kind, m.ErrorKind.LIBRARY_LOAD_FAILED)

    def example(self):
        doc = (Path(__file__).resolve().parents[2] / "docs/py-mel-044-buffer-foundation.md").read_text(encoding="utf-8")
        exec(compile(doc.split("```python\n", 1)[1].split("```", 1)[0], "example", "exec"), {})
        self.check_teardown()


CASES = {
    "normal": ("normal", 23), "normal-default-context": ("normal", None),
    "normal-int64-min": ("normal", INT64_MIN), "normal-int64-max": ("normal", INT64_MAX),
    "image-null": ("properties", "foundation-image-null",
                   m.BufferInfo(32, -8, 32, -8, True, m.BufferImageLocation.NULL)),
    "image-outside": ("properties", "foundation-image-outside",
                      m.BufferInfo(32, -8, 32, -8, True, m.BufferImageLocation.OUTSIDE_STORAGE)),
    "address-mismatch": ("properties", "foundation-address-mismatch",
                         m.BufferInfo(32, -8, 32, -8, False, m.BufferImageLocation.IN_STORAGE)),
    "provider-properties": ("properties", "foundation-properties",
                            m.BufferInfo(32, -8, -42, INT64_MIN, True, m.BufferImageLocation.IN_STORAGE)),
    "factory-null": ("open_failure", "foundation-factory-null", m.ErrorKind.FACTORY_FAILED, 4, None, 0),
    "factory-throw": ("open_failure", "foundation-factory-throw", m.ErrorKind.PROVIDER_EXCEPTION, 6, None, 0),
    "factory-allocation": ("open_failure", "foundation-factory-allocation", m.ErrorKind.INTERNAL_ERROR, 8, None, 0),
    "init-refuse": ("open_failure", "foundation-init-refuse", m.ErrorKind.INITIALIZATION_FAILED, 5, 3, 1),
    "init-throw": ("open_failure", "foundation-init-throw", m.ErrorKind.PROVIDER_EXCEPTION, 6, None, 1),
    "get-refuse": ("operation_failure", "foundation-get-refuse", "flags", FAILED, 11, 4),
    "get-throw": ("operation_failure", "foundation-get-throw", "flags", m.ErrorKind.PROVIDER_EXCEPTION, 6, None),
    "unknown-flag": ("operation_failure", "foundation-unknown-flag", "flags", FAILED, 11, 0),
    "add-throw": ("operation_failure", "foundation-add-throw", "add", m.ErrorKind.PROVIDER_EXCEPTION, 6, None),
    "set-throw": ("operation_failure", "foundation-set-throw", "set", m.ErrorKind.PROVIDER_EXCEPTION, 6, None),
    "info-throw": ("operation_failure", "foundation-info-throw", "info", m.ErrorKind.PROVIDER_EXCEPTION, 6, None),
    "invalid-input": ("invalid_input",),
    "session-close-first": ("parent_first", False), "session-gc-first": ("parent_first", True),
    "context-exit": ("context_exit", False), "context-exit-exception": ("context_exit", True),
    "retained": ("retained",), "shutdown-fence": ("shutdown_fence",), "example": ("example",),
}


def isolated(test, *cases, repeat=1):
    for case in cases:
        for attempt in range(repeat):
            with test.subTest(case=case, attempt=attempt), \
                    tempfile.TemporaryDirectory(prefix="py-buffer-") as directory:
                # Fix the environment before the child starts: never mutate it
                # while provider code may be reading it (NATIVE-QA-001).
                env = dict(os.environ, AMS_MEL_TEST_LIFETIME_LOG=str(Path(directory) / "events"))
                result = subprocess.run([sys.executable, "-W", "error", __file__, case], env=env,
                                        capture_output=True, text=True, timeout=60)
                test.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class CompiledMockTests(unittest.TestCase):
    def test_construction_storage_and_flags(self):
        isolated(self, "normal", "normal-default-context", "normal-int64-min", "normal-int64-max", "invalid-input")

    def test_properties(self):
        isolated(self, "image-null", "image-outside", "address-mismatch", "provider-properties")

    def test_open_failures(self):
        isolated(self, "factory-null", "factory-throw", "factory-allocation", "init-refuse", "init-throw")

    def test_operation_failures(self):
        isolated(self, "get-refuse", "get-throw", "unknown-flag", "add-throw", "set-throw", "info-throw")

    def test_ownership_and_teardown(self):
        isolated(self, "session-close-first", "session-gc-first", "context-exit", "context-exit-exception",
                 "retained", "shutdown-fence", repeat=int(os.environ.get("AMS_MEL_BUFFER_REPEAT", "1")))

    def test_documented_mock_example(self):
        isolated(self, "example")


if __name__ == "__main__":
    method, *args = CASES[sys.argv[1]]
    scenario = Lifetime(method)
    operation = getattr(scenario, method)
    setattr(scenario, method, lambda: operation(*args))
    sys.exit(0 if unittest.TextTestRunner().run(scenario).wasSuccessful() else 1)
