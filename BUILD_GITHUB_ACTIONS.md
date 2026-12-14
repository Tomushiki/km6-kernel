# Building the KM6 GKI kernel (GitHub Actions / any Linux CI)

Written for an AI or human with **no access to this chat and no phone**. Every
URL and hash below was checked from the device on 2026-12-12; anything that
was not checked is marked *unverified*.

Scope of the **first build**: **stock** Android 12 GKI 5.10 **plus zswap only**.
KernelSU Next is in the tree as reference and must stay **disabled**.

---

## 1. Device and kernel

| | |
|---|---|
| Device | TECNO KM6, codename **CK7n**, `TECNO/CK7n-GL` |
| SoC | MediaTek **MT6789** (Helio G99), arm64 |
| Android | 14 |
| Stock kernel | `5.10.246-android12-9-00016-g101c234ed89f-ab15260231`, clang 12.0.5 r416183b, built Mon Apr 20 2026 |
| Phone's current kernel | `5.10.275-Scalar-NeZha-Perf-Vanilla-...` — a **custom** build; the build below is stock, that difference is intentional |
| Architecture | arm64 GKI monolith + out-of-tree MediaTek modules (209 runtime `.ko`, 226 in vendor_boot) |
| Boot format | boot.img header v4, kernel payload **gzip** (`1f 8b`), ramdisk + cmdline in `vendor_boot` |

## 2. Stock images (read-only reference)

In `/storage/emulated/0/MargyCode/stock/` — **never modify these**:

| file | sha256 |
|---|---|
| `boot.img` | `ec0d67533eabd53afbe98f28565e89903e1b6f2eda6ab24d1ebe2e6d4c5f3f4f` |
| `dtbo.img` | `ff67e51fd8647a5a7460c703cf882a8ffd363b60c0fe5306e313be6c678ca2c5` |
| `vendor_boot.img` | `429899ae38c03ce2148bf65d064f6cc3589e69455adc49d56e18c3a4f4fbb9df` |

The stock kernel config used as the build base was extracted from `boot.img`'s
IKCONFIG (5,366 symbols) and committed as `config/km6_stock.config`.

⚠️ The phone's **currently flashed** `dtbo` is patched (GPU power levels pinned
to max, charging current tables zeroed, OCP raised) and its `vendor_boot` is a
recovery — always flash the **stock** `dtbo.img` from this folder alongside a
stock build (details: `HANDOFF.md` section 3).

## 3. Source repositories

| Purpose | URL | Ref | Commit |
|---|---|---|---|
| **Kernel to build** | `https://android.googlesource.com/kernel/common` | fetched by sha | `101c234ed89fc2370996a8ce005544d974ae7ab4` (**5.10.246** — the exact commit stock was built from; its version string contains `g101c234ed89f`) |
| MediaTek reference (DTS/drivers, **not built**) | `https://github.com/makedaylight/android_kernel_5.10_daylight_mt6789` | `daylight/mt6789_t_13.0_daylight_dc_1` | `b54d0259204467282c67e91e42b8646b6205fcd5` |
| KernelSU Next (**disabled**, reference) | `https://github.com/rifsxd/KernelSU-Next` | `dev` | `01941e66f90e7d9cd0076d501da0e8e515edf424` |

Fetching the kernel by sha **works** (verified from the phone):

```sh
git init common
git -C common remote add origin https://android.googlesource.com/kernel/common
git -C common fetch --depth 1 origin 101c234ed89fc2370996a8ce005544d974ae7ab4
git -C common checkout FETCH_HEAD
git -C common rev-parse HEAD   # must be 101c234ed89fc2370996a8ce005544d974ae7ab4
grep -E '^SUBLEVEL' common/Makefile   # must print 246
```

Fallback without git (URL returns 200):

```sh
curl -fsSL -o src.tar.gz \
  "https://android.googlesource.com/kernel/common/+archive/101c234ed89fc2370996a8ce005544d974ae7ab4.tar.gz"
mkdir -p common && tar -xzf src.tar.gz -C common
```

