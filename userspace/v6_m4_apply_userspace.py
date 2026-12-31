#!/usr/bin/env python3
import os, re, shutil, subprocess, zipfile
from pathlib import Path

B = Path("/mnt/build/cos17_prep")
S = B / "v6/sys_root"
V = B / "v6/ven_root"
OUT = B / "v6/out"
UNP_STOCK = B / "work/unpacked/my_stock/my_stock"
UNP_PROD = B / "work/unpacked/my_product/my_product"

def set_ctx(path, ctx="u:object_r:system_file:s0"):
    p = str(path)
    if os.path.islink(p):
        subprocess.run(["chcon", "-h", ctx, p], check=False)
    else:
        subprocess.run(["chcon", ctx, p], check=False)

def set_ctx_tree(root, ctx="u:object_r:system_file:s0"):
    for dp, dns, fns in os.walk(root):
        set_ctx(dp, ctx)
        for nm in dns + fns:
            set_ctx(os.path.join(dp, nm), ctx)

def write_file(path, content, mode=0o644, ctx="u:object_r:system_file:s0"):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    os.chmod(path, mode)
    set_ctx(path, ctx)

def update_props(path, updates, deletes=(), ctx=None):
    path = Path(path)
    if not path.exists():
        print(f"[WARN] missing prop file: {path}")
        return
    if ctx is None:
        try:
            ctx = os.getxattr(str(path), "security.selinux").decode().rstrip("\x00")
        except OSError:
            ctx = "u:object_r:system_file:s0"
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    out, seen, del_set = [], set(), set(deletes)
    for l in lines:
        s = l.strip()
        if s and not s.startswith("#") and "=" in s:
            k = s.split("=", 1)[0].strip()
            if k in del_set:
                continue
            if k in updates:
                if k not in seen:
                    out.append(f"{k}={updates[k]}")
                    seen.add(k)
                continue
        out.append(l)
    for k, v in updates.items():
        if k not in seen:
            out.append(f"{k}={v}")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    set_ctx(path, ctx)
    print(f"[PROP] updated {path.relative_to(B)} (+{len(updates)} -{len(deletes)})")

def edit_xml_lines(path, remove_substrings=(), add_before_closing=(), closing_tag="</extend_features>"):
    path = Path(path)
    if not path.exists():
        print(f"[WARN] missing xml: {path}")
        return
    try:
        ctx = os.getxattr(str(path), "security.selinux").decode().rstrip("\x00")
    except OSError:
        ctx = "u:object_r:system_file:s0"
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    out = [l for l in lines if not any(sub in l for sub in remove_substrings)]
    text = "\n".join(out)
    for snippet in add_before_closing:
        key = snippet.split('"')[1] if '"' in snippet else snippet
        if key not in text:
            text = text.replace(closing_tag, f"    {snippet}\n{closing_tag}", 1)
    path.write_text(text + "\n", encoding="utf-8")
    set_ctx(path, ctx)
    print(f"[XML] updated {path.relative_to(B)}")

# ------------------------------------------------------------------
# 1. P0-2: Remove broken Op46b1DisplayRRO.apk & deploy consolidated Op46b1FrameworkOverlay.apk
# ------------------------------------------------------------------
bad_rro = S / "my_product/overlay/Op46b1DisplayRRO.apk"
if bad_rro.exists():
    bad_rro.unlink()
    print("[RM] removed STATE_NO_IDMAP Op46b1DisplayRRO.apk")

fwov_dst = S / "product/overlay/Op46b1FrameworkOverlay.apk"
shutil.copy2(OUT / "Op46b1FrameworkOverlay.apk", fwov_dst)
os.chmod(fwov_dst, 0o644)
set_ctx(fwov_dst, "u:object_r:system_file:s0")
print("[DEPLOY] updated product/overlay/Op46b1FrameworkOverlay.apk (consolidated display + 3.5mm + NTP)")

# ------------------------------------------------------------------
# 2. P0-3a & P0-3b: Left-top black dot cutout mask + UBWC disable + color management
# ------------------------------------------------------------------
update_props(
    S / "my_product/build.prop",
    updates={
        "ro.oplus.display.screenhole.positon": "0,0:0,0",
        "ro.oppo.screenhole.positon": "0,0:0,0",
        "ro.oplus.display.rc.size": "100,100,100,100",
        "persist.sys.oplus.anim_level": "3",
        "debug.systemui.gaussblur_level": "3",
        "ro.sf.lcd_density": "480",
        "ro.oplus.density.fhd_default": "480",
        "ro.oplus.feiniunas.support": "true",
        "persist.sys.oplus.disableTurboPocket": "1",
    },
    deletes=("ro.oplus.display.colormode.vivid",),
)

update_props(
    V / "build.prop",
    updates={
        "vendor.gralloc.disable_ubwc": "1",
        "ro.surface_flinger.has_wide_color_display": "true",
        "ro.surface_flinger.use_color_management": "true",
        "ro.surface_flinger.has_HDR_display": "false",
        "vendor.usb.use_gadget_hal": "1",
        "debug.hwui.renderer": "skiavk",
    },
)

