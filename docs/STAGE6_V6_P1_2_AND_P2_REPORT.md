# STAGE 6 — V6-P1.2（用户态 11 项修复）+ V6-P2（CAF 4.19.325 内核 5 项回移植）报告

日期：2026-12-28（UTC）　构建机：Azure VM `AviumUI-1`（azureuser@<BUILD_HOST_IP>）
工作目录：`/mnt/build/cos17_prep`（`B`）；系统树 `B/v6/sys_root`（`S`）；vendor 树 `B/v6/ven_root`（`V`）；内核工作区 `B/v6/kernel_work`。
全程未修改 `/mnt/build/avium17/`（仅只读引用）、未触碰 `.secrets/<REDACTED_ENV_FILE>`、未改 GPT、未设置 `ro.config.low_ram=true`、未执行 fastboot/刷机/wipe/reboot/git push、未从 F.56 复制任何二进制/策略（本次未下载 F.56）。

---

## 一、最终镜像（`B/stage6_v6_out/images/`）

| 镜像 | 精确字节 | SHA-256 | 上限检查 |
|---|---|---|---|
| `system.img` | 4,598,304,768 | `cef44014aceb523a647eed9c6f00cb1f5f804b78f5e6dc455f0197d2eccd0af5` | ≤5,050,000,000 PASS |
| `vendor_v6.img` | 264,433,664 | `dc07e0df4408f30c125f8058353c9f9ac16f33eb7c097e1aa38958567cb7cb28` | ≤1,996,488,704 PASS |
| `boot_v6.img` | 67,108,864 | `ce02ceb562e6437b4881c3982e48ab373f040ef1bfb30637d5842d63a2224e63` | ≤67,108,864 PASS（新内核，AVB hash footer） |
| `vbmeta_v6.img` | 65,536 | `8168e2ba5a31f46b86a576430b705e1b20e389af3104d218aa8bb1eff69e8a30` | ≤65,536 PASS（flags=3，含新 boot + 原 dtbo 描述符） |
| `odm_v6.img` | 13,201,408 | `3886f29be4ff63554d86d50e83cdcf9b0e12d3b6744e01b7b1f27a845f56c79d` | 未改动（沿用 V5） |

`boot_v6.img`：`unpack_bootimg` 实证 kernel_size=22,616,120、ramdisk=1,457,206（沿用原 permissive ramdisk，含 adb_keys）、dtb=333,826、os_version 17.0.0 / os_patch 2026-06、cmdline 与原 boot 完全一致（`androidboot.selinux=permissive` 等）。AVB：`add_hash_footer` partition_size=67108864；`vbmeta` SHA256_RSA4096/flags=3，boot digest `bc9dc9dd…` 与 dtbo digest `a1075f0b…`（与旧 vbmeta 的 dtbo 描述符一致）。

---

## 二、5 项硬门禁原始输出（最终镜像）

来自 `B/stage6_v6_out/logs/final_repack_gates2.log` 与 `logs/p12_p2_evidence.log`：

```
=== repack system.img + vendor_v6.img ===
SYSTEM_SIZE=4598304768 VENDOR_SIZE=264433664
=== Gate 1: fsck.erofs 1.7.1 ===            (system/vendor rc=0)
=== Gate 1b: fsck.erofs 1.9.4 ===           (system/vendor rc=0)
=== Gate 2: security.selinux xattr missing == 0 ===
XATTR_TOTAL 17983 MISSING 0
=== Gate 3: secilc -m -M true -G -N -v -c 31 ===
PLAT_POLICY_VERS=202604
SECILC_OK policy=1791968 bytes
=== Gate 4: property_info_checker ===
PROPINFO_RC=0 LINES=0
=== Gate 5: checkvintf --check-compat --kernel 5.10.225 ===
CHECKVINTF_RC=0
[INFO] Sysprop apex.all.ready is missing, default to ''
[INFO] Get modified time '/mnt/build/cos17_prep/work/v6_gate/ap/apex-info-list.xml': OK
COMPATIBLE
REPACK_GATES_DONE
```
（`fsck.erofs` 1.7.1 与 1.9.4 对 system.img / vendor_v6.img 均 rc=0，无报错输出。）

