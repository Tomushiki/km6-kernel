# KM6 device source tree

> Experimental and untested on hardware.

TECNO KM6 (fingerprint `TECNO/CK7n-GL`), MT6789 / Helio G99, Android 14.

- **Stock kernel (what we build)**: `5.10.246-android12-9-00016-g101c234ed89f-ab15260231`,
  clang r416183b.
- **Running kernel (reference only)**: `5.10.275-Scalar-NeZha-Perf-Vanilla-android12-9-g1c3011b3ef59`
  — a *custom* build; everything public from this tree is **stock-only**.

This directory is the reconstructed device source tree: everything that came
off the phone, the exact stock config, the public source that fills the rest,
and the receipts for each claim.

## Why the tree is split in two

The phone does not run one big MediaTek tree. It runs:

```
boot_a.img        -> GKI monolith      (AOSP common kernel, android12-5.10)
vendor_boot_a.img -> vendor modules    (209 MediaTek .ko, not in AOSP)
dtbo_a.img        -> board overlay     (touch, camera, charging, NFC, panels)
```

Proof from the dump: `config` matches `gki_defconfig` on 696 of 701 options,
and `kernelsu` is a loaded module, not a patched kernel
(`notes/ANALYSIS.md`).

So "the full source tree" is two trees plus a board layer:

| Layer | Status | Where |
|---|---|---|
| GKI monolith | **exact stock source** (commit `101c234`, 5.10.246 — the commit stock was built from) | `common/` |
| Config | **exact stock IKCONFIG** + zswap fragment | `config/km6_stock.config`, `config/km6_stock_zswap_fragment.config` |
| SoC device tree | public, verified identical | `dts/mediatek/mt6789.dts` + `reference/daylight-5.10` |
| Board device tree | **recovered + rebuilt** (from the flashed DTB — see `HANDOFF.md` §3) | `dts/recovered/*`, `dts/km6-board.dtsi` |
| Vendor modules | **73 % source available** | `reference/daylight-5.10` — see `notes/vendor-module-coverage.md` |
| KernelSU | module, **disabled** for the first build | `external/kernelsu` |

## Contents

```
common/                         GKI tree at the exact stock commit 101c234 (5.10.246)
reference/daylight-5.10/        MediaTek 5.10 vendor tree, sparse checkout
                                (arch/arm64 DTS + configs, drivers/misc/mediatek,
                                 drivers/gpu, include)
config/km6_stock.config         stock boot.img IKCONFIG, 5366 symbols (BUILD BASE)
config/km6_stock_zswap_fragment.config  the only intended delta: zswap (zbud, default on)
config/km6_defconfig            /proc/config.gz of the running CUSTOM kernel (reference)
config/km6_gki_fragment.config  that custom kernel's delta (never for public builds)
config/stock-module-crcs.tsv    CRCs the stock vendor .ko expect (CI gate input)
config/stock-vendor-exports.txt symbols exported by vendor .ko
dts/mediatek/                   public MediaTek 5.10 DTS for mt6789
dts/km6-board.dtsi              board layer: 3rd NTC + the 5 board-only thermal zones
dts/recovered/km6.dts           the phone's board tree, decompiled (895 nodes)
dts/recovered/dtbo0.dts         the phone's overlay tree (60+ fragments)
manifest.xml                    repo manifest for all four layers
scripts/sync.sh                 fetches the stock commit (by sha, archive fallback)
scripts/build.sh                stock config + zswap + CRC gate -> Image.gz
scripts/repack.sh               stock boot.img container -> flashable new-boot.img
scripts/gen-stock-crcs.py       build the CRC tables from .ko files
scripts/check-crcs.py           the CI gate: fail if stock modules would not load
scripts/config-check.sh zonecmp.py dtbdiff.py
notes/ANALYSIS.md               what the dump proved
notes/config-reconstruction.md  config diff vs the phone, 5386/5394 symbols
notes/reconstruction-status.md  node-by-node completeness report
notes/vendor-module-coverage.md how much vendor .ko source we actually have
BUILD_GITHUB_ACTIONS.md         full CI build guide (written for a machine with no context)
HANDOFF.md                      status, stock-vs-flashed diff report, next steps
```

## What was verified

- **Build base resolves cleanly**: `km6_stock.config` + zswap fragment merged
  and `olddefconfig`-resolved on the stock commit's own Kconfig — 5,330 of
  5,365 symbols identical; the 11 deltas are host-gcc toolchain detection
  (6), `LTO_NONE` (same cause) and the zswap fragment itself (4). Details in
  `HANDOFF.md` §4.
