# OPPO Reno (OP46B1 / PCAM00, SDM710, 6GB, CAF 4.19.325) ColorOS 17 (17.0.2.300) V6-M3-RC Master Execution Plan

生成时间：2026-12-29
构建机：`azureuser@<BUILD_HOST_IP>`（`/mnt/build/cos17_prep/v6`，数据盘 `/dev/sdc` UUID `<BUILD_DISK_UUID>`，当前剩余 50 GB）
交付目标：`V6-M3-RC`（保留调试 ADB `ro.adb.secure=0`、`ro.debuggable=1`，同步核验 `v6/switch_to_v6_final.sh`）

---

## 0. 不可触碰的铁律红线 & 已落盘保护项

### 0.1 铁律红线
1. **`vendor.usb.use_gadget_hal=1` 严禁改动**（`ven_root/build.prop`）。
2. **`debug.hwui.renderer=skiavk` 严禁切回 OpenGL**；严禁 `ro.config.low_ram=true`。
3. **严禁删除核心保留组件**：`Athena.apk`、`MCS.apk`（必须恢复）、`CarrierConfig`、`ims`、`Stk`、`DisplayCutoutEmulationWaterfallOverlay`、`FindMyPhone`、`OplusBootReg`、`SafeCenter`、`SecurityGuard`、`NetworkAssistSys_plugin_*`、`OTA`、`OpenCapabilityService`、`SoterService`、`FidoAsm`、`UAFClient`。
4. **动画与模糊铁律**：锁定 `persist.sys.oplus.anim_level=3`、`debug.systemui.gaussblur_level=3`、`ro.surface_flinger.supports_background_blur=0`、`disable_window_blurs=1`、`animationBlurrySwitch=0`；**彻底删除**豆包引入的 `anim_level=4` 与 `com.android.launcher.light_animator`。
5. **内核编译铁律**：严格沿用 B0 已验证 `avium17` 链路（`CLANG_TRIPLE=aarch64-linux-gnu-`、`LLVM=1 LLVM_IAS=1`、`CROSS_COMPILE_ARM32/COMPAT`、保留 `.git` 与 `KernelSU/.git`、3 字节 `init_uts_ns` 补丁、`vmlinux` ~683 MB、`image_size=0x3d2d000`）。严禁 `aarch64-linux-android-`。
6. **磁盘与安全红线**：严禁修改 `/mnt/build/avium17`；全程保持 `/mnt/build` 剩余 ≥ 15 GB。

### 0.2 已提前落盘且严禁覆盖的改动（来自 `v6/ag_m3_display/`）
- `sys_root/system/etc/init/hw/init.rc:2250-2256`：已改为纯 `class_start charger`（备份在 `ag_m3_display/backup/`），**勿覆盖**。
- `sys_root/system/etc/init/a2lrootfs.rc:154`：已注释 `#start set_timezone`（省去 ~56.8s 开机后台空等，备份在 `ag_m3_display/backup/`），**勿覆盖**。
- `v6/ag_m3_display/Op46b1DisplayRRO.apk`（及源码 `ag_m3_display/rro/`）：已用 `<BUILD_KEYS_DIR>/release-keys/releasekey.{pk8,<REDACTED_KEY_FILE>}` 签名；后续只需在其 `rro/res/values/config.xml` 中追加 `<bool name="config_useDevInputEventForAudioJack">true</bool>` 后重编签并部署到 `sys_root/my_product/overlay/`（xattr `u:object_r:vendor_overlay_file:s0`）。

---

## 1. 模块 1：四方参考审计 + 流畅加油包 + 彻底重写豆包调度

### 1.1 四方参考结论摘要
- **① 一加 13 (`PJZ110`, ColorOS 17.0.2.300)**：`my_stock/etc/extension/sys_osense_{appmng,memory}_decisionmaker_config.xml` 已内置完整 `<mem total="6">` 规则（保留）；发现 `my_stock/build.prop:21-22` 强制钉死 `dalvik.vm.madvise.{vdex,odex}file.size=104857600`（100MB/应用），必须在 `my_product/build.prop` 覆写回 `0`。
- **② OPPO A 系列 6GB (`PKV110` ColorOS 15 + A6/A6s Pro/A7 Ultra 流畅加油包)**：采纳 6GB LMKD（`psi_partial=70`, `psi_complete=150`, `swap_free_low=20`, `limit_killing_array_kb=2097152,1572864,1468006,665600`, `lmkd_super_critical_threshold_6g=600`）、ART madvise=0、`sys.hans.dex2oatfz.enable=true`、`oplus.dex.tempcontrol=true`、`persist.sys.oplus.f2fstune=1`、`mini_program_speedup`、`multiapp_max_open_number_limited`；**坚决剔除** `anim_level=4`、`light_animator`、`gaussblur_level=4`。
- **③ 一加 Ace 3V (`PJF110`)**：官方下载链接 token 已过期（2306），不阻塞，ColorOS 17 统一高通 OSense 6GB 表已完备。
- **④ OPPO Reno 1 官方 `F.56`**：确认 `audio-app=1-2`、`camera-daemon=0-3`；确认 SDM710 真实频点（Silver 300M–1708.8MHz，Gold 300M–2208MHz，Adreno 616 180M–504MHz）；揭露现行 `ven_root/etc/powerhint.json` 是 Pixel 3a 残留（空闲锁 GPU 355MHz、每次触摸锁 GPU 504MHz+rail+clk、`LAUNCH` 锁全核 9999999 持续 5000ms）。
- **4.19 内核实证**：`ufshcd.c:10970` 写死 `host->use_blk_mq = false`，故 `mq-deadline` 必然 `EINVAL`，必须用 `deadline`；`init.qcom.post_boot.sh` 此前抢先设置了 3GB `lz4` ZRAM 与 `watermark_scale_factor=1`。

