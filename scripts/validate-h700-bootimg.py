#!/usr/bin/env python3
"""Validate the pinned RG35XX Plus Android boot image against its components."""

from __future__ import annotations

import hashlib
import struct
import sys
from pathlib import Path


def fail(message: str) -> None:
    raise SystemExit(f"ERROR: {message}")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def align(value: int, boundary: int) -> int:
    return (value + boundary - 1) // boundary * boundary


def main() -> int:
    if len(sys.argv) != 2:
        fail(f"usage: {Path(sys.argv[0]).name} KNULLI_SOURCE_DIR")

    source = Path(sys.argv[1])
    board = source / "board/allwinner/h700/rg35xx-plus/partitions/boot.img"
    components = source / "package/boot/uboot-h700/rg35xx-plus/boot"

    image = board.read_bytes()
    kernel = (components / "boot.img-zImage").read_bytes()
    ramdisk = (components / "boot.img-ramdisk.gz").read_bytes()

    if len(image) < 2048:
        fail("RG35XX Plus boot.img is smaller than one Android boot header page")
    if image[:8] != b"ANDROID!":
        fail("RG35XX Plus boot.img does not contain Android boot image magic")

    kernel_size, = struct.unpack_from("<I", image, 8)
    ramdisk_size, = struct.unpack_from("<I", image, 16)
    second_size, = struct.unpack_from("<I", image, 24)
    page_size, = struct.unpack_from("<I", image, 36)
    name = image[48:64].split(b"\0", 1)[0].decode("ascii", "replace")

    if page_size != 2048:
        fail(f"unexpected Android boot page size: {page_size}")
    if name != "sun50i_arm64":
        fail(f"unexpected Android boot image name: {name!r}")
    if second_size != 0:
        fail(f"unexpected second-stage image size: {second_size}")
    if kernel_size != len(kernel):
        fail(f"kernel size mismatch: header={kernel_size}, component={len(kernel)}")
    if ramdisk_size != len(ramdisk):
        fail(f"ramdisk size mismatch: header={ramdisk_size}, component={len(ramdisk)}")

    kernel_offset = page_size
    ramdisk_offset = align(kernel_offset + kernel_size, page_size)
    kernel_payload = image[kernel_offset:kernel_offset + kernel_size]
    ramdisk_payload = image[ramdisk_offset:ramdisk_offset + ramdisk_size]

    if kernel_payload != kernel:
        fail("embedded kernel bytes do not match boot.img-zImage")
    if ramdisk_payload != ramdisk:
        fail("embedded ramdisk bytes do not match boot.img-ramdisk.gz")

    print("RG35XX Plus Android boot image structure verified.")
    print(f"  image size:   {len(image)} bytes")
    print(f"  page size:    {page_size}")
    print(f"  board name:   {name}")
    print(f"  kernel size:  {kernel_size} bytes (SHA-256 {sha256(kernel)})")
    print(f"  ramdisk size: {ramdisk_size} bytes (SHA-256 {sha256(ramdisk)})")
    print("This verifies the pinned reference image only; it does not build or boot Retro Linux 2.0.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
