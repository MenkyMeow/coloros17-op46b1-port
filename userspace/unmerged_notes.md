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
