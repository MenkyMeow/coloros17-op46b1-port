================================================================
OPPO Reno (OP46B1 / PCAM00, SDM710) ColorOS 17.0.2.300 V6-M7.1
================================================================

一、V6-M7.1 更新内容（继承 V6-M7-FINAL 全部既有修复）
1. [后摄误升前摄电机修复] 更新 Op46b1MotorHelper.apk，已用正式 releasekey 重签。
2. [NFC 稳定性] 更新 nfc_nci_nxp_snxxx.so 补丁，针对约 254 秒周期的 SIGABRT 崩溃。
3. [原生防误触与指纹开关默认值] 新增 config_product_com.android.providers.settings.xml，
   由 SettingsProvider 原生默认值固化防误触关闭、指纹解锁开关开启及推荐应用广告关闭。
4. [显示与亮斑桥接] 更新 halshims.jar（SurfaceControl 指纹光斑，精简低干扰 HBM 写入）。
5. [SELinux 策略] 更新 system_ext_sepolicy.cil 与 vendor_sepolicy.cil，无 neverallow 检查通过，
   并在进入桌面后（boot_completed=1）原生切换 Enforcing。
6. [低端机流畅度] 动画/模糊降档至低端 1 档，最低空闲内存调整为 24576 KB，禁用工程模式 60 秒 ANR 接收器。
7. [默认关闭 ADB] 默认开启 ro.adb.secure=1、ro.debuggable=0，默认 USB 模式为 MTP。
   如需使用 ADB，请进系统后在【设置 → 关于本机 → 版本信息】连点版本号开启开发者选项，
   再进入【开发者选项 → USB 调试】手动开启。
8. [基线保持] 原样复用 boot_m5.img 与 vbmeta_m5.img（零内核重编），严守 HWC Composer MD5。

二、刷机前准备
1. 电脑解压全部 7z 分卷（.001 / .002 / .003）到同一短路径英文目录。
2. 确保手机已解锁 Bootloader，且底包为官方 ColorOS 11.1 F.56。
3. 手机关机后按住【音量减 ＋ 电源键】进入 Fastboot 模式，连接电脑 USB。

三、刷机步骤
双击运行 一键刷机.bat：
- [1] 全新安装：刷入 6 个分区（含 recovery.img），完成后请勿直接开机！
  请在手机 Fastboot 界面按音量键切换到 Recovery Mode 按电源键进入，
  执行【清除数据 → 格式化数据分区 / Format data】后重启系统。
- [2] 保留数据覆盖升级：仅从 V6 旧版升级使用，刷入 5 个分区后自动重启。
  注意：若设备此前刷过 M7.1 或已残留旧属性，默认 USB 属性为持久属性，
  全新安装或手动确认系统 USB 配置后行为最稳定。

四、Fastboot 提示说明
提示：刷入过程中若出现 Fetching super FAILED 属非动态分区正常提示，无需理会。
（OP46B1 为非动态分区机型，无 super 分区。）

五、已知未闭环说明（诚实披露）
- 屏下指纹光斑显示正常，但指纹录入在底层传感器 TA 预处理阶段仍返回错误，暂不能完成录入。
- VoLTE 通话接通无声问题仍在排查，Voice Topology Disable 绕过方案经实测不可行，未纳入。
- 建议刷机前自行备份重要数据。本脚本未包含清空数据擦除参数，请按提示在 Recovery 中手动格式化 Data。
- 刷机包内已内置精简 Windows platform-tools（adb / fastboot）。
