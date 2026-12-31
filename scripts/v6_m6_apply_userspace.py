#!/usr/bin/env python3
"""
V6-M6-RC Unified Native Userspace Deployment Script (Track A / B / C / D)
- Preserves exact file modes, root:root ownership, and SELinux xattrs.
- Zero service.sh / early.sh hacks.
- Zero hardcoded RAM/ROM sizes.
- Zero APK re-signing of PhoneManager / Settings / SystemUI / KeKeMarket.
"""
import os
import re
import shutil
import subprocess
from pathlib import Path

B = Path("/mnt/build/cos17_prep")
V6 = B / "v6"
S = V6 / "sys_root"
V = V6 / "ven_root"
OUT_M6 = V6 / "out_m6"
OUT_M5 = V6 / "out"
BK = V6 / "backup_m6"
BK.mkdir(parents=True, exist_ok=True)


def set_ctx(path: Path, ctx: str):
    subprocess.run(["setfattr", "-n", "security.selinux", "-v", ctx, str(path)], check=True)


def copy_with_ctx(src: Path, dst: Path, mode: int = 0o644, ctx: str = "u:object_r:system_file:s0"):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(str(src), str(dst))
    os.chown(str(dst), 0, 0)
    os.chmod(str(dst), mode)
    set_ctx(dst, ctx)


def get_ctx(path: Path) -> str:
    r = subprocess.run(["getfattr", "--only-values", "-n", "security.selinux", str(path)],
                       capture_output=True, text=True, check=True)
    return r.stdout.strip().rstrip("\x00")


def update_props(path: Path, updates: dict = None, deletes: list = None, backup_tag: str = ""):
    updates = updates or {}
    deletes = set(deletes or [])
    st = path.stat()
    orig_mode = st.st_mode & 0o777
    orig_ctx = get_ctx(path)
    if backup_tag:
        bk = BK / f"{backup_tag}.orig"
        if not bk.exists():
            shutil.copy2(str(path), str(bk))
    raw = path.read_text(encoding="utf-8", errors="replace")
    lines = raw.splitlines()
    out = []
    seen = set()
    removed = []
    changed = []
    for line in lines:
        m = re.match(r'^([^#=\s]+)=(.*)$', line)
        if m:
            k, v = m.group(1), m.group(2)
            if k in deletes:
                removed.append(f"{k}={v}")
                continue
            if k in updates:
                nv = updates[k]
                if v != nv:
                    changed.append(f"{k}: {v!r} -> {nv!r}")
                out.append(f"{k}={nv}")
                seen.add(k)
                continue
        out.append(line)
    for k, nv in updates.items():
        if k not in seen:
            out.append(f"{k}={nv}")
            changed.append(f"{k}: <NEW> -> {nv!r}")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    os.chown(str(path), 0, 0)
    os.chmod(str(path), orig_mode)
    set_ctx(path, orig_ctx)
    print(f"[PROP] {path.relative_to(V6)} (mode={oct(orig_mode)}, ctx={orig_ctx})")
    for c in changed:
        print(f"  MOD {c}")
    for r in removed:
        print(f"  DEL {r}")


def remove_xml_features(path: Path, names_to_remove: set):
    if not path.exists():
        return 0
    st = path.stat()
    orig_mode = st.st_mode & 0o777
    orig_ctx = get_ctx(path)
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
    out = []
    removed = 0
    for line in lines:
        hit = False
        for nm in names_to_remove:
            if f'name="{nm}"' in line:
                hit = True
                removed += 1
                break
        if not hit:
            out.append(line)
    if removed:
        path.write_text("".join(out), encoding="utf-8")
        os.chown(str(path), 0, 0)
        os.chmod(str(path), orig_mode)
        set_ctx(path, orig_ctx)
        print(f"[XML] {path.relative_to(V6)}: removed {removed} feature(s)")
    return removed


# ------------------------------------------------------------------
# TRACK A: IMS JNI fix + Unmodified PhoneManager.apk + hide 潮汐引擎
# ------------------------------------------------------------------
print("\n=== TRACK A ===")
copy_with_ctx(OUT_M6 / "libimsmedia_jni.so", S / "system_ext/lib64/libimsmedia_jni.so",
              mode=0o644, ctx="u:object_r:system_lib_file:s0")
print("[A1] Deployed Avium17 libimsmedia_jni.so (34488 B)")

donor_pm = B / "work/unpacked/my_stock/my_stock/priv-app/PhoneManager/PhoneManager.apk"
pm_dir = S / "my_stock/priv-app/PhoneManager"
copy_with_ctx(donor_pm, pm_dir / "PhoneManager.apk", mode=0o644, ctx="u:object_r:system_file:s0")
for stale in [pm_dir / "oat", pm_dir / "PhoneManager.apk.fsv_meta"]:
    if stale.is_dir():
        shutil.rmtree(stale)
        print(f"[A2] Removed stale {stale}")
    elif stale.exists():
        stale.unlink()
        print(f"[A2] Removed stale {stale}")