# ------------------------------------------------------------------
# 3. Restore light_animator + Feiniu NAS + hide 逍遥游 in app-features & oplus-feature
# ------------------------------------------------------------------
edit_xml_lines(
    S / "my_product/etc/extension/com.oplus.app-features.xml",
    remove_substrings=(
        "com.android.launcher.light_animator",
        "com.redteamobile.roaming",
        "feature_is_support_feiniu_nas",
    ),
    add_before_closing=(
        '<app_feature name="com.android.launcher.light_animator"/>',
        '<app_feature name="com.coloros.gallery3d.feature_is_support_feiniu_nas" args="boolean:true"/>',
        '<app_feature name="feature_is_support_feiniu_nas" args="boolean:true"/>',
    ),
    closing_tag="</extend_features>",
)

edit_xml_lines(
    S / "my_product/etc/extension/com.oplus.oplus-feature.xml",
    remove_substrings=("feature_is_support_feiniu_nas", "oplus.software.pocket_mode"),
    add_before_closing=('<oplus-feature name="feature_is_support_feiniu_nas"/>',),
    closing_tag="</oplus-config>",
)

# ------------------------------------------------------------------
# 4. P1-6: Clean fake hardware settings (FHD+/QHD+, sharpness_switch, dual_sta, 逍遥游)
# ------------------------------------------------------------------
df_xml = S / "my_product/etc/permissions/oplus.product.display_features.xml"
if df_xml.exists():
    txt = df_xml.read_text(encoding="utf-8", errors="replace")
    ctag = "</oplus-config>" if "</oplus-config>" in txt else "</permissions>"
    edit_xml_lines(
        df_xml,
        remove_substrings=(
            "oplus.software.display.resolution_switch_support",
            "oplus.software.app_resolution_switch",
            "oplus.software.display.sharpness_switch",
            "oplus.software.display.dcbacklight_support",
        ),
        add_before_closing=('<oplus-feature name="oplus.software.display.dcbacklight_support"/>',),
        closing_tag=ctag,
    )

for conn_rel in (
    "my_product/etc/permissions/com.oplus.product.connectivity.common.features.xml",
    "my_product/etc/permissions/oplus.features.connectivity.xml",
):
    p = S / conn_rel
    if p.exists():
        edit_xml_lines(p, remove_substrings=("oplus.software.wlan.dual_sta",))

for roam_rel in (
    "my_product/etc/launcher/default_workspace.xml",
    "my_product/etc/sys_touch_preload_config.xml",
    "my_product/etc/sys_resolution_switch_config.xml",
):
    p = S / roam_rel
    if p.exists():
        edit_xml_lines(p, remove_substrings=("com.redteamobile.roaming",))

# ------------------------------------------------------------------
# 5. P1-6b: Fix bootanimation.zip & rbootanimation.zip (stock 1080x359 centered with g header)
# ------------------------------------------------------------------
for zname in ("bootanimation.zip", "rbootanimation.zip"):
    src_z = UNP_PROD / "media/bootanimation" / zname
    dst_z = S / "my_product/media/bootanimation" / zname
    if src_z.exists():
        tmp = Path(f"/tmp/m4_{zname}")
        with zipfile.ZipFile(src_z, "r") as zin, zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_STORED) as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "desc.txt":
                    txt = data.decode("utf-8", errors="replace")
                    txt = re.sub(r"^g\s+\d+\s+\d+\s+\d+\s+\d+\s+\d+.*$", "g 1080 359 0 990 60", txt, flags=re.M)
                    data = txt.encode("utf-8")
                zi = zipfile.ZipInfo(item.filename, date_time=item.date_time)
                zi.compress_type = zipfile.ZIP_STORED
                zout.writestr(zi, data)
        shutil.move(str(tmp), str(dst_z))
        os.chmod(dst_z, 0o644)
        set_ctx(dst_z, "u:object_r:system_file:s0")
        print(f"[FIX] repacked stock {zname} -> g 1080 359 0 990 60 (ZIP_STORED)")

# ------------------------------------------------------------------
# 6. P1-7a: Fix media_codecs.xml (no duplicate dolby include) & media_codecs_performance.xml
# ------------------------------------------------------------------
write_file(
    V / "etc/media_codecs.xml",
    """<?xml version="1.0" encoding="utf-8" ?>
<MediaCodecs>
    <Include href="media_codecs_c2.xml" />
</MediaCodecs>
""",
    mode=0o644,
    ctx="u:object_r:vendor_configs_file:s0",
)

perf_c2 = V / "etc/media_codecs_performance_c2.xml"
perf_top = V / "etc/media_codecs_performance.xml"
if perf_c2.exists():
    shutil.copy2(perf_c2, perf_top)
    os.chmod(perf_top, 0o644)
    set_ctx(perf_top, "u:object_r:vendor_configs_file:s0")
    print("[VEN] copied media_codecs_performance_c2.xml -> media_codecs_performance.xml")

