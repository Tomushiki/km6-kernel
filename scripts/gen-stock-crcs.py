#!/usr/bin/env python3
"""Build the stock module CRC reference from stock/vendor .ko files.

Reads every ELF .ko under the given directories (e.g. the stock vendor_boot
ramdisk, or /vendor/lib/modules copied off the phone) and writes:

  config/stock-module-crcs.tsv   symbol -> CRC the stock modules expect
  config/stock-vendor-exports.txt symbols exported BY vendor .ko

scripts/check-crcs.py compares a freshly built Module.symvers against the
first file and fails CI when a CRC drifted or a symbol disappeared.

Usage:
  python3 scripts/gen-stock-crcs.py DIR [DIR...] [-o OUTDIR]
                                     [--skip-vermagic PREFIX ...]

--skip-vermagic drops modules whose vermagic starts with the given prefix -
e.g. `--skip-vermagic 4.19` for the stale 4.19 leftovers in /vendor_dlkm,
which can never load into the 5.10 GKI kernel and whose CRCs would otherwise
show up as false "conflicts".

The .ko files are NOT committed - only the two derived tables.
"""
import os
import struct
import sys

# struct modversion_info { unsigned long crc; char name[MODULE_NAME_LEN]; }
# MODULE_NAME_LEN = 64 - sizeof(unsigned long) = 56 on arm64 -> 64-byte records.
REC = 64


def sections(data):
    """Return {name: (sh_offset, sh_size)} for an ELF64 file."""
    if data[:4] != b"\x7fELF" or data[4] != 2:
        return None
    e_shoff, = struct.unpack_from("<Q", data, 0x28)
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", data, 0x3A)
    sh = []
    for i in range(e_shnum):
        off = e_shoff + i * e_shentsize
        sh_name, sh_type = struct.unpack_from("<II", data, off)
        sh_offset, sh_size = struct.unpack_from("<QQ", data, off + 0x18)
        sh.append((sh_name, sh_type, sh_offset, sh_size))
    str_off, str_size = sh[e_shstrndx][2], sh[e_shstrndx][3]
    strtab = data[str_off:str_off + str_size]
    out = {}
    for sh_name, sh_type, sh_offset, sh_size in sh:
        end = strtab.find(b"\x00", sh_name)
        name = strtab[sh_name:end].decode("ascii", "replace")
        out[name] = (sh_offset, sh_size, sh_type)
    return out


def module_name(path, info):
    if info:
        for entry in info.split(b"\x00"):
            if entry.startswith(b"name="):
                return entry[5:].decode("ascii", "replace")
    return os.path.basename(path)


def module_vermagic(info):
    if info:
        for entry in info.split(b"\x00"):
            if entry.startswith(b"vermagic="):
                return entry[9:].decode("ascii", "replace")
    return ""


def parse_ko(path):
    """Return (imports[(sym, crc)], exports[set of names], module_name)."""
    data = open(path, "rb").read()
    secs = sections(data)
    if secs is None:
        return None, None, None
    imports = []
    if "__versions" in secs:
        off, size, _ = secs["__versions"]
        blob = data[off:off + size]
        for i in range(0, size - REC + 1, REC):
            crc, = struct.unpack_from("<Q", blob, i)
            raw = blob[i + 8:i + REC]
            name = raw.split(b"\x00", 1)[0]
            if not name or not all(32 <= c < 127 for c in name):
                return None, None, None  # unexpected layout - caller reports
            imports.append((name.decode(), crc & 0xFFFFFFFF))
    exports = set()
    for name, (off, size, _) in secs.items():
        if name.startswith("__ksymtab_strings"):
            blob = data[off:off + size]
            for s in blob.split(b"\x00"):
                if s and all(32 <= c < 127 for c in s):
                    exports.add(s.decode())
    info = None
    if ".modinfo" in secs:
        off, size, _ = secs[".modinfo"]
        info = data[off:off + size]
    return imports, exports, module_name(path, info), module_vermagic(info)


def main(argv):
    args, skips = [], []
    outdir = "config"
    i = 1
    while i < len(argv):
        a = argv[i]
        if a == "-o":
            i += 1
            outdir = argv[i]
        elif a == "--skip-vermagic":
            i += 1
            skips.append(argv[i])
        elif a.startswith("-"):
            sys.exit(f"unknown option: {a}")
        else:
            args.append(a)
        i += 1
    if not args:
        sys.exit(__doc__)

    crcs = {}       # symbol -> set of (crc, module)
    exports = set()
    files = bad = dropped = 0
    for root in args:
        for dirpath, _dirs, names in os.walk(root):
            for fn in sorted(names):
                if not fn.endswith(".ko"):
                    continue
                path = os.path.join(dirpath, fn)
                imports, exp, mod, vermagic = parse_ko(path)
                if imports is None:
                    bad += 1
                    print(f"  SKIP (bad layout): {path}", file=sys.stderr)
                    continue
                if any(vermagic.startswith(s) for s in skips):
                    dropped += 1
                    print(f"  SKIP (vermagic {vermagic.split(' ')[0]}): {mod}",
                          file=sys.stderr)
                    continue
                files += 1
                exports |= exp
                for sym, crc in imports:
                    crcs.setdefault(sym, set()).add((crc, mod))

    conflicts = {s: v for s, v in crcs.items() if len({c for c, _ in v}) > 1}
    os.makedirs(outdir, exist_ok=True)
    tsv = os.path.join(outdir, "stock-module-crcs.tsv")
    with open(tsv, "w") as f:
        f.write("# symbol<TAB>crc - CRCs the stock vendor modules expect.\n")
        f.write("# generated by scripts/gen-stock-crcs.py from stock .ko files;\n")
        f.write("# do not edit by hand. CI fails when a built Module.symvers drifts.\n")
        for sym in sorted(crcs):
            for crc, mod in sorted(crcs[sym]):
                f.write(f"{sym}\t0x{crc:08x}\t{mod}\n")
    exp_file = os.path.join(outdir, "stock-vendor-exports.txt")
    with open(exp_file, "w") as f:
        f.write("# symbols exported by stock vendor .ko (not by vmlinux).\n")
        f.write("# generated by scripts/gen-stock-crcs.py; do not edit.\n")
        for sym in sorted(exports):
            f.write(sym + "\n")

    print(f"modules parsed : {files}  (skipped {bad + dropped})")
    print(f"unique symbols : {len(crcs)}")
    print(f"vendor exports : {len(exports)}")
    print(f"crc conflicts  : {len(conflicts)}" +
          ("" if not conflicts else " <- LOOK AT THESE"))
    for s, v in sorted(conflicts.items())[:10]:
        print(f"   {s}: " + ", ".join(f"0x{c:08x}({m})" for c, m in sorted(v)))
    print(f"wrote {tsv} and {exp_file}")


if __name__ == "__main__":
    main(sys.argv)
