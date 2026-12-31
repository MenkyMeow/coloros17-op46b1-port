#!/usr/bin/env bash
exec 9>/tmp/vm_build.lock; flock -x 9
set -euo pipefail
B=/mnt/build/cos17_prep
V6=$B/v6
IMG=$B/stage6_v6_out/images
LOG=$B/stage6_v6_out/logs
W=$B/work/v6_gate_m71
AV=/mnt/build/avium17
H=$AV/out/host/linux-x86/bin
FSCK_194=$B/work/erofs-1.9.4/usr/bin/fsck.erofs

mkdir -p "$LOG" "$W/ms" "$W/mv" "$W/mo"
trap 'umount "$W/ms" "$W/mv" "$W/mo" 2>/dev/null || true' EXIT
umount "$W/ms" 2>/dev/null || true
umount "$W/mv" 2>/dev/null || true
umount "$W/mo" 2>/dev/null || true

echo "=== Gate 1: fsck.erofs (avium 1.7.1 + host 1.8.3 + 1.9.4) re-verify on final images ==="
for name in system.img vendor_v6.img odm_v6.img; do
  "$H/fsck.erofs" "$IMG/$name" && echo "PASS fsck_avium171 $name"
  fsck.erofs "$IMG/$name" && echo "PASS fsck_host183 $name"
  "$FSCK_194" "$IMG/$name" >/dev/null 2>&1 && echo "PASS fsck_194 $name"
done

echo "=== Mount read-only for Gates 2-6 ==="
mount -o loop,ro "$IMG/system.img" "$W/ms"
mount -o loop,ro "$IMG/vendor_v6.img" "$W/mv"
mount -o loop,ro "$IMG/odm_v6.img" "$W/mo"

echo "=== Gate 2: SELinux xattr completeness (M7 checklist + full walk non-symlink MISSING=0) ==="
MISSING=0
for lbl_path in \
  "$W/ms/system_ext/lib64/libimsmedia_jni.so" \
  "$W/ms/my_stock/priv-app/PhoneManager/PhoneManager.apk" \
  "$W/ms/product/overlay/Op46b1SystemUIOverlay.apk" \
  "$W/ms/system_ext/etc/sysconfig/op46b1_component_overrides.xml" \
  "$W/ms/system_ext/etc/build.prop" \
  "$W/ms/my_manifest/build.prop" \
  "$W/ms/my_product/build.prop" \
  "$W/ms/my_stock/build.prop" \
  "$W/ms/system/framework/services.jar" \
  "$W/ms/product/framework/ims-ext-common.jar" \
  "$W/ms/system_ext/op46b1_port/halshims.jar" \
  "$W/ms/system_ext/op46b1_port/fod_spot.png" \
  "$W/ms/system_ext/etc/init/init.op46b1_port.rc" \
  "$W/ms/product/overlay/ApertureColorOSIconOverlay.apk" \
  "$W/ms/product/app/MotorFallGuard" \
  "$W/ms/product/app/MotorFallGuard/MotorFallGuard.apk" \
  "$W/ms/product/etc/sysconfig/m6_motorfallguard.xml" \
  "$W/ms/system/usr/keylayout/sdm670-mtp-snd-card_Button_Jack.kl" \
  "$W/ms/my_product/etc/permissions/oplus.product.display_features.xml" \
  "$W/ms/my_region/etc/startup/sys_startup_v3_config_list.xml" \
  "$W/mv/lib/libqcodec2_v4l2codec.so" \
  "$W/mv/lib64/libgrallocutils.so" \
  "$W/mv/lib/libgrallocutils.so" \
  "$W/mv/build.prop" \
  "$W/mv/usr" \
  "$W/mv/usr/keylayout" \
  "$W/mv/usr/keylayout/sdm670-mtp-snd-card_Button_Jack.kl" \
  "$W/mo/lib64/libgf_hal_G2.so" \
  "$W/ms/system_ext/priv-app/Op46b1MotorHelper/Op46b1MotorHelper.apk" \
  "$W/ms/my_product/etc/extension/config_product_com.android.providers.settings.xml" \
  "$W/ms/system_ext/etc/selinux/system_ext_sepolicy.cil" \
  "$W/mv/etc/selinux/vendor_sepolicy.cil" \
  "$W/mv/lib64/nfc_nci_nxp_snxxx.so" \
  "$W/ms/system_ext/etc/selinux/system_ext_file_contexts" \
  "$W/mv/etc/selinux/vendor_file_contexts"; do
  if ! getfattr -n security.selinux "$lbl_path" >/dev/null 2>&1; then
    echo "MISSING XATTR (M7 list): $lbl_path"
    MISSING=$((MISSING+1))
  fi
