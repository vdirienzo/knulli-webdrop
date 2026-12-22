#!/bin/sh
# EmulationStation Tools entry for KNULLI WebDrop.
#
# Starts the on-demand app: one process owns the HTTP server and the QR screen.
exec /usr/bin/python3 /userdata/system/tools/knulli-webdrop/tools/show_url.py
