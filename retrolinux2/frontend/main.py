#!/usr/bin/env python3
"""Retro Linux 2.0 frontend bootstrap.

Source scaffold only. Hardware audio, display and controller mappings must
be validated on the RG35XX Plus before this becomes the production launcher.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import sys


SDL_INIT_AUDIO = 0x00000010
SDL_INIT_VIDEO = 0x00000020
SDL_INIT_GAMECONTROLLER = 0x00002000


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

    sdl.SDL_Init.argtypes = [ctypes.c_uint32]
    sdl.SDL_Init.restype = ctypes.c_int
    sdl.SDL_GetError.restype = ctypes.c_char_p
    sdl.SDL_Quit.argtypes = []
    sdl.SDL_NumJoysticks.argtypes = []
    sdl.SDL_NumJoysticks.restype = ctypes.c_int
    sdl.SDL_IsGameController.argtypes = [ctypes.c_int]
    sdl.SDL_IsGameController.restype = ctypes.c_int

    requested = SDL_INIT_VIDEO | SDL_INIT_AUDIO | SDL_INIT_GAMECONTROLLER
    if sdl.SDL_Init(requested) != 0:
        error = sdl.SDL_GetError()
        message = error.decode("utf-8", "replace") if error else "unknown SDL2 error"
        print(f"Retro Linux 2.0: SDL2 initialization failed: {message}", file=sys.stderr)
        return 1

    try:
        joystick_count = sdl.SDL_NumJoysticks()
        controller_count = sum(
            1 for index in range(max(0, joystick_count))
            if sdl.SDL_IsGameController(index)
        )
        print("Retro Linux 2.0 SDL2 runtime initialized.")
        print(f"Detected joystick devices: {joystick_count}")
        print(f"Recognized game controllers: {controller_count}")
        print("Audio subsystem initialized; physical speaker output is not yet verified.")
    finally:
        sdl.SDL_Quit()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
