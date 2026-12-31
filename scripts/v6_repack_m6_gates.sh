#!/usr/bin/env bash
exec 9>/tmp/vm_build.lock; flock -x 9
set -euo pipefail
B=/mnt/build/cos17_prep
V6=$B/v6
R=$V6/sys_root
V=$V6/ven_root
IMG=$B/stage6_v6_out/images
LOG=$B/stage6_v6_out/logs
W=$B/work/v6_gate
AV=/mnt/build/avium17
H=$AV/out/host/linux-x86/bin
mkdir -p "$LOG" "$W/ms" "$W/mv" "$W/mo"

echo "=== [1] mkfs.erofs system.img & vendor_v6.img ==="
date
sudo "$H/mkfs.erofs" -zlz4hc,9 -C262144 -T0 --mount-point=/ "$IMG/system.img" "$R" >"$LOG/mkfs_sys_m6.log" 2>&1
echo "system.img built: $(stat -c%s "$IMG/system.img") bytes"
sudo "$H/mkfs.erofs" -zlz4hc,9 -C262144 -T0 --mount-point=/ "$IMG/vendor_v6.img" "$V" >"$LOG/mkfs_ven_m6.log" 2>&1
echo "vendor_v6.img built: $(stat -c%s "$IMG/vendor_v6.img") bytes"

echo "=== [2] Gate 1: fsck.erofs (host + avium17) ==="
"$H/fsck.erofs" "$IMG/system.img" && echo "PASS fsck_sys_avium"
"$H/fsck.erofs" "$IMG/vendor_v6.img" && echo "PASS fsck_ven_avium"
"$H/fsck.erofs" "$IMG/odm_v6.img" && echo "PASS fsck_odm_avium"
if command -v fsck.erofs >/dev/null 2>&1; then
  fsck.erofs "$IMG/system.img" && echo "PASS fsck_sys_host"
  fsck.erofs "$IMG/vendor_v6.img" && echo "PASS fsck_ven_host"
  fsck.erofs "$IMG/odm_v6.img" && echo "PASS fsck_odm_host"
fi

echo "=== [3] Mount read-only for Gates 2-6 ==="
sudo umount "$W/ms" "$W/mv" "$W/mo" 2>/dev/null || true
sudo mount -o loop,ro "$IMG/system.img" "$W/ms"
sudo mount -o loop,ro "$IMG/vendor_v6.img" "$W/mv"
sudo mount -o loop,ro "$IMG/odm_v6.img" "$W/mo"
trap 'sudo umount "$W/ms" "$W/mv" "$W/mo" 2>/dev/null || true' EXIT

echo "=== [4] Gate 2: SELinux xattr completeness ==="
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
  "$W/mv/lib/libqcodec2_v4l2codec.so" \
  "$W/mv/lib64/libgrallocutils.so" \
  "$W/mv/lib/libgrallocutils.so" \
  "$W/mv/build.prop"; do
  if ! sudo getfattr -n security.selinux "$lbl_path" >/dev/null 2>&1; then
    echo "MISSING XATTR: $lbl_path"
    MISSING=$((MISSING+1))
  fi
done
# Also scan all new M6 fingerprint overlays
for fp in "$W/ms/my_product/overlay/"SystemUIFingerprintRes_17_0_New_*.apk; do
  if ! sudo getfattr -n security.selinux "$fp" >/dev/null 2>&1; then
    echo "MISSING XATTR: $fp"
    MISSING=$((MISSING+1))
  fi
done
echo "XATTR_MISSING=$MISSING"
[ "$MISSING" -eq 0 ] || exit 1

echo "=== [5] Gate 3: secilc -m -M true -G -N -v -c 31 ==="
PV=$(awk '{print $1}' "$W/mv/etc/selinux/plat_sepolicy_vers.txt")
echo "PLAT_POLICY_VERS=$PV"
sudo "$H/secilc" "$W/ms/system/etc/selinux/plat_sepolicy.cil" -m -M true -G -N -v -c 31 \
  "$W/ms/system/etc/selinux/mapping/$PV.cil" "$W/ms/system_ext/etc/selinux/system_ext_sepolicy.cil" \
  "$W/ms/system_ext/etc/selinux/mapping/$PV.cil" "$W/ms/product/etc/selinux/product_sepolicy.cil" \
  "$W/ms/product/etc/selinux/mapping/$PV.cil" "$W/mv/etc/selinux/plat_pub_versioned.cil" \
  "$W/mv/etc/selinux/vendor_sepolicy.cil" "$W/mo/etc/selinux/odm_sepolicy.cil" -o "$W/sepol" -f /dev/null
echo "SECILC_OK policy=$(stat -c %s "$W/sepol") bytes"

echo "=== [6] Gate 4: property_info_checker ==="
"$H/property_info_checker" "$W/sepol" \
  "$W/ms/system/etc/selinux/plat_property_contexts" \
  "$W/ms/system_ext/etc/selinux/system_ext_property_contexts" \
  "$W/ms/product/etc/selinux/product_property_contexts" \
  "$W/mv/etc/selinux/vendor_property_contexts" \
  "$W/mo/etc/selinux/odm_property_contexts"
echo "PROPINFO_RC=$?"

echo "=== [7] Gate 5: checkvintf --check-compat --kernel 5.10.225 ==="
mkdir -p "$W/ap"
"$H/checkvintf" --check-compat \
  --dirmap "/system:$W/ms/system" \
  --dirmap "/system_ext:$W/ms/system_ext" \
  --dirmap "/product:$W/ms/product" \
  --dirmap "/vendor:$W/mv" \
  --dirmap "/odm:$W/mo" \
  --dirmap "/apex:$W/ap" \
  --kernel "5.10.225:$AV/out/target/product/OP46B1/obj/KERNEL_OBJ/.config" > /tmp/checkvintf_m6.log 2>&1
RC=$?
echo "CHECKVINTF_RC=$RC"; tail -n 3 /tmp/checkvintf_m6.log
grep -q "^COMPATIBLE$" /tmp/checkvintf_m6.log

echo "=== [8] Gate 6: check_perm_defs_gate.py ==="
sudo python3 "$V6/p12_scripts/check_perm_defs_gate.py" "$W/ms" "$W/mv" "$W/mo"

echo "=== ALL_REPACK_GATES_DONE ==="
date
