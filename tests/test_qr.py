"""Tests for the pure-stdlib QR code encoder and PNG renderer."""

import hashlib
import struct
import unittest
import zlib

from knulli_webdrop.qr import encode, to_png

# Maximum byte-mode payload per version and ECC level (versions 1..10).
CAPACITIES = {
    "L": (17, 32, 53, 78, 106, 134, 154, 192, 230, 271),
    "M": (14, 26, 42, 62, 84, 106, 122, 152, 180, 213),
}

FINDER = (
    "1111111",
    "1000001",
    "1011101",
    "1011101",
    "1011101",
    "1000001",
    "1111111",
)


def size_for_version(version):
    return 21 + 4 * (version - 1)


def decode_png(data):
    """Decode an 8-bit grayscale/RGB PNG into (width, height, rows, color_type)."""
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise AssertionError("missing PNG signature")
    pos = 8
    chunks = []
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        ctype = data[pos + 4 : pos + 8]
        payload = data[pos + 8 : pos + 8 + length]
        (crc,) = struct.unpack(">I", data[pos + 8 + length : pos + 12 + length])
        if zlib.crc32(ctype + payload) & 0xFFFFFFFF != crc:
            raise AssertionError("bad chunk CRC")
        chunks.append((ctype, payload))
        pos += 12 + length
    if pos != len(data):
        raise AssertionError("trailing bytes after IEND")
    if chunks[0][0] != b"IHDR" or len(chunks[0][1]) != 13:
        raise AssertionError("bad IHDR")
    width, height, depth, color_type, comp, filt, interlace = struct.unpack(
        ">IIBBBBB", chunks[0][1]
    )
    if depth != 8 or color_type not in (0, 2) or comp != 0 or filt != 0 or interlace != 0:
        raise AssertionError("unexpected IHDR fields")
    bpp = 1 if color_type == 0 else 3
    raw = zlib.decompress(b"".join(p for t, p in chunks if t == b"IDAT"))
    stride = width * bpp
    if len(raw) != height * (stride + 1):
        raise AssertionError("unexpected scanline length")
    rows = []
    prev = bytearray(stride)
    for y in range(height):
        base = y * (stride + 1)
        ftype = raw[base]
        line = bytearray(raw[base + 1 : base + 1 + stride])
        if ftype == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                up = prev[i]
                upleft = prev[i - bpp] if i >= bpp else 0
                p = left + up - upleft
                pa, pb, pc = abs(p - left), abs(p - up), abs(p - upleft)
                pred = left if pa <= pb and pa <= pc else (up if pb <= pc else upleft)
                line[i] = (line[i] + pred) & 0xFF
        elif ftype != 0:
            raise AssertionError("unknown filter type")
        rows.append(bytes(line))
        prev = line
    return width, height, rows, color_type