### 1.2 精确改动清单
1. **`sys_root/my_product/build.prop`**：
   - `persist.sys.oplus.anim_level=3`（L75、L245 全部改 3）
   - `debug.systemui.gaussblur_level=3`（L273，告别 B 级破损）、`ro.oplus.gaussianlevel=3`、`ro.launcher.blur.appLaunch=0`、`ro.surface_flinger.supports_background_blur=0`
   - 6GB 流畅加油包：`ro.lmk.psi_partial_stall_ms=70`、`ro.lmk.psi_complete_stall_ms=150`、`ro.lmk.swap_free_low_percentage=20`、`ro.lmk.limit_killing_array_kb=2097152,1572864,1468006,665600`、`persist.sys.oplus.lmkd_super_critical_threshold_6g=600`、`dalvik.vm.madvise.{vdex,odex,art}file.size=0`、`sys.hans.dex2oatfz.enable=true`、`oplus.dex.tempcontrol=true`、`persist.sys.oplus.f2fstune=1`
   - 同步修正 DPI：`ro.sf.lcd_density=480`、`ro.oplus.density.fhd_default=480`（L134/136/208/210，同步检查 `system/build.prop`、`product/etc/build.prop`、`ven_root/build.prop` 一致为 `480`）
   - 补齐我的 OPPO 属性：`ro.oplus.market.name=OPPO Reno`
   - 移除 `ro.oplus.colorx.newvkfw_support=1`（L76）
   - 关闭遥测/调试日志：`persist.sys.assert.panic=false`、`persist.sys.assert.enable=false`、`persist.sys.midas_ostats.restriction=1`、`persist.sys.midasd.enable=0`、`persist.sys.ostats_pullerd.enable=0`、`persist.sys.ostats_tpd.enable=0`、`persist.sys.oplus_trace=0`、`persist.traced.enable=0`、`ro.oplus.cvt.manager=0`、`sys.hans.enable=true`、`persist.sys.hans.appcard.enable=false`、`persist.sys.cached_apps_freezer=enabled`
2. **`sys_root/my_product/etc/extension/com.oplus.app-features.xml`**：
   - **删除** `<app_feature name="com.android.launcher.light_animator"/>`
   - **删除** `<app_feature name="com.oplus.wallpapers.LIGHT_WEIGHT_OS_FUNC"/>` 与 `<app_feature name="com.android.wallpaper.livepicker.LIGHT_WEIGHT_OS_FUNC"/>`（防止干扰壁纸渲染，见模块 5.1）
   - 补齐 6GB 档：`com.android.launcher.recent_lock_limit_num` → `String:6|6-8|10-16|15-24|20`；`oplus.memory.snapshot_scale` → `String:6-0.5|8-0.6|12-0.7|16-0.7|24-0.7`
   - 新增 `<app_feature name="com.oplus.packageinstaller.skip_appdetail" args="boolean:true"/>`（模块 2.5）
3. **`sys_root/my_product/etc/extension/com.oplus.oplus-feature.xml`**：
   - 新增 `oplus.software.performance.mini_program_speedup`、`oplus.software.multiapp_max_open_number_limited`
   - 移除 4 条无用 RUS/diag：`nr_nrca_rus_control`、`nr_bwp_rus_control`、`logkit.ocloud.support`、`vendor_diag`
4. **重写 `sys_root/product/etc/init/zz_op46b1_tune.rc`** + 同步更新 `ven_root/bin/init.qcom.post_boot.sh`（L30 `wsf=30`、L36 `4294967296`、L41 `zstd`）：
   - `on property:sys.boot_completed=1 && property:vendor.post_boot.parsed=1 && property:vendor.powerhal.init=1` 统一写入：
     - cpuset：`background/system-background/restricted/h-background=0-5`、`l-background=0-3`、`foreground/foreground_window/top-app/sf/display=0-7`、`audio-app=1-2`、`camera-daemon=0-3` (`mems=0`)
     - WALT & schedutil：`upmigrate=85`、`downmigrate=70`、`group_up=110`、`group_down=90`、`rotate_big_tasks=1`；Silver `min=300000, up=500, down=10000, hispeed=1209600@85`；Gold `min=300000, up=500, down=5000, hispeed=1363200@85`
     - schedtune：`top-app boost=5 prefer_idle=1`、`foreground boost=0 prefer_idle=1`、`background boost=0 prefer_idle=0`
     - cpu_boost：`input_boost_ms=40`、`sched_boost_on_input=0`、`input_boost_freq="0:998400 ... 5:998400 6:1132800 7:1132800"`
     - Adreno 616：`governor=msm-adreno-tz`、`min_freq=180000000`、`idle_timer=64`、`throttling=1`
     - UFS 2.1：`sda`/`sde` `scheduler=deadline`、`read_ahead_kb=128`、`nr_requests=128`、`rq_affinity=2`、`iostats=0`、`add_random=0`；`dm-0..2 read_ahead_kb=128`
     - VM：`swappiness=100`、`watermark_boost_factor=0`、`watermark_scale_factor=30`、`vfs_cache_pressure=100`、`page-cluster=0`、`dirty_background_ratio=5`、`dirty_ratio=15`、`dirty_expire/writeback_centisecs=200`
