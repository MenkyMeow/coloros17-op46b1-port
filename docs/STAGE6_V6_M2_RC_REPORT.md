# V6-M2-RC 早晨验收报告（rev2，含 Round-2 补强）— OP46B1 / PCAM00 ColorOS 17

更新时间：2026-12-28 19:33 UTC（Asia/Shanghai 2026-12-29 03:33）；构建机 Azure VM `azureuser@<BUILD_HOST_IP>`（`/mnt/build/cos17_prep`）。
本版在 rev1 基础上完成：F.56 官方 OTA vendor 完整提取审计、PKV110 ColorOS 15 6GB my_product 审计与落地、PJF110 ColorOS 16 官方链接失效记录跳过、Antigravity 第 2 轮 3 项产物合入；已重新通过全部 5 项硬门禁并覆盖更新 Fastboot 7z 分卷包、Recovery 分段包（新 GoFile 目录）、报告与备份包。

## 0. Round-2 关键变化（文件级实测证据）
| 改动 | 文件/位置 | 证据（sha256 或行号） | 依据 |
|---|---|---|---|
| Charger 电池健康/PD 电流回退 | `sys_root/system_ext/op46b1_port/halshims.jar`（15,079 B） | sha256 `c97ee49626d985a7862fc52c19cf8c94b5560179164c904ea56eb3c0b638bf41`；dex strings 含 `/sys/class/power_supply/battery/charge_full`、`charge_full_design`、`bms/charge_full`、`usb/current_max`、`uisoh` | ag_m2 第 2 轮 `compiled/charger_classes/classes.dex` + `charger/ChargerService.java`（合入源码后重编，`build_components_v6.sh`） |
| 手机管家桌面图标 RRO | `sys_root/my_product/overlay/PhoneManagerLauncherRRO.apk`（8,542 B） | sha256 `00d4a75f64b6f529868f980733306c8a379d85495fa9f6269ff99d2b0c23d2cd`；aapt2：`package=com.op46b1.rro.phonemanager_launcher`、`targetPackage=com.coloros.phonemanager`、`isStatic=true`、`bool/phonemanager_show_launcher_alias=true`；apksigner 证书=AviumUI Release Key（与 PhoneManager.apk 相同 bbe92b0c…）；xattr `u:object_r:vendor_overlay_file:s0` | ag_m2 `fixes/rro_phonemanager/` 源码用我方 aapt2+releasekey 重签 |
| 手机管家兜底 | `sys_root/product/bin/phonemanager_enable.sh`（149 B，0755）+ `zz_op46b1_tune.rc` L43-44 | script sha256 `91bec0401fdf9fe7ac13b009edc5766cb9ffbf2a597e3e719ed7ade11ebe290a`；rc：`on property:sys.boot_completed=1` → `exec_background root root -- /system/bin/pm enable com.coloros.phonemanager/com.oplus.phonemanager.FakeActivity` | ag_m2 `fixes/phonemanager_enable.sh` |
| 隐藏无传感器人脸录入 | 3 个 feature XML | 删除前：`com.oppo.features_allnet_android.xml:10`、`com.oplus.android-features.xml:16`、`oplus.feature.android.xml:6` 各 1 行；删除后 grep 0 命中；3 文件 xattr 仍 `system_file` | ag_m2 `fixes/face_hide.sh`（以 in-place 写保留 xattr） |
| F.56 显示/Vulkan 核对 | `ven_root/build.prop` | F.56 L178 `vendor.display.enable_default_color_mode=1`=V6 L154；F.56 L179 `persist.sys.sf.native_mode=0`=V6 L147；F.56 L163 `ro.hardware.vulkan=adreno`=V6 L181；F.56 L9/V6 L277 `ro.hwui.use_vulkan=` 均空；V6 保留 SDR 三行 L231/232/238 | `v6/f56_ref/F56_VENDOR_AUDIT.md` |
| F.56 6GB/SDM710 cpuset 值内化 | `zz_op46b1_tune.rc` L28-31 | 新增 `audio-app/cpus=1-2`、`camera-daemon/cpus=0-3`、`camera-daemon/mems=0`；rc sha256 `33f8f64acb5989a2c288fdaefdaf58004f046cf24e99ed969728bca90e7c4dda` | F.56 `vendor/etc/init/hw/init.at.target.rc` L102-107 |
| MaterialStateManager level 3→4 | `sys_root/my_product/build.prop` L75/L245 | 原 `persist.sys.oplus.anim_level=3`（对应实机日志 `Animate level 3 lower than MID END`）→ 现 `=4`；build.prop sha256 `ec3f8e61ae061ea5c4000e63fbf60a5ea5c4eb892d69068c6e2b117b098515fa` | PKV110 ColorOS 15 6GB 官方 `my_product/build.prop` L74/95/136 `=4` |
| LMKD 6GB 官方参数 | `sys_root/my_product/build.prop` L304-306 | 新增 `ro.lmk.psi_complete_stall_ms=150`、`ro.lmk.swap_free_low_percentage=20`、`ro.lmk.limit_killing_array_kb=2097152,1572864,1468006,665600` | PKV110 `my_product/build.prop` L64-67/85-88 |
| 6GB 低端档 app_feature | `sys_root/my_product/etc/extension/com.oplus.app-features.xml` L56-60 | 新增 `oplus.osense.appmng.max_expected_bg=String:6-8\|8-8\|12-16\|16-18\|24-18`、`com.android.launcher.light_animator`、`com.android.launcher.minimum_memory_support=true`、`com.oplus.wallpapers.LIGHT_WEIGHT_OS_FUNC`、`com.android.wallpaper.livepicker.LIGHT_WEIGHT_OS_FUNC`；sha256 `b0aae2a32f6df16e1cc63081366f74168b3550ff5d3ef3b4bde631696110e481` | PKV110 `com.oplus.app-features.xml` L2-3/22/30/33 |
| 已装入镜像复核（挂载新 system.img `loop,ro`） | `/tmp/versys`（已卸载） | halshims sha=`c97ee496…`；RRO 8,542 B + `vendor_overlay_file` xattr；script 0755 + system_file；face 3 行 0 命中；anim_level=4 L75/245；ro.lmk L304-306；tune rc 含 zram/cpuset/pm enable | 文件级对照通过 |

