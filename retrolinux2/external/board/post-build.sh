#!/bin/sh
# Buildroot post-build: add vendor Wi-Fi and Mali modules from the pinned H700 BSP.
set -eu
target=$1
: "${RETRO_KNULLI_DIR:?set RETRO_KNULLI_DIR to the pinned KNULLI checkout}"

modules="$RETRO_KNULLI_DIR/board/allwinner/h700/fsoverlay/lib/modules"
install -D -m 0644 "$modules/4.9.170/kernel/drivers/net/wireless/rtl8821cs/8821cs.ko" \
    "$target/lib/modules/4.9.170/8821cs.ko"
install -D -m 0644 "$modules/mali_kbase.ko" \
    "$target/lib/modules/4.9.170/mali_kbase.ko"

rm -f "$target/etc/init.d/S50dropbear" "$target/etc/init.d/S40network"
