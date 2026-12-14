#!/bin/sh
# Convenience entry point for the Retro Linux X11 application launcher.
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
FRONTEND_DIR=$(CDPATH= cd -- "$SCRIPT_DIR/../frontend" && pwd)

exec python3 "$FRONTEND_DIR/app_runner.py" "$@"