---

## 三、阶段一 V6-P1.2 用户态 11 项修复明细

### 1. 假居中挖孔 + 圆角错位 + 字体/状态栏比例（DPI 480→420）✅
- 删除 `S/my_product/overlay/android_framework_res_overlay.display.product.23821.apk` 与 `oplus_framework_res_overlay.display.product.23821.apk`。
- `S/my_product/build.prop`：删除两行 `ro.oplus.display.screenhole.positon=`（并删两行 `ro.oplus.lcd.display.screen.underlightsensor.region=997,132,1062,209`），`ro.oplus.lcd.display.screen.underlightsensor.screensize=1440,3168`→`1080,2340`，`ro.oplus.product.series=flagship_series`→`Reno_series`；`ro.sf.lcd_density=420`、`ro.oplus.density.fhd_default=420`、`ro.density.screenzoom.fdh=420,380,480,510,540`。`S/system/build.prop`、`S/product/etc/build.prop`、`V/build.prop` 同步 `ro.sf.lcd_density=420` / `ro.oplus.density.fhd_default=420`（实测 grep 均为 420，screenhole 计数 0）。
- 重编签 `S/product/overlay/Op46b1FrameworkOverlay.apk`（12,709 B，`aapt2 dump resources` 实证）：`bool/config_fillMainBuiltInDisplayCutout=false`、`dimen/rounded_corner_radius{,_top,_bottom}=100px`、`dimen/status_bar_height_{default,portrait,landscape}=28dp`、`integer/config_stableDeviceDisplay{Width=1080,Height=2340}`、`string/config_mainBuiltInDisplayCutout=""`、`string/config_mainBuiltInDisplayCutoutRectApproximation=""`，并保留 `xml/power_profile`（3765 mAh）。

### 2. 彻底移除 BakaSU 系统应用 ✅
- 已删除 `S/product/app/BakaSU/`（实证 `ls` 不存在）；内核仍保留 `CONFIG_KSU=y` 后端，BakaSU 管理器 APK 仅随 extras 包供用户自行安装。

### 3. 正常在网 SIM 卡插卡死机（IMS PDN / CNE）⚠️ 已做全部可离线落盘的用户态+内核修复，待真机验证
- 比对 V5 vs V6：`system/bin/netd`、`liboplusNetd.so`、`oplus_netd_aidl_interface-cpp.so`、`CarrierConfigOverlay.platform.8750C.apk`、`product/overlay/OplusCarrierConfig.apk`、`ims.apk` 为 17.0.2.300 新版本；vendor `cnd/imsdatadaemon/imsrcsd/libcne*.so` 与 V5 完全相同；IMS/VoLTE/VoNR props 与 V5 一致（仅 `ro.telephony.default_network` 按要求为 `9,9`、新增 `persist.radio.multisim.config=dsds`）。
- 修复：
  - 从 17.0.2.300 原厂 donor 恢复被误删的 telephony/CNE 组件：`NetworkAssistSys_plugin_*`（8 个插件全部恢复）、`OplusNrMode`、`CloudAccService`、`OplusEngineerNetwork`、`OplusCommercialEngineerMode`、`OplusCommercialEngineerCamera`、`NtnSatApp`、`BeidouMsgService`（SELinux label 统一 `u:object_r:system_file:s0`）。
  - 将 17.0.2.300 的 `CarrierConfigOverlay.platform.8750C.apk` 与 `product/overlay/OplusCarrierConfig.apk` 换为 V5（17.0.0.103 同代、已知插卡不死机）版本。
  - 内核：`CONFIG_NET_SCH_FQ_CODEL=y` 已编入 `boot_v6.img`（见阶段二）。`OplusNetd: oplusnetd fail to dlopen OPLUS_NETD` 经查为 `liboplusNetd.so` 中 `OplusExtensionNetd` 尝试 dlopen `/system_ext/lib64/oplusex/com.oplus.NetworkAssistSys/liboplusNetd.so`（V5 与 V6 该目录均只有 0 字节 txt，无该 so，属原厂同样存在的可选扩展开关日志，非本次引入）。
  - **未闭环**：无真机 logcat 复核；若 `ims` PDN 仍触发硬死锁，下一步需内核侧加 `CONFIG_NET_SCH_*`/netd 侧进一步取证（如 `panic_on_oops`/ramoops 已由 dtbo 保留可抓 kmsg）。

