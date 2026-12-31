#!/usr/bin/env python3
import os, re, shutil, subprocess, zipfile
from pathlib import Path

B = Path("/mnt/build/cos17_prep")
S = B / "v6/sys_root"
V = B / "v6/ven_root"
OUT = B / "v6/out"
AV = Path("/mnt/build/avium17")

def get_ctx(path, default="u:object_r:system_file:s0"):
    try:
        return os.getxattr(str(path), "security.selinux", follow_symlinks=False).decode().rstrip("\x00")
    except OSError:
        return default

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

def write_file(path, content, mode=0o644, ctx=None):
    path = Path(path)
    if ctx is None:
        ctx = get_ctx(path) if path.exists() else "u:object_r:system_file:s0"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    os.chmod(path, mode)
    set_ctx(path, ctx)

def copy_with_ctx(src, dst, mode=0o644, ctx="u:object_r:system_file:s0"):
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    os.chmod(dst, mode)
    set_ctx(dst, ctx)

def update_props(path, updates, deletes=(), ctx=None):
    path = Path(path)
    if not path.exists():
        print(f"[WARN] missing prop file: {path}")
        return
    if ctx is None:
        ctx = get_ctx(path)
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
    print(f"[PROP] {path.relative_to(B)} (+{len(updates)} -{len(deletes)})")

def prune_xml_blocks(path, keywords):
    """Safely remove XML blocks (<privapp-permissions>, <default-grant-permissions>) or single-line tags matching keywords."""
    path = Path(path)
    if not path.exists():
        return 0
    ctx = get_ctx(path)
    orig = path.read_text(encoding="utf-8", errors="replace")
    txt = orig
    removed = 0
    for kw in sorted(keywords, key=len, reverse=True):
        # Remove multi-line <privapp-permissions package="kw"...>...</privapp-permissions>
        for tag in ("privapp-permissions", "default-grant-permissions"):
            pat = re.compile(rf'[ \t]*<{tag}\s+package="{re.escape(kw)}"[^>]*>.*?</{tag}>\s*\n?', re.DOTALL)
            txt, n = pat.subn("", txt)
            removed += n
            pat2 = re.compile(rf'[ \t]*<{tag}\s+package="{re.escape(kw)}"[^/>]*/>\s*\n?')
            txt, n2 = pat2.subn("", txt)
            removed += n2
        # Remove single-line tags containing kw
        new_lines = []
        for line in txt.splitlines(keepends=True):
            if kw in line and ("<" in line and ">" in line):
                st = line.lstrip()
                if st.startswith(("<privapp-permissions", "<default-grant-permissions")):
                    new_lines.append(line)
                    continue
                removed += 1
                continue
            new_lines.append(line)
        txt = "".join(new_lines)
    if txt != orig:
        path.write_text(txt, encoding="utf-8")
        set_ctx(path, ctx)
        print(f"[XML-PRUNE] {path.relative_to(B)} (-{removed})")
    return removed

# ------------------------------------------------------------------
# 1. Arch Rule 1: Abolish service.sh & early.sh -> native init.op46b1_port.rc
# ------------------------------------------------------------------
for sc in ("service.sh", "early.sh"):
    p = S / "system_ext/op46b1_port" / sc
    if p.exists():
        p.unlink()
        print(f"[RM] abolished {p.relative_to(B)}")

