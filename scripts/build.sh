#!/bin/sh
# Build the KM6 stock GKI kernel - first build: stock + zswap only.
#
# Base is the stock kernel's OWN config (config/km6_stock.config, extracted
# from stock boot.img IKCONFIG), plus config/km6_stock_zswap_fragment.config.
# NOT gki_defconfig and NOT config/km6_gki_fragment.config (that one was read
# off a custom kernel and must never be used for a public build).
#
# Plain make on purpose: build/build.sh runs check_defconfig, which rejects a
# config that is not derived from gki_defconfig - and we do not want that.
set -e
HERE=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$HERE/common"
OUT="$HERE/out"
mkdir -p "$OUT"

VER=$(grep -E '^SUBLEVEL' Makefile | awk '{print $3}')
echo "source tree: 5.10.$VER   (stock boot.img: 5.10.246)"

# 1. merge stock config + zswap fragment into out/.config
# (merge_config writes .config into the CWD; -O would need GNU readlink -m,
#  which BusyBox on the phone does not have - run the merge inside out/)
(cd "$OUT" && "$HERE/common/scripts/kconfig/merge_config.sh" -m \
    "$HERE/config/km6_stock.config" \
    "$HERE/config/km6_stock_zswap_fragment.config")

# 2. resolve against this tree's Kconfig
make ARCH=arm64 O="$OUT" LLVM=1 LLVM_IAS=1 \
    KCFLAGS="-D__ANDROID_COMMON_KERNEL__" olddefconfig
echo "--- zswap options in the resolved config ---"
grep -E 'CONFIG_(FRONTSWAP|ZSWAP|ZPOOL|ZBUD|Z3FOLD|ZSMALLOC|SWAP)=' "$OUT/.config" || true

# 3. build the kernel image (gzip - that is what this device's boot.img uses)
make ARCH=arm64 O="$OUT" LLVM=1 LLVM_IAS=1 \
    KCFLAGS="-D__ANDROID_COMMON_KERNEL__" \
    -j"$(nproc)" Image.gz

if [ -f "$OUT/vmlinux.symvers" ]; then
    echo "--- CRC gate: stock vendor modules vs this build ---"
    python3 "$HERE/scripts/check-crcs.py" "$OUT/vmlinux.symvers" \
        --crcs "$HERE/config/stock-module-crcs.tsv" \
        --exports "$HERE/config/stock-vendor-exports.txt"
else
    echo "ERROR: $OUT/vmlinux.symvers missing - the CRC gate cannot run." >&2
    exit 1
fi

echo
echo "kernel: $OUT/arch/arm64/boot/Image.gz"
echo "repack: sh scripts/repack.sh $OUT/arch/arm64/boot/Image.gz"
