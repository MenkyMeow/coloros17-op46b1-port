# STAGE 6 — V6-M1 内核修复报告（boot_v6.img + vbmeta_v6.img 独立交付）

日期：2026-12-28（UTC）　构建机：`azureuser@<BUILD_HOST_IP>`（AviumUI-1）
工作区：`/mnt/build/cos17_prep/v6/kernel_work`　脚本：`/mnt/build/cos17_prep/v6/p12_scripts/kw_*_m1.*`
日志：`/mnt/build/cos17_prep/stage6_v6_out/logs/{m1_1a_findings.log,m1_build_verify.log,m1_finish_image.log,m1_make_boot.log,kw_m1_run.log,kw_m1_build.log,kw_m1_olddefconfig.log}`

## 0. 交付物（仅两件，单独 fastboot 试刷）

| 文件 | 精确字节 | SHA-256 |
|---|---|---|
| `stage6_v6_out/m1/boot_v6.img`（同 `images/boot_v6.img`） | 67,108,864 | `fc71ba2d6d8cea6e8547c6ec10727728dd9feabff8900c2d37f9b3cba6163e78` |
| `stage6_v6_out/m1/vbmeta_v6.img`（同 `images/vbmeta_v6.img`） | 65,536 | `b08689c50acaae91c6a246c374f7d2e0e2e61e2b5e29ff24bc71a40687e54177` |

- `boot_v6.img`：kernel_size=22,614,982（新编 `Image.gz`，`Image` sha256 `d9e542232c3b70c55388b038a01dedeed6d025ae5fd2bc0567e1c573b5dab0db`）、ramdisk 1,457,206（沿用 boot_v5，permissive + adb_keys）、dtb 333,826（新编，含 ramoops）、os_version 17.0.0、os_patch 2026-06、cmdline 与 boot_v5 完全一致。
- AVB：`add_hash_footer` partition_size=67,108,864 / original image size 24,416,256；boot digest=`75b0dcdac75c82314a5f814f45f3f2a2f7a083fb84d35442847d0c4040f562d0`，`vbmeta_v6.img` 中 boot 描述符 digest 完全一致（`AVB_BOOT_VBMETA_MATCH=yes`），dtbo 描述符 digest 保持 `a1075f0b3193fa0fd785c46e73be651a128236dd47f0cea678317aed105386c1`。
- 备份：旧的 12:33 hotfix boot/vbmeta 已备份为 `work/boot_v6_hotfix_1233.img` / `work/vbmeta_v6_hotfix_1233.img`；`system.img`/`vendor_v6.img` 未改动（维持 12:44/12:45 重封版本）。

## 1. 1A 根因定位：`boot_v6.img` 卡第一屏

只读比对 `boot_v5.img`（可开机）与 `boot_v6.img`（11:24 P2 构建，实机卡第一屏）与 avium17 原始产物：

1. **打包/头部全部一致**：`unpack_bootimg` 显示 header_version 2、kernel/ramdisk/dtb 加载地址、cmdline、os_version/os_patch 完全相同；ramdisk md5 相同（`280f9431…`）；dtb md5 相同（`7a5a844f…`）。
2. **工具链一致（kw_build.sh 严格使用 clang-r596125）**：
   - `kw_build.sh` PATH 首位 `/mnt/build/avium17/prebuilts/clang/host/linux-x86/clang-r596125/bin`；实测 `which clang` 即该路径，`clang --version` = `Android (15071444, +pgo, +bolt, +lto, +mlgo, based on r596125) clang version 22.0.2 ... LLD 22.0.2`；
   - 内核 `compile.h` 的 `LINUX_COMPILER` 与 boot_v5 内核 `Linux version` 串内编译器串完全一致；逐对象 `.o.cmd` 命令参数（`--target=aarch64-linux-android -fintegrated-as ...`）除 `ccache` 前缀与路径外逐项相同；`link-vmlinux.sh`/`ld.lld` 参数（`-mllvm -import-instr-limit=5 -z norelro --fix-cortex-a53-843419 ...`）完全相同。
3. **关键发现：boot_v5 内核 = avium17 原始 Image 仅 3 字节不同**：
   - `cmp -l avium17/.../KERNEL_OBJ/arch/arm64/boot/Image boot_v5的Image` 仅 3 字节：offset 50192287/50192290/50192292，即 `init_uts_ns.name.release` 数据数组中的 `4.19.325`→`5.10.225`（`4→5`、`9→0`、`3→2`）。
   - 即 **V5 是通过二进制补丁把编译期 `UTS_RELEASE` 字符串改成 `5.10.225-cip137-st21-perf-g85cf8d6b4972-dirty`，让全系统（含 init、system_server、zygote、vintf）`uname` 都看到 5.10.225**；`vermagic` 字面量（`4.19.325-... SMP preempt mod_unload modversions aarch64`）与 `linux_banner` 保持 4.19.325 不动，因此 vendor 模块 vermagic 校验照常通过。
