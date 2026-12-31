#!/usr/bin/env bash
exec 9>/tmp/vm_build.lock; flock -x 9
set -euo pipefail
B=/mnt/build/cos17_prep
V6=$B/v6
V=$V6/ven_root
IMG=$B/stage6_v6_out/images
LOG=$B/stage6_v6_out/logs
W=$B/work/v6_gate_m7
T=$B/work/m7_ven_rebuild
AV=/mnt/build/avium17
H=$AV/out/host/linux-x86/bin

mkdir -p "$LOG" "$W/ms" "$W/mv" "$W/mo" "$T"
sudo umount "$W/ms" "$W/mv" "$W/mo" 2>/dev/null || true

echo "=== [1] Rebuild vendor_v6.img with fixed vendor_sepolicy.cil ==="
date
rm -f "$T/vendor_v6.img"
"$H/mkfs.erofs" -zlz4hc,9 -C262144 -T0 --mount-point=/ "$T/vendor_v6.img" "$V" >"$LOG/mkfs_ven_m7_fix.log" 2>&1
SZ_VEN=$(stat -c%s "$T/vendor_v6.img")
echo "vendor_v6.img built: $SZ_VEN bytes"
[ "$SZ_VEN" -lt 1996488704 ] || { echo "FAIL vendor size"; exit 1; }
mv -f "$T/vendor_v6.img" "$IMG/vendor_v6.img"
rm -rf "$T"

echo "=== Gate 1: fsck.erofs ==="
"$H/fsck.erofs" "$IMG/system.img" && echo "PASS fsck_sys_avium"
"$H/fsck.erofs" "$IMG/vendor_v6.img" && echo "PASS fsck_ven_avium"
"$H/fsck.erofs" "$IMG/odm_v6.img" && echo "PASS fsck_odm_avium"
if command -v fsck.erofs >/dev/null 2>&1; then
  fsck.erofs "$IMG/system.img" && echo "PASS fsck_sys_host"
  fsck.erofs "$IMG/vendor_v6.img" && echo "PASS fsck_ven_host"
  fsck.erofs "$IMG/odm_v6.img" && echo "PASS fsck_odm_host"
fi

echo "=== Mount read-only for Gates 2-6 ==="
sudo mount -o loop,ro "$IMG/system.img" "$W/ms"
sudo mount -o loop,ro "$IMG/vendor_v6.img" "$W/mv"
sudo mount -o loop,ro "$IMG/odm_v6.img" "$W/mo"
trap 'sudo umount "$W/ms" "$W/mv" "$W/mo" 2>/dev/null || true' EXIT

echo "=== Gate 2: SELinux xattr completeness (MISSING must be 0) ==="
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
  "$W/mv/etc/selinux/vendor_sepolicy.cil" \
  "$W/mv/usr" \
  "$W/mv/usr/keylayout" \
  "$W/mv/usr/keylayout/sdm670-mtp-snd-card_Button_Jack.kl" \
  "$W/mo/lib64/libgf_hal_G2.so"; do
  if ! getfattr -n security.selinux "$lbl_path" >/dev/null 2>&1; then
    echo "MISSING XATTR: $lbl_path"
    MISSING=$((MISSING+1))
  fi
done
for fp in "$W/ms/my_product/overlay/"SystemUIFingerprintRes_17_0_New_*.apk; do
  if ! getfattr -n security.selinux "$fp" >/dev/null 2>&1; then
    echo "MISSING XATTR: $fp"
    MISSING=$((MISSING+1))
  fi
done
echo "XATTR_MISSING=$MISSING"
ls -laZ "$W/mv/etc/selinux/vendor_sepolicy.cil" \
  "$W/ms/system_ext/op46b1_port/fod_spot.png" \
  "$W/ms/product/app/MotorFallGuard/MotorFallGuard.apk" \
  "$W/mv/usr/keylayout/sdm670-mtp-snd-card_Button_Jack.kl" \
  "$W/mo/lib64/libgf_hal_G2.so" || true
[ "$MISSING" -eq 0 ] || exit 1

echo "=== Verify HWC MD5 in mounted vendor ==="
HWC_MD5=$(md5sum "$W/mv/bin/hw/vendor.qti.hardware.display.composer-service" | awk '{print $1}')
echo "HWC_MD5=$HWC_MD5"
[ "$HWC_MD5" = "f2c9a2bcafb2405dcca3508da7453a44" ] || { echo "FAIL HWC MD5 mismatch"; exit 1; }

echo "=== Gate 3: secilc -m -M true -G -N -v -c 31 ==="
PV=$(awk '{print $1}' "$W/mv/etc/selinux/plat_sepolicy_vers.txt")
echo "PLAT_POLICY_VERS=$PV"
"$H/secilc" "$W/ms/system/etc/selinux/plat_sepolicy.cil" -m -M true -G -N -v -c 31 \
  "$W/ms/system/etc/selinux/mapping/$PV.cil" "$W/ms/system_ext/etc/selinux/system_ext_sepolicy.cil" \
  "$W/ms/system_ext/etc/selinux/mapping/$PV.cil" "$W/ms/product/etc/selinux/product_sepolicy.cil" \
  "$W/ms/product/etc/selinux/mapping/$PV.cil" "$W/mv/etc/selinux/plat_pub_versioned.cil" \
  "$W/mv/etc/selinux/vendor_sepolicy.cil" "$W/mo/etc/selinux/odm_sepolicy.cil" -o "$W/sepol" -f /dev/null
echo "SECILC_OK policy=$(stat -c %s "$W/sepol") bytes"

echo "=== Gate 4: property_info_checker ==="
"$H/property_info_checker" "$W/sepol" \
  "$W/ms/system/etc/selinux/plat_property_contexts" \
  "$W/ms/system_ext/etc/selinux/system_ext_property_contexts" \
  "$W/ms/product/etc/selinux/product_property_contexts" \
  "$W/mv/etc/selinux/vendor_property_contexts" \
  "$W/mo/etc/selinux/odm_property_contexts"
echo "PROPINFO_OK"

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
  --kernel "5.10.225:$AV/out/target/product/OP46B1/obj/KERNEL_OBJ/.config" > "$LOG/checkvintf_m7.log" 2>&1
CV_RC=$?
set -e
echo "CHECKVINTF_RC=$CV_RC"
grep -q "^COMPATIBLE$" "$LOG/checkvintf_m7.log"
tail -n 3 "$LOG/checkvintf_m7.log"

echo "=== Gate 6: check_perm_defs_gate.py ==="
python3 "$V6/p12_scripts/check_perm_defs_gate.py" "$W/ms" "$W/mv" "$W/mo"

echo "=== ALL_M7_REPACK_GATES_DONE (6/6 PASS) ==="
date
