"""Filesystem locations. Every one can be overridden for tests on a PC."""
import os
from pathlib import Path


def _path(name: str, default: str) -> Path:
    return Path(os.environ.get(name, default))


USERDATA = _path("RETRO_USERDATA", "/userdata")
SHARE = _path("RETRO_SHARE", "/share")
SD2 = _path("RETRO_SD2", "/media/sd2")
BOOT = _path("RETRO_BOOT", "/boot")
CORES = _path("RETRO_CORES", "/usr/lib/libretro")
RETRORUN = os.environ.get("RETRO_RETRORUN", "/usr/bin/retrorun")
PPSSPP = os.environ.get("RETRO_PPSSPP", "/usr/bin/PPSSPP")
RETROARCH = os.environ.get("RETRO_RETROARCH", "/usr/bin/retroarch")
XVFB = os.environ.get("RETRO_XVFB", "/usr/bin/Xvfb")
FRAMEBUFFER = os.environ.get("RETRO_FB", "/dev/fb0")
INPUT_DIR = _path("RETRO_INPUT_DIR", "/dev/input")
APPIMAGE_CACHE = _path("RETRO_APPIMAGE_CACHE", str(SD2 / ".retrolinux/appimages"))

ROMS = USERDATA / "roms"
BIOS = USERDATA / "bios"
PORTS = USERDATA / "ports"
SAVES = USERDATA / "saves"
STATES = USERDATA / "states"
CONFIG = USERDATA / "config"
LOGS = USERDATA / "logs"
SETTINGS = CONFIG / "settings.json"
RETROARCH_CONFIG = CONFIG / "retroarch" / "retroarch.cfg"
VOLUME = CONFIG / "volume"
CONTROLS = CONFIG / "controls.ini"
