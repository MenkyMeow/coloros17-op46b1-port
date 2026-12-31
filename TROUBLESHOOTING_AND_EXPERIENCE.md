# ColorOS 17 移植到 OPPO Reno (OP46B1) 修 Bug 经验与踩坑全记录

本文系统复盘从 V1/V4/V5 到 V6-M1 → M7.1 正式版的完整移植过程、核心根因、可复用修法、验证方法与未闭环问题。目标是让后来者少踩同样的坑，而不是堆砌补丁数量。

## 0. 设备硬约束与贯穿始终的红线
- 机型：OPPO Reno 标准版 `OP46B1 / PCAM00`，Snapdragon 710（SDM710，SDM670 同平台分支），Adreno 616，6GB RAM，CAF 4.19.325 内核，升降“鲨鱼鳍”前摄。
- 基线：OnePlus 13 `17.0.2.300(CN01)` 作为 ColorOS 17 骨架，混用高通中端参考与 F.56 官方底包硬件配置。
- 分区事实：**非动态分区机型，没有 `super` 分区**，分区大小硬限制（system / vendor / odm）必须逐个校验；所有 `system_ext`、`product`、`my_product` 等逻辑内容统一合入 `system.img`（`sys_root`）对应子目录，最终只重打 `system.img`、`vendor_v6.img`、`odm_v6.img` 三个 EROFS。
- 不可破红线（多次救回系统命）：
  - 不修改 `avium17` 源树参考本体与 `xunlei` 相关敏感环境文件、不动物理 GPT；
  - 不设 `ro.config.low_ram=true`（强开 low_ram 会让 ColorOS SystemUI/桌面大量功能降级）；
  - 保留 `vendor.usb.use_gadget_hal=1`（否则 USB 枚举/ADB/ MTP 出现玄学断连）、`debug.hwui.renderer=skiavk`、HWC Composer MD5 固定为 `f2c9a2bcafb2405dcca3508da7453a44`（自研或换错 HWC 直接花屏/黑屏/色偏）；
  - 官方已签名且正常的 APK（如 `SettingsProvider.apk`、`Settings.apk`、官方 `PhoneManager.apk`）**绝不重签**，重签会破坏系统签名权限、共享 uid 与签名校验；
  - 不常驻 Uperf、不内置 AsoulOpt、不写 `service.sh`/`early.sh` 后置脚本——一切开关、权限、调度固化进原生 `build.prop`、XML、`init.*.rc` 和静态 RRO；
  - 所有重打 EROFS 串行加文件锁执行，避免并发构建写坏目录树。

---

## 1. 内核重编与卡第一屏：先 B0 零改动基线，再谈补丁
### 坑：编译环境变量里的 `--target` 顺序
- **现象**：修改内核源码并自行编译后，手机卡死在第一屏 logo；而拿同源码、同 `.config`、同 dtb、同 ramdisk、同打包参数、只做最小改动的 B0 基线却 100% 进桌面。
- **根因**：编译脚本写了 `CLANG_TRIPLE=aarch64-linux-android-`，且漏了 `LLVM=1 LLVM_IAS=1` 等 avium17 原构建参数。检查 `.o.cmd` 时发现里面同时存在 KBUILD 默认 `--target=aarch64-linux-android` 和后追加的 `--target=aarch64-linux-gnu`——clang 只认最后一个 `--target`，而脚本传入的错误 triple 让 vmlinux 从约 683 MB 膨胀到 779 MB，早期引导直接失败。
- **正确做法**：以 avium17 原构建链为准（clang-r596125，`CLANG_TRIPLE=aarch64-linux-gnu-`、`LLVM=1 LLVM_IAS=1`，正确的 32 位 `CROSS_COMPILE_COMPAT`）。校验编译结果不要 grep 第一个 `--target`，要提取 `.o.cmd` 中**最后一个** `--target=` token。
- **排查方法论**：任何“自研内核不开机”先做 **B0 零改动基线**，把镜像头、dtb、ramdisk、`mkbootimg` 参数逐项字节级对比，确认打包链没问题后再逐个二分合入功能补丁，绝不靠猜。

### 伪装内核版本与最小二进制补丁
- 为兼容 Android 17 对内核版本号检查（VINTF/模块/接口期望 `5.10.225`），实际内核仍是 `4.19.325`，做法是编译出 `vmlinux` 后只改二进制：
  - 用 `nm vmlinux` 计算 `init_uts_ns` 地址，换算到裸 `Image` 偏移（`offset = init_uts_ns - _text + 0x86`），确认目标字符串唯一且前后 8 字节全 0 后将版本号字段改为 `5.10.225`；
  - `gzip -9` 并固定 mtime=0 重压 `Image.gz`，保证 vermagic/banner 其余部分仍为 `4.19.325`；
  - 源码层在 utsname 系统调用钩子中对 `comm` 为 `com.android.set` / `ndroid.settings` 的进程特判返回真实 `4.19.325`，避免“关于本机”界面露馅。

