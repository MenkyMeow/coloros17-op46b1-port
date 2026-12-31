#!/usr/bin/env bash
exec 9>/tmp/vm_build.lock; flock -x 9
set -euo pipefail
B=/mnt/build/cos17_prep
IMG=$B/stage6_v6_out/images
AV=/mnt/build/avium17
H=$AV/out/host/linux-x86/bin
REC=$AV/out/target/product/OP46B1/recovery.img
PT=$B/v6/win_platform_tools
STAGE=$B/stage6_v6_out/stage_m5_pkg
REL=$B/stage6_v6_out/release_v6_m5_rc
MIN=$B/stage6_v6_out/m5_boot_vbmeta

echo "=== Disk check before release ==="
df -h /mnt/build
AVAIL_KB=$(df -k /mnt/build | awk 'NR==2 {print $4}')
[ "$AVAIL_KB" -ge 15728640 ] || { echo "FAIL: /mnt/build free < 15GB"; exit 1; }

rm -rf "$STAGE" "$REL" "$MIN"
mkdir -p "$STAGE/platform-tools" "$REL" "$MIN"

echo "=== img2simg system.img ==="
"$H/img2simg" "$IMG/system.img" "$STAGE/system.img"
file "$STAGE/system.img" | grep -q "Android sparse image" || { echo "FAIL: system.img not sparse"; exit 1; }

echo "=== Copy images & platform-tools ==="
cp "$IMG/vendor_v6.img" "$STAGE/vendor_v6.img"
cp "$IMG/odm_v6.img" "$STAGE/odm_v6.img"
cp "$IMG/boot_m5.img" "$STAGE/boot_m5.img"
cp "$IMG/vbmeta_m5.img" "$STAGE/vbmeta_m5.img"
cp "$REC" "$STAGE/recovery.img"
cp "$PT/adb.exe" "$PT/fastboot.exe" "$PT/AdbWinApi.dll" "$PT/AdbWinUsbApi.dll" "$STAGE/platform-tools/"

echo "=== Generate GBK+CRLF 一键刷机.bat & README.txt ==="
python3 - "$STAGE" <<'PY'
import sys
from pathlib import Path

stage = Path(sys.argv[1])

