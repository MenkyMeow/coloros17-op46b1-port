# OPPO Reno (OP46B1) ColorOS 17.0.2.300 V6-M7.1 正式版构建与交付报告

日期：2026-12-31（Azure VM 构建，全程未格式化分区、零内核重编）

## 一、合入内容
- halshims.jar（v2，去除 oplus_display/hbm 额外写入）：32,070 B，SHA-256 `7fef157e09ad939dbf68c0ff6ae21d3e72c19c79d525cabda17be913ec4bf8cd`
- Op46b1MotorHelper.apk（电机条件收敛，正式 releasekey 重签 + zipalign 4 通过）：24,990 B，SHA-256 `a6a98d764af07e13d055db05ae2be3ee3283b732628262693a12e43b369e9320`（重签前 staged SHA `329f866cc4339718c0f3f4784e68f47c051bcf1a7ad2e6b73ee59dfba9ac2f0c`）
- nfc_nci_nxp_snxxx.so（254s SIGABRT 修复）：346,720 B，SHA-256 `2272b627618107784c2227e474f6a87b89f037050e442f839215d757d94e79ce`
- config_product_com.android.providers.settings.xml（原生 SettingsProvider 默认值固化防误触关/指纹开关开/recommend_ad=0）：1,440 B，SHA-256 `27e9aeafd87ff376ff536852e902dbf04a4968bbaf3c7a42743240b48e82e001`（位于 sys_root `/my_product/etc/extension/`）
- system_ext_sepolicy.cil / vendor_sepolicy.cil（均不含 su 规则），严格 secilc `-m -c 31 -M true`（无 `-N`）通过
- file_contexts：`/data/misc/op46b1_port(/.*)? → op46b1_port_data_file` 加入 `system_ext_file_contexts`；`/dev/ion → ion_device` 加入 `vendor_file_contexts`（plat_file_contexts 无冲突条目）
- build.prop：低端动画/模糊档位 `anim_level=1`、`gaussblur_level=-1`、`gaussianlevel=1`、`animationlevel=1`；默认关 ADB（`ro.adb.secure=1`、`ro.debuggable=0`、`persist.sys.usb.config=mtp` 并全局清理 mtp,adb 与 adb.enable=1）
- init.op46b1_port.rc：删除 2 条假 HBM write 行，post-fs-data 增加 `restorecon`，boot 增加 `min_free_kbytes 24576`，boot_completed=1 中 gaussblur 设 `-1`、anim_level 设 `1` 并末尾加 `exec /system/bin/setenforce 1`
- op46b1_component_overrides.xml：保留原内容新增禁用 `com.oplus.engineermode.command.EngineerModeOrderReceiver`
- 一键刷机.bat / README.txt：GBK (cp936)+CRLF 无 BOM，echo 零 `->` 改 `→`、echo 行零半角括号、含精确 Fetching super 提示，零 `fastboot -w` / 零 `reboot recovery`

## 二、6 道硬门禁结果（原始日志 logs/m71_gates_final.log）
1. fsck.erofs：avium **1.7.1**、host **1.8.3** 及额外 **1.9.4** 对 system/vendor_v6/odm_v6 共 9 项全部 **PASS**
2. xattr：`XATTR_TOTAL 17528 MISSING 0`（另 721 个符号链接自身 `security.selinux` 缺失数也为 0）+ M7 检查表 `MISSING=0`；挂载后 6 个合入文件 SHA-256 与暂存/签名产物全部一致
3. `secilc -m -c 31 -M true`（**不带 `-N`**，含 `mapping/202604.cil`）：**EXIT=0**，生成策略二进制 **1,130,301 B**
4. `property_info_checker`：**RC=0（PROPINFO_OK）**
5. `checkvintf --check-compat`（kernel `5.10.225`）：**RC=0，输出 COMPATIBLE**
6. `check_perm_defs_gate.py`：`PERM_SCAN files=222 unique_defs=35 parse_errors=0 orphans=0 duplicates=0` → **PERM_DEFS_GATE_PASS**
- 红线核验：HWC Composer MD5 = `f2c9a2bcafb2405dcca3508da7453a44`；`boot_m5.img` / `vbmeta_m5.img` SHA-256 与锁定值一致；`vendor.usb.use_gadget_hal=1`、DPI 480 保持；无 service.sh / early.sh
- precompiled_sepolicy 说明：与 M7 一致未手工改动 `odm_root_m7` 内 `precompiled_sepolicy`；因 `system_ext_sepolicy.cil` 已变更，`precompiled_sepolicy.system_ext_sepolicy_and_mapping.sha256` 与现有文件不再匹配，init 开机将自动用 `/system/bin/secilc` 从更新后的 CIL 现场编译加载新版策略（该机 `/system/bin/secilc` 已实测存在且可用）

