# STAGE 6 — V6-M1.1 深度对比 + B0 零改动基线报告（卡第一屏严格二分）

日期：2026-12-28（UTC）　构建机：AviumUI-1（azureuser@<BUILD_HOST_IP>）
路径：`/mnt/build/cos17_prep`（B）；B0 工作区 `B/v6/kernel_b0_work`；B0 交付 `B/stage6_v6_out/b0/`
日志：`B/stage6_v6_out/logs/{kw_b0_run.log,kw_b0_build.log,kw_b0_finish.log,kw_b0_make_boot.log}`；本机对比输出：`/home/user/work/p12/m1/deep_cmp_1.txt`、`deep_cmp_2.txt`

## 0. 交付物（B0：0 源码 / 0 配置改动基线）

| 文件 | 精确字节 | SHA-256 |
|---|---|---|
| `stage6_v6_out/b0/boot_b0.img` | 67,108,864 | `5318c11818a5218ec1b909db959604a9e3f3cb8c3bfd9831e76a42c1dce693e2` |
| `stage6_v6_out/b0/vbmeta_b0.img` | 65,536 | `9a3023307690df62988b369b5a2c0e9744496086b2e3aa9297835f3fab616522` |

- B0 内核 `Image.gz`：22,560,591 B，sha256 `6bf085c7d517d4fa894a73dd22fe61811fffc194ee28b440a13556540aa9c172`；解压 `Image`：53,868,568 B（与 boot_v5 同尺寸），ARM64 header `text_offset=0x80000, image_size=0x3d2d000, flags=0xa, magic='ARMd'`（**image_size 与 boot_v5 的 0x3d2d000 完全一致**；M1 为 0x3d2f000）；仅做与 boot_v5 相同的 3 字节 `init_uts_ns.name.release` 补丁（`0x2fddf9e`，`4.19.325`→`5.10.225`；5.10.225 出现 1 次、4.19.325 余 5 次：2 firmware 路径 + linux_banner + vermagic + 1 其他；`vermagic ... SMP preempt mod_unload modversions aarch64` 保持 4.19.325）。
- B0 打包：ramdisk 1,457,206 B（md5 `280f9431c6276360ff741ac426920179`，=boot_v5）、dtb 333,826 B（md5 `7a5a844f7e1fc5de0af6cb4c810b1ec5`，=boot_v5）、cmdline/os_version/page size/各 offset 与 boot_v5 完全相同；`unpack_bootimg` 解出后 `dtc` 反编译确认 dtb 含 `ramoops@b7e00000`（`compatible="ramoops"`, reg 4MB, record/console/ftrace 0x40000, pmsg 0x200000）。
- AVB：Original image size 24,358,912；boot digest=`b131954c23054a1e5cfa7580e90aaeafe7f94f30693297e16e2e54b3a4df2297`，`vbmeta_b0.img` 内 boot 描述符 digest 一致（`AVB_BOOT_VBMETA_MATCH=yes`），dtbo 描述符 `a1075f0b…` 未变。

B0 构建严格性：
- 源码：`rsync -a` 拷自 `avium17/kernel/oppo/sdm710`（最初排除 `.git`，后补回 `KernelSU/.git` 与根 `.git` 以保证 BakaSU Kbuild 检查与 `scripts/setlocalversion` 生成同款 `-g85cf8d6b4972-dirty`）；`diff -rq --no-dereference --exclude=.git` → **SRC_IDENTICAL=yes**，`0 行修改`。
- `.config`：直接复制 `avium17/out/target/product/OP46B1/obj/KERNEL_OBJ/.config`（170,919 B，sha256 `dec9b7794d037cc816c2a47a0b1fad321ed0bb46fc377c179a6ccec469e305a4`），编译后 `cmp` → **CONFIG_IDENTICAL=yes**（`0 项配置修改`），未做任何 olddefconfig/merge。
- 编译变量：按 avium17 AOSP（Lineage kernel.mk + BoardConfigKernel.mk）原样复现（详见第 3 节）。
- 编译后对象命令核验：`init/.calibrate.o.cmd`、`kernel/sched/.walt.o.cmd`、`kernel/time/.timer_list.o.cmd` 三个 `.cmd` 与 avium17 KERNEL_OBJ 对应文件做路径归一化后 **逐 token（含顺序）完全一致**（112/110/110 tokens，含 `--target=aarch64-linux-android` + `--target=aarch64-linux-gnu` 两条与 `-fintegrated-as`）。

