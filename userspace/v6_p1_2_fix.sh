#!/usr/bin/env bash
exec 9>/tmp/vm_build.lock; flock -x 9
set -euo pipefail
B=/mnt/build/cos17_prep; H=/mnt/build/avium17/out/host/linux-x86/bin
R=$B/v6/sys_root; V=$B/v6/ven_root; IMG=$B/stage6_v6_out/images; LOG=$B/stage6_v6_out/logs; W=$B/work/v6_gate
mkdir -p "$W/ms" "$W/mv" "$W/mo" "$W/ap" "$LOG"

echo "=== [1] apply P1.2 python ==="
sudo python3 /tmp/p12/v6_p1_2_apply.py 2>&1 | tee "$LOG/p1_2_apply.log"

echo "=== [2] patch MotorService torch callback (enabled -> DIR_UP) ==="
sudo python3 - <<'PY'
p="/mnt/build/cos17_prep/v6/src/motor/src/com/op46b1/motor/MotorService.java"
s=open(p,encoding="utf-8").read()
old="""        @Override public void onTorchModeChanged(String cameraId, boolean enabled) {
            if (!FRONT_CAMERA_ID.equals(cameraId) && enabled) {
                Log.i(TAG, "torch on (" + cameraId + "), ensuring motor down");
                moveMotor(DIR_DOWN);
            }
        }"""
new="""        @Override public void onTorchModeChanged(String cameraId, boolean enabled) {
            if (!FRONT_CAMERA_ID.equals(cameraId)) {
                if (enabled) {
                    Log.i(TAG, "torch on (" + cameraId + "), raising motor UP");
                    moveMotor(DIR_UP);
                } else {
                    Log.i(TAG, "torch off (" + cameraId + "), retracting motor DOWN");
                    moveMotor(DIR_DOWN);
                }
            }
        }"""
if old in s:
    s=s.replace(old,new); open(p,"w",encoding="utf-8").write(s); print("MotorService torch direction FIXED")
else:
    print("MotorService old block not found (already patched?)")
    import re
    print("has DIR_UP in torch:", "raising motor UP" in s)
PY

echo "=== [3] rebuild components ==="
sudo cp /tmp/p12/ChargerService.java "$B/v6/src/halshims/op46b1/hal/ChargerService.java"
sudo bash "$B/v6/build_components_v6.sh" 2>&1 | tee "$LOG/p1_2_components.log"

echo "=== [4] install rebuilt halshims.jar + MotorHelper ==="
sudo cp -f "$B/v6/out/halshims.jar" "$R/system_ext/op46b1_port/halshims.jar"
sudo cp -f "$B/v6/out/Op46b1MotorHelper.apk" "$R/system_ext/priv-app/Op46b1MotorHelper/Op46b1MotorHelper.apk"
sudo rm -f "$R/system_ext/op46b1_port/halshims.jar.fsv_meta"

echo "=== [5] rebuild framework overlay ==="
sudo bash /tmp/p12/build_fw_overlay_v6.sh 2>&1 | tee "$LOG/p1_2_overlay.log"
sudo cp -f /tmp/v6_fwov/Op46b1FrameworkOverlay.apk "$R/product/overlay/Op46b1FrameworkOverlay.apk"
sudo cp -f /tmp/v6_fwov/Op46b1FrameworkOverlay.apk "$B/v6/out/Op46b1FrameworkOverlay.apk"
sudo rm -f "$R/product/overlay/Op46b1FrameworkOverlay.apk.fsv_meta"

echo "=== [5b] verify applied state ==="
grep -E "^(ro\.sf\.lcd_density|ro\.oplus\.density\.fhd_default|ro\.density\.screenzoom\.fdh|persist\.sys\.block\.fingerprint|ro\.oplus\.product\.series)=" "$R/my_product/build.prop" || true
grep -c "screenhole" "$R/my_product/build.prop" || true
ls "$R/my_product/overlay/" | grep 23821 || true
ls -d "$R/product/app/BakaSU" 2>&1 || true
ls -d "$R/system_ext/app/SafeCenter" "$R/system_ext/app/OTA" "$R/my_stock/app/CloudService" "$R/my_stock/priv-app/SecurityGuard" "$R/my_stock/app/SecurePay" "$R/my_product/app/AudioEffectCenter" "$R/system_ext/app/NetworkAssistSys_plugin_CellularAcc" "$R/system_ext/priv-app/OplusNrMode" 2>&1 || true
grep -c "libprivate-constants-v3" "$R/system/etc/public.libraries.txt"
ls -la "$R/my_stock/app/OppoWeather2/lib/arm64/"
grep -n "battery.capacity" "$R/my_product/cust/CN/etc/power_profile/power_profile.xml"
grep -c "wireless" "$R/my_product/etc/extension/com.oplus.app-features.xml" "$R/my_product/etc/extension/feature_com.android.battery.xml" "$R/my_product/etc/permissions/com.oppo.features_allnet_android.xml" || true

