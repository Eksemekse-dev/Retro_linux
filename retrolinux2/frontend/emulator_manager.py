#!/usr/bin/env python3
"""Discover and launch optional emulators from persistent userdata.

Each emulator lives in <root>/<id>/ and contains emulator.conf plus its
standalone executable or libretro core. Commands are argv arrays; no shell is
ever involved.
"""
from __future__ import annotations

import argparse
import configparser
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass

DEFAULT_ROOT = Path(os.environ.get("RETRO_EMULATOR_DIR", "/userdata/emulators"))
ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.-]*$")
PLACEHOLDERS = {"{emulator}", "{core}", "{game}"}


class EmulatorError(ValueError):
    pass


@dataclass(frozen=True)
class Emulator:
    id: str
    name: str
    platform: str
    kind: str
    extensions: tuple[str, ...]
    executable: str
    args: tuple[str, ...]
    directory: Path

    def supports(self, game: Path) -> bool:
        return game.suffix.lower() in self.extensions

    def command(self, game: Path) -> list[str]:
        values = {
            "{emulator}": str((self.directory / self.executable).resolve()),
            "{core}": str((self.directory / self.executable).resolve()),
            "{game}": str(game.resolve()),
        }
        return [values.get(arg, arg) for arg in self.args]


def load_emulator(directory: Path) -> Emulator:
    if not ID_RE.fullmatch(directory.name):
        raise EmulatorError(f"Invalid emulator directory name: {directory.name}")
    config_path = directory / "emulator.conf"
    parser = configparser.ConfigParser(interpolation=None)
    try:
        with config_path.open(encoding="utf-8") as stream:
            parser.read_file(stream)
    except (OSError, configparser.Error) as exc:
        raise EmulatorError(f"{config_path}: {exc}") from exc
    for section in ("emulator", "launch", "files"):
        if not parser.has_section(section):
            raise EmulatorError(f"{config_path}: missing [{section}] section")
    get = parser.get
    name = get("emulator", "name", fallback=directory.name).strip()
    platform = get("emulator", "platform", fallback="").strip().lower()
    kind = get("emulator", "type", fallback="").strip().lower()
    if not name or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", platform):
        raise EmulatorError(f"{config_path}: invalid name or platform")
    if kind not in ("standalone", "libretro"):
        raise EmulatorError(f"{config_path}: type must be standalone or libretro")
    executable = get("launch", "executable", fallback="").strip()
    if not executable or Path(executable).is_absolute() or ".." in Path(executable).parts:
        raise EmulatorError(f"{config_path}: executable must be a relative path inside emulator folder")
    executable_path = directory / executable
    if not executable_path.is_file():
        raise EmulatorError(f"{config_path}: executable/core not found: {executable}")
    if not os.access(executable_path, os.X_OK) and kind == "standalone":
        raise EmulatorError(f"{config_path}: standalone executable is not executable")
    raw_args = get("launch", "args", fallback="").strip()
    try:
        args = tuple(shlex.split(raw_args))
    except ValueError as exc:
        raise EmulatorError(f"{config_path}: invalid args: {exc}") from exc
    if not args or not any("{game}" in arg for arg in args):
        raise EmulatorError(f"{config_path}: launch args must include {{game}}")
    if kind == "libretro" and not any("{core}" in arg for arg in args):
        raise EmulatorError(f"{config_path}: libretro args must include {{core}}")
    if any("{" in arg or "}" in arg for arg in args if not any(p in arg for p in PLACEHOLDERS)):
        raise EmulatorError(f"{config_path}: unknown placeholder")
    raw_ext = get("files", "extensions", fallback="")
    extensions = tuple(sorted({
        item.strip().lower() if item.strip().startswith(".") else "." + item.strip().lower()
        for item in raw_ext.split(";") if item.strip()
    }))
    if not extensions or any(not re.fullmatch(r"\.[a-z0-9]+", ext) for ext in extensions):
        raise EmulatorError(f"{config_path}: invalid or empty extensions list")
    return Emulator(directory.name, name, platform, kind, extensions, executable, args, directory)


def discover(root: Path = DEFAULT_ROOT) -> tuple[list[Emulator], list[str]]:
    found, errors = [], []
    if not root.is_dir():
        return found, errors
    for directory in sorted(root.iterdir()):
        if not directory.is_dir() or directory.is_symlink():
            continue
        try:
            found.append(load_emulator(directory))
        except EmulatorError as exc:
            errors.append(str(exc))
    return found, errors


def candidates(game: Path, emulators: list[Emulator]) -> list[Emulator]:
    return [emu for emu in emulators if emu.supports(game)]


def launch(emu: Emulator, game: Path, extra_args: list[str] | None = None) -> int:
    if not game.is_file():
        raise EmulatorError(f"Game file not found: {game}")
    if not emu.supports(game):
        raise EmulatorError(f"{emu.name} does not support {game.suffix or 'files without extension'}")
    command = emu.command(game) + (extra_args or [])
    return subprocess.call(command, cwd=str(emu.directory))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Retro Linux optional emulator manager")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="emulator directory")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("list", help="list detected emulators and platforms")
    run = sub.add_parser("launch", help="launch a ROM with a matching emulator")
    run.add_argument("game", type=Path)
    run.add_argument("--emulator", help="select emulator ID when multiple match")
    args = parser.parse_args(argv)
    emulators, errors = discover(args.root)
    for error in errors:
        print(f"Config warning: {error}", file=sys.stderr)
    if args.action == "list":
        if not emulators:
            print(f"No emulators installed. Add one under {args.root}/<id>/emulator.conf")
        for emu in emulators:
            print(f"{emu.platform:10} {emu.name} [{emu.kind}] {', '.join(emu.extensions)}")
        return 0
    matches = candidates(args.game, emulators)
    if args.emulator:
        matches = [emu for emu in matches if emu.id == args.emulator]
    if not matches:
        print(f"No configured emulator supports {args.game.suffix}", file=sys.stderr)
        return 2
    if len(matches) > 1:
        print("Multiple emulators match; select one with --emulator:", file=sys.stderr)
        for emu in matches:
            print(f"  {emu.id}: {emu.name}", file=sys.stderr)
        return 2
    try:
        return launch(matches[0], args.game)
    except (EmulatorError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
