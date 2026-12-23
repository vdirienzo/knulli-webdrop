"""Persistent configuration of knulli-webdrop: validation and atomic writes.

The configuration lives in ``<state_dir>/config.json``. Missing fields take
built-in defaults; unknown keys are ignored when reading and preserved when
writing so a newer or customized file is never silently destroyed.
"""

import argparse
import json
import logging
import os
import secrets
import sys
from dataclasses import dataclass
from pathlib import Path

from .i18n import SUPPORTED as SUPPORTED_LANGUAGES, normalize_locale

LOGGER = logging.getLogger(__name__)

SCHEMA_VERSION = 1
CONFIG_FILENAME = "config.json"
DEFAULT_PORT = 8080
MIN_PORT = 1024
MAX_PORT = 65535
RESERVED_PORT = 1234
DEFAULT_LANGUAGE = "es"
DEFAULT_THEME = "cyberpunk"
_FALLBACK_THEMES = (
    "cyberpunk",
    "matrix",
    "amber_crt",
    "synthwave",
    "game_boy",
    "knulli",
)
DEFAULT_STATE_DIR = Path("/userdata/system/tools/knulli-webdrop")

_KNOWN_FIELDS = ("schema", "port", "pin_enabled", "language", "theme")
_UPDATE_FIELDS = ("pin_enabled", "language", "theme")


@dataclass(frozen=True)
class Config:
    """Validated persistent preferences of the app."""

    schema: int = SCHEMA_VERSION
    port: int = DEFAULT_PORT
    pin_enabled: bool = False
    language: str = DEFAULT_LANGUAGE
    theme: str = DEFAULT_THEME


DEFAULT_CONFIG = Config()


class ConfigError(Exception):
    """Invalid or unreadable configuration; the message is user-facing."""


def _known_themes() -> tuple[str, ...]:
    """Theme ids from the shared registry, with a local fallback for bootstrapping."""
    try:
        from .themes import THEME_NAMES
    except ImportError:
        return _FALLBACK_THEMES
    return tuple(THEME_NAMES)


def _config_dict(config: Config) -> dict:
    return {
        "schema": config.schema,
        "port": config.port,
        "pin_enabled": config.pin_enabled,
        "language": config.language,
        "theme": config.theme,
    }


def _is_strict_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def validate_config(data, *, strict: bool = False) -> Config:
    """Build a Config from a decoded mapping or raise ConfigError.

    Unknown keys and unknown ``language``/``theme`` values fall back to their
    defaults with a warning unless ``strict`` is set; critical fields
    (``schema``, ``port``, ``pin_enabled``) always fail on invalid values.
    """
    if not isinstance(data, dict):
        raise ConfigError("La configuración debe ser un objeto JSON.")

    if strict:
        unknown = [key for key in data if key not in _KNOWN_FIELDS]
        if unknown:
            names = ", ".join(sorted(str(key) for key in unknown))
            raise ConfigError(f"Claves de configuración desconocidas: {names}.")

    schema = data.get("schema", SCHEMA_VERSION)
    if not _is_strict_int(schema):
        raise ConfigError("El campo schema debe ser un número entero.")
    if schema != SCHEMA_VERSION:
        raise ConfigError(f"Versión de esquema no soportada: {schema}.")

    port = data.get("port", DEFAULT_PORT)
    if not _is_strict_int(port):
        raise ConfigError("El campo port debe ser un número entero.")
    if not MIN_PORT <= port <= MAX_PORT:
        raise ConfigError(f"El puerto {port} está fuera del rango {MIN_PORT}-{MAX_PORT}.")
    if port == RESERVED_PORT:
        raise ConfigError(f"El puerto {RESERVED_PORT} está reservado por EmulationStation.")

    pin_enabled = data.get("pin_enabled", False)
    if not isinstance(pin_enabled, bool):
        raise ConfigError("El campo pin_enabled debe ser verdadero o falso.")

    language = data.get("language", DEFAULT_LANGUAGE)
    canonical = normalize_locale(language)
    if canonical is None:
        if strict:
            raise ConfigError(f"Idioma no soportado: {language!r}.")
        LOGGER.warning(
            "Unknown config language %r; falling back to %r",
            language,
            DEFAULT_LANGUAGE,
        )
        language = DEFAULT_LANGUAGE
    else:
        language = canonical

    theme = data.get("theme", DEFAULT_THEME)
    known_themes = _known_themes()
    if not isinstance(theme, str) or theme not in known_themes:
        if strict:
            raise ConfigError(f"Tema no soportado: {theme!r}.")
        LOGGER.warning(
            "Unknown config theme %r; falling back to %r",
            theme,
            DEFAULT_THEME,
        )
        theme = DEFAULT_THEME

    return Config(
        schema=schema,
        port=port,
        pin_enabled=pin_enabled,
        language=language,
        theme=theme,
    )


def _config_path(state_dir: Path) -> Path:
    return Path(state_dir) / CONFIG_FILENAME


def _read_raw(state_dir: Path) -> tuple[dict, bool]:
    """Return the decoded JSON object and whether the file existed."""
    path = _config_path(state_dir)
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}, False
    except UnicodeDecodeError as error:
        raise ConfigError(f"{path}: el archivo no es UTF-8 válido.") from error
    except OSError as error:
        raise ConfigError(f"No se pudo leer {path}: {error}") from error
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise ConfigError(f"JSON no válido en {path}: {error.msg}.") from error
    if not isinstance(data, dict):
        raise ConfigError(f"{path}: la configuración debe ser un objeto JSON.")
    return data, True


