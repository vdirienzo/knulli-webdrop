"""Entry point and app orchestrator: python3 -m knulli_webdrop.

The app owns both the HTTP server thread and, in Tools mode (``--screen``),
the SDL2 QR screen in one process.  Closing the screen stops the server and
releases every resource; a bind or SDL failure never leaves an orphan server.
"""

import argparse
import errno
import fcntl
import os
import re
import signal
import socket
import stat
import sys
import threading
import time
from pathlib import Path

from . import i18n, qr, qrscreen
from . import server as server_module
from .auth import AuthManager
from .classify import Classifier
from .config import ConfigError, load_config, resolve_port
from .esapi import EsApi
from .server import Settings, build_server
from .storage import Storage
from .systems import load_system_table

RUNTIME_DIR_ENV = "KNULLI_WEBDROP_RUNTIME_DIR"
LOG_FILE_ENV = "KNULLI_WEBDROP_LOG"
DEFAULT_RUNTIME_DIR = Path("/var/run")
SCREEN_LOG_PATH = Path("/userdata/system/logs/knulli-webdrop.log")
LOCK_FILENAME = "knulliwebdrop.lock"
PID_FILENAME = "knulliwebdrop.pid"
MAX_LOG_BYTES = 256 * 1024
SHUTDOWN_GRACE_SECONDS = 2.0
ERROR_SCREEN_SECONDS = 60.0
IP_REFRESH_SECONDS = 2.0
TICK_SECONDS = 0.05

_SECRET_PATTERN = re.compile(
    r"(?i)([?&](?:pin|token)=|(?:kw_session|kw_token)=)[^\s&;]*"
)


class AlreadyOpenError(Exception):
    """Another KNULLI WebDrop process holds the single-instance lock."""


def parse_args(argv=None):
    defaults = Settings()
    runtime_default = os.environ.get(RUNTIME_DIR_ENV) or str(DEFAULT_RUNTIME_DIR)
    log_default = os.environ.get(LOG_FILE_ENV) or None
    parser = argparse.ArgumentParser(
        prog="knulli-webdrop",
        description="Receive ROM files from a browser and place them by system.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--screen",
        action="store_true",
        help="run the Tools app: HTTP server plus SDL QR screen",
    )
    mode.add_argument(
        "--headless",
        action="store_true",
        help="run the foreground headless server (default)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="validate config, system table, static files and test-bind the port",
    )
    parser.add_argument(
        "--print-only",
        dest="print_only",
        action="store_true",
        help="print the localized URL/PIN fallback without starting a server",
    )
    parser.add_argument(
        "--png",
        type=Path,
        default=None,
        metavar="PATH",
        help="write the URL QR code to a PNG file (no server)",
    )
    parser.add_argument(
        "--seconds",
        type=float,
        default=None,
        metavar="N",
        help="close automatically after N seconds (tests/timeout)",
    )
    parser.add_argument(
        "--runtime-dir",
        dest="runtime_dir",
        type=Path,
        default=Path(runtime_default),
        help="directory for the single-instance lock and pidfile",
    )
    parser.add_argument(
        "--log-file",
        dest="log_file",
        type=Path,
        default=Path(log_default) if log_default else None,
        help="append lifecycle events to this file (default: stderr in headless)",
    )
    parser.add_argument("--host", default=defaults.host, help="address to listen on")
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="port to listen on (overrides config.json; 0 picks a free port)",
    )
    parser.add_argument(
        "--roms",
        dest="roms_root",
        type=Path,
        default=defaults.roms_root,
        help="root of the ROM folders",
    )
    parser.add_argument(
        "--es-systems",
        type=Path,
        default=defaults.es_systems,
        help="path of es_systems.cfg",
    )
    parser.add_argument(
        "--user-es-dir",
        type=Path,
        default=defaults.user_es_dir,
        help="directory with the user's es_systems_*.cfg overrides",
    )
    parser.add_argument(
        "--state-dir",
        type=Path,
        default=defaults.state_dir,
        help="directory for config.json, staging and the legacy token file",
    )
    parser.add_argument(
        "--es-api",
        default=defaults.es_api,
        help="base URL of the EmulationStation HTTP API",
    )
    parser.add_argument(
        "--no-es",
        dest="no_es",
        action="store_true",
        help="do not talk to EmulationStation",
    )
    args = parser.parse_args(argv)
    args.es_enabled = not args.no_es
    if args.log_file is None and args.screen and not log_default:
        args.log_file = SCREEN_LOG_PATH
    return args