## 1. 产出文件（路径 / 字节数 / SHA-256）

### 1.1 整机 Fastboot 一键包（统一 F.56 底包 + V6-M2-RC rev2，7z 分卷 ~1.4 GB/卷）
目录：`/mnt/build/cos17_prep/stage6_v6_out/release_v6_m2_rc/`
| 文件 | 字节数 | SHA-256 |
|---|---:|---|
| `cos17_op46b1_v6_m2_rc_fastboot_f56.7z.001` | 1,468,006,400 | `14920129bc116776b383c0ed975d99b03f04dd70dc4e9a8b47a17d0b08fdf364` |
| `cos17_op46b1_v6_m2_rc_fastboot_f56.7z.002` | 1,468,006,400 | `6adc54ce98057b672833cfa6afa426ae9b5f724ae800f316e254d049bc51f996` |
| `cos17_op46b1_v6_m2_rc_fastboot_f56.7z.003` | 1,183,400,295 | `e8025668b7b1ce194979e2cb83b5ee141d52fc46842183e86ac1ab1d934543d7` |
| `SHA256SUMS.txt` | 884 | 含包内文件及 3 分卷 SHA-256 |
- 合计 4,119,413,095 B；`7z t`：**Everything is Ok**（Files 8，Size 4,931,965,177，Compressed 4,119,413,095）。
- 包内文件：`system.img`（sparse EROFS，4,587,153,164 B，sha256 `c3b2faf4d5e2ff15ca90519a2d906b7ef53059003c03672a2e37635065da2d44`）；`vendor_v6.img`（264,433,664 B，sha `a30d2b472ccda44b0701dd9faffd537504707f093e8e15194a29d78714267800`）；`odm_v6.img`（13,201,408 B，`3886f29be4ff63554d86d50e83cdcf9b0e12d3b6744e01b7b1f27a845f56c79d`）；`boot_m1_gnu.img`（67,108,864 B，`b67e93294b08fbb059b332b70409af96b61f98f8571d7e7028bbb8fd1a65f110`）；`vbmeta_m1_gnu.img`（65,536 B，`28af5e3c8d1f0608854e28a587bd03bad671e06be1d885fe1030160e848889d3`）；`一键刷机.bat`（`44218e7f…`）；`README.txt`（`5fe0f855…`）；`SHA256SUMS.txt`。

### 1.2 m1_gnu 最小单刷包（内核未改动，哈希同 rev1）
目录：`/mnt/build/cos17_prep/stage6_v6_out/m1_gnu/`
- `boot_m1_gnu.img` 67,108,864 B `b67e93294b08fbb059b332b70409af96b61f98f8571d7e7028bbb8fd1a65f110`
- `vbmeta_m1_gnu.img` 65,536 B `28af5e3c8d1f0608854e28a587bd03bad671e06be1d885fe1030160e848889d3`
- `cos17_op46b1_v6_m2_rc_m1gnu_boot_vbmeta.zip` 67,175,064 B `f76080cc2507d8f3e06ea84628747f3eac3ec43a2274e72a784d48c22840a51b`

