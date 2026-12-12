#!/bin/sh
# Pull the four layers without `repo` installed.
# Shallow clones on purpose: we want source, not history.
#
# Sizes (measured on the phone, 2026-12-12):
#   common/                   1.2 GB   GKI monolith, the kernel we rebuild
#   reference/daylight-5.10    870 MB   MediaTek 5.10 vendor tree (DTS + drivers)
#   reference/mtk-modules-6.12  ~2 GB   optional, 6.12 split -- see note below
#   external/kernelsu           ~50 MB  KernelSU Next
#
# `set -e` is deliberately absent: each step is independent, and a failed
# optional step must not stop the others.
cd "$(dirname "$0")/.." || exit 1
mkdir -p common reference external

echo "[1/4] GKI monolith @ the exact stock commit 101c234 (5.10.246)"
if [ -d common/.git ]; then
	echo "      already present ($(git -C common rev-parse --short HEAD 2>/dev/null))"
else
	git init -q common
	git -C common remote add origin https://android.googlesource.com/kernel/common
	if git -C common fetch --depth 1 origin \
		101c234ed89fc2370996a8ce005544d974ae7ab4 2>/dev/null; then
		git -C common checkout -q FETCH_HEAD
		echo "      HEAD $(git -C common rev-parse --short HEAD) (stock 5.10.246)"
	else
		echo "      fetch-by-sha FAILED. Use the archive instead:"
		echo "      curl -fsSL -o /tmp/src.tar.gz 'https://android.googlesource.com/kernel/common/+archive/101c234ed89fc2370996a8ce005544d974ae7ab4.tar.gz'"
		echo "      mkdir -p common && tar -xzf /tmp/src.tar.gz -C common"
	fi
fi

echo "[2/4] MediaTek 5.10 reference tree (DTS + drivers)"
if [ -d reference/daylight-5.10/.git ]; then
	echo "      already present"
else
	git clone --depth 1 -b daylight/mt6789_t_13.0_daylight_dc_1 \
		https://github.com/makedaylight/android_kernel_5.10_daylight_mt6789 \
		reference/daylight-5.10 || echo "      FAILED (optional)"
fi

# The full checkout of this tree is 79,300 files and crawls on FUSE, so keep
# only the parts that matter: device trees, defconfigs, MediaTek drivers, GPU
# driver and the dt-bindings headers.
if [ -d reference/daylight-5.10/.git ] &&
   [ ! -f reference/daylight-5.10/arch/arm64/boot/dts/mediatek/mt6789.dts ]; then
	echo "      applying sparse checkout"
	git -C reference/daylight-5.10 sparse-checkout set \
		arch/arm64/boot/dts arch/arm64/configs \
		drivers/misc/mediatek drivers/gpu include
fi

echo "[3/4] MediaTek kernel_device_modules (6.12 split, OPTIONAL)"
if [ -d reference/mtk-modules-6.12/.git ]; then
	echo "      already present"
else
	echo "      skipped: only 6.12 exists publicly for mt6789. The phone runs"
	echo "      5.10, so this tree cannot be linked against our kernel -- it is"
	echo "      useful only as a source reference. To fetch it anyway, run:"
	echo "      git clone --depth 1 -b android16-6.12 \\"
	echo "        https://github.com/t70-pro-multi-os/android_kernel_mediatek_mt6789-modules \\"
	echo "        reference/mtk-modules-6.12"
fi

echo "[4/4] KernelSU Next"
if [ -d external/kernelsu/.git ]; then
	echo "      already present"
else
	git clone --depth 1 -b dev \
		https://github.com/rifsxd/KernelSU-Next external/kernelsu ||
		echo "      FAILED (optional)"
fi

echo
echo "done. next: sh scripts/build.sh (stock config + zswap + CRC gate)"
echo "config reconstruction of the CUSTOM kernel: sh scripts/config-check.sh"