def system_table_paths(settings: Settings) -> list[Path]:
    """The system cfg files that exist, in increasing precedence order."""
    candidates = [settings.es_systems]
    if settings.user_es_dir.is_dir():
        candidates.extend(sorted(settings.user_es_dir.glob("es_systems_*.cfg")))
    return [path for path in candidates if path.is_file()]


def remove_legacy_token(state_dir, log=None) -> bool:
    """Best-effort delete of the v1 token file without ever reading it."""
    path = Path(state_dir) / "token"
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        return False
    except OSError as error:
        if log is not None:
            log(f"legacy token check failed: {error.strerror or error}")
        return False
    if not stat.S_ISREG(info.st_mode):
        return False
    try:
        os.unlink(path)
    except FileNotFoundError:
        return False
    except OSError as error:
        if log is not None:
            log(f"legacy token removal failed: {error.strerror or error}")
        return False
    if log is not None:
        log("legacy token removed")
    return True


def display_host(host: str) -> str:
    """The address a user can open in a browser for a listening host."""
    if host not in ("0.0.0.0", "::", ""):
        return host
    sock = None
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # Connecting a UDP socket sends nothing: it only picks the route.
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except (OSError, IndexError, TypeError, ValueError):
        return "127.0.0.1"
    finally:
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass


def redact_secrets(text: str) -> str:
    """Remove query credentials and auth cookies from any log line."""
    return _SECRET_PATTERN.sub(lambda match: match.group(1) + "***", str(text))


class EventLog:
    """Timestamped append-only event log bounded to MAX_LOG_BYTES at start."""

    def __init__(self, stream, path=None, owned=False):
        self._stream = stream
        self.path = path
        self._owned = owned
        self._lock = threading.Lock()
        self._closed = False

    @classmethod
    def open(cls, path=None):
        if path is None:
            return cls(sys.stderr, None, False)
        path = Path(path)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                size = path.stat().st_size
            except OSError:
                size = 0
            if size > MAX_LOG_BYTES:
                with open(path, "w", encoding="utf-8"):
                    pass
            stream = open(path, "a", encoding="utf-8")
            return cls(stream, path, True)
        except OSError:
            return cls(sys.stderr, None, False)

    def event(self, message: str) -> None:
        line = (
            time.strftime("%Y-%m-%d %H:%M:%S")
            + " "
            + redact_secrets(message)
            + "\n"
        )
        with self._lock:
            if self._closed:
                return
            try:
                self._stream.write(line)
                self._stream.flush()
            except (OSError, ValueError):
                pass

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
            if self._owned:
                try:
                    self._stream.close()
                except OSError:
                    pass


class InstanceLock:
    """Single-instance ``flock`` plus pidfile in the runtime directory."""

    def __init__(self, runtime_dir):
        self.runtime_dir = Path(runtime_dir)
        self.lock_path = self.runtime_dir / LOCK_FILENAME
        self.pid_path = self.runtime_dir / PID_FILENAME
        self._fd = None

    def acquire(self):
        self.runtime_dir.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.lock_path, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            try:
                os.close(fd)
            except OSError:
                pass
            if error.errno in (errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK):
                raise AlreadyOpenError() from error
            raise
        self._fd = fd
        return self

    def write_pid(self) -> None:
        if self._fd is None:
            raise RuntimeError("lock not acquired")
        with open(self.pid_path, "w", encoding="utf-8") as handle:
            handle.write(f"{os.getpid()}\n")
            handle.flush()
            try:
                os.fsync(handle.fileno())
            except OSError:
                pass

    def release(self) -> None:
        if self._fd is None:
            return
        fd = self._fd
        self._fd = None
        try:
            try:
                content = self.pid_path.read_text(encoding="utf-8").strip()
            except OSError:
                content = None
            if content == str(os.getpid()):
                try:
                    self.pid_path.unlink()
                except OSError:
                    pass
        finally:
            try:
                self.lock_path.unlink()
            except OSError:
                pass
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            except OSError:
                pass
            try:
                os.close(fd)
            except OSError:
                pass