5. **重构 `ven_root/etc/powerhint.json`**：
   - 空闲底频：Little `300000`、Big `300000`、GPU `180000000`、`GPUIdleTimer=64`、`TASchedtuneBoost=5`、`ForegroundCpuset=0-7`
   - `INTERACTION`：Little `998400`、Big `1132800`、GPU `267000000`、`TASchedtuneBoost=15`、`CPUBWMinFreq=2086`，移除 `GPUForceClkOn`/`GPUForceRailOn`/`L3*`/`GPUBusMinFreq`/`SchedBoost`
   - `LAUNCH`：时长 `5000 -> 2000`，Little `1516800`、Big `1747200`、GPU `355000000`、`TASchedtuneBoost=25`，移除 `GPUForceClkOn/RailOn`
   - `EXPENSIVE_RENDERING`：GPU min `355000000`（max 保持 `504000000`）；`CAMERA_LAUNCH/SHOT`：Little `1516800`、Big `1747200`

---

## 2. 模块 2：针对国内使用环境的 8 项深度优化

1. **强力压制国产毒瘤 APP（保留 `Athena.apk`）**：
   - 从 `my_region/etc/battery/sys_deviceidle_whitelist.xml` 与 `system_ext/oplus/sys_deviceidle_whitelist.xml` 移除 `com.xunmeng.pinduoduo`、`com.sina.weibo` 及已删/广告包（保留 `com.heytap.mcs`、微信、QQ、支付宝、钉钉、企微）。
   - 从 `system_ext/oplus/startup_manager.xml:892` 与 `my_region/etc/startup/safe_boot_whitelist.xml:84,109` 移除拼多多/淘宝关联唤醒白名单。
   - 收紧 `my_stock/etc/extension/sys_osense_feature_common_config.xml`：移出 `pinduoduo:titan`/`taobao:channel`/`aweme`、关闭 `POLICY_PRELOAD`/`nextAppModeSwitch`、`cpuLimitKillConfig memThreshold="6"`、关 `DCSLog`/`zipTrigger`。
   - `feature_custom.cache.config.xml` 6GB 缓存进程 `48 -> 28`；`com.oplus.battery.autostart_limit_num` 加 `6|5` 档；`my_stock/build.prop` 关 `ro.oplus.preload.miniprogram=false`。
   - `service.sh` 开启 `cached_apps_freezer=enabled`、`use_freezer=true`、`freeze_debounce_timeout=10000`。
2. **恢复统一推送 OPush / MCS（重大缺陷修复）**：
   - `stage6_v6_apply.py:773` 曾误删 `MCS.apk`！从 `/mnt/build/cos17_prep/work/images/my_stock.img`（或 `work/unpacked/my_stock/my_stock/app/MCS/MCS.apk`）**原样无重签**恢复 `sys_root/my_stock/app/MCS/MCS.apk`（`sharedUserId="android.uid.system"`，严禁重签）。
   - 新建 `sys_root/system_ext/etc/sysconfig/op46b1-mcs-whitelist.xml` 加入 `allow-in-power-save` 与 `allow-in-data-usage-save`。
3. **修复 OPPO 原厂框架接口完整度**：
   - 修复 `sys_root/system_ext/etc/permissions/vendor-oplus-hardware-cryptoeng.xml` 双 `<permissions>` 根标签损坏，合并为单根标签使 AIDL `cryptoeng` jar 正常加载。
   - 删除 `oplus-subsystem-service.xml` 中不存在的 `oplus-subsystem-test.jar` 声明；删除 3 个悬空 `<library>` XML（`com.wapi.wapicertstore.xml`、`lpa.xml`、`vendor.qti.hardware.data.connectionaidl-V1-java.xml`）。
4. **彻底防错误云控（RUS / ROMUpdate / SAU）**：
   - 保持 `RomUpdate`、`Cota`、`SAUHelper`、`SystemAppUpdateService` 删除（不影响 MCS）。
   - `my_stock/etc/extension/com.oplus.app-features.xml` 将所有 RUS/SAU/OPEX/OTA URL 指向 `https://127.0.0.1/`，关静默更新与招募入口，`com.oplus.ota.brand=oppo`。
   - 保留 `OTA.apk`（关于本机卡片依赖），但从 Doze/自启白名单移除并在 `service.sh` 限制后台运行；`early.sh` 一次性清理 `/data/oplus/os/config/` 残留供体配置；`/system/etc/hosts` 屏蔽全部 RUS/SAU/OTA/OPEX 域名。
5. **去安装器云端审查 + 防商店覆盖定制系统应用**：
   - 删除 `my_stock/priv-app/KeKeAppDetail`（17MB 含秒针广告+云审）与 `my_stock/priv-app/OplusThirdKit`（8MB）。
   - 保留原生纯净 `OppoPackageInstaller`（兼容应用分身），加 `com.oplus.packageinstaller.skip_appdetail=true`；`service.sh` 设 `oplus_customize_apk_prescan_switch=0`、`upload_apk_enable=0`、`settings_install_authentication=0` 并禁用 `PhoneManager/RemoteVirusService`；`/system/etc/hosts` 屏蔽 `api.open.oppomobile.com` 彻底封堵白名单来源自动回开开关的陷阱。
   - 商店防覆盖：直接删除 `my_stock/priv-app/KeKeMarket`（89.86 MB，零广告零覆盖，用户可按需用酷安/Obtainium）；已重签 APK 自带 `releasekey` 签名隔离。
