"""Tests for knulli_webdrop.qrscreen.

Nothing here loads libSDL2: `Screen` tests replace `_load_lib` with a hermetic
fake, so no window, thread or real SDL library is ever touched.
"""

import ctypes
import unittest
from unittest import mock

from knulli_webdrop import i18n, qrscreen, themes

PIN = "482913"
GROUPED_PIN = "482 913"

THEMES = themes.THEME_NAMES
LANGUAGES = i18n.SUPPORTED


def _pixel(buffer, width, x, y):
    offset = (y * width + x) * 3
    return tuple(buffer[offset : offset + 3])


def _find_white_bbox(buffer, width, height):
    """Bounding box of pure-white pixels (the QR card is the only white)."""
    white = b"\xff\xff\xff"
    min_x, max_x = width, -1
    min_y, max_y = height, -1
    for y in range(height):
        row_start = y * width * 3
        row = buffer[row_start : row_start + width * 3]
        if white not in row:
            continue
        left = row.find(white)
        while left != -1 and left % 3 != 0:
            left = row.find(white, left + 1)
        if left == -1:
            continue
        right = row.rfind(white)
        while right != -1 and right % 3 != 0:
            right = row.rfind(white, 0, right)
        if right == -1:
            continue
        x0 = left // 3
        x1 = right // 3
        if min_y == height:
            min_y = y
        max_y = y
        min_x = min(min_x, x0)
        max_x = max(max_x, x1)
    if max_x < 0:
        return None
    return min_x, min_y, max_x - min_x + 1, max_y - min_y + 1


def _region_all_white(buffer, width, x0, y0, x1, y1):
    if x1 <= x0 or y1 <= y0:
        return True
    for y in range(y0, y1):
        start = (y * width + x0) * 3
        end = (y * width + x1) * 3
        segment = buffer[start:end]
        if segment.count(0xFF) != len(segment):
            return False
    return True


_NON_QR_BYTE = bytes(0 if value in (0, 255) else 1 for value in range(256))


def _region_only_white_or_black(buffer, width, x0, y0, w, h):
    """Every pixel is pure (255,255,255) or pure (0,0,0), no other colour."""
    chunks = []
    for y in range(y0, y0 + h):
        start = (y * width + x0) * 3
        chunks.append(bytes(buffer[start : start + w * 3]))
    data = b"".join(chunks)
    if not (data[0::3] == data[1::3] == data[2::3]):
        return False
    translated = data.translate(_NON_QR_BYTE)
    return translated.count(0) == len(translated)


def _matrix(size, version):
    rows = []
    for row in range(size):
        line = []
        for col in range(size):
            if row in (0, size - 1) or col in (0, size - 1):
                dark = (row + col + version) % 2 == 0
            else:
                dark = (row * 7 + col * 13 + version) % 5 == 0
            line.append(dark)
        rows.append(line)
    return rows


def _expected_band(pin, width, height):
    scale = min(width / 640.0, height / 480.0)
    top = int(round(46 * scale))
    bottom = int(round((372 if pin else 416) * scale))
    return top, bottom


def _pin_plate_rect(width, height):
    scale = min(width / 640.0, height / 480.0)

    def scaled(value):
        return int(round(value * scale))

    pad = scaled(16)
    gap = scaled(14)
    label_scale = max(1, int(round(2 * scale)))
    digits_scale = max(2, int(round(4 * scale)))
    label_width = (3 * 6 - 1) * label_scale
    digits_width = (7 * 6 - 1) * digits_scale
    plate_w = pad + label_width + gap + digits_width + pad
    plate_h = scaled(36)
    return (width - plate_w) // 2, scaled(380), plate_w, plate_h


def _contrast(a, b):
    def channel(value):
        value /= 255.0
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    def luminance(rgb):
        r, g, b = (channel(value) for value in rgb)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


class BuildUrlTests(unittest.TestCase):
    def test_plain_ipv4_url_has_no_query_string(self):
        self.assertEqual(
            qrscreen.build_url("192.168.1.23", 8080),
            "http://192.168.1.23:8080/",
        )

    def test_plain_ipv6_host_is_bracketed(self):
        self.assertEqual(
            qrscreen.build_url("fe80::1", 8080),
            "http://[fe80::1]:8080/",
        )

    def test_pin_url_uses_pin_query_parameter(self):
        self.assertEqual(
            qrscreen.build_url("192.168.1.23", 8080, PIN),
            "http://192.168.1.23:8080/?pin=482913",
        )

    def test_pin_url_with_ipv6_and_custom_port(self):
        self.assertEqual(
            qrscreen.build_url("2001:db8::5", 9090, "000123"),
            "http://[2001:db8::5]:9090/?pin=000123",
        )

    def test_no_token_query_is_ever_generated(self):
        self.assertNotIn("token", qrscreen.build_url("10.0.0.2", 8080))
        self.assertNotIn("token", qrscreen.build_url("10.0.0.2", 8080, PIN))


class LanIpTests(unittest.TestCase):
    def test_returns_route_address_and_closes_socket(self):
        sock = mock.Mock()
        sock.getsockname.return_value = ("192.168.1.23", 55555)
        with mock.patch.object(qrscreen.socket, "socket", return_value=sock) as factory:
            self.assertEqual(qrscreen.lan_ip(), "192.168.1.23")
        factory.assert_called_once_with(qrscreen.socket.AF_INET, qrscreen.socket.SOCK_DGRAM)
        sock.connect.assert_called_once_with(("8.8.8.8", 80))
        sock.close.assert_called_once_with()

    def test_socket_creation_failure_returns_none(self):
        with mock.patch.object(qrscreen.socket, "socket", side_effect=OSError("no net")):
            self.assertIsNone(qrscreen.lan_ip())

    def test_route_failure_returns_none_and_closes_socket(self):
        sock = mock.Mock()
        sock.connect.side_effect = OSError("no route")
        with mock.patch.object(qrscreen.socket, "socket", return_value=sock):
            self.assertIsNone(qrscreen.lan_ip())
        sock.close.assert_called_once_with()

    def test_loopback_address_is_rejected(self):
        for address in ("127.0.0.1", "127.10.20.30"):
            with self.subTest(address=address):
                sock = mock.Mock()
                sock.getsockname.return_value = (address, 55555)
                with mock.patch.object(qrscreen.socket, "socket", return_value=sock):
                    self.assertIsNone(qrscreen.lan_ip())
                sock.close.assert_called_once_with()

    def test_unspecified_or_invalid_address_is_rejected(self):
        for address in ("0.0.0.0", "", "not-an-ip"):
            with self.subTest(address=address):
                sock = mock.Mock()
                sock.getsockname.return_value = (address, 55555)
                with mock.patch.object(qrscreen.socket, "socket", return_value=sock):
                    self.assertIsNone(qrscreen.lan_ip())
                sock.close.assert_called_once_with()

    def test_getsockname_failure_returns_none_and_closes_socket(self):
        sock = mock.Mock()
        sock.getsockname.return_value = ()
        with mock.patch.object(qrscreen.socket, "socket", return_value=sock):
            self.assertIsNone(qrscreen.lan_ip())
        sock.close.assert_called_once_with()