### 4. 开机 ADB 不可用 + 进入桌面前震动 1–2s ⚠️（ADB 已修；震动仅排查未复现）
- `V/build.prop`：`vendor.usb.use_gadget_hal=1`→`0`（`init.qcom.usb.rc` 中 `on boot && vendor.usb.use_gadget_hal=1 → sys.usb.configfs=2` 不再触发，改走 `vendor.usb.controller=* && use_gadget_hal=0 → sys.usb.configfs=1`，与 OP46B1 `init.qcom.usb.rc` 的 configfs=1 分支对齐）。
- `S/my_product/build.prop` 与 `S/product/etc/build.prop`：`persist.sys.usb.config=mtp,adb`（覆盖旧的持久化 `adb`）。
- `S/product/etc/init/zz_op46b1_port.rc` 追加：
  ```
  on early-boot
      setprop persist.sys.usb.config mtp,adb
      setprop sys.usb.configfs 1
  ```
- 震动 1–2s：排查为进桌面阶段无 USB/告警相关确定证据，推测可能来自此前电池/异物告警通知震动或 Keyguard；已随 `ChargerService` 返回值修正+移除无线 feature 降低触发概率，但**未闭环**（离线无 logcat）。

### 5. 应用锁/应用隐藏/私密保险箱/查找手机不可用 + ColorOS 17 顶部卡片消失 ✅（恢复；自动升级已断）
- 从 17.0.2.300 donor 原盘只读镜像恢复：`system_ext/app/SafeCenter`、`system_ext/app/OTA`、`my_stock/app/CloudService`、`my_stock/priv-app/SecurityGuard`、`my_stock/app/SecurePay`（`rsync -aHAX` 保留原属主/权限/xattr，统一 system_file label）。
- 自动升级：仍保持 `SAUHelper`、`SystemAppUpdateService`、`Cota`、`RomUpdate` 已删除，OTA 仅提供关于本机版本卡片入口，不会后台自动下载。

### 6. 屏下指纹 + 人脸识别 ⚠️（指纹已修；人脸阻塞）
- `S/my_product/build.prop`：`persist.sys.block.fingerprint=true`→`false`；其余光学指纹属性（`persist.vendor.fingerprint.optical.iconlocation=306/iconsize=196/sensorlocation=306`）与 V5 一致，`FingerprintProvider/defaultHIDL` 在 P1.1 实机 `dumpsys fingerprint` 已存活。
- 人脸：V5 与 V6 均无任何 face 相关 APK/HAL（`find` 全树仅剩摄像头 `libcvface_api.so` 等；`android.hardware.biometrics.face@1.0` 无 vendor service/rc/VINTF，`com.oppo.face*` 类包在 17.0.2.300 donor 中不存在），`com.oppo.features_allnet_android.xml` 保留 `android.hardware.biometrics.face` feature 但无实现组件 → **阻塞**：OP46B1 原厂 Android 11 时代的人脸解锁实现不在 ColorOS 17 donor 中，且 vendor 无 face HAL，无法在 P1.2 安全补齐（不引入来路不明二进制）。已如实记录。