Do **not** build the tip of `android12-5.10-lts` (5.10.276): stock is 5.10.246,
and30 stable releases of delta are an avoidable CRC risk.

## 4. Toolchain — the exact stock compiler

Stock was built with **AOSP clang r416183b (LLVM 12.0.5)** — `build.config.common`
in the tree pins `CLANG_PREBUILT_BIN=.../clang-r416183b/bin`. Archive URL
**verified 200**:

```
https://android.googlesource.com/platform/prebuilts/clang/host/linux-x86/+archive/refs/heads/android12-qpr1-release/clang-r416183b.tar.gz
```

```sh
curl -fsSL -o clang.tar.gz "<url above>"
mkdir -p "$HOME/clang" && tar -xzf clang.tar.gz -C "$HOME/clang"
export PATH="$HOME/clang/bin:$PATH"
clang --version   # expect: Android ... based on r416183b ... clang version 12.0.5
```

Using this compiler also makes `CONFIG_CC_VERSION_TEXT` and friends resolve to
the same values as the stock config, so the config check comes back clean.

Alternatives: Neutron clang 24 (`github.com/neutron-clang/neutron-clang`
releases) is what the *custom* phone kernel used — not stock; AOSP
`clang-r547379` (main-kernel branch) works for GKI but is *unverified* here.

No GNU cross binutils is needed: the build passes `LLVM=1 LLVM_IAS=1`.

## 5. Defconfig and fragments

| File | Role |
|---|---|
| `config/km6_stock.config` | **base**: the stock kernel's own IKCONFIG dump (5,366 symbols), with **one documented edit** — `TRIM_UNUSED_KSYMS` disabled, see the comment at that option |
| `config/km6_stock_zswap_fragment.config` | the only other delta: `FRONTSWAP/ZSWAP/ZBUD/ZSWAP_DEFAULT_ON`, **zbud** pool (avoids duplicating the vendor `zsmalloc.ko`), `ZSMALLOC` stays off |
| `out/km6_thinlto.fragment` | **build-time only**, written by the workflow, never committed: switches stock full LTO to ThinLTO. See `notes/thinlto.md` |
| `out/km6_zpool.fragment` | **build-time only, optional**, written only when the `zpool` input is `z3fold`: selects z3fold as the zswap pool. See §5.1 |
| `config/km6_defconfig` | ⛔ `/proc/config.gz` of the *custom* running kernel — reference only |
| `config/km6_gki_fragment.config` | ⛔ deltas of that custom kernel — **never for public builds** |

Why `TRIM_UNUSED_KSYMS` is off: stock set it `y` with a whitelist path that
only exists on Transsion's build machine (`scripts/gen_autoksyms.sh` aborts
without the file), and trimming would drop exports the out-of-tree vendor `.ko`
need. Trimming changes no genksyms CRC, so stock modules are unaffected.

