#!/usr/bin/env bash
# Apply safe Unix permissions to the Retro Linux 2.0 ports tree.
set -euo pipefail

PORTS_DIR="${1:-/userdata/ports}"

if [[ ! -d "$PORTS_DIR" ]]; then
  echo "Ports directory does not exist: $PORTS_DIR" >&2
  exit 1
fi

# Do not follow symlinks: only change actual directories and regular files.
find "$PORTS_DIR" -type d -exec chmod 0755 -- {} +
find "$PORTS_DIR" -type f -name '*.sh' -exec chmod 0755 -- {} +
find "$PORTS_DIR" -type f ! -name '*.sh' -exec chmod 0644 -- {} +

echo "Ports permissions refreshed: directories=0755, shell scripts=0755, other files=0644"
