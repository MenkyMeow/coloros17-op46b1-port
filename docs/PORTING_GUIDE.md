# OPPO Reno 初代 (OP46B1) ColorOS 17 移植与复现指南 (PORTING_GUIDE)

## 0. 前置
- 设备须已刷入 OP46B1 官方 ColorOS 11 **F.56 统一底包**（dc: `RKQ1.201217.002/1736421576479`），已解锁 bootloader；adb/fastboot 在 Windows 可用。
- 构建机：Azure Linux VM `azureuser@<BUILD_HOST_IP>`，SSH 私钥本地保管（`<REDACTED_KEY_FILE>`），任务均加锁 `flock /tmp/vm_build.lock`。
- 只读参考源码树 `/mnt/build/avium17`（工具在 `out/host/linux-x86/bin`）。

## 1. 目录速查
```
B=/mnt/build/cos17_prep
B/v6/sys_root           system 分区树（erofs 源）
B/v6/ven_root           vendor 分区树
B/v6/kernel_work        kernel 源码 + out（M1-gnu）
B/v6/src                halshims / motor / overlay 源码
B/v6/p12_scripts        内核/打包/检查脚本（kw_m1gnu_build.sh, kw_finish_m1.py, kw_make_boot_m1gnu.sh, v6_m2_static_fixes.py, v6_repack_gates.sh, v6_make_release_m2.sh, v6_m2_final_checks.sh）
B/v6/build_components_v6.sh  重编 halshims.jar + Op46b1MotorHelper.apk
B/v6/switch_to_v6_final.sh   M3 切标准发布版 ADB
B/stage6_v6_out/{images,logs,m1_gnu,release_v6_m2_rc,packages}
B/v6/unmerged_notes.md  未合入原因清单
```

## 2. 内核复现（M1-gnu）
```bash
B=/mnt/build/cos17_prep; KW=$B/v6/kernel_work; LOG=$B/stage6_v6_out/logs
# 源码改动位于 $KW/kernel（5 文件：msm-poweroff.c, sys.c, utsname_sysctl.c, version.c, utsname.h）
# .config = avium17 KERNEL_OBJ/.config + VSOCKETS/VSOCKETS_DIAG/FQ_CODEL（CRYPTO_ZSTD/PSTORE* 参考已开）
nohup bash $B/v6/p12_scripts/kw_m1gnu_build.sh > $LOG/kw_m1gnu_run.log 2>&1 </dev/null &
# 等待日志出现 KW_M1GNU_BUILD_OK（LTO 阶段约 10 分钟）
python3 $B/v6/p12_scripts/kw_finish_m1.py      # init_uts_ns+0x86 3 字节补丁 4.19.325->5.10.225, gzip -9 重压 Image.gz
bash    $B/v6/p12_scripts/kw_make_boot_m1gnu.sh # mkbootimg(header v2, cmdline 同 boot_v5, 新 dtb) + avbtool + vbmeta(flags=3) + 4 项门禁
```
要点：`CLANG_TRIPLE=aarch64-linux-gnu-`（切勿用 `aarch64-linux-android-`，会卡第一屏）；`LLVM=1 LLVM_IAS=1`；`CROSS_COMPILE_ARM32/COMPAT`；保留 `.git` 与 `KernelSU/.git`；校验 `.o.cmd` 最后一个 `--target=` 必须是 `aarch64-linux-gnu`；dtb 必须含 `ramoops@b7e00000`。

## 3. 用户态组件重编
```bash
cd $B/v6 && bash build_components_v6.sh        # 产出 v6/out/{halshims.jar,Op46b1MotorHelper.apk,...}
# 若 classes 目录被 root 占有，先 sudo rm -rf 再跑
sudo cp -f v6/out/halshims.jar sys_root/system_ext/op46b1_port/halshims.jar
sudo cp -f v6/out/Op46b1MotorHelper.apk sys_root/system_ext/priv-app/Op46b1MotorHelper/Op46b1MotorHelper.apk
sudo getfattr -d -m - <file>                   # 确认 security.selinux=u:object_r:system_file:s0
```