init_rc = """# OP46B1 ColorOS 17 V6-M5 native runtime (service.sh & early.sh abolished)
on post-fs-data
    mkdir /data/misc/op46b1_port 0770 root root
    mkdir /data/misc/op46b1_port/cryptoeng 0700 root root
    mkdir /dev/stune/top-app 0755 system system
    mkdir /dev/stune/foreground 0755 system system
    mkdir /dev/stune/background 0755 system system
    mkdir /dev/stune/rt 0755 system system
    mkdir /dev/cpuset/oiface_bg 0755 system system
    mkdir /dev/cpuset/oiface_fg 0755 system system
    # UFS 2.1 native queue tuning (4.19 uses deadline)
    write /sys/block/sda/queue/scheduler deadline
    write /sys/block/sda/queue/rq_affinity 2
    write /sys/block/sda/queue/read_ahead_kb 256
    write /sys/block/sde/queue/scheduler deadline
    write /sys/block/sde/queue/rq_affinity 2
    write /sys/block/sde/queue/read_ahead_kb 256
    # Network qdisc / congestion control
    write /proc/sys/net/core/default_qdisc fq_codel
    write /proc/sys/net/ipv4/tcp_congestion_control bbr
    # Clean initial panel states
    write /sys/devices/platform/soc/soc:qcom,dsi-display-primary/dc 0
    write /sys/devices/platform/soc/soc:qcom,dsi-display-primary/hbm 0
    write /sys/devices/platform/soc/soc:qcom,dsi-display-primary/fingerprint_hbm 0
    write /sys/devices/platform/soc/soc:qcom,dsi-display-primary/fingerprint_idle_hbm 0

on boot
    # Persistent DC dimming & UDFPS HBM bridge permissions (V6-M5 native)
    chown system system /sys/kernel/oplus_display/hbm
    chown system system /sys/kernel/oplus_display/dimlayer_hbm
    chown system system /sys/kernel/oplus_display/dimlayer_bl_en
    chown system system /sys/kernel/oplus_display/aod_light_mode_set
    chmod 0666 /sys/kernel/oplus_display/hbm
    chmod 0666 /sys/kernel/oplus_display/dimlayer_hbm
    chmod 0666 /sys/kernel/oplus_display/dimlayer_bl_en
    chmod 0666 /sys/kernel/oplus_display/aod_light_mode_set
    chown system system /sys/devices/platform/soc/soc:qcom,dsi-display-primary/hbm
    chown system system /sys/devices/platform/soc/soc:qcom,dsi-display-primary/dc
    chown system system /sys/devices/platform/soc/soc:qcom,dsi-display-primary/fingerprint_hbm
    chown system system /sys/devices/platform/soc/soc:qcom,dsi-display-primary/fingerprint_idle_hbm
    chmod 0666 /sys/devices/platform/soc/soc:qcom,dsi-display-primary/hbm
    chmod 0666 /sys/devices/platform/soc/soc:qcom,dsi-display-primary/dc
    chmod 0666 /sys/devices/platform/soc/soc:qcom,dsi-display-primary/fingerprint_hbm
    chmod 0666 /sys/devices/platform/soc/soc:qcom,dsi-display-primary/fingerprint_idle_hbm
    # Ensure warm reboot ramoops instead of 900E download mode
    write /sys/module/msm_poweroff/parameters/download_mode 0
    start op46b1_hal_host

on property:sys.boot_completed=1
    write /sys/module/msm_poweroff/parameters/download_mode 0
    setprop debug.systemui.gaussblur_level 3
    setprop sys.oplus.minidump off
    setprop sys.oplus.usb.service_is_running 1
    setprop persist.sys.oplus.usbactive true
    start op46b1_sf_big
    start op46b1_composer_big

on property:sys.boot_completed=1 && property:persist.sys.op46b1.vpn_hotspot=1
    start op46b1_vpnhotspot

on property:persist.sys.op46b1.vpn_hotspot=0
    stop op46b1_vpnhotspot
    start op46b1_vpnhotspot_stop

on property:init.svc.surfaceflinger=running
    start op46b1_sf_big

on property:init.svc.vendor.qti.hardware.display.composer=running
    start op46b1_composer_big

service op46b1_hal_host /system/bin/app_process64 -Djava.class.path=/system_ext/op46b1_port/halshims.jar /system/bin op46b1.hal.HalHost
    class core
    user root
    group root system
    seclabel u:r:op46b1_port:s0
    disabled

service op46b1_vpnhotspot /system/bin/sh /system_ext/op46b1_port/vpnhotspot.sh
    class late_start
    user root
    group root system net_admin net_raw inet
    seclabel u:r:op46b1_port:s0
    disabled

service op46b1_vpnhotspot_stop /system/bin/sh /system_ext/op46b1_port/vpnhotspot.sh stop
    class late_start
    user root
    group root system net_admin net_raw inet
    seclabel u:r:op46b1_port:s0
    disabled
    oneshot

service op46b1_sf_big /system/bin/sh /system_ext/op46b1_port/sf_big.sh
    class late_start
    user root
    group root system
    seclabel u:r:op46b1_port:s0
    disabled
    oneshot

service op46b1_composer_big /system/bin/sh /system_ext/op46b1_port/composer_big.sh
    class late_start
    user root
    group root system
    seclabel u:r:op46b1_port:s0
    disabled
    oneshot
"""
write_file(S / "system_ext/etc/init/init.op46b1_port.rc", init_rc, mode=0o644)
print("[RC] rewrote init.op46b1_port.rc natively")

