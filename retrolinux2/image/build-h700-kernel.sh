#!/usr/bin/env bash
# Build an H700 kernel with iPhone USB tethering enabled and repack the stock
# boot image, preserving its ramdisk, DTB and boot arguments.
set -euo pipefail

[[ $# -eq 5 ]] || { echo "Usage: $0 KERNEL_DIR KERNEL_CONFIG STOCK_BOOT_IMG MKBOOTIMG_DIR OUTPUT_BOOT_IMG" >&2; exit 2; }
kernel="$(realpath "$1")"
config="$(realpath "$2")"
stock_boot="$(realpath "$3")"
mkbootimg_dir="$(realpath "$4")"
output="$(realpath -m "$5")"
cross="\${CROSS_COMPILE:?Set CROSS_COMPILE to the Buildroot AArch64 toolchain prefix}"

command -v "\${cross}gcc" >/dev/null
test -x "$mkbootimg_dir/unpack_bootimg.py"
test -f "$mkbootimg_dir/mkbootimg.py"

cp "$config" "$kernel/.config"
"$kernel/scripts/config" --file "$kernel/.config" --enable MODULES --enable USB --enable USB_USBNET --enable USB_NET_DRIVERS --enable USB_IPHETH
make -C "$kernel" ARCH=arm64 CROSS_COMPILE="$cross" olddefconfig
grep -qx 'CONFIG_USB_IPHETH=y' "$kernel/.config"

make -C "$kernel" ARCH=arm64 CROSS_COMPILE="$cross" -j"$(nproc)" Image
image="$kernel/arch/arm64/boot/Image"
test -s "$image"

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
python3 "$mkbootimg_dir/unpack_bootimg.py" --boot_img "$stock_boot" --out "$tmp/unpacked" --format=mkbootimg -0 > "$tmp/args"
python3 - "$mkbootimg_dir/mkbootimg.py" "$tmp/args" "$image" "$output" <<'PY'
import subprocess
import sys

mkbootimg, argfile, kernel, output = sys.argv[1:]
args = [item.decode() for item in open(argfile, "rb").read().split(b"\0") if item]
try:
    args[args.index("--kernel") + 1] = kernel
except (ValueError, IndexError):
    raise SystemExit("unpack_bootimg did not provide --kernel")
subprocess.run([sys.executable, mkbootimg, *args, "--output", output], check=True)
PY

test -s "$output"
echo "Built H700 kernel with CONFIG_USB_IPHETH=y: $output"
