#!/usr/bin/env python3
"""Compare two DTBs by node path, using dtc -I dtb -O dts output.

Usage: dtbdiff.py a.dtb b.dtb
Reports how many node paths each has, and which paths exist only in one.
"""
import re
import subprocess
import sys


def paths(dtb):
    out = subprocess.run(['dtc', '-I', 'dtb', '-O', 'dts', dtb],
                         capture_output=True, text=True).stdout
    stack = []
    found = set()
    for line in out.splitlines():
        if not line or line.lstrip().startswith(('//', '/*', '*')):
            continue
        indent = len(line) - len(line.lstrip('\t'))
        m = re.match(r'\t*([\w,.@#-]+)\s*\{', line)
        if m:
            while len(stack) > indent:
                stack.pop()
            stack.append(m.group(1))
            found.add('/' + '/'.join(stack))
        elif line.strip() == '};':
            if stack:
                stack.pop()
    return found


def main():
    a = paths(sys.argv[1])
    b = paths(sys.argv[2])
    print(f"{sys.argv[1]}: {len(a)} nodes")
    print(f"{sys.argv[2]}: {len(b)} nodes")
    only_a = sorted(a - b)
    only_b = sorted(b - a)
    print(f"only in first:  {len(only_a)}")
    print(f"only in second: {len(only_b)}")
    if only_a:
        print("\n-- only in first --")
        for p in only_a:
            print('  ' + p)
    if only_b:
        print("\n-- only in second --")
        for p in only_b:
            print('  ' + p)


if __name__ == '__main__':
    main()