### 7. 鲨鱼鳍升降 + 前置补光灯 + 后置闪光灯联合状态机 ✅（组件已重编；待真机验证）
- `B/v6/src/motor/src/com/op46b1/motor/MotorService.java` 全量重构：
  - 联合状态 `frontCameraActive`（AvailabilityCallback，前摄 "1"）、`rearTorchOn`（TorchCallback 非前摄 id）、`frontTorchOn`（TorchCallback 前摄 id）；
  - `updateMotorState()`：任一为 true → 立即取消回收任务并 `moveMotor(DIR_UP)`；全为 false → `postDelayed(mRetractRunnable, 350ms)` 防抖后再次确认全部 false 才 `moveMotor(DIR_DOWN)`；`onTorchModeUnavailable` 清理对应 torch 状态后重估。
- `build_components_v6.sh` 重编签名 `Op46b1MotorHelper.apk`（12,695 B），已安装 `S/system_ext/priv-app/Op46b1MotorHelper/`；实证 dex 含 `"lift required"`/`"retract in"` 状态机字符串。
- 硬件绑定核查（仅只读本机定义，未下载 F.56）：由 OP46B1 内核 dts 与 `MotorService` 现有 `vendor.oplus.hardware.motor.IMotor/default`（TX_INIT_CAL/TX_MOVE）驱动鲨鱼鳍；前置柔光/后摄闪光 LED 同处鲨鱼鳍模组，故统一由上述状态机保证 UP。

### 8. 系统天气 `libprivate-constants-v3.so` 命名空间不可访问 ✅
- `S/system/etc/public.libraries.txt` 已追加 `libprivate-constants-v3.so`（grep 计数 1）；
- 已复制到 `S/my_stock/app/OppoWeather2/lib/arm64/libprivate-constants-v3.so`（24,216 B，目录 0755 文件 0644，xattr=system_file）。

### 9. 桌面默认壁纸纯黑屏 ✅
- 已删除 `S/my_product/overlay/com.android.wallpaper.livepicker.overlay.23821.apk`（一加 13 `Dodge1VideoWallpaper` 动态壁纸 overlay 源）；V5 壁纸配置 `my_product/decouping_wallpaper/wallpaper_info.xml` 与 V6 相同（product_wallpaper1..4 静态壁纸），静态壁纸回落到系统 Wallpapers/decouping 资源。

### 10. 非官方电池 + 异物/液体误报 + 6000 mAh/50W 无线/潮汐引擎 + 续航预估 ⚠️（全部配置落盘；真机待验）
- 无线充电：三个 XML 实际 feature 已删净（`com.oplus.app-features.xml` 删 5 行、`feature_com.android.battery.xml` 删 1 行、`com.oppo.features_allnet_android.xml` 删 1 行；仅剩注释文字）。
- `6000 mAh` 真源找到：`S/my_product/cust/CN/etc/power_profile/power_profile.xml` 第 203 行 `<item name="battery.capacity">6000</item>` → 改为 `3765`（PowerProfileExtImpl 从 `/etc/power_profile/power_profile.xml` 读取，`battery.capacity` 同时用于功耗/续航估算）。叠加 overlay 的 power_profile 3765 与 props `ro.oplus.battery.capacity=3765mAh`，续航预估基数正确。
- `潮汐引擎`（Settings `string/technique_soc_title`="Trinity Engine"/`string/technique_soc_title` zh="潮汐引擎"；`TidalArchitecturePreferenceController.isSupport()` = `SettingsPackageUtils.isActionSupport("oplus.intent.action.LANDING_SUPERCOMPUTING[_FROM_V]_ACTIVITY", "com.coloros.phonemanager")`）：对 `S/my_stock/priv-app/PhoneManager/PhoneManager.apk` 的 AndroidManifest 中两处 action 名做等长二进制替换 `LANDING_SUPERCOMPUTING`→`XANDING_SUPERCOMPUTING`（UTF-16，共 3 处），zipalign -p 4 + release 重签，删除旧 oat/fsv_meta → `isSupport()` 返回 false → 卡片干净隐藏（实证 manifest 中 XANDING 3 处、LANDING 0 处）。
- `ChargerService.java` 全量重写（对齐 17.0.2.300 `vendor.oplus.hardware.charger-V1-java.jar`，HASH `049782b2370590b7ce37aec3e3070adcd99f96fe`，从 Stub 静态字段提取全部 123 个 TRANSACTION_ 码核对）：
  - 修正旧版类型错配：`getPsyBatteryStatus()`(38) 与 `getBmsHeatingRunningStatus()`(15) 应为 String（旧版写 int）；`getChargerCriticalLog()`(19)/`getChargerLog()`(21) 应为 int（旧版写 String）；`setPsyOtgSwitch()`(91) 参数为 String（旧版 readInt）→ 已全部按真实签名实现。
  - `getPsyBatteryStatus()` 返回真实 sysfs status；`getPsyBatteryRm/Fcc` 用 BMS coulomb/fcc 节点并回落 `capacity*3765`；无线类全部返回 0/""；认证/短路/过温/notify 返回 1/0（正品、无异常）。
  - 重编 `halshims.jar`（14,952 B）安装到 `S/system_ext/op46b1_port/`。