### 其他内核侧有效补丁
- `CONFIG_VSOCKETS=y` / `CONFIG_VSOCKETS_DIAG=y`：根治 `traced` 因缺少 VSOCK（errno 97）每 5 秒崩溃一次，开机耗时从 89.3s 明显下降；
- `CONFIG_NET_SCH_FQ_CODEL=y`：Android 17 netd/数据连接队列调度依赖；
- `CONFIG_SECCOMP=y` / `CONFIG_SECCOMP_FILTER=y`：Android 17 进程 seccomp 沙箱基础；
- `msm-poweroff.c` 设 `download_mode = 0`、panic warm-reset，避免死机直接进黑屏 9008/下载模式；
- ramoops 已在 `0xb7e00000`（4MB）配好（注意 `no-map` 属性与 pstore 注册时序，`dmesg | grep ramoops` 无 info 打印属正常，应看 `/sys/fs/pstore`）；但改 `xt_HARDIDLETIMER` 相关补丁曾触发 Clang CFI Panic 导致插 SIM 重启，教训是 4.19 老网络子系统模块与 CFI 改动要谨慎，能通过用户态规避就别硬改 netfilter。

---

## 2. 色彩、显示、动画与挖孔黑点
### 抖音 / 实况照片偏色、发绿：UBWC 压缩格式错配（分两步收敛）
- **根因**：Adreno 616 / gralloc 默认对大量缓冲启用 UBWC（Qualcomm 无损压缩纹理格式），而视频解码（Venus / Codec2）与部分色彩滤镜链路要求线性格式（如线性 NV12），格式标志不一致导致解码画面色偏、发绿或实时壁纸异常。
- **演进过程**：
  1. M3 阶段先清理 Vulkan ColorX / HDR10 / OSIE 相关属性与 `vendor.gralloc.disable_ubwc=1` 缓解；
  2. M5 用全局 64/32 位 `libgrallocutils.so` patch 禁 UBWC，但“一刀切”会影响 UI 渲染效率与 H.265 录屏输入；
  3. **M6 Track C 精细二分（推荐定稿方案）**：只补丁 `libqcodec2_v4l2codec.so` 的两个判断点（文件偏移 `0x3ecb8` 与 `0x3ee78`），**仅对 Venus/C2 视频解码输出禁用 UBWC、强制线性 NV12 格式**，完整保留 `PixelFormatInputHelper`（H.265 录屏输入）与 UI RGBA UBWC，并叠加 `vendor.display.disable_rotator_ubwc=1`。实机验证抖音实况色彩完全正常。
- **Aperture 相机与 offline_rotator**：原厂 OplusCamera 依赖 AIDL `android.hardware.graphics.allocator.IAllocator/default`（SDM710 只有 HIDL allocator），启动 0.5s 必闪退，且 OCS CameraUnit 库与配置缺失，因此换用 `org.lineageos.aperture` 并绑定默认桌面/手势配置。Aperture 打开后若不限制离线旋转缓冲路径会在 SDM710 视频/格式转换上 panic，需在配置中**禁用 offline_rotator**；图标被裁切则通过定制 `Op46b1SystemUIOverlay.apk` 与静态 RRO 修复（图标资源 240×240 对齐原厂风格，`idmap2` 验证 0 warning）。至于原厂相机与升降前摄的联动（视频通话等）未作为阻塞目标。

### 左上角假挖孔黑点与多余系统 overlay
- 删除错配的 OnePlus `23821` 挖孔 overlay 与 24 个错误 RRO（含 22 个指纹 overlay 初版冲突项），清空 `screenhole.positon`、去掉 `screen_heteromorphism` 配置，移除假挖孔覆盖层；
- 为避免直接改 framework-res，采用 RRO v2 将 `rounded_corner_top/bottom` 覆盖为透明 1×1 占位资源，干净消除左上角黑点且不触发资源表解析错误；
- 所有 RRO 安装前用 `idmap2` 全量验证（最终 5/5、18/18 通过且 0 warning），DPI 最终保持 `480`（历史版本曾在 420/480 间调整，发布定稿守住 480 与系统布局一致）。

