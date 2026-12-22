"""Tests for the app CLI, startup helpers and development modes."""

import contextlib
import io
import json
import os
import socket
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from knulli_webdrop import __main__ as main_mod
from knulli_webdrop import i18n

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "es_systems.cfg"


def temp_dir(case):
    holder = tempfile.TemporaryDirectory(prefix="knulli-webdrop-main-")
    case.addCleanup(holder.cleanup)
    return Path(holder.name)


def write_fixture(root):
    roms = root / "roms"
    roms.mkdir(parents=True, exist_ok=True)
    cfg = root / "es_systems.cfg"
    cfg.write_text(
        FIXTURE.read_text(encoding="utf-8").replace("/userdata/roms", str(roms)),
        encoding="utf-8",
    )
    return roms, cfg


def free_port():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def write_config(state_dir, **changes):
    data = {
        "schema": 1,
        "port": 8080,
        "pin_enabled": False,
        "language": "es",
        "theme": "cyberpunk",
    }
    data.update(changes)
    (state_dir / "config.json").write_text(json.dumps(data), encoding="utf-8")
    return data


class ParseArgsTests(unittest.TestCase):
    def clean_env(self):
        patcher = mock.patch.dict(os.environ, {}, clear=False)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("KNULLI_WEBDROP_RUNTIME_DIR", None)
        os.environ.pop("KNULLI_WEBDROP_LOG", None)

    def test_defaults_headless(self):
        self.clean_env()
        args = main_mod.parse_args([])
        self.assertFalse(args.screen)
        self.assertFalse(args.check)
        self.assertFalse(args.print_only)
        self.assertIsNone(args.png)
        self.assertIsNone(args.seconds)
        self.assertIsNone(args.port)
        self.assertEqual(args.host, "0.0.0.0")
        self.assertEqual(args.roms_root, Path("/userdata/roms"))
        self.assertEqual(
            args.es_systems,
            Path("/usr/share/emulationstation/es_systems.cfg"),
        )
        self.assertEqual(
            args.user_es_dir,
            Path("/userdata/system/configs/emulationstation"),
        )
        self.assertEqual(
            args.state_dir,
            Path("/userdata/system/tools/knulli-webdrop"),
        )
        self.assertEqual(args.es_api, "http://127.0.0.1:1234")
        self.assertTrue(args.es_enabled)
        self.assertFalse(args.no_es)
        self.assertEqual(args.runtime_dir, Path("/var/run"))
        self.assertIsNone(args.log_file)

    def test_environment_defaults_runtime_and_log(self):
        self.clean_env()
        os.environ["KNULLI_WEBDROP_RUNTIME_DIR"] = "/tmp/kw-runtime"
        os.environ["KNULLI_WEBDROP_LOG"] = "/tmp/kw-log/app.log"
        args = main_mod.parse_args([])
        self.assertEqual(args.runtime_dir, Path("/tmp/kw-runtime"))
        self.assertEqual(args.log_file, Path("/tmp/kw-log/app.log"))

    def test_all_flags_parse(self):
        self.clean_env()
        args = main_mod.parse_args(
            [
                "--screen",
                "--check",
                "--print-only",
                "--png",
                "qr.png",
                "--seconds",
                "0.4",
                "--runtime-dir",
                "/run/kw",
                "--log-file",
                "/logs/kw.log",
                "--host",
                "127.0.0.1",
                "--port",
                "0",
                "--roms",
                "/roms",
                "--es-systems",
                "/cfg/es_systems.cfg",
                "--user-es-dir",
                "/cfg/user",
                "--state-dir",
                "/state",
                "--es-api",
                "http://127.0.0.1:9999",
                "--no-es",
            ]
        )
        self.assertTrue(args.screen)
        self.assertTrue(args.check)
        self.assertTrue(args.print_only)
        self.assertEqual(args.png, Path("qr.png"))
        self.assertAlmostEqual(args.seconds, 0.4)
        self.assertEqual(args.runtime_dir, Path("/run/kw"))
        self.assertEqual(args.log_file, Path("/logs/kw.log"))
        self.assertEqual(args.host, "127.0.0.1")
        self.assertEqual(args.port, 0)
        self.assertEqual(args.roms_root, Path("/roms"))
        self.assertEqual(args.es_systems, Path("/cfg/es_systems.cfg"))
        self.assertEqual(args.user_es_dir, Path("/cfg/user"))
        self.assertEqual(args.state_dir, Path("/state"))
        self.assertEqual(args.es_api, "http://127.0.0.1:9999")
        self.assertFalse(args.es_enabled)
        self.assertTrue(args.no_es)

    def test_screen_and_headless_are_mutually_exclusive(self):
        self.clean_env()
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as caught:
                main_mod.parse_args(["--screen", "--headless"])
        self.assertEqual(caught.exception.code, 2)
        with contextlib.redirect_stderr(io.StringIO()):
            args = main_mod.parse_args(["--headless"])
        self.assertFalse(args.screen)

    def test_screen_defaults_to_screen_log_and_env_overrides(self):
        self.clean_env()
        args = main_mod.parse_args(["--screen"])
        self.assertEqual(
            args.log_file,
            Path("/userdata/system/logs/knulli-webdrop.log"),
        )
        os.environ["KNULLI_WEBDROP_LOG"] = "/tmp/env.log"
        args = main_mod.parse_args(["--screen"])
        self.assertEqual(args.log_file, Path("/tmp/env.log"))


