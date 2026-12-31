# OP46B1 官方 F.56 (ColorOS 11 / Android 11 BLOCK OTA) vendor 参考审计

来源：`https://gauss-opexcostmanual-cn.allawnfs.com/remove-f35948be24281f58fd0389e4c84997aa/component-ota/25/01/13/199341c33a654d918cd8bc77a24bd42a.zip`（3,958,413,799 B，SignApk 签名）
提取方式：`unzip -p f56.zip vendor.transfer.list / vendor.new.dat.br` → 流式 brotli 解压（1,389,547,520 B）→ 按 transfer.list v4 `new/zero/erase` 区间重建 `vendor.img`（1,996,488,704 B，ext4，UUID 74bb8d94-0bc2-4511-87f7-f6590e3d0d70）→ `mount -o loop,ro` 完整读取，无 debugfs 截断问题。参考文件已抽取到 `v6/f56_ref/extracted/`（仅只读参考，未复制任何 F.56 APK/SO/HAL/SELinux 策略进 ColorOS 17）。

## 1. 显示 / Vulkan 属性（F.56 vendor/build.prop vs V6 ven_root/build.prop）
| 属性 | F.56 行号/值 | V6 ven_root 行号/值 | 结论 |
|---|---|---|---|
| `vendor.display.enable_default_color_mode` | L178 `=1` | L154 `=1` | 一致，保持 |
| `persist.sys.sf.native_mode` | L179 `=0` | L147 `=0` | 一致，保持 |
| `ro.hardware.vulkan` | L163 `=adreno` | L181 `=adreno` | 一致，保持 |
| `ro.hwui.use_vulkan` | L9 空值 | L277 空值 | 一致，保持（不强制 Vulkan） |
| `persist.sys.sf.color_saturation` | L174 `=1.0` | — | 参考 |
| `debug.sf.hw` | L176 `=0` | — | 参考 |
V6 额外保留 P1.2 的 8-bit SDR 收敛三行：`ro.surface_flinger.has_HDR_display=false`(L231)、`has_wide_color_display=false`(L232)、`use_color_management=false`(L238) 及 `debug.hwui.renderer=skiavk`(L326)，与 F.56 原厂默认 8-bit 面板一致，不动。

## 2. 振动器谐振频率（resonantFrequencyHz=NaN）
- F.56 vendor 中无独立谐振频率配置文件：`vendor/etc/init/vendor.qti.hardware.vibrator.service.rc` 仅注册 `/vendor/bin/hw/vendor.qti.hardware.vibrator.service`（class hal, user system, group system input）；`/vendor/lib64/vendor.qti.hardware.vibrator.impl.so` 只硬编码 `/sys/class/leds/vibrator` 节点；`grep -rIl resonant /tmp/f56v/etc` 无命中；vendor/build.prop 无 vibrator/haptic 属性。
- 二进制差异（md5）：F.56 `bin/hw/vendor.qti.hardware.vibrator.service` ff99feac… vs V6 ven_root 6ddfbf27…；`lib64/vendor.qti.hardware.vibrator.impl.so` 9ad01c5a… vs 5f542ba9…；`libqtivibratoreffect.so` 788b3498… vs 61e83b2b…；ven_root 另有 ColorOS 17 AIDL 桥接库 `android.hardware.vibrator-V2-ndk.so`(93960 B)。
- 结论：NaN 来自 ColorOS 17 AIDL Vibrator 适配层从 donor/QTI HIDL HAL 取 Capacities 时未填 resonantFrequencyHz，F.56 无配置可抄；替换 F.56 HAL 会有 ColorOS 17 AIDL/VINTF 兼容风险，未改动（保持 ven_root 现有 HAL，记录为未闭环参考）。

## 3. 杜比 / 音频配置
- F.56 vendor 无任何 Dolby 文件（`find /tmp/f56v -iname "*dolby*" -o -iname "*dax*" -o -iname "*ds2*"` 仅命中 libadaptlaunch/libhwc 等无关名），OPPO Reno 原厂不含 Dolby 授权栈。
- F.56 vendor/build.prop：`vendor.audio.dolby.ds2.enabled=false`(L86)、`vendor.audio.dolby.ds2.hardbypass=false`(L87)、`vendor.audio_hal.period_size=192`(L64)。
- V6 ven_root 同样保持 `vendor.audio.dolby.ds2.enabled=false`(L54/L319)、`ds2.hardbypass=false`(L55/L318)，并含 donor ColorOS 17 完整 Dolby 栈：`etc/dolby/dax-{default,moto_1,moto_2,moto_3,default-spatializer}.xml`、`etc/init/vendor.dolby.hardware.dms@2.0-service.rc`、`init.dolby.rc`、`vendor.dolby.media.c2@1.0-service.rc`、`lib64/vendor.dolby.hardware.dms@2.0-impl.so/-dolby.so/-spatial.so`、`etc/media_codecs_dolby_audio.xml`、`ro.vendor.dolby.dax.version=DAX3_3.7.0.8_r1`(L317)。无 F.56 可替换项，保留现状。

## 4. SDM710 真实温控 / perf / powerhint / cpuset
- `vendor/etc/thermal-engine.conf`：F.56 与 V6 均为默认 2 行占位注释（温控由 QTI thermal HAL 与内核 LMH/DTS 承担），一致。
- `vendor/etc/powerhint.xml`（F.56 81 行）：3 条 QTI perf HAL hint，Target=sdm710，Id 0x1331/0x1332/0x1333，Resources 含六核 `0x40C68100..0x40C68150`（CPU0-5 小核）有效频率掩码 `0xFFFFFFFA`、`0x4143C100,0x3E6`（GPU/bus 类节点）、`0x41440100,0x5F`、`0x41820000,0x14`（摄像头 30fps/preview 场景）。V6 ven_root 未部署 QTI perf HAL（仅 PowerHAL lineage-libperfmgr + `etc/powerhint.json` 74 节点，SDM710 频点 576000/652800/1132800/1209600/1363200/2208000、GPU 355M/504M、bus 144M/300M），故 F.56 powerhint.xml 无消费者，仅作频点对照参考。
- `vendor/etc/perf/perfconfigstore.xml`（F.56 37 行）：`vendor.debug.enable.lm=true`、`vendor.iop.enabled=false`、`ro.vendor.qti.sys.fw.bg_apps_limit=60`、`ro.vendor.iocgrp.config=1`、`ro.lmk.enable_userspace_lmk=false`、`vendor.perf.gestureflingboost.enable=true`；`perfboostsconfig.xml` 211 行（QTI perf HAL boost 表）。已抽取 `extracted/perf/` 参考。
- `vendor/etc/init/hw/init.at.target.rc`（F.56）：`write /dev/cpuset/audio-app/cpus 1-2`（L102）；`mkdir /dev/cpuset/camera-daemon; write .../cpus 0-3; .../mems 0`（L105-107）。已将这两条真实频段约束内化写入我方 `sys_root/product/etc/init/zz_op46b1_tune.rc`（audio-app=1-2、camera-daemon=0-3+mems 0），其余保持我们的 6+2 cpuset（background/restricted 0-5，top-app/foreground 0-7）。
- `vendor/etc/init/android.hardware.power-service.lineage-libperfmgr.rc` 在 V6 使用 `powerhint.json`（非 F.56 QTI perf 格式），保持。
