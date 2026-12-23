"""Tests for the web UI: template, static assets, accessibility, i18n and flows."""

from __future__ import annotations

import base64
import contextlib
import io
import json
import os
import re
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.parse
import urllib.request
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from knulli_webdrop import i18n

WEB = Path(__file__).resolve().parent.parent / "knulli_webdrop" / "web"
INDEX = WEB / "index.html"
STYLES = WEB / "app.css"
SCRIPT = WEB / "app.js"
THEMES_CSS = WEB / "themes.css"
ZIP_JS = WEB / "zip.js"

CSP = "default-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"

DEFAULT_SYSTEMS = [
    {"id": "snes", "name": "Super Nintendo", "extensions": ["sfc", "smc"]},
    {"id": "nes", "name": "NES", "extensions": ["nes"]},
    {"id": "psx", "name": "PlayStation", "extensions": ["cue", "chd", "pbp"]},
    {"id": "gb", "name": "Game Boy", "extensions": ["gb"]},
    {"id": "gbc", "name": "Game Boy Color", "extensions": ["gbc"]},
    {"id": "gba", "name": "Game Boy Advance", "extensions": ["gba"]},
    {"id": "megadrive", "name": "Mega Drive", "extensions": ["md", "gen"]},
    {"id": "pokemini", "name": "Pokémon Mini", "extensions": ["min"]},
]


def _json_bytes(payload) -> bytes:
    return json.dumps(payload, ensure_ascii=False).encode("utf-8")


def _make_zip(entries: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


class MockState:
    """In-memory API state shared by the mock HTTP handler and Chrome tests."""

    def __init__(self, **overrides):
        self.pin_enabled = False
        self.pin = "482913"
        self.session_token: str | None = None
        self.had_session = False
        self.offline = False
        self.systems = [dict(item) for item in DEFAULT_SYSTEMS]
        self.config = {
            "schema": 1,
            "port": 8080,
            "pin_enabled": False,
            "language": "es",
            "theme": "cyberpunk",
        }
        self.free_bytes = 4_500_000_000
        self.auto_system = "nes"
        self.login_rate_limit_next = False
        self.fail_config_post = False
        self.refresh_fail = False
        self.conflict_names: set[str] = set()
        self.move_conflicts: set[str] = set()
        self.classify_hook = None
        self.classify_fail_next = False
        self.upload_func = None
        self.move_func = None
        self.login_requests: list[dict] = []
        self.config_gets = 0
        self.config_posts: list[dict] = []
        self.classify_requests: list[dict] = []
        self.uploads: list[dict] = []
        self.moves: list[dict] = []
        self.refresh_requests = 0
        self.refresh_content_types: list[str] = []
        self.refresh_bodies: list[dict] = []
        self.status_requests = 0
        self.auth_requests = 0
        self.logout_requests = 0
        for key, value in overrides.items():
            setattr(self, key, value)
        if self.pin_enabled:
            self.config["pin_enabled"] = True


class MockServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, addr, state: MockState):
        self.mock_state = state
        super().__init__(addr, MockHandler)

    def handle_error(self, request, client_address):
        pass


class MockHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    @property
    def state(self) -> MockState:
        return self.server.mock_state

    def log_message(self, format, *args):
        pass

    # -- helpers ---------------------------------------------------------

    def _send(self, status, payload, content_type, headers=()):
        if isinstance(payload, str):
            payload = payload.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        for name, value in headers:
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)

    def _json(self, status, payload, headers=()):
        self._send(status, _json_bytes(payload), "application/json; charset=utf-8", headers)

    def _read_body(self) -> bytes:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        return self.rfile.read(length) if length > 0 else b""

    def _cookie(self, name: str) -> str | None:
        header = self.headers.get("Cookie", "")
        for part in header.split(";"):
            key, sep, value = part.strip().partition("=")
            if sep and key == name:
                return value
        return None

    def _locale(self, query=None) -> str:
        cookie = self._cookie("kw_lang")
        return i18n.resolve_locale(
            query=query,
            cookie=cookie,
            accept_language=self.headers.get("Accept-Language"),
            config_locale=self.state.config.get("language", "es"),
        )

    def _offline_close(self):
        self.close_connection = True
        self.wfile.flush()
        self.connection.close()

    def _require_auth(self) -> bool:
        if not self.state.pin_enabled:
            return True
        token = self._cookie("kw_session")
        if self.state.session_token and token == self.state.session_token:
            return True
        code = "server.session_expired" if token else "server.unauthorized"
        self._json(
            401,
            {
                "error": i18n.translate("es", code),
                "code": code,
                "params": {},
            },
        )
        return False

    # -- HTTP ------------------------------------------------------------

    def do_GET(self):
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)
        state = self.state

        if path.startswith("/api/") and state.offline:
            self._offline_close()
            return

        if path == "/":
            locale = self._locale(query.get("lang", [None])[0])
            body = i18n.render_index(locale, state.config.get("theme", "cyberpunk"))
            headers = [
                ("Content-Security-Policy", CSP),
                ("Content-Language", locale),
                ("Vary", "Accept-Language, Cookie"),
            ]
            self._send(200, body, "text/html; charset=utf-8", headers)
            return
        if path == "/themes.css":
            self._send(200, THEMES_CSS.read_bytes(), "text/css; charset=utf-8")
            return
        if path == "/app.css":
            self._send(200, STYLES.read_bytes(), "text/css; charset=utf-8")
            return
        if path == "/app.js":
            self._send(200, SCRIPT.read_bytes(), "application/javascript; charset=utf-8")
            return
        if path == "/zip.js":
            self._send(200, ZIP_JS.read_bytes(), "application/javascript; charset=utf-8")
            return
        if path == "/i18n.js":
            self._send(200, i18n.catalog_for_js(), "application/javascript; charset=utf-8")
            return
        if path == "/favicon.ico":
            self._send(204, b"", "image/x-icon")
            return

        if path == "/api/auth":
            state.auth_requests += 1
            if not state.pin_enabled:
                self._json(200, {"pin_required": False, "authenticated": True, "session_expired": False})
                return
            token = self._cookie("kw_session")
            valid = bool(state.session_token and token == state.session_token)
            expired = bool(token and not valid)
            self._json(
                200,
                {
                    "pin_required": not valid,
                    "authenticated": valid,
                    "session_expired": expired,
                },
            )
            return
        if path == "/api/status":
            if not self._require_auth():
                return
            state.status_requests += 1
            self._json(
                200,
                {
                    "version": "2.0.0",
                    "free_bytes": state.free_bytes,
                    "es_enabled": True,
                    "pin_enabled": state.pin_enabled,
                    "port": state.config["port"],
                },
            )
            return
        if path == "/api/systems":
            if not self._require_auth():
                return
            self._json(200, {"systems": state.systems})
            return
        if path == "/api/config":
            if not self._require_auth():
                return
            state.config_gets += 1
            self._json(200, dict(state.config))
            return
        self._json(404, {"error": i18n.translate("es", "server.not_found"), "code": "server.not_found"})

    def do_POST(self):
        path = urllib.parse.urlsplit(self.path).path
        raw = self._read_body()
        state = self.state
        if path.startswith("/api/") and state.offline:
            self._offline_close()
            return

        if path == "/api/login":
            form = urllib.parse.parse_qs(raw.decode("utf-8", "replace"))
            pin = (form.get("pin") or [""])[0]
            state.login_requests.append({"pin": pin, "body": raw.decode("utf-8", "replace")})
            if not state.pin_enabled:
                self._json(400, {"error": "auth disabled", "code": "server.auth_disabled", "params": {}})
                return
            if state.login_rate_limit_next:
                state.login_rate_limit_next = False
                self._json(
                    429,
                    {
                        "error": "Demasiados intentos. Espera 1 segundo.",
                        "code": "server.rate_limited",
                        "params": {"count": 1},
                        "retry_after": 1,
                    },
                    headers=[("Retry-After", "1")],
                )
                return
            if pin == state.pin:
                state.session_token = "session-token-1"
                state.had_session = True
                self._json(
                    200,
                    {"ok": True},
                    headers=[("Set-Cookie", "kw_session=session-token-1; Path=/; HttpOnly; SameSite=Strict")],
                )
            else:
                self._json(
                    403,
                    {"error": "PIN incorrecto.", "code": "server.invalid_pin", "params": {}},
                )
            return

        if path == "/api/logout":
            state.logout_requests += 1
            state.session_token = None
            self._json(200, {"ok": True}, headers=[("Set-Cookie", "kw_session=; Path=/; Max-Age=0")])
            return

        if path == "/api/refresh":
            if not self._require_auth():
                return
            content_type = self.headers.get("Content-Type", "")
            if content_type.split(";")[0] != "application/json":
                self._json(
                    415,
                    {"error": "Tipo de contenido no admitido.", "code": "server.unsupported_media_type"},
                )
                return
            try:
                payload = json.loads(raw.decode("utf-8") or "{}")
            except ValueError:
                self._json(400, {"error": "bad json", "code": "server.invalid_json"})
                return
            state.refresh_requests += 1
            state.refresh_content_types.append(content_type)
            state.refresh_bodies.append(payload)
            if state.refresh_fail:
                self._json(
                    502,
                    {
                        "error": "EmulationStation no respondió.",
                        "code": "server.es_unreachable",
                        "params": {},
                    },
                )
            else:
                self._json(200, {"ok": True})
            return

        if path == "/api/classify":
            if not self._require_auth():
                return
            try:
                payload = json.loads(raw.decode("utf-8"))
            except ValueError:
                self._json(400, {"error": "bad request"})
                return
            state.classify_requests.append(payload)
            if state.classify_fail_next:
                state.classify_fail_next = False
                self._json(
                    500,
                    {
                        "error": "Error interno del servidor.",
                        "code": "server.internal_error",
                        "params": {},
                    },
                )
                return
            items = payload.get("files") or []
            hook = state.classify_hook
            if hook is not None:
                results = hook(items, state)
            else:
                results = [default_classify_item(item, state) for item in items]
            self._json(200, {"results": results})
            return

        if path == "/api/move":
            if not self._require_auth():
                return
            try:
                payload = json.loads(raw.decode("utf-8"))
            except ValueError:
                self._json(400, {"error": "bad request"})
                return
            state.moves.append(payload)
            if state.move_func is not None:
                result = state.move_func(payload, state)
                if result is not None:
                    status, body = result
                    self._json(status, body)
                    return
            target = payload.get("to", "")
            if target in state.move_conflicts:
                self._json(
                    409,
                    {
                        "error": f"Ya existe un archivo con ese nombre en {target}.",
                        "code": "storage.exists_dest",
                        "params": {},
                    },
                )
                return
            self._json(200, {"name": payload.get("name"), "system": target, "es": True})
            return

        if path == "/api/config":
            if not self._require_auth():
                return
            if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                self._json(415, {"error": "unsupported", "code": "server.unsupported_media_type"})
                return
            try:
                payload = json.loads(raw.decode("utf-8"))
            except ValueError:
                self._json(400, {"error": "bad json", "code": "server.invalid_config"})
                return
            state.config_posts.append(payload)
            if state.fail_config_post:
                self._json(
                    500,
                    {
                        "error": "No se pudo guardar la configuración.",
                        "code": "server.config_write_failed",
                        "params": {},
                    },
                )
                return
            if "port" in payload:
                self._json(
                    400,
                    {
                        "error": "El puerto se cambia en el archivo de configuración.",
                        "code": "server.port_read_only",
                        "params": {},
                    },
                )
                return
            unknown = set(payload) - {"pin_enabled", "language", "theme"}
            if unknown:
                self._json(400, {"error": "invalid", "code": "server.invalid_config"})
                return
            old_pin = state.config["pin_enabled"]
            if "theme" in payload:
                state.config["theme"] = payload["theme"]
            if "language" in payload:
                state.config["language"] = payload["language"]
            if "pin_enabled" in payload:
                state.config["pin_enabled"] = bool(payload["pin_enabled"])
            self._json(
                200,
                {
                    "ok": True,
                    "config": dict(state.config),
                    "restart_required": state.config["pin_enabled"] != old_pin,
                },
            )
            return

        self._json(404, {"error": "not found", "code": "server.not_found"})

    def do_PUT(self):
        parsed = urllib.parse.urlsplit(self.path)
        raw = self._read_body()
        state = self.state
        if parsed.path.startswith("/api/") and state.offline:
            self._offline_close()
            return
        if parsed.path != "/api/upload":
            self._json(404, {"error": "not found", "code": "server.not_found"})
            return
        if not self._require_auth():
            return
        query = urllib.parse.parse_qs(parsed.query)
        name = (query.get("name") or [""])[0]
        system = (query.get("system") or [""])[0]
        overwrite = (query.get("overwrite") or ["0"])[0] == "1"
        state.uploads.append(
            {"name": name, "system": system, "overwrite": overwrite, "size": len(raw)}
        )
        if state.upload_func is not None:
            result = state.upload_func(name, system, overwrite, state, raw)
            if result is not None:
                status, body = result
                self._json(status, body)
                return
        if system == "auto":
            ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
            final = state.auto_system or {"nes": "nes", "sfc": "snes", "zip": "nes", "7z": "megadrive"}.get(ext, "nes")
        else:
            final = system
        if not overwrite and name in state.conflict_names:
            self._json(
                409,
                {
                    "error": f"Ya existe un archivo con ese nombre en {final}.",
                    "code": "server.file_already_there",
                    "params": {"system": final},
                },
            )
            return
        display = next((s["name"] for s in state.systems if s["id"] == final), final)
        self._json(
            201,
            {
                "name": name,
                "system": final,
                "confidence": "certain",
                "reason": f"Elegiste {display}.",
                "reason_code": "classify.manual_system",
                "reason_params": {"system": display},
                "candidates": [final],
                "warnings": [],
                "warnings_meta": [],
                "es": True,
                "size": len(raw),
            },
        )


