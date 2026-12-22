#!/usr/bin/env python3
"""Print the KNULLI WebDrop address and show it on the console screen.

The script is standalone on purpose: it runs from the Tools folder of the
console, so it imports the standard library only and never knulli_webdrop.
"""

import argparse
import socket
import urllib.request
from pathlib import Path

DEFAULT_STATE_DIR = "/userdata/system/tools/knulli-webdrop"
DEFAULT_PORT = 8080
DEFAULT_ES_API = "http://127.0.0.1:1234"

TITLE = "KNULLI WebDrop"
NO_TOKEN = "El servicio no está en marcha: no se encuentra el token."


def lan_address() -> str:
    """Return the address that other devices on the same network can reach."""
    try:
        # Connecting a UDP socket sends nothing: it only picks the route.
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def read_token(state_dir: Path) -> str | None:
    """Return the token written by the server, or None when it is unreadable."""
    try:
        token = (state_dir / "token").read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        return None
    return token or None


def show(text: str, es_api: str) -> None:
    """Send the text to the EmulationStation message box; failures are ignored."""
    request = urllib.request.Request(
        f"{es_api}/messagebox",
        data=text.encode("utf-8"),
        headers={"Content-Type": "text/plain"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            response.read()
    except Exception:
        # The screen message is a courtesy: never fail because of it.
        pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Show the KNULLI WebDrop address on the console screen."
    )
    parser.add_argument("--state-dir", type=Path, default=DEFAULT_STATE_DIR,
                        help="directory that holds the token file")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT,
                        help="port of the web app")
    parser.add_argument("--es-api", default=DEFAULT_ES_API,
                        help="base URL of the EmulationStation HTTP API")
    args = parser.parse_args(argv)

    token = read_token(args.state_dir)
    if token is None:
        text = f"{TITLE}\n{NO_TOKEN}"
        print(text)
        show(text, args.es_api)
        return 1

    text = f"{TITLE}\nhttp://{lan_address()}:{args.port}/?token={token}"
    print(text)
    show(text, args.es_api)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
