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
  "$PROJECT/frontend/main.py" \
  "$PROJECT/frontend/app_runner.py" \
  "$PROJECT/frontend/emulator_manager.py" \
  "$PROJECT/scripts/run-app.sh" \
  "$PROJECT/tests/test_app_runner.py" \
  "$PROJECT/tests/test_emulator_manager.py" \
  "$PROJECT/tests/update-test.sh" \
  "$PROJECT/image/make-update.py" \
  "$PROJECT/external/board/overlay/usr/sbin/retro-update" \
  "$PROJECT/ports/README.md" \
  "$PROJECT/scripts/refresh-port-permissions.sh" \
  "$PROJECT/ports/examples/hello/run.sh" \
  "$PROJECT/ports/examples/hello/port.ini"; do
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

# The X11 base image contains the launcher and optional-emulator manager only.
# Emulator binaries, RetroArch and libretro cores are installed later by users.
if find "$EXTERNAL/package" -mindepth 2 -maxdepth 2 -type f \
    \( -name 'Config.in' -o -name '*.mk' \) \
    | grep -Ev '/retro-ui/'; then
  fail "The base Buildroot tree must not define bundled emulator packages"
fi
if grep -RqiE 'BR2_PACKAGE_(PPSSPP|RETROARCH|RETRORUN|LIBRETRO_[A-Z0-9_]+)|ppsspp\.mk|retroarch\.mk|libretro-[a-z0-9_-]+\.mk' "$EXTERNAL"; then
  fail "An emulator package is referenced by the base Buildroot configuration"
fi

if grep -RqiE 'BR2_PACKAGE_PYTHON_PYGAME|select[[:space:]]+python-pygame' "$PROJECT"; then
  fail "Removed Buildroot python-pygame dependency must not be selected"
fi

python3 -m py_compile "$PROJECT/frontend/main.py" "$PROJECT/frontend/app_runner.py" "$PROJECT/frontend/emulator_manager.py"
PYTHONPATH="$PROJECT" python3 -m unittest discover -s "$PROJECT/tests" -p 'test_*.py' -v
bash -n "$PROJECT/ports/examples/hello/run.sh"
bash -n "$PROJECT/scripts/refresh-port-permissions.sh"
bash -n "$PROJECT/scripts/run-app.sh"
bash -n "$PROJECT/tests/update-test.sh"
bash -n "$PROJECT/external/board/overlay/usr/sbin/retro-update"
bash "$PROJECT/tests/update-test.sh"

grep -q 'SDL_INIT_AUDIO' "$PROJECT/frontend/main.py" || fail "Frontend does not initialize SDL audio"
grep -q 'SDL_INIT_GAMECONTROLLER' "$PROJECT/frontend/main.py" || fail "Frontend does not initialize SDL game-controller input"
grep -q 'app_runner.py' "$EXTERNAL/package/retro-ui/retro-ui.mk" || fail "X11 application launcher is not installed by Buildroot"
grep -q 'emulator_manager.py' "$EXTERNAL/package/retro-ui/retro-ui.mk" || fail "Emulator manager is not installed by Buildroot"
grep -q '0755' "$PROJECT/ports/README.md" || fail "Safe executable permissions are not documented"

tmp_ports="$(mktemp -d)"
trap 'rm -rf "$tmp_ports"' EXIT
mkdir -p "$tmp_ports/category/nested-port"
printf '#!/bin/sh\nexit 0\n' > "$tmp_ports/top-level.sh"
printf '#!/bin/sh\nexit 0\n' > "$tmp_ports/category/nested-port/run.sh"
printf 'metadata\n' > "$tmp_ports/category/nested-port/port.ini"
chmod 0600 "$tmp_ports/top-level.sh" "$tmp_ports/category/nested-port/run.sh" "$tmp_ports/category/nested-port/port.ini"
bash "$PROJECT/scripts/refresh-port-permissions.sh" "$tmp_ports"
[[ "$(stat -c '%a' "$tmp_ports/top-level.sh")" == "755" ]] || fail "Top-level shell script is not executable"
[[ "$(stat -c '%a' "$tmp_ports/category/nested-port/run.sh")" == "755" ]] || fail "Nested shell script is not executable"
[[ "$(stat -c '%a' "$tmp_ports/category/nested-port/port.ini")" == "644" ]] || fail "Port metadata permissions are incorrect"
[[ "$(stat -c '%a' "$tmp_ports/category")" == "755" ]] || fail "Nested port directory permissions are incorrect"

echo "Retro Linux 2.0 scaffold validation passed."
echo "This is static validation only; it does not build or boot firmware."