def _resolve_log_path(args):
    if args.log_file is not None:
        return Path(args.log_file)
    env_log = os.environ.get(LOG_FILE_ENV)
    if env_log:
        return Path(env_log)
    if getattr(args, "screen", False):
        return SCREEN_LOG_PATH
    return None


def _make_settings(args, config) -> Settings:
    return Settings(
        host=args.host,
        port=resolve_port(args.port, config),
        roms_root=args.roms_root,
        es_systems=args.es_systems,
        user_es_dir=args.user_es_dir,
        state_dir=args.state_dir,
        es_api=args.es_api,
        es_enabled=args.es_enabled,
    )


def _load_table(settings: Settings):
    paths = system_table_paths(settings)
    if not paths:
        raise ValueError("no se encontró es_systems.cfg.")
    return load_system_table(paths, settings.roms_root)


def _install_signals(stop_event):
    previous = {}

    def request_stop(signum, frame):
        stop_event.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            previous[sig] = signal.getsignal(sig)
            signal.signal(sig, request_stop)
        except (ValueError, OSError):
            pass
    return previous


def _restore_signals(previous) -> None:
    for sig, handler in previous.items():
        try:
            signal.signal(sig, handler)
        except (ValueError, OSError):
            pass


def _deadline(seconds):
    if seconds is None:
        return None
    return time.monotonic() + max(0.0, float(seconds))


def _encode_matrix(url: str):
    try:
        return qr.encode(url, "M")
    except ValueError:
        return qr.encode(url, "L")


def _localized(language, title_key, body_key, params=None):
    locale = i18n.normalize_locale(language) or i18n.DEFAULT_LOCALE
    values = dict(params or {})
    return (
        locale,
        i18n.translate(locale, title_key, **values),
        i18n.translate(locale, body_key, **values),
    )


def _show_error_screen(
    args,
    log,
    title_key,
    body_key,
    *,
    language="es",
    theme="cyberpunk",
    params=None,
):
    """Show a localized state/error screen; fall back to the ES messagebox."""
    if not getattr(args, "screen", False):
        return False
    locale, title, body = _localized(language, title_key, body_key, params)
    screen = None
    shown = False
    try:
        screen = qrscreen.Screen(theme_id=theme, language=locale)
        try:
            opened = bool(screen.open())
        except Exception as error:
            log.event(f"screen error: open failed: {type(error).__name__}")
            opened = False
        if opened:
            try:
                canvas = qrscreen.render_message_canvas(
                    title, body, theme_id=theme, language=locale
                )
                screen.present(canvas)
                shown = True
            except Exception as error:
                log.event(f"screen error: render failed: {type(error).__name__}")
                shown = False
        if shown:
            timeout = getattr(args, "seconds", None)
            if timeout is None:
                timeout = ERROR_SCREEN_SECONDS
            stop = threading.Event()
            previous = _install_signals(stop)
            try:
                end = time.monotonic() + max(0.0, float(timeout))
                while not stop.is_set() and time.monotonic() < end:
                    try:
                        if screen.poll_exit():
                            break
                    except Exception:
                        break
                    stop.wait(max(0.0, TICK_SECONDS))
            finally:
                _restore_signals(previous)
    except Exception as error:
        log.event(f"screen error: {type(error).__name__}")
        shown = False
    finally:
        if screen is not None:
            try:
                screen.close()
            except Exception:
                pass
    if not shown:
        log.event("screen error: SDL unavailable")
        if not getattr(args, "no_es", False):
            qrscreen.post_message(args.es_api, f"{title}\n{body}")
    return shown


def _start_server_thread(server):
    thread = threading.Thread(
        target=server.serve_forever,
        kwargs={"poll_interval": 0.1},
        daemon=True,
        name="knulli-webdrop-http",
    )
    thread.start()
    return thread