echo "=== [6] xattr sweep ==="
sudo python3 - <<'PY'
import os
for root,dflt in [("/mnt/build/cos17_prep/v6/sys_root",b"u:object_r:system_file:s0"),("/mnt/build/cos17_prep/v6/ven_root",b"u:object_r:vendor_file:s0")]:
    fixed=0
    for dp,dns,fns in os.walk(root):
        for nm in ([""] if dp==root else [])+dns+fns:
            p=dp if nm=="" else os.path.join(dp,nm)
            try: os.getxattr(p,b"security.selinux",follow_symlinks=False)
            except OSError:
                try: os.setxattr(p,b"security.selinux",dflt,follow_symlinks=False); fixed+=1
                except OSError: pass
    print(root,"xattr fixed",fixed)
PY

echo "=== [7] repack system.img + vendor_v6.img ==="
sudo rm -f "$IMG/system.img" "$IMG/vendor_v6.img"
sudo "$H/mkfs.erofs" -zlz4hc,9 -C262144 -T0 --mount-point=/ "$IMG/system.img" "$R" >"$LOG/mkfs_sys_p12.log" 2>&1
sudo "$H/mkfs.erofs" -zlz4hc,9 -C262144 -T0 --mount-point=/ "$IMG/vendor_v6.img" "$V" >"$LOG/mkfs_ven_p12.log" 2>&1
sudo chmod 0644 "$IMG/system.img" "$IMG/vendor_v6.img"
S1=$(stat -c %s "$IMG/system.img"); S2=$(stat -c %s "$IMG/vendor_v6.img"); echo "SYSTEM_SIZE=$S1 VENDOR_SIZE=$S2"
[ "$S1" -le 5050000000 ]; [ "$S2" -le 1996488704 ]

echo "=== [8] 5 Gates ==="
/usr/bin/fsck.erofs "$IMG/system.img" 2>&1 | tail -2
/usr/bin/fsck.erofs "$IMG/vendor_v6.img" 2>&1 | tail -2
E9=$B/work/erofs-1.9.4
LD_LIBRARY_PATH="$E9/usr/lib/x86_64-linux-gnu" "$E9/usr/bin/fsck.erofs" "$IMG/system.img" 2>&1 | tail -2
LD_LIBRARY_PATH="$E9/usr/lib/x86_64-linux-gnu" "$E9/usr/bin/fsck.erofs" "$IMG/vendor_v6.img" 2>&1 | tail -2

sudo umount "$W/ms" "$W/mv" "$W/mo" 2>/dev/null || true
sudo mount -o loop,ro "$IMG/system.img" "$W/ms"
sudo mount -o loop,ro "$IMG/vendor_v6.img" "$W/mv"
sudo mount -o loop,ro "$IMG/odm_v6.img" "$W/mo"
sudo python3 - <<'PY'
import os,sys
bad=0; tot=0
for root in ["/mnt/build/cos17_prep/work/v6_gate/ms","/mnt/build/cos17_prep/work/v6_gate/mv"]:
    for dp,dns,fns in os.walk(root):
        for nm in dns+fns:
            p=os.path.join(dp,nm); tot+=1
            try:
                if os.getxattr(p,"security.selinux",follow_symlinks=False) is None: bad+=1
            except OSError: bad+=1
print("XATTR_TOTAL",tot,"MISSING",bad)
if bad: sys.exit(1)
PY
PV=$(awk '{print $1}' "$W/mv/etc/selinux/plat_sepolicy_vers.txt")
echo "PLAT_POLICY_VERS=$PV"
sudo "$H/secilc" "$W/ms/system/etc/selinux/plat_sepolicy.cil" -m -M true -G -N -v -c 31 \
  "$W/ms/system/etc/selinux/mapping/$PV.cil" "$W/ms/system_ext/etc/selinux/system_ext_sepolicy.cil" \
  "$W/ms/system_ext/etc/selinux/mapping/$PV.cil" "$W/ms/product/etc/selinux/product_sepolicy.cil" \
  "$W/ms/product/etc/selinux/mapping/$PV.cil" "$W/mv/etc/selinux/plat_pub_versioned.cil" \
  "$W/mv/etc/selinux/vendor_sepolicy.cil" "$W/mo/etc/selinux/odm_sepolicy.cil" -o "$W/sepol" -f /dev/null
echo "SECILC_RC=$?"
"$H/property_info_checker" "$W/sepol" "$W/ms/system/etc/selinux/plat_property_contexts" "$W/ms/system_ext/etc/selinux/system_ext_property_contexts" "$W/ms/product/etc/selinux/product_property_contexts" "$W/mv/etc/selinux/vendor_property_contexts" "$W/mo/etc/selinux/odm_property_contexts" > "$LOG/propinfo_p12.log" 2>&1
echo "PROPINFO_RC=$? lines=$(wc -l < "$LOG/propinfo_p12.log")"; tail -2 "$LOG/propinfo_p12.log"
"$H/checkvintf" --check-compat --dirmap "/system:$W/ms/system" --dirmap "/system_ext:$W/ms/system_ext" --dirmap "/product:$W/ms/product" --dirmap "/vendor:$W/mv" --dirmap "/odm:$W/mo" --dirmap "/apex:$W/ap" --kernel "5.10.225:/mnt/build/avium17/out/target/product/OP46B1/obj/KERNEL_OBJ/.config" > "$LOG/checkvintf_p12.log" 2>&1
echo "CHECKVINTF_RC=$?"; tail -3 "$LOG/checkvintf_p12.log"
sudo umount "$W/ms" "$W/mv" "$W/mo" || true
echo "P1_2_FIX_DONE"