## 4. 静态修复与 6GB 调优
```bash
sudo python3 $B/v6/p12_scripts/v6_m2_static_fixes.py   # 幂等：HybSwapd 关、AON 删、ILocAidlGnss/loc_launcher 删、24 个错配 overlay 删、wallpapers 补
# 注意：新建目录/文件/zz_op46b1_tune.rc 必须 setfattr security.selinux=u:object_r:system_file:s0
```
调优在 `sys_root/product/etc/init/zz_op46b1_tune.rc`（cpuset/stune/cpu_boost/kgsl/UFS/vm/zram zstd props）。

## 5. 重封镜像 + 5 项硬门禁
```bash
nohup bash $B/v6/p12_scripts/v6_repack_gates.sh > $B/stage6_v6_out/logs/m2_repack_gates.log 2>&1 </dev/null &
# 以 azureuser 运行（脚本内部 sudo mkfs/mount）；/tmp/vm_build.lock 需可写(666)
bash $B/v6/p12_scripts/v6_m2_final_checks.sh   # 体积/HWC MD5/gadget_hal/adb/skiavk/low_ram/保留组件/AVB
```
门禁：fsck.erofs 1.7.1 + 1.9.4 (rc=0)；xattr MISSING=0；secilc c=31；property_info_checker rc=0；checkvintf --kernel 5.10.225 COMPATIBLE。

## 6. V6-M2-RC 打包
```bash
nohup bash $B/v6/p12_scripts/v6_make_release_m2.sh > $B/stage6_v6_out/logs/m2_release_run.log 2>&1 </dev/null &
# 产物：stage6_v6_out/release_v6_m2_rc/cos17_op46b1_v6_m2_rc_fastboot_f56.7z.00x (+SHA256SUMS.txt)
#       stage6_v6_out/m1_gnu/{boot_m1_gnu.img,vbmeta_m1_gnu.img,cos17_op46b1_v6_m2_rc_m1gnu_boot_vbmeta.zip}
python3 /mnt/build/cos17_prep/v6_pkg.py        # Recovery 非 ZIP64 signapk -w 分段包 + GoFile 上传 + pkg_manifest.json
```

## 7. 刷机（Windows PowerShell 5.1 / cmd；勿用 {a,b} 花括号）
### 7.1 拉取（本地 PowerShell，具体文件名/哈希见验收报告）
```powershell
$k = "$env:USERPROFILE\Downloads\<REDACTED_KEY_FILE>"
$dst = "$env:USERPROFILE\Downloads\v6_m2_rc"
New-Item -ItemType Directory -Force $dst | Out-Null
scp -i $k azureuser@<BUILD_HOST_IP>:/mnt/build/cos17_prep/stage6_v6_out/release_v6_m2_rc/cos17_op46b1_v6_m2_rc_fastboot_f56.7z.001 $dst
scp -i $k azureuser@<BUILD_HOST_IP>:/mnt/build/cos17_prep/stage6_v6_out/release_v6_m2_rc/cos17_op46b1_v6_m2_rc_fastboot_f56.7z.002 $dst
# ...若存在 .003/.004 逐个拉取
scp -i $k azureuser@<BUILD_HOST_IP>:/mnt/build/cos17_prep/stage6_v6_out/release_v6_m2_rc/SHA256SUMS.txt $dst
```
### 7.2 解压与合并（7-Zip 官网版或已装 7z）
```powershell
7z x "$dst\cos17_op46b1_v6_m2_rc_fastboot_f56.7z.001" -o"$dst\fastboot_kit" -y
Get-FileHash -Algorithm SHA256 "$dst\fastboot_kit\system.img"
```
### 7.3 Fastboot 刷机（进 fastboot 后）
```powershell
cd "$dst\fastboot_kit"
fastboot devices
.\一键刷机.bat
# 等价手工命令：
# fastboot flash system system.img
# fastboot flash vendor vendor_v6.img
# fastboot flash odm odm_v6.img
# fastboot flash boot boot_m1_gnu.img
# fastboot --disable-verity --disable-verification flash vbmeta vbmeta_m1_gnu.img
# fastboot reboot
```
### 7.4 仅测内核（最小包）
```powershell
scp -i $k azureuser@<BUILD_HOST_IP>:/mnt/build/cos17_prep/stage6_v6_out/m1_gnu/boot_m1_gnu.img $dst
scp -i $k azureuser@<BUILD_HOST_IP>:/mnt/build/cos17_prep/stage6_v6_out/m1_gnu/vbmeta_m1_gnu.img $dst
fastboot flash boot boot_m1_gnu.img
fastboot --disable-verity --disable-verification flash vbmeta vbmeta_m1_gnu.img
fastboot reboot
```
### 7.5 Recovery 分段包（如用 recovery sideload）
```powershell
adb reboot "recovery"
# 进入 recovery 后，逐个 adb sideload（part1 -> part2 -> part3）
adb sideload "$dst\cos17_op46b1_stage6_v6_part1_system_a.zip"
adb sideload "$dst\cos17_op46b1_stage6_v6_part2_system_b.zip"
adb sideload "$dst\cos17_op46b1_stage6_v6_part3_system_c.zip"
fastboot flash vendor vendor_v6.img
fastboot flash boot boot_v6.img
fastboot --disable-verity --disable-verification flash vbmeta vbmeta_v6.img
```
（Recovery ZIP 实际文件名以 `pkg_manifest.json` / 报告为准。）