4. **V6-P2 原始构建（11:24）偏离 V5 模型**：把「全局字符串补丁」改成了 4 个源文件运行时补丁（`kernel/sys.c` newuname / `utsname_sysctl.c` / `fs/proc/version.c` / `utsname.h`，按 uid 0/1000 且非 zygote/settings 才返回 5.10.225），并改了 `zram_drv.c` 默认压缩器为 `zstd`。该版本实机卡第一屏（无用户态日志阶段 = 早期引导阶段）。
5. **12:33 hotfix 构建同样偏离**：把 UTS 补丁整体 `checkout` 回退（`nm`/`strings` 已无 `op46b1_uts_spoof_wanted`，Image 中**没有任何** `5.10.225` 字符串，只有 4.19.325），只有 `CONFIG_NET_SCH_FQ_CODEL=y` + zram 默认 zstd → 同样不符合已证实可启动的 V5 模型（V5 系统须看到 5.10.225）。
6. **排除项**：11:24 上传包 `vendor_boot_vbmeta.zip` 内 boot 与 vbmeta 的 AVB digest 一致（`bc9dc9dd…` 对 `bc9dc9dd…`），排除「包内 boot/vbmeta 不配对」；.config 与 avium17 参考配置 diff 仅 `CONFIG_NET_SCH_FQ_CODEL=y`；源码 diff 仅 zram 一行。
7. **结论**：卡第一屏根因锁定在 **早期引导阶段的 UTS 版本伪装实现方式偏离**（V5 已验证的全局 `init_uts_ns.name.release` 二进制补丁被替换为运行时 uid 过滤补丁，随后又被完全回退），叠加 zram 默认压缩器改动。M1 修复策略：**完全回归 V5 的全局 5.10.225 数据补丁（同一套 3 字节改法）**，仅额外加「Settings 进程单独返回真实 4.19.325」的极小钩子；zram 默认压缩器恢复为与 avium17 原始一致的 `lzo-rle`（zstd 支持仍编译在内核中，M2 在用户态写 `comp_algorithm` 启用）。

> 关于 Settings 显示真实内核的可行性已用反编译实证：ColorOS 17 `OplusKernelVersionPreferenceController.getStatusText()` 在 Settings 进程内直接调用 `android.system.Os.uname()` 读 `StructUtsname.release`（`dexdump` 结果：`invoke-static {}, Landroid/system/Os;.uname:()Landroid/system/StructUtsname;` → `iget-object release`），另一分支走 `DeviceInfoUtils.getFormattedKernelVersion`。因此按进程 `comm`（`com.android.settings` 截断为 15 字符 `com.android.set`）在 `newuname` / `/proc/version` / `osrelease` 返回真实 `4.19.325-…` 即可生效，无需依赖 zygote 的 Java 属性。

## 2. M1 内核改动清单（相对 avium17 源码）

源码 patch（`kw_patch_m1.py`，均已按 diff 核对）：
- `kernel/sys.c`：`DECLARE_RWSEM(uts_sem);` 后新增 `bool op46b1_uts_is_settings(void)`（仅判断 `current->comm` 前缀 `com.android.set`）；`SYSCALL_DEFINE1(newuname)` 在 `copy_to_user` 前，若 Settings 且 release 以 `5.10.225` 开头则改写为 `4.19.325`。
- `include/linux/utsname.h`：声明 `extern bool op46b1_uts_is_settings(void);`。
- `kernel/utsname_sysctl.c`：`proc_do_uts_string` 读 `osrelease` 时对 Settings 做同样改写。
- `fs/proc/version.c`：`version_proc_show` 对 Settings 做同样改写（`relbuf[65]`）。
- `drivers/power/reset/msm-poweroff.c`：`static int download_mode = 1;` → `= 0;`（probe 时 `set_dload_mode(0)` + `scm_disable_sdi()`；panic/restart 时 `download_mode && (in_panic || restart_mode==RESTART_DLOAD)` 恒 0 → 不再写 EDL download cookie，杜绝 panic 后重启进 900E download 模式；原 `msm_poweroff.download_mode` 参数接口保留）。
- `drivers/block/zram/zram_drv.c`：`default_compressor` 恢复 `"lzo-rle"`（与 avium17 原树逐字节一致）。

