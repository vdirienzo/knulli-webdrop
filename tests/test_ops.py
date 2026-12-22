"""Tests for the operations package: launcher, installer and README.

Every test exercises the real files of the repository. Nothing here contacts the
console: the installer's ssh, rsync and setsid commands are replaced by local
stubs that record whether they were called.
"""

import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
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
    body = sys.stdin.read()
    with open(os.environ["STUB_CURL_BODY"], "a", encoding="utf-8") as handle:
        handle.write(body + "\\n---\\n")

url = args[-1] if args else ""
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

RSYNC_STUB = '''#!__PYTHON__
import os
import shutil
import sys

args = sys.argv[1:]
with open(os.environ["STUB_RSYNC_LOG"], "a", encoding="utf-8") as handle:
    for arg in args:
        handle.write("arg:" + arg + "\\n")
    handle.write("end\\n")

dest = os.path.join(
    os.environ["STUB_ROOT"], "userdata", "system", "tools", "knulli-webdrop"
)
os.makedirs(dest, exist_ok=True)
for arg in args:
    base = os.path.basename(arg)
    if base not in ("knulli_webdrop", "tools", "assets") or not os.path.isdir(arg):
        continue
    target = os.path.join(dest, base)
    os.makedirs(target, exist_ok=True)
    for entry in os.listdir(arg):
        if entry == "__pycache__" or entry.endswith(".pyc"):
            continue
        source = os.path.join(arg, entry)
        destination = os.path.join(target, entry)
        if os.path.isdir(source):
            shutil.copytree(source, destination, dirs_exist_ok=True)
        else:
            shutil.copy2(source, destination)
sys.exit(0)
'''

PYTHON_STUB = '''#!__PYTHON__
import os
import sys

args = sys.argv[1:]
with open(os.environ["STUB_PYTHON_LOG"], "a", encoding="utf-8") as handle:
    handle.write(repr(args) + "\\n")

if "-m" in args and "knulli_webdrop" in args and "--check" in args:
    output = os.environ.get("STUB_CHECK_OUTPUT", "")
    if output:
        sys.stderr.write(output)
    sys.exit(int(os.environ.get("STUB_CHECK_EXIT", "0")))
os.execv(os.environ["REAL_PYTHON"], [os.environ["REAL_PYTHON"]] + args)
'''


