#!/usr/bin/env bash
set -euo pipefail
B=/mnt/build/cos17_prep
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
trap 'sudo umount "$W/ms" "$W/mv" "$W/mo" 2>/dev/null || true; rm -rf /tmp/m5_fc_idmap' EXIT

echo "=== V6-M5 Static Verification on Loop-Mounted Final Images ==="

# 1. service.sh & early.sh abolished + init.op46b1_port.rc native
[ ! -e "$W/ms/system_ext/op46b1_port/service.sh" ] && ok "service.sh abolished" || bad "service.sh still exists"
[ ! -e "$W/ms/system_ext/op46b1_port/early.sh" ] && ok "early.sh abolished" || bad "early.sh still exists"
grep -q "chown system system /sys/kernel/oplus_display/hbm" "$W/ms/system_ext/etc/init/init.op46b1_port.rc" && ok "oplus_display chown in init.rc" || bad "missing oplus_display chown"
grep -q "chmod 0666 /sys/kernel/oplus_display/dimlayer_bl_en" "$W/ms/system_ext/etc/init/init.op46b1_port.rc" && ok "oplus_display chmod 0666 in init.rc" || bad "missing oplus_display chmod"
grep -q "download_mode 0" "$W/ms/system_ext/etc/init/init.op46b1_port.rc" && ok "download_mode 0 in init.rc" || bad "missing download_mode 0"
BOOTC_CHOWN=$(grep -A 15 "^on property:sys.boot_completed=1" "$W/ms/system_ext/etc/init/init.op46b1_port.rc" | grep -c "oplus_display/hbm" || true)
[ "$BOOTC_CHOWN" -ge 2 ] && ok "oplus_display perms repeated on boot_completed" || bad "oplus_display perms missing on boot_completed"

# 2. CneApp, OplusCamera, CloudAccService, OTA removed; Aperture bound
[ ! -e "$W/mv/app/CneApp" ] && ok "CneApp removed" || bad "CneApp still exists"
[ ! -e "$W/ms/my_product/app/OplusCamera" ] && ok "OplusCamera removed" || bad "OplusCamera still exists"
[ -f "$W/ms/product/app/Aperture/Aperture.apk" ] && ok "Aperture present" || bad "Aperture missing"
grep -q "org.lineageos.aperture.CameraLauncher" "$W/ms/my_product/etc/launcher/default_workspace.xml" && ok "default_workspace bound to Aperture" || bad "default_workspace not bound to Aperture"
grep -q "org.lineageos.aperture" "$W/ms/product/etc/permissions/sys_input_gesture_package_list.xml" && ok "input gesture bound to Aperture" || bad "input gesture not bound to Aperture"
[ ! -e "$W/ms/system_ext/app/CloudAccService" ] && ok "CloudAccService removed" || bad "CloudAccService still exists"
[ ! -e "$W/ms/system_ext/app/OTA" ] && ok "OTA removed" || bad "OTA still exists"
[ ! -e "$W/ms/my_product/etc/sys_resolution_switch_config.xml" ] && ok "sys_resolution_switch_config.xml removed" || bad "sys_resolution_switch_config.xml still exists"

# 3. VoLTE / IMS HIDL
python3 -c 'import zipfile,sys; z=zipfile.ZipFile(sys.argv[1]); sys.exit(0 if any(b"IImsRadio" in z.read(n) for n in z.namelist() if n.endswith(".dex")) else 1)' "$W/ms/system_ext/priv-app/ims/ims.apk" && ok "ims.apk has HIDL IImsRadio" || bad "ims.apk lacks IImsRadio"
[ -f "$W/ms/system_ext/lib64/libimscamera_jni.so" ] && ok "libimscamera_jni.so present" || bad "libimscamera_jni.so missing"
grep -q "^persist.dbg.ims_volte_enable=1" "$W/mv/build.prop" && ok "persist.dbg.ims_volte_enable=1" || bad "missing persist.dbg.ims_volte_enable=1"