## 1. 第 1 步：avbtool / unpack_bootimg 全字段对比（boot_v5 vs boot_v6-M1）

### avbtool info_image
| 字段 | boot_v5.img | boot_v6.img（M1） |
|---|---|---|
| Footer version | 1.0 | 1.0 |
| Image size | 67,108,864 | 67,108,864 |
| Original image size | 24,367,104 | 24,416,256 |
| VBMeta offset / size | 24,367,104 / 704 | 24,416,256 / 704 |
| Algorithm / Flags | NONE / 0 | NONE / 0 |
| Hash descriptor | Partition boot / Image Size 24,367,104 / sha256 / Salt `a8252e34…` / Digest `430a2c48…` | Partition boot / Image Size 24,416,256 / sha256 / Salt `88abdf00…` / Digest `75b0dcda…` |
| Props | os_version=17；fingerprint=OPPO/PCAM00/OP46B1:11/RKQ1.201217.002/1736421576479:user/release-keys | 同左 |

（Salt 为 avbtool 随机值，非问题；两者 boot digest 均与各自 vbmeta 中 boot 描述符一致。）

### unpack_bootimg 全字段
| 字段 | boot_v5.img | boot_v6.img（M1） | 判定 |
|---|---|---|---|
| boot magic | ANDROID! | ANDROID! | 同 |
| kernel_size | 22,567,097 | 22,614,982 | 仅内核不同 |
| kernel load addr | 0x00008000 | 0x00008000 | 同 |
| ramdisk size / load addr | 1,457,206 / 0x01000000 | 1,457,206 / 0x01000000 | 同（md5 相同） |
| second size / addr | 0 / 0x0 | 0 / 0x0 | 同 |
| tags load addr | 0x00000100 | 0x00000100 | 同 |
| page size | 4096 | 4096 | 同 |
| os version / patch level | 17.0.0 / 2026-06 | 17.0.0 / 2026-06 | 同 |
| header version | 2 | 2 | 同 |
| product name | （空） | （空） | 同 |
| cmdline | `androidboot.configfs=true androidboot.console=0 androidboot.hardware=qcom androidboot.usbcontroller=a600000.dwc3 ehci-hcd.park=3 kpti=off loop.max_part=7 lpm_levels.sleep_disabled=1 msm_rtb.filter=0x237 printk.devkmsg=on service_locator.enable=1 androidboot.init_fatal_reboot_target=recovery androidboot.selinux=permissive` | 完全相同 | 同 |
| additional cmdline | （空） | （空） | 同 |
| recovery dtbo size/offset | 0 / 0x0 | 0 / 0x0 | 同 |
| boot header size | 1660 | 1660 | 同 |
| dtb size / addr | 333,826 / 0x0000000001f00000 | 333,826 / 0x0000000001f00000 | 同（md5 相同） |

结论：**打包头部/偏移/ramdisk/dtb/cmdline 完全一致**，唯一差异仅在 kernel 字段。

## 2. 第 2 步：解包 kernel 文件对比

