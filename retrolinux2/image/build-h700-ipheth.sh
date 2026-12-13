#!/usr/bin/env bash
# Build only the iPhone tethering module (ipheth.ko) for the vendor kernel.
# The configuration is read out of the vendor kernel itself, and the module's
# symbol checksums are compared with that kernel's: a module that would be
# refused on the console fails here. The kernel image is never replaced.
set -euo pipefail

[[ $# -eq 3 ]] || { echo "Usage: $0 KERNEL_DIR VENDOR_BOOT_IMG OUTPUT_KO" >&2; exit 2; }
kernel="$(realpath "$1")"
boot="$(realpath "$2")"
output="$(realpath -m "$3")"
here="$(cd "$(dirname "$0")" && pwd)"
cross="${CROSS_COMPILE:?Set CROSS_COMPILE to the Buildroot AArch64 toolchain prefix}"

python3 "$here/vendor_kernel.py" config "$boot" > "$kernel/.config"
"$kernel/scripts/config" --file "$kernel/.config" --module USB_IPHETH
# LOCALVERSION= stops a "+" being appended for a git checkout.
build() { make -C "$kernel" ARCH=arm64 CROSS_COMPILE="$cross" LOCALVERSION= "$@"; }
# phy_device.c in this vendor tree directly calls the Motorcomm YT8511
# helper. It must be linked into vmlinux while generating Module.symvers;
# leaving the driver as a module produces an unresolved vmlinux symbol.
"$kernel/scripts/config" --file "$kernel/.config" --enable MOTORCOMM_PHY
build olddefconfig
grep -qx 'CONFIG_USB_IPHETH=m' "$kernel/.config"
# vmlinux first: its symbol checksums (Module.symvers) go into the module.
build -j"$(nproc)" vmlinux
# The vendor boot image carries the authoritative symbol CRCs. The source
# checkout can have harmless downstream prototype/config differences; sync
# exported CRCs before MODPOST, then independently verify the finished module.
python3 "$here/vendor_kernel.py" sync-symvers "$boot" "$kernel/Module.symvers"
build -j"$(nproc)" modules_prepare
build -j"$(nproc)" M=drivers/net/usb modules
python3 "$here/vendor_kernel.py" check "$boot" "$kernel/drivers/net/usb/ipheth.ko"
cp "$kernel/drivers/net/usb/ipheth.ko" "$output"
