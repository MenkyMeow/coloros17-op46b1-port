# OPPO Reno (OP46B1 / PCAM00) ColorOS 17.0.2.300 V6-M3-RC 交付报告

生成时间：2026-12-29
版本类型：`V6-M3-RC`（保留调试 ADB `ro.adb.secure=0`、`ro.debuggable=1` 供实机验收；`v6/switch_to_v6_final.sh` 已验通过可一键切正式版）

## 一、核心修复总览（模块 1–6 + 新增 3 项硬件/媒体 Bug）
- **内核 M3-gnu (`boot_m3.img` + `vbmeta_m3.img`)**：
  - `sdm710-OP46B1.dts`: `ramoops@b7e00000` 补入 `no-map;`；
  - `drivers/power/reset/msm-poweroff.c`: `in_panic` 时走 `PON_POWER_OFF_WARM_RESET` 保留 DRAM 供 `ramoops` 吐栈（配合 `download_mode=0` 不再进 900E）；
  - `kernel/sys.c`: `op46b1_uts_is_settings()` 同时匹配 `current->comm` 与 `group_leader->comm` 的 `ndroid.settings`/`com.android.set`/`oplus.settings`，修复关于本机显示 `4.19.325`（全局 `uname -r` 保持 `5.10.225`）；
  - 4 项内核硬门禁全部 PASS：`--target=aarch64-linux-gnu`、`vmlinux=683,833,608 B`、`image_size=0x3d2f000`、最终 `boot_m3.img` DTB 含 `ramoops@b7e00000` + `no-map;`、AVB boot↔vbmeta digest 一致 (`fb584f234e6097b1e44711f61d54f56514cfa97d904e4e52c38c313b6861a879`)。
- **模块 1（四方参考 + 流畅加油包 + 调度彻底重写）**：
  - 锁定 `persist.sys.oplus.anim_level=3`、`debug.systemui.gaussblur_level=3`（含 `service.sh` 同步修正）、彻底移除 `light_animator` 与实时模糊；
  - 重写 `zz_op46b1_tune.rc`（在 `sys.boot_completed=1 && vendor.post_boot.parsed=1 && vendor.powerhal.init=1` 后生效，UFS `deadline`、cpuset 小核隔离、WALT/schedutil/cpu_boost/Adreno 616/VM 甜点）、更新 `init.qcom.post_boot.sh`（4GiB `zstd` ZRAM + `wsf=30`）、重写 `ven_root/etc/powerhint.json` 适配 SDM710 真实频点。
- **模块 2（国内环境 8 项深度优化）**：
  - 移出拼多多/淘宝/微博/抖音后台白名单、开启 `cached_apps_freezer`、6GB 缓存进程收紧 `48 -> 28`；
  - 原样无重签恢复 `MCS.apk`（OPush 统一推送 + 地震预警通道）并加入电源/流量白名单；
  - 修复 `vendor-oplus-hardware-cryptoeng.xml` 双根标签与悬空 `<library>` XML；
  - 反云控（RUS/SAU/OTA URL 指向 `127.0.0.1` + `/system/etc/hosts` + `early.sh` 一次性清理供体配置）；
  - 精简 `KeKeAppDetail`/`OplusThirdKit`/`KeKeMarket`/`KeKeThemeSpace` 及 Tier A1 共 15 个冗余目录，关闭安装器云审；
  - 移除 `wpa_supplicant -dd`（省 19.3% CPU）、清理无效 `netmgrd.rc` modprobe、保留 `a2lrootfs.rc:154` `#start set_timezone`；
  - 重打包 `odm_v6.img` 更新国内高速 `gps.conf`（XTRA + `supl.qxwz.com:7275` + `ntp.aliyun.com`）与 `izat.conf`，并在 `Op46b1FrameworkOverlay.apk` 注入国内 `config_ntpServers`。
- **模块 3（热点共享本机 VPN 连接）**：
  - 落地零待机 CPU 事件驱动守护 `/system_ext/op46b1_port/vpnhotspot.sh`（IPv4 NAT + Clash Fake-IP DNS DNAT + TCP MSS clamp + IPv6 防泄漏）+ `init.op46b1_port.rc` 触发 + 独立双语快捷开关 `/system_ext/priv-app/Op46b1VpnHotspot/Op46b1VpnHotspot.apk`。
- **模块 4/5/6 + 新增 3 项硬件/媒体 Bug + 体验收口**：
  - **3.5mm 耳机孔**：`Op46b1DisplayRRO.apk` & `Op46b1FrameworkOverlay.apk` 启用 `config_useDevInputEventForAudioJack=true`；
  - **H.265 录屏与杜比**：新建顶层 `ven_root/etc/media_codecs.xml`（`<MediaCodecs>` 同时包含 `media_codecs_c2.xml` 与 `media_codecs_dolby_audio.xml`）及 `media_codecs_performance.xml`（xattr `vendor_configs_file`）；
  - **抖音/Vulkan 偏色**：移除 `ro.vulkan.layers.oem=libVkLayerColorX.so`、`ro.oplus.colorx.newvkfw_support=1` 及 SDR 面板误报的 OSIE/SR/HDR10/HDR10+/HDR3.0 声明；
  - **UDFPS HBM & 电池健康**：`PanelFeatureService.java` 同步写入 `fingerprint_hbm` + `hbm`；`ChargerService.java` `getPsyBatteryHmac()=1`、按 `charge_full/charge_full_design` 精确计算 `uisoh`；
  - **显示与系统**：DPI 统一 `480`、去左上角假挖孔、`ro.oplus.market.name=OPPO Reno`、`ro.product.system_ext.model=PCAM00`、`traced.relay_producer_port` 移除、`init.oplus.debug.rc:978` `download_mode 0`；
  - **桌面/管家/本土 APP/体验**：修复默认静态壁纸告别黑屏、恢复原签名 `PhoneManagerLite`/`TasWallet`/`HeyTapSpeechAssist`、`odm_v6.img:/etc/nandswap.cfg` 恢复 6GB 内存扩展菜单、开启 `ro.oplus.feiniunas.support=true`、移除 ERM 误报的 RichTap 线性马达声明、重打包 `bootanimation.zip`/`rbootanimation.zip`（`1080 2340 60` 居中）、关闭默认口袋防误触（规避 `proximity_fake` 误判）。

## 二、9 道硬门禁结果
- 内核 4 项硬门禁：全部 PASS（`ALL_M3_KERNEL_GATES_PASS`）
- 用户态 5 道硬门禁：`fsck.erofs` 1.7.1 & 1.9.4 rc=0、`XATTR_TOTAL 17983 MISSING 0`、`secilc -c 31` OK (1,791,968 B)、`property_info_checker` rc=0、`checkvintf --kernel 5.10.225` `COMPATIBLE`
- 红线全检：`HWC_MD5`、`gadget_hal=1`、`debug_adb`、`skiavk`、`anim_level=3`、`gaussblur_level=3`、`dpi=480`、15 项 `KEEP_OK`、`AVB_MATCH`、`switch_to_v6_final.sh` 全部 PASS。
