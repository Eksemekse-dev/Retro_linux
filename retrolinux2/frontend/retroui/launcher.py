"""Run games and ports as the unprivileged 'retro' user."""
from __future__ import annotations

import grp
import os
import pwd
import shutil
import signal
import subprocess
import tempfile
import zipfile
from pathlib import Path

from . import device, paths
from .library import Entry, System

# Tests on a PC set RETRO_USER="" to keep the current account.
USER = os.environ.get("RETRO_USER", "retro")
GROUPS = ("video", "audio", "input")


def _identity() -> dict:
    """Arguments for Popen that drop root; empty when already unprivileged."""
    if os.geteuid() != 0 or not USER:
        return {}
    account = pwd.getpwnam(USER)
    extra = []
    for name in GROUPS:
        try:
            extra.append(grp.getgrnam(name).gr_gid)
        except KeyError:
            pass
    return {"user": account.pw_uid, "group": account.pw_gid, "extra_groups": extra}


def _environment() -> dict:
    environment = {"PATH": "/usr/bin:/bin", "HOME": str(paths.USERDATA / "home"),
                   "USER": USER, "LANG": "C.UTF-8", "TERM": "linux"}
    if device.iphone_proxy_status() == "connected":
        # Ports reach the Internet through the iPhone app (see S23iphone-internet).
        environment["ALL_PROXY"] = environment["all_proxy"] = "socks5h://127.0.0.1:1080"
    return environment


def spawn(command: list, cwd: Path, log: Path) -> subprocess.Popen:
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "wb") as output:
        return subprocess.Popen(command, cwd=cwd, env=_environment(), stdin=subprocess.DEVNULL,
                                stdout=output, stderr=subprocess.STDOUT,
                                start_new_session=True, **_identity())


def stop(process: subprocess.Popen) -> None:
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(process.pid, sig)
            process.wait(timeout=3)
            return
        except ProcessLookupError:
            return
        except subprocess.TimeoutExpired:
            continue


def _unpack(archive: Path, system: System, target: Path) -> Path:
    with zipfile.ZipFile(archive) as bundle:
        for member in bundle.infolist():
            suffix = Path(member.filename).suffix.lower()
            if suffix in system.extensions and member.file_size <= 64 * 1024 * 1024:
                # Keep the archive's name so save files stay stable.
                rom = target / (archive.stem + suffix)
                with bundle.open(member) as source, open(rom, "wb") as output:
                    shutil.copyfileobj(source, output)
                return rom
    raise ValueError(f"no {system.name} ROM inside {archive.name}")


def run_game(system: System, game: Entry) -> int:
    """Block until the emulator exits and return its status."""
    core = paths.CORES / system.core
    save_dir, state_dir = paths.SAVES / system.ident, paths.STATES / system.ident
    identity = _identity()
    for directory in (save_dir, state_dir):
        directory.mkdir(parents=True, exist_ok=True)
        if identity:
            # The parents stay root-owned, so the unprivileged user cannot
            # swap this directory for a link; never follow one anyway.
            os.chown(directory, identity["user"], identity["group"], follow_symlinks=False)
    with tempfile.TemporaryDirectory(prefix="rom-") as temporary:
        rom = game.path
        if rom.suffix.lower() == ".zip":
            rom = _unpack(rom, system, Path(temporary))
        os.chmod(temporary, 0o755)
        process = spawn([paths.RETRORUN, "--core", str(core), "--rom", str(rom),
                         "--save-dir", str(save_dir), "--state-dir", str(state_dir),
                         "--system-dir", str(paths.BIOS), "--volume-file", str(paths.VOLUME),
                         "--controls", str(paths.CONTROLS),
                         "--fb", paths.FRAMEBUFFER, "--input-dir", str(paths.INPUT_DIR)],
                        paths.USERDATA, paths.LOGS / "game.log")
        return process.wait()
