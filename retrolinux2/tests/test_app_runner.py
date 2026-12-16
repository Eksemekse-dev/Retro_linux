import os
from pathlib import Path
import struct
import tempfile
import unittest

from frontend.app_runner import LaunchError, elf_machine, main, prepare_launch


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
    def test_command_line_the_menu_uses_runs_the_program_with_extra_arguments(self):
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / "show.sh"
            output = Path(folder) / "out"
            script.write_text(f'#!/bin/sh\necho "$@" > {output}\n')
            script.chmod(0o755)
            os.environ["DISPLAY"] = ":0"
            self.assertEqual(main(["--confirm", str(script), "--no-sandbox", "http://x"]), 0)
            self.assertEqual(output.read_text().strip(), "--no-sandbox http://x")
            with self.assertRaises(SystemExit):
                main([str(script)])  # without --confirm it must refuse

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

    def test_unpacked_appimage_runs_through_its_apprun_link(self):
        with tempfile.TemporaryDirectory() as folder:
            real = Path(folder) / "usr/bin/prismlauncher"
            real.parent.mkdir(parents=True)
            real.write_text("#!/bin/sh\n")
            real.chmod(0o755)
            link = Path(folder) / "AppRun"
            link.symlink_to("usr/bin/prismlauncher")
            command, cwd, env = prepare_launch(link, {"DISPLAY": ":0"})
            self.assertEqual(command, [str(link)])  # not the resolved name
            self.assertEqual((cwd, env["APPDIR"]), (Path(folder), folder))

    def test_apps_are_routed_through_the_iphone_socks_proxy(self):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "demo.sh"
            script.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            script.chmod(0o755)
            lib = Path(directory) / "libproxychains4.so"
            lib.write_bytes(b"")
            env = {"DISPLAY": ":0", "ALL_PROXY": "socks5h://127.0.0.1:1080",
                   "RETRO_PROXYCHAINS_LIB": str(lib), "TMPDIR": directory}
            _, _, result = prepare_launch(script, env)
            self.assertEqual(result["LD_PRELOAD"], str(lib))
            conf = Path(result["PROXYCHAINS_CONF_FILE"]).read_text()
            self.assertIn("proxy_dns", conf)
            self.assertIn("socks5 127.0.0.1 1080", conf)
            # No proxy (or no library): the app is left alone.
            _, _, plain = prepare_launch(script, {"DISPLAY": ":0", "TMPDIR": directory})
            self.assertNotIn("LD_PRELOAD", plain)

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


    def test_appimage_uses_userdata_tmpdir_instead_of_tmpfs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app = root / "demo.AppImage"
            make_elf(app, 183)
            userdata = root / "userdata"
            userdata.mkdir()
            _, _, env = prepare_launch(
                app,
                {"DISPLAY": ":0", "TMPDIR": "/tmp", "RETRO_USERDATA": str(userdata)},
            )
            self.assertTrue(env["TMPDIR"].endswith("/cache/appimages/tmp"))
            self.assertTrue(Path(env["TMPDIR"]).is_dir())

    def test_appimage_preserves_explicit_custom_tmpdir(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app = root / "demo.AppImage"
            make_elf(app, 183)
            custom_tmp = root / "custom-tmp"
            custom_tmp.mkdir()
            _, _, env = prepare_launch(
                app,
                {"DISPLAY": ":0", "TMPDIR": str(custom_tmp), "RETRO_USERDATA": str(root)},
            )
            self.assertEqual(env["TMPDIR"], str(custom_tmp))


if __name__ == "__main__":
    unittest.main()
