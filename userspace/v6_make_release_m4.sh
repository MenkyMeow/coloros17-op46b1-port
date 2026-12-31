#!/usr/bin/env bash
# V6-M4-RC release builder: bundled Windows platform-tools + upgraded 一键刷机.bat + beginner README.txt -> 7z split (~1400m) + 7z t
set -euo pipefail
exec 9>/tmp/vm_build.lock; flock -x 9
B=/mnt/build/cos17_prep
IMG=$B/stage6_v6_out/images
M4B=$B/stage6_v6_out/m4_boot_vbmeta
PT=$B/v6/win_platform_tools
REL=$B/stage6_v6_out/release_v6_m4_rc
ST=$B/work/release_m4_stage
LOG=$B/stage6_v6_out/logs/m4_release_pack.log
mkdir -p "$REL"
rm -rf "$ST"; mkdir -p "$ST/platform-tools"

echo "=== [1] inputs ==="
ls -la "$IMG/system.img" "$IMG/vendor_v6.img" "$IMG/odm_v6.img" "$M4B/boot_m4.img" "$M4B/vbmeta_m4.img"
ls -la "$PT/"

echo "=== [2] sparse system.img (img2simg) ==="
img2simg "$IMG/system.img" "$ST/system.img"
python3 - "$ST/system.img" <<"PY"
import struct, sys
p = sys.argv[1]
with open(p, "rb") as f:
    m = struct.unpack("<I", f.read(4))[0]
print("sparse_magic=0x%08x" % m)
assert m == 0xED26FF3A, "not sparse!"
PY

cp -f "$IMG/vendor_v6.img" "$ST/vendor_v6.img"
cp -f "$IMG/odm_v6.img" "$ST/odm_v6.img"
cp -f "$M4B/boot_m4.img" "$ST/boot_m4.img"
cp -f "$M4B/vbmeta_m4.img" "$ST/vbmeta_m4.img"
cp -f "$PT/adb.exe" "$PT/fastboot.exe" "$PT/AdbWinApi.dll" "$PT/AdbWinUsbApi.dll" "$ST/platform-tools/"

echo "=== [3] upgraded 一键刷机.bat + beginner README.txt ==="
cat > "$ST/一键刷机.bat" <<"BAT"
@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "FB=%~dp0platform-tools\fastboot.exe"

if not exist "%FB%" (
    echo [错误] 未找到 platform-tools\fastboot.exe，请确保压缩包已完整解压到同一文件夹！
    pause
    exit /b 1
)

echo ============================================================
echo   OPPO Reno (OP46B1 / PCAM00) ColorOS 17.0.2.300 V6-M4-RC
echo   内置 Fastboot 工具，自动检测设备，一键完成刷机
echo ============================================================
echo.
echo [检测] 正在检查 Fastboot 设备连接状态...
"%FB%" devices | findstr /r "fastboot" >nul
if errorlevel 1 (
    echo.
    echo [未检测到设备] 请按以下步骤操作后重新运行本脚本：
    echo   1. 手机完全关机；
    echo   2. 同时按住【音量上键 + 电源键】进入 Fastboot 模式；
    echo   3. 使用数据线连接电脑 USB 接口（建议插主板后置 USB 口）；
    echo   4. 若设备管理器显示黄色感叹号，请参考 README.txt 安装 USB Fastboot 驱动。
    echo.
    pause
    exit /b 1
)
echo [已连接] 检测到以下设备：
"%FB%" devices
echo.
echo 按任意键开始刷入 V6-M4-RC（请勿拔线或断电）...
pause >nul

echo [1/5] 刷入 system (sparse EROFS) ...
"%FB%" flash system system.img
if errorlevel 1 goto fail
echo [2/5] 刷入 vendor (V6-M4) ...
"%FB%" flash vendor vendor_v6.img
if errorlevel 1 goto fail
echo [3/5] 刷入 odm (V6-M4) ...
"%FB%" flash odm odm_v6.img
if errorlevel 1 goto fail
echo [4/5] 刷入 boot (V6-M4-gnu 内核) ...
"%FB%" flash boot boot_m4.img
if errorlevel 1 goto fail
echo [5/5] 刷入 vbmeta (禁用 verity/verification) ...
"%FB%" --disable-verity --disable-verification flash vbmeta vbmeta_m4.img
if errorlevel 1 goto fail

echo.
echo ============================================================
echo   全部 5 个分区刷入成功！正在重启手机...
echo ============================================================
"%FB%" reboot
pause
exit /b 0

:fail
echo.
echo [刷机失败] 请检查数据线连接、Fastboot 驱动以及 README.txt 常见报错排查！
pause
exit /b 1
BAT

cat > "$ST/README.txt" <<"TXT"
======================================================================
  OPPO Reno 初代 (OP46B1 / PCAM00) ColorOS 17.0.2.300 V6-M4-RC 刷机指南