class DisplayHostTests(unittest.TestCase):
    def test_explicit_host_is_used_as_is(self):
        self.assertEqual(main_mod.display_host("127.0.0.1"), "127.0.0.1")
        self.assertEqual(main_mod.display_host("192.168.1.9"), "192.168.1.9")

    def test_wildcard_host_picks_route_address_and_closes_socket(self):
        sock = mock.Mock()
        sock.getsockname.return_value = ("192.168.1.44", 5555)
        with mock.patch.object(
            main_mod.socket, "socket", return_value=sock
        ) as factory:
            self.assertEqual(main_mod.display_host("0.0.0.0"), "192.168.1.44")
        sock.connect.assert_called_once_with(("8.8.8.8", 80))
        sock.close.assert_called_once_with()
        self.assertIsNotNone(factory)

    def test_wildcard_host_falls_back_to_loopback(self):
        with mock.patch.object(
            main_mod.socket, "socket", side_effect=OSError("no route")
        ):
            self.assertEqual(main_mod.display_host("0.0.0.0"), "127.0.0.1")
            self.assertEqual(main_mod.display_host("::"), "127.0.0.1")
            self.assertEqual(main_mod.display_host(""), "127.0.0.1")


class LegacyTokenTests(unittest.TestCase):
    def test_removes_legacy_token_without_logging_its_content(self):
        state = temp_dir(self)
        token = state / "token"
        token.write_text("SUPER-SECRET-TOKEN-VALUE\n", encoding="utf-8")
        logged = []
        self.assertTrue(main_mod.remove_legacy_token(state, log=logged.append))
        self.assertFalse(token.exists())
        self.assertEqual(len(logged), 1)
        self.assertIn("token", logged[0].lower())
        self.assertIn("removed", logged[0].lower())
        self.assertNotIn("SUPER-SECRET-TOKEN-VALUE", logged[0])

    def test_missing_token_is_ignored_silently(self):
        state = temp_dir(self)
        logged = []
        self.assertFalse(main_mod.remove_legacy_token(state, log=logged.append))
        self.assertEqual(logged, [])

    def test_non_utf8_token_is_removed_without_reading(self):
        state = temp_dir(self)
        token = state / "token"
        token.write_bytes(b"\xff\xfe\x00OLD-SECRET\x80")
        logged = []
        self.assertTrue(main_mod.remove_legacy_token(state, log=logged.append))
        self.assertFalse(token.exists())
        self.assertEqual(len(logged), 1)
        self.assertNotIn("OLD-SECRET", logged[0])

    def test_permission_error_is_ignored_and_logged_once(self):
        state = temp_dir(self)
        token = state / "token"
        token.write_text("OLD-SECRET\n", encoding="utf-8")
        logged = []
        with mock.patch.object(
            main_mod.os, "unlink", side_effect=PermissionError("denied")
        ):
            self.assertFalse(main_mod.remove_legacy_token(state, log=logged.append))
        self.assertTrue(token.exists())
        self.assertEqual(len(logged), 1)
        self.assertNotIn("OLD-SECRET", logged[0])

    def test_directory_or_symlink_named_token_is_left_alone(self):
        state = temp_dir(self)
        (state / "token").mkdir()
        logged = []
        self.assertFalse(main_mod.remove_legacy_token(state, log=logged.append))
        self.assertTrue((state / "token").is_dir())
        self.assertEqual(logged, [])

        other = temp_dir(self)
        outside = other / "outside"
        outside.write_text("x", encoding="utf-8")
        (other / "token").symlink_to(outside)
        self.assertFalse(main_mod.remove_legacy_token(other, log=logged.append))
        self.assertTrue((other / "token").is_symlink())
        self.assertTrue(outside.exists())
        self.assertEqual(logged, [])

    def test_load_or_create_token_is_gone(self):
        self.assertFalse(hasattr(main_mod, "load_or_create_token"))
        source = Path(main_mod.__file__).read_text(encoding="utf-8")
        self.assertNotIn("?token=", source)
        self.assertNotIn("load_or_create_token", source)


