"""Tests for knulli_webdrop.config: validation, persistence and CLI."""

import contextlib
import io
import json
import os
import stat
import tempfile
import unittest
from dataclasses import FrozenInstanceError, asdict
from pathlib import Path
from unittest import mock

from knulli_webdrop.config import (
    DEFAULT_CONFIG,
    Config,
    ConfigError,
    config_cli,
    load_config,
    resolve_port,
    save_config,
    update_config,
    validate_config,
)


def _temp_dir(case: unittest.TestCase) -> Path:
    """A scratch directory that unittest removes when the test ends."""
    holder = tempfile.TemporaryDirectory(prefix="knulli-webdrop-config-")
    case.addCleanup(holder.cleanup)
    return Path(holder.name)


def _write_config(state_dir: Path, data) -> Path:
    path = state_dir / "config.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


class DefaultsTests(unittest.TestCase):
    def test_default_config_values(self):
        expected = Config(
            schema=1,
            port=8080,
            pin_enabled=False,
            language="es",
            theme="cyberpunk",
        )
        self.assertEqual(Config(), expected)
        self.assertEqual(DEFAULT_CONFIG, expected)
        self.assertEqual(
            asdict(DEFAULT_CONFIG),
            {
                "schema": 1,
                "port": 8080,
                "pin_enabled": False,
                "language": "es",
                "theme": "cyberpunk",
            },
        )

    def test_config_is_frozen(self):
        config = Config()
        with self.assertRaises(FrozenInstanceError):
            config.port = 9090

    def test_missing_file_returns_defaults_without_creating_it(self):
        state_dir = _temp_dir(self)
        self.assertEqual(load_config(state_dir), DEFAULT_CONFIG)
        self.assertFalse((state_dir / "config.json").exists())


class ValidateConfigTests(unittest.TestCase):
    def test_accepts_valid_fields_and_fills_defaults(self):
        self.assertEqual(validate_config({}), DEFAULT_CONFIG)
        config = validate_config(
            {
                "schema": 1,
                "port": 9999,
                "pin_enabled": True,
                "language": "en",
                "theme": "matrix",
            }
        )
        self.assertEqual(
            config,
            Config(
                schema=1,
                port=9999,
                pin_enabled=True,
                language="en",
                theme="matrix",
            ),
        )

    def test_rejects_non_object(self):
        for value in (None, [], "config", 3):
            with self.subTest(value=value):
                with self.assertRaises(ConfigError):
                    validate_config(value)

    def test_port_validation(self):
        for port in (0, 1023, 1234, 65536, -1, True, False, "8080", 8080.0, None):
            with self.subTest(port=port):
                with self.assertRaises(ConfigError):
                    validate_config({"port": port})
                with self.assertRaises(ConfigError):
                    validate_config({"port": port}, strict=True)
        for port in (1024, 8080, 65535):
            with self.subTest(port=port):
                self.assertEqual(validate_config({"port": port}).port, port)

    def test_schema_validation(self):
        for schema in (0, 2, "1", True, None):
            with self.subTest(schema=schema):
                with self.assertRaises(ConfigError):
                    validate_config({"schema": schema})
        self.assertEqual(validate_config({"schema": 1}).schema, 1)

    def test_pin_enabled_requires_bool(self):
        for value in (0, 1, "true", "false", None):
            with self.subTest(value=value):
                with self.assertRaises(ConfigError):
                    validate_config({"pin_enabled": value})
        self.assertTrue(validate_config({"pin_enabled": True}).pin_enabled)
        self.assertFalse(validate_config({"pin_enabled": False}).pin_enabled)

    def test_unknown_language_falls_back_with_warning(self):
        with self.assertLogs("knulli_webdrop.config", level="WARNING"):
            config = validate_config({"language": "ja"})
        self.assertEqual(config.language, "es")
        with self.assertLogs("knulli_webdrop.config", level="WARNING"):
            config = validate_config({"language": 12})
        self.assertEqual(config.language, "es")

    def test_supported_languages_and_aliases(self):
        for language in ("es", "en", "fr", "it", "de", "pt-BR"):
            with self.subTest(language=language):
                self.assertEqual(
                    validate_config({"language": language}, strict=True).language,
                    language,
                )
        self.assertEqual(validate_config({"language": "pt"}).language, "pt-BR")
        self.assertEqual(validate_config({"language": "pt-PT"}).language, "pt-BR")
        self.assertEqual(validate_config({"language": "fr-CA"}).language, "fr")

    def test_unknown_theme_falls_back_with_warning(self):
        with self.assertLogs("knulli_webdrop.config", level="WARNING"):
            config = validate_config({"theme": "neon"})
        self.assertEqual(config.theme, "cyberpunk")
        with self.assertLogs("knulli_webdrop.config", level="WARNING"):
            config = validate_config({"theme": ["matrix"]})
        self.assertEqual(config.theme, "cyberpunk")

    def test_strict_rejects_unknown_language_and_theme(self):
        with self.assertRaises(ConfigError):
            validate_config({"language": "ja"}, strict=True)
        with self.assertRaises(ConfigError):
            validate_config({"language": 12}, strict=True)
        with self.assertRaises(ConfigError):
            validate_config({"theme": "neon"}, strict=True)
        with self.assertRaises(ConfigError):
            validate_config({"theme": None}, strict=True)

    def test_unknown_keys_ignored_on_read_and_rejected_strict(self):
        config = validate_config({"port": 8080, "future": {"x": 1}})
        self.assertEqual(config, Config())
        with self.assertRaises(ConfigError):
            validate_config({"future": 1}, strict=True)


