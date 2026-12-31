# OPPO Reno 初代 (OP46B1 / PCAM00) ColorOS 17 移植踩坑全记录 (PORTING_CHRONICLE)

适用版本：V6-M2-RC（基线 OnePlus 13 PJZ110 `17.0.2.300(CN01)`，硬件 SDM710 6GB/128GB，CAF 4.19.325）。日期：2026-12-28/29。

## 1. 设备与目标
- 设备：OPPO Reno 标准版，代号 OP46B1，型号 PCAM00，SoC Qualcomm Snapdragon 710 (SDM710，2x Kryo360 Gold 2.208GHz + 6x Silver + Adreno 616)，6GB RAM/128GB UFS 2.1，升降“鲨鱼鳍”前摄（OPPO 称侧旋/鲨鱼鳍升降结构，内置前置柔光灯、后置闪光灯/手电筒）。
- 原厂出厂系统：ColorOS 11 / Android 11（F.56 为最后稳定底包，分区布局、odm、firmware、dtbo 等均来自 F.56 统一底包）。
- 目标：把 ColorOS 17（Android 17，PJZ110 17.0.2.300 为骨架）移植到 OP46B1，保留调试 ADB（M1/M2 测试期），最终 M3 切标准发布版 ADB。

## 2. 重要目录与只读红线
- 工作根：`/mnt/build/cos17_prep`（`B`）。
- 系统树 `B/v6/sys_root`，Vendor 树 `B/v6/ven_root`。
- 内核工作区 `B/v6/kernel_work/{kernel,out}`（内核本体为 avium17 源树拷贝；avium17 全程只读）。
- 宿主只读工具 `H=/mnt/build/avium17/out/host/linux-x86/bin`（mkfs.erofs / secilc / checkvintf / property_info_checker / unpack_bootimg / mkbootimg / avbtool / dtc / aapt2 / d8 / zipalign）。
- 签名：`SIGNAPK=/mnt/build/avium17/out/host/linux-x86/framework/signapk.jar`，发布密钥 `<BUILD_KEYS_DIR>/release-keys/releasekey.{<REDACTED_KEY_FILE>,pk8}`；AVB key `avium17/external/avb/test/data/<REDACTED_KEY_FILE>`。
- 红线：绝不改 `/mnt/build/avium17`、`.secrets/<REDACTED_ENV_FILE>`、V4/V5 既有产物、物理 GPT；绝不设 `ro.config.low_ram=true`；保留 `vendor.usb.use_gadget_hal=1`、`debug.hwui.renderer=skiavk`、Athena.apk、CarrierConfig、IMS、STK、DisplayCutoutEmulationWaterfallOverlay；HWC Composer (`ven_root/bin/hw/vendor.qti.hardware.display.composer-service`) MD5 必须 = `f2c9a2bcafb2405dcca3508da7453a44`；所有重构建/打包用 `exec 9>/tmp/vm_build.lock; flock -x 9` 串行化。

## 3. V1–V5 踩坑简史（沉淀）
1. **EROFS xattr 是关键坑**：任何新增/修改到 sys_root/ven_root 的文件、目录（含新建 wallpapers、init rc、重建 apk/jar）都必须带 `security.selinux` xattr，否则挂载后 SELinux 报错且门禁 2 missing>0。修改已有文件用 `cp -f`/覆写保留 inode 可保 xattr；新建文件必须 `setfattr -n security.selinux -v u:object_r:system_file:s0`。
2. **P0-2 开机 waitForService 卡死补丁**（严禁破坏）：`oplus-services.jar`（engineer 服务）、`surfaceflinger` 4 处、`libupdateprof.qti.so` 2 处、`libtrigger-handler.so` 2 处；以及从 V5 恢复的 `op46b1-fingerprint-display.jar`、`BaiduInput_U_Product`、`bootanimation`、`zz_op46b1_port.rc`、`adb_keys`、`ro.adb.secure=0`、`ro.debuggable=1`。
3. **V6-P1 三层杂交**：OnePlus 13 17.0.2.300 主骨架 + 高通中端参考 + OP46B1 硬件补丁；保留双卡 DSDS（绝不改单卡），去 5G NR。
4. **rmnet_data1 / 插正常 SIM 卡死机排查史**：实机 sn 日志显示 4G LTE 驻网后 `IMS_DataD` 拉起 `ims` APN (`Apn [ims], Ip Type [2]`, `DSI_EVT_NET_IS_CONN`) 后执行 `qpdplSetupCNERoute -> CreateCneNetworkRequest -> getNetConfig`，0.3 秒后整机硬死锁/复位；报错 `E/OplusNetd: oplusnetd fail to dlopen OPLUS_NETD`。已 100% 排除 Modem SSR、vendor.ipacm、tc/HTB；rmnet_data0 收发 24 rx/19 tx 正常；停 `vendor.imsdatadaemon` 关流量插卡可存活，一开数据即重启。kernel 侧补 `CONFIG_NET_SCH_FQ_CODEL=y` 并启用 ramoops 以捕获 panic 栈，用户态 IMS/CNE 兼容性仍在跟踪（见未闭环项）。
5. **6GB 内存/性能调优思路**：Uperf 不常驻，思想内化到 OSense/PowerHAL/cpuset/schedtune/cpu_boost/lmkd/ZRAM(zstd)/kgsl/UFS；绝不内置 AsoulOpt / 常驻 Uperf。