def _shutdown_server(server, server_thread, storage, log) -> None:
    try:
        server.closing.set()
    except Exception:
        pass
    if server_thread is not None and not server_thread.is_alive():
        # A server that never entered serve_forever would leave BaseServer's
        # shutdown event unset; call it from a bounded daemon to avoid hanging.
        outcome = {}

        def call_shutdown():
            try:
                server.shutdown()
            except Exception as error:  # noqa: BLE001
                outcome["error"] = error

        worker = threading.Thread(
            target=call_shutdown,
            daemon=True,
            name="knulli-webdrop-shutdown",
        )
        worker.start()
        worker.join(timeout=0.5)
        if worker.is_alive():
            log.event("shutdown error: server shutdown did not return")
        elif "error" in outcome:
            log.event(
                "shutdown error: server shutdown "
                f"{type(outcome['error']).__name__}"
            )
    else:
        try:
            server.shutdown()
        except Exception as error:
            log.event(f"shutdown error: server shutdown {type(error).__name__}")
    try:
        server.server_close()
    except Exception as error:
        log.event(f"shutdown error: server close {type(error).__name__}")
    try:
        idle = server.wait_idle(SHUTDOWN_GRACE_SECONDS)
    except Exception:
        idle = True
    if not idle:
        try:
            active = server.active_count
        except Exception:
            active = -1
        log.event(f"shutdown drain timeout active={active}")
    if server_thread is not None:
        try:
            server_thread.join(timeout=0.5)
        except Exception:
            pass
    try:
        removed = storage.cleanup_staging()
        log.event(f"staging cleanup removed={removed}")
    except OSError as error:
        log.event(f"staging cleanup failed: {error.strerror or error}")


def _run_headless(
    args, settings, config, auth, server, storage, lock, log, port
) -> int:
    server_thread = _start_server_thread(server)
    log.event(
        f"start mode=headless port={port} "
        f"pin_enabled={'true' if config.pin_enabled else 'false'}"
    )
    stop = threading.Event()
    previous = _install_signals(stop)
    reason = "signal"
    code = 0
    try:
        try:
            print(
                f"http://{display_host(settings.host)}:{port}/",
                flush=True,
            )
            if auth.enabled:
                print(f"PIN {auth.pin_display()}", flush=True)
        except OSError:
            pass
        end = _deadline(args.seconds)
        while True:
            if stop.is_set():
                reason = "signal"
                break
            if end is not None and time.monotonic() >= end:
                reason = "timeout"
                break
            if not server_thread.is_alive():
                log.event("error server thread stopped unexpectedly")
                reason = "server_died"
                code = 1
                break
            stop.wait(max(0.0, TICK_SECONDS))
    except KeyboardInterrupt:
        reason = "signal"
    finally:
        _restore_signals(previous)
        _shutdown_server(server, server_thread, storage, log)
        lock.release()
        log.event(f"shutdown reason={reason} port={port}")
    return code


