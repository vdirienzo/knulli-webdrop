"""Lifecycle tests: real headless/check subprocesses and fake-SDL screen mode."""

import contextlib
import io
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from knulli_webdrop import __main__ as main_mod
from knulli_webdrop import i18n, qrscreen

REPO = Path(__file__).resolve().parent.parent
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "es_systems.cfg"
FAKE_MATRIX = [[True, False], [False, True]]


def free_port():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def port_is_free(port):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        sock.close()


def get_healthz(port, timeout=1.0):
    with urllib.request.urlopen(
        f"http://127.0.0.1:{port}/healthz", timeout=timeout
    ) as response:
        return response.status, json.loads(response.read().decode("utf-8"))


def wait_healthz(port, deadline=2.0):
    end = time.monotonic() + deadline
    last = None
    while time.monotonic() < end:
        try:
            return get_healthz(port, timeout=0.4)
        except Exception as exc:  # noqa: BLE001 - retry until deadline
            last = exc
            time.sleep(0.03)
    raise AssertionError(f"healthz never answered on {port}: {last!r}")


class AppEnv:
    def __init__(self, case, config=None, port=None):
        holder = tempfile.TemporaryDirectory(prefix="knulli-webdrop-life-")
        case.addCleanup(holder.cleanup)
        self.root = Path(holder.name)
        self.roms = self.root / "roms"
        self.roms.mkdir()
        self.state = self.root / "state"
        self.state.mkdir()
        self.runtime = self.root / "runtime"
        self.log = self.root / "app.log"
        self.es_systems = self.root / "es_systems.cfg"
        self.es_systems.write_text(
            FIXTURE.read_text(encoding="utf-8").replace(
                "/userdata/roms", str(self.roms)
            ),
            encoding="utf-8",
        )
        self.port = free_port() if port is None else port
        if config is not None:
            self.write_config(**config)

    def write_config(self, **changes):
        data = {
            "schema": 1,
            "port": self.port,
            "pin_enabled": False,
            "language": "es",
            "theme": "cyberpunk",
        }
        data.update(changes)
        (self.state / "config.json").write_text(
            json.dumps(data), encoding="utf-8"
        )
        return data

    def env(self):
        env = dict(os.environ)
        env.pop("KNULLI_WEBDROP_RUNTIME_DIR", None)
        env.pop("KNULLI_WEBDROP_LOG", None)
        env["PYTHONUNBUFFERED"] = "1"
        env["PYTHONPYCACHEPREFIX"] = str(self.root / "pycache")
        return env

    def app_args(self, extra=(), no_es=True):
        args = [
            "--host",
            "127.0.0.1",
            "--port",
            str(self.port),
            "--roms",
            str(self.roms),
            "--es-systems",
            str(self.es_systems),
            "--state-dir",
            str(self.state),
            "--runtime-dir",
            str(self.runtime),
            "--log-file",
            str(self.log),
        ]
        if no_es:
            args.append("--no-es")
        else:
            args.extend(["--es-api", "http://es.invalid:1234"])
        args.extend(extra)
        return args

    def screen_argv(self, extra=(), no_es=True):
        return ["--screen", *self.app_args(extra=extra, no_es=no_es)]