class LoadConfigTests(unittest.TestCase):
    def test_loads_valid_file(self):
        state_dir = _temp_dir(self)
        _write_config(
            state_dir,
            {
                "schema": 1,
                "port": 9090,
                "pin_enabled": True,
                "language": "en",
                "theme": "amber_crt",
            },
        )
        self.assertEqual(
            load_config(state_dir),
            Config(
                schema=1,
                port=9090,
                pin_enabled=True,
                language="en",
                theme="amber_crt",
            ),
        )

    def test_malformed_json_raises_and_keeps_file(self):
        state_dir = _temp_dir(self)
        path = state_dir / "config.json"
        path.write_text("{not json", encoding="utf-8")
        with self.assertRaisesRegex(ConfigError, "config.json"):
            load_config(state_dir)
        self.assertEqual(path.read_text(encoding="utf-8"), "{not json")

    def test_non_object_raises_and_keeps_file(self):
        state_dir = _temp_dir(self)
        path = _write_config(state_dir, ["port", 8080])
        with self.assertRaisesRegex(ConfigError, "config.json"):
            load_config(state_dir)
        self.assertEqual(path.read_text(encoding="utf-8"), '["port", 8080]')

    def test_invalid_critical_fields_raise_and_keep_file(self):
        cases = [
            {"port": 80},
            {"port": True},
            {"port": "8080"},
            {"schema": 2},
            {"pin_enabled": "no"},
        ]
        for data in cases:
            with self.subTest(data=data):
                state_dir = _temp_dir(self)
                path = _write_config(state_dir, data)
                before = path.read_text(encoding="utf-8")
                with self.assertRaisesRegex(ConfigError, "config.json"):
                    load_config(state_dir)
                self.assertEqual(path.read_text(encoding="utf-8"), before)

    def test_invalid_utf8_raises(self):
        state_dir = _temp_dir(self)
        path = state_dir / "config.json"
        path.write_bytes(b"\xff\xfe")
        with self.assertRaisesRegex(ConfigError, "config.json"):
            load_config(state_dir)
        self.assertEqual(path.read_bytes(), b"\xff\xfe")

    def test_unknown_language_and_theme_fall_back_with_warnings(self):
        state_dir = _temp_dir(self)
        path = _write_config(
            state_dir,
            {
                "port": 9090,
                "language": "ja",
                "theme": "neon",
                "future": True,
            },
        )
        before = path.read_text(encoding="utf-8")
        with self.assertLogs("knulli_webdrop.config", level="WARNING"):
            config = load_config(state_dir)
        self.assertEqual(
            config,
            Config(port=9090, language="es", theme="cyberpunk"),
        )
        self.assertEqual(path.read_text(encoding="utf-8"), before)


