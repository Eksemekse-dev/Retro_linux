#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PROJECT="$ROOT/retrolinux2"
EXTERNAL="$PROJECT/external"

fail() {
  echo "ERROR: $*" >&2
  exit 1
}

for file in \
  "$PROJECT/README.md" \
  "$ROOT/docs/retrolinux2-architecture.md" \
  "$EXTERNAL/external.desc" \
  "$EXTERNAL/external.mk" \
  "$EXTERNAL/Config.in" \
  "$EXTERNAL/package/retro-ui/Config.in" \
  "$EXTERNAL/package/retro-ui/retro-ui.mk" \
  "$PROJECT/frontend/main.py"; do
  [[ -s "$file" ]] || fail "Required Retro Linux 2.0 file is missing or empty: $file"
done

grep -q '^name: RETROLINUX2$' "$EXTERNAL/external.desc" \
  || fail "Buildroot external tree name is incorrect"
grep -q 'BR2_PACKAGE_PYTHON3' "$EXTERNAL/package/retro-ui/Config.in" \
  || fail "Frontend package does not depend on Python 3"
grep -q 'BR2_PACKAGE_SDL2' "$EXTERNAL/package/retro-ui/Config.in" \
  || fail "Frontend package does not select SDL2"
grep -q 'BR2_PACKAGE_SDL2_TTF' "$EXTERNAL/package/retro-ui/Config.in" \
  || fail "Frontend package does not select SDL2_ttf"

if grep -Rqi 'python-pygame\|BR2_PACKAGE_PYTHON_PYGAME' "$PROJECT"; then
  fail "Removed Buildroot python-pygame dependency must not be used"
fi

python3 -m py_compile "$PROJECT/frontend/main.py"
echo "Retro Linux 2.0 scaffold validation passed."
echo "This is static validation only; it does not build or boot firmware."
