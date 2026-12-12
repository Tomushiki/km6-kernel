# Does the config actually reproduce the running kernel?

Test: resolve stock `gki_defconfig` + `config/km6_gki_fragment.config` with
Kconfig, then compare the result symbol by symbol against the phone's own
`/proc/config.gz` (`config/km6_defconfig`, 5,453 symbols).

Reproduce with `sh scripts/config-check.sh`.

## Result

```
shared symbols:      5,394
identical:           5,386   (99.85 %)
different:               8   — all toolchain detection
only in the phone:      59   — all vendor patch-stack symbols
only in the build:      12   — gcc-only symbols (GCC_PLUGIN_*, FORTIFY_SOURCE,
                              UBSAN_ONLY_BOUNDS, AS_IS_GCC, CC_IS_GCC)
```

The 8 differences exist because the check ran with host gcc, while the phone
was built with Neutron clang 24:

```
CONFIG_CC_VERSION_TEXT, CONFIG_CLANG_VERSION, CONFIG_GCC_VERSION,
CONFIG_AS_VERSION, CONFIG_LD_VERSION, CONFIG_LLD_VERSION,
CONFIG_LTO_NONE (vs LTO_CLANG_THIN), CONFIG_STACKPROTECTOR_PER_TASK
```

With clang these resolve the other way, so the config is exact as far as the
compiler allows on this machine.

## What the 59 phone-only symbols say

Two groups, and the second one matters:

**Clang-only, expected** — `CC_IS_CLANG`, `LD_IS_LLD`, `LTO`, `LTO_CLANG*`,
`CFI_CLANG*`, `SHADOW_CALL_STACK`, `ARM64_BTI_KERNEL`, `RELR`, `UBSAN_*`.

**The vendor patch stack, not ACK and not MediaTek** — these symbols do not
exist anywhere in a stock `android12-5.10-lts` tree, so the running kernel was
built from a patched ACK:

```
CONFIG_CPU_FREQ_GOV_SCHEDHORIZON / CONFIG_CPU_FREQ_DEFAULT_GOV_SCHEDHORIZON
CONFIG_CPQ_IOSCHED
CONFIG_MQ_IOSCHED_ADIOS / CONFIG_MQ_IOSCHED_SSG / CONFIG_MQ_IOSCHED_SSG_CGROUP
CONFIG_PELT_UTIL_HALFLIFE_{8,12,16,32} / CONFIG_PELT_UTIL_HALFLIFE_DEFAULT
CONFIG_SCHED_CASS
CONFIG_RCU_LAZY / CONFIG_RCU_LAZY_DEFAULT_OFF / CONFIG_RCU_NOCB_CPU_DEFAULT_ALL
CONFIG_RCU_BOOT_END_DELAY
CONFIG_NTFS3_FS (+ 64BIT_CLUSTER, POSIX_ACL, LZX_XPRESS)
CONFIG_FUSE_BPF
CONFIG_INPUT_PWRKEY_SYNC (+ DELAY, PANIC)
CONFIG_RANDOMIZE_KSTACK_OFFSET (+ DEFAULT)
CONFIG_SECURITY_SELINUX_AVC_HASH_BITS
CONFIG_CMDLINE_LOG_WRAP_IDEAL_LEN
CONFIG_ZSTD_COMMON
CONFIG_GENERIC_COMPAT_VDSO / CONFIG_COMPAT_VDSO / CONFIG_THUMB2_COMPAT_VDSO
```

`SCHEDHORIZON`, `PELT_UTIL_HALFLIFE`, `CPQ`, `ADIOS`/`SSG` and `PWRKEY_SYNC`
are the kind of thing a custom kernel author adds for performance — the phone
reports `-Scalar-NeZha-Perf-Vanilla`, and that is exactly what the name says.
NTFS3, RCU_LAZY and RANDOMIZE_KSTACK_OFFSET are backports from 5.13+.

**So the monolith is ACK 5.10.275 plus a patch stack, not pristine ACK.** The
patch stack is the one thing still missing from this tree; it is not on
github under a name we found, but it is what makes up the difference between
"a kernel that compiles" and "a kernel that behaves like the phone".

## Practical consequence

- Building ACK + `km6_gki_fragment.config` gives a bootable GKI kernel with
  the phone's exact memory/security/networking options — but **without**
  CoreGovernor's scheduler changes.
- Getting the scheduler back means either finding that patch set or porting
  the user's own CoreGovernor patches onto 5.10.275.

## A note on the "5 deltas" figure

An earlier version of this tree said "only 5 options differ from
`gki_defconfig`". That was true for the ~700 options `gki_defconfig` writes
out, but Kconfig resolves 5,453 options, and 50 of those land differently.
`km6_gki_fragment.config` carries every one of them -- which is exactly why it
must not be used for a public build: it is the custom kernel's config. For the
stock build use `config/km6_stock_zswap_fragment.config` instead
(`BUILD_GITHUB_ACTIONS.md`).