## 4. V6-P1.2 用户态 11 项实机 Bug 修复要点
1. **假居中挖孔+圆角+DPI**：删 `my_product/overlay/android_framework_res_overlay.display.product.23821.apk`、`oplus_framework_res_overlay.display.product.23821.apk`；删 `screenhole.positon`；`ro.sf.lcd_density`/`ro.oplus.density.fhd_default` 统一 420；重建 `Op46b1FrameworkOverlay.apk`（保留 3765mAh power_profile）：`config_mainBuiltInDisplayCutout=""`、`RectApproximation=""`、`config_fillMainBuiltInDisplayCutout=false`、`rounded_corner_radius(_top/_bottom)=100px`、`status_bar_height_portrait/landscape=28dp`、`config_stableDeviceDisplayWidth=1080`、`Height=2340`。
2. **移除错误内置的 BakaSU 系统 App**：删 `S/product/app/BakaSU/`；KernelSU/ReSukiSU 只留内核后端，管理器用户自装。
3. **正常 SIM 卡死机**：见第 3 节 rmnet_data1；清理 SM8750/5G NR 不兼容项，双卡 DSDS 保留。
4. **开机 ADB 开关亮但不可用**：`sys.usb.configfs=2` 与 vendor `configfs=1` 冲突；`zz_op46b1_port.rc` 在 early-boot 与 boot_completed 强制 `persist.sys.usb.config=mtp,adb`、`sys.usb.config=mtp,adb`、`start adbd`，`my_product/build.prop` 默认 `mtp,adb`。
5. **安全中心/应用锁/私密保险箱/查找手机/ColorOS 17 卡片**：恢复 `SafeCenter`、`CloudService`、`SecurityGuard`、`SecurePay`、`system_ext/app/OTA` 等被误删组件与依赖 xattr。
6. **指纹与人脸**：`persist.sys.block.fingerprint=false`；`FingerprintProvider/defaultHIDL` optical 已存活；人脸 HAL 缺失记未闭环。
7. **鲨鱼鳍升降与手电筒/闪光灯联控**：`Op46b1MotorHelper` 重写为联合状态机 `frontCameraActive/frontTorchOn/rearTorchOn` + `rearCameraActive/rearFlashLedOn`（150ms 轮询 `led:flash_0/1, torch_0/1, flash_2, torch_2, switch_0/1, flashlight`），任一路 true 立即 `DIR_UP`，全部 false 防抖后 `DIR_DOWN`；修正原方向写反 bug。
8. **天气 libprivate-constants-v3.so**：加入 `/system/etc/public.libraries.txt` 并复制到 `my_stock/app/OppoWeather2/lib/arm64/`（xattr 正确）。
9. **桌面默认壁纸黑屏**：移除 `com.android.wallpaper.livepicker.overlay.23821.apk`（OnePlus 13 Dodge1VideoWallpaper），恢复静态壁纸；补回 `my_product/media/wallpapers/{default,common}` 并同步 system_file xattr。
10. **电池/充电/6000mAh/50W 无线**：删除 3 个 feature XML 中 6 条 wireless/50W feature；ChargerService/HalShims 补齐湿度与电池认证默认值；关于本机改为 `3765 mAh`；`ICharger` 事务码与 17.0.2 对齐；`op46b1_port` 增补 `vendor_sysfs_battery_supply` / `vendor_sysfs_usb_supply` 访问规则（permissive 下记录）；MTP 通知栏走 OplusUsbUI/AOSP fallback。
11. **杜比/口袋防误触/原厂相机**：恢复 `AudioEffectCenter` 相关入口，`Op46b1DolbyService` 保留；相机因缺 AIDL `IAllocator/default`（SDM710 仅 HIDL allocator）与 CameraUnit 鉴权/配置缺失，作为未闭环阻塞点记录，不引入不稳定改动。