`.config`（`olddefconfig` 后实测，vs avium17 参考配置的差异）：
```
CONFIG_NET_SCH_FQ_CODEL=y      （原有要求）
CONFIG_VSOCKETS=y              （新增）
CONFIG_VSOCKETS_DIAG=y         （新增，默认 y）
CONFIG_ZRAM=y / CONFIG_CRYPTO_ZSTD=y / CONFIG_ZSTD_COMPRESS=y / CONFIG_ZSTD_DECOMPRESS=y
CONFIG_PSTORE=y / CONFIG_PSTORE_CONSOLE=y / CONFIG_PSTORE_PMSG=y / CONFIG_PSTORE_RAM=y
CONFIG_KSU=y / CONFIG_CPU_BOOST=y / CONFIG_LTO_CLANG=y
```

编译后 Image 二进制补丁（`kw_finish_m1.py`）：
- 用 `nm vmlinux` 计算 `init_uts_ns - _text + 0x86` = `0x2fde10e`；全 Image 共 6 处 release 字符串（2 个 `/lib/firmware/...` 路径、1 个 `linux_banner`、1 个 `vermagic`、1 处 `...4.19.325...` 其他、1 处零填充的 `init_uts_ns.name.release` 数据数组），脚本断言唯一「前后 8 字节为 0」的候选恰为 `0x2fde10e` 且等于符号推算值，然后按 V5 相同 3 字节改法把该数组改为 `5.10.225-cip137-st21-perf-g85cf8d6b4972-dirty`。
- 校验：补丁后 `5.10.225-cip137-...` 出现次数=1（与 boot_v5 一致），`4.19.325` 剩 5 处（含 `vermagic ... SMP preempt mod_unload modversions aarch64` 与 `Linux version 4.19.325...` 原样保留，保证 vendor `.ko` vermagic 校验不变）。
- 随后按 kbuild 同参数（gzip level 9, mtime 0）重压 `Image.gz`：22,614,982 B。

DTB（按用户要求不沿用未改 dtb）：
- 由内核源码现编 `arch/arm64/boot/dts/qcom/sdm710-OP46B1.dtb`（333,826 B，md5 `7a5a844f7e1fc5de0af6cb4c810b1ec5`，与 avium17 DTB_OBJ 产物及 boot_v5 dtb 字节一致——因当前源码 DTS 已含 ramoops 节点）；
- 打包后 `unpack_bootimg --boot_img boot_v6.img` + `dtc -I dtb -O dts` 反编译实证（`FINAL_BOOT_DTB_HAS_RAMOOPS=yes`）：
```
15097:		ramoops@b7e00000 {
15098-			compatible = "ramoops";
15099-			reg = <0x00 0xb7e00000 0x00 0x400000>;
15100-			record-size = <0x40000>;
15101-			console-size = <0x40000>;
15102-			ftrace-size = <0x40000>;
15103-			pmsg-size = <0x200000>;
15104-		};
```

## 3. 内核 7 项能力验收表

| # | 项 | 结果 | 实证/说明 |
|---|---|---|---|
| 1 | `binder_freeze` | ✅ 在 | `drivers/android/binder.c` L5165 `binder_ioctl_freeze`、L5213 `binder_ioctl_get_freezer_info`、L5361 `case BINDER_FREEZE`、L5421 `case BINDER_GET_FROZEN_INFO`；`include/uapi/linux/android/binder.h` L298/299 定义两个 ioctl；`CONFIG_ANDROID_BINDER_IPC=y`。LTO 把 static helper 内联进 `binder_ioctl`（无独立符号），ioctl 分支已编入 |
| 2 | UTS 5.10 伪装 | ✅（M1 设计） | 全局 `init_uts_ns.name.release` 二进制补丁 = 5.10.225（与可启动 boot_v5 完全同法）；Settings 进程（comm `com.android.set`）在 `newuname`/`/proc/version`/`osrelease` 得到真实 `4.19.325-cip137-…`；`nm vmlinux` 有 `T op46b1_uts_is_settings`；`compile.h`：`#3 SMP PREEMPT Mon Dec 28 16:05:04 UTC 2026` |
| 3 | `CONFIG_NET_SCH_FQ_CODEL=y` | ✅ | `.config` 确认，vmlinux `System.map` 含 `codel_get_enqueue_time` 等符号 |
| 4 | ZRAM zstd 支持 | ✅ 支持保留；默认值回退 lzo-rle | `CONFIG_CRYPTO_ZSTD=y`、`CONFIG_ZSTD_COMPRESS/DECOMPRESS=y`；`zcomp.c backends[]` 含 zstd（`#if IS_ENABLED(CONFIG_CRYPTO_ZSTD)`）；`vmlinux strings` zstd 命中 182 处。默认压缩器恢复 `lzo-rle`（与 V5 一致）以消除首个验证镜像的额外变量；M2 用 init 写 `/sys/block/zram0/comp_algorithm` = zstd 并在配置 swapon 时生效 |
| 5 | `devfreq_boost` | ⚠️ N/A（源树无此驱动） | 全树无 `devfreq_boost`/`DEVFREQ_BOOST` 文件、Kconfig、符号；检索确认它是 kerneltoast 的社区外置驱动（XDA OnePlus 内核常见 `/sys/module/devfreq_boost/parameters/devfreq_input_boost_duration_ms` 等，含 DDR/GPU 输入/唤醒 boost），不在本 CAF 4.19.325 sdm710 树中。保留现有等价能力：`CONFIG_CPU_BOOST=y`（触摸 input boost 驱动）、`CONFIG_CPU_FREQ_GOV_*`、`drivers/devfreq` governors（msm-adreno-tz 等）。不引入来路不明补丁；M2 触摸升频/前台 UI 保大核用原生 cpu_boost/cpuset/schedtune/PowerHAL 落地 |
| 6 | `CONFIG_VSOCKETS=y` | ✅ | `.config`：`CONFIG_VSOCKETS=y`、`CONFIG_VSOCKETS_DIAG=y`；`nm vmlinux`：`__vsock_create`、`vsock_proto`、`vsock_diag_init` 等已链入。用于消除 traced 缺 AF_VSOCK（errno 97）每 5s 崩溃及 `flags_health_check UPDATABLE_CRASHING` |
| 7 | ramoops dtb + `download_mode=0` | ✅ | 源码新编 dtb 含 `ramoops@b7e00000`（reg 0xb7e00000+4MB，record/console/ftrace 0x40000，pmsg 0x200000），`CONFIG_PSTORE_RAM/CONSOLE/PMSG=y`；打包后 `unpack_bootimg`+`dtc` 再次确认（见上）。`msm-poweroff.c` `download_mode=0`（源码 L65）；panic 重启不再置 EDL cookie，避免进 900E（同时保留 panic 正常重启，便于读 ramoops） |

