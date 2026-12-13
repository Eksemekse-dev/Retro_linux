#!/bin/sh
# Buildroot post-build: add the vendor Wi-Fi module and drop unwanted services.
set -eu
target=$1
: "${RETRO_KNULLI_DIR:?set RETRO_KNULLI_DIR to the pinned KNULLI checkout}"

modules="$RETRO_KNULLI_DIR/board/allwinner/h700/fsoverlay/lib/modules/4.9.170"
install -D -m 0644 "$modules/kernel/drivers/net/wireless/rtl8821cs/8821cs.ko" \
    "$target/lib/modules/4.9.170/8821cs.ko"

# SSH is started by S50retrossh only when the owner installed a public key.
rm -f "$target/etc/init.d/S50dropbear" "$target/etc/init.d/S40network"
