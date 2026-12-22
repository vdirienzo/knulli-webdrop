#!/bin/sh
# EmulationStation Tools entry for KNULLI WebDrop.
#
# Makes sure the web app is running and then shows its address and token on
# the console screen, so that a phone or a PC on the same network can open it.
/userdata/system/services/knulliwebdrop start >/dev/null 2>&1
exec /usr/bin/python3 /userdata/system/tools/knulli-webdrop/tools/show_url.py