class SubprocessHeadlessTests(unittest.TestCase):
    def start_headless(self, env, extra=(), log_file=None):
        args = [
            sys.executable,
            "-m",
            "knulli_webdrop",
            *env.app_args(extra=extra),
        ]
        if log_file is not None:
            index = args.index("--log-file")
            args[index + 1] = str(log_file)
        proc = subprocess.Popen(
            args,
            cwd=REPO,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env.env(),
        )

        def cleanup():
            if proc.poll() is None:
                proc.kill()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    pass
            for stream in (proc.stdout, proc.stderr):
                if stream is not None:
                    try:
                        stream.close()
                    except OSError:
                        pass

        self.addCleanup(cleanup)
        line = proc.stdout.readline()
        if not line.startswith("http://"):
            self.fail(f"expected URL on stdout, got {line!r}")
        return proc, line.strip()

    def finish(self, proc, timeout=10):
        try:
            out, err = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            out, err = proc.communicate(timeout=3)
            self.fail(f"process did not exit; stdout={out!r} stderr={err!r}")
        return proc.returncode, out, err

    def test_headless_seconds_healthz_pid_lock_cleanup(self):
        env = AppEnv(self, config={})
        staging = env.state / "staging"
        staging.mkdir()
        (staging / "old.part").write_text("stale", encoding="utf-8")
        proc, url = self.start_headless(env, ["--seconds", "0.8"])
        self.assertEqual(url, f"http://127.0.0.1:{env.port}/")
        status, payload = wait_healthz(env.port)
        self.assertEqual(status, 200)
        self.assertEqual(payload["app"], "knulli-webdrop")
        self.assertTrue((env.runtime / "knulliwebdrop.lock").is_file())
        pidfile = env.runtime / "knulliwebdrop.pid"
        self.assertTrue(pidfile.is_file())
        self.assertEqual(pidfile.read_text(encoding="utf-8").strip(), str(proc.pid))
        code, out, err = self.finish(proc)
        self.assertEqual(code, 0, err)
        self.assertEqual(out, "")
        self.assertRegex(env.log.read_text(encoding="utf-8"), "start")
        self.assertTrue(port_is_free(env.port))
        self.assertFalse((env.runtime / "knulliwebdrop.lock").exists())
        self.assertFalse((env.runtime / "knulliwebdrop.pid").exists())
        self.assertEqual(list(staging.glob("*")), [])
        log = env.log.read_text(encoding="utf-8")
        self.assertIn("start mode=headless", log)
        self.assertIn(f"port={env.port}", log)
        self.assertIn("pin_enabled=false", log)
        self.assertIn("staging cleanup removed=1", log)
        self.assertIn("shutdown reason=timeout", log)
        self.assertNotIn("?pin=", log)
        self.assertNotIn("?token=", log)

    def test_headless_pin_enabled_prints_pin_and_never_logs_it(self):
        env = AppEnv(self, config={"pin_enabled": True})
        proc, url = self.start_headless(env, ["--seconds", "0.4"])
        self.assertEqual(url, f"http://127.0.0.1:{env.port}/")
        self.assertNotIn("pin=", url)
        pin_line = proc.stdout.readline().strip()
        self.assertRegex(pin_line, r"^PIN \d{3} \d{3}$")
        pin = pin_line.removeprefix("PIN ").replace(" ", "")
        code, out, err = self.finish(proc)
        self.assertEqual(code, 0, err)
        self.assertEqual(out, "")
        log = env.log.read_text(encoding="utf-8")
        self.assertNotIn(pin, log)
        self.assertNotIn(pin_line, log)
        self.assertNotIn("?pin=", log)
        self.assertNotIn("?token=", log)
        self.assertIn("pin_enabled=true", log)
        self.assertTrue(port_is_free(env.port))
        self.assertFalse((env.runtime / "knulliwebdrop.lock").exists())
        self.assertFalse((env.runtime / "knulliwebdrop.pid").exists())

    def test_headless_stops_on_sigterm_and_sigint(self):
        for sig in (signal.SIGTERM, signal.SIGINT):
            with self.subTest(signal=sig):
                env = AppEnv(self, config={})
                proc, url = self.start_headless(env, ["--seconds", "10"])
                wait_healthz(env.port)
                proc.send_signal(sig)
                code, out, err = self.finish(proc)
                self.assertEqual(code, 0, err)
                self.assertEqual(out, "")
                self.assertTrue(port_is_free(env.port))
                self.assertFalse((env.runtime / "knulliwebdrop.lock").exists())
                self.assertFalse((env.runtime / "knulliwebdrop.pid").exists())
                log = env.log.read_text(encoding="utf-8")
                self.assertIn("shutdown reason=signal", log)

    def test_second_instance_lock_fails_without_touching_first(self):
        env = AppEnv(self, config={})
        proc, url = self.start_headless(env, ["--seconds", "5"])
        wait_healthz(env.port)
        staging = env.state / "staging"
        staging.mkdir(exist_ok=True)
        keep = staging / "keep.part"
        keep.write_text("keep", encoding="utf-8")
        second_log = env.root / "second.log"
        second = subprocess.run(
            [
                sys.executable,
                "-m",
                "knulli_webdrop",
                *env.app_args(extra=["--seconds", "0.3"]),
                "--log-file",
                str(second_log),
            ],
            cwd=REPO,
            capture_output=True,
            text=True,
            env=env.env(),
            timeout=10,
        )
        self.assertEqual(second.returncode, 1, second.stderr)
        self.assertIn("already open", (second.stderr + second.stdout).lower())
        self.assertTrue(keep.exists())
        self.assertEqual(
            (env.runtime / "knulliwebdrop.pid").read_text(encoding="utf-8").strip(),
            str(proc.pid),
        )
        status, _ = get_healthz(env.port)
        self.assertEqual(status, 200)
        self.assertIn("server.already_open", second_log.read_text(encoding="utf-8"))
        proc.send_signal(signal.SIGTERM)
        code, out, err = self.finish(proc)
        self.assertEqual(code, 0, err)
        self.assertTrue(port_is_free(env.port))
        self.assertFalse((env.runtime / "knulliwebdrop.lock").exists())
        self.assertFalse((env.runtime / "knulliwebdrop.pid").exists())

    def test_busy_port_fails_and_cleans_lock_and_pid(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("127.0.0.1", 0))
        sock.listen(1)
        self.addCleanup(sock.close)
        env = AppEnv(self, config={}, port=sock.getsockname()[1])
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "knulli_webdrop",
                *env.app_args(extra=["--seconds", "0.3"]),
            ],
            cwd=REPO,
            capture_output=True,
            text=True,
            env=env.env(),
            timeout=10,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn(str(env.port), result.stderr)
        self.assertFalse((env.runtime / "knulliwebdrop.lock").exists())
        self.assertFalse((env.runtime / "knulliwebdrop.pid").exists())
        log = env.log.read_text(encoding="utf-8")
        self.assertIn("bind error", log)
        self.assertIn(f"port={env.port}", log)
        self.assertIn("shutdown reason=bind_error", log)

    def test_config_error_fails_without_touching_config_or_staging(self):
        env = AppEnv(self, config={})
        path = env.state / "config.json"
        path.write_text("{broken json", encoding="utf-8")
        staging = env.state / "staging"
        staging.mkdir()
        stale = staging / "stale.part"
        stale.write_text("x", encoding="utf-8")
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "knulli_webdrop",
                *env.app_args(extra=["--seconds", "0.3"]),
            ],
            cwd=REPO,
            capture_output=True,
            text=True,
            env=env.env(),
            timeout=10,
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(path.read_text(encoding="utf-8"), "{broken json")
        self.assertTrue(stale.exists())
        self.assertIn("config", result.stderr.lower())
        self.assertFalse((env.runtime / "knulliwebdrop.lock").exists())
        self.assertFalse((env.runtime / "knulliwebdrop.pid").exists())
        log = env.log.read_text(encoding="utf-8")
        self.assertIn("config error", log)
        self.assertIn("shutdown reason=config_error", log)

    def test_headless_server_thread_death_exits_1(self):
        env = AppEnv(self, config={})
        real_build = main_mod.build_server

        def build_wrapper(*args, **kwargs):
            server = real_build(*args, **kwargs)
            server.serve_forever = lambda **kw: None
            return server

        start = time.monotonic()
        out = io.StringIO()
        err = io.StringIO()
        with mock.patch.object(
            main_mod, "build_server", side_effect=build_wrapper
        ), mock.patch.object(main_mod, "TICK_SECONDS", 0.01), contextlib.redirect_stdout(
            out
        ), contextlib.redirect_stderr(err):
            code = main_mod.main(env.app_args(extra=["--seconds", "2"]))
        self.assertEqual(code, 1)
        self.assertLess(time.monotonic() - start, 2.0)
        self.assertTrue(port_is_free(env.port))
        self.assertFalse((env.runtime / "knulliwebdrop.lock").exists())
        self.assertFalse((env.runtime / "knulliwebdrop.pid").exists())
        log = env.log.read_text(encoding="utf-8")
        self.assertIn("server thread stopped unexpectedly", log)
        self.assertIn("shutdown reason=server_died", log)

    def test_active_upload_aborted_on_sigterm_leaves_no_part_or_rom(self):
        env = AppEnv(self, config={})
        proc, url = self.start_headless(env, ["--seconds", "10"])
        wait_healthz(env.port)
        connection = socket.create_connection(("127.0.0.1", env.port), timeout=2)
        self.addCleanup(connection.close)
        headers = (
            "PUT /api/upload?name=half.nes&system=auto HTTP/1.1\r\n"
            f"Host: 127.0.0.1:{env.port}\r\n"
            "Content-Type: application/octet-stream\r\n"
            "Content-Length: 1000000\r\n"
            "Connection: close\r\n"
            "\r\n"
        ).encode("ascii")
        connection.sendall(headers + b"NES\x1a" + b"A" * 1024)
        staging = env.state / "staging"
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline:
            if staging.is_dir() and list(staging.glob("*.part")):
                break
            time.sleep(0.02)
        self.assertTrue(
            staging.is_dir() and list(staging.glob("*.part")),
            "upload did not create a .part file",
        )
        proc.send_signal(signal.SIGTERM)
        code, out, err = self.finish(proc)
        self.assertEqual(code, 0, err)
        self.assertTrue(port_is_free(env.port))
        self.assertEqual(list(staging.glob("*.part")), [])
        self.assertEqual(list(env.roms.rglob("half.nes")), [])
        self.assertEqual(list(env.roms.rglob("*half*")), [])
        self.assertFalse((env.runtime / "knulliwebdrop.lock").exists())
        self.assertFalse((env.runtime / "knulliwebdrop.pid").exists())
        log = env.log.read_text(encoding="utf-8")
        self.assertIn("shutdown reason=signal", log)


