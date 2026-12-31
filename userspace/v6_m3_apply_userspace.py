#!/usr/bin/env python3
import json, os, re, shutil, subprocess, zipfile
from pathlib import Path

B = Path("/mnt/build/cos17_prep")
S = B / "v6/sys_root"
V = B / "v6/ven_root"
OUT = B / "v6/out"
UNP_STOCK = B / "work/unpacked/my_stock/my_stock"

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
    out = []
    seen = set()
    del_set = set(deletes)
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
# 1. Props across my_product, product, system_ext, system, vendor
# ------------------------------------------------------------------
update_props(
    S / "my_product/build.prop",
    updates={
        "persist.sys.oplus.anim_level": "3",
        "debug.systemui.gaussblur_level": "3",
        "ro.oplus.gaussianlevel": "3",
        "ro.launcher.blur.appLaunch": "0",
        "ro.surface_flinger.supports_background_blur": "0",
        "persist.sys.oplus.animationBlurrySwitch": "0",
        "ro.lmk.psi_partial_stall_ms": "70",
        "ro.lmk.psi_complete_stall_ms": "150",
        "ro.lmk.swap_free_low_percentage": "20",
        "ro.lmk.limit_killing_array_kb": "2097152,1572864,1468006,665600",
        "persist.sys.oplus.lmkd_super_critical_threshold_6g": "600",
        "dalvik.vm.madvise.vdexfile.size": "0",
        "dalvik.vm.madvise.odexfile.size": "0",
        "dalvik.vm.madvise.artfile.size": "0",
        "sys.hans.dex2oatfz.enable": "true",
        "oplus.dex.tempcontrol": "true",
        "persist.sys.oplus.f2fstune": "1",
        "ro.sf.lcd_density": "480",
        "ro.oplus.density.fhd_default": "480",
        "ro.oplus.market.name": "OPPO Reno",
        "ro.oplus.feiniunas.support": "true",
        "sys.oplus.minidump": "off",
        "persist.sys.oplus.nandswap.condition": "true",
        "persist.sys.oplus.nandswap.cfg": "true",
        "persist.sys.oplus.nandswap.lvl": "2,4,6",
        "persist.sys.oplus.disableTurboPocket": "1",
        "persist.sys.assert.panic": "false",
        "persist.sys.assert.enable": "false",
        "persist.sys.midas_ostats.restriction": "1",
        "persist.sys.midasd.enable": "0",
        "persist.sys.ostats_pullerd.enable": "0",
        "persist.sys.ostats_tpd.enable": "0",
        "persist.sys.oplus_trace": "0",
        "persist.traced.enable": "0",
        "ro.oplus.cvt.manager": "0",
        "sys.hans.enable": "true",
        "persist.sys.hans.appcard.enable": "false",
        "persist.sys.cached_apps_freezer": "enabled",
    },
    deletes=("ro.oplus.colorx.newvkfw_support",),
)

# product/etc/build.prop: remove Vulkan ColorX layer & traced vsock relay
update_props(
    S / "product/etc/build.prop",
    updates={},
    deletes=("ro.vulkan.layers.oem", "traced.relay_producer_port"),
)

# system_ext/etc/build.prop: fix ossi -> PCAM00
update_props(
    S / "system_ext/etc/build.prop",
    updates={"ro.product.system_ext.model": "PCAM00"},
)

# Ensure DPI 480 consistency in system/build.prop and ven_root/build.prop if set to 420
for p in (S / "system/build.prop", V / "build.prop"):
    if p.exists():
        txt = p.read_text(encoding="utf-8", errors="replace")
        if "ro.sf.lcd_density=420" in txt:
            update_props(p, {"ro.sf.lcd_density": "480"})

if (S / "my_stock/build.prop").exists():
    update_props(S / "my_stock/build.prop", {"ro.oplus.preload.miniprogram": "false"})

# ------------------------------------------------------------------
# 2. my_product feature XMLs (animations, wallpaper, HDR/OSIE, vibrator, dolby, installer)
# ------------------------------------------------------------------
edit_xml_lines(
    S / "my_product/etc/extension/com.oplus.app-features.xml",
    remove_substrings=(
        "com.android.launcher.light_animator",
        "com.oplus.wallpapers.LIGHT_WEIGHT_OS_FUNC",
        "com.android.wallpaper.livepicker.LIGHT_WEIGHT_OS_FUNC",
        "com.android.launcher.recent_lock_limit_num",
        "oplus.memory.snapshot_scale",
        "com.oplus.packageinstaller.skip_appdetail",
    ),
    add_before_closing=(
        '<app_feature name="com.android.launcher.recent_lock_limit_num" args="String:6|6-8|10-16|15-24|20"/>',
        '<app_feature name="oplus.memory.snapshot_scale" args="String:6-0.5|8-0.6|12-0.7|16-0.7|24-0.7"/>',
        '<app_feature name="com.oplus.packageinstaller.skip_appdetail" args="boolean:true"/>',
    ),
    closing_tag="</extend_features>",
)

edit_xml_lines(
    S / "my_product/etc/extension/com.oplus.oplus-feature.xml",
    remove_substrings=(
        "nr_nrca_rus_control",
        "nr_bwp_rus_control",
        "logkit.ocloud.support",
        "vendor_diag",
        "vibrator_richctap",
        "haptic_vibrator_v1.support",
        "haptic_channel_support",
        "yuanshenvibration",
    ),
    add_before_closing=(
        '<oplus-feature name="oplus.software.performance.mini_program_speedup"/>',
        '<oplus-feature name="oplus.software.multiapp_max_open_number_limited"/>',
    ),
    closing_tag="</oplus-config>",
)