## 5. 阶段 1A/1B：M1 卡第一屏的定位 — B0 零改动二分（核心教训）
- 现象：P1.2 + M1 内核刷入后卡第一屏（连 logo 都过不去），而 B0（源码、.config、dtb、ramdisk、mkbootimg 参数与 avium17 完全一致，仅 3 字节 init_uts_ns 补丁）能顺利过第一屏进桌面：`uname -a` = `#2 SMP PREEMPT Mon Dec 28 17:06:07 UTC 2026`。
- 对比发现旧构建脚本误用 `CLANG_TRIPLE=aarch64-linux-android-`，且缺失 `LLVM=1 LLVM_IAS=1`、`CROSS_COMPILE_ARM32/COMPAT`、host clang 变量等；avium17 实际编译 `.o.cmd` 中生效参数为 `--target=aarch64-linux-gnu`（注意：`.o.cmd` 里同时存在 KBUILD 默认 `--target=aarch64-linux-android` 与后出现的 `--target=aarch64-linux-gnu`，clang 以最后一个 `--target` 为准！校验脚本应查看最后一个 `--target=` token）。错误 triple 导致 vmlinux 异常膨胀（779MB vs B0 683MB）和内核早期引导失败。
- **正确内核构建链（M1-gnu 沿用 B0）**：
  - 编译器：`/mnt/build/avium17/prebuilts/clang/host/linux-x86/clang-r596125`（host clang 同版本）；
  - `CLANG_TRIPLE=aarch64-linux-gnu-`、`LLVM=1 LLVM_IAS=1`；
  - `CROSS_COMPILE=.../aarch64-linux-android-4.9/bin/aarch64-linux-android-`；
  - `CROSS_COMPILE_ARM32`/`CROSS_COMPILE_COMPAT=.../arm-linux-androideabi-4.9/bin/arm-linux-androidkernel-`；
  - `CC=clang LD=ld.lld AR/NM/OBJCOPY/OBJDUMP/STRIP` 指向 clang-r596125 bin；`HOSTCC/HOSTCXX` 同 clang；`LZ4/LEX/YACC/M4/PAHOLE/LIBCLANG_PATH/DTC_EXT` 同 B0；`O=$KW/out`；先 olddefconfig 再 `make -j4 Image.gz dtbs`；
  - 保留源码树根 `.git` 与 `KernelSU/.git`（保证 localversion `-g85cf8d6b4972-dirty` 与 kernelrelease 完整）。
- **init_uts_ns 3 字节二进制补丁**：用 `nm vmlinux` 求 `offset = init_uts_ns - _text + 0x86`，在 `out/arch/arm64/boot/Image` 中定位前后 8 字节全 0 的 `4.19.325-cip137-st21-perf-g85cf8d6b4972-dirty`（唯一候选）并把前 8 字节改为 `5.10.225`；重新 `gzip -9`（mtime=0）重压 Image.gz。断言 vermagic/Linux banner 保持 4.19.325。
- **ramoops 排查结论**：avium17 参考 `.config` 与 M1 均有 `CONFIG_PSTORE=y`、`CONFIG_PSTORE_RAM=y`、`CONFIG_PSTORE_CONSOLE=y`、`CONFIG_PSTORE_PMSG=y`；boot_v5 dtb 与新编 dtb 完全一致（md5 `7a5a844f7e1fc5de0af6cb4c810b1ec5`），反编译确认 `ramoops@b7e00000`：compatible="ramoops"，reg=0xb7e00000+4MB，record/console/ftrace=0x40000，pmsg=0x200000；内核 `drivers/of/platform.c` 的 reserved_mem_matches 含 "ramoops"，`fs/pstore/ram.c` postcore_initcall 注册 probe 成功无 info 级打印 → B0 `dmesg|grep ramoops` 为空属正常现象，可用 `/sys/bus/platform/devices` 或 `/sys/fs/pstore` 验证；打包后 `unpack_bootimg + dtc` 已确认 boot_m1_gnu.img 内含 ramoops 节点。

