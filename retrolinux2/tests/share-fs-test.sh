#!/bin/sh
# Run as root on Linux: a small FAT filesystem on a larger "partition" must
# grow to fill it without losing files.
set -eu
script=$(cd "$(dirname "$0")/.." && pwd)/external/board/overlay/usr/sbin/retro-share-fs
work=$(mktemp -d)
loop=
trap 'umount "$work/mnt" 2>/dev/null || true; [ -z "$loop" ] || losetup -d "$loop"; rm -rf "$work"' EXIT
mkdir "$work/mnt"
truncate -s 64M "$work/disk"
mkfs.fat -F 32 -n RETROSHARE "$work/disk" >/dev/null
loop=$(losetup -f --show "$work/disk")
mount "$loop" "$work/mnt"
mkdir -p "$work/mnt/roms/psp" "$work/mnt/logs"
head -c 3000000 /dev/urandom > "$work/mnt/roms/psp/Zażółć gra.iso"
echo hidden > "$work/mnt/logs/.hidden"
(cd "$work/mnt" && find . -type f -exec sha256sum {} + | sort) > "$work/before"
umount "$work/mnt"
losetup -d "$loop"
truncate -s 1G "$work/disk"
loop=$(losetup -f --show "$work/disk")

# RETRO_TOOLS: a directory with the console's own tools, tried first.
grow() {
    RETRO_SHARE_MNT="$work/mnt" PATH="${RETRO_TOOLS:+$RETRO_TOOLS:}$PATH" \
        sh "$script" "$loop" "$work/backup"
}
grow
[ ! -e "$work/backup" ]
mount "$loop" "$work/mnt"
[ "$(df -Pk "$work/mnt" | awk 'NR == 2 {print $2}')" -gt 900000 ]
(cd "$work/mnt" && find . -type f -exec sha256sum {} + | sort) | diff - "$work/before"
umount "$work/mnt"
# A second run has nothing to do.
if grow | grep -q .; then echo "FAIL: formatted again"; exit 1; fi
echo "share filesystem test passed"