# ------------------------------------------------------------------
# 7. Supplemental: NXP eSE / OMAPI / Mifare permission XMLs + Restore KeKeMarket verbatim
# ------------------------------------------------------------------
for fname, feat in (
    ("android.hardware.se.omapi.ese.xml", "android.hardware.se.omapi.ese"),
    ("android.hardware.nfc.ese.xml", "android.hardware.nfc.ese"),
    ("com.nxp.mifare.xml", "com.nxp.mifare"),
):
    write_file(
        V / "etc/permissions" / fname,
        f'<?xml version="1.0" encoding="utf-8"?>\n<permissions>\n    <feature name="{feat}" />\n</permissions>\n',
        mode=0o644,
        ctx="u:object_r:vendor_configs_file:s0",
    )
print("[VEN] added eSE/OMAPI/Mifare permission XMLs")

km_src = UNP_STOCK / "priv-app/KeKeMarket"
km_dst = S / "my_stock/priv-app/KeKeMarket"
if km_src.exists():
    if km_dst.exists():
        shutil.rmtree(km_dst)
    shutil.copytree(km_src, km_dst)
    set_ctx_tree(km_dst, "u:object_r:system_file:s0")
    print("[RESTORE] KeKeMarket (com.heytap.market) restored verbatim (original signature!)")

# Ensure TasWallet (standalone Card Pack) stays intact
assert (S / "my_stock/app/TasWallet/TasWallet.apk").exists(), "TasWallet.apk missing!"
print("[KEEP] TasWallet (standalone card pack) intact")

# ------------------------------------------------------------------
# 8. Deploy updated halshims.jar & Op46b1MotorHelper.apk
# ------------------------------------------------------------------
shutil.copy2(OUT / "halshims.jar", S / "system_ext/op46b1_port/halshims.jar")
os.chmod(S / "system_ext/op46b1_port/halshims.jar", 0o644)
set_ctx(S / "system_ext/op46b1_port/halshims.jar", "u:object_r:system_file:s0")

shutil.copy2(OUT / "Op46b1MotorHelper.apk", S / "system_ext/priv-app/Op46b1MotorHelper/Op46b1MotorHelper.apk")
os.chmod(S / "system_ext/priv-app/Op46b1MotorHelper/Op46b1MotorHelper.apk", 0o644)
set_ctx(S / "system_ext/priv-app/Op46b1MotorHelper/Op46b1MotorHelper.apk", "u:object_r:system_file:s0")
print("[DEPLOY] updated halshims.jar (DC + IOplusNfc) & Op46b1MotorHelper.apk (freefall)")

# ------------------------------------------------------------------
# 9. Update service.sh (ChargeAlertService off, 逍遥游 off, global safe ad-removal)
# ------------------------------------------------------------------
svc_p = S / "system_ext/op46b1_port/service.sh"
svc_s = svc_p.read_text(encoding="utf-8")
m4_block = """
# V6-M4: Disable false-positive USB moisture/debris alert (com.oplus.battery id=39)
pm disable-user --user 0 com.oplus.battery/com.oplus.powermanager.wirelesscharg.ChargeAlertService 2>/dev/null || true

# V6-M4: Hide 逍遥游 (redteamobile roaming)
pm disable-user --user 0 com.redteamobile.roaming 2>/dev/null || true

# V6-M4: Global safe ad-removal defaults (no core APK re-signing, KeKeMarket downloads intact)
settings put secure oplus_customize_ad_switch 0 2>/dev/null || true
settings put system oplus_customize_cta_user_experience 0 2>/dev/null || true
settings put secure key_personalized_recommendation 0 2>/dev/null || true
settings put secure personalized_ad_enabled 0 2>/dev/null || true
settings put system oppo_personalized_recommendation 0 2>/dev/null || true
settings put secure oplus_customize_hot_search_enable 0 2>/dev/null || true
settings put secure oplus_customize_app_recommend_enable 0 2>/dev/null || true
settings put secure search_recommend_switch 0 2>/dev/null || true
settings put secure commercial_push_switch 0 2>/dev/null || true
for adpkg in com.opos.ads com.heytap.advert com.oplus.commercial; do
    pm disable-user --user 0 "$adpkg" 2>/dev/null || true
done
"""
if "ChargeAlertService" not in svc_s:
    write_file(svc_p, svc_s + m4_block, mode=0o755, ctx="u:object_r:system_file:s0")
    print("[SVC] updated service.sh with M4 ChargeAlertService/roaming/ad-removal")

# ------------------------------------------------------------------
# 10. Ensure /system/etc/hosts unblocks KeKeMarket/api.open.oppomobile.com for store downloads while blocking ad/RUS domains
# ------------------------------------------------------------------
hosts_p = S / "system/etc/hosts"
if hosts_p.exists():
    hs = hosts_p.read_text(encoding="utf-8", errors="replace")
    hs = hs.replace("0.0.0.0 api.open.oppomobile.com\n", "")
    write_file(hosts_p, hs, mode=0o644, ctx="u:object_r:system_file:s0")
    print("[HOSTS] ensured api.open.oppomobile.com is unblocked for KeKeMarket downloads")

print("V6_M4_APPLY_USERSPACE_DONE")