class EncodeStructureTests(unittest.TestCase):
    def test_returns_square_bool_matrix_of_expected_size(self):
        samples = [
            ("A", "M", 1),
            ("HELLO WORLD", "M", 1),
            ("http://192.168.100.212:8080/?token=HXRwv8dj0ozttJQJHbVEP3bC9G2vz88o", "M", 5),
            ("a" * 106, "L", 5),
            ("a" * 122, "M", 7),
            ("a" * 271, "L", 10),
            ("a" * 213, "M", 10),
        ]
        for text, ecc, expected_version in samples:
            with self.subTest(length=len(text), ecc=ecc):
                matrix = encode(text, ecc)
                self.assertEqual(len(matrix), size_for_version(expected_version))
                for row in matrix:
                    self.assertEqual(len(row), len(matrix))
                    for module in row:
                        self.assertIsInstance(module, bool)

    def test_ecc_level_is_case_insensitive(self):
        self.assertEqual(encode("HELLO WORLD", "m"), encode("HELLO WORLD", "M"))
        self.assertEqual(encode("a" * 17, "l"), encode("a" * 17, "L"))

    def test_capacity_versions_and_boundaries(self):
        for ecc, capacities in CAPACITIES.items():
            for version, capacity in enumerate(capacities, start=1):
                with self.subTest(ecc=ecc, version=version, capacity=capacity):
                    matrix = encode("a" * capacity, ecc)
                    self.assertEqual(len(matrix), size_for_version(version))
                    if version < 10:
                        next_capacity = capacities[version]
                        bigger = encode("a" * (capacity + 1), ecc)
                        self.assertEqual(len(bigger), size_for_version(version + 1))
                        self.assertLessEqual(capacity + 1, next_capacity)
                    else:
                        with self.assertRaises(ValueError):
                            encode("a" * (capacity + 1), ecc)

    def test_utf8_bytes_count_toward_capacity(self):
        # 8 UTF-8 bytes: fits version 1-M.
        matrix = encode("café ht", "M")
        self.assertEqual(len(matrix), 21)
        # 13 two-byte characters = 26 UTF-8 bytes: exactly fills version 2-M.
        text = "é" * 13
        self.assertEqual(len(text.encode("utf-8")), 26)
        self.assertEqual(len(encode(text, "M")), 25)

    def test_unknown_ecc_level_raises(self):
        for ecc in ("H", "Q", "X", "", "MM", " "):
            with self.subTest(ecc=ecc):
                with self.assertRaises(ValueError):
                    encode("A", ecc)

    def test_over_capacity_raises(self):
        with self.assertRaises(ValueError):
            encode("a" * 272, "L")
        with self.assertRaises(ValueError):
            encode("a" * 214, "M")
        with self.assertRaises(ValueError):
            encode("a" * 5000, "M")

    def test_empty_string_encodes_as_version_one_m(self):
        matrix = encode("", "M")
        self.assertEqual(len(matrix), 21)

    def test_finder_patterns_and_separators(self):
        for text, ecc in (("A", "M"), ("a" * 60, "M"), ("a" * 150, "L"), ("a" * 271, "L")):
            with self.subTest(length=len(text), ecc=ecc):
                matrix = encode(text, ecc)
                n = len(matrix)
                for row_offset, col_offset in ((0, 0), (0, n - 7), (n - 7, 0)):
                    for r in range(7):
                        for c in range(7):
                            expected = FINDER[r][c] == "1"
                            self.assertEqual(
                                matrix[row_offset + r][col_offset + c], expected
                            )
                # White separators around each finder.
                self.assertTrue(all(not matrix[7][c] for c in range(8)))
                self.assertTrue(all(not matrix[r][7] for r in range(8)))
                self.assertTrue(all(not matrix[7][c] for c in range(n - 8, n)))
                self.assertTrue(all(not matrix[r][n - 8] for r in range(8)))
                self.assertTrue(all(not matrix[n - 8][c] for c in range(8)))
                self.assertTrue(all(not matrix[r][7] for r in range(n - 8, n)))

    def test_timing_patterns_alternate(self):
        for text, ecc in (("A", "M"), ("a" * 60, "M"), ("a" * 150, "L"), ("a" * 271, "L")):
            with self.subTest(length=len(text), ecc=ecc):
                matrix = encode(text, ecc)
                n = len(matrix)
                for i in range(8, n - 8):
                    expected = i % 2 == 0
                    self.assertEqual(matrix[6][i], expected)
                    self.assertEqual(matrix[i][6], expected)

    def test_dark_module(self):
        for text, ecc in (("A", "M"), ("a" * 60, "M"), ("a" * 150, "L")):
            with self.subTest(length=len(text), ecc=ecc):
                matrix = encode(text, ecc)
                n = len(matrix)
                self.assertTrue(matrix[n - 8][8])

    def test_alignment_pattern_versions_two_and_seven(self):
        # Version 2: single alignment pattern at (18, 18) on a 25x25 symbol.
        matrix = encode("a" * 26, "M")
        self.assertEqual(len(matrix), 25)
        for r in range(-2, 3):
            for c in range(-2, 3):
                dark = max(abs(r), abs(c)) != 1
                self.assertEqual(matrix[18 + r][18 + c], dark)
        # Version 7: 6 alignment patterns at centers {6, 22, 38} minus finder corners.
        matrix = encode("a" * 154, "L")
        self.assertEqual(len(matrix), 45)
        for center_r in (6, 22, 38):
            for center_c in (6, 22, 38):
                if (center_r == 6 and center_c in (6, 38)) or (
                    center_r == 38 and center_c == 6
                ):
                    continue
                for r in range(-2, 3):
                    for c in range(-2, 3):
                        dark = max(abs(r), abs(c)) != 1
                        self.assertEqual(
                            matrix[center_r + r][center_c + c], dark,
                            f"center=({center_r},{center_c}) offset=({r},{c})",
                        )


