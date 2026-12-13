# Retro_linux

Custom firmware project based on [KNULLI](https://github.com/knulli-cfw/knulli-linux), targeting the **Anbernic RG35XX Plus**.

## Target hardware

- Device: Anbernic RG35XX Plus
- Platform family: Allwinner H700
- Upstream device profile: `rg35xx-plus`
- Upstream source: `upstream/knulli-linux` (Git submodule)

The upstream profile is maintained by KNULLI. Retro_linux-specific changes should be kept outside the submodule so upstream updates do not overwrite project work.

## Repository layout

- `upstream/knulli-linux` — pinned KNULLI source repository.
- `.github/workflows/update-knulli.yml` — scheduled/manual upstream reference update.
- `docs/device-profile.md` — target notes and development constraints.

## Building

Builds must use the KNULLI Buildroot environment and the matching H700 `rg35xx-plus` device configuration. Do not substitute the generic RG35XX, RG35XX-H, or RG35XX-SP profiles.

See [docs/building.md](docs/building.md) for the verified H700 build command, target checks, and the current device-profile caveat. Read the [KNULLI documentation](https://knulli.org/) before building or flashing an image.

## Safety and performance

Retro_linux will prefer conservative, hardware-aware performance settings. No default will force CPU/GPU clocks beyond device-supported limits or disable thermal protections. Changes affecting boot, storage, power, or thermal management must be tested on the exact target before being included in a release.

## License

KNULLI and its components retain their respective upstream licenses. Project-specific files will state their license when added.
