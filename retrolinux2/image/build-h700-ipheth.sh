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
build olddefconfig
grep -qx 'CONFIG_USB_IPHETH=m' "$kernel/.config"
build -j"$(nproc)" modules_prepare
# The module needs the symbol checksums of the kernel sources. The public
# sources lack some vendor drivers that this configuration names, so build
# what can be built (-k) and collect the checksums from the object files.
if ! build -k -j"$(nproc)" vmlinux > "$kernel/vmlinux.log" 2>&1; then
    errors="$(grep -E 'error:|Error [0-9]|No rule to make' "$kernel/vmlinux.log" | head -n 8 |
        cut -c1-200 | sed 's/%/%25/g' | awk '{printf "%s%%0A", $0}')"
    echo "::warning title=Kernel sources are incomplete::$errors"
    find "$kernel" -name '*.o' ! -name 'vmlinux*' -print0 |
        xargs -0 "${cross}nm" 2>/dev/null |
        awk '$2 == "A" && $3 ~ /^__crc_/ && !seen[$3]++ {
            printf "0x%s\t%s\tvmlinux\tEXPORT_SYMBOL\n", substr($1, length($1) - 7), substr($3, 7) }' \
        > "$kernel/Module.symvers"
    echo "Collected $(wc -l < "$kernel/Module.symvers") symbol checksums."
fi
build -j"$(nproc)" M=drivers/net/usb modules
python3 "$here/vendor_kernel.py" check "$boot" "$kernel/drivers/net/usb/ipheth.ko"
cp "$kernel/drivers/net/usb/ipheth.ko" "$output"
