#!/usr/bin/env bash
#
# Run KNULLI WebDrop locally on this PC for testing.
#
# It uses isolated folders under .local/ (ignored by git), generates a local
# es_systems.cfg from the test fixture and starts the headless web server
# without EmulationStation. Open the URL it prints in a browser.
#
# Environment overrides:
#   HOST=127.0.0.1 PORT=8080 PYTHON=python3 LOCAL_DIR=.local
#   PORT must be between 1024 and 65535 and not 1234 (EmulationStation API).
#
# Extra arguments are passed to `python3 -m knulli_webdrop` (for example
# `./run.sh --screen` on a PC with SDL2, or `./run.sh --check`).

set -eu

ROOT=$(cd "$(dirname "$0")" && pwd)
cd "$ROOT"

PYTHON=${PYTHON:-python3}
HOST=${HOST:-127.0.0.1}
PORT=${PORT:-8080}
LOCAL_DIR=${LOCAL_DIR:-"$ROOT/.local"}
ROMS=${ROMS:-"$LOCAL_DIR/roms"}
STATE=${STATE:-"$LOCAL_DIR/state"}
RUNTIME=${RUNTIME:-"$LOCAL_DIR/run"}
LOG=${LOG:-"$LOCAL_DIR/knulli-webdrop.log"}
ES_CFG="$LOCAL_DIR/es_systems.local.cfg"
FIXTURE="$ROOT/tests/fixtures/es_systems.cfg"

case "$PORT" in
    '' | *[!0-9]*)
        printf 'ERROR: PORT must be a number, got %s\n' "$PORT" >&2
        exit 2
        ;;
esac
if [ "$PORT" -lt 1024 ] || [ "$PORT" -gt 65535 ]; then
    printf 'ERROR: PORT must be between 1024 and 65535, got %s\n' "$PORT" >&2
    exit 2
fi
if [ "$PORT" -eq 1234 ]; then
    printf 'ERROR: PORT 1234 is reserved by EmulationStation; choose another port\n' >&2
    exit 2
fi

mkdir -p "$ROMS" "$STATE" "$RUNTIME"

"$PYTHON" - "$FIXTURE" "$ES_CFG" "$ROMS" <<'PY'
import sys
from pathlib import Path

fixture, target, roms = map(Path, sys.argv[1:4])
text = fixture.read_text(encoding="utf-8").replace("/userdata/roms", str(roms))
target.write_text(text, encoding="utf-8")
PY

CONFIG="$STATE/config.json"
if [ ! -f "$CONFIG" ]; then
    printf '{"schema": 1, "port": %s, "pin_enabled": false, "language": "es", "theme": "cyberpunk"}\n' \
        "$PORT" > "$CONFIG"
fi

# Support both the v2 CLI (with runtime/log flags) and the older v1 CLI so the
# script can be used while the v2 integration is still in progress.
HELP=$("$PYTHON" -m knulli_webdrop --help 2>&1 || true)
EXTRA=""
case "$HELP" in
    *--runtime-dir*) EXTRA="$EXTRA --runtime-dir $RUNTIME" ;;
esac
case "$HELP" in
    *--log-file*) EXTRA="$EXTRA --log-file $LOG" ;;
esac

printf 'KNULLI WebDrop local test\n'
printf '  ROMs:  %s\n' "$ROMS"
printf '  State: %s\n' "$STATE"
printf '  URL:   http://%s:%s/\n' "$HOST" "$PORT"
printf '  (Ctrl+C stops the server)\n\n'

# shellcheck disable=SC2086
exec "$PYTHON" -m knulli_webdrop \
    --host "$HOST" \
    --port "$PORT" \
    --roms "$ROMS" \
    --state-dir "$STATE" \
    --es-systems "$ES_CFG" \
    --no-es \
    $EXTRA \
    "$@"
