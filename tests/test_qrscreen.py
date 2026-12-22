"""Tests for knulli_webdrop.qrscreen: URL, token, canvas, CLI and fallback.

Nothing here loads libSDL2: `show` is replaced in the CLI tests and only the
missing-library path is exercised.
"""

import contextlib
import ctypes
import io
import signal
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


class _FakeSDL:
    """Hermetic stand-in for libSDL2: no window, no threads, no real events."""

    def __init__(self, init_result=0, window_result=1, events=()):
        self.init_result = init_result
        self.window_result = window_result
        self.events = list(events)
        self.calls = []

    def _log(self, name):
        self.calls.append(name)

    def called(self, name):
        return name in self.calls

    def _deliver(self, ptr):
        if not self.events:
            return 0
        item = self.events.pop(0)
        event_type, repeat = item if isinstance(item, tuple) else (item, 0)
        event = ctypes.cast(ptr, ctypes.POINTER(qrscreen._SDL_Event)).contents
        event.type = event_type
        if event_type == qrscreen.SDL_KEYDOWN:
            event.key.repeat = repeat
        return 1

    def SDL_Init(self, flags):
        self._log("SDL_Init")
        return self.init_result

    def SDL_Quit(self):
        self._log("SDL_Quit")

    def SDL_CreateWindow(self, *args):
        self._log("SDL_CreateWindow")
        return self.window_result

    def SDL_DestroyWindow(self, window):
        self._log("SDL_DestroyWindow")

    def SDL_GetWindowSurface(self, window):
        self._log("SDL_GetWindowSurface")
        return 2

    def SDL_UpdateWindowSurface(self, window):
        self._log("SDL_UpdateWindowSurface")
        return 0

    def SDL_CreateRGBSurfaceFrom(self, *args):
        self._log("SDL_CreateRGBSurfaceFrom")
        return 3

    def SDL_FreeSurface(self, surface):
        self._log("SDL_FreeSurface")

    def SDL_UpperBlitScaled(self, *args):
        self._log("SDL_UpperBlitScaled")
        return 0

    def SDL_WaitEventTimeout(self, ptr, timeout_ms):
        self._log("SDL_WaitEventTimeout")
        return self._deliver(ptr)

    def SDL_PollEvent(self, ptr):
        self._log("SDL_PollEvent")
        return self._deliver(ptr)

    def SDL_NumJoysticks(self):
        return 0

    def SDL_IsGameController(self, index):
        return 0

    def SDL_GameControllerOpen(self, index):
        self._log("SDL_GameControllerOpen")
        return 11

    def SDL_GameControllerClose(self, handle):
        self._log("SDL_GameControllerClose")

    def SDL_JoystickOpen(self, index):
        self._log("SDL_JoystickOpen")
        return 12

    def SDL_JoystickClose(self, handle):
        self._log("SDL_JoystickClose")

    def SDL_JoystickEventState(self, state):
        self._log("SDL_JoystickEventState")
        return state

    def SDL_GameControllerEventState(self, state):
        self._log("SDL_GameControllerEventState")
        return state

    def SDL_GetError(self):
        return b""


