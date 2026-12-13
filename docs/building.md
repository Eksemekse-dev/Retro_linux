# Building for Anbernic RG35XX Plus

## Verified upstream build interface

The upstream KNULLI repository provides the H700 build target through its top-level Makefile:

- Build configuration: `configs/knulli-h700.board`
- Build target: `h700-build`
- Device profile directory: `board/allwinner/h700/rg35xx-plus`
- KNULLI build container: defined by the upstream `Dockerfile`

The H700 board configuration enables `BR2_PACKAGE_BATOCERA_TARGET_H700=y`. The Makefile derives supported build targets from the `configs/knulli-*.board` files.

## Host requirements

Use a Linux build host with Docker installed and working. KNULLI's Makefile uses Docker by default and manages its build container. A complete Buildroot build can take hours and requires substantial free disk space. Do not run a firmware build on a small CI runner.

## Build command

From the KNULLI source directory:

```bash
make h700-build
```

This invokes the upstream H700 Buildroot build. It is an H700 build, not proof that the RG35XX Plus device-specific settings have been applied.

## Device-profile status

KNULLI contains the `rg35xx-plus` board directory and its patches/overlays. However, the current upstream `scripts/config_device.sh` references legacy `batocera-h700.board` and package paths, while the current top-level Makefile builds from `configs/knulli-h700.board`. Do not assume that running this helper correctly applies the Plus profile until those paths are reconciled against the current source tree.

For now, the repository's automated check verifies that the exact Plus profile exists and that the H700 build target is available. It deliberately does not compile, flash, or alter upstream hardware configuration.

## Build output and validation

The upstream Makefile's flash target expects images under:

```
output/h700/images/knulli/images/h700/
```

Do not flash an image merely because compilation completed. Confirm that the generated image includes the RG35XX Plus-specific boot, partition, patch, and overlay configuration, then test it on the exact device with a recoverable SD-card backup.

## Upstream references

- [KNULLI source](https://github.com/knulli-cfw/knulli-linux)
- [KNULLI build documentation](https://knulli.org/)
- [Buildroot compilation notes](https://wiki.batocera.org/compile_knulli.linux)

This project does not currently publish a built or hardware-tested image.