def load_config(state_dir: Path) -> Config:
    """Load and validate the configuration; a missing file means defaults."""
    state_dir = Path(state_dir)
    path = _config_path(state_dir)
    raw, exists = _read_raw(state_dir)
    if not exists:
        return DEFAULT_CONFIG
    try:
        return validate_config(raw)
    except ConfigError as error:
        raise ConfigError(f"{path}: {error}") from error


def _fsync_directory(state_dir: Path) -> None:
    """Best-effort directory fsync so the rename survives power loss."""
    try:
        descriptor = os.open(state_dir, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(descriptor)
    except OSError:
        pass
    finally:
        os.close(descriptor)


def _write_config(state_dir: Path, raw: dict, config: Config) -> None:
    """Atomically write ``config`` while preserving unknown keys from ``raw``."""
    validated = validate_config(_config_dict(config), strict=True)
    payload = _config_dict(validated)
    for key, value in raw.items():
        if key not in payload:
            payload[key] = value
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    state_dir = Path(state_dir)
    path = _config_path(state_dir)
    temp_path = state_dir / (
        f"{CONFIG_FILENAME}.{os.getpid()}.{secrets.token_hex(4)}.tmp"
    )
    try:
        state_dir.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(
            temp_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600
        )
    except OSError as error:
        raise ConfigError(f"No se pudo guardar {path}: {error}") from error

    try:
        handle = None
        try:
            handle = os.fdopen(descriptor, "w", encoding="utf-8")
            descriptor = -1
            with handle:
                handle.write(text)
                handle.flush()
                os.fsync(handle.fileno())
        finally:
            if descriptor != -1:
                try:
                    os.close(descriptor)
                except OSError:
                    pass
        try:
            os.chmod(temp_path, 0o600)
        except OSError:
            pass
        os.replace(temp_path, path)
    except OSError as error:
        try:
            temp_path.unlink()
        except OSError:
            pass
        raise ConfigError(f"No se pudo guardar {path}: {error}") from error
    except BaseException:
        try:
            temp_path.unlink()
        except OSError:
            pass
        raise
    _fsync_directory(state_dir)


def save_config(state_dir: Path, config: Config) -> None:
    """Write ``config`` atomically, preserving unknown keys already on disk."""
    if not isinstance(config, Config):
        raise TypeError("config must be a Config instance")
    raw, _ = _read_raw(state_dir)
    _write_config(state_dir, raw, config)


def update_config(
    state_dir: Path, changes: dict, *, allow_port: bool = False
) -> Config:
    """Merge validated changes into the config file and return the new config.

    The API path (default) rejects ``port`` along with any unknown key; the
    CLI's ``set-port`` command passes ``allow_port=True``.
    """
    if not isinstance(changes, dict):
        raise ConfigError("Los cambios de configuración deben ser un objeto JSON.")
    allowed = set(_UPDATE_FIELDS)
    if allow_port:
        allowed.add("port")
    for key in changes:
        if key == "port" and not allow_port:
            raise ConfigError("El puerto no se puede cambiar desde la API.")
        if key not in allowed:
            raise ConfigError(f"Clave de configuración desconocida: {key}.")

    state_dir = Path(state_dir)
    raw, exists = _read_raw(state_dir)
    if exists:
        try:
            current = validate_config(raw)
        except ConfigError as error:
            raise ConfigError(f"{_config_path(state_dir)}: {error}") from error
    else:
        current = DEFAULT_CONFIG
    if not changes:
        return current

    merged = _config_dict(current)
    merged.update(changes)
    try:
        new_config = validate_config(merged, strict=True)
    except ConfigError as error:
        raise ConfigError(str(error)) from error
    _write_config(state_dir, raw, new_config)
    return new_config


def resolve_port(cli_port: int | None, config: Config) -> int:
    """An explicit CLI port (including 0 for tests) wins over the config file."""
    return config.port if cli_port is None else cli_port


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="knulli-webdrop.config",
        description="Inspect or update the KNULLI WebDrop configuration.",
    )
    parser.add_argument(
        "--state-dir",
        type=Path,
        default=None,
        help="directory that holds config.json",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    show = subparsers.add_parser("show", help="print the effective configuration")
    show.add_argument(
        "--state-dir", type=Path, default=argparse.SUPPRESS, help=argparse.SUPPRESS
    )
    set_port = subparsers.add_parser(
        "set-port", help="validate and save a new listening port"
    )
    set_port.add_argument("port", help="port number between 1024 and 65535")
    set_port.add_argument(
        "--state-dir", type=Path, default=argparse.SUPPRESS, help=argparse.SUPPRESS
    )
    return parser


def config_cli(argv: list[str] | None = None) -> int:
    """CLI entry point for ``python3 -m knulli_webdrop.config show|set-port N``."""
    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as error:
        code = error.code
        return code if isinstance(code, int) else 1
    state_dir = args.state_dir or DEFAULT_STATE_DIR

    if args.command == "show":
        try:
            config = load_config(state_dir)
        except ConfigError as error:
            print(f"knulli-webdrop: {error}", file=sys.stderr)
            return 1
        print(json.dumps(_config_dict(config), ensure_ascii=False))
        return 0

    if args.command == "set-port":
        try:
            port = int(args.port, 10)
        except ValueError:
            print(
                f"knulli-webdrop: puerto no válido: {args.port}",
                file=sys.stderr,
            )
            return 1
        try:
            update_config(state_dir, {"port": port}, allow_port=True)
        except ConfigError as error:
            print(f"knulli-webdrop: {error}", file=sys.stderr)
            return 1
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(config_cli())