## 4. 刷机命令（必须两件一起刷，均取自 `/mnt/build/cos17_prep/stage6_v6_out/m1/`）

```powershell
# 本地 scp 拉取（示例）：
# scp -i <REDACTED_KEY_FILE> azureuser@<BUILD_HOST_IP>:/mnt/build/cos17_prep/stage6_v6_out/m1/{boot_v6.img,vbmeta_v6.img} .
fastboot flash boot boot_v6.img
fastboot --disable-verity --disable-verification flash vbmeta vbmeta_v6.img
fastboot reboot
```
（只刷 boot 不刷 vbmeta 或两文件不同批，AVB digest 可能不匹配；务必用同一 `m1/` 目录的两件，SHA-256 见上/`SHA256SUMS.txt`。测试期保留调试 ADB：`ro.adb.secure=0`、`ro.debuggable=1`、zz rc `start adbd` 均未动；`vendor.usb.use_gadget_hal=1` 已恢复并核对。）

## 5. M1 实机验收 checklist（请逐条反馈结果）

1. **过第一屏并进入系统**（主要目标）；记录开机耗时。
2. `adb shell uname -r` → 期望 `5.10.225-cip137-st21-perf-g85cf8d6b4972-dirty`
3. 设置 → 关于本机 → 版本信息 → 内核版本 → 期望显示 `4.19.325-cip137-st21-perf-g85cf8d6b4972-dirty`（真实值）
4. `adb shell cat /sys/module/msm_poweroff/parameters/download_mode` → 期望 `0`
5. `adb shell ls -l /sys/fs/pstore/` → 期望看到 `console-ramoops-0`、`pmsg-ramoops-0`（如为空请反馈 `dmesg | grep -i -E "ramoops|pstore"`）
6. `adb shell dmesg | grep -i vsock` 或 `logcat -d | grep -i vsock`：确认 traced 的 errno 97 / `UPDATABLE_CRASHING` 消失；开机时间对比 89.3s
7. 插卡开 4G 数据测试：若仍崩溃重启，重启后 `adb root; adb shell cat /sys/fs/pstore/console-ramoops-0 > ramoops.txt` 回传 panic 栈（现在 `download_mode=0` 不会再卡 900E download mode，重启后设备会正常开机并可读 ramoops）
8. 反馈：开机日志 (`adb logcat -b all -d` / `dmesg`) 中任何 `op46b1_uts_is_settings` 相关或 panic/oops 异常

## 6. 未闭环 / 说明

- 本报告只交付 M1 内核两件套；`system.img`/`vendor_v6.img` 保持 12:44/12:45 重封版本未再重打（等 M1 实机确认后再进入 M2 全量用户态修复与门禁打包）。
- `devfreq_boost` 为本树缺失的外置驱动，已如实记录，不伪造启用；后续若需要可单独评估移植风险。
- 设备端结果（过屏、uname/Settings 显示、ramoops、vsock、4G）需用户实机验证；本报告仅含可静态验证证据。

（M1 报告结束）