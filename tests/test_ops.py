"""Tests for the operations package: service, launcher, installer and README.

Every test exercises the real files of the repository. Nothing here contacts the
console: the installer's ssh, rsync and setsid commands are replaced by local
stubs that record whether they were called.
"""

import ast
import os
import shutil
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
WATCHED_FOLDERS = ("service", "tools", "assets", "knulli_webdrop", "tests")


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


SSH_STUB = '''#!__PYTHON__
import os
import subprocess
import sys

with open(os.environ["STUB_SSH_LOG"], "a", encoding="utf-8") as handle:
    handle.write(repr(sys.argv[1:]) + "\\n")

args = sys.argv[1:]
index = 0
while index < len(args) and args[index].startswith("-"):
    if args[index] == "-o":
        index += 2
    else:
        index += 1
index += 1  # the user@host argument
rest = args[index:]

root = os.environ["STUB_ROOT"]


def rewrite(text):
    return text.replace("/userdata", root + "/userdata").replace("/var/run", root + "/var/run")


env = dict(os.environ)
env["PATH"] = os.environ["STUB_BIN"] + os.pathsep + env.get("PATH", "")
if rest == ["sh -s"]:
    script = rewrite(sys.stdin.read())
    completed = subprocess.run(["sh", "-s"], input=script, text=True, env=env)
else:
    command = " ".join(rewrite(part) for part in rest)
    completed = subprocess.run(["sh", "-c", command], env=env)
sys.exit(completed.returncode)
'''

CURL_STUB = '''#!__PYTHON__
import os
import sys

args = sys.argv[1:]
with open(os.environ["STUB_CURL_LOG"], "a", encoding="utf-8") as handle:
    handle.write(repr(args) + "\\n")

if "--data-binary" in args:
    sys.stdin.read()

url = args[-1] if args else ""
if "%{http_code}" in args:
    sys.stdout.write(os.environ.get("STUB_POLL_CODE", "200"))
    sys.exit(0)
if "addgames" in url and "--fail" in args and os.environ.get("STUB_ADDGAMES_EXIT"):
    sys.exit(int(os.environ["STUB_ADDGAMES_EXIT"]))
if "removegames" in url and "--fail" in args and os.environ.get("STUB_REMOVEGAMES_EXIT"):
    sys.exit(int(os.environ["STUB_REMOVEGAMES_EXIT"]))
sys.exit(0)
'''

SETTINGS_GET_STUB = '''#!__PYTHON__
import os
import sys

conf = os.path.join(os.environ["STUB_ROOT"], "userdata", "system", "batocera.conf")
key = sys.argv[1]
value = None
try:
    with open(conf, encoding="utf-8") as handle:
        for line in handle:
            line = line.rstrip("\\n")
            if line.startswith(key + "="):
                value = line[len(key) + 1:]
except OSError:
    pass
if value is None:
    sys.exit(1)
sys.stdout.write(value + "\\n")
'''

SETTINGS_SET_STUB = '''#!__PYTHON__
import os
import sys

conf = os.path.join(os.environ["STUB_ROOT"], "userdata", "system", "batocera.conf")
key, value = sys.argv[1], sys.argv[2]
lines = []
if os.path.exists(conf):
    with open(conf, encoding="utf-8") as handle:
        lines = [line.rstrip("\\n") for line in handle]
result = []
written = False
for line in lines:
    if line.startswith(key + "="):
        result.append(key + "=" + value)
        written = True
    else:
        result.append(line)
if not written:
    result.append(key + "=" + value)
with open(conf, "w", encoding="utf-8") as handle:
    handle.write("\\n".join(result) + "\\n")
'''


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
        self.assertIn("knulli_webdrop", modules)
        self.assertLessEqual(modules, set(sys.stdlib_module_names) | {"knulli_webdrop"})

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


