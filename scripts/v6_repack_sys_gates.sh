#!/usr/bin/env bash
exec 9>/tmp/vm_build.lock; flock -x 9
set -euo pipefail
B=/mnt/build/cos17_prep; H=/mnt/build/avium17/out/host/linux-x86/bin
R=$B/v6/sys_root; IMG=$B/stage6_v6_out/images; LOG=$B/stage6_v6_out/logs; W=$B/work/v6_gate
mkdir -p "$W/ms" "$W/mv" "$W/mo" "$W/ap" "$LOG"

echo "=== repack system.img ONLY (reusing vendor_v6.img / odm_v6.img / boot_m5.img / vbmeta_m5.img) ==="
sudo rm -f "$IMG/system.img"
sudo "$H/mkfs.erofs" -zlz4hc,9 -C262144 -T0 --mount-point=/ "$IMG/system.img" "$R" >"$LOG/mkfs_sys_m5_1.log" 2>&1
sudo chmod 0644 "$IMG/system.img"
S1=$(stat -c %s "$IMG/system.img"); S2=$(stat -c %s "$IMG/vendor_v6.img")
echo "SYSTEM_SIZE=$S1 VENDOR_SIZE=$S2"
[ "$S1" -le 5050000000 ]; [ "$S2" -le 1996488704 ]

echo "=== Gate 1: fsck.erofs 1.7.1 ==="
/usr/bin/fsck.erofs "$IMG/system.img" 2>&1 | tail -2
/usr/bin/fsck.erofs "$IMG/vendor_v6.img" 2>&1 | tail -2
echo "=== Gate 1b: fsck.erofs 1.9.4 ==="
E9=$B/work/erofs-1.9.4
LD_LIBRARY_PATH="$E9/usr/lib/x86_64-linux-gnu" "$E9/usr/bin/fsck.erofs" "$IMG/system.img" 2>&1 | tail -2
LD_LIBRARY_PATH="$E9/usr/lib/x86_64-linux-gnu" "$E9/usr/bin/fsck.erofs" "$IMG/vendor_v6.img" 2>&1 | tail -2

echo "=== mount for gates ==="
sudo umount "$W/ms" "$W/mv" "$W/mo" 2>/dev/null || true
sudo mount -o loop,ro "$IMG/system.img" "$W/ms"
sudo mount -o loop,ro "$IMG/vendor_v6.img" "$W/mv"
sudo mount -o loop,ro "$IMG/odm_v6.img" "$W/mo"
trap 'sudo umount "$W/ms" "$W/mv" "$W/mo" 2>/dev/null || true' EXIT

echo "=== Gate 2: security.selinux xattr missing == 0 ==="
sudo python3 - <<'PY'
import os, sys
bad=0; tot=0
for root in ["/mnt/build/cos17_prep/work/v6_gate/ms", "/mnt/build/cos17_prep/work/v6_gate/mv"]:
    for dp, dns, fns in os.walk(root):
        for nm in dns + fns:
            p = os.path.join(dp, nm); tot += 1
            try:
                if os.getxattr(p, "security.selinux", follow_symlinks=False) is None: bad += 1
            except OSError: bad += 1
print("XATTR_TOTAL", tot, "MISSING", bad)
if bad: sys.exit(1)
PY

echo "=== Gate 3: secilc -m -M true -G -N -v -c 31 ==="
PV=$(awk '{print $1}' "$W/mv/etc/selinux/plat_sepolicy_vers.txt")
echo "PLAT_POLICY_VERS=$PV"
sudo "$H/secilc" "$W/ms/system/etc/selinux/plat_sepolicy.cil" -m -M true -G -N -v -c 31 \
  "$W/ms/system/etc/selinux/mapping/$PV.cil" "$W/ms/system_ext/etc/selinux/system_ext_sepolicy.cil" \
  "$W/ms/system_ext/etc/selinux/mapping/$PV.cil" "$W/ms/product/etc/selinux/product_sepolicy.cil" \
  "$W/ms/product/etc/selinux/mapping/$PV.cil" "$W/mv/etc/selinux/plat_pub_versioned.cil" \
  "$W/mv/etc/selinux/vendor_sepolicy.cil" "$W/mo/etc/selinux/odm_sepolicy.cil" -o "$W/sepol" -f /dev/null
echo "SECILC_OK policy=$(stat -c %s "$W/sepol") bytes"

echo "=== Gate 4: property_info_checker ==="
set +e
"$H/property_info_checker" "$W/sepol" "$W/ms/system/etc/selinux/plat_property_contexts" "$W/ms/system_ext/etc/selinux/system_ext_property_contexts" "$W/ms/product/etc/selinux/product_property_contexts" "$W/mv/etc/selinux/vendor_property_contexts" "$W/mo/etc/selinux/odm_property_contexts" > "$LOG/propinfo_m5_1.log" 2>&1
RC=$?
set -e
echo "PROPINFO_RC=$RC LINES=$(wc -l < "$LOG/propinfo_m5_1.log")"; tail -3 "$LOG/propinfo_m5_1.log"
[ "$RC" -eq 0 ]

echo "=== Gate 5: checkvintf --check-compat --kernel 5.10.225 ==="
set +e
"$H/checkvintf" --check-compat --dirmap "/system:$W/ms/system" --dirmap "/system_ext:$W/ms/system_ext" --dirmap "/product:$W/ms/product" --dirmap "/vendor:$W/mv" --dirmap "/odm:$W/mo" --dirmap "/apex:$W/ap" --kernel "5.10.225:/mnt/build/avium17/out/target/product/OP46B1/obj/KERNEL_OBJ/.config" > "$LOG/checkvintf_m5_1.log" 2>&1
RC=$?
set -e
echo "CHECKVINTF_RC=$RC"; tail -3 "$LOG/checkvintf_m5_1.log"
grep -q "^COMPATIBLE$" "$LOG/checkvintf_m5_1.log"

echo "=== Gate 6: check_perm_defs_gate.py (0 duplicates, 0 orphans, 0 XML errors) ==="
sudo python3 "$B/v6/p12_scripts/check_perm_defs_gate.py" "$W/ms" "$W/mv" "$W/mo"

echo "REPACK_SYS_GATES_DONE"
