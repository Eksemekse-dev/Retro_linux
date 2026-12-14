#!/usr/bin/env python3
"""Unit tests for AppImage architecture validation and executable staging."""
import os
import stat
import sys
import tempfile
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "frontend"))


def make_elf(machine: int, elf_class: int = 2, endian: int = 1) -> bytes:
    data = bytearray(64)
    data[:4] = b"\x7fELF"
    data[4], data[5] = elf_class, endian
    data[18:20] = machine.to_bytes(2, "little")
    return bytes(data)


def main() -> None:
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        os.environ["RETRO_USER"] = ""
        os.environ["RETRO_USERDATA"] = str(root / "userdata")
        os.environ["RETRO_APPIMAGE_CACHE"] = str(root / "cache")
        from retroui import launcher, library

        good = root / "good.AppImage"
        good.write_bytes(make_elf(183) + b"appimage payload")
        assert library.appimage_problem(good) == ""

        bad_arch = root / "x86.AppImage"
        bad_arch.write_bytes(make_elf(62))
        assert "x86" in library.appimage_problem(bad_arch)

        bad_class = root / "32bit.AppImage"
        bad_class.write_bytes(make_elf(183, elf_class=1))
        assert "64-bit" in library.appimage_problem(bad_class)

        staged = launcher.stage_appimage(good)
        assert staged.read_bytes() == good.read_bytes()
        assert stat.S_IMODE(staged.stat().st_mode) & 0o111
        print("AppImage tests passed")


if __name__ == "__main__":
    main()