6. **消灭高频后台报错 + 加快开机速度**：
   - 清理失效 init：`rusWifiBootCheck`、`vendor-sensor-sh`、`set_base_state.sh` 阻塞 exec、`perfservice.rc` 的 `swapon_all fstab.default`、`netmgrd.rc` 不存在的 `5.4-gki` & `rmnet_{ctl,core,offload}` modprobe、`criticallog`/`wifidriverlog_*`、`onbootlog`/`readdump`/`phoenix_log_manager`/`shutdown_log_back`。
   - 禁用无消费者遥测守护进程：`oplus_gaia`、`self_init_theia.rc`、`self_init_kevent.rc`、`bsp_kevent`、`midasd`/`ostatsd`/`oplus_trace`/`opluscvt`、`QCC`。
   - **修复 `wpa_supplicant -dd` 高 CPU（19.3%）**：编辑 `ven_root/etc/init/android.hardware.wifi.supplicant-service.rc`，去掉 `-dd` 调试参数（改为 `-O/data/vendor/wifi/wpa/sockets`）。
   - 已保留 `a2lrootfs.rc:154` 注释 `#start set_timezone`（省 ~57s）。
7. **加速国内定位（重大缺陷修复）**：
   - 重打包 `odm_v6.img` 更新 `/etc/gps.conf`（`XTRA_VERSION_CHECK=2`、`XTRA_SERVER_1..3=xtrapath*.izatcloud.net/xtra3grc.bin`、`NTP_SERVER=ntp.aliyun.com`、`CAPABILITIES=0x37`、`SUPL_VER=0x20000`、`SUPL_HOST=supl.qxwz.com`、`SUPL_PORT=7275`、`SUPL_MODE=1`、`LPP_PROFILE=3`、`A_GLONASS_POS_PROTOCOL_SELECT=0xF`、`PROXY_APP_PACKAGE_NAME=com.oplus.locationproxy`）与 `/etc/izat.conf`（`OSNLP_PACKAGE=com.oplus.location`、`REGION_OSNLP_PACKAGE=com.oplus.location`、`NLP_MODE=3`）。
   - 在 `Op46b1FrameworkOverlay.apk` 中加入 `arrays.xml` 覆写 `config_ntpServers`（阿里云/国家授时中心/腾讯/cn.pool.ntp.org）并在 `service.sh` 设 `ntp_server=ntp.aliyun.com`。
   - 保持 `loc_launcher` 正常或确认 GNSS XTRA 依赖不受阻断。
8. **极致精简 + 零广告**：
   - 删除 Tier A1 安全清单（~113 MB：`RegService`、`KeKeAppDetail`、`OplusThirdKit`、`QCC`、`OplusQualityProtect`、`Colorx`、`TTSAccessibilityEngine`、`ViewTalk`、`SceneMode`、`LockAssistant`、`CallServiceKit`、`RemoteGuardService`、`Ether`、`Traceur`、`CrossDeviceServiceBroker`、`AppSearchAiSealConfig`、`xrcbservice`、`xrvdservice`）+ `KeKeMarket`（89.86 MB）+ `KeKeThemeSpace`（58 MB，保留本地 `KeKeOplusThemeStore-CN`）。
   - `service.sh` 写入全套零广告/零遥测开关；部署统一 `/system/etc/hosts`（屏蔽 RUS/广告/安装审查/遥测域名，**放行** MCS 推送、天气数据、OPPO 帐号、XTRA/SUPL/NTP）。

---

## 3. 模块 3：从 AviumUI 移植「热点共享本机 VPN 连接」

- **架构决策**：ColorOS 17 的 `com.android.tethering.apex`（API 37）与 `NetworkStack.apk` 强绑定 `sharedUserId="android.uid.networkstack"` 及 Oplus V3 签名，不可直接替换 APEX/netd。内核已编入全套 `CONFIG_IP_MULTIPLE_TABLES`、`MASQUERADE`、`TCPMSS`、`ip6tables REJECT`、`TUN`、`WIREGUARD`（无 `IP6_NF_NAT`/`NF_TABLES`/`XT_MATCH_TCPMSS`）。
- **零回归原生落地（Option B）**：
  1. 新增事件驱动守护脚本 `/system_ext/op46b1_port/vpnhotspot.sh`（基于 `ip -4 monitor rule link` 零待机 CPU；自动解析 `netd` `pref 21000` 下的任意热点/USB/BT 下游接口与 `13000/24000/27000` VPN 路由表；插入隔离 `pref 20500` 策略路由与 `op46b1_vpn_*` 链；PREROUTING DNAT 转发 53 端口 DNS 进 VPN 解决 Clash Fake-IP；双向 TCP MSS clamp；关闭 `tether_offload_disabled=1` + `override_tether_enable_bpf_offload=false` + `tc filter del ingress` 防止硬件/BPF 分流旁路；IPv6 `REJECT icmp6-adm-prohibited` 零泄漏）。
  2. 在 `system_ext/etc/init/init.op46b1_port.rc` 注册 `op46b1_vpnhotspot` & `op46b1_vpnhotspot_stop`（复用已有 `u:r:op46b1_port:s0` 域，0 CIL 改动、0 `property_contexts` 改动）。
  3. 编译签名独立轻量快捷开关 APK `/system_ext/priv-app/Op46b1VpnHotspot/Op46b1VpnHotspot.apk`（`TileService`，双语「热点共享VPN / VPN Hotspot」，长按直达 ColorOS 热点设置，双向同步 `persist.sys.op46b1.vpn_hotspot` 与 `Settings.Secure.tethering_allow_vpn_upstreams`，默认关、待机 0 MB RAM）。
  4. 追加 `privapp-permissions-op46b1.xml`（`WRITE_SECURE_SETTINGS`）与 `op46b1-hiddenapi-whitelist.xml`。