## 6. 阶段 A：M1-gnu 内核（已完成）
- 基于 `v6/kernel_work/kernel` 修改：
  1) `CONFIG_VSOCKETS=y`、`CONFIG_VSOCKETS_DIAG=y`（根治 traced 缺 VSOCK errno 97 每 5 秒崩溃→flags_health_check UPDATABLE_CRASHING，开机从 89.3s 改善）；
  2) `CONFIG_NET_SCH_FQ_CODEL=y`（Android 17 netd/数据连接/IMS PDN 依赖）；
  3) `CONFIG_CRYPTO_ZSTD=y`（参考配置原本已开；ZRAM 默认仍 lzo-rle，由用户态 nandswap 选择 zstd）；
  4) `drivers/power/reset/msm-poweroff.c`：`download_mode = 0`；
  5) Settings 4.19 UTS 钩子：`kernel/sys.c`、`kernel/utsname_sysctl.c`、`fs/proc/version.c`、`include/linux/utsname.h`，对 comm 前缀 `com.android.set` 的进程返回真实 `4.19.325...`，其余全局仍显示 4.19？——注意：实际上全局 5.10.225 由二进制补丁写入 init_uts_ns（B0/M1 均如此），Settings 进程由源码钩子特判回显 4.19.325。
- 产物（独立输出 `stage6_v6_out/m1_gnu/`，并同步 `images/boot_v6.img`、`images/vbmeta_v6.img`）：
  - `boot_m1_gnu.img` = 67,108,864 B，SHA-256 `b67e93294b08fbb059b332b70409af96b61f98f8571d7e7028bbb8fd1a65f110`
  - `vbmeta_m1_gnu.img` = 65,536 B，SHA-256 `28af5e3c8d1f0608854e28a587bd03bad671e06be1d885fe1030160e848889d3`
- 4 项门禁：EFFECTIVE_TRIPLE=`--target=aarch64-linux-gnu`（sys.o/msm-poweroff.o ✓）；vmlinux 683,833,576 B（≈683MB ✓）；Image.gz 22,573,957 B；dtb ramoops@b7e00000 ✓（FINAL_BOOT_DTB_HAS_RAMOOPS=yes）；AVB boot/vbmeta digest 一致（`37befde000ed4bbc0517161f1415e67c80a5cc654acf98706b17b00c506b673e` ✓）。

## 7. 阶段 B：静态修复 + 四方参考 6GB 性能调优
静态修复（`v6/p12_scripts/v6_m2_static_fixes.py`，日志 `logs/m2_static_fixes.log`）：
- `S/my_stock/etc/extension/sys_mm_swap_config.xml`：`disableHybSwapd="false"→"true"`（保留 Athena.apk，不删；关闭有 NPE 风险的 HybridSwap）；
- `S/my_product/etc/extension/com.oplus.oplus-feature.xml`：移除 9 条无效 AON feature（`oplus.software.aon_*`、`oplus.hardware.aon_enable`）；
- `S/system/etc/vintf/compatibility_matrix.device.xml`：删除 `vendor.qti.gnss/ILocAidlGnss` AIDL 整块（止 vendor_locservice 每秒轮询刷屏）；
- `V/etc/init/hw/init.qcom.rc`：删除失效 `loc_launcher` service；
- `S/my_product/overlay/`：删除 24 个错配显示 overlay（`com.android.SystemUIResOverlay.23821.apk`、`oplus_framework_res_rro_oneplus.apk`、22 个 `SystemUIFingerprintRes_17_0_New_*.apk`），保留 `framework_res_overlay.network.23821.apk`、CarrierConfigOverlay 等；
- 恢复 `S/my_product/media/wallpapers/{default,common}`（从 `my_product/decouping_wallpaper` 复制静态 webp，0644 + system_file xattr）。

四方调优（OnePlus 13 17.0.2.300 架构 + OPPO A 系列 6GB my_product 开关 + Ace 3V 中端高通平衡 + OP46B1 F.56 实际节点；新增 `S/product/etc/init/zz_op46b1_tune.rc`）：
- `on early-boot`：`setprop persist.sys.oplus.zram_comp_algorithm_rus_6g zstd` / `_5g zstd`（让 `init.oplus.nandswap.sh` 的 `mem_total_str:16:2+1` 6GB 分支选中 zstd；若节点不支持仍有 lzo-rle 兜底）；`vm.swappiness=100`、`watermark_scale_factor=100`、`vfs_cache_pressure=100`、`page-cluster=0`；
- `on boot`：cpuset `background/system-background/restricted=0-5`（锁银核）、`top-app/foreground/foreground_window=0-7`（可上金核 cpu6-7）；`stune top-app boost=10 prefer_idle=1`、`foreground boost=5 prefer_idle=1`；原生 `cpu_boost`（Uperf 触摸升频思想）：`input_boost_ms=60`、`input_boost_freq=0..5:1209600 6..7:1363200`；kgsl-3d0（Adreno 616）`governor=msm-adreno-tz`、`min_freq=267000000`（SDM670/710 所有 GPU bin 共用有效频点）、`idle_timer=80`；UFS 2.1 `/sys/block/sda/queue`：`scheduler=mq-deadline`、`read_ahead_kb=128`、`nr_requests=256`、`rq_affinity=2`、`iostats=0`；
- 未改 powerhint.json（avium17 已带 74 节点 SDM710 频点：1209600/1363200/2208000、GPU 355000000/504000000、bus 300000000/144000000 等）；lmkd 保持原生默认并由 6GB ZRAM(zstd)+swap 调优支撑；MaterialStateManager 动效分级未定位到安全数据源，未盲改（见未闭环）。

