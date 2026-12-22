"""Tests for knulli_webdrop.server: HTTP API, auth, uploads and moves."""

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
from dataclasses import replace
from pathlib import Path
from unittest import mock

from knulli_webdrop import __version__
from knulli_webdrop.classify import Classifier
from knulli_webdrop.server import Settings, build_server
from knulli_webdrop.storage import Storage
from knulli_webdrop.systems import load_system_table

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "es_systems.cfg"
TOKEN = "test-token-123"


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
        self.token = TOKEN
        self.es = FakeEs()
        self.server = None
        self.base_url = None

    def start(self, settings=None, es=None):
        settings = settings or self.settings
        # The fixture cfg points at /userdata/roms; only storage uses the temp root.
        table = load_system_table([FIXTURE], Path("/userdata/roms"))
        classifier = Classifier(table)
        storage = Storage(settings.roms_root, settings.state_dir / "staging")
        server = build_server(
            settings,
            table=table,
            classifier=classifier,
            storage=storage,
            es=es or self.es,
            token=self.token,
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
        self.base_url = f"http://127.0.0.1:{server.server_address[1]}"
        return server, self.base_url, self.token

    def call(self, method, path, data=None, cookie=True, headers=None):
        request_headers = dict(headers or {})
        if cookie:
            request_headers.setdefault("Cookie", f"kw_token={self.token}")
        request = urllib.request.Request(
            self.base_url + path,
            data=data,
            headers=request_headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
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

    def upload(self, name, data=b"data", system="auto", overwrite=None, cookie=True):
        query = {"name": name, "system": system}
        if overwrite is not None:
            query["overwrite"] = overwrite
        path = "/api/upload?" + urllib.parse.urlencode(query)
        return self.call("PUT", path, data=data, cookie=cookie)

    def assert_common_headers(self, headers):
        self.assertIsNotNone(headers.get("Content-Length"))
        self.assertEqual(headers.get("Cache-Control"), "no-store")
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(headers.get("Referrer-Policy"), "no-referrer")

    def test_static_pages(self):
        self.start()
        if not self.server.static:
            self.skipTest("web/ has not been built yet")
        status, headers, body = self.call("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["Content-Type"])
        self.assertIn(b"KNULLI", body)
        self.assertTrue(headers["Content-Security-Policy"].startswith("default-src 'self'"))
        self.assert_common_headers(headers)

        status, headers, body = self.call("GET", "/app.js")
        self.assertEqual(status, 200)
        self.assertIn("application/javascript", headers["Content-Type"])
        self.assert_common_headers(headers)

        status, headers, body = self.call("GET", "/nope")
        self.assertEqual(status, 404)
        self.assertEqual(body, {"error": "No encontrado."})
        self.assert_common_headers(headers)

        status, headers, body = self.call("GET", "/favicon.ico", cookie=False)
        self.assertEqual(status, 204)
        self.assertEqual(body, b"")
        self.assert_common_headers(headers)

    def test_api_requires_token(self):
        self.start()
        cases = (
            ("GET", "/api/status", None, None),
            ("GET", "/api/systems", None, None),
            ("POST", "/api/classify", b'{"names": []}', {"Content-Type": "application/json"}),
            ("POST", "/api/move", b"{}", {"Content-Type": "application/json"}),
        )
        for method, path, data, headers in cases:
            with self.subTest(method=method, path=path):
                status, response_headers, body = self.call(
                    method, path, data=data, cookie=False, headers=headers
                )
                self.assertEqual(status, 401)
                self.assertEqual(body, {"error": "No autorizado."})
                self.assert_common_headers(response_headers)
        status, _, _ = self.call(
            "GET", "/api/status", headers={"Cookie": "kw_token=wrong"}
        )
        self.assertEqual(status, 401)

    def test_login(self):
        self.start()
        form = {"Content-Type": "application/x-www-form-urlencoded"}
        status, _, body = self.call(
            "POST", "/api/login", data=b"token=wrong", cookie=False, headers=form
        )
        self.assertEqual(status, 403)
        self.assertEqual(body, {"error": "Token incorrecto."})

        payload = urllib.parse.urlencode({"token": self.token}).encode("utf-8")
        status, headers, body = self.call(
            "POST", "/api/login", data=payload, cookie=False, headers=form
        )
        self.assertEqual(status, 200)
        self.assertEqual(body, {"ok": True})
        cookie = headers.get("Set-Cookie", "")
        self.assertIn(f"kw_token={self.token}", cookie)
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)

    def test_logout_clears_cookie(self):
        self.start()
        status, headers, body = self.call("POST", "/api/logout")
        self.assertEqual(status, 200)
        self.assertEqual(body, {"ok": True})
        cookie = headers.get("Set-Cookie", "")
        self.assertIn("kw_token=", cookie)
        self.assertIn("Max-Age=0", cookie)

    def test_token_in_url_sets_cookie(self):
        self.start()
        opener = urllib.request.build_opener(_NoRedirect)
        url = f"{self.base_url}/?token={self.token}"
        try:
            with opener.open(url, timeout=5) as response:
                status = response.status
                headers = response.headers
        except urllib.error.HTTPError as error:
            status = error.code
            headers = error.headers
            error.close()
        self.assertEqual(status, 302)
        self.assertEqual(headers.get("Location"), "/")
        cookie = headers.get("Set-Cookie", "")
        self.assertIn(f"kw_token={self.token}", cookie)
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)

    def test_status_and_systems(self):
        self.start()
        status, headers, body = self.call("GET", "/api/status")
        self.assertEqual(status, 200)
        self.assertEqual(body["version"], __version__)
        self.assertIsInstance(body["free_bytes"], int)
        self.assertGreaterEqual(body["free_bytes"], 0)
        self.assertIs(body["es_enabled"], False)
        self.assert_common_headers(headers)

        status, _, body = self.call("GET", "/api/systems")
        self.assertEqual(status, 200)
        self.assertEqual(len(body["systems"]), 49)
        self.assertEqual(body["systems"][0]["id"], "archimedes")
        for system in body["systems"]:
            self.assertIsInstance(system["name"], str)
            self.assertIsInstance(system["extensions"], list)

    def test_unexpected_handler_error_logs_one_line(self):
        self.start()
        stderr = io.StringIO()
        with mock.patch.object(
            self.server.table, "ids", side_effect=RuntimeError("boom\nsecond line")
        ):
            with contextlib.redirect_stderr(stderr):
                status, headers, body = self.call("GET", "/api/systems")
        self.assertEqual(status, 500)
        self.assertEqual(body, {"error": "Error interno del servidor."})
        self.assert_common_headers(headers)
        log = stderr.getvalue()
        self.assertEqual(log.count("\n"), 1, log)
        lines = log.splitlines()
        self.assertEqual(len(lines), 1, log)
        self.assertIn("RuntimeError: boom second line", lines[0])

    def test_classify_endpoint(self):
        self.start()
        payload = json.dumps({"names": ["Game.nes", "Game.bin"]}).encode("utf-8")
        status, _, body = self.call(
            "POST",
            "/api/classify",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        results = body["results"]
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["name"], "Game.nes")
        self.assertEqual(results[0]["system"], "nes")
        self.assertEqual(results[1]["name"], "Game.bin")
        self.assertEqual(results[1]["confidence"], "ambiguous")

    def test_classify_rejects_malformed_bodies(self):
        self.start()
        headers = {"Content-Type": "application/json"}
        for payload in (b"not json", b"[]", b'{"names": "Game.nes"}', b'{"names": [1]}'):
            with self.subTest(payload=payload):
                status, _, body = self.call(
                    "POST", "/api/classify", data=payload, headers=headers
                )
                self.assertEqual(status, 400)
                self.assertIn("error", body)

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
        self.assertIsInstance(body["reason"], str)
        self.assertEqual(body["candidates"], ["nes"])
        self.assertIsInstance(body["warnings"], list)
        self.assertEqual(self.es.added, [("nes", ["Game.nes"])])
        self.assertEqual(list(self.staging.iterdir()), [])

    def test_upload_explicit_system(self):
        self.start()
        status, _, body = self.upload("notes.txt", system="snes")
        self.assertEqual(status, 201)
        self.assertEqual((self.roms / "snes" / "notes.txt").read_bytes(), b"data")
        self.assertEqual(body["system"], "snes")
        self.assertEqual(body["confidence"], "certain")
        self.assertTrue(body["warnings"])

    def test_upload_unknown_auto_is_422(self):
        self.start()
        status, _, body = self.upload("notes.txt", system="auto")
        self.assertEqual(status, 422)
        self.assertIs(body["unknown"], True)
        self.assertIn("error", body)
        self.assertIn("candidates", body)
        self.assertEqual(list(self.roms.rglob("*")), [])
        self.assertEqual(list(self.staging.iterdir()), [])

    def test_upload_rejects_invalid_names(self):
        self.start()
        for name in ("../x", "a:b", ".hidden"):
            with self.subTest(name=name):
                status, _, body = self.upload(name)
                self.assertEqual(status, 400)
                self.assertIn("error", body)
        self.assertEqual(list(self.roms.rglob("*")), [])

    def test_upload_unknown_system_is_400(self):
        self.start()
        status, _, body = self.upload("Game.nes", system="nope")
        self.assertEqual(status, 400)
        self.assertIn("error", body)
        self.assertEqual(list(self.roms.rglob("*")), [])

    def test_upload_existing_file_conflict(self):
        self.start()
        status, _, _ = self.upload("Game.nes", b"first")
        self.assertEqual(status, 201)
        status, _, body = self.upload("Game.nes", b"second")
        self.assertEqual(status, 409)
        self.assertIs(body["exists"], True)
        self.assertEqual((self.roms / "nes" / "Game.nes").read_bytes(), b"first")

    def test_upload_overwrite(self):
        self.start()
        self.assertEqual(self.upload("Game.nes", b"first")[0], 201)
        status, _, body = self.upload("Game.nes", b"second", overwrite="1")
        self.assertEqual(status, 201)
        self.assertEqual(body["name"], "Game.nes")
        self.assertEqual((self.roms / "nes" / "Game.nes").read_bytes(), b"second")

    def test_upload_without_content_length_is_411(self):
        server, _, _ = self.start()
        port = server.server_address[1]
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            connection.putrequest(
                "PUT", "/api/upload?name=Game.nes&system=auto"
            )
            connection.putheader("Cookie", f"kw_token={self.token}")
            connection.putheader("Transfer-Encoding", "chunked")
            connection.endheaders()
            response = connection.getresponse()
            status = response.status
            headers = response.headers
            body = json.loads(response.read().decode("utf-8"))
        finally:
            connection.close()
        self.assertEqual(status, 411)
        self.assertIn("error", body)
        self.assert_common_headers(headers)

    def test_upload_needs_space_is_507(self):
        settings = replace(self.settings, reserve_bytes=1 << 60)
        self.start(settings=settings)
        status, _, body = self.upload("Game.nes")
        self.assertEqual(status, 507)
        self.assertIn("free_bytes", body)
        self.assertIsInstance(body["free_bytes"], int)
        self.assertEqual(list(self.roms.rglob("*")), [])

    def test_upload_client_disconnect_leaves_nothing(self):
        server, _, _ = self.start()
        port = server.server_address[1]
        sock = socket.create_connection(("127.0.0.1", port), timeout=5)
        try:
            headers = (
                "PUT /api/upload?name=Game.nes&system=auto HTTP/1.1\r\n"
                f"Host: 127.0.0.1:{port}\r\n"
                f"Cookie: kw_token={self.token}\r\n"
                "Content-Length: 100000\r\n"
                "Connection: close\r\n"
                "\r\n"
            ).encode("ascii")
            sock.sendall(headers + b"x" * 1000)
        finally:
            sock.close()
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            active = getattr(server, "_active", 0)
            if self.staging.exists() and active == 0:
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

    def test_move(self):
        self.start()
        status, _, _ = self.upload("Game.nes", b"data", system="snes")
        self.assertEqual(status, 201)
        payload = json.dumps(
            {"name": "Game.nes", "from": "snes", "to": "megadrive"}
        ).encode("utf-8")
        status, _, body = self.call(
            "POST",
            "/api/move",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(body["name"], "Game.nes")
        self.assertEqual(body["system"], "megadrive")
        self.assertIs(body["es"], True)
        self.assertFalse((self.roms / "snes" / "Game.nes").exists())
        self.assertEqual((self.roms / "megadrive" / "Game.nes").read_bytes(), b"data")
        self.assertEqual(self.es.removed, [("snes", ["Game.nes"])])
        self.assertEqual(self.es.added[-1], ("megadrive", ["Game.nes"]))

    def test_move_same_system_is_400(self):
        self.start()
        payload = json.dumps({"name": "Game.nes", "from": "snes", "to": "snes"})
        status, _, body = self.call(
            "POST",
            "/api/move",
            data=payload.encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 400)
        self.assertIn("error", body)

    def test_move_missing_file_is_404(self):
        self.start()
        payload = json.dumps({"name": "Ghost.nes", "from": "snes", "to": "megadrive"})
        status, _, body = self.call(
            "POST",
            "/api/move",
            data=payload.encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 404)
        self.assertIn("error", body)
        self.assertEqual(self.es.removed, [])

    def test_move_unknown_system_is_400(self):
        self.start()
        payload = json.dumps({"name": "Game.nes", "from": "snes", "to": "nope"})
        status, _, body = self.call(
            "POST",
            "/api/move",
            data=payload.encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 400)
        self.assertIn("error", body)

    def test_refresh(self):
        self.start()
        self.es.result = True
        status, _, body = self.call("POST", "/api/refresh")
        self.assertEqual(status, 200)
        self.assertEqual(body, {"ok": True})
        self.assertEqual(self.es.reloads, 1)

        self.es.result = False
        status, _, body = self.call("POST", "/api/refresh")
        self.assertEqual(status, 502)
        self.assertEqual(body["ok"], False)
        self.assertEqual(body["error"], "EmulationStation no respondió.")
        self.assertEqual(self.es.reloads, 2)

    def test_no_files_leak_into_roms_root(self):
        self.start()
        self.assertEqual(self.upload("Game.nes")[0], 201)
        self.assertEqual(self.upload("Game.sfc")[0], 201)
        self.assertEqual(self.upload("notes.txt", system="snes")[0], 201)
        payload = json.dumps(
            {"name": "Game.nes", "from": "nes", "to": "megadrive"}
        ).encode("utf-8")
        status, _, _ = self.call(
            "POST",
            "/api/move",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(
            sorted(entry.name for entry in self.roms.iterdir()),
            ["megadrive", "nes", "snes"],
        )
        for entry in self.roms.iterdir():
            self.assertTrue(entry.is_dir())


if __name__ == "__main__":
    unittest.main()
