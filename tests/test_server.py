"""Tests for knulli_webdrop.server: v2 API, auth, i18n, config and CSRF."""

import contextlib
import http.client
import io
import json
import random
import socket
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from dataclasses import replace
from pathlib import Path
from unittest import mock

from knulli_webdrop import __version__
from knulli_webdrop import i18n
from knulli_webdrop.auth import AuthManager
from knulli_webdrop.classify import Classifier
from knulli_webdrop.config import Config, ConfigError
from knulli_webdrop.server import (
    CSP,
    Settings,
    WebDropServer,
    _origin_matches,
    build_server,
)
from knulli_webdrop.storage import Storage
from knulli_webdrop.systems import load_system_table

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "es_systems.cfg"
PIN = "482913"
FORM = {"Content-Type": "application/x-www-form-urlencoded"}
JSON = {"Content-Type": "application/json"}


class FakeClock:
    def __init__(self, now=1000.0):
        self.now = float(now)

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


class FakeEs:
    """Records every call to the EmulationStation API."""

    def __init__(self):
        self.added = []
        self.removed = []
        self.reloads = 0
        self.messages = []
        self.result = True
        self.add_error = None

    def add_games(self, system_id, names):
        if self.add_error is not None:
            raise self.add_error
        self.added.append((system_id, list(names)))
        return self.result

    def remove_games(self, system_id, names, gamelist_path=None):
        self.removed.append((system_id, list(names)))
        return self.result

    def reload(self):
        self.reloads += 1
        return self.result

    def message(self, text):
        self.messages.append(text)
        return self.result


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def make_zip(entries, content=b"data"):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name in entries:
            archive.writestr(name, content)
    return buffer.getvalue()


def set_cookies(headers):
    return list(headers.get_all("Set-Cookie") or [])


def cookie_header(headers, name="kw_session"):
    for raw in set_cookies(headers):
        first = raw.split(";", 1)[0]
        key, separator, value = first.partition("=")
        if separator and key == name and value:
            return f"{name}={value}"
    return None


def read_raw_http(sock):
    """Read a raw HTTP response until the server closes the connection."""
    chunks = []
    while True:
        chunk = sock.recv(65536)
        if not chunk:
            break
        chunks.append(chunk)
    data = b"".join(chunks)
    head, _, body = data.partition(b"\r\n\r\n")
    lines = head.split(b"\r\n")
    status = int(lines[0].split()[1]) if lines and lines[0] else 0
    headers = {}
    for line in lines[1:]:
        name, separator, value = line.partition(b":")
        if separator:
            headers[name.decode("ascii", "replace").lower()] = value.decode(
                "latin-1"
            ).strip()
    return status, headers, body


