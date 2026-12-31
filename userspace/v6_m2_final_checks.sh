#!/usr/bin/env bash
set -euo pipefail
B=/mnt/build/cos17_prep; IMG=$B/stage6_v6_out/images; S=$B/v6/sys_root; V=$B/v6/ven_root
echo "=== SIZE GATE ==="
for pair in "system.img:5050000000" "vendor_v6.img:1996488704" "odm_v6.img:268435456" "boot_v6.img:67108864" "vbmeta_v6.img:65536"; do
  f=${pair%%:*}; lim=${pair##*:}; sz=$(stat -c %s "$IMG/$f")
  if [ "$sz" -le "$lim" ]; then echo "PASS $f $sz <= $lim"; else echo "FAIL $f $sz > $lim"; exit 1; fi
done
echo "=== HWC COMPOSER MD5 ==="
md5sum "$V/bin/hw/vendor.qti.hardware.display.composer-service" | tee /tmp/hwc.md5
grep -q "^f2c9a2bcafb2405dcca3508da7453a44 " /tmp/hwc.md5 && echo "PASS HWC_MD5" || { echo "FAIL HWC_MD5"; exit 1; }
echo "=== vendor.usb.use_gadget_hal=1 ==="
sudo grep -q "^vendor.usb.use_gadget_hal=1$" "$V/build.prop" && echo "PASS gadget_hal=1" || { echo "FAIL gadget_hal"; exit 1; }
echo "=== debug ADB (RC build) ==="
sudo grep -q "^ro.adb.secure=0$" "$S/system/build.prop" && sudo grep -q "^ro.debuggable=1$" "$S/system/build.prop" && echo "PASS debug_adb" || { echo "FAIL debug_adb"; exit 1; }
echo "=== skiavk ==="
sudo grep -q "^debug.hwui.renderer=skiavk$" "$V/build.prop" && echo "PASS skiavk" || { echo "FAIL skiavk"; exit 1; }
echo "=== forbidden low_ram ==="
! sudo grep -rq "^ro.config.low_ram=true" "$S/system/build.prop" "$S/my_product/build.prop" "$S/product/build.prop" 2>/dev/null && echo "PASS no_low_ram" || { echo "FAIL low_ram"; exit 1; }
echo "=== preserved redline components ==="
for p in system_ext/app/Athena/Athena.apk system_ext/app/Stk/Stk.apk system_ext/priv-app/CarrierConfig/CarrierConfig.apk product/overlay/DisplayCutoutEmulationWaterfall/DisplayCutoutEmulationWaterfallOverlay.apk system_ext/op46b1_port/halshims.jar system_ext/priv-app/Op46b1MotorHelper/Op46b1MotorHelper.apk product/etc/init/zz_op46b1_port.rc product/etc/init/zz_op46b1_tune.rc; do
  [ -e "$S/$p" ] && echo "KEEP_OK $p" || { echo "KEEP_MISSING $p"; exit 1; }
done
echo "=== AVB check ==="
HB=/mnt/build/avium17/out/host/linux-x86/bin
BD=$("$HB/avbtool" info_image --image "$IMG/boot_v6.img" | awk "/^ *Digest:/{print \$2; exit}")
VD=$("$HB/avbtool" info_image --image "$IMG/vbmeta_v6.img" | awk "/Partition Name: *boot/{f=1} f&&/Digest:/{print \$2; exit}")
echo "boot_digest=$BD vbmeta_boot_digest=$VD"
[ "$BD" = "$VD" ] && echo "PASS AVB_MATCH" || { echo "FAIL AVB"; exit 1; }
echo "V6_M2_FINAL_CHECKS_DONE"
