"""Tests for the single page front end: index.html, app.css and app.js."""

import json
import re
import shutil
import subprocess
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "knulli_webdrop" / "web"
INDEX = WEB / "index.html"
STYLES = WEB / "app.css"
SCRIPT = WEB / "app.js"

CSP = "default-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
STATUS = {"version": "1.0.0", "free_bytes": 4500000000, "es_enabled": True}
SYSTEMS = {
    "systems": [
        {"id": "snes", "name": "Super Nintendo", "extensions": ["sfc"]},
        {"id": "nes", "name": "NES", "extensions": ["nes"]},
    ]
}


class _PageHandler(BaseHTTPRequestHandler):
    """Serves the real page files plus the two endpoints the page calls on load."""

    protocol_version = "HTTP/1.1"

    def log_message(self, format, *args):
        """Keep the test output pristine."""

    def _send(self, status, payload, content_type, extra_headers=()):
        if isinstance(payload, str):
            payload = payload.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        for name, value in extra_headers:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/":
            self._send(
                200,
                INDEX.read_bytes(),
                "text/html; charset=utf-8",
                [("Content-Security-Policy", CSP)],
            )
        elif path == "/app.css":
            self._send(200, STYLES.read_bytes(), "text/css; charset=utf-8")
        elif path == "/app.js":
            self._send(200, SCRIPT.read_bytes(), "application/javascript; charset=utf-8")
        elif path == "/api/status":
            self._send(200, json.dumps(STATUS), "application/json")
        elif path == "/api/systems":
            self._send(200, json.dumps(SYSTEMS), "application/json")
        else:
            self._send(404, json.dumps({"error": "No encontrado."}), "application/json")


class WebPageTests(unittest.TestCase):
    def test_index_has_no_inline_code(self):
        html = INDEX.read_text(encoding="utf-8")
        scripts = re.findall(r"<script\b[^>]*>(.*?)</script>", html, re.DOTALL | re.IGNORECASE)
        self.assertTrue(scripts, "index.html must load a script")
        for content in scripts:
            self.assertEqual(content.strip(), "", "a script tag carries inline code")
        self.assertIsNone(re.search(r"<style\b", html, re.IGNORECASE), "a style tag is inline code")
        for tag in re.findall(r"<[^>]+>", html):
            self.assertIsNone(re.search(r"\son\w+\s*=", tag, re.IGNORECASE), f"inline handler in {tag}")
            self.assertIsNone(re.search(r"\sstyle\s*=", tag, re.IGNORECASE), f"inline style in {tag}")
        self.assertIn('href="/app.css"', html)
        self.assertIn('src="/app.js"', html)

    def test_spanish_labels(self):
        html = INDEX.read_text(encoding="utf-8")
        for label in ("Arrastra", "Sistema", "Subir", "Actualizar lista"):
            self.assertIn(label, html)

    def test_app_js_parses(self):
        node = shutil.which("node")
        if node is None:
            self.skipTest("node is not installed")
        result = subprocess.run([node, "--check", str(SCRIPT)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_page_renders_in_headless_chrome(self):
        chrome = shutil.which("google-chrome")
        if chrome is None:
            self.skipTest("google-chrome is not installed")
        server = ThreadingHTTPServer(("127.0.0.1", 0), _PageHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 5)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_address[1]}/"
        result = subprocess.run(
            [
                chrome,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--virtual-time-budget=5000",
                "--dump-dom",
                url,
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        dom = result.stdout
        self.assertIn("Arrastra", dom)
        # The system list only reaches the DOM if app.js ran and fetched /api/systems.
        self.assertRegex(dom, r'<option value="snes">')
        # The page was authorised, so the login form keeps its hidden attribute.
        self.assertRegex(dom, r'<form id="login" hidden(="")?>')


if __name__ == "__main__":
    unittest.main()