## 三、镜像与发布包精确字节数与 SHA-256
- 重打 raw EROFS 镜像（VM `stage6_v6_out/images/`）：
  - system.img：4,600,193,024 B，SHA-256 `965dec8c1b9c378e836abbca9d30162e5d8968bd89e5ac05e31056556c0b3ce3`
  - vendor_v6.img：264,302,592 B，SHA-256 `f15eadf957cb4f322b20e12e467d747d0b89275c4b3a2664357ac11bd1e117af`
  - odm_v6.img：13,189,120 B，SHA-256 `d339a3bd740e1d50874829054d58447c68583650da2ce906e2b4581a0504c935`
- 包内文件（7z 内 SHA256SUMS 对应）：
  - system.img（sparse）：4600051368 B，SHA-256 `98d350f4d38fea64822a2248b307f00e9f954b8a8da4f85202457d12c0cf55b9`
  - vendor_v6.img：264302592 B，SHA-256 `f15eadf957cb4f322b20e12e467d747d0b89275c4b3a2664357ac11bd1e117af`
  - odm_v6.img：13189120 B，SHA-256 `d339a3bd740e1d50874829054d58447c68583650da2ce906e2b4581a0504c935`
  - boot_m5.img：67108864 B，SHA-256 `83ba3d1550b91221844df89ce7e3837701f7d50c30782fca92f61f0feb098b63`
  - vbmeta_m5.img：65536 B，SHA-256 `29dc0228d54ea3ada404511338005995e76b2bd5216fe8ad948199fd8d66396c`
  - recovery.img：67108864 B，SHA-256 `c7451a03916ec5b3738828110da658268d488ccdf6bb17592af2ef704bbc0893`
  - 一键刷机.bat：4069 B，SHA-256 `68559a23036fd1ffcc0ef7feab89cba1b7ad2872e0a3f34a120dbf109e62ac5f`
  - README.txt：2451 B，SHA-256 `4328e8b62d8f68f1f62ab2ec7244cf7ad003f795c28d3e6c3fdf083b941b1dd6`
- `release_v6_m7_1_final/`（7z t = Everything is Ok；共 13 文件，未压缩 5,023,194,199 B，压缩总大小 4,183,477,922 B）：
- `SHA256SUMS.txt`：339 B，SHA-256 `b5d865c6b817aa8e4e925c13e4d4996aeb1527cdfcb53f2bd86b5ecaaf864e2b`
- `cos17_op46b1_v6_m7_1_final_fastboot_f56.7z.001`：1,468,006,400 B，SHA-256 `d64408c0083f38ddb8de1f1b4f824706906640edfdb75448284dc9e87b8774ab`
- `cos17_op46b1_v6_m7_1_final_fastboot_f56.7z.002`：1,468,006,400 B，SHA-256 `1f41e687300395281a8fd4c80e343a77eca4ca0420775df0e4e541b18194ff01`
- `cos17_op46b1_v6_m7_1_final_fastboot_f56.7z.003`：1,247,465,122 B，SHA-256 `d4c4fe10a160175bde7d920c09f6d172d3ca57669a0331ee1865219428c51e5e`

## 四、交付后实机待验与已知未闭环（诚实披露）
- 本包按用户最新指令在 `init.op46b1_port.rc` 的 `sys.boot_completed=1` 末尾加入 `exec /system/bin/setenforce 1`（进桌面后切 Enforcing），静态与 secilc 门禁已过，但**整机刷入后的开机进桌面切 Enforcing 实机回归尚未在 VM 内执行**，需用户刷机后重点观察首次开机/桌面/相机/NFC/IMS。
- 指纹录入在 Goodix TA `1010 PREPROCESS_FAILED` 未闭环（亮斑显示正常，录入仍失败）。
- VoLTE 接通无声未解（Voice Topology Disable 绕过经实测被驱动拒绝，未纳入）。
- 正式包默认关闭 ADB（`ro.adb.secure=1`、`ro.debuggable=0`、默认 MTP）；需 ADB 时请手动在开发者选项开启。
- 设置相关 `persist.*` 属性（`persist.sys.oplus.anim_level`、`persist.sys.usb.config`）在保留 `/data` 覆盖升级时可能被旧持久值覆盖（rc 已加 anim_level 兜底 setprop；建议全新刷入）。
