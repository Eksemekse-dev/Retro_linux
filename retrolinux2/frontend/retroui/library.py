"""ROM and port discovery."""
from __future__ import annotations

import configparser
from dataclasses import dataclass
from pathlib import Path

from . import paths


@dataclass(frozen=True)
class System:
    ident: str
    name: str
    core: str
    extensions: tuple
    zipped: bool = True
    runtime: str = "libretro"


SYSTEMS = (
    System("nes", "Nintendo (NES)", "fceumm_libretro.so", (".nes", ".unf", ".unif")),
    System("gb", "Game Boy", "gambatte_libretro.so", (".gb",)),
    System("gbc", "Game Boy Color", "gambatte_libretro.so", (".gbc",)),
    System("gba", "Game Boy Advance", "mgba_libretro.so", (".gba",)),
    System("psx", "PlayStation", "pcsx_rearmed_libretro.so",
           (".cue", ".chd", ".pbp", ".m3u", ".iso"), zipped=False),
    System("psp", "Sony PSP", "", (".iso", ".cso", ".pbp", ".chd", ".elf", ".prx"),
           zipped=False, runtime="ppsspp"),
)


@dataclass(frozen=True)
class Entry:
    name: str
    path: Path
    info: str = ""
    runtime: str = "host"


def rom_dirs(system: System) -> list:
    return [paths.ROMS / system.ident, paths.SD2 / "roms" / system.ident,
            paths.SD2 / system.ident]


def games(system: System) -> list:
    wanted = system.extensions + ((".zip",) if system.zipped else ())
    found = {}
    for root in rom_dirs(system):
        if not root.is_dir():
            continue
        for path in root.rglob("*"):
            if path.suffix.lower() in wanted and not path.name.startswith(".") and path.is_file():
                found[path] = Entry(path.stem, path)
    return sorted(found.values(), key=lambda e: e.name.lower())


def appimages() -> list:
    """Every *.AppImage in roms/appimage."""
    found = []
    for root in (paths.ROMS / "appimage", paths.SD2 / "roms" / "appimage"):
        if root.is_dir():
            found += [Entry(path.stem, path) for path in root.iterdir()
                      if path.suffix.lower() == ".appimage" and not path.name.startswith(".")
                      and path.is_file()]
    return sorted(found, key=lambda e: e.name.lower())


def appimage_problem(path) -> str:
    """Check that the AppImage is a 64-bit little-endian AArch64 ELF."""
    try:
        with open(path, "rb") as handle:
            head = handle.read(64)
    except OSError:
        return "Nie można odczytać pliku."
    if len(head) < 20 or head[:4] != b"\x7fELF":
        return "To nie jest plik AppImage/ELF."
    if head[4] != 2 or head[5] != 1:
        return "AppImage musi być 64-bitowy i little-endian."
    machine = int.from_bytes(head[18:20], "little")
    if machine in (3, 62):
        return "Ten AppImage jest dla komputera PC (x86). Potrzebny jest ARM64 (aarch64)."
    if machine != 183:
        return "Ten AppImage jest dla innego procesora. Potrzebny jest aarch64."
    return ""


def ports() -> list:
    """Every *.sh below the ports directories (the chroot tree is skipped)."""
    result = []
    for root in (paths.PORTS, paths.SD2 / "ports"):
        if not root.is_dir():
            continue
        for script in root.rglob("*.sh"):
            relative = script.relative_to(root)
            if relative.parts[0] == "chroot" or script.is_symlink() or not script.is_file():
                continue
            name = str(relative.with_suffix(""))
            info, runtime = str(script.parent), "host"
            meta = configparser.ConfigParser(interpolation=None)
            try:
                meta.read(script.parent / "port.ini", encoding="utf-8")
                if meta.get("port", "entry", fallback="") == script.name:
                    name = meta.get("port", "name", fallback=name)
                    info = meta.get("port", "description", fallback=info)
                    runtime = meta.get("port", "runtime", fallback=runtime)
            except (OSError, UnicodeError, configparser.Error):
                pass
            result.append(Entry(name, script, info, runtime))
    return sorted(result, key=lambda e: e.name.lower())