print("[A2/A3] Restored unmodified donor PhoneManager.apk (official OPPO v3.0/v3.1 cert)")

sc_json = S / "my_product/etc/super_computing_config.json"
if sc_json.exists():
    shutil.copy2(str(sc_json), str(BK / "super_computing_config.json.orig"))
    sc_json.unlink()
    print("[A3] Removed my_product/etc/super_computing_config.json (hides flagship SuperComputing card)")

# ------------------------------------------------------------------
# TRACK B: 22 ColorOS 17 FOD overlays + iconnumber=1 + transparent corner overlay
# ------------------------------------------------------------------
print("\n=== TRACK B ===")
fp_dst = S / "my_product/overlay"
copied_fp = 0
for apk in sorted((OUT_M6 / "fp_overlays").glob("SystemUIFingerprintRes_17_0_New_*.apk")):
    copy_with_ctx(apk, fp_dst / apk.name, mode=0o644, ctx="u:object_r:system_file:s0")
    copied_fp += 1
assert copied_fp == 22, f"Expected 22 FP overlays, copied {copied_fp}"
print(f"[B1b] Deployed {copied_fp} ColorOS 17 fingerprint icon/press overlays to my_product/overlay/")

copy_with_ctx(OUT_M6 / "Op46b1SystemUIOverlay.apk", S / "product/overlay/Op46b1SystemUIOverlay.apk",
              mode=0o644, ctx="u:object_r:system_file:s0")
print("[B2] Deployed Op46b1SystemUIOverlay.apk v2 (transparent 1x1 rounded corners + 5 Aperture strings)")

# ------------------------------------------------------------------
# TRACK C: Decoder-output-only UBWC disable (libqcodec2_v4l2codec.so + rotator)
# ------------------------------------------------------------------
print("\n=== TRACK C ===")
copy_with_ctx(OUT_M6 / "lib/libqcodec2_v4l2codec.so", V / "lib/libqcodec2_v4l2codec.so",
              mode=0o644, ctx="u:object_r:vendor_file:s0")
print("[C] Deployed patched ven_root/lib/libqcodec2_v4l2codec.so (linear VENUS/P010 output)")

# Ensure M5 patched libgrallocutils.so remain deployed
copy_with_ctx(OUT_M5 / "lib64/libgrallocutils.so", V / "lib64/libgrallocutils.so",
              mode=0o644, ctx="u:object_r:same_process_hal_file:s0")
copy_with_ctx(OUT_M5 / "lib/libgrallocutils.so", V / "lib/libgrallocutils.so",
              mode=0o644, ctx="u:object_r:same_process_hal_file:s0")
print("[C] Verified patched 64/32-bit libgrallocutils.so deployed")

update_props(
    V / "build.prop",
    updates={
        "vendor.display.disable_rotator_ubwc": "1",
        "vendor.gralloc.disable_ubwc": "0",
        "ro.surface_flinger.has_wide_color_display": "false",
        "ro.surface_flinger.use_color_management": "false",
        "ro.surface_flinger.has_HDR_display": "false",
        "vendor.usb.use_gadget_hal": "1",
        "debug.hwui.renderer": "skiavk",
    },
    backup_tag="vendor_build.prop",
)

# ------------------------------------------------------------------
# TRACK D: Full De-OnePlus, dynamic RAM/ROM, Pocket Mistouch override, 5G/AfterSale/Warranty cleanup
# ------------------------------------------------------------------
print("\n=== TRACK D ===")
# D1: system_ext/etc/build.prop
update_props(
    S / "system_ext/etc/build.prop",
    updates={"ro.oplus.image.system_ext.brand": "oppo"},
    backup_tag="system_ext_build.prop",
)

# D1: my_manifest/build.prop (De-OnePlus + dynamic RAM/ROM + FOD iconnumber=1)
fp_oppo = "OPPO/PCAM00/OP46B1:17/CP2A.260605.016/V.5111b2a-299a98e-299a6d3:user/release-keys"
update_props(
    S / "my_manifest/build.prop",
    updates={
        "ro.product.vendor.brand": "OPPO",
        "ro.product.odm.brand": "OPPO",
        "ro.product.bootimage.brand": "OPPO",
        "ro.product.manufacturer": "OPPO",
        "ro.product.vendor.manufacturer": "OPPO",
        "ro.product.odm.manufacturer": "OPPO",
        "ro.product.bootimage.manufacturer": "OPPO",
        "ro.product.vendor.device": "OP46B1",
        "ro.product.odm.device": "OP46B1",
        "ro.product.bootimage.device": "OP46B1",
        "ro.build.fingerprint": fp_oppo,
        "ro.vendor.build.fingerprint": fp_oppo,
        "ro.odm.build.fingerprint": fp_oppo,
        "ro.bootimage.build.fingerprint": fp_oppo,
        "ro.vendor.oplus.market.enname": "OPPO Reno",
        "ro.oplus.image.my_stock.type": "domestic_OPPO",
        "ro.oplus.image.my_preload.type": "domestic_18097_OPPO_CN_ALLNET",
        "persist.vendor.fingerprint.optical.iconnumber": "1",
        "persist.vendor.fingerprint.optical.iconlocation": "306",
        "persist.vendor.fingerprint.optical.iconsize": "196",
        "persist.vendor.fingerprint.optical.sensorlocation": "306",
    },
    deletes=["ro.oplus.ram.size", "ro.oplus.rom.size"],
    backup_tag="my_manifest_build.prop",
)