def _decision(name, system, confidence, reason_code, reason_params, reason, candidates,
              *, inspect=False, previewed=False, needs_upload=False, source="name",
              error_code=None, warnings=None, warnings_meta=None):
    return {
        "name": name,
        "system": system,
        "confidence": confidence,
        "reason": reason,
        "reason_code": reason_code,
        "reason_params": reason_params,
        "candidates": list(candidates),
        "warnings": list(warnings or []),
        "warnings_meta": list(warnings_meta or []),
        "inspect": inspect,
        "previewed": previewed,
        "needs_upload": needs_upload,
        "source": source,
        "error_code": error_code,
    }


def default_classify_item(item, state):
    name = item.get("name", "")
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext == "zip":
        if "error" in item:
            code = item["error"]
            full = {
                "corrupt": "archive.zip.corrupt",
                "encrypted": "archive.zip.encrypted",
                "empty": "archive.zip.empty",
                "too_many": "archive.zip.too_many",
                "too_large": "archive.zip.too_large",
            }.get(code, "archive.zip.corrupt")
            return _decision(
                name, None, "unknown", full, {}, i18n.translate("es", full), [],
                inspect=True, previewed=True, needs_upload=True,
                source="archive-error", error_code=full,
            )
        if "entries" in item:
            entries = [str(entry).lower() for entry in item["entries"]]
            if entries and all(entry.endswith(".nes") for entry in entries):
                return _decision(
                    name, "nes", "certain", "classify.inner_single",
                    {"joined": ".nes", "system": "NES"},
                    "Dentro hay .nes; solo NES acepta ese contenido.",
                    ["nes"], inspect=True, previewed=True, needs_upload=True,
                    source="entries",
                )
            if entries and all(entry.endswith(".sfc") for entry in entries):
                return _decision(
                    name, "snes", "probable", "classify.inner_default",
                    {"ext": "sfc", "system": "Super Nintendo"},
                    "Dentro hay .sfc y por defecto Super Nintendo.",
                    ["nes", "snes"], inspect=True, previewed=True, needs_upload=True,
                    source="entries",
                )
            return _decision(
                name, None, "unknown", "classify.inner_mismatch",
                {"joined": ".nes y .sfc"},
                "El contenido (.nes y .sfc) no corresponde a ningún sistema.",
                [], inspect=True, previewed=True, needs_upload=True,
                source="entries",
            )
        return _decision(
            name, None, "ambiguous", "classify.ambiguous_shared",
            {"ext": "zip", "count": 4},
            "El .zip lo aceptan 4 sistemas.", ["nes", "snes", "gb", "psx"],
            inspect=True, previewed=False, needs_upload=True, source="name",
        )
    if ext == "7z":
        return _decision(
            name, None, "ambiguous", "classify.ambiguous_shared",
            {"ext": "7z", "count": 6},
            "El .7z lo aceptan 6 sistemas.",
            ["nes", "snes", "gb", "gbc", "gba", "psx"],
            inspect=True, previewed=False, needs_upload=True, source="name",
        )
    if ext == "bin":
        return _decision(
            name, None, "ambiguous", "classify.ambiguous_shared",
            {"ext": "bin", "count": 6},
            "El .bin lo aceptan 6 sistemas.",
            ["nes", "snes", "psx", "gb", "gbc", "megadrive"],
        )
    if ext == "nes":
        return _decision(
            name, "nes", "certain", "classify.single_owner",
            {"system": "NES", "ext": "nes"},
            "Solo NES acepta .nes.", ["nes"],
        )
    if ext == "sfc":
        return _decision(
            name, "snes", "probable", "classify.default_shared",
            {"ext": "sfc", "system": "Super Nintendo"},
            ".sfc lo aceptan varios sistemas; por defecto Super Nintendo.",
            ["nes", "snes"],
        )
    return _decision(
        name, None, "unknown", "classify.unknown_extension",
        {"ext": ext or "?"},
        "No se reconoce la extensión.", [],
    )


# ---------------------------------------------------------------------------
# Minimal CDP client (stdlib only)


class WebSocket:
    def __init__(self, url: str, timeout: float = 20.0):
        parsed = urllib.parse.urlsplit(url)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 80
        path = parsed.path + (("?" + parsed.query) if parsed.query else "")
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.sock.settimeout(timeout)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        request = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(request.encode("ascii"))
        data = b""
        while b"\r\n\r\n" not in data:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise RuntimeError("websocket handshake failed")
            data += chunk
        head, _, rest = data.partition(b"\r\n\r\n")
        if b" 101 " not in head.split(b"\r\n", 1)[0]:
            raise RuntimeError(f"websocket upgrade failed: {head!r}")
        self.buffer = bytearray(rest)

    def _read(self, count: int) -> bytes:
        while len(self.buffer) < count:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise ConnectionError("websocket closed")
            self.buffer.extend(chunk)
        out = bytes(self.buffer[:count])
        del self.buffer[:count]
        return out

    def send(self, text: str, opcode: int = 1):
        payload = text.encode("utf-8")
        header = bytearray([0x80 | opcode])
        length = len(payload)
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(length.to_bytes(2, "big"))
        else:
            header.append(0x80 | 127)
            header.extend(length.to_bytes(8, "big"))
        mask = os.urandom(4)
        header.extend(mask)
        masked = bytes(byte ^ mask[index % 4] for index, byte in enumerate(payload))
        self.sock.sendall(bytes(header) + masked)

    def recv(self) -> str:
        fragments = []
        while True:
            first, second = self._read(2)
            fin = bool(first & 0x80)
            opcode = first & 0x0F
            masked = bool(second & 0x80)
            length = second & 0x7F
            if length == 126:
                length = int.from_bytes(self._read(2), "big")
            elif length == 127:
                length = int.from_bytes(self._read(8), "big")
            mask = self._read(4) if masked else None
            payload = self._read(length)
            if mask:
                payload = bytes(byte ^ mask[index % 4] for index, byte in enumerate(payload))
            if opcode == 0x8:
                raise ConnectionError("websocket closed")
            if opcode == 0x9:
                self.send(payload.decode("latin-1"), opcode=0xA)
                continue
            if opcode == 0xA:
                continue
            if opcode in (0x1, 0x2, 0x0):
                fragments.append(payload)
                if fin:
                    return b"".join(fragments).decode("utf-8")

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