done
for fp in "$W/ms/my_product/overlay/"SystemUIFingerprintRes_17_0_New_*.apk; do
  if ! getfattr -n security.selinux "$fp" >/dev/null 2>&1; then
    echo "MISSING XATTR (overlay): $fp"; MISSING=$((MISSING+1))
  fi
done
[ "$MISSING" -eq 0 ] || { echo "FAIL M7 xattr checklist MISSING=$MISSING"; exit 1; }

python3 - "$W/ms" "$W/mv" "$W/mo" <<'PY'
import os, sys
tot = 0; miss = 0; sym_tot = 0; sym_miss = 0
for root in sys.argv[1:]:
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        for name in dirnames + filenames:
            p = os.path.join(dirpath, name)
            if os.path.islink(p):
                sym_tot += 1
                try:
                    if not os.getxattr(p, 'security.selinux', follow_symlinks=False): sym_miss += 1
                except OSError:
                    sym_miss += 1
                continue
            tot += 1
            try:
                if not os.getxattr(p, 'security.selinux', follow_symlinks=False):
                    miss += 1
            except OSError:
                miss += 1
                if miss <= 10: print('MISS_NON_SYMLINK_XATTR:', p)
line = f'XATTR_TOTAL {tot} MISSING {miss} (plus symlinks: total={sym_tot}, own_xattr_missing={sym_miss})'
print(line)
with open('/mnt/build/cos17_prep/work/v6_gate_m71/xattr_full.txt', 'w') as f:
    f.write(f'{line}\nM7_CHECKLIST_MISSING 0\n')
PY
grep -q "MISSING 0 (" "$W/xattr_full.txt"
echo "XATTR_MISSING=0 (both M7 checklist and full non-symlink walk)"

ls -laZ "$W/ms/system_ext/op46b1_port/halshims.jar" \
  "$W/ms/system_ext/priv-app/Op46b1MotorHelper/Op46b1MotorHelper.apk" \
  "$W/ms/my_product/etc/extension/config_product_com.android.providers.settings.xml" \
  "$W/mv/lib64/nfc_nci_nxp_snxxx.so" \
  "$W/ms/system_ext/etc/selinux/system_ext_sepolicy.cil" \
  "$W/mv/etc/selinux/vendor_sepolicy.cil"

echo "=== Mounted-image file SHA-256 comparison vs staged / signed artifacts ==="
sha256sum "$W/ms/system_ext/op46b1_port/halshims.jar" \
  "$W/ms/system_ext/priv-app/Op46b1MotorHelper/Op46b1MotorHelper.apk" \
  "$W/mv/lib64/nfc_nci_nxp_snxxx.so" \
  "$W/ms/my_product/etc/extension/config_product_com.android.providers.settings.xml" \
  "$W/ms/system_ext/etc/selinux/system_ext_sepolicy.cil" \
  "$W/mv/etc/selinux/vendor_sepolicy.cil"
[ "$(sha256sum "$W/ms/system_ext/op46b1_port/halshims.jar" | awk '{print $1}')" = "7fef157e09ad939dbf68c0ff6ae21d3e72c19c79d525cabda17be913ec4bf8cd" ]
[ "$(sha256sum "$W/ms/system_ext/priv-app/Op46b1MotorHelper/Op46b1MotorHelper.apk" | awk '{print $1}')" = "a6a98d764af07e13d055db05ae2be3ee3283b732628262693a12e43b369e9320" ]
[ "$(sha256sum "$W/mv/lib64/nfc_nci_nxp_snxxx.so" | awk '{print $1}')" = "2272b627618107784c2227e474f6a87b89f037050e442f839215d757d94e79ce" ]
[ "$(sha256sum "$W/ms/my_product/etc/extension/config_product_com.android.providers.settings.xml" | awk '{print $1}')" = "27e9aeafd87ff376ff536852e902dbf04a4968bbaf3c7a42743240b48e82e001" ]
[ "$(sha256sum "$W/ms/system_ext/etc/selinux/system_ext_sepolicy.cil" | awk '{print $1}')" = "a27fb18f12b92e4b6556b85b4a37ea06e809ea59ea37073941ae544d208b1b0d" ]
[ "$(sha256sum "$W/mv/etc/selinux/vendor_sepolicy.cil" | awk '{print $1}')" = "5eefc0220bd81ed36c20c48b9608fb102c88021f90e286e655707d44c9ed4470" ]
echo "MOUNTED_FILE_SHA_MATCH_OK (all 6 match)"

