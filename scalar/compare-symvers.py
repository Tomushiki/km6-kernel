#!/usr/bin/env python3
"""Fail if any symbol of the control build is missing or has a new CRC."""
import sys


def load(path):
    with open(path) as f:
        return {p[1]: p[0] for p in (l.split() for l in f) if len(p) >= 2}


control, patched = load(sys.argv[1]), load(sys.argv[2])
if not control or not patched:
    sys.exit("FAIL: empty symvers file")
bad = [s for s in control if patched.get(s) != control[s]]
print(f"control symbols: {len(control)}  zswap symbols: {len(patched)}")
for s in sorted(bad)[:40]:
    print(f"  CHANGED {s}: {control[s]} -> {patched.get(s, 'missing')}")
if bad:
    sys.exit(f"FAIL: {len(bad)} symbols changed. Do not flash the zswap zip.")
print("OK: zswap leaves every existing symbol identical.")
