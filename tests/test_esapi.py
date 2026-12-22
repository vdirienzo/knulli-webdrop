"""Tests for knulli_webdrop.esapi: the EmulationStation local HTTP API client."""

import http.server
import socket
import tempfile
import threading
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from knulli_webdrop.esapi import EsApi

GAMELIST_XML = """<?xml version="1.0"?>
<gameList>
  <game>
    <path>./Game.sfc</path>
    <name>Game</name>
    <image>./images/Game.png</image>
  </game>
  <game>
    <path>./Other.sfc</path>
    <name>Other</name>
  </game>
</gameList>
"""


def _temp_dir(case: unittest.TestCase) -> Path:
    """A scratch directory that unittest removes when the test ends."""
    holder = tempfile.TemporaryDirectory(prefix="knulli-webdrop-")
    case.addCleanup(holder.cleanup)
    return Path(holder.name)


class _StubEs:
    """A stand-in for EmulationStation: records requests, answers with `status`."""

    def __init__(self):
        self.status = 200
        self.requests = []
        stub = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                stub._answer(self)

            def do_POST(self):
                stub._answer(self)

            def log_message(self, *args):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(
            target=self.server.serve_forever, kwargs={"poll_interval": 0.05},
            daemon=True,
        )
        self.thread.start()

    @property
    def base_url(self) -> str:
        host, port = self.server.server_address[:2]
        return f"http://{host}:{port}"

    def _answer(self, handler):
        length = int(handler.headers.get("Content-Length") or 0)
        body = handler.rfile.read(length) if length else b""
        self.requests.append((handler.command, handler.path, handler.headers, body))
        handler.send_response(self.status)
        handler.send_header("Content-Length", "0")
        handler.end_headers()

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)


class EsApiTestCase(unittest.TestCase):
    def setUp(self):
        self.stub = _StubEs()
        self.addCleanup(self.stub.close)
        self.root = _temp_dir(self)
        self.es = EsApi(base_url=self.stub.base_url, timeout=2.0)

    def _request(self):
        """The one request the stub received, as (method, path, headers, body)."""
        self.assertEqual(len(self.stub.requests), 1)
        return self.stub.requests[0]


class AddGamesTests(EsApiTestCase):
    def test_add_games_posts_partial_gamelist(self):
        self.assertTrue(self.es.add_games("snes", ["Game.sfc"]))
        method, path, headers, body = self._request()
        self.assertEqual(method, "POST")
        self.assertEqual(path, "/addgames/snes")
        self.assertTrue(headers["Content-Type"].startswith("application/xml"))
        self.assertTrue(body.startswith(b'<?xml version="1.0"?>'))
        root = ET.fromstring(body)
        self.assertEqual(root.tag, "gameList")
        self.assertEqual(root.findtext("game/path"), "./Game.sfc")
        self.assertEqual(root.findtext("game/name"), "Game")
        # EmulationStation drops a game whose only metadata is the default name;
        # a matching sortname keeps the node.
        self.assertEqual(root.findtext("game/sortname"), "Game")

    def test_add_games_lists_every_name(self):
        self.assertTrue(self.es.add_games("snes", ["Game.sfc", "Game.2.sfc"]))
        _, _, _, body = self._request()
        games = ET.fromstring(body).findall("game")
        self.assertEqual(
            [game.findtext("path") for game in games],
            ["./Game.sfc", "./Game.2.sfc"],
        )
        self.assertEqual(
            [game.findtext("name") for game in games], ["Game", "Game.2"]
        )
        self.assertEqual(
            [game.findtext("sortname") for game in games], ["Game", "Game.2"]
        )

    def test_add_games_escapes_names(self):
        self.assertTrue(self.es.add_games("snes", ["A & B <1>.sfc"]))
        _, _, _, body = self._request()
        self.assertIn(b"&amp;", body)
        self.assertIn(b"&lt;", body)
        self.assertEqual(
            ET.fromstring(body).findtext("game/path"), "./A & B <1>.sfc"
        )

    def test_add_games_accepts_200_and_201(self):
        for status in (200, 201):
            with self.subTest(status=status):
                self.stub.status = status
                self.assertTrue(self.es.add_games("snes", ["Game.sfc"]))

    def test_add_games_204_means_not_added(self):
        # EmulationStation answers 204 when nothing was added or updated.
        self.stub.status = 204
        self.assertFalse(self.es.add_games("snes", ["Game.sfc"]))

    def test_add_games_false_on_error(self):
        self.stub.status = 500
        self.assertFalse(self.es.add_games("snes", ["Game.sfc"]))

    def test_add_games_false_when_server_is_down(self):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        es = EsApi(base_url=f"http://127.0.0.1:{port}", timeout=2.0)
        self.assertFalse(es.add_games("snes", ["Game.sfc"]))