class SubprocessCheckTests(unittest.TestCase):
    def check(self, env, extra=()):
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "knulli_webdrop",
                "--check",
                "--host",
                "127.0.0.1",
                "--port",
                str(env.port),
                "--roms",
                str(env.roms),
                "--es-systems",
                str(env.es_systems),
                "--state-dir",
                str(env.state),
                "--runtime-dir",
                str(env.runtime),
                "--no-es",
                *extra,
            ],
            cwd=REPO,
            capture_output=True,
            text=True,
            env=env.env(),
            timeout=10,
        )

    def test_check_success_busy_config_error(self):
        env = AppEnv(self, config={})
        staging = env.state / "staging"
        staging.mkdir()
        stale = staging / "stale.part"
        stale.write_text("x", encoding="utf-8")
        result = self.check(env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), f"http://127.0.0.1:{env.port}/")
        self.assertTrue(stale.exists())
        self.assertFalse((env.runtime / "knulliwebdrop.lock").exists())
        self.assertFalse((env.runtime / "knulliwebdrop.pid").exists())

        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("127.0.0.1", 0))
        sock.listen(1)
        self.addCleanup(sock.close)
        busy_env = AppEnv(self, config={}, port=sock.getsockname()[1])
        busy = self.check(busy_env)
        self.assertEqual(busy.returncode, 1)
        combined = (busy.stdout + busy.stderr).strip()
        self.assertEqual(len(combined.splitlines()), 1, combined)
        self.assertIn(str(busy_env.port), combined)

        bad_env = AppEnv(self, config={})
        (bad_env.state / "config.json").write_text("[]", encoding="utf-8")
        bad = self.check(bad_env)
        self.assertEqual(bad.returncode, 1)
        combined = (bad.stdout + bad.stderr).strip()
        self.assertEqual(len(combined.splitlines()), 1, combined)
        self.assertIn("config.json", combined)
        self.assertEqual(
            (bad_env.state / "config.json").read_text(encoding="utf-8"), "[]"
        )


