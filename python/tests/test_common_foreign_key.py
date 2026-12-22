"""Test the supported text profile of the existing Common ForeignKey value."""

import copy
import ctypes
from dataclasses import FrozenInstanceError, replace
import unittest

from ams_mel import ForeignKey, _native, ir
from ams_mel._errors import ErrorKind, MelError
from ams_mel._health_convert import _component
from ams_mel._validation import _utf8_input


_TEXT_PAIRS = (
    ("", ""),
    ("", "aircraft"),
    ("rack-123", ""),
    ("rack-123", "aircraft"),
    ("rack-β", "system-雪"),
    (" e\u0301\t", "\té\n "),
    ("rack-🌍", "system-𐐀"),
    ("  k雪🌍" * 4096 + " key end ", "\ts𐐀é" * 8192 + " system end\n"),
)


def _string_view(payload):
    # Non-NUL bytes outside the span distinguish length-based reads from
    # C-string reads, including for a non-null zero-length span.
    backing = ctypes.create_string_buffer(payload + b"outside the view")
    pointer = ctypes.cast(ctypes.addressof(backing), _native.CharPointer)
    return _native.StringViewV1(pointer, len(payload)), backing


class ForeignKeyTests(unittest.TestCase):
    def assert_fields(self, value, key, system_name):
        self.assertIs(type(value), ir.ForeignKey)
        self.assertIs(type(value.key), str)
        self.assertIs(type(value.system_name), str)
        self.assertEqual(value.key, key)
        self.assertEqual(value.system_name, system_name)

    def test_two_string_construction_and_explicit_empty_default(self):
        self.assertIs(ForeignKey, ir.ForeignKey)
        self.assertIn("ForeignKey", ir.__all__)
        for key, system_name in _TEXT_PAIRS:
            with self.subTest(lengths=(len(key), len(system_name))):
                self.assert_fields(ir.ForeignKey(key, system_name), key, system_name)
        with self.assertRaises(TypeError):
            ir.ForeignKey()  # The pinned default value is expressible as ("", "").

    def test_copy_and_independent_value_replacement(self):
        key, system_name = " e\u0301🌍 ", "  system-雪\t"
        original = ir.ForeignKey(key, system_name)
        for duplicate in (copy.copy(original), copy.deepcopy(original), replace(original)):
            self.assert_fields(duplicate, key, system_name)
            self.assertIsNot(duplicate, original)
            self.assert_fields(replace(duplicate, key=""), "", system_name)
            self.assert_fields(replace(duplicate, system_name=""), key, "")
            self.assert_fields(duplicate, key, system_name)
        for field in ("key", "system_name"):
            with self.subTest(field=field), self.assertRaises(FrozenInstanceError):
                setattr(original, field, "replacement")
        self.assert_fields(original, key, system_name)

    def test_health_conversion_copies_both_string_spans_exactly(self):
        for key, system_name in _TEXT_PAIRS:
            with self.subTest(lengths=(len(key), len(system_name))):
                key_view, key_storage = _string_view(_utf8_input(key, "key"))
                system_view, system_storage = _string_view(_utf8_input(system_name, "system_name"))
                raw = _native.MfaComponentV1()
                raw.installation_location_id = _native.ForeignKeyV1(key_view, system_view)
                value = _component(raw).installation_location_id
                ctypes.memset(key_storage, ord("X"), ctypes.sizeof(key_storage))
                ctypes.memset(system_storage, ord("Y"), ctypes.sizeof(system_storage))
                del raw, key_storage, system_storage
                self.assert_fields(value, key, system_name)
        raw = _native.MfaComponentV1()  # Two null/zero spans need no read.
        self.assert_fields(_component(raw).installation_location_id, "", "")

    def test_health_conversion_rejects_out_of_profile_text_in_either_field(self):
        for field in ("key", "system_name"):
            for payload, kind in (
                (b"a\0b", ErrorKind.PROTOCOL_INCONSISTENCY),
                (b"\xff", ErrorKind.INVALID_UTF8),
                (b"\xed\xa0\x80", ErrorKind.INVALID_UTF8),  # Encoded surrogate.
                (b"\xf0\x9f\x8c", ErrorKind.INVALID_UTF8),  # Truncated code point.
            ):
                with self.subTest(field=field, payload=payload):
                    invalid, backing = _string_view(payload)
                    valid, valid_backing = _string_view(b"independent other field")
                    raw = _native.MfaComponentV1()
                    raw.installation_location_id = _native.ForeignKeyV1(valid, valid)
                    setattr(raw.installation_location_id, field, invalid)
                    # Both ctypes buffers stay live throughout conversion.
                    with self.assertRaises(MelError) as raised:
                        _component(raw)
                    self.assertIs(raised.exception.kind, kind)

    def test_existing_input_validator_rejects_non_text_and_invalid_python_text(self):
        # This is the shared input profile, not validation by ForeignKey itself:
        # there is no outbound ForeignKey marshaller on the Health receive path.
        for field in ("key", "system_name"):
            for value in (b"\xff", b"valid UTF-8 bytes", "a\0b", "\ud800", "\udfff", None):
                with self.subTest(field=field, value=value), self.assertRaises(MelError) as raised:
                    _utf8_input(value, field)
                self.assertIs(raised.exception.kind, ErrorKind.INVALID_ARGUMENT)
