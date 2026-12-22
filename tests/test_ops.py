"""Tests for the operations package: service, launcher, installer and README.

Every test exercises the real files of the repository. Nothing here contacts the
console: the installer's ssh, rsync and setsid commands are replaced by local
stubs that record whether they were called.
"""

import ast
import os
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SERVICE = REPO / "service" / "knulliwebdrop"
LAUNCHER = REPO / "tools" / "KNULLI WebDrop.sh"
SHOW_URL = REPO / "tools" / "show_url.py"
README = REPO / "README.md"

# Folders whose contents the installer could create or change on this machine.
WATCHED_FOLDERS = ("service", "tools", "assets")


def run(argv, **kwargs):
    """Run a command in the repository root and capture its output."""
    kwargs.setdefault("capture_output", True)
    kwargs.setdefault("text", True)
    kwargs.setdefault("cwd", REPO)
    return subprocess.run(argv, **kwargs)


def repo_snapshot():
    """Names, sizes and modification times of everything the installer may touch."""
    snapshot = {}
    for item in sorted(REPO.iterdir()):
        snapshot[item.name] = item.stat().st_mtime_ns if item.is_file() else "folder"
    for name in WATCHED_FOLDERS:
        folder = REPO / name
        if not folder.is_dir():
            continue
        for item in sorted(folder.rglob("*")):
            status = item.stat()
            snapshot[str(item.relative_to(REPO))] = (status.st_size, status.st_mtime_ns)
    return snapshot


def error_lines(result):
    """The lines of a command's output that start with ERROR:."""
    output = result.stdout + result.stderr
    return [line for line in output.splitlines() if line.startswith("ERROR:")]


class _MessageBoxRecorder(BaseHTTPRequestHandler):
    """Records what show_url.py posts to the EmulationStation message box."""

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        self.server.recorded.append(
            (self.path, self.headers.get("Content-Type"), self.rfile.read(length))
        )
        body = b"ok"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        """Keep the test output pristine."""


class RepositoryFileTests(unittest.TestCase):
    """The shipped files must exist, parse and document themselves."""

    def test_shell_syntax(self):
        commands = (
            ["bash", "-n", "install.sh"],
            ["sh", "-n", "service/knulliwebdrop"],
            ["sh", "-n", "tools/KNULLI WebDrop.sh"],
        )
        for argv in commands:
            with self.subTest(command=" ".join(argv)):
                result = run(argv)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_show_url_compiles(self):
        # PYTHONPYCACHEPREFIX keeps the byte code out of the repository.
        with tempfile.TemporaryDirectory() as cache:
            result = run(
                [sys.executable, "-m", "py_compile", "tools/show_url.py"],
                env=dict(os.environ, PYTHONPYCACHEPREFIX=cache),
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "")

    def test_service_uses_expected_paths(self):
        text = SERVICE.read_text(encoding="utf-8")
        for needle in (
            "/userdata/system/tools/knulli-webdrop",
            "/var/run/knulliwebdrop.pid",
            "-m knulli_webdrop",
        ):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)

    def test_launcher_starts_the_service_and_shows_the_url(self):
        text = LAUNCHER.read_text(encoding="utf-8")
        self.assertIn("/userdata/system/services/knulliwebdrop start", text)
        self.assertIn("/userdata/system/tools/knulli-webdrop/tools/show_url.py", text)
        self.assertIn("exec", text)

    def test_show_url_imports_only_the_standard_library(self):
        tree = ast.parse(SHOW_URL.read_text(encoding="utf-8"))
        modules = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0, "show_url.py must not use relative imports")
                modules.add(node.module.split(".")[0])
        self.assertTrue(modules, "show_url.py must import something")
        self.assertNotIn("knulli_webdrop", modules)
        self.assertLessEqual(modules, set(sys.stdlib_module_names))

    def test_readme_is_english_and_documents_install(self):
        text = README.read_text(encoding="utf-8")
        for needle in ("install.sh", "es_systems.cfg", "8080"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)
        for line in text.splitlines():
            if line.startswith("## "):
                with self.subTest(heading=line):
                    self.assertNotIn("Instalación", line)
                    self.assertNotIn("Uso", line)


