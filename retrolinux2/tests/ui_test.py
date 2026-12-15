#!/usr/bin/env python3
"""Drive the real launcher on a PC: fake framebuffer, fake input device.

Usage: ui_test.py OUTPUT_DIR   (needs a built retrorun and cores via RETRO_* to
also start a game; otherwise only the menus are exercised).
"""
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
EVENT = struct.Struct("llHHi")
A, B, DOWN, RIGHT = (1, 0x130), (1, 0x131), (3, 17), (3, 16)


class _MockGoogleHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if "generate_204" in self.path:
            self.send_response(204)
            self.end_headers()
        else:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")

    def do_HEAD(self):
        self.send_response(204 if "generate_204" in self.path else 200)
        self.end_headers()

    def log_message(self, *_args):
        pass


def save_png(framebuffer: Path, target: Path) -> None:
    import zlib
    raw = framebuffer.read_bytes()
    rows = b""
    for y in range(480):
        line = raw[y * 2560:(y + 1) * 2560]
        rgb = bytearray(1920)
        rgb[0::3], rgb[1::3], rgb[2::3] = line[2::4], line[1::4], line[0::4]
        rows += b"\0" + bytes(rgb)
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    target.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 640, 480, 8, 2, 0, 0, 0))
                       + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp())
    userdata, inputs = work / "userdata", work / "input"
    for directory in (userdata / "roms/gb", userdata / "ports/demo", userdata / "config", inputs):
        directory.mkdir(parents=True)
    subprocess.run([sys.executable, PROJECT / "tests/make_test_roms.py", work / "roms"], check=True)
    shutil.copy(work / "roms/test.gb", userdata / "roms/gb/Zażółć test.gb")
    (userdata / "ports/demo/run.sh").write_text("#!/bin/sh\necho port-was-run\n")
    (userdata / "ports/demo/port.ini").write_text("[port]\nname = Demo Port\nentry = run.sh\n")
    (userdata / "roms/appimage").mkdir(parents=True)
    fake_appimage = bytearray(64)
    fake_appimage[:4] = b"\x7fELF"
    fake_appimage[4], fake_appimage[5] = 2, 1
    fake_appimage[18:20] = (183).to_bytes(2, "little")
    (userdata / "roms/appimage/Demo.AppImage").write_bytes(fake_appimage)
    os.mkfifo(inputs / "event0")
    framebuffer = work / "fb"

    mock_http = HTTPServer(("127.0.0.1", 0), _MockGoogleHandler)
    mock_port = mock_http.server_address[1]
    threading.Thread(target=mock_http.serve_forever, daemon=True).start()

    env = dict(os.environ, RETRO_USERDATA=str(userdata), RETRO_SD2=str(work / "sd2"),
               RETRO_FB=str(framebuffer), RETRO_INPUT_DIR=str(inputs), RETRO_USER="",
               RETRO_APPIMAGE_CACHE=str(work / "appimage-cache"),
               RETRO_USB_MODE_BIN=str(work / "missing-usb-mode"),
               RETRO_GOOGLE_204_URL=f"http://127.0.0.1:{mock_port}/generate_204",
               RETRO_GOOGLE_WEB_URL=f"http://127.0.0.1:{mock_port}/")
    pipe = os.open(inputs / "event0", os.O_RDWR)
    ui = subprocess.Popen([sys.executable, PROJECT / "frontend/main.py"], env=env)

    def press(*buttons, value=1, pause=0.35):
        for kind, code in buttons:
            os.write(pipe, EVENT.pack(0, 0, kind, code, value))
            os.write(pipe, EVENT.pack(0, 0, kind, code, 0))
            time.sleep(pause)

    def shot(name):
        assert ui.poll() is None, "launcher exited"
        save_png(framebuffer, out / f"{name}.png")

    try:
        time.sleep(1.5)
        shot("1-home")
        press(A)
        shot("2-systems")
        press(DOWN, A)
        shot("3-games")
        press(B, B, DOWN, A)
        shot("4-ports")
        press(A)
        shot("5-confirm")
        press(DOWN, A, pause=1.0)
        shot("6-port-done")
        assert "port-was-run" in (userdata / "logs/port.log").read_text()
        press(A, B, DOWN, A)
        shot("10-appimages")
        os.write(pipe, EVENT.pack(0, 0, *A, 1))
        time.sleep(1.2)
        os.write(pipe, EVENT.pack(0, 0, *A, 0))
        time.sleep(0.5)
        shot("11-mapping")
        press((3, 16), value=1)
        assert (userdata / "config/mappings/Demo.AppImage.json").is_file()
        press(B, B, DOWN, A)
        shot("7-settings")
        # Cycle USB-C mode (row 3 in Settings: volume, brightness, language, usb_mode)
        press(DOWN, DOWN, DOWN)
        press(RIGHT)
        assert (userdata / "config/usb-mode").read_text().strip() == "adb"
        # Enter Tools (Narzędzia, right below Settings on home menu)
        press(B, DOWN, A)
        shot("12-tools")
        # Open Google connection tester (row 2 in Tools: browser, browser_keys, google_test)
        press(DOWN, DOWN, A, pause=1.2)
        shot("13-google-test")
        press(B, B)
        if "RETRO_CORES" in env and "RETRO_RETRORUN" in env:
            press((3, 17), value=-1)
            press((3, 17), value=-1)
            press((3, 17), value=-1)
            press((3, 17), value=-1)
            press(A, DOWN, A, A, pause=1.0)
            save_png(framebuffer, out / "8-game.png")
            for code, value in ((0x138, 1), (0x137, 1), (0x137, 0), (0x138, 0)):
                os.write(pipe, EVENT.pack(0, 0, 1, code, value))
            time.sleep(1.0)
            shot("9-after-game")
            log = (userdata / "logs/game.log").read_text()
            assert "retrorun: ran " in log, log
            assert (userdata / "saves/gb/Zażółć test.srm").read_bytes()[0] == 0x42
    finally:
        mock_http.shutdown()
        mock_http.server_close()
        ui.terminate()
        ui.wait(timeout=10)
        os.close(pipe)
        shutil.rmtree(work)
    print("launcher UI test passed; screenshots in", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