# Disable bloat daemons natively in their .rc files
for rc_name in ("oplus_gaia.rc", "midasd.rc", "ostatsd.rc", "oplus_trace.rc", "opluscvt.rc", "self_init_bsp_kevent.rc"):
    rp = S / "system_ext/etc/init" / rc_name
    if rp.exists():
        ctx = get_ctx(rp)
        lines = rp.read_text(encoding="utf-8", errors="replace").splitlines()
        new_lines = []
        in_svc = False
        has_disabled = False
        for l in lines:
            st = l.strip()
            if st.startswith("service "):
                if in_svc and not has_disabled:
                    new_lines.append("    disabled")
                in_svc = True
                has_disabled = False
            elif st.startswith("on "):
                if in_svc and not has_disabled:
                    new_lines.append("    disabled")
                in_svc = False
                has_disabled = False
            elif in_svc and st == "disabled":
                has_disabled = True
            # Comment out auto-start lines for bloat daemons
            if re.match(r"^\s*(start|restart)\s+(oplus_gaia|midasd|ostatsd|oplus_trace|opluscvtmanager|opluscvtunwind|opluscvttraced|bsp_kevent|minidumpreader)\b", l):
                l = "    # [m5-disabled] " + st
            new_lines.append(l)
        if in_svc and not has_disabled:
            new_lines.append("    disabled")
        rp.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
        set_ctx(rp, ctx)
        print(f"[RC-DISABLE] {rc_name}")

# ------------------------------------------------------------------
# 2. P0-1: Remove crashing CneApp (com.qualcomm.qti.cne)
# ------------------------------------------------------------------
cne_dir = V / "app/CneApp"
if cne_dir.exists():
    shutil.rmtree(cne_dir)
    print("[RM] removed ven_root/app/CneApp")
prune_xml_blocks(S / "system_ext/etc/permissions/privapp-permissions-op46b1.xml", ["com.qualcomm.qti.cne"])

# ------------------------------------------------------------------
# 3. P0-2: VoLTE (swap in Avium17 HIDL-capable org.codeaurora.ims)
# ------------------------------------------------------------------
ims_src = AV / "vendor/oppo/OP46B1/proprietary/system_ext/priv-app/ims/ims.apk"
ims_dst_dir = S / "system_ext/priv-app/ims"
if (ims_dst_dir / "oat").exists():
    shutil.rmtree(ims_dst_dir / "oat")
    print("[RM] removed stale ims/oat")
copy_with_ctx(ims_src, ims_dst_dir / "ims.apk", mode=0o644, ctx="u:object_r:system_file:s0")
print("[DEPLOY] swapped in Avium17 HIDL-capable org.codeaurora.ims/ims.apk")

libcam_src = AV / "vendor/oppo/OP46B1/proprietary/system_ext/lib64/libimscamera_jni.so"
libcam_dst = S / "system_ext/lib64/libimscamera_jni.so"
if libcam_src.exists():
    copy_with_ctx(libcam_src, libcam_dst, mode=0o644, ctx="u:object_r:system_lib_file:s0")
    link_dir = ims_dst_dir / "lib/arm64"
    link_dir.mkdir(parents=True, exist_ok=True)
    set_ctx(ims_dst_dir / "lib", "u:object_r:system_file:s0")
    set_ctx(link_dir, "u:object_r:system_file:s0")
    ln = link_dir / "libimscamera_jni.so"
    if ln.exists() or ln.is_symlink():
        ln.unlink()
    os.symlink("/system_ext/lib64/libimscamera_jni.so", ln)
    set_ctx(ln, "u:object_r:system_file:s0")
    print("[DEPLOY] added libimscamera_jni.so + symlink for ims.apk")

# Ensure hiddenapi whitelist includes org.codeaurora.ims
ha_xml = S / "system/etc/sysconfig/hiddenapi-package-whitelist.xml"
if ha_xml.exists():
    ctx = get_ctx(ha_xml)
    ht = ha_xml.read_text(encoding="utf-8", errors="replace")
    if 'package="org.codeaurora.ims"' not in ht:
        ht = ht.replace("</config>", '  <hidden-api-whitelisted-app package="org.codeaurora.ims" />\n</config>', 1)
        ha_xml.write_text(ht, encoding="utf-8")
        set_ctx(ha_xml, ctx)
        print("[XML] added org.codeaurora.ims to hiddenapi-package-whitelist.xml")