class ReferenceVectorTests(unittest.TestCase):
    URL = "http://192.168.100.212:8080/?token=HXRwv8dj0ozttJQJHbVEP3bC9G2vz88o"
    LONG_URL = "http://192.168.100.212:8080/?token=" + "a" * 115

    @staticmethod
    def digest(matrix):
        text = "/".join(
            "".join("1" if module else "0" for module in row) for row in matrix
        )
        return hashlib.sha256(text.encode("ascii")).hexdigest()

    def test_pinned_matrices_match_reference_sha256(self):
        self.assertEqual(len(self.LONG_URL), 150)
        vectors = [
            ("real URL at M (v5, mask 0)", self.URL, "M", 37,
             "c06ce9eabae82b12b7b888da0a2e79c31837470f86b606a43a49343809af6e6e"),
            ("HELLO WORLD at M (v1, mask 2)", "HELLO WORLD", "M", 21,
             "47513f388dd7705950eb7db71de989a6afceb61e952eb5f910c0252bf1cdf34a"),
            ("150-char URL at L (v7, mask 1)", self.LONG_URL, "L", 45,
             "dc5505dca6149a0818be83416e94ff97cec17719558d6e67094fa59ab2471776"),
            ("accented UTF-8 at M (v1, mask 3)", "café http://x", "M", 21,
             "5a4f2c790c230d049af8e8277d99e5a9ac6f0381eb6832a02fb5763843067b79"),
        ]
        for label, text, ecc, size, expected in vectors:
            with self.subTest(label):
                matrix = encode(text, ecc)
                self.assertEqual(len(matrix), size)
                self.assertEqual(self.digest(matrix), expected)


class PngTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.matrix = encode("HELLO WORLD", "M")

    def test_png_ihdr_dimensions(self):
        for scale, border in ((1, 4), (4, 2), (8, 4)):
            with self.subTest(scale=scale, border=border):
                n = len(self.matrix)
                expected = (n + 2 * border) * scale
                data = to_png(self.matrix, scale=scale, border=border)
                width, height, rows, _ = decode_png(data)
                self.assertEqual(width, expected)
                self.assertEqual(height, expected)
                self.assertEqual(len(rows), expected)

    def test_png_pixels_black_modules_white_background(self):
        scale, border = 4, 4
        data = to_png(self.matrix, scale=scale, border=border)
        width, height, rows, color_type = decode_png(data)
        bpp = 1 if color_type == 0 else 3

        def pixel(x, y):
            return rows[y][x * bpp : x * bpp + bpp]

        white = b"\xff" * bpp
        black = b"\x00" * bpp
        n = len(self.matrix)
        # Quiet zone corners are white.
        for x, y in ((0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)):
            self.assertEqual(pixel(x, y), white)
        # A module in the top-left finder pattern is dark.
        self.assertTrue(self.matrix[0][0])
        self.assertEqual(pixel(border * scale, border * scale), black)
        # A light module in the middle ring of the finder is white.
        self.assertFalse(self.matrix[1][1])
        self.assertEqual(
            pixel((border + 1) * scale, (border + 1) * scale), white
        )
        # Bottom-right last module is rendered inside the border.
        self.assertEqual(
            pixel(width - border * scale - 1, height - border * scale - 1),
            black if self.matrix[n - 1][n - 1] else white,
        )

    def test_png_default_scale_and_border(self):
        data = to_png(self.matrix)
        width, height, _, _ = decode_png(data)
        self.assertEqual(width, (len(self.matrix) + 8) * 8)
        self.assertEqual(height, width)

    def test_rejects_invalid_scale_and_border(self):
        for scale, border in ((0, 4), (-1, 4), (8, 0), (8, -3), (0, 0)):
            with self.subTest(scale=scale, border=border):
                with self.assertRaises(ValueError):
                    to_png(self.matrix, scale=scale, border=border)


if __name__ == "__main__":
    unittest.main()
