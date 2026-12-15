"""Run games and ports as the unprivileged 'retro' user."""
from __future__ import annotations

import grp
import hashlib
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


def _environment(extra_env: dict | None = None) -> dict:
    environment = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(paths.USERDATA / "home"),
        "USER": USER,
        "LANG": "C.UTF-8",
        "TERM": "linux",
    }
    for name in ("DISPLAY", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR", "SDL_VIDEODRIVER",
                 "LD_LIBRARY_PATH", "MALI_PLATFORM", "RETRO_USERDATA", "RETRO_SD2",
                 "RETRO_APPIMAGE_CACHE", "RETRO_APPIMAGE_TMPDIR", "TMPDIR"):
        if os.environ.get(name):
            environment[name] = os.environ[name]
    if device.iphone_proxy_status() == "connected":
        environment["ALL_PROXY"] = environment["all_proxy"] = "socks5h://127.0.0.1:1080"
    if extra_env:
        environment.update(extra_env)
    return environment


def spawn(command: list, cwd: Path, log: Path, extra_env: dict | None = None) -> subprocess.Popen:
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "wb") as output:
        return subprocess.Popen(command, cwd=cwd, env=_environment(extra_env),
                                stdin=subprocess.DEVNULL, stdout=output,
                                stderr=subprocess.STDOUT, start_new_session=True, **_identity())


def stage_appimage(source: Path) -> Path:
    """Copy an AppImage off FAT/noexec media to writable executable userdata."""
    source = source.resolve()
    stat = source.stat()
    key = hashlib.sha256(str(source).encode("utf-8")).hexdigest()[:20]
    target = paths.APPIMAGE_CACHE / (key + ".AppImage")
    metadata = target.with_suffix(".meta")
    signature = f"{stat.st_size}:{stat.st_mtime_ns}"
    paths.APPIMAGE_CACHE.mkdir(parents=True, exist_ok=True)
    try:
        if target.is_file() and metadata.read_text(encoding="ascii") == signature:
            os.chmod(target, 0o755)
            return target
    except OSError:
        pass
    temporary = target.with_suffix(".tmp")
    try:
        shutil.copyfile(source, temporary)
        os.chmod(temporary, 0o755)
        os.replace(temporary, target)
        metadata.write_text(signature, encoding="ascii")
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
    return target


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
                rom = target / (archive.stem + suffix)
                with bundle.open(member) as source, open(rom, "wb") as output:
                    shutil.copyfileobj(source, output)
                return rom
    raise ValueError(f"no {system.name} ROM inside {archive.name}")


def run_game(system: System, game: Entry) -> int:
    """Block until the emulator exits and return its status."""
    identity = _identity()
    save_dir, state_dir = paths.SAVES / system.ident, paths.STATES / system.ident
    for directory in (save_dir, state_dir):
        directory.mkdir(parents=True, exist_ok=True)
        if identity:
            os.chown(directory, identity["user"], identity["group"], follow_symlinks=False)

    if system.runtime == "ppsspp":
        binary = Path(paths.PPSSPP)
        if not binary.is_file():
            raise FileNotFoundError("Brak emulatora PPSSPP w systemie.")
        process = spawn([str(binary), "--fullscreen", str(game.path)],
                        paths.USERDATA, paths.LOGS / "psp.log")
        return process.wait()

    core = paths.CORES / system.core
    if not Path(paths.RETRORUN).is_file() or not core.is_file():
        raise FileNotFoundError("Brak emulatora w tym obrazie systemu.")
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
