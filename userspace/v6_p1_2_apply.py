#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ColorOS 17 OP46B1 V6-P1.2 user-space fixes (runs on the build VM as root).
Idempotent: safe to re-run.
"""
import os, re, shutil, subprocess, sys, zipfile

B = "/mnt/build/cos17_prep"
S = B + "/v6/sys_root"
V = B + "/v6/ven_root"
D = "/tmp/donor_mnt"          # read-only donor 17.0.2.300 images
DONOR_IMG = B + "/v6_donors/pjz_out"

def sh(cmd, **kw):
    return subprocess.run(cmd, shell=True, check=True, **kw)

def ensure_donor_mounts():
    for p in ["system", "system_ext", "product", "my_product", "my_stock", "vendor", "my_region"]:
        m = f"{D}/{p}"
        os.makedirs(m, exist_ok=True)
        if not os.path.ismount(m):
            sh(f"mount -o loop,ro {DONOR_IMG}/{p}.img {m}")

def rb(p):
    with open(p, "rb") as f: return f.read()

def wb(p, data):
    """in-place overwrite (keeps inode + security.selinux xattr)"""
    with open(p, "r+b") as f:
        f.seek(0); f.write(data); f.truncate()

def rep_prop(p, repl=None, remove_keys=None, upsert=None, remove_lines=None):
    """line based build.prop editor preserving inode."""
    txt = rb(p).decode("utf-8", "ignore")
    lines = txt.splitlines()
    out = []
    repl = repl or {}; remove_keys = set(remove_keys or []); upsert = upsert or {}
    seen = set()
    rem_re = [re.compile(x) for x in (remove_lines or [])]
    for ln in lines:
        s = ln.strip()
        if any(r.search(ln) for r in rem_re):
            continue
        if s and not s.startswith("#") and "=" in s:
            k = s.split("=", 1)[0].strip()
            if k in remove_keys:
                continue
            if k in repl:
                out.append(f"{k}={repl[k]}"); seen.add(k); continue
            if k in upsert:
                if k in seen: continue
                out.append(f"{k}={upsert[k]}"); seen.add(k); continue
        out.append(ln)
    for k, v in repl.items():
        if k not in seen: out.append(f"{k}={v}"); seen.add(k)
    for k, v in upsert.items():
        if k not in seen: out.append(f"{k}={v}"); seen.add(k)
    wb(p, ("\n".join(out) + "\n").encode("utf-8"))
    return out

def rsync_tree(src, dstdir):
    os.makedirs(dstdir, exist_ok=True)
    sh(f'rsync -aHAX --numeric-ids "{src}" "{dstdir}/"')

print("=== [1] Display: remove 23821 display overlays / dpi 420 / cutout props ===")
for f in ["android_framework_res_overlay.display.product.23821.apk",
          "oplus_framework_res_overlay.display.product.23821.apk"]:
    p = f"{S}/my_product/overlay/{f}"
    if os.path.exists(p):
        os.remove(p); print("  removed", f)

mp = S + "/my_product/build.prop"
out = rep_prop(mp,
    repl={
        "ro.sf.lcd_density": "420",
        "ro.oplus.density.fhd_default": "420",
        "ro.density.screenzoom.fdh": "420,380,480,510,540",
        "ro.oplus.lcd.display.screen.underlightsensor.screensize": "1080,2340",
        "ro.oplus.product.series": "Reno_series",
    },
    upsert={
        "ro.sf.lcd_density": "420",
        "ro.oplus.density.fhd_default": "420",
        "ro.density.screenzoom.fdh": "420,380,480,510,540",
    },
    remove_lines=[r"^ro\.oplus\.display\.screenhole\.positon=",
                  r"^ro\.oplus\.lcd\.display\.screen\.underlightsensor\.region="])
print("  my_product/build.prop screenhole left:", sum(1 for l in out if "screenhole" in l))
print("  my_product density:", [l for l in out if "lcd_density" in l or "fhd_default" in l or "screenzoom.fdh" in l])

rep_prop(S + "/system/build.prop",
    repl={"ro.sf.lcd_density": "420", "ro.oplus.density.fhd_default": "420"},
    upsert={"ro.sf.lcd_density": "420", "ro.oplus.density.fhd_default": "420"})
rep_prop(V + "/build.prop",
    repl={"ro.sf.lcd_density": "420", "ro.oplus.density.fhd_default": "420"},
    upsert={"ro.sf.lcd_density": "420", "ro.oplus.density.fhd_default": "420"})
rep_prop(S + "/product/etc/build.prop",
    repl={"ro.sf.lcd_density": "420"},
    upsert={"ro.sf.lcd_density": "420"})
print("  dpi 420 applied to my_product/system/vendor/product")

print("=== [2] Remove BakaSU system app ===")
bk = S + "/product/app/BakaSU"
if os.path.isdir(bk):
    shutil.rmtree(bk); print("  removed product/app/BakaSU")
else:
    print("  already absent")

print("=== [3] Restore donor components (telephony assist / security / OTA / AudioEffectCenter) ===")
ensure_donor_mounts()
RESTORE = [
    ("system_ext/app", ["NetworkAssistSys_plugin_CellularAcc", "NetworkAssistSys_plugin_CellularCall",
                        "NetworkAssistSys_plugin_CellularData", "NetworkAssistSys_plugin_CellularDataSwitch",
                        "NetworkAssistSys_plugin_CellularNetwork", "NetworkAssistSys_plugin_CellularQoE",
                        "NetworkAssistSys_plugin_CellularReg", "NetworkAssistSys_plugin_CellularVirtualData",
                        "CloudAccService", "OplusEngineerNetwork", "OplusCommercialEngineerMode",
                        "OplusCommercialEngineerCamera", "NtnSatApp", "SafeCenter", "OTA"]),
    ("system_ext/priv-app", ["OplusNrMode", "BeidouMsgService"]),
    ("my_stock/app", ["CloudService", "SecurePay"]),
    ("my_stock/priv-app", ["SecurityGuard"]),
    ("my_product/app", ["AudioEffectCenter"]),
]
REF = {
    "system_ext/app": "TeleService", "system_ext/priv-app": "Settings",
    "my_stock/app": "Clock", "my_stock/priv-app": "PhoneManager",
    "my_product/app": "OplusCamera",
}
def norm_label(root, ref, label):
    n = 0
    for dp, dns, fns in os.walk(root):
        for nm in [dp] + [os.path.join(dp, x) for x in dns + fns]:
            try:
                cur = os.getxattr(nm, b"security.selinux", follow_symlinks=False)
            except OSError:
                cur = None
            if cur != label:
                try:
                    os.setxattr(nm, b"security.selinux", label, follow_symlinks=False); n += 1
                except OSError:
                    pass
    return n

for rel, names in RESTORE:
    for n in names:
        src = f"{D}/{rel}/{n}"
        dst = f"{S}/{rel}/{n}"
        if not os.path.exists(src):
            print("  [MISS-DONOR]", rel, n); continue
        if os.path.exists(dst):
            print("  [HAVE]", rel, n); continue
        rsync_tree(src, f"{S}/{rel}")
        # normalize selinux label to match the partition's existing app label
        refp = f"{S}/{rel}/{REF[rel]}"
        try:
            rl = os.getxattr(refp, b"security.selinux", follow_symlinks=False)
            if os.path.isdir(refp):
                for d2 in os.listdir(refp):
                    cand = os.path.join(refp, d2)
                    if os.path.isfile(cand):
                        rl = os.getxattr(cand, b"security.selinux", follow_symlinks=False); break
            ch = norm_label(dst, refp, rl)
            print("  [RESTORED]", rel, n, "label", rl.decode(), "relabeled", ch)
        except OSError as e:
            print("  [RESTORED]", rel, n, "label-norm skipped", e)

print("=== [4] Fingerprint prop ===")
out = rep_prop(S + "/my_product/build.prop", repl={"persist.sys.block.fingerprint": "false"})
print("  persist.sys.block.fingerprint:", [l for l in out if "block.fingerprint" in l])

print("=== [5] Weather lib: public.libraries + OppoWeather2 lib dir ===")
pl = S + "/system/etc/public.libraries.txt"
t = rb(pl).decode("utf-8", "ignore")
if "libprivate-constants-v3.so" not in t:
    if t and not t.endswith("\n"): t += "\n"
    t += "libprivate-constants-v3.so\n"
    wb(pl, t.encode("utf-8")); print("  added to public.libraries.txt")
else:
    print("  already in public.libraries.txt")
libsrc = S + "/system/lib64/libprivate-constants-v3.so"
libdst_dir = S + "/my_stock/app/OppoWeather2/lib/arm64"
os.makedirs(libdst_dir, exist_ok=True)
shutil.copyfile(libsrc, libdst_dir + "/libprivate-constants-v3.so")
os.chmod(libdst_dir + "/libprivate-constants-v3.so", 0o644)
os.chmod(S + "/my_stock/app/OppoWeather2/lib", 0o755)
os.chmod(libdst_dir, 0o755)
print("  copied libprivate-constants-v3.so -> OppoWeather2/lib/arm64")

print("=== [6] Battery capacity: cust power_profile.xml 6000 -> 3765 ===")
pp = S + "/my_product/cust/CN/etc/power_profile/power_profile.xml"
t = rb(pp).decode("utf-8", "ignore")
t2 = re.sub(r'(<item name="battery\.capacity">)\s*6000\s*(</item>)', r'\g<1>3765\g<2>', t)
if t2 != t:
    wb(pp, t2.encode("utf-8")); print("  battery.capacity 6000 -> 3765")
else:
    print("  battery.capacity already:", re.findall(r'battery\.capacity">[^<]+', t2))

print("=== [7] Strip wireless-charging features from 3 XMLs ===")
WL_RE = re.compile(r"onwirelesscharger|wirelesscharge\.support|wirelesschgwhenwired|wirelesschargingcoil\.position|wirelesscharging\.power|wireless_charge|wireless_reverse")
for rel in ["my_product/etc/extension/com.oplus.app-features.xml",
            "my_product/etc/extension/feature_com.android.battery.xml",
            "my_product/etc/permissions/com.oppo.features_allnet_android.xml"]:
    p = f"{S}/{rel}"
    t = rb(p).decode("utf-8", "ignore")
    lines = t.splitlines(keepends=True)
    kept = [l for l in lines if not WL_RE.search(l)]
    removed = len(lines) - len(kept)
    if removed:
        wb(p, "".join(kept).encode("utf-8"))
    print(f"  {rel}: removed {removed} lines")

print("=== [7b] Hide 潮汐引擎 (Trinity Engine) card: disable PhoneManager SUPERCOMPUTING actions ===")
pm = S + "/my_stock/priv-app/PhoneManager/PhoneManager.apk"
if os.path.exists(pm):
    zin = zipfile.ZipFile(pm)
    ent = zin.read("AndroidManifest.xml")
    cnt = 0
    for pat, rep in [(b"LANDING_SUPERCOMPUTING", b"XANDING_SUPERCOMPUTING"),
                     (b"L\x00A\x00N\x00D\x00I\x00N\x00G\x00_\x00S\x00U\x00P\x00E\x00R\x00",
                      b"X\x00A\x00N\x00D\x00I\x00N\x00G\x00_\x00S\x00U\x00P\x00E\x00R\x00")]:
        c = ent.count(pat); cnt += c; ent = ent.replace(pat, rep)
    print("  manifest action string patches:", cnt)
    if cnt:
        uns = "/tmp/pm_unsigned.apk"; al = "/tmp/pm_aligned.apk"; sg = "/tmp/pm_signed.apk"
        with zipfile.ZipFile(uns, "w") as zo:
            for it in zin.infolist():
                data = ent if it.filename == "AndroidManifest.xml" else zin.read(it.filename)
                zo.writestr(it, data)
        zin.close()
        AV = "/mnt/build/avium17"
        sh(f'{AV}/out/host/linux-x86/bin/zipalign -p -f 4 {uns} {al}')
        sh(f'{AV}/prebuilts/jdk/jdk21/linux-x86/bin/java -Djava.library.path={AV}/out/host/linux-x86/lib64 '
           f'-jar {AV}/out/host/linux-x86/framework/signapk.jar '
           f'<BUILD_KEYS_DIR>/release-keys/<REDACTED_KEY_FILE> <BUILD_KEYS_DIR>/release-keys/<REDACTED_KEY_FILE> {al} {sg}')
        shutil.copyfile(sg, pm)
        for junk in [pm + ".fsv_meta"]:
            if os.path.exists(junk): os.remove(junk)
        oat = S + "/my_stock/priv-app/PhoneManager/oat"
        if os.path.isdir(oat): shutil.rmtree(oat)
        print("  PhoneManager.apk re-signed, oat removed")
else:
    print("  [WARN] PhoneManager.apk missing")

print("=== [8] SELinux: op46b1_port access to battery/usb supply sysfs (vendor CIL) ===")
vcil = V + "/etc/selinux/vendor_sepolicy.cil"
t = rb(vcil).decode("utf-8", "ignore")
add = [
    "(allow op46b1_port vendor_sysfs_battery_supply (file (read open getattr ioctl)))",
    "(allow op46b1_port vendor_sysfs_battery_supply (dir (search read open getattr)))",
    "(allow op46b1_port vendor_sysfs_usb_supply (file (read open getattr ioctl)))",
    "(allow op46b1_port vendor_sysfs_usb_supply (dir (search read open getattr)))",
    "(allow op46b1_port vendor_sysfs_usbpd_device (file (read open getattr ioctl)))",
    "(allow op46b1_port sysfs_batteryinfo (file (read open getattr ioctl)))",
]
new = [a for a in add if a not in t]
if new:
    if not t.endswith("\n"): t += "\n"
    t += "; OP46B1 V6-P1.2 battery/usb sysfs rules\n" + "\n".join(new) + "\n"
    wb(vcil, t.encode("utf-8"))
print("  added", len(new), "vendor CIL lines")

print("=== [9] Final xattr sweep ===")
fixed = 0
for root, dflt in [(S, b"u:object_r:system_file:s0"), (V, b"u:object_r:vendor_file:s0")]:
    for dp, dns, fns in os.walk(root):
        for nm in ([""] if dp == root else []) + dns + fns:
            p = dp if nm == "" else os.path.join(dp, nm)
            try:
                os.getxattr(p, b"security.selinux", follow_symlinks=False)
            except OSError:
                try:
                    os.setxattr(p, b"security.selinux", dflt, follow_symlinks=False); fixed += 1
                except OSError:
                    pass
# ensure copied donor files have their original donor label (rsync -X should have brought it); check a few
print("  xattr fixed:", fixed)
print("P1_2_APPLY_DONE")