Config commands (the merge writes `.config` into its current directory, so run
it *inside* `out/` — `merge_config.sh -O` needs GNU `readlink -m`, which the
phone's BusyBox does not have):

```sh
mkdir -p out
( cd out && ../common/scripts/kconfig/merge_config.sh -m \
      ../config/km6_stock.config ../config/km6_stock_zswap_fragment.config )
make -C common ARCH=arm64 O=../out LLVM=1 LLVM_IAS=1 KCFLAGS="-D__ANDROID_COMMON_KERNEL__" olddefconfig
grep -E 'CONFIG_(FRONTSWAP|ZSWAP|ZPOOL|ZBUD|ZSMALLOC)=' out/.config
# expect: SWAP=y FRONTSWAP=y ZSWAP=y ZPOOL=y ZBUD=y, ZSMALLOC not set
```

`KCFLAGS=-D__ANDROID_COMMON_KERNEL__` mirrors the stock build
(`build.config.common`); `LLVM_IAS=1` mirrors `build.config.aarch64`.

### 5.1 zswap pool: `zbud` (default) or `z3fold` (experiment)

`workflow_dispatch` takes a `zpool` input, default `zbud`. Both values are a
build-time choice, never a repository edit:

| input | fragment written | resolved pool |
|---|---|---|
| `zbud` | none | `ZPOOL=y ZBUD=y`, default `"zbud"` — the shipped behaviour |
| `z3fold` | `out/km6_zpool.fragment`: `CONFIG_Z3FOLD=y`, `CONFIG_ZSWAP_ZPOOL_DEFAULT_Z3FOLD=y`, `# CONFIG_ZSWAP_ZPOOL_DEFAULT_ZBUD is not set` | `ZPOOL=y Z3FOLD=y`, default `"z3fold"` |

z3fold is safe to build in where zsmalloc is not: `mm/z3fold.c` has **zero
`EXPORT_SYMBOL`s**, so it adds nothing to `vmlinux.symvers`, and
`CONFIG_Z3FOLD` appears only in `mm/Makefile` (no header, no exported
declaration). The workflow grows the allow-list by a matching `z3fold` entry so
a mis-resolved choice (both pools on, or neither) fails, and on a z3fold run it
asserts that no `z3fold_*` symbol appears in `out/vmlinux.symvers`.

Validated locally with the tree's own `merge_config.sh` + `olddefconfig`: the
two resolved `.config`s differ in **exactly five symbols** (`ZBUD`, `Z3FOLD`,
`ZSWAP_ZPOOL_DEFAULT`, `..._ZBUD`, `..._Z3FOLD`), the allow-list accepts both,
and the negative controls fail as intended. Device measurement plan and the
double-compression caveat: `notes/z3fold-experiment.md`.

## 6. Build

> **CI uses ThinLTO, not stock full LTO.** Full LTO is the peak-memory step
> and is what killed a CI runner at 59 minutes; thin LTO builds the same source
> in ~17 minutes. The switch is a per-run fragment, the stock config file is
> never edited, and LTO mode cannot change a genksyms CRC. Read
> `notes/thinlto.md` before changing this — it records the measurements, the
> config allow-list and what the deviation does and does not cost.

```sh
export PATH="$HOME/clang/bin:$PATH"

# CI: thin LTO instead of the stock full LTO (see notes/thinlto.md)
cat > out/km6_thinlto.fragment <<'EOF'
# CONFIG_LTO_CLANG_FULL is not set
CONFIG_LTO_CLANG_THIN=y
EOF
( cd out && ../common/scripts/kconfig/merge_config.sh -m \
    ../config/km6_stock.config ../config/km6_stock_zswap_fragment.config \
    km6_thinlto.fragment )
make -C common ARCH=arm64 O=../out LLVM=1 LLVM_IAS=1 \
    CC="clang --target=aarch64-linux-gnu" \
    KCFLAGS="-D__ANDROID_COMMON_KERNEL__" olddefconfig

make -C common ARCH=arm64 O=../out LLVM=1 LLVM_IAS=1 \
    CC="clang --target=aarch64-linux-gnu" \
    KCFLAGS="-D__ANDROID_COMMON_KERNEL__" -j"$(nproc)" Image.gz
```

For a stock-identical binary, drop the fragment (stock is
`CONFIG_LTO_CLANG_FULL=y`) and give the machine 16 GB of RAM or more.

Output: **`out/arch/arm64/boot/Image.gz`** — gzip, which is what this device's
`boot.img` uses (do not use `Image.lz4` from `build.config.gki.aarch64`).

Nothing else is built: the 431 stock `.ko` stay exactly as shipped.

## 7. The CRC gate (mandatory CI step)

`CONFIG_MODVERSIONS=y` is what keeps the stock vendor modules loadable, and
enabling zswap changes nothing about that **only if no exported symbol's
declaration moved**. The gate proves it on every build:

- `config/stock-module-crcs.tsv` — symbol → CRC recorded from the **stock
  `.ko` files**: 226 from the stock `vendor_boot` ramdisk + 202 from this
  phone's `/vendor_dlkm/lib/modules` (205 dumped, 3 stale 4.19 modules
  excluded). Regenerate with
  `python3 scripts/gen-stock-crcs.py <dir-with-.ko> -o config --skip-vermagic 4.19`.