### 1.3 Recovery 分段包（rev2 重新生成：非 ZIP64、`signapk -w`、`unzip -t` + 末块抽取 + footer 0xFFFF 校验通过）
**新 GoFile 下载页：https://gofile.io/d/YX3nMSDK**
| 文件 | 字节数 | SHA-256 |
|---|---:|---|
| `cos17_op46b1_stage6_v6_part1_system_a.zip` | 1,543,522,668 | `0279b86da75e498bc3c7fd96fcede7f159940e99791c928774c448c6e3fd243a` |
| `cos17_op46b1_stage6_v6_part2_system_b.zip` | 1,543,522,705 | `03c80168a44df6941c7256139141c82f20739ace3fa5feddbe73053793e88b3f` |
| `cos17_op46b1_stage6_v6_part3_system_c.zip` | 1,500,321,964 | `1c62e3ace17acba831466db0766b44bab506f8646d10abb842e8655b0987c51b` |
| `cos17_op46b1_stage6_v6_vendor_boot_vbmeta.zip` | 344,810,311 | `ee5d021d7c377dbbe9234cec4ec52a4fb0a6a3744379d05efea055041a5262c4` |
| `cos17_op46b1_stage6_v6_extras_root_fastboot.zip` | 82,597,457 | `910659403ad71fc3e586ac14bbc3a10e405a341cd257bd223c2faf573099f42e` |
本地：`stage6_v6_out/packages/`；元数据 `stage6_v6_out/pkg_manifest.json`（system_img sha=1123ecc4…，gofile=YX3nMSDK）。

### 1.4 原始镜像（`stage6_v6_out/images/`）
| 镜像 | 字节数 | 上限 | SHA-256 |
|---|---:|---:|---|
| `system.img`（raw EROFS） | 4,587,311,104 | 5,050,000,000 ✅ | `1123ecc4c322277fdab638b6f7d3f5d3b7c6bf1a45edc080b49877332dca9b6d` |
| `vendor_v6.img` | 264,433,664 | 1,996,488,704 ✅ | `a30d2b472ccda44b0701dd9faffd537504707f093e8e15194a29d78714267800` |
| `odm_v6.img` | 13,201,408 | 268,435,456 ✅ | `3886f29be4ff63554d86d50e83cdcf9b0e12d3b6744e01b7b1f27a845f56c79d` |
| `boot_v6.img`(=m1_gnu) | 67,108,864 | 67,108,864 ✅ | `b67e93294b08fbb059b332b70409af96b61f98f8571d7e7028bbb8fd1a65f110` |
| `vbmeta_v6.img`(=m1_gnu) | 65,536 | 65,536 ✅ | `28af5e3c8d1f0608854e28a587bd03bad671e06be1d885fe1030160e848889d3` |

### 1.5 完整备份包（覆盖更新）
`/mnt/build/cos17_prep/github_backup/cos17_op46b1_v6_backup.tar.gz`：**236,445,578 B**，SHA-256 `8d2b36789a56d9031cb4658af0116d99e2992979d68cfb396b446ab7d5e52b3f`
含 `docs/`（PORTING_CHRONICLE/GUIDE、F56/PKV110 审计、历史报告与本报告副本）、`kernel/`（内核 diff/config diff/构建脚本）、`userspace/`（p12_scripts、build_components_v6.sh、switch_to_v6_final.sh、unmerged_notes.md、halshims/motor 源码）、`ag_m2/`（含第 2 轮 compiled/fixes/round3 只读副本）、`reference/`（f56_extracted、pkv110_extracted）、`packaging/`、`logs/`（m2_*/m3_* 全量）。