for xml_name, rm_list, add_list in (
    (
        "my_product/etc/permissions/oplus.product.feature_video_unique.xml",
        ("oplus.software.video.osie_support", "oplus.software.video.sr_support", "oplus.video.hdr10_support", "oplus.video.hdr10plus_support"),
        (),
    ),
    (
        "my_product/etc/permissions/oplus.product.feature_multimedia_unique.xml",
        ("oplus.software.video.osie_support", "oplus.software.video.sr_support", "oplus.video.hdr10_support", "oplus.video.hdr10plus_support",
         "vibrator_richctap", "haptic_vibrator_v1.support", "haptic_channel_support", "yuanshenvibration"),
        ('<oplus-feature name="oplus.software.audio.dolby_support"/>',),
    ),
    (
        "my_product/etc/permissions/oplus.product.features_gameeco_unique.xml",
        ("oplus.software.display.game.hdr3.0_enable", "yuanshenvibration"),
        (),
    ),
):
    p = S / xml_name
    if p.exists():
        txt = p.read_text(encoding="utf-8", errors="replace")
        ctag = "</oplus-config>" if "</oplus-config>" in txt else "</permissions>"
        edit_xml_lines(p, remove_substrings=rm_list, add_before_closing=add_list, closing_tag=ctag)

# ------------------------------------------------------------------
# 3. Rewrite zz_op46b1_tune.rc + init.qcom.post_boot.sh + powerhint.json
# ------------------------------------------------------------------
write_file(
    S / "product/etc/init/zz_op46b1_tune.rc",
    """# OP46B1 SDM710 ColorOS 17 V6-M3 Sweet-Spot Scheduler & Memory Tuning
# Triggered after boot_completed + post_boot + powerhal to prevent overwrite races.

on property:sys.boot_completed=1 && property:vendor.post_boot.parsed=1 && property:vendor.powerhal.init=1
    # Keep download_mode=0 so panics warm-reset into ramoops instead of 900E
    setprop sys.oplus.minidump off
    write /sys/module/msm_poweroff/parameters/download_mode 0

    # Cpuset isolation (SDM710: 0-5 Silver LITTLE, 6-7 Gold BIG)
    write /dev/cpuset/background/cpus 0-5
    write /dev/cpuset/system-background/cpus 0-5
    write /dev/cpuset/restricted/cpus 0-5
    write /dev/cpuset/h-background/cpus 0-5
    write /dev/cpuset/l-background/cpus 0-3
    write /dev/cpuset/foreground/cpus 0-7
    write /dev/cpuset/foreground_window/cpus 0-7
    write /dev/cpuset/top-app/cpus 0-7
    write /dev/cpuset/sf/cpus 0-7
    write /dev/cpuset/display/cpus 0-7
    write /dev/cpuset/audio-app/cpus 1-2
    write /dev/cpuset/camera-daemon/cpus 0-3

    # WALT & schedutil sweet-spot (smooth without power waste)
    write /proc/sys/kernel/sched_upmigrate 85
    write /proc/sys/kernel/sched_downmigrate 70
    write /proc/sys/kernel/sched_group_upmigrate 110
    write /proc/sys/kernel/sched_group_downmigrate 90
    write /proc/sys/kernel/sched_walt_rotate_big_tasks 1

    write /sys/devices/system/cpu/cpu0/cpufreq/scaling_min_freq 300000
    write /sys/devices/system/cpu/cpu0/cpufreq/schedutil/up_rate_limit_us 500
    write /sys/devices/system/cpu/cpu0/cpufreq/schedutil/down_rate_limit_us 10000
    write /sys/devices/system/cpu/cpu0/cpufreq/schedutil/hispeed_freq 1209600
    write /sys/devices/system/cpu/cpu0/cpufreq/schedutil/hispeed_load 85

    write /sys/devices/system/cpu/cpu6/cpufreq/scaling_min_freq 300000
    write /sys/devices/system/cpu/cpu6/cpufreq/schedutil/up_rate_limit_us 500
    write /sys/devices/system/cpu/cpu6/cpufreq/schedutil/down_rate_limit_us 5000
    write /sys/devices/system/cpu/cpu6/cpufreq/schedutil/hispeed_freq 1363200
    write /sys/devices/system/cpu/cpu6/cpufreq/schedutil/hispeed_load 85

    # Schedtune
    write /dev/stune/top-app/schedtune.boost 5
    write /dev/stune/top-app/schedtune.prefer_idle 1
    write /dev/stune/foreground/schedtune.boost 0
    write /dev/stune/foreground/schedtune.prefer_idle 1
    write /dev/stune/background/schedtune.boost 0
    write /dev/stune/background/schedtune.prefer_idle 0

    # Brief touch boost for jank-free scrolling
    write /sys/module/cpu_boost/parameters/input_boost_ms 40
    write /sys/module/cpu_boost/parameters/sched_boost_on_input 0
    write /sys/module/cpu_boost/parameters/input_boost_freq "0:998400 1:998400 2:998400 3:998400 4:998400 5:998400 6:1132800 7:1132800"

    # Adreno 616 (180-504 MHz)
    write /sys/class/kgsl/kgsl-3d0/devfreq/governor msm-adreno-tz
    write /sys/class/kgsl/kgsl-3d0/devfreq/min_freq 180000000
    write /sys/class/kgsl/kgsl-3d0/idle_timer 64
    write /sys/class/kgsl/kgsl-3d0/throttling 1

    # UFS 2.1 (4.19 ufshcd.c use_blk_mq=false -> deadline)
    write /sys/block/sda/queue/scheduler deadline
    write /sys/block/sda/queue/read_ahead_kb 128
    write /sys/block/sda/queue/nr_requests 128
    write /sys/block/sda/queue/rq_affinity 2
    write /sys/block/sda/queue/iostats 0
    write /sys/block/sda/queue/add_random 0
    write /sys/block/sde/queue/scheduler deadline
    write /sys/block/sde/queue/read_ahead_kb 128
    write /sys/block/sde/queue/nr_requests 128
    write /sys/block/sde/queue/rq_affinity 2
    write /sys/block/sde/queue/iostats 0
    write /sys/block/sde/queue/add_random 0
    write /sys/block/dm-0/queue/read_ahead_kb 128
    write /sys/block/dm-1/queue/read_ahead_kb 128
    write /sys/block/dm-2/queue/read_ahead_kb 128

    # 6GB VM & ZRAM sweet-spot
    write /proc/sys/vm/swappiness 100
    write /proc/sys/vm/watermark_boost_factor 0
    write /proc/sys/vm/watermark_scale_factor 30
    write /proc/sys/vm/vfs_cache_pressure 100
    write /proc/sys/vm/page-cluster 0
    write /proc/sys/vm/dirty_background_ratio 5
    write /proc/sys/vm/dirty_ratio 15
    write /proc/sys/vm/dirty_expire_centisecs 200
    write /proc/sys/vm/dirty_writeback_centisecs 200
""",
    mode=0o644,
    ctx="u:object_r:system_file:s0",
)

