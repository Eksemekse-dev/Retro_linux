import os
from pathlib import Path
import struct
import tempfile
import unittest

from frontend.app_runner import LaunchError, elf_machine, prepare_launch


def make_elf(path: Path, machine: int, elf_class: int = 2, byte_order: int = 1):
    header = bytearray(64)
    header[:4] = b"\x7fELF"
    header[4] = elf_class
    header[5] = byte_order
    header[6] = 1
    header[18:20] = struct.pack("<H" if byte_order == 1 else ">H", machine)
    path.write_bytes(header)
    path.chmod(0o755)


class AppRunnerTests(unittest.TestCase):
    def test_shell_script_preserves_its_shebang_and_x11_environment(self):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "demo.sh"
            script.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            script.chmod(0o755)
            command, cwd, env = prepare_launch(script, {"DISPLAY": ":0"})
            self.assertEqual(command, [str(script.resolve())])
            self.assertEqual(cwd, script.parent)
            self.assertEqual(env["GDK_BACKEND"], "x11")
            self.assertEqual(env["QT_QPA_PLATFORM"], "xcb")
            self.assertEqual(env["SDL_VIDEODRIVER"], "x11")

    def test_missing_display_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "demo.sh"
            script.write_text("#!/bin/sh\n", encoding="utf-8")
            script.chmod(0o755)
            with self.assertRaisesRegex(LaunchError, "DISPLAY"):
                prepare_launch(script, {})

    def test_appimage_rejects_x86_64(self):
        with tempfile.TemporaryDirectory() as directory:
            app = Path(directory) / "demo.AppImage"
            make_elf(app, 62)
            with self.assertRaisesRegex(LaunchError, "AArch64"):
                prepare_launch(app, {"DISPLAY": ":0"})

    def test_appimage_rejects_32_bit_arm(self):
        with tempfile.TemporaryDirectory() as directory:
            app = Path(directory) / "demo.AppImage"
            make_elf(app, 40, elf_class=1)
            with self.assertRaisesRegex(LaunchError, "64-bit"):
                prepare_launch(app, {"DISPLAY": ":0"})

    def test_appimage_rejects_invalid_byte_order(self):
        with tempfile.TemporaryDirectory() as directory:
            app = Path(directory) / "demo.AppImage"
            make_elf(app, 183, byte_order=0)
            with self.assertRaisesRegex(LaunchError, "ELF header"):
                prepare_launch(app, {"DISPLAY": ":0"})

    def test_appimage_defaults_to_extract_and_run_without_fuse(self):
        with tempfile.TemporaryDirectory() as directory:
            app = Path(directory) / "demo.AppImage"
            make_elf(app, 183)
            command, _, _ = prepare_launch(app, {"DISPLAY": ":0"})
            self.assertEqual(command, [str(app.resolve()), "--appimage-extract-and-run"])

    def test_appimage_can_use_fuse_when_explicitly_enabled(self):
        with tempfile.TemporaryDirectory() as directory:
            app = Path(directory) / "demo.AppImage"
            make_elf(app, 183)
            command, _, _ = prepare_launch(app, {"DISPLAY": ":0", "RETRO_APPIMAGE_USE_FUSE": "1"})
            self.assertEqual(command, [str(app.resolve())])


if __name__ == "__main__":
    unittest.main()