## 8. 测试期调试 ADB 与 M3 切正式版
- RC 构建保留：`ro.adb.secure=0`、`ro.debuggable=1`、`vendor.usb.use_gadget_hal=1`、`persist.sys.usb.config=mtp,adb` 与 rc 强制 adbd。
- V6-FINAL（M3）在 VM 上运行（勿在 M2 前执行）：
```bash
sudo bash /mnt/build/cos17_prep/v6/switch_to_v6_final.sh   # 去调试 ADB 属性/rc 强制，保持 use_gadget_hal=1
# 然后按第 5 节重新 repack+gates+打包
```

## 9. 复现排障
- 卡第一屏：先查 `.o.cmd` 的最终 `--target=` 是否 `aarch64-linux-gnu`；比对 `unpack_bootimg` 头部字段（header v2、base 0、kernel_offset 0x8000、ramdisk_offset 0x1000000、tags_offset 0x100、dtb_offset 0x1f00000、pagesize 4096、cmdline 同 boot_v5）。
- 任意新增文件卡门禁 2：`setfattr -n security.selinux -v u:object_r:system_file:s0`。
- 打包脚本若报 `/tmp/vm_build.lock Permission denied` 或日志文件 Permission denied：`sudo chmod 666 /tmp/vm_build.lock`、`sudo chown -R azureuser $B/stage6_v6_out/logs`。
- 重启后抓内核崩溃：`adb shell cat /proc/last_kmsg` 或新内核 `adb shell cat /sys/fs/pstore/console-ramoops-0`（ramoops dtb 已确认打包入 boot）。

## 10. Round-2 补强要点（rev2）
- F.56 参考审计：`v6/f56_ref/F56_VENDOR_AUDIT.md`（`extracted/` 存 vendor build.prop、powerhint.xml、perf、vibrator rc/xml、init.at.target.rc）；PKV110 6GB 审计：`v6/pkv_ref/PKV110_6GB_AUDIT.md`（`extracted/` 存 my_product build.prop、app-features、osense 配置）。
- 新增组件：`sys_root/my_product/overlay/PhoneManagerLauncherRRO.apk`（releasekey 签名，vendor_overlay_file）、`sys_root/product/bin/phonemanager_enable.sh`（0755 system_file）；`halshims.jar` 15,079 B（含 ChargerService uisoh/current_max 回退）。
- `my_product/build.prop`：anim_level=4（2 处）、ro.lmk 6GB 3 行；`com.oplus.app-features.xml`：5 条 6GB 低端档 app_feature；`product/etc/init/zz_op46b1_tune.rc`：audio-app=1-2 / camera-daemon=0-3+mems 0、boot_completed pm enable 兜底。
- 人脸 feature 已按 `face_hide` 隐藏 3 处（`com.oppo.features_allnet_android.xml` / `com.oplus.android-features.xml` / `oplus.feature.android.xml`）；如未来有真实人脸 HAL，请从 v5/原始 donor 恢复这 3 行。