---

## 4. 模块 4：专项 A（内核 + 显示 + 硬件底层 + 新增 3.5mm/抖音/H.265）

1. **`download_mode=0` 持久化 + `ramoops` 真正吐栈 + `rmnet_data1` 排查**：
   - **已定因**：`sys_root/system_ext/etc/init/init.oplus.debug.rc:977-978` 监听 `sys.oplus.minidump=on` 写 `download_mode 1`。修复：将 L978 改为 `write /sys/module/msm_poweroff/parameters/download_mode 0`，并在 `my_product/build.prop` / `zz_op46b1_tune.rc` 置 `sys.oplus.minidump=off`。
   - **`ramoops@b7e00000`**：核查确认 `.config` 已开 `CONFIG_PSTORE=y`、`CONFIG_PSTORE_RAM=y`、`CONFIG_PSTORE_CONSOLE=y`、`CONFIG_PSTORE_PMSG=y`，但 `sdm710-OP46B1.dts:135-142` 的 `ramoops@b7e00000` 缺少 `no-map;`（导致与线性映射缓存冲突/`pfn_valid` 异常），且 `msm-poweroff.c` 在 `download_mode=0` 时走冷重启清空 DRAM。内核补丁：① 给 `ramoops@b7e00000` 补 `no-map;` 并核验 `boot` cmdline 或 `ramoops` probe 日志；② 检查 `msm-poweroff.c` panic/warm-reset 路径保留 DRAM；③ 针对 `rmnet_data1` 死机：因 M2 的 `download_mode=0` 未持久化尚无真机栈，本版确保 `ramoops` 必吐栈，同时排查 `ven_root/etc/init/netmgrd.rc` 清理无效 modprobe 并核对 `ipacm`/BPF 交互，若无确凿内核崩溃栈严禁盲改 IPA 驱动（留待真机 ramoops 证据闭环）。
2. **根治 `traced` `vsock://-1:2010` 报错死循环**：
   - **已定因**：4.19 内核无 `vsock_loopback`，报错源头为 `sys_root/product/etc/build.prop:90` 的 `traced.relay_producer_port=vsock://-1:2010`。
   - **精确修复**：直接注释/删除 `sys_root/product/etc/build.prop:90`（同步配 `persist.traced.enable=0`），零内核改动、彻底静音。
3. **关于本机显示 `4.19.325`（全局 `uname -r` 保持 `5.10.225`）**：
   - **已定因**：`kernel/sys.c:1212` 当前仅判断 `strncmp(current->comm, "com.android.set", 15) == 0`。但 Android `Process.setArgV0` 截断取进程名**末尾 15 字符**（`com.android.settings` → `ndroid.settings`），且若由子线程读取，`current->comm` 是线程名而非进程名！
   - **精确修复**：修改 `v6/kernel_work/kernel/kernel/sys.c` `op46b1_uts_is_settings()`，同时检查 `current->comm` 与 `current->group_leader->comm` 是否匹配 `"ndroid.settings"`、`"com.android.set"`、`"oplus.settings"`，重编 M3 内核。
4. **UDFPS 屏下指纹 HBM 点亮**：
   - **已定因**：内核 `sde_crtc.c:4817` / `dsi_panel.c:1063` 中 `fingerprint_hbm` 需配合 SurfaceFlinger 私有 FOD Z-order 才会拉高亮度；而 `hbm` 节点（`/sys/devices/platform/soc/soc:qcom,dsi-display-primary/hbm`，属主 `system:system`）直接驱动面板高亮命令。
   - **精确修复**：更新 `v6/src/halshims/op46b1/hal/PanelFeatureService.java`，在收到 `IDisplayPanelFeature` 指纹高亮开关（按压/抬起）时，同步向 `fingerprint_hbm` 与 `hbm` 节点写入 `1`/`0`（并保留 `onTouchUp` 熄灭保护），用 `build_components_v6.sh` 重编 `halshims.jar` 合入。
5. **Vulkan 蓝黄偏色**：
   - **已定因**：`sys_root/product/etc/build.prop:72` 存在 `ro.vulkan.layers.oem=libVkLayerColorX.so`（唯一命中）。
   - **精确修复**：删除/注释该行，保持 `debug.hwui.renderer=skiavk`。
6. **去除左上角假挖孔 + 修复 DPI + 修复 3.5mm 耳机孔（合并进 `Op46b1DisplayRRO.apk`）**：
   - **假挖孔 & 圆角 & DPI**：在 `ag_m3_display/rro/res/values/config.xml` 已包含 `config_mainBuiltInDisplayCutout=""`、`config_mainBuiltInDisplayCutoutRectApproximation=""`、`rounded_corner_radius=100px`、`status_bar_height=96px`；再补入 `<bool name="config_fillMainBuiltInDisplayCutout">false</bool>`；同时确保 `my_product/build.prop` 等 DPI 统一改回 `480`。
   - **【新增 Bug 1】3.5mm 耳机孔无识别与输出**：
     - **精确根因**：`framework-res.apk` 中 `bool/config_useDevInputEventForAudioJack=false`（一加 13 无 3.5mm 孔），而 `avium17/device/oppo/OP46B1/overlays/FrameworkResOverlayOP46B1/res/values/config.xml:145` 为 `true`；`ven_root/etc/audio_policy_configuration.xml` 有线耳机/耳麦路由已完备且已 bind-mount。
     - **精确修复**：在 `ag_m3_display/rro/res/values/config.xml` 追加 `<bool name="config_useDevInputEventForAudioJack">true</bool>`，用 `aapt2` + `zipalign` + `releasekey` 重编签 `Op46b1DisplayRRO.apk` 并部署到 `sys_root/my_product/overlay/Op46b1DisplayRRO.apk`（xattr `u:object_r:vendor_overlay_file:s0`）。
