#!/usr/bin/env python3
"""Retro Linux 2.0 frontend bootstrap.

This is a source scaffold, not yet a hardware-ready launcher. It deliberately
fails with a clear message if the SDL2 runtime is not installed.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import os
import sys


def load_library(name: str) -> ctypes.CDLL:
    path = ctypes.util.find_library(name)
    if not path:
        raise RuntimeError(f"Required system library not found: {name}")
    return ctypes.CDLL(path)


def main() -> int:
    try:
        sdl = load_library("SDL2")
    except RuntimeError as exc:
        print(f"Retro Linux 2.0: {exc}", file=sys.stderr)
        return 1

    # SDL2 initialization is intentionally the only active runtime behavior
    # in this first scaffold. Rendering, controller mapping and navigation
    # will be added after the H700 display/input stack is validated.
    sdl.SDL_Init.argtypes = [ctypes.c_uint32]
    sdl.SDL_Init.restype = ctypes.c_int
    sdl.SDL_GetError.restype = ctypes.c_char_p
    sdl.SDL_Quit.argtypes = []

    # SDL_INIT_VIDEO | SDL_INIT_GAMECONTROLLER
    if sdl.SDL_Init(0x00000020 | 0x00002000) != 0:
        error = sdl.SDL_GetError()
        message = error.decode("utf-8", "replace") if error else "unknown SDL2 error"
        print(f"Retro Linux 2.0: SDL2 initialization failed: {message}", file=sys.stderr)
        return 1

    sdl.SDL_Quit()
    print("Retro Linux 2.0 frontend runtime initialized successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
