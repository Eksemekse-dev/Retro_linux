"""A small X11 server for programs that need a window: the browser and AppImages.

The vendor kernel has no X driver, so Xvfb draws into a file in memory and the
launcher copies it to the framebuffer. The buttons are turned into X events
with the XTEST extension, so no udev, VT or input driver is involved.
"""
from __future__ import annotations

import ctypes
import mmap
import os
import shutil
import struct
import subprocess
import tempfile
import time
from pathlib import Path

from . import launcher, mapper, paths
from .screen import HEIGHT, WIDTH

DISPLAY = os.environ.get("RETRO_DISPLAY", ":0")

# Keysyms of the names used by the button mapping (see mapper.TARGETS).
KEYSYMS = {"up": 0xFF52, "down": 0xFF54, "left": 0xFF51, "right": 0xFF53,
           "enter": 0xFF0D, "esc": 0xFF1B, "space": 0x20, "tab": 0xFF09,
           "backspace": 0xFF08, "shift": 0xFFE1, "ctrl": 0xFFE3, "alt": 0xFFE9}
KEYSYMS.update({c: ord(c) for c in "abcdefghijklmnopqrstuvwxyz0123456789"})
KEYSYMS.update({f"f{n}": 0xFFBD + n for n in range(1, 13)})
BUTTON_NUMBERS = {"mouse_left": 1, "mouse_middle": 2, "mouse_right": 3,
                  "wheel_up": 4, "wheel_down": 5}
MOVES = {"move_up": (0, -8), "move_down": (0, 8), "move_left": (-8, 0), "move_right": (8, 0)}


def available() -> bool:
    return Path(paths.XVFB).is_file()


class XTest:
    """The few Xlib calls needed to press keys and move the pointer."""

    def __init__(self, display: str, alive=lambda: True) -> None:
        # Xlib exits the whole program on a broken connection, so nothing
        # may talk to a server that is gone.
        self.alive = alive
        x = self.x = ctypes.CDLL("libX11.so.6")
        t = self.t = ctypes.CDLL("libXtst.so.6")
        pointer, ulong, integer = ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int
        x.XOpenDisplay.restype = pointer
        x.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x.XKeysymToKeycode.restype = ctypes.c_ubyte
        x.XKeysymToKeycode.argtypes = [pointer, ulong]
        x.XkbKeycodeToKeysym.restype = ulong
        x.XkbKeycodeToKeysym.argtypes = [pointer, ctypes.c_ubyte, integer, integer]
        x.XFlush.argtypes = x.XCloseDisplay.argtypes = [pointer]
        x.XDefaultRootWindow.restype = ulong
        x.XDefaultRootWindow.argtypes = [pointer]
        x.XQueryPointer.argtypes = [pointer, ulong] + [pointer] * 7
        t.XTestFakeKeyEvent.argtypes = [pointer, ctypes.c_uint, integer, ulong]
        t.XTestFakeButtonEvent.argtypes = [pointer, ctypes.c_uint, integer, ulong]
        t.XTestFakeRelativeMotionEvent.argtypes = [pointer, integer, integer, ulong]
        t.XTestFakeMotionEvent.argtypes = [pointer, integer, integer, integer, ulong]
        self.display = x.XOpenDisplay(display.encode())
        if not self.display:
            raise OSError(f"cannot open X display {display}")

    def key(self, keysym: int, pressed: bool) -> None:
        if not self.alive():
            return
        code = self.x.XKeysymToKeycode(self.display, keysym)
        if code:
            self.t.XTestFakeKeyEvent(self.display, code, int(pressed), 0)
            self.x.XFlush(self.display)

    def type(self, keysym: int) -> None:
        """Press and release a key, holding Shift when the layout needs it."""
        code = self.x.XKeysymToKeycode(self.display, keysym)
        shift = bool(code) and self.x.XkbKeycodeToKeysym(self.display, code, 0, 0) != keysym \
            and self.x.XkbKeycodeToKeysym(self.display, code, 0, 1) == keysym
        if shift:
            self.key(KEYSYMS["shift"], True)
        self.key(keysym, True)
        self.key(keysym, False)
        if shift:
            self.key(KEYSYMS["shift"], False)

    def button(self, number: int, pressed: bool) -> None:
        if not self.alive():
            return
        self.t.XTestFakeButtonEvent(self.display, number, int(pressed), 0)
        self.x.XFlush(self.display)

    def move(self, dx: int, dy: int) -> None:
        if not self.alive():
            return
        self.t.XTestFakeRelativeMotionEvent(self.display, dx, dy, 0)
        self.x.XFlush(self.display)

    def move_to(self, x: int, y: int) -> None:
        if not self.alive():
            return
        self.t.XTestFakeMotionEvent(self.display, 0, x, y, 0)
        self.x.XFlush(self.display)

    def pointer(self) -> tuple:
        if not self.alive():
            return 0, 0
        windows = ctypes.c_ulong(), ctypes.c_ulong()
        values = [ctypes.c_int() for _ in range(4)]
        mask = ctypes.c_uint()
        self.x.XQueryPointer(self.display, self.x.XDefaultRootWindow(self.display),
                             *map(ctypes.byref, (*windows, *values, mask)))
        return values[0].value, values[1].value

    def close(self) -> None:
        if self.alive():
            self.x.XCloseDisplay(self.display)