# D1: my_product/build.prop (De-OnePlus + OPPO ringtone + FOD iconnumber=1 + keep red-lines)
update_props(
    S / "my_product/build.prop",
    updates={
        "ro.com.google.clientidbase": "android-oppo",
        "ro.config.ringtone": "Breeze.ogg",
        "ro.config.ringtone_sim2": "Calm.ogg",
        "persist.vendor.fingerprint.optical.iconnumber": "1",
        "persist.vendor.fingerprint.optical.iconlocation": "306",
        "persist.vendor.fingerprint.optical.iconsize": "196",
        "persist.vendor.fingerprint.optical.sensorlocation": "306",
        "persist.sys.oplus.anim_level": "3",
        "ro.oplus.gaussianlevel": "3",
        "ro.sf.lcd_density": "480",
        "ro.oplus.density.fhd_default": "480",
    },
    deletes=["ro.oplus.ram.size", "ro.oplus.rom.size"],
    backup_tag="my_product_build.prop",
)

# D1: my_stock/build.prop (De-OnePlus + OPPO ringtones)
update_props(
    S / "my_stock/build.prop",
    updates={
        "ro.oplus.image.my_stock.type": "domestic_OPPO",
        "ro.config.ringtone": "Breeze.ogg",
        "ro.config.ringtone_sim2": "Calm.ogg",
    },
    deletes=["ro.oplus.ram.size", "ro.oplus.rom.size"],
    backup_tag="my_stock_build.prop",
)

# D3: Native component-override XML to disable Pocket Mistouch Settings entry
comp_xml = S / "system_ext/etc/sysconfig/op46b1_component_overrides.xml"
comp_xml.parent.mkdir(parents=True, exist_ok=True)
comp_xml.write_text(
    '<?xml version="1.0" encoding="utf-8"?>\n'
    '<config>\n'
    '    <!-- OP46B1 V6-M6-RC: Hide Pocket Mistouch Prevention (no top-bezel prox sensor layout) -->\n'
    '    <component-override package="com.android.systemui">\n'
    '        <component class="com.oplus.systemui.preventmode.KeyguardPreventModeSettingActivity" enabled="false" />\n'
    '    </component-override>\n'
    '</config>\n',
    encoding="utf-8",
)
os.chown(str(comp_xml), 0, 0)
os.chmod(str(comp_xml), 0o644)
set_ctx(comp_xml, "u:object_r:system_file:s0")
print(f"[D3] Wrote {comp_xml.relative_to(V6)}")

# D4: Remove 5G / AfterSale / Warranty / VIP URL / RegService features
remove_xml_features(
    S / "my_product/etc/extension/com.oplus.oplus-feature.xml",
    {
        "oplus.software.radio.support_5g",
        "oplus.software.radio.smart5g_sa_enabled",
        "oplus.software.radio.smart5g_Low_Power_control",
        "oplus.software.radio.smart5g_speed_control",
        "oplus.software.radio.smart5g_game_latency_check",
    },
)
remove_xml_features(
    S / "my_region/etc/extension/com.oplus.oplus-feature.xml",
    {"oplus.software.radio.light_smart5g_enabled"},
)
for p in sorted(list((S / "my_product/etc/extension").glob("*/carrierReady/com.oplus.oplus-feature.xml"))
                + list((S / "my_region/etc/extension").glob("*/carrierReady/com.oplus.oplus-feature.xml"))):
    remove_xml_features(p, {"oplus.software.radio.icon_nrad_5ga"})

remove_xml_features(
    S / "my_region/etc/extension/com.oplus.app-features.xml",
    {
        "com.android.systemui.after_sale_notice",
        "com.oplus.regservice.all_client",
    },
)
remove_xml_features(
    S / "my_stock/etc/extension/com.oplus.app-features.xml",
    {
        "com.android.settings.app_member_url",
        "com.android.settings.app_member_token_url",
        "com.android.settings.film_service_url",
        "com.finshell.wallet.official_warranty_url",
    },
)

print("\n[OK] V6-M6-RC userspace changes applied successfully.")
