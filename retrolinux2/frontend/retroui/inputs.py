"""evdev input. Codes come from the RG35XX Plus device tree (gpio_keys node)."""
from __future__ import annotations

import configparser
import os
import select
import struct
import time

from . import paths

EVENT = struct.Struct("llHHi")
EV_KEY, EV_ABS = 1, 3
ABS_X, ABS_Y, ABS_HAT0X, ABS_HAT0Y = 0, 1, 16, 17

# These are the codes of the RG35XX Plus device tree, NOT the meanings Linux
# gives the same numbers (BTN_*): here 0x137 is Start and 0x138 is Menu.
# tests/check_keymap.py compares this table with the device tree.
KEYS = {
    0x130: "a", 0x131: "b", 0x132: "x", 0x133: "y",
    0x134: "l1", 0x135: "r1", 0x136: "select", 0x137: "start",
    0x138: "menu", 0x139: "l3", 0x13A: "l2", 0x13B: "r2", 0x13C: "r3",
    115: "volup", 114: "voldown", 116: "power",
    # D-pads reported as keys, and a PC keyboard for development.
    544: "up", 545: "down", 546: "left", 547: "right",
    103: "up", 108: "down", 105: "left", 106: "right",
    28: "a", 1: "b", 15: "menu", 57: "start",
}
REPEATING = ("up", "down", "left", "right", "volup", "voldown")


def load_overrides() -> dict:
    """controls.ini: [buttons] <evdev code> = <name>."""
    keys = dict(KEYS)
    parser = configparser.ConfigParser()
    try:
        parser.read(paths.CONTROLS)
        for code, name in parser.items("buttons"):
            keys[int(code, 0)] = name.strip().lower()
    except (OSError, ValueError, configparser.Error):
        pass
    return keys


class Input:
    def __init__(self) -> None:
        self.keys = load_overrides()
        self.fds: list[int] = []
        self.axis: dict = {}
        self.held: dict = {}
        self.last_raw = ""
        self.logged = 0
        # Called with (button name, pressed) for every change.
        self.listener = None
        self.scan()

    def scan(self) -> None:
        self.close()
        try:
            names = sorted(os.listdir(paths.INPUT_DIR))
        except OSError:
            return
        for name in names:
            if name.startswith("event"):
                try:
                    self.fds.append(os.open(paths.INPUT_DIR / name, os.O_RDONLY | os.O_NONBLOCK))
                except OSError:
                    pass

    def close(self) -> None:
        for fd in self.fds:
            os.close(fd)
        self.fds = []

    def _decode(self, kind: int, code: int, value: int) -> list:
        """Translate one event into newly pressed button names."""
        pressed = []
        # The first events go to ui.log (and so to retro-boot.log on the card).
        if kind in (EV_KEY, EV_ABS) and self.logged < 200:
            self.logged += 1
            print(f"input type={kind} code=0x{code:x} value={value}", flush=True)
        if kind == EV_KEY:
            name = self.keys.get(code)
            if value == 1:
                self.last_raw = f"KEY 0x{code:x} → {name or '?'}"
            if name and value == 1:
                pressed.append(name)
                if name in REPEATING:
                    self.held[name] = time.monotonic() + 0.4
                else:
                    self.held[name] = float("inf")
            elif name and value == 0:
                self.held.pop(name, None)
            if name and value != 2 and self.listener:
                self.listener(name, bool(value))
        elif kind == EV_ABS and code in (ABS_HAT0X, ABS_HAT0Y):
            negative, positive = ("left", "right") if code == ABS_HAT0X else ("up", "down")
            self.held.pop(negative, None)
            self.held.pop(positive, None)
            if self.listener:
                self.listener(negative, value < 0)
                self.listener(positive, value > 0)
            if value:
                name = negative if value < 0 else positive
                self.last_raw = f"ABS {code} = {value} → {name}"
                pressed.append(name)
                self.held[name] = time.monotonic() + 0.4
        return pressed

    def poll(self, timeout: float) -> list:
        now = time.monotonic()
        repeats = [t for n, t in self.held.items() if n in REPEATING]
        if repeats:
            timeout = max(0.0, min(timeout, min(repeats) - now))
        ready, _, _ = select.select(self.fds, [], [], timeout)
        pressed: list = []
        for fd in ready:
            try:
                data = os.read(fd, EVENT.size * 32)
            except OSError:
                os.close(fd)
                self.fds.remove(fd)
                continue
            for offset in range(0, len(data) - EVENT.size + 1, EVENT.size):
                _, _, kind, code, value = EVENT.unpack_from(data, offset)
                pressed += self._decode(kind, code, value)
        now = time.monotonic()
        for name, when in list(self.held.items()):
            if name in REPEATING and when <= now:
                pressed.append(name)
                self.held[name] = now + 0.09
        return pressed

    def drain(self) -> None:
        for fd in self.fds:
            try:
                while os.read(fd, 4096):
                    pass
            except OSError:
                pass
        self.held.clear()