bat_text = r'''@echo off
title OPPO Reno (OP46B1) ColorOS 17.0.2.300 V6-M5-RC 一键刷机工具
cd /d "%~dp0"
set "FB=%~dp0platform-tools\fastboot.exe"

echo ================================================================
echo   OPPO Reno (OP46B1 / PCAM00) ColorOS 17.0.2.300 V6-M5-RC
echo   一键 Fastboot 刷机工具 (自动调用内置 platform-tools)
echo ================================================================
echo.

if not exist "%FB%" (
    echo [错误] 未找到内置工具: %FB%
    echo 请确保已完整解压所有 7z 分卷到同一英文/短路径文件夹。
    pause
    exit /b 1
)

echo 正在检测 Fastboot 设备连接，请确保手机已进入 Fastboot 模式...
echo (进入方法: 关机后按住【音量减 + 电源键】直到出现 Fastboot 界面)
echo.
"%FB%" devices > "%TEMP%\op46b1_fb.txt" 2>&1
type "%TEMP%\op46b1_fb.txt"
findstr /i "fastboot" "%TEMP%\op46b1_fb.txt" >nul
if errorlevel 1 (
    echo.
    echo [错误] 未检测到 Fastboot 设备！
    echo 请检查: 1. 数据线是否插紧  2. 是否已安装 USB Fastboot 驱动  3. 手机是否在 Fastboot 模式
    del /q "%TEMP%\op46b1_fb.txt" 2>nul
    pause
    exit /b 1
)
del /q "%TEMP%\op46b1_fb.txt" 2>nul

echo.
echo 请选择刷机模式:
echo   [1] 全新安装 (从其他系统/官方 F.56 刷入，刷后自动进 Recovery 格式化 Data)
echo   [2] 保留数据覆盖升级 (仅从 V6 旧版升级，刷完 5 分区直接重启)
echo   [0] 退出
echo.
set /p "MODE=请输入选项编号 [1/2/0]: "

if "%MODE%"=="0" exit /b 0
if "%MODE%"=="1" goto CLEAN_FLASH
if "%MODE%"=="2" goto DIRTY_FLASH
echo [错误] 无效选项: %MODE%
pause
exit /b 1

:CLEAN_FLASH
echo.
echo [模式 1] 正在校验 6 个镜像文件是否齐全...
for %%F in (vbmeta_m5.img boot_m5.img recovery.img system.img vendor_v6.img odm_v6.img) do (
    if not exist "%%F" (
        echo [错误] 缺少镜像文件: %%F
        pause
        exit /b 1
    )
)
echo 校验通过，开始刷入 (请勿断开数据线)...
"%FB%" --disable-verity --disable-verification flash vbmeta vbmeta_m5.img || goto FAIL
"%FB%" flash boot boot_m5.img || goto FAIL
"%FB%" flash recovery recovery.img || goto FAIL
"%FB%" flash system system.img || goto FAIL
"%FB%" flash vendor vendor_v6.img || goto FAIL
"%FB%" flash odm odm_v6.img || goto FAIL
echo.
echo [成功] 6 个分区已全部刷入，正在自动重启进入 Recovery...
"%FB%" reboot recovery
echo.
echo ================================================================
echo   重要步骤 (必做):
echo   手机进入 Recovery 后，请手动选择:
echo     Factory reset -> Format data/factory reset -> Format data
echo   格式化完成后返回主菜单，点击 Reboot system now 重启系统！
echo   首次开机约需 3~5 分钟，请耐心等待。
echo ================================================================
pause
exit /b 0

:DIRTY_FLASH
echo.
echo [模式 2] 正在校验 5 个镜像文件是否齐全...
for %%F in (vbmeta_m5.img boot_m5.img system.img vendor_v6.img odm_v6.img) do (
    if not exist "%%F" (
        echo [错误] 缺少镜像文件: %%F
        pause
        exit /b 1
    )
)
echo 校验通过，开始覆盖升级 (保留数据，请勿断开数据线)...
"%FB%" --disable-verity --disable-verification flash vbmeta vbmeta_m5.img || goto FAIL
"%FB%" flash boot boot_m5.img || goto FAIL
"%FB%" flash system system.img || goto FAIL
"%FB%" flash vendor vendor_v6.img || goto FAIL
"%FB%" flash odm odm_v6.img || goto FAIL
echo.
echo [成功] 5 个分区升级完成，正在重启系统...
"%FB%" reboot
echo 首次开机约需 2~4 分钟，请耐心等待。
pause
exit /b 0

:FAIL
echo.
echo [失败] 刷入过程中发生错误，请截图报错信息并检查数据线/驱动。
echo 可尝试重新进入 Fastboot 后再运行本脚本。
pause
exit /b 1
'''

readme_text = '''================================================================
  OPPO Reno (OP46B1 / PCAM00) ColorOS 17.0.2.300 — V6-M5-RC
  小白刷机指南 & 已知说明
================================================================

一、适用机型与前提条件
1. 仅限 OPPO Reno 标准版 (OP46B1 / PCAM00, 骁龙 710, 6+128 / 6+256 / 8+256 通用)。
   存储与内存容量均为动态识别，未写死任何规格。
2. 必须已解锁 Bootloader (BL)，且底包建议为官方 ColorOS 11 F.56。
3. 请提前备份重要个人数据（全新安装会清空手机数据）。
4. 本包已内置精简版 Windows platform-tools (adb/fastboot)，无需配置环境变量。

二、安装 Windows Fastboot USB 驱动
1. 手机关机，按住【音量减 + 电源键】进入 Fastboot 模式，并用原装/可靠数据线连接电脑。
2. 打开电脑“设备管理器”，若看到带黄色感叹号的 “Android” 或 “OP46B1” 设备：
   - 右键 -> 更新驱动程序 -> 浏览我的电脑以查找驱动程序
   - 让我从计算机上的可用驱动程序列表中选取 -> Android Device -> Android Bootloader Interface
   - 如无 Google USB Driver，请先安装 Google USB Driver 或 OPPO 驱动。

三、开始刷机
1. 使用 7-Zip 右键解压 `cos17_op46b1_v6_m5_rc_fastboot_f56.7z.001` 到同一文件夹（建议纯英文路径）。
2. 双击运行文件夹内的 `一键刷机.bat`：
   - 选项 [1] 全新安装（从其他系统/官方 F.56 刷入）：
     自动刷入 vbmeta / boot / recovery / system / vendor / odm 共 6 个分区，
     完成后自动重启进 Recovery。请在 Recovery 中手动执行：
     Factory reset -> Format data/factory reset -> Format data
     然后再点击 Reboot system now 重启。
   - 选项 [2] 保留数据覆盖升级（从 V6 旧版升级）：
     自动刷入 vbmeta / boot / system / vendor / odm 共 5 个分区并直接重启。

四、首次开机与已知说明
1. 首次开机大约需要 3~5 分钟，请耐心等待。
2. 默认相机已绑定为 Aperture (org.lineageos.aperture)，支持调用前置升降摄像头与锁屏快捷入口。
   （ColorOS 17 原厂 OplusCamera 因与 4.19 老 Camera HAL 不兼容已移除。）
3. 独立“卡包”应用内的公交卡/门禁卡模拟因 4.19/OP46B1 缺少 eSE1 硬件 secure_element@1.x 服务，
   暂不可用；基础 NFC 读卡/写卡功能不受影响。
4. 本版本为 RC 验收版，保留调试 ADB (ro.adb.secure=0, ro.debuggable=1)。

五、常见报错排查
- 未检测到 Fastboot 设备：换 USB 2.0 接口/原装线，确认设备管理器驱动正常。
- 解压失败：请确保所有 `.7z.001` / `.002` / `.003` 分卷在同一目录且 SHA256 校验一致。
- 刷完卡开机画面：请确认全新安装时已在 Recovery 中执行过 Format data。
'''