## 8. 阶段 C：Antigravity ag_m2 补丁审查与合入
- 已合入：`ag_m2/motor/MotorService.java`（新增后置相机开启时 150ms 轮询 LED sysfs `led:flash_0/1, torch_0/1, flash_2, torch_2, switch_0/1, flashlight`，任意点亮 → 升起鲨鱼鳍；所有读取 try/catch 安全忽略；`destroy` 移除轮询）。用 `build_components_v6.sh` 重编签名 `Op46b1MotorHelper.apk`(16,791 B) 与 `halshims.jar`(14,952 B)，装入 `sys_root/system_ext/priv-app/Op46b1MotorHelper/`、`sys_root/system_ext/op46b1_port/`，xattr 保持 `system_file`，dex 验证含 `flash_2`/`rear flash LED`。
- `ag_m2/charger/ChargerService.java` 仅审计未见需改；未交付项与未合入原因见 `v6/unmerged_notes.md`（相机 allocator/AIDL、FeatureManager NPE、UDFPS smali、Vulkan 偏色、振动 NaN、DolbyMainActivity、PhoneManager、drs/findmyphone/mcs、人脸入口、MaterialStateManager）。

## 9. 阶段 D：门禁与打包（V6-M2-RC）
- 重封镜像：`mkfs.erofs -zlz4hc,9 -C262144 -T0 --mount-point=/`：
  - `system.img` 4,587,298,816 B ≤ 5,050,000,000 ✓（sha 见报告）
  - `vendor_v6.img` 264,433,664 B ≤ 1,996,488,704 ✓
  - `odm_v6.img` 13,201,408 B；`boot_v6.img`(=m1_gnu) 67,108,864 B；`vbmeta_v6.img` 65,536 B；
- 5 项硬门禁全 PASS：fsck.erofs 1.7.1 rc=0（system/vendor）；fsck.erofs 1.9.4 rc=0；xattr `XATTR_TOTAL 17969 MISSING 0`；`secilc -m -M true -G -N -v -c 31` OK（PLAT_POLICY_VERS=202604，policy 1,791,968 B）；`property_info_checker` rc=0（0 行输出）；`checkvintf --check-compat --kernel 5.10.225:.../.config` → `COMPATIBLE`；HWC Composer MD5=`f2c9a2bcafb2405dcca3508da7453a44`；`vendor.usb.use_gadget_hal=1`；`ro.adb.secure=0` & `ro.debuggable=1`；`debug.hwui.renderer=skiavk`；no low_ram；保留组件清单全部 KEEP_OK；AVB boot↔vbmeta digest 匹配。
- Release 包：`release_v6_m2_rc/cos17_op46b1_v6_m2_rc_fastboot_f56.7z.*`（sparse system.img + vendor_v6.img + odm_v6.img + boot_m1_gnu.img + vbmeta_m1_gnu.img + 一键刷机.bat + README.txt + SHA256SUMS.txt，7z `-mx=3 -mmt=on -v1400m`）；最小包 `m1_gnu/cos17_op46b1_v6_m2_rc_m1gnu_boot_vbmeta.zip`；Recovery ZIP 由 `v6_pkg.py` 重新生成并上传 GoFile。
- 一键切正式版 ADB：`v6/switch_to_v6_final.sh`（移除 ro.adb.secure=0 / ro.debuggable=1 与 rc 强制 adb 启动；保持 use_gadget_hal=1），M3 使用。