class RemoveGamesTests(EsApiTestCase):
    def test_remove_games(self):
        self.assertTrue(self.es.remove_games("snes", ["Game.sfc"]))
        method, path, _, body = self._request()
        self.assertEqual(method, "POST")
        self.assertEqual(path, "/removegames/snes")
        game = ET.fromstring(body).find("game")
        self.assertEqual(game.findtext("path"), "./Game.sfc")
        self.assertIsNone(game.find("name"))
        self.assertIsNone(game.find("sortname"))

    def test_remove_games_200_still_prunes_gamelist_file(self):
        # EmulationStation removes the game from memory on 200 but does not
        # rewrite gamelist.xml, so the file must be pruned as well.
        gamelist = self.root / "gamelist.xml"
        gamelist.write_text(GAMELIST_XML, encoding="utf-8")
        self.assertTrue(
            self.es.remove_games("snes", ["Game.sfc"], gamelist_path=gamelist)
        )
        games = ET.parse(gamelist).getroot().findall("game")
        self.assertEqual([game.findtext("path") for game in games], ["./Other.sfc"])
        self.assertEqual([game.findtext("name") for game in games], ["Other"])

    def test_remove_games_204_falls_back_to_gamelist_file(self):
        # EmulationStation answers 204 when it removed nothing, so edit the
        # gamelist ourselves, exactly as for a 404.
        self.stub.status = 204
        gamelist = self.root / "gamelist.xml"
        gamelist.write_text(GAMELIST_XML, encoding="utf-8")
        self.assertTrue(
            self.es.remove_games("snes", ["Game.sfc"], gamelist_path=gamelist)
        )
        games = ET.parse(gamelist).getroot().findall("game")
        self.assertEqual([game.findtext("path") for game in games], ["./Other.sfc"])
        self.assertEqual([game.findtext("name") for game in games], ["Other"])
        self.assertIsNone(games[0].find("image"))
        self.assertEqual(
            [entry.name for entry in self.root.iterdir()], ["gamelist.xml"]
        )

    def test_remove_games_204_without_file(self):
        # A 204 counts as success when a gamelist path is given, even if the
        # file does not exist (nothing to prune); without a path only 200 does.
        self.stub.status = 204
        self.assertFalse(self.es.remove_games("snes", ["Game.sfc"]))
        self.assertTrue(
            self.es.remove_games(
                "snes", ["Game.sfc"], gamelist_path=self.root / "gamelist.xml"
            )
        )
        self.assertFalse((self.root / "gamelist.xml").exists())

    def test_remove_games_204_without_gamelist_path_is_false(self):
        self.stub.status = 204
        self.assertFalse(
            self.es.remove_games("snes", ["Game.sfc"], gamelist_path=None)
        )

    def test_remove_games_404_falls_back_to_gamelist_file(self):
        self.stub.status = 404
        gamelist = self.root / "gamelist.xml"
        gamelist.write_text(GAMELIST_XML, encoding="utf-8")
        self.assertTrue(
            self.es.remove_games("snes", ["Game.sfc"], gamelist_path=gamelist)
        )
        games = ET.parse(gamelist).getroot().findall("game")
        self.assertEqual([game.findtext("path") for game in games], ["./Other.sfc"])
        self.assertEqual([game.findtext("name") for game in games], ["Other"])
        self.assertIsNone(games[0].find("image"))
        self.assertEqual(
            [entry.name for entry in self.root.iterdir()], ["gamelist.xml"]
        )

    def test_remove_games_404_without_file_is_false(self):
        self.stub.status = 404
        self.assertFalse(self.es.remove_games("snes", ["Game.sfc"]))
        self.assertFalse(
            self.es.remove_games(
                "snes", ["Game.sfc"], gamelist_path=self.root / "gamelist.xml"
            )
        )

    def test_remove_games_404_without_match_keeps_file(self):
        self.stub.status = 404
        gamelist = self.root / "gamelist.xml"
        gamelist.write_text(GAMELIST_XML, encoding="utf-8")
        self.assertFalse(
            self.es.remove_games("snes", ["Absent.sfc"], gamelist_path=gamelist)
        )
        self.assertEqual(gamelist.read_text(encoding="utf-8"), GAMELIST_XML)

    def test_remove_games_404_matches_path_without_dot_slash(self):
        self.stub.status = 404
        gamelist = self.root / "gamelist.xml"
        gamelist.write_text(
            '<?xml version="1.0"?>\n<gameList>\n'
            "  <game><path>Game.sfc</path><name>Game</name></game>\n"
            "  <game><path>./Other.sfc</path><name>Other</name></game>\n"
            "</gameList>\n",
            encoding="utf-8",
        )
        self.assertTrue(
            self.es.remove_games("snes", ["Game.sfc"], gamelist_path=gamelist)
        )
        games = ET.parse(gamelist).getroot().findall("game")
        self.assertEqual([game.findtext("path") for game in games], ["./Other.sfc"])


