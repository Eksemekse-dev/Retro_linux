#!/usr/bin/env python3
"""The button mapper without a real /dev/uinput, and the AppImage checks."""
import os
import sys
import tempfile
from pathlib import Path

work = Path(tempfile.mkdtemp())
os.environ["RETRO_USERDATA"] = str(work)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "frontend"))
from retroui import library, mapper  # noqa: E402

(work / "uinput").write_bytes(b"")
mapper.UINPUT = str(work / "uinput")
mapper.fcntl.ioctl = lambda *args: 0

app = work / "roms/appimage/Demo.AppImage"
app.parent.mkdir(parents=True)
header = bytearray(20)
header[:4] = b"\x7fELF"
header[4] = 2  # ELFCLASS64
header[5] = 1  # ELFDATA2LSB
header[18] = 183
app.write_bytes(bytes(header))
assert [entry.name for entry in library.appimages()] == ["Demo"]
assert library.appimage_problem(app) == ""
header[18] = 62
app.write_bytes(bytes(header))
assert "x86" in library.appimage_problem(app)

mapping = mapper.load(app)
assert mapping == mapper.DEFAULTS
mapping.update({"a": "w", "up": "move_up"})
mapper.save(app, mapping)
assert mapper.load(app)["a"] == "w"

device = mapper.VirtualDevice(mapper.load(app))
assert (work / "uinput").stat().st_size == 1116  # struct uinput_user_dev
device.button("a", True)
device.button("up", True)
device.close()
data = (work / "uinput").read_bytes()[1116:]
events = [mapper.EVENT.unpack_from(data, o)[2:] for o in range(0, len(data), mapper.EVENT.size)]
keys = [e for e in events if e[0] != mapper.EV_SYN]
assert keys == [(1, 17, 1), (2, 1, -8), (1, 17, 0)], keys
print("mapper test passed")