| 检查 | boot_v5 | boot_v6(M1) |
|---|---|---|
| `ls -l kernel` | 22,567,097 | 22,614,982 |
| `file kernel` | `gzip compressed data, max compression, from Unix, original size modulo 2^32 53868568` | 同左（仅缺 "from Unix"，因 Python gzip 重压 mtime=0；gzip 头差异无关） |
| gzip 校验 | `gzip -t` OK；单 member，`unused_data=0`，`eof=True` | 同左（单 member，无尾随数据） |
| 解压后 Image 大小 | 53,868,568 | 53,868,568 |
| tail 64B | 结尾 `ff ff ff ff ff ff ff ff`（非 FDT 0xd00dfeed） | 同左 → **两者均为纯 `Image.gz`，均未附加 dtb**（header v2 的 dtb 独立存放） |
| Image 前 64B hexdump | `00 00 b6 14 00 00 00 00 | 00 00 08 00 00 00 00 00 | 00 d0 d2 03 00 00 00 00 | 0a 00 ... | ... | 41 52 4d 64` | `00 00 b6 14 ... | 00 00 08 00 ... | 00 f0 d2 03 00 00 00 00 | 0a 00 ... | 41 52 4d 64` |
| ARM64 header 解析 | code0=0x14b60000, code1=0, text_offset=0x80000, image_size=0x3d2d000, flags=0xa, magic='ARMd' | code0=0x14b60000, code1=0, text_offset=0x80000, image_size=0x3d2f000, flags=0xa, magic='ARMd' |
| 与 avium17 原 Image 关系 | **仅 3 字节**（offset 50192287/50192290/50192292 = `init_uts_ns.name.release` 4.19.325→5.10.225） | 大量差异（M1 源码补丁 + 编译参数差异，详第 3 节） |

两者 Image 头部均正常（ARM64 魔数 `ARMd`、text_offset 0x80000、flags 0xa 合理），无 Image.gz-dtb 混装问题。

## 3. 第 3 步：源码树 / avium17 实际 make 变量 / 关键差异（Smoking Gun）

### 3a 源码树对比（kernel_work vs avium17）
- `diff -rq --no-dereference --exclude=.git avium17/kernel/oppo/sdm710 v6/kernel_work/kernel`：仅 5 个文件不同——M1 的 5 个修改：`drivers/power/reset/msm-poweroff.c`、`fs/proc/version.c`、`include/linux/utsname.h`、`kernel/sys.c`、`kernel/utsname_sysctl.c`（其余 zram 已恢复与 avium17 一致）。
- `git status --short --ignored`：两边 pre-existing 的 avium17 修改完全一致（`arch/arm64/boot/dts/qcom/sdm710-OP46B1.dts`、`arch/arm64/configs/vendor/oplus/OP46B1.config`、`drivers/Kconfig`、`drivers/Makefile`、`fs/exec.c`、`fs/open.c`、`fs/stat.c`、`kernel/reboot.c`，以及未跟踪 `KernelSU/`、`drivers/kernelsu`、`fs/sus_su.c`、`include/linux/sus_su.h`）；KernelSU 内容 diff 无差异 → **无隐藏差异**。

### 3b avium17 实际内核 make 变量（来源：`vendor/lineage/build/tasks/kernel.mk` + `vendor/lineage/config/BoardConfigKernel.mk` + `device/oppo/OP46B1/BoardConfig.mk`）
BoardConfig：`TARGET_KERNEL_CLANG_COMPILE := true`、`TARGET_KERNEL_CLANG_VERSION := r596125`、`BOARD_KERNEL_IMAGE_NAME := Image.gz`、`TARGET_KERNEL_CONFIG := vendor/sdm670-perf_defconfig vendor/oplus/sdm710-common.config vendor/oplus/OP46B1.config`。
BoardConfigKernel.mk / kernel.mk 得到的实际变量：
- `KERNEL_MAKE_CMD = prebuilts/build-tools/linux-x86/bin/make`
- `KERNEL_MAKE_FLAGS`：
  - `-j$(nproc)`（=4）
  - `DTC_EXT=/mnt/build/avium17/out/host/linux-x86/bin/dtc`（仅 dtbs 用）
  - `HOSTCFLAGS="-I/usr/include -I/usr/include/x86_64-linux-gnu"`、`HOSTLDFLAGS="-L/usr/lib/x86_64-linux-gnu -L/usr/lib64 -fuse-ld=lld"`
  - `HOSTAR=<clang>/bin/llvm-ar`、`HOSTCC=<clang>/bin/clang`、`HOSTLD=<clang>/bin/ld.lld`、`HOSTCXX=<clang>/bin/clang++`
  - `LD=<clang>/bin/ld.lld`、`AR=<clang>/bin/llvm-ar`
  - **`LLVM=1 LLVM_IAS=1`**
  - `LZ4=<av>/prebuilts/kernel-build-tools/linux-x86/bin/lz4`、`LEX=<av>/prebuilts/build-tools/linux-x86/bin/flex`、`YACC=…/bison`、`M4=…/m4`、`PAHOLE=…/pahole`、`LIBCLANG_PATH=<clang>/lib`