7. **电池健康 37% 偏差 + 进液/非原装电池弹窗**：
   - **已定因**：真机 `charge_full=2182000` / `charge_full_design=3765000`（真实 58%），但 `ChargerService.java` 中 `getPsyBatteryHmac()` 返回 `0`（未认证标志触发非原装/警示项），且 `BatteryHealthDataPreference` / `batterystats` 读不到 `cycle_count` 导致健康度回退到 min learned 36%–37%，且 `OplusBatteryService` 报 `getChgConfig wrong`。
   - **精确修复**：更新 `v6/src/halshims/op46b1/hal/ChargerService.java`：① `getPsyBatteryHmac()` 返回 `1`（认证通过，消除非原装/异常警示）；② `getBatteryHealth` / `uisoh` 严格按 `charge_full * 100 / charge_full_design`（优先读取 `/sys/class/power_supply/battery/charge_full`，回退 `bms/charge_full`，钳位 `[1, 100]`）返回整数百分比；③ 补齐液体/湿度检测接口返回 `0`（干燥正常），`getChgConfig` 返回安全默认值。重编 `halshims.jar`。
8. **其他实机诊断收口**：
   - `sys_root/system_ext/etc/build.prop:6`：`ro.product.system_ext.model=ossi` → `PCAM00`（修复「我的 OPPO」机型错配）。
   - **【新增 Bug 2】录屏卡顿 + 不能用 H.265**：
     - **精确根因**：`ven_root/etc/` 只有 `<Included>` 根标签的 `media_codecs_c2.xml`、`media_codecs_dolby_audio.xml` 和 `media_codecs_performance_c2.xml`，**完全缺失顶层 `/vendor/etc/media_codecs.xml` 与 `/vendor/etc/media_codecs_performance.xml`**！Android `MediaCodecsXmlParser` 不会直接加载 `media_codecs_c2.xml`，导致 `c2.qti.hevc.encoder`/`c2.qti.avc.encoder` 缺少 XML 能力与性能点声明（连带 `media_codecs_dolby_audio.xml` 也被跳过），`OplusScreenRecorder.isH265EncoderSupport()` 判定失败且录屏退回 CPU 软编 `c2.android.avc.encoder` 引发严重卡顿。
     - **精确修复**：在 `ven_root/etc/` 新建 `media_codecs.xml`（`<MediaCodecs><Include href="media_codecs_c2.xml" /></MediaCodecs>`）与 `media_codecs_performance.xml`（复制/包含 `media_codecs_performance_c2.xml`），xattr `u:object_r:vendor_configs_file:s0`。
   - **【新增 Bug 3】刷抖音偶尔颜色不对**：
     - **精确根因**：除 `product/etc/build.prop:72` 的 `libVkLayerColorX.so` 外，`my_product/etc/permissions/oplus.product.feature_video_unique.xml` 与 `oplus.product.feature_multimedia_unique.xml` 仍声明了 `oplus.software.video.osie_support`、`oplus.software.video.sr_support`、`oplus.video.hdr10_support`、`oplus.video.hdr10plus_support`，`oplus.product.features_gameeco_unique.xml` 声明了 `hdr3.0_enable`，`my_product/build.prop:76` 开了 `ro.oplus.colorx.newvkfw_support=1`，导致抖音对 8-bit SDR 面板下发 HDR/BT.2020/OSIE 色彩管线并偶发偏色。
     - **精确修复**：删除上述 `osie_support`/`sr_support`/`hdr10_support`/`hdr10plus_support`/`hdr3.0_enable` 声明与 `ro.oplus.colorx.newvkfw_support=1`，并移除 `libVkLayerColorX.so`。

---

## 5. 模块 5：专项 B（桌面 + 内存扩展 + 手机管家 + 本土 APP + 4 大特色）

1. **桌面背景黑屏**：
   - **已定因**：`my_product/decouping_wallpaper/default/phone_color_default_theme_maps.xml` 将默认壁纸映射为 `<DefaultWallpaper>NA</DefaultWallpaper>` + `<DefaultWallpaperComponent>com.android.wallpaper.livepicker/.service.video.op.Dodge1VideoWallpaper</DefaultWallpaperComponent>`；其视频资源 overlay 已被精简，且豆包加的 `LIGHT_WEIGHT_OS_FUNC` 禁用了动态壁纸渲染，导致黑屏。
   - **精确修复**：① 修改 `phone_color_default_theme_maps.xml`，将默认项改为静态壁纸（指向 `my_product/decouping_wallpaper/default/default_wallpaper.webp` 或已有静态图，清空失效 `Dodge1VideoWallpaper` 组件）；② 在 `my_product/etc/extension/com.oplus.app-features.xml` 移除 `LIGHT_WEIGHT_OS_FUNC` 两行；③ 确认 `my_product/media/wallpapers/default/default_wallpaper.webp` 及 `decouping_wallpaper` 权限 `0644` 与 xattr `u:object_r:system_file:s0`。
