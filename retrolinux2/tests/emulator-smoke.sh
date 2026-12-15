#!/bin/sh
# Run the test programs through retrorun and check video output and saves.
# Usage: emulator-smoke.sh RETRORUN CORE_DIR ROM_DIR WORK_DIR [RUNNER...]
set -eu
retrorun=$1 cores=$2 roms=$3 work=$4
shift 4
mkdir -p "$work"

run() { # name core rom
    name=$1 core=$2 rom=$3
    shift 3
    "$@" "$retrorun" --core "$cores/$core" --rom "$roms/$rom" --save-dir "$work" \
        --state-dir "$work" --system-dir "$work" --fb "$work/$name.fb" \
        --input-dir /nonexistent --no-audio --frames 120 --dump "$work/$name.ppm" >"$work/$name.log" 2>&1 ||
        { cat "$work/$name.log"; echo "FAIL $name: retrorun exited with an error"; exit 1; }
    grep -q 'ran 120 frames' "$work/$name.log" || { cat "$work/$name.log"; echo "FAIL $name"; exit 1; }
    # A blank screen would be a single colour repeated.
    python3 - "$work/$name.ppm" "$name" <<'PY'
import sys
data = open(sys.argv[1], "rb").read().split(b"\n", 3)[3]
lit = sum(1 for i in range(0, len(data), 3) if data[i:i + 3] != b"\0\0\0")
assert lit > 640 * 480 // 4, f"FAIL {sys.argv[2]}: only {lit} non-black pixels"
print(f"ok {sys.argv[2]}: {lit} non-black pixels")
PY
}

expect_save() { # both NES and GB programs store 0x42 in battery RAM
    [ "$(od -An -tx1 -N1 "$work/test.srm" | tr -d ' ')" = 42 ] ||
        { echo "FAIL $1: battery save not written"; exit 1; }
    rm "$work/test.srm"
}

run nes fceumm_libretro.so test.nes "$@"
expect_save nes
run gb gambatte_libretro.so test.gb "$@"
expect_save gb
run gba mgba_libretro.so test.gba "$@"
"$@" "$retrorun" --probe --core "$cores/pcsx_rearmed_libretro.so"
echo "emulator smoke test passed"
