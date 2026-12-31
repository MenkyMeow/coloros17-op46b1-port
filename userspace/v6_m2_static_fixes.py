#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os, re, shutil, glob, sys

B = "/mnt/build/cos17_prep"
S = B + "/v6/sys_root"
V = B + "/v6/ven_root"

def rw(path, fn):
    s = open(path, encoding="utf-8", errors="surrogateescape").read()
    s2 = fn(s)
    assert s2 != s, "no change: " + path
    with open(path, "w", encoding="utf-8", errors="surrogateescape") as f:
        f.write(s2)
    print("UPDATED:", path)

# 1) sys_mm_swap_config.xml : disableHybSwapd="true"
p = S + "/my_stock/etc/extension/sys_mm_swap_config.xml"
s = open(p, encoding="utf-8", errors="surrogateescape").read()
if 'disableHybSwapd="false"' in s:
    rw(p, lambda x: x.replace('disableHybSwapd="false"', 'disableHybSwapd="true"', 1))
else:
    print("sys_mm_swap_config: disableHybSwapd not false ->", [l for l in s.splitlines() if "disableHybSwapd" in l][:1])

# 2) com.oplus.oplus-feature.xml : remove invalid AON features
p = S + "/my_product/etc/extension/com.oplus.oplus-feature.xml"
lines = open(p, encoding="utf-8", errors="surrogateescape").read().splitlines(keepends=True)
def is_aon(l):
    low = l.lower()
    return "oplus-feature" in low and ("aon_" in low or "aon_enable" in low or ".aon" in low)
drop = [l for l in lines if is_aon(l)]
if drop:
    keep = [l for l in lines if not is_aon(l)]
    open(p, "w", encoding="utf-8", errors="surrogateescape").writelines(keep)
    print("UPDATED:", p, "removed", len(drop), "AON feature lines")
    for l in drop: print("  -", l.strip())
else:
    print("no AON lines to remove in", p)

# 3) compatibility_matrix.device.xml : remove ILocAidlGnss HAL entry
p = S + "/system/etc/vintf/compatibility_matrix.device.xml"
s = open(p, encoding="utf-8", errors="surrogateescape").read()
pat = re.compile(r'\n[ \t]*<hal format="aidl">\s*\n\s*<name>vendor\.qti\.gnss</name>\s*\n\s*<version>[^<]*</version>\s*\n\s*<interface>\s*\n\s*<name>ILocAidlGnss</name>\s*\n\s*<instance>default</instance>\s*\n\s*</interface>\s*\n\s*</hal>')
if "ILocAidlGnss" in s:
    s2, n = pat.subn("", s)
    assert n == 1 and "ILocAidlGnss" not in s2, "gnss block removal failed n=%d" % n
    open(p, "w", encoding="utf-8", errors="surrogateescape").write(s2)
    print("UPDATED:", p, "removed vendor.qti.gnss/ILocAidlGnss hal block")
else:
    print("ILocAidlGnss already absent")

# 4) vendor init.qcom.rc : remove loc_launcher service block
p = V + "/etc/init/hw/init.qcom.rc"
s = open(p, encoding="utf-8", errors="surrogateescape").read()
if "loc_launcher" in s:
    pat = re.compile(r'\nservice loc_launcher /vendor/bin/loc_launcher\n(?:\s+(?:class|user|group|disabled|oneshot|seclabel|writepid|socket|capabilities|file|iopyfs)[^\n]*\n)*')
    s2, n = pat.subn("\n", s)
    assert n == 1 and "loc_launcher" not in s2, "loc_launcher removal failed n=%d" % n
    open(p, "w", encoding="utf-8", errors="surrogateescape").write(s2)
    print("UPDATED:", p, "removed loc_launcher service")
else:
    print("loc_launcher already absent")

# 5) remove mismatched display overlays (keep network.23821 + CarrierConfig*)
ov = S + "/my_product/overlay"
keep_names = {"framework_res_overlay.network.23821.apk"}
removed = []
for name in sorted(os.listdir(ov)):
    if name in keep_names: continue
    if name == "com.android.SystemUIResOverlay.23821.apk" or name == "oplus_framework_res_rro_oneplus.apk" or name.startswith("SystemUIFingerprintRes_17_0_New_"):
        os.unlink(os.path.join(ov, name)); removed.append(name)
print("REMOVED overlays:", len(removed))
for n in removed: print("  -", n)
for n in list(os.listdir(ov)):
    assert not n.startswith("CarrierConfigOverlay.") or os.path.exists(os.path.join(ov, n))

# 6) restore my_product/media/wallpapers from decouping_wallpaper assets
wp = S + "/my_product/media/wallpapers"
src = S + "/my_product/decouping_wallpaper"
if not os.path.isdir(wp):
    os.makedirs(wp, mode=0o755)
    os.chown(wp, 0, 0)
    for sub in ("default", "common"):
        d = os.path.join(wp, sub); os.makedirs(d, mode=0o755); os.chown(d, 0, 0)
    pairs = [
        (src + "/default/default_wallpaper.webp", wp + "/default/default_wallpaper.webp"),
        (src + "/default/default_wallpaper_lock.webp", wp + "/default/default_wallpaper_lock.webp"),
    ]
    for i in (1,2,3,4):
        pairs.append((src + f"/common/product_wallpaper{i}.webp", wp + f"/common/product_wallpaper{i}.webp"))
    for a, b in pairs:
        shutil.copyfile(a, b); os.chmod(b, 0o644); os.chown(b, 0, 0)
        print("WALLPAPER:", b, os.path.getsize(b))
else:
    print("wallpapers dir already exists:", os.listdir(wp))

print("STATIC_FIXES_DONE")
