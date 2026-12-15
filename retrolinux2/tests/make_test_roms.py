#!/usr/bin/env python3
"""Generate tiny self-made NES, Game Boy and GBA programs for emulator tests.

Each fills the screen with a pattern; the NES and GB ones also write 0x42 into
battery-backed RAM, so save-file handling can be checked. No third-party data.
"""
import struct
import sys
from pathlib import Path


def game_boy() -> bytes:
    rom = bytearray(32768)
    rom[0x100:0x104] = bytes([0x00, 0xC3, 0x50, 0x01])  # nop; jp 0x150
    rom[0x134:0x13C] = b"RETROTST"
    rom[0x147], rom[0x149] = 0x03, 0x02  # MBC1 + RAM + battery, 8 KiB
    code = bytes([
        0x3E, 0x0A, 0xEA, 0x00, 0x00,        # enable cartridge RAM
        0x3E, 0x42, 0xEA, 0x00, 0xA0,        # store 0x42
        0xF0, 0x44, 0xFE, 0x90, 0x20, 0xFA,  # wait for vblank
        0xAF, 0xE0, 0x40,                    # LCD off
        0x21, 0x00, 0x80, 0x06, 0x10,        # hl = tile 0, b = 16
        0x3E, 0x0F, 0x22, 0x05, 0x20, 0xFC,  # fill the tile
        0x3E, 0xE4, 0xE0, 0x47,              # palette
        0x3E, 0x91, 0xE0, 0x40,              # LCD on
        0x18, 0xFE,                          # loop
    ])
    rom[0x150:0x150 + len(code)] = code
    checksum = 0
    for byte in rom[0x134:0x14D]:
        checksum = (checksum - byte - 1) & 0xFF
    rom[0x14D] = checksum
    return bytes(rom)


def nes() -> bytes:
    prg = bytearray(16384)
    code = bytes([
        0x78, 0xD8, 0xA9, 0x42, 0x8D, 0x00, 0x60,  # sei; cld; store 0x42 at $6000
        0x2C, 0x02, 0x20, 0x10, 0xFB,              # wait vblank
        0x2C, 0x02, 0x20, 0x10, 0xFB,              # wait vblank
        0xA9, 0x3F, 0x8D, 0x06, 0x20, 0xA9, 0x00, 0x8D, 0x06, 0x20,
        0xA9, 0x16, 0x8D, 0x07, 0x20,              # backdrop colour: red
        0xA9, 0x00, 0x8D, 0x06, 0x20, 0x8D, 0x06, 0x20,
        0xA9, 0x0A, 0x8D, 0x01, 0x20,              # show background
    ])
    prg[:len(code)] = code
    loop = 0xC000 + len(code)
    prg[len(code):len(code) + 3] = bytes([0x4C, loop & 0xFF, loop >> 8])
    prg[0x3FFA:0x4000] = struct.pack("<HHH", loop, 0xC000, loop)
    header = b"NES\x1a" + bytes([1, 1, 0x02, 0]) + bytes(8)
    return header + bytes(prg) + bytes(8192)


def gba() -> bytes:
    rom = bytearray(32768)
    struct.pack_into("<I", rom, 0, 0xEA00002E)  # b 0xC0
    rom[0xA0:0xAC] = b"RETROTEST\0\0\0"
    rom[0xAC:0xB0] = b"RTST"
    rom[0xB2] = 0x96
    rom[0xBD] = (-sum(rom[0xA0:0xBD]) - 0x19) & 0xFF
    code = [
        0xE3A00301,  # mov r0, #0x04000000
        0xE3A01B01,  # mov r1, #0x400
        0xE3811003,  # orr r1, r1, #3      (mode 3, BG2)
        0xE1C010B0,  # strh r1, [r0]
        0xE3A00406,  # mov r0, #0x06000000
        0xE3A0101F,  # mov r1, #0x1f       (red)
        0xE3A02C96,  # mov r2, #38400
        0xE0C010B2,  # strh r1, [r0], #2
        0xE2522001,  # subs r2, r2, #1
        0x1AFFFFFC,  # bne
        0xEAFFFFFE,  # loop
    ]
    struct.pack_into(f"<{len(code)}I", rom, 0xC0, *code)
    return bytes(rom)


def main() -> None:
    target = Path(sys.argv[1])
    target.mkdir(parents=True, exist_ok=True)
    for name, data in (("test.gb", game_boy()), ("test.nes", nes()), ("test.gba", gba())):
        (target / name).write_bytes(data)


if __name__ == "__main__":
    main()
