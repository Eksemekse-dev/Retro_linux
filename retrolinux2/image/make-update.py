#!/usr/bin/env python3
"""Pack the system (rootfs.squashfs) into an .update file for retro-update.

Usage: make-update.py ROOTFS.squashfs OUTPUT.update

The file is the squashfs followed by a 128-byte footer with its checksum.
A squashfs ignores trailing bytes, so the same file also boots when it is
copied by hand to boot/knulli.update on the RETROBOOT partition.
"""
import hashlib
import sys

BOARD = "rg35xx-plus"
FOOTER = 128

rootfs = open(sys.argv[1], "rb").read()
if rootfs[:4] != b"hsqs":
    raise SystemExit(sys.argv[1] + ": not a squashfs")
footer = "RETROLINUX-UPDATE1 %s %s %d\n" % (BOARD, hashlib.sha256(rootfs).hexdigest(), len(rootfs))
with open(sys.argv[2], "wb") as output:
    output.write(rootfs + footer.encode().ljust(FOOTER, b"\0"))
