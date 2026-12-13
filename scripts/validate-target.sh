#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
UPSTREAM="$ROOT/upstream/knulli-linux"

fail() {
  echo "ERROR: $*" >&2
  exit 1
}

[[ -d "$UPSTREAM/.git" || -f "$UPSTREAM/.git" ]] || fail "KNULLI submodule is not initialized"
[[ -d "$UPSTREAM/board/allwinner/h700/rg35xx-plus" ]] || fail "RG35XX Plus board profile is missing"
[[ -d "$UPSTREAM/board/allwinner/h700/rg35xx-plus/patches" ]] || fail "RG35XX Plus patches directory is missing"
[[ -f "$UPSTREAM/board/allwinner/h700/rg35xx-plus/create-boot-script.sh" ]] || fail "RG35XX Plus boot-generation script is missing"
[[ -f "$UPSTREAM/board/allwinner/h700/rg35xx-plus/genimage.cfg" ]] || fail "RG35XX Plus image layout is missing"
[[ -f "$UPSTREAM/package/boot/uboot-h700/rg35xx-plus/boot/boot.img-board" ]] || fail "RG35XX Plus U-Boot board marker is missing"
[[ -f "$UPSTREAM/configs/knulli-h700.board" ]] || fail "KNULLI H700 board configuration is missing"
[[ -f "$UPSTREAM/Makefile" ]] || fail "KNULLI top-level Makefile is missing"
[[ -f "$ROOT/scripts/enable-iphone-usb.sh" ]] || fail "iPhone USB kernel-config helper is missing"
[[ -f "$UPSTREAM/board/allwinner/h700/linux-sunxi64-legacy.config" ]] || fail "H700 Linux kernel config is missing"

grep -Eq '^(CONFIG_USB_IPHETH=y|CONFIG_USB_IPHETH=m|# CONFIG_USB_IPHETH is not set)$' "$UPSTREAM/board/allwinner/h700/linux-sunxi64-legacy.config" \
  || fail "H700 kernel config does not expose the expected iPhone USB Ethernet option"

KERNEL_CONFIG="$UPSTREAM/board/allwinner/h700/linux-sunxi64-legacy.config"
grep -Fqx "CONFIG_CPU_FREQ_DEFAULT_GOV_PERFORMANCE=y" "$KERNEL_CONFIG" || fail "H700 kernel config does not default to the performance CPU governor"
grep -Fqx "CONFIG_CPU_FREQ_GOV_PERFORMANCE=y" "$KERNEL_CONFIG" || fail "H700 kernel config does not include the performance CPU governor"
grep -Fqx "CONFIG_THERMAL=y" "$KERNEL_CONFIG" || fail "H700 kernel config does not enable thermal management"
grep -Fqx "CONFIG_CPU_THERMAL=y" "$KERNEL_CONFIG" || fail "H700 kernel config does not enable CPU thermal management"
grep -q '^BR2_PACKAGE_BATOCERA_TARGET_H700=y "$UPSTREAM/configs/knulli-h700.board" \
  || fail "H700 Buildroot target flag is missing"

SYSTEM_CONFIG="$UPSTREAM/package/system/knulli-system/Config.in"
UBOOT_MK="$UPSTREAM/package/boot/uboot-h700/uboot-h700.mk"
POST_IMAGE="$UPSTREAM/board/scripts/post-image-script.sh"

grep -q 'allwinner/h700/rg35xx-plus' "$SYSTEM_CONFIG" \
  || fail "RG35XX Plus is not listed in the H700 image target configuration"
grep -Eq 'default "[^"]*allwinner/h700/rg35xx-plus[^"]*"[[:space:]]*if BR2_PACKAGE_BATOCERA_TARGET_H700' "$SYSTEM_CONFIG" \
  || fail "H700 Kconfig default does not select the RG35XX Plus image target"
grep -Eq 'UBOOT_H700_DEVICES[[:space:]]*=[[:space:]]*.*rg35xx-plus' "$UBOOT_MK" \
  || fail "RG35XX Plus is not included in the H700 boot-package build list"
grep -q 'for KNULLI_PATHSUBTARGET in ${KNULLI_IMAGES_TARGETS}' "$POST_IMAGE" \
  || fail "KNULLI post-image script does not iterate configured device image targets"
grep -q 'rg35xx-plus_boot_package.fex' "$UPSTREAM/board/allwinner/h700/rg35xx-plus/genimage.cfg" \
  || fail "RG35XX Plus image layout does not reference its device-specific boot package"

make_vars="$(make -s -C "$UPSTREAM" vars)"
grep -Eq '^Supported targets:.*(^|[[:space:]])h700([[:space:]]|$)' <<<"$make_vars" \
  || fail "KNULLI Makefile does not advertise the h700 target"

echo "Target validation passed: KNULLI advertises h700-build and includes RG35XX Plus in its image and boot-package generation paths."
echo "This validates upstream source configuration only; it does not compile or test firmware."
 "$UPSTREAM/configs/knulli-h700.board" \
  || fail "H700 Buildroot target flag is missing"

SYSTEM_CONFIG="$UPSTREAM/package/system/knulli-system/Config.in"
UBOOT_MK="$UPSTREAM/package/boot/uboot-h700/uboot-h700.mk"
POST_IMAGE="$UPSTREAM/board/scripts/post-image-script.sh"

grep -q 'allwinner/h700/rg35xx-plus' "$SYSTEM_CONFIG" \
  || fail "RG35XX Plus is not listed in the H700 image target configuration"
grep -Eq 'default "[^"]*allwinner/h700/rg35xx-plus[^"]*"[[:space:]]*if BR2_PACKAGE_BATOCERA_TARGET_H700' "$SYSTEM_CONFIG" \
  || fail "H700 Kconfig default does not select the RG35XX Plus image target"
grep -Eq 'UBOOT_H700_DEVICES[[:space:]]*=[[:space:]]*.*rg35xx-plus' "$UBOOT_MK" \
  || fail "RG35XX Plus is not included in the H700 boot-package build list"
grep -q 'for KNULLI_PATHSUBTARGET in ${KNULLI_IMAGES_TARGETS}' "$POST_IMAGE" \
  || fail "KNULLI post-image script does not iterate configured device image targets"
grep -q 'rg35xx-plus_boot_package.fex' "$UPSTREAM/board/allwinner/h700/rg35xx-plus/genimage.cfg" \
  || fail "RG35XX Plus image layout does not reference its device-specific boot package"

make_vars="$(make -s -C "$UPSTREAM" vars)"
grep -Eq '^Supported targets:.*(^|[[:space:]])h700([[:space:]]|$)' <<<"$make_vars" \
  || fail "KNULLI Makefile does not advertise the h700 target"

echo "Target validation passed: KNULLI advertises h700-build and includes RG35XX Plus in its image and boot-package generation paths."
echo "This validates upstream source configuration only; it does not compile or test firmware."
