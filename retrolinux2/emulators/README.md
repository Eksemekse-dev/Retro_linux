# Optional emulator layout

Install each emulator under `/userdata/emulators/<id>/`. The directory must
contain `emulator.conf` and its own executable or core. This partition is
persistent across rootfs updates.

Use `retro-emulators list` to discover configured systems and
`retro-emulators launch /userdata/roms/gba/game.gba` to launch a matching
emulator. If more than one emulator matches an extension, pass
`--emulator <id>`.

Configuration uses INI sections. `type` is `standalone` or `libretro`;
`executable` is a relative path inside the emulator folder; `args` is a
space-separated argv template. Supported placeholders are `{emulator}`,
`{core}` and `{game}`. For paths containing spaces, quote the argument
using standard shell-like quoting, e.g. `args={emulator} "{game}"`.

No shell is invoked. Do not add `;`, pipes, redirects or shell fragments to
`args`: they are passed as ordinary process arguments. Emulator packages
are optional and are not part of the base firmware. For libretro, install a
RetroArch binary separately alongside the core and adjust `args` accordingly.

Example configurations are templates only; they do not bundle emulator
binaries, BIOS files or ROMs.
