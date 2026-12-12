#!/usr/bin/env python3
"""Compare thermal zones between the public MT6789 DTS and our recovered board DTS.

Usage: zonecmp.py public.dts recovered.dts
Prints, per zone, the properties that matter for CoreGovernor: sensor index,
polling delays, and every trip (temp/hyst/type).
"""
import re
import sys


def num(tok):
    tok = tok.strip().strip('>,')
    tok = tok.replace('(', '').replace(')', '')
    try:
        return int(tok, 16) if tok.startswith('0x') else int(tok)
    except ValueError:
        return None


def zones(path):
    txt = open(path, errors='replace').read()
    # find thermal-zones block at depth 1
    m = re.search(r'^\t[\w]*:?\s*thermal-zones \{', txt, re.M)
    if not m:
        return {}
    i = m.end()
    depth = 1
    while i < len(txt) and depth:
        if txt[i] == '{':
            depth += 1
        elif txt[i] == '}':
            depth -= 1
        i += 1
    body = txt[m.end():i - 1]

    out = {}
    # split zone blocks at depth 1
    for zm in re.finditer(r'^\t\t(\w+) \{', body, re.M):
        start = zm.end()
        d, j = 1, start
        while j < len(body) and d:
            if body[j] == '{':
                d += 1
            elif body[j] == '}':
                d -= 1
            j += 1
        zb = body[start:j - 1]
        props = {}
        # strip trips/cooling-maps bodies from the top-level scan
        top = re.sub(r'(trips|cooling-maps) \{.*?^\t\t\t\};', '', zb, flags=re.S | re.M)
        for pm in re.finditer(r'^\t\t\t([\w-]+) = (.+?);', top, re.M):
            props[pm.group(1)] = pm.group(2).strip()
        trips = []
        for tm in re.finditer(r'^\t\t\t\t(\w+) \{', zb, re.M):
            start2 = tm.end()
            d2, k = 1, start2
            while k < len(zb) and d2:
                if zb[k] == '{':
                    d2 += 1
                elif zb[k] == '}':
                    d2 -= 1
                k += 1
            tb = zb[start2:k - 1]
            temp = re.search(r'temperature = <(.+?)>', tb)
            hyst = re.search(r'hysteresis = <(.+?)>', tb)
            typ = re.search(r'type = "(\w+)"', tb)
            trips.append((
                tm.group(1),
                num(temp.group(1)) if temp else None,
                num(hyst.group(1)) if hyst else None,
                typ.group(1) if typ else None,
            ))
        sensor = None
        if 'thermal-sensors' in props:
            refs = re.findall(r'&(\w+)|<(0x[0-9a-fA-F]+|\d+)>', props['thermal-sensors'])
            sensor = props['thermal-sensors']
        out[zm.group(1)] = {
            'polling-delay': num(props.get('polling-delay', '0')),
            'polling-delay-passive': num(props.get('polling-delay-passive', '0')),
            'sensor-raw': sensor,
            'trips': sorted(trips),
        }
    return out


def main():
    pub = zones(sys.argv[1])
    rec = zones(sys.argv[2])
    print(f"public zones: {len(pub)}   recovered zones: {len(rec)}")
    only_rec = sorted(set(rec) - set(pub))
    only_pub = sorted(set(pub) - set(rec))
    print(f"only in recovered: {only_rec}")
    print(f"only in public:    {only_pub}")
    diffs = 0
    for name in sorted(set(pub) & set(rec)):
        a, b = pub[name], rec[name]
        issues = []
        for k in ('polling-delay', 'polling-delay-passive'):
            if a[k] != b[k]:
                issues.append(f"{k}: pub={a[k]} rec={b[k]}")
        if a['trips'] != b['trips']:
            issues.append(f"trips differ:\n      pub={a['trips']}\n      rec={b['trips']}")
        if issues:
            diffs += 1
            print(f"\n  {name}:")
            for i in issues:
                print(f"    {i}")
    print(f"\nzones with property differences: {diffs}")


if __name__ == '__main__':
    main()
