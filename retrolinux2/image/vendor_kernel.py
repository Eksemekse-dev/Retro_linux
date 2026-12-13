#!/usr/bin/env python3
"""Read facts out of the vendor's prebuilt arm64 kernel (inside boot.img).

vendor_kernel.py config BOOT_IMG            print its build configuration
vendor_kernel.py sync-symvers BOOT_IMG FILE update Module.symvers CRCs
vendor_kernel.py check BOOT_IMG MODULE...   verify modules' symbol checksums
"""
import gzip
import re
import struct
import sys

BASE = 0xffffff8008080000
R_AARCH64_RELATIVE = 0x403


def load(path):
    data = open(path, "rb").read()
    if data[:8] == b"ANDROID!":
        size, = struct.unpack_from("<I", data, 8)
        page, = struct.unpack_from("<I", data, 36)
        data = data[page:page + size]
    return data


def config(image):
    start = image.index(b"IKCFG_ST") + 8
    end = image.index(b"IKCFG_ED", start)
    return gzip.decompress(image[start:end])


def relocate(image):
    """The kernel is relocatable: its pointers live in the relocation table."""
    data = bytearray(image)
    for offset in range(0, len(image) - 23, 8):
        where, info, value = struct.unpack_from("<QQQ", image, offset)
        if info == R_AARCH64_RELATIVE and BASE <= where < BASE + len(image) - 8:
            struct.pack_into("<Q", data, where - BASE, value)
    return bytes(data)


def symbol_crcs(image):
    data = relocate(image)

    def name_at(offset):
        return data[offset:data.index(b"\\0", offset)].decode()

    def is_entry(offset):
        value, name = struct.unpack_from("<QQ", data, offset)
        name -= BASE
        return (0 <= name < len(data) and value >> 40 == 0xffffff
                and re.match(rb"[A-Za-z_]\\w*\\0", data[name:name + 80]) is not None)

    ref = -1
    for match in re.finditer(rb"\\0usb_register_driver\\0", data):
        ref = data.find(struct.pack("<Q", BASE + match.start() + 1))
        if ref >= 0:
            break
    if ref < 0:
        raise SystemExit("symbol table not found in the kernel")
    first = last = ref - 8
    while is_entry(first - 16):
        first -= 16
    while is_entry(last + 16):
        last += 16
    end = last + 16
    count = (end - first) // 16
    if count < 5000:
        raise SystemExit("only %d exported symbols found" % count)
    names = [name_at(struct.unpack_from("<Q", data, first + 16 * i + 8)[0] - BASE)
             for i in range(count)]
    table = end
    while not all(0 < struct.unpack_from("<Q", data, table + 8 * i)[0] < 2 ** 32
                  for i in range(200)):
        table += 8
    return {name: struct.unpack_from("<Q", data, table + 8 * i)[0]
            for i, name in enumerate(names)}


def sync_symvers(image_path, symvers_path):
    """Use the exact export CRCs embedded in the vendor boot kernel."""
    vendor = symbol_crcs(load(image_path))
    rows = []
    with open(symvers_path, encoding="utf-8") as stream:
        for line in stream:
            fields = line.rstrip("\\n").split("\\t")
            if len(fields) >= 2 and fields[1] in vendor:
                fields[0] = "0x%08x" % vendor[fields[1]]
            rows.append("\\t".join(fields))
    with open(symvers_path, "w", encoding="utf-8") as stream:
        stream.write("\\n".join(rows))


def module_versions(path):
    module = open(path, "rb").read()
    if module[:4] != b"\\x7fELF" or module[4] != 2 or module[5] != 1:
        raise SystemExit(path + ": expected a little-endian ELF64 module")
    shoff, = struct.unpack_from("<Q", module, 0x28)
    size, count, strings = struct.unpack_from("<HHH", module, 0x3a)
    if size < 64 or strings >= count or shoff + size * count > len(module):
        raise SystemExit(path + ": invalid ELF section-header table")
    sections = [struct.unpack_from("<IIQQQQ", module, shoff + size * i) for i in range(count)]
    names = sections[strings][4]
    for section in sections:
        name_offset = names + section[0]
        if name_offset < len(module) and module.startswith(b"__versions\\0", name_offset):
            start, length = section[4], section[5]
            if start + length > len(module) or length % 64:
                raise SystemExit(path + ": invalid __versions section")
            return {module[o + 8:o + 64].split(b"\\0")[0].decode():
                    struct.unpack_from("<Q", module, o)[0]
                    for o in range(start, start + length, 64)}
    raise SystemExit(path + ": no __versions section")


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("config", "check", "sync-symvers"):
        raise SystemExit(__doc__)
    image = load(sys.argv[2])
    if sys.argv[1] == "config":
        sys.stdout.buffer.write(config(image))
        return
    if sys.argv[1] == "sync-symvers":
        if len(sys.argv) != 4:
            raise SystemExit("Usage: vendor_kernel.py sync-symvers BOOT_IMG Module.symvers")
        sync_symvers(sys.argv[2], sys.argv[3])
        return
    if len(sys.argv) < 4:
        raise SystemExit("Usage: vendor_kernel.py check BOOT_IMG MODULE...")
    crcs = symbol_crcs(image)
    failed = False
    for path in sys.argv[3:]:
        imports = module_versions(path)
        bad = sorted(name for name, crc in imports.items() if crcs.get(name) != crc)
        if bad:
            failed = True
            print("::error title=Module does not match the vendor kernel::%s: %d of %d: %s"
                  % (path, len(bad), len(imports), " ".join(bad)))
        else:
            print("%s: all %d symbol checksums match the vendor kernel" % (path, len(imports)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
