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
- Independent emulator processes, with per-platform ROM directories.
- Recursive `ports/` catalog for `.sh` entry points and nested port folders; permission refresh sets directories and shell entry points executable without granting world-write or administrator privileges.
- Persistent user data separated from the read-only system.
- KNULLI H700 board files retained as a hardware reference until the new boot chain is independently validated.

## User data layout

```
/userdata/
  roms/
  bios/
  emulators/
  ports/
    *.sh
    <category>/<port-name>/*.sh
  apps/
    appimage/
  saves/
  states/
  config/
  logs/
```

## Current limitations

This scaffold does not yet contain a validated RG35XX Plus defconfig or a bootable image. Do not flash it to a console. Audio, controls and port execution are design requirements, not verified hardware features. AppImage support is not assumed: standard AppImages are commonly built for x86_64 and desktop Linux, while this target is ARM64 with a minimal root filesystem. The future app manager must inspect architecture and runtime dependencies before accepting an application.

See [architecture](../docs/retrolinux2-architecture.md) for the implementation plan and [ports scaffold](ports/README.md) for the port format.


The `retrolinux2-image.yml` workflow builds the Buildroot root filesystem, validates it, packages the `.update` artifact, and assembles the SD image.
