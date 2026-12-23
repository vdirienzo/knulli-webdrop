"""HTTP server of knulli-webdrop: static page, JSON API and streaming uploads."""

import errno
import json
import os
import sys
import threading
import time
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import __version__, archives, i18n
from . import config as config_module
from .auth import AuthManager
from .classify import Decision, extension
from .config import (
    CONFIG_FILENAME,
    Config,
    ConfigError,
    DEFAULT_CONFIG,
    SUPPORTED_LANGUAGES,
)
from .storage import StorageError, free_bytes, safe_name
from .themes import THEME_NAMES

CSP = "default-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"

MAX_JSON_BYTES = 64 * 1024
MAX_CLASSIFY_BYTES = 1 * 1024 * 1024
MAX_CLASSIFY_NAMES = 500
MAX_PREVIEW_ENTRIES = archives.MAX_ARCHIVE_ENTRIES
MAX_ENTRY_NAME_BYTES = archives.MAX_ENTRY_NAME_BYTES
MAX_TOTAL_NAME_BYTES = archives.MAX_TOTAL_NAME_BYTES
MAX_CLASSIFY_TOTAL_ENTRIES = 20_000
MAX_LOGIN_BYTES = 256
MAX_TOTAL_ENTRIES = 1_000_000_000

ARCHIVE_ERROR_CODES = ("corrupt", "encrypted", "empty", "too_many", "too_large")
ARCHIVE_EXTENSIONS = ("zip", "7z")
JSON_ENDPOINTS = ("/api/classify", "/api/move", "/api/refresh", "/api/config")
MUTATION_METHODS = ("POST", "PUT", "PATCH", "DELETE")

# Catalog key aliases for codes emitted by modules whose catalog spelling
# differs; the existing catalog key is used and the original code stays stable
# where it is part of a module contract.
_CODE_ALIASES = {
    "classify.md_not_megadrive": "classify.md_not_rom",
}

WEB_DIR = Path(__file__).parent / "web"
STATIC_FILES = {
    "index.html": "text/html; charset=utf-8",
    "app.css": "text/css; charset=utf-8",
    "app.js": "application/javascript; charset=utf-8",
    "zip.js": "application/javascript; charset=utf-8",
    "themes.css": "text/css; charset=utf-8",
    "i18n.js": "application/javascript; charset=utf-8",
}
STATIC_ROUTES = {
    "/": "index.html",
    "/app.css": "app.css",
    "/app.js": "app.js",
    "/zip.js": "zip.js",
    "/themes.css": "themes.css",
    "/i18n.js": "i18n.js",
}


@dataclass
class Settings:
    """Runtime settings of the web app; defaults match the console paths."""

    host: str = "0.0.0.0"
    port: int = 8080
    roms_root: Path = Path("/userdata/roms")
    es_systems: Path = Path("/usr/share/emulationstation/es_systems.cfg")
    user_es_dir: Path = Path("/userdata/system/configs/emulationstation")
    state_dir: Path = Path("/userdata/system/tools/knulli-webdrop")
    es_api: str = "http://127.0.0.1:1234"
    es_enabled: bool = True
    reserve_bytes: int = 64 << 20
    max_upload_bytes: int = 16 << 30
    chunk_size: int = 1 << 20


# Thin wrappers keep the config module as the single implementation while
# allowing tests to patch either ``server.*`` or ``config.*`` names.
def load_config(*args, **kwargs):
    return config_module.load_config(*args, **kwargs)


def save_config(*args, **kwargs):
    return config_module.save_config(*args, **kwargs)


def update_config(*args, **kwargs):
    return config_module.update_config(*args, **kwargs)


def validate_config(*args, **kwargs):
    return config_module.validate_config(*args, **kwargs)


class _ApiError(Exception):
    """An HTTP error answer with a structured, localized JSON body."""

    def __init__(
        self,
        status,
        code,
        params=None,
        *,
        close=False,
        extra=None,
        headers=None,
    ):
        super().__init__(code)
        self.status = status
        self.code = code
        self.params = dict(params or {})
        self.close = close
        self.extra = dict(extra or {})
        self.headers = list(headers or [])


def _config_dict(config: Config) -> dict:
    return {
        "schema": config.schema,
        "port": config.port,
        "pin_enabled": config.pin_enabled,
        "language": config.language,
        "theme": config.theme,
    }


def _has_catalog_key(key: str) -> bool:
    for catalog in i18n.CATALOGS.values():
        if key in catalog:
            return True
    return False


def _render_code(locale: str, code: str | None, params=None, fallback=None) -> str:
    if not code:
        if fallback is not None:
            return fallback
        return ""
    key = _CODE_ALIASES.get(code, code)
    if _has_catalog_key(key):
        return i18n.translate(locale, key, **dict(params or {}))
    if fallback is not None:
        return fallback
    return i18n.translate(locale, key, **dict(params or {}))