class CDP:
    def __init__(self, ws_url: str):
        self.ws = WebSocket(ws_url)
        self.next_id = 0
        self.events: list[dict] = []
        self.errors: list[dict] = []

    def _record(self, message: dict):
        self.events.append(message)
        method = message.get("method")
        params = message.get("params", {})
        if method == "Runtime.exceptionThrown":
            details = params.get("exceptionDetails", {})
            text = details.get("exception", {}).get("description") or details.get("text") or "exception"
            self.errors.append({"kind": "exception", "text": text})
        elif method == "Runtime.consoleAPICalled":
            if params.get("type") in ("error", "assert"):
                args = []
                for arg in params.get("args", []):
                    args.append(str(arg.get("value", arg.get("description", ""))))
                self.errors.append({"kind": "console", "text": " ".join(args)})
        elif method == "Log.entryAdded":
            entry = params.get("entry", {})
            if entry.get("level") == "error":
                self.errors.append(
                    {
                        "kind": "log",
                        "source": entry.get("source", ""),
                        "text": entry.get("text", ""),
                        "url": entry.get("url", ""),
                    }
                )

    def call(self, method: str, params=None, timeout: float = 30.0):
        self.next_id += 1
        wanted = self.next_id
        self.ws.send(json.dumps({"id": wanted, "method": method, "params": params or {}}))
        deadline = time.monotonic() + timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(f"CDP timeout calling {method}")
            self.ws.sock.settimeout(remaining)
            message = json.loads(self.ws.recv())
            if message.get("id") == wanted:
                if "error" in message:
                    raise AssertionError(f"CDP error for {method}: {message['error']}")
                return message.get("result", {})
            self._record(message)

    def evaluate(self, expression: str, await_promise: bool = True):
        result = self.call(
            "Runtime.evaluate",
            {
                "expression": expression,
                "awaitPromise": await_promise,
                "returnByValue": True,
                "userGesture": True,
            },
        )
        payload = result.get("result", {})
        if "exceptionDetails" in result:
            details = result["exceptionDetails"]
            raise AssertionError(
                "page evaluation failed: "
                + str(details.get("exception", {}).get("description") or details.get("text"))
            )
        return payload.get("value")

    def wait_js(self, expression: str, timeout: float = 10.0):
        deadline = time.monotonic() + timeout
        last_error = None
        while time.monotonic() < deadline:
            try:
                if self.evaluate(f"Boolean({expression})", await_promise=False):
                    return True
            except Exception as error:  # navigation can destroy the context briefly
                last_error = error
            time.sleep(0.05)
        raise AssertionError(f"timed out waiting for {expression!r}: {last_error}")

    def navigate(self, url: str):
        self.call("Page.navigate", {"url": url})
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            try:
                if self.evaluate("document.readyState === 'complete'", await_promise=False):
                    return
            except Exception:
                pass
            time.sleep(0.05)
        raise AssertionError("page did not finish loading")

    def close(self):
        self.ws.close()

    def assert_clean(self, allow_network: bool = False):
        disallowed = []
        for error in self.errors:
            if allow_network and error.get("kind") == "log" and error.get("source") == "network":
                continue
            text = error.get("text", "")
            if allow_network and error.get("kind") == "console" and "Failed to load resource" in text:
                continue
            disallowed.append(error)
        self.assertion_error = None
        if disallowed:
            raise AssertionError(f"browser errors: {disallowed}")


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@contextlib.contextmanager
def chrome_browser(url: str, *, width: int = 390, height: int = 844, mobile: bool = True, init_scripts=()):
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if chrome is None:
        raise unittest.SkipTest("google-chrome is not installed")
    profile = tempfile.mkdtemp(prefix="kw-web-test-")
    port = _free_port()
    proc = subprocess.Popen(
        [
            chrome,
            "--headless=new",
            "--no-sandbox",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            "--hide-scrollbars",
            f"--remote-debugging-port={port}",
            f"--user-data-dir={profile}",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    cdp = None
    try:
        deadline = time.monotonic() + 15
        ws_url = None
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=1) as response:
                    targets = json.loads(response.read().decode("utf-8"))
                for target in targets:
                    if target.get("type") == "page":
                        ws_url = target.get("webSocketDebuggerUrl")
                        if ws_url:
                            break
                if ws_url:
                    break
            except Exception:
                pass
            time.sleep(0.1)
        if not ws_url:
            raise RuntimeError("Chrome DevTools endpoint did not start")
        cdp = CDP(ws_url)
        cdp.call("Page.enable")
        cdp.call("Runtime.enable")
        cdp.call("Log.enable")
        cdp.call("Network.enable")
        cdp.call(
            "Network.setUserAgentOverride",
            {
                "userAgent": cdp.evaluate("navigator.userAgent", await_promise=False),
                "acceptLanguage": "es",
            },
        )
        cdp.call(
            "Emulation.setDeviceMetricsOverride",
            {
                "width": width,
                "height": height,
                "deviceScaleFactor": 1,
                "mobile": mobile,
            },
        )
        if mobile:
            cdp.call("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 1})
        init_scripts = (
            "try { document.cookie = 'kw_lang=es; Path=/'; } catch (e) {}",
        ) + tuple(init_scripts)
        for script in init_scripts:
            cdp.call("Page.addScriptToEvaluateOnNewDocument", {"source": script})
        cdp.navigate(url)
        yield cdp
    finally:
        if cdp is not None:
            cdp.close()
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
        shutil.rmtree(profile, ignore_errors=True)


@contextlib.contextmanager
def mock_server(state: MockState):
    server = MockServer(("127.0.0.1", 0), state)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


# ---------------------------------------------------------------------------
# Static tests


class WebAssetTests(unittest.TestCase):
    def test_index_is_server_template_without_inline_code(self):
        html = INDEX.read_text(encoding="utf-8")
        self.assertIn("{{locale}}", html)
        self.assertIn("{{theme}}", html)
        self.assertRegex(html, r'<html\s+lang="\{\{locale\}\}"\s+data-theme="\{\{theme\}\}"')
        scripts = re.findall(r"<script\b([^>]*)>(.*?)</script>", html, re.DOTALL | re.IGNORECASE)
        self.assertEqual(
            [re.search(r'src="([^"]+)"', attrs).group(1) for attrs, _ in scripts],
            ["/i18n.js", "/zip.js", "/app.js"],
        )
        for _, content in scripts:
            self.assertEqual(content.strip(), "", "a script tag carries inline code")
        self.assertIsNone(re.search(r"<style\b", html, re.IGNORECASE))
        self.assertIsNone(re.search(r"<select\b", html, re.IGNORECASE))
        for tag in re.findall(r"<[^>]+>", html):
            self.assertIsNone(re.search(r"\son\w+\s*=", tag, re.IGNORECASE), f"inline handler in {tag}")
            self.assertIsNone(re.search(r"\sstyle\s*=", tag, re.IGNORECASE), f"inline style in {tag}")
        self.assertNotIn("data:", html)
        self.assertNotRegex(html.lower(), r"\btoken\b")
        for href in ("/themes.css", "/app.css"):
            self.assertIn(f'href="{href}"', html)
        for element_id in (
            "boot-view", "auth-view", "login", "pin", "app", "offline-view",
            "bay", "file-input", "choose-files", "tray", "rows", "empty-state",
            "clear-tray", "upload-dock", "upload-summary", "upload",
            "system-picker", "system-search", "system-listbox", "picker-empty",
            "settings-dialog", "theme-dialog", "open-settings", "pin-toggle",
            "connection-banner", "live-status", "live-alert", "free",
        ):
            self.assertIn(f'id="{element_id}"', html, f"missing #{element_id}")
        # PIN input contract (single text field, preserves leading zeros).
        self.assertRegex(html, r'<input[^>]*id="pin"[^>]*type="text"')
        self.assertRegex(html, r'<input[^>]*id="pin"[^>]*inputmode="numeric"')
        self.assertRegex(html, r'<input[^>]*id="pin"[^>]*autocomplete="one-time-code"')
        self.assertNotRegex(html, r'<input[^>]*id="pin"[^>]*maxlength=')
        self.assertNotRegex(html, r'id="pin"[^>]*type="number"')
        self.assertIn('data-i18n="ui.brand"', html)
        self.assertIn("data-i18n-attr=", html)
        self.assertRegex(html, r"<dialog[^>]*id=\"system-picker\"")
        self.assertIn("modal-open", STYLES.read_text(encoding="utf-8"))

    def test_rendered_locales_resolve_every_placeholder(self):
        for locale, theme, expected, forbidden in (
            ("es", "cyberpunk", ("Bandeja", "Ajustes", "Elegir archivos", "Conecta con tu consola", "Sin conexión con la consola"), ("Settings", "Choose files")),
            ("en", "matrix", ("Tray", "Settings", "Choose files", "Connect to your console", "Can't reach the console"), ("Bandeja", "Ajustes")),
        ):
            with self.subTest(locale=locale):
                body = i18n.render_index(locale, theme).decode("utf-8")
                self.assertIn(f'<html lang="{locale}" data-theme="{theme}">', body)
                self.assertNotIn("{{", body)
                self.assertNotRegex(body.lower(), r"\btoken\b")
                self.assertNotIn("<select", body.lower())
                for label in expected:
                    self.assertIn(label, body)
                for label in forbidden:
                    self.assertNotIn(label, body)
        for locale in i18n.SUPPORTED:
            with self.subTest(locale=locale):
                body = i18n.render_index(locale, "cyberpunk").decode("utf-8")
                self.assertIn(f'<html lang="{locale}" data-theme="cyberpunk">', body)
                self.assertNotIn("{{", body)
                self.assertIn(i18n.translate(locale, "ui.brand"), body)
                for language in i18n.SUPPORTED:
                    self.assertIn(i18n.translate(locale, f"ui.language.{language}"), body)

    def test_data_i18n_keys_exist_in_both_catalogs(self):
        html = INDEX.read_text(encoding="utf-8")
        keys = set(re.findall(r'data-i18n="([^"]+)"', html))
        for spec in re.findall(r'data-i18n-attr="([^"]+)"', html):
            for part in spec.split(";"):
                _, _, key = part.partition(":")
                if key:
                    keys.add(key)
        for match in re.findall(r"\{\{([A-Za-z0-9_.-]+)\}\}", html):
            if match not in ("locale", "theme"):
                keys.add(match)
        self.assertGreater(len(keys), 40)
        for locale in i18n.SUPPORTED:
            catalog = i18n.CATALOGS[locale]
            for key in sorted(keys):
                with self.subTest(locale=locale, key=key):
                    self.assertIn(key, catalog)

    def test_css_uses_only_theme_tokens_and_mobile_rules(self):
        css = STYLES.read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"#[0-9a-fA-F]{3,8}\b", css), "raw hex colour in app.css")
        self.assertNotIn("@font-face", css)
        self.assertNotIn("@import", css)
        self.assertNotRegex(css, r"url\(\s*['\"]?https?:")
        self.assertNotRegex(css, r"url\(\s*['\"]?data:")
        for feature in (
            "840px", "prefers-reduced-motion", "focus-visible", "safe-area-inset",
            "100dvh", "100vh", "viewport", "font-display", "font-data",
        ):
            self.assertIn(feature, css)
        self.assertIn("min-height: 44px", css)
        self.assertIn("min-height: 48px", css)
        self.assertRegex(css, r"font-size:\s*(?:1rem|16px)")
        defined = set(re.findall(r"(--[a-z0-9-]+)\s*:", THEMES_CSS.read_text(encoding="utf-8") + css))
        for name in re.findall(r"var\((--[a-z0-9-]+)", css):
            self.assertIn(name, defined, f"undefined CSS variable {name}")
        for token in (
            "--bg", "--surface", "--surface-raised", "--surface-deep", "--line",
            "--line-strong", "--text", "--text-muted", "--on-accent", "--accent",
            "--accent-2", "--focus-ring", "--selection", "--ok", "--warn", "--danger",
            "--info", "--danger-surface", "--warn-surface",
        ):
            self.assertIn(f"var({token})", css, f"token {token} unused")

    def test_javascript_syntax_and_contracts(self):
        node = shutil.which("node")
        if node is None:
            self.skipTest("node is not installed")
        for script in (SCRIPT, ZIP_JS):
            result = subprocess.run([node, "--check", str(script)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertNotIn("innerHTML", source)
        self.assertNotRegex(source, r"\beval\s*\(")
        self.assertNotIn("new Function", source)
        self.assertIn("KWZip", source)
        self.assertIn("XMLHttpRequest", source)
        self.assertIn("/api/config", source)
        self.assertIn("kw_lang", source)
        self.assertIn("kw_choice_", source)
        self.assertIn("/api/classify", source)
        self.assertIn("system-picker", source)
        self.assertIn("history.pushState", source)
        self.assertIn("aria-activedescendant", source)
        self.assertIn("visualViewport", source)
        self.assertIn("AbortController", source)
        self.assertIn("KW_I18N", source)
        self.assertIn("navigator.languages", source)
        self.assertIn("/api/auth", source)
        self.assertIn("/api/logout", source)
        self.assertIn("prefers-reduced-motion", STYLES.read_text(encoding="utf-8"))
        keys = set(re.findall(r"['\"]((?:ui|state)\.[A-Za-z0-9_.-]+)['\"]", source))
        for locale in i18n.SUPPORTED:
            catalog = i18n.CATALOGS[locale]
            for key in sorted(keys):
                if key.endswith("."):
                    continue
                with self.subTest(locale=locale, key=key):
                    self.assertIn(key, catalog)

    def test_mock_handler_serves_new_static_and_api_routes(self):
        state = MockState()
        with mock_server(state) as url:
            for path, content_type in (
                ("themes.css", "text/css"),
                ("app.css", "text/css"),
                ("app.js", "application/javascript"),
                ("zip.js", "application/javascript"),
                ("i18n.js", "application/javascript"),
            ):
                with urllib.request.urlopen(url + path, timeout=5) as response:
                    self.assertEqual(response.status, 200)
                    self.assertIn(content_type, response.headers.get("Content-Type", ""))
                    self.assertTrue(response.read())
            request = urllib.request.Request(url + "api/auth")
            with urllib.request.urlopen(request, timeout=5) as response:
                payload = json.load(response)
            self.assertEqual(
                payload,
                {"pin_required": False, "authenticated": True, "session_expired": False},
            )
            request = urllib.request.Request(url + "api/config")
            with urllib.request.urlopen(request, timeout=5) as response:
                config = json.load(response)
            self.assertEqual(config["theme"], "cyberpunk")
            self.assertEqual(config["port"], 8080)


# ---------------------------------------------------------------------------
# Chrome / CDP behaviour tests


@unittest.skipUnless(shutil.which("google-chrome"), "google-chrome is not installed")
class WebChromeTests(unittest.TestCase):
    def add_file(self, cdp: CDP, name: str, data: bytes = b"x"):
        encoded = json.dumps(name)
        payload = _b64(data)
        cdp.evaluate(
            f"""(() => {{
                const bytes = Uint8Array.from(atob({json.dumps(payload)}), (c) => c.charCodeAt(0));
                const file = new File([bytes], {encoded}, {{type: "application/octet-stream"}});
                const transfer = new DataTransfer();
                transfer.items.add(file);
                const input = document.getElementById("file-input");
                input.files = transfer.files;
                input.dispatchEvent(new Event("change", {{bubbles: true}}));
                return true;
            }})()"""
        )

    def wait_row_count(self, cdp: CDP, count: int):
        cdp.wait_js(f"document.querySelectorAll('#rows .card').length === {count}")

    def row_state(self, cdp: CDP, index: int = 0) -> str:
        return cdp.evaluate(f"document.querySelectorAll('#rows .card')[{index}].dataset.state")

    def wait_row_state(self, cdp: CDP, state: str, index: int = 0):
        cdp.wait_js(f"document.querySelectorAll('#rows .card')[{index}]?.dataset.state === {json.dumps(state)}")

    def test_pin_off_boots_to_app_no_login_and_mobile_layout(self):
        state = MockState()
        with mock_server(state) as url:
            with chrome_browser(url, width=390, height=844, mobile=True) as cdp:
                cdp.wait_js("!document.getElementById('app').hidden")
                snapshot = cdp.evaluate(
                    """(() => {
                        const auth = document.getElementById('auth-view');
                        const app = document.getElementById('app');
                        const boot = document.getElementById('boot-view');
                        const offline = document.getElementById('offline-view');
                        const free = document.getElementById('free');
                        const choose = document.getElementById('choose-files');
                        const input = document.getElementById('file-input');
                        return {
                            authHidden: auth.hidden,
                            appHidden: app.hidden,
                            bootHidden: boot.hidden,
                            offlineHidden: offline.hidden,
                            loginHidden: document.getElementById('login').hidden,
                            selects: document.querySelectorAll('select').length,
                            options: document.querySelectorAll('[role="option"]').length,
                            freeText: free.textContent,
                            lang: document.documentElement.lang,
                            theme: document.documentElement.dataset.theme,
                            chooseHeight: choose.getBoundingClientRect().height,
                            chooseVisible: choose.getBoundingClientRect().width > 0,
                            fileMultiple: input.multiple,
                            fileHidden: input.hidden,
                            trayTitle: document.getElementById('tray-title').textContent,
                            dockHidden: document.getElementById('upload-dock').hidden,
                            cardCount: document.querySelectorAll('#rows .card').length,
                            scrollWidth: document.documentElement.scrollWidth,
                            viewport: window.innerWidth,
                            sessionHidden: document.getElementById('settings-session').hidden,
                            bodyText: document.body.textContent.toLowerCase(),
                            settingsHaspopup: document.getElementById('open-settings').getAttribute('aria-haspopup'),
                        };
                    })()"""
                )
                self.assertTrue(snapshot["authHidden"])
                self.assertFalse(snapshot["appHidden"])
                self.assertTrue(snapshot["bootHidden"])
                self.assertTrue(snapshot["offlineHidden"])
                self.assertTrue(snapshot["loginHidden"])
                self.assertEqual(snapshot["selects"], 0)
                self.assertEqual(snapshot["options"], 0)
                self.assertIn("libres", snapshot["freeText"])
                self.assertIn("4,2", snapshot["freeText"])
                self.assertEqual(snapshot["lang"], "es")
                self.assertEqual(snapshot["theme"], "cyberpunk")
                self.assertGreaterEqual(snapshot["chooseHeight"], 44)
                self.assertTrue(snapshot["chooseVisible"])
                self.assertTrue(snapshot["fileMultiple"])
                self.assertTrue(snapshot["fileHidden"])
                self.assertEqual(snapshot["trayTitle"], "Bandeja")
                self.assertTrue(snapshot["dockHidden"])
                self.assertEqual(snapshot["cardCount"], 0)
                self.assertLessEqual(snapshot["scrollWidth"], snapshot["viewport"] + 1)
                self.assertTrue(snapshot["sessionHidden"])
                self.assertNotIn("token", snapshot["bodyText"])
                self.assertEqual(snapshot["settingsHaspopup"], "dialog")
                self.assertEqual(state.auth_requests, 1)
                self.assertEqual(state.login_requests, [])
                self.assertEqual(state.status_requests, 1)
                self.assertEqual(state.config_gets, 1)
                # Narrow 320 px viewport must not scroll horizontally.
                cdp.call(
                    "Emulation.setDeviceMetricsOverride",
                    {"width": 320, "height": 700, "deviceScaleFactor": 1, "mobile": True},
                )
                time.sleep(0.1)
                overflow = cdp.evaluate(
                    "({s: document.documentElement.scrollWidth, w: window.innerWidth})"
                )
                self.assertLessEqual(overflow["s"], overflow["w"] + 1)
                cdp.assert_clean()

    def test_pin_login_sanitizes_auto_submits_and_logout(self):
        state = MockState(pin_enabled=True, pin="048213")
        with mock_server(state) as url:
            with chrome_browser(url) as cdp:
                cdp.wait_js("!document.getElementById('auth-view').hidden")
                info = cdp.evaluate(
                    """(() => {
                        const pin = document.getElementById('pin');
                        const auth = document.getElementById('auth-view');
                        return {
                            appHidden: document.getElementById('app').hidden,
                            loginHidden: document.getElementById('login').hidden,
                            type: pin.type,
                            inputmode: pin.getAttribute('inputmode'),
                            autocomplete: pin.getAttribute('autocomplete'),
                            maxlength: pin.getAttribute('maxlength'),
                            pattern: pin.getAttribute('pattern'),
                            ariaDescribedby: pin.getAttribute('aria-describedby'),
                            langButtons: auth.querySelectorAll('[data-lang-choice]').length,
                            themeChooserOnAuth: auth.querySelectorAll('[data-theme-choice]').length,
                            focused: document.activeElement === pin,
                            title: auth.querySelector('.auth-title').textContent,
                        };
                    })()"""
                )
                self.assertTrue(info["appHidden"])
                self.assertFalse(info["loginHidden"])
                self.assertEqual(info["type"], "text")
                self.assertEqual(info["inputmode"], "numeric")
                self.assertEqual(info["autocomplete"], "one-time-code")
                self.assertIsNone(info["maxlength"])
                self.assertIn("[0-9]{6}", info["pattern"])
                self.assertIn("pin-error", info["ariaDescribedby"])
                self.assertEqual(info["themeChooserOnAuth"], 0)
                self.assertEqual(info["langButtons"], 6)
                self.assertTrue(info["focused"])
                self.assertIn("Conecta", info["title"])
                # Language switch pre-auth only writes kw_lang, not config.json.
                cdp.evaluate(
                    "document.querySelector('[data-lang-choice=\"en\"]').click(); true"
                )
                cdp.wait_js("document.documentElement.lang === 'en'")
                self.assertEqual(
                    cdp.evaluate("document.querySelector('.auth-title').textContent"),
                    "Connect to your console",
                )
                self.assertIn("kw_lang=en", cdp.evaluate("document.cookie"))
                self.assertEqual(state.config_posts, [])
                for locale in ("fr", "it", "de", "pt-BR"):
                    cdp.evaluate(
                        f"document.querySelector('[data-lang-choice=\"{locale}\"]').click(); true"
                    )
                    cdp.wait_js(f"document.documentElement.lang === '{locale}'")
                    self.assertEqual(
                        cdp.evaluate("document.querySelector('.auth-title').textContent"),
                        i18n.translate(locale, "ui.login.title"),
                    )
                    self.assertIn(f"kw_lang={locale}", cdp.evaluate("document.cookie"))
                    self.assertEqual(state.config_posts, [])
                cdp.evaluate(
                    "document.querySelector('[data-lang-choice=\"en\"]').click(); true"
                )
                cdp.wait_js("document.documentElement.lang === 'en'")
                # Sanitizes spaces, hyphens and preserves a leading zero, then auto-submits.
                cdp.evaluate(
                    """(() => {
                        const pin = document.getElementById('pin');
                        pin.value = "04 8-213";
                        pin.dispatchEvent(new Event('input', {bubbles: true}));
                        return pin.value;
                    })()"""
                )
                self.assertEqual(cdp.evaluate("document.getElementById('pin').value"), "048213")
                cdp.wait_js("!document.getElementById('app').hidden")
                self.assertEqual(state.login_requests[-1]["pin"], "048213")
                self.assertTrue(cdp.evaluate("document.getElementById('login').hidden"))
                self.assertTrue(cdp.evaluate("document.getElementById('auth-view').hidden"))
                # Session controls live only in settings when PIN is on.
                cdp.evaluate("document.getElementById('open-settings').click(); true")
                cdp.wait_js("document.getElementById('settings-dialog').open")
                self.assertFalse(cdp.evaluate("document.getElementById('settings-session').hidden"))
                self.assertFalse(cdp.evaluate("document.getElementById('logout').hidden"))
                cdp.evaluate("document.getElementById('logout').click(); true")
                cdp.wait_js("!document.getElementById('auth-view').hidden")
                self.assertGreaterEqual(state.logout_requests, 1)
                self.assertEqual(cdp.evaluate("document.getElementById('pin').value"), "")
                cdp.wait_js("document.activeElement === document.getElementById('pin')")
                self.assertTrue(cdp.evaluate("document.getElementById('auth-expired').hidden"))
                cdp.assert_clean()

    def test_pin_wrong_pin_and_rate_limit_cooldown(self):
        state = MockState(pin_enabled=True, pin="482913")
        with mock_server(state) as url:
            with chrome_browser(url) as cdp:
                cdp.wait_js("!document.getElementById('auth-view').hidden")
                cdp.evaluate(
                    """(() => {
                        const pin = document.getElementById('pin');
                        pin.value = "000000";
                        pin.dispatchEvent(new Event('input', {bubbles: true}));
                        return true;
                    })()"""
                )
                cdp.wait_js("!document.getElementById('pin-error').hidden")
                cdp.wait_js("document.getElementById('pin-error').textContent.includes('PIN incorrecto')")
                self.assertTrue(cdp.evaluate("document.getElementById('pin').getAttribute('aria-invalid') === 'true'"))
                self.assertEqual(len(state.login_requests), 1)
                time.sleep(0.3)
                self.assertEqual(len(state.login_requests), 1, "same rejected PIN must not auto-submit")
                self.assertTrue(cdp.evaluate("document.activeElement === document.getElementById('pin')"))
                state.login_rate_limit_next = True
                cdp.evaluate(
                    """(() => {
                        const pin = document.getElementById('pin');
                        pin.value = "111111";
                        pin.dispatchEvent(new Event('input', {bubbles: true}));
                        return true;
                    })()"""
                )
                cdp.wait_js("document.getElementById('pin-error').textContent.includes('Demasiados intentos')")
                self.assertTrue(cdp.evaluate("document.getElementById('pin-submit').disabled"))
                time.sleep(1.3)
                cdp.wait_js("!document.getElementById('pin-submit').disabled")
                cdp.wait_js("document.getElementById('pin-error').textContent.includes('Puedes volver')")
                cdp.evaluate(
                    """(() => {
                        const pin = document.getElementById('pin');
                        pin.value = "482913";
                        pin.dispatchEvent(new Event('input', {bubbles: true}));
                        return true;
                    })()"""
                )
                cdp.wait_js("!document.getElementById('app').hidden")
                self.assertEqual(state.login_requests[-1]["pin"], "482913")
                cdp.assert_clean(allow_network=True)

    def test_session_expiry_preserves_rows_and_requires_login(self):
        state = MockState(pin_enabled=True, pin="482913", session_token="session-token-1")
        with mock_server(state) as url:
            with chrome_browser(url, init_scripts=("document.cookie='kw_session=session-token-1; Path=/';",)) as cdp:
                cdp.wait_js("!document.getElementById('app').hidden")
                self.add_file(cdp, "Game.nes")
                self.wait_row_count(cdp, 1)
                self.wait_row_state(cdp, "listo")
                # Revoke the session server-side; next API call gets 401 session_expired.
                state.session_token = None
                cdp.evaluate("document.getElementById('clear-tray').click(); true")
                cdp.evaluate(
                    """(() => {
                        const input = document.getElementById('file-input');
                        const dt = new DataTransfer();
                        dt.items.add(new File(["y"], "Second.nes", {type: "application/octet-stream"}));
                        input.files = dt.files;
                        input.dispatchEvent(new Event('change', {bubbles: true}));
                        return true;
                    })()"""
                )
                cdp.wait_js("!document.getElementById('auth-view').hidden")
                self.assertFalse(cdp.evaluate("document.getElementById('auth-expired').hidden"))
                self.assertTrue(cdp.evaluate("document.getElementById('app').hidden"))
                # Row remains in memory (hidden with app) in error state with retry.
                self.assertEqual(cdp.evaluate("document.querySelectorAll('#rows .card').length"), 1)
                self.assertEqual(cdp.evaluate("document.querySelector('#rows .card').dataset.state"), "error")
                self.assertEqual(
                    cdp.evaluate("document.querySelector('#rows .card .row-state-text').textContent"),
                    "No se pudo comprobar",
                )
                cdp.evaluate(
                    """(() => {
                        const pin = document.getElementById('pin');
                        pin.value = "482913";
                        pin.dispatchEvent(new Event('input', {bubbles: true}));
                        return true;
                    })()"""
                )
                cdp.wait_js("!document.getElementById('app').hidden")
                self.assertTrue(cdp.evaluate("document.getElementById('auth-expired').hidden"))
                self.assertEqual(cdp.evaluate("document.querySelectorAll('#rows .card').length"), 1)
                cdp.wait_js("document.querySelector('#rows .card [data-action=\"retry\"]').hidden === false")
                cdp.assert_clean(allow_network=True)

    def test_picker_search_keyboard_aria_history_focus_and_scroll_lock(self):
        state = MockState()
        seed = "try { localStorage.setItem('kw_recent_systems', JSON.stringify(['gb','psx'])); } catch (e) {}"
        with mock_server(state) as url:
            with chrome_browser(url, init_scripts=(seed,)) as cdp:
                cdp.wait_js("!document.getElementById('app').hidden")
                self.add_file(cdp, "Game.nes")
                self.wait_row_count(cdp, 1)
                self.wait_row_state(cdp, "listo")
                cdp.wait_js(
                    "document.querySelector('#rows .card .system-plate').textContent.includes('NES')"
                )
                # Give the page some scroll offset to verify scroll lock restore.
                cdp.evaluate("document.body.style.paddingBottom = '2000px'; window.scrollTo(0, 40); true")
                scroll_before = cdp.evaluate("window.scrollY")
                cdp.evaluate("document.querySelector('#rows .card .system-plate').click(); true")
                cdp.wait_js("document.getElementById('system-picker').open")
                dialog = cdp.evaluate(
                    """(() => {
                        const input = document.getElementById('system-search');
                        const list = document.getElementById('system-listbox');
                        const options = Array.from(list.querySelectorAll('[role="option"]'));
                        const labels = Array.from(list.querySelectorAll('.opt-group-label')).map((n) => n.textContent);
                        const values = options.map((n) => n.dataset.value);
                        const activeId = input.getAttribute('aria-activedescendant');
                        return {
                            focused: document.activeElement === input,
                            expanded: input.getAttribute('aria-expanded'),
                            controls: input.getAttribute('aria-controls'),
                            autocomplete: input.getAttribute('aria-autocomplete'),
                            role: input.getAttribute('role'),
                            listRole: list.getAttribute('role'),
                            labels,
                            values,
                            activeId,
                            activeValid: Boolean(activeId && document.getElementById(activeId)?.classList.contains('is-active')),
                            selected: options.filter((n) => n.getAttribute('aria-selected') === 'true').map((n) => n.dataset.value),
                            htmlClass: document.documentElement.classList.contains('modal-open'),
                            bodyPosition: getComputedStyle(document.body).position,
                            historyState: history.state,
                            currentText: options.find((n) => n.dataset.value === 'nes')?.textContent || '',
                        };
                    })()"""
                )
                self.assertTrue(dialog["focused"])
                self.assertEqual(dialog["expanded"], "true")
                self.assertEqual(dialog["controls"], "system-listbox")
                self.assertEqual(dialog["autocomplete"], "list")
                self.assertEqual(dialog["role"], "combobox")
                self.assertEqual(dialog["listRole"], "listbox")
                self.assertEqual(dialog["values"], ["nes", "gb", "psx", "gba", "gbc", "megadrive", "pokemini", "snes"])
                values_sorted = cdp.evaluate(
                    "Array.from(document.querySelectorAll('#system-listbox .opt-group-label')).map((n) => n.textContent)"
                )
                self.assertIn("Sugeridos", values_sorted)
                self.assertIn("Recientes", values_sorted)
                self.assertIn("Todos los sistemas", values_sorted)
                self.assertNotIn("Automático", dialog["labels"])
                self.assertEqual(dialog["selected"], ["nes"])
                self.assertTrue(dialog["activeValid"])
                self.assertTrue(dialog["htmlClass"])
                self.assertEqual(dialog["bodyPosition"], "fixed")
                self.assertEqual(dialog["historyState"].get("kwModal"), "system-picker")
                self.assertIn("Actual", dialog["currentText"])
                self.assertIn("nes", dialog["currentText"])
                # Search with diacritics folding, aliases, extension and ranking.
                def search(query):
                    cdp.evaluate(
                        f"""(() => {{
                            const input = document.getElementById('system-search');
                            input.value = {json.dumps(query)};
                            input.dispatchEvent(new Event('input', {{bubbles: true}}));
                            return true;
                        }})()"""
                    )
                    return cdp.evaluate(
                        """(() => {
                            const input = document.getElementById('system-search');
                            const options = Array.from(document.querySelectorAll('#system-listbox [role="option"]'));
                            return {
                                values: options.map((n) => n.dataset.value),
                                texts: options.map((n) => n.textContent),
                                active: input.getAttribute('aria-activedescendant'),
                                count: document.getElementById('result-count').textContent,
                                emptyHidden: document.getElementById('picker-empty').hidden,
                            };
                        })()"""
                    )

                result = search("snes")
                self.assertEqual(result["values"], ["snes"])
                self.assertTrue(result["active"])
                result = search("pokemon")
                self.assertEqual(result["values"], ["pokemini"])
                result = search("ps1")
                self.assertEqual(result["values"], ["psx"])
                result = search(".sfc")
                self.assertEqual(result["values"], ["snes"])
                result = search("game")
                self.assertEqual(result["values"], ["gb", "gba", "gbc"])
                self.assertTrue(result["active"])
                self.assertEqual(result["active"], cdp.evaluate(
                    "document.querySelector('#system-listbox [role=\"option\"].is-active').id"
                ))
                first_active = result["active"]
                cdp.evaluate(
                    """(() => {
                        const input = document.getElementById('system-search');
                        input.dispatchEvent(new KeyboardEvent('keydown', {key: 'ArrowDown', bubbles: true, cancelable: true}));
                        return true;
                    })()"""
                )
                second_active = cdp.evaluate("document.getElementById('system-search').getAttribute('aria-activedescendant')")
                self.assertNotEqual(second_active, first_active)
                cdp.evaluate(
                    """(() => {
                        const input = document.getElementById('system-search');
                        input.dispatchEvent(new KeyboardEvent('keydown', {key: 'Home', bubbles: true, cancelable: true}));
                        return true;
                    })()"""
                )
                self.assertEqual(
                    cdp.evaluate("document.getElementById('system-search').getAttribute('aria-activedescendant')"),
                    first_active,
                )
                result = search("zzzz")
                self.assertTrue(result["values"] == [])
                self.assertFalse(result["emptyHidden"])
                self.assertIsNone(result["active"])
                self.assertEqual(result["count"], "Sin resultados")
                # Enter with no results does nothing.
                cdp.evaluate(
                    "document.getElementById('system-search').dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true, cancelable: true})); true"
                )
                self.assertTrue(cdp.evaluate("document.getElementById('system-picker').open"))
                cdp.evaluate("document.getElementById('search-reset').click(); true")
                cdp.wait_js("document.getElementById('picker-empty').hidden")
                self.assertEqual(cdp.evaluate("document.getElementById('system-search').value"), "")
                # Search and select with Enter; focus returns to the plate.
                search("snes")
                cdp.evaluate(
                    "document.getElementById('system-search').dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true, cancelable: true})); true"
                )
                cdp.wait_js("!document.getElementById('system-picker').open")
                cdp.wait_js(
                    "document.querySelector('#rows .card .system-plate').textContent.includes('Super Nintendo')"
                )
                self.assertTrue(cdp.evaluate("document.activeElement === document.querySelector('#rows .card .system-plate')"))
                self.assertFalse(cdp.evaluate("document.documentElement.classList.contains('modal-open')"))
                self.assertNotEqual(cdp.evaluate("getComputedStyle(document.body).position"), "fixed")
                self.assertEqual(cdp.evaluate("window.scrollY"), scroll_before)
                self.assertEqual(
                    cdp.evaluate("JSON.parse(localStorage.getItem('kw_recent_systems'))[0]"),
                    "snes",
                )
                self.assertEqual(
                    cdp.evaluate("document.querySelectorAll('#system-listbox [role=\"option\"]').length"),
                    0,
                )
                # Back gesture closes without selecting and restores focus/scroll.
                cdp.evaluate("document.body.style.paddingBottom = '0px'; window.scrollTo(0, 0); true")
                cdp.evaluate("document.querySelector('#rows .card .system-plate').click(); true")
                cdp.wait_js("document.getElementById('system-picker').open")
                cdp.evaluate("history.back(); true")
                cdp.wait_js("!document.getElementById('system-picker').open")
                cdp.wait_js("document.activeElement === document.querySelector('#rows .card .system-plate')")
                self.assertIn(
                    "Super Nintendo",
                    cdp.evaluate("document.querySelector('#rows .card .system-plate').textContent"),
                )
                # Escape closes without selecting.
                cdp.evaluate("document.querySelector('#rows .card .system-plate').click(); true")
                cdp.wait_js("document.getElementById('system-picker').open")
                cdp.evaluate(
                    "document.getElementById('system-picker').dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true, cancelable: true})); true"
                )
                cdp.wait_js("!document.getElementById('system-picker').open")
                cdp.assert_clean()

    def test_zip_preview_rows_remembered_purge_and_auto_upload(self):
        state = MockState()
        seed = (
            "try {"
            "localStorage.setItem('kw_choice_zip', 'gb');"
            "localStorage.setItem('kw_choice_7z', 'psx');"
            "localStorage.setItem('kw_choice_bin', 'nes');"
            "} catch (e) {}"
        )
        zip_data = _make_zip({"Game.nes": b"rom"})
        corrupt = b"not a zip file at all"
        with mock_server(state) as url:
            with chrome_browser(url, init_scripts=(seed,)) as cdp:
                cdp.wait_js("!document.getElementById('app').hidden")
                self.assertIsNone(cdp.evaluate("localStorage.getItem('kw_choice_zip')"))
                self.assertIsNone(cdp.evaluate("localStorage.getItem('kw_choice_7z')"))
                self.assertEqual(cdp.evaluate("localStorage.getItem('kw_choice_bin')"), "nes")
                self.add_file(cdp, "Game.zip", zip_data)
                self.wait_row_count(cdp, 1)
                self.wait_row_state(cdp, "listo")
                classify_body = state.classify_requests[0]
                self.assertIn("files", classify_body)
                self.assertEqual(classify_body["files"][0]["name"], "Game.zip")
                self.assertEqual(classify_body["files"][0]["entries"], ["Game.nes"])
                self.assertEqual(classify_body["files"][0]["total_entries"], 1)
                card = cdp.evaluate(
                    """(() => {
                        const card = document.querySelector('#rows .card');
                        return {
                            plate: card.querySelector('.system-plate').textContent,
                            status: card.querySelector('.row-state-text').textContent,
                            chip: card.querySelector('.row-chip').textContent,
                            reasons: card.querySelector('.row-reasons').textContent,
                        };
                    })()"""
                )
                self.assertIn("NES", card["plate"])
                self.assertIn("Se confirmará al subir", card["plate"])
                self.assertEqual(card["status"], "Listo para subir")
                self.assertEqual(card["chip"], "Automático")
                self.assertIn("Dentro hay .nes", card["reasons"])
                self.assertIsNone(cdp.evaluate("localStorage.getItem('kw_choice_zip')"))
                # Archive row opens picker with Automático selected and auto note.
                cdp.evaluate("document.querySelector('#rows .card .system-plate').click(); true")
                cdp.wait_js("document.getElementById('system-picker').open")
                archive_picker = cdp.evaluate(
                    """(() => {
                        const options = Array.from(document.querySelectorAll('#system-listbox [role="option"]'));
                        const auto = options.find((n) => n.dataset.value === 'auto');
                        return {
                            auto: Boolean(auto),
                            selected: auto?.getAttribute('aria-selected'),
                            noteHidden: document.getElementById('picker-auto-note').hidden,
                            note: document.getElementById('picker-auto-note').textContent,
                            suggestions: Array.from(document.querySelectorAll('.opt-group-label')).map((n) => n.textContent),
                        };
                    })()"""
                )
                self.assertTrue(archive_picker["auto"])
                self.assertEqual(archive_picker["selected"], "true")
                self.assertFalse(archive_picker["noteHidden"])
                self.assertIn("Automático", archive_picker["note"])
                self.assertIn("Sugeridos", archive_picker["suggestions"])
                cdp.evaluate("document.getElementById('picker-close').click(); true")
                cdp.wait_js("!document.getElementById('system-picker').open")
                # Upload auto row -> sends system=auto and lands saved.
                cdp.evaluate("document.getElementById('upload').click(); true")
                self.wait_row_state(cdp, "guardado")
                self.assertEqual(state.uploads[-1]["name"], "Game.zip")
                self.assertEqual(state.uploads[-1]["system"], "auto")
                self.assertFalse(state.uploads[-1]["overwrite"])
                self.assertIn(
                    "Guardado en NES",
                    cdp.evaluate("document.querySelector('#rows .card .row-state-text').textContent"),
                )
                self.assertIsNone(cdp.evaluate("localStorage.getItem('kw_choice_zip')"))
                # Corrupt zip: deterministic error -> elige-sistema, no auto upload.
                self.add_file(cdp, "Bad.zip", corrupt)
                self.wait_row_count(cdp, 2)
                self.wait_row_state(cdp, "elige-sistema", 1)
                corrupt_classify = state.classify_requests[-1]["files"][0]
                self.assertEqual(corrupt_classify.get("error"), "corrupt")
                corrupt_card = cdp.evaluate(
                    """(() => {
                        const card = document.querySelectorAll('#rows .card')[1];
                        return {
                            plate: card.querySelector('.system-plate').textContent,
                            status: card.querySelector('.row-state-text').textContent,
                            reasons: card.querySelector('.row-reasons').textContent,
                            hint: card.querySelector('.row-note')?.textContent || '',
                        };
                    })()"""
                )
                self.assertIn("Elegir sistema", corrupt_card["plate"])
                self.assertIn("Falta elegir el sistema", corrupt_card["status"])
                self.assertIn("El .zip está corrupto", corrupt_card["reasons"])
                self.assertIn("manualmente", corrupt_card["hint"])
                cdp.evaluate("document.querySelectorAll('#rows .card')[1].querySelector('.system-plate').click(); true")
                cdp.wait_js("document.getElementById('system-picker').open")
                self.assertFalse(
                    cdp.evaluate("Boolean(document.querySelector('#system-listbox [data-value=\"auto\"]'))")
                )
                cdp.evaluate(
                    """(() => {
                        const input = document.getElementById('system-search');
                        input.value = 'nes';
                        input.dispatchEvent(new Event('input', {bubbles: true}));
                        return true;
                    })()"""
                )
                cdp.evaluate(
                    "document.getElementById('system-search').dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true, cancelable: true})); true"
                )
                cdp.wait_js("!document.getElementById('system-picker').open")
                self.wait_row_state(cdp, "listo", 1)
                # .7z row: auto, hides generic owner suggestions, uses deferred reason.
                self.add_file(cdp, "Pack.7z", b"7z-data")
                self.wait_row_count(cdp, 3)
                self.wait_row_state(cdp, "listo", 2)
                seven = cdp.evaluate(
                    """(() => {
                        const card = document.querySelectorAll('#rows .card')[2];
                        return {
                            plate: card.querySelector('.system-plate').textContent,
                            reasons: card.querySelector('.row-reasons').textContent,
                        };
                    })()"""
                )
                self.assertIn("Automático", seven["plate"])
                self.assertIn("Se decide al subir", seven["plate"])
                self.assertIn("Los .7z se analizan en la consola al subir.", seven["reasons"])
                cdp.evaluate("document.querySelectorAll('#rows .card')[2].querySelector('.system-plate').click(); true")
                cdp.wait_js("document.getElementById('system-picker').open")
                self.assertNotIn(
                    "Sugeridos",
                    cdp.evaluate(
                        "Array.from(document.querySelectorAll('#system-listbox .opt-group-label')).map((n) => n.textContent)"
                    ),
                )
                self.assertTrue(
                    cdp.evaluate("Boolean(document.querySelector('#system-listbox [data-value=\"auto\"]'))")
                )
                cdp.evaluate("document.getElementById('picker-close').click(); true")
                cdp.wait_js("!document.getElementById('system-picker').open")
                # Remembered ambiguous non-archive .bin applies remembered NES.
                self.add_file(cdp, "Mystery.bin", b"bin-data")
                self.wait_row_count(cdp, 4)
                self.wait_row_state(cdp, "listo", 3)
                remembered = cdp.evaluate(
                    """(() => {
                        const card = document.querySelectorAll('#rows .card')[3];
                        return {
                            plate: card.querySelector('.system-plate').textContent,
                            note: card.querySelector('.row-note')?.textContent || '',
                        };
                    })()"""
                )
                self.assertIn("NES", remembered["plate"])
                self.assertIn("Tu elección anterior", remembered["note"])
                # Manual concrete pick on a zip is not remembered for the extension.
                cdp.evaluate("document.querySelector('#rows .card .system-plate').click(); true")
                cdp.evaluate("document.getElementById('search-clear').click(); true")
                cdp.evaluate(
                    """(() => {
                        const input = document.getElementById('system-search');
                        input.value = 'gb';
                        input.dispatchEvent(new Event('input', {bubbles: true}));
                        return true;
                    })()"""
                )
                cdp.evaluate(
                    "document.getElementById('system-search').dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true, cancelable: true})); true"
                )
                cdp.wait_js("!document.getElementById('system-picker').open")
                self.assertIsNone(cdp.evaluate("localStorage.getItem('kw_choice_zip')"))
                cdp.assert_clean()

    def test_linked_row_propagation_and_upload_422_409_move_conflict(self):
        state = MockState()

        def classify_hook(items, mock_state):
            results = []
            for item in items:
                name = item.get("name", "")
                if name.endswith(".cue") or name == "Link.bin":
                    results.append(
                        _decision(name, None, "unknown", "classify.unknown_extension",
                                  {"ext": name.rsplit(".", 1)[-1]}, "No se reconoce.", [])
                    )
                else:
                    results.append(default_classify_item(item, mock_state))
            return results

        state.classify_hook = classify_hook

        def upload_func(name, system, overwrite, mock_state, raw):
            if name == "Pack.7z" and system == "auto":
                return (
                    422,
                    {
                        "error": "El .7z lo aceptan 6 sistemas.",
                        "params": {},
                        "unknown": True,
                        "candidates": ["nes", "snes"],
                    },
                )
            return None

        state.upload_func = upload_func
        state.move_conflicts = {"psx"}
        with mock_server(state) as url:
            with chrome_browser(url) as cdp:
                cdp.wait_js("!document.getElementById('app').hidden")
                # Conflict -> Replace -> 201 overwrite=1.
                state.conflict_names = {"Game.nes"}
                self.add_file(cdp, "Game.nes")
                self.wait_row_count(cdp, 1)
                self.wait_row_state(cdp, "listo")
                cdp.evaluate("document.getElementById('upload').click(); true")
                self.wait_row_state(cdp, "conflicto")
                conflict = cdp.evaluate(
                    """(() => {
                        const card = document.querySelector('#rows .card');
                        return {
                            status: card.querySelector('.row-state-text').textContent,
                            hint: card.querySelector('.row-reasons').textContent,
                            replace: !card.querySelector('[data-action="replace"]').hidden,
                            skip: !card.querySelector('[data-action="skip"]').hidden,
                            retry: !card.querySelector('[data-action="retry"]').hidden,
                        };
                    })()"""
                )
                self.assertIn("Ya existe un archivo con este nombre en NES", conflict["status"])
                self.assertIn("Reemplazar lo sobrescribe", conflict["hint"])
                self.assertTrue(conflict["replace"])
                self.assertTrue(conflict["skip"])
                self.assertFalse(conflict["retry"])
                cdp.evaluate("document.querySelector('#rows .card [data-action=\"replace\"]').click(); true")
                self.wait_row_state(cdp, "guardado")
                self.assertTrue(state.uploads[-1]["overwrite"])
                self.assertEqual(state.uploads[-1]["system"], "nes")
                # 422 on auto archive -> elige-sistema; choose system and re-upload explicit.
                self.add_file(cdp, "Pack.7z", b"7z")
                self.wait_row_count(cdp, 2)
                self.wait_row_state(cdp, "listo", 1)
                cdp.evaluate("document.getElementById('upload').click(); true")
                self.wait_row_state(cdp, "elige-sistema", 1)
                self.assertEqual(state.uploads[-1]["name"], "Pack.7z")
                self.assertEqual(state.uploads[-1]["system"], "auto")
                pack_card = cdp.evaluate(
                    """(() => {
                        const card = document.querySelectorAll('#rows .card')[1];
                        return {
                            status: card.querySelector('.row-state-text').textContent,
                            reasons: card.querySelector('.row-reasons').textContent,
                            note: card.querySelector('.row-note')?.textContent || '',
                        };
                    })()"""
                )
                self.assertIn("Falta elegir el sistema", pack_card["status"])
                self.assertIn("El .7z lo aceptan 6 sistemas.", pack_card["reasons"])
                self.assertIn("Elige uno y vuelve a subir", pack_card["note"])
                cdp.evaluate("document.querySelectorAll('#rows .card')[1].querySelector('.system-plate').click(); true")
                cdp.wait_js("document.getElementById('system-picker').open")
                pack_suggestions = cdp.evaluate(
                    """(() => {
                        const groups = Array.from(document.querySelectorAll('#system-listbox .opt-group'));
                        const suggested = groups.find((group) => (
                            group.querySelector('.opt-group-label')?.textContent.includes('Sugeridos')
                        ));
                        return {
                            labels: groups.map((group) => group.querySelector('.opt-group-label')?.textContent || ''),
                            suggested: suggested
                                ? Array.from(suggested.querySelectorAll('[role="option"]')).map((node) => node.dataset.value)
                                : [],
                        };
                    })()"""
                )
                self.assertIn("Sugeridos", pack_suggestions["labels"])
                self.assertEqual(pack_suggestions["suggested"], ["nes", "snes"])
                cdp.evaluate(
                    """(() => {
                        const input = document.getElementById('system-search');
                        input.value = 'nes';
                        input.dispatchEvent(new Event('input', {bubbles: true}));
                        return true;
                    })()"""
                )
                cdp.evaluate(
                    "document.getElementById('system-search').dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true, cancelable: true})); true"
                )
                cdp.wait_js("!document.getElementById('system-picker').open")
                self.wait_row_state(cdp, "listo", 1)
                cdp.evaluate("document.querySelectorAll('#rows .card')[1].querySelector('.system-plate').click(); true")
                cdp.wait_js("document.getElementById('system-picker').open")
                cdp.evaluate("document.getElementById('picker-close').click(); true")
                cdp.wait_js("!document.getElementById('system-picker').open")
                cdp.evaluate("document.getElementById('upload').click(); true")
                self.wait_row_state(cdp, "guardado", 1)
                self.assertEqual(state.uploads[-1]["system"], "nes")
                # Move after placement: success, then 409 -> error-mover without retry same target.
                cdp.evaluate("document.querySelector('#rows .card .system-plate').click(); true")
                cdp.wait_js("document.getElementById('system-picker').open")
                cdp.evaluate(
                    """(() => {
                        const input = document.getElementById('system-search');
                        input.value = 'snes';
                        input.dispatchEvent(new Event('input', {bubbles: true}));
                        return true;
                    })()"""
                )
                cdp.evaluate(
                    "document.getElementById('system-search').dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true, cancelable: true})); true"
                )
                cdp.wait_js("!document.getElementById('system-picker').open")
                self.wait_row_state(cdp, "guardado")
                self.assertIn("Super Nintendo", cdp.evaluate("document.querySelector('#rows .card .system-plate').textContent"))
                cdp.evaluate("document.querySelector('#rows .card .system-plate').click(); true")
                cdp.wait_js("document.getElementById('system-picker').open")
                cdp.evaluate(
                    """(() => {
                        const input = document.getElementById('system-search');
                        input.value = 'psx';
                        input.dispatchEvent(new Event('input', {bubbles: true}));
                        return true;
                    })()"""
                )
                cdp.evaluate(
                    "document.getElementById('system-search').dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true, cancelable: true})); true"
                )
                cdp.wait_js("!document.getElementById('system-picker').open")
                self.wait_row_state(cdp, "error-mover")
                move_error = cdp.evaluate(
                    """(() => {
                        const card = document.querySelector('#rows .card');
                        return {
                            status: card.querySelector('.row-state-text').textContent,
                            retry: !card.querySelector('[data-action="retry-move"]').hidden,
                            reasons: card.querySelector('.row-reasons').textContent,
                            plate: card.querySelector('.system-plate').textContent,
                        };
                    })()"""
                )
                self.assertIn("No se pudo mover a PlayStation", move_error["status"])
                self.assertIn("Sigue en Super Nintendo", move_error["status"])
                self.assertFalse(move_error["retry"])
                self.assertIn("Elige otro sistema", move_error["reasons"])
                self.assertIn("Super Nintendo", move_error["plate"])
                # Choosing another system starts a new move.
                cdp.evaluate("document.querySelector('#rows .card .system-plate').click(); true")
                cdp.wait_js("document.getElementById('system-picker').open")
                cdp.evaluate(
                    """(() => {
                        const input = document.getElementById('system-search');
                        input.value = 'gb';
                        input.dispatchEvent(new Event('input', {bubbles: true}));
                        return true;
                    })()"""
                )
                cdp.evaluate(
                    "document.getElementById('system-search').dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true, cancelable: true})); true"
                )
                cdp.wait_js("!document.getElementById('system-picker').open")
                self.wait_row_state(cdp, "guardado")
                self.assertIn("Game Boy", cdp.evaluate("document.querySelector('#rows .card .system-plate').textContent"))
                # Linked cue/bin propagation from a manual pick.
                self.add_file(cdp, "Link.cue")
                self.add_file(cdp, "Link.bin")
                self.wait_row_count(cdp, 4)
                self.wait_row_state(cdp, "elige-sistema", 2)
                self.wait_row_state(cdp, "elige-sistema", 3)
                cdp.evaluate("document.querySelectorAll('#rows .card')[2].querySelector('.system-plate').click(); true")
                cdp.wait_js("document.getElementById('system-picker').open")
                cdp.evaluate(
                    """(() => {
                        const input = document.getElementById('system-search');
                        input.value = 'snes';
                        input.dispatchEvent(new Event('input', {bubbles: true}));
                        return true;
                    })()"""
                )
                cdp.evaluate(
                    "document.getElementById('system-search').dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true, cancelable: true})); true"
                )
                cdp.wait_js("!document.getElementById('system-picker').open")
                self.wait_row_state(cdp, "listo", 2)
                self.wait_row_state(cdp, "listo", 3)
                self.assertIn(
                    "Super Nintendo",
                    cdp.evaluate("document.querySelectorAll('#rows .card')[3].querySelector('.system-plate').textContent"),
                )
                self.assertIsNone(cdp.evaluate("localStorage.getItem('kw_choice_bin')"))
                cdp.assert_clean(allow_network=True)

    def test_settings_live_language_theme_pin_and_read_only_server(self):
        state = MockState()
        with mock_server(state) as url:
            with chrome_browser(url) as cdp:
                cdp.wait_js("!document.getElementById('app').hidden")
                self.add_file(cdp, "Game.nes")
                self.wait_row_count(cdp, 1)
                self.wait_row_state(cdp, "listo")
                cdp.evaluate("window.__noReload = 777; true")
                cdp.evaluate("document.getElementById('open-settings').click(); true")
                cdp.wait_js("document.getElementById('settings-dialog').open")
                initial = cdp.evaluate(
                    """(() => {
                        const dialog = document.getElementById('settings-dialog');
                        return {
                            heading: document.getElementById('settings-title').textContent,
                            themeChoices: dialog.querySelectorAll('input[name="settings-theme"]').length,
                            browserChoices: dialog.querySelectorAll('input[name="browser-lang"]').length,
                            consoleChoices: dialog.querySelectorAll('input[name="console-lang"]').length,
                            portInputs: dialog.querySelectorAll('input[name="port"], #port').length,
                            port: document.getElementById('server-port').textContent,
                            version: document.getElementById('server-version').textContent,
                            sessionHidden: document.getElementById('settings-session').hidden,
                            offWarningVisible: !document.getElementById('pin-off-warning').hidden,
                            selectCount: dialog.querySelectorAll('select').length,
                            sectionTitles: Array.from(dialog.querySelectorAll('.settings-section h3')).map((n) => n.textContent),
                        };
                    })()"""
                )
                self.assertEqual(initial["heading"], "Ajustes")
                self.assertEqual(initial["themeChoices"], 6)
                self.assertEqual(initial["browserChoices"], 6)
                self.assertEqual(initial["consoleChoices"], 6)
                self.assertEqual(initial["portInputs"], 0)
                self.assertEqual(initial["port"], "8080")
                self.assertIn("2.0.0", initial["version"])
                self.assertTrue(initial["sessionHidden"])
                self.assertTrue(initial["offWarningVisible"])
                self.assertEqual(initial["selectCount"], 0)
                self.assertEqual(
                    initial["sectionTitles"],
                    ["Idioma", "Tema", "Seguridad", "Servidor", "Sesión"],
                )
                # Browser language switches live and preserves rows without reload/config write.
                cdp.evaluate(
                    "document.querySelector('#settings-dialog input[name=\"browser-lang\"][value=\"en\"]').click(); true"
                )
                cdp.wait_js("document.documentElement.lang === 'en'")
                cdp.wait_js("document.getElementById('settings-title').textContent === 'Settings'")
                self.assertEqual(state.config_posts, [])
                self.assertIn("kw_lang=en", cdp.evaluate("document.cookie"))
                self.assertEqual(cdp.evaluate("window.__noReload"), 777)
                self.assertEqual(cdp.evaluate("document.querySelectorAll('#rows .card').length"), 1)
                self.assertEqual(
                    cdp.evaluate("document.querySelector('#rows .card .row-state-text').textContent"),
                    "Ready to upload",
                )
                cdp.evaluate(
                    "document.querySelector('#settings-dialog input[name=\"browser-lang\"][value=\"es\"]').click(); true"
                )
                cdp.wait_js("document.documentElement.lang === 'es'")
                cdp.wait_js("document.getElementById('settings-title').textContent === 'Ajustes'")
                self.assertEqual(state.config_posts, [])
                # Theme switch applies immediately, updates meta, posts config.
                cdp.evaluate(
                    "document.querySelector('#settings-dialog input[name=\"settings-theme\"][value=\"matrix\"]').click(); true"
                )
                cdp.wait_js("document.documentElement.dataset.theme === 'matrix'")
                cdp.wait_js(
                    "document.getElementById('meta-theme-color').content.toLowerCase() === '#000804'"
                )
                self.assertEqual(state.config_posts[-1], {"theme": "matrix"})
                self.assertEqual(state.config["theme"], "matrix")
                self.assertTrue(
                    cdp.evaluate(
                        "document.querySelector('#settings-dialog input[name=\"settings-theme\"][value=\"matrix\"]').checked"
                    )
                )
                self.assertEqual(cdp.evaluate("window.__noReload"), 777)
                self.assertEqual(cdp.evaluate("document.querySelectorAll('#rows .card').length"), 1)
                # Console language writes config.json but does not change browser language.
                cdp.evaluate(
                    "document.querySelector('#settings-dialog input[name=\"console-lang\"][value=\"en\"]').click(); true"
                )
                cdp.wait_js(
                    "document.getElementById('settings-status').textContent.length > 0"
                )
                self.assertEqual(state.config["language"], "en")
                self.assertEqual(cdp.evaluate("document.documentElement.lang"), "es")
                # Switch this browser to English again for the rest of the flow.
                cdp.evaluate(
                    "document.querySelector('#settings-dialog input[name=\"browser-lang\"][value=\"en\"]').click(); true"
                )
                cdp.wait_js("document.documentElement.lang === 'en'")
                # PIN toggle asks for inline confirmation before saving.
                cdp.evaluate("document.getElementById('pin-toggle').click(); true")
                cdp.wait_js("!document.getElementById('pin-confirm').hidden")
                self.assertIn("PIN", cdp.evaluate("document.getElementById('pin-confirm-text').textContent"))
                cdp.evaluate("document.getElementById('pin-confirm-no').click(); true")
                cdp.wait_js("document.getElementById('pin-confirm').hidden")
                self.assertFalse(cdp.evaluate("document.getElementById('pin-toggle').checked"))
                self.assertFalse(
                    any("pin_enabled" in payload for payload in state.config_posts)
                )
                cdp.evaluate("document.getElementById('pin-toggle').click(); true")
                cdp.wait_js("!document.getElementById('pin-confirm').hidden")
                cdp.evaluate("document.getElementById('pin-confirm-yes').click(); true")
                cdp.wait_js("document.getElementById('pin-toggle').checked")
                self.assertTrue(
                    any(payload.get("pin_enabled") is True for payload in state.config_posts)
                )
                self.assertEqual(state.config["pin_enabled"], True)
                self.assertTrue(cdp.evaluate("document.getElementById('settings-session').hidden"))
                self.assertFalse(cdp.evaluate("document.getElementById('pin-next-note').hidden"))
                # Refresh list button works and reports status.
                cdp.evaluate("document.getElementById('refresh-list').click(); true")
                cdp.wait_js("document.getElementById('refresh-status').textContent.includes('Game list updated')")
                self.assertGreaterEqual(state.refresh_requests, 1)
                cdp.evaluate("document.getElementById('settings-done').click(); true")
                cdp.wait_js("!document.getElementById('settings-dialog').open")
                self.assertEqual(cdp.evaluate("window.__noReload"), 777)
                cdp.assert_clean()

    def test_offline_boot_retry_and_mid_session_banner(self):
        state = MockState(offline=True)
        with mock_server(state) as url:
            with chrome_browser(url) as cdp:
                cdp.wait_js("!document.getElementById('offline-view').hidden")
                offline = cdp.evaluate(
                    """(() => {
                        const view = document.getElementById('offline-view');
                        return {
                            appHidden: document.getElementById('app').hidden,
                            authHidden: document.getElementById('auth-view').hidden,
                            title: view.querySelector('.offline-title').textContent,
                            body: view.textContent,
                            retry: document.getElementById('offline-retry').textContent,
                            langButtons: view.querySelectorAll('[data-lang-choice]').length,
                            themeButton: document.getElementById('offline-theme').textContent,
                        };
                    })()"""
                )
                self.assertTrue(offline["appHidden"])
                self.assertTrue(offline["authHidden"])
                self.assertIn("Sin conexión con la consola", offline["title"])
                self.assertIn("Tools → KNULLI WebDrop", offline["body"])
                self.assertEqual(offline["retry"], "Reintentar")
                self.assertEqual(offline["langButtons"], 6)
                self.assertIn("Cyberpunk", offline["themeButton"])
                # Offline keeps language/theme controls available.
                cdp.evaluate("document.querySelector('#offline-view [data-lang-choice=\"en\"]').click(); true")
                cdp.wait_js("document.documentElement.lang === 'en'")
                self.assertEqual(
                    cdp.evaluate("document.querySelector('.offline-title').textContent"),
                    "Can't reach the console",
                )
                cdp.evaluate("document.getElementById('offline-theme').click(); true")
                cdp.wait_js("document.getElementById('theme-dialog').open")
                self.assertEqual(
                    cdp.evaluate("document.querySelectorAll('#theme-dialog [data-theme-choice]').length"),
                    6,
                )
                cdp.evaluate(
                    "document.querySelector('#theme-dialog input[name=\"theme-choice\"][value=\"matrix\"]').click(); true"
                )
                cdp.wait_js("document.documentElement.dataset.theme === 'matrix'")
                cdp.evaluate("document.getElementById('theme-dialog-close').click(); true")
                cdp.wait_js("!document.getElementById('theme-dialog').open")
                # Return to Spanish before testing the app/banner copy.
                cdp.evaluate("document.querySelector('#offline-view [data-lang-choice=\"es\"]').click(); true")
                cdp.wait_js("document.documentElement.lang === 'es'")
                # Retry succeeds once server/API is back.
                state.offline = False
                cdp.evaluate("document.getElementById('offline-retry').click(); true")
                cdp.wait_js("!document.getElementById('app').hidden")
                self.assertTrue(cdp.evaluate("document.getElementById('offline-view').hidden"))
                # Mid-session offline: upload fails, banner shown, rows preserved.
                self.add_file(cdp, "Game.nes")
                self.wait_row_count(cdp, 1)
                self.wait_row_state(cdp, "listo")
                state.offline = True
                cdp.evaluate("document.getElementById('upload').click(); true")
                cdp.wait_js("!document.getElementById('connection-banner').hidden")
                self.wait_row_state(cdp, "error")
                offline_row = cdp.evaluate(
                    """(() => {
                        const card = document.querySelector('#rows .card');
                        return {
                            status: card.querySelector('.row-state-text').textContent,
                            error: card.querySelector('.row-reasons').textContent,
                            cards: document.querySelectorAll('#rows .card').length,
                            uploadDisabled: document.getElementById('upload').disabled,
                            settingsDisabled: document.getElementById('open-settings').disabled,
                            bannerTitle: document.querySelector('#connection-banner .banner-title').textContent,
                        };
                    })()"""
                )
                self.assertEqual(offline_row["status"], "No se pudo subir")
                self.assertIn("Subida interrumpida", offline_row["error"])
                self.assertEqual(offline_row["cards"], 1)
                self.assertTrue(offline_row["uploadDisabled"])
                self.assertTrue(offline_row["settingsDisabled"])
                self.assertIn("Se perdió la conexión con la consola", offline_row["bannerTitle"])
                # Retry restores connection without auto-resuming uploads.
                state.offline = False
                cdp.evaluate("document.getElementById('banner-retry').click(); true")
                cdp.wait_js("document.getElementById('connection-banner').hidden")
                self.wait_row_state(cdp, "error")
                cdp.evaluate("document.querySelector('#rows .card [data-action=\"retry\"]').click(); true")
                self.wait_row_state(cdp, "guardado")
                self.assertEqual(state.uploads[-1]["name"], "Game.nes")
                cdp.assert_clean(allow_network=True)

    def test_retry_reuses_preview_cache_and_oversized_item_falls_back_name_only(self):
        state = MockState()
        zip_data = _make_zip({"Game.nes": b"rom"})
        big_entries = {
            f"LongName_{index:04d}_XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX.nes": b""
            for index in range(5000)
        }
        big_zip = _make_zip(big_entries)
        with mock_server(state) as url:
            with chrome_browser(url) as cdp:
                cdp.wait_js("!document.getElementById('app').hidden")
                cdp.evaluate(
                    """(() => {
                        window.__inspectCalls = 0;
                        const original = window.KWZip.inspect;
                        window.KWZip.inspect = function (...args) {
                            window.__inspectCalls += 1;
                            return original.apply(this, args);
                        };
                        return true;
                    })()"""
                )
                state.classify_fail_next = True
                self.add_file(cdp, "Game.zip", zip_data)
                self.wait_row_count(cdp, 1)
                self.wait_row_state(cdp, "error")
                self.assertEqual(cdp.evaluate("window.__inspectCalls"), 1)
                self.assertEqual(
                    cdp.evaluate("document.querySelector('#rows .card .row-state-text').textContent"),
                    "No se pudo comprobar",
                )
                cdp.evaluate("document.querySelector('#rows .card [data-action=\"retry\"]').click(); true")
                self.wait_row_state(cdp, "listo")
                self.assertEqual(cdp.evaluate("window.__inspectCalls"), 1)
                self.assertEqual(len(state.classify_requests), 2)
                self.assertEqual(state.classify_requests[-1]["files"][0]["entries"], ["Game.nes"])
                # A single oversized entry list is sent name-only (auto upload still works).
                self.add_file(cdp, "Big.zip", big_zip)
                self.wait_row_count(cdp, 2)
                self.wait_row_state(cdp, "listo", 1)
                last_item = state.classify_requests[-1]["files"][0]
                self.assertEqual(last_item, {"name": "Big.zip"})
                self.assertIn(
                    "No se pudo leer el índice del ZIP",
                    cdp.evaluate("document.querySelectorAll('#rows .card')[1].querySelector('.row-note').textContent"),
                )
                cdp.assert_clean(allow_network=True)

    def test_refresh_list_posts_json_contract(self):
        state = MockState()
        with mock_server(state) as url:
            with chrome_browser(url) as cdp:
                cdp.wait_js("!document.getElementById('app').hidden")
                cdp.evaluate("document.getElementById('open-settings').click(); true")
                cdp.wait_js("document.getElementById('settings-dialog').open")
                cdp.evaluate("document.getElementById('refresh-list').click(); true")
                cdp.wait_js("document.getElementById('refresh-status').textContent.includes('Lista de juegos actualizada')")
                self.assertGreaterEqual(state.refresh_requests, 1)
                self.assertEqual(state.refresh_bodies[-1], {})
                self.assertTrue(state.refresh_content_types[-1].startswith("application/json"))
                cdp.assert_clean()

    def test_mid_session_offline_fails_pending_work_and_blocks_add_until_reconnect(self):
        state = MockState()
        zip_data = _make_zip({"Held.nes": b"rom"})
        with mock_server(state) as url:
            with chrome_browser(url) as cdp:
                cdp.wait_js("!document.getElementById('app').hidden")
                cdp.evaluate(
                    """(() => {
                        window.__inspectCalls = 0;
                        window.__pendingInspect = [];
                        window.KWZip.inspect = function () {
                            window.__inspectCalls += 1;
                            if (window.__inspectCalls <= 2) {
                                return new Promise((resolve) => { window.__pendingInspect.push(resolve); });
                            }
                            return Promise.resolve({ok: true, entries: ["Held.nes"], totalEntries: 1});
                        };
                        return true;
                    })()"""
                )
                self.add_file(cdp, "Held1.zip", zip_data)
                self.add_file(cdp, "Held2.zip", zip_data)
                self.add_file(cdp, "Held3.zip", zip_data)
                self.wait_row_count(cdp, 3)
                cdp.wait_js("window.__inspectCalls === 2")
                cdp.evaluate("document.getElementById('open-settings').click(); true")
                cdp.wait_js("document.getElementById('settings-dialog').open")
                state.offline = True
                cdp.evaluate(
                    "document.querySelector('#settings-dialog input[name=\"settings-theme\"][value=\"matrix\"]').click(); true"
                )
                cdp.wait_js("!document.getElementById('connection-banner').hidden")
                cdp.wait_js(
                    "Array.from(document.querySelectorAll('#rows .card')).every((card) => card.dataset.state === 'error')"
                )
                offline = cdp.evaluate(
                    """(() => {
                        const cards = Array.from(document.querySelectorAll('#rows .card'));
                        return {
                            states: cards.map((card) => card.dataset.state),
                            statuses: cards.map((card) => card.querySelector('.row-state-text').textContent),
                            reasons: cards.map((card) => card.querySelector('.row-reasons').textContent),
                            retries: cards.map((card) => !card.querySelector('[data-action="retry"]').hidden),
                            chooseDisabled: document.getElementById('choose-files').disabled,
                            uploadDisabled: document.getElementById('upload').disabled,
                            clearDisabled: document.getElementById('clear-tray').disabled,
                        };
                    })()"""
                )
                self.assertEqual(offline["states"], ["error", "error", "error"])
                for status, reason, retry in zip(offline["statuses"], offline["reasons"], offline["retries"]):
                    self.assertEqual(status, "No se pudo comprobar")
                    self.assertIn("Comprueba la conexión", reason)
                    self.assertTrue(retry)
                self.assertTrue(offline["chooseDisabled"])
                self.assertTrue(offline["uploadDisabled"])
                self.assertTrue(offline["clearDisabled"])
                # In-flight previews finishing after the network loss must not re-enter classify.
                cdp.evaluate(
                    """(() => {
                        const resolvers = window.__pendingInspect || [];
                        window.__pendingInspect = [];
                        for (const resolve of resolvers) {
                            resolve({ok: true, entries: ["Held.nes"], totalEntries: 1});
                        }
                        return true;
                    })()"""
                )
                time.sleep(0.15)
                self.assertEqual(state.classify_requests, [])
                self.assertEqual(
                    cdp.evaluate("Array.from(document.querySelectorAll('#rows .card')).map((card) => card.dataset.state)"),
                    ["error", "error", "error"],
                )
                # Adding files while offline is rejected through every entry point.
                cdp.evaluate(
                    """(() => {
                        window.__pickerClicks = 0;
                        const input = document.getElementById('file-input');
                        input.click = () => { window.__pickerClicks += 1; };
                        const transfer = new DataTransfer();
                        transfer.items.add(new File(["x"], "Offline.nes", {type: "application/octet-stream"}));
                        input.files = transfer.files;
                        input.dispatchEvent(new Event("change", {bubbles: true}));
                        document.getElementById('bay').click();
                        document.getElementById('choose-files').click();
                        const drop = new Event("drop", {bubbles: true, cancelable: true});
                        const dropTransfer = new DataTransfer();
                        dropTransfer.items.add(new File(["x"], "Dropped.nes", {type: "application/octet-stream"}));
                        Object.defineProperty(drop, "dataTransfer", {value: dropTransfer});
                        document.getElementById('bay').dispatchEvent(drop);
                        return true;
                    })()"""
                )
                self.assertEqual(cdp.evaluate("document.querySelectorAll('#rows .card').length"), 3)
                self.assertEqual(cdp.evaluate("window.__pickerClicks"), 0)
                # Reconnect restores controls and the retry closure re-parses and classifies.
                state.offline = False
                cdp.evaluate("document.getElementById('banner-retry').click(); true")
                cdp.wait_js("document.getElementById('connection-banner').hidden")
                cdp.wait_js("!document.getElementById('choose-files').disabled")
                cdp.evaluate("document.querySelector('#rows .card [data-action=\"retry\"]').click(); true")
                self.wait_row_state(cdp, "listo", 0)
                self.assertEqual(cdp.evaluate("window.__inspectCalls"), 3)
                self.assertEqual(len(state.classify_requests), 1)
                self.assertEqual(state.classify_requests[-1]["files"][0].get("entries"), ["Held.nes"])
                self.assertTrue(cdp.evaluate("!document.getElementById('upload').disabled"))
                self.assertTrue(cdp.evaluate("!document.getElementById('clear-tray').disabled"))
                self.add_file(cdp, "After.nes")
                self.wait_row_count(cdp, 4)
                self.wait_row_state(cdp, "listo", 3)
                cdp.assert_clean(allow_network=True)

    def test_placed_linked_companions_move_sequentially_and_move_companion(self):
        state = MockState()
        move_log: list[dict] = []
        active_moves = {"now": 0, "max": 0}
        lock = threading.Lock()

        def classify_hook(items, mock_state):
            results = []
            for item in items:
                name = item.get("name", "")
                if name.endswith(".cue") and name in ("Auto.cue", "Manual.cue"):
                    results.append(
                        _decision(name, "snes", "certain", "classify.single_owner",
                                  {"system": "Super Nintendo", "ext": "cue"},
                                  "Solo Super Nintendo acepta .cue.", ["snes"])
                    )
                elif name.endswith(".bin") and name in ("Auto.bin", "Manual.bin"):
                    results.append(
                        _decision(name, "psx", "certain", "classify.single_owner",
                                  {"system": "PlayStation", "ext": "bin"},
                                  "Solo PlayStation acepta .bin.", ["psx"])
                    )
                else:
                    results.append(default_classify_item(item, mock_state))
            return results

        state.classify_hook = classify_hook

        def move_func(payload, mock_state):
            with lock:
                active_moves["now"] += 1
                active_moves["max"] = max(active_moves["max"], active_moves["now"])
                move_log.append({
                    "name": payload.get("name"),
                    "from": payload.get("from"),
                    "to": payload.get("to"),
                })
            time.sleep(0.15)
            with lock:
                active_moves["now"] -= 1
            return None

        state.move_func = move_func
        with mock_server(state) as url:
            with chrome_browser(url) as cdp:
                cdp.wait_js("!document.getElementById('app').hidden")
                for name in ("Auto.cue", "Auto.bin", "Manual.cue", "Manual.bin"):
                    self.add_file(cdp, name, b"data")
                self.wait_row_count(cdp, 4)
                cdp.wait_js(
                    "Array.from(document.querySelectorAll('#rows .card')).every((card) => card.dataset.state === 'listo')"
                )
                cdp.evaluate("document.getElementById('upload').click(); true")
                cdp.wait_js(
                    "Array.from(document.querySelectorAll('#rows .card')).every((card) => card.dataset.state === 'guardado')"
                )
                plates = cdp.evaluate(
                    "Array.from(document.querySelectorAll('#rows .card .system-plate')).map((node) => node.textContent)"
                )
                self.assertIn("Super Nintendo", plates[0])
                self.assertIn("PlayStation", plates[1])
                self.assertIn("Super Nintendo", plates[2])
                self.assertIn("PlayStation", plates[3])
                # Moving the cue moves its placed bin companion sequentially.
                cdp.evaluate("document.querySelectorAll('#rows .card')[0].querySelector('.system-plate').click(); true")
                cdp.wait_js("document.getElementById('system-picker').open")
                cdp.evaluate(
                    """(() => {
                        const input = document.getElementById('system-search');
                        input.value = 'gb';
                        input.dispatchEvent(new Event('input', {bubbles: true}));
                        return true;
                    })()"""
                )
                cdp.evaluate(
                    "document.getElementById('system-search').dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true, cancelable: true})); true"
                )
                cdp.wait_js("!document.getElementById('system-picker').open")
                cdp.wait_js(
                    """(() => {
                        const cards = Array.from(document.querySelectorAll('#rows .card')).slice(0, 2);
                        return cards.every((card) => card.dataset.state === 'guardado'
                            && card.querySelector('.system-plate').textContent.includes('Game Boy'));
                    })()"""
                )
                self.assertEqual(
                    [(item["name"], item["from"], item["to"]) for item in move_log],
                    [("Auto.cue", "snes", "gb"), ("Auto.bin", "psx", "gb")],
                )
                self.assertEqual(active_moves["max"], 1)
                # "Mover también" on Manual.cue moves Manual.bin to the cue's system.
                companion_ui = cdp.evaluate(
                    """(() => {
                        const card = document.querySelectorAll('#rows .card')[2];
                        const button = card.querySelector('[data-action="move-companion"]');
                        return {
                            hidden: button.hidden,
                            text: button.textContent,
                            note: card.querySelector('.row-note').textContent,
                        };
                    })()"""
                )
                self.assertFalse(companion_ui["hidden"])
                self.assertEqual(companion_ui["text"], "Mover también")
                self.assertIn("PlayStation", companion_ui["note"])
                cdp.evaluate(
                    "document.querySelectorAll('#rows .card')[2].querySelector('[data-action=\"move-companion\"]').click(); true"
                )
                cdp.wait_js(
                    """(() => {
                        const cards = document.querySelectorAll('#rows .card');
                        return cards[2].dataset.state === 'guardado'
                            && cards[3].dataset.state === 'guardado'
                            && cards[2].querySelector('.system-plate').textContent.includes('Super Nintendo')
                            && cards[3].querySelector('.system-plate').textContent.includes('Super Nintendo');
                    })()"""
                )
                self.assertEqual(
                    [(item["name"], item["from"], item["to"]) for item in move_log][-1],
                    ("Manual.bin", "psx", "snes"),
                )
                self.assertEqual(len(move_log), 3)
                self.assertEqual(active_moves["max"], 1)
                cdp.assert_clean()

    def test_many_systems_picker_bounded_and_fast(self):
        systems = list(DEFAULT_SYSTEMS)
        for index in range(1, 178):
            systems.append(
                {
                    "id": f"sys{index:03d}",
                    "name": f"System {index:03d}",
                    "extensions": [f"x{index:03d}"],
                }
            )
        state = MockState(systems=systems)
        with mock_server(state) as url:
            with chrome_browser(url) as cdp:
                cdp.wait_js("!document.getElementById('app').hidden")
                self.assertEqual(cdp.evaluate("document.querySelectorAll('select').length"), 0)
                self.add_file(cdp, "Game.nes")
                self.wait_row_count(cdp, 1)
                self.wait_row_state(cdp, "listo")
                started = time.monotonic()
                cdp.evaluate("document.querySelector('#rows .card .system-plate').click(); true")
                cdp.wait_js("document.getElementById('system-picker').open")
                count = cdp.evaluate(
                    "document.querySelectorAll('#system-listbox [role=\"option\"]').length"
                )
                self.assertEqual(count, len(systems))
                unique = cdp.evaluate(
                    "new Set(Array.from(document.querySelectorAll('#system-listbox [role=\"option\"]')).map((n) => n.dataset.value)).size"
                )
                self.assertEqual(unique, len(systems))
                self.assertLess(time.monotonic() - started, 3.0)
                filtered = cdp.evaluate(
                    """(() => {
                        const start = performance.now();
                        const input = document.getElementById('system-search');
                        input.value = 'system 17';
                        input.dispatchEvent(new Event('input', {bubbles: true}));
                        const count = document.querySelectorAll('#system-listbox [role="option"]').length;
                        return {count, elapsed: performance.now() - start};
                    })()"""
                )
                self.assertGreater(filtered["count"], 0)
                self.assertLess(filtered["count"], 20)
                self.assertLess(filtered["elapsed"], 500)
                self.assertEqual(cdp.evaluate("document.querySelectorAll('select').length"), 0)
                cdp.evaluate("document.getElementById('picker-close').click(); true")
                cdp.wait_js("!document.getElementById('system-picker').open")
                self.assertEqual(
                    cdp.evaluate("document.querySelectorAll('#system-listbox [role=\"option\"]').length"),
                    0,
                )
                cdp.assert_clean()


if __name__ == "__main__":
    unittest.main()
