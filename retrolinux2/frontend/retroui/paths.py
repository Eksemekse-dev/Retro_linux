"""Filesystem locations. Every one can be overridden for tests on a PC."""
import os
from pathlib import Path


def _path(name: str, default: str) -> Path:
    return Path(os.environ.get(name, default))


USERDATA = _path("RETRO_USERDATA", "/userdata")
SD2 = _path("RETRO_SD2", "/media/sd2")
BOOT = _path("RETRO_BOOT", "/boot")
CORES = _path("RETRO_CORES", "/usr/lib/libretro")
RETRORUN = os.environ.get("RETRO_RETRORUN", "/usr/bin/retrorun")
FRAMEBUFFER = os.environ.get("RETRO_FB", "/dev/fb0")
INPUT_DIR = _path("RETRO_INPUT_DIR", "/dev/input")

ROMS = USERDATA / "roms"
BIOS = USERDATA / "bios"
PORTS = USERDATA / "ports"
SAVES = USERDATA / "saves"
STATES = USERDATA / "states"
CONFIG = USERDATA / "config"
LOGS = USERDATA / "logs"
SETTINGS = CONFIG / "settings.json"
VOLUME = CONFIG / "volume"
CONTROLS = CONFIG / "controls.ini"
