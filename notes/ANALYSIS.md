# KM6 kernel: what the dump proves

Everything below comes from the phone itself, not from vendor claims.

## The kernel is stock GKI

`/proc/config.gz` from the running kernel, diffed against
`arch/arm64/configs/gki_defconfig` on `android12-5.10-lts`:

```
gki_defconfig asks for 701 options
only 5 differ on this device:

  CONFIG_ARM64_SW_TTBR0_PAN   y -> n
  CONFIG_DEBUG_INFO           y -> n
  CONFIG_IKHEADERS            y -> n
  CONFIG_LTO_CLANG_FULL       y -> n   (THIN used instead)
  CONFIG_PID_NS               n -> y

CONFIG_LOCALVERSION      = "-Scalar-NeZha-Perf-Vanilla"
CONFIG_LOCALVERSION_AUTO = y
CONFIG_GKI_HIDDEN_*      = y   (proves gki_defconfig lineage)
CONFIG_MODVERSIONS       = y
CONFIG_LTO_CLANG_THIN    = y
```

So "Scalar-NeZha-Perf-Vanilla" is **not a custom tree**. It is AOSP GKI,
`android12-5.10-lts`, at 5.10.275, built with a 5-line config fragment.

Build tools, straight from the config:

```
CONFIG_CC_VERSION_TEXT="Neutron clang version 24.0.0git
  (https://github.com/llvm/llvm-project.git f42c87ba2c70219b1f4ad1f031a5b6a1ea6603fb)"
CONFIG_CLANG_VERSION=240000
```

KernelSU is a **module**, not a patched-in kernel:

```
kernelsu 466944 2 - Live ... (O)     # /proc/modules, last entry
ksu_cred  [kernelsu]                 # /proc/kallsyms
```

## Files recovered

| File | What it is |
|---|---|
| `config` | full `.config` of the running kernel (179 KB) |
| `kallsyms` | 485,518 symbols |
| `modules` | 368 loaded modules |
| `vendor-modules.txt` | 418 vendor `.ko` names |
| `boot_a.img` | 64 MB, GKI boot (kernel 33 MB, ramdisk 3.4 MB, vbmeta) |
| `vendor_boot_a.img` | 64 MB, header v4, 1 platform + 1 recovery ramdisk |
| `init_boot_a.img` | 8 MB |
| `dtbo_a.img` | 8 MB, 1 entry |
| `vb/dtb` | 199 KB dt_table, 1 entry (SoC tree) |
| `km6.dts` | 7,481 lines of decompiled board DTS |
| `dtbo0.dts` | 2,328 lines, overlay (cameras, flash, touch) |
| `probe.txt` | partition table, cmdline, ksu context |

## The device tree is real and complete enough

2 4 thermal zones, extracted from `km6.dts`:

```
soc_max  cpu_little1..4  cpu_big1..4  gpu1 gpu2  soc1 soc2  md
ap_ntc  tusb_ntc  ltepa_ntc  pmic6366_pmu  pmic6366_bk1..3
consys  camera_main  camera_sub
```

73 `opp-hz` points. The little cluster ladder recovered so far runs
208 → 1100 MHz in 60 steps; the big-cluster OPPs sit in the dtbo/overlay side.

This is exactly what CoreGovernor reads at runtime, so the governor can now be
tuned against the real zone names instead of guessed ones.

## What is still missing

1. The **vendor module sources** (418 `.ko`, MTK drivers). Never published for
   this model. Rebuildable only by porting a sibling MT6789 BSP tree.
2. The **DTS sources**. We have compiled DTB, not `.dts` originals. Usable, but
   comments, macros and `#include` structure are lost.
3. The **9 local commits** (`git describe` says `android12-9-g1c3011b3ef59`).

For (3), the localversion hash is not in AOSP, so the base is a fork. But since
the config matches stock GKI almost exactly and no source-level options are set,
those commits are very likely just the build wrapper + module packaging, not
scheduler surgery.

## Rebuild recipe (Route A, no vendor source needed)

```sh
repo init -u https://android.googlesource.com/kernel/manifest \
          -b common-android12-5.10-lts
repo sync -j8

cd common
git checkout <5.10.275 tag>
# apply the 5 config changes + CONFIG_LOCALVERSION="-Scalar-NeZha-Perf-Vanilla"
BUILD_CONFIG=common/build.config.gki.aarch64 build/build.sh
```

Then repack `boot_a.img` with `magiskboot` and keep the stock
`vendor_boot`/`vendor_dlkm` modules — `CONFIG_MODVERSIONS=y` means symbol CRCs
must match, which they will as long as exported symbols are untouched.

The defconfig to build against is already saved at `dump/config`.