def _decision_payload(decision: Decision, locale: str, name: str | None = None) -> dict:
    """Render a Decision in ``locale`` while keeping structured descriptors."""
    params = dict(decision.reason_params or {})
    reason_code = decision.reason_code
    reason = _render_code(
        locale,
        reason_code,
        params,
        fallback=decision.reason,
    )
    warnings = []
    warnings_meta = []
    for index, (code, warning_params) in enumerate(decision.warnings_meta):
        meta_params = dict(warning_params or {})
        normalized_code = _CODE_ALIASES.get(code, code)
        warnings_meta.append({"code": normalized_code, "params": meta_params})
        fallback = (
            decision.warnings[index]
            if index < len(decision.warnings)
            else None
        )
        warnings.append(_render_code(locale, code, meta_params, fallback=fallback))
    if len(decision.warnings) > len(warnings_meta):
        warnings.extend(decision.warnings[len(warnings_meta):])
    ext = decision.ext or (extension(name) if name else "")
    ext = ext.lower().lstrip(".")
    return {
        "system": decision.system,
        "confidence": decision.confidence,
        "reason": reason,
        "candidates": list(decision.candidates),
        "warnings": warnings,
        "inspect": ext in ARCHIVE_EXTENSIONS,
        "reason_code": _CODE_ALIASES.get(reason_code, reason_code),
        "reason_params": params,
        "warnings_meta": warnings_meta,
        "error_code": decision.error_code,
    }


def _origin_matches(origin: str | None, host: str | None) -> bool:
    """Tell whether an Origin header names the same ``http://<Host>`` origin."""
    if not isinstance(origin, str) or not origin:
        return False
    if origin.strip().lower() == "null":
        return False
    if not isinstance(host, str) or not host.strip():
        return False
    try:
        origin_parts = urlsplit(origin.strip())
        host_parts = urlsplit("//" + host.strip())
        if origin_parts.scheme.lower() != "http":
            return False
        if origin_parts.path not in ("", "/") or origin_parts.query or origin_parts.fragment:
            return False
        if origin_parts.username is not None or origin_parts.password is not None:
            return False
        if not origin_parts.hostname or not host_parts.hostname:
            return False
        if origin_parts.hostname.lower() != host_parts.hostname.lower():
            return False
        origin_port = origin_parts.port
        host_port = host_parts.port
    except ValueError:
        return False
    return (origin_port if origin_port is not None else 80) == (
        host_port if host_port is not None else 80
    )


def _load_static() -> dict[str, tuple[bytes, str]]:
    """Read the page files once; missing files are simply not in the table."""
    static: dict[str, tuple[bytes, str]] = {}
    for filename, content_type in STATIC_FILES.items():
        path = WEB_DIR / filename
        try:
            data = path.read_bytes()
        except OSError:
            continue
        static[filename] = (data, content_type)
    return static


class WebDropServer(ThreadingHTTPServer):
    """Threaded HTTP server with caps on active requests and connections."""

    daemon_threads = True
    request_queue_size = 16
    max_clients = 8
    max_connections = 64
    block_on_close = False

    def __init__(self, settings, table, classifier, storage, es, config, auth):
        self.settings = settings
        self.table = table
        self.classifier = classifier
        self.storage = storage
        self.es = es
        self.config = config
        self.auth = auth
        self.closing = threading.Event()
        self._config_lock = threading.Lock()
        self.static = _load_static()
        self._active = 0
        self._active_cond = threading.Condition(threading.Lock())
        self._connections = 0
        self._connections_lock = threading.Lock()
        super().__init__((settings.host, settings.port), WebDropHandler)

    @property
    def active_count(self) -> int:
        with self._active_cond:
            return self._active

    @property
    def connection_count(self) -> int:
        with self._connections_lock:
            return self._connections

    def begin_request(self) -> bool:
        """Reserve one active request slot; return False when at capacity."""
        with self._active_cond:
            if self._active >= self.max_clients:
                return False
            self._active += 1
            return True

    def end_request(self) -> None:
        """Release an active request slot and wake ``wait_idle`` waiters."""
        with self._active_cond:
            if self._active > 0:
                self._active -= 1
            self._active_cond.notify_all()

    def wait_idle(self, timeout: float) -> bool:
        """Wait up to ``timeout`` seconds for active requests to finish."""
        deadline = time.monotonic() + max(0.0, float(timeout))
        with self._active_cond:
            while self._active > 0:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return False
                self._active_cond.wait(remaining)
            return True

    def process_request(self, request, client_address):
        with self._connections_lock:
            if self._connections >= self.max_connections:
                overloaded = True
            else:
                self._connections += 1
                overloaded = False
        if overloaded:
            self._answer_overloaded(request)
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            with self._connections_lock:
                self._connections -= 1
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            with self._connections_lock:
                self._connections -= 1

    @staticmethod
    def _answer_overloaded(request):
        """Answer 503 on the raw socket without starting a thread."""
        body = json.dumps(
            {
                "error": i18n.translate("es", "server.overloaded"),
                "code": "server.overloaded",
                "params": {},
            },
            ensure_ascii=False,
        ).encode("utf-8")
        response = (
            b"HTTP/1.1 503 Service Unavailable\r\n"
            b"Content-Type: application/json; charset=utf-8\r\n"
            b"Content-Length: " + str(len(body)).encode("ascii") + b"\r\n"
            b"Content-Language: es\r\n"
            b"Cache-Control: no-store\r\n"
            b"X-Content-Type-Options: nosniff\r\n"
            b"Referrer-Policy: no-referrer\r\n"
            b"Connection: close\r\n"
            b"\r\n" + body
        )
        try:
            request.sendall(response)
        except OSError:
            pass

    def handle_error(self, request, client_address):
        """Print a single line instead of a traceback for socket errors."""
        error = sys.exception()
        if isinstance(client_address, tuple) and client_address:
            host = client_address[0]
        else:
            host = str(client_address)
        if error is None:
            detail = "unknown error"
        else:
            detail = f"{type(error).__name__}: {error}".replace("\n", " ")
        try:
            sys.stderr.write(f"knulli-webdrop: error from {host}: {detail}\n")
        except OSError:
            pass