# 4. Overlays (Stored resources.arsc + offline idmap2 with 0 warnings)
for ov in Op46b1FrameworkOverlay.apk Op46b1SystemUIOverlay.apk Op46b1SettingsProviderOverlay.apk; do
  unzip -lv "$W/ms/product/overlay/$ov" | grep -q "Stored.*resources.arsc" && ok "$ov resources.arsc Stored" || bad "$ov resources.arsc compressed/missing"
done
mkdir -p /tmp/m5_fc_idmap
for spec in \
  "fw:$W/ms/system/framework/framework-res.apk:$W/ms/product/overlay/Op46b1FrameworkOverlay.apk:18" \
  "sysui:$W/ms/system_ext/priv-app/SystemUI/SystemUI.apk:$W/ms/product/overlay/Op46b1SystemUIOverlay.apk:5" \
  "sp:$W/ms/system_ext/priv-app/SettingsProvider/SettingsProvider.apk:$W/ms/product/overlay/Op46b1SettingsProviderOverlay.apk:3"; do
  IFS=: read -r nm tgt ov exp <<< "$spec"
  log=$("$IDMAP2" create --target-apk-path "$tgt" --overlay-apk-path "$ov" --idmap-path "/tmp/m5_fc_idmap/$nm.idmap" --policy system --policy product --policy public 2>&1)
  if echo "$log" | grep -q "W failed to find"; then
    bad "idmap2 $nm has warnings: $log"
  else
    cnt=$("$IDMAP2" dump --idmap-path "/tmp/m5_fc_idmap/$nm.idmap" --verbose | grep -c "target id:" || true)
    [ "$cnt" -eq "$exp" ] && ok "idmap2 $nm mapped $cnt/$exp entries (0 warnings)" || bad "idmap2 $nm mapped $cnt/$exp"
  fi
done

# 5. Global UBWC restored + F.56 8-bit SDR + patched libgrallocutils.so
grep -q "^vendor.gralloc.disable_ubwc=0" "$W/mv/build.prop" && ok "vendor.gralloc.disable_ubwc=0" || bad "vendor.gralloc.disable_ubwc!=0"
grep -q "^ro.surface_flinger.has_wide_color_display=false" "$W/mv/build.prop" && ok "has_wide_color_display=false" || bad "has_wide_color_display!=false"
grep -q "^ro.surface_flinger.use_color_management=false" "$W/mv/build.prop" && ok "use_color_management=false" || bad "use_color_management!=false"
M64_SRC=$(md5sum "$B/v6/out/lib64/libgrallocutils.so" | awk '{print $1}')
M64_IMG=$(md5sum "$W/mv/lib64/libgrallocutils.so" | awk '{print $1}')
[ "$M64_SRC" = "$M64_IMG" ] && ok "lib64/libgrallocutils.so matches patched build" || bad "lib64/libgrallocutils.so mismatch"
M32_SRC=$(md5sum "$B/v6/out/lib/libgrallocutils.so" | awk '{print $1}')
M32_IMG=$(md5sum "$W/mv/lib/libgrallocutils.so" | awk '{print $1}')
[ "$M32_SRC" = "$M32_IMG" ] && ok "lib/libgrallocutils.so matches patched build" || bad "lib/libgrallocutils.so mismatch"

# 6. Top-left dot (screen_heteromorphism removed) + Dynamic RAM/ROM + rc.size + light_animator
! grep -q "oplus.software.display.screen_heteromorphism" "$W/ms/my_product/etc/permissions/oplus.product.display_features.xml" && ok "screen_heteromorphism removed" || bad "screen_heteromorphism still present"
! grep -q "^ro.oplus.ram.size=" "$W/ms/my_product/build.prop" && ok "ro.oplus.ram.size NOT hardcoded" || bad "ro.oplus.ram.size hardcoded"
! grep -q "^ro.oplus.rom.size=" "$W/ms/my_product/build.prop" && ok "ro.oplus.rom.size NOT hardcoded" || bad "ro.oplus.rom.size hardcoded"
grep -q "^ro.oplus.storage.super_size=$" "$W/ms/my_product/build.prop" && ok "ro.oplus.storage.super_size clean empty" || bad "ro.oplus.storage.super_size not clean"
grep -q "^ro.oplus.display.rc.size=100,100,100,100" "$W/ms/my_product/build.prop" && ok "rc.size=100,100,100,100 (OP46B1 F.56)" || bad "rc.size mismatch"
grep -q "com.android.launcher.light_animator" "$W/ms/my_product/etc/extension/com.oplus.app-features.xml" && ok "light_animator enabled" || bad "light_animator missing"