- SELinux：`V/etc/selinux/vendor_sepolicy.cil` 追加 6 条 `op46b1_port` 对 `vendor_sysfs_battery_supply`/`vendor_sysfs_usb_supply`/`vendor_sysfs_usbpd_device`/`sysfs_batteryinfo` 的 read/open/getattr/ioctl 与 dir search 允许（secilc 已过）。
- `com.oplus.battery` 的 `charge_abnormal_alert_channel_id`/id=39 触发链未能离线反编译到判定常量（Battery.apk 仅含字符串资源，调用方在 services.jar 经接口/代理，无直接字符串交叉引用），**未闭环**：已通过正确类型的 charger HAL 返回（尤其 `getPsyBatteryStatus` String）与 `getPsyBatteryNotify=0` 抑制异常判定，待真机验证。

### 11. 杜比设置页空白 + 口袋防误触 + 原厂相机 ⚠️
- 杜比：已从 donor 恢复 `my_product/app/AudioEffectCenter`；`S/system_ext/priv-app/Op46b1DolbyService`（16,798 B）在位；`ro.oplus.audio.effect.type=dolby`、`oplus.op46b1.dolby_otg.xml` 3 feature 保留。**真机验证未做**。
- 口袋防误触：SystemUI PocketMode 使用 `SENSOR_TYPE_POCKET`，设备无该 sensor type 时回落 `TYPE_PROXIMITY`（SystemUI strings：`doesn't support pocket , register TYPE_PROXIMITY`）；V5/V6 传感器配置一致，无缺失项可修，保持原厂默认依赖 proximity；**未改配置、未闭环**。
- 原厂相机 `com.oplus.camera` 闪退阻塞点：崩溃为缺失 AIDL `android.hardware.graphics.allocator.IAllocator/default`；SDM710 为 HIDL allocator（`android.hardware.graphics.allocator@2.0`），ColorOS 17 OplusCamera 要求 AIDL allocator（Android 14+ 新 HAL 接口）；补齐需重写 vendor 图形分配 HAL/适配，高风险，按要求写明阻塞点不做；Aperture（`product/app/Aperture` + overlay）兜底保留。

---

## 四、阶段二 V6-P2 内核 5 项回移植（`B/v6/kernel_work`）

- 源：`/mnt/build/avium17/kernel/oppo/sdm710`（只读）`rsync -a` 拷贝到 `B/v6/kernel_work/kernel`（含 `.git`，HEAD `85cf8d6b4972`），构建配置 `B/v6/kernel_work/out/.config` 基于只读参考 `.../obj/KERNEL_OBJ/.config` 复制后 `olddefconfig`。
- 工具链：`prebuilts/clang/host/linux-x86/clang-r596125` + `aarch64-linux-android-4.9` binutils，`CC=clang CLANG_TRIPLE=aarch64-linux-android- LD=ld.lld AR=llvm-ar ... -j4 Image.gz` 编译；产物 `out/arch/arm64/boot/Image.gz`=22,616,120 B、`out/vmlinux`=779,075,360 B（含全部符号）。
- `kernel.release` = `4.19.325-cip137-st21-perf-g85cf8d6b4972-dirty`（与原 boot 完全一致 vermagic，保留 `.git` 的 commit/dirty 后缀）。

