#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
UPSTREAM="$ROOT/upstream/knulli-linux"
EXPECTED_KNULLI="57afa662009641d181f57241bcc480119b131530"
EXPECTED_BUILDROOT="c2d7985b7528db04c783851db36a5c83ad848c0e"
EXPECTED_BATOCERA="487014d91147610ebdd62f870009d4563ac61763"

fail() {
  echo "ERROR: $*" >&2
  exit 1
}

check_submodule() {
  local path="$1"
  local expected="$2"
  local label="$3"

  [[ -e "$path/.git" ]] || fail "$label submodule is missing; checkout with submodules enabled"
  local actual
  actual="$(git -C "$path" rev-parse HEAD)"
  [[ "$actual" == "$expected" ]] || fail "Unexpected $label revision: $actual (expected $expected)"
}

check_submodule "$UPSTREAM" "$EXPECTED_KNULLI" "KNULLI hardware reference"
check_submodule "$UPSTREAM/buildroot" "$EXPECTED_BUILDROOT" "KNULLI Buildroot fork"
check_submodule "$UPSTREAM/batocera" "$EXPECTED_BATOCERA" "Batocera package source"

for path in \
  configs/knulli-h700.board \
  external.desc \
  external.mk \
  board/allwinner/h700/linux-sunxi64-legacy.config \
  board/allwinner/h700/rg35xx-plus/genimage.cfg \
  board/allwinner/h700/rg35xx-plus/create-boot-script.sh \
  board/allwinner/h700/rg35xx-plus/knulli-boot.conf \
  board/allwinner/h700/rg35xx-plus/partitions/boot0.img \
  board/allwinner/h700/rg35xx-plus/partitions/boot.img \
  board/allwinner/h700/rg35xx-plus/partitions/env.img \
  package/boot/uboot-h700/Config.in \
  package/boot/uboot-h700/uboot-h700.mk \
  package/boot/uboot-h700/rg35xx-plus/boot_package/boot_package.cfg \
  package/boot/uboot-h700/rg35xx-plus/boot_package/rg35xx-plus.dts \
  package/boot/uboot-h700/rg35xx-plus/boot_package/u-boot.bin \
  package/boot/uboot-h700/rg35xx-plus/boot_package/monitor.bin \
  package/boot/uboot-h700/rg35xx-plus/boot_package/dtbo.bin \
  package/boot/uboot-h700/rg35xx-plus/boot/boot.img-zImage \
  package/boot/uboot-h700/rg35xx-plus/boot/boot.img-ramdisk.gz \
  package/utils/allwinner-utils/Config.in \
  package/utils/allwinner-utils/allwinner-utils.mk; do
  [[ -s "$UPSTREAM/$path" ]] || fail "Required pinned H700 reference input missing: $path"
done

grep -q 'BR2_PACKAGE_BATOCERA_TARGET_H700=y' "$UPSTREAM/configs/knulli-h700.board" \
  || fail "Pinned H700 board config no longer identifies the H700 target"
grep -q 'BR2_LINUX_KERNEL_CUSTOM_CONFIG_FILE=.*linux-sunxi64-legacy.config' "$UPSTREAM/configs/knulli-h700.board" \
  || fail "Pinned H700 board config no longer selects its legacy kernel config"
grep -q 'rg35xx-plus_boot_package.fex' "$UPSTREAM/board/allwinner/h700/rg35xx-plus/genimage.cfg" \
  || fail "RG35XX Plus genimage layout does not reference its device-specific boot package"
grep -q 'rg35xx-plus' "$UPSTREAM/package/boot/uboot-h700/uboot-h700.mk" \
  || fail "H700 U-Boot package does not list RG35XX Plus"
grep -q 'host-allwinner-utils' "$UPSTREAM/package/boot/uboot-h700/uboot-h700.mk" \
  || fail "H700 U-Boot package no longer declares its Allwinner host-tool dependency"

python3 "$ROOT/scripts/validate-h700-bootimg.py" "$UPSTREAM"

echo "Pinned RG35XX Plus H700, Buildroot and package-source references are present."
echo "This validates source inputs only; it does not configure, build or boot Retro Linux 2.0."