def build_server(
    settings: Settings,
    *,
    table,
    classifier,
    storage,
    es,
    config=None,
    auth=None,
) -> WebDropServer:
    """Create a configured server; the caller starts it with serve_forever."""
    if config is None:
        config = load_config(settings.state_dir)
    if auth is None:
        auth = AuthManager(enabled=config.pin_enabled)
    return WebDropServer(settings, table, classifier, storage, es, config, auth)


class WebDropHandler(BaseHTTPRequestHandler):
    """Handles one request at a time on its connection."""

    protocol_version = "HTTP/1.1"
    timeout = 30
    server_version = "knulli-webdrop"
    sys_version = ""

    # -- plumbing -----------------------------------------------------------

    def log_message(self, format, *args):
        """Keep the console and the test output free of per-request lines."""

    def handle_one_request(self):
        self._locale = None
        self._query = None
        super().handle_one_request()

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def do_PUT(self):
        self._handle("PUT")

    def do_HEAD(self):
        self._handle("HEAD")

    def do_OPTIONS(self):
        self._handle("OPTIONS")

    def do_DELETE(self):
        self._handle("DELETE")

    def do_PATCH(self):
        self._handle("PATCH")

    def _parse_query(self):
        path = getattr(self, "path", "")
        try:
            parsed = parse_qs(urlsplit(path).query, keep_blank_values=True)
        except ValueError:
            return {}
        # URLs typed by hand from the 640x480 bitmap screen are uppercased by
        # the QR font (e.g. ?PIN=482913); query keys are case-insensitive here.
        return {key.lower(): values for key, values in parsed.items()}

    def _request_path(self):
        path = getattr(self, "path", "")
        try:
            return urlsplit(path).path
        except ValueError:
            return path.split("?", 1)[0]

    def _compute_locale(self, query):
        config_locale = None
        server = getattr(self, "server", None)
        if server is not None:
            try:
                config_locale = server.config.language
            except AttributeError:
                config_locale = None
        return i18n.resolve_request_locale(
            getattr(self, "headers", None), query, config_locale
        )

    def _begin_request(self):
        self._query = self._parse_query()
        self._locale = self._compute_locale(self._query)

    def _current_locale(self):
        if getattr(self, "_locale", None) is not None:
            return self._locale
        return self._compute_locale(self._parse_query())

    def _handle(self, method):
        if not self.server.begin_request():
            self.close_connection = True
            self._query = self._parse_query()
            self._locale = self._compute_locale(self._query)
            self._send_api_error(_ApiError(503, "server.overloaded", close=True))
            return
        try:
            try:
                self._begin_request()
                self._dispatch(method)
            except _ApiError as error:
                self._send_api_error(error)
            except (BrokenPipeError, ConnectionResetError):
                self.close_connection = True
            except Exception as error:
                # A handler must never raise: log one line, then answer a JSON 500.
                message = str(error).replace("\r", " ").replace("\n", " ")
                try:
                    sys.stderr.write(
                        f"knulli-webdrop: {type(error).__name__}: {message}\n"
                    )
                except OSError:
                    pass
                locale = self._current_locale()
                self._json(
                    500,
                    {
                        "error": i18n.translate(locale, "server.internal_error"),
                        "code": "server.internal_error",
                        "params": {},
                    },
                    close=True,
                )
        finally:
            self.server.end_request()

    def _send(self, status, body=b"", content_type=None, extra_headers=(), csp=False):
        try:
            self.send_response(status)
            if content_type is not None:
                self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            if csp:
                self.send_header("Content-Security-Policy", CSP)
            for name, value in extra_headers:
                self.send_header(name, value)
            if self.close_connection:
                self.send_header("Connection", "close")
            self.end_headers()
            if body and getattr(self, "command", None) != "HEAD":
                self.wfile.write(body)
        except OSError:
            self.close_connection = True

    def send_error(self, code, message=None, explain=None):
        """Answer malformed requests and unknown methods with the usual JSON error."""
        if code == 501:
            code = 404
            key = "server.not_found"
        elif code < 500:
            key = "server.invalid_request"
        else:
            key = "server.internal_error"
        self.close_connection = True
        locale = self._current_locale()
        self._json(
            code,
            {
                "error": i18n.translate(locale, key),
                "code": key,
                "params": {},
            },
        )

    def _json(self, status, payload, *, extra_headers=(), close=False):
        if close:
            self.close_connection = True
        locale = self._current_locale()
        headers = list(extra_headers)
        headers.append(("Content-Language", locale))
        headers.append(("Vary", "Accept-Language, Cookie"))
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send(
            status,
            body,
            "application/json; charset=utf-8",
            extra_headers=headers,
        )

    def _send_api_error(self, error: _ApiError):
        locale = self._current_locale()
        payload = {
            "error": _render_code(locale, error.code, error.params),
            "code": _CODE_ALIASES.get(error.code, error.code),
            "params": dict(error.params),
        }
        payload.update(error.extra)
        self._json(
            error.status,
            payload,
            extra_headers=error.headers,
            close=error.close,
        )

    # -- auth ---------------------------------------------------------------

    def _cookies(self):
        header = self.headers.get("Cookie")
        cookies = {}
        if not header:
            return cookies
        for part in header.split(";"):
            name, separator, value = part.strip().partition("=")
            if separator and name not in cookies:
                cookies[name] = value.strip()
        return cookies

    def _session_cookie(self, token):
        return f"kw_session={token}; Path=/; HttpOnly; SameSite=Strict"

    def _clear_session_cookie(self):
        return "kw_session=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0"

    def _clear_legacy_cookie(self):
        return "kw_token=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0"

    def _lang_cookie(self, locale):
        return f"kw_lang={locale}; Path=/; Max-Age=31536000; SameSite=Lax"

    def _client_ip(self):
        address = getattr(self, "client_address", None)
        if isinstance(address, tuple) and address:
            return str(address[0])
        return str(address)

    def _is_public(self, method, path):
        if not self.server.auth.enabled:
            return True
        if method == "GET" and path in (
            "/",
            "/app.css",
            "/app.js",
            "/zip.js",
            "/themes.css",
            "/i18n.js",
            "/favicon.ico",
            "/healthz",
            "/api/auth",
        ):
            return True
        return method == "POST" and path in ("/api/login", "/api/logout")

    def _check_auth(self, method, path):
        if self._is_public(method, path):
            return
        cookies = self._cookies()
        token = cookies.get("kw_session")
        if token is None:
            raise _ApiError(401, "server.unauthorized", close=True)
        if not self.server.auth.validate_session(token):
            self.server.auth.note_bad_session(self._client_ip())
            raise _ApiError(
                401,
                "server.session_expired",
                close=True,
                headers=[("Set-Cookie", self._clear_session_cookie())],
            )

    def _check_csrf(self, method, path):
        if method not in MUTATION_METHODS:
            return
        origin = self.headers.get("Origin")
        if origin is not None and not _origin_matches(
            origin, self.headers.get("Host")
        ):
            raise _ApiError(
                403,
                "server.cross_origin",
                close=self._request_has_body(),
            )
        site = self.headers.get("Sec-Fetch-Site")
        if site is not None and site.strip().lower() not in (
            "same-origin",
            "none",
        ):
            raise _ApiError(
                403,
                "server.cross_origin",
                close=self._request_has_body(),
            )
        if path in JSON_ENDPOINTS and method in ("POST", "PUT", "PATCH"):
            content_type = self.headers.get("Content-Type", "")
            media_type = content_type.split(";", 1)[0].strip().lower()
            if media_type != "application/json":
                raise _ApiError(
                    415,
                    "server.unsupported_media_type",
                    close=self._request_has_body(),
                )

    def handle_expect_100(self):
        try:
            self._begin_request()
        except Exception:
            pass
        path = self._request_path()
        try:
            self._check_auth(self.command, path)
            self._check_csrf(self.command, path)
        except _ApiError as error:
            self._send_api_error(error)
            return False
        if path == "/api/upload" and self.server.closing.is_set():
            self._send_api_error(
                _ApiError(503, "server.upload_closing", close=True)
            )
            return False
        return super().handle_expect_100()

    # -- body helpers -------------------------------------------------------

    def _request_has_body(self):
        if self.headers.get("Transfer-Encoding") is not None:
            return True
        raw = self.headers.get("Content-Length")
        if raw is None:
            return False
        try:
            return int(raw) != 0
        except ValueError:
            return True

    def _close_if_body(self):
        if self._request_has_body():
            self.close_connection = True

    def _read_body(self, max_bytes):
        if self.headers.get("Transfer-Encoding") is not None:
            raise _ApiError(400, "server.invalid_request", close=True)
        raw = self.headers.get("Content-Length")
        if raw is None:
            raise _ApiError(400, "server.invalid_request", close=True)
        try:
            length = int(raw)
        except ValueError:
            raise _ApiError(400, "server.invalid_request", close=True) from None
        if length < 0:
            raise _ApiError(400, "server.invalid_request", close=True)
        if length > max_bytes:
            raise _ApiError(400, "server.invalid_request", close=True)
        body = self.rfile.read(length)
        if len(body) < length:
            raise _ApiError(400, "server.request_interrupted", close=True)
        return body

    def _read_json(self, max_bytes, *, close=False):
        body = self._read_body(max_bytes)
        try:
            return json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise _ApiError(400, "server.invalid_request", close=close) from None

    # -- routing ------------------------------------------------------------

    def _dispatch(self, method):
        path = self._request_path()
        query = self._query

        self._check_auth(method, path)
        self._check_csrf(method, path)

        if method == "GET":
            if path == "/":
                self._index(query)
                return
            if path in (
                "/app.css",
                "/app.js",
                "/zip.js",
                "/themes.css",
                "/i18n.js",
            ):
                self._serve_static(path)
                return
            if path == "/favicon.ico":
                self._send(204, b"")
                return
            if path == "/healthz":
                self._healthz()
                return
            if path == "/api/auth":
                self._auth_info()
                return
            if path == "/api/status":
                self._status()
                return
            if path == "/api/systems":
                self._systems()
                return
            if path == "/api/config":
                self._config_get()
                return
        elif method == "POST":
            if path == "/api/login":
                self._login()
                return
            if path == "/api/logout":
                self._logout()
                return
            if path == "/api/classify":
                self._classify()
                return
            if path == "/api/move":
                self._move()
                return
            if path == "/api/refresh":
                self._refresh()
                return
            if path == "/api/config":
                self._config_post()
                return
        elif method == "PUT":
            if path == "/api/upload":
                self._upload(query)
                return

        self._not_found()

    def _not_found(self):
        if self.command in MUTATION_METHODS:
            self._close_if_body()
        raise _ApiError(404, "server.not_found")

    def _serve_static(self, route, *, csp=False):
        if route == "/i18n.js":
            body = i18n.catalog_for_js()
            self._send(
                200,
                body,
                "application/javascript; charset=utf-8",
            )
            return
        filename = STATIC_ROUTES.get(route)
        entry = self.server.static.get(filename) if filename else None
        if entry is None:
            raise _ApiError(404, "server.not_found")
        body, content_type = entry
        self._send(200, body, content_type, csp=csp)

    # -- page and auth API --------------------------------------------------

    def _index(self, query):
        if self.server.auth.enabled and "pin" in query:
            given = query["pin"][0]
            ok, code, _retry_after = self.server.auth.attempt_pin(
                given, self._client_ip()
            )
            locale = self._current_locale()
            if ok:
                token = self.server.auth.new_session()
                self._send(
                    302,
                    b"",
                    None,
                    extra_headers=[
                        ("Location", "/"),
                        ("Set-Cookie", self._session_cookie(token)),
                        ("Content-Language", locale),
                        ("Vary", "Accept-Language, Cookie"),
                    ],
                )
                return
            marker = {
                "invalid_pin": "invalid",
                "rate_limited": "rate",
                "pin_locked": "locked",
            }.get(code, "invalid")
            self._send(
                302,
                b"",
                None,
                extra_headers=[
                    ("Location", f"/?auth={marker}"),
                    ("Content-Language", locale),
                    ("Vary", "Accept-Language, Cookie"),
                ],
            )
            return

        locale = self._current_locale()
        headers = [
            ("Content-Language", locale),
            ("Vary", "Accept-Language, Cookie"),
        ]
        lang_value = query.get("lang", [None])[0]
        normalized = i18n.normalize_locale(lang_value)
        if normalized is not None:
            headers.append(("Set-Cookie", self._lang_cookie(normalized)))
        theme = self.server.config.theme
        body = i18n.render_index(locale, theme=theme)
        self._send(
            200,
            body,
            "text/html; charset=utf-8",
            extra_headers=headers,
            csp=True,
        )

    def _healthz(self):
        self._close_if_body()
        self._json(
            200,
            {
                "ok": True,
                "app": "knulli-webdrop",
                "version": __version__,
            },
        )

    def _auth_info(self):
        self._close_if_body()
        cookies = self._cookies()
        headers = []
        if "kw_token" in cookies:
            headers.append(("Set-Cookie", self._clear_legacy_cookie()))
        auth = self.server.auth
        if not auth.enabled:
            self._json(
                200,
                {
                    "pin_required": False,
                    "authenticated": True,
                    "session_expired": False,
                },
                extra_headers=headers,
            )
            return
        token = cookies.get("kw_session")
        if token is None:
            authenticated = False
            expired = False
        elif auth.validate_session(token):
            authenticated = True
            expired = False
        else:
            auth.note_bad_session(self._client_ip())
            authenticated = False
            expired = True
            headers.append(("Set-Cookie", self._clear_session_cookie()))
        self._json(
            200,
            {
                "pin_required": True,
                "authenticated": authenticated,
                "session_expired": expired,
            },
            extra_headers=headers,
        )

    def _login(self):
        if not self.server.auth.enabled:
            self._close_if_body()
            raise _ApiError(400, "server.auth_disabled")
        body = self._read_body(MAX_LOGIN_BYTES)
        try:
            text = body.decode("utf-8")
        except UnicodeDecodeError:
            raise _ApiError(400, "server.invalid_request") from None
        fields = parse_qs(text, keep_blank_values=True)
        values = fields.get("pin")
        given = values[0] if values else ""
        ok, code, retry_after = self.server.auth.attempt_pin(
            given, self._client_ip()
        )
        if ok:
            token = self.server.auth.new_session()
            self._json(
                200,
                {"ok": True},
                extra_headers=[("Set-Cookie", self._session_cookie(token))],
            )
            return
        if code == "rate_limited":
            retry = int(retry_after or 1)
            raise _ApiError(
                429,
                "server.rate_limited",
                {"count": retry},
                extra={"retry_after": retry},
                headers=[("Retry-After", str(retry))],
            )
        if code == "pin_locked":
            raise _ApiError(429, "server.pin_locked")
        raise _ApiError(403, "server.invalid_pin")

    def _logout(self):
        self._close_if_body()
        cookies = self._cookies()
        token = cookies.get("kw_session")
        if token:
            self.server.auth.revoke_session(token)
        self._json(
            200,
            {"ok": True},
            extra_headers=[
                ("Set-Cookie", self._clear_session_cookie()),
                ("Set-Cookie", self._clear_legacy_cookie()),
            ],
        )

    # -- API ----------------------------------------------------------------

    def _status(self):
        self._close_if_body()
        settings = self.server.settings
        available = free_bytes(settings.state_dir)
        self._json(
            200,
            {
                "version": __version__,
                "free_bytes": int(available),
                "es_enabled": bool(settings.es_enabled),
                "pin_enabled": bool(self.server.auth.enabled),
                "port": int(self.server.server_address[1]),
            },
        )

    def _systems(self):
        self._close_if_body()
        table = self.server.table
        systems = []
        for system_id in table.ids():
            system = table.get(system_id)
            systems.append(
                {
                    "id": system.id,
                    "name": system.name,
                    "extensions": list(system.extensions),
                }
            )
        self._json(200, {"systems": systems})

    def _config_get(self):
        self._close_if_body()
        with self.server._config_lock:
            current = self.server.config
        self._json(200, _config_dict(current))

    def _config_post(self):
        data = self._read_json(MAX_JSON_BYTES)
        if not isinstance(data, dict):
            raise _ApiError(400, "server.invalid_config")
        if "port" in data:
            raise _ApiError(400, "server.port_read_only")
        allowed = {"pin_enabled", "language", "theme"}
        if any(key not in allowed for key in data):
            raise _ApiError(400, "server.invalid_config")
        for key, value in data.items():
            if key == "pin_enabled":
                if not isinstance(value, bool):
                    raise _ApiError(400, "server.invalid_config")
            elif key == "language":
                if not isinstance(value, str) or value not in SUPPORTED_LANGUAGES:
                    raise _ApiError(400, "server.invalid_config")
            elif key == "theme":
                if not isinstance(value, str) or value not in THEME_NAMES:
                    raise _ApiError(400, "server.invalid_config")

        state_dir = self.server.settings.state_dir
        config_path = Path(state_dir) / CONFIG_FILENAME
        with self.server._config_lock:
            old = self.server.config
            try:
                if not data:
                    new = old
                elif config_path.exists() or old == DEFAULT_CONFIG:
                    new = update_config(state_dir, data)
                else:
                    merged = _config_dict(old)
                    merged.update(data)
                    new = validate_config(merged, strict=True)
                    save_config(state_dir, new)
            except ConfigError:
                raise _ApiError(500, "server.config_write_failed") from None
            self.server.config = new
        self._json(
            200,
            {
                "ok": True,
                "config": _config_dict(new),
                "restart_required": new.pin_enabled != old.pin_enabled,
            },
        )

    @staticmethod
    def _validate_name_bytes(name, *, limit=MAX_ENTRY_NAME_BYTES):
        if not isinstance(name, str):
            return None
        try:
            encoded = name.encode("utf-8")
        except UnicodeEncodeError:
            return None
        if len(encoded) > limit:
            return None
        return len(encoded)

    def _classify(self):
        data = self._read_json(MAX_CLASSIFY_BYTES, close=True)
        if not isinstance(data, dict):
            raise _ApiError(400, "server.invalid_request", close=True)
        has_names = "names" in data
        has_files = "files" in data
        if has_names == has_files:
            raise _ApiError(400, "server.invalid_request", close=True)
        locale = self._current_locale()
        results = []
        if has_names:
            names = data["names"]
            if not isinstance(names, list) or len(names) > MAX_CLASSIFY_NAMES:
                raise _ApiError(400, "server.invalid_request", close=True)
            total_name_bytes = 0
            for name in names:
                size = self._validate_name_bytes(name)
                if size is None:
                    raise _ApiError(400, "server.invalid_request", close=True)
                total_name_bytes += size
                if total_name_bytes > MAX_TOTAL_NAME_BYTES:
                    raise _ApiError(400, "server.invalid_request", close=True)
            for name in names:
                decision = self.server.classifier.classify_name(name)
                item = {"name": name}
                item.update(_decision_payload(decision, locale, name))
                results.append(item)
        else:
            files = data["files"]
            if not isinstance(files, list) or len(files) > MAX_CLASSIFY_NAMES:
                raise _ApiError(400, "server.invalid_request", close=True)
            total_entries = 0
            validated = []
            for raw_item in files:
                if not isinstance(raw_item, dict):
                    raise _ApiError(400, "server.invalid_request", close=True)
                name = raw_item.get("name")
                if self._validate_name_bytes(name) is None:
                    raise _ApiError(400, "server.invalid_request", close=True)
                ext = extension(name)
                has_entries = "entries" in raw_item
                has_error = "error" in raw_item
                if has_entries and has_error:
                    raise _ApiError(400, "server.invalid_request", close=True)
                if (has_entries or has_error) and ext != "zip":
                    raise _ApiError(400, "server.invalid_request", close=True)
                entries = None
                if has_entries:
                    entries = raw_item["entries"]
                    if not isinstance(entries, list):
                        raise _ApiError(400, "server.invalid_request", close=True)
                    if len(entries) > MAX_PREVIEW_ENTRIES:
                        raise _ApiError(400, "server.invalid_request", close=True)
                    entry_bytes = 0
                    for entry in entries:
                        size = self._validate_name_bytes(entry)
                        if size is None:
                            raise _ApiError(400, "server.invalid_request", close=True)
                        entry_bytes += size
                        if entry_bytes > MAX_TOTAL_NAME_BYTES:
                            raise _ApiError(
                                400, "server.invalid_request", close=True
                            )
                    total_entries += len(entries)
                    if total_entries > MAX_CLASSIFY_TOTAL_ENTRIES:
                        raise _ApiError(400, "server.invalid_request", close=True)
                error_code = None
                if has_error:
                    error_code = raw_item["error"]
                    if (
                        not isinstance(error_code, str)
                        or error_code not in ARCHIVE_ERROR_CODES
                    ):
                        raise _ApiError(400, "server.invalid_request", close=True)
                total = None
                if "total_entries" in raw_item:
                    total = raw_item["total_entries"]
                    if (
                        not isinstance(total, int)
                        or isinstance(total, bool)
                        or not 0 <= total <= MAX_TOTAL_ENTRIES
                    ):
                        raise _ApiError(400, "server.invalid_request", close=True)
                    if entries is not None and total < len(entries):
                        raise _ApiError(400, "server.invalid_request", close=True)
                validated.append(
                    {
                        "name": name,
                        "ext": ext,
                        "entries": entries,
                        "error": error_code,
                        "total_entries": total,
                    }
                )

            for item in validated:
                name = item["name"]
                ext = item["ext"]
                entries = item["entries"]
                error_code = item["error"]
                total = item["total_entries"]
                source = "name"
                previewed = False
                decision_error = None
                if error_code is not None:
                    decision = self.server.classifier.classify_inner_error(
                        name, error_code
                    )
                    source = "archive-error"
                    previewed = True
                    decision_error = decision.error_code
                elif entries is not None:
                    previewed = True
                    effective_total = (
                        total if total is not None else len(entries)
                    )
                    if effective_total > MAX_PREVIEW_ENTRIES:
                        decision = self.server.classifier.classify_inner_error(
                            name, "too_many"
                        )
                        source = "archive-error"
                        decision_error = decision.error_code
                    elif not entries:
                        decision = self.server.classifier.classify_inner_error(
                            name, "empty"
                        )
                        source = "archive-error"
                        decision_error = decision.error_code
                    else:
                        decision = self.server.classifier.classify_inner_names(
                            name, entries
                        )
                        source = "entries"
                        if decision.error_code is not None:
                            source = "archive-error"
                            decision_error = decision.error_code
                else:
                    decision = self.server.classifier.classify_name(name)
                    decision_error = decision.error_code
                result = {"name": name}
                result.update(_decision_payload(decision, locale, name))
                result["previewed"] = previewed
                result["needs_upload"] = ext in ARCHIVE_EXTENSIONS
                result["source"] = source
                result["error_code"] = decision_error
                results.append(result)
        self._json(200, {"results": results})

    def _explicit_upload_decision(self, system, system_id, temp, name):
        ext = extension(name)
        meta = []
        warnings = []
        container_warning = self.server.classifier.explicit_container_warning(
            system_id, ext
        )
        if container_warning is not None:
            meta.append(
                (
                    "classify.warning.container_maybe",
                    {"system": system.name, "ext": ext},
                )
            )
            warnings.append(container_warning)
        if ext in ARCHIVE_EXTENSIONS:
            try:
                archives.inner_names(temp, ext)
            except archives.ArchiveError as exc:
                meta.append((exc.code, {}))
                warnings.append(str(exc))
        return Decision(
            system_id,
            "certain",
            i18n.translate("es", "classify.manual_system", system=system.name),
            (system_id,),
            tuple(warnings),
            ext=ext,
            reason_code="classify.manual_system",
            reason_params={"system": system.name},
            warnings_meta=tuple(meta),
        )

    def _upload(self, query):
        if self.server.closing.is_set():
            raise _ApiError(503, "server.upload_closing", close=True)
        raw_name = query.get("name", [""])[0]
        try:
            name = safe_name(raw_name)
        except StorageError as error:
            raise _ApiError(
                error.status,
                error.code,
                error.params,
                close=True,
                extra=error.extra,
            ) from error

        system_id = query.get("system", ["auto"])[0]
        system = None
        if system_id != "auto":
            system = self.server.table.get(system_id)
            if system is None:
                raise _ApiError(400, "server.unknown_system", close=True)

        overwrite_raw = query.get("overwrite", ["0"])[0]
        if overwrite_raw not in ("0", "1"):
            raise _ApiError(
                400, "server.invalid_overwrite", close=True
            )
        overwrite = overwrite_raw == "1"

        if self.headers.get("Transfer-Encoding") is not None:
            raise _ApiError(411, "server.transfer_encoding", close=True)
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            raise _ApiError(411, "server.missing_length", close=True)
        try:
            length = int(raw_length)
        except ValueError:
            raise _ApiError(400, "server.invalid_length", close=True) from None
        if length < 0:
            raise _ApiError(400, "server.invalid_length", close=True)

        settings = self.server.settings
        if length > settings.max_upload_bytes:
            raise _ApiError(413, "server.too_large", close=True)
        available = free_bytes(settings.state_dir)
        if length + settings.reserve_bytes > available:
            raise _ApiError(
                507,
                "server.no_space",
                close=True,
                extra={"free_bytes": int(available)},
            )

        temp = None
        placed = False
        try:
            temp = self.server.storage.new_temp()
            self._stream_upload(temp, length)

            if system_id == "auto":
                decision = self.server.classifier.classify_file(temp, name)
                if decision.system is None:
                    locale = self._current_locale()
                    rendered = _decision_payload(decision, locale, name)
                    extra = {
                        "unknown": True,
                        "candidates": rendered["candidates"],
                        "reason": rendered["reason"],
                        "reason_code": rendered["reason_code"],
                        "reason_params": rendered["reason_params"],
                        "warnings": rendered["warnings"],
                        "warnings_meta": rendered["warnings_meta"],
                        "error_code": decision.error_code,
                    }
                    code = rendered["reason_code"] or "server.unknown_error"
                    params = rendered["reason_params"] or {}
                    raise _ApiError(422, code, params, extra=extra)
            else:
                decision = self._explicit_upload_decision(
                    system, system_id, temp, name
                )

            try:
                self.server.storage.place(
                    temp, decision.system, name, overwrite
                )
                placed = True
            except StorageError as error:
                extra = dict(error.extra)
                if error.status == 409:
                    rendered = _decision_payload(
                        decision, self._current_locale(), name
                    )
                    for key in (
                        "reason_code",
                        "reason_params",
                        "warnings",
                        "warnings_meta",
                    ):
                        extra.setdefault(key, rendered[key])
                raise _ApiError(
                    error.status,
                    error.code,
                    error.params,
                    extra=extra,
                ) from error

            try:
                es_ok = bool(self.server.es.add_games(decision.system, [name]))
            except Exception:
                es_ok = False

            locale = self._current_locale()
            rendered = _decision_payload(decision, locale, name)
            self._json(
                201,
                {
                    "name": name,
                    "system": decision.system,
                    "confidence": decision.confidence,
                    "reason": rendered["reason"],
                    "reason_code": rendered["reason_code"],
                    "reason_params": rendered["reason_params"],
                    "candidates": rendered["candidates"],
                    "warnings": rendered["warnings"],
                    "warnings_meta": rendered["warnings_meta"],
                    "size": length,
                    "es": es_ok,
                },
            )
        except _ApiError as error:
            error.close = True
            raise
        finally:
            if not placed and temp is not None:
                try:
                    temp.unlink(missing_ok=True)
                except OSError:
                    pass

    def _stream_upload(self, temp, length):
        chunk_size = self.server.settings.chunk_size
        self.connection.settimeout(None)
        try:
            try:
                with open(temp, "wb") as handle:
                    remaining = length
                    while remaining > 0:
                        if self.server.closing.is_set():
                            raise _ApiError(
                                503, "server.upload_closing", close=True
                            )
                        chunk = self.rfile.read(min(chunk_size, remaining))
                        if not chunk:
                            raise _ApiError(
                                400, "server.upload_interrupted"
                            )
                        if self.server.closing.is_set():
                            raise _ApiError(
                                503, "server.upload_closing", close=True
                            )
                        handle.write(chunk)
                        remaining -= len(chunk)
                    handle.flush()
                    os.fsync(handle.fileno())
            except _ApiError:
                raise
            except OSError as error:
                if error.errno == errno.ENOSPC:
                    extra = {}
                    try:
                        extra["free_bytes"] = int(
                            free_bytes(self.server.settings.state_dir)
                        )
                    except OSError:
                        pass
                    raise _ApiError(
                        507, "server.no_space", extra=extra
                    ) from error
                raise _ApiError(
                    400, "server.upload_interrupted"
                ) from error
        finally:
            try:
                self.connection.settimeout(self.timeout)
            except OSError:
                pass

    def _move(self):
        data = self._read_json(MAX_JSON_BYTES)
        if not isinstance(data, dict):
            raise _ApiError(400, "server.invalid_request")
        raw_name = data.get("name")
        source = data.get("from")
        target = data.get("to")
        if (
            not isinstance(raw_name, str)
            or not isinstance(source, str)
            or not isinstance(target, str)
        ):
            raise _ApiError(400, "server.invalid_request")
        if source == target:
            raise _ApiError(400, "server.file_already_there")
        if (
            self.server.table.get(source) is None
            or self.server.table.get(target) is None
        ):
            raise _ApiError(400, "server.unknown_system")
        try:
            name = safe_name(raw_name)
        except StorageError as error:
            raise _ApiError(
                error.status,
                error.code,
                error.params,
                extra=error.extra,
            ) from error
        try:
            self.server.storage.move(name, source, target)
        except StorageError as error:
            raise _ApiError(
                error.status,
                error.code,
                error.params,
                extra=error.extra,
            ) from error

        old_path = self.server.storage.system_dir(source) / name
        removed = True
        if not old_path.exists():
            try:
                removed = bool(
                    self.server.es.remove_games(
                        source,
                        [name],
                        gamelist_path=self.server.storage.system_dir(source)
                        / "gamelist.xml",
                    )
                )
            except Exception:
                removed = False
        try:
            added = bool(self.server.es.add_games(target, [name]))
        except Exception:
            added = False
        self._json(
            200,
            {"name": name, "system": target, "es": bool(removed and added)},
        )

    def _refresh(self):
        self._close_if_body()
        try:
            ok = bool(self.server.es.reload())
        except Exception:
            ok = False
        if ok:
            self._json(200, {"ok": True})
        else:
            raise _ApiError(502, "server.es_unreachable", extra={"ok": False})