class ServiceLifecycleTests(unittest.TestCase):
    """The service script drives start-stop-daemon with the pinned arguments."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        self.calls = self.tmp / "calls"
        # mkdir is stubbed so that "start" never creates /userdata on this PC.
        self.write_stub(
            "mkdir",
            "#!/bin/sh\n"
            f'printf "mkdir %s\\n" "$*" >> "{self.calls}"\n'
            "exit 0\n",
        )
        self.write_stub(
            "start-stop-daemon",
            "#!/bin/sh\n"
            f'printf "start-stop-daemon %s\\n" "$*" >> "{self.calls}"\n'
            'case " $* " in\n'
            '    *" --status "*) exit "${STUB_STATUS_EXIT:-1}" ;;\n'
            '    *" --start "*) exit "${STUB_START_EXIT:-0}" ;;\n'
            '    *" --stop "*) exit "${STUB_STOP_EXIT:-0}" ;;\n'
            "esac\n"
            "exit 0\n",
        )

    def write_stub(self, name, body):
        path = self.bin / name
        path.write_text(body, encoding="utf-8")
        path.chmod(0o755)

    def environment(self, **overrides):
        env = dict(os.environ)
        env["PATH"] = f"{self.bin}{os.pathsep}{env.get('PATH', '')}"
        env["STUB_STATUS_EXIT"] = "1"
        env.update(overrides)
        return env

    def service(self, *args, **overrides):
        return run(["sh", "service/knulliwebdrop", *args], env=self.environment(**overrides))

    def recorded(self):
        if not self.calls.exists():
            return []
        return self.calls.read_text(encoding="utf-8").splitlines()

    def test_start_uses_the_pinned_paths_and_arguments(self):
        result = self.service("start")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")
        calls = self.recorded()
        self.assertIn("mkdir -p /userdata/system/logs", calls)
        self.assertIn(
            "start-stop-daemon --start --quiet --background --make-pidfile "
            "--pidfile /var/run/knulliwebdrop.pid "
            "--chdir /userdata/system/tools/knulli-webdrop "
            "--output /userdata/system/logs/knulli-webdrop.log "
            "--exec /usr/bin/python3 -- -m knulli_webdrop --port 8080",
            calls,
        )

    def test_start_when_already_running_does_not_start_a_second_copy(self):
        pidfile = self.tmp / "knulliwebdrop.pid"
        pidfile.write_text("123\n", encoding="utf-8")
        result = self.service(
            "start", KNULLI_WEBDROP_PIDFILE=str(pidfile), STUB_STATUS_EXIT="0"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "knulli-webdrop ya está en marcha")
        calls = self.recorded()
        self.assertIn(f"start-stop-daemon --status --pidfile {pidfile}", calls)
        self.assertFalse(any(" --start " in line for line in calls), calls)

    def test_start_over_a_stale_pidfile_still_starts(self):
        pidfile = self.tmp / "knulliwebdrop.pid"
        pidfile.write_text("123\n", encoding="utf-8")
        result = self.service(
            "start", KNULLI_WEBDROP_PIDFILE=str(pidfile), STUB_STATUS_EXIT="1"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(any(" --start " in line for line in self.recorded()))

    def test_stop_invokes_stop_with_remove_pidfile(self):
        pidfile = self.tmp / "knulliwebdrop.pid"
        pidfile.write_text("123\n", encoding="utf-8")
        result = self.service("stop", KNULLI_WEBDROP_PIDFILE=str(pidfile))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(
            f"start-stop-daemon --stop --quiet --pidfile {pidfile} --remove-pidfile",
            self.recorded(),
        )

    def test_restart_stops_then_starts(self):
        pidfile = self.tmp / "knulliwebdrop.pid"
        pidfile.write_text("123\n", encoding="utf-8")
        result = self.service("restart", KNULLI_WEBDROP_PIDFILE=str(pidfile))
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.recorded()
        stop_line = (
            f"start-stop-daemon --stop --quiet --pidfile {pidfile} --remove-pidfile"
        )
        starts = [line for line in calls if " --start " in line]
        self.assertIn(stop_line, calls)
        self.assertEqual(len(starts), 1, calls)
        self.assertLess(calls.index(stop_line), calls.index(starts[0]))

    def test_status_reports_running_and_stopped(self):
        pidfile = self.tmp / "knulliwebdrop.pid"
        stopped = self.service("status", KNULLI_WEBDROP_PIDFILE=str(pidfile))
        self.assertEqual(stopped.returncode, 0, stopped.stderr)
        self.assertEqual(stopped.stdout.strip(), "parado")
        pidfile.write_text("123\n", encoding="utf-8")
        running = self.service(
            "status", KNULLI_WEBDROP_PIDFILE=str(pidfile), STUB_STATUS_EXIT="0"
        )
        self.assertEqual(running.returncode, 0, running.stderr)
        self.assertEqual(running.stdout.strip(), "en marcha")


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
                    "--port", "8080", "--es-api", es_api, "--print-only"])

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

    def test_with_a_non_utf8_token_it_reports_a_missing_token(self):
        (self.state / "token").write_bytes(b"\xff\xfe\x00bad")
        result = self.run_show_url(f"http://127.0.0.1:{self.closed_port()}")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("token", result.stdout.lower())
        self.assertNotIn("http://", result.stdout)


class RemoteInstallTests(unittest.TestCase):
    """install.sh runs its remote scripts against a temporary fake console.

    The ssh stub executes the remote script locally with /userdata and /var/run
    rewritten into a temporary root, so the real remote steps (settings, service
    start, EmulationStation API calls) can be observed without a console.
    """

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        self.root = self.tmp / "root"
        self.root.mkdir()
        self.tmpdir = self.tmp / "tmp"
        self.tmpdir.mkdir()
        self.ssh_log = self.tmp / "ssh.log"
        self.curl_log = self.tmp / "curl.log"
        self.rsync_log = self.tmp / "rsync.log"
        python = sys.executable
        self.write_stub("setsid", '#!/bin/sh\nexec "$@"\n')
        self.write_stub(
            "rsync",
            "#!/bin/sh\n"
            f'for arg in "$@"; do printf "arg:%s\\n" "$arg" >> "{self.rsync_log}"; done\n'
            f'printf "end\\n" >> "{self.rsync_log}"\n'
            "exit 0\n",
        )
        self.write_stub(
            "start-stop-daemon",
            "#!/bin/sh\n"
            'action=""\n'
            'pidfile=""\n'
            "while [ $# -gt 0 ]; do\n"
            "    case $1 in\n"
            "        --status | --start | --stop) action=$1 ;;\n"
            "        --pidfile) pidfile=$2; shift ;;\n"
            "    esac\n"
            "    shift\n"
            "done\n"
            "case $action in\n"
            "    --status)\n"
            '        [ -n "$pidfile" ] && [ -f "$pidfile" ]\n'
            "        exit $?\n"
            "        ;;\n"
            "    --start)\n"
            '        [ -n "$pidfile" ] && printf \'4242\\n\' > "$pidfile"\n'
            '        mkdir -p "$STUB_ROOT/userdata/system/tools/knulli-webdrop"\n'
            '        token="$STUB_ROOT/userdata/system/tools/knulli-webdrop/token"\n'
            '        [ -f "$token" ] || printf \'FAKE-TOKEN\\n\' > "$token"\n'
            "        exit 0\n"
            "        ;;\n"
            "    --stop)\n"
            '        [ -n "$pidfile" ] && rm -f "$pidfile"\n'
            "        exit 0\n"
            "        ;;\n"
            "esac\n"
            "exit 0\n",
        )
        for name, body in (
            ("ssh", SSH_STUB),
            ("curl", CURL_STUB),
            ("knulli-settings-get", SETTINGS_GET_STUB),
            ("knulli-settings-set", SETTINGS_SET_STUB),
        ):
            self.write_stub(name, body.replace("__PYTHON__", python))

    def write_stub(self, name, body):
        path = self.bin / name
        path.write_text(body, encoding="utf-8")
        path.chmod(0o755)

    def environment(self, **overrides):
        env = dict(os.environ)
        env["PATH"] = f"{self.bin}{os.pathsep}{env.get('PATH', '')}"
        env["TMPDIR"] = str(self.tmpdir)
        env["STUB_ROOT"] = str(self.root)
        env["STUB_BIN"] = str(self.bin)
        env["STUB_SSH_LOG"] = str(self.ssh_log)
        env["STUB_CURL_LOG"] = str(self.curl_log)
        env.update(overrides)
        return env

    def build_fake_console(self):
        """An installed app tree and settings file inside the temporary root."""
        userdata = self.root / "userdata"
        app = userdata / "system" / "tools" / "knulli-webdrop"
        for sub in ("service", "tools", "assets"):
            (app / sub).mkdir(parents=True)
        service_text = SERVICE.read_text(encoding="utf-8")
        service_text = service_text.replace("/userdata", str(userdata)).replace(
            "/var/run", str(self.root / "var" / "run")
        )
        (app / "service" / "knulliwebdrop").write_text(service_text, encoding="utf-8")
        shutil.copy(LAUNCHER, app / "tools" / LAUNCHER.name)
        (app / "assets" / "knulli-webdrop.png").write_bytes(b"PNG")
        (userdata / "system" / "services").mkdir(parents=True)
        (userdata / "system" / "batocera.conf").write_text(
            "system.services=other-service\n", encoding="utf-8"
        )
        (userdata / "roms" / "tools").mkdir(parents=True)
        (self.root / "var" / "run").mkdir(parents=True)
        return userdata

    def install(self, *args, **overrides):
        return run(
            ["bash", "install.sh", "--host", "127.0.0.1", *args],
            env=self.environment(**overrides),
        )

    def curl_calls(self):
        if not self.curl_log.exists():
            return []
        return [
            ast.literal_eval(line)
            for line in self.curl_log.read_text(encoding="utf-8").splitlines()
        ]

    def rsync_calls(self):
        if not self.rsync_log.exists():
            return []
        calls = []
        for line in self.rsync_log.read_text(encoding="utf-8").splitlines():
            if line.startswith("arg:"):
                calls.append(line[len("arg:"):])
            elif line == "end":
                calls.append(None)
        # Split the flat argument stream into one list per invocation.
        result = [[]]
        for item in calls:
            if item is None:
                result.append([])
            else:
                result[-1].append(item)
        return [call for call in result if call]

    def ssh_calls(self):
        if not self.ssh_log.exists():
            return []
        return [
            ast.literal_eval(line)
            for line in self.ssh_log.read_text(encoding="utf-8").splitlines()
        ]

    def service_commands(self):
        """The service-script actions the installer asked for over ssh."""
        actions = []
        for call in self.ssh_calls():
            for arg in call:
                if isinstance(arg, str) and "services/knulliwebdrop " in arg:
                    actions.append(arg.rsplit(" ", 1)[-1])
        return actions

    def test_fresh_install_restarts_the_service_and_prints_the_url(self):
        self.build_fake_console()
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(error_lines(result), [], result.stdout + result.stderr)
        self.assertIn("http://127.0.0.1:8080/?token=FAKE-TOKEN", result.stdout)
        self.assertEqual(self.service_commands(), ["restart"])
        pidfile = self.root / "var" / "run" / "knulliwebdrop.pid"
        self.assertTrue(pidfile.is_file(), "the service must end up running")
        calls = self.curl_calls()
        polls = [args for args in calls if any("%{http_code}" in a for a in args)]
        self.assertEqual(len(polls), 1, calls)
        self.assertIn("http://127.0.0.1:8080/", polls[0])

    def test_reinstall_restarts_an_already_running_service(self):
        userdata = self.build_fake_console()
        pidfile = self.root / "var" / "run" / "knulliwebdrop.pid"
        pidfile.write_text("4242\n", encoding="utf-8")
        token = userdata / "system" / "tools" / "knulli-webdrop" / "token"
        token.write_text("OLD-TOKEN\n", encoding="utf-8")
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(error_lines(result), [], result.stdout + result.stderr)
        self.assertIn("http://127.0.0.1:8080/?token=OLD-TOKEN", result.stdout)
        self.assertEqual(self.service_commands(), ["restart"])
        self.assertEqual(token.read_text(encoding="utf-8"), "OLD-TOKEN\n")
        self.assertTrue(pidfile.is_file(), "the restarted service must be running")
        calls = self.curl_calls()
        polls = [args for args in calls if any("%{http_code}" in a for a in args)]
        self.assertEqual(len(polls), 1, calls)

    def test_rsync_does_not_transfer_attributes_that_exfat_rejects(self):
        self.build_fake_console()
        result = self.install(STUB_ADDGAMES_EXIT="22")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        calls = self.rsync_calls()
        self.assertEqual(len(calls), 1, calls)
        args = calls[0]
        for flag in ("--no-owner", "--no-group", "--no-perms"):
            with self.subTest(flag=flag):
                self.assertIn(flag, args)
        for pattern in ("__pycache__", "*.pyc", "staging", "token"):
            with self.subTest(exclude=pattern):
                self.assertTrue(
                    any(
                        args[index] == "--exclude" and args[index + 1] == pattern
                        for index in range(len(args) - 1)
                    ),
                    args,
                )
        self.assertNotIn("--delete", args)
        self.assertNotIn("--delete-excluded", args)
        # The remote service and the launcher carry an explicit chmod +x.
        userdata = self.root / "userdata"
        for installed in (
            userdata / "system" / "services" / "knulliwebdrop",
            userdata / "roms" / "tools" / "KNULLI WebDrop.sh",
        ):
            with self.subTest(installed=installed.name):
                self.assertTrue(installed.is_file(), installed)
                self.assertTrue(installed.stat().st_mode & 0o111, installed)

    def test_a_failing_addgames_post_makes_the_installer_fail(self):
        self.build_fake_console()
        result = self.install(STUB_ADDGAMES_EXIT="22")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        errors = error_lines(result)
        self.assertTrue(errors, result.stdout + result.stderr)
        self.assertIn("adding the Tools entry", errors[0])
        calls = self.curl_calls()
        self.assertTrue(any("%{http_code}" in args for args in calls), calls)
        addgames = [args for args in calls if any("addgames" in arg for arg in args)]
        self.assertEqual(len(addgames), 1, calls)
        self.assertIn("-s", addgames[0])
        self.assertIn("--fail", addgames[0])
        self.assertIn("http://127.0.0.1:1234/addgames/tools", addgames[0])

    def test_uninstall_ignores_a_gamelist_entry_that_only_matches_as_a_regex(self):
        userdata = self.build_fake_console()
        tools = userdata / "roms" / "tools"
        shutil.copy(LAUNCHER, tools / LAUNCHER.name)
        (tools / "gamelist.xml").write_text(
            '<?xml version="1.0"?>\n'
            "<gameList><game><path>./KNULLI WebDropXsh</path></game></gameList>\n",
            encoding="utf-8",
        )
        app_service = userdata / "system" / "tools" / "knulli-webdrop" / "service"
        shutil.copy(
            app_service / "knulliwebdrop",
            userdata / "system" / "services" / "knulliwebdrop",
        )
        result = self.install("--uninstall")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(error_lines(result), [], result.stdout + result.stderr)
        calls = self.curl_calls()
        self.assertFalse(
            any("removegames" in arg for args in calls for arg in args), calls
        )

    def test_a_failing_removegames_post_makes_uninstall_fail(self):
        userdata = self.build_fake_console()
        tools = userdata / "roms" / "tools"
        shutil.copy(LAUNCHER, tools / LAUNCHER.name)
        (tools / "images").mkdir()
        (tools / "images" / "knulli-webdrop.png").write_bytes(b"PNG")
        (tools / "gamelist.xml").write_text(
            '<?xml version="1.0"?>\n'
            "<gameList><game><path>./KNULLI WebDrop.sh</path>"
            "<name>KNULLI WebDrop</name></game></gameList>\n",
            encoding="utf-8",
        )
        app_service = userdata / "system" / "tools" / "knulli-webdrop" / "service"
        shutil.copy(
            app_service / "knulliwebdrop",
            userdata / "system" / "services" / "knulliwebdrop",
        )
        result = self.install("--uninstall", "--port", "9999", STUB_REMOVEGAMES_EXIT="22")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        errors = error_lines(result)
        self.assertTrue(errors, result.stdout + result.stderr)
        self.assertIn("removing the Tools entry", errors[0])
        calls = self.curl_calls()
        removegames = [args for args in calls if any("removegames" in arg for arg in args)]
        self.assertEqual(len(removegames), 1, calls)
        self.assertIn("-s", removegames[0])
        self.assertIn("--fail", removegames[0])
        self.assertIn("http://127.0.0.1:1234/removegames/tools", removegames[0])


if __name__ == "__main__":
    unittest.main()
