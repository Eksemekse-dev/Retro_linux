#!/bin/sh
# Convenience entry point for the Retro Linux X11 application launcher.
set -eu

APP_RUNNER=${RETRO_APP_RUNNER:-/usr/lib/retro-linux/app_runner.py}
if [ ! -f "$APP_RUNNER" ]; then
    SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
    PROJECT_RUNNER="$SCRIPT_DIR/../frontend/app_runner.py"
    if [ -f "$PROJECT_RUNNER" ]; then
        APP_RUNNER=$PROJECT_RUNNER
    else
        echo "Retro Linux app launcher: app_runner.py was not installed." >&2
        exit 127
    fi
fi

exec python3 "$APP_RUNNER" "$@"