class RepositoryFileTests(unittest.TestCase):
    """The shipped files must exist, parse and document themselves."""

    def test_shell_syntax(self):
        commands = (
            ["bash", "-n", "install.sh"],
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

    def test_bundled_service_script_is_gone(self):
        self.assertFalse(SERVICE.exists(), f"{SERVICE} must be removed in v2")

    def test_launcher_runs_the_app_without_a_service(self):
        text = LAUNCHER.read_text(encoding="utf-8")
        self.assertIn(
            "exec /usr/bin/python3 /userdata/system/tools/knulli-webdrop/tools/show_url.py",
            text,
        )
        self.assertNotIn("/userdata/system/services", text)
        self.assertNotIn("knulliwebdrop start", text)

    def test_show_url_imports_stdlib_and_package(self):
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

    def test_show_url_calls_main_in_screen_mode(self):
        script = (
            "import runpy, sys, types\n"
            "calls = []\n"
            "pkg = types.ModuleType('knulli_webdrop')\n"
            "pkg.__path__ = []\n"
            "main_mod = types.ModuleType('knulli_webdrop.__main__')\n"
            "def main(argv=None):\n"
            "    calls.append(argv)\n"
            "    return 7\n"
            "main_mod.main = main\n"
            "sys.modules['knulli_webdrop'] = pkg\n"
            "sys.modules['knulli_webdrop.__main__'] = main_mod\n"
            "path = sys.argv[1]\n"
            "sys.argv = [path]\n"
            "try:\n"
            "    runpy.run_path(path, run_name='__main__')\n"
            "except SystemExit as error:\n"
            "    code = error.code\n"
            "else:\n"
            "    code = None\n"
            "print(repr(calls))\n"
            "print(repr(code))\n"
        )
        with tempfile.TemporaryDirectory() as cache:
            result = run(
                [sys.executable, "-c", script, str(SHOW_URL)],
                env=dict(os.environ, PYTHONPYCACHEPREFIX=cache),
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual(lines, ["[['--screen']]", "7"], result.stdout)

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

    def test_uninstall_dry_run(self):
        env = self.stub_environment()
        result = run(
            ["bash", "install.sh", "--dry-run", "--uninstall", "--host", "127.0.0.1"],
            env=env,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        plan = [line for line in result.stdout.splitlines() if line.startswith("[dry-run]")]
        self.assertGreaterEqual(len(plan), 4, result.stdout)
        self.assertFalse(self.calls.exists(), "the dry run must not connect to anything")

    def test_installer_help_documents_every_option(self):
        env = self.stub_environment()
        result = run(["bash", "install.sh", "--help"], env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        for option in ("--host", "--user", "--password", "--port", "--no-tools",
                       "--uninstall", "--dry-run"):
            with self.subTest(option=option):
                self.assertIn(option, result.stdout)
        self.assertIn("config", result.stdout)
        self.assertIn("1024", result.stdout)
        self.assertIn("1234", result.stdout)
        self.assertNotIn("service/knulliwebdrop", result.stdout)
        self.assertFalse(self.calls.exists(), "--help must not connect to anything")

    def test_installer_rejects_an_unknown_option(self):
        env = self.stub_environment()
        result = run(["bash", "install.sh", "--frobnicate"], env=env)
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(error_lines(result), result.stdout + result.stderr)
        self.assertFalse(self.calls.exists())

    def test_installer_validates_the_port_range(self):
        env = self.stub_environment()
        for bad in ("0", "80", "1023", "1234", "65536", "70000", "abc", ""):
            with self.subTest(port=bad):
                result = run(
                    ["bash", "install.sh", "--dry-run", "--host", "127.0.0.1",
                     "--port", bad],
                    env=env,
                )
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertTrue(error_lines(result), result.stdout + result.stderr)
        for good in ("1024", "8080", "65535"):
            with self.subTest(port=good):
                result = run(
                    ["bash", "install.sh", "--dry-run", "--host", "127.0.0.1",
                     "--port", good],
                    env=env,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn(f"port {good}", result.stdout)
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


class RemoteInstallTests(unittest.TestCase):
    """install.sh runs its remote scripts against a temporary fake console.

    The ssh stub executes the remote script locally with /userdata and /var/run
    rewritten into a temporary root, so the real remote steps (settings, config,
    check, EmulationStation API calls) can be observed without a console.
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
        self.curl_body = self.tmp / "curl-body.log"
        self.rsync_log = self.tmp / "rsync.log"
        self.python_log = self.tmp / "python.log"
        self.legacy_log = self.tmp / "legacy.log"
        python = sys.executable
        self.write_stub("setsid", '#!/bin/sh\nexec "$@"\n')
        for name, body in (
            ("rsync", RSYNC_STUB),
            ("ssh", SSH_STUB),
            ("curl", CURL_STUB),
            ("python3", PYTHON_STUB),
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
        env["STUB_CURL_BODY"] = str(self.curl_body)
        env["STUB_RSYNC_LOG"] = str(self.rsync_log)
        env["STUB_PYTHON_LOG"] = str(self.python_log)
        env["STUB_LEGACY_LOG"] = str(self.legacy_log)
        env["REAL_PYTHON"] = sys.executable
        env.update(overrides)
        return env

    def build_fake_console(self, *, legacy_service=True, legacy_port=8080,
                           config=None, system_services="other-service",
                           token="OLD-TOKEN", legacy_app_service=True):
        """An installed app tree and settings file inside the temporary root."""
        userdata = self.root / "userdata"
        services = userdata / "system" / "services"
        services.mkdir(parents=True, exist_ok=True)
        conf = userdata / "system" / "batocera.conf"
        if system_services is None:
            if conf.exists():
                conf.unlink()
        else:
            conf.write_text(f"system.services={system_services}\n", encoding="utf-8")
        tools = userdata / "roms" / "tools"
        tools.mkdir(parents=True, exist_ok=True)
        (self.root / "var" / "run").mkdir(parents=True, exist_ok=True)
        app = userdata / "system" / "tools" / "knulli-webdrop"
        app.mkdir(parents=True, exist_ok=True)
        if legacy_service:
            service_path = services / "knulliwebdrop"
            service_path.write_text(
                "#!/bin/sh\n"
                f"PORT={legacy_port}\n"
                'printf "legacy:%s\\n" "$1" >> "$STUB_LEGACY_LOG"\n'
                "exit 0\n",
                encoding="utf-8",
            )
            service_path.chmod(0o755)
            if legacy_app_service:
                (app / "service").mkdir(parents=True, exist_ok=True)
                shutil.copy(service_path, app / "service" / "knulliwebdrop")
        if token is not None:
            (app / "token").write_text(token + "\n", encoding="utf-8")
        if config is not None:
            (app / "config.json").write_text(json.dumps(config), encoding="utf-8")
        return userdata

    def app_dir(self):
        return self.root / "userdata" / "system" / "tools" / "knulli-webdrop"

    def config(self):
        return json.loads((self.app_dir() / "config.json").read_text(encoding="utf-8"))

    def batocera_conf(self):
        path = self.root / "userdata" / "system" / "batocera.conf"
        if not path.exists():
            return ""
        return path.read_text(encoding="utf-8")

    def install(self, *args, **overrides):
        return run(
            ["bash", "install.sh", "--host", "127.0.0.1", *args],
            env=self.environment(**overrides),
        )

    def read_log(self, path, parser=ast.literal_eval):
        if not path.exists():
            return []
        return [
            parser(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line
        ]

    def curl_calls(self):
        return self.read_log(self.curl_log)

    def curl_bodies(self):
        if not self.curl_body.exists():
            return []
        return [
            chunk
            for chunk in self.curl_body.read_text(encoding="utf-8").split("\n---\n")
            if chunk.strip()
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
        return self.read_log(self.ssh_log)

    def python_calls(self):
        return self.read_log(self.python_log)

    def legacy_actions(self):
        if not self.legacy_log.exists():
            return []
        return self.legacy_log.read_text(encoding="utf-8").splitlines()

    def spawn_process(self, *extra_args):
        process = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(60)", *extra_args]
        )
        self.addCleanup(self.stop_process, process)
        return process

    @staticmethod
    def stop_process(process):
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=3)

    def write_pidfile(self, pid):
        pidfile = self.root / "var" / "run" / "knulliwebdrop.pid"
        pidfile.write_text(f"{pid}\n", encoding="utf-8")
        return pidfile

    def add_tools_entry_files(self, gamelist=True):
        userdata = self.root / "userdata"
        tools = userdata / "roms" / "tools"
        tools.mkdir(parents=True, exist_ok=True)
        shutil.copy(LAUNCHER, tools / LAUNCHER.name)
        (tools / "images").mkdir(exist_ok=True)
        (tools / "images" / "knulli-webdrop.png").write_bytes(b"PNG")
        if gamelist:
            (tools / "gamelist.xml").write_text(
                '<?xml version="1.0"?>\n'
                "<gameList><game><path>./KNULLI WebDrop.sh</path>"
                "<name>KNULLI WebDrop</name></game></gameList>\n",
                encoding="utf-8",
            )
        return tools

    def test_fresh_install_writes_default_config_runs_check_and_prints_url(self):
        userdata = self.build_fake_console(legacy_service=False, token=None)
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(error_lines(result), [], result.stdout + result.stderr)

        config = self.config()
        self.assertEqual(config["schema"], 1)
        self.assertEqual(config["port"], 8080)
        self.assertIs(config["pin_enabled"], False)
        self.assertEqual(config["language"], "es")
        self.assertEqual(config["theme"], "cyberpunk")

        services = userdata / "system" / "services"
        self.assertFalse((services / "knulliwebdrop").exists())
        self.assertNotIn("knulliwebdrop", self.batocera_conf())
        self.assertIn("other-service", self.batocera_conf())
        app = self.app_dir()
        self.assertFalse((app / "token").exists())
        self.assertFalse((app / "service").exists())

        tools = userdata / "roms" / "tools"
        launcher = tools / LAUNCHER.name
        self.assertTrue(launcher.is_file(), launcher)
        self.assertTrue(launcher.stat().st_mode & 0o111, launcher)
        self.assertTrue((tools / "images" / "knulli-webdrop.png").is_file())

        checks = [call for call in self.python_calls() if "--check" in call]
        self.assertEqual(
            checks,
            [["-m", "knulli_webdrop", "--check", "--state-dir", str(app)]],
        )

        calls = self.curl_calls()
        self.assertTrue(calls, calls)
        self.assertTrue(
            all(any("addgames" in arg for arg in call) for call in calls), calls
        )
        self.assertFalse(
            any(any("%{http_code}" in arg for arg in call) for call in calls), calls
        )

        self.assertIn("http://127.0.0.1:8080/", result.stdout)
        self.assertNotIn("?token=", result.stdout)
        self.assertNotIn("token", result.stdout.lower())
        self.assertNotIn("?pin=", result.stdout)
        self.assertIsNone(re.search(r"\b\d{3} \d{3}\b", result.stdout))
        self.assertIn("not running", result.stdout.lower())
        self.assertIn("Tools > KNULLI WebDrop", result.stdout)
        self.assertIn("Closing", result.stdout)

    def test_no_tools_skips_the_tools_entry(self):
        userdata = self.build_fake_console(legacy_service=False, token=None)
        result = self.install("--no-tools")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        tools = userdata / "roms" / "tools"
        self.assertFalse((tools / LAUNCHER.name).exists())
        self.assertEqual(self.curl_calls(), [])
        self.assertIn("No Tools entry", result.stdout)
        self.assertIn("http://127.0.0.1:8080/", result.stdout)

    def test_port_option_writes_config_and_prints_that_port(self):
        self.build_fake_console(legacy_service=False, token=None)
        result = self.install("--port", "9123")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.config()["port"], 9123)
        self.assertIn("http://127.0.0.1:9123/", result.stdout)
        set_ports = [call for call in self.python_calls() if "set-port" in call]
        self.assertEqual(
            set_ports,
            [[
                "-m",
                "knulli_webdrop.config",
                "set-port",
                "9123",
                "--state-dir",
                str(self.app_dir()),
            ]],
        )

    def test_migration_stops_legacy_service_removes_it_and_migrates_port(self):
        userdata = self.build_fake_console(
            legacy_service=True,
            legacy_port=9000,
            token="OLD-TOKEN",
            system_services="first knulliwebdrop second",
        )
        app = self.app_dir()
        process = self.spawn_process("knulli_webdrop")
        pidfile = self.write_pidfile(process.pid)
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(error_lines(result), [], result.stdout + result.stderr)

        self.assertIn("legacy:stop", self.legacy_actions())
        process.wait(timeout=3)
        self.assertIsNotNone(process.poll())
        self.assertFalse(pidfile.exists())

        self.assertFalse((userdata / "system" / "services" / "knulliwebdrop").exists())
        self.assertFalse((app / "service" / "knulliwebdrop").exists())
        self.assertFalse((app / "service").exists())
        self.assertFalse((app / "token").exists())
        self.assertEqual(self.config()["port"], 9000)
        self.assertNotIn("knulliwebdrop", self.batocera_conf())
        self.assertIn("system.services=first second", self.batocera_conf())
        self.assertIn("http://127.0.0.1:9000/", result.stdout)
        self.assertNotIn("OLD-TOKEN", result.stdout)
        self.assertNotIn("token", result.stdout.lower())

    def test_migration_falls_back_to_8080_for_a_reserved_legacy_port(self):
        self.build_fake_console(legacy_service=True, legacy_port=1234, token=None)
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.config()["port"], 8080)
        self.assertIn("http://127.0.0.1:8080/", result.stdout)

    def test_reinstall_preserves_existing_config_without_port(self):
        existing = {
            "schema": 1,
            "port": 9321,
            "pin_enabled": True,
            "language": "en",
            "theme": "matrix",
            "custom": "keep",
        }
        self.build_fake_console(
            legacy_service=True, legacy_port=9000, config=existing, token="OLD-TOKEN"
        )
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.config(), existing)
        self.assertIn("http://127.0.0.1:9321/", result.stdout)
        self.assertNotIn("http://127.0.0.1:9000/", result.stdout)
        set_ports = [call for call in self.python_calls() if "set-port" in call]
        self.assertEqual(set_ports, [])

    def test_reinstall_with_port_updates_only_the_port(self):
        existing = {
            "schema": 1,
            "port": 9321,
            "pin_enabled": True,
            "language": "en",
            "theme": "matrix",
            "custom": "keep",
        }
        self.build_fake_console(
            legacy_service=False, config=existing, token=None
        )
        result = self.install("--port", "9555")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        updated = self.config()
        self.assertEqual(updated["port"], 9555)
        for key in ("schema", "pin_enabled", "language", "theme", "custom"):
            self.assertEqual(updated[key], existing[key])
        self.assertIn("http://127.0.0.1:9555/", result.stdout)

    def test_rsync_uses_exfat_safe_flags_and_excludes_user_state(self):
        self.build_fake_console(legacy_service=False, token=None)
        result = self.install(STUB_ADDGAMES_EXIT="22")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        calls = self.rsync_calls()
        self.assertEqual(len(calls), 1, calls)
        args = calls[0]
        for flag in ("--no-owner", "--no-group", "--no-perms"):
            with self.subTest(flag=flag):
                self.assertIn(flag, args)
        for pattern in (
            "__pycache__",
            "*.pyc",
            "staging",
            "token",
            "config.json",
            "service/",
            ".rsync-partial",
        ):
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
        self.assertNotIn(str(REPO / "service"), args)
        userdata = self.root / "userdata"
        installed = userdata / "roms" / "tools" / LAUNCHER.name
        self.assertTrue(installed.is_file(), installed)
        self.assertTrue(installed.stat().st_mode & 0o111, installed)

    def test_tools_description_mentions_qr_and_pin_without_token(self):
        self.build_fake_console(legacy_service=False, token=None)
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        bodies = self.curl_bodies()
        self.assertEqual(len(bodies), 1, bodies)
        match = re.search(r"<desc>(.*?)</desc>", bodies[0], re.S)
        self.assertIsNotNone(match, bodies[0])
        desc = match.group(1)
        self.assertIn("QR", desc)
        self.assertIn("PIN", desc)
        self.assertNotIn("token", desc.lower())

    def test_a_failing_addgames_post_makes_the_installer_fail(self):
        self.build_fake_console(legacy_service=False, token=None)
        result = self.install(STUB_ADDGAMES_EXIT="22")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        errors = error_lines(result)
        self.assertTrue(errors, result.stdout + result.stderr)
        self.assertIn("adding the Tools entry", errors[0])
        calls = self.curl_calls()
        self.assertFalse(
            any(any("%{http_code}" in arg for arg in call) for call in calls), calls
        )
        addgames = [call for call in calls if any("addgames" in arg for arg in call)]
        self.assertEqual(len(addgames), 1, calls)
        self.assertIn("-s", addgames[0])
        self.assertIn("--fail", addgames[0])
        self.assertIn("http://127.0.0.1:1234/addgames/tools", addgames[0])

    def test_check_failure_makes_install_fail_with_log_path(self):
        self.build_fake_console(legacy_service=False, token=None)
        result = self.install(
            STUB_CHECK_EXIT="1",
            STUB_CHECK_OUTPUT="knulli-webdrop: config error\n",
        )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        output = result.stdout + result.stderr
        self.assertIn("knulli-webdrop: config error", output)
        errors = error_lines(result)
        self.assertTrue(errors, output)
        self.assertIn("check", errors[0].lower())
        self.assertIn("knulli-webdrop.log", output)
        self.assertEqual(self.curl_calls(), [])
        self.assertNotIn("http://127.0.0.1", result.stdout)

    def test_uninstall_stops_live_app_and_cleans_everything(self):
        userdata = self.build_fake_console(
            legacy_service=True,
            legacy_port=9000,
            config={"schema": 1, "port": 9000, "pin_enabled": False,
                    "language": "es", "theme": "cyberpunk"},
            token="OLD-TOKEN",
        )
        app = self.app_dir()
        (app / "staging").mkdir(exist_ok=True)
        (app / "staging" / "leftover.part").write_text("x", encoding="utf-8")
        tools = self.add_tools_entry_files(gamelist=True)
        process = self.spawn_process("show_url.py")
        pidfile = self.write_pidfile(process.pid)

        result = self.install("--uninstall")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(error_lines(result), [], result.stdout + result.stderr)

        self.assertIn("legacy:stop", self.legacy_actions())
        process.wait(timeout=3)
        self.assertIsNotNone(process.poll())
        self.assertFalse(pidfile.exists())
        self.assertFalse((userdata / "system" / "services" / "knulliwebdrop").exists())
        self.assertNotIn("knulliwebdrop", self.batocera_conf())
        self.assertIn("other-service", self.batocera_conf())
        self.assertFalse(app.exists())
        self.assertFalse((tools / LAUNCHER.name).exists())
        self.assertFalse((tools / "images" / "knulli-webdrop.png").exists())
        calls = self.curl_calls()
        removegames = [call for call in calls if any("removegames" in arg for arg in call)]
        self.assertEqual(len(removegames), 1, calls)
        self.assertIn("http://127.0.0.1:1234/removegames/tools", removegames[0])
        self.assertIn("removed", result.stdout.lower())

    def test_uninstall_does_not_kill_an_unrelated_pid(self):
        userdata = self.build_fake_console(legacy_service=False, token=None)
        process = self.spawn_process()
        pidfile = self.write_pidfile(process.pid)
        result = self.install("--uninstall")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIsNone(process.poll(), "unrelated process must stay alive")
        self.assertFalse(pidfile.exists())
        self.assertFalse(self.app_dir().exists())
        self.assertNotIn("knulliwebdrop", self.batocera_conf())

    def test_uninstall_ignores_a_gamelist_entry_that_only_matches_as_a_regex(self):
        userdata = self.build_fake_console(legacy_service=True, token=None)
        tools = userdata / "roms" / "tools"
        shutil.copy(LAUNCHER, tools / LAUNCHER.name)
        (tools / "gamelist.xml").write_text(
            '<?xml version="1.0"?>\n'
            "<gameList><game><path>./KNULLI WebDropXsh</path></game></gameList>\n",
            encoding="utf-8",
        )
        result = self.install("--uninstall")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(error_lines(result), [], result.stdout + result.stderr)
        calls = self.curl_calls()
        self.assertFalse(
            any("removegames" in arg for call in calls for arg in call), calls
        )
        self.assertFalse((userdata / "system" / "services" / "knulliwebdrop").exists())
        self.assertFalse(self.app_dir().exists())

    def test_a_failing_removegames_post_makes_uninstall_fail(self):
        self.build_fake_console(legacy_service=True, token=None)
        self.add_tools_entry_files(gamelist=True)
        result = self.install(
            "--uninstall", "--port", "9999", STUB_REMOVEGAMES_EXIT="22"
        )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        errors = error_lines(result)
        self.assertTrue(errors, result.stdout + result.stderr)
        self.assertIn("removing the Tools entry", errors[0])
        calls = self.curl_calls()
        removegames = [call for call in calls if any("removegames" in arg for arg in call)]
        self.assertEqual(len(removegames), 1, calls)
        self.assertIn("-s", removegames[0])
        self.assertIn("--fail", removegames[0])
        self.assertIn("http://127.0.0.1:1234/removegames/tools", removegames[0])


if __name__ == "__main__":
    unittest.main()
