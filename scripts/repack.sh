#!/bin/sh
# Pack a freshly built Image.gz into a flashable boot.img using the STOCK
# boot image as container (header v4, ramdisk, os version all stay stock).
#
#   sh scripts/repack.sh path/to/Image.gz [output]
#
# The stock image is only ever READ from MargyCode/stock/ - never modified.
# magiskboot passes an already-gzip payload through and compresses a raw
# Image itself (both verified byte-exact against stock).
#
# Also flash the STOCK dtbo.img: the phone's current dtbo is patched
# (GPU power levels + charging limits, see HANDOFF.md section 3).
set -e
HERE=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
IMG=${1:?usage: repack.sh Image.gz [output]}
OUT=${2:-$HERE/out/new-boot.img}
STOCK=/storage/emulated/0/MargyCode/stock/boot.img
WORK=/tmp/km6-repack

rm -rf "$WORK"; mkdir -p "$WORK" "$(dirname "$OUT")"
cp "$STOCK" "$WORK/boot.img"          # copy: the stock original stays untouched

cd "$WORK"
magiskboot unpack boot.img            # -> kernel, ramdisk.cpio, header, ...
cp "$IMG" kernel
magiskboot repack boot.img new-boot.img
cp new-boot.img "$OUT"

ls -lh "$OUT"
echo
echo "flash (device must be unlocked; keep vendor_boot stock):"
echo "  fastboot flash boot $OUT"
echo "  fastboot flash dtbo /storage/emulated/0/MargyCode/stock/dtbo.img"
echo "or from rooted Android:"
echo "  su -c 'dd if=$OUT of=/dev/block/by-name/boot_a'"
echo "then reboot. CONFIG_MODVERSIONS keeps the stock vendor .ko loading."