class SaveConfigTests(unittest.TestCase):
    def test_write_creates_file_with_mode_and_preserves_unknown_keys(self):
        state_dir = _temp_dir(self) / "nested"
        save_config(state_dir, Config())
        path = state_dir / "config.json"
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), asdict(Config()))
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

        _write_config(
            state_dir,
            {
                "schema": 1,
                "port": 8080,
                "language": "es",
                "future": {"keep": [1, 2]},
            },
        )
        save_config(state_dir, Config(port=9090, language="en"))
        raw = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(raw["port"], 9090)
        self.assertEqual(raw["language"], "en")
        self.assertEqual(raw["schema"], 1)
        self.assertIs(raw["pin_enabled"], False)
        self.assertEqual(raw["theme"], "cyberpunk")
        self.assertEqual(raw["future"], {"keep": [1, 2]})

    def test_rejects_invalid_config_object_without_writing(self):
        state_dir = _temp_dir(self)
        with self.assertRaises(ConfigError):
            save_config(state_dir, Config(port=80))
        self.assertFalse((state_dir / "config.json").exists())

    def test_atomic_write_uses_temp_in_same_dir_and_replaces(self):
        state_dir = _temp_dir(self)
        _write_config(state_dir, {"schema": 1, "port": 8080, "future": 1})
        seen = {}
        real_replace = os.replace

        def fake_replace(source, destination):
            source = Path(source)
            seen["source"] = source
            seen["content"] = source.read_text(encoding="utf-8")
            seen["entries"] = sorted(entry.name for entry in state_dir.iterdir())
            self.assertEqual(Path(destination), state_dir / "config.json")
            real_replace(source, destination)

        with mock.patch(
            "knulli_webdrop.config.os.replace", side_effect=fake_replace
        ):
            save_config(state_dir, Config(port=9090))

        self.assertEqual(seen["source"].parent, state_dir)
        self.assertEqual(json.loads(seen["content"])["port"], 9090)
        self.assertIn(seen["source"].name, seen["entries"])
        self.assertEqual(
            [entry.name for entry in state_dir.iterdir()], ["config.json"]
        )
        self.assertEqual(
            json.loads((state_dir / "config.json").read_text(encoding="utf-8"))[
                "future"
            ],
            1,
        )

    def test_failed_replace_keeps_old_file_and_cleans_temp(self):
        state_dir = _temp_dir(self)
        path = _write_config(state_dir, {"schema": 1, "port": 8080})
        before = path.read_text(encoding="utf-8")
        with mock.patch(
            "knulli_webdrop.config.os.replace",
            side_effect=OSError("disk full"),
        ):
            with self.assertRaises(ConfigError):
                save_config(state_dir, Config(port=9090))
        self.assertEqual(path.read_text(encoding="utf-8"), before)
        self.assertEqual([entry.name for entry in state_dir.iterdir()], ["config.json"])


class UpdateConfigTests(unittest.TestCase):
    def test_updates_valid_fields_and_preserves_unknown_keys(self):
        state_dir = _temp_dir(self)
        _write_config(
            state_dir,
            {
                "schema": 1,
                "port": 8080,
                "pin_enabled": False,
                "language": "es",
                "theme": "cyberpunk",
                "future": "keep",
            },
        )
        config = update_config(
            state_dir, {"pin_enabled": True, "language": "en", "theme": "matrix"}
        )
        self.assertEqual(
            config,
            Config(pin_enabled=True, language="en", theme="matrix"),
        )
        raw = json.loads((state_dir / "config.json").read_text(encoding="utf-8"))
        self.assertEqual(raw["pin_enabled"], True)
        self.assertEqual(raw["language"], "en")
        self.assertEqual(raw["theme"], "matrix")
        self.assertEqual(raw["port"], 8080)
        self.assertEqual(raw["future"], "keep")

    def test_creates_config_when_missing(self):
        state_dir = _temp_dir(self)
        config = update_config(state_dir, {"language": "en"})
        self.assertEqual(config, Config(language="en"))
        self.assertTrue((state_dir / "config.json").is_file())

    def test_rejects_unknown_keys_and_port_by_default(self):
        state_dir = _temp_dir(self)
        path = _write_config(state_dir, asdict(Config()))
        before = path.read_text(encoding="utf-8")
        with self.assertRaises(ConfigError):
            update_config(state_dir, {"bogus": 1})
        with self.assertRaises(ConfigError):
            update_config(state_dir, {"schema": 1})
        with self.assertRaises(ConfigError):
            update_config(state_dir, {"port": 9090})
        self.assertEqual(path.read_text(encoding="utf-8"), before)

    def test_rejects_invalid_values(self):
        state_dir = _temp_dir(self)
        path = _write_config(state_dir, asdict(Config()))
        before = path.read_text(encoding="utf-8")
        for changes in (
            {"language": "ja"},
            {"theme": "neon"},
            {"pin_enabled": "yes"},
            {"language": None},
        ):
            with self.subTest(changes=changes):
                with self.assertRaises(ConfigError):
                    update_config(state_dir, changes)
        self.assertEqual(path.read_text(encoding="utf-8"), before)

    def test_allow_port_for_cli_helper(self):
        state_dir = _temp_dir(self)
        config = update_config(
            state_dir, {"port": 9090}, allow_port=True
        )
        self.assertEqual(config.port, 9090)
        for port in (0, 1023, 1234, 65536, True, "9090"):
            with self.subTest(port=port):
                with self.assertRaises(ConfigError):
                    update_config(state_dir, {"port": port}, allow_port=True)

    def test_invalid_existing_file_is_not_overwritten(self):
        state_dir = _temp_dir(self)
        path = state_dir / "config.json"
        path.write_text("{broken", encoding="utf-8")
        with self.assertRaises(ConfigError):
            update_config(state_dir, {"language": "en"})
        self.assertEqual(path.read_text(encoding="utf-8"), "{broken")