2. **设置 → 关于手机 → 运行内存 → 内存扩展调节菜单**：
   - **已定因**：`Settings` 的 `RamExpandUtils.isSupportRamExpand()` 纯依赖系统属性（`persist.sys.oplus.nandswap.condition`、`persist.sys.oplus.nandswap.cfg`、`persist.sys.oplus.nandswap.lvl` 等），由 `nandswap_tool` 读取 `/odm/etc/nandswap.cfg` 写入，而 `odm_v6.img` 缺失 `/etc/nandswap.cfg`；且 4.19 无内核 hybridswap 驱动（`sys_mm_swap_config.xml` 须保持 `disableHybSwapd="true"` 防止 Athena NPE）。
   - **精确修复**：在 `odm_v6.img:/etc/` 补入适配 6GB RAM 的 `nandswap.cfg`（档位 `2,4,6` GB，关闭 hybridswap 仅走标准 zram/swap 路径）并在 `zz_op46b1_tune.rc` / `my_product/build.prop` 补齐 `persist.sys.oplus.nandswap.condition=true`、`persist.sys.oplus.nandswap.cfg=true`，保持 `disableHybSwapd="true"`（绝不触发 Athena NPE）。
3. **手机管家桌面图标**：
   - **已定因**：OplusOS SDK≥40（ColorOS 17）下，`PhoneManager`（`com.coloros.phonemanager`）在 `PhoneManagerApp` 中主动禁用自身 `FakeActivity` 别名，且 `OplusLauncher` 动态隐藏本体包名，转由独立壳包 `PhoneManagerLite` 展示桌面图标；而此前精简流程移除了 `PhoneManagerLite`！RRO 无法覆写静默解析的 manifest `enabled` 属性。
   - **精确修复**：检查供体 `work/images/my_stock.img` / `donor_rom` 中是否存在 `PhoneManagerLite`（若存在则原样恢复，彻底原生解决；若供体 17.0.2.300 无独立 `PhoneManagerLite`，则在 `v6/src/` 编译一个极简 10KB 壳启动器 APK `Op46b1PhoneManagerShortcut.apk`，图标与名称「手机管家」直接 `startActivity` 拉起 `com.coloros.phonemanager/.SecurityMainActivity`，零副作用且卸载 PhoneManagerLauncherRRO 避免冗余）。
4. **整合精简版钱包、小布助手等本土 APP**：
   - **已核查**：日历、便签、录音、计算器、天气、时钟、文件管理、指南针均已在位；供体 `work/unpacked/my_stock/my_stock/` 中现存 `app/TasWallet`（钱包）、`priv-app/HeyTapSpeechAssist`（小布助手）、`app/OVoiceManagerSkillService`（语音技能）。
   - **精确修复**：按空间预算（当前 `system.img` 4.59 GB，经模块 2 精简 ~260 MB 后可用余量 >700 MB）恢复 `TasWallet` 与 `HeyTapSpeechAssist`（保持原签名、补齐 xattr `system_file`），同时在 `zz_op46b1_port.rc` 删去 `persist.sys.pkwallet.support false`（若恢复钱包则改 `true`），并通过 `/system/etc/hosts` 与 `service.sh` 屏蔽钱包金融推广广告与小布遥测；验证 6GB 内存无常驻拖慢。
5. **四大特色功能**：
   - **智慧云加速 (`com.oplus.framework.network.drs`)**：需恢复/核查 `drs` 组件依赖，若依赖缺失专属闭源框架或已无服务器价值则在 `unmerged_notes.md` 如实记录并屏蔽报错。
   - **地震预警**：恢复 `MCS.apk`（模块 2.2）后即补齐推送通道，同时核查 `SOSHelper` 所需 `privapp-permissions` 与 `ColorBuild` 依赖。
   - **飞牛 NAS / 互联 (`com.heytap.mydevices` + `OppoGallery2`)**：在 `my_product/build.prop` 补入 `ro.oplus.feiniunas.support=true`（已反编译确认门控属性），并从供体核查是否需要恢复 `AccessoryFramework`（`work/unpacked/my_stock/my_stock/priv-app/AccessoryFramework`）。
   - **查找手机 (`FindMyPhone` + `RPMB -516050005`)**：已反编译确认 `FindMyPhone` 调用 `CryptoEngShim` 命令 `0x7d1..0x7e4`，因解锁 BL 无法访问硬件 RPMB（TEE 硬件安全限制，软件无法伪造），在 `CryptoEngShim.java` 保持干净静默返回并限流日志，如实写入交付报告与 `unmerged_notes.md`。

---

## 6. 模块 6：专项 C（原厂相机 + 振动 NaN + 杜比）

1. **原厂相机 (`OplusCamera.apk`)**：
   - **已定因**：`FeatureManager.java:57`（混淆类 `kb.e1`）读取 `/odm/etc/camera/config/oplus_camera_config` protobuf 为空触发 NPE；`IAllocator` 日志仅为 AOSP 正常 AIDL→HIDL 回退；且 `OplusCamera` 存在 `NoneApsImpl` 纯 Camera2 回退路径。
   - **精确方案**：从一加 13 `donor_rom/PJZ110_17.0.0.103(CN01).zip`（或 `work/`）提取 `odm/etc/camera/config/oplus_camera_config` 验证能否打包进 `odm_v6.img` 绕过 `FeatureManager.java:57` NPE；若后续在 OP46B1 SDM710 相机 HAL 上仍因缺 Oplus 闭源 APS/CameraUnit HAL 无法出图，则保留完整反编译证据记录在 `unmerged_notes.md`，并以系统内置 `Aperture`（已验证升降前置可用）作为主力相机，必要时清理 165 MB 不可用的 `OplusCamera.apk` 释放空间。
