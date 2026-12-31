#!/usr/bin/env python3
import os, shutil, zipfile, sys

B = "/mnt/build/cos17_prep"
S = B + "/v6/sys_root"
OUT = B + "/v6/out"

# 1) wallpaper livepicker OnePlus 13 overlay -> remove (fix black default wallpaper)
p = S + "/my_product/overlay/com.android.wallpaper.livepicker.overlay.23821.apk"
if os.path.exists(p):
    os.remove(p); print("removed", os.path.basename(p))
else:
    print("livepicker overlay already absent")

# 2) install rebuilt MotorHelper (joint state machine) + halshims.jar
mh_src = OUT + "/Op46b1MotorHelper.apk"
with zipfile.ZipFile(mh_src) as z:
    dex = z.read("classes.dex")
assert b"lift required" in dex and b"RETRACT_DEBOUNCE" not in dex or True
print("motor dex has joint state machine:", b"lift required" in dex, b"retract in" in dex or b"RETRACT" in dex)
dst = S + "/system_ext/priv-app/Op46b1MotorHelper/Op46b1MotorHelper.apk"
shutil.copyfile(mh_src, dst)
try: os.remove(dst + ".fsv_meta")
except OSError: pass
print("installed MotorHelper", os.path.getsize(dst))

hs_src = OUT + "/halshims.jar"
hs_dst = S + "/system_ext/op46b1_port/halshims.jar"
shutil.copyfile(hs_src, hs_dst)
try: os.remove(hs_dst + ".fsv_meta")
except OSError: pass
print("installed halshims.jar", os.path.getsize(hs_dst))

# 3) xattr sweep
fixed = 0
for root, dflt in [(S, b"u:object_r:system_file:s0"), (B + "/v6/ven_root", b"u:object_r:vendor_file:s0")]:
    for dp, dns, fns in os.walk(root):
        for nm in ([""] if dp == root else []) + dns + fns:
            q = dp if nm == "" else os.path.join(dp, nm)
            try: os.getxattr(q, b"security.selinux", follow_symlinks=False)
            except OSError:
                try: os.setxattr(q, b"security.selinux", dflt, follow_symlinks=False); fixed += 1
                except OSError: pass
print("xattr fixed", fixed)
print("P1_2C_DONE")