class EventLogTests(unittest.TestCase):
    def test_truncates_large_log_at_start_and_timestamps_lines(self):
        root = temp_dir(self)
        path = root / "logs" / "app.log"
        path.parent.mkdir(parents=True)
        path.write_text("OLD-MARKER\n" * 30000, encoding="utf-8")
        self.assertGreater(path.stat().st_size, main_mod.MAX_LOG_BYTES)
        log = main_mod.EventLog.open(path)
        try:
            log.event("hello lifecycle")
        finally:
            log.close()
        data = path.read_text(encoding="utf-8")
        self.assertNotIn("OLD-MARKER", data)
        self.assertIn("hello lifecycle", data)
        self.assertLess(path.stat().st_size, main_mod.MAX_LOG_BYTES)
        first = data.splitlines()[0]
        self.assertRegex(first, r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} ")

    def test_redacts_pin_token_and_cookies(self):
        root = temp_dir(self)
        path = root / "app.log"
        log = main_mod.EventLog.open(path)
        try:
            log.event(
                "open http://x/?pin=482913&x=1 old http://x/?token=abc123 "
                "cookie kw_session=sesstokenvalue; kw_token=tokvalue"
            )
        finally:
            log.close()
        data = path.read_text(encoding="utf-8")
        for secret in ("482913", "abc123", "sesstokenvalue", "tokvalue"):
            self.assertNotIn(secret, data)
        self.assertIn("pin=***", data)
        self.assertIn("token=***", data)