pb = V / "bin/init.qcom.post_boot.sh"
if pb.exists():
    s = pb.read_text(encoding="utf-8")
    s = s.replace("echo 1 > /proc/sys/vm/watermark_scale_factor", "echo 30 > /proc/sys/vm/watermark_scale_factor")
    s = s.replace("size=3221225472", "size=4294967296")
    s = s.replace("echo lz4 > /sys/block/zram0/comp_algorithm", "echo zstd > /sys/block/zram0/comp_algorithm")
    pb.write_text(s, encoding="utf-8")
    set_ctx(pb, "u:object_r:vendor_file:s0")
    print("[VEN] updated init.qcom.post_boot.sh (4GiB zstd + wsf=30)")

ph = V / "etc/powerhint.json"
if ph.exists():
    data = json.loads(ph.read_text(encoding="utf-8"))
    for node in data.get("Nodes", []):
        name = node.get("Name", "")
        if name == "CPULittleClusterMinFreq":
            node["Values"] = ["300000", "998400", "1209600", "1516800", "1708800"]
            node["DefaultIndex"] = 0
        elif name == "CPUBigClusterMinFreq":
            node["Values"] = ["300000", "1132800", "1363200", "1747200", "2208000"]
            node["DefaultIndex"] = 0
        elif name == "GPUMinFreq":
            node["Values"] = ["180000000", "267000000", "355000000", "430000000", "504000000"]
            node["DefaultIndex"] = 0
        elif name == "GPUIdleTimer":
            node["Values"] = ["64", "10000"]
            node["DefaultIndex"] = 0
        elif name == "TASchedtuneBoost":
            node["Values"] = ["5", "15", "25", "40"]
            node["DefaultIndex"] = 0
        elif name == "ForegroundCpuset":
            node["Values"] = ["0-7", "0-5"]
            node["DefaultIndex"] = 0
    new_actions = []
    for act in data.get("Actions", []):
        phint = act.get("PowerHint", "")
        node = act.get("Node", "")
        if phint == "INTERACTION":
            if node in ("GPUForceClkOn", "GPUForceRailOn", "GPUBusMinFreq", "SchedBoost") or node.startswith("L3"):
                continue
            if node == "CPULittleClusterMinFreq":
                act["Value"] = "998400"
            elif node == "CPUBigClusterMinFreq":
                act["Value"] = "1132800"
            elif node == "GPUMinFreq":
                act["Value"] = "267000000"
            elif node == "TASchedtuneBoost":
                act["Value"] = "15"
        elif phint == "LAUNCH":
            if node in ("GPUForceClkOn", "GPUForceRailOn"):
                continue
            if act.get("Duration", 0) == 5000:
                act["Duration"] = 2000
            if node == "CPULittleClusterMinFreq":
                act["Value"] = "1516800"
            elif node == "CPUBigClusterMinFreq":
                act["Value"] = "1747200"
            elif node == "GPUMinFreq":
                act["Value"] = "355000000"
            elif node == "TASchedtuneBoost":
                act["Value"] = "25"
        elif phint == "EXPENSIVE_RENDERING":
            if node == "GPUMinFreq":
                act["Value"] = "355000000"
        elif phint in ("CAMERA_LAUNCH", "CAMERA_SHOT"):
            if node == "CPULittleClusterMinFreq":
                act["Value"] = "1516800"
            elif node == "CPUBigClusterMinFreq":
                act["Value"] = "1747200"
        new_actions.append(act)
    data["Actions"] = new_actions
    ph.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    set_ctx(ph, "u:object_r:vendor_configs_file:s0")
    print("[VEN] rewritten powerhint.json for SDM710 OPPs")

# ------------------------------------------------------------------
# 4. Module 2: Toxic CN apps, MCS restore, Oplus XML fixes, Anti-RUS, Debloat, Hosts, wpa_supplicant
# ------------------------------------------------------------------
for rel, bad_tokens in (
    ("my_region/etc/battery/sys_deviceidle_whitelist.xml", ("com.xunmeng.pinduoduo", "com.sina.weibo", "com.oplus.ota")),
    ("system_ext/oplus/sys_deviceidle_whitelist.xml", ("com.xunmeng.pinduoduo", "com.sina.weibo", "com.oplus.ota")),
    ("system_ext/oplus/startup_manager.xml", ("com.xunmeng.pinduoduo", "com.taobao.taobao", "com.oplus.ota")),
    ("my_region/etc/startup/safe_boot_whitelist.xml", ("com.xunmeng.pinduoduo", "com.taobao.taobao", "com.oplus.ota")),
    ("my_stock/etc/extension/sys_osense_feature_common_config.xml", ("pinduoduo:titan", "taobao:channel", "com.ss.android.ugc.aweme")),
):
    p = S / rel
    if p.exists():
        edit_xml_lines(p, remove_substrings=bad_tokens)

for fcc in S.glob("my_*/etc/extension/feature_custom.cache.config.xml"):
    txt = fcc.read_text(encoding="utf-8", errors="replace")
    txt2 = txt.replace("6|48", "6|28")
    if txt2 != txt:
        fcc.write_text(txt2, encoding="utf-8")
        set_ctx(fcc, "u:object_r:system_file:s0")
        print(f"[XML] tightened 6GB cached processes 48->28 in {fcc.relative_to(S)}")

