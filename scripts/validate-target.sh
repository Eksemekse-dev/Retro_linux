#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
UPSTREAM="$ROOT/upstream/knulli-linux"

fail() {
  echo "ERROR: $*" >&2
  exit 1
}

[[ -d "$UPSTREAM/.git" || -f "$UPSTREAM/.git" ]] || fail "KNULLI submodule is not initialized"
[[ -d "$UPSTREAM/board/allwinner/h700/rg35xx-plus" ]] || fail "RG35XX Plus board profile is missing"
[[ -d "$UPSTREAM/board/allwinner/h700/rg35xx-plus/patches" ]] || fail "RG35XX Plus patches directory is missing"
[[ -f "$UPSTREAM/configs/knulli-h700.board" ]] || fail "KNULLI H700 board configuration is missing"
[[ -f "$UPSTREAM/Makefile" ]] || fail "KNULLI top-level Makefile is missing"
[[ -f "$UPSTREAM/scripts/config_device.sh" ]] || fail "KNULLI device selection helper is missing"

grep -q '^BR2_PACKAGE_BATOCERA_TARGET_H700=y$' "$UPSTREAM/configs/knulli-h700.board" \
  || fail "H700 Buildroot target flag is missing"

grep -q 'h700' < <(make -s -C "$UPSTREAM" vars) \
  || fail "KNULLI Makefile does not advertise an H700 build target"

grep -q '"rg35xx-plus"' "$UPSTREAM/scripts/config_device.sh" \
  || fail "KNULLI device helper does not list rg35xx-plus"

echo "Target validation passed: Anbernic RG35XX Plus / Allwinner H700."
echo "Note: this is a source/profile check, not a firmware build or hardware test."
