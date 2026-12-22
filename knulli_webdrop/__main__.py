"""Entry point: python3 -m knulli_webdrop."""

import argparse
import os
import secrets
import signal
import socket
import sys
import threading
from pathlib import Path

from .classify import Classifier
from .esapi import EsApi
from .server import Settings, build_server
from .storage import Storage
from .systems import load_system_table


def parse_args(argv=None):
    defaults = Settings()
    parser = argparse.ArgumentParser(
        prog="knulli-webdrop",
        description="Receive ROM files from a browser and place them by system.",
    )
    parser.add_argument("--host", default=defaults.host, help="address to listen on")
    parser.add_argument("--port", type=int, default=defaults.port, help="port to listen on")
    parser.add_argument(
        "--roms", dest="roms_root", type=Path, default=defaults.roms_root,
        help="root of the ROM folders",
    )
    parser.add_argument(
        "--es-systems", type=Path, default=defaults.es_systems,
        help="path of es_systems.cfg",
    )
    parser.add_argument(
        "--user-es-dir", type=Path, default=defaults.user_es_dir,
        help="directory with the user's es_systems_*.cfg overrides",
    )
    parser.add_argument(
        "--state-dir", type=Path, default=defaults.state_dir,
        help="directory for the token and the staging folder",
    )
    parser.add_argument(
        "--es-api", default=defaults.es_api,
        help="base URL of the EmulationStation HTTP API",
    )
    parser.add_argument(
        "--no-es", action="store_true",
        help="do not talk to EmulationStation",
    )
    args = parser.parse_args(argv)
    return Settings(
        host=args.host,
        port=args.port,
        roms_root=args.roms_root,
        es_systems=args.es_systems,
        user_es_dir=args.user_es_dir,
        state_dir=args.state_dir,
        es_api=args.es_api,
        es_enabled=not args.no_es,
    )


def system_table_paths(settings: Settings) -> list[Path]:
    """The system cfg files that exist, in increasing precedence order."""
    candidates = [settings.es_systems]
    if settings.user_es_dir.is_dir():
        candidates.extend(sorted(settings.user_es_dir.glob("es_systems_*.cfg")))
    return [path for path in candidates if path.is_file()]


def load_or_create_token(state_dir: Path) -> str:
    """Read the state token, creating it with mode 0600 when it is missing."""
    state_dir.mkdir(parents=True, exist_ok=True)
    token_path = state_dir / "token"
    try:
        token = token_path.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        token = ""
    if token:
        return token
    token = secrets.token_urlsafe(24)
    descriptor = os.open(
        token_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600
    )
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(token)
    os.chmod(token_path, 0o600)
    return token


def display_host(host: str) -> str:
    """The address a user can open in a browser for a listening host."""
    if host not in ("0.0.0.0", "::", ""):
        return host
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # Connecting a UDP socket sends nothing: it only picks the route.
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


def main(argv=None) -> int:
    settings = parse_args(argv)

    paths = system_table_paths(settings)
    if not paths:
        print("knulli-webdrop: no se encontró es_systems.cfg.", file=sys.stderr)
        return 1
    try:
        table = load_system_table(paths, settings.roms_root)
    except ValueError as error:
        print(f"knulli-webdrop: {error}", file=sys.stderr)
        return 1

    token = load_or_create_token(settings.state_dir)
    storage = Storage(settings.roms_root, settings.state_dir / "staging")
    storage.cleanup_staging()
    classifier = Classifier(table)
    es = EsApi(base_url=settings.es_api, enabled=settings.es_enabled)
    server = build_server(
        settings,
        table=table,
        classifier=classifier,
        storage=storage,
        es=es,
        token=token,
    )

    port = server.server_address[1]
    print(
        f"http://{display_host(settings.host)}:{port}/?token={token}",
        flush=True,
    )

    def request_shutdown(signum, frame):
        # shutdown() waits for serve_forever in this thread, so call it aside.
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGINT, request_shutdown)
    signal.signal(signal.SIGTERM, request_shutdown)
    try:
        server.serve_forever()
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