# Restore MCS.apk verbatim (NEVER re-sign!)
mcs_src = UNP_STOCK / "app/MCS"
mcs_dst = S / "my_stock/app/MCS"
if mcs_src.exists() and not (mcs_dst / "MCS.apk").exists():
    if mcs_dst.exists():
        shutil.rmtree(mcs_dst)
    shutil.copytree(mcs_src, mcs_dst)
    set_ctx_tree(mcs_dst, "u:object_r:system_file:s0")
    print("[RESTORE] MCS.apk restored verbatim")
else:
    print(f"[RESTORE] MCS.apk exists={(mcs_dst / 'MCS.apk').exists()}")

write_file(
    S / "system_ext/etc/sysconfig/op46b1-mcs-whitelist.xml",
    """<?xml version="1.0" encoding="utf-8"?>
<config>
    <allow-in-power-save package="com.heytap.mcs" />
    <allow-in-data-usage-save package="com.heytap.mcs" />
</config>
""",
    ctx="u:object_r:system_file:s0",
)

# Fix broken double <permissions> in vendor-oplus-hardware-cryptoeng.xml
ce_xml = S / "system_ext/etc/permissions/vendor-oplus-hardware-cryptoeng.xml"
if ce_xml.exists():
    txt = ce_xml.read_text(encoding="utf-8", errors="replace")
    libs = re.findall(r"<library\b[^>]*/>", txt)
    if libs:
        fixed = '<?xml version="1.0" encoding="utf-8"?>\n<permissions>\n' + "\n".join("    " + x for x in libs) + "\n</permissions>\n"
        write_file(ce_xml, fixed, ctx="u:object_r:system_file:s0")
        print(f"[FIX] merged vendor-oplus-hardware-cryptoeng.xml ({len(libs)} libs)")

for rel in (
    "system_ext/etc/permissions/com.wapi.wapicertstore.xml",
    "system_ext/etc/permissions/lpa.xml",
    "system_ext/etc/permissions/vendor.qti.hardware.data.connectionaidl-V1-java.xml",
):
    p = S / rel
    if p.exists():
        p.unlink()
        print(f"[RM] dangling xml {rel}")

oss = S / "system_ext/etc/permissions/oplus-subsystem-service.xml"
if oss.exists():
    edit_xml_lines(oss, remove_substrings=("oplus-subsystem-test.jar",))

# Anti-RUS URL null-routing in my_stock/etc/extension/com.oplus.app-features.xml
ms_af = S / "my_stock/etc/extension/com.oplus.app-features.xml"
if ms_af.exists():
    txt = ms_af.read_text(encoding="utf-8", errors="replace")
    txt = re.sub(r"https?://[a-zA-Z0-9._-]*(?:romupdate|sau|opex|ota|cota|coloros|heytapmobi|oppomobile)[a-zA-Z0-9._/-]*", "https://127.0.0.1/", txt)
    ms_af.write_text(txt, encoding="utf-8")
    set_ctx(ms_af, "u:object_r:system_file:s0")
    print("[ANTI-RUS] null-routed RUS/SAU/OTA URLs in my_stock com.oplus.app-features.xml")

# Debloat Tier A1 + KeKeAppDetail + OplusThirdKit + KeKeMarket + KeKeThemeSpace
DEBLOAT_DIRS = [
    "my_stock/priv-app/KeKeAppDetail",
    "my_stock/priv-app/OplusThirdKit",
    "my_stock/priv-app/KeKeMarket",
    "my_stock/priv-app/KeKeThemeSpace",
    "my_stock/app/KeKeThemeSpace",
    "my_stock/priv-app/RegService",
    "my_stock/app/RegService",
    "my_stock/priv-app/OplusQualityProtect",
    "my_stock/app/OplusQualityProtect",
    "my_stock/priv-app/Colorx",
    "my_stock/app/Colorx",
    "my_stock/priv-app/TTSAccessibilityEngine",
    "my_stock/app/TTSAccessibilityEngine",
    "my_stock/priv-app/ViewTalk",
    "my_stock/app/ViewTalk",
    "my_stock/priv-app/SceneMode",
    "my_stock/app/SceneMode",
    "my_stock/priv-app/LockAssistant",
    "my_stock/app/LockAssistant",
    "my_stock/priv-app/CallServiceKit",
    "my_stock/app/CallServiceKit",
    "my_stock/priv-app/RemoteGuardService",
    "my_stock/app/RemoteGuardService",
    "my_stock/priv-app/Ether",
    "my_stock/app/Ether",
    "system_ext/priv-app/QCC",
    "system_ext/app/QCC",
    "system_ext/app/Traceur",
    "system/app/Traceur",
    "my_stock/priv-app/CrossDeviceServiceBroker",
    "my_stock/app/CrossDeviceServiceBroker",
    "my_stock/priv-app/AppSearchAiSealConfig",
    "my_stock/app/AppSearchAiSealConfig",
    "my_stock/priv-app/xrcbservice",
    "my_stock/app/xrcbservice",
    "my_stock/priv-app/xrvdservice",
    "my_stock/app/xrvdservice",
]
rm_count = 0
for rel in DEBLOAT_DIRS:
    p = S / rel
    if p.exists():
        shutil.rmtree(p)
        rm_count += 1
        print(f"[DEBLOAT] removed {rel}")
print(f"[DEBLOAT] total removed dirs: {rm_count}")

# Remove -dd from wpa_supplicant rc
wpa_rc = V / "etc/init/android.hardware.wifi.supplicant-service.rc"
if wpa_rc.exists():
    s = wpa_rc.read_text(encoding="utf-8")
    if " -dd" in s:
        wpa_rc.write_text(s.replace(" -dd", ""), encoding="utf-8")
        set_ctx(wpa_rc, "u:object_r:vendor_configs_file:s0")
        print("[VEN] removed -dd from wpa_supplicant rc")

