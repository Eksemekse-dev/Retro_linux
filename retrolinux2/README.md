# Retro Linux 2.0

Independent lightweight firmware initiative for the Anbernic RG35XX Plus (Allwinner H700).

## Status

**CI image build is implemented, but hardware boot is not yet verified.** The `retrolinux2-image.yml` workflow builds the Buildroot root filesystem and assembles an RG35XX Plus SD image. A successful CI artifact is not proof of a working device image; display, audio, controls, Wi-Fi, storage, shutdown and thermals still require physical testing.

## Design

- Buildroot for the minimal userspace.
- Python 3 for the launcher and system management.
- Emulator-free base image: no PPSSPP, RetroArch, libretro cores, or emulator binaries are built.
- SDL2/SDL2_ttf system libraries accessed through Python `ctypes` (avoids depending on the removed Buildroot `python-pygame` package).
- SDL2 audio plus ALSA userspace for speaker/headphone output, after the H700 codec/amplifier path is identified and tested.
- SDL2 GameController/joystick input for the built-in gamepad, with configurable mappings.
- Recursive `ports/` catalog for `.sh` entry points and nested port folders; permission refresh sets directories and shell entry points executable without granting world-write or administrator privileges.
- Persistent user data separated from the read-only system.
- KNULLI H700 board files retained as a hardware reference until the new boot chain is independently validated.

## User data layout

```
/userdata/
  roms/
  bios/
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

The RG35XX Plus Buildroot defconfig and SD image assembly workflow are present, but do not flash an artifact until the image workflow passes and the image is inspected. Audio, controls and port execution remain unverified on hardware. The X11 application launcher accepts only AArch64 AppImages and shell scripts, and requires an already-running X11 server; this repository does not yet package or start Xorg, so the launcher alone does not provide an X11 desktop.

See [architecture](../docs/retrolinux2-architecture.md) for the implementation plan and [ports scaffold](ports/README.md) for the port format.


The `retrolinux2-image.yml` workflow builds the Buildroot root filesystem, validates it, packages the `.update` artifact, and assembles the SD image.
