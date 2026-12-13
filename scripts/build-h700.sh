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

MAKE_VARS="$(make -s -C "$UPSTREAM" vars "$@")"
grep -Eq '^Supported targets:.*(^|[[:space:]])h700([[:space:]]|$)' <<<"$MAKE_VARS" \
  || fail "The pinned KNULLI revision does not advertise the h700 target"

BUILD_ROOT="$(sed -n 's/^Build directory:[[:space:]]*//p' <<<"$MAKE_VARS")"
[[ -n "$BUILD_ROOT" ]] || fail "Could not determine the upstream build directory"

# KNULLI's Docker run wrapper unconditionally requests a pseudo-TTY (-t).
# GitHub Actions runners are non-interactive, so strip -t only from docker run.
# Preserve -t on docker build, where it specifies the image tag.
DOCKER_BIN="$(command -v docker)"
DOCKER_WRAPPER_DIR="$(mktemp -d)"
trap 'rm -rf "$DOCKER_WRAPPER_DIR"' EXIT
DOCKER_WRAPPER="$DOCKER_WRAPPER_DIR/docker"
export DOCKER_BIN
cat > "$DOCKER_WRAPPER" <<'DOCKER_WRAPPER_SCRIPT'
#!/usr/bin/env bash
set -euo pipefail
if [[ "${1:-}" == "run" ]]; then
  command="$1"
  shift
  args=("$command")
  for arg in "$@"; do
    if [[ "$arg" != "-t" ]]; then
      args+=("$arg")
    fi
  done
  exec "$DOCKER_BIN" "${args[@]}"
fi
exec "$DOCKER_BIN" "$@"
DOCKER_WRAPPER_SCRIPT
chmod +x "$DOCKER_WRAPPER"

# Docker creates missing bind-mount source directories as root. KNULLI runs
# Buildroot inside the container with the host UID/GID, so create its writable
# host-side cache directories before the first container invocation.
mkdir -p "$UPSTREAM/dl" "$UPSTREAM/buildroot-ccache"
chmod u+rwx "$UPSTREAM/dl" "$UPSTREAM/buildroot-ccache"

# Build the pinned KNULLI toolchain container locally. The upstream default
# dependency tries to pull knulli/knulli-build:latest, which is not publicly
# available to GitHub-hosted runners.
echo "Building the KNULLI build container from the pinned upstream Dockerfile."
make -C "$UPSTREAM" build-docker-image BATCH_MODE=1 DOCKER="$DOCKER_WRAPPER" "$@"

bash "$ROOT/scripts/enable-iphone-usb.sh" "$UPSTREAM"

cat <<'NOTICE'
Configuring the upstream H700 build in non-interactive Docker batch mode and
checking its resolved device list. The build will proceed only if the generated
Buildroot configuration includes the RG35XX Plus image target and its
device-specific boot package definition.
NOTICE

make -C "$UPSTREAM" h700-config BATCH_MODE=1 DOCKER="$DOCKER_WRAPPER" "$@"

BUILD_CONFIG="$BUILD_ROOT/h700/.config"
[[ -s "$BUILD_CONFIG" ]] || fail "Generated Buildroot configuration is missing: $BUILD_CONFIG"

grep -Fq 'BR2_PACKAGE_BATOCERA_TARGET_H700=y' "$BUILD_CONFIG" \
  || fail "Generated Buildroot configuration does not enable the H700 target"
grep -Eq '^BR2_TARGET_KNULLI_IMAGES="[^"]*allwinner/h700/rg35xx-plus([[:space:]]|")' "$BUILD_CONFIG" \
  || fail "Generated Buildroot configuration does not include the RG35XX Plus image target"

echo "Verified generated configuration includes allwinner/h700/rg35xx-plus."
echo "Starting the upstream H700 build. The build produces multiple H700 device images."

make -C "$UPSTREAM" h700-build BATCH_MODE=1 DOCKER="$DOCKER_WRAPPER" "$@"