- `config/stock-vendor-exports.txt` — symbols exported *by* vendor modules
  (a stock module may import from another stock module, not from vmlinux).

Across all 428 modules: 4,308 unique imported symbols, **0 CRC conflicts**
(every module expects the same CRC for every shared symbol).

```sh
python3 scripts/check-crcs.py out/vmlinux.symvers
# exit 0: every stock-imported symbol exists in the build with the stock CRC
# exit 1: CRC mismatch or missing symbol -> DO NOT publish the image
```

`out/vmlinux.symvers` exists after any vmlinux build; `out/Module.symvers`
(equivalent format) exists after `make modules`. The script prints mismatched
and missing symbols by name.

## 8. GitHub Actions workflow

Copy into `.github/workflows/build.yml` of the source repo:

```yaml
name: km6-gki
on:
  workflow_dispatch:
permissions:
  contents: write
jobs:
  build:
    runs-on: ubuntu-24.04
    timeout-minutes: 240
    steps:
      - uses: actions/checkout@v4

      - name: Fetch kernel source at the exact stock commit (5.10.246)
        run: |
          git init common
          git -C common remote add origin https://android.googlesource.com/kernel/common
          git -C common fetch --depth 1 origin 101c234ed89fc2370996a8ce005544d974ae7ab4
          git -C common checkout FETCH_HEAD
          test "$(git -C common rev-parse HEAD)" = "101c234ed89fc2370996a8ce005544d974ae7ab4"

      - name: Toolchain (exact stock compiler, clang r416183b)
        run: |
          sudo apt-get update -qq
          sudo apt-get install -y -qq bc bison flex libssl-dev libelf-dev python3
          curl -fsSL -o clang.tar.gz "https://android.googlesource.com/platform/prebuilts/clang/host/linux-x86/+archive/refs/heads/android12-qpr1-release/clang-r416183b.tar.gz"
          mkdir -p "$HOME/clang" && tar -xzf clang.tar.gz -C "$HOME/clang"
          echo "$HOME/clang/bin" >> "$GITHUB_PATH"

      - name: Config (stock IKCONFIG + zswap fragment)
        run: |
          mkdir -p out
          ( cd out && ../common/scripts/kconfig/merge_config.sh -m \
              ../config/km6_stock.config ../config/km6_stock_zswap_fragment.config )
          make -C common ARCH=arm64 O=../out LLVM=1 LLVM_IAS=1 \
              KCFLAGS="-D__ANDROID_COMMON_KERNEL__" olddefconfig
          grep -E 'CONFIG_(FRONTSWAP|ZSWAP|ZBUD|ZSMALLOC)=' out/.config

      - name: Build Image.gz
        run: |
          make -C common ARCH=arm64 O=../out LLVM=1 LLVM_IAS=1 \
              KCFLAGS="-D__ANDROID_COMMON_KERNEL__" -j"$(nproc)" Image.gz

      - name: CRC gate - stock vendor modules must still load
        run: python3 scripts/check-crcs.py out/vmlinux.symvers

      - name: Collect
        run: |
          mkdir -p dist
          cp out/arch/arm64/boot/Image.gz dist/
          cp out/.config dist/km6_stock_zswap.config
          sha256sum stock/*.img > dist/STOCK_IMAGE_SHA256 2>/dev/null || true
          (cd dist && sha256sum * > SHA256SUMS)

      - uses: actions/upload-artifact@v4
        with:
          name: km6-gki-image
          path: dist/
```