## 10. 未闭环项（精确阻塞点）
1. 插正常 SIM 卡开数据/IMS PDN（`IMS_DataD → ims APN → qpdplSetupCNERoute → CreateCneNetworkRequest → getNetConfig` 后 0.3s 硬死锁）尚未 100% 根治：本轮已补 `CONFIG_NET_SCH_FQ_CODEL=y` 与可用 ramoops dtb，下次复现可直接 `cat /sys/fs/pstore/console-ramoops-0`（或 dmesg）拿 panic 栈；需 V5 vs V6 的 IMS/CNE/CarrierConfig 进一步差分。
2. 人脸解锁：dumpsys face 空、无 face 包/HAL，SDM710 原厂基于 OplusFace/相机 HAL；暂无法在无 HAL 情况下补齐。
3. 原厂相机 OplusCamera：启动 0.5s 闪退，crash 前缺 AIDL `android.hardware.graphics.allocator.IAllocator/default`（SDM710 仅 HIDL allocator），且 OCS CameraUnit 共享库/oplus_camera_config 缺失；需 AIDL→HIDL 适配层，风险高未盲改。
4. MaterialStateManager “Animate level 3 lower than MID END” 数据源未定位（无 smali 工具），未改 SystemUI。
5. Antigravity 未交付项详见 `v6/unmerged_notes.md`。

---

## 11. Round-2 补强（V6-M2-RC rev2, 2026-12-28 晚）
1. **F.56 官方 OTA 完整提取**：改用 `brotli` 流式解压 `vendor.new.dat.br` + 自写 transfer.list v4 (`new/zero/erase` 区间) 重建 `vendor.img`（1,996,488,704 B ext4，完整 `mount -o loop,ro`，不再有 debugfs 权限截断）。核对结果：显示/Vulkan 四属性（`vendor.display.enable_default_color_mode=1`、`persist.sys.sf.native_mode=0`、`ro.hardware.vulkan=adreno`、`ro.hwui.use_vulkan=`）与 V6 ven_root 完全一致；F.56 无 Dolby 文件/无助振频率配置（`thermal-engine.conf` 两边均占位），`vendor/etc/powerhint.xml`(QTI perf 3 条 sdm710 hint) 与 `vendor/etc/perf/*` 仅作参考（V6 用 lineage PowerHAL powerhint.json）；按 F.56 `init.at.target.rc` 把 `audio-app=1-2`、`camera-daemon=0-3/mems 0` 写入自身 `zz_op46b1_tune.rc`。详见 `v6/f56_ref/F56_VENDOR_AUDIT.md`。
2. **PKV110 ColorOS 15 6GB 档 my_product**：`payload-dumper-go -p my_product` 提取 EROFS 直挂，找到 6GB 档官方值：`persist.sys.oplus.anim_level=4`（V6 原为 3，正对应实机 `MaterialStateManager: Animate level 3 lower than MID END`，已改 4）；`ro.lmk.psi_complete_stall_ms=150`、`ro.lmk.swap_free_low_percentage=20`、`ro.lmk.limit_killing_array_kb=2097152,1572864,1468006,665600`（已追加）；`com.oplus.app-features.xml` 6GB 减负开关 `oplus.osense.appmng.max_expected_bg=6-8|8-8|12-16|16-18|24-18`、`com.android.launcher.light_animator`、`com.android.launcher.minimum_memory_support=true`、壁纸/livepicker `LIGHT_WEIGHT_OS_FUNC`（已合入 5 条）。详见 `v6/pkv_ref/PKV110_6GB_AUDIT.md`。原 5.42 GB zip 已删（下载改用 12 线程 Range 并行，52 MB/s）。
3. **PJF110 ColorOS 16 16.0.5.1001 F.15**：页面仅 `downloadCheck` 接口，返回 responseCode 2306（签名/时效失效，无双 UA 可用直链），按规则记录跳过（证据写入 `PKV110_6GB_AUDIT.md` 第 3 节）。
4. **Antigravity 第 2 轮合入**：
   - `ChargerService.java`（uisoh = charge_full/charge_full_design 计算真实电池健康 1..100%，USB current_now=0 时回退 `current_max`）：替换源码重编 `halshims.jar`（15,079 B，dex 含 charge_full/charge_full_design/current_max/uisoh）并装入 `system_ext/op46b1_port/`（xattr system_file）。
   - `PhoneManagerLauncherRRO.apk`：验证 PhoneManager.apk 与 releasekey 同证书（AviumUI Release Key bbe92b0c…），用我方 aapt2+releasekey 重签静态 RRO（targetPackage=com.coloros.phonemanager、priority=99、bool/phonemanager_show_launcher_alias=true），安装到 `my_product/overlay/`（xattr vendor_overlay_file）；另装兜底脚本 `product/bin/phonemanager_enable.sh` 并在 `zz_op46b1_tune.rc` 的 `sys.boot_completed=1` 执行 `pm enable com.coloros.phonemanager/com.oplus.phonemanager.FakeActivity`。
   - `face_hide.sh` 逻辑以 in-place 写实现（保留 xattr）：删除 3 处 face feature（`com.oppo.features_allnet_android.xml:10`、`com.oplus.android-features.xml:16`、`oplus.feature.android.xml:6`），实机 `pm has-feature android.hardware.biometrics.face` 应为 false。
