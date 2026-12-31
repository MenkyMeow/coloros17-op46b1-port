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
echo "=== REDLINE PROPS ==="
sudo grep -q "^vendor.usb.use_gadget_hal=1$" "$V/build.prop" && echo "PASS gadget_hal=1" || { echo "FAIL gadget_hal"; exit 1; }
sudo grep -q "^ro.adb.secure=0$" "$S/system/build.prop" && sudo grep -q "^ro.debuggable=1$" "$S/system/build.prop" && echo "PASS debug_adb" || { echo "FAIL debug_adb"; exit 1; }
sudo grep -q "^debug.hwui.renderer=skiavk$" "$V/build.prop" && echo "PASS skiavk" || { echo "FAIL skiavk"; exit 1; }
sudo grep -q "^persist.sys.oplus.anim_level=3$" "$S/my_product/build.prop" && echo "PASS anim_level=3" || { echo "FAIL anim_level"; exit 1; }
sudo grep -q "^debug.systemui.gaussblur_level=3$" "$S/my_product/build.prop" && echo "PASS gaussblur_level=3" || { echo "FAIL gaussblur_level"; exit 1; }
sudo grep -q "^ro.sf.lcd_density=480$" "$S/my_product/build.prop" && echo "PASS dpi=480" || { echo "FAIL dpi"; exit 1; }
sudo grep -q "^ro.oplus.market.name=OPPO Reno$" "$S/my_product/build.prop" && echo "PASS market_name" || { echo "FAIL market_name"; exit 1; }
sudo grep -q "^ro.product.system_ext.model=PCAM00$" "$S/system_ext/etc/build.prop" && echo "PASS system_ext_model" || { echo "FAIL system_ext_model"; exit 1; }
! sudo grep -q "libVkLayerColorX" "$S/product/etc/build.prop" && echo "PASS no_ColorX_vk" || { echo "FAIL ColorX_vk"; exit 1; }
! sudo grep -q "traced.relay_producer_port" "$S/product/etc/build.prop" && echo "PASS no_traced_vsock" || { echo "FAIL traced_vsock"; exit 1; }
! sudo grep -q "light_animator" "$S/my_product/etc/extension/com.oplus.app-features.xml" && echo "PASS no_light_animator" || { echo "FAIL light_animator"; exit 1; }
! sudo grep -rq "^ro.config.low_ram=true" "$S/system/build.prop" "$S/my_product/build.prop" "$S/product/etc/build.prop" 2>/dev/null && echo "PASS no_low_ram" || { echo "FAIL low_ram"; exit 1; }
echo "=== M3 NEW MEDIA & HARDWARE CHECKS ==="
grep -q "<MediaCodecs>" "$V/etc/media_codecs.xml" && grep -q "media_codecs_c2.xml" "$V/etc/media_codecs.xml" && grep -q "media_codecs_dolby_audio.xml" "$V/etc/media_codecs.xml" && echo "PASS media_codecs.xml" || { echo "FAIL media_codecs.xml"; exit 1; }
grep -q "<MediaCodecs>" "$V/etc/media_codecs_performance.xml" && grep -q "media_codecs_performance_c2.xml" "$V/etc/media_codecs_performance.xml" && echo "PASS media_codecs_performance.xml" || { echo "FAIL media_codecs_performance.xml"; exit 1; }
! grep -q " -dd" "$V/etc/init/android.hardware.wifi.supplicant-service.rc" && echo "PASS wpa_no_dd" || { echo "FAIL wpa_dd"; exit 1; }
echo "=== PRESERVED & M3 COMPONENTS ==="
for p in \
  system_ext/app/Athena/Athena.apk \
  my_stock/app/MCS/MCS.apk \
  my_stock/app/PhoneManagerLite/PhoneManagerLite.apk \
  my_stock/app/TasWallet/TasWallet.apk \
  my_stock/priv-app/HeyTapSpeechAssist/HeyTapSpeechAssist.apk \
  system_ext/app/Stk/Stk.apk \
  system_ext/priv-app/CarrierConfig/CarrierConfig.apk \
  product/overlay/DisplayCutoutEmulationWaterfall/DisplayCutoutEmulationWaterfallOverlay.apk \
  my_product/overlay/Op46b1DisplayRRO.apk \
  system_ext/priv-app/Op46b1VpnHotspot/Op46b1VpnHotspot.apk \
  system_ext/op46b1_port/vpnhotspot.sh \
  system_ext/op46b1_port/halshims.jar \
  system_ext/priv-app/Op46b1MotorHelper/Op46b1MotorHelper.apk \
  product/etc/init/zz_op46b1_port.rc \
  product/etc/init/zz_op46b1_tune.rc; do
  [ -e "$S/$p" ] && echo "KEEP_OK $p" || { echo "KEEP_MISSING $p"; exit 1; }
done
echo "=== AVB CHECK ==="
HB=/mnt/build/avium17/out/host/linux-x86/bin
BD=$("$HB/avbtool" info_image --image "$IMG/boot_v6.img" | awk "/^ *Digest:/{print \$2; exit}")
VD=$("$HB/avbtool" info_image --image "$IMG/vbmeta_v6.img" | awk "/Partition Name: *boot/{f=1} f&&/Digest:/{print \$2; exit}")
echo "boot_digest=$BD vbmeta_boot_digest=$VD"
[ "$BD" = "$VD" ] && echo "PASS AVB_MATCH" || { echo "FAIL AVB"; exit 1; }
echo "=== switch_to_v6_final.sh syntax check ==="
bash -n "$B/v6/switch_to_v6_final.sh" && echo "PASS switch_to_v6_final.sh syntax"
echo "V6_M3_FINAL_CHECKS_DONE"
