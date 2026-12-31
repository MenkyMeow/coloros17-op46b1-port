# OPPO A5 活力版 PKV110 ColorOS 15 (15.0.0.904 C.37) my_product 6GB 低端档参考审计

来源：`https://componentota-manual-cn.allawnfs.com/component-ota/25/06/05/da0c3118a3e9416281f093e0fb99ff52.zip`（同源 gauss 镜像 5,422,911,876 B）。提取命令：`payload-dumper-go -p my_product -o out pkv.zip`（只提取 my_product，输出 `my_product.img` EROFS 410,472,448 B，直接 `mount -o loop,ro` 读取；原 zip 5.42 GB 已立即删除）。参考文件抽取至 `v6/pkv_ref/extracted/`（仅参考值，未复制任何 APK/SO/HAL/SELinux 策略）。

## 1. 6GB 档官方减负开关（已按证据合入 V6 sys_root）
| 项 | PKV110 ColorOS 15 官方值/位置 | V6 原值 | 本轮动作 |
|---|---|---|---|
| 动画分级（MaterialStateManager 根因） | `my_product/build.prop` L74/95/136 `persist.sys.oplus.anim_level=4` | `my_product/build.prop` L75/245 `persist.sys.oplus.anim_level=3`（正是实机 `MaterialStateManager: Animate level 3 lower than MID END` 的 level=3 来源） | 已改为 `=4`（两处，文件级比对：diff 2 行） |
| LMKD 6GB 参数 | `my_product/build.prop` L64-67/85-88：`ro.lmk.psi_complete_stall_ms=150`、`ro.lmk.swap_free_low_percentage=20`、`ro.lmk.limit_killing_array_kb=2097152,1572864,1468006,665600` | V6 无任何 `ro.lmk.*` | 已按 6GB 官方值追加 3 行到 `my_product/build.prop`（L304-306） |
| 后台保活上限 | `com.oplus.app-features.xml` L30 `oplus.osense.appmng.max_expected_bg` args=`String:6-8\|8-8\|12-16\|16-18\|24-18` | 无 | 已合入（6GB 档 6-8 个预期后台） |
| 桌面轻量化 | `com.oplus.app-features.xml` L22 `com.android.launcher.light_animator`、L33 `com.android.launcher.minimum_memory_support=true` | 无 | 已合入 |
| 壁纸轻量化 | `com.oplus.app-features.xml` L2-3 `com.oplus.wallpapers.LIGHT_WEIGHT_OS_FUNC`、`com.android.wallpaper.livepicker.LIGHT_WEIGHT_OS_FUNC` | 无 | 已合入 |
| 其他低端档开关（仅参考未合入） | `com.android.settings.light_func`、`com.android.systemui.kg_light_os_level=2`、`os.graphic.gallery.*=false`(OCR/消除笔/模糊等)、`com.android.launcher.recent_lock_limit_num` | — | 属于功能裁剪/UI 差异，未强改 |
| OSense 6GB 内存阈值 | `sys_custom_osense_appmng_decisionmaker_config.xml` 含 `mem total="6" value="800\|1200\|1500\|1800"` 等分支 | V6 `my_stock/etc/extension/sys_osense_appmng_decisionmaker_config.xml` 已含 57 处 `total="6"`；`sys_osense_memory_decisionmaker_config.xml` 已含 33 处 `total="6"` | 现有 ColorOS 17 OSense 已覆盖 6GB 档，保持 |
| ZRAM/Swap | PKV 未在 my_product 提供 zram 档位覆写（由 platform nandswap 脚本决定） | V6 已通过 `zz_op46b1_tune.rc` 设 `zram_comp_algorithm_rus_6g=zstd`、swappiness=100、watermark_scale_factor=100 | 保持 V6 |
| 低内存红线 | PKV 6GB 机型未设置 `ro.config.low_ram=true`（grep 无命中） | V6 同样禁止 | 符合红线 |

## 2. 文件级验证（V6 sys_root 合入后）
- `my_product/build.prop`: L75/L245 `persist.sys.oplus.anim_level=4`；新增 L304-306 三条 `ro.lmk.*`；xattr 保持 `u:object_r:system_file:s0`。
- `my_product/etc/extension/com.oplus.app-features.xml`: 新增 L56-60 五条 `<app_feature>`（max_expected_bg / light_animator / minimum_memory_support / wallpapers LIGHT_WEIGHT / livepicker LIGHT_WEIGHT）；xattr 保持。

## 3. 对一加 Ace 3V PJF110 ColorOS 16 (16.0.5.1001 F.15) 的说明（跳过原因）
- 页面 `https://yun.daxiaamu.com/OnePlus_Roms/一加OnePlus ACE 3V/ColorOS PJF110_16.0.5.1001(CN01) F.15/` 已抓取（51,922 B HTML），页面唯一官方下载入口为 `https://component-ota-cn.allawntech.com/downloadCheck?...`（带 c/p/d/g/id/taste/mode/tr/s 参数）。
- 直接 curl 与带浏览器 UA/Referer 重试均返回 `{"body":null,"errMsg":"[traceId=...] 2306","responseCode":2306}`（链接签名/时效校验失败，非 302 直链）；其余入口为 baidu/quark/xunlei 网盘需登录。按“10 分钟内记录原因并跳过”规则未死等，记录于此。V6 仍已有此前已提取的 PJF110_17.0.1.200(CN01) ColorOS 17 高通中端 donor 作为 OSense/PowerHAL 对照基线（上轮 V6-P1 三方杂交已使用）。
