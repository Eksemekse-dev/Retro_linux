#!/usr/bin/env bash
# Assemble the SD card image for the RG35XX Plus.
# Usage: make-image.sh ROOTFS.squashfs KNULLI_DIR DRAGONSECBOOT OUTPUT_DIR
# Needs: dtc, genimage, mkfs.vfat, mcopy, mke2fs.
set -euo pipefail

[[ $# -ge 4 && $# -le 5 ]] || { sed -n '2,4p' "$0" >&2; echo "Optional fifth argument: ipheth.ko" >&2; exit 2; }
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
project="$(dirname "$here")"
rootfs="$(realpath "$1")"
knulli="$(realpath "$2")"
dragonsecboot="$(realpath "$3")"
mkdir -p "$4"
out="$(realpath "$4")"

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
input="$work/input"
root="$work/root"
mkdir -p "$input/files/boot" "$input/files/import/roms" "$root/userdata" "$work/package"

# 1. Boot chain: vendor boot0, kernel+initramfs and U-Boot environment as they
#    are; the U-Boot package is re-packed from the pinned parts.
board="$knulli/board/allwinner/h700/rg35xx-plus/partitions"
# The vendor kernel must stay: it carries the gamepad driver changes that the
# public kernel sources lack, so a rebuilt kernel has dead buttons.
cp "$board/boot0.img" "$board/boot.img" "$board/env.img" "$input/"
cp "$knulli/package/boot/uboot-h700/rg35xx-plus/boot_package/"* "$work/package/"
(
    cd "$work/package"
    dtc -q -I dts -O dtb -o dtb.bin rg35xx-plus.dts
    "$dragonsecboot" -pack boot_package.cfg
)
cp "$work/package/boot_package.fex" "$input/"

# 2. FAT partition. The initramfs mounts it and boots /boot/knulli (the name is
#    fixed inside that vendor initramfs).
cp "$rootfs" "$input/files/boot/knulli"
echo rg35xx-plus > "$input/files/boot/knulli.board"
if [[ -n "${5:-}" ]]; then
    mkdir -p "$input/files/modules"
    cp "$5" "$input/files/modules/ipheth.ko"
fi
python3 "$here/make_bootlogo.py" "$input/files/bootlogo.bmp"
cp "$here/README.txt" "$here/wifi.txt.example" "$input/files/"
echo "Put files here: roms/<system>/, bios/, ports/, config/" > "$input/files/import/README.txt"

# 3. Data partition contents.
mkdir -p "$root/userdata/ports/examples"
cp "$project/ports/quick-test.sh" "$root/userdata/ports/"
cp -r "$project/ports/examples/hello" "$root/userdata/ports/examples/"
chmod +x "$root/userdata/ports/quick-test.sh" "$root/userdata/ports/examples/hello/run.sh"

# genimage wants every file of the FAT partition listed.
{
    sed '/@files/,$d' "$here/genimage.cfg"
    (cd "$input/files" && find . -type f | sed 's|^\./||' | sort) |
        while read -r file; do
            printf '\t\tfile "%s" { image = "files/%s" }\n' "$file" "$file"
        done
    sed '1,/@files/d' "$here/genimage.cfg"
} > "$work/genimage.cfg"

genimage --config "$work/genimage.cfg" --rootpath "$root" --inputpath "$input" \
    --outputpath "$work/out" --tmppath "$work/tmp"

name="retrolinux2-rg35xx-plus"
mv "$work/out/retrolinux.img" "$out/$name.img"
gzip -9 -f "$out/$name.img"
(cd "$out" && sha256sum "$name.img.gz" > "$name.img.gz.sha256")
echo "created $out/$name.img.gz"
