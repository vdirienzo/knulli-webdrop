#!/usr/bin/env python3
"""Launch the KNULLI WebDrop app (QR screen + HTTP server) from the tools folder.

This file stays runnable from the installed app tree: it adds the app root
(the parent of this tools folder) to sys.path and calls the app entry point in
screen mode.
"""

import sys
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent.parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from knulli_webdrop.__main__ import main

if __name__ == "__main__":
    sys.exit(main(["--screen"]))