# Fix init.oplus.debug.rc:978 download_mode 1 -> 0
dbg_rc = S / "system_ext/etc/init/init.oplus.debug.rc"
if dbg_rc.exists():
    s = dbg_rc.read_text(encoding="utf-8", errors="replace")
    s2 = s.replace(
        "write /sys/module/msm_poweroff/parameters/download_mode 1",
        "write /sys/module/msm_poweroff/parameters/download_mode 0",
    )
    if s2 != s:
        dbg_rc.write_text(s2, encoding="utf-8")
        set_ctx(dbg_rc, "u:object_r:system_file:s0")
        print("[FIX] init.oplus.debug.rc download_mode 1 -> 0")

# Clean invalid modprobes in vendor netmgrd.rc if present
nm_rc = V / "etc/init/netmgrd.rc"
if nm_rc.exists():
    lines = nm_rc.read_text(encoding="utf-8", errors="replace").splitlines()
    out = []
    changed = False
    for l in lines:
        if "modprobe" in l and any(k in l for k in ("5.4-gki", "rmnet_ctl", "rmnet_core", "rmnet_offload")):
            out.append("# [op46b1-m3] " + l)
            changed = True
        else:
            out.append(l)
    if changed:
        nm_rc.write_text("\n".join(out) + "\n", encoding="utf-8")
        set_ctx(nm_rc, "u:object_r:vendor_configs_file:s0")
        print("[VEN] commented invalid 5.4-gki modprobes in netmgrd.rc")

# Unified /system/etc/hosts
write_file(
    S / "system/etc/hosts",
    """127.0.0.1       localhost
::1             ip6-localhost

# OP46B1 ColorOS 17 M3: Anti-RUS / Anti-OTA / Anti-Installer-Cloud-Scan / Zero-Ads
# (MCS push, weather, OPPO account, GNSS XTRA/SUPL/NTP remain unblocked)
0.0.0.0 api.open.oppomobile.com
0.0.0.0 rus.coloros.com
0.0.0.0 rus-cn.coloros.com
0.0.0.0 sau.coloros.com
0.0.0.0 cota.coloros.com
0.0.0.0 ota.coloros.com
0.0.0.0 component-ota-afs.coloros.com
0.0.0.0 opex.coloros.com
0.0.0.0 adx.ads.oppomobile.com
0.0.0.0 bdapi.ads.oppomobile.com
0.0.0.0 ck.ads.oppomobile.com
0.0.0.0 data.ads.oppomobile.com
0.0.0.0 g1.ads.oppomobile.com
0.0.0.0 adx.ads.heytapmobi.com
0.0.0.0 bdapi.ads.heytapmobi.com
0.0.0.0 data.ads.heytapmobi.com
0.0.0.0 httpdns.push.oppomobile.com
0.0.0.0 dc.heytapmobi.com
0.0.0.0 dcs.heytapmobi.com
0.0.0.0 dcs-cn.heytapmobi.com
0.0.0.0 metrics.heytapmobi.com
0.0.0.0 log.heytapmobi.com
0.0.0.0 track.heytapmobi.com
0.0.0.0 adsfs.oppomobile.com
0.0.0.0 i.ads.oppomobile.com
0.0.0.0 uapi.ads.heytapmobi.com
0.0.0.0 fin-ads.heytapmobi.com
""",
    mode=0o644,
    ctx="u:object_r:system_file:s0",
)

# ------------------------------------------------------------------
# 5. New Bug 2: Top-level /vendor/etc/media_codecs.xml & media_codecs_performance.xml
# ------------------------------------------------------------------
write_file(
    V / "etc/media_codecs.xml",
    """<?xml version="1.0" encoding="utf-8" ?>
<MediaCodecs>
    <Include href="media_codecs_c2.xml" />
    <Include href="media_codecs_dolby_audio.xml" />
</MediaCodecs>
""",
    mode=0o644,
    ctx="u:object_r:vendor_configs_file:s0",
)

write_file(
    V / "etc/media_codecs_performance.xml",
    """<?xml version="1.0" encoding="utf-8" ?>
<MediaCodecs>
    <Include href="media_codecs_performance_c2.xml" />
</MediaCodecs>
""",
    mode=0o644,
    ctx="u:object_r:vendor_configs_file:s0",
)
print("[VEN] created top-level media_codecs.xml (+c2 +dolby) & media_codecs_performance.xml")

# ------------------------------------------------------------------
# 6. Deploy compiled M3 components
# ------------------------------------------------------------------
shutil.copy2(OUT / "halshims.jar", S / "system_ext/op46b1_port/halshims.jar")
os.chmod(S / "system_ext/op46b1_port/halshims.jar", 0o644)
set_ctx(S / "system_ext/op46b1_port/halshims.jar", "u:object_r:system_file:s0")

shutil.copy2(OUT / "Op46b1MotorHelper.apk", S / "system_ext/priv-app/Op46b1MotorHelper/Op46b1MotorHelper.apk")
os.chmod(S / "system_ext/priv-app/Op46b1MotorHelper/Op46b1MotorHelper.apk", 0o644)
set_ctx(S / "system_ext/priv-app/Op46b1MotorHelper/Op46b1MotorHelper.apk", "u:object_r:system_file:s0")

disp_dst = S / "my_product/overlay/Op46b1DisplayRRO.apk"
disp_dst.parent.mkdir(parents=True, exist_ok=True)
shutil.copy2(OUT / "Op46b1DisplayRRO.apk", disp_dst)
os.chmod(disp_dst, 0o644)
set_ctx(disp_dst, "u:object_r:vendor_overlay_file:s0")

