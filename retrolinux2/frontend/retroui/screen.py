"""Software drawing straight onto the Linux framebuffer (no GPU, no SDL)."""
from __future__ import annotations

import fcntl
import json
import mmap
import os
import struct
import zlib
from pathlib import Path

WIDTH, HEIGHT = 640, 480
FBIOGET_VSCREENINFO = 0x4600
FBIOPAN_DISPLAY = 0x4606
FBIOGET_FSCREENINFO = 0x4602

Color = tuple  # (r, g, b)


class Font:
    def __init__(self) -> None:
        raw = zlib.decompress((Path(__file__).with_name("font.dat")).read_bytes())
        size, = struct.unpack_from("<I", raw)
        self.meta = json.loads(raw[4:4 + size])
        self.blob = raw[4 + size:]
        self.cache: dict = {}

    def height(self, face: str) -> int:
        return self.meta[face]["height"]

    def glyph(self, face: str, char: str, fg: Color, bg: Color):
        key = (face, char, fg, bg)
        found = self.cache.get(key)
        if found is None:
            glyphs = self.meta[face]["glyphs"]
            width, offset = glyphs.get(char) or glyphs["?"]
            height = self.height(face)
            ramp = [
                bytes((bg[i] + (fg[i] - bg[i]) * a // 15 for i in (2, 1, 0))) + b"\xff"
                for a in range(16)
            ]
            rows = [
                b"".join(ramp[a] for a in self.blob[offset + y * width:offset + (y + 1) * width])
                for y in range(height)
            ]
            found = self.cache[key] = (width, rows)
        return found

    def width(self, text: str, face: str) -> int:
        glyphs = self.meta[face]["glyphs"]
        return sum((glyphs.get(c) or glyphs["?"])[0] for c in text)


class Screen:
    """A 640x480 BGRA canvas that is copied to the framebuffer on present()."""

    def __init__(self, device: str) -> None:
        self.font = Font()
        self.pixels = bytearray(WIDTH * HEIGHT * 4)
        self.device = device
        self.fd = os.open(device, os.O_RDWR | os.O_CREAT, 0o644)
        try:
            info = bytearray(fcntl.ioctl(self.fd, FBIOGET_VSCREENINFO, bytes(160)))
            fix = fcntl.ioctl(self.fd, FBIOGET_FSCREENINFO, bytes(80))
            self.var = info
            self.xres, self.yres = struct.unpack_from("<II", info, 0)
            self.bpp, = struct.unpack_from("<I", info, 24)
            # struct fb_fix_screeninfo: line_length follows id[16], smem_start
            # (unsigned long), 4x u32, 3x u16 (64-bit layout).
            self.stride, = struct.unpack_from("<I", fix, 48)
        except OSError:  # regular file used by the tests
            self.var = None
            self.xres, self.yres, self.bpp = WIDTH, HEIGHT, 32
            self.stride = WIDTH * 4
            os.ftruncate(self.fd, self.stride * self.yres)
        if self.bpp not in (16, 32):
            raise RuntimeError(f"unsupported framebuffer depth: {self.bpp}")
        self.map = mmap.mmap(self.fd, self.stride * self.yres)

    def fill(self, color: Color, x: int = 0, y: int = 0, w: int = WIDTH, h: int = HEIGHT) -> None:
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(WIDTH, x + w), min(HEIGHT, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes((color[2], color[1], color[0], 255)) * (x1 - x0)
        for line in range(y0, y1):
            start = (line * WIDTH + x0) * 4
            self.pixels[start:start + len(row)] = row

    def pointer(self, x: int, y: int) -> None:
        """A mouse arrow: Xvfb does not draw one into its picture."""
        for row in range(18):
            width = row + 1 if row < 12 else 18 - row
            self.fill((0, 0, 0), x, y + row, width + 1, 1)
            self.fill((255, 255, 255), x + 1, y + row, width - 1, 1)

    def text(self, x: int, y: int, text: str, fg: Color, bg: Color,
             face: str = "normal", max_width: int | None = None) -> int:
        limit = min(WIDTH, x + max_width) if max_width else WIDTH
        if x + self.font.width(text, face) > limit:
            while text and x + self.font.width(text + "…", face) > limit:
                text = text[:-1]
            text += "…"
        for char in text:
            width, rows = self.font.glyph(face, char, fg, bg)
            if x + width > WIDTH:
                break
            for dy, row in enumerate(rows):
                if 0 <= y + dy < HEIGHT:
                    start = ((y + dy) * WIDTH + x) * 4
                    self.pixels[start:start + width * 4] = row
            x += width
        return x

    def present(self) -> None:
        if self.var is not None:
            # A game or port may have left the second page visible.
            struct.pack_into("<II", self.var, 16, 0, 0)
            try:
                fcntl.ioctl(self.fd, FBIOPAN_DISPLAY, self.var)
            except OSError:
                pass
        width = min(WIDTH, self.xres)
        left = (self.xres - width) // 2
        top = max(0, (self.yres - HEIGHT) // 2)
        for y in range(min(HEIGHT, self.yres)):
            row = self.pixels[y * WIDTH * 4:(y * WIDTH + width) * 4]
            if self.bpp == 16:
                row = b"".join(
                    struct.pack("<H", ((row[i + 2] & 0xF8) << 8) | ((row[i + 1] & 0xFC) << 3) | (row[i] >> 3))
                    for i in range(0, len(row), 4))
            offset = (top + y) * self.stride + left * self.bpp // 8
            self.map[offset:offset + len(row)] = row

    def close(self) -> None:
        self.map.close()
        os.close(self.fd)