- **CRC gate**: `scripts/check-crcs.py` returns 0 when every stock-imported
  symbol exists in the built symvers with the stock CRC, 1 on any drift or
  missing symbol (unit-tested with synthetic symvers). Reference table built
  from **428** stock modules (226 vendor_boot + 202 usable runtime `/vendor_dlkm`;
  3 stale 4.19 modules excluded), 4,308 symbols, **0 CRC conflicts**.
- **Repack roundtrip**: magiskboot unpack→repack of the stock boot keeps the
  kernel payload byte-identical; gzip input passes through, raw `Image` gets
  compressed (both sha256-checked against stock).
- **Config (custom-kernel reconstruction, reference)**: stock `gki_defconfig`
  + `km6_gki_fragment.config` = 5,386/5,394 shared symbols vs the phone's
  `/proc/config.gz`; the 8 deltas are all host-gcc toolchain detection
  (`notes/config-reconstruction.md`).
- **Thermal zones**: the public SoC DTS has 19 zones, the phone has 24. The 19
  shared ones are byte-identical (sensor index, delays, trips, thresholds).
  The extra 5 are board NTCs with no trips. `dts/km6-board.dtsi` adds them and
  compiles to a DTB with the same 24 zones.
- **Node coverage**: rebuilt tree has 808 of the phone's 895 nodes; the 97
  missing are Transsion's ODM layer plus board peripherals that only matter
  for a vendor-DT rebuild, not for a kernel rebuild.
- **Vendor modules**: of 209 unique `.ko`, 152 have an exact build rule in the
  reference tree, 24 have a related one, 29 have no public source at all
  (mostly `tran_*` and `met_*`).

## Build (stock GKI monolith, keeps stock vendor modules)

First build = **stock + zswap only**, KernelSU Next **disabled**. Full guide
with the CI YAML: `BUILD_GITHUB_ACTIONS.md`.

```sh
sh scripts/sync.sh          # fetches common/ at commit 101c234 (5.10.246)
sh scripts/build.sh         # stock config + zswap fragment, Image.gz, CRC gate
sh scripts/repack.sh out/arch/arm64/boot/Image.gz
```

The base is the stock kernel's **own** IKCONFIG — not `gki_defconfig`, not
`km6_defconfig` (that one is the custom running kernel). The single documented
edit vs stock: `TRIM_UNUSED_KSYMS` disabled (stock's whitelist path exists
only on Transsion's build machine and would abort the build; trimming changes
no CRCs). Because `CONFIG_MODVERSIONS=y`, the stock vendor modules keep
loading as long as exported symbol layouts do not change — and
`scripts/check-crcs.py` proves that on every build.

**The build machine matters.** This tree cannot be built on the phone:

- `/storage/emulated/0` is mounted `noexec`, so Kbuild's helper scripts
  cannot run there at all.
- `CONFIG_LTO_CLANG_FULL=y` (stock is *full* LTO) wants many cores and lots of
  RAM, and is what killed a 2-vCPU CI runner at 59 minutes. CI builds
  **ThinLTO** instead (~17 min); LTO moves no genksyms CRCs, so the gate and
  the stock modules stay valid. Measurements: `notes/thinlto.md`.

So: Codespace, CI runner or PC. `BUILD_GITHUB_ACTIONS.md` has the exact
workflow (fetch by sha, clang-r416183b, config, build, CRC gate, artifact).
`workflow_dispatch` also takes a `zpool` input: `zbud` by default, `z3fold`
as an opt-in experiment (`notes/z3fold-experiment.md`).

## Flashing (recovered device required)

`scripts/repack.sh` puts the built `Image.gz` into a copy of the **stock**
`boot.img` (ramdisk and layout untouched; stock originals in `MargyCode/stock/`
are only ever read). Flash **boot and stock dtbo together** — the phone's
currently flashed dtbo is a GPU/charging mod (`HANDOFF.md` §3):

```sh
fastboot flash boot out/new-boot.img
fastboot flash dtbo /storage/emulated/0/MargyCode/stock/dtbo.img
```

## Rebuilding the board DTS (optional)

`dts/km6-board.dtsi` is included at the end of `mt6789.dts`:

```c
#include "km6-board.dtsi"
```

To go further (touch, charging, panels), the missing nodes are listed in
`notes/reconstruction-status.md`. They can be copied out of
`dts/recovered/km6.dts` and `dts/recovered/dtbo0.dts`; the decompiled files
have no comments or macros, so treat them as a map and replace numeric
phandles with labels.

⚠️ `dts/recovered/*` was decompiled from the **flashed** (modified) DTB/DTBO,
not from stock — see `HANDOFF.md` §3 before using it for a stock-only build.
