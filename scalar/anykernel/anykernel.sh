### AnyKernel3 KM6 kernel-only boot updater
## Scalar NeZha source 1c3011b3ef59 + KM6 zswap patches

### AnyKernel setup
properties() { '
kernel.string=KM6 Scalar NeZha 5.10.275 + zswap
do.devicecheck=1
do.modules=0
do.systemless=0
do.cleanup=1
do.cleanuponabort=0
device.name1=KM6
device.name2=km6
supported.versions=
supported.patchlevels=
supported.vendorpatchlevels=
'; } # end properties

### AnyKernel install
## Do not unpack or modify the target ramdisk. Only replace the boot kernel.
## IS_SLOT_DEVICE=1 selects the active boot_a or boot_b partition.
## No vendor_boot, dtbo, or vbmeta partition is selected or flashed.
BLOCK=/dev/block/by-name/boot;
IS_SLOT_DEVICE=1;
RAMDISK_COMPRESSION=auto;
PATCH_VBMETA_FLAG=0;
NO_VBMETA_PARTITION_PATCH=1;
NO_MAGISK_CHECK=1;

# import functions/variables and setup patching
. tools/ak3-core.sh;

# split_boot retains the existing ramdisk; flash_boot writes only the active boot slot.
split_boot;
flash_boot;