2. **振动器 `OplusVibratorManager` (`resonantFrequencyHz=NaN`)**：
   - **已定因**：OP46B1 硬件为 ERM 转子马达（DTS 显式删除了 `qcom,haptics` 线性马达节点），AIDL `Vibrator::getResonantFrequency()` 返回 `EX_UNSUPPORTED_OPERATION` → `Float.NaN`；而 `my_product/etc/permissions/oplus.product.feature_multimedia_unique.xml:5-6` 及 `com.oplus.oplus-feature.xml` 仍残留 `oplus.software.vibrator_richctap`（拼写与旧脚本 `rich_tap` 错位漏删）、`oplus.software.haptic_vibrator_v1.support`、`oplus.software.audio.haptic_channel_support`、`oplus.software.game.yuanshenvibration`。
   - **精确修复**：删除上述全部线性马达/RichTap 误报特性声明（让 `VibratorManagerServiceExtImpl` 走标准 ERM 路径，不再请求谐振频率与无效 RichTap HAL）。
3. **杜比 (`DolbyMainActivity` / `Op46b1DolbyService`)**：
   - **已定因**：① `ven_root/etc/media_codecs.xml` 缺失导致 `media_codecs_dolby_audio.xml` 从未加载（模块 4.8 一并修复）；② `SysFeatureUtils.isDolbySupported()` 依赖 `oplus.software.audio.dolby_support` 等特性开关；③ `v5/src/dolby/src/com/op46b1/dolby/DolbyControlService.java` 存在参数键值/布尔类型字符串与整型不匹配、预设映射缺失。
   - **精确修复**：① 补齐 `ven_root/etc/media_codecs.xml`；② 在 `my_product/etc/permissions/oplus.product.feature_multimedia_unique.xml` 补齐 `SysFeatureUtils.isDolbySupported()` 所需特性并与 `AudioEffectCenter` 对齐；③ 修正 `DolbyControlService.java` 协议映射并用 `build_components_v6.sh` 重编 `Op46b1DolbyService.apk`；若真机仍有问题则保留清晰日志点便于二次微调。

---

## 7. 最终总装、9 道硬门禁与交付清单（`/compact` 后串行执行）

### 执行顺序
1. **内核构建（M3-gnu）**：应用 `sdm710-OP46B1.dts` `ramoops@b7e00000` `no-map;` 与 `kernel/sys.c` `op46b1_uts_is_settings()` `group_leader->comm` + `ndroid.settings` 补丁 → 严格按 B0 `gnu` triple 编出 `boot_m3.img` + `vbmeta_m3.img` → 过 **4 项内核硬门禁**（`.o.cmd` 生效 `--target=aarch64-linux-gnu`、`vmlinux` ~683 MB & `image_size`、`unpack_bootimg`+`dtc` 含有效 `ramoops@b7e00000`、`avbtool` digest 一致）。
2. **用户态组件编译**：重编 `halshims.jar`（HBM + ChargerService）、`Op46b1DisplayRRO.apk`（含 3.5mm `config_useDevInputEventForAudioJack=true` + 去假挖孔 + 圆角）、`Op46b1FrameworkOverlay.apk`（含国内 NTP）、`Op46b1VpnHotspot.apk`（QS Tile）、`Op46b1DolbyService.apk`（及必要的手机管家壳包）。
3. **用户态合入 (`sys_root` / `ven_root` / `odm_v6.img`)**：一次性幂等合入模块 1–6 全部配置/APK/脚本/hosts，确保所有新建与修改文件 `security.selinux` xattr 100% 完整，**不覆盖**已改好的 `init.rc:2250-2256` 与 `a2lrootfs.rc:154`。
4. **重打包 + 5 道系统硬门禁 + 全部红线校验**：`fsck.erofs` (1.7.1 + 1.9.4, rc=0)、xattr `MISSING 0`、`secilc -c 31` OK、`property_info_checker` rc=0、`checkvintf --kernel 5.10.225` `COMPATIBLE`；外加 HWC Composer MD5 (`f2c9a2bcafb2405dcca3508da7453a44`)、`vendor.usb.use_gadget_hal=1`、`debug.hwui.renderer=skiavk`、`persist.sys.oplus.anim_level=3`、`ro.sf.lcd_density=480`、调试 ADB、`KEEP_OK`、`switch_to_v6_final.sh` 核验全部 PASS。
5. **发布打包与备份**：
   - `/mnt/build/cos17_prep/stage6_v6_out/release_v6_m3_rc/`：7z 分卷（~1.4 GB/卷，`7z t` PASS，含 sparse `system.img`、`vendor_v6.img`、`odm_v6.img`、`boot_m3.img`、`vbmeta_m3.img`、`一键刷机.bat`、`SHA256SUMS.txt`）
   - `/mnt/build/cos17_prep/stage6_v6_out/m3_boot_vbmeta/`：最小单刷包
   - 更新 `/mnt/build/cos17_prep/github_backup/cos17_op46b1_v6_backup.tar.gz`、`PORTING_CHRONICLE.md`、`PORTING_GUIDE.md`、`STAGE6_V6_M3_RC_REPORT.md`、`v6/unmerged_notes.md`，全程核验 `/mnt/build` 剩余 ≥ 15 GB。