for cand in S.glob("**/Op46b1FrameworkOverlay.apk"):
    ctx = "u:object_r:vendor_overlay_file:s0"
    try:
        ctx = os.getxattr(str(cand), "security.selinux").decode().rstrip("\x00")
    except OSError:
        pass
    shutil.copy2(OUT / "Op46b1FrameworkOverlay.apk", cand)
    os.chmod(cand, 0o644)
    set_ctx(cand, ctx)
    print(f"[DEPLOY] updated {cand.relative_to(S)} ({ctx})")

vpn_dir = S / "system_ext/priv-app/Op46b1VpnHotspot"
vpn_dir.mkdir(parents=True, exist_ok=True)
shutil.copy2(OUT / "Op46b1VpnHotspot.apk", vpn_dir / "Op46b1VpnHotspot.apk")
os.chmod(vpn_dir / "Op46b1VpnHotspot.apk", 0o644)
set_ctx_tree(vpn_dir, "u:object_r:system_file:s0")

write_file(
    S / "system_ext/etc/permissions/privapp-permissions-op46b1-vpnhotspot.xml",
    """<?xml version="1.0" encoding="utf-8"?>
<permissions>
    <privapp-permissions package="com.op46b1.vpnhotspot">
        <permission name="android.permission.WRITE_SECURE_SETTINGS"/>
    </privapp-permissions>
</permissions>
""",
    ctx="u:object_r:system_file:s0",
)

# ------------------------------------------------------------------
# 7. Module 3: Event-driven vpnhotspot.sh + init.op46b1_port.rc + early.sh + service.sh
# ------------------------------------------------------------------
write_file(
    S / "system_ext/op46b1_port/vpnhotspot.sh",
    """#!/system/bin/sh
# OP46B1 ColorOS 17 M3: Event-driven VPN Hotspot Sharing
LOGTAG="op46b1_vpnhotspot"
PREF_LOCAL=20450
PREF_VPN=20500

log_i() { log -t "$LOGTAG" -p i "$1" 2>/dev/null || true; }

cleanup() {
    while ip -4 rule del pref "$PREF_VPN" 2>/dev/null; do :; done
    while ip -4 rule del pref "$PREF_LOCAL" 2>/dev/null; do :; done
    iptables -w -D FORWARD -j op46b1_vpn_fwd 2>/dev/null || true
    iptables -w -F op46b1_vpn_fwd 2>/dev/null || true
    iptables -w -X op46b1_vpn_fwd 2>/dev/null || true
    iptables -w -t nat -D POSTROUTING -j op46b1_vpn_nat 2>/dev/null || true
    iptables -w -t nat -F op46b1_vpn_nat 2>/dev/null || true
    iptables -w -t nat -X op46b1_vpn_nat 2>/dev/null || true
    iptables -w -t nat -D PREROUTING -j op46b1_vpn_dns 2>/dev/null || true
    iptables -w -t nat -F op46b1_vpn_dns 2>/dev/null || true
    iptables -w -t nat -X op46b1_vpn_dns 2>/dev/null || true
    iptables -w -t mangle -D FORWARD -j op46b1_vpn_mss 2>/dev/null || true
    iptables -w -t mangle -F op46b1_vpn_mss 2>/dev/null || true
    iptables -w -t mangle -X op46b1_vpn_mss 2>/dev/null || true
    ip6tables -w -D FORWARD -j op46b1_vpn_v6 2>/dev/null || true
    ip6tables -w -F op46b1_vpn_v6 2>/dev/null || true
    ip6tables -w -X op46b1_vpn_v6 2>/dev/null || true
}

if [ "${1:-}" = "stop" ]; then
    cleanup
    log_i "stopped and cleaned rules"
    exit 0
fi

get_vpn_info() {
    VPN_IF=""
    VPN_TBL=""
    for iface in $(ip -o -4 addr show 2>/dev/null | awk '{print $2}' | grep -E '^(tun|wg|ppp)[0-9]+$' | sort -u); do
        tbl=$(ip -4 rule show 2>/dev/null | awk '
            /lookup/ && $1 ~ /^(13000|24000|27000):/ {
                for (i=1;i<=NF;i++) if ($i=="lookup") t=$(i+1)
                print t
            }' | head -n 1)
        if [ -n "$tbl" ]; then
            VPN_IF="$iface"
            VPN_TBL="$tbl"
            return 0
        fi
        if ip -4 route show table "$iface" 2>/dev/null | grep -q .; then
            VPN_IF="$iface"
            VPN_TBL="$iface"
            return 0
        fi
    done
    return 1
}

get_tether_ifaces() {
    ip -4 rule show 2>/dev/null | awk '$1 == "21000:" {
        for (i=1;i<=NF;i++) if ($i=="iif") print $(i+1)
    }' | sort -u
}

get_vpn_dns() {
    d=$(dumpsys connectivity 2>/dev/null | awk '/Active default network|VPN/ {f=1} f && /DnsAddresses:/ {print; exit}' | grep -oE '([0-9]{1,3}\.){3}[0-9]{1,3}' | head -n 1)
    [ -n "$d" ] && echo "$d" || echo "1.1.1.1"
}

sync_rules() {
    cleanup
    if [ "$(getprop persist.sys.op46b1.vpn_hotspot)" != "1" ]; then
        return 0
    fi
    if ! get_vpn_info; then
        return 0
    fi
    TIFACES=$(get_tether_ifaces)
    if [ -z "$TIFACES" ]; then
        return 0
    fi

    settings put global tether_offload_disabled 1 2>/dev/null || true
    device_config put tethering override_tether_enable_bpf_offload false 2>/dev/null || true

    VPN_DNS=$(get_vpn_dns)
    iptables -w -N op46b1_vpn_fwd 2>/dev/null || true
    iptables -w -I FORWARD 1 -j op46b1_vpn_fwd
    iptables -w -N op46b1_vpn_nat 2>/dev/null || true
    iptables -w -I POSTROUTING 1 -t nat -j op46b1_vpn_nat
    iptables -w -N op46b1_vpn_dns 2>/dev/null || true
    iptables -w -I PREROUTING 1 -t nat -j op46b1_vpn_dns
    iptables -w -N op46b1_vpn_mss 2>/dev/null || true
    iptables -w -I FORWARD 1 -t mangle -j op46b1_vpn_mss
    ip6tables -w -N op46b1_vpn_v6 2>/dev/null || true
    ip6tables -w -I FORWARD 1 -j op46b1_vpn_v6

    for tif in $TIFACES; do
        tc filter del dev "$tif" ingress 2>/dev/null || true
        subnet=$(ip -o -4 addr show dev "$tif" 2>/dev/null | awk '{print $4; exit}')
        if [ -n "$subnet" ]; then
            ip -4 rule add pref "$PREF_LOCAL" iif "$tif" to "$subnet" lookup main 2>/dev/null || true
        fi
        ip -4 rule add pref "$PREF_VPN" iif "$tif" lookup "$VPN_TBL" 2>/dev/null || true
        iptables -w -A op46b1_vpn_fwd -i "$tif" -o "$VPN_IF" -j ACCEPT
        iptables -w -A op46b1_vpn_fwd -i "$VPN_IF" -o "$tif" -m state --state RELATED,ESTABLISHED -j ACCEPT
        iptables -w -t nat -A op46b1_vpn_nat -o "$VPN_IF" -j MASQUERADE
        iptables -w -t nat -A op46b1_vpn_dns -i "$tif" -p udp --dport 53 -j DNAT --to-destination "${VPN_DNS}:53"
        iptables -w -t nat -A op46b1_vpn_dns -i "$tif" -p tcp --dport 53 -j DNAT --to-destination "${VPN_DNS}:53"
        iptables -w -t mangle -A op46b1_vpn_mss -o "$VPN_IF" -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --clamp-mss-to-pmtu
        iptables -w -t mangle -A op46b1_vpn_mss -i "$VPN_IF" -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --clamp-mss-to-pmtu
        ip6tables -w -A op46b1_vpn_v6 -i "$tif" -j REJECT --reject-with icmp6-adm-prohibited
        log_i "bridged $tif -> $VPN_IF (table=$VPN_TBL dns=$VPN_DNS)"
    done
}

sync_rules
ip -4 monitor rule link 2>/dev/null | while read -r _line; do
    sleep 1
    sync_rules
done
""",
    mode=0o755,
    ctx="u:object_r:system_file:s0",
)