======================================================================

【一、刷机前准备】
1. 手机已解锁 Bootloader（BL），并且当前底包为 OPPO Reno 官方 ColorOS 11 F.56。
2. 电脑使用 Windows 10 / 11，将本压缩包分卷（.001/.002/.003...）放在同一目录，
   用 7-Zip 右键解压 .001 到纯英文路径（例如 D:\cos17_m4\）。
3. 本包已内置 platform-tools（adb.exe、fastboot.exe 等），无需配置环境变量。
4. 建议提前备份手机重要数据。

【二、如何安装 Windows Fastboot USB 驱动】
1. 手机进入 Fastboot 后连接电脑，右键“此电脑” -> “管理” -> “设备管理器”。
2. 若看到带黄色感叹号的 “Android” 或 “Fastboot” 设备：
   - 方法 A（推荐）：Windows 设置 -> Windows 更新 -> 高级选项 -> 可选更新 ->
     勾选 Google / Qualcomm Android Bootloader Interface 驱动并安装。
   - 方法 B：下载安装 Google USB Driver 或 OPPO 驱动工具包，手动“更新驱动程序”
     选择 “Android Bootloader Interface”。

【三、进入 Fastboot 并一键刷机】
1. 将手机完全关机。
2. 同时按住【音量上键 + 电源键】直到出现 Fastboot 界面（英文/兔子/绿字提示）。
3. 用原装或优质数据线将手机连到电脑（台式机建议插机箱背面 USB 2.0/3.0 口）。
4. 双击解压目录中的 “一键刷机.bat”。
5. 脚本会自动检测 fastboot 连接，按任意键等待 5 个分区全部刷入完成并自动重启。

【四、包内文件说明】
  system.img        V6-M4-RC system 分区（已转 Android sparse，含原签名软件商店）
  vendor_v6.img     V6-M4-RC vendor 分区（disable_ubwc、无重复杜比、eSE/OMAPI 声明）
  odm_v6.img        V6-M4-RC odm 分区（国内高速 GPS/SUPL/NTP、6GB 内存扩展配置）
  boot_m4.img       V6-M4-gnu 内核（修复插卡 CFI Panic、打通 HBM/DC、export /sys/kernel/oplus_display）
  vbmeta_m4.img     vbmeta（flags=3 禁用校验，boot + dtbo digest 已匹配）
  platform-tools\   精简版 Windows adb/fastboot 工具
  一键刷机.bat      自动寻址、自动检测设备的中文一键刷机脚本

【五、常见报错排查】
- 提示“未检测到设备”：确认手机在 Fastboot 模式；换数据线或 USB 口；重装 Bootloader 驱动。
- 刷入 system 时卡住或报 too large：确认使用原装数据线与 USB 2.0 接口，或重启手机回 Fastboot 重试。
- 首次开机较慢：新系统首次启动需优化应用，请耐心等待约 2~4 分钟。
- 校验文件完整性：在 PowerShell 执行 Get-FileHash -Algorithm SHA256 <文件名> 对比 SHA256SUMS.txt。
TXT

( cd "$ST" && sha256sum system.img vendor_v6.img odm_v6.img boot_m4.img vbmeta_m4.img "一键刷机.bat" README.txt platform-tools/adb.exe platform-tools/fastboot.exe platform-tools/AdbWinApi.dll platform-tools/AdbWinUsbApi.dll > SHA256SUMS.txt && cat SHA256SUMS.txt )

echo "=== [4] 7z split (~1400m per volume) ==="
rm -f "$REL"/cos17_op46b1_v6_m4_rc_fastboot_f56.7z*
7z a -t7z -mx=3 -mmt=on -v1400m "$REL/cos17_op46b1_v6_m4_rc_fastboot_f56.7z" "$ST"/* > "$LOG" 2>&1

echo "=== [5] 7z t integrity check ==="
7z t "$REL/cos17_op46b1_v6_m4_rc_fastboot_f56.7z.001" | tail -n 10

echo "=== [6] minimal m4_boot_vbmeta zip ==="
( cd "$M4B" && rm -f cos17_op46b1_v6_m4_rc_boot_vbmeta.zip && zip -0 -q cos17_op46b1_v6_m4_rc_boot_vbmeta.zip boot_m4.img vbmeta_m4.img SHA256SUMS.txt )

echo "=== [7] release SHA256SUMS & cleanup staging ==="
cp -f "$ST/SHA256SUMS.txt" "$REL/SHA256SUMS.txt"
( cd "$REL" && sha256sum cos17_op46b1_v6_m4_rc_fastboot_f56.7z.* >> SHA256SUMS.txt )
rm -rf "$ST"
ls -la "$REL" "$M4B"
df -h /mnt/build
echo "V6_M4_RELEASE_PACK_DONE"
