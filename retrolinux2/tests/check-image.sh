#!/usr/bin/env bash
# Verify the finished card image. Usage: check-image.sh IMAGE.img.gz KNULLI_DIR WORK_DIR [EXPECTED_BOOT_IMG]
set -euo pipefail
image=$1 knulli=$2 work=$3
here="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$work"
disk="$work/disk.img"
gzip -dc "$image" > "$disk"

fail() { echo "FAIL: $*" >&2; exit 1; }
same_at() {
    cmp -n "$(stat -c %s "$2")" "$disk" "$2" "$1" 0 || fail "$2 not found at offset $1"
}

sgdisk -v "$disk"
sgdisk -p "$disk"
names=$(sgdisk -p "$disk" | awk '/^ +[0-9]+ /{print $NF}' | tr '\n' ' ')
[[ "$names" == "boot env boot-resource userdata share " ]] || fail "unexpected partitions: $names"

board="$knulli/board/allwinner/h700/rg35xx-plus/partitions"
expected_boot="${4:-$board/boot.img}"
[[ -s "$expected_boot" ]] || fail "expected boot image not found: $expected_boot"
same_at 262144 "$board/boot0.img"
same_at 37748736 "$expected_boot"
[[ "$(dd if="$disk" bs=1 skip=16793600 count=13 status=none)" == sunxi-package ]] ||
    fail "no boot package at 16793600"

sector() { sgdisk -i "$1" "$disk" | awk "/^$2 sector:/ {print \$3}"; }
extract_partition() {
    local number=$1 output=$2
    dd if="$disk" of="$output" bs=512 skip="$(sector "$number" First)" \
        count=$(($(sector "$number" Last) - $(sector "$number" First) + 1)) status=none
}

extract_partition 3 "$work/boot.vfat"
mcopy -n -i "$work/boot.vfat" ::boot/knulli "$work/knulli"
[[ "$(head -c 4 "$work/knulli")" == hsqs ]] || fail "boot/knulli is not a squashfs"
mdir -i "$work/boot.vfat" ::

# Ensure first-boot expansion touches only the final RETROSHARE partition.
truncate -s 4G "$disk"
"$here/external/board/overlay/usr/sbin/retro-growshare" "$disk"
sgdisk -v "$disk"
(($(sector 5 Last) > 8000000)) || fail "RETROSHARE did not grow"
(($(sector 4 Last) < 8000000)) || fail "Linux userdata unexpectedly grew"
same_at 262144 "$board/boot0.img"
same_at 37748736 "$expected_boot"
extract_partition 5 "$work/share.vfat"
fsck.fat -n "$work/share.vfat"
mdir -i "$work/share.vfat" ::

extract_partition 4 "$work/data.ext4"
e2fsck -fn "$work/data.ext4"
dumpe2fs -h "$work/data.ext4" | grep -E "Filesystem features|Block count"
rm -f "$disk" "$work/data.ext4" "$work/boot.vfat" "$work/share.vfat"
echo "image check passed"
