# Retro Linux 2.0 — RG35XX Plus H700 bring-up

## Status

This document records the hardware integration boundary for the first bootable image. Retro Linux 2.0 is a source scaffold, not a flashable firmware image.

Target: Anbernic RG35XX Plus, Allwinner H700, AArch64 Cortex-A53.

## Pinned source revisions

The repository pins these hardware/build references:

- KNULLI source: https://github.com/knulli-cfw/knulli-linux
  - Commit: 57afa662009641d181f57241bcc480119b131530
- KNULLI Buildroot fork: https://github.com/knulli-cfw/buildroot
  - Commit: c2d7985b7528db04c783851db36a5c83ad848c0e
- Batocera package source used by KNULLI's external tree:
  - Commit: 487014d91147610ebdd62f870009d4563ac61763

The KNULLI source tree contains two nested submodules: its Buildroot fork and the Batocera package source. CI must check out submodules recursively and validate all three revisions.

## Build-system integration decision

The first bring-up build will use the pinned KNULLI Buildroot fork, not an arbitrary current Buildroot release. The fork contains the H700-specific host package integration and the host-allwinner-utils dependency used to produce the Allwinner boot package.

Buildroot supports multiple external trees. The intended invocation will expose both:

1. upstream/knulli-linux as the hardware/package reference external tree, providing the H700 kernel config and the narrowly selected uboot-h700 package.
2. retrolinux2/external as the Retro Linux project tree, providing the frontend and project packages.

Only explicitly selected packages should enter the resulting target. The build must not select KNULLI/Batocera system, launcher, EmulationStation or unrelated emulator-stack packages. The H700 package's host tools are build-time dependencies; they are not the Retro Linux user interface.

The H700 kernel reference is Orange Pi orange-pi-4.9-sun50iw9, version 4.9.170, with config board/allwinner/h700/linux-sunxi64-legacy.config. This is a legacy vendor-kernel compatibility baseline, not a claim that the kernel is mainline.

## RG35XX Plus boot-chain facts

The RG35XX Plus image is not a generic ARM64 root filesystem. The pinned board profile uses a device-specific GPT image layout and raw partition assets:

- board/allwinner/h700/rg35xx-plus/partitions/boot0.img (65,536 bytes in the pinned revision)
- board/allwinner/h700/rg35xx-plus/partitions/boot.img (21,385,216 bytes)
- board/allwinner/h700/rg35xx-plus/partitions/env.img (16,777,216 bytes)
- package/boot/uboot-h700/rg35xx-plus/boot_package/ (U-Boot, monitor, DTBO and device-tree source)
- Generated rg35xx-plus_boot_package.fex, packed with Allwinner dragonsecboot
- board/allwinner/h700/rg35xx-plus/genimage.cfg, which fixes raw partition offsets and the exact device-specific boot-package filename.

The raw partitions/boot.img has Android boot-image magic (ANDROID!). Its pinned header reports a 2,048-byte page size, board name sun50i_arm64, kernel size 18,067,464 bytes and ramdisk size 3,312,877 bytes. Those sizes exactly match the separate boot.img-zImage and boot.img-ramdisk.gz components under package/boot/uboot-h700/rg35xx-plus/boot/. The validator extracts the embedded payload ranges and compares their bytes with those component files.

The Android boot header's command line includes root=/dev/mmcblk0p3 and init=/sbin/init. This is a critical integration constraint: a new root filesystem and partition layout must preserve or deliberately replace the kernel command line and init path. The current pinned boot.img is a reference artifact containing the reference kernel and ramdisk; it must not be copied unchanged into a custom image and assumed to boot the Retro Linux rootfs.

The KNULLI H700 package declares host-dtc and host-allwinner-utils as build dependencies. The latter supplies dragonsecboot and u_boot_env_gen. The package compiles the Plus DTS to DTB and packs the boot package. These inputs and tools must remain pinned and be included in the independent build deliberately.

The Plus profile also contains a separate package/boot/uboot-h700/rg35xx-plus/boot/ set of boot-image component files. These are the kernel and ramdisk payloads embedded in the Android boot image, not interchangeable with the raw board partition itself.

Do not replace the board's raw partitions with generic U-Boot, a generic H616 device tree, or a guessed partition table. Keep the thermal, regulator and board-specific settings from the validated H700 kernel/device-tree baseline.

The reference board's post-image flow assembles a boot FAT partition, userdata EXT4 partition and final GPT disk image, and also creates KNULLI update/signature metadata. Retro Linux needs its own post-image script: it must preserve only audited boot-chain assets, use a Retro Linux root filesystem and avoid KNULLI's update/signature scheme unless independently implemented and reviewed.

## Root filesystem and frontend

- Buildroot owns the minimal userspace and reproducible package selection.
- The Retro Linux external tree owns the Python frontend and project packages.
- The frontend uses Python 3 + SDL2/SDL2_ttf via ctypes.
- ALSA provides the userspace mixer/device layer; SDL2 provides frontend audio. The exact kernel codec, I2S/DAI, amplifier and mixer controls must be identified from the Plus device tree/kernel and tested on hardware.
- SDL2 GameController/joystick handles input. The exact input device nodes and button mapping must be tested on hardware.
- Wi-Fi and iPhone USB tethering are separate bring-up tasks. A kernel USB Ethernet option alone does not establish tethering support.
- User data lives on a persistent writable partition, separate from the immutable system root.

## Ports execution permissions

The permissions refresh helper applies:
- directories: 0755
- .sh files: 0755
- other regular files: 0644

It does not set 0777, setuid/setgid, file capabilities, or root ownership. Scripts are launched only after explicit user selection and run as the normal frontend user. The userdata filesystem must support Unix permission bits; FAT/exFAT may not preserve chmod modes.

## Image release gates

A first image may be published as a test build only after all of these are true:

1. The pinned Buildroot fork resolves with both external trees.
2. The independent defconfig selects the H700 kernel and required host tools without enabling KNULLI/Batocera target userspace.
3. The kernel, H700 boot package and any required boot-image components are built or sourced from clearly documented, pinned and redistributable inputs.
4. The final image uses the exact RG35XX Plus partition layout and boot package.
5. Image inspection verifies partition table, expected files, architecture and checksums.
6. CI produces a reproducible artifact.

A release must clearly say untested on hardware until a physical RG35XX Plus confirms boot, display, controls, audio, storage, shutdown and thermals.

## Current blockers

- There is not yet a validated independent RG35XX Plus defconfig.
- The Android boot image must be regenerated with the Retro Linux kernel and a purpose-built initramfs; the KNULLI ramdisk and root=/dev/mmcblk0p3 command line cannot be reused blindly.
- The independent Retro Linux post-image script and final GPT image have not been implemented.
- The exact speaker codec/amplifier path and physical gamepad mapping still need hardware verification.
- Therefore, no flashable IMG should be generated or advertised yet.
