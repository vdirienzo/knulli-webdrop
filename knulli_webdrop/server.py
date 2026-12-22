"""HTTP server of knulli-webdrop: static page, JSON API and streaming uploads."""

import errno
import hmac
import json
import os
import sys
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import __version__
from .classify import Decision, extension
from .storage import StorageError, free_bytes, safe_name

CSP = "default-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"

MAX_JSON_BYTES = 64 * 1024
MAX_CLASSIFY_NAMES = 500
MAX_LOGIN_BYTES = 256

WEB_DIR = Path(__file__).parent / "web"
STATIC_FILES = {
    "index.html": "text/html; charset=utf-8",
    "app.css": "text/css; charset=utf-8",
    "app.js": "application/javascript; charset=utf-8",
}
STATIC_ROUTES = {"/": "index.html", "/app.css": "app.css", "/app.js": "app.js"}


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


class _ApiError(Exception):
    """An HTTP error answer with a JSON body."""

    def __init__(self, status, message, *, close=False, extra=None):
        super().__init__(message)
        self.status = status
        self.message = message
        self.close = close
        self.extra = dict(extra or {})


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
    """Threaded HTTP server with a small cap on concurrent requests."""

    daemon_threads = True
    request_queue_size = 16
    max_clients = 8
    block_on_close = False

    def __init__(self, settings, table, classifier, storage, es, token):
        self.settings = settings
        self.table = table
        self.classifier = classifier
        self.storage = storage
        self.es = es
        self.token = token
        self.static = _load_static()
        self._active = 0
        self._active_lock = threading.Lock()
        super().__init__((settings.host, settings.port), WebDropHandler)

    def process_request(self, request, client_address):
        with self._active_lock:
            if self._active >= self.max_clients:
                overloaded = True
            else:
                self._active += 1
                overloaded = False
        if overloaded:
            self._answer_overloaded(request)
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            with self._active_lock:
                self._active -= 1
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            with self._active_lock:
                self._active -= 1

    @staticmethod
    def _answer_overloaded(request):
        """Answer 503 on the raw socket without starting a thread."""
        body = json.dumps(
            {"error": "Demasiadas conexiones. Inténtalo de nuevo."}, ensure_ascii=False
        ).encode("utf-8")
        response = (
            b"HTTP/1.1 503 Service Unavailable\r\n"
            b"Content-Type: application/json; charset=utf-8\r\n"
            b"Content-Length: " + str(len(body)).encode("ascii") + b"\r\n"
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


def build_server(settings: Settings, *, table, classifier, storage, es, token: str) -> WebDropServer:
    """Create a configured server; the caller starts it with serve_forever."""
    return WebDropServer(settings, table, classifier, storage, es, token)


class WebDropHandler(BaseHTTPRequestHandler):
    """Handles one request at a time on its connection."""

    protocol_version = "HTTP/1.1"
    timeout = 30
    server_version = "knulli-webdrop"
    sys_version = ""

    # -- plumbing -----------------------------------------------------------

    def log_message(self, format, *args):
        """Keep the console and the test output free of per-request lines."""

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

    def _handle(self, method):
        try:
            self._dispatch(method)
        except _ApiError as error:
            payload = {"error": error.message}
            payload.update(error.extra)
            self._json(error.status, payload, close=error.close)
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
            self._json(500, {"error": "Error interno del servidor."}, close=True)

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
            text = "No encontrado."
        elif code < 500:
            text = "Solicitud no válida."
        else:
            text = "Error interno del servidor."
        self.close_connection = True
        self._json(code, {"error": text})

    def _json(self, status, payload, *, extra_headers=(), close=False):
        if close:
            self.close_connection = True
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send(
            status,
            body,
            "application/json; charset=utf-8",
            extra_headers=extra_headers,
        )

    # -- auth ---------------------------------------------------------------

    def _cookie_token(self):
        header = self.headers.get("Cookie")
        if not header:
            return None
        for part in header.split(";"):
            name, separator, value = part.strip().partition("=")
            if separator and name == "kw_token":
                return value
        return None

    def _token_matches(self, value):
        if not isinstance(value, str):
            return False
        try:
            given = value.encode("utf-8")
            expected = self.server.token.encode("utf-8")
        except UnicodeEncodeError:
            return False
        return hmac.compare_digest(given, expected)

    def _authorised(self):
        return self._token_matches(self._cookie_token())

    @staticmethod
    def _is_public(method, path):
        if method == "GET" and path in ("/", "/app.css", "/app.js", "/favicon.ico"):
            return True
        return method == "POST" and path == "/api/login"

    def _session_cookie(self):
        return f"kw_token={self.server.token}; Path=/; HttpOnly; SameSite=Strict"

    def _clear_cookie(self):
        return "kw_token=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0"

    def handle_expect_100(self):
        try:
            path = urlsplit(self.path).path
        except ValueError:
            path = self.path
        if not self._is_public(self.command, path) and not self._authorised():
            self._json(401, {"error": "No autorizado."}, close=True)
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
            raise _ApiError(400, "Solicitud no válida.", close=True)
        raw = self.headers.get("Content-Length")
        if raw is None:
            raise _ApiError(400, "Solicitud no válida.", close=True)
        try:
            length = int(raw)
        except ValueError:
            raise _ApiError(400, "Solicitud no válida.", close=True) from None
        if length < 0:
            raise _ApiError(400, "Solicitud no válida.", close=True)
        if length > max_bytes:
            raise _ApiError(400, "Solicitud no válida.", close=True)
        body = self.rfile.read(length)
        if len(body) < length:
            raise _ApiError(400, "La solicitud se interrumpió.", close=True)
        return body

    def _read_json(self, max_bytes):
        body = self._read_body(max_bytes)
        try:
            return json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise _ApiError(400, "Solicitud no válida.") from None

    # -- routing ------------------------------------------------------------

    def _dispatch(self, method):
        parts = urlsplit(self.path)
        path = parts.path
        query = parse_qs(parts.query, keep_blank_values=True)

        if not self._is_public(method, path) and not self._authorised():
            raise _ApiError(401, "No autorizado.", close=True)

        if method == "GET":
            if path == "/":
                given = query.get("token", [None])[0]
                if self._token_matches(given):
                    self._send(
                        302,
                        b"",
                        None,
                        extra_headers=[
                            ("Location", "/"),
                            ("Set-Cookie", self._session_cookie()),
                        ],
                    )
                    return
                self._serve_static("/", csp=True)
                return
            if path in ("/app.css", "/app.js"):
                self._serve_static(path)
                return
            if path == "/favicon.ico":
                self._send(204, b"")
                return
            if path == "/api/status":
                self._status()
                return
            if path == "/api/systems":
                self._systems()
                return
        elif method == "POST":
            if path == "/api/login":
                self._login()
                return
            if path == "/api/logout":
                self._close_if_body()
                self._json(
                    200,
                    {"ok": True},
                    extra_headers=[("Set-Cookie", self._clear_cookie())],
                )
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
        elif method == "PUT":
            if path == "/api/upload":
                self._upload(query)
                return

        self._not_found()

    def _not_found(self):
        if self.command in ("POST", "PUT", "PATCH", "DELETE"):
            self._close_if_body()
        raise _ApiError(404, "No encontrado.")

    def _serve_static(self, route, *, csp=False):
        filename = STATIC_ROUTES.get(route)
        entry = self.server.static.get(filename) if filename else None
        if entry is None:
            raise _ApiError(404, "No encontrado.")
        body, content_type = entry
        self._send(200, body, content_type, csp=csp)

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

    def _login(self):
        body = self._read_body(MAX_LOGIN_BYTES)
        try:
            text = body.decode("utf-8")
        except UnicodeDecodeError:
            raise _ApiError(400, "Solicitud no válida.") from None
        fields = parse_qs(text, keep_blank_values=True)
        values = fields.get("token")
        given = values[0] if values else ""
        if not self._token_matches(given):
            raise _ApiError(403, "Token incorrecto.")
        self._json(
            200,
            {"ok": True},
            extra_headers=[("Set-Cookie", self._session_cookie())],
        )

    def _classify(self):
        data = self._read_json(MAX_JSON_BYTES)
        if not isinstance(data, dict):
            raise _ApiError(400, "Solicitud no válida.")
        names = data.get("names")
        if (
            not isinstance(names, list)
            or len(names) > MAX_CLASSIFY_NAMES
            or not all(isinstance(name, str) for name in names)
        ):
            raise _ApiError(400, "Solicitud no válida.")
        results = []
        for name in names:
            decision = self.server.classifier.classify_name(name)
            item = {"name": name}
            item.update(decision.to_json())
            results.append(item)
        self._json(200, {"results": results})

    def _upload(self, query):
        raw_name = query.get("name", [""])[0]
        try:
            name = safe_name(raw_name)
        except StorageError as error:
            raise _ApiError(
                error.status, error.message, close=True, extra=error.extra
            ) from error

        system_id = query.get("system", ["auto"])[0]
        system = None
        if system_id != "auto":
            system = self.server.table.get(system_id)
            if system is None:
                raise _ApiError(400, "Sistema desconocido.", close=True)

        overwrite_raw = query.get("overwrite", ["0"])[0]
        if overwrite_raw not in ("0", "1"):
            raise _ApiError(
                400, "El parámetro overwrite no es válido.", close=True
            )
        overwrite = overwrite_raw == "1"

        if self.headers.get("Transfer-Encoding") is not None:
            raise _ApiError(411, "No se admite Transfer-Encoding.", close=True)
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            raise _ApiError(411, "La subida no indica su tamaño.", close=True)
        try:
            length = int(raw_length)
        except ValueError:
            raise _ApiError(400, "Longitud no válida.", close=True) from None
        if length < 0:
            raise _ApiError(400, "Longitud no válida.", close=True)

        settings = self.server.settings
        if length > settings.max_upload_bytes:
            raise _ApiError(413, "El archivo es demasiado grande.", close=True)
        available = free_bytes(settings.state_dir)
        if length + settings.reserve_bytes > available:
            raise _ApiError(
                507,
                "No hay espacio suficiente.",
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
                    raise _ApiError(
                        422,
                        decision.reason,
                        extra={
                            "unknown": True,
                            "candidates": list(decision.candidates),
                        },
                    )
            else:
                ext = extension(name)
                warnings = ()
                if not self.server.table.accepts(system_id, ext):
                    warnings = (
                        f"{system.name} no acepta .{ext}: es posible que no aparezca.",
                    )
                decision = Decision(
                    system_id,
                    "certain",
                    f"Elegiste {system.name}.",
                    (system_id,),
                    warnings,
                )

            try:
                self.server.storage.place(
                    temp, decision.system, name, overwrite
                )
                placed = True
            except StorageError as error:
                raise _ApiError(
                    error.status, error.message, extra=error.extra
                ) from error

            try:
                es_ok = bool(self.server.es.add_games(decision.system, [name]))
            except Exception:
                es_ok = False

            self._json(
                201,
                {
                    "name": name,
                    "system": decision.system,
                    "confidence": decision.confidence,
                    "reason": decision.reason,
                    "candidates": list(decision.candidates),
                    "warnings": list(decision.warnings),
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
                        chunk = self.rfile.read(min(chunk_size, remaining))
                        if not chunk:
                            raise _ApiError(400, "La subida se interrumpió.")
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
                        507, "No hay espacio suficiente.", extra=extra
                    ) from error
                raise _ApiError(400, "La subida se interrumpió.") from error
        finally:
            try:
                self.connection.settimeout(self.timeout)
            except OSError:
                pass

    def _move(self):
        data = self._read_json(MAX_JSON_BYTES)
        if not isinstance(data, dict):
            raise _ApiError(400, "Solicitud no válida.")
        raw_name = data.get("name")
        source = data.get("from")
        target = data.get("to")
        if (
            not isinstance(raw_name, str)
            or not isinstance(source, str)
            or not isinstance(target, str)
        ):
            raise _ApiError(400, "Solicitud no válida.")
        if source == target:
            raise _ApiError(400, "El archivo ya está en ese sistema.")
        if (
            self.server.table.get(source) is None
            or self.server.table.get(target) is None
        ):
            raise _ApiError(400, "Sistema desconocido.")
        try:
            name = safe_name(raw_name)
        except StorageError as error:
            raise _ApiError(
                error.status, error.message, extra=error.extra
            ) from error
        try:
            self.server.storage.move(name, source, target)
        except StorageError as error:
            raise _ApiError(
                error.status, error.message, extra=error.extra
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
            self._json(
                502, {"ok": False, "error": "EmulationStation no respondió."}
            )