write_file(
    S / "system_ext/etc/init/init.op46b1_port.rc",
    """# OP46B1 ColorOS 17 V6-M3 runtime
on post-fs-data
    mkdir /data/misc/op46b1_port 0770 root root
    mkdir /data/misc/op46b1_port/cryptoeng 0700 root root
    exec u:r:init:s0 root root -- /system/bin/sh /system_ext/op46b1_port/early.sh

on boot
    start op46b1_hal_host

on property:sys.boot_completed=1
    start op46b1_port_svc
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

service op46b1_port_svc /system/bin/sh /system_ext/op46b1_port/service.sh
    class late_start
    user root
    group root system
    seclabel u:r:op46b1_port:s0
    disabled
    oneshot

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
""",
    mode=0o644,
    ctx="u:object_r:system_file:s0",
)

early_p = S / "system_ext/op46b1_port/early.sh"
early_s = early_p.read_text(encoding="utf-8")
if "m3_rus_cleaned" not in early_s:
    early_s += """
# V6-M3: one-time cleanup of stale donor PJZ110 RUS configs
if [ ! -f /data/misc/op46b1_port/m3_rus_cleaned ]; then
    rm -rf /data/oplus/os/config/* 2>/dev/null || true
    touch /data/misc/op46b1_port/m3_rus_cleaned 2>/dev/null || true
fi
"""
    write_file(early_p, early_s, mode=0o755, ctx="u:object_r:system_file:s0")

write_file(
    S / "system_ext/op46b1_port/service.sh",
    """#!/system/bin/sh
# OP46B1 V6-M3 post-boot runtime service
setprop persist.sys.oplus.usbactive true
setprop persist.sys.oplus.anim_level 3
setprop ro.oplus.gaussianlevel 3
setprop debug.systemui.gaussblur_level 3
setprop sys.oplus.minidump off
echo 0 > /sys/module/msm_poweroff/parameters/download_mode 2>/dev/null || true

setprop sys.oplus.usb.service_is_running 1 2>/dev/null || true

# Idempotent cleanup of dirty display_color_mode
dcm=$(settings get global display_color_mode 2>/dev/null)
case "$dcm" in
    ''|null|0|1|2|3|4|5|6|7|8|9|10|11|12) ;;
    *)
        settings delete global display_color_mode 2>/dev/null || true
        settings delete global oplus_last_color_mode 2>/dev/null || true
        settings delete global display_mode_change 2>/dev/null || true
        ;;
esac

# V6-M3: Disable screen attention & pocket mistouch (avoids qti.sensor.proximity_fake false positives)
settings put system oplus_customize_screen_attention_enable 0 2>/dev/null || true
settings put secure oplus_customize_prevent_mistouch_switch 0 2>/dev/null || true
settings put system oplus_customize_prevent_mistouch_switch 0 2>/dev/null || true
settings put secure pocket_mistouch_prevention 0 2>/dev/null || true

# V6-M3: Enable cached apps freezer & tombstone tuning
settings put global cached_apps_freezer enabled 2>/dev/null || true
device_config put activity_manager_native_boot use_freezer true 2>/dev/null || true
device_config put activity_manager_native_boot freeze_debounce_timeout 10000 2>/dev/null || true

# V6-M3: CN fast NTP server
settings put global ntp_server ntp.aliyun.com 2>/dev/null || true

# V6-M3: Disable PackageInstaller cloud prescan & zero-ad switches
settings put secure oplus_customize_apk_prescan_switch 0 2>/dev/null || true
settings put secure upload_apk_enable 0 2>/dev/null || true
settings put secure settings_install_authentication 0 2>/dev/null || true
settings put secure app_market_ad_switch 0 2>/dev/null || true
settings put system oplus_customize_ad_switch 0 2>/dev/null || true
settings put global oplus_ad_enable 0 2>/dev/null || true
pm disable-user --user 0 com.coloros.phonemanager/com.oplus.phonemanager.virusdetect.RemoteVirusService 2>/dev/null || true
appops set com.oplus.ota RUN_IN_BACKGROUND ignore 2>/dev/null || true
appops set com.oplus.ota RUN_ANY_IN_BACKGROUND ignore 2>/dev/null || true

# Sanitize vibrator intensity (>3 crashes OP46B1 vibrator HAL)
for k in ring_vibration_intensity notification_vibration_intensity haptic_feedback_intensity alarm_vibration_intensity media_vibration_intensity; do
    v=$(settings get system "$k" 2>/dev/null)
    case "$v" in
        [4-9]|[1-9][0-9]*) settings put system "$k" 2 2>/dev/null || true ;;
    esac
done

# Pin kswapd to LITTLE cores (cpu0-5 = 0x3f)
for p in $(pidof kswapd0 2>/dev/null); do
    taskset -p 3f "$p" 2>/dev/null || true
done

# Stop telemetry / unused daemons
for svc in minidumpreader oplus_gaia midasd ostatsd oplus_trace opluscvt bsp_kevent; do
    stop "$svc" 2>/dev/null || true
done
""",
    mode=0o755,
    ctx="u:object_r:system_file:s0",
)