# Ensure telephony_system-ext_privapp-permissions-qti.xml has all needed org.codeaurora.ims perms
ims_perm_xml = S / "system_ext/etc/permissions/telephony_system-ext_privapp-permissions-qti.xml"
if ims_perm_xml.exists():
    ctx = get_ctx(ims_perm_xml)
    pt = ims_perm_xml.read_text(encoding="utf-8", errors="replace")
    needed = [
        "android.permission.INTERACT_ACROSS_USERS",
        "android.permission.INTERACT_ACROSS_USERS_FULL",
        "android.permission.MODIFY_PHONE_STATE",
        "android.permission.READ_PRECISE_PHONE_STATE",
        "android.permission.READ_PRIVILEGED_PHONE_STATE",
        "android.permission.SUBSTITUTE_NOTIFICATION_APP_NAME",
        "android.permission.WRITE_SECURE_SETTINGS",
        "android.permission.CREATE_USERS",
    ]
    block_m = re.search(r'(<privapp-permissions\s+package="org\.codeaurora\.ims">)(.*?)(</privapp-permissions>)', pt, re.DOTALL)
    if block_m:
        body = block_m.group(2)
        added = 0
        for perm in needed:
            if perm not in body:
                body += f'        <permission name="{perm}"/>\n'
                added += 1
        if added:
            pt = pt[:block_m.start(2)] + body + pt[block_m.end(2):]
            ims_perm_xml.write_text(pt, encoding="utf-8")
            set_ctx(ims_perm_xml, ctx)
            print(f"[XML] added {added} perms for org.codeaurora.ims")

# ------------------------------------------------------------------
# 4. P0-3: Global UI UBWC ON + Video-only linear NV12 libgrallocutils.so + F.56 8-bit SDR
# ------------------------------------------------------------------
copy_with_ctx(OUT / "lib64/libgrallocutils.so", V / "lib64/libgrallocutils.so", mode=0o644, ctx="u:object_r:same_process_hal_file:s0")
copy_with_ctx(OUT / "lib/libgrallocutils.so", V / "lib/libgrallocutils.so", mode=0o644, ctx="u:object_r:same_process_hal_file:s0")
print("[DEPLOY] patched 64/32-bit libgrallocutils.so (video-only linear NV12)")

update_props(
    V / "build.prop",
    updates={
        "vendor.gralloc.disable_ubwc": "0",
        "ro.surface_flinger.has_wide_color_display": "false",
        "ro.surface_flinger.use_color_management": "false",
        "ro.surface_flinger.has_HDR_display": "false",
        "vendor.display.enable_default_color_mode": "1",
        "persist.sys.sf.native_mode": "0",
        "vendor.usb.use_gadget_hal": "1",
        "debug.hwui.renderer": "skiavk",
        "persist.dbg.ims_volte_enable": "1",
        "persist.dbg.volte_avail_ovr": "1",
        "persist.dbg.vt_avail_ovr": "1",
        "persist.dbg.wfc_avail_ovr": "1",
    },
)

# ------------------------------------------------------------------
# 5. P0-4, P0-5, P1-6, P1-7: halshims.jar, overlays, my_product props, ringtones
# ------------------------------------------------------------------
copy_with_ctx(OUT / "halshims.jar", S / "system_ext/op46b1_port/halshims.jar", mode=0o644, ctx="u:object_r:system_file:s0")
copy_with_ctx(OUT / "Op46b1MotorHelper.apk", S / "system_ext/priv-app/Op46b1MotorHelper/Op46b1MotorHelper.apk", mode=0o644, ctx="u:object_r:system_file:s0")
copy_with_ctx(OUT / "Op46b1FrameworkOverlay.apk", S / "product/overlay/Op46b1FrameworkOverlay.apk", mode=0o644, ctx="u:object_r:system_file:s0")
copy_with_ctx(OUT / "Op46b1SettingsProviderOverlay.apk", S / "product/overlay/Op46b1SettingsProviderOverlay.apk", mode=0o644, ctx="u:object_r:system_file:s0")
print("[DEPLOY] halshims.jar, Op46b1MotorHelper.apk, Op46b1FrameworkOverlay.apk (v1.5), Op46b1SettingsProviderOverlay.apk")

# Remove screen_heteromorphism feature (fixes ScreenDecorOverlay top-left black dot!)
for xml_p in [
    S / "my_product/etc/permissions/oplus.product.display_features.xml",
    S / "my_product/etc/extension/com.oplus.oplus-feature.xml",
    S / "my_stock/etc/extension/com.oplus.oplus-feature.xml",
]:
    prune_xml_blocks(xml_p, ["oplus.software.display.screen_heteromorphism"])

