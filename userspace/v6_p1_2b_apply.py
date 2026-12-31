#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""V6-P1.2b: USB configfs/adb boot fix + V5 known-good carrier-config overlays."""
import os, re, shutil, subprocess

B = "/mnt/build/cos17_prep"
S = B + "/v6/sys_root"
V = B + "/v6/ven_root"
W5 = B + "/work/stage5_v5_work/sys_root"

def rb(p):
    with open(p, "rb") as f: return f.read()

def wb(p, data):
    with open(p, "r+b") as f:
        f.seek(0); f.write(data); f.truncate()

def rep_prop(p, repl=None, upsert=None, remove_lines=None):
    txt = rb(p).decode("utf-8", "ignore")
    out, seen = [], set()
    repl = repl or {}; upsert = upsert or {}
    rem = [re.compile(x) for x in (remove_lines or [])]
    for ln in txt.splitlines():
        if any(r.search(ln) for r in rem): continue
        s = ln.strip()
        if s and not s.startswith("#") and "=" in s:
            k = s.split("=", 1)[0].strip()
            if k in repl: out.append(f"{k}={repl[k]}"); seen.add(k); continue
            if k in upsert:
                if k in seen: continue
                out.append(f"{k}={upsert[k]}"); seen.add(k); continue
        out.append(ln)
    for k, v in repl.items():
        if k not in seen: out.append(f"{k}={v}"); seen.add(k)
    for k, v in upsert.items():
        if k not in seen: out.append(f"{k}={v}"); seen.add(k)
    wb(p, ("\n".join(out) + "\n").encode("utf-8"))

print("=== [1] USB: align vendor.usb.use_gadget_hal=0 (sys.usb.configfs -> 1) + persist.sys.usb.config=mtp,adb ===")
vp = V + "/build.prop"
t = rb(vp).decode("utf-8", "ignore")
assert "vendor.usb.use_gadget_hal=1" in t, "expected use_gadget_hal=1 in vendor build.prop"
rep_prop(vp, repl={"vendor.usb.use_gadget_hal": "0"})
print("  vendor.usb.use_gadget_hal:", [l for l in rb(vp).decode().splitlines() if "use_gadget_hal" in l])

rep_prop(S + "/my_product/build.prop", upsert={"persist.sys.usb.config": "mtp,adb"})
rep_prop(S + "/product/etc/build.prop", repl={"persist.sys.usb.config": "mtp,adb"}, upsert={"persist.sys.usb.config": "mtp,adb"})
for f in ["my_product/build.prop", "product/etc/build.prop"]:
    print(" ", f, [l for l in rb(S + "/" + f).decode().splitlines() if "usb.config" in l])

rc = S + "/product/etc/init/zz_op46b1_port.rc"
t = rb(rc).decode("utf-8", "ignore")
blk = "\non early-boot\n    setprop persist.sys.usb.config mtp,adb\n    setprop sys.usb.configfs 1\n"
if "sys.usb.configfs 1" not in t:
    t = t.rstrip("\n") + "\n" + blk
    wb(rc, t.encode("utf-8"))
    print("  zz_op46b1_port.rc: added early-boot USB defaults")
else:
    print("  zz_op46b1_port.rc: already has early-boot block")

print("=== [2] Carrier config overlays: swap to V5 known-good builds ===")
for rel in ["my_product/overlay/CarrierConfigOverlay.platform.8750C.apk",
            "product/overlay/OplusCarrierConfig.apk"]:
    src = f"{W5}/{rel}"; dst = f"{S}/{rel}"
    if os.path.exists(src) and os.path.exists(dst):
        tmp = dst + ".new"
        shutil.copyfile(src, tmp)
        os.chmod(tmp, 0o644)
        # preserve the destination's selinux xattr
        try:
            lbl = os.getxattr(dst, b"security.selinux", follow_symlinks=False)
            os.setxattr(tmp, b"security.selinux", lbl, follow_symlinks=False)
        except OSError:
            pass
        os.replace(tmp, dst)
        print("  swapped", rel)
    else:
        print("  [WARN] missing", rel, os.path.exists(src), os.path.exists(dst))

print("=== [3] xattr sweep ===")
fixed = 0
for root, dflt in [(S, b"u:object_r:system_file:s0"), (V, b"u:object_r:vendor_file:s0")]:
    for dp, dns, fns in os.walk(root):
        for nm in ([""] if dp == root else []) + dns + fns:
            p = dp if nm == "" else os.path.join(dp, nm)
            try: os.getxattr(p, b"security.selinux", follow_symlinks=False)
            except OSError:
                try: os.setxattr(p, b"security.selinux", dflt, follow_symlinks=False); fixed += 1
                except OSError: pass
print("  xattr fixed", fixed)
print("P1_2B_APPLY_DONE")