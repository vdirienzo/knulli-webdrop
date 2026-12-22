"""Client for the local HTTP API of EmulationStation.

The console runs EmulationStation with --gamelist-only, so a ROM only shows up
once EmulationStation is told about it. Every method here reports whether
EmulationStation accepted the request and never raises: an upload must not fail
because the front end is down or restarting.
"""

import functools
import os
import shutil
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from uuid import uuid4


def _never_raises(method):
    """Turn any unexpected exception of a public method into a False result."""

    @functools.wraps(method)
    def wrapper(*args, **kwargs):
        try:
            return method(*args, **kwargs)
        except Exception:
            return False

    return wrapper


def _gamelist_body(names, with_name: bool) -> bytes:
    """The partial gamelist that addgames and removegames expect."""
    root = ET.Element("gameList")
    for name in names:
        game = ET.SubElement(root, "game")
        ET.SubElement(game, "path").text = f"./{name}"
        if with_name:
            base = os.path.splitext(name)[0]
            ET.SubElement(game, "name").text = base
            # EmulationStation discards a game whose only metadata is the
            # default display name; a matching sortname keeps the node while
            # leaving the display name and the order unchanged.
            ET.SubElement(game, "sortname").text = base
    return b'<?xml version="1.0"?>\n' + ET.tostring(
        root, encoding="utf-8", xml_declaration=False
    )


def _prune_gamelist(gamelist_path: Path, names) -> bool:
    """Drop the named games from a gamelist.xml; True when the file was rewritten."""
    if not gamelist_path.is_file():
        return False
    tree = ET.parse(gamelist_path)
    root = tree.getroot()
    wanted = set(names)
    removed = 0
    for game in root.findall("game"):
        path = game.findtext("path") or ""
        if path.removeprefix("./") in wanted:
            root.remove(game)
            removed += 1
    if not removed:
        return False
    _write_atomically(tree, gamelist_path)
    return True


def _write_atomically(tree: ET.ElementTree, path: Path) -> None:
    """Write `tree` next to `path` and rename it over it, keeping its mode."""
    temporary = path.with_name(f"{path.name}.{uuid4().hex}.tmp")
    try:
        with open(temporary, "wb") as handle:
            tree.write(handle, encoding="utf-8", xml_declaration=True)
            handle.flush()
            os.fsync(handle.fileno())
        shutil.copymode(path, temporary)
        os.replace(temporary, path)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


class EsApi:
    """Tells EmulationStation about the ROMs this app adds, moves or removes."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:1234",
        timeout: float = 5.0,
        enabled: bool = True,
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.enabled = enabled

    def _send(
        self, path: str, data: bytes | None = None, content_type: str | None = None
    ) -> int | None:
        """Send one request; return its status code, or None if it never arrived."""
        if not self.enabled:
            return None
        headers = {"Content-Type": content_type} if content_type else {}
        request = urllib.request.Request(
            self.base_url + path,
            data=data,
            headers=headers,
            method="POST" if data is not None else "GET",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return response.status
        except urllib.error.HTTPError as error:
            error.close()
            return error.code
        except Exception:
            return None

    @_never_raises
    def add_games(self, system_id, names) -> bool:
        """Ask EmulationStation to add these games to a system.

        EmulationStation answers 204 when it added or updated nothing (the
        system is already loaded and the file is not in its file map, or the
        extension does not belong to the system), so only 200 and 201 count.
        """
        status = self._send(
            f"/addgames/{system_id}",
            data=_gamelist_body(names, with_name=True),
            content_type="application/xml",
        )
        return status in (200, 201)

    @_never_raises
    def remove_games(
        self, system_id, names, gamelist_path: Path | None = None
    ) -> bool:
        """Forget these games, and keep the gamelist file in step.

        EmulationStation removes a game from memory but does not rewrite
        gamelist.xml, so when `gamelist_path` is given the file is always
        pruned, whatever the status. Without it only a 200 counts.
        """
        names = list(names)
        if not self.enabled:
            return False
        status = self._send(
            f"/removegames/{system_id}",
            data=_gamelist_body(names, with_name=False),
            content_type="application/xml",
        )
        if gamelist_path is None:
            return status == 200
        try:
            pruned = _prune_gamelist(gamelist_path, names)
        except Exception:
            pruned = False
        return status in (200, 204) or pruned

    @_never_raises
    def reload(self) -> bool:
        """Ask EmulationStation to reload every gamelist."""
        return self._send("/reloadgames") == 200

    @_never_raises
    def message(self, text: str) -> bool:
        """Show a message box on the console screen."""
        return self._send(
            "/messagebox", data=text.encode("utf-8"), content_type="text/plain"
        ) == 200
