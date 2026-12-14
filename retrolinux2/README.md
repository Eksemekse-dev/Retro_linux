# Retro Linux 2.0

Independent lightweight firmware initiative for the Anbernic RG35XX Plus (Allwinner H700).

## Status

**Architecture and source scaffold only. Not bootable yet.** The existing KNULLI-based build remains untouched. Hardware boot integration, kernel/device-tree selection, storage layout, speaker/audio, gamepad, Wi-Fi, suspend/resume, controller mapping, ports runtime and emulator validation are still required.

## Design

- Buildroot for the minimal userspace.
- Python 3 for the launcher and system management.
- SDL2/SDL2_ttf system libraries accessed through Python `ctypes` (avoids depending on the removed Buildroot `python-pygame` package).
- SDL2 audio plus ALSA userspace for speaker/headphone output, after the H700 codec/amplifier path is identified and tested.
- SDL2 GameController/joystick input for the built-in gamepad, with configurable mappings.
- Optional emulators discovered from persistent `/userdata/emulators/`; no emulator is required by the base system.
- The X11 Buildroot package set includes only the system frontend; it does not build or bundle PPSSPP, RetroArch, `retrorun`, or libretro cores. `retro-emulators` is a manager only and discovers user-installed emulator files.
- Recursive `ports/` catalog for `.sh` entry points and nested port folders; permission refresh sets directories and shell entry points executable without granting world-write or administrator privileges.
- Persistent user data separated from the read-only system.
- KNULLI H700 board files retained as a hardware reference until the new boot chain is independently validated.

## User data layout

```
/userdata/
  roms/
  bios/
  emulators/
    <emulator-id>/
      emulator.conf
      bin/
      cores/
  ports/
  apps/
  saves/
  states/
  config/
  logs/
```

## Optional emulator manager

The base firmware installs `retro-emulators`, which scans `/userdata/emulators/` for `emulator.conf` files. It lists platforms and supported ROM extensions, and launches the selected standalone emulator or libretro core. Use:

```sh
retro-emulators list
retro-emulators launch /userdata/roms/gba/game.gba
retro-emulators launch --emulator mgba /userdata/roms/gba/game.gba
```

Emulator packages remain optional and survive rootfs updates because their binaries and configs live on userdata. The config format and examples are documented in [emulators/README.md](emulators/README.md). The manager uses argv-based execution and never evaluates configuration through a shell. Example configs are templates only; they do not bundle emulator binaries, BIOS files or ROMs.

## Current limitations

This scaffold does not yet contain a validated RG35XX Plus defconfig or a bootable image. Do not flash it to a console. Audio, controls and port execution are design requirements, not verified hardware features. AppImage support is not assumed: standard AppImages are commonly built for x86_64 and desktop Linux, while this target is ARM64 with a minimal root filesystem. The future app manager must inspect architecture and runtime dependencies before accepting an application.

See [architecture](../docs/retrolinux2-architecture.md) for the implementation plan and [ports scaffold](ports/README.md) for the port format.

## iPhone update path

The iOS sender and console updater are present on the X11/AppImage feature branch.
The console waits for the iPhone app's /health endpoint before downloading,
shows wait/transfer/retry/verification stages, and stages a rootfs package only
after its board, size and SHA-256 checks pass. The iOS app reports transfer
progress. Keep it in the foreground during USB transfer.

The current .update v1 format still replaces rootfs only. Kernel and bootloader
updates are intentionally not enabled: this branch does not yet have a validated
A/B or recovery-capable boot-chain installer. Do not treat this as a full firmware
update or flash an unverified image.
