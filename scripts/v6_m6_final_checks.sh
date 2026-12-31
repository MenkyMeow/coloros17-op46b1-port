#!/usr/bin/env bash
set -euo pipefail
B=/mnt/build/cos17_prep
V6=$B/v6
IMG=$B/stage6_v6_out/images
W=$B/work/v6_gate
AV=/mnt/build/avium17
H=$AV/out/host/linux-x86/bin
AAPT2=$H/aapt2
IDMAP2=$H/idmap2
FAIL=0

ok() { echo "  [PASS] $1"; }
bad() { echo "  [FAIL] $1"; FAIL=1; }

sudo umount "$W/ms" "$W/mv" "$W/mo" 2>/dev/null || true
mkdir -p "$W/ms" "$W/mv" "$W/mo"
sudo mount -o loop,ro "$IMG/system.img" "$W/ms"
sudo mount -o loop,ro "$IMG/vendor_v6.img" "$W/mv"
sudo mount -o loop,ro "$IMG/odm_v6.img" "$W/mo"
trap 'sudo umount "$W/ms" "$W/mv" "$W/mo" 2>/dev/null || true; rm -rf /tmp/m6_fc_idmap' EXIT
mkdir -p /tmp/m6_fc_idmap

echo "=== V6-M6-RC Static Verification on Loop-Mounted Final Images ==="

# --- Track A ---
LIBIMS_SRC=$(md5sum "$AV/vendor/oppo/OP46B1/proprietary/system_ext/lib64/libimsmedia_jni.so" | awk '{print $1}')
LIBIMS_IMG=$(md5sum "$W/ms/system_ext/lib64/libimsmedia_jni.so" | awk '{print $1}')
[ "$LIBIMS_SRC" = "$LIBIMS_IMG" ] && ok "A1 libimsmedia_jni.so matches Avium17 ($LIBIMS_IMG)" || bad "A1 libimsmedia_jni.so mismatch"

PM_IMG=$(md5sum "$W/ms/my_stock/priv-app/PhoneManager/PhoneManager.apk" | awk '{print $1}')
[ "$PM_IMG" = "80ba2979f60a6c07db1a548107256a91" ] && ok "A2/A3 PhoneManager.apk unmodified donor ($PM_IMG)" || bad "A2/A3 PhoneManager.apk MD5 mismatch: $PM_IMG"

[ ! -e "$W/ms/my_product/etc/super_computing_config.json" ] && ok "A3 super_computing_config.json removed" || bad "A3 super_computing_config.json still exists"

# --- Track B ---
FP_CNT=$(ls -1 "$W/ms/my_product/overlay/"SystemUIFingerprintRes_17_0_New_*.apk 2>/dev/null | wc -l || true)
[ "$FP_CNT" -eq 22 ] && ok "B1b 22 ColorOS 17 fingerprint overlays present" || bad "B1b expected 22 fingerprint overlays, got $FP_CNT"

grep -q "^persist.vendor.fingerprint.optical.iconnumber=1$" "$W/ms/my_product/build.prop" && ok "B1 iconnumber=1 in my_product/build.prop" || bad "B1 iconnumber!=1 in my_product/build.prop"
grep -q "^persist.vendor.fingerprint.optical.iconnumber=1$" "$W/ms/my_manifest/build.prop" && ok "B1 iconnumber=1 in my_manifest/build.prop" || bad "B1 iconnumber!=1 in my_manifest/build.prop"

"$IDMAP2" create --target-apk-path "$W/ms/system_ext/priv-app/SystemUI/SystemUI.apk" \
  --overlay-apk-path "$W/ms/product/overlay/Op46b1SystemUIOverlay.apk" \
  --idmap-path /tmp/m6_fc_idmap/sysui.idmap --policy system >/dev/null
IDMAP_S=$("$IDMAP2" dump --idmap-path /tmp/m6_fc_idmap/sysui.idmap)
echo "$IDMAP_S" | grep -q "rounded_corner_top" && echo "$IDMAP_S" | grep -q "rounded_corner_bottom" && echo "$IDMAP_S" | grep -q "config_cameraGesturePackage" && ok "B2 Op46b1SystemUIOverlay maps transparent corners + Aperture strings" || bad "B2 Op46b1SystemUIOverlay mapping incomplete"

# --- Track C ---
QC2_SRC=$(md5sum "$V6/out_m6/lib/libqcodec2_v4l2codec.so" | awk '{print $1}')
QC2_IMG=$(md5sum "$W/mv/lib/libqcodec2_v4l2codec.so" | awk '{print $1}')
[ "$QC2_SRC" = "$QC2_IMG" ] && ok "C libqcodec2_v4l2codec.so matches patched build ($QC2_IMG)" || bad "C libqcodec2_v4l2codec.so mismatch"

M64_SRC=$(md5sum "$V6/out/lib64/libgrallocutils.so" | awk '{print $1}')
M64_IMG=$(md5sum "$W/mv/lib64/libgrallocutils.so" | awk '{print $1}')
[ "$M64_SRC" = "$M64_IMG" ] && ok "C lib64/libgrallocutils.so matches patched build" || bad "C lib64/libgrallocutils.so mismatch"