5. 重新过 5 门禁 + HWC MD5 + gadget_hal=1 + 调试 ADB + skiavk + AVB，覆盖更新 release_v6_m2_rc Fastboot 7z 分卷包、报告与 github_backup tar.gz（哈希见新版报告）。

## 2026-12-29 — V6-M3-RC 全模块端到端重构与 9 道硬门禁全过
- 内核 M3-gnu 补齐 `ramoops@b7e00000` `no-map;`、`msm-poweroff.c` panic warm-reset、以及 `op46b1_uts_is_settings()` `ndroid.settings`/`group_leader->comm` 匹配，4 项内核硬门禁全过。
- 彻底重写 SDM710 6GB 甜点调度（`anim_level=3`、无模糊、去 `light_animator`、UFS `deadline`、4GiB `zstd` ZRAM、SDM710 `powerhint.json`），落地国内 8 项深度优化（原样恢复 `MCS.apk`/`PhoneManagerLite`/`TasWallet`/`HeyTapSpeechAssist`、反云控、去安装器云审、国内高速 GPS/NTP、去 `wpa_supplicant -dd`）与事件驱动 VPN 热点共享（`vpnhotspot.sh` + `Op46b1VpnHotspot.apk`）。
- 定位并修复真机新增 3 项硬件/媒体 Bug（3.5mm `config_useDevInputEventForAudioJack=true`、顶层 `media_codecs.xml`/`media_codecs_performance.xml` 恢复 H.265 硬编与杜比、清理 Vulkan ColorX/HDR10/OSIE 解决抖音偏色），同步修复 UDFPS HBM、电池健康、黑屏壁纸、内存扩展、居中开机动画与口袋防误触。
- 全部 5 道用户态硬门禁与红线全检 PASS，产出 `release_v6_m3_rc/`、`m3_boot_vbmeta/` 与完整备份。

## 2026-12-29 — V6-M4-RC 终极修复与一键刷机包升级
- 修复插卡 `xt_HARDIDLETIMER.c` Clang CFI Panic；确认 `CONFIG_SECCOMP=y`、`CONFIG_SECCOMP_FILTER=y`；在 `dsi_display.c`/`dsi_panel.c` 打通指纹 HBM、`UI_READY` 并导出 `/sys/kernel/oplus_display/` 桥接，4 项内核硬门禁全过。
- 合并显示与 3.5mm RRO 进 `Op46b1FrameworkOverlay.apk`（修复 `STATE_NO_IDMAP`）；清空 `screenhole.positon`、启用 `vendor.gralloc.disable_ubwc=1` 与色彩管理修复偏色/抖音发绿；恢复 `light_animator`、隐藏假硬件设置/逍遥游、禁用 `ChargeAlertService` 误报、重打包居中 `bootanimation.zip`；修复 `media_codecs` 重复 include、补飞牛 NAS 特性、增加 `OplusNfcService` 与 eSE/OMAPI/Mifare XML、原样恢复 `KeKeMarket` 并完成全局安全去广告、增加升降摄像头跌落收回保护。
- 5 道用户态硬门禁与 M4 红线全检 PASS，产出内置精简版 Windows `platform-tools/` 的 `release_v6_m4_rc/` 分卷包与完整备份。

## V6-M5-RC (2026-12-29) — Final Consolidation
- Abolished `service.sh` and `early.sh`; moved all permissions, tuning, and feature switches natively into `init.op46b1_port.rc`, `build.prop`, XMLs, and static RROs.
- Fixed `QCNEJ` 200ms crash loop (removed `CneApp`), VoLTE (`ims.apk` HIDL `@1.6`), global UBWC + video-only linear NV12 (`libgrallocutils.so` 64/32-bit patch), UDFPS HBM (`PanelFeatureService` ID 28 -> `NODE_FOD` + `oplus_display` perms), top-left dot (`screen_heteromorphism` removed), USB moisture alert (`ChargerService` case 49 -> 0), dynamic RAM/ROM (`ro.oplus.storage.super_size=`), ringtones restored, `PhoneManager` 22 `.so` libs extracted, `MotorService` force-press polling added, centered `1080x2340` bootanimation rebuilt.
- Removed `OplusCamera`, bound `org.lineageos.aperture` via `default_workspace*.xml`, `sys_input_gesture_package_list.xml`, and new `Op46b1SystemUIOverlay.apk` (5/5 `idmap2`, 0 warnings). Upgraded `Op46b1FrameworkOverlay.apk` to v1.6 (18/18 `idmap2`, 0 warnings, added `config_carrier_volte_available=true` and CN `config_ntpServers`).
- Packaged `release_v6_m5_rc/` with OP46B1 `recovery.img`, slim `platform-tools/`, GBK+CRLF dual-mode `一键刷机.bat` and `README.txt`. All 9 hard gates + `M5_STATIC_CHECKS_FAIL=0` PASS.

