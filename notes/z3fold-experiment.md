# z3fold as the zswap pool (optional experiment)

**Status:** opt-in, off by default. `zbud` is what the shipped image uses.
Selecting `z3fold` in the workflow changes one knob and nothing else. The
build and the CRC gate are the same code path.

## Why it is a fragment, not a config edit

`config/km6_stock.config` is the phone's own IKCONFIG dump and stays truthful.
The pool choice is a build input (`workflow_dispatch` → `zpool`) and the
workflow writes a throwaway fragment:

```
# zpool=z3fold only
CONFIG_Z3FOLD=y
CONFIG_ZSWAP_ZPOOL_DEFAULT_Z3FOLD=y
# CONFIG_ZSWAP_ZPOOL_DEFAULT_ZBUD is not set
```

With `zpool=zbud` no fragment is written and the resolved `.config` is
byte-identical to the pre-input workflow. `zswap.zpool=` on the kernel command
line and `/sys/module/zswap/parameters/zpool` can still override at runtime,
but the driver must be built in, which is what `CONFIG_Z3FOLD=y` does.

## Why z3fold and not zsmalloc

`mm/Kconfig`:

```
config Z3FOLD
        tristate "Up to 3x density storage for compressed pages"
        depends on ZPOOL
```

`ZSWAP` already `select ZPOOL`, so the dependency is satisfied by the existing
zswap fragment. Nothing else is pulled in.

zsmalloc is a different situation and must stay off:

| | z3fold | zsmalloc |
|---|---|---|
| `EXPORT_SYMBOL`s in the source | **0** | 10 (`zs_create_pool`, `zs_malloc`, …) |
| symbols the vendor `zsmalloc.ko` exports | — | exactly those 10 |
| module that imports them | — | `zram.ko` (all 10) |
| effect of building it into vmlinux | none: nothing is exported | `module.c` `verify_exported_symbols()` rejects the vendor module: `zsmalloc: exports duplicate symbol zs_create_pool` |

Losing `zsmalloc.ko` also loses `zram` (it depends on zsmalloc), and zram is
the swap device that makes zswap do anything at all. So a built-in zsmalloc
would silently disable the feature it was meant to improve.

## Why z3fold cannot move the ABI

- `mm/z3fold.c` has **no `EXPORT_SYMBOL` / `EXPORT_SYMBOL_GPL`**, so building
  it in adds no entry to `vmlinux.symvers`.
- `CONFIG_Z3FOLD` appears **only in `mm/Makefile`** — no header, so no inline
  function or struct layout that genksyms could hash differently.
- `CONFIG_ZSWAP_ZPOOL_DEFAULT` appears only in `mm/zswap.c` (a private
  variable), never in an exported declaration.
- No vendor module imports or exports `z3fold_*` (`config/stock-module-crcs.tsv`
  and `config/stock-vendor-exports.txt`: 0 hits).

The workflow proves the first point on every `z3fold` run, before publishing:

```
if grep -q 'z3fold_' out/vmlinux.symvers; then fail; fi
```

## What was validated locally (2026-12-13)

Resolution was run with the tree's own `merge_config.sh` and `olddefconfig`
(host gcc standing in for the stock clang, so compiler-identity symbols move —
those are the same in both runs and are not part of this change):

- `zbud` resolves to `ZPOOL=y ZBUD=y ZSWAP_ZPOOL_DEFAULT_ZBUD=y`,
  default `"zbud"`, `Z3FOLD`/`ZSMALLOC` unset.
- `z3fold` resolves to `ZPOOL=y Z3FOLD=y ZSWAP_ZPOOL_DEFAULT_Z3FOLD=y`,
  default `"z3fold"`, `ZBUD`/`ZSMALLOC` unset.
- **Diffing the two resolved `.config`s gives exactly those five symbols** —
  nothing else in 5,000+ options moves.
- Replaying the workflow's allow-list against a clang-equivalent
  configuration: both pools exit 0, and the shell asserts pass.
- Negative controls all fail as intended: z3fold selected but `Z3FOLD` off,
  `ZBUD` on, default still `"zbud"`, zbud selected but `Z3FOLD` on, and
  `ZSMALLOC=y` added.

## Running it

Actions → *km6-gki* → *Run workflow* → `zpool` = `z3fold`.

Artifacts to check first:

- `dist/zpool-selection.txt` — should say `zswap pool selected: z3fold`
- `km6-thinlto-resolved-config` → `config-symbol-diff.txt` — exactly the five
  symbols above, nothing else
- `config-vs-stock.diff` — the same five symbols plus the zswap/LTO set
- the `Assert the z3fold experiment added no kernel exports` step — must be
  green

## On the device

```
su -c 'cat /sys/module/zswap/parameters/zpool'      # z3fold
su -c 'cat /sys/module/zswap/parameters/enabled'    # Y
su -c 'grep -i . /sys/kernel/debug/zswap/* 2>/dev/null'
```

`/sys/kernel/debug/zswap` gives `pool_limit`, `stored_pages`, `same_filled_pages`,
`duplicate_entry`, `pool_total_size`, `written_back_pages`. Compare a zbud run
and a z3fold run over the same workload; the only meaningful question is
whether z3fold stores more pages per unit of pool memory
(`pool_total_size / stored_pages`).

Practical caveat: **swap here is zram**, so a page goes zswap (zbud/z3fold) →
zram (zsmalloc) — compressed twice. z3fold's density advantage mostly buys
headroom in the pool, not speed. zram tuning is likely the better end state;
measure before optimising.

Second caveat: z3fold is **deprecated upstream** (removed from later kernels).
It is reasonable as a measured experiment; it is not a good long-term default.

## Reverting

Run with `zpool=zbud` (the default) — no fragment, no allow-list branch taken,
identical `.config` and identical image to before this existed. To remove the
feature entirely, delete the `z3fold` arm of the `case` in the config step, the
`z3fold` entry of the allow-list table, and the export-assert step; the config
files, the patch set and the CRC gate are untouched by this experiment.

## Update 2026-12-14: zbud stays built in (runtime switch)

The `z3fold` arm now also sets `CONFIG_ZBUD=y`, so both pool drivers are built
in and **z3fold is only the default**. At runtime:

```
su -c 'echo zbud   > /sys/module/zswap/parameters/zpool'
su -c 'echo z3fold > /sys/module/zswap/parameters/zpool'
```

Pages already stored stay in the old pool until they are faulted back in or swap
is cycled, so for a clean A/B reboot (or `swapoff`/`swapon`) between runs.
Expected resolved diff vs the zbud build: `CONFIG_Z3FOLD n -> y`,
`CONFIG_ZSWAP_ZPOOL_DEFAULT zbud -> z3fold`, `..._DEFAULT_ZBUD y -> n`,
`..._DEFAULT_Z3FOLD n -> y`. `CONFIG_ZBUD` stays `y`. zsmalloc is still never built in.
