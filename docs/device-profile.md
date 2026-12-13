# Device profile: Anbernic RG35XX Plus

## Confirmed target

- Product: Anbernic RG35XX Plus
- SoC/platform family: Allwinner H700
- KNULLI device profile: `rg35xx-plus`
- Board configuration directory: `board/allwinner/h700/rg35xx-plus`
- U-Boot device directory: `package/boot/uboot-h700/rg35xx-plus`

These paths are part of the KNULLI upstream source tracked by the `upstream/knulli-linux` submodule. Keep upstream-owned bootloader, device-tree, partition, and image-generation files in that submodule unless a deliberate, documented patch is required.

## How the H700 build produces the Plus image

KNULLI currently exposes one top-level `h700-build` target rather than a separate `rg35xx-plus-build` target. Its H700 image list includes `allwinner/h700/rg35xx-plus`, and the post-image script iterates that list to create a separate image for each device.

The Plus-specific generation path includes:

- `board/allwinner/h700/rg35xx-plus/create-boot-script.sh`
- `board/allwinner/h700/rg35xx-plus/genimage.cfg`
- `package/boot/uboot-h700/rg35xx-plus`
- `rg35xx-plus_boot_package.fex` referenced by the Plus image layout

Do not substitute `rg35xx`, `rg35xx-h`, or `rg35xx-sp` assets for this profile.

The upstream helper `scripts/config_device.sh` references legacy configuration paths in the current source tree. The project build wrapper therefore uses the upstream H700 multi-image build path and validates that the Plus device is included in its image and boot-package lists.

## Retro_linux customization policy

Project-specific configuration and scripts belong in this repository outside `upstream/knulli-linux`. Device-specific changes must:
1. identify the exact upstream file and revision they modify;
2. preserve upstream defaults unless a change is required;
3. be validated with a successful build for the H700 image set, including RG35XX Plus;
4. include a rollback path for boot, power, and storage changes.

## Performance policy

Performance profiles should use documented, device-supported frequency/thermal interfaces and retain kernel thermal safeguards. Avoid fixed maximum clocks, voltage changes, or disabling thermal throttling. Prefer a conservative default and user-selectable profiles only after hardware validation.

## Current status

The upstream source is linked as a submodule. Source validation confirms that the RG35XX Plus is included in the H700 image and boot-package generation paths. A complete image has not yet been built or tested on physical hardware.
