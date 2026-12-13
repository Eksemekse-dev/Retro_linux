#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
UPSTREAM="$ROOT/upstream/knulli-linux"
EXPECTED="57afa662009641d181f57241bcc480119b131530"

fail() {
  echo "ERROR: $*" >&2
  exit 1
}

[[ -d "$UPSTREAM/.git" || -f "$UPSTREAM/.git" ]] || fail "KNULLI hardware reference submodule is missing; checkout with submodules enabled"
actual="$(git -C "$UPSTREAM" rev-parse HEAD)"
[[ "$actual" == "$EXPECTED" ]] || fail "Unexpected KNULLI reference revision: $actual (expected $EXPECTED)"

for path in \
  configs/knulli-h700.board \
  board/allwinner/h700/linux-sunxi64-legacy.config \
  board/allwinner/h700/rg35xx-plus/genimage.cfg \
  board/allwinner/h700/rg35xx-plus/create-boot-script.sh \
  board/allwinner/h700/rg35xx-plus/knulli-boot.conf \
  board/allwinner/h700/rg35xx-plus/partitions/boot0.img \
  board/allwinner/h700/rg35xx-plus/partitions/boot.img \
  board/allwinner/h700/rg35xx-plus/partitions/env.img \
  package/boot/uboot-h700/rg35xx-plus/boot_package/boot_package.cfg \
  package/boot/uboot-h700/rg35xx-plus/boot_package/rg35xx-plus.dts \
  package/boot/uboot-h700/rg35xx-plus/boot_package/u-boot.bin \
  package/boot/uboot-h700/rg35xx-plus/boot_package/monitor.bin \
  package/boot/uboot-h700/rg35xx-plus/boot_package/dtbo.bin; do
  [[ -s "$UPSTREAM/$path" ]] || fail "Required pinned H700 reference asset missing: $path"
done

grep -q 'BR2_PACKAGE_BATOCERA_TARGET_H700=y' "$UPSTREAM/configs/knulli-h700.board" \
  || fail "Pinned H700 board config no longer identifies the H700 target"
grep -q 'rg35xx-plus_boot_package.fex' "$UPSTREAM/board/allwinner/h700/rg35xx-plus/genimage.cfg" \
  || fail "RG35XX Plus genimage layout does not reference its device-specific boot package"
grep -q 'rg35xx-plus' "$UPSTREAM/package/boot/uboot-h700/uboot-h700.mk" \
  || fail "H700 U-Boot package does not list RG35XX Plus"

echo "Pinned RG35XX Plus H700 reference assets are present."
echo "This validates reference inputs only; it does not build or boot Retro Linux 2.0."