def make_fake_screen(open_result=True, poll_exit=None, hooks=None):
    hooks = hooks or {}
    instances = []

    class FakeScreen:
        def __init__(self, theme_id="cyberpunk", language="es"):
            self.theme_id = theme_id
            self.language = language
            self.opened = False
            self.closed = False
            self.canvases = []
            self.events = []
            self.poll_count = 0
            instances.append(self)

        def open(self):
            self.events.append("open")
            result = (
                open_result(self) if callable(open_result) else open_result
            )
            self.opened = bool(result)
            if self.opened:
                self.events.append("opened")
            if "open" in hooks:
                hooks["open"](self)
            return self.opened

        def present(self, canvas):
            self.canvases.append(canvas)
            self.events.append("present")
            if "present" in hooks:
                hooks["present"](self, canvas)
            return True

        def poll_exit(self):
            self.poll_count += 1
            self.events.append("poll")
            if "poll" in hooks:
                return bool(hooks["poll"](self))
            if poll_exit is None:
                return True
            if callable(poll_exit):
                return bool(poll_exit(self))
            return bool(poll_exit)

        def close(self):
            if not self.closed:
                self.events.append("close")
                if "close" in hooks:
                    hooks["close"](self)
            self.closed = True

    return FakeScreen, instances


class ScreenModeTests(unittest.TestCase):
    def run_screen_main(
        self,
        env,
        *,
        screen_cls,
        lan_ip="192.168.1.20",
        extra=(),
        no_es=True,
        encode=None,
        render_canvas=None,
        render_message_canvas=None,
        post_message=None,
        build_server_wrapper=None,
        pin_rng=None,
    ):
        argv = env.screen_argv(extra=extra, no_es=no_es)
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.ExitStack() as stack:
            stack.enter_context(
                mock.patch.object(main_mod.qrscreen, "Screen", screen_cls)
            )
            if callable(lan_ip) and not isinstance(lan_ip, str):
                stack.enter_context(
                    mock.patch.object(
                        main_mod.qrscreen, "lan_ip", side_effect=lan_ip
                    )
                )
            elif isinstance(lan_ip, (list, tuple)):
                values = list(lan_ip) + ["192.168.1.99"] * 100
                stack.enter_context(
                    mock.patch.object(
                        main_mod.qrscreen, "lan_ip", side_effect=values
                    )
                )
            else:
                stack.enter_context(
                    mock.patch.object(
                        main_mod.qrscreen, "lan_ip", return_value=lan_ip
                    )
                )
            encode_mock = mock.MagicMock(
                side_effect=encode or (lambda url, ecc: FAKE_MATRIX)
            )
            stack.enter_context(
                mock.patch.object(main_mod.qr, "encode", encode_mock)
            )
            render_canvas_mock = mock.MagicMock(
                side_effect=render_canvas or (lambda *a, **k: bytearray(b"QR"))
            )
            render_message_mock = mock.MagicMock(
                side_effect=render_message_canvas
                or (lambda *a, **k: bytearray(b"MSG"))
            )
            stack.enter_context(
                mock.patch.object(
                    main_mod.qrscreen,
                    "render_canvas",
                    render_canvas_mock,
                )
            )
            stack.enter_context(
                mock.patch.object(
                    main_mod.qrscreen,
                    "render_message_canvas",
                    render_message_mock,
                )
            )
            post_mock = mock.MagicMock(
                side_effect=post_message or (lambda *a, **k: True)
            )
            stack.enter_context(
                mock.patch.object(
                    main_mod.qrscreen, "post_message", post_mock
                )
            )
            if build_server_wrapper is not None:
                stack.enter_context(
                    mock.patch.object(
                        main_mod,
                        "build_server",
                        side_effect=build_server_wrapper,
                    )
                )
            if pin_rng is not None:
                stack.enter_context(
                    mock.patch(
                        "knulli_webdrop.auth.secrets.randbelow",
                        return_value=pin_rng,
                    )
                )
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = main_mod.main(argv)
        return SimpleNamespace(
            code=code,
            out=out.getvalue(),
            err=err.getvalue(),
            encode=encode_mock,
            render_canvas=render_canvas_mock,
            render_message_canvas=render_message_mock,
            post=post_mock,
        )

    def test_screen_open_failure_closes_server_posts_es_and_exits_1(self):
        env = AppEnv(self, config={})
        staging = env.state / "staging"
        staging.mkdir()
        (staging / "stale.part").write_text("x", encoding="utf-8")
        post_details = {}

        def post_side_effect(api, text):
            post_details["port_free"] = port_is_free(env.port)
            post_details["api"] = api
            post_details["text"] = text
            return True

        screen_cls, instances = make_fake_screen(open_result=False)
        result = self.run_screen_main(
            env,
            screen_cls=screen_cls,
            no_es=False,
            post_message=post_side_effect,
        )
        self.assertEqual(result.code, 1)
        self.assertEqual(len(instances), 1)
        screen = instances[0]
        self.assertTrue(screen.closed)
        result.render_canvas.assert_not_called()
        result.render_message_canvas.assert_not_called()
        result.post.assert_called_once()
        self.assertTrue(post_details["port_free"])
        self.assertEqual(post_details["api"], "http://es.invalid:1234")
        self.assertIn(
            i18n.translate("es", "qr.state.server_error"),
            post_details["text"],
        )
        self.assertIn(
            i18n.translate("es", "qr.state.screen_error_body"),
            post_details["text"],
        )
        self.assertTrue(port_is_free(env.port))
        self.assertFalse((env.runtime / "knulliwebdrop.lock").exists())
        self.assertFalse((env.runtime / "knulliwebdrop.pid").exists())
        self.assertEqual(list(staging.glob("*.part")), [])
        log = env.log.read_text(encoding="utf-8")
        self.assertIn("screen open failed", log)
        self.assertIn("shutdown reason=screen_open_failed", log)
        self.assertEqual(result.err, "")

    def test_screen_bind_failure_shows_error_screen_not_qr_and_cleans_lock(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("127.0.0.1", 0))
        sock.listen(1)
        self.addCleanup(sock.close)
        env = AppEnv(self, config={}, port=sock.getsockname()[1])
        env.write_config(language="en", theme="matrix")
        screen_cls, instances = make_fake_screen(
            open_result=True, poll_exit=True
        )
        result = self.run_screen_main(
            env, screen_cls=screen_cls, extra=["--seconds", "1"]
        )
        self.assertEqual(result.code, 1)
        result.render_canvas.assert_not_called()
        result.encode.assert_not_called()
        result.render_message_canvas.assert_called_once()
        args, kwargs = result.render_message_canvas.call_args
        self.assertEqual(args[0], i18n.translate("en", "qr.state.port_busy"))
        self.assertEqual(
            args[1],
            i18n.translate(
                "en", "qr.state.port_busy_body", port=env.port
            ),
        )
        self.assertEqual(kwargs.get("theme_id"), "matrix")
        self.assertEqual(kwargs.get("language"), "en")
        self.assertTrue(instances[0].closed)
        log = env.log.read_text(encoding="utf-8")
        self.assertIn("bind error", log)
        self.assertIn(f"port={env.port}", log)
        self.assertIn("shutdown reason=bind_error", log)
        self.assertFalse((env.runtime / "knulliwebdrop.lock").exists())
        self.assertFalse((env.runtime / "knulliwebdrop.pid").exists())

    def test_screen_poll_exit_stops_and_releases_port_lock_staging(self):
        env = AppEnv(self, config={"language": "es", "theme": "synthwave"})
        staging = env.state / "staging"
        staging.mkdir()
        (staging / "old.part").write_text("stale", encoding="utf-8")
        seen = {}

        def open_hook(screen):
            try:
                seen["health"] = get_healthz(env.port)
            except Exception as exc:  # noqa: BLE001
                seen["health"] = exc
            seen["pidfile"] = (env.runtime / "knulliwebdrop.pid").exists()
            seen["pid_value"] = (
                (env.runtime / "knulliwebdrop.pid").read_text(
                    encoding="utf-8"
                ).strip()
                if seen["pidfile"]
                else None
            )
            seen["lock"] = (env.runtime / "knulliwebdrop.lock").exists()

        def close_hook(screen):
            try:
                seen["close_health"] = get_healthz(env.port)
            except Exception as exc:  # noqa: BLE001
                seen["close_health"] = exc

        screen_cls, instances = make_fake_screen(
            open_result=True,
            poll_exit=lambda screen: screen.poll_count >= 1,
            hooks={"open": open_hook, "close": close_hook},
        )
        result = self.run_screen_main(env, screen_cls=screen_cls)
        self.assertEqual(result.code, 0, result.err)
        self.assertEqual(seen["health"][0], 200)
        self.assertTrue(seen["lock"])
        self.assertTrue(seen["pidfile"])
        self.assertEqual(seen["pid_value"], str(os.getpid()))
        self.assertIsInstance(seen["close_health"], tuple)
        self.assertEqual(seen["close_health"][0], 200)
        screen = instances[0]
        self.assertTrue(screen.closed)
        self.assertEqual(screen.theme_id, "synthwave")
        self.assertEqual(screen.language, "es")
        self.assertIn("opened", screen.events)
        self.assertIn("present", screen.events)
        self.assertIn("close", screen.events)
        result.encode.assert_called_with(
            f"http://192.168.1.20:{env.port}/", "M"
        )
        result.render_canvas.assert_called_once()
        canvas_args, canvas_kwargs = result.render_canvas.call_args
        self.assertEqual(canvas_args[0], FAKE_MATRIX)
        self.assertEqual(canvas_kwargs.get("theme_id"), "synthwave")
        self.assertEqual(canvas_kwargs.get("language"), "es")
        self.assertIsNone(canvas_kwargs.get("pin"))
        self.assertEqual(
            canvas_kwargs.get("url"),
            f"http://192.168.1.20:{env.port}/",
        )
        self.assertEqual(len(screen.canvases), 1)
        self.assertTrue(port_is_free(env.port))
        self.assertFalse((env.runtime / "knulliwebdrop.lock").exists())
        self.assertFalse((env.runtime / "knulliwebdrop.pid").exists())
        self.assertEqual(list(staging.glob("*")), [])
        log = env.log.read_text(encoding="utf-8")
        self.assertIn("start mode=screen", log)
        self.assertIn(f"port={env.port}", log)
        self.assertIn("pin_enabled=false", log)
        self.assertIn("staging cleanup removed=1", log)
        self.assertIn("shutdown reason=close", log)

    def test_screen_no_network_shows_message_then_recovers_on_ip(self):
        env = AppEnv(self, config={"language": "en", "theme": "matrix"})
        screen_cls, instances = make_fake_screen(
            open_result=True,
            poll_exit=lambda screen: len(screen.canvases) >= 2,
        )
        with mock.patch.object(main_mod, "IP_REFRESH_SECONDS", 0.02), mock.patch.object(
            main_mod, "TICK_SECONDS", 0.01
        ):
            result = self.run_screen_main(
                env,
                screen_cls=screen_cls,
                lan_ip=[None, "192.168.1.50"],
                extra=["--seconds", "2"],
            )
        self.assertEqual(result.code, 0, result.err)
        self.assertEqual(len(instances), 1)
        self.assertGreaterEqual(len(instances[0].canvases), 2)
        result.render_message_canvas.assert_called_once()
        msg_args, msg_kwargs = result.render_message_canvas.call_args
        self.assertEqual(
            msg_args[0], i18n.translate("en", "qr.state.no_network")
        )
        self.assertEqual(
            msg_args[1], i18n.translate("en", "qr.state.no_network_body")
        )
        self.assertEqual(msg_kwargs.get("theme_id"), "matrix")
        self.assertEqual(msg_kwargs.get("language"), "en")
        result.render_canvas.assert_called_once()
        result.encode.assert_called_once_with(
            f"http://192.168.1.50:{env.port}/", "M"
        )
        self.assertTrue(instances[0].canvases[0].startswith(b"MSG"))
        self.assertTrue(instances[0].canvases[1].startswith(b"QR"))

    def test_screen_ip_change_repaints_and_same_ip_does_not(self):
        env = AppEnv(self, config={})
        calls = {"count": 0}

        def lan_ip():
            calls["count"] += 1
            if calls["count"] <= 1:
                return "192.168.1.10"
            return "192.168.1.20"

        screen_cls, instances = make_fake_screen(
            open_result=True,
            poll_exit=lambda screen: len(screen.canvases) >= 2,
        )
        with mock.patch.object(main_mod, "IP_REFRESH_SECONDS", 0.02), mock.patch.object(
            main_mod, "TICK_SECONDS", 0.01
        ):
            result = self.run_screen_main(
                env,
                screen_cls=screen_cls,
                lan_ip=lan_ip,
                extra=["--seconds", "2"],
            )
        self.assertEqual(result.code, 0, result.err)
        self.assertEqual(result.render_canvas.call_count, 2)
        urls = [call.args[0] for call in result.encode.call_args_list]
        expected_urls = [
            f"http://192.168.1.10:{env.port}/",
            f"http://192.168.1.20:{env.port}/",
        ]
        self.assertEqual(urls, expected_urls)
        self.assertEqual(
            [call.kwargs.get("url") for call in result.render_canvas.call_args_list],
            expected_urls,
        )

        # A stable IP over several refresh periods must not repaint.
        env2 = AppEnv(self, config={})
        screen_cls2, instances2 = make_fake_screen(
            open_result=True, poll_exit=False
        )
        with mock.patch.object(main_mod, "IP_REFRESH_SECONDS", 0.01), mock.patch.object(
            main_mod, "TICK_SECONDS", 0.01
        ):
            result2 = self.run_screen_main(
                env2,
                screen_cls=screen_cls2,
                lan_ip="192.168.1.30",
                extra=["--seconds", "0.15"],
            )
        self.assertEqual(result2.code, 0, result2.err)
        self.assertEqual(result2.render_canvas.call_count, 1)
        self.assertEqual(result2.encode.call_count, 1)
        self.assertEqual(len(instances2[0].canvases), 1)

    def test_screen_pin_enabled_renders_pin_and_never_logs_it(self):
        env = AppEnv(self, config={"pin_enabled": True})
        screen_cls, instances = make_fake_screen(
            open_result=True, poll_exit=True
        )
        result = self.run_screen_main(
            env, screen_cls=screen_cls, pin_rng=482913
        )
        self.assertEqual(result.code, 0, result.err)
        result.encode.assert_called_once_with(
            f"http://192.168.1.20:{env.port}/?pin=482913", "M"
        )
        _, canvas_kwargs = result.render_canvas.call_args
        self.assertEqual(canvas_kwargs.get("pin"), "482913")
        self.assertEqual(
            canvas_kwargs.get("url"),
            f"http://192.168.1.20:{env.port}/?pin=482913",
        )
        log = env.log.read_text(encoding="utf-8")
        for secret in ("482913", "482 913", "?pin="):
            self.assertNotIn(secret, log)
        self.assertNotIn("482913", result.out)
        self.assertNotIn("482913", result.err)
        self.assertIn("pin_enabled=true", log)

    def test_screen_server_thread_death_exits_1_and_closes_screen(self):
        env = AppEnv(self, config={})
        real_build = main_mod.build_server
        captured = {}

        def build_wrapper(*args, **kwargs):
            server = real_build(*args, **kwargs)
            captured["server"] = server
            return server

        def open_hook(screen):
            captured["server"].shutdown()

        screen_cls, instances = make_fake_screen(
            open_result=True, poll_exit=True, hooks={"open": open_hook}
        )
        result = self.run_screen_main(
            env,
            screen_cls=screen_cls,
            build_server_wrapper=build_wrapper,
            extra=["--seconds", "1"],
        )
        self.assertEqual(result.code, 1)
        self.assertEqual(len(instances), 1)
        self.assertTrue(instances[0].closed)
        result.render_canvas.assert_not_called()
        result.encode.assert_not_called()
        self.assertTrue(port_is_free(env.port))
        self.assertFalse((env.runtime / "knulliwebdrop.lock").exists())
        self.assertFalse((env.runtime / "knulliwebdrop.pid").exists())
        log = env.log.read_text(encoding="utf-8")
        self.assertIn("server thread stopped unexpectedly", log)
        self.assertIn("shutdown reason=server_died", log)

    def test_screen_seconds_timeout_closes_and_cleans(self):
        env = AppEnv(self, config={})
        screen_cls, instances = make_fake_screen(
            open_result=True, poll_exit=False
        )
        start = time.monotonic()
        with mock.patch.object(main_mod, "TICK_SECONDS", 0.01):
            result = self.run_screen_main(
                env,
                screen_cls=screen_cls,
                extra=["--seconds", "0.08"],
            )
        elapsed = time.monotonic() - start
        self.assertEqual(result.code, 0, result.err)
        self.assertLess(elapsed, 2.0)
        self.assertTrue(instances[0].closed)
        self.assertGreaterEqual(len(instances[0].canvases), 1)
        self.assertTrue(port_is_free(env.port))
        self.assertFalse((env.runtime / "knulliwebdrop.lock").exists())
        self.assertFalse((env.runtime / "knulliwebdrop.pid").exists())
        log = env.log.read_text(encoding="utf-8")
        self.assertIn("shutdown reason=timeout", log)

    def test_screen_config_error_shows_error_screen_and_keeps_config(self):
        env = AppEnv(self, config={})
        config_path = env.state / "config.json"
        config_path.write_text("{not json", encoding="utf-8")
        staging = env.state / "staging"
        staging.mkdir()
        stale = staging / "stale.part"
        stale.write_text("x", encoding="utf-8")
        screen_cls, instances = make_fake_screen(
            open_result=True, poll_exit=True
        )
        result = self.run_screen_main(
            env, screen_cls=screen_cls, extra=["--seconds", "1"]
        )
        self.assertEqual(result.code, 1)
        result.render_canvas.assert_not_called()
        result.encode.assert_not_called()
        result.render_message_canvas.assert_called_once()
        args, kwargs = result.render_message_canvas.call_args
        self.assertEqual(
            args[0], i18n.translate("es", "qr.state.config_error")
        )
        self.assertEqual(
            args[1], i18n.translate("es", "qr.state.config_error_body")
        )
        self.assertEqual(kwargs.get("theme_id"), "cyberpunk")
        self.assertEqual(kwargs.get("language"), "es")
        self.assertTrue(instances[0].closed)
        self.assertEqual(config_path.read_text(encoding="utf-8"), "{not json")
        self.assertTrue(stale.exists())
        self.assertTrue(port_is_free(env.port))
        self.assertFalse((env.runtime / "knulliwebdrop.lock").exists())
        self.assertFalse((env.runtime / "knulliwebdrop.pid").exists())
        log = env.log.read_text(encoding="utf-8")
        self.assertIn("config error", log)
        self.assertIn("shutdown reason=config_error", log)

    def test_screen_config_error_without_sdl_posts_messagebox(self):
        env = AppEnv(self, config={})
        (env.state / "config.json").write_text("[]", encoding="utf-8")
        screen_cls, instances = make_fake_screen(open_result=False)
        result = self.run_screen_main(
            env,
            screen_cls=screen_cls,
            no_es=False,
            extra=["--seconds", "1"],
        )
        self.assertEqual(result.code, 1)
        self.assertTrue(instances[0].closed)
        result.post.assert_called_once()
        api, text = result.post.call_args.args
        self.assertEqual(api, "http://es.invalid:1234")
        self.assertIn(i18n.translate("es", "qr.state.config_error"), text)
        self.assertFalse((env.runtime / "knulliwebdrop.pid").exists())
        self.assertFalse((env.runtime / "knulliwebdrop.lock").exists())

    def test_screen_already_open_shows_error_without_touching_staging_or_pid(self):
        env = AppEnv(self, config={})
        staging = env.state / "staging"
        staging.mkdir()
        stale = staging / "keep.part"
        stale.write_text("x", encoding="utf-8")
        lock = main_mod.InstanceLock(env.runtime)
        lock.acquire()
        self.addCleanup(lock.release)
        screen_cls, instances = make_fake_screen(
            open_result=True, poll_exit=True
        )
        result = self.run_screen_main(
            env, screen_cls=screen_cls, extra=["--seconds", "1"]
        )
        self.assertEqual(result.code, 1)
        result.render_canvas.assert_not_called()
        result.render_message_canvas.assert_called_once()
        args = result.render_message_canvas.call_args.args
        self.assertEqual(
            args[0], i18n.translate("es", "qr.state.already_open")
        )
        self.assertEqual(
            args[1], i18n.translate("es", "qr.state.already_open_body")
        )
        self.assertTrue(instances[0].closed)
        self.assertTrue(stale.exists())
        self.assertFalse((env.runtime / "knulliwebdrop.pid").exists())
        log = env.log.read_text(encoding="utf-8")
        self.assertIn("server.already_open", log)
        self.assertIn("shutdown reason=already_open", log)


if __name__ == "__main__":
    unittest.main()