# 7. Ringtones > 0
RC=$(ls -1 "$W/ms/my_stock/media/audio/ringtones" 2>/dev/null | wc -l)
NC=$(ls -1 "$W/ms/my_stock/media/audio/notifications" 2>/dev/null | wc -l)
AC=$(ls -1 "$W/ms/my_stock/media/audio/alarms" 2>/dev/null | wc -l)
[ "$RC" -gt 0 ] && [ "$NC" -gt 0 ] && [ "$AC" -gt 0 ] && ok "audio restored (ring=$RC notif=$NC alarm=$AC)" || bad "audio missing (ring=$RC notif=$NC alarm=$AC)"

# 8. PhoneManager native libs + KeKeMarket + Bootanimation
PML=$(ls -1 "$W/ms/my_stock/priv-app/PhoneManager/lib/arm64" 2>/dev/null | wc -l)
[ "$PML" -gt 0 ] && ok "PhoneManager arm64 libs=$PML" || bad "PhoneManager libs missing"
[ -f "$W/ms/my_stock/priv-app/KeKeMarket/KeKeMarket.apk" ] && ok "KeKeMarket preserved" || bad "KeKeMarket missing"
python3 - "$W/ms/my_product/media/bootanimation/bootanimation.zip" "$W/ms/my_product/media/bootanimation/rbootanimation.zip" <<'PY'
import sys, zipfile, struct
for p in sys.argv[1:]:
    with zipfile.ZipFile(p) as z:
        desc = z.read("desc.txt").decode()
        assert "g 1080 359 0 990 60" in desc, f"{p} bad desc: {desc!r}"
        pngs = [n for n in z.namelist() if n.endswith(".png")]
        w, h = struct.unpack(">II", z.read(pngs[0])[16:24])
        assert (w, h) in ((1080, 359), (1440, 479)), f"{p} bad png: {w}x{h}"
        assert all(i.compress_type == zipfile.ZIP_STORED for i in z.infolist()), f"{p} not Stored"
print("  [PASS] bootanimation.zip & rbootanimation.zip M4 g 1080 359 0 990 60 Stored")
PY

# 9. Red-lines (HWC MD5, gadget_hal, skiavk, anim_level=3, DPI=480, vulkan layer, charger, timezone, wpa_supplicant, traced, ADB)
HWC_HIT=$(md5sum "$W/mv/bin/hw/"*composer* "$W/mv/lib64/hw/"*hwcomposer* "$W/mv/lib64/"*composer* 2>/dev/null | grep -i "f2c9a2bcafb2405dcca3508da7453a44" || true)
[ -n "$HWC_HIT" ] && ok "HWC Composer MD5 matched: $HWC_HIT" || bad "HWC Composer MD5 f2c9a2bcafb2405dcca3508da7453a44 NOT FOUND"
grep -q "^vendor.usb.use_gadget_hal=1" "$W/mv/build.prop" && ok "vendor.usb.use_gadget_hal=1" || bad "gadget_hal!=1"
grep -q "^debug.hwui.renderer=skiavk" "$W/mv/build.prop" && ok "debug.hwui.renderer=skiavk" || bad "renderer!=skiavk"
grep -q "^persist.sys.oplus.anim_level=3" "$W/ms/my_product/build.prop" && ok "anim_level=3" || bad "anim_level!=3"
grep -q "^debug.systemui.gaussblur_level=3" "$W/ms/my_product/build.prop" && ok "gaussblur_level=3" || bad "gaussblur_level!=3"
grep -q "^ro.sf.lcd_density=480" "$W/ms/my_product/build.prop" && ok "DPI=480" || bad "DPI!=480"
sudo grep -q '^ro.vulkan.layers.oem=$' "$W/ms/product/etc/build.prop" && ok "ro.vulkan.layers.oem empty" || bad "ro.vulkan.layers.oem not empty"

