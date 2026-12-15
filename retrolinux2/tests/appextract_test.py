#!/usr/bin/env python3
"""Unpack once, then reuse; unpack again when the AppImage changes."""
import os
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
        folder, moved = appextract.choose_folder(self.app, self.root / "internal")
        self.assertEqual((folder, moved), (self.root / "Prism Launcher.AppDir", False))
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

    def test_a_card_without_links_sends_the_folder_to_internal_storage(self):
        original = appextract.supports_symlinks
        appextract.supports_symlinks = lambda _: False
        try:
            folder, moved = appextract.choose_folder(self.app, self.root / "internal")
        finally:
            appextract.supports_symlinks = original
        self.assertEqual((folder, moved), (self.root / "internal" / "Prism Launcher.AppDir", True))


if __name__ == "__main__":
    unittest.main()
