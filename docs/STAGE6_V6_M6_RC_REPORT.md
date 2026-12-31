# OPPO Reno (OP46B1 / PCAM00, SDM710) ColorOS 17.0.2.300 — V6-M6-RC 交付报告

日期：2026-12-30  
构建策略：**零内核重编**（原样复用已验证的 `boot_m5.img` / `vbmeta_m5.img`），四轨并行根因定位与串行合入，通过 **6 道硬门禁 + 49/49 静态核验**。

---

## 一、四轨修复清单与证据

### Track A：IMS / VoLTE 崩溃循环 + 手机管家双崩溃
- **A1 (`org.codeaurora.ims` 0.3s 崩溃循环 / `JNI_ERR`)**
  - 根因：`/system_ext/lib64/libimsmedia_jni.so` 与 Avium17 `ims.apk` 混库导致 `ImsMedia.<clinit>` 抛 `UnsatisfiedLinkError`。
  - 修复：替换为 Avium17 同源 `libimsmedia_jni.so`（34,488 B，MD5 `e9bbcaf06bd37e0d6091c41ff6d02eb5`，`0644`，`u:object_r:system_lib_file:s0`）。所有 `NEEDED` 依赖库校验齐全。
- **A2/A3 (`com.coloros.phonemanager` 双崩溃)**
  - 根因：旧脚本 `v6_p1_2_apply.py` 对 `PhoneManager.apk` 做过二进制改字（`LANDING` → `XANDING`）并用测试密钥重签（`SignType:UNKNOWN`），同时触发 `SecurityException`（`com.oplus.permission.safe.SECURITY`）与 `ActivityNotFoundException`（`LANDING_SUPERCOMPUTING_FROM_V_ACTIVITY`）。
  - 修复：原样恢复官方 OPPO v3.0/v3.1 签名的供体 `PhoneManager.apk`（108,135,231 B，MD5 `80ba2979f60a6c07db1a548107256a91`），并原生删除 `sys_root/my_product/etc/super_computing_config.json` 隐藏旗舰专属「性能平台」入口，绝不篡改重签 APK。

### Track B：光学屏下指纹 + 左上角假挖孔 + 3.5mm 耳机核验
- **B1a（按压全屏提亮但缺少高亮光斑）**
  - 修复：在 `sys_root/my_product/build.prop` 与 `sys_root/my_manifest/build.prop` 中写入 `persist.vendor.fingerprint.optical.iconnumber=1`，选用 196×196 `kgd_onscreen_fingerprint_icon_pressed_linear_green.png` 而非 1×1 占位 PNG。
- **B1b（指纹图标退回 ColorOS 11 F.56）**
  - 修复：从供体完整恢复全部 **22 个** `SystemUIFingerprintRes_17_0_New_*.apk` 到 `sys_root/my_product/overlay/`（`0644`，`u:object_r:system_file:s0`）。
- **B2（左上角假挖孔黑圆点）**
  - 根因：`odm_v6.img:/overlay/SystemUIOverlayOP46B1.apk` 在 `ScreenDecorOverlay` 中绘制 245×245 `#ff000000` `rounded_corner_top`/`bottom` 矢量遮罩。
  - 修复：重编签 `v6/out_m6/Op46b1SystemUIOverlay.apk`（v2，priority 900，`isStatic=true`，`resources.arsc` Stored 4 字节对齐，`releasekey` 签名，离线 `idmap2` 7/7 映射 / 0 警告），以透明 1px×1px 空矢量覆盖 `drawable/rounded_corner_top` 与 `drawable/rounded_corner_bottom`，并完整保留 5 条锁屏 Aperture 相机字符串。
- **B3（3.5mm 有线耳机端到端核验）**
  - 实机与静态双核验：`cmd overlay lookup android android:bool/config_useDevInputEventForAudioJack` 返回 **`true`**（由 `Op46b1FrameworkOverlay.apk` priority=900 与 `FrameworkResOverlayOP46B1.apk` priority=1 双重映射）；`/dev/input/event8`（`sdm670-mtp-snd-card Headset Jack`）具备 `SW 0002/0004/0006/0007`；`SystemServer` 正常创建 `WiredAccessoryManager` 并注册给 `InputManagerService.setWiredAccessoryCallbacks`；`ven_root/etc/mixer_paths_mtp.xml` 已包含完整 `AK4376` `headphones` 通路且 `ak4376` I2C 节点 `2-0010` 在线。实机当前未插耳机（`SwitchValues: 0`），建议刷入后插拔 3.5mm 耳机做最终听音复核。