class PrintOnlyTests(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir(self)
        self.state = self.root / "state"
        self.state.mkdir()

    def run_main(self, argv, lan_ip=None):
        out = io.StringIO()
        err = io.StringIO()
        with mock.patch.object(
            main_mod.qrscreen, "lan_ip", return_value=lan_ip
        ), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main_mod.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_print_only_pin_off_prints_localized_lines_and_no_messagebox(self):
        argv = [
            "--print-only",
            "--state-dir",
            str(self.state),
            "--host",
            "127.0.0.1",
            "--no-es",
        ]
        with mock.patch.object(main_mod.qrscreen, "post_message") as post:
            code, out, err = self.run_main(argv)
        self.assertEqual(code, 0)
        self.assertEqual(
            out.splitlines(),
            [
                "KNULLI WebDrop",
                "Abre esta dirección en tu teléfono:",
                "http://127.0.0.1:8080/",
            ],
        )
        self.assertEqual(err, "")
        post.assert_not_called()
        self.assertFalse((self.root / "runtime").exists())

    def test_print_only_pin_on_keeps_leading_zeros_and_posts_same_text(self):
        write_config(self.state, pin_enabled=True, port=9123)
        argv = [
            "--print-only",
            "--state-dir",
            str(self.state),
            "--host",
            "127.0.0.1",
            "--es-api",
            "http://es.test:1234",
        ]
        with mock.patch(
            "knulli_webdrop.auth.secrets.randbelow", return_value=7
        ), mock.patch.object(
            main_mod.qrscreen, "post_message", return_value=True
        ) as post:
            code, out, err = self.run_main(argv, lan_ip="192.168.1.70")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        expected = [
            "KNULLI WebDrop",
            "Abre esta dirección en tu teléfono:",
            "PIN 000 007",
            "http://192.168.1.70:9123/?pin=000007",
        ]
        self.assertEqual(out.splitlines(), expected)
        post.assert_called_once_with("http://es.test:1234", "\n".join(expected))

    def test_print_only_english_uses_lan_ip(self):
        write_config(self.state, language="en", port=9090)
        argv = [
            "--print-only",
            "--state-dir",
            str(self.state),
            "--host",
            "0.0.0.0",
            "--no-es",
        ]
        code, out, err = self.run_main(argv, lan_ip="192.168.1.90")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(
            out.splitlines(),
            [
                "KNULLI WebDrop",
                "Open this address on your phone:",
                "http://192.168.1.90:9090/",
            ],
        )

    def test_print_only_port_invalid_is_localized(self):
        argv = [
            "--print-only",
            "--port",
            "0",
            "--state-dir",
            str(self.state),
            "--no-es",
        ]
        code, out, err = self.run_main(argv)
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn(
            i18n.translate("es", "qr.error.port_invalid"), err
        )

        write_config(self.state, language="en")
        code, out, err = self.run_main(argv)
        self.assertEqual(code, 1)
        self.assertIn(i18n.translate("en", "qr.error.port_invalid"), err)

    def test_png_writes_png_and_prints_same_lines_without_server(self):
        png = self.root / "qr.png"
        runtime = self.root / "runtime"
        argv = [
            "--png",
            str(png),
            "--state-dir",
            str(self.state),
            "--runtime-dir",
            str(runtime),
            "--host",
            "127.0.0.1",
            "--no-es",
        ]
        code, out, err = self.run_main(argv)
        self.assertEqual(code, 0, err)
        self.assertEqual(err, "")
        self.assertTrue(png.is_file())
        data = png.read_bytes()
        self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(
            out.splitlines(),
            [
                "KNULLI WebDrop",
                "Abre esta dirección en tu teléfono:",
                "http://127.0.0.1:8080/",
            ],
        )
        self.assertFalse((runtime / "knulliwebdrop.lock").exists())
        self.assertFalse((runtime / "knulliwebdrop.pid").exists())

    def test_png_falls_back_from_m_to_l(self):
        png = self.root / "qr.png"
        matrix = [[True, False], [False, True]]
        argv = [
            "--png",
            str(png),
            "--state-dir",
            str(self.state),
            "--host",
            "127.0.0.1",
            "--no-es",
        ]
        with mock.patch.object(
            main_mod.qr,
            "encode",
            side_effect=[ValueError("too long"), matrix],
        ) as encode:
            code, out, err = self.run_main(argv)
        self.assertEqual(code, 0, err)
        self.assertTrue(png.is_file())
        self.assertEqual(
            encode.call_args_list,
            [
                mock.call("http://127.0.0.1:8080/", "M"),
                mock.call("http://127.0.0.1:8080/", "L"),
            ],
        )

    def test_qr_encoding_error_is_localized(self):
        argv = [
            "--print-only",
            "--state-dir",
            str(self.state),
            "--host",
            "127.0.0.1",
            "--no-es",
        ]
        with mock.patch.object(
            main_mod.qr, "encode", side_effect=ValueError("does not fit")
        ):
            code, out, err = self.run_main(argv)
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn(i18n.translate("es", "qr.error.qr_failed"), err)

        png = self.root / "qr.png"
        with mock.patch.object(
            main_mod.qr, "encode", side_effect=ValueError("does not fit")
        ):
            code, out, err = self.run_main(
                [
                    "--png",
                    str(png),
                    "--state-dir",
                    str(self.state),
                    "--host",
                    "127.0.0.1",
                    "--no-es",
                ]
            )
        self.assertEqual(code, 1)
        self.assertFalse(png.exists())
        self.assertIn(i18n.translate("es", "qr.error.qr_failed"), err)

    def test_png_write_error_is_localized(self):
        directory = self.root / "not-a-file"
        directory.mkdir()
        argv = [
            "--png",
            str(directory),
            "--state-dir",
            str(self.state),
            "--host",
            "127.0.0.1",
            "--no-es",
        ]
        code, out, err = self.run_main(argv)
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn(
            "No se pudo escribir el PNG", err
        )

    def test_config_error_prints_error_and_keeps_file(self):
        path = self.state / "config.json"
        path.write_text("{not json", encoding="utf-8")
        code, out, err = self.run_main(
            [
                "--print-only",
                "--state-dir",
                str(self.state),
                "--no-es",
            ]
        )
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("config.json", err)
        self.assertEqual(path.read_text(encoding="utf-8"), "{not json")


class CheckTests(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir(self)
        self.roms, self.cfg = write_fixture(self.root)
        self.state = self.root / "state"
        self.state.mkdir()
        self.runtime = self.root / "runtime"

    def run_check(self, extra=()):
        argv = [
            "--check",
            "--state-dir",
            str(self.state),
            "--roms",
            str(self.roms),
            "--es-systems",
            str(self.cfg),
            "--runtime-dir",
            str(self.runtime),
            "--host",
            "127.0.0.1",
            "--no-es",
            *extra,
        ]
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main_mod.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_check_success_prints_url_and_does_not_mutate_state(self):
        port = free_port()
        write_config(self.state, port=port)
        staging = self.state / "staging"
        staging.mkdir()
        stale = staging / "stale.part"
        stale.write_text("x", encoding="utf-8")
        token = self.state / "token"
        token.write_text("OLD", encoding="utf-8")

        code, out, err = self.run_check()
        self.assertEqual(code, 0, err)
        self.assertEqual(err, "")
        self.assertEqual(out.strip(), f"http://127.0.0.1:{port}/")
        self.assertTrue(stale.exists())
        self.assertTrue(token.exists())
        self.assertFalse((self.runtime / "knulliwebdrop.lock").exists())
        self.assertFalse((self.runtime / "knulliwebdrop.pid").exists())

    def test_check_busy_port_fails_with_one_line(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("127.0.0.1", 0))
        sock.listen(1)
        self.addCleanup(sock.close)
        port = sock.getsockname()[1]
        write_config(self.state, port=port)

        code, out, err = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        lines = err.strip().splitlines()
        self.assertEqual(len(lines), 1, err)
        self.assertIn(str(port), lines[0])
        self.assertIn("use", lines[0].lower())

    def test_check_config_error_fails_with_one_line_and_keeps_file(self):
        path = self.state / "config.json"
        path.write_text("[1, 2, 3]", encoding="utf-8")
        code, out, err = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        lines = err.strip().splitlines()
        self.assertEqual(len(lines), 1, err)
        self.assertIn("config.json", lines[0])
        self.assertEqual(path.read_text(encoding="utf-8"), "[1, 2, 3]")

    def test_check_reports_already_open_when_lock_is_held(self):
        port = free_port()
        write_config(self.state, port=port)
        lock = main_mod.InstanceLock(self.runtime)
        lock.acquire()
        self.addCleanup(lock.release)
        code, out, err = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(len(err.strip().splitlines()), 1, err)
        self.assertIn("already open", err.lower())

    def test_check_missing_table_fails_with_one_line(self):
        write_config(self.state, port=free_port())
        argv = [
            "--check",
            "--state-dir",
            str(self.state),
            "--roms",
            str(self.roms),
            "--es-systems",
            str(self.root / "missing.cfg"),
            "--runtime-dir",
            str(self.runtime),
            "--host",
            "127.0.0.1",
            "--no-es",
        ]
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main_mod.main(argv)
        self.assertEqual(code, 1)
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(len(err.getvalue().strip().splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
