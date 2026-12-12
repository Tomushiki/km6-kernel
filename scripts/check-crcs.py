#!/usr/bin/env python3
"""Fail CI when the built kernel would reject the stock vendor modules.

Compares the Module.symvers of a fresh build against the CRCs recorded from
the stock .ko files (config/stock-module-crcs.tsv):

  * every stock-imported symbol must exist in the built Module.symvers
    OR be exported by another stock vendor module
    (config/stock-vendor-exports.txt) - otherwise the .ko cannot load;
  * where it exists, the CRC must be identical - otherwise modversions
    rejects the module ("disagrees about version of symbol X").

Any failure exits 1 so the CI job stops before an image is published.

Usage:
  python3 scripts/check-crcs.py out/Module.symvers \
      [--crcs config/stock-module-crcs.tsv] \
      [--exports config/stock-vendor-exports.txt]
"""
import os
import sys


def load_crcs(path):
    crcs = {}
    with open(path) as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 2:
                parts = line.split()
            sym, crc = parts[0], parts[1]
            crcs.setdefault(sym, set()).add(int(crc, 16) & 0xFFFFFFFF)
    return crcs


def load_names(path):
    if not os.path.exists(path):
        return set()
    with open(path) as f:
        return {l.strip() for l in f if l.strip() and not l.startswith("#")}


def load_symvers(path):
    built = {}
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t") if "\t" in line else line.split()
            if len(parts) < 2:
                continue
            try:
                crc = int(parts[0], 16) & 0xFFFFFFFF
            except ValueError:
                continue
            built[parts[1]] = crc
    return built


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    symvers = argv[1]
    if not os.path.exists(symvers):
        sys.exit(f"error: {symvers} not found - build the kernel first "
                 "(vmlinux.symvers appears after any vmlinux build)")
    def opt(name, default):
        return argv[argv.index(name) + 1] if name in argv else default
    crcs = load_crcs(opt("--crcs", "config/stock-module-crcs.tsv"))
    exports = load_names(opt("--exports", "config/stock-vendor-exports.txt"))
    built = load_symvers(symvers)

    ok = ok_vendor = mismatched = missing = 0
    problems = []
    for sym in sorted(crcs):
        want = crcs[sym]
        if sym in built:
            if built[sym] in want:
                ok += 1
            else:
                mismatched += 1
                problems.append(
                    f"CRC  {sym}: stock {', '.join(f'0x{c:08x}' for c in sorted(want))}"
                    f" != built 0x{built[sym]:08x}")
        elif sym in exports:
            ok_vendor += 1
        else:
            missing += 1
            problems.append(f"MISS {sym}: stock modules import it, build does not export it")

    print(f"stock symbols checked : {len(crcs)}")
    print(f"  identical CRC       : {ok}")
    print(f"  provided by vendor  : {ok_vendor} (other .ko exports it)")
    print(f"  CRC MISMATCH        : {mismatched}")
    print(f"  MISSING from build  : {missing}")
    for p in problems[:40]:
        print("  " + p)
    if len(problems) > 40:
        print(f"  ... and {len(problems) - 40} more")
    if mismatched or missing:
        print("FAIL: this build would not load the stock vendor modules.")
        return 1
    print("OK: every stock vendor module symbol resolves with the stock CRC.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