class XServer:
    """One Xvfb for as long as one program runs."""

    def __init__(self) -> None:
        self.directory = Path(tempfile.mkdtemp(prefix="xvfb-"))
        self.process = self.test = self.map = None
        self.last = b""
        try:
            self._start()
        except BaseException:
            self.close()
            raise

    def _start(self) -> None:
        # Xvfb runs as the unprivileged user and cannot create this folder.
        try:
            os.makedirs("/tmp/.X11-unix", exist_ok=True)
            os.chmod("/tmp/.X11-unix", 0o1777)
        except OSError:
            pass  # already there, made by someone else
        self._clear_old_server()
        identity = launcher._identity()
        if identity:
            os.chown(self.directory, identity["user"], identity["group"])
        self.process = launcher.spawn(
            [paths.XVFB, DISPLAY, "-screen", "0", f"{WIDTH}x{HEIGHT}x24", "-nolisten", "tcp",
             "-ac", "-fbdir", str(self.directory)], self.directory, paths.LOGS / "xvfb.log")
        deadline = time.monotonic() + 15
        screen_file = self.directory / "Xvfb_screen0"
        while True:
            if self.process.poll() is not None:
                raise OSError("Serwer X11 nie wystartował (zobacz xvfb.log).")
            if screen_file.is_file() and screen_file.stat().st_size > WIDTH * HEIGHT * 4:
                try:
                    self.test = XTest(DISPLAY, lambda: self.process is not None and self.process.poll() is None)
                    break
                except OSError:
                    if time.monotonic() > deadline:
                        raise
            if time.monotonic() > deadline:
                raise OSError("Serwer X11 nie odpowiada (zobacz xvfb.log).")
            time.sleep(0.05)
        with open(screen_file, "rb") as handle:
            self.map = mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ)
        # XWD file: a header of 32-bit words, the colour map, then the pixels.
        header = self.map[:100]
        order = ">" if header[4:8] == b"\x00\x00\x00\x07" else "<"
        words = struct.unpack(order + "25I", header)
        self.offset = words[0] + words[19] * 12
        self.stride = words[12]
        self.last = self._pixels()
        self.test.move_to(WIDTH // 2, HEIGHT // 2)

    @staticmethod
    def _clear_old_server() -> None:
        """A server left over from an earlier run holds the display number."""
        number = DISPLAY.lstrip(":")
        lock = Path(f"/tmp/.X{number}-lock")
        try:
            pid = int(lock.read_text().strip())
            if "Xvfb" in Path(f"/proc/{pid}/cmdline").read_text():
                os.kill(pid, 9)
                time.sleep(0.2)
        except (OSError, ValueError):
            pass
        for stale in (lock, Path(f"/tmp/.X11-unix/X{number}")):
            try:
                stale.unlink()
            except OSError:
                pass

    def _pixels(self) -> bytes:
        if self.stride == WIDTH * 4:
            return self.map[self.offset:self.offset + WIDTH * HEIGHT * 4]
        return b"".join(self.map[start:start + WIDTH * 4] for start in
                        range(self.offset, self.offset + self.stride * HEIGHT, self.stride))

    def frame(self, force: bool = False) -> bytearray | None:
        """The picture as BGRA, or None while nothing has changed."""
        pixels = self._pixels()
        if pixels == self.last and not force:
            return None
        self.last = pixels
        frame = bytearray(pixels)
        frame[3::4] = b"\xff" * (WIDTH * HEIGHT)
        return frame

    def close(self) -> None:
        if self.test:
            self.test.close()
        if self.map:
            self.map.close()
        if self.process:
            launcher.stop(self.process)
        shutil.rmtree(self.directory, ignore_errors=True)
        self.test = self.map = self.process = None


class XDevice:
    """mapper.VirtualDevice for an X server: the same button mapping."""

    def __init__(self, test: XTest, mapping: dict) -> None:
        self.test, self.mapping = test, mapping
        self.down: set = set()
        self.moving: dict = {}
        self.last_move = 0.0

    def button(self, name: str, pressed: bool) -> None:
        if pressed == (name in self.down):
            return
        (self.down.add if pressed else self.down.discard)(name)
        target = self.mapping.get(name, "none")
        if target in KEYSYMS:
            self.test.key(KEYSYMS[target], pressed)
        elif target in BUTTON_NUMBERS:
            self.test.button(BUTTON_NUMBERS[target], pressed)
        elif target in MOVES:
            if pressed:
                self.moving[name] = MOVES[target]
                self.test.move(*MOVES[target])
                self.last_move = time.monotonic()
            else:
                self.moving.pop(name, None)

    def tick(self) -> None:
        if self.moving and time.monotonic() - self.last_move >= 0.016:
            for step in list(self.moving.values()):
                self.test.move(*step)
            self.last_move = time.monotonic()

    def close(self) -> None:
        for name in list(self.down):
            self.button(name, False)


class Devices:
    """Feed one set of buttons to uinput and to X at once."""

    def __init__(self, *devices) -> None:
        self.devices = [d for d in devices if d]

    @property
    def moving(self) -> bool:
        return any(d.moving for d in self.devices)

    def button(self, name: str, pressed: bool) -> None:
        for device in self.devices:
            device.button(name, pressed)

    def tick(self) -> None:
        for device in self.devices:
            device.tick()

    def close(self) -> None:
        for device in self.devices:
            device.close()