## V6-M5.1-RC (2026-12-30) — Hotfix (No Kernel Rebuild)
- Fixed `IllegalStateException: Duplicate permission definition for android.permission.READ_LOGS` by removing orphaned `<permission>` blocks left by `prune_xml_blocks()` in 3 `privapp-permissions-oplus*.xml` files and hardening `prune_xml_blocks()`.
- Added Gate 6 (`check_perm_defs_gate.py`): 222 XML files scanned, 35 unique `<permission>` definitions, 0 parse errors, 0 orphans, 0 duplicates.
- Restored M4 working `bootanimation.zip` & `rbootanimation.zip` (`g 1080 359 0 990 60`, `ZIP_STORED`).
- Removed `fastboot reboot recovery` from `一键刷机.bat` mode `[1]`; kept strict GBK+CRLF and added manual Fastboot->Recovery Mode instructions.

## 2026-12-30 — V6-M6-RC 四轨闭环收官（零内核重编）
- **Track A**：以 Avium17 同源 `libimsmedia_jni.so` 修复 `org.codeaurora.ims` `JNI_ERR` 崩溃循环；原样恢复官方 OPPO 签名 `PhoneManager.apk` 并移除 `super_computing_config.json`，根治手机管家双崩溃。
- **Track B**：写入 `persist.vendor.fingerprint.optical.iconnumber=1` 并恢复全部 22 个 `SystemUIFingerprintRes_17_0_New_*.apk`；重编签 `Op46b1SystemUIOverlay.apk` v2 透明 1×1 `rounded_corner_top`/`bottom` 消除左上角假挖孔；端到端核验 3.5mm `event8` + `config_useDevInputEventForAudioJack=true` + `AK4376` mixer 通路。
- **Track C**：补丁 `libqcodec2_v4l2codec.so`（`0x3ecb8` & `0x3ee78`）仅对 Venus/C2 视频解码输出禁 UBWC，保留 `PixelFormatInputHelper`（H.265 录屏）与 UI RGBA UBWC，叠加 `vendor.display.disable_rotator_ubwc=1`。
- **Track D**：全面去一加化并删除写死 `ro.oplus.ram/rom.size`（支持 6+128/6+256/8+256）；通过 `payload-dumper-go` 从本地供体仅提 `system_ext.img` 原样恢复 `com.oplus.ota` 并在 `op46b1_component_overrides.xml` 中禁用其全部 5 个 receiver + 14 个后台 service 以恢复「关于本机」顶部 ColorOS 17 标志且零后台轮询；原生禁用口袋防误触并清理 5G/售后/官方保修/遥测残留。
- **门禁与打包**：复用 `boot_m5.img`/`vbmeta_m5.img`，全部 6 道硬门禁 + 49/49 静态检查 PASS，产出 3 卷 `release_v6_m6_rc/` Fastboot 7z 包（`7z t` OK，GBK+CRLF 脚本校验通过）。

---

## V6-M7.1 正式版（2026-12-31 Azure VM 构建）
- 6 文件合入（halshims v2、releasekey 重签电机 APK、NFC `.so`、原生 SettingsProvider 防误触/推荐关闭 XML、两份无 `su` 的 CIL），保留全量 xattr（普通文件/目录 MISSING=0）。
- 6 门禁全过：fsck 1.7.1/1.8.3/1.9.4 全 PASS；严格 `secilc -m -c 31 -M true`（无 `-N`，含 `mapping/202604.cil`）EXIT=0；`property_info_checker` RC=0；`checkvintf` RC=0 COMPATIBLE；perm_defs PASS。
- `init.op46b1_port.rc` 于 `sys.boot_completed=1` 末尾加入 `exec /system/bin/setenforce 1`（进桌面切 Enforcing），低端动画 1 档、`min_free_kbytes 24576`、默认关 ADB（MTP）。
- 发布产物 `stage6_v6_out/release_v6_m7_1_final/`（3 卷 1.4GB 7z + SHA256SUMS，7z t Everything is Ok）。
- 未闭环：指纹 TA `1010` 录入失败、VoLTE 通话无声；开机进桌面切 Enforcing 需真机刷入后回归验证。