def _run_screen(
    args, settings, config, auth, server, storage, lock, log, port
) -> int:
    server_thread = _start_server_thread(server)
    log.event(
        f"start mode=screen port={port} "
        f"pin_enabled={'true' if config.pin_enabled else 'false'}"
    )
    screen = None
    opened = False
    try:
        screen = qrscreen.Screen(
            theme_id=config.theme, language=config.language
        )
        opened = bool(screen.open())
    except Exception as error:
        log.event(f"screen error: open failed: {type(error).__name__}")
        opened = False

    if not opened:
        log.event("screen open failed")
        if screen is not None:
            try:
                screen.close()
            except Exception:
                pass
        _shutdown_server(server, server_thread, storage, log)
        locale, title, body = _localized(
            config.language,
            "qr.state.server_error",
            "qr.state.screen_error_body",
        )
        if settings.es_enabled:
            qrscreen.post_message(settings.es_api, f"{title}\n{body}")
        lock.release()
        log.event(f"shutdown reason=screen_open_failed port={port}")
        return 1

    stop = threading.Event()
    previous = _install_signals(stop)
    locale = i18n.normalize_locale(config.language) or i18n.DEFAULT_LOCALE
    reason = "close"
    code = 0
    last_key = None
    next_ip_check = 0.0
    try:
        end = _deadline(args.seconds)
        while True:
            if stop.is_set():
                reason = "signal"
                break
            if end is not None and time.monotonic() >= end:
                reason = "timeout"
                break
            if not server_thread.is_alive():
                log.event("error server thread stopped unexpectedly")
                reason = "server_died"
                code = 1
                break
            now = time.monotonic()
            if last_key is None or now >= next_ip_check:
                next_ip_check = now + IP_REFRESH_SECONDS
                try:
                    address = qrscreen.lan_ip()
                except Exception:
                    address = None
                if address is None:
                    key = ("message", "no_network")
                    if key != last_key:
                        try:
                            title = i18n.translate(
                                locale, "qr.state.no_network"
                            )
                            body = i18n.translate(
                                locale, "qr.state.no_network_body"
                            )
                            canvas = qrscreen.render_message_canvas(
                                title,
                                body,
                                theme_id=config.theme,
                                language=config.language,
                            )
                            screen.present(canvas)
                            last_key = key
                        except Exception as error:
                            log.event(
                                "error screen render failed: "
                                f"{type(error).__name__}"
                            )
                            reason = "render_error"
                            code = 1
                            break
                else:
                    key = ("qr", address)
                    if key != last_key:
                        pin = auth.pin if auth.enabled else None
                        try:
                            url = qrscreen.build_url(address, port, pin)
                            matrix = _encode_matrix(url)
                            canvas = qrscreen.render_canvas(
                                matrix,
                                theme_id=config.theme,
                                language=config.language,
                                pin=pin,
                                url=url,
                            )
                            screen.present(canvas)
                            last_key = key
                        except Exception as error:
                            log.event(
                                "error screen render failed: "
                                f"{type(error).__name__}"
                            )
                            reason = "render_error"
                            code = 1
                            break
            try:
                if screen.poll_exit():
                    reason = "close"
                    break
            except Exception as error:
                log.event(
                    f"error screen event poll failed: {type(error).__name__}"
                )
                reason = "screen_error"
                code = 1
                break
            stop.wait(max(0.0, TICK_SECONDS))
    except KeyboardInterrupt:
        reason = "signal"
    except Exception as error:
        log.event(f"error screen loop failed: {type(error).__name__}")
        reason = "error"
        code = 1
    finally:
        _restore_signals(previous)
        if screen is not None:
            try:
                screen.close()
            except Exception as error:
                log.event(f"error screen close failed: {type(error).__name__}")
        _shutdown_server(server, server_thread, storage, log)
        lock.release()
        log.event(f"shutdown reason={reason} port={port}")
    return code


def _check_fail(message) -> int:
    text = " ".join(str(message).splitlines()).strip()
    print(f"knulli-webdrop: {text}", file=sys.stderr, flush=True)
    return 1


def _static_missing() -> list[str]:
    # i18n.js is generated at runtime by the server; the rest are files.
    generated = {"i18n.js"}
    missing = []
    web_dir = Path(server_module.WEB_DIR)
    for name in server_module.STATIC_FILES:
        if name in generated:
            continue
        path = web_dir / name
        try:
            if not path.is_file() or path.stat().st_size <= 0:
                missing.append(name)
                continue
            with open(path, "rb") as handle:
                handle.read(1)
        except OSError:
            missing.append(name)
    return missing


def _lock_is_held(runtime_dir) -> bool:
    path = Path(runtime_dir) / LOCK_FILENAME
    if not path.exists():
        return False
    fd = None
    try:
        try:
            fd = os.open(path, os.O_RDWR)
        except OSError:
            try:
                fd = os.open(path, os.O_RDONLY)
            except OSError:
                return False
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return True
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        except OSError:
            pass
        return False
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass


def _run_check(args) -> int:
    try:
        config = load_config(args.state_dir)
    except ConfigError as error:
        return _check_fail(error)
    settings = _make_settings(args, config)
    try:
        table = _load_table(settings)
    except (ValueError, OSError) as error:
        return _check_fail(error)
    missing = _static_missing()
    if missing:
        return _check_fail(f"missing static file: {missing[0]}")
    if _lock_is_held(args.runtime_dir):
        return _check_fail("KNULLI WebDrop is already open.")
    auth = AuthManager(enabled=config.pin_enabled)
    storage = Storage(settings.roms_root, settings.state_dir / "staging")
    try:
        server = build_server(
            settings,
            table=table,
            classifier=Classifier(table),
            storage=storage,
            es=EsApi(base_url=settings.es_api, enabled=settings.es_enabled),
            config=config,
            auth=auth,
        )
    except (OSError, OverflowError, ValueError) as error:
        detail = getattr(error, "strerror", None) or str(error)
        if getattr(error, "errno", None) == errno.EADDRINUSE:
            return _check_fail(
                f"port {settings.port} is already in use"
            )
        return _check_fail(f"cannot bind port {settings.port}: {detail}")
    try:
        port = server.server_address[1]
        print(
            f"http://{display_host(settings.host)}:{port}/",
            flush=True,
        )
    finally:
        try:
            server.server_close()
        except Exception:
            pass
    return 0


