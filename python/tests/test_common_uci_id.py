"""Declaration-specific qualification of the Common MEL UCI_ID value."""

import copy
import ctypes
import gc
import pickle
import unittest
from dataclasses import FrozenInstanceError, astuple, replace

import ams_mel
from ams_mel import _native, common
from ams_mel._ffi import _RawImageConfig, _copy_uci_id
from ams_mel._track_data_update import _RawTrackDataUpdate


UciId = common.UciId
UUID = bytes.fromhex("f10080817f0506c911a2b30a0c0d0eff")
LABELS = ("", "ASCII", "  MiXeD\t", "é", "雪", "🌍", "e\u0301",
          "  e\u0301/é/雪/🌍\t", "雪🌍" * 4096 + " end ")


class UciIdTests(unittest.TestCase):
    def assert_error(self, expected, action, *args):
        with self.assertRaises(common.MelError) as raised:
            action(*args)
        self.assertIs(raised.exception.kind, expected)

    def test_uci_id_declaration_profile(self):
        """Compare independently specified bytes and text, not only equality."""
        self.assertIs(ams_mel.UciId, UciId)
        self.assertIn("UciId", common.__all__)
        for uuid in (bytes(16), b"\xff" * 16, bytes(range(16)), UUID):
            for label in LABELS:
                with self.subTest(uuid=uuid, label=label[:30], length=len(label)):
                    value = UciId(uuid=uuid, descriptive_label=label)
                    self.assertEqual(value.uuid, uuid)
                    self.assertEqual(value.descriptive_label, label)
                    self.assertIs(type(value.uuid), bytes)
                    self.assertIs(type(value.descriptive_label), str)
        with self.assertRaises(TypeError):
            UciId()  # Explicit value construction; no implicit C++ default.

    def test_value_operations(self):
        value = UciId(UUID, "e\u0301")
        same = UciId(bytes(bytearray(UUID)), "e\u0301")
        self.assertIsNot(same, value)
        self.assertEqual(value, same)
        self.assertEqual(hash(value), hash(same))
        self.assertEqual({value: "copy"}[same], "copy")
        self.assertNotEqual(value, (UUID, value.descriptive_label))
        for duplicate in (copy.copy(value), copy.deepcopy(value), replace(value),
                          pickle.loads(pickle.dumps(value))):
            self.assertIs(type(duplicate), UciId)
            self.assertEqual(astuple(duplicate), (UUID, "e\u0301"))
        for field, update in (("uuid", bytes(16)), ("descriptive_label", "é")):
            with self.assertRaises(FrozenInstanceError):
                setattr(value, field, update)
            changed = replace(value, **{field: update})
            self.assertEqual(getattr(changed, field), update)
            self.assertNotEqual(changed, value)
            self.assertEqual(astuple(value), (UUID, "e\u0301"))
        for i in range(16):
            changed = UUID[:i] + bytes([UUID[i] ^ 0x80]) + UUID[i + 1:]
            with self.subTest(byte=i):
                self.assertFalse(value == UciId(changed, value.descriptive_label))
                self.assertTrue(value != UciId(changed, value.descriptive_label))
        self.assertFalse(value == UciId(UUID, "é"))
        self.assertTrue(value != UciId(UUID, "é"))

    def test_pinned_comparison_is_strict_on_both_fields(self):
        low = bytes.fromhex("7fffffffffffffffffffffffffffffff")
        high = bytes.fromhex("80000000000000000000000000000000")
        label_low, label_high = "\ue000", "\U00010000"
        both_low, both_high = UciId(low, label_low), UciId(high, label_high)
        self.assertTrue(both_low < both_high)
        self.assertFalse(both_high < both_low)
        self.assertFalse(both_low < UciId(low, label_high))
        self.assertFalse(both_low < UciId(high, label_low))
        self.assertFalse(UciId(low, label_high) < UciId(high, label_low))
        self.assertFalse(both_low < both_low)
        with self.assertRaises(TypeError):
            both_low < (high, label_high)

    def test_rejects_mutable_and_invalid_inputs(self):
        for bad in (bytes(15), bytes(17), bytearray(UUID), memoryview(UUID),
                    list(UUID), 16, "a" * 16, None):
            with self.subTest(uuid=bad):
                self.assert_error(common.ErrorKind.INVALID_ARGUMENT, UciId, bad, "")
        for bad in (b"label", None, 42, "a\0b", "\ud800", "\udfff"):
            with self.subTest(label=bad):
                self.assert_error(common.ErrorKind.INVALID_ARGUMENT, UciId, UUID, bad)

    def test_primitive_subclasses_use_underlying_contents(self):
        class BytesValue(bytes):
            def __len__(self):
                return 16

            def __bytes__(self):
                raise AssertionError("must not call subclass __bytes__")

        class LabelValue(str):
            def __contains__(self, item):
                return False

            def encode(self, *args, **kwargs):
                raise AssertionError("must not call subclass encode")

            def __str__(self):
                return "not the underlying text"

        for uuid, label in ((BytesValue(bytes(15)), ""), (BytesValue(bytes(17)), ""),
                            (UUID, LabelValue("a\0b")), (UUID, LabelValue("\ud800"))):
            self.assert_error(common.ErrorKind.INVALID_ARGUMENT, UciId, uuid, label)
        mutable = bytearray(UUID)
        value = UciId(BytesValue(mutable), LabelValue("🌍"))
        mutable[:] = bytes(16)
        self.assertEqual(astuple(value), (UUID, "🌍"))
        self.assertIs(type(value.uuid), bytes)
        self.assertIs(type(value.descriptive_label), str)
        self.assertEqual(hash(value), hash(UciId(UUID, "🌍")))

    def test_outbound_id_marshallers_keep_exact_independent_storage(self):
        # Invoke the production ID serializers in isolation. No native call is
        # made; the local bundles stand in for the lifetime of a real call.
        payloads = (
            (bytes(16), b""), (b"\xff" * 16, b"ASCII"),
            (bytes(range(16)), b"  \xc3\xa9/\xe9\x9b\xaa\t"),
            (UUID, b" e\xcc\x81 \xf0\x9f\x8c\x8d" * 4096),
        )
        for owner, backing_name in ((_RawImageConfig, "buffers"),
                                    (_RawTrackDataUpdate, "_labels")):
            with self.subTest(owner=owner.__name__):
                bundle = object.__new__(owner)
                setattr(bundle, backing_name, [])
                records = [bundle._id(UciId(uuid, text.decode("utf-8")))
                           for uuid, text in payloads]
                gc.collect()
                for record, (uuid, text) in zip(records, payloads, strict=True):
                    self.assertEqual(bytes(record.uuid), uuid)
                    self.assertEqual(record.descriptive_label.size, len(text))
                    if text:
                        self.assertTrue(record.descriptive_label.data)
                        self.assertEqual(ctypes.string_at(record.descriptive_label.data, len(text)), text)

    def test_inbound_copy_uses_exact_span_and_outlives_source(self):
        for uuid in (bytes(16), b"\xff" * 16, bytes(range(16)), UUID):
            for text in LABELS:
                with self.subTest(uuid=uuid, label=text[:30], length=len(text)):
                    payload = text.encode("utf-8")
                    backing = ctypes.create_string_buffer(payload + b"not part of the span")
                    raw = _native.UciIdV1((ctypes.c_uint8 * 16)(*uuid), _native.StringViewV1(
                        ctypes.cast(backing, _native.CharPointer), len(payload)))
                    value = _copy_uci_id(raw, "fixture")
                    ctypes.memset(backing, 0x58, ctypes.sizeof(backing))
                    raw.uuid[:] = b"\x99" * 16
                    del raw, backing
                    self.assertEqual(astuple(value), (uuid, text))
                    self.assertIs(type(value), UciId)
        empty = _copy_uci_id(_native.UciIdV1(), "fixture")
        self.assertEqual(astuple(empty), (bytes(16), ""))

    def test_inbound_rejects_invalid_text_and_span_metadata(self):
        for payload, error in ((b"\xff", common.ErrorKind.INVALID_UTF8),
                               (b"prefix\xf0\x9f\x8c", common.ErrorKind.INVALID_UTF8),
                               (b"a\0b", common.ErrorKind.PROTOCOL_INCONSISTENCY)):
            with self.subTest(payload=payload):
                raw = _native.UciIdV1(descriptive_label=_native.StringViewV1(
                    ctypes.cast(ctypes.create_string_buffer(payload), _native.CharPointer), len(payload)))
                self.assert_error(error, _copy_uci_id, raw, "fixture")
        last_address = ctypes.c_size_t(-1).value
        backing = ctypes.create_string_buffer(b"x")
        for pointer, size in ((_native.CharPointer(), 1),
                              (ctypes.cast(backing, _native.CharPointer), last_address),
                              (ctypes.cast(last_address, _native.CharPointer), 2)):
            with self.subTest(size=size):
                raw = _native.UciIdV1(descriptive_label=_native.StringViewV1(pointer, size))
                self.assert_error(common.ErrorKind.PROTOCOL_INCONSISTENCY, _copy_uci_id, raw, "fixture")