### 低端机动画与模糊档位：为什么最终选 `anim_level=1` + `gaussblur_level=-1`
- 早期参考 PKV110 6GB 机型配置把 `persist.sys.oplus.anim_level` 设为 `4` 或 `3`，以为越高越流畅，实际在 SDM710 + Adreno 616 上触发 `MaterialStateManager: Animate level 3 lower than MID END` 之类档位错配，且 `anim_level=3` / `gaussianlevel=3` 会启用旗舰级实时高斯模糊、粒子特效与大范围模糊动画，导致滑动跟手性变差、大面积掉帧。
- **M7.1 定稿档位（低端机甜点）**：
  - `persist.sys.oplus.anim_level=1`
  - `debug.systemui.gaussblur_level=-1`（设 `-1` 可绕开 SystemUI 内部 `ScrimUtil` 对模糊等级的默认/覆盖计算，直接关闭重负荷实时高斯模糊渲染）
  - `ro.oplus.gaussianlevel=1`、`ro.oplus.animationlevel=1`
  - 同时保持 `ro.surface_flinger.supports_background_blur=0`、`persist.sys.oplus.animationBlurrySwitch=0`，并防止动画生硬（保留轻量非模糊过渡动画）。
  - 这些值同时写入 `/my_product/build.prop` 与 `init.op46b1_port.rc` 的 `sys.boot_completed=1`（防 SystemUI 覆盖）。
- **性能配套**：`on boot` 写入 `vm.min_free_kbytes=24576` 减少内存抖动时突发 direct reclaim 卡顿；cpuset 把 background 锁在 0-5 银核、top-app 放开 0-7，配 stune `top-app` boost=10、`prefer_idle=1`、短时 input_boost、ZRAM `zstd` 与 UFS `deadline`/`mq-deadline` 调度；关闭 HybridSwap 的 `disableHybSwapd=true` 避免 NPE。`persist.*` 属性在不清数据的覆盖刷下会读 `/data` 旧值，这是“参数明明改了没生效”的常见原因。

---

## 3. 硬件与外设：升降电机、NFC、耳机孔
### 后摄调用误升前摄（`led:flash_0` 预设电流陷阱）
- **来龙去脉**：最初给 `Op46b1MotorHelper`（MotorService）写的联合状态机用 150ms 轮询一堆 LED sysfs 节点（`led:flash_0/1`、`torch_0/1`、`flash_2` 等）并加 `rearCameraActive`/`rearFlashLedOn` 条件，本意是“闪光灯亮就升鳍保护结构”。但高通的 `led:flash_0` 节点存在**预设电流/寄存器亮度残留值**（`brightness` 会显示 1000 等非零预设值，即便物理闪光灯并未真正点亮输出）——只要打开后摄相机会话配置 flash 通道，读节点非零就误判“闪光灯亮了”，把升降前摄升起来。
- **最终收敛修法（M7.1 定稿）**：彻底砍掉 `mLedPoll` / `readFlashLed()` / `rearFlashLedOn` 与后摄状态耦合，把升起条件严格收敛为：
  - `frontCameraActive || rearTorchOn || frontTorchOn`（即：**只有前摄真正打开，或用户明确打开手电筒开关**才升起/保持，其余情况防抖落下），从逻辑根上杜绝后摄误升。
- 电机 APK 不含 `sharedUserId`，重打包后 `zipalign -f 4` 并用正式 releasekey 签名（`signapk`），签完再跑 `zipalign -c -f 4` 验证。M7.1 正式包内最终签名版为 24,990 B（SHA-256 `a6a98d76...`）。跌落收回保护 `MotorFallGuard` 保留。

### NXP NFC 每 254 秒 `SIGABRT`（`-107` 错误）：4 字节二进制补丁
- **现象**：`/vendor/bin/hw/android.hardware.nfc-service.nxp` 在系统中每约 254 秒崩溃重启一次（logcat 周期性 `SIGABRT` 与底层 `-107` 超时/通信错误日志），不致命但持续污染后台、唤醒 CPU 并造成偶发 NFC 状态抖动。
- **修法**：对 `lib64/nfc_nci_nxp_snxxx.so` 在文件偏移 **`0x37038`** 处做 **4 字节精确补丁**（跳过触发未处理错误终止的分支/返回值判断），修补后库文件 346,720 B，SHA-256 `2272b627...`。M7.1 已合入并通过挂载校验与 xattr 门禁（`vendor_file` 标签保持），254 秒周期长期长跑仍建议实机观察确认零复发。

### 3.5mm 耳机 `BIT_HEADSET` 与线控限制
- 3.5mm 音频插座识别走内核 input 设备：恢复 `config_useDevInputEventForAudioJack=true` 并绑定正确的 `event8` 输入节点与 AK4376 mixer 通路，修复插耳机被识别成单按键 `BIT_HEADSET` 或类型错位的输入配置；
- 线控部分存在**内核耳机按键/线控 IRQ 处理限制**：当插孔处于特定输入配置下，线控按键 IRQ 触发与上报时序不稳定，因此定稿保留原生耳机检测主路径，不用后台脚本轮询强改按键映射（避免越修越乱）。语音通话走耳机无声本身还叠加下述 VoLTE 音频链路未闭环问题，需分开定位。

