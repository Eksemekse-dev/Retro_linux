#!/usr/bin/env bash
# Verify the finished card image. Usage: check-image.sh IMAGE.img.gz KNULLI_DIR WORK_DIR
set -euo pipefail
image=$1 knulli=$2 work=$3
here="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$work"
disk="$work/disk.img"
gzip -dc "$image" > "$disk"

fail() { echo "FAIL: $*" >&2; exit 1; }
same_at() { # offset file
    cmp -n "$(stat -c %s "$2")" "$disk" "$2" "$1" 0 || fail "$2 not found at offset $1"
}

sgdisk -v "$disk"
sgdisk -p "$disk"
names=$(sgdisk -p "$disk" | awk '/^ +[0-9]+ /{print $NF}' | tr '\n' ' ')
[[ "$names" == "boot env boot-resource userdata " ]] || fail "unexpected partitions: $names"

board="$knulli/board/allwinner/h700/rg35xx-plus/partitions"
same_at 262144 "$board/boot0.img"
same_at 37748736 "$board/boot.img"
[[ "$(dd if="$disk" bs=1 skip=16793600 count=13 status=none)" == sunxi-package ]] ||
    fail "no boot package at 16793600"

sector() { sgdisk -i "$1" "$disk" | awk "/^$2 sector:/ {print \$3}"; }
dd if="$disk" of="$work/boot.vfat" bs=512 skip="$(sector 3 First)" \
    count=$(($(sector 3 Last) - $(sector 3 First) + 1)) status=none
mcopy -n -i "$work/boot.vfat" ::boot/knulli "$work/knulli"
[[ "$(head -c 4 "$work/knulli")" == hsqs ]] || fail "boot/knulli is not a squashfs"
mdir -i "$work/boot.vfat" ::

# First-boot growth of the data partition, exactly as the console does it.
truncate -s 4G "$disk"
"$here/external/board/overlay/usr/sbin/retro-growpart" "$disk"
sgdisk -v "$disk"
(($(sector 4 Last) > 8000000)) || fail "userdata did not grow"
same_at 262144 "$board/boot0.img"
same_at 37748736 "$board/boot.img"
dd if="$disk" of="$work/data.ext4" bs=512 skip="$(sector 4 First)" \
    count=$(($(sector 4 Last) - $(sector 4 First) + 1)) status=none
e2fsck -fp "$work/data.ext4" || [[ $? -eq 1 ]]
resize2fs "$work/data.ext4"
e2fsck -fn "$work/data.ext4"
dumpe2fs -h "$work/data.ext4" | grep -E "Filesystem features|Block count"
rm -f "$disk" "$work/data.ext4" "$work/boot.vfat"
echo "image check passed"
