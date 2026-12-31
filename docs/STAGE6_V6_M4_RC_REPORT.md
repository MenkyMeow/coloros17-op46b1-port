# OPPO Reno (OP46B1 / PCAM00) ColorOS 17.0.2.300 V6-M4-RC 交付报告

生成时间：2026-12-29
版本类型：`V6-M4-RC`（保留调试 ADB `ro.adb.secure=0`、`ro.debuggable=1`；`switch_to_v6_final.sh` 已验通过可一键切正式版）

## 一、核心修复总览（P0 + P1 + 补充修正）
- **P0-1 插 SIM 卡内核 CFI Panic + seccomp 核查**：
  - 修复 `net/netfilter/xt_HARDIDLETIMER.c` 中 `hardidletimer_tg_attr.show` 与 `hardidletimer_tg_show` 签名为 `(struct device *dev, struct device_attribute *attr, char *buf)`（`attr->attr.name`），匹配 `dev_attr_show` 根治 Clang CFI Panic；确认 `xt_IDLETIMER.c:182` 已匹配无同类问题。
  - 核查 `.config` 确认 `CONFIG_SECCOMP=y`、`CONFIG_HAVE_ARCH_SECCOMP_FILTER=y`、`CONFIG_SECCOMP_FILTER=y`。
- **P0-2 3.5mm 有线耳机 + Display RRO `STATE_NO_IDMAP`**：
  - 移除失效的 `/my_product/overlay/Op46b1DisplayRRO.apk`，将 `config_useDevInputEventForAudioJack=true`、挖孔空串、圆角、状态栏高度、国内 NTP 与 `power_profile.xml` 统一合入已生效的 `/product/overlay/Op46b1FrameworkOverlay.apk`（`resources.arsc` 未压缩 `stored`、`zipalign -f -p 4`、`releasekey` 签名）；修复 `build_components_v6.sh` 防止后续覆盖。
- **P0-3 左上角黑圆点挖孔 + 抖音视频发绿撕裂 + 全局蓝黄偏色**：
  - `my_product/build.prop` 清空 `ro.oplus.display.screenhole.positon=0,0:0,0`、`ro.oppo.screenhole.positon=0,0:0,0`、`ro.oplus.display.rc.size=100,100,100,100`，并移除 OnePlus 13 残留 `ro.oplus.display.colormode.vivid=102`。
  - `ven_root/build.prop` 启用 `vendor.gralloc.disable_ubwc=1`（强制 Venus C2 输出线性 NV12，解决 Adreno 616/SkiaVk 硬解发绿撕裂），并对齐 `avium17` 设置 `ro.surface_flinger.has_wide_color_display=true`、`ro.surface_flinger.use_color_management=true`、`ro.surface_flinger.has_HDR_display=false`。
- **P0-4 屏下指纹 HBM + 类 DC 调光 + `/sys/kernel/oplus_display/` 桥接**：
  - `dsi_display.c` 与 `dsi_panel.c` 解除 `bl->fingerprint_masked` 门控并立即回调 `dsi_panel_fingerprint_notify(panel, true)` 拉起 Goodix `UI_READY`。
  - 在 `dsi_display.c` 内核态直接注册 `/sys/kernel/oplus_display/{hbm,dimlayer_hbm,dimlayer_bl_en,aod_light_mode_set}`（权限 `0664`）桥接至 `hbm`/`fingerprint_hbm`/`dc`。
  - `PanelFeatureService.java` 映射 DC 调光 ID `{194,195,210,213}` 到 `NODE_DC`；`oplus.product.display_features.xml` 启用 `oplus.software.display.dcbacklight_support`。
- **P1-5 消除“拔下充电器（检测到异物或液体）”误报弹窗**：
  - 在 `service.sh` 禁用 `com.oplus.battery/com.oplus.powermanager.wirelesscharg.ChargeAlertService`（仅禁用误报湿气弹窗服务，不影响电池/充电界面）。
- **P1-6 清理无效硬件设置项 + 恢复 `light_animator` + 修复开机动画**：
  - 删除 `oplus.product.display_features.xml` 中 `resolution_switch_support`、`app_resolution_switch`、`sharpness_switch`；删除 `oplus.software.wlan.dual_sta`（智慧云加速）；隐藏“逍遥游”（`com.redteamobile.roaming`）桌面与服务入口。
  - **恢复 `com.android.launcher.light_animator`**（SDM710 60Hz 跟手体验）。
  - 使用原厂 `1080×359` `bootanimation.zip`/`rbootanimation.zip`，以 `g 1080 359 0 990 60`（`ZIP_STORED`）重打包居中显示。
- **P1-7 + 补充修正（媒体 / 飞牛 / 卡包 / 商店 / 去广告 / 升降保护）**：
  - **H.265 录屏与杜比**：`ven_root/etc/media_codecs.xml` 移除重复的 `media_codecs_dolby_audio.xml` include（`media_codecs_c2.xml:203` 已包含）；`ven_root/etc/media_codecs_performance.xml` 改为直接拷贝 `media_codecs_performance_c2.xml`（单 `<MediaCodecs>` 根标签）。
  - **飞牛相册同步**：在 `com.oplus.app-features.xml` 与 `com.oplus.oplus-feature.xml` 补齐 `feature_is_support_feiniu_nas`。
  - **独立卡包 + NFC/eSE + `IOplusNfc`**：保留 `TasWallet`（独立卡包），在 `ven_root/etc/permissions/` 补齐 `android.hardware.se.omapi.ese.xml`、`android.hardware.nfc.ese.xml`、`com.nxp.mifare.xml`，并在 `halshims.jar` 新增 `OplusNfcService`（`vendor.oplus.hardware.nfc.IOplusNfc/default`）。
  - **恢复原签名软件商店（`KeKeMarket`）**：从供体原样恢复 `my_stock/priv-app/KeKeMarket`（含 `oat/arm64/KeKeMarket.vdex`，未重签），并在 `/system/etc/hosts` 放行 `api.open.oppomobile.com` 保证商店正常下载安装。
  - **全局安全去广告**：`service.sh` 默认关闭广告/个性化推荐/热搜推荐/商业推送开关，并禁用纯广告组件（不魔改重签任何核心 APK）。
  - **升降摄像头跌落收回**：`MotorService.java` 增加加速度计低重力自由落体检测（`<2.5 m/s²` 持续 `>=120 ms` 强制收回并中文 Toast 提示）。

## 二、9 道硬门禁结果
- 内核 4 项硬门禁：全部 PASS（`ALL_M4_KERNEL_GATES_PASS`）
- 用户态 5 道硬门禁：`fsck.erofs` 1.7.1 & 1.9.4 rc=0、`XATTR_TOTAL 17989 MISSING 0`、`secilc -c 31` OK (`1,791,968` B)、`property_info_checker` rc=0、`checkvintf --kernel 5.10.225` `COMPATIBLE`
- 红线全检：`HWC_MD5`、`gadget_hal=1`、`disable_ubwc=1`、`wide_color=true`、`color_mgmt=true`、`hdr_display=false`、`skiavk`、`anim_level=3`、`gaussblur_level=3`、`dpi=480`、`light_animator_restored`、`fwov_audio_jack`、`media_codecs_no_dup_dolby`、`media_codecs_perf_single_root`、16 项 `KEEP_OK`、`AVB_MATCH`、`switch_to_v6_final.sh` 全部 PASS。