# Restore ringtones/notifications/ui from ColorOS 17 my_product haptic_ringtone/output130HZ
aud_src = S / "my_product/res/audio/haptic_ringtone/output130HZ"
aud_dst = S / "my_stock/media/audio"
def_ring, def_notif = "", ""
for sub in ("ringtones", "notifications", "ui"):
    sd = aud_src / sub
    dd = aud_dst / sub
    if sd.is_dir():
        dd.mkdir(parents=True, exist_ok=True)
        set_ctx(dd, "u:object_r:system_file:s0")
        cnt = 0
        for f in sorted(sd.iterdir()):
            if f.is_file() and f.suffix.lower() in (".ogg", ".mp3", ".wav"):
                dstf = dd / f.name
                if not dstf.exists():
                    copy_with_ctx(f, dstf, mode=0o644, ctx="u:object_r:system_file:s0")
                cnt += 1
                if sub == "ringtones" and not def_ring:
                    def_ring = f.name
                if sub == "notifications" and not def_notif:
                    def_notif = f.name
        print(f"[AUDIO] populated my_stock/media/audio/{sub} ({cnt} files)")
# Also prefer OnePlus_tune.ogg / Journey.ogg if present
if (aud_dst / "ringtones/OnePlus_tune.ogg").exists():
    def_ring = "OnePlus_tune.ogg"
elif (aud_dst / "ringtones/Journey.ogg").exists():
    def_ring = "Journey.ogg"
def_alarm = ""
alarm_dir = aud_dst / "alarms"
if alarm_dir.is_dir():
    alarms = sorted(f.name for f in alarm_dir.iterdir() if f.is_file() and f.suffix.lower() in (".ogg", ".mp3", ".wav"))
    if alarms:
        def_alarm = alarms[0]

mp_updates = {
    "persist.sys.oplus.anim_level": "3",
    "ro.oplus.gaussianlevel": "3",
    "debug.systemui.gaussblur_level": "3",
    "ro.launcher.blur.appLaunch": "0",
    "persist.sys.oplus.animationBlurrySwitch": "0",
    "ro.sf.lcd_density": "480",
    "ro.oplus.density.fhd_default": "480",
    "ro.oplus.display.rc.size": "100,100,100,100",
    "ro.oplus.storage.super_size": "",
    "persist.sys.oplus.dc.feature": "1",
    "persist.sys.oplus.feiniunas.support": "true",
    "ro.oplus.feiniunas.support": "true",
    "persist.sys.cached_apps_freezer": "enabled",
    "persist.sys.oplus.disableTurboPocket": "1",
}
if def_ring:
    mp_updates["ro.config.ringtone"] = def_ring
if def_notif:
    mp_updates["ro.config.notification_sound"] = def_notif
if def_alarm:
    mp_updates["ro.config.alarm_alert"] = def_alarm

# Remove hardcoded 6+128GB RAM/ROM & misleading screenhole props!
mp_deletes = (
    "ro.oplus.ram.size",
    "ro.oplus.rom.size",
    "ro.oplus.display.screenhole.positon",
    "ro.oppo.screenhole.positon",
    "ro.oplus.display.colormode.vivid",
)
update_props(S / "my_product/build.prop", updates=mp_updates, deletes=mp_deletes)

# Also verify light_animator stays enabled & ro.vulkan.layers.oem stays cleared
update_props(S / "product/etc/build.prop", updates={"ro.vulkan.layers.oem": ""})

# ------------------------------------------------------------------
# 6. P1-8: Native cleanup (stale XMLs, CloudAccService, OTA, resolution_switch)
# ------------------------------------------------------------------
stale_pkgs = [
    "com.mobiletools.systemhelper",
    "com.coloros.regservice",
    "com.oppo.ctautoregist",
    "com.redteamobile.roaming",
    "com.redteamobile.roaming.deamon",
]
for rel in [
    "system_ext/etc/permissions/privapp-permissions-oplus-common.xml",
    "system/etc/permissions/privapp-permissions-oplus.xml",
    "product/etc/permissions/privapp-permissions-oplus.xml",
    "my_stock/etc/permissions/privapp-permissions-oplus-product.xml",
    "my_stock/etc/permissions/privapp-permissions-oplus-legacy.xml",
    "my_stock/etc/permissions/default_grant_permissions_list.xml",
    "my_region/etc/battery/sys_deviceidle_whitelist.xml",
    "my_region/etc/startup/sys_startupmanager_config_list.xml",
    "my_region/etc/startup/sys_startup_v3_config_list.xml",
    "my_region/etc/startup/safe_boot_whitelist.xml",
    "my_region/etc/extension/com.oplus.app-features.xml",
    "my_product/etc/refresh_rate_config.xml",
    "my_stock/etc/extension/sys_hans_hardcoded_app_type_list.xml",
]:
    prune_xml_blocks(S / rel, stale_pkgs)