M32_SRC=$(md5sum "$V6/out/lib/libgrallocutils.so" | awk '{print $1}')
M32_IMG=$(md5sum "$W/mv/lib/libgrallocutils.so" | awk '{print $1}')
[ "$M32_SRC" = "$M32_IMG" ] && ok "C lib/libgrallocutils.so matches patched build" || bad "C lib/libgrallocutils.so mismatch"

sudo grep -q "^vendor.display.disable_rotator_ubwc=1$" "$W/mv/build.prop" && ok "C vendor.display.disable_rotator_ubwc=1" || bad "C disable_rotator_ubwc!=1"
sudo grep -q "^vendor.gralloc.disable_ubwc=0$" "$W/mv/build.prop" && ok "C vendor.gralloc.disable_ubwc=0 (UI UBWC ON)" || bad "C gralloc.disable_ubwc!=0"
sudo grep -q "^ro.surface_flinger.has_wide_color_display=false$" "$W/mv/build.prop" && ok "C has_wide_color_display=false" || bad "C has_wide_color_display!=false"
sudo grep -q "^ro.surface_flinger.use_color_management=false$" "$W/mv/build.prop" && ok "C use_color_management=false" || bad "C use_color_management!=false"

# --- Track D ---
sudo grep -q "^ro.oplus.image.system_ext.brand=oppo$" "$W/ms/system_ext/etc/build.prop" && ok "D1 system_ext.brand=oppo" || bad "D1 system_ext.brand!=oppo"
OP_HITS=$(sudo grep -niE "OnePlus|OP5D0DL1" "$W/ms/my_manifest/build.prop" "$W/ms/my_stock/build.prop" 2>/dev/null | wc -l || true)
[ "$OP_HITS" -eq 0 ] && ok "D1 zero OnePlus/OP5D0DL1 in my_manifest & my_stock build.prop" || bad "D1 still has $OP_HITS OnePlus/OP5D0DL1 hits"

SKU_HITS=$(sudo grep -rnE "^ro\.oplus\.(ram|rom)\.size=" "$W/ms/system/build.prop" "$W/ms/system_ext/etc/build.prop" "$W/ms/product/etc/build.prop" "$W/ms/my_manifest/build.prop" "$W/ms/my_product/build.prop" "$W/ms/my_stock/build.prop" "$W/mv/build.prop" 2>/dev/null | wc -l || true)
[ "$SKU_HITS" -eq 0 ] && ok "D1 zero hardcoded ro.oplus.ram/rom.size (dynamic SKU)" || bad "D1 hardcoded ram/rom size found: $SKU_HITS"

[ -f "$W/ms/system_ext/etc/sysconfig/op46b1_component_overrides.xml" ] && ok "D3 op46b1_component_overrides.xml present" || bad "D3 op46b1_component_overrides.xml missing"
[ -s "$W/ms/system_ext/app/OTA/OTA.apk" ] && ok "D2 OTA.apk present (About Phone ColorOS 17 logo)" || bad "D2 OTA.apk missing"
python3 -c 'import xml.etree.ElementTree as ET; r=ET.parse("'"$W"'/ms/system_ext/etc/sysconfig/op46b1_component_overrides.xml").getroot(); pkgs={c.attrib.get("package"): [x.attrib.get("class","") for x in c] for c in r.findall("component-override")}; assert any("KeyguardPreventModeSettingActivity" in x for x in pkgs.get("com.android.systemui",[])); assert len(pkgs.get("com.oplus.ota",[])) > 0' && ok "D2/D3 component-overrides valid XML (SystemUI + com.oplus.ota)" || bad "D2/D3 component-overrides XML check failed"

F5G_HITS=$(grep -rnE "support_5g|smart5g_sa_enabled|smart5g_Low_Power_control|smart5g_speed_control|smart5g_game_latency_check|light_smart5g_enabled|icon_nrad_5ga|after_sale_notice|official_warranty_url" \
  "$W/ms/my_product/etc/extension" "$W/ms/my_region/etc/extension" "$W/ms/my_stock/etc/extension" 2>/dev/null | wc -l || true)
[ "$F5G_HITS" -eq 0 ] && ok "D4 zero 5G/AfterSale/Warranty XML features" || bad "D4 still has $F5G_HITS 5G/AfterSale/Warranty hits"

# --- Core V6 Red-Lines ---
[ ! -e "$W/ms/system_ext/op46b1_port/service.sh" ] && ok "service.sh abolished" || bad "service.sh still exists"
[ ! -e "$W/ms/system_ext/op46b1_port/early.sh" ] && ok "early.sh abolished" || bad "early.sh still exists"
[ ! -e "$W/ms/my_product/app/OplusCamera" ] && ok "OplusCamera removed" || bad "OplusCamera still exists"
[ -f "$W/ms/product/app/Aperture/Aperture.apk" ] && ok "Aperture present" || bad "Aperture missing"
[ -f "$W/ms/my_stock/priv-app/KeKeMarket/KeKeMarket.apk" ] && ok "KeKeMarket preserved" || bad "KeKeMarket missing"

