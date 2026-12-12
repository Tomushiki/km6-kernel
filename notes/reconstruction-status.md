# How complete is the reconstructed board tree?

Two trees were compared node by node:

- **recovered** — `dts/recovered/km6.dts`, decompiled from the phone's own DTB
  (895 nodes). This is ground truth.
- **rebuilt** — public `mt6789.dts` + `dts/km6-board.dtsi`, compiled with cpp
  and dtc (808 nodes). This is what we can produce from source today.

Tools: `scripts/zonecmp.py` (thermal zones), `scripts/dtbdiff.py` (node paths).

## Thermal: exact

All **19** thermal zones the SoC provides are byte-identical between the public
DTS and the phone's DTB — same sensor index, same polling delays, same trips,
same thresholds. The board adds exactly **5** zones, all of them plain NTCs
with no trips:

| zone | sensor | polling |
|---|---|---|
| `ap_ntc` | `tboard_thermistor1` (auxadc 0) | 0 |
| `ltepa_ntc` | `tboard_thermistor2` (auxadc 1) | 0 |
| `tusb_ntc` | `thermal-ntc6` (auxadc 6) | 0 |
| `camera_main` | `camera_main@0x10` on i2c2 | 1000 ms |
| `camera_sub` | `camera_sub@0x10` on i2c4 | 1000 ms |

`dts/km6-board.dtsi` adds the missing `thermal-ntc6` node (same 166-point
lookup table as ntc1/ntc2 — verified identical) and the five zones. The result
compiles to a DTB whose `thermal-zones` list matches the phone's exactly, 24
of 24.

## Everything else: 97 nodes still missing

The node-path diff says the rebuilt tree is missing 97 nodes. They fall into
three buckets.

### 1. Board peripherals whose driver source is public

Reconstructable, just not written yet:

```
rt5133@18 + 9 regulators     i2c7 PMIC/GPIO expander      (driver present)
mtk_chr / mtk_chrdet         charger detection            (in pwrap/mt6366)
msdc1_ins                    SD-card insert               (cust mt6789_msdc)
mmc0/mmc1 pinctrl (17 nodes) SD/eMMC pins                 (cust_mt6789_msdc.dtsi)
camera pins (cam0/cam1)      eMMC + camera pinmux         (cust_mt6789_camera.dtsi)
bus_tracer@d040000           bus tracer                   (driver present)
smi-test -> smi_test         name difference only         (SoC DTS typo)
extcon_usb                   path differs (/soc vs /)      (cosmetic)
cpu-map cluster1/core2, cluster2/core0-1  unused cores in a shared map
```

### 2. Transsion's ODM layer — no public source anywhere

This is where the device stops being an MT6789 reference board. All of these
exist only on the phone and only in the recovered DTB (and in `dtbo0.dts`,
which is the overlay the bootloader applies):

```
/odm                              ODM regulators + gpio map
    cam0rst_gpio18, cam0vcamio_gpio54
    cam1rst_gpio16, cam1vcamd_gpio12
    cam2vcama_gpio46, flashlight_gpio158
    flashlights_cw8722, rt5133-gpio1..3, rt5133_eint
/soc/odm                          same tree, applied at SoC level
/soc/trangpio                     Transsion GPIO controller
/soc/tran_sensor_cust             sensor calibration node
/soc/i2c@1101a000/tran_ldo@28     Transsion LDOs (16/26/36/46)
/soc/i2c@1101a000/gate_ic@11      gated load switch
/soc/i2c@1101a000/strobe_main@63  flash strobe
/soc/mtk_leds, /hall_1            LED + hall sensor
/thermal_space, /transsion-cooler thermal policy glue
/tc30                             Transsion thermal controller
/soc/mtee_svp                      TEE secure video
```

### 3. Deliberately out of scope

`/__symbols__` only appears when a DTB is built with `-@`; the vendor build
does not emit it either.

## What this means

**None of the missing nodes matter for a kernel rebuild.** The DTB the phone
boots with lives in `boot_a.img` / `dtbo_a.img`, which we already have
(`dump/`) and can repack untouched. Only the monolith `Image` gets replaced.
The board layer here exists so the tree is documented and so a vendor-DT
rebuild is possible later — and it is complete for the part that affects
thermal policy, which is the part that matters for CoreGovernor.

If a full vendor-DT rebuild ever becomes the goal, the remaining work is
mechanical: copy the missing nodes out of `dts/recovered/km6.dts` and replace
the numeric phandles with the labels they point at. `dtbo0.dts` already holds
the overlay half (touch, fingerprint, panels, NFC, charging, USB-C, SIM,
water detection) exactly as the bootloader applies it.