### Track C：视频偏色根治（仅禁 YUV/Venus UBWC，保留 UI RGBA UBWC）
- 反汇编并补丁 `ven_root/lib/libqcodec2_v4l2codec.so`（脚本 `v6/p12_scripts/patch_ubwc_m6.py`，备份 `v6/backup_m6/libqcodec2_v4l2codec.so.orig`，产出 MD5 `effd74dad85d571173dd7f5465b1541d`）：
  - `file@0x3ecb8`（VA `0x3fcb8`，`PixelFormatOutputHelper`）：`40f60640`（`movw r0, #0xc06` `VENUS_UBWC`） → `40f60440`（`movw r0, #0xc04` linear `VENUS`）；
  - `file@0x3ee78`（VA `0x3fe78`，输出格式支持表）：`[0x7fa30c04, 0x7fa30c06, 0x7fa30c09, 0x7fa30c0a]` → `[0x7fa30c04, 0x7fa30c04, 0x7fa30c0a, 0x7fa30c0a]`；
  - 保留 `file@0x3cac8`（VA `0x3dac8`，`PixelFormatInputHelper`）不变，确保 H.265 录屏不受影响。
- 保留 M5 已补丁的 64 位（`5ca9fa229f4ea6e1e81e5a2c2c37680d`）与 32 位（`d4d9a914146a2b6fa175ad5f84bb18e8`）`libgrallocutils.so`；新增 `vendor.display.disable_rotator_ubwc=1`；严格保持 `vendor.gralloc.disable_ubwc=0`、`ro.surface_flinger.has_wide_color_display=false`、`ro.surface_flinger.use_color_management=false`。

### Track D：去一加化 + 关于本机 ColorOS 17 标志 + 动态 SKU + 入口与遥测清理
- **D1（彻底去一加化 + 动态 SKU）**
  - `sys_root/system_ext/etc/build.prop`：`ro.oplus.image.system_ext.brand=oppo`（消除 SystemUI `BrandUtils` 识别为一加）。
  - `my_manifest/build.prop`、`my_product/build.prop`、`my_stock/build.prop`：全部 `OnePlus`/`OP5D0DL1`/`OnePlus 13`/`domestic_OnePlus` 替换为 `OPPO`/`OP46B1`/`OPPO Reno`/`domestic_OPPO`；`ven_root/build.prop` 核验为 `ro.product.vendor.brand=OPPO`。
  - **删除**全部 `ro.oplus.ram.size` / `ro.oplus.rom.size` 写死属性，兼容 OP46B1 全系 6+128 / 6+256 / 8+256 SKU。
  - **覆盖升级提示**：从 M5.1 保留数据覆盖升级的用户，若 `/data` 仍残留 `oneplus_red_one_enable=1`，开机后执行一次 `adb shell settings put system oneplus_red_one_enable 0` 即可。
- **D2（恢复「关于本机」顶部 ColorOS 17 标志横幅）**
  - 根因：反编译 `Settings.apk` 确认 `OtaUpdateController.getAvailabilityStatus()` 调用 `ApplicationUtils.isApplicationInfoEnabled(mContext, "com.oplus.ota")`，M5 删除 `system_ext/app/OTA` 后返回 `3 (UNSUPPORTED_ON_DEVICE)`，隐藏了 `AboutDeviceOtaUpdatePreference` 整个顶部横幅卡片。
  - 修复：从本地供体 `PJZ110_17.0.0.103(CN01).zip` 仅提取 `system_ext.img`（用完即删），原样恢复未修改官方签名的 `sys_root/system_ext/app/OTA/OTA.apk`（22,442,922 B）与 `oat/arm64/OTA.vdex`（329,496 B）；并在 `sys_root/system_ext/etc/sysconfig/op46b1_component_overrides.xml` 中通过 `<component-override package="com.oplus.ota">` 原生禁用全部 **5 个 `<receiver>` 和 14 个后台 `<service>`**，既恢复 ColorOS 17 标志横幅，又保证零后台联网轮询/下载/弹窗。