| # | 项 | 结果 | 实证 |
|---|---|---|---|
| 1 | `binder_freeze`（BINDER_FREEZE / BINDER_GET_FROZEN_INFO） | ✅ 源已具备，编译通过 | `drivers/android/binder.c` L5165 `binder_ioctl_freeze`、L5361 `case BINDER_FREEZE`、L5421 `case BINDER_GET_FROZEN_INFO`；`include/uapi/linux/android/binder.h` L269/298/299 定义 `binder_freeze_info`/`binder_frozen_status_info`/ioctl 码；KSU+全内核以同一源码编出 `Image.gz`（无需额外补丁） |
| 2 | UID 粒度 UTS 5.10 伪装 | ✅ 已实现（源代码级） | 修改：`kernel/sys.c` 新增 `bool op46b1_uts_spoof_wanted()`（`uid 0/1000` 且 comm 非 `com.android.set`、非 `zygote*`）并在 `SYSCALL_DEFINE1(newuname)` copy_to_user 前把 `4.19.325`→`5.10.225`；`include/linux/utsname.h` 加声明；`kernel/utsname_sysctl.c` 对 `/proc/sys/kernel/osrelease` 读路径同样处理；`fs/proc/version.c` 对 `/proc/version` 同样处理。`nm vmlinux` 见 `T op46b1_uts_spoof_wanted`。效果：init/system_server/vintf 等 uid 0/1000 服务看到 `5.10.225-cip137-st21-perf-g85cf8d6b4972-dirty`（满足 Android 17 FCM7/`checkvintf --kernel 5.10.225`），Settings(`com.android.settings`) 看到真实 `4.19.325-…`（/proc/version 同） |
| 3 | `CONFIG_NET_SCH_FQ_CODEL=y` | ✅ | `out/.config`: `CONFIG_NET_SCH_FQ_CODEL=y`（原有 `CONFIG_NET_SCHED=y`、`CONFIG_NET_CLS_BPF=y`、`CONFIG_NET_ACT_BPF=y` 等）编入内核，用于修复 Android 17 netd/IMS PDN 建链触发死机 |
| 4 | ZRAM zstd | ✅ | `CONFIG_CRYPTO_ZSTD=y`、`CONFIG_ZSTD_COMPRESS/DECOMPRESS=y` 原已开启；另将 `drivers/block/zram/zram_drv.c` 的 `default_compressor` 由 `"lzo-rle"` 改为 `"zstd"`，使 zram0 默认走 zstd 后端（sysfs `comp_algorithm` 仍可在用户态覆盖） |
| 5 | `devfreq_boost` | ⚠️ 核对结论：该 4.19.325 源树无此驱动/Kconfig 符号 | 全树检索 `devfreq_boost/DEVFREQ_BOOST` 无任何文件/Kconfig/`Makefile`/字符串；现有 SDM710 相关 boost 设施为 `CONFIG_CPU_BOOST=y`（drivers/cpufreq/cpu-boost.c，已=y）、`CONFIG_CPU_FREQ_GOV_*`、`drivers/devfreq/` 全套 governor（msm-adreno-tz/memlat/bwmon 等，均已在 `.config` 中=y）且均已编入。无可启用的 devfreq_boost 驱动，未凭空新增；已如实记录。 |

- 打包：`boot_v6.img` 由新 `Image.gz` + 原 ramdisk + 原 dtb 经 `mkbootimg --header_version 2 --os_version 17.0.0 --os_patch_level 2026-06` + `avbtool add_hash_footer`（分区 67,108,864）生成；`vbmeta_v6.img` 用原 AVB 密钥（avium17 testkey_rsa4096，只读引用）重建，`--flags 3 --padding_size 65536 --algorithm SHA256_RSA4096` 并包含新 boot 与 `AVIUM out dtbo.img` 的描述符（dtbo digest 与旧 vbmeta 一致）。`boot_v6_enforcing.img`/`vbmeta_v6_enforcing.img` 未重编（沿用旧值随 extras 提供）。

