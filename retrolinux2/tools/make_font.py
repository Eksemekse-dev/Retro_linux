#!/usr/bin/env python3
"""Pre-render the UI font (DejaVu Sans, Bitstream Vera licence) into font.dat.

Run on a development host with Pillow installed; the result is committed, so the
firmware needs neither FreeType nor a font file.
"""
import json
import struct
import sys
import zlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

CHARS = [chr(c) for c in range(32, 127)] + list("ąćęłńóśźżĄĆĘŁŃÓŚŹŻäöüÄÖÜßéèáàíúñç–—…•›‹▲▼◀▶✓")
FONTS = {"normal": ("DejaVuSans.ttf", 22), "bold": ("DejaVuSans-Bold.ttf", 28)}


def main() -> None:
    base = Path(sys.argv[1] if len(sys.argv) > 1 else "/usr/share/fonts/truetype/dejavu")
    meta, blob = {}, bytearray()
    for key, (filename, size) in FONTS.items():
        font = ImageFont.truetype(str(base / filename), size)
        ascent, descent = font.getmetrics()
        height = ascent + descent
        glyphs = {}
        for char in CHARS:
            width = max(1, round(font.getlength(char)))
            image = Image.new("L", (width, height), 0)
            ImageDraw.Draw(image).text((0, 0), char, font=font, fill=255)
            # 16 alpha levels are enough and compress much better.
            data = bytes((v + 8) // 17 for v in image.tobytes())
            glyphs[char] = [width, len(blob)]
            blob += data
        meta[key] = {"height": height, "glyphs": glyphs}
    header = json.dumps(meta, separators=(",", ":")).encode()
    out = Path(__file__).resolve().parents[1] / "frontend/retroui/font.dat"
    out.write_bytes(zlib.compress(struct.pack("<I", len(header)) + header + blob, 9))
    print(out, out.stat().st_size)


if __name__ == "__main__":
    main()