- 目标参数（internal-make-kernel-target）：
  `make $(KERNEL_MAKE_FLAGS) -C kernel/oppo/sdm710 O=<KERNEL_OBJ> ARCH=arm64 CROSS_COMPILE="<av>/prebuilts/gcc/linux-x86/aarch64/aarch64-linux-android-4.9/bin/aarch64-linux-android-" CROSS_COMPILE_ARM32="<av>/prebuilts/gcc/linux-x86/arm/arm-linux-androideabi-4.9/bin/arm-linux-androidkernel-" CROSS_COMPILE_COMPAT="（同上 arm 路径）" CLANG_TRIPLE=aarch64-linux-gnu- CC="ccache clang" LD=ld.lld Image.gz`
- 环境：`PATH=<clang>/bin:<gcc-aarch64-4.9>/bin:<av>/out/host/linux-x86/bin:<av>/prebuilts/tools-lineage/linux-x86/bin:<av>/prebuilts/build-tools/linux-x86/bin:<arm-4.9>/bin:$PATH`；`LD_LIBRARY_PATH=<clang>/lib64:…`；`HIP_PATH=none`、`PERL5LIB=<av>/prebuilts/tools-lineage/common/perl-base`、`BISON_PKGDATADIR=<av>/prebuilts/build-tools/common/bison`。
- 设备未覆写 `KERNEL_CLANG_TRIPLE` → 用 kernel.mk 默认 `CLANG_TRIPLE=aarch64-linux-gnu-`。

### 3c 对比我们此前 `kw_build.sh`（11:24 P2 / 12:33 hotfix / M1 均用它）——**发现唯一且关键的差异**
对 5 个对象（`init/.version.o.cmd`、`kernel/.sys.o.cmd`、`drivers/power/reset/.msm-poweroff.o.cmd`、`arch/arm64/kernel/vdso32/.vdso.o.cmd`、`fs/proc/.version.o.cmd`）做归一化命令 diff（去 `ccache`、路径替换为 `$SRC/$OUT/$CLANG`）：

| 对象 | token 数 KO/M1 | 仅 KO 有 | 仅 M1 有 |
|---|---|---|---|
| init/version.o | 112 / 112 | `--target=aarch64-linux-gnu` | （无） |
| kernel/sys.o | 110 / 110 | `--target=aarch64-linux-gnu` | （无） |
| msm-poweroff.o | 110 / 110 | `--target=aarch64-linux-gnu` | （无） |
| vdso32/vdso.o | 37 / 37 | `--target=aarch64-linux-gnu` | （无） |
| fs/proc/version.o | 110 / 110 | `--target=aarch64-linux-gnu` | （无） |

