"""Tests for knulli_webdrop.qrscreen: URL, token, canvas, CLI and fallback.

Nothing here loads libSDL2: `show` is replaced in the CLI tests and only the
missing-library path is exercised.
"""

import contextlib
import io
import struct
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from knulli_webdrop import qrscreen

TITLE = "KNULLI WebDrop"
TOKEN = "AbC-_123"


class BuildUrlTests(unittest.TestCase):
    def test_ipv4(self):
        self.assertEqual(
            qrscreen.build_url("192.168.1.23", 8080, TOKEN),
            "http://192.168.1.23:8080/?token=AbC-_123",
        )

    def test_ipv6_is_bracketed(self):
        self.assertEqual(
            qrscreen.build_url("fe80::1", 8080, TOKEN),
            "http://[fe80::1]:8080/?token=AbC-_123",
        )

    def test_custom_port(self):
        self.assertEqual(
            qrscreen.build_url("10.0.0.2", 9999, "tok"),
            "http://10.0.0.2:9999/?token=tok",
        )


class LanIpTests(unittest.TestCase):
    def test_returns_the_route_address_and_closes_the_socket(self):
        sock = mock.Mock()
        sock.getsockname.return_value = ("192.168.1.23", 55555)
        with mock.patch.object(qrscreen.socket, "socket", return_value=sock) as factory:
            self.assertEqual(qrscreen.lan_ip(), "192.168.1.23")
        factory.assert_called_once_with(qrscreen.socket.AF_INET, qrscreen.socket.SOCK_DGRAM)
        sock.connect.assert_called_once_with(("8.8.8.8", 80))
        sock.close.assert_called_once_with()

    def test_falls_back_to_loopback_when_the_socket_fails(self):
        with mock.patch.object(qrscreen.socket, "socket", side_effect=OSError("no net")):
            self.assertEqual(qrscreen.lan_ip(), "127.0.0.1")

    def test_falls_back_to_loopback_when_the_route_fails(self):
        sock = mock.Mock()
        sock.connect.side_effect = OSError("no route")
        with mock.patch.object(qrscreen.socket, "socket", return_value=sock):
            self.assertEqual(qrscreen.lan_ip(), "127.0.0.1")
        sock.close.assert_called_once_with()


class ReadTokenTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = Path(tmp.name)

    def test_reads_and_strips_the_token(self):
        (self.state / "token").write_text(f"  {TOKEN}\n", encoding="utf-8")
        self.assertEqual(qrscreen.read_token(self.state), TOKEN)

    def test_missing_file(self):
        with self.assertRaises(ValueError) as caught:
            qrscreen.read_token(self.state)
        self.assertIn("token", str(caught.exception).lower())

    def test_non_utf8_file(self):
        (self.state / "token").write_bytes(b"\xff\xfe\x00bad")
        with self.assertRaises(ValueError) as caught:
            qrscreen.read_token(self.state)
        self.assertIn("token", str(caught.exception).lower())

    def test_empty_file(self):
        (self.state / "token").write_text(" \n", encoding="utf-8")
        with self.assertRaises(ValueError):
            qrscreen.read_token(self.state)


def _scan_canvas(buffer, width=640, height=480):
    """Colour statistics used by the canvas tests."""
    pixels = [tuple(buffer[i : i + 3]) for i in range(0, len(buffer), 3)]
    return pixels


