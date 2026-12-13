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

grep -q '^BR2_PACKAGE_BATOCERA_TARGET_H700=y$' "$UPSTREAM/configs/knulli-h700.board" \
  || fail "H700 Buildroot target flag is missing"

make_vars="$(make -s -C "$UPSTREAM" vars)"
grep -Eq '^Supported targets:.*(^|[[:space:]])h700([[:space:]]|$)' <<<"$make_vars" \
  || fail "KNULLI Makefile does not advertise the h700 target"

echo "Target validation passed: Anbernic RG35XX Plus board profile exists and KNULLI advertises the H700 build target."
echo "This validates source layout only; it does not prove device-specific assets are selected in the generated image."
echo "No firmware build or hardware test is performed."
