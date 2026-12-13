#!/usr/bin/env bash
set -euo pipefail

fail() {
  echo "ERROR: $*" >&2
  exit 1
}

usage() {
  echo "Usage: $0 <image-file>" >&2
  echo "Inspects an existing image file; it does not flash or modify it." >&2
  exit 2
}

[[ $# -eq 1 ]] || usage

IMAGE="$1"
[[ -f "$IMAGE" ]] || fail "Image file does not exist: $IMAGE"
[[ -s "$IMAGE" ]] || fail "Image file is empty: $IMAGE"

command -v file >/dev/null 2>&1 || fail "'file' is required"
command -v sha256sum >/dev/null 2>&1 || fail "'sha256sum' is required"

SIZE="$(wc -c < "$IMAGE" | tr -d '[:space:]')"
DESCRIPTION="$(file -b -- "$IMAGE")"
CHECKSUM="$(sha256sum -- "$IMAGE" | awk '{print $1}')"

printf 'Image: %s\n' "$IMAGE"
printf 'Size: %s bytes\n' "$SIZE"
printf 'File type: %s\n' "$DESCRIPTION"
printf 'SHA-256: %s\n' "$CHECKSUM"

cat <<'NOTICE'

Inspection only: this script does not verify RG35XX Plus compatibility,
validate the image contents, or flash the device. Confirm the image against
the build logs and device-specific KNULLI configuration before using it.
NOTICE
