"""Unpack an AppImage once, next to the file, and run it from there.

Unpacking happens at the first start only. Later starts use the folder, so
they are fast and need no free space. A small marker file records which
AppImage the folder came from, so a replaced AppImage is unpacked again.

AppImages contain symbolic links, which FAT and exFAT cannot store (that is
what the roms folder on the share uses); see Storage for what happens then.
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


GIB = 1 << 30
MAX_IMAGE = 3 * GIB + GIB // 2  # FAT32 cannot hold a file of 4 GiB or more
WANTED = 3 * GIB  # room for the program and for its own data (games, libraries)
MOUNT_ROOT = Path(os.environ.get("RETRO_APPIMAGE_MOUNTS", "/run/retro-appimage"))


def run_tool(args: list, timeout: int = 1800, ok: tuple = (0,)) -> None:
    result = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if result.returncode not in ok:
        detail = (result.stderr or result.stdout).strip().splitlines()[-1:] or [f"kod {result.returncode}"]
        raise ExtractError(f"{Path(args[0]).name}: {detail[0]}")


def mounted(directory: Path) -> bool:
    try:
        return any(line.split()[1] == str(directory) for line in Path("/proc/mounts").read_text().splitlines())
    except (OSError, IndexError):
        return False


class Storage:
    """Where one AppImage is unpacked, and how to get there and back.

    1. A folder next to the AppImage, when its drive can hold symbolic links.
    2. Otherwise (FAT, exFAT) one image file on that drive with an ext4 file
       system inside. It is mounted while the program runs, so the whole card
       can be used and links and permissions work.
    3. Without a writable place for the image file: the internal storage.
    """

    def __init__(self, app: Path, image_root: Path, internal_root: Path) -> None:
        self.app, self.mount, self.home = app, None, None
        name = folder_name(app)
        if supports_symlinks(app.parent):
            self.kind, self.folder = "dir", app.parent / name
            # The program's own data goes beside it, on the roomy card, not on
            # the small internal storage.
            self.home = app.parent / f".{app.stem}.home"
        else:
            where = app.parent if os.access(app.parent, os.W_OK) else image_root
            if where.is_dir() or _make(where):
                self.kind = "image"
                self.image = where / f".{name}.img"
                self.mount = MOUNT_ROOT / app.stem
                self.folder = self.mount / "app"
                self.home = self.mount / "home"
            else:
                self.kind, self.folder = "internal", internal_root / name

    def open(self) -> Path:
        """Make the folder usable (mount the image, creating it first)."""
        if self.kind == "image" and not mounted(self.mount):
            if not self.image.exists():
                self._create_image()
            else:
                self._grow()
            self.mount.mkdir(parents=True, exist_ok=True)
            run_tool(["mount", "-o", "loop,noatime", str(self.image), str(self.mount)])
        self.folder.parent.mkdir(parents=True, exist_ok=True)
        if self.home:
            self.home.mkdir(parents=True, exist_ok=True)
        return self.folder

    def environment(self) -> dict:
        """HOME and XDG folders for the program, when it has a place of its own."""
        if not self.home:
            return {}
        return {"HOME": str(self.home), "XDG_CONFIG_HOME": str(self.home / ".config"),
                "XDG_DATA_HOME": str(self.home / ".local/share"),
                "XDG_CACHE_HOME": str(self.home / ".cache")}

    def target_size(self, free: int) -> int:
        return min(WANTED, MAX_IMAGE, free - 64 * (1 << 20)) // 4096 * 4096

    def _grow(self) -> None:
        """An image made smaller earlier is enlarged in place, when there is room."""
        current = self.image.stat().st_size
        free = shutil.disk_usage(self.image.parent).free
        target = self.target_size(free + current)
        if target < current + (16 << 20):
            return
        try:
            with open(self.image, "r+b") as handle:
                handle.truncate(target)
            run_tool(["e2fsck", "-fy", str(self.image)], ok=(0, 1))
            run_tool(["resize2fs", str(self.image)])
        except (OSError, ExtractError):
            pass  # keep using it as it is

    def _create_image(self) -> None:
        free = shutil.disk_usage(self.image.parent).free
        size = self.target_size(free)
        if size < self.app.stat().st_size * 3:
            raise ExtractError(
                f"Za mało miejsca na karcie: wolne {free >> 20} MB, potrzeba około "
                f"{self.app.stat().st_size * 3 >> 20} MB.")
        part = self.image.with_name(self.image.name + ".part")
        try:
            with open(part, "wb") as handle:
                handle.truncate(size // 4096 * 4096)
            run_tool(["mkfs.ext4", "-F", "-q", "-m", "0", "-L", "appdir", str(part)])
            os.rename(part, self.image)
        except OSError as error:
            raise ExtractError(f"Nie można utworzyć obrazu na karcie: {error}") from error
        finally:
            if part.exists():
                part.unlink()

    def close(self) -> None:
        if self.kind == "image" and mounted(self.mount):
            os.sync()
            try:
                run_tool(["umount", str(self.mount)])
            except ExtractError:
                run_tool(["umount", "-l", str(self.mount)])


def _make(directory: Path) -> bool:
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError:
        return False
    return os.access(directory, os.W_OK)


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
