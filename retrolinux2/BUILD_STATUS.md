# Retro Linux 2.0 build status

**Current state: hardware bring-up / build-system integration. No flashable IMG exists.**

The Python/SDL2 frontend scaffold and Retro Linux Buildroot external tree are present. Static validation checks the source tree, nested Ports permission helper, pinned H700 source inputs and the reference Android boot-image payloads.

The boot/build reference is pinned:

- KNULLI hardware/package tree: 57afa662009641d181f57241bcc480119b131530
- KNULLI Buildroot fork: c2d7985b7528db04c783851db36a5c83ad848c0e
- Batocera package source submodule: 487014d91147610ebdd62f870009d4563ac61763

The intended build uses the pinned Buildroot fork with two external trees: KNULLI's H700 hardware/package definitions and Retro Linux's own package tree. This allows the H700 boot package and host tools to be reused without selecting KNULLI/Batocera target userspace. That integration is researched but not yet implemented as a validated defconfig or image build.

The raw RG35XX Plus boot.img is an Android boot image containing a kernel and ramdisk. A new validator now checks that the embedded kernel and ramdisk exactly match the pinned component files. Retro Linux will need its own kernel/ramdisk image and a deliberately configured command line and init path.

Do not flash an experimental image. A real build, image inspection and physical RG35XX Plus boot test are still outstanding. Display, speaker, controls, Wi-Fi, storage, shutdown and thermals also require hardware testing.

See [H700 bring-up notes](../docs/retrolinux2-h700-bringup.md).
