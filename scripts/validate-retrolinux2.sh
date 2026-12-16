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
  "$EXTERNAL/package/mali-g31-fbdev/mali-g31-fbdev.mk" \
  "$PROJECT/frontend/main.py" \
  "$PROJECT/frontend/app_runner.py" \
  "$PROJECT/frontend/http_socks_bridge.py" \
  "$PROJECT/frontend/ios_files_agent.py" \
  "$PROJECT/frontend/retroui/netcheck.py" \
  "$PROJECT/scripts/x11-launch.sh" \
  "$PROJECT/scripts/browser.sh" \
  "$EXTERNAL/board/overlay/etc/init.d/S24adbd" \
  "$EXTERNAL/board/overlay/usr/sbin/retro-usb-mode" \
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

grep -q 'BR2_PACKAGE_MALI_G31_FBDEV' "$EXTERNAL/Config.in" \
  || fail "Mali-G31 package is not part of the external tree"

if grep -Eq '^BR2_PACKAGE_(PPSSPP|RETROARCH|RETRORUN|LIBRETRO_[A-Z0-9_]+)=y' \
  "$EXTERNAL/configs/retrolinux2_rg35xxplus_defconfig"; then
  fail "Emulator builds are disabled; the defconfig must not enable one"
fi

if grep -RqiE 'BR2_PACKAGE_PYTHON_PYGAME|select[[:space:]]+python-pygame' "$PROJECT"; then
  fail "Removed Buildroot python-pygame dependency must not be selected"
fi

python3 -m py_compile "$PROJECT/frontend/main.py" \
  "$PROJECT/frontend/app_runner.py" \
  "$PROJECT/frontend/emulator_manager.py" \
  "$PROJECT/frontend/http_socks_bridge.py" \
  "$PROJECT/frontend/ios_files_agent.py"

bash -n "$PROJECT/ports/examples/hello/run.sh"
bash -n "$PROJECT/scripts/refresh-port-permissions.sh"
bash -n "$PROJECT/scripts/x11-launch.sh"
bash -n "$PROJECT/scripts/browser.sh"
bash -n "$PROJECT/scripts/run-app.sh"

for script in "$PROJECT"/image/*.sh "$PROJECT"/tests/*.sh "$EXTERNAL"/board/post-build.sh \
  "$EXTERNAL"/board/overlay/etc/init.d/S* "$EXTERNAL"/board/overlay/usr/sbin/*; do
  bash -n "$script" || fail "Syntax error in $script"
done

for source in "$PROJECT"/frontend/retroui/*.py "$PROJECT"/tests/*.py "$PROJECT"/image/*.py; do
  python3 -m py_compile "$source" || fail "Syntax error in $source"
done

PYTHONPATH="$PROJECT" python3 -m unittest discover -s "$PROJECT/tests" -p 'test_*.py' -v

make -C "$PROJECT/retrorun" >/dev/null || fail "retrorun does not compile"
ui_shots="$(mktemp -d)"
python3 "$PROJECT/tests/xsession_test.py" || fail "X session test failed"
python3 "$PROJECT/tests/xsession_restart_test.py" || fail "X session restart test failed"
python3 "$PROJECT/tests/keyboard_test.py" || fail "keyboard test failed"
python3 "$PROJECT/tests/appextract_test.py" || fail "AppImage unpacking test failed"
python3 "$PROJECT/tests/ui_test.py" "$ui_shots" || fail "Launcher UI test failed"
python3 "$PROJECT/tests/mapper_test.py" || fail "Button mapper test failed"
python3 "$PROJECT/tests/appimage_test.py" || fail "AppImage test failed"
rm -rf "$ui_shots"
make -C "$PROJECT/retrorun" clean >/dev/null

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

echo "Retro Linux 2.0 source validation passed."