---

## 4. 系统、定制、指纹桥接与去广告
### 不用后台延迟写入：SettingsProvider 原生 ConfigManager XML
- **痛点**：双清后 `FodOverlayMain` 未及时运行时，口袋防误触开关回退为开、指纹解锁总开关没打开；同时桌面“推荐应用”文件夹（`recommendmarketinfo`）删掉静态 `default_workspace.xml` 后，OPPO 桌面仍会在开机后从动态配置/provider 把它重新生成。
- **原生解法（M7.1 定稿，零重签）**：利用 ColorOS `SettingsProvider` 原生支持的 `ConfigManager` 扩展配置机制，放置 `/my_product/etc/extension/config_product_com.android.providers.settings.xml`（1,440 B，`system_file` xattr）：
  - 原生固化 `key_is_open_prevent_mode="false"`（口袋防误触默认关闭）；
  - `oplus_customize_fingerprint_unlock_switch=1`（指纹解锁默认开启）；
  - `recommend_ad=0`（关闭桌面推荐广告/推荐文件夹数据源开关，从 provider 读取源头断掉 `recommendmarketinfo` 重建条件）。
- 好处：由系统在 Settings 数据库初始化时原生应用默认值，不依赖任何后台 `settings put` 延迟脚本，也不碰 `SettingsProvider.apk` 签名，不会与热修进程产生写库时序竞争。

### OTA“已是最新版本”0 流量与保留关于本机标志
- 直接删 `OTA.apk` 会让“关于本机”顶部 ColorOS 17 徽标和版本信息异常，放任官方 `com.oplus.ota` 后台又会联网轮询/下载包。
- **做法**：用 `payload-dumper-go` 从供体 `system_ext.img` 原样恢复 `com.oplus.ota` 与原厂签名的 OTA 组件，恢复“关于本机”徽标与 OTA 页面；然后在 `/system_ext/etc/sysconfig/op46b1_component_overrides.xml` 中通过 `<component-override>` **禁用其全部 5 个 receiver 与 14 个后台 service**（同时保留 XML 原有内容）。这样 OTA 界面静态显示“已是最新版本”、后台零网络轮询零下载流量。同理禁用 `com.oplus.engineermode` 的 `EngineerModeOrderReceiver` 减少工程模式广播空转（注意 `<component-override>` 语法结构必须完整闭合再追加新块）。
- `org.codeaurora.ims` 崩溃循环（M6 前）：因 IMS 扩展 jar 与 so 不同源导致 `JNI_ERR`，换用 Avium17 同源 `libimsmedia_jni.so` 后 `org.codeaurora.ims` 与 `com.android.phone` 实现零崩溃、`isImsRegistered=true`。
- **jar/dex 移植坑（`ims-ext-common.jar` 等）**：高版本 d8 默认生成新版 dex 格式，且重打包 jar 后 `classes.dex` 被重新 deflate 压缩或未做 4 字节对齐，ART 加载时报 `dex 040` 版本兼容/映射异常。铁律：用支持输出 **`dex 040`** 的编译参数构建，jar 内 `classes.dex` 必须 **`ZIP_STORED`（不压缩存储）**，并在最后执行 **`zipalign -f 4`**（对齐必须在压缩决策之后，压缩过的 dex 对齐无意义）。

### 历史典型坑速查
- **Duplicate permission `READ_LOGS`（M5.1）**：`prune_xml_blocks()` 删功能块时留下孤儿 `<permission>` 节点，与别的 XML 重复定义导致 PMS 抛 `IllegalStateException`。修复清理函数并新增第 6 道门禁 `check_perm_defs_gate.py` 全量扫 `privapp-permissions` XML（222 文件 / 35 唯一定义 / 0 孤儿 / 0 重复）。
- **`PhoneManager` 双崩溃**：不要重签官方手机管家，原样恢复官方 OPPO 签名 APK，删除触发异常的 `super_computing_config.json` 并补齐其依赖的 22 个 `.so` 库（正确 `system_file` / 对应标签），用 RRO + 开机 `pm enable` 修复桌面图标别名。
- **`QCNEJ` 200ms 崩溃循环**：直接移除多余的 `CneApp` 云侧组件，避免网络连接管理冲突；插 SIM 卡开数据的 CNE/IMS 路由早期硬死锁历史与内核 netfilter CFI 及 IMS/CNE 用户态兼容性有关，未靠盲改路由参数硬压。
- **`ims.apk` HIDL `@1.6` 与 binder**：恢复对应 HIDL 1.6 服务声明并通过 VINTF 门禁（`checkvintf` 必须 `COMPATIBLE`）；从矩阵移除不存在的 AIDL `ILocAidlGnss` 止住 vendor_locservice 每秒刷屏。
- **USB 调试开关亮但 adb 连不上**：`sys.usb.configfs=1` 与 `2` 在 vendor 与 system 间冲突，必须在 rc 与 build.prop 层统一 `persist.sys.usb.config`（测试期 `mtp,adb`，发布正式版收敛为 `mtp`）。

