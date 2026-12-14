# zswap: sysfs statistics and a writeback switch (patch 0002)

`patches/0002-zswap-sysfs-stats-and-writeback-switch.patch` touches only
`mm/zswap.c` (checked against upstream v5.10.246). Nothing else in the tree,
no exported symbol and no shared structure changes, so the vendor-module CRC
gate is unaffected. The workflow applies `patches/*.patch` in order with
`git apply --check` first, so a context mismatch stops the run before any
compiling.

## What it adds

`/sys/module/zswap/parameters/`:

| file | mode | meaning |
|---|---|---|
| `writeback` | rw, default `Y` (stock) | `N`: a full pool refuses new pages instead of queueing a writeback of its oldest pages |
| `stat_pool_bytes` | ro | bytes used by the compressed pool |
| `stat_stored_pages` | ro | pages stored (includes same-filled) |
| `stat_same_filled_pages` | ro | same-value pages (use no pool memory) |
| `stat_pool_limit_hit` | ro | times the pool limit was hit |
| `stat_written_back_pages` | ro | pages written back to swap |
| `stat_reject_reclaim_fail` / `_alloc_fail` / `_kmemcache_fail` / `_compress_poor` | ro | refused stores, by reason |
| `stat_duplicate_entry` | ro | duplicate stores |

These are the same counters debugfs shows, so debugfs no longer needs to be mounted.

## Behaviour with `writeback=N`

Only the line that queues the shrink worker is gated. When the pool reaches
`max_pool_percent` it keeps `pool_limit_hit` counting, refuses new pages
(they go straight to the swap device) and accepts pages again once it is below
`accept_threshold_percent`, which happens as pooled pages are faulted in or
freed. Pages already in the pool stay there.

## On the device

```
su -c 'grep . /sys/module/zswap/parameters/*'
su -c 'echo N > /sys/module/zswap/parameters/writeback'   # off
su -c 'echo Y > /sys/module/zswap/parameters/writeback'   # back to stock
```

## Revert

Remove the patch file and the "Assert the KM6 zswap sysfs/writeback patch" step.
