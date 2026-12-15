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
USB_MODES = ("iphone", "adb", "rndis")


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
    try:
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


def usb_internet_event() -> str:
    """Read the latest USB tethering transition written by the root watcher."""
    try:
        return Path("/run/usb-internet-event").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def usb_internet_status() -> str:
    try:
        return Path("/run/usb-internet-status").read_text(encoding="utf-8").strip()
    except OSError:
        return "unknown"


def iphone_proxy_status() -> str:
    """State written by S23iphone-internet: connected, no_app or no_device."""
    try:
        return Path("/run/iphone-internet-status").read_text(encoding="utf-8").strip()
    except OSError:
        return "unknown"


def adbd_status() -> str:
    try:
        return Path("/run/adbd-status").read_text(encoding="utf-8").strip()
    except OSError:
        return "stopped"


def usb_mode() -> str:
    mode_file = paths.CONFIG / "usb-mode"
    try:
        mode = mode_file.read_text(encoding="utf-8").strip()
        if mode in USB_MODES:
            return mode
    except OSError:
        pass
    return "iphone"


def set_usb_mode(mode: str) -> str:
    if mode not in USB_MODES:
        mode = "iphone"
    _atomic_write(paths.CONFIG / "usb-mode", mode + "\n")
    helper = os.environ.get("RETRO_USB_MODE_BIN", "/usr/sbin/retro-usb-mode")
    if Path(helper).is_file():
        command(helper, "set", mode)
    return mode


def space(path: str) -> str:
    try:
        stat = os.statvfs(path)
    except OSError:
        return "—"
    unit = stat.f_frsize / 1e9
    return f"wolne {stat.f_bavail * unit:.1f} z {stat.f_blocks * unit:.1f} GB"


def network_status() -> str:
    """Show the active internet route without mistaking a USB link for internet."""
    if iphone_proxy_status() == "connected":
        return "iPhone • Internet"
    iphone = False
    usb = False
    try:
        for entry in Path("/sys/class/net").iterdir():
            if entry.name == "lo":
                continue
            driver = entry / "device" / "driver"
            try:
                driver_name = driver.resolve().name
            except OSError:
                driver_name = ""
            if driver_name == "ipheth":
                iphone = True
            if entry.name == "usb0" or "rndis" in driver_name:
                usb = True
    except OSError:
        pass
    route_device = ""
    try:
        route = subprocess.run(
            ["ip", "-4", "route", "get", "1.1.1.1"],
            capture_output=True, text=True, timeout=2
        )
        if route.returncode == 0:
            fields = route.stdout.split()
            if "dev" in fields:
                route_device = fields[fields.index("dev") + 1]
    except (OSError, subprocess.SubprocessError):
        pass
    online = False
    if route_device:
        import socket
        try:
            with socket.create_connection(("1.1.1.1", 53), timeout=1.0):
                online = True
        except OSError:
            online = False
    if route_device == "usb0" or (usb and not route_device):
        return "USB • Internet" if online else "USB • offline"
    if iphone:
        return "iPhone • Internet" if online else "iPhone • offline"
    if online:
        return "Wi-Fi • Internet"
    if usb_mode() == "adb" and adbd_status() == "ready":
        return "ADB"
    return "Offline"


def command(*args: str) -> None:
    try:
        subprocess.run(args, check=False, timeout=60)
    except (OSError, subprocess.SubprocessError):
        pass