for rm_dir in [
    S / "system_ext/app/CloudAccService",
    S / "system_ext/app/OTA",
    S / "my_product/app/OplusCamera",
]:
    if rm_dir.exists():
        shutil.rmtree(rm_dir)
        print(f"[RM] removed {rm_dir.relative_to(B)}")

res_sw = S / "my_product/etc/sys_resolution_switch_config.xml"
if res_sw.exists():
    res_sw.unlink()
    print("[RM] removed my_product/etc/sys_resolution_switch_config.xml")

# ------------------------------------------------------------------
# 7. Supplement: Rebind com.oplus.camera -> org.lineageos.aperture
# ------------------------------------------------------------------
for ws in [
    S / "my_product/etc/launcher/default_workspace.xml",
    S / "my_product/etc/launcher/default_workspace_simple.xml",
]:
    if ws.exists():
        ctx = get_ctx(ws)
        wt = ws.read_text(encoding="utf-8", errors="replace")
        wt2 = wt.replace("com.oplus.camera.Camera", "org.lineageos.aperture.CameraLauncher")
        wt2 = wt2.replace("com.oplus.camera", "org.lineageos.aperture")
        if wt2 != wt:
            ws.write_text(wt2, encoding="utf-8")
            set_ctx(ws, ctx)
            print(f"[CAMERA-BIND] updated {ws.relative_to(B)} -> org.lineageos.aperture")

ig = S / "product/etc/permissions/sys_input_gesture_package_list.xml"
if ig.exists():
    ctx = get_ctx(ig)
    it = ig.read_text(encoding="utf-8", errors="replace")
    it2 = it.replace("com.oplus.camera", "org.lineageos.aperture")
    if it2 != it:
        ig.write_text(it2, encoding="utf-8")
        set_ctx(ig, ctx)
        print("[CAMERA-BIND] updated sys_input_gesture_package_list.xml -> org.lineageos.aperture")

# ------------------------------------------------------------------
# 8. P1-9: PhoneManager native libs + centered bootanimation zips
# ------------------------------------------------------------------
pm_apk = S / "my_stock/priv-app/PhoneManager/PhoneManager.apk"
pm_lib = S / "my_stock/priv-app/PhoneManager/lib/arm64"
if pm_apk.exists():
    pm_lib.mkdir(parents=True, exist_ok=True)
    extracted = 0
    with zipfile.ZipFile(pm_apk, "r") as z:
        for info in z.infolist():
            if info.filename.startswith("lib/arm64-v8a/") and info.filename.endswith(".so"):
                so_name = os.path.basename(info.filename)
                out_so = pm_lib / so_name
                out_so.write_bytes(z.read(info.filename))
                os.chmod(out_so, 0o644)
                extracted += 1
    set_ctx_tree(S / "my_stock/priv-app/PhoneManager/lib", "u:object_r:system_file:s0")
    print(f"[PHONEMGR] extracted {extracted} arm64 .so libs")

for name in ("bootanimation.zip", "rbootanimation.zip"):
    src = OUT / "bootanimation" / name
    dst = S / "my_product/media/bootanimation" / name
    if src.exists():
        copy_with_ctx(src, dst, mode=0o644, ctx="u:object_r:system_file:s0")
        print(f"[BOOTANIM] deployed centered 1080x2340 {name} ({src.stat().st_size} bytes)")

# Verify media_codecs.xml root tag & xattr
mc = V / "etc/media_codecs.xml"
if mc.exists():
    mct = mc.read_text(encoding="utf-8", errors="replace")
    assert "<MediaCodecs" in mct and "media_codecs_c2.xml" in mct, "media_codecs.xml invalid!"
    set_ctx(mc, "u:object_r:vendor_configs_file:s0")
    print("[MEDIA] verified ven_root/etc/media_codecs.xml")

print("V6_M5_APPLY_USERSPACE_DONE")
