#!/usr/bin/env python3
"""A second X session right after the first one (also after a hard kill)."""
import os
import shutil
import sys
import tempfile
from pathlib import Path

if not shutil.which("Xvfb"):
    print("restart test skipped: no Xvfb on this PC")
    raise SystemExit(0)
work = Path(tempfile.mkdtemp())
os.environ.update(RETRO_USERDATA=str(work), RETRO_USER="", RETRO_XVFB=shutil.which("Xvfb"),
                  RETRO_DISPLAY=":79")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "frontend"))
from retroui import xsession  # noqa: E402

first = xsession.XServer()
first.close()
second = xsession.XServer()
os.kill(second.process.pid, 9)  # leaves the lock and socket behind
second.process.wait()
second.close()
third = xsession.XServer()
third.close()
shutil.rmtree(work, ignore_errors=True)
print("xsession restart test passed")
