#!/usr/bin/env bash
set -euo pipefail
B=/mnt/build/cos17_prep; IMG=$B/stage6_v6_out/images; S=$B/v6/sys_root; V=$B/v6/ven_root
AV=/mnt/build/avium17
echo "=== SIZE GATE ==="
for pair in "system.img:5050000000" "vendor_v6.img:1996488704" "odm_v6.img:268435456" "boot_v6.img:67108864" "vbmeta_v6.img:65536"; do
  f=${pair%%:*}; lim=${pair##*:}; sz=$(stat -c %s "$IMG/$f")
  if [ "$sz" -le "$lim" ]; then echo "PASS $f $sz <= $lim"; else echo "FAIL $f $sz > $lim"; exit 1; fi
done
echo "=== HWC COMPOSER MD5 ==="
md5sum "$V/bin/hw/vendor.qti.hardware.display.composer-service" | tee /tmp/hwc.md5
grep -q "^f2c9a2bcafb2405dcca3508da7453a44 " /tmp/hwc.md5 && echo "PASS HWC_MD5" || { echo "FAIL HWC_MD5"; exit 1; }
echo "=== M4 REDLINE & FEATURE PROPS ==="
sudo grep -q "^vendor.usb.use_gadget_hal=1$" "$V/build.prop" && echo "PASS gadget_hal=1" || { echo "FAIL gadget_hal"; exit 1; }
sudo grep -q "^vendor.gralloc.disable_ubwc=1$" "$V/build.prop" && echo "PASS disable_ubwc=1" || { echo "FAIL disable_ubwc"; exit 1; }
sudo grep -q "^ro.surface_flinger.has_wide_color_display=true$" "$V/build.prop" && echo "PASS wide_color=true" || { echo "FAIL wide_color"; exit 1; }
sudo grep -q "^ro.surface_flinger.use_color_management=true$" "$V/build.prop" && echo "PASS color_mgmt=true" || { echo "FAIL color_mgmt"; exit 1; }
sudo grep -q "^ro.surface_flinger.has_HDR_display=false$" "$V/build.prop" && echo "PASS hdr_display=false" || { echo "FAIL hdr_display"; exit 1; }
sudo grep -q "^debug.hwui.renderer=skiavk$" "$V/build.prop" && echo "PASS skiavk" || { echo "FAIL skiavk"; exit 1; }
sudo grep -q "^ro.adb.secure=0$" "$S/system/build.prop" && sudo grep -q "^ro.debuggable=1$" "$S/system/build.prop" && echo "PASS debug_adb" || { echo "FAIL debug_adb"; exit 1; }
sudo grep -q "^persist.sys.oplus.anim_level=3$" "$S/my_product/build.prop" && echo "PASS anim_level=3" || { echo "FAIL anim_level"; exit 1; }
sudo grep -q "^debug.systemui.gaussblur_level=3$" "$S/my_product/build.prop" && echo "PASS gaussblur_level=3" || { echo "FAIL gaussblur_level"; exit 1; }
sudo grep -q "^ro.sf.lcd_density=480$" "$S/my_product/build.prop" && echo "PASS dpi=480" || { echo "FAIL dpi"; exit 1; }
sudo grep -q "^ro.oplus.display.screenhole.positon=0,0:0,0$" "$S/my_product/build.prop" && echo "PASS screenhole_cleared" || { echo "FAIL screenhole"; exit 1; }
! sudo grep -q "^ro.oplus.display.colormode.vivid=" "$S/my_product/build.prop" && echo "PASS no_vivid_102" || { echo "FAIL vivid_102"; exit 1; }
! sudo grep -q "libVkLayerColorX" "$S/product/etc/build.prop" && echo "PASS no_ColorX_vk" || { echo "FAIL ColorX_vk"; exit 1; }
! sudo grep -q "traced.relay_producer_port" "$S/product/etc/build.prop" && echo "PASS no_traced_vsock" || { echo "FAIL traced_vsock"; exit 1; }
sudo grep -q "com.android.launcher.light_animator" "$S/my_product/etc/extension/com.oplus.app-features.xml" && echo "PASS light_animator_restored" || { echo "FAIL light_animator"; exit 1; }
sudo grep -q "feature_is_support_feiniu_nas" "$S/my_product/etc/extension/com.oplus.app-features.xml" && echo "PASS feiniu_nas_feature" || { echo "FAIL feiniu_nas"; exit 1; }
! sudo grep -q "oplus.software.display.resolution_switch_support" "$S/my_product/etc/permissions/oplus.product.display_features.xml" && echo "PASS no_fake_resolution_switch" || { echo "FAIL resolution_switch"; exit 1; }
! sudo grep -q "oplus.software.display.sharpness_switch" "$S/my_product/etc/permissions/oplus.product.display_features.xml" && echo "PASS no_fake_sharpness" || { echo "FAIL sharpness"; exit 1; }
! sudo grep -q "oplus.software.wlan.dual_sta" "$S/my_product/etc/permissions/com.oplus.product.connectivity.common.features.xml" && echo "PASS no_dual_sta" || { echo "FAIL dual_sta"; exit 1; }
! sudo grep -q "com.redteamobile.roaming" "$S/my_product/etc/launcher/default_workspace.xml" && echo "PASS no_roaming_workspace" || { echo "FAIL roaming_workspace"; exit 1; }
grep -q "ChargeAlertService" "$S/system_ext/op46b1_port/service.sh" && echo "PASS charge_alert_disabled" || { echo "FAIL charge_alert"; exit 1; }
[ ! -e "$S/my_product/overlay/Op46b1DisplayRRO.apk" ] && echo "PASS bad_DisplayRRO_removed" || { echo "FAIL DisplayRRO_still_exists"; exit 1; }
"$AV/out/host/linux-x86/bin/aapt2" dump resources "$S/product/overlay/Op46b1FrameworkOverlay.apk" | grep -q "config_useDevInputEventForAudioJack" && echo "PASS fwov_audio_jack" || { echo "FAIL fwov_audio_jack"; exit 1; }
echo "=== MEDIA CODECS CHECKS ==="
grep -q "<MediaCodecs>" "$V/etc/media_codecs.xml" && grep -q "media_codecs_c2.xml" "$V/etc/media_codecs.xml" && ! grep -q "media_codecs_dolby_audio.xml" "$V/etc/media_codecs.xml" && echo "PASS media_codecs_no_dup_dolby" || { echo "FAIL media_codecs.xml"; exit 1; }
[ "$(grep -c "<MediaCodecs>" "$V/etc/media_codecs_performance.xml")" -eq 1 ] && echo "PASS media_codecs_perf_single_root" || { echo "FAIL media_codecs_performance.xml"; exit 1; }
! grep -q " -dd" "$V/etc/init/android.hardware.wifi.supplicant-service.rc" && echo "PASS wpa_no_dd" || { echo "FAIL wpa_dd"; exit 1; }
echo "=== PRESERVED & M4 COMPONENTS ==="
for p in \
  system_ext/app/Athena/Athena.apk \
  my_stock/app/MCS/MCS.apk \
  my_stock/priv-app/KeKeMarket/KeKeMarket.apk \
  my_stock/app/PhoneManagerLite/PhoneManagerLite.apk \
  my_stock/app/TasWallet/TasWallet.apk \
  my_stock/priv-app/HeyTapSpeechAssist/HeyTapSpeechAssist.apk \
  system_ext/app/Stk/Stk.apk \
  system_ext/priv-app/CarrierConfig/CarrierConfig.apk \
  product/overlay/DisplayCutoutEmulationWaterfall/DisplayCutoutEmulationWaterfallOverlay.apk \
  product/overlay/Op46b1FrameworkOverlay.apk \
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
echo "V6_M4_FINAL_CHECKS_DONE"
