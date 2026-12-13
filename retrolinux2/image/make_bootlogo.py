#!/usr/bin/env python3
"""Draw the U-Boot splash (640x480 32-bit BMP) with the launcher's own font."""
import struct
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "frontend"))
from retroui.screen import HEIGHT, WIDTH, Screen  # noqa: E402


def main() -> None:
    background = (16, 18, 28)
    with tempfile.TemporaryDirectory() as temporary:
        screen = Screen(str(Path(temporary) / "fb"))
        screen.fill(background)
        for y, text, color, face in ((200, "Retro Linux 2.0", (255, 184, 60), "bold"),
                                     (250, "RG35XX Plus", (140, 146, 170), "normal")):
            x = (WIDTH - screen.font.width(text, face)) // 2
            screen.text(x, y, text, color, background, face)
        rows = b"".join(screen.pixels[y * WIDTH * 4:(y + 1) * WIDTH * 4]
                        for y in range(HEIGHT - 1, -1, -1))
        screen.close()
    header = struct.pack("<2sIHHI", b"BM", 54 + len(rows), 0, 0, 54)
    info = struct.pack("<IiiHHIIiiII", 40, WIDTH, HEIGHT, 1, 32, 0, len(rows), 2835, 2835, 0, 0)
    Path(sys.argv[1]).write_bytes(header + info + rows)


if __name__ == "__main__":
    main()