class ResolvePortTests(unittest.TestCase):
    def test_cli_zero_wins_for_tests(self):
        self.assertEqual(resolve_port(0, Config(port=8080)), 0)

    def test_explicit_cli_port_wins(self):
        self.assertEqual(resolve_port(9090, Config(port=8080)), 9090)

    def test_none_uses_config_port(self):
        self.assertEqual(resolve_port(None, Config(port=9000)), 9000)
        self.assertEqual(resolve_port(None, DEFAULT_CONFIG), 8080)


class ConfigCliTests(unittest.TestCase):
    def _run(self, argv):
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = config_cli(argv)
        return code, out.getvalue(), err.getvalue()

    def test_show_prints_default_json_without_creating_file(self):
        state_dir = _temp_dir(self)
        code, out, err = self._run(["show", "--state-dir", str(state_dir)])
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(json.loads(out), asdict(Config()))
        self.assertFalse((state_dir / "config.json").exists())

    def test_show_accepts_state_dir_before_command(self):
        state_dir = _temp_dir(self)
        _write_config(state_dir, {"port": 9090})
        code, out, _ = self._run(["--state-dir", str(state_dir), "show"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["port"], 9090)

    def test_show_invalid_config_exits_one(self):
        state_dir = _temp_dir(self)
        path = state_dir / "config.json"
        path.write_text("{bad", encoding="utf-8")
        code, out, err = self._run(["show", "--state-dir", str(state_dir)])
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("config.json", err)
        self.assertEqual(path.read_text(encoding="utf-8"), "{bad")

    def test_set_port_creates_config_when_missing(self):
        state_dir = _temp_dir(self)
        code, _, err = self._run(
            ["set-port", "9090", "--state-dir", str(state_dir)]
        )
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        raw = json.loads((state_dir / "config.json").read_text(encoding="utf-8"))
        self.assertEqual(raw, {**asdict(Config()), "port": 9090})

    def test_set_port_updates_existing_and_preserves_extras(self):
        state_dir = _temp_dir(self)
        _write_config(state_dir, {**asdict(Config()), "future": 7})
        code, _, _ = self._run(
            ["set-port", "9000", "--state-dir", str(state_dir)]
        )
        self.assertEqual(code, 0)
        raw = json.loads((state_dir / "config.json").read_text(encoding="utf-8"))
        self.assertEqual(raw["port"], 9000)
        self.assertEqual(raw["future"], 7)

    def test_set_port_rejects_invalid_ports_without_writing(self):
        for bad in ("0", "1023", "1234", "65536", "abc", "-1"):
            with self.subTest(port=bad):
                state_dir = _temp_dir(self)
                code, _, err = self._run(
                    ["set-port", bad, "--state-dir", str(state_dir)]
                )
                self.assertEqual(code, 1)
                self.assertTrue(err)
                self.assertFalse((state_dir / "config.json").exists())

    def test_set_port_rejects_invalid_existing_config_without_overwrite(self):
        state_dir = _temp_dir(self)
        path = state_dir / "config.json"
        path.write_text("{bad", encoding="utf-8")
        code, _, err = self._run(
            ["set-port", "9090", "--state-dir", str(state_dir)]
        )
        self.assertEqual(code, 1)
        self.assertTrue(err)
        self.assertEqual(path.read_text(encoding="utf-8"), "{bad")


if __name__ == "__main__":
    unittest.main()
