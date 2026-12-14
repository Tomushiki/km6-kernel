# ThinLTO in CI (and why the CRCs still match)

**Status:** the working build. All numbers below are from real runs of
`Tomushiki/km6-kernel`, 2026-12-12/13.

## The problem

`config/km6_stock.config` says:

```
CONFIG_LTO_CLANG_FULL=y
CONFIG_CFI_CLANG=y
```

Full LTO defers all code generation to one whole-kernel link. That link is the
peak-memory step of the build: it is what makes the linker want 8–16 GB and
what turns a memory-tight runner into a swapping one.

Observed on GitHub's `ubuntu-24.04` runners:

| run | LTO | outcome |
|---|---|---|
| `49008767865` | full | build OK, ~30 min, gate failed on the (then unfixed) zswap ABIs |
| `49035659078` | full + 20 GB swapfile | **runner died at 59 min**, no log, no artifacts |
| `49097172624` | **thin** | **success, 17 min 31 s**, gate passed |

Same source, same patch, same compiler, same config otherwise. The only
difference in the third run is `LTO_CLANG_FULL=n` / `LTO_CLANG_THIN=y`. So the
59-minute death was resource behaviour, not a code defect — and thin LTO is
what makes the build fit.

## What the override is

The stock config file is **not** edited. The switch is a temporary fragment
written by the workflow and merged on top for that run only:

```
# CONFIG_LTO_CLANG_FULL is not set
CONFIG_LTO_CLANG_THIN=y
```

Because it lives in the workflow, `config/km6_stock.config` stays a truthful
record of what the phone actually shipped with. The workflow then diffs the
resolved `.config` against the stock file and **fails the build** unless every
difference is in an explicit allow-list:

- `CONFIG_LTO_CLANG_FULL` → `n`, `CONFIG_LTO_CLANG_THIN` → `y`
- the zswap set: `FRONTSWAP`, `ZSWAP`, `ZSWAP_DEFAULT_ON`, `ZPOOL`, `ZBUD`,
  `ZSWAP_ZPOOL_DEFAULT*`, `ZSWAP_COMPRESSOR_DEFAULT*`, `CRYPTO_LZO`
- `CONFIG_Z3FOLD` → `n`, `CONFIG_ZSMALLOC` unset on the default `zbud` run;
  the allow-list carries a matching `z3fold` table for the opt-in experiment
  (§5.1 of `BUILD_GITHUB_ACTIONS.md`, `notes/z3fold-experiment.md`)

It also asserts `CONFIG_LTO`, `CONFIG_LTO_CLANG`, `CONFIG_CFI_CLANG` and
`CONFIG_CFI_CLANG_SHADOW` are byte-identical to stock. Anything else drifting
in — a new dependency silently enabled, a symbol dropped — stops the build
before it compiles.

## Why the CRC gate is still meaningful

genksyms hashes **preprocessed declarations**: it expands structs, follows
typedefs and emits a signature for a symbol's prototype and for every type that
prototype reaches. It runs during compilation, before any LTO or codegen stage.

Therefore:

- LTO mode cannot change a single CRC — full, thin or none all give the same
  numbers for the same source and config.
- The CRC gate compares those numbers against `config/stock-module-crcs.tsv`,
  which was recorded from the stock `.ko` files themselves. Passing it means
  the vendor modules' expected ABI is intact.

This is also why using LTO mode as the variable under test is safe: it cannot
mask or fake a CRC result, in either direction.

## What thin LTO does change

It is still a real deviation from the shipped kernel, and that should not be
glossed over:

- The binary is not what full LTO would produce. Same ABI, different code
  layout, different link-time optimisations (thin LTO optimises per module with
  cross-module summaries; full LTO optimises one module).
- `CONFIG_CFI_CLANG=y` stays on, and CFI supports both LTO modes in 5.10, but
  the CFI jump tables are laid out by the thin-LTO link.
- Nothing about this is verified on hardware yet: the CRC gate predicts that
  stock vendor modules load, it does not prove it, and no swap/zswap stress has
  run on the device.

If a behavioural difference ever shows up on the phone, the first experiment is
to go back to full LTO on a machine with the RAM for it (16 GB+) and compare —
not to change the config permanently.

## Reproducing locally

With a machine that has ~16 GB free disk and 8 GB RAM, thin LTO builds fine:

```sh
cat > out/km6_thinlto.fragment <<'EOF'
# CONFIG_LTO_CLANG_FULL is not set
CONFIG_LTO_CLANG_THIN=y
EOF

mkdir -p out
( cd out && ../common/scripts/kconfig/merge_config.sh -m \
    ../config/km6_stock.config ../config/km6_stock_zswap_fragment.config \
    km6_thinlto.fragment )
make -C common ARCH=arm64 O=../out LLVM=1 LLVM_IAS=1 \
    CC="clang --target=aarch64-linux-gnu" \
    KCFLAGS="-D__ANDROID_COMMON_KERNEL__" olddefconfig
make -C common ARCH=arm64 O=../out LLVM=1 LLVM_IAS=1 \
    CC="clang --target=aarch64-linux-gnu" \
    KCFLAGS="-D__ANDROID_COMMON_KERNEL__" -j"$(nproc)" Image.gz

python3 scripts/check-crcs.py out/vmlinux.symvers
```

A CRC-only check does not need LTO at all: build `vmlinux` with
`CONFIG_LTO_NONE=y` and run the same gate. That is a legitimate way to validate
the ABI on a small machine, as long as the shipped image is not built that way.

## Reverting

Delete the fragment from the workflow's `merge_config.sh` line (and the
allow-list entries for the two LTO symbols). Nothing else depends on it: the
config file, the patch set and the gate are unchanged by this decision.