## V6-M3-RC 关键经验沉淀 (2026-12-29)
1. **高通 `download_mode=0` 下 ramoops 仍为空的根因**：`msm-poweroff.c` 在 `get_dload_mode()==0` 时默认走 `PON_POWER_OFF_HARD_RESET` 断电清 DRAM；必须在 `msm_restart_prepare()` 中对 `in_panic` 强制 `PON_POWER_OFF_WARM_RESET`，且 DTS `ramoops@b7e00000` 必须加 `no-map;`。
2. **Android `Process.setArgV0` 截断规则**：`current->comm` 仅保留包名**末尾 15 字符**（`com.android.settings` → `ndroid.settings`），且子线程读取需查 `current->group_leader->comm`。
3. **Android `MediaCodecsXmlParser` 顶层入口**：`/vendor/etc/` 仅有 `media_codecs_c2.xml`（`<Included>` 根标签）不会被直接加载，必须提供顶层 `<MediaCodecs>` 根标签的 `media_codecs.xml` 与 `media_codecs_performance.xml` 进行 `<Include>`。
4. **3.5mm 耳机孔移植**：从无耳机孔供体（如一加 13）移植到带 3.5mm 孔老机型时，务必通过 RRO 覆盖 `config_useDevInputEventForAudioJack=true`。
5. **ColorOS 17 手机管家图标**：SDK≥40 下本体会禁用 `FakeActivity`，需直接原样恢复供体 `del-app/PhoneManagerLite`。

## V6-M5-RC Notes (2026-12-29)
- Do NOT restore `service.sh` or `early.sh`; keep all settings native.
- Always run offline `idmap2 create` + `dump --verbose` after rebuilding any RRO in `product/overlay/` and ensure 0 warnings + `ZIP_STORED` `resources.arsc`.
- `Op46b1SystemUIOverlay.apk` overrides SystemUI's 5 hardcoded `com.oplus.camera` strings to `org.lineageos.aperture`.
- `一键刷机.bat` and `README.txt` must always be encoded as GBK (`cp936`) + CRLF (`\r\n`) and never call `fastboot -w`.

## V6-M5.1-RC Notes (2026-12-30)
- Always run `check_perm_defs_gate.py` against loop-mounted `ms`, `mv`, `mo` images before packaging to guarantee 0 XML errors, 0 orphan tags, and 0 duplicate `<permission>` definitions.
- OP46B1 Bootloader ignores `fastboot reboot recovery` (boots straight into OS); always enter Recovery manually from Fastboot menu (`Vol` -> `Recovery Mode` -> `Power`).

## V6-M6-RC 关键经验沉淀 (2026-12-30)
1. **切勿重签特权系统 APK**：`PhoneManager.apk` 二进制改字重签会触发 `SignType:UNKNOWN` 导致 `com.oplus.permission.safe.SECURITY` 拒绝；应保留官方签名原包，并通过删配置 JSON（如 `super_computing_config.json`）或 `<component-override>` 隐藏不兼容入口。
2. **「关于本机」顶部 ColorOS 17 标志依赖 `com.oplus.ota` 启用状态**：`OtaUpdateController.getAvailabilityStatus()` 会检测 `com.oplus.ota` 是否启用；正确做法是保留原版 `OTA.apk` 并用 `system_ext/etc/sysconfig/op46b1_component_overrides.xml` 禁用其全部后台 receiver/service。
3. **光学指纹光斑与图标**：缺高亮光斑先查 `persist.vendor.fingerprint.optical.iconnumber=1`；退回旧版图标先查 `my_product/overlay/SystemUIFingerprintRes_17_0_New_*.apk` 是否齐全。
4. **C2 视频解码偏色**：`libgrallocutils.so` 补丁可能被 `libqcodec2_v4l2codec.so` 显式请求的 `0x7fa30c06` (`VENUS_UBWC`) 绕过；仅改 `PixelFormatOutputHelper` 与输出格式表即可保留 RGBA UI UBWC 满帧与 H.265 录屏。
5. **升降前摄假挖孔**：若 `mDisplayCutout=null` 仍有黑点，优先检查 `odm/overlay/SystemUIOverlay*.apk` 的 `rounded_corner_top`/`bottom` 矢量遮罩。
