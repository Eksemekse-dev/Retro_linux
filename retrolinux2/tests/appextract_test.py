#!/usr/bin/env python3
"""Unpack once, then reuse; unpack again when the AppImage changes."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "frontend"))
from retroui import appextract  # noqa: E402

FAKE = """#!/bin/sh
# Stands in for an AppImage: --appimage-extract writes ./squashfs-root.
[ "$1" = "--appimage-extract" ] || exit 9
mkdir -p squashfs-root/usr/bin
printf '#!/bin/sh\\necho started from "$APPDIR"\\n' > squashfs-root/usr/bin/app
chmod +x squashfs-root/usr/bin/app
ln -s usr/bin/app squashfs-root/AppRun
echo unpacked >> "$COUNT"
"""


class Tests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)
        self.app = self.root / "Prism Launcher.AppImage"
        self.app.write_text(FAKE)
        self.app.chmod(0o755)
        os.environ["COUNT"] = str(self.root / "count")

    def tearDown(self):
        self.dir.cleanup()

    def count(self):
        path = self.root / "count"
        return len(path.read_text().split()) if path.exists() else 0

    def test_unpacks_once_next_to_the_file_and_runs_from_there(self):
        storage = appextract.Storage(self.app, self.root / "image", self.root / "internal")
        folder = storage.open()
        self.assertEqual((storage.kind, folder), ("dir", self.root / "Prism Launcher.AppDir"))
        self.assertEqual(storage.environment()["XDG_DATA_HOME"], str(self.root / ".Prism Launcher.home/.local/share"))
        self.assertTrue(storage.home.is_dir())
        self.assertFalse(appextract.ready(folder, self.app))
        appextract.extract(self.app, self.app, folder)
        self.assertTrue(appextract.ready(folder, self.app))
        self.assertEqual(self.count(), 1)
        # AppRun is a link and stays one, and it runs.
        self.assertTrue((folder / "AppRun").is_symlink())
        out = os.popen(f'APPDIR="{folder}" "{folder}/AppRun"').read()
        self.assertIn("started from", out)
        self.assertEqual(self.count(), 1)  # starting does not unpack again
        self.assertEqual([p.name for p in self.root.iterdir() if p.name.startswith(".extracting")], [])

    def test_a_replaced_appimage_is_unpacked_again(self):
        folder = self.root / "x.AppDir"
        appextract.extract(self.app, self.app, folder)
        self.app.write_text(FAKE + "# newer\n")
        self.assertFalse(appextract.ready(folder, self.app))
        appextract.extract(self.app, self.app, folder)
        self.assertTrue(appextract.ready(folder, self.app))
        self.assertEqual(self.count(), 2)

    def test_failed_unpacking_leaves_nothing_behind(self):
        bad = self.root / "bad.AppImage"
        bad.write_text("#!/bin/sh\necho oops >&2\nexit 3\n")
        bad.chmod(0o755)
        folder = self.root / "bad.AppDir"
        with self.assertRaises(appextract.ExtractError):
            appextract.extract(bad, bad, folder)
        self.assertFalse(folder.exists())
        self.assertEqual(list(self.root.glob(".extracting-*")), [])

    def test_no_space_is_reported_before_starting(self):
        original = appextract.shutil.disk_usage
        appextract.shutil.disk_usage = lambda _: type("U", (), {"free": 1})()
        try:
            with self.assertRaisesRegex(appextract.ExtractError, "Za mało miejsca"):
                appextract.extract(self.app, self.app, self.root / "y.AppDir")
        finally:
            appextract.shutil.disk_usage = original

    def test_a_card_without_links_gets_an_ext4_image_or_internal_storage(self):
        original = appextract.supports_symlinks
        appextract.supports_symlinks = lambda _: False
        try:
            storage = appextract.Storage(self.app, self.root / "image", self.root / "internal")
            self.assertEqual((storage.kind, storage.image), ("image", self.root / ".Prism Launcher.AppDir.img"))
            self.app.parent.chmod(0o555)
            try:
                if os.geteuid() != 0:  # root ignores the missing write permission
                    # The image folder must not sit inside the read-only folder.
                    spare = Path(tempfile.mkdtemp()) / "image"
                    storage = appextract.Storage(self.app, spare, self.root / "internal")
                    self.assertEqual(storage.kind, "image")
                    self.assertTrue(spare.is_dir())
            finally:
                self.app.parent.chmod(0o755)
            blocked = self.root / "blocked"
            blocked.write_text("a file, not a folder")
            storage = appextract.Storage(self.app, blocked / "image", self.root / "internal")
            self.app.parent.chmod(0o555)
            try:
                if os.geteuid() != 0:
                    storage = appextract.Storage(self.app, blocked / "image", self.root / "internal")
                    self.assertEqual((storage.kind, storage.folder),
                                     ("internal", self.root / "internal" / "Prism Launcher.AppDir"))
            finally:
                self.app.parent.chmod(0o755)
        finally:
            appextract.supports_symlinks = original

    def test_image_size_is_limited_by_fat_and_by_free_space(self):
        original = appextract.shutil.disk_usage
        appextract.supports_symlinks, saved = (lambda _: False), appextract.supports_symlinks
        try:
            storage = appextract.Storage(self.app, self.root / "image", self.root / "internal")
            with open(self.app, "ab") as handle:
                handle.truncate(50 << 20)  # a 50 MB AppImage needs about 150 MB
            appextract.shutil.disk_usage = lambda _: type("U", (), {"free": 100 << 20})()
            with self.assertRaisesRegex(appextract.ExtractError, "Za mało miejsca na karcie"):
                storage.open()
        finally:
            appextract.shutil.disk_usage = original
            appextract.supports_symlinks = saved


@unittest.skipUnless(shutil.which("mkfs.ext4") and shutil.which("resize2fs") and shutil.which("e2fsck"), "needs e2fsprogs")
class GrowTest(unittest.TestCase):
    def test_an_old_small_image_is_enlarged_in_place(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            app = root / "x.AppImage"
            app.write_text("#!/bin/sh\n")
            storage = appextract.Storage.__new__(appextract.Storage)
            storage.image, storage.app = root / "img", app
            with open(storage.image, "wb") as handle:
                handle.truncate(16 << 20)
            subprocess.run(["mkfs.ext4", "-F", "-q", str(storage.image)], check=True)
            original = appextract.shutil.disk_usage, appextract.WANTED
            appextract.shutil.disk_usage = lambda _: type("U", (), {"free": 500 << 20})()
            appextract.WANTED = 64 << 20
            try:
                storage._grow()
            finally:
                appextract.shutil.disk_usage, appextract.WANTED = original
            self.assertEqual(storage.image.stat().st_size, 64 << 20)
            out = subprocess.run(["dumpe2fs", "-h", str(storage.image)], capture_output=True, text=True).stdout
            blocks = int(next(l for l in out.splitlines() if l.startswith("Block count")).split()[-1])
            size = int(next(l for l in out.splitlines() if l.startswith("Block size")).split()[-1])
            self.assertGreater(blocks * size, 60 << 20)  # the file system grew too


@unittest.skipUnless(os.geteuid() == 0 and shutil.which("mkfs.vfat") and shutil.which("mkfs.ext4")
                     and os.path.exists("/dev/loop-control"), "needs root, loop devices and mkfs")
class FatCardTest(unittest.TestCase):
    """A real FAT file system holding the AppImage, a real ext4 image on it."""

    def test_unpack_and_run_on_fat_then_unmount(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            card, fat, mounts = root / "card.img", root / "fat", root / "mounts"
            with open(card, "wb") as handle:
                handle.truncate(1536 << 20)
            subprocess.run(["mkfs.vfat", "-F", "32", "-n", "RETROSHARE", str(card)], check=True, capture_output=True)
            fat.mkdir()
            subprocess.run(["mount", "-o", "loop,rw,umask=0022", str(card), str(fat)], check=True)
            appextract.MOUNT_ROOT = mounts
            try:
                app = fat / "Prism Launcher.AppImage"
                app.write_text(FAKE)
                app.chmod(0o755)
                os.environ["COUNT"] = str(root / "count")
                self.assertFalse(appextract.supports_symlinks(fat))
                storage = appextract.Storage(app, fat / ".retrolinux", root / "internal")
                self.assertEqual(storage.kind, "image")
                target = storage.open()
                self.assertTrue(appextract.mounted(storage.mount))
                appextract.extract(app, app, target)
                self.assertTrue((target / "AppRun").is_symlink())
                self.assertIn("started from", os.popen(f'APPDIR="{target}" "{target}/AppRun"').read())
                storage.close()
                self.assertFalse(appextract.mounted(storage.mount))
                # The second start reuses the image and does not unpack again.
                storage = appextract.Storage(app, fat / ".retrolinux", root / "internal")
                target = storage.open()
                self.assertTrue(appextract.ready(target, app))
                self.assertEqual((root / "count").read_text().split(), ["unpacked"])
                storage.close()
                size = os.path.getsize(storage.image)
                self.assertTrue(GIB_LOW <= size <= appextract.MAX_IMAGE, size)
                self.assertEqual(storage.environment()["HOME"], str(storage.home))
            finally:
                subprocess.run(["umount", "-l", str(mounts / "Prism Launcher")], capture_output=True)
                subprocess.run(["umount", "-l", str(fat)], capture_output=True)


GIB_LOW = 1 << 30


if __name__ == "__main__":
    unittest.main()