HWC_MD5=$(md5sum "$W/mv/bin/hw/vendor.qti.hardware.display.composer-service" | awk '{print $1}')
[ "$HWC_MD5" = "f2c9a2bcafb2405dcca3508da7453a44" ] && ok "HWC Composer MD5=$HWC_MD5" || bad "HWC Composer MD5 mismatch: $HWC_MD5"

sudo grep -q "^vendor.usb.use_gadget_hal=1$" "$W/mv/build.prop" && ok "vendor.usb.use_gadget_hal=1" || bad "gadget_hal!=1"
sudo grep -q "^debug.hwui.renderer=skiavk$" "$W/mv/build.prop" && ok "debug.hwui.renderer=skiavk" || bad "skiavk missing"
grep -q "^persist.sys.oplus.anim_level=3$" "$W/ms/my_product/build.prop" && ok "anim_level=3" || bad "anim_level!=3"
grep -q "^ro.oplus.gaussianlevel=3$" "$W/ms/my_product/build.prop" && ok "gaussianlevel=3" || bad "gaussianlevel!=3"
grep -q "com.android.launcher.light_animator" "$W/ms/my_product/etc/extension/com.oplus.app-features.xml" && ok "light_animator preserved" || bad "light_animator missing"
grep -q "^ro.sf.lcd_density=480$" "$W/ms/my_product/build.prop" && ok "DPI=480" || bad "DPI!=480"
sudo grep -q "^ro.vulkan.layers.oem=$" "$W/ms/product/etc/build.prop" && ok "ro.vulkan.layers.oem empty" || bad "ro.vulkan.layers.oem not empty"
sudo grep -q "^ro.adb.secure=0$" "$W/ms/system/build.prop" "$W/ms/product/etc/build.prop" 2>/dev/null && ok "RC debug ADB ro.adb.secure=0" || bad "ro.adb.secure!=0"
sudo grep -q "^ro.debuggable=1$" "$W/ms/system/build.prop" "$W/ms/product/etc/build.prop" 2>/dev/null && ok "RC debug ADB ro.debuggable=1" || bad "ro.debuggable!=1"

RING_CNT=$(ls -1 "$W/ms/my_stock/media/audio/ringtones/"*.ogg 2>/dev/null | wc -l || true)
[ "$RING_CNT" -gt 0 ] && ok "Ringtones present ($RING_CNT ogg files)" || bad "Ringtones missing"

# boot_m5.img & vbmeta_m5.img SHA-256 unchanged
BOOT_SHA=$(sha256sum "$IMG/boot_m5.img" | awk '{print $1}')
VBM_SHA=$(sha256sum "$IMG/vbmeta_m5.img" | awk '{print $1}')
[ "$BOOT_SHA" = "83ba3d1550b91221844df89ce7e3837701f7d50c30782fca92f61f0feb098b63" ] && ok "boot_m5.img SHA-256 unchanged" || bad "boot_m5.img SHA-256 changed: $BOOT_SHA"
[ "$VBM_SHA" = "29dc0228d54ea3ada404511338005995e76b2bd5216fe8ad948199fd8d66396c" ] && ok "vbmeta_m5.img SHA-256 unchanged" || bad "vbmeta_m5.img SHA-256 changed: $VBM_SHA"

# Keep components
for kp in \
  "$W/ms/system_ext/app/Athena/Athena.apk" \
  "$W/ms/system_ext/priv-app/CarrierConfig/CarrierConfig.apk" \
  "$W/ms/system_ext/priv-app/ims/ims.apk" \
  "$W/ms/system_ext/app/Stk/Stk.apk" \
  "$W/ms/product/overlay/DisplayCutoutEmulationWaterfall"; do
  [ -e "$kp" ] && ok "KEEP_OK ${kp#$W/}" || bad "KEEP_MISSING ${kp#$W/}"
done

# Zero tracker packages
for kw in com.mobiletools.systemhelper com.coloros.regservice com.oppo.ctautoregist com.redteamobile.roaming; do
  HITS=$(grep -rn "$kw" "$W/ms/system/etc/permissions" "$W/ms/system_ext/etc/permissions" "$W/ms/product/etc/permissions" "$W/ms/my_stock/etc/permissions" "$W/ms/my_region/etc/startup" 2>/dev/null | wc -l || true)
  [ "$HITS" -eq 0 ] && ok "pruned $kw" || bad "$kw still has $HITS hits"
done

# Gate 6
sudo python3 "$V6/p12_scripts/check_perm_defs_gate.py" "$W/ms" "$W/mv" "$W/mo" && ok "Gate 6 PERM_DEFS_GATE_PASS" || bad "Gate 6 PERM_DEFS_GATE_FAIL"

echo "=== M6_STATIC_CHECKS_FAIL=$FAIL ==="
exit "$FAIL"
