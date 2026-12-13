# Building for Anbernic RG35XX Plus

## Verified upstream build interface

The upstream KNULLI repository provides the H700 build target through its top-level Makefile:

- Build configuration: `configs/knulli-h700.board`
- Build target: `h700-build`
- RG35XX Plus board profile: `board/allwinner/h700/rg35xx-plus`
- RG35XX Plus image layout: `board/allwinner/h700/rg35xx-plus/genimage.cfg`
- RG35XX Plus boot package: `package/boot/uboot-h700/rg35xx-plus`

The H700 board configuration enables `BR2_PACKAGE_BATOCERA_TARGET_H700=y`. The Makefile derives supported build targets from the `configs/knulli-*.board` files.

## Host requirements

Use a Linux build host with Docker installed and working. KNULLI's Makefile uses Docker by default and manages its build container. A complete Buildroot build can take hours and requires substantial free disk space. Do not run a firmware build on a small CI runner.

## Build command

From the Retro_linux project root:

```bash
bash scripts/build-h700.sh
```

The wrapper validates the submodule and invokes the upstream `h700-build` target.

## How RG35XX Plus is selected

The current upstream KNULLI build is multi-image for H700 devices; there is no separate top-level `rg35xx-plus-build` target. The H700 image list in `package/system/knulli-system/Config.in` includes `allwinner/h700/rg35xx-plus`. The post-image script iterates that list and builds a separate image using each device directory's `create-boot-script.sh` and `genimage.cfg`.

The RG35XX Plus image layout references `h700-boot-packages/rg35xx-plus_boot_package.fex`. The H700 U-Boot package includes `rg35xx-plus` in its supported device list and builds the device-specific boot package.

The upstream `scripts/config_device.sh` still references legacy configuration paths and is not used by the current wrapper. The validated multi-image configuration is the supported path documented here.

## Expected RG35XX Plus output

After a successful build, inspect:

```
upstream/knulli-linux/output/h700/images/knulli/images/rg35xx-plus/
```

The directory should contain the compressed RG35XX Plus image and its associated metadata/checksums. Do not flash an image merely because compilation completed: confirm the output filename and inspect the generated image before testing on the exact device with a recoverable SD-card backup.

## Inspecting a generated image

After a build, pass the image file you want to inspect to:

```bash
bash scripts/inspect-image.sh /path/to/your-image.img
```

The helper reports the file size, detected file type, and SHA-256 checksum. It does not modify or flash the image, and these checks do not prove that the image contains the RG35XX Plus boot assets or will boot on hardware.

## Validation scope

`bash scripts/validate-target.sh` checks that the Plus board directory, boot-generation script, image layout, boot-package marker, H700 image-target list, and U-Boot device list are present in the pinned KNULLI source.

This is source-configuration validation only. It does not compile, flash, or prove that an image boots on physical hardware.

## Upstream references

- [KNULLI source](https://github.com/knulli-cfw/knulli-linux)
- [KNULLI build documentation](https://knulli.org/)
- [Buildroot compilation notes](https://wiki.batocera.org/compile_knulli.linux)

This project does not currently publish a built or hardware-tested image.
