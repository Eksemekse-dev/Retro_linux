import os
from pathlib import Path
import struct
import tempfile
import unittest

from frontend.app_runner import LaunchError, elf_machine, prepare_launch


class AppRunnerTests(unittest.TestCase):
    def test_shell_script_uses_sh_and_x11_environment(self):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "demo.sh"
            script.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            script.chmod(0o755)
            command, cwd, env = prepare_launch(script, {"DISPLAY": ":0"})
            self.assertEqual(command, ["/bin/sh", str(script.resolve())])
            self.assertEqual(cwd, script.parent)
            self.assertEqual(env["GDK_BACKEND"], "x11")
            self.assertEqual(env["QT_QPA_PLATFORM"], "xcb")

    def test_missing_display_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "demo.sh"
            script.write_text("#!/bin/sh\n", encoding="utf-8")
            script.chmod(0o755)
            with self.assertRaisesRegex(LaunchError, "DISPLAY"):
                prepare_launch(script, {})

    def test_appimage_requires_aarch64(self):
        with tempfile.TemporaryDirectory() as directory:
            app = Path(directory) / "demo.AppImage"
            header = bytearray(20)
            header[:4] = b"\x7fELF"
            header[5] = 1
            header[18:20] = struct.pack("<H", 62)  # x86_64
            app.write_bytes(header)
            app.chmod(0o755)
            with self.assertRaisesRegex(LaunchError, "AArch64"):
                prepare_launch(app, {"DISPLAY": ":0"})

    def test_appimage_accepts_aarch64(self):
        with tempfile.TemporaryDirectory() as directory:
            app = Path(directory) / "demo.AppImage"
            header = bytearray(20)
            header[:4] = b"\x7fELF"
            header[5] = 1
            header[18:20] = struct.pack("<H", 183)
            app.write_bytes(header)
            app.chmod(0o755)
            command, _, _ = prepare_launch(app, {"DISPLAY": ":0"})
            self.assertEqual(command, [str(app.resolve())])


if __name__ == "__main__":
    unittest.main()