def _run_print_only(args) -> int:
    try:
        config = load_config(args.state_dir)
    except ConfigError as error:
        print(f"knulli-webdrop: {error}", file=sys.stderr, flush=True)
        return 1
    locale = i18n.normalize_locale(config.language) or i18n.DEFAULT_LOCALE
    port = resolve_port(args.port, config)
    if (
        not isinstance(port, int)
        or isinstance(port, bool)
        or not 1 <= port <= 65535
    ):
        print(
            i18n.translate(locale, "qr.error.port_invalid"),
            file=sys.stderr,
            flush=True,
        )
        return 1
    auth = AuthManager(enabled=config.pin_enabled)
    pin = auth.pin if auth.enabled else None
    if auth.enabled and not pin:
        print(
            i18n.translate(locale, "qr.error.missing_pin"),
            file=sys.stderr,
            flush=True,
        )
        return 1
    host = qrscreen.lan_ip() or display_host(args.host)
    url = qrscreen.build_url(host, port, pin)
    lines = ["KNULLI WebDrop", i18n.translate(locale, "qr.fallback.open")]
    if pin:
        lines.append(f"PIN {auth.pin_display()}")
    lines.append(url)

    matrix = None
    if args.print_only or args.png is not None:
        try:
            matrix = _encode_matrix(url)
        except Exception:
            print(
                i18n.translate(locale, "qr.error.qr_failed"),
                file=sys.stderr,
                flush=True,
            )
            return 1
    if args.png is not None:
        try:
            png = qr.to_png(matrix)
        except Exception:
            print(
                i18n.translate(locale, "qr.error.qr_failed"),
                file=sys.stderr,
                flush=True,
            )
            return 1
        try:
            Path(args.png).write_bytes(png)
        except OSError as error:
            print(
                i18n.translate(
                    locale, "qr.error.png_write_failed", error=error
                ),
                file=sys.stderr,
                flush=True,
            )
            return 1

    text = "\n".join(lines)
    print(text, flush=True)
    if not args.no_es:
        qrscreen.post_message(args.es_api, text)
    return 0


