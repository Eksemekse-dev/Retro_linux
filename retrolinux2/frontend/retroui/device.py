"""Settings and the small amount of hardware control the menu needs."""
from __future__ import annotations

import fcntl
import glob
import json
import os
import struct
import subprocess
import time
from pathlib import Path

from . import paths

DISP_LCD_SET_BRIGHTNESS = 0x102  # sunxi disp2, /dev/disp


def load_settings() -> dict:
    settings = {"brightness": 60, "language": "pl"}
    try:
        data = json.loads(paths.SETTINGS.read_text(encoding="utf-8"))
        settings.update({k: data[k] for k in settings if k in data})
    except (OSError, ValueError, TypeError):
        pass
    return settings


def _atomic_write(path: Path, text: str) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(path.name + ".tmp")
        temporary.write_text(text, encoding="utf-8")
        os.replace(temporary, path)
    except OSError:
        pass


def save_settings(settings: dict) -> None:
    _atomic_write(paths.SETTINGS, json.dumps(settings))


def volume() -> int:
    try:
        return max(0, min(100, int(paths.VOLUME.read_text().strip())))
    except (OSError, ValueError):
        return 70


def set_volume(value: int) -> None:
    _atomic_write(paths.VOLUME, f"{max(0, min(100, value))}\n")
    try:  # the games run as an unprivileged user and update this file too
        os.chmod(paths.VOLUME, 0o666)
    except OSError:
        pass


def set_brightness(percent: int) -> bool:
    level = max(10, min(255, percent * 255 // 100))
    try:
        fd = os.open("/dev/disp", os.O_RDWR)
    except OSError:
        return False
    try:
        args = bytearray(struct.pack("LLLL", 0, level, 0, 0))
        fcntl.ioctl(fd, DISP_LCD_SET_BRIGHTNESS, args)
        return True
    except OSError:
        return False
    finally:
        os.close(fd)


def battery() -> str:
    for supply in glob.glob("/sys/class/power_supply/*"):
        try:
            if Path(supply, "type").read_text().strip() != "Battery":
                continue
            percent = Path(supply, "capacity").read_text().strip()
            status = Path(supply, "status").read_text().strip()
            return f"{percent}% ⚡" if status == "Charging" else f"{percent}%"
        except OSError:
            continue
    return ""


def clock() -> str:
    return time.strftime("%H:%M")


def address() -> str:
    try:
        output = subprocess.run(["ip", "-4", "-o", "addr", "show", "scope", "global"],
                                capture_output=True, text=True, timeout=3).stdout
        return ", ".join(line.split()[3].split("/")[0] for line in output.splitlines()) or "—"
    except (OSError, subprocess.SubprocessError):
        return "—"


def network_status() -> str:
    """Return a truthful USB-iPhone/Wi-Fi internet status for the top bar."""
    iphone = False
    try:
        for entry in Path("/sys/class/net").iterdir():
            if entry.name == "lo":
                continue
            driver = entry / "device" / "driver"
            try:
                if driver.resolve().name == "ipheth":
                    iphone = True
                    break
            except OSError:
                continue
    except OSError:
        pass

    try:
        route = subprocess.run(
            ["ip", "-4", "route", "get", "1.1.1.1"],
            capture_output=True, text=True, timeout=2
        )
        has_route = route.returncode == 0 and "dev " in route.stdout
    except (OSError, subprocess.SubprocessError):
        has_route = False

    online = False
    if has_route:
        import socket
        try:
            with socket.create_connection(("1.1.1.1", 53), timeout=1.0):
                online = True
        except OSError:
            online = False

    if iphone:
        return "iPhone • Internet" if online else "iPhone • offline"
    if online:
        return "Wi-Fi • Internet"
    return "Offline"


def command(*args: str) -> None:
    try:
        subprocess.run(args, check=False, timeout=60)
    except (OSError, subprocess.SubprocessError):
        pass