# init.rc on charger + a2lrootfs.rc #start set_timezone
grep -A 8 "^on charger" "$W/ms/system/etc/init/hw/init.rc" | grep -q "class_start charger" && ok "init.rc on charger clean class_start charger" || bad "init.rc on charger missing class_start charger"
A2L=$(sudo find "$W/ms" -name "a2lrootfs.rc" 2>/dev/null | head -n 1); [ -n "$A2L" ] && sudo grep -q "#start set_timezone" "$A2L" && ok "a2lrootfs.rc #start set_timezone ($A2L)" || bad "a2lrootfs.rc set_timezone not commented"

# wpa_supplicant no -dd & traced no vsock
WPA_DD=$(grep -rn "wpa_supplicant" "$W/mv/etc/init/" 2>/dev/null | grep -- " -dd" || true)
[ -z "$WPA_DD" ] && ok "wpa_supplicant has no -dd" || bad "wpa_supplicant still has -dd: $WPA_DD"
TR_VS=$(grep -rn "vsock://-1:2010" "$W/ms/system/etc/init/" "$W/ms/system_ext/etc/init/" 2>/dev/null || true)
[ -z "$TR_VS" ] && ok "traced has no vsock://-1:2010" || bad "traced still has vsock: $TR_VS"

# Debugging ADB & switch_to_v6_final.sh
sudo grep -q "^ro.adb.secure=0" "$W/ms/system/build.prop" "$W/ms/product/etc/build.prop" 2>/dev/null && ok "RC debug ADB ro.adb.secure=0" || bad "ro.adb.secure=0 missing"
sudo grep -q "^ro.debuggable=1" "$W/ms/system/build.prop" "$W/ms/product/etc/build.prop" 2>/dev/null && ok "RC debug ADB ro.debuggable=1" || bad "ro.debuggable=1 missing"
[ -x "$B/v6/switch_to_v6_final.sh" ] && ok "switch_to_v6_final.sh present & executable" || bad "switch_to_v6_final.sh missing/not executable"

# 10. Keep components
for kp in \
  "$W/ms/system_ext/app/Athena/Athena.apk" \
  "$W/ms/system_ext/priv-app/CarrierConfig/CarrierConfig.apk" \
  "$W/ms/system_ext/priv-app/ims/ims.apk" \
  "$W/ms/system_ext/app/Stk/Stk.apk" \
  "$W/ms/product/overlay/DisplayCutoutEmulationWaterfall"; do
  [ -e "$kp" ] && ok "KEEP_OK ${kp#$W/}" || bad "KEEP_MISSING ${kp#$W/}"
done

# 11. Stale tracker refs pruned
for kw in com.mobiletools.systemhelper com.coloros.regservice com.oppo.ctautoregist com.redteamobile.roaming; do
  HITS=$(grep -rn "$kw" "$W/ms/system/etc/permissions" "$W/ms/system_ext/etc/permissions" "$W/ms/product/etc/permissions" "$W/ms/my_stock/etc/permissions" "$W/ms/my_region/etc/startup" 2>/dev/null | wc -l || true)
  [ "$HITS" -eq 0 ] && ok "pruned $kw from permissions/startup XMLs" || bad "$kw still has $HITS XML hits"
done

# 12. Gate 6: Zero duplicate <permission> definitions & zero orphans & zero XML errors
sudo python3 "$B/v6/p12_scripts/check_perm_defs_gate.py" "$W/ms" "$W/mv" "$W/mo" && ok "Gate 6 PERM_DEFS_GATE_PASS" || bad "Gate 6 PERM_DEFS_GATE_FAIL"

echo "=== M5_STATIC_CHECKS_FAIL=$FAIL ==="
exit "$FAIL"
