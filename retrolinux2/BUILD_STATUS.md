# Retro Linux 2.0 build status

**Current state: CI image pipeline implemented; physical RG35XX Plus boot is not yet verified.**

The `.github/workflows/retrolinux2-image.yml` workflow on `retrolinux2-bootable` builds the Buildroot root filesystem, runs target checks, creates the update package and assembles an RG35XX Plus SD-card image. Recent image workflow attempts have failed, so there is not currently a confirmed successful image artifact. A passing CI build will still require image inspection and physical hardware testing.

The boot/build reference is pinned:

- KNULLI hardware/package tree: 57afa662009641d181f57241bcc480119b131530
- KNULLI Buildroot fork: c2d7985b7528db04c783851db36a5c83ad848c0e
- Batocera package source submodule: 487014d91147610ebdd62f870009d4563ac61763

The build reuses pinned H700 boot assets and vendor modules. Do not flash an experimental image. Display, speaker, controls, Wi-Fi, storage, shutdown and thermals require hardware testing.

## X11 application support

The X11 application runner is integrated into the Buildroot `retro-ui` package. `/usr/bin/retro-run-app` launches trusted AArch64 AppImages or shell scripts. CI runs its unit tests before building the root filesystem.

**The base image is emulator-free.** Buildroot does not build PPSSPP, RetroArch, `retrorun`, or any libretro cores (including Game Boy / Game Boy Advance cores). Emulator smoke tests are not part of this image pipeline.

**This is not a complete X11 desktop.** The application runner requires an existing X11 session and a valid `DISPLAY`. This image configuration does not yet install or start Xorg, an X11 window manager, or an X11 session. AppImage support is therefore not usable on a fresh boot until that separate graphics/session integration is implemented and validated.

See [X11 application launching](docs/x11-applications.md) and [H700 bring-up notes](../docs/retrolinux2-h700-bringup.md).
