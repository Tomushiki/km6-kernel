# How much of the vendor module source do we actually have?

The phone ships 209 distinct vendor modules (the dump listed each twice — once
from `/vendor/lib/modules`, once from `/vendor_dlkm/lib/modules` — so the
"418" in the old summary was a double count).

Each name below was matched against every `obj-y` / `obj-m` / `*-objs` line in
the reference tree (`makedaylight/android_kernel_5.10_daylight_mt6789`,
`daylight/mt6789_t_13.0_daylight_dc_1`), read straight from the git tree so the
answer does not depend on what is checked out on disk.

| Class | Count | Meaning |
|---|---|---|
| exact build rule | **152** | a Makefile in the reference tree builds this exact module |
| related rule only | **24** | source family present, but this variant (usually a `_mt6789` / `_v6789` / `_v1` suffix) is built elsewhere |
| no trace | **29** | no source in the reference tree at all |
| generated | 4 | `modules.alias`, `.dep`, `.load`, `.softdep` — not modules |

So **~73 % of the vendor module source is already on disk** (152 of 209), and
another 11 % is a naming/variant gap rather than missing code.

## The 29 with no trace

Transsion's own additions — nothing public anywhere:

```
tran_fp.ko               tran_fre.ko
tran_mm_collect.ko       transsion_resmonitor.ko
transsion_tranlog.ko     pnpmgr.ko
shrink_slabd.ko          thd.ko
tnek.ko                  hiber.ko
look_around.ko
```

(`tran_health_sched.ko` and `tran_perf_util.ko` are in the "related" class —
only their naming differs.)

Hardware drivers for parts that are not in MTK's reference config:

```
cw8722.ko                   flashlight/IR driver
nfc_i2c.ko                  NFC
snd-soc-fs1599.ko           speaker amp
focaltech_ft3683g.ko        touch (related: focaltech present)
fmradio_drv_mt6631_6635.ko  FM radio
gps_drv_stp.ko  gps_pwr.ko  GPS
bt_drv_connac1x.ko          Bluetooth
wmt_drv.ko                  Wi-Fi/BT connectivity core
connadp.ko  connfem.ko      connectivity adapters
dev_gc.ko                   GPU memory
met_*.ko (4)                MTK event tracing, built by the vendor tree's own rules
mtk-lpm-dbg-*.ko (2)        low-power debug
mtk-ssc-dbg-v2.ko           sensor hub debug
```

## What this means for a rebuild

Nothing here blocks a kernel rebuild: these are all **out-of-tree modules that
live in vendor_boot / vendor_dlkm**, and they are prebuilt on the phone. As
long as the rebuilt `Image` keeps `CONFIG_MODVERSIONS` (it does) and the same
exported symbol layout, the stock `.ko` files keep loading. That is exactly
why the GKI split model was chosen.

The only modules that would need real work are the ones that link against
symbols we might drop from the monolith: `met_*`, `pnpmgr` and `tran_*` reach
into scheduler and thermal internals. If a rebuild ever fails to load a stock
`.ko` with "Unknown symbol", `dump/kallsyms` has every symbol the stock kernel
exports and `dump/probe.txt` records what the phone actually loaded, so the
missing dependency can be traced without vendor source.