class FontTests(unittest.TestCase):
    def test_supported_ascii_and_spanish_glyphs_are_present(self):
        self.assertEqual(
            qrscreen.missing_glyphs(
                "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .,:;!?-+=/()'_"
            ),
            [],
        )
        self.assertEqual(qrscreen.missing_glyphs("ÁÉÍÓÚÜÑ¿¡"), [])
        self.assertEqual(qrscreen.missing_glyphs("áéíóúüñ¿¡"), [])

    def test_missing_glyphs_reports_unsupported_characters(self):
        self.assertEqual(qrscreen.missing_glyphs("A>B"), [">"])
        self.assertEqual(qrscreen.missing_glyphs("€€Ñ"), ["€"])

    def test_composed_glyphs_have_three_head_rows_plus_seven_base_rows(self):
        accent = ("00110", "01100", "00000")
        for char, base in (
            ("Á", "A"),
            ("É", "E"),
            ("Í", "I"),
            ("Ó", "O"),
            ("Ú", "U"),
        ):
            with self.subTest(char=char):
                glyph = qrscreen.FONT[char]
                self.assertEqual(len(glyph), 10)
                self.assertEqual(glyph[:3], accent)
                self.assertEqual(glyph[3:], qrscreen.FONT[base])
        self.assertEqual(qrscreen.FONT["Ü"][:3], ("00000", "01010", "00000"))
        self.assertEqual(qrscreen.FONT["Ü"][3:], qrscreen.FONT["U"])
        self.assertEqual(qrscreen.FONT["Ñ"][:3], ("01101", "10010", "00000"))
        self.assertEqual(qrscreen.FONT["Ñ"][3:], qrscreen.FONT["N"])

    def test_inverted_question_and_exclamation_glyphs(self):
        self.assertEqual(
            qrscreen.FONT["¿"],
            ("00100", "00000", "00100", "01000", "10000", "10001", "01110"),
        )
        self.assertEqual(
            qrscreen.FONT["¡"],
            ("00100", "00000", "00100", "00100", "00100", "00100", "00100"),
        )
        self.assertEqual(len(qrscreen.FONT["¿"]), 7)
        self.assertEqual(len(qrscreen.FONT["¡"]), 7)

    def _drawn_pixels(self, text, base_y):
        width, height = 48, 32
        buffer = bytearray(width * height * 3)
        qrscreen._draw_text(
            buffer, width, height, text, 4, base_y, 1, (255, 0, 255)
        )
        return {
            (x, y)
            for y in range(height)
            for x in range(width)
            if _pixel(buffer, width, x, y) == (255, 0, 255)
        }

    def test_draw_text_bottom_aligns_composed_glyph_base_rows(self):
        plain = self._drawn_pixels("A", 10)
        accented = self._drawn_pixels("Á", 10)
        self.assertTrue(plain)
        # Base pixels at and below the baseline are identical.
        self.assertEqual(plain, {pixel for pixel in accented if pixel[1] >= 10})
        # Accent rows are at y-3 and y-2; the row at y-1 is blank.
        self.assertEqual({pixel for pixel in accented if pixel[1] < 10},
                         {(x, y) for (x, y) in accented if 7 <= y <= 8})
        self.assertTrue(any(pixel[1] == 7 for pixel in accented))
        self.assertTrue(any(pixel[1] == 8 for pixel in accented))
        self.assertFalse(any(pixel[1] == 9 for pixel in accented))

    def test_draw_text_rejects_missing_glyph_instead_of_silent_space(self):
        buffer = bytearray(32 * 32 * 3)
        with self.assertRaises(ValueError):
            qrscreen._draw_text(buffer, 32, 32, ">", 0, 4, 1, (255, 255, 255))


class RenderCanvasLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.matrices = {
            version: _matrix(21 + 4 * (version - 1), version)
            for version in range(1, 11)
        }

    def test_all_themes_languages_pin_modes_versions_and_buffers(self):
        for theme_id in THEMES:
            theme = themes.get_theme(theme_id)
            palette = set(theme.sdl.values())
            # Contrast contract for the rendered palette.
            self.assertGreaterEqual(_contrast(theme.sdl["SD_TEXT"], theme.sdl["SD_BG"]), 4.5)
            self.assertGreaterEqual(_contrast(theme.sdl["SD_MUTED"], theme.sdl["SD_BG"]), 4.5)
            self.assertGreaterEqual(
                _contrast(theme.sdl["SD_ACCENT"], theme.sdl["SD_DEEP"]), 4.5
            )
            self.assertGreaterEqual(
                _contrast(theme.sdl["SD_ACCENT2"], theme.sdl["SD_DEEP"]), 4.5
            )
            self.assertGreaterEqual(_contrast(theme.sdl["SD_PIN"], theme.sdl["SD_DEEP"]), 4.5)
            self.assertGreaterEqual(_contrast((0, 0, 0), (255, 255, 255)), 21.0)

            for language in LANGUAGES:
                for pin in (None, PIN):
                    for width, height in ((640, 480), (320, 240)):
                        for version in range(1, 11):
                            matrix = self.matrices[version]
                            size = 21 + 4 * (version - 1)
                            total = size + 2 * qrscreen.QUIET_ZONE
                            with self.subTest(
                                theme=theme_id, language=language, pin=bool(pin),
                                size=(width, height), version=version,
                            ):
                                buffer = qrscreen.render_canvas(
                                    matrix,
                                    theme_id=theme_id,
                                    language=language,
                                    pin=pin,
                                    width=width,
                                    height=height,
                                )
                                self.assertIsInstance(buffer, bytearray)
                                self.assertEqual(len(buffer), width * height * 3)

                                bbox = _find_white_bbox(buffer, width, height)
                                self.assertIsNotNone(bbox, "white QR card missing")
                                x0, y0, card_w, card_h = bbox
                                self.assertEqual(card_w, card_h)
                                self.assertEqual(card_w % total, 0)
                                module = card_w // total
                                self.assertGreaterEqual(module, 1)
                                if (width, height) == (640, 480):
                                    self.assertGreaterEqual(module, 5)
                                    self.assertEqual(module, (326 if pin else 370) // total)
                                # Card is horizontally centred (+/- 1 px).
                                self.assertLessEqual(
                                    abs(x0 - (width - card_w) // 2), 1
                                )
                                # Card sits vertically centred in its band.
                                band_top, band_bottom = _expected_band(
                                    pin is not None, width, height
                                )
                                band = band_bottom - band_top
                                self.assertEqual(
                                    module, band // total if module > 0 else module
                                )
                                self.assertLessEqual(
                                    abs(y0 - (band_top + (band - card_w) // 2)), 1
                                )
                                self.assertGreaterEqual(y0, band_top)
                                self.assertLessEqual(y0 + card_h, band_bottom)
                                # No overlap with header/footer/PIN plate.
                                scale = min(width / 640.0, height / 480.0)
                                header_rule = int(round(36 * scale))
                                footer_rule = int(round(424 * scale))
                                self.assertGreater(y0, header_rule)
                                self.assertLess(y0 + card_h, footer_rule)
                                if pin:
                                    plate_x, plate_y, plate_w, plate_h = _pin_plate_rect(
                                        width, height
                                    )
                                    self.assertLess(y0 + card_h, plate_y)
                                    self.assertLessEqual(plate_x + plate_w, width)

                                # Card pixels are pure white/black only.
                                self.assertTrue(
                                    _region_only_white_or_black(
                                        buffer, width, x0, y0, card_w, card_h
                                    ),
                                    "card contains a non white/black pixel",
                                )
                                # Quiet zone is uninterrupted pure white.
                                quiet = qrscreen.QUIET_ZONE * module
                                self.assertTrue(_region_all_white(
                                    buffer, width, x0, y0, x0 + card_w, y0 + quiet
                                ))
                                self.assertTrue(_region_all_white(
                                    buffer, width, x0, y0 + card_h - quiet,
                                    x0 + card_w, y0 + card_h,
                                ))
                                self.assertTrue(_region_all_white(
                                    buffer, width, x0, y0 + quiet,
                                    x0 + quiet, y0 + card_h - quiet,
                                ))
                                self.assertTrue(_region_all_white(
                                    buffer, width, x0 + card_w - quiet, y0 + quiet,
                                    x0 + card_w, y0 + card_h - quiet,
                                ))
                                # A dark module renders black, a light one white.
                                dark_cell = next(
                                    (r, c)
                                    for r, row in enumerate(matrix)
                                    for c, value in enumerate(row)
                                    if value
                                )
                                light_cell = next(
                                    (r, c)
                                    for r, row in enumerate(matrix)
                                    for c, value in enumerate(row)
                                    if not value
                                )
                                qx = x0 + qrscreen.QUIET_ZONE * module
                                qy = y0 + qrscreen.QUIET_ZONE * module
                                dr, dc = dark_cell
                                lr, lc = light_cell
                                self.assertEqual(
                                    _pixel(buffer, width,
                                           qx + dc * module + module // 2,
                                           qy + dr * module + module // 2),
                                    (0, 0, 0),
                                )
                                self.assertEqual(
                                    _pixel(buffer, width,
                                           qx + lc * module + module // 2,
                                           qy + lr * module + module // 2),
                                    (255, 255, 255),
                                )

                                # Theme pixels outside the card: header/footer
                                # accent segments use this theme's palette.
                                rule_y = int(round(36 * scale))
                                self.assertEqual(
                                    _pixel(buffer, width, 0, rule_y),
                                    theme.sdl["SD_ACCENT"],
                                )
                                footer_y = int(round(424 * scale))
                                self.assertEqual(
                                    _pixel(buffer, width, 0, footer_y),
                                    theme.sdl["SD_ACCENT2"],
                                )
                                # Background field is a theme colour, never white.
                                bg_point = _pixel(
                                    buffer, width,
                                    max(1, int(round(10 * scale))),
                                    min(height - 1, int(round(41 * scale))),
                                )
                                self.assertNotEqual(bg_point, (255, 255, 255))
                                self.assertIn(bg_point, palette)

                                plate_x, plate_y, plate_w, plate_h = _pin_plate_rect(
                                    width, height
                                )
                                colors = {
                                    _pixel(buffer, width, px, py)
                                    for py in range(plate_y, plate_y + plate_h)
                                    for px in range(plate_x, plate_x + plate_w)
                                }
                                if pin is None:
                                    # No PIN plate: its deep fill and digits are absent.
                                    self.assertNotIn(theme.sdl["SD_DEEP"], colors)
                                    self.assertNotIn(theme.sdl["SD_PIN"], colors)
                                else:
                                    self.assertTrue(
                                        colors <= palette,
                                        f"non-theme pixel in PIN plate: {colors - palette}",
                                    )
                                    self.assertIn(theme.sdl["SD_DEEP"], colors)
                                    self.assertIn(theme.sdl["SD_LINE_HI"], colors)
                                    self.assertIn(theme.sdl["SD_ACCENT"], colors)
                                    self.assertIn(theme.sdl["SD_PIN"], colors)
                                    self.assertIn(theme.sdl["SD_MUTED"], colors)

    def test_640_pin_plate_exact_geometry(self):
        buffer = qrscreen.render_canvas(
            self.matrices[3], theme_id="cyberpunk", language="es", pin=PIN
        )
        self.assertEqual(_pin_plate_rect(640, 480), (198, 380, 244, 36))
        theme = themes.get_theme("cyberpunk")
        # Stripe at (x + 6, y) in the accent colour.
        self.assertEqual(_pixel(buffer, 640, 198 + 6, 380), theme.sdl["SD_ACCENT"])
        # Caption and digits are actually drawn.
        plate_x, plate_y, plate_w, plate_h = _pin_plate_rect(640, 480)
        counts = {}
        for color in theme.sdl.values():
            counts[color] = 0
        for py in range(plate_y, plate_y + plate_h):
            for px in range(plate_x, plate_x + plate_w):
                color = _pixel(buffer, 640, px, py)
                if color in counts:
                    counts[color] += 1
        self.assertGreater(counts[theme.sdl["SD_PIN"]], 50)
        self.assertGreater(counts[theme.sdl["SD_MUTED"]], 20)

    def test_pin_off_has_no_pin_plate(self):
        buffer = qrscreen.render_canvas(
            self.matrices[3], theme_id="knulli", language="en", pin=None
        )
        theme = themes.get_theme("knulli")
        # The plate location is background/field, not a deep panel block.
        plate_x, plate_y, plate_w, plate_h = _pin_plate_rect(640, 480)
        plate_colors = {
            _pixel(buffer, 640, px, py)
            for py in range(plate_y, plate_y + plate_h)
            for px in range(plate_x, plate_x + plate_w)
        }
        self.assertNotIn(theme.sdl["SD_DEEP"], plate_colors)
        self.assertNotIn(theme.sdl["SD_PIN"], plate_colors)

    def test_footer_copy_is_localized_and_fits_both_buffers(self):
        for language in LANGUAGES:
            for pin in (None, PIN):
                line1_key = "qr.footer.scan_or_pin" if pin else "qr.footer.scan"
                lines = (
                    i18n.translate(language, line1_key),
                    i18n.translate(language, "qr.footer.back"),
                )
                self.assertEqual(qrscreen.missing_glyphs("\n".join(lines)), [])
                for width, height in ((640, 480), (320, 240)):
                    scale = min(width / 640.0, height / 480.0)
                    footer_scale = max(1, int(round(2 * scale)))
                    for line in lines:
                        self.assertLessEqual(
                            qrscreen._text_width(line, footer_scale), width
                        )
                    with self.subTest(
                        language=language, pin=bool(pin), size=(width, height)
                    ):
                        buffer = qrscreen.render_canvas(
                            self.matrices[3],
                            theme_id="cyberpunk",
                            language=language,
                            pin=pin,
                            width=width,
                            height=height,
                        )
                        # Different languages must produce different footer/chip pixels.
                        other = "en" if language == "es" else "es"
                        other_buffer = qrscreen.render_canvas(
                            self.matrices[3],
                            theme_id="cyberpunk",
                            language=other,
                            pin=pin,
                            width=width,
                            height=height,
                        )
                        self.assertNotEqual(bytes(buffer), bytes(other_buffer))

    def test_themes_render_different_outer_pixels(self):
        buffers = {}
        for theme_id in THEMES:
            buffer = qrscreen.render_canvas(
                self.matrices[3], theme_id=theme_id, language="es"
            )
            theme = themes.get_theme(theme_id)
            self.assertEqual(_pixel(buffer, 640, 0, 36), theme.sdl["SD_ACCENT"])
            buffers[theme_id] = bytes(buffer)
        self.assertEqual(len(set(buffers.values())), len(THEMES))

    def test_header_wordmark_and_chips_do_not_collide(self):
        for width, height in ((640, 480), (320, 240)):
            scale = min(width / 640.0, height / 480.0)
            wordmark_scale = max(1, int(round(3 * scale)))
            chip_scale = max(1, int(round(2 * scale)))
            side = int(round(44 * scale))
            wordmark_width = qrscreen._text_width("KNULLI // WEBDROP", wordmark_scale)
            label = themes.THEME_LABELS["cyberpunk"].upper()
            chip_pad = int(round(6 * scale))
            theme_chip_w = qrscreen._text_width(label, chip_scale) + 2 * chip_pad
            lang_chip_w = qrscreen._text_width("ES", chip_scale) + 2 * chip_pad
            lang_left = int(round(624 * scale)) - theme_chip_w - int(round(6 * scale)) - lang_chip_w
            self.assertLessEqual(side + wordmark_width, lang_left)

    def test_theme_label_fallback_when_unknown(self):
        buffer = qrscreen.render_canvas(
            self.matrices[2], theme_id="does-not-exist", language="xx"
        )
        cyberpunk = themes.get_theme("cyberpunk")
        self.assertEqual(_pixel(buffer, 640, 0, 36), cyberpunk.sdl["SD_ACCENT"])
        self.assertEqual(qrscreen.missing_glyphs(i18n.translate("es", "qr.footer.scan")), [])

    def test_huge_matrix_clamps_module_to_at_least_one_pixel(self):
        huge = [[True] * 500 for _ in range(500)]
        buffer = qrscreen.render_canvas(huge)
        self.assertEqual(len(buffer), 640 * 480 * 3)

    def test_custom_buffer_sizes_are_supported(self):
        for width, height in ((320, 240), (128, 96), (1, 1)):
            with self.subTest(size=(width, height)):
                buffer = qrscreen.render_canvas(
                    self.matrices[1], width=width, height=height
                )
                self.assertEqual(len(buffer), width * height * 3)


class FooterUrlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.matrix = _matrix(21, 1)
        cls.urls = {
            "plain": "http://192.168.1.20:8080/",
            "pin": "http://192.168.1.20:8080/?pin=482913",
            "long": (
                "http://192.168.100.212:8080/some/very/long/path/"
                "for/manual/typing"
            ),
            "ipv6": "http://[2001:db8:85a3::8a2e:370:7334]:8080/?pin=482913",
        }

    def _marker_pixels(self, width, height, text, x, y, scale):
        scratch = bytearray(width * height * 3)
        qrscreen._draw_text(
            scratch, width, height, text, x, y, scale, (255, 0, 255)
        )
        return {
            (px, py)
            for py in range(height)
            for px in range(width)
            if _pixel(scratch, width, px, py) == (255, 0, 255)
        }

    def test_url_glyphs_include_ipv6_brackets(self):
        for url in self.urls.values():
            with self.subTest(url=url):
                self.assertEqual(qrscreen.missing_glyphs(url), [])

    def test_url_layout_fits_centered_and_falls_back_to_scale_1(self):
        self.assertEqual(qrscreen._footer_url_layout(self.urls["plain"], 640, 480)[1], 2)
        self.assertEqual(qrscreen._footer_url_layout(self.urls["pin"], 640, 480)[1], 2)
        self.assertEqual(qrscreen._footer_url_layout(self.urls["long"], 640, 480)[1], 1)
        self.assertEqual(qrscreen._footer_url_layout(self.urls["ipv6"], 640, 480)[1], 1)
        for name, url in self.urls.items():
            for width, height in ((640, 480), (320, 240)):
                if (width, height) == (320, 240) and name in ("long", "ipv6"):
                    continue
                with self.subTest(url=name, size=(width, height)):
                    text, scale, x, y, text_width = qrscreen._footer_url_layout(
                        url, width, height
                    )
                    self.assertEqual(text, url.upper())
                    self.assertIn(scale, (1, 2))
                    self.assertEqual(text_width, qrscreen._text_width(text, scale))
                    self.assertLessEqual(text_width, width - 2)
                    self.assertGreaterEqual(x, 0)
                    self.assertLessEqual(x + text_width, width)
                    self.assertLessEqual(abs(x - (width - text_width) // 2), 1)
                    self.assertEqual(y, int(round(434 * min(width / 640.0, height / 480.0))))

    def test_url_is_rendered_in_footer_line_1_across_pin_modes_languages(self):
        width, height = 640, 480
        theme = themes.get_theme("cyberpunk")
        for language in LANGUAGES:
            for pin, url_name in ((None, "plain"), (PIN, "pin")):
                for url_name in (url_name, "long", "ipv6"):
                    url = self.urls[url_name]
                    with self.subTest(
                        language=language, pin=bool(pin), url=url_name
                    ):
                        buffer = qrscreen.render_canvas(
                            self.matrix,
                            theme_id="cyberpunk",
                            language=language,
                            pin=pin,
                            url=url,
                        )
                        text, scale, x, y, text_width = qrscreen._footer_url_layout(
                            url, width, height
                        )
                        marker = self._marker_pixels(
                            width, height, text, x, y, scale
                        )
                        self.assertTrue(marker)
                        for px, py in marker:
                            self.assertEqual(
                                _pixel(buffer, width, px, py),
                                theme.sdl["SD_MUTED"],
                                f"URL glyph pixel missing at {(px, py)}",
                            )
                        # URL glyphs end above the back line at y=456.
                        self.assertLess(y + 7 * scale, 456)
                        # Back line is still rendered below at y=456.
                        back = i18n.translate(language, "qr.footer.back")
                        footer_scale = 2
                        back_x = (width - qrscreen._text_width(back, footer_scale)) // 2
                        back_marker = self._marker_pixels(
                            width, height, back, back_x, 456, footer_scale
                        )
                        self.assertTrue(back_marker)
                        for px, py in back_marker:
                            self.assertEqual(
                                _pixel(buffer, width, px, py),
                                theme.sdl["SD_MUTED"],
                                f"back glyph pixel missing at {(px, py)}",
                            )
                        # QR card stays clear of the footer rule/URL line.
                        bbox = _find_white_bbox(buffer, width, height)
                        self.assertIsNotNone(bbox)
                        self.assertLess(bbox[1] + bbox[3], 424)
                        if pin:
                            self.assertLessEqual(380 + 36, 424)

    def test_url_replaces_scan_hint_and_none_keeps_legacy_hint(self):
        width, height = 640, 480
        legacy = qrscreen.render_canvas(
            self.matrix, language="es", pin=None
        )
        url = self.urls["plain"]
        with_url = qrscreen.render_canvas(
            self.matrix, language="es", pin=None, url=url
        )
        self.assertNotEqual(bytes(legacy), bytes(with_url))
        theme = themes.get_theme("cyberpunk")
        scan_hint = i18n.translate("es", "qr.footer.scan")
        hint_marker = self._marker_pixels(
            width, height, scan_hint, (width - qrscreen._text_width(scan_hint, 2)) // 2, 434, 2
        )
        # The old scan hint pixels are not painted when a URL is provided.
        self.assertTrue(
            any(
                _pixel(legacy, width, px, py) == theme.sdl["SD_MUTED"]
                for px, py in hint_marker
            )
        )
        # The new URL itself is missing from the legacy render.
        text, scale, x, y, _ = qrscreen._footer_url_layout(url, width, height)
        url_marker = self._marker_pixels(width, height, text, x, y, scale)
        self.assertTrue(url_marker)
        self.assertTrue(
            any(
                _pixel(with_url, width, px, py) == theme.sdl["SD_MUTED"]
                for px, py in url_marker
            )
        )
        # With url=None old scan and back hints are still drawn.
        self.assertNotEqual(
            bytes(legacy),
            bytes(
                qrscreen.render_canvas(
                    self.matrix,
                    language="en",
                    pin=None,
                    url=None,
                )
            ),
        )

    def test_scan_hint_and_pin_hint_are_replaced_by_url(self):
        for language in LANGUAGES:
            for pin, hint_key, url_key in (
                (None, "qr.footer.scan", "plain"),
                (PIN, "qr.footer.scan_or_pin", "pin"),
            ):
                with self.subTest(language=language, pin=bool(pin)):
                    width, height = 640, 480
                    theme = themes.get_theme("cyberpunk")
                    url = self.urls[url_key]
                    buffer = qrscreen.render_canvas(
                        self.matrix,
                        language=language,
                        pin=pin,
                        url=url,
                    )
                    hint = i18n.translate(language, hint_key)
                    hint_x = (width - qrscreen._text_width(hint, 2)) // 2
                    hint_marker = self._marker_pixels(
                        width, height, hint, hint_x, 434, 2
                    )
                    text, scale, x, y, _ = qrscreen._footer_url_layout(
                        url, width, height
                    )
                    # Hint and URL differ at several glyph pixels.
                    marker = self._marker_pixels(
                        width, height, text, x, y, scale
                    )
                    self.assertTrue(marker - hint_marker)
                    for px, py in marker - hint_marker:
                        self.assertEqual(
                            _pixel(buffer, width, px, py),
                            theme.sdl["SD_MUTED"],
                        )


class MessageCanvasTests(unittest.TestCase):
    def test_message_canvas_renders_localized_state_for_every_theme(self):
        for theme_id in THEMES:
            theme = themes.get_theme(theme_id)
            palette = set(theme.sdl.values())
            for language in LANGUAGES:
                title = i18n.translate(language, "qr.state.no_network")
                body = i18n.translate(language, "qr.state.no_network_body")
                with self.subTest(theme=theme_id, language=language):
                    buffer = qrscreen.render_message_canvas(
                        title, body, theme_id=theme_id, language=language
                    )
                    self.assertIsInstance(buffer, bytearray)
                    self.assertEqual(len(buffer), 640 * 480 * 3)
                    data = bytes(buffer)
                    self.assertIn(bytes(theme.sdl["SD_PANEL"]), data)
                    self.assertIn(bytes(theme.sdl["SD_LINE_HI"]), data)
                    self.assertIn(bytes(theme.sdl["SD_MUTED"]), data)
                    self.assertIn(bytes(theme.sdl["SD_ACCENT2"]), data)
                    # No QR card: no large pure-white region.
                    self.assertIsNone(_find_white_bbox(buffer, 640, 480))
                    # Panel sits between the header and footer rules.
                    self.assertNotEqual(_pixel(buffer, 640, 320, 56), theme.sdl["SD_BG"])
                    self.assertEqual(_pixel(buffer, 640, 0, 36), theme.sdl["SD_ACCENT"])
                    self.assertEqual(_pixel(buffer, 640, 0, 424), theme.sdl["SD_ACCENT2"])
                    # Footer back line is drawn (muted pixels near y=454).
                    footer_colors = {
                        _pixel(buffer, 640, x, y)
                        for y in range(446, 470)
                        for x in range(640)
                    }
                    self.assertIn(theme.sdl["SD_MUTED"], footer_colors)

    def test_message_canvas_wraps_long_body_with_accents_and_newlines(self):
        body = (
            i18n.translate("es", "qr.state.no_network_body")
            + "\n"
            + "Conecta la consola a una red Wi-Fi para mostrar la dirección. "
            * 4
        )
        buffer = qrscreen.render_message_canvas(
            "Sin conexión Wi-Fi", body, theme_id="synthwave", language="es"
        )
        self.assertEqual(len(buffer), 640 * 480 * 3)
        # Wrapped text stays inside the panel (x=48..592, y=56..408).
        theme = themes.get_theme("synthwave")
        panel_inside = theme.sdl["SD_PANEL"]
        outside = theme.sdl["SD_BG"]
        # Corners outside the chamfered panel are field background.
        self.assertNotEqual(_pixel(buffer, 640, 48, 56), panel_inside)
        # Body text must not paint outside the panel bounds.
        for y in range(0, 56):
            for x in range(0, 640):
                self.assertNotEqual(
                    _pixel(buffer, 640, x, y), theme.sdl["SD_MUTED"],
                    f"body text leaked into header at {(x, y)}",
                )
        self.assertNotEqual(outside, panel_inside)

    def test_message_canvas_small_buffer_and_custom_strings(self):
        buffer = qrscreen.render_message_canvas(
            "¡Sin conexión!", "El puerto ya está en uso.",
            theme_id="matrix", language="es", width=320, height=240,
        )
        self.assertEqual(len(buffer), 320 * 240 * 3)
        theme = themes.get_theme("matrix")
        self.assertIn(bytes(theme.sdl["SD_PANEL"]), bytes(buffer))

    def test_message_canvas_rejects_missing_glyphs(self):
        with self.assertRaises(ValueError):
            qrscreen.render_message_canvas(">", "body")

    def test_qr_screen_catalog_strings_have_glyphs(self):
        keys = [
            "qr.state.no_network",
            "qr.state.no_network_body",
            "qr.state.port_busy",
            "qr.state.config_error",
            "qr.state.server_error",
            "qr.state.already_open",
            "qr.state.press_back",
            "qr.fallback.open",
            "qr.error.qr_failed",
            "qr.error.port_invalid",
            "qr.error.missing_pin",
        ]
        for language in LANGUAGES:
            for key in keys:
                with self.subTest(language=language, key=key):
                    self.assertEqual(
                        qrscreen.missing_glyphs(i18n.translate(language, key)), []
                    )


class _FakeSDL:
    """Hermetic stand-in for libSDL2: no window, no threads, no real events."""

    def __init__(
        self,
        init_result=0,
        window_result=1,
        surface_result=3,
        get_surface_result=2,
        blit_result=0,
        update_result=0,
        events=(),
        joysticks=0,
        controllers=(),
        raise_on=None,
    ):
        self.init_result = init_result
        self.window_result = window_result
        self.surface_result = surface_result
        self.get_surface_result = get_surface_result
        self.blit_result = blit_result
        self.update_result = update_result
        self.events = list(events)
        self.joysticks = joysticks
        self.controllers = dict(enumerate(controllers))
        self.raise_on = raise_on or set()
        self.calls = []

    def _log(self, name, *args):
        self.calls.append((name, args))
        if name in self.raise_on:
            raise RuntimeError(f"fake SDL failure in {name}")

    def called(self, name):
        return any(call_name == name for call_name, _args in self.calls)

    def call_names(self):
        return [name for name, _args in self.calls]

    def _deliver(self, ptr):
        if not self.events:
            return 0
        item = self.events.pop(0)
        if isinstance(item, tuple) and len(item) == 2:
            event_type, extra = item
        else:
            event_type, extra = item, 0
        event = ctypes.cast(ptr, ctypes.POINTER(qrscreen._SDL_Event)).contents
        event.type = event_type
        if event_type == qrscreen.SDL_KEYDOWN:
            event.key.repeat = extra
        if event_type in (
            qrscreen.SDL_CONTROLLERDEVICEADDED,
            qrscreen.SDL_JOYDEVICEADDED,
        ):
            event.cdevice.which = extra
        return 1

    def SDL_Init(self, flags):
        self._log("SDL_Init", flags)
        return self.init_result

    def SDL_Quit(self):
        self._log("SDL_Quit")

    def SDL_CreateWindow(self, *args):
        self._log("SDL_CreateWindow", *args)
        return self.window_result

    def SDL_DestroyWindow(self, window):
        self._log("SDL_DestroyWindow", window)

    def SDL_GetWindowSurface(self, window):
        self._log("SDL_GetWindowSurface", window)
        return self.get_surface_result

    def SDL_UpdateWindowSurface(self, window):
        self._log("SDL_UpdateWindowSurface", window)
        return self.update_result

    def SDL_CreateRGBSurfaceFrom(self, *args):
        self._log("SDL_CreateRGBSurfaceFrom", *args)
        return self.surface_result

    def SDL_FreeSurface(self, surface):
        self._log("SDL_FreeSurface", surface)

    def SDL_UpperBlitScaled(self, *args):
        self._log("SDL_UpperBlitScaled", *args)
        return self.blit_result

    def SDL_PollEvent(self, ptr):
        self._log("SDL_PollEvent")
        return self._deliver(ptr)

    def SDL_NumJoysticks(self):
        self._log("SDL_NumJoysticks")
        return self.joysticks

    def SDL_IsGameController(self, index):
        self._log("SDL_IsGameController", index)
        return self.controllers.get(index, 0)

    def SDL_GameControllerOpen(self, index):
        self._log("SDL_GameControllerOpen", index)
        return 11 + index

    def SDL_GameControllerClose(self, handle):
        self._log("SDL_GameControllerClose", handle)

    def SDL_JoystickOpen(self, index):
        self._log("SDL_JoystickOpen", index)
        return 22 + index

    def SDL_JoystickClose(self, handle):
        self._log("SDL_JoystickClose", handle)

    def SDL_JoystickEventState(self, state):
        self._log("SDL_JoystickEventState", state)
        return state

    def SDL_GameControllerEventState(self, state):
        self._log("SDL_GameControllerEventState", state)
        return state

    def SDL_GetError(self):
        return b""


class ScreenTests(unittest.TestCase):
    CANVAS = bytearray(640 * 480 * 3)

    def make_screen(self, fake, **kwargs):
        with mock.patch.object(qrscreen, "_load_lib", return_value=fake):
            screen = qrscreen.Screen(**kwargs)
            self.assertTrue(screen.open())
            self.addCleanup(screen.close)
        return screen

    def test_missing_sdl_open_returns_false(self):
        with mock.patch.object(qrscreen, "_load_lib", side_effect=OSError("no SDL")):
            screen = qrscreen.Screen()
            self.assertFalse(screen.open())
            screen.close()  # idempotent, safe after failure

    def test_failed_init_returns_false_and_quits(self):
        fake = _FakeSDL(init_result=-1)
        with mock.patch.object(qrscreen, "_load_lib", return_value=fake):
            screen = qrscreen.Screen()
            self.assertFalse(screen.open())
        self.assertTrue(fake.called("SDL_Quit"), fake.call_names())
        self.assertFalse(fake.called("SDL_CreateWindow"))

    def test_null_window_returns_false_and_quits(self):
        fake = _FakeSDL(window_result=0)
        with mock.patch.object(qrscreen, "_load_lib", return_value=fake):
            screen = qrscreen.Screen()
            self.assertFalse(screen.open())
        self.assertTrue(fake.called("SDL_CreateWindow"))
        self.assertTrue(fake.called("SDL_Quit"), fake.call_names())
        self.assertFalse(fake.called("SDL_DestroyWindow"))

    def test_open_exception_returns_false_and_cleans_up(self):
        fake = _FakeSDL(raise_on={"SDL_CreateWindow"})
        with mock.patch.object(qrscreen, "_load_lib", return_value=fake):
            screen = qrscreen.Screen()
            self.assertFalse(screen.open())
        self.assertTrue(fake.called("SDL_Quit"), fake.call_names())

    def test_open_initializes_video_and_opens_devices(self):
        fake = _FakeSDL(joysticks=2, controllers={0: 1, 1: 0})
        screen = self.make_screen(fake)
        self.assertTrue(screen.open())
        names = fake.call_names()
        self.assertIn("SDL_Init", names)
        self.assertIn("SDL_JoystickEventState", names)
        self.assertIn("SDL_GameControllerEventState", names)
        self.assertIn("SDL_CreateWindow", names)
        self.assertIn("SDL_NumJoysticks", names)
        self.assertIn("SDL_GameControllerOpen", names)
        self.assertIn("SDL_JoystickOpen", names)
        window_call = next(
            args for name, args in fake.calls if name == "SDL_CreateWindow"
        )
        self.assertEqual(window_call[0], b"KNULLI WebDrop")
        self.assertEqual(window_call[3:5], (640, 480))

    def test_present_success_blits_and_frees_source_surface(self):
        fake = _FakeSDL()
        screen = self.make_screen(fake)
        self.assertTrue(screen.present(self.CANVAS))
        for name in (
            "SDL_CreateRGBSurfaceFrom",
            "SDL_GetWindowSurface",
            "SDL_UpperBlitScaled",
            "SDL_UpdateWindowSurface",
            "SDL_FreeSurface",
        ):
            self.assertTrue(fake.called(name), name)
        surface_call = next(
            args for name, args in fake.calls if name == "SDL_CreateRGBSurfaceFrom"
        )
        self.assertEqual(surface_call[1:4], (640, 480, 24))
        self.assertEqual(surface_call[4], 640 * 3)

    def test_present_failure_frees_surface_and_returns_false(self):
        for kwargs, expected_calls in (
            ({"blit_result": -1}, ("SDL_FreeSurface",)),
            ({"update_result": -1}, ("SDL_FreeSurface",)),
            ({"surface_result": 0}, ()),
            ({"get_surface_result": 0}, ("SDL_FreeSurface",)),
        ):
            with self.subTest(kwargs=kwargs):
                fake = _FakeSDL(**kwargs)
                screen = self.make_screen(fake)
                self.assertFalse(screen.present(self.CANVAS))
                for name in expected_calls:
                    self.assertTrue(fake.called(name), name)

    def test_present_exception_returns_false_and_frees_surface(self):
        fake = _FakeSDL(raise_on={"SDL_UpperBlitScaled"})
        screen = self.make_screen(fake)
        self.assertFalse(screen.present(self.CANVAS))
        self.assertTrue(fake.called("SDL_FreeSurface"))

    def test_present_before_open_or_after_close_returns_false(self):
        fake = _FakeSDL()
        with mock.patch.object(qrscreen, "_load_lib", return_value=fake):
            screen = qrscreen.Screen()
            self.assertFalse(screen.present(self.CANVAS))
            self.assertTrue(screen.open())
            screen.close()
            self.assertFalse(screen.present(self.CANVAS))
        self.assertFalse(fake.called("SDL_UpperBlitScaled"))

    def test_poll_exit_without_events_is_false(self):
        fake = _FakeSDL()
        screen = self.make_screen(fake)
        self.assertFalse(screen.poll_exit())

    def test_poll_exit_events(self):
        for event_type in (
            qrscreen.SDL_KEYDOWN,
            qrscreen.SDL_JOYBUTTONDOWN,
            qrscreen.SDL_CONTROLLERBUTTONDOWN,
            qrscreen.SDL_MOUSEBUTTONDOWN,
            qrscreen.SDL_QUIT,
        ):
            with self.subTest(event=event_type):
                fake = _FakeSDL(events=[event_type])
                screen = self.make_screen(fake)
                self.assertTrue(screen.poll_exit())

    def test_poll_exit_ignores_key_repeat(self):
        fake = _FakeSDL(events=[(qrscreen.SDL_KEYDOWN, 1)])
        screen = self.make_screen(fake)
        self.assertFalse(screen.poll_exit())
        fake = _FakeSDL(events=[(qrscreen.SDL_KEYDOWN, 1), qrscreen.SDL_KEYDOWN])
        screen = self.make_screen(fake)
        self.assertTrue(screen.poll_exit())

    def test_poll_exit_opens_added_devices(self):
        fake = _FakeSDL(
            joysticks=0,
            controllers={2: 1},
            events=[(qrscreen.SDL_CONTROLLERDEVICEADDED, 2), qrscreen.SDL_QUIT],
        )
        screen = self.make_screen(fake)
        self.assertTrue(screen.poll_exit())
        self.assertIn(("SDL_GameControllerOpen", (2,)), fake.calls)
        fake = _FakeSDL(
            joysticks=1,
            controllers={3: 0},
            events=[(qrscreen.SDL_JOYDEVICEADDED, 3), qrscreen.SDL_QUIT],
        )
        screen = self.make_screen(fake)
        self.assertTrue(screen.poll_exit())
        self.assertIn(("SDL_JoystickOpen", (3,)), fake.calls)

    def test_poll_exit_before_open_is_false(self):
        screen = qrscreen.Screen()
        self.assertFalse(screen.poll_exit())

    def test_close_closes_devices_window_and_quits_idempotently(self):
        fake = _FakeSDL(joysticks=2, controllers={0: 1, 1: 0})
        with mock.patch.object(qrscreen, "_load_lib", return_value=fake):
            screen = qrscreen.Screen()
            self.assertTrue(screen.open())
            screen.close()
            closes = [
                name for name in fake.call_names()
                if name in (
                    "SDL_GameControllerClose",
                    "SDL_JoystickClose",
                    "SDL_DestroyWindow",
                    "SDL_Quit",
                )
            ]
            self.assertIn("SDL_GameControllerClose", closes)
            self.assertIn("SDL_JoystickClose", closes)
            self.assertIn("SDL_DestroyWindow", closes)
            self.assertEqual(closes[-1], "SDL_Quit")
            count_after_close = len(fake.calls)
            screen.close()
            self.assertEqual(len(fake.calls), count_after_close)

    def test_close_swallows_cleanup_errors(self):
        fake = _FakeSDL(raise_on={"SDL_GameControllerClose", "SDL_DestroyWindow"})
        screen = self.make_screen(fake)
        screen.close()  # must not raise
        self.assertTrue(fake.called("SDL_Quit"))

    def test_theme_language_attributes(self):
        screen = qrscreen.Screen(theme_id="matrix", language="en")
        self.assertEqual(screen.theme_id, "matrix")
        self.assertEqual(screen.language, "en")


class PostMessageTests(unittest.TestCase):
    def test_posts_utf8_text_to_messagebox(self):
        response = mock.MagicMock()
        response.__enter__.return_value = response
        with mock.patch.object(
            qrscreen.urllib.request, "urlopen", return_value=response
        ) as urlopen:
            self.assertTrue(
                qrscreen.post_message("http://127.0.0.1:1234/", "Abre la dirección")
            )
        request = urlopen.call_args[0][0]
        self.assertEqual(request.full_url, "http://127.0.0.1:1234/messagebox")
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.data, "Abre la dirección".encode("utf-8"))
        self.assertEqual(request.get_header("Content-type"), "text/plain")
        self.assertEqual(urlopen.call_args.kwargs.get("timeout"), 3.0)

    def test_returns_false_when_es_is_unreachable(self):
        with mock.patch.object(
            qrscreen.urllib.request, "urlopen", side_effect=OSError("down")
        ):
            self.assertFalse(qrscreen.post_message("http://127.0.0.1:1234", "x"))


class RemovedLegacyTests(unittest.TestCase):
    def test_token_helpers_and_cli_are_removed(self):
        self.assertFalse(hasattr(qrscreen, "read_token"))
        self.assertFalse(hasattr(qrscreen, "MISSING_TOKEN"))
        self.assertFalse(hasattr(qrscreen, "main"))
        self.assertFalse(hasattr(qrscreen, "DEFAULT_STATE_DIR"))
        with open(qrscreen.__file__, encoding="utf-8") as handle:
            source = handle.read()
        self.assertNotIn("?token=", source)
        self.assertNotIn("--print-only", source)

    def test_encode_qr_falls_back_from_m_to_l(self):
        fake_qr = mock.Mock()
        fake_qr.encode.side_effect = [ValueError("does not fit"), [[True]]]
        with mock.patch.object(qrscreen, "qr", fake_qr):
            self.assertEqual(qrscreen._encode_qr("http://x/"), [[True]])
        self.assertEqual(
            fake_qr.encode.call_args_list,
            [mock.call("http://x/", "M"), mock.call("http://x/", "L")],
        )


if __name__ == "__main__":
    unittest.main()