class ServerTests(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory(prefix="knulli-webdrop-server-")
        self.addCleanup(holder.cleanup)
        self.tmp = Path(holder.name)
        self.roms = self.tmp / "roms"
        self.state = self.tmp / "state"
        self.roms.mkdir()
        self.state.mkdir()
        self.staging = self.state / "staging"
        self.settings = Settings(
            host="127.0.0.1",
            port=0,
            roms_root=self.roms,
            state_dir=self.state,
            es_enabled=False,
            chunk_size=1 << 16,
        )
        self.es = FakeEs()
        self.server = None
        self.base_url = None
        self.auth = None

    def start(self, settings=None, es=None, config=None, auth=None):
        settings = settings or self.settings
        # The fixture cfg points at /userdata/roms; only storage uses the temp root.
        table = load_system_table([FIXTURE], Path("/userdata/roms"))
        classifier = Classifier(table)
        storage = Storage(settings.roms_root, settings.state_dir / "staging")
        if config is None:
            config = Config()
        if auth is None:
            auth = AuthManager(enabled=config.pin_enabled)
        server = build_server(
            settings,
            table=table,
            classifier=classifier,
            storage=storage,
            es=es or self.es,
            config=config,
            auth=auth,
        )
        thread = threading.Thread(
            target=server.serve_forever,
            kwargs={"poll_interval": 0.05},
            daemon=True,
        )
        thread.start()
        self.addCleanup(thread.join, 5)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.server = server
        self.auth = auth
        self.base_url = f"http://127.0.0.1:{server.server_address[1]}"
        return server, self.base_url

    def start_pin(self, pin=PIN, *, clock=None, config=None, **auth_kwargs):
        config = config or Config(pin_enabled=True)
        auth = AuthManager(enabled=True, pin=pin, clock=clock or time.monotonic, **auth_kwargs)
        server, url = self.start(config=config, auth=auth)
        return server, url

    def call(self, method, path, data=None, headers=None, cookie=None, follow=True):
        request_headers = dict(headers or {})
        if cookie is not None:
            request_headers.setdefault("Cookie", cookie)
        request = urllib.request.Request(
            self.base_url + path,
            data=data,
            headers=request_headers,
            method=method,
        )
        opener = (
            urllib.request.build_opener()
            if follow
            else urllib.request.build_opener(_NoRedirect)
        )
        try:
            with opener.open(request, timeout=5) as response:
                status = response.status
                response_headers = response.headers
                raw = response.read()
        except urllib.error.HTTPError as error:
            status = error.code
            response_headers = error.headers
            raw = error.read()
            error.close()
        content_type = response_headers.get("Content-Type", "")
        if content_type.startswith("application/json"):
            payload = json.loads(raw.decode("utf-8"))
        else:
            payload = raw
        return status, response_headers, payload

    def post_json(self, path, payload, headers=None, cookie=None):
        request_headers = dict(JSON)
        request_headers.update(headers or {})
        return self.call(
            "POST",
            path,
            data=json.dumps(payload).encode("utf-8"),
            headers=request_headers,
            cookie=cookie,
        )

    def login(self, pin=PIN, headers=None, cookie=None):
        request_headers = dict(FORM)
        request_headers.update(headers or {})
        payload = urllib.parse.urlencode({"pin": pin}).encode("utf-8")
        return self.call(
            "POST", "/api/login", data=payload, headers=request_headers, cookie=cookie
        )

    def session_cookie(self, pin=PIN):
        status, headers, body = self.login(pin)
        self.assertEqual(status, 200, body)
        cookie = cookie_header(headers)
        self.assertIsNotNone(cookie)
        return cookie

    def upload(
        self,
        name,
        data=b"data",
        system="auto",
        overwrite=None,
        cookie=None,
        headers=None,
    ):
        query = {"name": name, "system": system}
        if overwrite is not None:
            query["overwrite"] = overwrite
        path = "/api/upload?" + urllib.parse.urlencode(query)
        return self.call("PUT", path, data=data, cookie=cookie, headers=headers)

    def assert_common_headers(self, headers):
        self.assertIsNotNone(headers.get("Content-Length"))
        self.assertEqual(headers.get("Cache-Control"), "no-store")
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(headers.get("Referrer-Policy"), "no-referrer")

    # -- page, static, i18n ------------------------------------------------

    def test_static_pages_and_csp(self):
        self.start()
        with mock.patch.object(i18n, "render_index", return_value=b"<html>page</html>") as render:
            status, headers, body = self.call("GET", "/")
        self.assertEqual(status, 200)
        self.assertEqual(body, b"<html>page</html>")
        self.assertIn("text/html", headers["Content-Type"])
        self.assertEqual(headers["Content-Security-Policy"], CSP)
        self.assertEqual(headers.get("Content-Language"), "es")
        self.assertEqual(headers.get("Vary"), "Accept-Language, Cookie")
        self.assert_common_headers(headers)
        render.assert_called_once_with("es", theme="cyberpunk")

        for path, content_type in (
            ("/app.css", "text/css"),
            ("/app.js", "application/javascript"),
            ("/zip.js", "application/javascript"),
            ("/themes.css", "text/css"),
        ):
            with self.subTest(path=path):
                status, headers, body = self.call("GET", path)
                self.assertEqual(status, 200)
                self.assertIn(content_type, headers["Content-Type"])
                self.assertTrue(body)
                self.assert_common_headers(headers)

        status, headers, body = self.call("GET", "/i18n.js")
        self.assertEqual(status, 200)
        self.assertIn("application/javascript", headers["Content-Type"])
        self.assertEqual(body, i18n.catalog_for_js())
        self.assertIn(b"window.KW_I18N", body)
        self.assert_common_headers(headers)

        status, headers, body = self.call("GET", "/favicon.ico")
        self.assertEqual(status, 204)
        self.assertEqual(body, b"")
        self.assert_common_headers(headers)

        status, headers, body = self.call(
            "GET", "/nope", headers={"Accept-Language": "en"}
        )
        self.assertEqual(status, 404)
        self.assertEqual(
            body,
            {"error": "Not found.", "code": "server.not_found", "params": {}},
        )
        self.assertEqual(headers.get("Content-Language"), "en")
        self.assertEqual(headers.get("Vary"), "Accept-Language, Cookie")
        self.assert_common_headers(headers)

    def test_i18n_js_is_dynamic_and_public_with_pin(self):
        self.start_pin()
        with mock.patch.object(
            i18n, "catalog_for_js", return_value=b"window.KW_I18N = {};\n"
        ) as catalog:
            status, headers, body = self.call("GET", "/i18n.js")
        self.assertEqual(status, 200)
        self.assertEqual(body, b"window.KW_I18N = {};\n")
        catalog.assert_called_once_with()

    def test_index_locale_negotiation_and_lang_cookie(self):
        self.start(config=Config(language="en"))
        with mock.patch.object(i18n, "render_index", return_value=b"page") as render:
            status, headers, body = self.call(
                "GET", "/?lang=es", headers={"Accept-Language": "en"}
            )
            self.assertEqual(status, 200)
            self.assertEqual(headers.get("Content-Language"), "es")
            render.assert_called_with("es", theme="cyberpunk")
            lang_cookie = cookie_header(headers, "kw_lang")
            self.assertEqual(lang_cookie, "kw_lang=es")
            raw = " ".join(set_cookies(headers))
            self.assertIn("Path=/", raw)
            self.assertIn("Max-Age=31536000", raw)
            self.assertIn("SameSite=Lax", raw)
            self.assertNotIn("HttpOnly", raw)

            # Cookie beats Accept-Language and config.
            status, headers, body = self.call(
                "GET", "/", headers={"Cookie": "kw_lang=es", "Accept-Language": "en"}
            )
            self.assertEqual(headers.get("Content-Language"), "es")
            render.assert_called_with("es", theme="cyberpunk")

            # Accept-Language beats config.
            status, headers, body = self.call(
                "GET", "/", headers={"Accept-Language": "en-GB"}
            )
            self.assertEqual(headers.get("Content-Language"), "en")
            render.assert_called_with("en", theme="cyberpunk")

            # No signal falls back to config language.
            status, headers, body = self.call("GET", "/")
            self.assertEqual(headers.get("Content-Language"), "en")
            render.assert_called_with("en", theme="cyberpunk")

            # Supported new locales and pt alias resolve and set the cookie.
            status, headers, body = self.call(
                "GET", "/?lang=fr", headers={"Accept-Language": "en"}
            )
            self.assertEqual(cookie_header(headers, "kw_lang"), "kw_lang=fr")
            render.assert_called_with("fr", theme="cyberpunk")
            status, headers, body = self.call(
                "GET", "/?lang=pt", headers={"Accept-Language": "en"}
            )
            self.assertEqual(cookie_header(headers, "kw_lang"), "kw_lang=pt-BR")
            render.assert_called_with("pt-BR", theme="cyberpunk")

            # Invalid lang query is ignored and does not set a cookie.
            status, headers, body = self.call("GET", "/?lang=ja")
            self.assertIsNone(cookie_header(headers, "kw_lang"))
            self.assertEqual(headers.get("Content-Language"), "en")

    def test_index_pin_off_ignores_pin_and_token(self):
        self.start()
        with mock.patch.object(i18n, "render_index", return_value=b"page"):
            for query in ("?pin=482913", "?token=test-token-123", "?pin=&token=x"):
                with self.subTest(query=query):
                    status, headers, body = self.call(
                        "GET", query, headers={"Cookie": "kw_token=test-token-123"}
                    )
                    self.assertEqual(status, 200)
                    self.assertIsNone(headers.get("Location"))
                    self.assertIsNone(cookie_header(headers, "kw_session"))

    def test_index_theme_from_config(self):
        self.start(config=Config(theme="matrix"))
        with mock.patch.object(i18n, "render_index", return_value=b"page") as render:
            status, headers, body = self.call("GET", "/")
        self.assertEqual(status, 200)
        render.assert_called_once_with("es", theme="matrix")

    # -- healthz, status, systems -----------------------------------------

    def test_healthz_public_and_minimal(self):
        self.start()
        status, headers, body = self.call("GET", "/healthz")
        self.assertEqual(status, 200)
        self.assertEqual(
            body,
            {"ok": True, "app": "knulli-webdrop", "version": __version__},
        )
        self.assert_common_headers(headers)

        self.start_pin()
        status, headers, body = self.call("GET", "/healthz")
        self.assertEqual(status, 200)
        self.assertEqual(body["ok"], True)
        self.assertEqual(body["version"], __version__)

    def test_status_and_systems(self):
        self.start()
        status, headers, body = self.call("GET", "/api/status")
        self.assertEqual(status, 200)
        self.assertEqual(body["version"], __version__)
        self.assertIsInstance(body["free_bytes"], int)
        self.assertGreaterEqual(body["free_bytes"], 0)
        self.assertIs(body["es_enabled"], False)
        self.assertIs(body["pin_enabled"], False)
        self.assertEqual(body["port"], self.server.server_address[1])
        self.assertEqual(headers.get("Content-Language"), "es")
        self.assertEqual(headers.get("Vary"), "Accept-Language, Cookie")
        self.assert_common_headers(headers)

        status, _, body = self.call("GET", "/api/systems")
        self.assertEqual(status, 200)
        self.assertEqual(len(body["systems"]), 49)
        self.assertEqual(body["systems"][0]["id"], "archimedes")
        for system in body["systems"]:
            self.assertIsInstance(system["name"], str)
            self.assertIsInstance(system["extensions"], list)

    def test_pin_off_api_is_public(self):
        self.start()
        cases = (
            ("GET", "/api/status", None, None),
            ("GET", "/api/systems", None, None),
            ("GET", "/api/config", None, None),
            ("POST", "/api/classify", b'{"names": []}', JSON),
            ("POST", "/api/refresh", None, JSON),
        )
        for method, path, data, headers in cases:
            with self.subTest(method=method, path=path):
                status, _, body = self.call(
                    method,
                    path,
                    data=data,
                    headers=headers,
                    cookie="kw_token=old-token",
                )
                self.assertEqual(status, 200, body)
        status, _, body = self.call("POST", "/api/logout")
        self.assertEqual(status, 200)
        self.assertEqual(body, {"ok": True})
        self.assertEqual(self.auth.session_count, 0)

    # -- auth endpoints ----------------------------------------------------

    def test_login_disabled_when_pin_off(self):
        self.start()
        status, headers, body = self.login(PIN)
        self.assertEqual(status, 400)
        self.assertEqual(body["code"], "server.auth_disabled")
        self.assertEqual(body["error"], "El acceso con PIN está desactivado.")
        self.assertEqual(body["params"], {})
        status, headers, body = self.login(
            PIN, headers={"Accept-Language": "en"}
        )
        self.assertEqual(status, 400)
        self.assertEqual(body["error"], "PIN sign-in is disabled.")
        self.assertEqual(headers.get("Content-Language"), "en")

    def test_logout_pin_off_clears_legacy_cookies(self):
        self.start()
        status, headers, body = self.call(
            "POST", "/api/logout", headers={"Cookie": "kw_token=old"}
        )
        self.assertEqual(status, 200)
        self.assertEqual(body, {"ok": True})
        cookies = set_cookies(headers)
        self.assertTrue(any(c.startswith("kw_session=;") for c in cookies))
        self.assertTrue(any(c.startswith("kw_token=;") for c in cookies))
        self.assertTrue(all("Max-Age=0" in c for c in cookies))

    def test_auth_info_pin_off_and_on(self):
        self.start()
        status, _, body = self.call("GET", "/api/auth")
        self.assertEqual(status, 200)
        self.assertEqual(
            body,
            {"pin_required": False, "authenticated": True, "session_expired": False},
        )

        self.start_pin()
        status, _, body = self.call("GET", "/api/auth")
        self.assertEqual(status, 200)
        self.assertEqual(
            body,
            {"pin_required": True, "authenticated": False, "session_expired": False},
        )

        # Old kw_token is ignored (not a session) and cleared opportunistically.
        status, headers, body = self.call(
            "GET", "/api/auth", headers={"Cookie": "kw_token=old"}
        )
        self.assertEqual(body["authenticated"], False)
        self.assertEqual(body["session_expired"], False)
        self.assertTrue(any(c.startswith("kw_token=;") for c in set_cookies(headers)))

        cookie = self.session_cookie()
        status, _, body = self.call("GET", "/api/auth", cookie=cookie)
        self.assertEqual(
            body,
            {"pin_required": True, "authenticated": True, "session_expired": False},
        )

        status, headers, body = self.call(
            "GET", "/api/auth", headers={"Cookie": "kw_session=bad"}
        )
        self.assertEqual(
            body,
            {"pin_required": True, "authenticated": False, "session_expired": True},
        )
        self.assertTrue(any(c.startswith("kw_session=;") for c in set_cookies(headers)))

    def test_pin_on_protected_routes(self):
        self.start_pin()
        protected = (
            ("GET", "/api/status", None, None),
            ("GET", "/api/systems", None, None),
            ("GET", "/api/config", None, None),
            ("POST", "/api/classify", b'{"names": []}', JSON),
            ("POST", "/api/move", b"{}", JSON),
            ("POST", "/api/refresh", None, JSON),
        )
        for method, path, data, headers in protected:
            with self.subTest(path=path):
                status, _, body = self.call(method, path, data=data, headers=headers)
                self.assertEqual(status, 401)
                self.assertEqual(body["code"], "server.unauthorized")
                self.assertEqual(body["error"], "No autorizado.")
                self.assertEqual(body["params"], {})
                status, _, body = self.call(
                    method,
                    path,
                    data=data,
                    headers=headers,
                    cookie="kw_token=old",
                )
                self.assertEqual(status, 401)
                self.assertEqual(body["code"], "server.unauthorized")
                status, _, body = self.call(
                    method,
                    path,
                    data=data,
                    headers=headers,
                    cookie="kw_session=invalid",
                )
                self.assertEqual(status, 401)
                self.assertEqual(body["code"], "server.session_expired")
        status, _, body = self.call("PUT", "/api/upload?name=Game.nes&system=auto", data=b"x")
        self.assertEqual(status, 401)
        self.assertEqual(body["code"], "server.unauthorized")

        cookie = self.session_cookie()
        for path in ("/api/status", "/api/systems", "/api/config"):
            status, _, body = self.call("GET", path, cookie=cookie)
            self.assertEqual(status, 200, body)
        status, _, body = self.call("GET", "/api/status", cookie=cookie)
        self.assertIs(body["pin_enabled"], True)

    def test_pin_on_public_assets(self):
        self.start_pin()
        with mock.patch.object(i18n, "render_index", return_value=b"page"):
            status, _, _ = self.call("GET", "/")
        self.assertEqual(status, 200)
        for path in ("/app.css", "/app.js", "/zip.js", "/themes.css", "/i18n.js"):
            with self.subTest(path=path):
                status, _, _ = self.call("GET", path)
                self.assertEqual(status, 200)
        self.assertEqual(self.call("GET", "/favicon.ico")[0], 204)

    def test_login_and_session_cookie(self):
        self.start_pin()
        status, headers, body = self.login(PIN)
        self.assertEqual(status, 200)
        self.assertEqual(body, {"ok": True})
        raw = set_cookies(headers)
        session = [c for c in raw if c.startswith("kw_session=")]
        self.assertEqual(len(session), 1)
        cookie = session[0]
        token = cookie.split(";", 1)[0].split("=", 1)[1]
        self.assertNotEqual(token, PIN)
        self.assertGreaterEqual(len(token), 43)
        self.assertIn("Path=/", cookie)
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        self.assertNotIn("Max-Age", cookie)
        self.assertNotIn("Secure", cookie)
        self.assertEqual(self.auth.session_count, 1)
        status, _, body = self.call(
            "GET", "/api/status", cookie=cookie_header(headers)
        )
        self.assertEqual(status, 200)

        # Wrong, missing and malformed PIN all give the same 403 and count.
        for payload in (b"pin=000000", b"", b"pin=abc", b"pin=482 913", b"other=1"):
            with self.subTest(payload=payload):
                status, _, body = self.call(
                    "POST", "/api/login", data=payload, headers=FORM
                )
                self.assertEqual(status, 403)
                self.assertEqual(body["code"], "server.invalid_pin")
                self.assertEqual(body["params"], {})
        status, headers, body = self.login(PIN, headers={"Accept-Language": "en"})
        # The previous five failures rate-limited this IP.
        self.assertEqual(status, 429)
        self.assertEqual(body["code"], "server.rate_limited")
        self.assertIn("seconds", body["error"])
        self.assertEqual(headers.get("Content-Language"), "en")

        status, _, body = self.call(
            "POST", "/api/login", data=b"\xff\xfe", headers=FORM
        )
        self.assertEqual(status, 400)
        self.assertEqual(body["code"], "server.invalid_request")

    def test_login_success_after_failures_and_logout(self):
        self.start_pin()
        for _ in range(3):
            status, _, _ = self.login("000000")
            self.assertEqual(status, 403)
        status, headers, body = self.login(PIN)
        self.assertEqual(status, 200)
        first = cookie_header(headers)
        self.assertIsNotNone(first)
        # Success clears only this IP's window; another login also works.
        status, headers, body = self.login(PIN)
        self.assertEqual(status, 200)
        second = cookie_header(headers)
        self.assertEqual(self.auth.session_count, 2)
        self.assertNotEqual(first, second)

        status, headers, body = self.call(
            "POST", "/api/logout", cookie=first
        )
        self.assertEqual(status, 200)
        self.assertEqual(body, {"ok": True})
        self.assertTrue(
            any(c.startswith("kw_session=;") for c in set_cookies(headers))
        )
        self.assertTrue(any(c.startswith("kw_token=;") for c in set_cookies(headers)))
        self.assertEqual(self.auth.session_count, 1)
        status, _, body = self.call("GET", "/api/status", cookie=first)
        self.assertEqual(status, 401)
        self.assertEqual(body["code"], "server.session_expired")
        status, _, body = self.call("GET", "/api/status", cookie=second)
        self.assertEqual(status, 200)

        # Logout is public and idempotent.
        status, headers, body = self.call("POST", "/api/logout")
        self.assertEqual(status, 200)
        self.assertEqual(body, {"ok": True})

    def test_login_rate_limit_with_fake_clock(self):
        clock = FakeClock()
        self.start_pin(clock=clock)
        for index in range(5):
            status, _, body = self.login("000000")
            self.assertEqual(status, 403, index)
        status, headers, body = self.login("000000")
        self.assertEqual(status, 429)
        self.assertEqual(body["code"], "server.rate_limited")
        self.assertEqual(body["params"], {"count": 300})
        self.assertEqual(body["retry_after"], 300)
        self.assertEqual(headers.get("Retry-After"), "300")
        self.assertIn("300", body["error"])
        self.assertEqual(headers.get("Content-Language"), "es")

        status, headers, body = self.login(
            "000000", headers={"Accept-Language": "en"}
        )
        self.assertEqual(status, 429)
        self.assertIn("300 seconds", body["error"])
        self.assertEqual(headers.get("Content-Language"), "en")

        clock.advance(299)
        status, _, body = self.login("000000")
        self.assertEqual(status, 429)
        self.assertEqual(body["retry_after"], 1)
        clock.advance(1)
        status, _, body = self.login("000000")
        self.assertEqual(status, 403)

    def test_login_global_lock(self):
        self.start_pin(global_limit=2, ip_limit=100)
        for _ in range(2):
            status, _, _ = self.login("000000")
            self.assertEqual(status, 403)
        status, headers, body = self.login(PIN)
        self.assertEqual(status, 429)
        self.assertEqual(body["code"], "server.pin_locked")
        self.assertEqual(body["params"], {})
        self.assertIsNone(headers.get("Retry-After"))
        self.assertNotIn("retry_after", body)

    def test_session_idle_expiry(self):
        clock = FakeClock()
        self.start_pin(clock=clock)
        cookie = self.session_cookie()
        clock.advance(12 * 3600 + 1)
        status, _, body = self.call("GET", "/api/status", cookie=cookie)
        self.assertEqual(status, 401)
        self.assertEqual(body["code"], "server.session_expired")

    def test_pin_query_redirects(self):
        self.start_pin()
        status, headers, body = self.call(
            "GET", f"/?pin={PIN}", follow=False
        )
        self.assertEqual(status, 302)
        self.assertEqual(headers.get("Location"), "/")
        cookie = cookie_header(headers)
        self.assertIsNotNone(cookie)
        self.assertIn("HttpOnly", " ".join(set_cookies(headers)))
        self.assertIn("SameSite=Strict", " ".join(set_cookies(headers)))
        status, _, _ = self.call("GET", "/api/status", cookie=cookie)
        self.assertEqual(status, 200)

        status, headers, body = self.call(
            "GET", "/?pin=000000", follow=False
        )
        self.assertEqual(status, 302)
        self.assertEqual(headers.get("Location"), "/?auth=invalid")
        self.assertIsNone(cookie_header(headers))

        # Failures from GET /?pin= count towards the same per-IP window.
        for _ in range(4):
            status, headers, _ = self.call(
                "GET", "/?pin=000000", follow=False
            )
            self.assertEqual(headers.get("Location"), "/?auth=invalid")
        status, headers, _ = self.call(
            "GET", "/?pin=000000", follow=False
        )
        self.assertEqual(status, 302)
        self.assertEqual(headers.get("Location"), "/?auth=rate")

    def test_pin_query_key_accepts_uppercase_from_the_screen(self):
        self.start_pin()
        status, headers, _ = self.call("GET", f"/?PIN={PIN}", follow=False)
        self.assertEqual(status, 302)
        self.assertEqual(headers.get("Location"), "/")
        cookie = cookie_header(headers)
        self.assertIsNotNone(cookie)
        status, _, _ = self.call("GET", "/api/status", cookie=cookie)
        self.assertEqual(status, 200)

    def test_pin_query_locked_redirect(self):
        self.start_pin(global_limit=1, ip_limit=100)
        status, headers, _ = self.call("GET", "/?pin=000000", follow=False)
        self.assertEqual(headers.get("Location"), "/?auth=invalid")
        status, headers, _ = self.call("GET", "/?pin=000000", follow=False)
        self.assertEqual(status, 302)
        self.assertEqual(headers.get("Location"), "/?auth=locked")

    def test_expect_100_auth_and_locale(self):
        self.start_pin()
        port = self.server.server_address[1]
        sock = socket.create_connection(("127.0.0.1", port), timeout=5)
        try:
            sock.sendall(
                (
                    "PUT /api/upload?name=Game.nes&system=auto HTTP/1.1\r\n"
                    f"Host: 127.0.0.1:{port}\r\n"
                    "Accept-Language: en\r\n"
                    "Expect: 100-continue\r\n"
                    "Content-Length: 4\r\n"
                    "Connection: close\r\n"
                    "\r\n"
                ).encode("ascii")
            )
            status, headers, body = read_raw_http(sock)
        finally:
            sock.close()
        self.assertEqual(status, 401)
        payload = json.loads(body.decode("utf-8"))
        self.assertEqual(payload["code"], "server.unauthorized")
        self.assertEqual(payload["error"], "Not authorized.")
        self.assertEqual(headers.get("content-language"), "en")
        self.assertFalse((self.roms / "nes" / "Game.nes").exists())
        self.assertEqual(list(self.staging.iterdir()) if self.staging.exists() else [], [])

    # -- config API --------------------------------------------------------

    def test_config_get_and_post(self):
        self.start()
        status, _, body = self.call("GET", "/api/config")
        self.assertEqual(status, 200)
        self.assertEqual(
            body,
            {
                "schema": 1,
                "port": 8080,
                "pin_enabled": False,
                "language": "es",
                "theme": "cyberpunk",
            },
        )

        status, _, body = self.post_json("/api/config", {"theme": "matrix"})
        self.assertEqual(status, 200)
        self.assertEqual(body["ok"], True)
        self.assertEqual(body["config"]["theme"], "matrix")
        self.assertIs(body["restart_required"], False)
        self.assertEqual(self.server.config.theme, "matrix")
        saved = json.loads((self.state / "config.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["theme"], "matrix")

        # Theme applies immediately to the rendered page.
        with mock.patch.object(i18n, "render_index", return_value=b"page") as render:
            self.call("GET", "/")
        render.assert_called_with("es", theme="matrix")

        # Language applies to config fallback without touching kw_lang.
        status, _, body = self.post_json("/api/config", {"language": "en"})
        self.assertEqual(status, 200)
        self.assertEqual(body["config"]["language"], "en")
        self.assertIs(body["restart_required"], False)
        with mock.patch.object(i18n, "render_index", return_value=b"page") as render:
            self.call("GET", "/")
        render.assert_called_with("en", theme="matrix")
        with mock.patch.object(i18n, "render_index", return_value=b"page") as render:
            self.call("GET", "/", headers={"Cookie": "kw_lang=es"})
        render.assert_called_with("es", theme="matrix")

    def test_config_validation_codes(self):
        self.start()
        cases = (
            ({"port": 9090}, "server.port_read_only", "El puerto se cambia en el archivo de configuración de la consola."),
            ({"unknown": 1}, "server.invalid_config", "Ajuste no válido."),
            ({"schema": 1}, "server.invalid_config", "Ajuste no válido."),
            ({"pin_enabled": "yes"}, "server.invalid_config", "Ajuste no válido."),
            ({"pin_enabled": 1}, "server.invalid_config", "Ajuste no válido."),
            ({"language": "ja"}, "server.invalid_config", "Ajuste no válido."),
            ({"language": 1}, "server.invalid_config", "Ajuste no válido."),
            ({"theme": "bogus"}, "server.invalid_config", "Ajuste no válido."),
            ({"theme": None}, "server.invalid_config", "Ajuste no válido."),
            ([], "server.invalid_config", "Ajuste no válido."),
        )
        for payload, code, message in cases:
            with self.subTest(payload=payload):
                status, _, body = self.post_json("/api/config", payload)
                self.assertEqual(status, 400)
                self.assertEqual(body["code"], code)
                self.assertEqual(body["error"], message)
                self.assertEqual(body["params"], {})

        status, _, body = self.post_json(
            "/api/config",
            {"port": 9090},
            headers={"Accept-Language": "en"},
        )
        self.assertEqual(status, 400)
        self.assertEqual(body["code"], "server.port_read_only")
        self.assertEqual(
            body["error"], "The port is set in the console's configuration file."
        )
        status, _, body = self.post_json(
            "/api/config", {"theme": "nope"}, headers={"Accept-Language": "en"}
        )
        self.assertEqual(status, 400)
        self.assertEqual(body["error"], "Invalid setting.")

        status, _, body = self.call(
            "POST",
            "/api/config",
            data=b"not json",
            headers=JSON,
        )
        self.assertEqual(status, 400)
        self.assertEqual(body["code"], "server.invalid_request")

        status, headers, body = self.call(
            "POST",
            "/api/config",
            data=b'{"theme":"matrix"}',
            headers={"Content-Type": "text/plain"},
        )
        self.assertEqual(status, 415)
        self.assertEqual(body["code"], "server.unsupported_media_type")

    def test_config_pin_toggle_restart_required_and_auth_unchanged(self):
        self.start()
        status, _, body = self.post_json("/api/config", {"pin_enabled": True})
        self.assertEqual(status, 200)
        self.assertIs(body["restart_required"], True)
        self.assertIs(body["config"]["pin_enabled"], True)
        self.assertIs(self.server.config.pin_enabled, True)
        self.assertIs(self.auth.enabled, False)
        status, _, auth_info = self.call("GET", "/api/auth")
        self.assertEqual(
            auth_info,
            {"pin_required": False, "authenticated": True, "session_expired": False},
        )
        status, _, status_body = self.call("GET", "/api/status")
        self.assertEqual(status, 200)
        self.assertIs(status_body["pin_enabled"], False)
        # Setting it again is not a change.
        status, _, body = self.post_json("/api/config", {"pin_enabled": True})
        self.assertEqual(status, 200)
        self.assertIs(body["restart_required"], False)

        # Starting with PIN on, disabling it does not change the current auth.
        self.start_pin(config=Config(pin_enabled=True))
        cookie = self.session_cookie()
        status, _, body = self.post_json(
            "/api/config", {"pin_enabled": False}, cookie=cookie
        )
        self.assertEqual(status, 200)
        self.assertIs(body["restart_required"], True)
        self.assertIs(body["config"]["pin_enabled"], False)
        self.assertIs(self.auth.enabled, True)
        status, _, auth_info = self.call("GET", "/api/auth")
        self.assertEqual(auth_info["pin_required"], True)
        status, _, _ = self.call("GET", "/api/status")
        self.assertEqual(status, 401)

    def test_config_unknown_keys_preserved_and_write_failure(self):
        raw = {
            "schema": 1,
            "port": 8080,
            "pin_enabled": False,
            "language": "es",
            "theme": "cyberpunk",
            "custom": "keep",
        }
        (self.state / "config.json").write_text(json.dumps(raw), encoding="utf-8")
        self.start()
        status, _, body = self.post_json("/api/config", {"theme": "knulli"})
        self.assertEqual(status, 200)
        saved = json.loads((self.state / "config.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["custom"], "keep")
        self.assertEqual(saved["theme"], "knulli")

        with mock.patch(
            "knulli_webdrop.server.update_config",
            side_effect=ConfigError("disk full"),
        ):
            status, _, body = self.post_json("/api/config", {"theme": "matrix"})
        self.assertEqual(status, 500)
        self.assertEqual(body["code"], "server.config_write_failed")
        self.assertEqual(body["params"], {})
        self.assertEqual(self.server.config.theme, "knulli")
        status, _, current = self.call("GET", "/api/config")
        self.assertEqual(current["theme"], "knulli")

    # -- classify API ------------------------------------------------------

    def test_classify_legacy_names_i18n_and_structure(self):
        self.start()
        payload = {"names": ["Game.nes", "Game.bin"]}
        status, headers, body = self.post_json("/api/classify", payload)
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Content-Language"), "es")
        self.assertEqual(headers.get("Vary"), "Accept-Language, Cookie")
        results = body["results"]
        self.assertEqual(len(results), 2)
        first = results[0]
        self.assertEqual(first["name"], "Game.nes")
        self.assertEqual(first["system"], "nes")
        self.assertEqual(first["confidence"], "certain")
        self.assertEqual(first["reason_code"], "classify.single_owner")
        self.assertEqual(
            first["reason_params"],
            {"system": "Nintendo Entertainment System", "ext": "nes"},
        )
        self.assertEqual(first["warnings_meta"], [])
        self.assertIsNone(first["error_code"])
        self.assertIn("Nintendo Entertainment System", first["reason"])
        self.assertEqual(results[1]["name"], "Game.bin")
        self.assertEqual(results[1]["confidence"], "ambiguous")
        self.assertEqual(results[1]["reason_code"], "classify.ambiguous_shared")

        status, headers, body = self.post_json(
            "/api/classify",
            payload,
            headers={"Accept-Language": "en"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Content-Language"), "en")
        first = body["results"][0]
        self.assertEqual(
            first["reason"], "Only Nintendo Entertainment System accepts .nes."
        )
        self.assertEqual(first["reason_code"], "classify.single_owner")

        # Missing catalog alias falls back to the existing key.
        status, _, body = self.post_json(
            "/api/classify",
            {"names": ["notes.md"]},
            headers={"Accept-Language": "en"},
        )
        self.assertEqual(status, 200)
        item = body["results"][0]
        self.assertEqual(item["reason_code"], "classify.md_not_rom")
        self.assertEqual(item["reason"], "A .md file is not a Mega Drive ROM.")

    def test_classify_files_happy_paths(self):
        self.start()
        payload = {
            "files": [
                {"name": "Game.nes"},
                {
                    "name": "Alex Kidd.zip",
                    "entries": ["Alex Kidd.nes"],
                    "total_entries": 1,
                },
                {"name": "Bad.zip", "error": "encrypted", "total_entries": 1},
                {"name": "Game.zip"},
                {"name": "Game.7z"},
                {"name": "Empty.zip", "entries": [], "total_entries": 0},
                {
                    "name": "Huge.zip",
                    "entries": ["Game.nes"],
                    "total_entries": 5001,
                },
                {
                    "name": "Meta.zip",
                    "entries": [".DS_Store"],
                    "total_entries": 1,
                },
            ]
        }
        status, _, body = self.post_json(
            "/api/classify",
            payload,
            headers={"Accept-Language": "en"},
        )
        self.assertEqual(status, 200)
        results = body["results"]
        self.assertEqual(len(results), len(payload["files"]))
        by_name = {item["name"]: item for item in results}

        plain = by_name["Game.nes"]
        self.assertEqual(plain["system"], "nes")
        self.assertIs(plain["inspect"], False)
        self.assertIs(plain["previewed"], False)
        self.assertIs(plain["needs_upload"], False)
        self.assertEqual(plain["source"], "name")
        self.assertIsNone(plain["error_code"])

        preview = by_name["Alex Kidd.zip"]
        self.assertEqual(preview["system"], "nes")
        self.assertIs(preview["inspect"], True)
        self.assertIs(preview["previewed"], True)
        self.assertIs(preview["needs_upload"], True)
        self.assertEqual(preview["source"], "entries")
        self.assertIsNone(preview["error_code"])
        self.assertEqual(preview["reason_code"], "classify.inner_single")
        self.assertEqual(preview["reason_params"]["system"], "Nintendo Entertainment System")
        self.assertIn("It contains .nes", preview["reason"])

        error = by_name["Bad.zip"]
        self.assertIsNone(error["system"])
        self.assertEqual(error["confidence"], "unknown")
        self.assertEqual(error["candidates"], [])
        self.assertEqual(error["warnings"], [])
        self.assertIs(error["inspect"], True)
        self.assertIs(error["previewed"], True)
        self.assertIs(error["needs_upload"], True)
        self.assertEqual(error["source"], "archive-error")
        self.assertEqual(error["error_code"], "archive.zip.encrypted")
        self.assertEqual(error["reason_code"], "archive.zip.encrypted")
        self.assertEqual(error["reason"], "The .zip is encrypted.")

        no_entries = by_name["Game.zip"]
        self.assertIs(no_entries["previewed"], False)
        self.assertIs(no_entries["needs_upload"], True)
        self.assertEqual(no_entries["source"], "name")
        self.assertIsNone(no_entries["error_code"])
        self.assertEqual(no_entries["confidence"], "ambiguous")
        self.assertTrue(no_entries["candidates"])

        seven = by_name["Game.7z"]
        self.assertIsNone(seven["system"])
        self.assertEqual(seven["confidence"], "ambiguous")
        self.assertTrue(seven["candidates"])
        self.assertIs(seven["inspect"], True)
        self.assertIs(seven["previewed"], False)
        self.assertIs(seven["needs_upload"], True)
        self.assertEqual(seven["source"], "name")
        self.assertIsNone(seven["error_code"])

        empty = by_name["Empty.zip"]
        self.assertEqual(empty["error_code"], "archive.zip.empty")
        self.assertEqual(empty["reason_code"], "archive.zip.empty")
        self.assertEqual(empty["source"], "archive-error")
        self.assertIs(empty["previewed"], True)
        self.assertEqual(empty["reason"], "The .zip is empty.")

        huge = by_name["Huge.zip"]
        self.assertEqual(huge["error_code"], "archive.zip.too_many")
        self.assertEqual(huge["reason"], "The .zip contains too many files.")
        self.assertEqual(huge["source"], "archive-error")

        meta = by_name["Meta.zip"]
        self.assertEqual(meta["error_code"], "archive.zip.empty")
        self.assertEqual(meta["source"], "archive-error")
        self.assertEqual(meta["candidates"], [])

    def test_classify_validation_and_limits(self):
        self.start()
        big_name = "a" * 4096 + ".nes"
        cases = (
            (b"not json", "malformed"),
            (b"[]", "not object"),
            (b'{"names": [], "files": []}', "both"),
            (b"{}", "neither"),
            (b'{"names": "Game.nes"}', "names not list"),
            (b'{"names": [1]}', "name not str"),
            (json.dumps({"names": ["Game.nes"] * 501}).encode(), "too many names"),
            (
                json.dumps({"files": [{"name": "Game.nes"}] * 501}).encode(),
                "too many files",
            ),
            (json.dumps({"files": [{"name": big_name}]}).encode(), "long name"),
            (json.dumps({"files": ["Game.nes"]}).encode(), "item not object"),
            (json.dumps({"files": [{"entries": []}]}).encode(), "missing name"),
            (
                json.dumps({"files": [{"name": "Game.nes", "entries": ["a"]}]}).encode(),
                "entries non-zip",
            ),
            (
                json.dumps({"files": [{"name": "Game.7z", "entries": ["a"]}]}).encode(),
                "entries 7z",
            ),
            (
                json.dumps({"files": [{"name": "Game.nes", "error": "empty"}]}).encode(),
                "error non-zip",
            ),
            (
                json.dumps(
                    {"files": [{"name": "Game.zip", "entries": ["a.nes"], "error": "empty"}]}
                ).encode(),
                "entries and error",
            ),
            (
                json.dumps({"files": [{"name": "Game.zip", "error": "bogus"}]}).encode(),
                "bad error code",
            ),
            (
                json.dumps({"files": [{"name": "Game.zip", "entries": "a.nes"}]}).encode(),
                "entries not list",
            ),
            (
                json.dumps({"files": [{"name": "Game.zip", "entries": [1]}]}).encode(),
                "entry not str",
            ),
            (
                json.dumps(
                    {"files": [{"name": "Game.zip", "entries": ["a" * 4097]}]}
                ).encode(),
                "long entry",
            ),
            (
                json.dumps(
                    {
                        "files": [
                            {"name": "Game.zip", "entries": ["a.nes"] * 5001}
                        ]
                    }
                ).encode(),
                "too many entries",
            ),
            (
                json.dumps(
                    {
                        "files": [
                            {"name": f"Game{i}.zip", "entries": ["a.nes"] * 5000}
                            for i in range(5)
                        ]
                    }
                ).encode(),
                "too many total entries",
            ),
            (
                json.dumps(
                    {"files": [{"name": "Game.zip", "total_entries": True}]}
                ).encode(),
                "total_entries bool",
            ),
            (
                json.dumps(
                    {"files": [{"name": "Game.zip", "total_entries": -1}]}
                ).encode(),
                "total_entries negative",
            ),
            (
                json.dumps(
                    {"files": [{"name": "Game.zip", "total_entries": 1_000_000_001}]}
                ).encode(),
                "total_entries too big",
            ),
            (
                json.dumps(
                    {
                        "files": [
                            {
                                "name": "Game.zip",
                                "entries": ["a.nes", "b.nes"],
                                "total_entries": 1,
                            }
                        ]
                    }
                ).encode(),
                "total_entries less than entries",
            ),
            (
                json.dumps({"files": [{"name": "\ud800.nes"}]}).encode(),
                "lone surrogate",
            ),
        )
        for payload, label in cases:
            with self.subTest(label=label):
                status, headers, body = self.call(
                    "POST", "/api/classify", data=payload, headers=JSON
                )
                self.assertEqual(status, 400, body)
                self.assertEqual(body["code"], "server.invalid_request")
                self.assertEqual(body["params"], {})
                self.assertEqual(headers.get("Connection"), "close")

        # Boundary: 500 items and a 4096-byte name are accepted.
        status, _, body = self.post_json(
            "/api/classify", {"names": ["Game.nes"] * 500}
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(body["results"]), 500)
        status, _, body = self.post_json(
            "/api/classify", {"files": [{"name": "a" * 4092 + ".nes"}]}
        )
        self.assertEqual(status, 200)
        status, _, body = self.post_json(
            "/api/classify",
            {"files": [{"name": "Game.zip", "entries": ["a.nes"] * 5000}]},
        )
        self.assertEqual(status, 200)

        # Body limit is 1 MiB.
        oversized = b'{"names":["' + b"a" * (1024 * 1024) + b'"]}'
        status, headers, body = self.call(
            "POST", "/api/classify", data=oversized, headers=JSON
        )
        self.assertEqual(status, 400)
        self.assertEqual(body["code"], "server.invalid_request")

    # -- upload, move, refresh --------------------------------------------

    def test_upload_auto_places_and_notifies_es(self):
        self.start()
        status, headers, body = self.upload("Game.nes", b"data")
        self.assertEqual(status, 201)
        self.assert_common_headers(headers)
        self.assertEqual((self.roms / "nes" / "Game.nes").read_bytes(), b"data")
        self.assertEqual(body["name"], "Game.nes")
        self.assertEqual(body["system"], "nes")
        self.assertIs(body["es"], True)
        self.assertEqual(body["size"], 4)
        self.assertEqual(body["reason_code"], "classify.single_owner")
        self.assertEqual(body["reason_params"]["ext"], "nes")
        self.assertEqual(body["warnings"], [])
        self.assertEqual(body["warnings_meta"], [])
        self.assertIsInstance(body["reason"], str)
        self.assertEqual(body["candidates"], ["nes"])
        self.assertEqual(self.es.added, [("nes", ["Game.nes"])])
        self.assertEqual(list(self.staging.iterdir()), [])

    def test_upload_explicit_system_i18n_and_warnings(self):
        self.start()
        status, _, body = self.upload("notes.txt", system="snes")
        self.assertEqual(status, 201)
        self.assertEqual((self.roms / "snes" / "notes.txt").read_bytes(), b"data")
        self.assertEqual(body["system"], "snes")
        self.assertEqual(body["confidence"], "certain")
        self.assertEqual(body["reason_code"], "classify.manual_system")
        self.assertEqual(body["reason_params"], {"system": "Super Nintendo Entertainment System"})
        self.assertTrue(body["warnings"])
        self.assertEqual(
            body["warnings_meta"],
            [
                {
                    "code": "classify.warning.container_maybe",
                    "params": {
                        "system": "Super Nintendo Entertainment System",
                        "ext": "txt",
                    },
                }
            ],
        )
        self.assertIn("no acepta .txt", body["warnings"][0])

        status, _, body = self.upload(
            "Other.txt",
            system="snes",
            headers={"Accept-Language": "en"},
        )
        self.assertEqual(status, 201)
        self.assertEqual(body["reason"], "You chose Super Nintendo Entertainment System.")
        self.assertIn("does not accept .txt", body["warnings"][0])

    def test_upload_archive_auto_reclassifies_real_file(self):
        self.start()
        data = make_zip(["Game.nes"])
        status, _, body = self.upload("Archive.zip", data, system="auto")
        self.assertEqual(status, 201)
        self.assertEqual(body["system"], "nes")
        self.assertEqual(body["reason_code"], "classify.inner_single")
        self.assertEqual((self.roms / "nes" / "Archive.zip").read_bytes(), data)

    def test_upload_corrupt_zip_auto_is_422_and_explicit_warns(self):
        self.start()
        status, _, body = self.upload("Broken.zip", b"not a zip", system="auto")
        self.assertEqual(status, 422)
        self.assertIs(body["unknown"], True)
        self.assertEqual(body["code"], "archive.zip.corrupt")
        self.assertEqual(body["error_code"], "archive.zip.corrupt")
        self.assertEqual(body["candidates"], [])
        self.assertEqual(body["reason_code"], "archive.zip.corrupt")
        self.assertEqual(body["error"], "El .zip está corrupto.")
        self.assertEqual(body["params"], {})
        self.assertEqual(body["warnings_meta"], [])
        self.assertEqual(list(self.roms.rglob("*")), [])
        self.assertEqual(list(self.staging.iterdir()), [])

        status, _, body = self.upload(
            "Broken.zip",
            b"not a zip",
            system="nes",
            headers={"Accept-Language": "en"},
        )
        self.assertEqual(status, 201)
        self.assertEqual((self.roms / "nes" / "Broken.zip").read_bytes(), b"not a zip")
        self.assertIs(body["es"], True)
        self.assertEqual(body["reason_code"], "classify.manual_system")
        self.assertEqual(
            [meta["code"] for meta in body["warnings_meta"]],
            ["archive.zip.corrupt"],
        )
        self.assertIn("The .zip is corrupt.", body["warnings"])

    def test_upload_unknown_auto_is_422(self):
        self.start()
        status, _, body = self.upload("notes.txt", system="auto")
        self.assertEqual(status, 422)
        self.assertIs(body["unknown"], True)
        self.assertEqual(body["code"], "classify.unknown_extension")
        self.assertIn("error", body)
        self.assertEqual(body["candidates"], [])
        self.assertIn("candidates", body)
        self.assertEqual(body["params"], {"ext": "txt"})
        self.assertEqual(body["reason_code"], "classify.unknown_extension")
        self.assertEqual(body["warnings_meta"], [])
        self.assertEqual(list(self.roms.rglob("*")), [])
        self.assertEqual(list(self.staging.iterdir()), [])

        status, headers, body = self.upload(
            "notes.txt",
            system="auto",
            headers={"Accept-Language": "en"},
        )
        self.assertEqual(status, 422)
        self.assertEqual(body["error"], "The .txt extension is not listed in es_systems.cfg.")
        self.assertEqual(headers.get("Content-Language"), "en")

    def test_upload_rejects_invalid_names(self):
        self.start()
        for name in ("../x", "a:b", ".hidden"):
            with self.subTest(name=name):
                status, _, body = self.upload(name)
                self.assertEqual(status, 400)
                self.assertEqual(body["code"], "storage.invalid_chars")
                self.assertEqual(body["params"], {})
                self.assertIn("error", body)
        self.assertEqual(list(self.roms.rglob("*")), [])

    def test_upload_unknown_system_is_400(self):
        self.start()
        status, _, body = self.upload(
            "Game.nes", system="nope", headers={"Accept-Language": "en"}
        )
        self.assertEqual(status, 400)
        self.assertEqual(body["code"], "server.unknown_system")
        self.assertEqual(body["error"], "Unknown system.")
        self.assertEqual(list(self.roms.rglob("*")), [])

    def test_upload_existing_file_conflict(self):
        self.start()
        status, _, _ = self.upload("Game.nes", b"first")
        self.assertEqual(status, 201)
        status, _, body = self.upload("Game.nes", b"second")
        self.assertEqual(status, 409)
        self.assertIs(body["exists"], True)
        self.assertEqual(body["code"], "storage.exists_file")
        self.assertEqual(body["error"], "Ya existe un archivo con ese nombre.")
        self.assertEqual((self.roms / "nes" / "Game.nes").read_bytes(), b"first")

    def test_upload_overwrite(self):
        self.start()
        self.assertEqual(self.upload("Game.nes", b"first")[0], 201)
        status, _, body = self.upload("Game.nes", b"second", overwrite="1")
        self.assertEqual(status, 201)
        self.assertEqual(body["name"], "Game.nes")
        self.assertEqual((self.roms / "nes" / "Game.nes").read_bytes(), b"second")

    def test_upload_bad_overwrite_is_400(self):
        self.start()
        status, _, body = self.upload("Game.nes", overwrite="yes")
        self.assertEqual(status, 400)
        self.assertEqual(body["code"], "server.invalid_overwrite")

    def test_upload_without_content_length_is_411(self):
        self.start()
        port = self.server.server_address[1]
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            connection.putrequest(
                "PUT", "/api/upload?name=Game.nes&system=auto"
            )
            connection.putheader("Transfer-Encoding", "chunked")
            connection.endheaders()
            response = connection.getresponse()
            status = response.status
            headers = response.headers
            body = json.loads(response.read().decode("utf-8"))
        finally:
            connection.close()
        self.assertEqual(status, 411)
        self.assertEqual(body["code"], "server.transfer_encoding")
        self.assertEqual(body["params"], {})
        self.assert_common_headers(headers)

        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            connection.putrequest("PUT", "/api/upload?name=Game.nes&system=auto")
            connection.endheaders()
            response = connection.getresponse()
            status = response.status
            headers = response.headers
            body = json.loads(response.read().decode("utf-8"))
        finally:
            connection.close()
        self.assertEqual(status, 411)
        self.assertEqual(body["code"], "server.missing_length")
        self.assertEqual(body["params"], {})
        self.assert_common_headers(headers)

    def test_upload_needs_space_is_507(self):
        settings = replace(self.settings, reserve_bytes=1 << 60)
        self.start(settings=settings)
        status, _, body = self.upload("Game.nes")
        self.assertEqual(status, 507)
        self.assertEqual(body["code"], "server.no_space")
        self.assertIn("free_bytes", body)
        self.assertIsInstance(body["free_bytes"], int)
        self.assertEqual(list(self.roms.rglob("*")), [])

    def test_upload_too_large_is_413(self):
        settings = replace(self.settings, max_upload_bytes=2)
        self.start(settings=settings)
        status, _, body = self.upload("Game.nes", b"data")
        self.assertEqual(status, 413)
        self.assertEqual(body["code"], "server.too_large")
        self.assertEqual(list(self.roms.rglob("*")), [])

    def test_upload_client_disconnect_leaves_nothing(self):
        self.start()
        port = self.server.server_address[1]
        sock = socket.create_connection(("127.0.0.1", port), timeout=5)
        try:
            headers = (
                "PUT /api/upload?name=Game.nes&system=auto HTTP/1.1\r\n"
                f"Host: 127.0.0.1:{port}\r\n"
                "Content-Length: 100000\r\n"
                "Connection: close\r\n"
                "\r\n"
            ).encode("ascii")
            sock.sendall(headers + b"x" * 1000)
        finally:
            sock.close()
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            if self.staging.exists() and self.server.active_count == 0:
                break
            time.sleep(0.005)
        self.assertEqual(list(self.roms.rglob("*")), [])
        self.assertEqual(list(self.staging.iterdir()) if self.staging.exists() else [], [])

    def test_upload_large_body_is_byte_exact(self):
        self.start()
        data = random.Random(1234).randbytes(2 * 1024 * 1024)
        status, _, body = self.upload("Large.nes", data)
        self.assertEqual(status, 201)
        self.assertEqual(body["size"], len(data))
        self.assertEqual((self.roms / "nes" / "Large.nes").read_bytes(), data)

    def test_upload_succeeds_when_es_is_down(self):
        self.start()
        self.es.add_error = OSError("EmulationStation is down")
        status, _, body = self.upload("Game.nes")
        self.assertEqual(status, 201)
        self.assertIs(body["es"], False)
        self.assertTrue((self.roms / "nes" / "Game.nes").is_file())

    def test_upload_closing_returns_503(self):
        self.start()
        self.server.closing.set()
        status, headers, body = self.upload("Game.nes")
        self.assertEqual(status, 503)
        self.assertEqual(body["code"], "server.upload_closing")
        self.assertEqual(body["params"], {})
        self.assertEqual(headers.get("Connection"), "close")
        self.assertEqual(list(self.roms.rglob("*")), [])
        self.assertEqual(list(self.staging.iterdir()) if self.staging.exists() else [], [])

    def test_upload_streaming_aborts_when_closing(self):
        settings = replace(self.settings, chunk_size=512)
        self.start(settings=settings)
        port = self.server.server_address[1]
        sock = socket.create_connection(("127.0.0.1", port), timeout=5)
        try:
            headers = (
                "PUT /api/upload?name=Game.nes&system=auto HTTP/1.1\r\n"
                f"Host: 127.0.0.1:{port}\r\n"
                "Content-Length: 4096\r\n"
                "Connection: close\r\n"
                "\r\n"
            ).encode("ascii")
            sock.sendall(headers + b"a" * 512)
            deadline = time.monotonic() + 2
            temp = None
            while time.monotonic() < deadline:
                if self.staging.exists():
                    entries = list(self.staging.iterdir())
                    if entries:
                        temp = entries[0]
                        break
                time.sleep(0.005)
            self.assertIsNotNone(temp)
            # Let the handler finish the first chunk and wait for the next one.
            time.sleep(0.05)
            self.server.closing.set()
            try:
                sock.sendall(b"b" * 512)
            except OSError:
                pass
            status, _, body = read_raw_http(sock)
        finally:
            sock.close()
        self.assertEqual(status, 503)
        payload = json.loads(body.decode("utf-8"))
        self.assertEqual(payload["code"], "server.upload_closing")
        self.assertEqual(list(self.roms.rglob("*")), [])
        self.assertEqual(list(self.staging.iterdir()) if self.staging.exists() else [], [])

    def test_move(self):
        self.start()
        status, _, _ = self.upload("Game.nes", b"data", system="snes")
        self.assertEqual(status, 201)
        status, _, body = self.post_json(
            "/api/move",
            {"name": "Game.nes", "from": "snes", "to": "megadrive"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(body["name"], "Game.nes")
        self.assertEqual(body["system"], "megadrive")
        self.assertIs(body["es"], True)
        self.assertFalse((self.roms / "snes" / "Game.nes").exists())
        self.assertEqual((self.roms / "megadrive" / "Game.nes").read_bytes(), b"data")
        self.assertEqual(self.es.removed, [("snes", ["Game.nes"])])
        self.assertEqual(self.es.added[-1], ("megadrive", ["Game.nes"]))

    def test_move_conflict_is_409_and_never_overwrites(self):
        self.start()
        self.assertEqual(self.upload("Game.nes", b"source", system="snes")[0], 201)
        self.assertEqual(self.upload("Game.nes", b"dest", system="megadrive")[0], 201)
        status, _, body = self.post_json(
            "/api/move",
            {"name": "Game.nes", "from": "snes", "to": "megadrive"},
            headers={"Accept-Language": "en"},
        )
        self.assertEqual(status, 409)
        self.assertEqual(body["code"], "storage.exists_dest")
        self.assertIs(body["exists"], True)
        self.assertEqual(
            body["error"],
            "A file with that name already exists in the destination system.",
        )
        self.assertEqual((self.roms / "snes" / "Game.nes").read_bytes(), b"source")
        self.assertEqual((self.roms / "megadrive" / "Game.nes").read_bytes(), b"dest")

    def test_move_same_system_is_400(self):
        self.start()
        status, _, body = self.post_json(
            "/api/move", {"name": "Game.nes", "from": "snes", "to": "snes"}
        )
        self.assertEqual(status, 400)
        self.assertEqual(body["code"], "server.file_already_there")
        self.assertIn("error", body)

    def test_move_missing_file_is_404(self):
        self.start()
        status, _, body = self.post_json(
            "/api/move", {"name": "Ghost.nes", "from": "snes", "to": "megadrive"}
        )
        self.assertEqual(status, 404)
        self.assertEqual(body["code"], "storage.not_in_source")
        self.assertIn("error", body)
        self.assertEqual(self.es.removed, [])

    def test_move_unknown_system_is_400(self):
        self.start()
        status, _, body = self.post_json(
            "/api/move",
            {"name": "Game.nes", "from": "snes", "to": "nope"},
            headers={"Accept-Language": "en"},
        )
        self.assertEqual(status, 400)
        self.assertEqual(body["code"], "server.unknown_system")
        self.assertEqual(body["error"], "Unknown system.")
        self.assertIn("error", body)

    def test_refresh(self):
        self.start()
        self.es.result = True
        status, _, body = self.call("POST", "/api/refresh", headers=JSON)
        self.assertEqual(status, 200)
        self.assertEqual(body, {"ok": True})
        self.assertEqual(self.es.reloads, 1)

        self.es.result = False
        status, headers, body = self.call(
            "POST",
            "/api/refresh",
            headers={**JSON, "Accept-Language": "en"},
        )
        self.assertEqual(status, 502)
        self.assertEqual(body["ok"], False)
        self.assertEqual(body["code"], "server.es_unreachable")
        self.assertEqual(body["error"], "EmulationStation did not respond.")
        self.assertEqual(body["params"], {})
        self.assertEqual(headers.get("Content-Language"), "en")
        self.assertEqual(self.es.reloads, 2)

    def test_no_files_leak_into_roms_root(self):
        self.start()
        self.assertEqual(self.upload("Game.nes")[0], 201)
        self.assertEqual(self.upload("Game.sfc")[0], 201)
        self.assertEqual(self.upload("notes.txt", system="snes")[0], 201)
        status, _, _ = self.post_json(
            "/api/move", {"name": "Game.nes", "from": "nes", "to": "megadrive"}
        )
        self.assertEqual(status, 200)
        self.assertEqual(
            sorted(entry.name for entry in self.roms.iterdir()),
            ["megadrive", "nes", "snes"],
        )
        for entry in self.roms.iterdir():
            self.assertTrue(entry.is_dir())

    # -- CSRF, origin, content type, CORS --------------------------------

    def test_origin_and_sec_fetch_site_checks(self):
        self.start()
        payload = {"name": "Game.nes", "from": "snes", "to": "megadrive"}
        status, _, body = self.post_json(
            "/api/move", payload, headers={"Origin": "http://evil.example"}
        )
        self.assertEqual(status, 403)
        self.assertEqual(body["code"], "server.cross_origin")
        self.assertEqual(body["error"], "Origen no permitido.")
        self.assertEqual(body["params"], {})

        status, _, body = self.post_json(
            "/api/move", payload, headers={"Origin": "null"}
        )
        self.assertEqual(status, 403)
        self.assertEqual(body["code"], "server.cross_origin")

        status, _, body = self.post_json(
            "/api/move", payload, headers={"Sec-Fetch-Site": "cross-site"}
        )
        self.assertEqual(status, 403)
        self.assertEqual(body["code"], "server.cross_origin")

        status, _, body = self.post_json(
            "/api/move", payload, headers={"Sec-Fetch-Site": "same-site"}
        )
        self.assertEqual(status, 403)

        # Matching Origin is accepted (move returns 400 for missing file).
        status, _, body = self.post_json(
            "/api/move",
            payload,
            headers={"Origin": self.base_url},
        )
        self.assertEqual(status, 404)
        # same-origin / none / absent are accepted.
        for site in ("same-origin", "none", None):
            headers = {"Sec-Fetch-Site": site} if site else {}
            status, _, body = self.post_json("/api/move", payload, headers=headers)
            self.assertEqual(status, 404)

        # Public mutations also check Origin.
        status, _, body = self.call(
            "POST",
            "/api/logout",
            headers={"Origin": "http://evil.example"},
        )
        self.assertEqual(status, 403)
        self.assertEqual(body["code"], "server.cross_origin")

    def test_origin_matches_ipv6_and_default_ports(self):
        self.assertTrue(_origin_matches("http://[::1]:8080", "[::1]:8080"))
        self.assertTrue(_origin_matches("http://example.com", "example.com:80"))
        self.assertTrue(_origin_matches("http://127.0.0.1:8080", "127.0.0.1:8080"))
        self.assertFalse(_origin_matches("https://example.com", "example.com"))
        self.assertFalse(_origin_matches("http://example.com:8081", "example.com"))
        self.assertFalse(_origin_matches("http://[::1]:8080", "[::1]:8081"))
        self.assertFalse(_origin_matches("null", "example.com"))
        self.assertFalse(_origin_matches("http://example.com", "other.example"))

    def test_json_content_type_is_required(self):
        self.start()
        for path, body in (
            ("/api/classify", b'{"names": []}'),
            ("/api/move", b"{}"),
            ("/api/refresh", None),
            ("/api/config", b'{"theme":"matrix"}'),
        ):
            with self.subTest(path=path):
                status, headers, payload = self.call(
                    "POST", path, data=body
                )
                self.assertEqual(status, 415)
                self.assertEqual(payload["code"], "server.unsupported_media_type")
                self.assertEqual(payload["params"], {})
                status, _, payload = self.call(
                    "POST",
                    path,
                    data=body,
                    headers={"Content-Type": "text/plain"},
                )
                self.assertEqual(status, 415)
                self.assertEqual(payload["code"], "server.unsupported_media_type")
        # Charset parameter is accepted.
        status, _, payload = self.post_json(
            "/api/classify",
            {"names": ["Game.nes"]},
            headers={"Content-Type": "application/json; charset=utf-8"},
        )
        self.assertEqual(status, 200)

    def test_no_cors_headers(self):
        self.start()
        status, headers, body = self.call("OPTIONS", "/api/move")
        self.assertNotIn("Access-Control-Allow-Origin", headers)
        self.assertNotIn("Access-Control-Allow-Headers", headers)
        status, headers, body = self.call("GET", "/api/status")
        self.assertNotIn("Access-Control-Allow-Origin", headers)
        status, headers, body = self.call(
            "GET",
            "/api/status",
            headers={"Origin": "http://evil.example"},
        )
        self.assertNotIn("Access-Control-Allow-Origin", headers)

    # -- overload, localization, lifecycle --------------------------------

    def test_overloaded_raw_response(self):
        class FakeSocket:
            def __init__(self):
                self.data = b""

            def sendall(self, data):
                self.data += data

        sock = FakeSocket()
        WebDropServer._answer_overloaded(sock)
        head, _, body = sock.data.partition(b"\r\n\r\n")
        self.assertTrue(head.startswith(b"HTTP/1.1 503 Service Unavailable\r\n"))
        self.assertIn(b"Content-Language: es\r\n", head)
        self.assertIn(b"Cache-Control: no-store\r\n", head)
        self.assertNotIn(b"Access-Control-Allow-Origin", head)
        payload = json.loads(body.decode("utf-8"))
        self.assertEqual(payload["code"], "server.overloaded")
        self.assertEqual(payload["params"], {})
        self.assertEqual(
            payload["error"], "Demasiadas conexiones. Inténtalo de nuevo."
        )

    def test_unexpected_handler_error_logs_one_line(self):
        self.start()
        stderr = io.StringIO()
        with mock.patch.object(
            self.server.table, "ids", side_effect=RuntimeError("boom\nsecond line")
        ):
            with contextlib.redirect_stderr(stderr):
                status, headers, body = self.call("GET", "/api/systems")
        self.assertEqual(status, 500)
        self.assertEqual(
            body,
            {
                "error": "Error interno del servidor.",
                "code": "server.internal_error",
                "params": {},
            },
        )
        self.assert_common_headers(headers)
        log = stderr.getvalue()
        self.assertEqual(log.count("\n"), 1, log)
        lines = log.splitlines()
        self.assertEqual(len(lines), 1, log)
        self.assertIn("RuntimeError: boom second line", lines[0])

        with mock.patch.object(
            self.server.table, "ids", side_effect=RuntimeError("boom")
        ):
            with contextlib.redirect_stderr(io.StringIO()):
                status, headers, body = self.call(
                    "GET", "/api/systems", headers={"Accept-Language": "en"}
                )
        self.assertEqual(status, 500)
        self.assertEqual(body["error"], "Internal server error.")
        self.assertEqual(headers.get("Content-Language"), "en")

    def test_closing_and_wait_idle(self):
        self.start()
        self.assertIsInstance(self.server.closing, threading.Event)
        self.assertFalse(self.server.closing.is_set())
        self.assertEqual(self.server.active_count, 0)
        self.assertTrue(self.server.wait_idle(0.05))

        port = self.server.server_address[1]
        sock = socket.create_connection(("127.0.0.1", port), timeout=5)
        try:
            sock.sendall(
                (
                    "PUT /api/upload?name=Game.nes&system=auto HTTP/1.1\r\n"
                    f"Host: 127.0.0.1:{port}\r\n"
                    "Content-Length: 100000\r\n"
                    "Connection: close\r\n"
                    "\r\n"
                ).encode("ascii")
                + b"x" * 1000
            )
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline and self.server.active_count == 0:
                time.sleep(0.005)
            self.assertGreaterEqual(self.server.active_count, 1)
            self.assertFalse(self.server.wait_idle(0.05))
        finally:
            sock.close()
        self.assertTrue(self.server.wait_idle(2.0))
        self.assertEqual(self.server.active_count, 0)
        self.assertEqual(list(self.roms.rglob("*")), [])
        self.assertEqual(list(self.staging.iterdir()) if self.staging.exists() else [], [])

    def test_idle_keepalive_connections_do_not_use_active_slots(self):
        self.start()
        port = self.server.server_address[1]
        connections = []
        try:
            for _ in range(self.server.max_clients):
                connection = http.client.HTTPConnection(
                    "127.0.0.1", port, timeout=5
                )
                connections.append(connection)
                connection.request("GET", "/api/status")
                response = connection.getresponse()
                body = json.loads(response.read().decode("utf-8"))
                self.assertEqual(response.status, 200, body)
            self.assertEqual(len(connections), self.server.max_clients)
            self.assertGreaterEqual(
                self.server.connection_count, self.server.max_clients
            )
            self.assertEqual(self.server.active_count, 0)
            self.assertTrue(self.server.wait_idle(0.1))
            status, _, body = self.call("GET", "/api/status")
            self.assertEqual(status, 200, body)
            self.assertIn("free_bytes", body)
            status, _, body = self.call("GET", "/api/systems")
            self.assertEqual(status, 200, body)
        finally:
            for connection in connections:
                connection.close()
        self.assertTrue(self.server.wait_idle(2.0))
        self.assertEqual(self.server.active_count, 0)

    def test_active_request_cap_returns_localized_503(self):
        self.start()
        port = self.server.server_address[1]
        sockets = []
        try:
            for _ in range(self.server.max_clients):
                sock = socket.create_connection(("127.0.0.1", port), timeout=5)
                sockets.append(sock)
                sock.sendall(
                    (
                        "PUT /api/upload?name=Game.nes&system=auto HTTP/1.1\r\n"
                        f"Host: 127.0.0.1:{port}\r\n"
                        "Content-Length: 100000\r\n"
                        "Connection: close\r\n"
                        "\r\n"
                    ).encode("ascii")
                    + b"x" * 1000
                )
            deadline = time.monotonic() + 2
            while (
                time.monotonic() < deadline
                and self.server.active_count < self.server.max_clients
            ):
                time.sleep(0.005)
            self.assertEqual(
                self.server.active_count, self.server.max_clients
            )
            self.assertFalse(self.server.wait_idle(0.05))
            status, headers, body = self.call("GET", "/api/status")
            self.assertEqual(status, 503)
            self.assertEqual(body["code"], "server.overloaded")
            self.assertEqual(body["error"], "Demasiadas conexiones. Inténtalo de nuevo.")
            self.assertEqual(body["params"], {})
            self.assertEqual(headers.get("Connection"), "close")
            self.assertEqual(headers.get("Content-Language"), "es")
            self.assert_common_headers(headers)
        finally:
            for sock in sockets:
                sock.close()
        self.assertTrue(self.server.wait_idle(2.0))
        self.assertEqual(self.server.active_count, 0)
        self.assertEqual(list(self.roms.rglob("*")), [])
        self.assertEqual(list(self.staging.iterdir()) if self.staging.exists() else [], [])

    def test_missing_state_dir_status_and_upload(self):
        missing_state = self.tmp / "missing" / "state"
        self.assertFalse(missing_state.exists())
        settings = replace(self.settings, state_dir=missing_state)
        self.start(settings=settings)
        status, _, body = self.call("GET", "/api/status")
        self.assertEqual(status, 200, body)
        self.assertIsInstance(body["free_bytes"], int)
        self.assertGreaterEqual(body["free_bytes"], 0)
        status, _, body = self.upload("Game.nes", b"data")
        self.assertEqual(status, 201, body)
        self.assertEqual((self.roms / "nes" / "Game.nes").read_bytes(), b"data")
        self.assertTrue((missing_state / "staging").is_dir())


if __name__ == "__main__":
    unittest.main()
