#!/usr/bin/env python3
"""Both button tables must match the device tree. Usage: check_keymap.py DTS"""
import re
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "frontend"))
from retroui.inputs import KEYS  # noqa: E402

# Device tree label -> launcher button name
NAMES = {"a": "a", "b": "b", "x": "x", "y": "y", "start": "start", "select": "select",
         "L1": "l1", "L2": "l2", "L3": "l3", "R1": "r1", "R2": "r2", "R3": "r3",
         "Menu": "menu", "Vol up": "volup", "vol down": "voldown"}
RETRORUN = {"select": "SELECT", "start": "START", "l1": "L", "r1": "R"}


def main() -> int:
    tree = Path(sys.argv[1]).read_text()
    source = (PROJECT / "retrorun/retrorun.c").read_text()
    found = 0
    for label, body in re.findall(r'label = "GPIO Key ([^"]+)";(.*?)\};', tree, re.S):
        if label not in NAMES:
            continue
        name = NAMES[label]
        code = int(re.search(r"linux,code = <(0x[0-9a-f]+)>", body).group(1), 16)
        assert KEYS.get(code) == name, f"launcher: {code:#x} should be {name}, is {KEYS.get(code)}"
        if code >= 0x130:
            wanted = "BTN_MENU" if name == "menu" else \
                "RETRO_DEVICE_ID_JOYPAD_" + RETRORUN.get(name, name.upper())
            assert re.search(rf"\{{ 0x{code:x}, {wanted} \}}", source), f"retrorun: {code:#x} != {wanted}"
        found += 1
    assert found == len(NAMES), f"only {found} buttons found in the device tree"
    print(f"keymap matches the device tree ({found} buttons)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