The CRC step fails the job on any mismatch — that is the required behaviour.

`.github/workflows/build.yml` in this repo is the authoritative version; the
snippet above is the minimal skeleton. Beyond the CRC gate it adds: the ThinLTO
fragment (§6, `notes/thinlto.md`), the config allow-list that refuses unexpected
symbol drift, the `zpool` choice input (§5.1) with its conditional allow-list
and export assert, the z3fold export check, and the vanilla guard (§9.2).

## 9. Repacking boot.img (verified)

`scripts/repack.sh` copies **stock** `boot.img`, swaps only the kernel, and
repacks:

```sh
sh scripts/repack.sh out/arch/arm64/boot/Image.gz   # -> out/new-boot.img
```

magiskboot behaviour was tested against the stock image: it passes an
already-gzip payload through unchanged and gzip-compresses a raw `Image`; both
round-trips decompress back to the identical stock raw kernel (sha256 checked).
The stock original is only ever read.

Flash **both** (device unlocked; keep `vendor_boot` stock):

```sh
fastboot flash boot out/new-boot.img
fastboot flash dtbo stock/dtbo.img      # phone's current dtbo is patched!
```

or from rooted Android: `su -c 'dd if=out/new-boot.img of=/dev/block/by-name/boot_a'`.

### 9.1 AnyKernel3 flashable zip

The CI output is also packaged as an AK3 zip (`km6-thinlto-zswap-anykernel3-*.zip`).
Its `anykernel.sh` is deliberately narrow:

| property | value | why |
|---|---|---|
| `do.modules` | `0` | the 431 stock vendor `.ko` are never replaced — that is the whole point of the CRC gate |
| `BLOCK` | `/dev/block/by-name/boot` + `IS_SLOT_DEVICE=1` | writes only the active `boot_a`/`boot_b` |
| ramdisk | untouched (`split_boot` keeps it) | no vendor ramdisk, no Magisk injection |
| `NO_VBMETA_PARTITION_PATCH` | `1` | nothing outside `boot` is touched |
| `PATCH_VBMETA_FLAG` | `0` | no vbmeta rewrite |
| `do.devicecheck` | `1`, `device.name1=KM6` | refuses to flash a different device |

The device check was verified on the phone itself (2026-12-13), not assumed:

```
ro.product.device      = KM6
ro.product.vendor.device = KM6
ro.product.odm.device  = KM6
ro.product.name        = lineage_KM6
ro.product.model       = TECNO KM6
```

`anykernel.sh` compares against `ro.product.device`, which is `KM6`, so the
check passes. `CK7n` is the project code and does **not** need to be listed;
adding it would only widen the check. An AK3 abort on a name mismatch is
harmless — nothing is written — so this stays conservative on purpose.

### 9.2 The image is rootless by default

Nothing in this tree is rooted. The phone's KernelSU is **LKM mode**: a
separate `kernelsu.ko` loaded at runtime (466 KB, visible in `/proc/kallsyms`
with its own `[kernelsu]` symbol group). It is not a config option, not part of
the stock config dump, and not part of the fetched kernel source — so it cannot
ride along into a build.

What a build actually uses from the phone:

| artifact | used for | can carry root? |
|---|---|---|
| `config/km6_stock.config` | the option list only | no — options cannot add out-of-tree code |
| `config/stock-module-crcs.tsv` | comparing exported CRCs | no — read-only expectation table |
| stock `boot.img` (repack) | ramdisk + header only | no — the kernel inside is replaced |

The source is fetched fresh from `android.googlesource.com` at commit
`101c234` and only `patches/*.patch` is applied.

The workflow now **asserts** this instead of assuming it: after the build it
scans the decompressed `Image.gz` for `kernelsu|susfs|apatch|ksud|ksu_*`, fails
on any hit, and also fails if `common/drivers/kernelsu` appears in the source.
Verified against the real image from run `49097172624`: 0 markers.

