#!/usr/bin/env python3
"""Read facts out of the vendor's prebuilt arm64 kernel (inside boot.img).

vendor_kernel.py config BOOT_IMG            print its build configuration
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
        return data[offset:data.index(b"\0", offset)].decode()

    def is_entry(offset):
        value, name = struct.unpack_from("<QQ", data, offset)
        name -= BASE
        return (0 <= name < len(data) and value >> 40 == 0xffffff
                and re.match(rb"[A-Za-z_]\w*\0", data[name:name + 80]) is not None)

    # Find one __ksymtab entry through a well known export, then widen.
    ref = -1
    for match in re.finditer(rb"\0usb_register_driver\0", data):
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
    # The checksum table follows, in the same order.
    table = end
    while not all(0 < struct.unpack_from("<Q", data, table + 8 * i)[0] < 2 ** 32
                  for i in range(200)):
        table += 8
    return {name: struct.unpack_from("<Q", data, table + 8 * i)[0]
            for i, name in enumerate(names)}


def module_versions(path):
    module = open(path, "rb").read()
    shoff, = struct.unpack_from("<Q", module, 0x28)
    size, count, strings = struct.unpack_from("<HHH", module, 0x3a)
    sections = [struct.unpack_from("<IIQQQQ", module, shoff + size * i) for i in range(count)]
    names = sections[strings][4]
    for section in sections:
        if module.startswith(b"__versions\0", names + section[0]):
            start, length = section[4], section[5]
            return {module[o + 8:o + 64].split(b"\0")[0].decode():
                    struct.unpack_from("<Q", module, o)[0]
                    for o in range(start, start + length, 64)}
    raise SystemExit(path + ": no __versions section")


def module_imports(path):
    """Names of the symbols the module expects the kernel to provide."""
    module = open(path, "rb").read()
    shoff, = struct.unpack_from("<Q", module, 0x28)
    size, count, _ = struct.unpack_from("<HHH", module, 0x3a)
    sections = [struct.unpack_from("<IIQQQQIIQQ", module, shoff + size * i) for i in range(count)]
    for section in sections:
        if section[1] == 2:  # SHT_SYMTAB
            strings = sections[section[6]][4]
            names = set()
            for offset in range(section[4] + 24, section[4] + section[5], 24):
                name, _, _, index = struct.unpack_from("<IBBH", module, offset)
                if index == 0 and name:
                    start = strings + name
                    names.add(module[start:module.index(b"\0", start)].decode())
            return names
    raise SystemExit(path + ": no symbol table")


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("config", "check"):
        raise SystemExit(__doc__)
    image = load(sys.argv[2])
    if sys.argv[1] == "config":
        sys.stdout.buffer.write(config(image))
        return
    crcs = symbol_crcs(image)
    failed = False
    for path in sys.argv[3:]:
        imports = module_versions(path)
        # A symbol without a recorded checksum is refused at load time too.
        unversioned = module_imports(path) - set(imports)
        bad = sorted({name for name, crc in imports.items() if crcs.get(name) != crc}
                     | unversioned)
        if bad:
            failed = True
            print("::error title=Module does not match the vendor kernel::%s: %d of %d: %s"
                  % (path, len(bad), len(imports), " ".join(bad)))
        else:
            print("%s: all %d symbol checksums match the vendor kernel" % (path, len(imports)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