class RenderCanvasTests(unittest.TestCase):
    def setUp(self):
        self.matrix = [
            [(row + col) % 2 == 0 for col in range(37)] for row in range(37)
        ]

    def test_size_and_background(self):
        buffer = qrscreen.render_canvas(self.matrix)
        self.assertIsInstance(buffer, bytearray)
        self.assertEqual(len(buffer), 640 * 480 * 3)
        self.assertEqual(tuple(buffer[0:3]), (26, 27, 38))

    def test_white_card_corners_module_size_and_dark_modules(self):
        buffer = qrscreen.render_canvas(self.matrix)
        width, height = 640, 480
        pixels = _scan_canvas(buffer, width, height)
        white = [
            (index % width, index // width)
            for index, pixel in enumerate(pixels)
            if pixel == (255, 255, 255)
        ]
        self.assertTrue(white, "the white card must be drawn")
        left = min(x for x, _ in white)
        right = max(x for x, _ in white)
        top = min(y for _, y in white)
        bottom = max(y for _, y in white)
        # A 37-module code plus a 4-module quiet zone needs 45 modules; on a
        # 640x480 screen that is 8 px per module, so a 360x360 card.
        self.assertEqual((right - left + 1, bottom - top + 1), (360, 360))
        for x, y in ((left, top), (right, top), (left, bottom), (right, bottom)):
            self.assertEqual(tuple(buffer[(y * width + x) * 3 : (y * width + x) * 3 + 3]),
                             (255, 255, 255))
        # The card is horizontally centred.
        self.assertEqual(left, width - 1 - right)
        # Dark QR modules exist inside the quiet zone.
        inner = [
            pixels[y * width + x]
            for y in range(top + 32, bottom - 32)
            for x in range(left + 32, right - 32)
        ]
        self.assertIn((0, 0, 0), inner)
        # Rows above the card hold the title; rows below hold the footer.
        above = any(
            pixels[y * width + x] != (26, 27, 38)
            for y in range(0, top)
            for x in range(width)
        )
        below = any(
            pixels[y * width + x] != (26, 27, 38)
            for y in range(bottom + 1, height)
            for x in range(width)
        )
        self.assertTrue(above, "the title must be drawn above the card")
        self.assertTrue(below, "the footer must be drawn below the card")

    def test_module_size_never_drops_below_one_pixel(self):
        huge = [[True] * 500 for _ in range(500)]
        buffer = qrscreen.render_canvas(huge)
        self.assertEqual(len(buffer), 640 * 480 * 3)

    def test_accepts_a_custom_canvas_size(self):
        buffer = qrscreen.render_canvas(self.matrix, width=320, height=240)
        self.assertEqual(len(buffer), 320 * 240 * 3)


class ShowTests(unittest.TestCase):
    def test_missing_sdl_returns_false_without_raising(self):
        with mock.patch.object(qrscreen, "_load_lib", side_effect=OSError("no SDL")):
            self.assertFalse(qrscreen.show([[True]]))


class MainTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.state = self.tmp / "state"
        self.state.mkdir()

    def write_token(self, token=TOKEN):
        (self.state / "token").write_text(token + "\n", encoding="utf-8")

    @staticmethod
    def run_main(argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = qrscreen.main(argv)
        return code, out.getvalue()

    def test_print_only_prints_two_lines_and_posts_the_message(self):
        self.write_token()
        with mock.patch.object(qrscreen, "lan_ip", return_value="192.168.1.23"), \
                mock.patch.object(qrscreen, "post_message", return_value=True) as post, \
                mock.patch.object(qrscreen, "show") as show:
            code, out = self.run_main([
                "--state-dir", str(self.state), "--port", "8080",
                "--es-api", "http://127.0.0.1:1234", "--print-only",
            ])
        self.assertEqual(code, 0)
        lines = out.splitlines()
        self.assertEqual(lines, [TITLE, "http://192.168.1.23:8080/?token=AbC-_123"])
        post.assert_called_once_with("http://127.0.0.1:1234", "\n".join(lines))
        show.assert_not_called()

    def test_falls_back_to_print_and_message_box_when_show_returns_false(self):
        self.write_token()
        fake_qr = mock.Mock()
        fake_qr.encode.return_value = [[True, False], [False, True]]
        with mock.patch.object(qrscreen, "lan_ip", return_value="192.168.1.23"), \
                mock.patch.object(qrscreen, "qr", fake_qr), \
                mock.patch.object(qrscreen, "show", return_value=False) as show, \
                mock.patch.object(qrscreen, "post_message", return_value=True) as post:
            code, out = self.run_main([
                "--state-dir", str(self.state), "--es-api", "http://127.0.0.1:1234",
            ])
        self.assertEqual(code, 0)
        lines = out.splitlines()
        self.assertEqual(lines, [TITLE, "http://192.168.1.23:8080/?token=AbC-_123"])
        fake_qr.encode.assert_called_once_with(lines[1])
        self.assertEqual(show.call_args[0][0], fake_qr.encode.return_value)
        self.assertIsNone(show.call_args[0][1])
        post.assert_called_once_with("http://127.0.0.1:1234", "\n".join(lines))

    def test_shown_screen_is_silent_and_does_not_post(self):
        self.write_token()
        fake_qr = mock.Mock()
        fake_qr.encode.return_value = [[True]]
        with mock.patch.object(qrscreen, "lan_ip", return_value="192.168.1.23"), \
                mock.patch.object(qrscreen, "qr", fake_qr), \
                mock.patch.object(qrscreen, "show", return_value=True) as show, \
                mock.patch.object(qrscreen, "post_message") as post:
            code, out = self.run_main([
                "--state-dir", str(self.state), "--seconds", "0.5",
            ])
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        show.assert_called_once_with(fake_qr.encode.return_value, 0.5)
        post.assert_not_called()

    def test_missing_token_prints_the_spanish_message_and_fails(self):
        with mock.patch.object(qrscreen, "post_message") as post, \
                mock.patch.object(qrscreen, "show") as show:
            code, out = self.run_main(["--state-dir", str(self.state)])
        self.assertEqual(code, 1)
        self.assertIn("token", out.lower())
        self.assertNotIn("http://", out)
        post.assert_not_called()
        show.assert_not_called()

    @unittest.skipUnless(qrscreen.qr is not None, "knulli_webdrop.qr is not present yet")
    def test_png_option_writes_a_png_and_prints_the_two_lines(self):
        self.write_token()
        target = self.tmp / "qr.png"
        url = "http://192.168.1.23:8080/?token=AbC-_123"
        with mock.patch.object(qrscreen, "lan_ip", return_value="192.168.1.23"), \
                mock.patch.object(qrscreen, "post_message") as post, \
                mock.patch.object(qrscreen, "show") as show:
            code, out = self.run_main([
                "--state-dir", str(self.state), "--png", str(target),
            ])
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines(), [TITLE, url])
        post.assert_not_called()
        show.assert_not_called()
        data = target.read_bytes()
        self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(data[12:16], b"IHDR")
        width, height = struct.unpack(">II", data[16:24])
        expected = (len(qrscreen.qr.encode(url)) + 2 * 4) * 8
        self.assertEqual((width, height), (expected, expected))


if __name__ == "__main__":
    unittest.main()