Consequence, **verified on hardware 2026-12-13**: flashing this kernel does *not*
remove the phone's root. After flashing run `49097172624` the device runs
`5.10.246-g101c234ed89f-dirty` and KernelSU LKM still loads. Three reasons:

1. KernelSU is a module on `/data`, not part of the kernel image, so replacing
   the kernel does not delete it.
2. With `CONFIG_MODVERSIONS=y`, `same_magic()` compares only the flag part
   (`SMP preempt mod_unload modversions aarch64`), not the version string — so a
   `5.10.275` module is not rejected for the version alone.
3. The CRCs match. GKI freezes symbol CRCs per KMI generation, and this build is
   stock `5.10.246` with stock CRCs, so the module's expected versions resolve.

That last point is the useful one: root surviving is on-device evidence that the
image really is GKI/KMI-compatible, which is a stronger statement than the CRC
gate (the gate predicts it; this demonstrates it). A kernel with drifted CRCs —
for example zswap enabled without `patches/0001-…` — would have failed exactly
here.

## 10. Known risks

1. **Build and gate pass; hardware is only partly proven.** Run `49097172624`
   built the ThinLTO zswap image and passed the CRC gate (326 mismatches → 0).
   That image was flashed on 2026-12-13 and booted (`uname -r` =
   `5.10.246-g101c234ed89f-dirty`), and KernelSU's LKM still loads — on-device
   evidence that the stock CRCs really are compatible (§9.2). Still unmeasured:
   zswap itself (`swapon`/`swapoff`, `/sys/kernel/debug/zswap`), and the z3fold
   option has never been built at all.
2. **`LTO_CLANG_FULL=y` is stock; CI builds ThinLTO instead.** That is a real
   deviation in codegen, not a cosmetic setting — chosen because full LTO is
   what pushed a CI runner into swap death at 59 minutes, while thin LTO builds
   in ~17. LTO cannot change a genksyms CRC, so the ABI proof and the stock
   modules stay valid. Full rationale, measurements and the revert path are in
   `notes/thinlto.md`. For a stock-identical binary, build full LTO on a 16 GB+
   machine. Do not switch to `CONFIG_LTO_NONE=y` for a *published* image; it is
   acceptable only for a local CRC-only check.
3. **Never enable `CONFIG_ZSMALLOC`** in the monolith: the device ships
   `zram.ko` + `zsmalloc.ko` as vendor modules, and zram's swap device is what
   makes zswap useful.
4. **The `z3fold` run is an experiment, not a default.** It builds, exports
   nothing and leaves the CRCs alone, but z3fold is deprecated upstream and this
   phone's swap is zram, so a page is compressed twice (zswap pool → zram). Use
   it to measure, then decide. `zbud` (the default `zpool` input) stays the
   shipped behaviour; see `notes/z3fold-experiment.md`.
5. **Never drop or change exported symbols** — `CONFIG_MODVERSIONS` keys on
   them; the CRC gate exists to catch this.
6. **vermagic**: with `CONFIG_MODVERSIONS=y`, `same_magic()` compares only the
   flags part (`SMP preempt mod_unload modversions aarch64`), not the version
   string — so a differing `uname -r` suffix is harmless as long as those flags
   match (they come from the stock config, so they do).
7. **zswap is new here**: the stock kernel has no zswap
   (`# CONFIG_FRONTSWAP is not set`). It activates only once a swap device
   exists — the vendor `zram.ko` creates it.
8. **AVB**: magiskboot drops/invalidates the boot image's vbmeta signature.
   The device must be unlocked (it is rooted), and stock `dtbo` should be
   flashed with it.
9. **KernelSU Next must stay disabled** for the first build (nothing in the
   tree enables it — keep it that way).
10. **Do not publish** partition dumps, `.img` files, keys, tokens, IMEI or
    serial numbers, or the RootBridge APK.
