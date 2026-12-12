# HANDOFF — TECNO KM6 (CK7n) device source tree

Date: 2026-12-12. Written for whoever picks this up next (human or AI).

Device: TECNO KM6, codename **CK7n** (`TECNO/CK7n-GL`), MediaTek **MT6789 /
Helio G99**, Android 14.
Running (custom) kernel: `5.10.275-Scalar-NeZha-Perf-Vanilla-android12-9-g1c3011b3ef59`.
Stock kernel: `5.10.246-android12-9-00016-g101c234ed89f-ab15260231` (clang r416183b).

---

## 1. Done

| Item | Where |
|---|---|
| **Stock images** (boot/dtbo/vendor_boot, SHA256 recorded, only ever read) | `stock/` + §2 |
| **Stock kernel config** extracted from boot.img IKCONFIG, 5,366 symbols | `config/km6_stock.config` |
| **Stock build base**: commit `101c234ed89fc2370996a8ce005544d974ae7ab4` (5.10.246 — the exact commit stock was built from) fetched into `common/` | fetch-by-sha verified working |
| **zswap fragment** for the first build (zbud, `ZSWAP_DEFAULT_ON=y`) | `config/km6_stock_zswap_fragment.config` |
| **CRC reference** from all stock modules (226 vendor_boot `.ko` + 202 runtime 5.10 `.ko` from `/vendor_dlkm`, 3 stale 4.19 leftovers excluded) + the CI gate | `config/stock-module-crcs.tsv`, `config/stock-vendor-exports.txt`, `scripts/gen-stock-crcs.py`, `scripts/check-crcs.py` (unit-tested: match→0, drift/missing→1) |
| GKI source tree @ stock commit (5.10.246) | `common/` (not in the zip) |
| MediaTek 5.10 reference tree (DTS + `drivers/misc/mediatek`), sparse | `reference/daylight-5.10/` @ `b54d0259204467282c67e91e42b8646b6205fcd5` (not in the zip) |
| KernelSU Next source (reference only, **disabled**) | `external/kernelsu/` @ `01941e66f90e7d9cd0076d501da0e8e515edf424` (not in the zip) |
| Config that reproduces the *running custom* kernel (reference) | `config/km6_defconfig` + `config/km6_gki_fragment.config` |
| Board DTS layer, compiles with cpp+dtc | `dts/km6-board.dtsi` |
| Recovered board + overlay DTS (**from the phone's flashed DTB — see §3**) | `dts/recovered/km6.dts`, `dts/recovered/dtbo0.dts` |
| Public SoC DTS | `dts/mediatek/mt6789.dts` (+ `clkitg`, `disable-unused`, `mt6366`) |
| Build/repack/sync/verify scripts | `scripts/` — `build.sh` (stock base + zswap + CRC gate), `repack.sh` (stock container, roundtrip verified), `sync.sh` (fetches the stock commit), `config-check.sh`, `gen-stock-crcs.py`, `check-crcs.py`, `zonecmp.py`, `dtbdiff.py` |
| Findings | `notes/ANALYSIS.md`, `config-reconstruction.md`, `reconstruction-status.md`, `vendor-module-coverage.md` |

## 2. Verified (evidence on disk)

- **Stock images** (SHA256, computed 2026-12-12; originals never modified,
  all unpacking done on copies in `/tmp`):

  | file | sha256 |
  |---|---|
  | `stock/boot.img` | `ec0d67533eabd53afbe98f28565e89903e1b6f2eda6ab24d1ebe2e6d4c5f3f4f` |
  | `stock/dtbo.img` | `ff67e51fd8647a5a7460c703cf882a8ffd363b60c0fe5306e313be6c678ca2c5` |
  | `stock/vendor_boot.img` | `429899ae38c03ce2148bf65d064f6cc3589e69455adc49d56e18c3a4f4fbb9df` |

- **Stock boot**: header v4, gzip kernel, lz4_legacy ramdisk, OS 12.0.0 /
  patch 2026-06. Kernel version string and IKCONFIG extracted (§4 header).
- **Stock vendor_boot**: 226 `.ko` (first-stage set) — parsed into the CRC
  table.
- **Runtime modules dumped** from `/vendor_dlkm/lib/modules` (205 files): 202
  are 5.10 modules (201 built against `5.10.237`, one against `5.10.209`), 3
  are stale **4.19** leftovers (`dev_gc`, `defrag_gc_ko`, `read_ahead`) that
  can never load into this kernel and are excluded via
  `--skip-vermagic 4.19`.
- **CRC conflicts: 0** across all 428 parsed modules (2,622→4,308 unique
  imported symbols) — every vendor module expects the same CRC for every
  shared symbol, i.e. one consistent KMI.
- **Repack roundtrip**: magiskboot unpack→repack of stock boot keeps the
  kernel payload byte-identical (sha256 of decompressed payload matches), and
  it correctly passes gzip input through / compresses raw `Image`. So
  `scripts/repack.sh` is safe to use with the stock container.
- **CRC gate**: `scripts/check-crcs.py` returns 0 when every stock-imported
  symbol exists in the built symvers with the stock CRC, 1 on any drift or
  missing symbol (tested with synthetic Module.symvers).
- **Config (custom-kernel reconstruction, reference)**: stock `gki_defconfig`
  + `km6_gki_fragment.config` = 5,386/5,394 shared symbols vs the phone's
  `/proc/config.gz`; the 8 deltas are all host-gcc toolchain detection
  (`notes/config-reconstruction.md`).
- **Thermal**: all 19 SoC thermal zones byte-identical between public
  `mt6789.dts` and the phone's DTB; the 5 board NTC zones are in
  `dts/km6-board.dtsi` (compiles to a DTB with the same 24 zones).
- **Node coverage**: rebuilt DTS has 808 of the phone's 895 nodes; the 97
  missing are Transsion's ODM layer (`notes/reconstruction-status.md`).
- **Vendor modules**: 209 unique runtime `.ko`; 152 have an exact build rule
  in the reference tree, 24 related, 29 no public source
  (`notes/vendor-module-coverage.md`).

## 3. Stock vs what is flashed on the phone (compare BEFORE changing anything)

All three comparisons done 2026-12-12 against the stock images. **Nothing has
been changed in the tree's DTS because of this — the call is yours.**

### 3a. DTBO — flashed ≠ stock (patched: GPU + charging)

Both images: 1 entry, 61,134 B DTB, decompiled diff = 70 lines / ~35 properties
(`/tmp/stock.dtbo.dts` vs `/tmp/dev.dtbo.dts`):

| property | stock | flashed | meaning |
|---|---|---|---|
| GPU `power_level` (table 1) | `800 1600 2400 3200 4000` | `4500 4500 4500 4500 4500` | all DVFS steps pinned **above** stock max |
| GPU `power_level` (table 2) | `400 800 1200 1600 2000` | `4500 4500 4500 4500 4500` | second table also flattened to max |
| `ambient_max_power` | `2250` | `4500` | doubled |
| `ita_level` | `4000 2250 2000 1500` | `4700 4700 4700 4700` | flattened, raised |
| `lcd_on_ita` / `pe50_call_ita` | `4200` / `2000` | `4700` / `4000` | display/call current raised |
| `tbat_curlmt_*`, `tpcb_curlmt_*`, `tmachine_curlmt_*`, `sys_power_curlmt` | full step tables (…1000…3000 mA) | middle entries **zeroed** | charging current limit tables gutted |
| `sc,sc8548,bus-ocp-threshold` | `5000` | `5500` | over-current protection raised |
| `vta_cap_max` | `10500` | `11000` | raised |

Conclusion: the flashed **dtbo is a performance/charging mod**. A stock-only
build must ship with the **stock `dtbo.img`** (fastboot flash, see
`scripts/repack.sh`).

### 3b. vendor_boot DTB — flashed ≠ stock (topology + gauge)

Both images: 1-entry container, DTB differs (54 diff lines):

| property | stock | flashed |
|---|---|---|
| CPU cluster layout | `cluster0 {core0..5}` (all 6 LITTLEs) + `cluster1 {2 big}` | `cluster0 {core0..2}` + `cluster1 {core3..5}` + `cluster2 {2 big}` — the 6 LITTLE cores split **3+3** |
| `capacity-dmips-mhz` cpu@003-005 | `383` | `327` — three LITTLE cores marked slower |
| `performance-domains` | `<0x02 0x00>`, 2 domains | `<0x02 0x02>`, extra `performance-domain2` reg `0x11be50` |
| fuel gauge `KEEP_100_PERCENT` | `1` | `0` |

Same8 CPUs and same phandles — only grouping/capacity/domain changed, but that
is enough to move EAS placement. Note `dts/recovered/km6.dts` was decompiled
from the **flashed** DTB, so it carries these differences too; regenerating it
from `stock/vendor_boot.img` is a DTS change and awaits your go-ahead.

### 3c. Config — stock vs the flashed custom kernel

`config/km6_stock.config` (stock IKCONFIG) vs `dump/config` (running custom
kernel): **5,366 vs 5,453 symbols — 145 differ**:

- **34 different values**: `LTO_CLANG_FULL`→`THIN`, `DEBUG_INFO`/`IKHEADERS`
  on→off, `ARM64_SW_TTBR0_PAN` on→off, `TRIM_UNUSED_KSYMS` on→off,
  `LOCALVERSION ""`→`"-Scalar-NeZha-Perf-Vanilla"`, TCP `cubic`→`bbr`,
  `PID_NS`/`IPC_NS`/`USER_NS`/`SYSVIPC`/`POSIX_MQUEUE`/`TMPFS_XATTR`
  off→on, `IP_SET`/`NET_SCH_CAKE`/netfilter matches off→on, plus the
  toolchain strings (AOSP clang 12.0.5 → Neutron clang 24).
- **99 only in the custom kernel**: the patch stack — `CPQ_IOSCHED`,
  `MQ_IOSCHED_ADIOS/SSG`, `CPU_FREQ_GOV_SCHEDHORIZON`, `FUSE_BPF`,
  `IP_SET_*`, `INPUT_PWRKEY_SYNC*`, `NTFS3` bits, toolchain-detection
  symbols, …
- **12 only in stock**: debug-info knobs (`DEBUG_INFO_DWARF4`, …),
  `MEMFD_ASHMEM_SHIM`, and the build-machine `UNUSED_KSYMS_WHITELIST` path.

**This is the proof that the old config came from a custom kernel** — it is
145 symbols away from stock. `config/km6_gki_fragment.config` must never be
used for a public build; the public base is `config/km6_stock.config`.

## 4. Unverified / not yet true

1. **The runtime `.ko` CRC reference is from THIS phone's `/vendor_dlkm`**
   (205 files, dumped 2026-12-12; 202 usable, 3 stale 4.19). If a future OTA
   changes the vendor modules, regenerate the tables:
   `python3 scripts/gen-stock-crcs.py dump/vendor-ko -o config --skip-vermagic 4.19`.
2. **The vendor partition is assumed stock.** Nothing suggests otherwise
   (only boot/dtbo/vendor_boot were modified), but `/vendor` was never hashed
   against a clean ROM.
3. **No build has ever run.** Config resolution and DTS compile are proven;
   compiling is not. Expect the first CI run to be the real test.
4. **Stock config was extracted from IKCONFIG and carries one deliberate
   edit**: `TRIM_UNUSED_KSYMS` disabled (see the comment in
   `config/km6_stock.config`). Everything else is byte-for-byte stock.
5. **`dts/recovered/*` and `dts/km6-board.dtsi` are built from the flashed
   (modified) DTB**, not from stock — see §3b.

### Build-base resolve check (done 2026-12-12)

`km6_stock.config` + zswap fragment merged and `olddefconfig`-resolved on the
**stock commit's own Kconfig** (5.10.246, `101c234`):

```
resolved 5375 / stock 5365 / identical 5330 / different 11
only-in-resolved 34 / only-in-stock 24
```

The 11 differences are exactly the expected three groups — nothing else:

| group | symbols |
|---|---|
| toolchain detection (ran with host gcc) | `CC_VERSION_TEXT`, `CLANG_VERSION`, `AS_VERSION`, `GCC_VERSION`, `LD_VERSION`, `LLD_VERSION`, `LTO_NONE` |
| the zswap fragment (intended) | `FRONTSWAP`, `ZBUD`, `ZPOOL`, `CRYPTO_LZO` (lzo = `ZSWAP_COMPRESSOR_DEFAULT="lzo"`'s dependency) |
| — | `TRIM_UNUSED_KSYMS`: **no delta** (already `n` in the edited stock file, and the build aborts on stock's original anyway) |

The 24 stock-only symbols are clang-gated (`CC_IS_CLANG`, `CFI_CLANG*`,
`LTO_CLANG*`, `SHADOW_CALL_STACK`, `RELR`, `UBSAN_*`, `ARM64_BTI_KERNEL`…) and
the 34 resolved-only are gcc-gated (`CC_IS_GCC`, `GCC_PLUGINS*`,
`STACKPROTECTOR_PER_TASK`…) — both halves come back to stock as soon as the
real clang-r416183b is on `PATH`. This is the same class of delta as §5.

## 5. Config options that do not match (5,386 / 5,394, custom-kernel check)

All 8 are toolchain detection from resolving with host gcc while the phone was
built with Neutron clang 24 — **none affect vendor modules**:

| symbol | phone | this machine | vendor module impact |
|---|---|---|---|
| `CC_VERSION_TEXT` / `CLANG_VERSION` | Neutron clang 24.0.0git / 240000 | gcc 14.2.0 / 0 | none |
| `GCC_VERSION` / `AS_VERSION` / `LD_VERSION` / `LLD_VERSION` | 0/240000/0/240000 | 140200/24400/244000000/0 | none |
| `LTO_NONE` | not set (ThinLTO) | `y` | none — flips under clang; LTO does not move genksyms CRCs |
| `STACKPROTECTOR_PER_TASK` | not set | `y` | none (gcc-only knob) |

What keeps the stock `.ko` loadable is `CONFIG_MODVERSIONS=y` plus unchanged
exported symbol layouts — which is exactly what `scripts/check-crcs.py` now
enforces on every build.

## 6. Next steps, in order

1. ~~Dump the runtime modules~~ **done 2026-12-12** (205 files from
   `/vendor_dlkm`; 202 usable, 3 stale 4.19 excluded) — the CRC tables now
   cover every stock module. Regenerate after any vendor OTA with
   `python3 scripts/gen-stock-crcs.py dump/vendor-ko -o config --skip-vermagic 4.19`.
2. **First build** on CI: stock 5.10.246 + zswap, KernelSU Next disabled,
   CRC gate on — see `BUILD_GITHUB_ACTIONS.md`.
3. **Flash test on a device you can recover**: stock `boot.img` (repacked)
   **and stock `dtbo.img`** together; check `lsmod | wc -l` stays ~209 and
   the CRC gate passed before flashing.
4. Decide about `dts/recovered/*`: regenerate from stock DTB/DTBO (§3b) or
   keep the flashed values as the "phone as it is today" record.
5. Only after all that, consider adding back custom features (zswap tuning,
   scheduler) — one at a time, each re-verified.

## 7. Rules this tree follows

- Stock-only in anything public: no overclock, no custom scheduler, no
  personal `LOCALVERSION`.
- Keep the stock vendor modules; **never stub or invent missing drivers**
  (`tran_*`, `met_*`, `nfc_i2c`, `wmt_drv`, … stay out-of-tree).
- Values read from the live device are marked unverified until reproduced
  from stock sources.
- No partition dumps, images, keys, tokens, IMEI/serials or the root bridge
  app in the repo or the zip.
