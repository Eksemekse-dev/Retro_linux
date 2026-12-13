#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
UPSTREAM="$ROOT/upstream/knulli-linux"

fail() {
  echo "ERROR: $*" >&2
  exit 1
}

[[ -d "$UPSTREAM" ]] || fail "KNULLI submodule directory is missing"
[[ -f "$UPSTREAM/Makefile" ]] || fail "KNULLI Makefile is missing; initialize the submodule first"
[[ -f "$UPSTREAM/configs/knulli-h700.board" ]] || fail "KNULLI H700 board configuration is missing"
command -v docker >/dev/null 2>&1 || fail "Docker is required by the upstream default build mode"

TARGETS="$(make -s -C "$UPSTREAM" vars)"
grep -Eq '^Supported targets:.*(^|[[:space:]])h700([[:space:]]|$)' <<<"$TARGETS" \
  || fail "The pinned KNULLI revision does not advertise the h700 target"

cat <<'NOTICE'
Starting the upstream H700 build target.
This is the SoC-family build path; it does not by itself prove that
RG35XX Plus-specific boot assets and overlays were selected.
Do not flash the output until device-profile integration is verified.
NOTICE

exec make -C "$UPSTREAM" h700-build "$@"