---

## 五、V6-P1.1 已开机补丁保留核验（红线 3）

```
23a3beaa49c53fb59abf1ed970e5b126  system/bin/surfaceflinger            （4 处 waitForService 补丁，与 P1.1 日志一致）
bd38baf3d7824f8e90a39a52e4aa0dad  system_ext/lib64/libupdateprof.qti.so（2 处补丁）
5f77601775a3eef46ae9ca23ce8889f1  system_ext/lib64/libtrigger-handler.so（2 处补丁）
system/framework/oplus-services.jar md5 717158f4f916a3a429fa70f21345c6e9（engineer waitForService 补丁）
保留在位：system_ext/framework/op46b1-fingerprint-display.jar、my_product/app/BaiduInput_U_Product、
my_product/media/bootanimation/{bootanimation.zip,rbootanimation.zip}、product/etc/init/zz_op46b1_port.rc、
product/etc/security/adb_keys、system/product build.prop 的 ro.adb.secure=0 / ro.debuggable=1
```

---

## 六、打包、签名与 GoFile 上传（`v6_pkg.py`）

打包脚本：`B/v6_pkg.py`（python3 -u，非 ZIP64 `allowZip64=False`、`java -jar signapk.jar -w` 平台 releasekey 签名、`unzip -tq` + 末块 `unzip -p` SHA-256 校验 + signapk footer 0xFFFF 魔数校验）。

**GoFile 目录**：https://gofile.io/d/2fO4ccqM（5 个文件全部上传成功 ok=true）

| ZIP 包 | 精确字节 | SHA-256 | 内容 |
|---|---|---|---|
| `cos17_op46b1_stage6_v6_part1_system_a.zip` | 1,543,522,668 | `50c1f69dfbb7736792abf2b4b1486b702896a59a6268831df960cf5111664138` | system.img 分块 000..045（Recovery sideload 分段1/3） |
| `cos17_op46b1_stage6_v6_part2_system_b.zip` | 1,543,522,705 | `849943fdc970535d3b3406a3654ef63be23da075fc18a379dbbdfcc54819eb49` | system.img 分块 046..091（分段2/3） |
| `cos17_op46b1_stage6_v6_part3_system_c.zip` | 1,511,315,920 | `5e39ab225155baa581c9461573645ebaf3e603d320b1525e1059d22631be7066` | system.img 分块 092..137（分段3/3） |
| `cos17_op46b1_stage6_v6_vendor_boot_vbmeta.zip` | 344,810,311 | `f6ddf7b3635b6c6b0857420478c0f73212a7055d41c86423d84fc2b77861beb3` | fastboot 包：vendor_v6.img + boot_v6.img(新内核) + vbmeta_v6.img + odm_v6.img + SHA256SUMS.txt |
| `cos17_op46b1_stage6_v6_extras_root_fastboot.zip` | 82,597,457 | `77d121a9c08edd03be7d07372d95f3132224ed1163dd6426fec933787ba1b3c0` | extras：boot/vbmeta enforcing、ReZygisk、TrickyStore、susfs 模块、BakaSU 管理器 APK、flash_v6_fastboot.ps1、tricky_store_template |

- system.img 分块数=138（每块 33,554,432 B，三包 46/46/46 块），打包前已校验 raw EROFS magic。
- 校验：三个 system part 与 vendor_boot_vbmeta/extras 均通过 `unzip -tq`、末块 `unzip -p` SHA-256 与 signapk `-w` footer；签名密钥 `<BUILD_KEYS_DIR>/release-keys/releasekey.{<REDACTED_KEY_FILE>,pk8}`。

刷机顺序（与 P1.1 相同）：Recovery 依次 sideload part1→part2→part3；重启 fastboot 刷 `vendor_v6.img`、`boot_v6.img`（新内核）、`--disable-verity --disable-verification flash vbmeta vbmeta_v6.img`、`odm_v6.img`。