---

## 5. 屏下指纹 FOD：亮斑怎么修好的，为什么录入还是 1010（未闭环复盘）
### 问题分层
指纹问题实际是**三个独立层叠在一起**，之前混在一起调非常绕：
1. **服务层**：双清后 `/data/misc/op46b1_port/fod_state` 能写入，但负责监听并驱动亮斑与开关的后台 `FodOverlayMain` 未启动/崩溃，导致亮斑窗口和设置项都没生效。
2. **显示层（亮斑）**：早期方案用普通悬浮 View/假写 `/sys/kernel/oplus_display/hbm` 节点的方式，窗口层级和 HBM 状态不对；`halshims.jar` v1 还会额外写 `oplus_display/hbm=1` 导致亮斑逻辑被干扰。
3. **TA/采集层（录入）**：亮斑修好以后，真正按压指纹仍然录入失败。

### 亮斑的有效修法（已验证，M7.1 合入 v2）
- 修改 `halshims.jar` 让 `FodOverlayMain` 走 **`SurfaceControl` 直绘 196×196 亮斑层**（而非传统 WindowManager 悬浮视图），配合正确的 FOD HBM 状态（`fod_state=1` 显示、`fod_state=0` 干净隐藏）；
- 在 v2 定稿中**去掉了多余的 `oplus_display/hbm=1` 强行写入**，避免假 HBM 路径误导指纹 HAL；
- 实机拍照与像素对比验证：录入页与锁屏按压时底部绿色圆环亮斑清晰可见，停止按压/关闭会话后干净隐藏，无残影。写入 `.rc` 的 `fod_state` 权限 `0666` 后加 `restorecon`，并在 `file_contexts` 将 `/data/misc/op46b1_port(/.*)?` 标为 `op46b1_port_data_file`，使 Enforcing 下也能读写。

### 录入依然失败的精确证据链（Goodix TA `1010`）
- 最新 `halshims`（无假 HBM 写入）挂载后，用户在录入页连续按手指，30 秒实时日志显示：
  - 流程能走到采集 `captureImage`（TA cmd `1002`）→ 录入 `enrollImage`（TA cmd `44`）；
  - 但 TA 两次都返回 **`1010 GF_ERROR_PREPROCESS_FAILED`**（前处理失败）；
  - 随后框架回调 `onError(2,2)` / `onError(8,1008)`，`AcquisitionClient: onErrorInternal code: 2, finish: true` 直接终止本次录入，所以**进度条纹丝不动**。
- 伴随线索：真实 FOD 会话期间 `wrong netlink value=7` 仍出现（某轮测试 118 次）。
- **深度研判（非定论，留作后续线索）**：`1010 PREPROCESS_FAILED` 是 Goodix 指纹算法/可信应用对采到的原始光学图像或按压参数做前处理校验时报出的错误，说明帧数据已经回到了 TA，问题不在 Android 亮斑 View 本身。最可疑方向有两个：
  1. **按压瞬间屏幕局部亮度/曝光与采样时序未真正对齐**：去掉假 `hbm` 写入后，虽然 UI 亮斑可见，但底层指纹所需的物理局部背光/HBM 强度或触发窗口（依赖 DSI panel 真实 HBM 节点与内核 `UI_READY`/指纹 bridge 的精确状态切换）没有进入 TA 期望的工作点，采到的是“亮斑看着亮、但传感器照明能量或曝光窗口不对”的弱/畸变图像；`wrong netlink value=7` 提示按压事件经 netlink 上报给内核显示模块时的状态码并不完全匹配驱动预期值。
  2. **TA 前处理校准/参数或按压姿态校验**：非原厂完整指纹服务链下，按压面积、贴合时间或 TA 标定参数与光强阈值不匹配，直接在前处理阶段拒绝出特征模板（连算法比对都没进，所以报前处理错而非匹配失败）。
- **结论**：指纹录入在 M7.1 **诚实标记为未闭环**；亮斑显示本身是通的，若未来继续修，应抓 TA 返回 1010 前后的 HBM 实际背光寄存器/节点值、DSI `fingerprint_hbm` 切换日志与采集帧均值统计，而不是继续改 Surface 窗口颜色或大小。