## 2. 门禁与校验汇总（全 PASS）
| 项目 | 结果 | 依据 |
|---|---|---|
| 大小上限 | PASS | system 4,587,311,104 ≤ 5,050,000,000；vendor 264,433,664 ≤ 1,996,488,704；odm 13,201,408；boot 67,108,864；vbmeta 65,536 |
| fsck.erofs 1.7.1 | PASS | system rc=0；vendor rc=0 |
| fsck.erofs 1.9.4 | PASS | system rc=0；vendor rc=0 |
| security.selinux xattr | PASS | `XATTR_TOTAL 17971 MISSING 0`（round2 新增 RRO/script 等已打标） |
| secilc -m -M true -G -N -v -c 31 | PASS | PLAT_POLICY_VERS=202604；`SECILC_OK policy=1791968 bytes` |
| property_info_checker | PASS | `PROPINFO_RC=0 LINES=0` |
| checkvintf --check-compat --kernel 5.10.225 | PASS | `CHECKVINTF_RC=0`；`COMPATIBLE` |
| HWC Composer MD5 | PASS | `f2c9a2bcafb2405dcca3508da7453a44`（ven_root/bin/hw/vendor.qti.hardware.display.composer-service） |
| vendor.usb.use_gadget_hal=1 / 调试 ADB / skiavk / no low_ram | PASS | 全部静态检查 PASS |
| 保留组件红线 | PASS | Athena/Stk/CarrierConfig/DisplayCutoutEmulationWaterfallOverlay/halshims/MotorHelper/zz_port.rc/zz_tune.rc KEEP_OK |
| AVB | PASS | boot digest = vbmeta boot digest = `37befde000ed4bbc0517161f1415e67c80a5cc654acf98706b17b00c506b673e` |
| 7z 分卷 | PASS | `7z t` Everything is Ok |
| Recovery ZIP（rev2） | PASS | 5 包全部 `unzip -t` + 末块 `unzip -p` SHA + signapk footer，≤1.55GiB，非 ZIP64 |

内核（m1_gnu，rev1 已验，本轮未改）：有效 `--target=aarch64-linux-gnu`、vmlinux 683,833,576 B、dtb 含 `ramoops@b7e00000`（unpack+dtc 复核）、AVB 一致。

## 3. 四方对照摘要（F.56 / PJF110 / PKV110 / 既有 donor 与 V6 落地）
1. **OP46B1 F.56 (ColorOS 11 BLOCK OTA)**：已完整重建 vendor.img（1,996,488,704 B ext4，`mount -o loop,ro` 无截断）并抽取参考文件。显示/Vulkan 四属性与 V6 ven_root **完全一致**（enable_default_color_mode=1 / native_mode=0 / vulkan=adreno / use_vulkan 空）；F.56 **无 Dolby 文件、无 resonantFrequencyHz 配置**，thermal-engine.conf 双方均为占位；F.56 `powerhint.xml`（QTI perf 3 条 sdm710 hint）与 `perfconfigstore.xml`（含 `ro.vendor.qti.sys.fw.bg_apps_limit=60`、`ro.lmk.enable_userspace_lmk=false`、`vendor.perf.gestureflingboost.enable=true`）无消费者（V6 用 lineage-libperfmgr + powerhint.json），仅参考；F.56 `init.at.target.rc` 的 cpuset 值 `audio-app=1-2`、`camera-daemon=0-3/mems 0` 已内化入 `zz_op46b1_tune.rc`。详见 `v6/f56_ref/F56_VENDOR_AUDIT.md`。
2. **一加 Ace 3V PJF110 ColorOS 16 (16.0.5.1001 F.15)**：页面官方入口 `component-ota-cn.allawntech.com/downloadCheck?...` 返回 `responseCode=2306`（curl 与带 UA/Referer 均失败，非直链；其余为需登录网盘）→ 按规则 10 分钟内记录并跳过（证据在 `PKV110_6GB_AUDIT.md` 第 3 节）；V6 保留此前已用的 PJF110_17.0.1.200(CN01) ColorOS 17 高通中端 donor 作为 OSense/PowerHAL 基线。
3. **OPPO A5 活力版 PKV110 ColorOS 15 6GB (15.0.0.904 C.37)**：只用 `payload-dumper-go -p my_product` 提取 EROFS（410,472,448 B）后立即删除 5.42 GB 原包；提取并落地 6GB 档官方减负值：`anim_level=4`（修复 MaterialStateManager level 3 告警）、3 条 `ro.lmk.*`、5 条低端档 app_feature（max_expected_bg / launcher light_animator / minimum_memory_support / wallpapers & livepicker LIGHT_WEIGHT）；PKV 无 low_ram=true 确认红线一致。详见 `v6/pkv_ref/PKV110_6GB_AUDIT.md`。
4. **Antigravity 第 2 轮 & 既有架构**：ChargerService(uisoh 66% 真实健康 + current_max 回退)、PhoneManagerLauncherRRO（releasekey 重签 + xattr vendor_overlay_file + rc pm enable 兜底）、face_hide 3 处 feature 已全部落地并镜像内复核；V6 既有 M1-gnu 内核（VSOCKETS/FQ_CODEL/CRYPTO_ZSTD/UTS/ramoops/download_mode=0）、DP 420+去挖孔 FrameworkOverlay、DSDS 4G、调试 ADB(`mtp,adb`)、gadget_hal=1、skiavk、6GB 四层调优（cpuset/schedtune/cpu_boost/kgsl/UFS/vm/zram zstd/powerhint.json）保持不变。

