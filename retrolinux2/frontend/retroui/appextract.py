"""Unpack an AppImage once, next to the file, and run it from there.

Unpacking happens at the first start only. Later starts use the folder, so
they are fast and need no free space. A small marker file records which
AppImage the folder came from, so a replaced AppImage is unpacked again.

AppImages contain symbolic links, which FAT and exFAT cannot store (that is
what the roms folder on the share uses). Then the folder goes to the
internal storage instead.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

MARKER = ".retro-extracted"
TIMEOUT = 900


class ExtractError(RuntimeError):
    pass


def folder_name(app: Path) -> str:
    return f"{app.stem}.AppDir"


def _stamp(app: Path) -> str:
    info = app.stat()
    return f"{info.st_size} {int(info.st_mtime)}\n"


def ready(folder: Path, app: Path) -> bool:
    try:
        return (folder / MARKER).read_text() == _stamp(app) and (folder / "AppRun").exists()
    except OSError:
        return False


def supports_symlinks(directory: Path) -> bool:
    probe = directory / f".symlink-test-{os.getpid()}"
    try:
        probe.symlink_to("target")
    except OSError:
        return False
    finally:
        try:
            probe.unlink()
        except OSError:
            pass
    return True


def choose_folder(app: Path, fallback_root: Path) -> tuple:
    """(folder, moved): next to the AppImage, or on internal storage."""
    beside = app.parent / folder_name(app)
    if supports_symlinks(app.parent):
        return beside, False
    return fallback_root / folder_name(app), True


def extract(runnable: Path, app: Path, folder: Path, on_done=None) -> None:
    """Unpack `runnable` (an executable copy of the AppImage) into `folder`."""
    folder.parent.mkdir(parents=True, exist_ok=True)
    # Without free space the unpacking stops half way; say so before starting.
    need = app.stat().st_size * 3
    free = shutil.disk_usage(folder.parent).free
    if free < need:
        raise ExtractError(
            f"Za mało miejsca na rozpakowanie: wolne {free >> 20} MB, "
            f"potrzeba około {need >> 20} MB w {folder.parent}.")
    work = Path(tempfile.mkdtemp(prefix=".extracting-", dir=folder.parent))
    try:
        result = subprocess.run([str(runnable), "--appimage-extract"], cwd=work,
                                capture_output=True, text=True, timeout=TIMEOUT)
        unpacked = work / "squashfs-root"
        if result.returncode != 0 or not (unpacked / "AppRun").exists():
            detail = (result.stderr or result.stdout).strip().splitlines()[-3:]
            raise ExtractError("Rozpakowanie nie udało się: " + " | ".join(detail or [f"kod {result.returncode}"]))
        (unpacked / MARKER).write_text(_stamp(app))
        shutil.rmtree(folder, ignore_errors=True)
        os.rename(unpacked, folder)
        os.sync()
    except subprocess.TimeoutExpired as error:
        raise ExtractError("Rozpakowanie trwało zbyt długo.") from error
    except OSError as error:
        raise ExtractError(f"Rozpakowanie nie udało się: {error}") from error
    finally:
        shutil.rmtree(work, ignore_errors=True)
