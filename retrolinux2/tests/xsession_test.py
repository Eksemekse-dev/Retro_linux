#!/usr/bin/env python3
"""Xvfb session: pad buttons reach an X program and its picture comes back."""
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

if not shutil.which("Xvfb"):
    print("xsession test skipped: no Xvfb on this PC")
    raise SystemExit(0)
work = Path(tempfile.mkdtemp())
os.environ.update(RETRO_USERDATA=str(work), RETRO_USER="", RETRO_XVFB=shutil.which("Xvfb"),
                  RETRO_DISPLAY=":78", RETRO_FB=str(work / "fb"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "frontend"))
from retroui import xsession  # noqa: E402


def main() -> int:
    server = xsession.XServer()
    try:
        log = work / "app.log"
        with open(log, "wb") as output:
            app = subprocess.Popen([sys.executable, str(Path(__file__).with_name("fake_x_app.py"))],
                                   env=dict(os.environ, DISPLAY=xsession.DISPLAY), stdout=output)
        for _ in range(100):
            if b"ready" in log.read_bytes():
                break
            time.sleep(0.1)
        else:
            raise AssertionError("the program did not start")
        time.sleep(0.5)
        frame = server.frame(force=True)
        assert frame and frame[0:4] == bytes((0xCC, 0x66, 0x33, 0xFF)), "the window is not on the picture"
        device = xsession.XDevice(server.test, {"a": "enter", "b": "mouse_left", "right": "move_right", "x": "q"})
        before = server.test.pointer()[0]
        for name in ("right", "a", "b", "x"):
            device.button(name, True)
            device.tick()
            time.sleep(0.05)
            device.button(name, False)
        time.sleep(0.5)
        assert server.test.pointer()[0] > before, "pointer did not move"
        text = log.read_text()
        for expected in ("key 0xff0d", "button 1 down", "button 1 up", "key 0x71"):
            assert expected in text, (expected, text)
        app.terminate()
    finally:
        server.close()
        shutil.rmtree(work, ignore_errors=True)
    print("xsession test passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