echo "=== Verify HWC MD5 & props & rc in mounted images ==="
HWC_MD5=$(md5sum "$W/mv/bin/hw/vendor.qti.hardware.display.composer-service" | awk '{print $1}')
echo "HWC_MD5=$HWC_MD5"
[ "$HWC_MD5" = "f2c9a2bcafb2405dcca3508da7453a44" ]
grep -E "^(ro.adb.secure|ro.debuggable|persist.sys.usb.config)=" "$W/ms/system/build.prop" "$W/ms/product/etc/build.prop" "$W/ms/my_product/build.prop"
grep -E "^(persist.sys.oplus.anim_level|debug.systemui.gaussblur_level|ro.oplus.gaussianlevel|ro.oplus.animationlevel)=" "$W/ms/my_product/build.prop"
grep -E "(exec|restorecon|min_free_kbytes|gaussblur_level|persist.sys.oplus.anim_level)" "$W/ms/system_ext/etc/init/init.op46b1_port.rc"
! grep -E "^\s*write\s+/sys/devices/platform/soc/soc:qcom,dsi-display-primary/(hbm|fingerprint_hbm)" "$W/ms/system_ext/etc/init/init.op46b1_port.rc"
echo "FAKE_HBM_WRITES_ABSENT_OK"
grep -A3 "component-override package=\"com.oplus.engineermode\"" "$W/ms/system_ext/etc/sysconfig/op46b1_component_overrides.xml"

echo "=== Gate 3: STRICT secilc -m -c 31 -M true (NO -N, with mapping/202604.cil) ==="
PV=$(awk '{print $1}' "$W/mv/etc/selinux/plat_sepolicy_vers.txt")
echo "PLAT_POLICY_VERS=$PV"
"$H/secilc" "$W/ms/system/etc/selinux/plat_sepolicy.cil" -m -c 31 -M true \
  "$W/ms/system/etc/selinux/mapping/$PV.cil" "$W/ms/system_ext/etc/selinux/system_ext_sepolicy.cil" \
  "$W/ms/system_ext/etc/selinux/mapping/$PV.cil" "$W/ms/product/etc/selinux/product_sepolicy.cil" \
  "$W/ms/product/etc/selinux/mapping/$PV.cil" "$W/mv/etc/selinux/plat_pub_versioned.cil" \
  "$W/mv/etc/selinux/vendor_sepolicy.cil" "$W/mo/etc/selinux/odm_sepolicy.cil" -o "$W/sepol" -f /dev/null
echo "SECILC_STRICT_NO_N_OK policy=$(stat -c %s "$W/sepol") bytes"

echo "=== Gate 4: property_info_checker ==="
"$H/property_info_checker" "$W/sepol" \
  "$W/ms/system/etc/selinux/plat_property_contexts" \
  "$W/ms/system_ext/etc/selinux/system_ext_property_contexts" \
  "$W/ms/product/etc/selinux/product_property_contexts" \
  "$W/mv/etc/selinux/vendor_property_contexts" \
  "$W/mo/etc/selinux/odm_property_contexts"
echo "PROPINFO_OK (RC=0)"

echo "=== Gate 5: checkvintf --check-compat --kernel 5.10.225 ==="
mkdir -p "$W/ap"
set +e
"$H/checkvintf" --check-compat \
  --dirmap "/system:$W/ms/system" \
  --dirmap "/system_ext:$W/ms/system_ext" \
  --dirmap "/product:$W/ms/product" \
  --dirmap "/vendor:$W/mv" \
  --dirmap "/odm:$W/mo" \
  --dirmap "/apex:$W/ap" \
  --kernel "5.10.225:$AV/out/target/product/OP46B1/obj/KERNEL_OBJ/.config" > "$LOG/checkvintf_m71.log" 2>&1
CV_RC=$?
set -e
echo "CHECKVINTF_RC=$CV_RC"
grep -q "^COMPATIBLE$" "$LOG/checkvintf_m71.log"
tail -n 3 "$LOG/checkvintf_m71.log"

echo "=== Gate 6: check_perm_defs_gate.py ==="
python3 "$V6/p12_scripts/check_perm_defs_gate.py" "$W/ms" "$W/mv" "$W/mo"

echo "=== ALL_M71_REPACK_GATES_DONE (6/6 PASS) ==="
date
