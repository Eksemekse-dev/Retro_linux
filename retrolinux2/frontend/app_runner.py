#!/usr/bin/env python3
"""Launch user-selected AppImage or shell applications in an existing X11 session.

This helper does not start an X server. It expects the frontend/session to provide
DISPLAY and (when needed) XAUTHORITY. Applications run as the current unprivileged
user; this is a compatibility launcher, not a security sandbox.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import struct
import subprocess
import sys


class LaunchError(RuntimeError):
    """Raised when an application cannot be launched safely."""


def elf_machine(path: Path) -> int:
    """Return ELF e_machine, rejecting non-ELF or truncated files."""
    try:
        with path.open("rb") as stream:
            header = stream.read(20)
    except OSError as exc:
        raise LaunchError(f"Cannot read application: {exc}") from exc

    if len(header) < 20 or header[:4] != b"\x7fELF":
        raise LaunchError("AppImage runtime is not a valid ELF executable.")
    byte_order = header[5]
    if byte_order == 1:
        return struct.unpack("<H", header[18:20])[0]
    if byte_order == 2:
        return struct.unpack(">H", header[18:20])[0]
    raise LaunchError("AppImage has an invalid ELF byte order.")


def prepare_launch(path: Path, environment: dict[str, str]) -> tuple[list[str], Path, dict[str, str]]:
    """Validate a selected file and return argv, working directory and environment."""
    try:
        app = path.expanduser().resolve(strict=True)
    except OSError as exc:
        raise LaunchError(f"Application does not exist: {path}") from exc

    if not app.is_file():
        raise LaunchError("Selected application is not a regular file.")
    if not os.access(app, os.X_OK):
        raise LaunchError("File is not executable. Set its executable permission first.")

    env = environment.copy()
    if not env.get("DISPLAY"):
        raise LaunchError("No X11 DISPLAY is available. Start the X11 session first.")

    # Select X11 backends for toolkits that otherwise try Wayland.
    env.setdefault("GDK_BACKEND", "x11")
    env.setdefault("QT_QPA_PLATFORM", "xcb")
    env.setdefault("SDL_VIDEODRIVER", "x11")

    suffix = app.suffix.lower()
    if suffix == ".sh":
        command = ["/bin/sh", str(app)]
    elif suffix == ".appimage":
        # ELF e_machine 183 is AArch64. This firmware targets ARM64/H700.
        if elf_machine(app) != 183:
            raise LaunchError("This AppImage is not AArch64/ARM64; Retro Linux targets ARM64.")
        command = [str(app)]
        if env.get("RETRO_APPIMAGE_EXTRACT_AND_RUN") == "1":
            command.append("--appimage-extract-and-run")
    else:
        raise LaunchError("Supported formats are .AppImage and .sh.")

    return command, app.parent, env


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Launch an AppImage or shell script in X11.")
    parser.add_argument("application", type=Path, help="Path to a .AppImage or .sh file")
    parser.add_argument("--confirm", action="store_true",
                        help="Confirm that you trust this application and want to execute it")
    args = parser.parse_args(argv)

    if not args.confirm:
        parser.error("execution requires --confirm after reviewing/trusting the file")

    try:
        command, cwd, env = prepare_launch(args.application, dict(os.environ))
        print(f"Starting {args.application} in X11...", flush=True)
        return subprocess.run(command, cwd=cwd, env=env, check=False).returncode
    except LaunchError as exc:
        print(f"Retro Linux app launcher: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"Retro Linux app launcher: cannot start application: {exc}", file=sys.stderr)
        return 127


if __name__ == "__main__":
    raise SystemExit(main())