def _run_app(args) -> int:
    screen_mode = bool(args.screen)
    log = EventLog.open(_resolve_log_path(args))
    lock = None
    try:
        try:
            config = load_config(args.state_dir)
        except ConfigError as error:
            log.event(f"config error: {error}")
            if not screen_mode:
                print(f"knulli-webdrop: {error}", file=sys.stderr, flush=True)
            _show_error_screen(
                args,
                log,
                "qr.state.config_error",
                "qr.state.config_error_body",
            )
            log.event("shutdown reason=config_error")
            return 1
        settings = _make_settings(args, config)
        mode = "screen" if screen_mode else "headless"

        lock = InstanceLock(args.runtime_dir)
        try:
            lock.acquire()
        except AlreadyOpenError:
            log.event("already open code=server.already_open")
            if not screen_mode:
                print(
                    "knulli-webdrop: KNULLI WebDrop is already open.",
                    file=sys.stderr,
                    flush=True,
                )
            _show_error_screen(
                args,
                log,
                "qr.state.already_open",
                "qr.state.already_open_body",
                language=config.language,
                theme=config.theme,
            )
            log.event("shutdown reason=already_open")
            return 1
        except OSError as error:
            detail = getattr(error, "strerror", None) or str(error)
            log.event(f"runtime lock error: {detail}")
            if not screen_mode:
                print(
                    f"knulli-webdrop: runtime error: {detail}",
                    file=sys.stderr,
                    flush=True,
                )
            _show_error_screen(
                args,
                log,
                "qr.state.server_error",
                "qr.state.server_error_body",
                language=config.language,
                theme=config.theme,
            )
            log.event("shutdown reason=runtime_error")
            return 1
        log.event("runtime lock acquired")
        try:
            lock.write_pid()
        except OSError as error:
            detail = getattr(error, "strerror", None) or str(error)
            log.event(f"runtime pid error: {detail}")
            lock.release()
            if not screen_mode:
                print(
                    f"knulli-webdrop: runtime error: {detail}",
                    file=sys.stderr,
                    flush=True,
                )
            _show_error_screen(
                args,
                log,
                "qr.state.server_error",
                "qr.state.server_error_body",
                language=config.language,
                theme=config.theme,
            )
            log.event("shutdown reason=runtime_error")
            return 1

        remove_legacy_token(settings.state_dir, log=log.event)
        storage = Storage(
            settings.roms_root, settings.state_dir / "staging"
        )
        try:
            removed = storage.cleanup_staging()
        except OSError as error:
            detail = getattr(error, "strerror", None) or str(error)
            log.event(f"staging cleanup failed: {detail}")
            lock.release()
            if not screen_mode:
                print(
                    f"knulli-webdrop: staging error: {detail}",
                    file=sys.stderr,
                    flush=True,
                )
            _show_error_screen(
                args,
                log,
                "qr.state.server_error",
                "qr.state.server_error_body",
                language=config.language,
                theme=config.theme,
            )
            log.event("shutdown reason=staging_error")
            return 1
        log.event(f"staging cleanup removed={removed}")

        try:
            table = _load_table(settings)
        except (ValueError, OSError) as error:
            log.event(f"table error: {error}")
            lock.release()
            if not screen_mode:
                print(f"knulli-webdrop: {error}", file=sys.stderr, flush=True)
            _show_error_screen(
                args,
                log,
                "qr.state.table_error",
                "qr.state.table_error_body",
                language=config.language,
                theme=config.theme,
            )
            log.event("shutdown reason=table_error")
            return 1

        auth = AuthManager(enabled=config.pin_enabled)
        classifier = Classifier(table)
        es = EsApi(base_url=settings.es_api, enabled=settings.es_enabled)
        try:
            server = build_server(
                settings,
                table=table,
                classifier=classifier,
                storage=storage,
                es=es,
                config=config,
                auth=auth,
            )
        except OSError as error:
            code = getattr(error, "errno", None)
            detail = getattr(error, "strerror", None) or str(error)
            log.event(
                f"bind error port={settings.port} errno={code} "
                f"message={detail}"
            )
            lock.release()
            if not screen_mode:
                if code == errno.EADDRINUSE:
                    print(
                        f"knulli-webdrop: port {settings.port} is already in "
                        "use",
                        file=sys.stderr,
                        flush=True,
                    )
                else:
                    print(
                        f"knulli-webdrop: cannot bind port {settings.port}: "
                        f"{detail}",
                        file=sys.stderr,
                        flush=True,
                    )
            if code == errno.EADDRINUSE:
                title_key = "qr.state.port_busy"
                body_key = "qr.state.port_busy_body"
                params = {"port": settings.port}
            else:
                title_key = "qr.state.bind_error"
                body_key = "qr.state.bind_error_body"
                params = {
                    "port": settings.port,
                    "errno": code if code is not None else 0,
                }
            _show_error_screen(
                args,
                log,
                title_key,
                body_key,
                language=config.language,
                theme=config.theme,
                params=params,
            )
            log.event("shutdown reason=bind_error")
            return 1

        actual_port = server.server_address[1]
        if screen_mode:
            return _run_screen(
                args,
                settings,
                config,
                auth,
                server,
                storage,
                lock,
                log,
                actual_port,
            )
        return _run_headless(
            args,
            settings,
            config,
            auth,
            server,
            storage,
            lock,
            log,
            actual_port,
        )
    finally:
        if lock is not None:
            lock.release()
        log.close()


def main(argv=None) -> int:
    args = parse_args(argv)
    if args.check:
        return _run_check(args)
    if args.print_only or args.png is not None:
        return _run_print_only(args)
    return _run_app(args)


if __name__ == "__main__":
    raise SystemExit(main())
