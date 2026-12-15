#!/bin/sh
# Pack an update and install it into a fake boot partition. A damaged file
# must be refused and must leave nothing behind.
set -eu
project=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/boot/boot"
printf "ready\n" > "$work/health"
# 8 bytes at offset 40 hold the squashfs size, as in a real image.
{ printf 'hsqs'; head -c 36 /dev/zero; printf '\240\206\001\000\000\000\000\000'
  head -c 99960 /dev/urandom; } > "$work/rootfs"
python3 "$project/image/make-update.py" "$work/rootfs" "$work/good.update"
run() {
    RETRO_BOOT="$work/boot" RETRO_UPDATE_URL="file://$work/$1" \
        RETRO_UPDATE_HEALTH_URL="file://$work/health" RETRO_UPDATE_WAIT_SECONDS=0 \
        sh "$project/external/board/overlay/usr/sbin/retro-update"
}
cp "$work/good.update" "$work/bad.update"
printf 'XXXX' | dd of="$work/bad.update" bs=1 seek=5000 conv=notrunc 2>/dev/null
head -c 50000 "$work/good.update" > "$work/short.update"
for file in bad.update short.update rootfs missing; do
    if run "$file"; then echo "FAIL: $file was accepted"; exit 1; fi
    [ -z "$(ls "$work/boot/boot")" ] || { echo "FAIL: $file left files"; exit 1; }
done
run good.update
# What is installed is the bare squashfs, without the footer.
cmp "$work/rootfs" "$work/boot/boot/knulli.update"
echo "update test passed"