- **D3（移除「口袋防误触模式」开关）**
  - 通过 `sys_root/system_ext/etc/sysconfig/op46b1_component_overrides.xml` 原生禁用 `com.android.systemui/com.oplus.systemui.preventmode.KeyguardPreventModeSettingActivity`。
- **D4（清理 5G / 售后 / 官方保修 / 遥测残留）**
  - 清理 `my_product`/`my_region`/`my_stock` XML 中的 `support_5g`、4 项 `smart5g_*`、`light_smart5g_enabled`、14 项 `icon_nrad_5ga`、`after_sale_notice`、`com.oplus.regservice.all_client`、`app_member_url`、`app_member_token_url`、`film_service_url`、`official_warranty_url`；保留 `KeKeMarket` 依赖的空桥接包 `KeKeUserCenter.apk`。

---

## 二、6 道硬门禁 + 49/49 静态核验 + 红线确认

| 门禁 | 命令/依据 | 结果 |
|------|-----------|------|
| Gate 1 | `fsck.erofs` (avium17 + host) on `system.img`/`vendor_v6.img`/`odm_v6.img` | **PASS** |
| Gate 2 | 递归 `security.selinux` xattr 检查 (`XATTR_TOTAL 21142 MISSING 0`) | **PASS** |
| Gate 3 | `secilc -m -M true -G -N -v -c 31` (`PLAT_POLICY_VERS=202604`, `1,791,860 B`) | **PASS** |
| Gate 4 | `property_info_checker` (`PROPINFO_RC=0`) | **PASS** |
| Gate 5 | `checkvintf --check-compat --kernel 5.10.225` (`COMPATIBLE`, `RC=0`) | **PASS** |
| Gate 6 | `check_perm_defs_gate.py` (`files=222 unique_defs=35 parse_errors=0 orphans=0 duplicates=0`) | **PASS (`PERM_DEFS_GATE_PASS`)** |
| 静态全检 | `v6_m6_final_checks.sh` | **49/49 PASS (`FAIL=0`)** |

关键红线：`boot_m5.img` SHA-256 `83ba3d1550b91221844df89ce7e3837701f7d50c30782fca92f61f0feb098b63`（零内核重编）、`vbmeta_m5.img` SHA-256 `29dc0228d54ea3ada404511338005995e76b2bd5216fe8ad948199fd8d66396c`、HWC Composer MD5 `f2c9a2bcafb2405dcca3508da7453a44`、`vendor.usb.use_gadget_hal=1`、`debug.hwui.renderer=skiavk`、`persist.sys.oplus.anim_level=3`、`ro.oplus.gaussianlevel=3`、`light_animator` 保留、DPI `480`、`ro.vulkan.layers.oem=""`、调试 ADB (`ro.adb.secure=0` / `ro.debuggable=1`)、无 `service.sh`/`early.sh`、`一键刷机.bat`（3,845 B）与 `README.txt`（2,282 B）严格 GBK (`cp936`) + CRLF (`\r\n`) 且零 `fastboot -w` / 零 `fastboot reboot recovery`。

---

## 三、产出镜像与发布分卷校验（`/mnt/build/cos17_prep/stage6_v6_out/release_v6_m6_rc/`）

- `system.img`（raw EROFS）：`4,610,338,816` B
- `vendor_v6.img`（raw EROFS）：`264,302,592` B
- `cos17_op46b1_v6_m6_rc_fastboot_f56.7z.001`：`1,468,006,400` B  
  SHA-256：`546766c115ce4f986754b293f1ec8063d2998d538b0470aa41eeb1c1fb6d681e`
- `cos17_op46b1_v6_m6_rc_fastboot_f56.7z.002`：`1,468,006,400` B  
  SHA-256：`f3760450c04d5434167dffd39517f4533fdcb7d430c745192cc5dc770c1ea7cf`
- `cos17_op46b1_v6_m6_rc_fastboot_f56.7z.003`：`1,256,886,688` B  
  SHA-256：`a6f797850bda42a45b9c823f423b8d320bf9918132ab33e556279a34eaaf17f0`
- `SHA256SUMS.txt`：`324` B  
  SHA-256：`e52f4b7b493af442b41c0fd47b05624835a39f1ef4491d4ec538999497816135`
- `7z t` 结果：`Everything is Ok`（1 folder, 13 files, raw `5,033,339,610` B, compressed `4,192,899,488` B）。
