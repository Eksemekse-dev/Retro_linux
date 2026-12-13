#!/usr/bin/env bash
# Build only the iPhone tethering module (ipheth.ko) for the vendor kernel,
# from the same sources and configuration as the KNULLI Wi-Fi module.
# The kernel image itself is never replaced.
set -euo pipefail

[[ $# -eq 3 ]] || { echo "Usage: $0 KERNEL_DIR KERNEL_CONFIG OUTPUT_KO" >&2; exit 2; }
kernel="$(realpath "$1")"
config="$(realpath "$2")"
output="$(realpath -m "$3")"
cross="${CROSS_COMPILE:?Set CROSS_COMPILE to the Buildroot AArch64 toolchain prefix}"

cp "$config" "$kernel/.config"
"$kernel/scripts/config" --file "$kernel/.config" --module USB_IPHETH
build() { make -C "$kernel" ARCH=arm64 CROSS_COMPILE="$cross" "$@"; }
build olddefconfig
grep -qx 'CONFIG_USB_IPHETH=m' "$kernel/.config"
# vmlinux first: its symbol checksums (Module.symvers) go into the module.
build -j"$(nproc)" vmlinux
build -j"$(nproc)" modules_prepare
build -j"$(nproc)" M=drivers/net/usb modules
cp "$kernel/drivers/net/usb/ipheth.ko" "$output"