# ------------------------------------------------------------------
# 8. Module 5: Wallpaper fix, PhoneManagerLite, TasWallet, HeyTapSpeechAssist, bootanimation fix
# ------------------------------------------------------------------
write_file(
    S / "my_product/decouping_wallpaper/default/phone_color_default_theme_maps.xml",
    """<?xml version="1.0" encoding="UTF-8"?>
<PhoneColors>
    <PhoneColor name="FF334661">
        <ColorDescription>蓝色</ColorDescription>
        <ColorDescriptionCN>蓝色</ColorDescriptionCN>
        <DefaultWallpaper>default_wallpaper.webp</DefaultWallpaper>
        <DefaultWallpaperLock>default_wallpaper_lock.webp</DefaultWallpaperLock>
    </PhoneColor>
    <PhoneColor name="FFFFFFFF">
        <ColorDescription>白色</ColorDescription>
        <ColorDescriptionCN>白色</ColorDescriptionCN>
        <DefaultWallpaper>default_wallpaper.webp</DefaultWallpaper>
        <DefaultWallpaperLock>default_wallpaper_lock.webp</DefaultWallpaperLock>
    </PhoneColor>
    <PhoneColor name="FF3D3D3D">
        <ColorDescription>黑色</ColorDescription>
        <ColorDescriptionCN>黑色</ColorDescriptionCN>
        <DefaultWallpaper>default_wallpaper.webp</DefaultWallpaper>
        <DefaultWallpaperLock>default_wallpaper_lock.webp</DefaultWallpaperLock>
    </PhoneColor>
    <DefaultWallpaper>default_wallpaper.webp</DefaultWallpaper>
    <DefaultWallpaperLock>default_wallpaper_lock.webp</DefaultWallpaperLock>
</PhoneColors>
""",
    mode=0o644,
    ctx="u:object_r:system_file:s0",
)

pml_src = UNP_STOCK / "del-app/PhoneManagerLite"
pml_dst = S / "my_stock/app/PhoneManagerLite"
if pml_src.exists():
    if pml_dst.exists():
        shutil.rmtree(pml_dst)
    shutil.copytree(pml_src, pml_dst)
    set_ctx_tree(pml_dst, "u:object_r:system_file:s0")
    print("[RESTORE] PhoneManagerLite restored verbatim -> my_stock/app/PhoneManagerLite")

pm_rro = S / "my_product/overlay/PhoneManagerLauncherRRO.apk"
if pm_rro.exists():
    pm_rro.unlink()
    print("[RM] removed redundant PhoneManagerLauncherRRO.apk")

for src_rel, dst_rel in (
    ("app/TasWallet", "my_stock/app/TasWallet"),
    ("priv-app/HeyTapSpeechAssist", "my_stock/priv-app/HeyTapSpeechAssist"),
):
    src = UNP_STOCK / src_rel
    dst = S / dst_rel
    if src.exists():
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
        set_ctx_tree(dst, "u:object_r:system_file:s0")
        print(f"[RESTORE] {src_rel} -> {dst_rel}")

port_rc = S / "product/etc/init/zz_op46b1_port.rc"
if port_rc.exists():
    s = port_rc.read_text(encoding="utf-8")
    s = s.replace("setprop persist.sys.pkwallet.support false", "setprop persist.sys.pkwallet.support true")
    write_file(port_rc, s, mode=0o644, ctx="u:object_r:system_file:s0")

for zname in ("bootanimation.zip", "rbootanimation.zip"):
    zp = S / "my_product/media/bootanimation" / zname
    if zp.exists():
        tmp = Path(f"/tmp/m3_{zname}")
        with zipfile.ZipFile(zp, "r") as zin, zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_STORED) as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "desc.txt":
                    txt = data.decode("utf-8", errors="replace")
                    txt = re.sub(r"^g\s+1080\s+2340\s+0\s+0\s+60", "1080 2340 60", txt, flags=re.M)
                    data = txt.encode("utf-8")
                zi = zipfile.ZipInfo(item.filename, date_time=item.date_time)
                zi.compress_type = zipfile.ZIP_STORED
                zout.writestr(zi, data)
        shutil.move(str(tmp), str(zp))
        os.chmod(zp, 0o644)
        set_ctx(zp, "u:object_r:system_file:s0")
        print(f"[FIX] repacked {zname} desc.txt -> 1080 2340 60 (ZIP_STORED)")

print("V6_M3_APPLY_USERSPACE_DONE")
