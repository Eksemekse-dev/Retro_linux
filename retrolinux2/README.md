# Retro Linux 2.0

Independent lightweight firmware initiative for the Anbernic RG35XX Plus (Allwinner H700).

## Status

**Architecture and source scaffold only. Not bootable yet.** The existing KNULLI-based build remains untouched. Hardware boot integration, kernel/device-tree selection, storage layout, Wi-Fi, audio, suspend/resume, controller mapping, and emulator validation are still required.

## Design

- Buildroot for the minimal userspace.
- Python 3 for the launcher and system management.
- SDL2/SDL2_ttf system libraries accessed through Python `ctypes` (avoids depending on the removed Buildroot `python-pygame` package).
- Independent emulator processes, with per-platform ROM directories.
- Persistent user data separated from the read-only system.
- KNULLI H700 board files retained as a hardware reference until the new boot chain is independently validated.

## Layout

- `external/` — Buildroot external tree.
- `frontend/` — Python launcher prototype.
- `docs/architecture.md` — system architecture and staged implementation plan.

## Current limitations

This scaffold does not yet contain a validated RG35XX Plus defconfig or a bootable image. Do not flash it to a console. AppImage support is not assumed: standard AppImages are commonly built for x86_64 and desktop Linux, while this target is ARM64 with a minimal root filesystem. The future app manager must inspect architecture and runtime dependencies before accepting an application.

See [architecture](../docs/retrolinux2-architecture.md) for the implementation plan.
