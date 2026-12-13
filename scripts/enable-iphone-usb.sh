#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 ]]; then
  echo "Usage: $0 <path-to-knulli-linux>" >&2
  exit 2
fi

KNULLI_ROOT="$1"
KERNEL_CONFIG="$KNULLI_ROOT/board/allwinner/h700/linux-sunxi64-legacy.config"

fail() {
  echo "ERROR: $*" >&2
  exit 1
}

[[ -d "$KNULLI_ROOT" ]] || fail "KNULLI source directory does not exist: $KNULLI_ROOT"
[[ -f "$KERNEL_CONFIG" ]] || fail "H700 kernel config not found: $KERNEL_CONFIG"

grep -Fqx 'CONFIG_USB_NET_DRIVERS=y' "$KERNEL_CONFIG" \
  || fail "H700 kernel config does not enable USB network drivers"
grep -Fqx 'CONFIG_USB_USBNET=y' "$KERNEL_CONFIG" \
  || fail "H700 kernel config does not enable the USB networking framework"

symbol_count="$(grep -Ec '^(CONFIG_USB_IPHETH=(y|m)|# CONFIG_USB_IPHETH is not set)$' "$KERNEL_CONFIG" || true)"
[[ "$symbol_count" -eq 1 ]] || fail "Expected exactly one CONFIG_USB_IPHETH setting in $KERNEL_CONFIG"

if grep -Fqx 'CONFIG_USB_IPHETH=y' "$KERNEL_CONFIG"; then
  echo "Apple iPhone USB Ethernet support is already enabled in the H700 kernel config."
elif grep -Fqx '# CONFIG_USB_IPHETH is not set' "$KERNEL_CONFIG"; then
  sed -i 's/^# CONFIG_USB_IPHETH is not set$/CONFIG_USB_IPHETH=y/' "$KERNEL_CONFIG"
elif grep -Fqx 'CONFIG_USB_IPHETH=m' "$KERNEL_CONFIG"; then
  sed -i 's/^CONFIG_USB_IPHETH=m$/CONFIG_USB_IPHETH=y/' "$KERNEL_CONFIG"
fi

grep -Fqx 'CONFIG_USB_IPHETH=y' "$KERNEL_CONFIG" \
  || fail "Could not enable the built-in Apple iPhone USB Ethernet driver"

echo "Enabled CONFIG_USB_IPHETH=y in the H700 kernel configuration."
echo "The KNULLI submodule working tree now contains a local kernel-config change."
