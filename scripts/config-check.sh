#!/bin/sh
# Prove the KM6 config reproduces the running kernel, on a machine with only
# gcc (no clang, no Android build system).
#
# Why this is not just "make defconfig": /storage/emulated/0 is mounted noexec,
# so Kbuild's helper scripts (scripts/pahole-flags.sh, scripts/as-version.sh,
# scripts/kconfig/merge_config.sh) cannot be executed from there. The tree is
# exported with `git archive` into an executable filesystem first, which also
# keeps the checkout on the phone untouched.
#
#   sh scripts/config-check.sh [workdir]     default workdir: /tmp/km6-config
set -e
here=$(cd "$(dirname "$0")/.." && pwd)
work=${1:-/tmp/km6-config}
frag="$here/config/km6_gki_fragment.config"

echo "[1/4] exporting common/ to $work/src (exec bits preserved)"
rm -rf "$work"
mkdir -p "$work/src" "$work/out"
git -C "$here/common" archive HEAD | tar -x -C "$work/src"

cd "$work/src"
echo "[2/4] merging the fragment onto gki_defconfig"
scripts/kconfig/merge_config.sh -m arch/arm64/configs/gki_defconfig "$frag"

# merge_config writes .config into the source tree; with O= it belongs in out/
mv .config "$work/out/.config"
echo "[3/4] resolving the config"
make ARCH=arm64 O="$work/out" olddefconfig

echo "[4/4] comparing with the phone's own config"
python3 - "$here/config/km6_defconfig" "$work/out/.config" <<'PY'
import sys


def parse(path):
    d = {}
    for line in open(path, errors='replace'):
        line = line.strip()
        if line.startswith('CONFIG_') and '=' in line:
            k, v = line.split('=', 1)
            d[k] = v
        elif line.startswith('# CONFIG_') and line.endswith(' is not set'):
            d[line[2:-11]] = None
    return d


phone = parse(sys.argv[1])
built = parse(sys.argv[2])
shared = set(phone) & set(built)
diff = sorted(k for k in shared if phone[k] != built[k])
same = len(shared) - len(diff)
print(f"  phone symbols : {len(phone)}")
print(f"  built symbols : {len(built)}")
print(f"  shared        : {len(shared)}")
print(f"  identical     : {same} ({100.0 * same / len(shared):.2f} %)")
print(f"  different     : {len(diff)}")
for k in diff:
    print(f"    {k}: phone={phone[k]!r} built={built[k]!r}")
print(f"  only in phone : {len(set(phone) - set(built))}  (vendor patch symbols + clang-only)")
print(f"  only in built : {len(set(built) - set(phone))}")
PY

echo
echo "config resolves. result: $work/out/.config"