class InstallerTests(unittest.TestCase):
    """install.sh must plan, fail and report without touching the console."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        self.calls = self.tmp / "calls"
        self.tmpdir = self.tmp / "tmp"
        self.tmpdir.mkdir()

    def stub_environment(self, failing=()):
        """Put fake ssh, rsync and setsid commands first in PATH."""
        for name in ("ssh", "rsync", "setsid"):
            if name in failing:
                body = (
                    "#!/bin/sh\n"
                    f"printf '%s\\n' '{name}' >> '{self.calls}'\n"
                    f"printf '{name}: could not connect\\n' >&2\n"
                    "exit 255\n"
                )
            elif name == "setsid":
                body = (
                    "#!/bin/sh\n"
                    f"printf '%s\\n' '{name}' >> '{self.calls}'\n"
                    'exec "$@"\n'
                )
            else:
                body = (
                    "#!/bin/sh\n"
                    f"printf '%s\\n' '{name}' >> '{self.calls}'\n"
                    "exit 0\n"
                )
            path = self.bin / name
            path.write_text(body, encoding="utf-8")
            path.chmod(0o755)
        env = dict(os.environ)
        env["PATH"] = f"{self.bin}{os.pathsep}{env.get('PATH', '')}"
        env["TMPDIR"] = str(self.tmpdir)
        return env

    def test_installer_dry_run(self):
        env = self.stub_environment()
        before = repo_snapshot()
        result = run(["bash", "install.sh", "--dry-run", "--host", "127.0.0.1"], env=env)
        after = repo_snapshot()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        plan = [line for line in result.stdout.splitlines() if line.startswith("[dry-run]")]
        self.assertGreaterEqual(len(plan), 5, result.stdout)
        self.assertIn("127.0.0.1", result.stdout)
        self.assertEqual(error_lines(result), [], result.stdout + result.stderr)
        self.assertEqual(before, after, "the dry run must not change the repository")
        self.assertFalse(self.calls.exists(), "the dry run must not connect to anything")
        self.assertEqual(list(self.tmpdir.iterdir()), [], "the dry run left temporary files")

    def test_installer_help_documents_every_option(self):
        env = self.stub_environment()
        result = run(["bash", "install.sh", "--help"], env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        for option in ("--host", "--user", "--password", "--port", "--no-tools",
                       "--uninstall", "--dry-run"):
            with self.subTest(option=option):
                self.assertIn(option, result.stdout)
        self.assertFalse(self.calls.exists(), "--help must not connect to anything")

    def test_installer_rejects_an_unknown_option(self):
        env = self.stub_environment()
        result = run(["bash", "install.sh", "--frobnicate"], env=env)
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(error_lines(result), result.stdout + result.stderr)
        self.assertFalse(self.calls.exists())

    def test_installer_stops_when_the_console_is_unreachable(self):
        env = self.stub_environment(failing=("ssh",))
        before = repo_snapshot()
        result = run(["bash", "install.sh", "--host", "127.0.0.1"], env=env)
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(error_lines(result), result.stdout + result.stderr)
        self.assertEqual(before, repo_snapshot())
        self.assertEqual(list(self.tmpdir.iterdir()), [],
                         "the askpass helper must be removed on exit")


class ServiceScriptTests(unittest.TestCase):
    """The user service script must report and reject without side effects."""

    def test_unknown_argument_prints_usage_and_fails(self):
        result = run(["sh", "service/knulliwebdrop", "frobnicate"])
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("start", result.stdout + result.stderr)

    def test_status_reports_one_of_two_states(self):
        result = run(["sh", "service/knulliwebdrop", "status"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(result.stdout.strip(), ("en marcha", "parado"))


class ShowUrlTests(unittest.TestCase):
    """show_url.py must print the address and hand it to EmulationStation."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.state = self.tmp / "state"
        self.state.mkdir()

    def write_token(self, token="AbC-_123"):
        (self.state / "token").write_text(token + "\n", encoding="utf-8")

    @staticmethod
    def closed_port():
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            return sock.getsockname()[1]

    def run_show_url(self, es_api):
        return run([sys.executable, str(SHOW_URL), "--state-dir", str(self.state),
                    "--port", "8080", "--es-api", es_api])

    def test_prints_the_url_and_posts_it_to_the_message_box(self):
        self.write_token()
        server = ThreadingHTTPServer(("127.0.0.1", 0), _MessageBoxRecorder)
        server.recorded = []
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join, 5)
        self.addCleanup(server.shutdown)

        result = self.run_show_url(f"http://127.0.0.1:{server.server_address[1]}")

        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual(len(lines), 2, result.stdout)
        self.assertEqual(lines[0], "KNULLI WebDrop")
        self.assertRegex(lines[1], r"^http://\d{1,3}(?:\.\d{1,3}){3}:8080/\?token=AbC-_123$")
        self.assertEqual(len(server.recorded), 1)
        path, content_type, body = server.recorded[0]
        self.assertEqual(path, "/messagebox")
        self.assertEqual(content_type, "text/plain")
        self.assertEqual(body.decode("utf-8"), "\n".join(lines))

    def test_survives_an_unreachable_emulationstation(self):
        self.write_token()
        result = self.run_show_url(f"http://127.0.0.1:{self.closed_port()}")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("?token=AbC-_123", result.stdout)

    def test_without_a_token_it_fails(self):
        result = self.run_show_url(f"http://127.0.0.1:{self.closed_port()}")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("token", result.stdout.lower())
        self.assertNotIn("http://", result.stdout)


if __name__ == "__main__":
    unittest.main()
