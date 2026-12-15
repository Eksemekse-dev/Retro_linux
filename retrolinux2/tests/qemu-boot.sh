#!/usr/bin/env bash
# Boot the built userspace under QEMU. The console's vendor kernel cannot run
# there, so a generic arm64 kernel is used: this tests init, the services and
# the launcher, not the H700 drivers.
# Usage: qemu-boot.sh KERNEL ROOTFS.cpio.gz LOG
set -euo pipefail
timeout 600 qemu-system-aarch64 -M virt -cpu cortex-a53 -smp 2 -m 1024 -nographic -no-reboot \
    -kernel "$1" -initrd "$2" -append "console=ttyAMA0 retro.selftest panic=-1" > "$3" 2>&1 ||
    { tail -n 60 "$3"; exit 1; }
grep -q RETROLINUX-BOOT-OK "$3" || { tail -n 60 "$3"; echo "FAIL: no boot marker"; exit 1; }
echo "QEMU boot test passed"