class ReloadAndMessageTests(EsApiTestCase):
    def test_reload(self):
        self.assertTrue(self.es.reload())
        method, path, _, _ = self._request()
        self.assertEqual(method, "GET")
        self.assertEqual(path, "/reloadgames")

    def test_reload_false_on_error(self):
        self.stub.status = 500
        self.assertFalse(self.es.reload())

    def test_message(self):
        self.assertTrue(self.es.message("Subida lista"))
        method, path, headers, body = self._request()
        self.assertEqual(method, "POST")
        self.assertEqual(path, "/messagebox")
        self.assertEqual(headers["Content-Type"], "text/plain")
        self.assertEqual(body, "Subida lista".encode("utf-8"))

    def test_message_false_on_error(self):
        self.stub.status = 500
        self.assertFalse(self.es.message("Subida lista"))


class DisabledTests(unittest.TestCase):
    def test_disabled_never_connects(self):
        stub = _StubEs()
        self.addCleanup(stub.close)
        root = _temp_dir(self)
        gamelist = root / "gamelist.xml"
        gamelist.write_text(GAMELIST_XML, encoding="utf-8")
        es = EsApi(base_url=stub.base_url, enabled=False)
        self.assertFalse(es.add_games("snes", ["Game.sfc"]))
        self.assertFalse(
            es.remove_games("snes", ["Game.sfc"], gamelist_path=gamelist)
        )
        self.assertFalse(es.reload())
        self.assertFalse(es.message("Subida lista"))
        self.assertEqual(stub.requests, [])
        self.assertEqual(gamelist.read_text(encoding="utf-8"), GAMELIST_XML)


class NeverRaisesTests(unittest.TestCase):
    def test_never_raises_on_bad_url(self):
        es = EsApi(base_url="not-a-url")
        self.assertFalse(es.add_games("snes", ["Game.sfc"]))
        self.assertFalse(es.remove_games("snes", ["Game.sfc"]))
        self.assertFalse(es.reload())
        self.assertFalse(es.message("Subida lista"))


if __name__ == "__main__":
    unittest.main()