---

## 6. VoLTE 接通无声：ACDB `0x1327F` 缺失与 mixer 绕过失败复盘（未闭环）
- **现象**：`isImsRegistered=true`，`CMCC LTE IN_SERVICE`，拨号能进通话状态（如拨 10086 进入 `mCallState=2` OFFHOOK，能接通几秒），但听筒和耳机都没声音，`Voc VSID` 一直停在 `-1` 随后通话自行断开；视频通话不可用。
- **根因链路定位**：日志显示 ADSP 侧 ACDB 音频拓扑缺少对应语音配置 **`0x1327F`**，导致 CVP（Call Voice Processing）命令收到 **`0x13169` NACK**，语音 PD（Peripheral Domain）语音通路没有真正建立起来（而不是 UI 音量或听筒路由问题）。
- **尝试过的绕过方案（已证伪）**：网上常用 `Voice Topology Disable` mixer 控件关闭拓扑控制来绕过缺失 profile。实测在声卡 `-D 1`（`sdm670-mtp-snd-card`）上该控件类型为 `INT` 数组（2 个值，初值 `-1 -1`，显示 `dsrange 0->-1`）。无论写入 `0`、`1`、`0x10F70` 还是 `1 1`，驱动层统一返回 **`Error: invalid value`**（连写 0 都拒），说明该控件的驱动写接口取值范围/入口与常规拓扑开关不同，这条用户态绕过路线不可行。
- **结论**：VoLTE 无声在 M7.1 未闭环，且未把任何无效 mixer 写入放进正式包。未来若要继续修，只能从补齐/对齐 ADSP 可加载的 ACDB voice profile（让 `0x1327F` 有合法拓扑定义）或核对底层 ADM/ASM 拓扑 ID 映射入手，属于高风险底层音频校准区。由于通话语音底层未闭环，早期实测也出现过拨号/短信业务层面的异常，这两类基带/IMS 用户态问题本次一并冻结保留现状。

---

## 7. SELinux：从 Permissive 到 Enforcing 的全部细节
### CIL 编译的三个关键教训
1. **`secilc` 的 `-N` 是关闭 neverallow 检查**：很多旧门禁脚本里带 `-N` 是为了“编译别报错”，但这等于跳过了 Android 最核心的安全红线检查。M7.1 门禁严格去掉 `-N`，跑 `secilc -m -c 31 -M true`（`-M true` 允许模块宏展开规则）。
2. **必须带 `mapping/<PLAT_POLICY_VERS>.cil`（如 `mapping/202604.cil`）**：
   - 踩过的最大暗坑：给 `priv_app_36` / `untrusted_app_27` / `hal_...` 等加 `*_202604` 版本化属性的规则后，真机测试发现规则“加了等于没加”！
   - 原因是平台 CIL 的类型定义放在版本化命名空间，映射文件 `mapping/202604.cil` 里才有 `(typeattributeset untrusted_app_27_202604 (untrusted_app_27))` 以及随后的 `expandtypeattribute`；漏传 mapping 文件时这些属性集展开为**空集**，规则合法编译但匹配不到任何真实域。
   - 输入顺序：平台 `plat_sepolicy.cil` + `mapping/202604.cil` + `system_ext_sepolicy.cil` + 其 mapping + `product_sepolicy.cil` + 其 mapping + vendor 侧 `plat_pub_versioned.cil` + `vendor_sepolicy.cil` + `odm_sepolicy.cil`，输出 `policyvers=31`（对齐真机 `/sys/fs/selinux/policyvers`）。补齐 mapping 后严格编译 `EXIT=0`，生成策略约 1.13 MB。
3. **neverallow 约束下的规则写法**：
   - `/dev/ion` 访问必须在 `file_contexts` 中把设备节点正确标为 **`ion_device`**（加入 `vendor_file_contexts` 并核对与 `plat_file_contexts` 无冲突条目），不要图省事给 `device:chr_file` 泛型 chr_file 放行（必撞 neverallow）；
   - `rild ↔ org.codeaurora.ims` binder、`audioserver → op46b1_port`、`system_server` 读 `battery_supply` (`current_now`)、`MotorFallGuard → hal_oplus_motor_default` 等 AVC 按最小 `*_202604` 属性定向补齐后，Enforcing 实测相关拒绝降为 0；但涉及 `default_android_service` 的 `service_manager find`（如 `IDmtpService`、`IPerf`）因系统 neverallow 禁止第三方域 find，**宁可保留拒绝也不强绕 neverallow**（属非致命噪声，可 `dontaudit` 或留观）。
   - 正式包 CIL **严禁残留 `su` 规则**（测试期为了从 shell 退回曾用 `typepermissive` / `su` 域临时放行，进正式包全部剔除）；正式包完全不写 `typepermissive`。

