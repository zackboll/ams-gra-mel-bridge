"""Pinned IR imaging enum alternatives and Python carrier-specific projections."""

import ctypes as c
from enum import IntFlag
import unittest

import ams_mel
from ams_mel import _ffi, _image_convert, _image_snapshot, _native_ir as n, _nuc, common, ir, rf


UINT32_MAX = (1 << 32) - 1
PIXEL_FORMATS = ("MONO", "RGB", "BAYER")
BAND_TYPES = (
    "INVALID", "MULTIBAND", "IR_FAR", "IR_NEAR", "IR_LONGWAVE", "IR_MIDWAVE", "IR_SHORTWAVE",
    "VISIBLE_WHITE", "VISIBLE_RED", "VISIBLE_GREEN", "VISIBLE_BLUE", "UVA", "UVB", "UVC", "UV_VACUUM",
)
IMAGE_TYPES = ("STARING", "SCANNING", "RESERVED13")
IMAGE_FLAGS = ("SCAN_FIRST", "SCAN_LAST", "STARE_SNAPSHOT", "STARE_ROLLING")


class ImagingEnumTests(unittest.TestCase):
    def test_canonical_exports_and_exact_alternatives(self):
        for enum, expected in (
            (ir.PixelFormat, dict(zip(PIXEL_FORMATS, range(3)))),
            (ir.BandType, dict(zip(BAND_TYPES, range(15)))),
            (ir.ImageFlip, {"NONE": "none", "VERTICAL": "vertical", "HORIZONTAL": "horizontal", "BOTH": "both"}),
            (ir.ImageType, {"STARING": "staring", "SCANNING": "scanning"}),
            (ir.SnapshotImageType, dict(zip(IMAGE_TYPES, range(3)))),
            (ir.ImageFlag, dict(zip(IMAGE_FLAGS, range(4)))),
            (ir.BadPixelReason, {"UNKNOWN": 0}),
        ):
            with self.subTest(enum=enum):
                name = enum.__name__
                self.assertIn(name, ir.__all__)
                self.assertIn(name, ams_mel.__all__)
                self.assertIs(getattr(ams_mel, name), enum)
                self.assertNotIn(name, common.__all__)
                self.assertNotIn(name, rf.__all__)
                self.assertEqual({name: member.value for name, member in enum.__members__.items()}, expected)
        self.assertFalse(issubclass(ir.ImageFlag, IntFlag))
        for enum, invalid in (
            (ir.ImageFlip, (0, "diagonal")), (ir.ImageType, (2, "reserved13")),
            (ir.SnapshotImageType, (-1, 3, UINT32_MAX, 1 << 32)),
            (ir.ImageFlag, (-1, 4, UINT32_MAX, 1 << 32)),
            (ir.BadPixelReason, (-1, 1, UINT32_MAX, 1 << 32)),
        ):
            for code in invalid:
                with self.subTest(enum=enum, code=code), self.assertRaises(ValueError):
                    enum(code)

    def test_pixel_format_capability_preserves_all_codes(self):
        for code in (0, 1, 2, 3, 0x81234567, UINT32_MAX):
            with self.subTest(code=code):
                capability = _ffi._capability_from_raw(n.IrChannelCapabilityV1(pixel_format=code))
                self.assertIs(type(capability.pixel_format), ir.PixelFormat)
                self.assertEqual(int(capability.pixel_format), code)
                if code < len(PIXEL_FORMATS):
                    self.assertIs(capability.pixel_format, ir.PixelFormat[PIXEL_FORMATS[code]])
                else:
                    self.assertEqual(capability.pixel_format.name, f"UNKNOWN_0x{code:08X}")
        for code in (-1, 1 << 32, "3", 3.5):
            with self.subTest(code=code), self.assertRaises(ValueError):
                ir.PixelFormat(code)

    def test_band_type_capability_and_nuc_have_different_unknown_policies(self):
        published = tuple(range(len(BAND_TYPES)))
        unknown = (15, 255, 256, 0x81234567, UINT32_MAX)
        bands = (n.IrBandInfoV1 * (len(published) + len(unknown)))(
            *(n.IrBandInfoV1(code, -0.25, 5e-6) for code in published + unknown))
        groups = (n.IrImageBandV1 * 1)(n.IrImageBandV1(17, n.IrBandInfoSpanV1(bands, len(bands))))
        raw = n.IrChannelCapabilityV1(image_bands=n.IrImageBandSpanV1(groups, len(groups)))
        (group,) = _ffi._capability_from_raw(raw).image_bands
        self.assertEqual(group.band_index, 17)
        self.assertEqual(len(group.bands), len(bands))
        for band, raw_band, code in zip(group.bands, bands, published + unknown):
            with self.subTest(code=code):
                self.assertIs(type(band.kind), ir.BandType)
                self.assertEqual(int(band.kind), code)
                point = n.IrTempPointV1(frame_band=raw_band, pixel_value=n.IrPixelValueV1(1, 23), point_type=0)
                if code in published:
                    self.assertIs(band.kind, ir.BandType[BAND_TYPES[code]])
                    self.assertEqual(_nuc._point_from_raw(point).frame_band, band)
                else:
                    self.assertEqual(band.kind.name, f"UNKNOWN_0x{code:08X}")
                    with self.assertRaisesRegex(common.MelError, "unpublished NUC band type") as caught:
                        _nuc._point_from_raw(point)
                    self.assertIs(caught.exception.kind, common.ErrorKind.PROTOCOL_INCONSISTENCY)
        for code in (-1, 1 << 32, "15", 15.5):
            with self.subTest(code=code), self.assertRaises(ValueError):
                ir.BandType(code)

    def test_all_snapshot_profiles_preserve_flip_type_and_ordered_flags(self):
        flags = (c.c_uint32 * 5)(3, 0, 1, 2, 0)
        pixels = (c.c_uint8 * 4)(0x13, 0x80, 0x31, 0xFE)
        raw = n.IrFrameSnapshotV1(width=1, height=1, bits_per_pixel=8, number_of_bands=1,
                                  row_offset=7, column_offset=9, image_flags=n.U32SpanV1(flags, 5))
        flip_values = (ir.ImageFlip.NONE, ir.ImageFlip.VERTICAL, ir.ImageFlip.HORIZONTAL, ir.ImageFlip.BOTH)
        profiles = (
            (None, 8),
            (ir.ImageAcquisitionAgreement(ir.PixelStorageProfile.TIGHT_U8, 8,
                                          ir.PixelByteOrder.NOT_APPLICABLE, ir.PixelBitAlignment.FULL), 8),
            (ir.ImageAcquisitionAgreement(ir.PixelStorageProfile.TIGHT_U16, 12,
                                          ir.PixelByteOrder.BIG, ir.PixelBitAlignment.MSB), 16),
            (ir.ImageAcquisitionAgreement(ir.PixelStorageProfile.TIGHT_F32, 32,
                                          ir.PixelByteOrder.LITTLE, ir.PixelBitAlignment.FULL), 32),
        )
        for agreement, bits in profiles:
            raw.bits_per_pixel = bits
            raw.pixels = n.U8SpanV1(pixels, bits // 8)
            for flip_code, flip in enumerate(flip_values):
                raw.image_flip = flip_code
                for type_code, member in enumerate(IMAGE_TYPES):
                    raw.image_type = type_code
                    with self.subTest(agreement=agreement, flip=flip, image_type=member):
                        if agreement is None:
                            result = _image_snapshot._copy_snapshot(raw)
                        else:
                            admitted = n.IrAcquisitionV1(agreement.profile, agreement.bit_depth,
                                                         agreement.byte_order, agreement.alignment)
                            result = _image_snapshot._copy_representation_snapshot(
                                raw, n.IrRepresentationV1(admitted, bits // 8), agreement)
                        self.assertIs(result.pixel_format, ir.PixelFormat.MONO)
                        self.assertIs(result.image_flip, flip)
                        self.assertIs(result.image_type, ir.SnapshotImageType[member])
                        self.assertEqual((result.row_offset, result.column_offset, result.pixels),
                                         (7, 9, bytes(pixels[:bits // 8])))
                        expected = (ir.ImageFlag.STARE_ROLLING, ir.ImageFlag.SCAN_FIRST, ir.ImageFlag.SCAN_LAST,
                                    ir.ImageFlag.STARE_SNAPSHOT, ir.ImageFlag.SCAN_FIRST)
                        self.assertIs(type(result.image_flags), tuple)
                        self.assertEqual(result.image_flags, expected)
                        for flag, expected_flag in zip(result.image_flags, expected):
                            self.assertIs(flag, expected_flag)

    def test_snapshot_rejects_unpublished_codes_and_non_mono_formats(self):
        pixels = (c.c_uint8 * 1)(0x13)
        for field, codes in (("pixel_format", (1, 2, 3, UINT32_MAX)), ("image_flip", (4, UINT32_MAX)),
                             ("image_type", (3, UINT32_MAX)), ("image_flags", (4, UINT32_MAX))):
            for code in codes:
                raw = n.IrFrameSnapshotV1(width=1, height=1, bits_per_pixel=8, number_of_bands=1,
                                          pixels=n.U8SpanV1(pixels, 1))
                if field == "image_flags":
                    flags = (c.c_uint32 * 2)(0, code)
                    raw.image_flags = n.U32SpanV1(flags, 2)
                else:
                    setattr(raw, field, code)
                with self.subTest(field=field, code=code), self.assertRaises(common.MelError) as caught:
                    _image_snapshot._copy_snapshot(raw)
                self.assertIs(caught.exception.kind, common.ErrorKind.PROTOCOL_INCONSISTENCY)

    def test_bad_pixel_reason_metadata_preserves_zero_and_fails_closed(self):
        pixels = (n.IrBadPixelV1 * 3)(n.IrBadPixelV1(UINT32_MAX, 0, 0), n.IrBadPixelV1(17, 25, 0),
                                     n.IrBadPixelV1(UINT32_MAX, 0, 0))
        raw = n.IrImageMetadataEventV1(kind=n.AMS_MEL_IR_IMAGE_METADATA_BAD_PIXEL_LIST,
                                       bad_pixel_list=n.IrBadPixelListV1(31, 13, n.IrBadPixelSpanV1(pixels, 3)))
        event = _image_convert._event_from_raw(raw)
        self.assertIs(event.kind, ir.ImageMetadataKind.BAD_PIXEL_LIST)
        self.assertEqual((event.payload.reported_size, event.payload.reported_count), (31, 13))
        self.assertEqual(tuple((pixel.row, pixel.column) for pixel in event.payload.pixels),
                         ((UINT32_MAX, 0), (17, 25), (UINT32_MAX, 0)))
        for pixel in event.payload.pixels:
            self.assertIs(pixel.reason, ir.BadPixelReason.UNKNOWN)
        for code in (1, UINT32_MAX):
            pixels[1].reason = code
            with self.subTest(code=code), self.assertRaisesRegex(common.MelError, "unpublished BadPixelReason") as caught:
                _image_convert._event_from_raw(raw)
            self.assertIs(caught.exception.kind, common.ErrorKind.PROTOCOL_INCONSISTENCY)
        self.assertIs(event.payload.pixels[1].reason, ir.BadPixelReason.UNKNOWN)