class ShowTests(unittest.TestCase):
    matrix = [[True, False], [False, True]]

    def show_with(self, fake, seconds=None):
        with mock.patch.object(qrscreen, "_load_lib", return_value=fake):
            return qrscreen.show(self.matrix, seconds)

    def assert_cleaned_up(self, fake):
        for call in ("SDL_FreeSurface", "SDL_DestroyWindow", "SDL_Quit"):
            self.assertTrue(fake.called(call), fake.calls)

    def test_missing_sdl_returns_false_without_raising(self):
        with mock.patch.object(qrscreen, "_load_lib", side_effect=OSError("no SDL")):
            self.assertFalse(qrscreen.show([[True]]))

    def test_keydown_closes_and_cleans_up(self):
        fake = _FakeSDL(events=[qrscreen.SDL_KEYDOWN])
        self.assertTrue(self.show_with(fake, seconds=5))
        self.assert_cleaned_up(fake)

    def test_joybuttondown_closes_and_cleans_up(self):
        fake = _FakeSDL(events=[qrscreen.SDL_JOYBUTTONDOWN])
        self.assertTrue(self.show_with(fake, seconds=5))
        self.assert_cleaned_up(fake)

    def test_controllerbuttondown_closes_and_cleans_up(self):
        fake = _FakeSDL(events=[qrscreen.SDL_CONTROLLERBUTTONDOWN])
        self.assertTrue(self.show_with(fake, seconds=5))
        self.assert_cleaned_up(fake)

    def test_keydown_repeat_is_ignored_until_timeout(self):
        fake = _FakeSDL(events=[(qrscreen.SDL_KEYDOWN, 1)])
        self.assertTrue(self.show_with(fake, seconds=0.02))
        self.assert_cleaned_up(fake)

    def test_timeout_without_events_returns_true_and_cleans_up(self):
        fake = _FakeSDL()
        self.assertTrue(self.show_with(fake, seconds=0.05))
        self.assertTrue(fake.called("SDL_WaitEventTimeout"))
        self.assert_cleaned_up(fake)

    def test_failed_init_returns_false_and_quits(self):
        fake = _FakeSDL(init_result=-1)
        self.assertFalse(self.show_with(fake))
        self.assertTrue(fake.called("SDL_Quit"), fake.calls)
        self.assertFalse(fake.called("SDL_CreateWindow"))

    def test_null_window_returns_false_and_quits(self):
        fake = _FakeSDL(window_result=0)
        self.assertFalse(self.show_with(fake))
        self.assertTrue(fake.called("SDL_CreateWindow"))
        self.assertTrue(fake.called("SDL_Quit"), fake.calls)
        self.assertFalse(fake.called("SDL_DestroyWindow"))

    def test_sigterm_handler_stops_the_loop_and_is_restored(self):
        fake = _FakeSDL()
        original = signal.getsignal(signal.SIGTERM)
        seen = {}

        def trigger(lib, controllers, joysticks, opened):
            handler = signal.getsignal(signal.SIGTERM)
            seen["handler"] = handler
            handler(signal.SIGTERM, None)

        with mock.patch.object(qrscreen, "_load_lib", return_value=fake), \
                mock.patch.object(qrscreen, "_open_devices", side_effect=trigger):
            self.assertTrue(qrscreen.show(self.matrix, seconds=5))
        self.assertIsNot(seen["handler"], original)
        self.assertIs(signal.getsignal(signal.SIGTERM), original)
        self.assertFalse(fake.called("SDL_WaitEventTimeout"))
        self.assert_cleaned_up(fake)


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
        fake_qr.encode.assert_called_once_with(lines[1], "M")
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
        expected = (len(qrscreen.qr.encode(url, "M")) + 2 * 4) * 8
        self.assertEqual((width, height), (expected, expected))

    def test_port_outside_the_valid_range_is_rejected(self):
        self.write_token()
        for port in ("0", "65536", "999999"):
            with self.subTest(port=port):
                with mock.patch.object(qrscreen, "lan_ip") as lan, \
                        mock.patch.object(qrscreen, "post_message") as post, \
                        mock.patch.object(qrscreen, "show") as show, \
                        mock.patch.object(qrscreen, "qr") as fake_qr:
                    code, out = self.run_main([
                        "--state-dir", str(self.state), "--port", port,
                    ])
                self.assertEqual(code, 1)
                self.assertIn("puerto", out.lower())
                self.assertNotIn("http://", out)
                lan.assert_not_called()
                post.assert_not_called()
                show.assert_not_called()
                fake_qr.encode.assert_not_called()

    def test_encoding_falls_back_from_ecc_m_to_l(self):
        self.write_token()
        url = "http://192.168.1.23:8080/?token=AbC-_123"
        matrix = [[True]]
        fake_qr = mock.Mock()
        fake_qr.encode.side_effect = [ValueError("does not fit"), matrix]
        with mock.patch.object(qrscreen, "lan_ip", return_value="192.168.1.23"), \
                mock.patch.object(qrscreen, "qr", fake_qr), \
                mock.patch.object(qrscreen, "show", return_value=True) as show, \
                mock.patch.object(qrscreen, "post_message") as post:
            code, out = self.run_main(["--state-dir", str(self.state)])
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(
            fake_qr.encode.call_args_list, [mock.call(url, "M"), mock.call(url, "L")]
        )
        show.assert_called_once_with(matrix, None)
        post.assert_not_called()

    def test_url_too_long_for_both_ecc_levels_fails(self):
        self.write_token()
        url = "http://192.168.1.23:8080/?token=AbC-_123"
        fake_qr = mock.Mock()
        fake_qr.encode.side_effect = ValueError("too long")
        with mock.patch.object(qrscreen, "lan_ip", return_value="192.168.1.23"), \
                mock.patch.object(qrscreen, "qr", fake_qr), \
                mock.patch.object(qrscreen, "show") as show, \
                mock.patch.object(qrscreen, "post_message") as post:
            code, out = self.run_main(["--state-dir", str(self.state)])
        self.assertEqual(code, 1)
        self.assertIn("código qr", out.lower())
        self.assertNotIn("http://", out)
        self.assertEqual(
            fake_qr.encode.call_args_list, [mock.call(url, "M"), mock.call(url, "L")]
        )
        show.assert_not_called()
        post.assert_not_called()

    def test_png_encoding_error_prints_the_spanish_error_and_fails(self):
        self.write_token()
        target = self.tmp / "qr.png"
        fake_qr = mock.Mock()
        fake_qr.encode.side_effect = ValueError("too long")
        with mock.patch.object(qrscreen, "lan_ip", return_value="192.168.1.23"), \
                mock.patch.object(qrscreen, "qr", fake_qr), \
                mock.patch.object(qrscreen, "post_message") as post, \
                mock.patch.object(qrscreen, "show") as show:
            code, out = self.run_main([
                "--state-dir", str(self.state), "--png", str(target),
            ])
        self.assertEqual(code, 1)
        self.assertIn("código qr", out.lower())
        self.assertNotIn("http://", out)
        self.assertFalse(target.exists())
        fake_qr.to_png.assert_not_called()
        post.assert_not_called()
        show.assert_not_called()


if __name__ == "__main__":
    unittest.main()