### 真机活加载策略的坑（真实翻车记录）
- 活加载前先看机内 `/sys/fs/selinux/policyvers`（31）对齐 `secilc -c` 版本；
- **不能 `cat policy.bin > /sys/fs/selinux/load`**！sysfs 安全策略接口要求单次整写，分块/多次写必报 `EINVAL` 或半截写入。正确方式用机内 `/system/bin/load_policy <policy.bin>`（内部单次 write 整文件），且**必须严格检查返回码 `RC=0`** 才允许执行 `setenforce 1`；
- 不要用写回 `/sys/fs/selinux/policy` 导出的二进制 blob 方式回退（导出格式不能直接 load），回退原版应 `load_policy /odm/etc/selinux/precompiled_sepolicy`；
- **后台定时回退陷阱**：曾设计“后台 shell 睡 120 秒后自动 `setenforce 0` 兜底”，但中途执行了 `adb unroot`，`adbd` 重启以普通 `shell` 身份运行并连带杀掉了原有 shell 进程树，导致定时器提前死亡，手机停在了 Enforcing。最后通过正常 `adb reboot`（重启还原测试策略）恢复 Permissive。教训：**需要防锁死的保险定时器不要依赖会被 `adb unroot` 杀掉的会话子进程**（应独立 `setsid` 守护、写日志，或放在不会重启 adbd 的测试流程里，测试顺序也先测功能后切 `adb unroot`）；
- 开机预编译策略机制：`odm` 里 `precompiled_sepolicy` 附带 `precompiled_sepolicy.*.sha256` 哈希。只要 `system_ext_sepolicy.cil` 内容变了，现有 sha256 文件就不再匹配，init 在开机加载阶段会自动跳过预编译文件、调用机内 `/system/bin/secilc` 从当前 CIL 现场编译加载（前提是机内 secilc 可用且你的 CIL 在机内编译也能过——务必先用同版本/同参数验证）。因此 M7.1 无需手工硬替换 `precompiled_sepolicy`；
- M7.1 正式版把 `exec /system/bin/setenforce 1` 放在 `init.op46b1_port.rc` 的 `sys.boot_completed=1` 末尾：**进桌面后再切 Enforcing**，避免开机动画/挂载/keymaster 早期时序被拦截导致卡第一屏。同时正式版默认 `ro.adb.secure=1`、`ro.debuggable=0`、USB 默认 `mtp`，刷入后如需 ADB 要在开发者选项手动开启，刷机前务必留好可回退镜像。

---

## 8. EROFS、门禁与打包发布踩坑清单
1. **EROFS xattr 是生命线**：所有替换/新增文件权限 `0644 root:root`（可执行文件除外）且必须带 `security.selinux`。修改文本时最稳是**同 inode 原地覆写**后显式恢复 `chown/chmod/setxattr`，或直接先备份 `.ctx`；新建文件（例如新增的 SettingsProvider XML）没有历史 inode，必须手动 `setfattr` 写标签，否则开机访问被 SELinux 拒。
2. **Python 遍历查 xattr 的符号链接陷阱**：`os.walk` 遇到 `/d`、`/bin`、`/etc`、`/init` 这类根目录软链接时，如果直接 `os.getxattr(path, ...)`（默认 `follow_symlinks=True`），会顺着链接解到只读 loop 挂载内**根本不存在的绝对路径**，误报 `MISSING 156`。正确做法：`os.path.islink(p)` 单独识别并用 `os.getxattr(..., follow_symlinks=False)` 查软链接自身标签；M7.1 最终实测普通文件/目录 **17,528 个 `MISSING=0`**，721 个软链接自身 xattr 缺失也是 **0**。
3. **6 道硬门禁清单（缺一不可）**：
   - `fsck.erofs`（avium 1.7.1 + host 版本 + 额外 1.9.4 交叉验证）；
   - xattr 检查 `MISSING=0`（非软链接全量）；
   - `secilc -m -c 31 -M true`（**无 `-N`**，含 `mapping/202604.cil`）；
   - `property_info_checker`（RC=0）；
   - `checkvintf --check-compat` 指定真实 `--kernel "5.10.225:<.config 路径>"`（注意 `checkvintf` 要求 apex 目录映射存在，准备一个空的临时映射目录传 `--dirmap /apex:...` 防止找 apex 列表路径报错，输出末行必须为 `COMPATIBLE`）；
   - `check_perm_defs_gate.py` 权限定义唯一性检查。
   - 同时复核镜像分区物理尺寸上限（例如 system 不超物理分区容量）以及 `boot.img` / `vbmeta.img` 固定哈希不被覆盖、包内无 `service.sh`/`early.sh`。