---

## 七、未闭环项 / 技术阻塞点清单

1. **SIM 在网死机（IMS PDN→CNE→getNetConfig 0.3s 硬死锁）**：用户态已恢复全部 telephony/CNE 插件、换回 V5 carrier-config overlay、内核补 `NET_SCH_FQ_CODEL=y`；**尚无真机 logcat 确认**。若仍复现，优先在 kernel cmdline 加 `ramoops` 抓取（dtbo 已带 ramoops@b7e00000）并检查 netd 是否在 `tc qdisc` 路径异常。
2. **com.oplus.battery 异物/液体（id=39）与非官方电池判定**：Battery.apk 中未定位到判定逻辑（仅资源字符串），判定调用方在 services.jar 内部；已修正 ICharger HAL 全部方法返回类型+值（getPsyBatteryStatus String、notify=0、authenticate=1 等）并补 SELinux sysfs 读权限，待真机验证。
3. **人脸解锁**：ColorOS 17 donor 与 OP46B1 vendor 均无 face HAL/service/APK，无法在 P1.2 补齐（阻塞）。
4. **原厂相机 OplusCamera**：需要 AIDL `android.hardware.graphics.allocator.IAllocator/default`，SDM710 vendor 仅 HIDL allocator；改造成本/风险高，未做；保留 Aperture 兜底。
5. **口袋防误触**：SystemUI 走 pocket sensor/proximity 回落逻辑，V6 与 V5 传感器配置一致，未找到可修差异；未闭环。
6. **进桌面震动 1–2s**：离线无法抓 logcat 定位，未闭环。
7. **潮汐引擎**：仅按"干净隐藏"处理（PhoneManager SUPERCOMPUTING actions 等长改名），未接入真实系统统计数据。
8. **devfreq_boost**：该 4.19.325 CAF 源码树无 `devfreq_boost` 驱动/符号，无对应可启用项（现 `CONFIG_CPU_BOOST=y` 与 devfreq governors 已编入）。
9. **F.56 原厂参考**：本次未下载 F.56 大包（时间/磁盘优先用于构建验证），硬件节点结论基于本机 kernel dts/avium17 设备树与 V5 树。
10. **boot_v6_enforcing.img / vbmeta_v6_enforcing.img**（extras 可选切换镜像）未随新内核重编，仍为旧值；主用 `boot_v6.img`/`vbmeta_v6.img` 已为新内核并过门禁。
11. **secilc/property_info_checker/checkvintf 门禁**均已在最终镜像上 PASS（见上）；`secilc` 曾因之前 `/tmp/vm_build.lock` root 属主导致脚本以 azureuser 启动时告警 `Permission denied … Bad file descriptor`（不影响实际门禁结果；已记录）。

---

## 八、复现路径（脚本）

- `B/v6_p1_1_fix.sh`（原有 P1.1 基线）；本次新增：`/tmp/p12/v6_p1_2_apply.py`、`/tmp/p12/v6_p1_2b_apply.py`、`/tmp/p12/v6_p1_2c_apply.py`、`/tmp/p12/ChargerService.java`、`/tmp/p12/MotorService.java`、`/tmp/p12/build_fw_overlay_v6.sh`、`/tmp/p12/v6_repack_gates.sh`、`/tmp/p12/kw_patch.py`、`/tmp/p12/kw_build.sh`、`/tmp/p12/kw_make_boot.sh`（均在 VM `/tmp/p12/`，本机同步副本 `<USER_HOME>\AppData\Local\Temp\v6work\p12` 位于本地；镜像侧日志：`B/stage6_v6_out/logs/{p1_2_apply.log,p1_2b_apply.log,final_repack_gates2.log,kw_olddefconfig.log,kw_build.log,kw_run.log,pkg_upload_p12.log,p12_p2_evidence.log}`）。
- 内核工作区：`B/v6/kernel_work/kernel`（已打补丁的源码）+ `B/v6/kernel_work/out`（.config/Image.gz/vmlinux）。

（报告结束）