bat_path = stage / "一键刷机.bat"
readme_path = stage / "README.txt"

bat_bytes = bat_text.replace("\r\n", "\n").replace("\n", "\r\n").encode("gbk")
readme_bytes = readme_text.replace("\r\n", "\n").replace("\n", "\r\n").encode("gbk")

bat_path.write_bytes(bat_bytes)
readme_path.write_bytes(readme_bytes)

# Hard encoding gate
raw = bat_path.read_bytes()
decoded = raw.decode("gbk")
assert not raw.startswith(b"\xef\xbb\xbf"), "UTF-8 BOM detected!"
assert b"\r\n" in raw, "Missing CRLF!"
assert b"\n" not in raw.replace(b"\r\n", b""), "Bare LF detected!"
assert "fastboot -w" not in decoded, "Forbidden fastboot -w detected!"
assert "%~dp0platform-tools\\fastboot.exe" in decoded, "Missing relative fastboot path!"
print(f"[GATE] 一键刷机.bat GBK+CRLF PASS ({len(raw)} bytes)")
print(f"[GATE] README.txt GBK+CRLF PASS ({len(readme_bytes)} bytes)")
PY

echo "=== Inner SHA256SUMS.txt ==="
(cd "$STAGE" && sha256sum system.img vendor_v6.img odm_v6.img boot_m5.img vbmeta_m5.img recovery.img 一键刷机.bat README.txt platform-tools/* > SHA256SUMS.txt)

echo "=== Pack 7z multi-volume (1400m) ==="
(cd "$STAGE" && 7z a -t7z -mx=3 -mmt=on -v1400m "$REL/cos17_op46b1_v6_m5_rc_fastboot_f56.7z" .)
echo "=== Verify 7z t ==="
7z t "$REL/cos17_op46b1_v6_m5_rc_fastboot_f56.7z.001" | tail -n 10

echo "=== Outer SHA256SUMS.txt ==="
(cd "$REL" && sha256sum cos17_op46b1_v6_m5_rc_fastboot_f56.7z.* > SHA256SUMS.txt)
cp "$STAGE/SHA256SUMS.txt" "$REL/INNER_SHA256SUMS.txt"

echo "=== Clean staging dir ==="
rm -rf "$STAGE"

echo "=== Pack minimal boot_vbmeta zip ==="
cp "$IMG/boot_m5.img" "$IMG/vbmeta_m5.img" "$MIN/"
(cd "$MIN" && sha256sum boot_m5.img vbmeta_m5.img > SHA256SUMS.txt && zip -j -0 cos17_op46b1_v6_m5_rc_boot_vbmeta.zip boot_m5.img vbmeta_m5.img SHA256SUMS.txt)
rm -f "$MIN/boot_m5.img" "$MIN/vbmeta_m5.img"
unzip -t "$MIN/cos17_op46b1_v6_m5_rc_boot_vbmeta.zip"
(cd "$MIN" && sha256sum cos17_op46b1_v6_m5_rc_boot_vbmeta.zip >> SHA256SUMS.txt)

echo "=== Disk check after release ==="
df -h /mnt/build
AVAIL_KB=$(df -k /mnt/build | awk 'NR==2 {print $4}')
[ "$AVAIL_KB" -ge 15728640 ] || { echo "FAIL: /mnt/build free < 15GB after release"; exit 1; }
echo "RELEASE_M5_DONE"