4. **sparse 与 7z 分卷**：`system.img` 用 `img2simg` 转成 Android sparse（约 4.60 GB → 4,600,051,368 B），再连同 `vendor_v6.img`、`odm_v6.img`、`boot.img`、`vbmeta.img`、`recovery.img`、bat、README 用 `7z -t7z -mx=3 -v1400m` 打成 3 卷（每卷约 1.468 GB，低于 GitHub Release 单文件 2 GB 上限），内层放 6 个镜像的 `SHA256SUMS.txt`，外层对 3 卷另算 `SHA256SUMS.txt` 并跑 `7z t`（必须 `Everything is Ok`）。
5. **Windows `一键刷机.bat` 的编码与解析三连坑**：
   - **`->` 吞字 Bug**：在 `cmd.exe` 的 GBK 代码页与管道/特殊字符解析下，echo 文本里的 ASCII `->`（`>` 是重定向符！）即使组合出现也可能被解释为重定向或吃掉后续字符，表现为刷机步骤说明“第 2 步”被吞掉。解法：echo 中所有 `->` 换成全角中文 **`→`**；
   - **半角括号 `()` 撑爆 `if (...)` 块**：bat 在 `if (...) ( ... echo ... )` 括号块内部出现未转义的半角 `(` 或 `)`，CMD 解析器会提前闭合括号导致语法错误或命令截断。解法：**括号块内 echo 文本一律用全角中文括号 `（）`**（连接变量如 `for %%F` 语法括号保留半角）；同时自检不能只看关键字，要逐行检查以 `echo` 开头的行不含半角括号与 `->`；
   - **编码与 BOM**：必须严格以 **`GBK`（`cp936`）+ `CRLF`（`\r\n`）** 保存且**零 UTF-8 BOM**（有 BOM 会导致 bat 首行标签/命令报错），并用 `iconv -f GBK -t UTF-8` 独立验证可解码、检查总字节数与 CRCRLF；零 `fastboot -w`（防误清用户数据/基带校准相关分区风险）与零 `fastboot reboot recovery`（曾在 M5.1 触发恢复模式卡循环）；
   - **`Fetching super FAILED` 提示纠偏**：OP46B1 没有 `super` 分区，fastbootd/刷写工具输出 `Fetching super FAILED` 是固定固件提示的正常误报，脚本里明确提示用户“属非动态分区正常提示，无需理会”，**绝不能写成“正在处理 super 分区镜像”**误导用户。

---

## 9. 云端构建机与 Git 归档经验
- 构建机（Azure Ubuntu）重启后，云厂商自带的 64G 临时盘（`/dev/sdb1`，根目录有 `DATALOSS_WARNING_README.txt`）会挂到 `/mnt`。如果数据盘（`/dev/sdc`）先挂在 `/mnt/build`、临时盘后挂到父目录 `/mnt`，会出现**内核 `findmnt` 显示 `/mnt/build` 已挂载 `/dev/sdc`，但普通路径访问 `/mnt/build` 报 `No such file or directory`** 的诡异遮挡现象。
- 解法（不格式化、不丢数据）：先卸载父挂载遮挡 `sudo umount /mnt`，`/dev/sdc` 原有的子挂载路径就会立刻暴露出来；之后按 UUID 确认 `findmnt -T /mnt/build` 指向正确数据盘。**看到 `DATALOSS_WARNING_README.txt` 或找不到目录时千万别去格式化分区**。
- 用 `gh` CLI 在无头服务器做浏览器设备码登录：后台运行 `gh auth login --hostname github.com --git-protocol https --web`，从日志读出一次性设备码交给用户在浏览器输入即可；执行 `git push` / `gh release upload` 的进程身份必须与持有 `~/.config/gh/hosts.yml` 的用户一致，否则报 `gh auth login` 未登录（本次就踩过 root 与 azureuser 混跑导致 token 找不到的坑）。
- 公开仓库与私有凭证库严格隔离：公开库先用白名单把脚本/文档复制到全新空 git 目录（不带历史），全量扫文件名（`.pem`/`.pk8`/`.key`/`.jks`/`<REDACTED_ENV_FILE>`）和内容正则（私钥块、GitHub token、密码赋值、内网/公网 IP、用户名路径、UUID、密钥文件名）确认 0 命中后再 push；私有库创建后必须先 `gh repo view --json isPrivate` 确认 `isPrivate: true` 才允许任何 push 和 Release 上传。大镜像与 >100 MB 的归档一律走 Release 附件，不进 Git 对象库。
