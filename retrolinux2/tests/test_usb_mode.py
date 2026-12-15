import os
import subprocess
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT / "external/board/overlay/usr/sbin/retro-usb-mode"


class UsbModeTests(unittest.TestCase):
    def test_switches_modes_and_persists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = root / "config"
            init_dir = root / "init.d"
            log = root / "calls.log"
            init_dir.mkdir(parents=True)
            for name in ("S22usb-internet", "S23iphone-internet", "S24adbd"):
                p = init_dir / name
                p.write_text(f"#!/bin/sh\necho {name}:$1 >> '{log}'\n", encoding="utf-8")
                os.chmod(p, 0o755)

            env = dict(os.environ, RETRO_CONFIG_DIR=str(cfg), RETRO_INIT_DIR=str(init_dir))
            out = subprocess.check_output([str(SCRIPT), "get"], env=env, text=True).strip()
            self.assertEqual(out, "iphone")

            out = subprocess.check_output([str(SCRIPT), "set", "adb"], env=env, text=True).strip()
            self.assertEqual(out, "adb")
            self.assertEqual((cfg / "usb-mode").read_text().strip(), "adb")
            calls = log.read_text().splitlines()
            self.assertIn("S23iphone-internet:stop", calls)
            self.assertIn("S22usb-internet:stop", calls)
            self.assertIn("S24adbd:start", calls[-1])


if __name__ == "__main__":
    unittest.main()
