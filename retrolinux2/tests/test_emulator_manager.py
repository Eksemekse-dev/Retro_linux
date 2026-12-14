import os
from pathlib import Path
import tempfile
import unittest

from frontend.emulator_manager import EmulatorError, candidates, discover, load_emulator


class EmulatorManagerTests(unittest.TestCase):
    def make_emulator(self, root, args="{emulator} {game}", kind="standalone", executable="bin/player"):
        folder = Path(root) / "testemu"
        (folder / "bin").mkdir(parents=True)
        binary = folder / executable
        binary.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        binary.chmod(0o755)
        (folder / "emulator.conf").write_text(
            "[emulator]\nname=Test Player\nplatform=gba\ntype=" + kind +
            "\n\n[launch]\nexecutable=" + executable + "\nargs=" + args +
            "\n\n[files]\nextensions=.gba;.gbc\n", encoding="utf-8")
        return folder

    def test_discovery_and_platform_extensions(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.make_emulator(tmp)
            found, errors = discover(Path(tmp))
            self.assertEqual(errors, [])
            self.assertEqual(found[0].platform, "gba")
            self.assertEqual(found[0].extensions, (".gba", ".gbc"))
            self.assertEqual(len(candidates(Path("game.GBA"), found)), 1)

    def test_paths_with_spaces_are_single_arguments(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = self.make_emulator(tmp)
            emu = load_emulator(folder)
            command = emu.command(Path(tmp) / "my games" / "game.gba")
            self.assertEqual(command[-1], str((Path(tmp) / "my games" / "game.gba").resolve()))
            self.assertEqual(len(command), 2)

    def test_invalid_type_and_missing_binary(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = self.make_emulator(tmp, kind="mystery")
            with self.assertRaises(EmulatorError):
                load_emulator(folder)
        with tempfile.TemporaryDirectory() as tmp:
            folder = self.make_emulator(tmp)
            (folder / "bin/player").unlink()
            with self.assertRaises(EmulatorError):
                load_emulator(folder)

    def test_libretro_requires_core_placeholder(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = self.make_emulator(tmp, args="retroarch -L {emulator} {game}", kind="libretro")
            emu = load_emulator(folder)
            self.assertEqual(emu.kind, "libretro")

    def test_unknown_placeholder_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = self.make_emulator(tmp, args="{emulator} {rom}")
            with self.assertRaises(EmulatorError):
                load_emulator(folder)

    def test_bad_config_reported_not_fatal_to_discovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.make_emulator(tmp)
            (Path(tmp) / "broken").mkdir()
            found, errors = discover(Path(tmp))
            self.assertEqual(len(found), 1)
            self.assertEqual(len(errors), 1)


if __name__ == "__main__":
    unittest.main()