- 原内核命令里实际同时有两条：`--target=aarch64-linux-android`（来自 CROSS_COMPILE/CC）与 **`--target=aarch64-linux-gnu`（来自 CLANG_TRIPLE=aarch64-linux-gnu-，位于命令行最后，生效）**。
- 我们的 `kw_build.sh` 写了 **`CLANG_TRIPLE=aarch64-linux-android-`** → 命令行两条都是 `--target=aarch64-linux-android`，**生效 target = aarch64-linux-android**（缺 gnu）。其余 111/109 tokens 完全一致。
- 旁证：原内核/B0 的 `vmlinux` 大小 ≈683 MB（avium17: 683,063,496；B0: 683,214,384），而 android triple 的 3 个内核 vmlinux ≈779 MB（M1: 779,644,288），结构/调试信息/代码生成明显不同；B0 `Image` header `image_size=0x3d2d000` 与 boot_v5 一致，M1 为 `0x3d2f000`。
- 另外我们此前还缺少原构建中的 `LLVM=1 LLVM_IAS=1`、`CROSS_COMPILE_ARM32/CROSS_COMPILE_COMPAT`（32-bit vDSO 用 arm-linux-androidkernel-）、`HOSTCC/HOSTLD/HOSTAR/HOSTCXX=<clang>`、`LZ4/LEX/YACC/M4/PAHOLE/LIBCLANG_PATH` 等（单项 token 虽相似，但 B0 已全部按原样补齐）。
- `devfreq`/KSU 等源码无差异；`KernelSU/.git` 与根 `.git` 已补回 B0 源树（否则 BakaSU `Kbuild` submodule 检查报错、且 `scripts/setlocalversion` 会生成缺 `-g85cf8d6b4972-dirty` 的 release 串——本机首次 B0 编译已实际遇到，已修复）。

## 4. B0 与 boot_v5 的内核二进制关系（客观说明）
B0 = 原源码/原 .config/原 make 变量 + 同一 3 字节补丁。与 boot_v5 的 `Image` 展开逐字节比对仍有差异（16.1M 字节，起始 0x1018 为地址类指令差异，`image_size` 与段大小完全一致 0x3d2d000）：来源为两次独立编译的时间戳/版本串（`#1 SMP PREEMPT Mon Dec 28 16:42:22 UTC 2026` vs `#24 ... Dec 26 07:16:15 UTC 2026`）导致 LTO 后符号地址与相对编码整体平移，属编译非确定性/版本串差异，不是配置或源码差异（`.config` 编译后仍逐字节相同，对象命令逐 token 相同）。

## 5. B0 实机刷机与判定树
```powershell
scp -i <REDACTED_KEY_FILE> azureuser@<BUILD_HOST_IP>:/mnt/build/cos17_prep/stage6_v6_out/b0/{boot_b0.img,vbmeta_b0.img} .
fastboot flash boot boot_b0.img
fastboot --disable-verity --disable-verification flash vbmeta vbmeta_b0.img
fastboot reboot
```
（两件一起刷；SHA-256 见第 0 节 / `SHA256SUMS.txt`。）

- **若 B0 也卡第一屏**：→ 100% 不是 M1 改动，而是我们复现的编译/链接/打包链路与 avium17 原产仍有差异（下一步：用原构建系统在只读拷贝的 avium17 树上做 AOSP kernel 构建对照，或进一步核对 `ccache`/`PATH`/构建环境变量；注意原构建用 `CC="ccache clang"`、`out/host/linux-x86/bin` 在 PATH 中、`DTC_EXT` 等）。
- **若 B0 能过第一屏**：→ 100% 是 M1 的 4 项改动（VSOCKETS/VSOCKETS_DIAG 配置、UTS settings 钩子、`download_mode=0`、以及 zram 默认值恢复/`FQ_CODEL`）之一；下一步以 B0 为基座使用**正确 gnu triple 构建参数**逐项加回（B1-1 FQ_CODEL+binder_freeze；B1-2 VSOCKETS；B1-3 download_mode=0；B1-4 UTS settings hook；每步单独出 boot 二分）即可锁定并修复。

（报告结束）