## 4. 未闭环项（与 rev1 相同，新增参考结论）
1. **插正常 SIM 开数据/IMS PDN 硬死锁**：已含 `CONFIG_NET_SCH_FQ_CODEL=y` + 可用 ramoops dtb，待实机复现取 `/sys/fs/pstore/console-ramoops-0` 定位；F.56 vendor 无 CNE/IMS 可直接复用配置，需 V5 vs V6 IMS/CNE/CarrierConfig 差分。
2. **振动器 resonantFrequencyHz=NaN**：F.56 无谐振频率配置文件/HAL 仅引用 `/sys/class/leds/vibrator`；V6 ven_root 使用 ColorOS 17 AIDL 桥接 + donor QTI HIDL impl（md5 与 F.56 不同），无低风险配置修复，未强换 HAL。
3. **杜比入口空白**：F.56 无任何 Dolby 文件；V6 保留 donor DAX3 配置与 `vendor.dolby.hardware.dms@2.0`；缺 UI 侧 DolbyMainActivity/AudioEffectCenter 的进一步反编译验证。
4. **原厂相机**：缺 AIDL `IAllocator/default`（SDM710 仅 HIDL allocator）+ 缺 `oplus_camera_config`（F.56 也没有 odm/my_product 相机配置，F.56 是旧版 OppoCamera.apk）；阻塞点未变。
5. **人脸**：无 face 包/HAL，已隐藏 3 处 feature 入口。
6. **Vulkan 蓝黄偏色 / UDFPS 提示 / PhoneManager RRO 实机生效 / Phonemanager rc 兜底**：静态已做，需实机验证；UDFPS 日志经 ag_m2 反编译确认是 AOSP 防御分支故未改 SystemUI。

## 5. 明早 Windows PowerShell 5.1 拉取与刷机命令（不用 `{a,b}` 花括号；rev2 文件名不变但哈希已更新）
```powershell
$k = "$env:USERPROFILE\Downloads\<REDACTED_KEY_FILE>"
$dst = "$env:USERPROFILE\Downloads\v6_m2_rc_r2"
New-Item -ItemType Directory -Force $dst | Out-Null
scp -i $k azureuser@<BUILD_HOST_IP>:/mnt/build/cos17_prep/stage6_v6_out/release_v6_m2_rc/cos17_op46b1_v6_m2_rc_fastboot_f56.7z.001 $dst
scp -i $k azureuser@<BUILD_HOST_IP>:/mnt/build/cos17_prep/stage6_v6_out/release_v6_m2_rc/cos17_op46b1_v6_m2_rc_fastboot_f56.7z.002 $dst
scp -i $k azureuser@<BUILD_HOST_IP>:/mnt/build/cos17_prep/stage6_v6_out/release_v6_m2_rc/cos17_op46b1_v6_m2_rc_fastboot_f56.7z.003 $dst
scp -i $k azureuser@<BUILD_HOST_IP>:/mnt/build/cos17_prep/stage6_v6_out/release_v6_m2_rc/SHA256SUMS.txt $dst
scp -i $k azureuser@<BUILD_HOST_IP>:/mnt/build/cos17_prep/stage6_v6_out/m1_gnu/boot_m1_gnu.img $dst
scp -i $k azureuser@<BUILD_HOST_IP>:/mnt/build/cos17_prep/stage6_v6_out/m1_gnu/vbmeta_m1_gnu.img $dst
scp -i $k azureuser@<BUILD_HOST_IP>:/mnt/build/cos17_prep/github_backup/cos17_op46b1_v6_backup.tar.gz $dst
Get-FileHash -Algorithm SHA256 "$dst\cos17_op46b1_v6_m2_rc_fastboot_f56.7z.001"
Get-FileHash -Algorithm SHA256 "$dst\boot_m1_gnu.img"
7z x "$dst\cos17_op46b1_v6_m2_rc_fastboot_f56.7z.001" -o"$dst\fastboot_kit" -y
cd "$dst\fastboot_kit"; fastboot devices; .\一键刷机.bat
```
Recovery 分段包从 GoFile 新页 https://gofile.io/d/YX3nMSDK 下载（5 个 zip 哈希见 1.3 节）。
