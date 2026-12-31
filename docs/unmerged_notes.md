# V6-M2-RC 阶段 C：Antigravity ag_m2 补丁审查与未合入清单

来源：`/mnt/build/cos17_prep/v6/ag_m2/`（MANIFEST.md status=PARTIAL, AG_M2_DONE.flag 已存在）。

## 已审核并合入
1. `motor/MotorService.java`（由编译后 dex 验证含 `led:flash_2` / rear flash LED 轮询）：
   在原有 frontCameraActive / rearTorchOn / frontTorchOn 联合状态机基础上，新增
   `rearCameraActive` + `rearFlashLedOn` 与 150ms sysfs LED 轮询（led:flash_0/1, torch_0/1,
   flash_2, torch_2, switch_0/1, flashlight），相机后置闪光灯点亮时升起鲨鱼鳍。
   风险审计：所有 sysfs 读取均 try/catch 忽略（节点不存在或 SELinux 拒绝时返回 false），
   不改变现有前摄/手电筒逻辑；已用 `build_components_v6.sh` 重编签名并装入
   `sys_root/system_ext/priv-app/Op46b1MotorHelper/Op46b1MotorHelper.apk`（16791 B，xattr 保持）。
2. `charger/ChargerService.java`：Antigravity 仅审计（uisoh 无 bug），未交付改动的编译产物；
   本机保持 P1.2 版本 HalShims（`halshims.jar` 14952 B）不变。

## 未合入（Antigravity 未交付或无法当场验证，原因如下）
| 项目 | 状态 | 原因 |
|---|---|---|
| 相机 `/odm/etc/camera/config/oplus_camera_config` | 未交付 | ag_m2 注明需 F.56 原厂包，本轮未获取/未验证 |
| FeatureManager.java:57 NPE / CameraUnitClient 鉴权 | 未交付 | 无源码级反编译环境（无 jadx/apktool/smali），无 F.56 参考 |
| UDFPS Up-too-fast onAcquired 桥接 | 未交付 | 需改 SystemUI smali，无工具且高卡开机风险 |
| IDisplayPanelFeature HBM 高亮 | 未交付（P1.2 已写 sysfs 节点） | PanelFeatureService 现有 HBM 直写保留 |
| Vulkan 蓝黄偏色 | 未交付 | 无 gralloc/vulkan 可控证据，盲改有渲染风险 |
| OplusVibratorManager resonantFrequencyHz=NaN | 未交付 | 需反编译/改 jar，无工具 |
| DolbyMainActivity / AudioEffectCenter 入口 | 未交付 | 需确认 17.0.2 组件与资源，ag_m2 无 F.56 |
| PhoneManager 桌面显示 | 未交付 | 需 launcher 默认桌面/包名核对，未验证 |
| drs (云加速) / findmyphone (RPMB) / mcs (地震预警) | 未交付 | 依赖缺失 jar/权限，未验证 |
| 人脸录入入口隐藏 / 人脸 HAL | 未交付 | 无 HAL 二进制，仅可隐藏入口，未改 Settings 避免副作用 |
| MaterialStateManager 动效分级 | 未落盘 | 仅定位到 SystemUI `com.coui.appcompat.COUIMaterialStateManager`（dex 含日志串与开关 system_material_blur_enable/stroke_enable），未定位 Animate level 数据源；无 smali 反编译工具，盲改 SystemUI 风险高，本轮保持原样式 + 已在 zz_op46b1_tune.rc 做 cpuset/schedtune/cpu_boost/GPU/UFS/6GB zram zstd 调优 |

---
## V6-M3-RC 未合入/硬件受限说明 (2026-12-29)
1. **`rmnet_data1` 4G 副 PDN 触发重启根因**：因 M2 阶段 `init.oplus.debug.rc:978` 将 `download_mode` 覆写回 `1` 且 `ramoops@b7e00000` 缺少 `no-map` 与 panic warm-reset，尚未取得真机内核栈。M3 已彻底修复 `download_mode=0` 持久化、`ramoops@b7e00000` `no-map` 及 `msm-poweroff.c` `in_panic` 强制 warm-reset，严禁无栈盲改 IPA 驱动；待真机复现直接通过 `/sys/fs/pstore/console-ramoops-0` 闭环。
2. **查找手机 (`FindMyPhone`) `RPMB -516050005`**：解锁 Bootloader 后硬件 TEE 拒绝 RPMB 写入属高通安全硬件限制，无法软件伪造；`CryptoEngShim.java` 已对拒绝 UID/外部命令按单次限流静默返回，不影响系统稳定性与隐私密码功能。
3. **原厂相机 (`OplusCamera.apk`)**：`FeatureManager.java:57` 缺失 `/odm/etc/camera/config/oplus_camera_config` 且后续强依赖 Oplus 闭源 APS/CameraUnit HAL；已保留系统内置 `Aperture` 作为主力相机（升降前置与后置闪光灯均正常）。
4. **智慧云加速 (`com.oplus.framework.network.drs`)**：依赖云端闭源加速框架及付费节点，对移植机无实效，未合入。

---
## V6-M4-RC 硬件受限/说明项 (2026-12-29)
1. **内核 `CONFIG_SECCOMP` / `CONFIG_SECCOMP_FILTER`**：核查 `.config` 已确认 `CONFIG_SECCOMP=y`、`CONFIG_HAVE_ARCH_SECCOMP_FILTER=y`、`CONFIG_SECCOMP_FILTER=y`（无需新增改动）。
2. **`android.hardware.secure_element`（eSE）与卡包**：已在 `ven_root/etc/permissions/` 补齐 `android.hardware.se.omapi.ese.xml`、`android.hardware.nfc.ese.xml`、`com.nxp.mifare.xml`，并在 `halshims.jar` 注册 `OplusNfcService`（`vendor.oplus.hardware.nfc.IOplusNfc/default`）消除 `uid=1027 nfc` 查找阻塞；当前 F.56 提取目录无独立 `android.hardware.secure_element` HAL 服务二进制（仅存在库文件 `vendor.nxp.nxpese@1.0.so` / `android.hardware.secure_element@1.0..1.2.so`），若卡包公交卡/门禁卡模拟仍受 eSE 硬件服务缺失影响，需在后续从完整 F.56 vendor 进一步提取对应 `secure_element@1.x-service` 二进制与 rc。
3. **查找手机 (`FindMyPhone`)**：`privapp-permissions` 白名单均在位，但解锁 Bootloader 后旧版 Keymaster/TEE 拒绝 RPMB 写入（`-516050005`），属硬件安全证明限制。
4. **原厂相机 (`OplusCamera.apk`)**：ColorOS 17 原厂相机依赖专属闭源 APS/CameraUnit HAL，与 4.19 旧 Camera HAL 协议不兼容，不阻塞整包交付；主力保留系统内置 `Aperture`（已集成跌落自动收回前置摄像头保护）。
