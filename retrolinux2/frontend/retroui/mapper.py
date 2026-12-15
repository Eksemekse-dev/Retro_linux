"""Turn gamepad buttons into a virtual keyboard and mouse (/dev/uinput)."""
from __future__ import annotations

import fcntl
import json
import os
import struct
import time
from pathlib import Path

from . import paths

UI_SET_EVBIT, UI_SET_KEYBIT, UI_SET_RELBIT = 0x40045564, 0x40045565, 0x40045566
UI_DEV_CREATE, UI_DEV_DESTROY = 0x5501, 0x5502
EV_SYN, EV_KEY, EV_REL = 0, 1, 2
REL_X, REL_Y, REL_WHEEL = 0, 1, 8
EVENT = struct.Struct("llHHi")
UINPUT = os.environ.get("RETRO_UINPUT", "/dev/uinput")

# Buttons that can be mapped. Menu stays free: Menu + Start closes the app.
BUTTONS = ("up", "down", "left", "right", "a", "b", "x", "y",
           "l1", "r1", "l2", "r2", "l3", "r3", "select", "start")


def _targets() -> dict:
    """name -> (label, key code) or (label, relative axis, step)."""
    table = {"none": ("—",)}
    keys = [("up", "Strzałka w górę", 103), ("down", "Strzałka w dół", 108),
            ("left", "Strzałka w lewo", 105), ("right", "Strzałka w prawo", 106),
            ("enter", "Enter", 28), ("esc", "Esc", 1), ("space", "Spacja", 57),
            ("tab", "Tab", 15), ("backspace", "Backspace", 14), ("shift", "Shift", 42),
            ("ctrl", "Ctrl", 29), ("alt", "Alt", 56)]
    for name, label, code in keys:
        table[name] = ("Klawisz " + label, code)
    for row, first in (("qwertyuiop", 16), ("asdfghjkl", 30), ("zxcvbnm", 44)):
        for offset, letter in enumerate(row):
            table[letter] = ("Klawisz " + letter.upper(), first + offset)
    for offset, digit in enumerate("1234567890"):
        table[digit] = ("Klawisz " + digit, 2 + offset)
    for number in range(1, 13):
        table[f"f{number}"] = (f"Klawisz F{number}", 58 + number if number <= 10 else 76 + number)
    table.update({
        "mouse_left": ("Mysz: lewy przycisk", 0x110),
        "mouse_right": ("Mysz: prawy przycisk", 0x111),
        "mouse_middle": ("Mysz: środkowy przycisk", 0x112),
        "move_up": ("Mysz: ruch w górę", "rel", REL_Y, -8),
        "move_down": ("Mysz: ruch w dół", "rel", REL_Y, 8),
        "move_left": ("Mysz: ruch w lewo", "rel", REL_X, -8),
        "move_right": ("Mysz: ruch w prawo", "rel", REL_X, 8),
        "wheel_up": ("Mysz: kółko w górę", "rel", REL_WHEEL, 1),
        "wheel_down": ("Mysz: kółko w dół", "rel", REL_WHEEL, -1),
    })
    return table


TARGETS = _targets()

DEFAULTS = {"up": "up", "down": "down", "left": "left", "right": "right", "a": "enter",
            "b": "esc", "x": "space", "y": "tab", "l1": "mouse_left", "r1": "mouse_right",
            "l2": "shift", "r2": "ctrl", "l3": "none", "r3": "none",
            "select": "backspace", "start": "enter"}

BROWSER_DEFAULTS = {
    "up": "move_up", "down": "move_down", "left": "move_left", "right": "move_right",
    "a": "mouse_left", "b": "mouse_right", "x": "enter", "y": "tab",
    "l1": "wheel_up", "r1": "wheel_down", "l2": "backspace", "r2": "space",
    "l3": "none", "r3": "none", "select": "esc", "start": "enter",
}


def mapping_file(app: Path) -> Path:
    return paths.CONFIG / "mappings" / (app.name + ".json")


def load(app: Path, defaults: dict | None = None) -> dict:
    mapping = dict(defaults or DEFAULTS)
    try:
        saved = json.loads(mapping_file(app).read_text(encoding="utf-8"))
        mapping.update({k: v for k, v in saved.items() if k in BUTTONS and v in TARGETS})
    except (OSError, ValueError, AttributeError):
        pass
    return mapping


def save(app: Path, mapping: dict) -> None:
    target = mapping_file(app)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(mapping, indent=1), encoding="utf-8")


class VirtualDevice:
    def __init__(self, mapping: dict) -> None:
        self.mapping = mapping
        self.down: set = set()
        self.moving: dict = {}
        self.last_move = 0.0
        self.fd = os.open(UINPUT, os.O_WRONLY | os.O_NONBLOCK)
        fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_KEY)
        fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_REL)
        for target in TARGETS.values():
            if len(target) == 2:
                fcntl.ioctl(self.fd, UI_SET_KEYBIT, target[1])
        for axis in (REL_X, REL_Y, REL_WHEEL):
            fcntl.ioctl(self.fd, UI_SET_RELBIT, axis)
        # struct uinput_user_dev: name, bus/vendor/product/version, effects, abs arrays
        os.write(self.fd, struct.pack("80sHHHHI1024x", b"Retro keyboard and mouse", 3, 1, 1, 1, 0))
        fcntl.ioctl(self.fd, UI_DEV_CREATE)

    def _send(self, kind: int, code: int, value: int) -> None:
        os.write(self.fd, EVENT.pack(0, 0, kind, code, value) + EVENT.pack(0, 0, EV_SYN, 0, 0))

    def button(self, name: str, pressed: bool) -> None:
        if pressed == (name in self.down):
            return
        (self.down.add if pressed else self.down.discard)(name)
        target = TARGETS[self.mapping.get(name, "none")]
        if len(target) == 2:
            self._send(EV_KEY, target[1], int(pressed))
        elif len(target) == 4:
            if pressed:
                self.moving[name] = (target[2], target[3])
                self._send(EV_REL, target[2], target[3])
                self.last_move = time.monotonic()
            else:
                self.moving.pop(name, None)

    def tick(self) -> None:
        """Keep the pointer moving while a direction is held."""
        now = time.monotonic()
        for axis, step in list(self.moving.values()):
            if now - self.last_move >= (0.1 if axis == REL_WHEEL else 0.016):
                self._send(EV_REL, axis, step)
        if any(now - self.last_move >= (0.1 if a == REL_WHEEL else 0.016) for a, _ in self.moving.values()):
            self.last_move = now

    def close(self) -> None:
        for name in list(self.down):
            self.button(name, False)
        try:
            fcntl.ioctl(self.fd, UI_DEV_DESTROY)
        finally:
            os.close(self.fd)


def open_nodes() -> None:
    """There is no udev: let the unprivileged app read the new input devices."""
    import grp
    try:
        group = grp.getgrnam("input").gr_gid
    except KeyError:
        return
    for node in paths.INPUT_DIR.glob("*"):
        if node.name.startswith(("event", "mouse")) or node.name == "mice":
            try:
                os.chown(node, -1, group)
                os.chmod(node, 0o660)
            except OSError:
                pass
