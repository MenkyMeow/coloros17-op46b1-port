#!/usr/bin/env bash
exec 9>/tmp/vm_build.lock; flock -x 9
set -euo pipefail
B=/mnt/build/cos17_prep
IMG=$B/stage6_v6_out/images
AV=/mnt/build/avium17
H=$AV/out/host/linux-x86/bin
REC=$AV/out/target/product/OP46B1/recovery.img
PT=$B/v6/win_platform_tools
STAGE=$B/stage6_v6_out/stage_m6_pkg
REL=$B/stage6_v6_out/release_v6_m6_rc

rm -rf "$STAGE" "$REL"
mkdir -p "$STAGE/platform-tools" "$REL"

echo "=== Disk check before release ==="
df -h /mnt/build
AVAIL_KB=$(df -k /mnt/build | awk 'NR==2 {print $4}')
[ "$AVAIL_KB" -ge 15728640 ] || { echo "FAIL: /mnt/build free < 15GB"; exit 1; }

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

echo "=== Generate GBK+CRLF 一键刷机.bat & README.txt (V6-M6-RC) ==="
python3 - "$STAGE" <<'PY'
import sys
from pathlib import Path

stage = Path(sys.argv[1])

bat_text = r'''@echo off
title OPPO Reno (OP46B1) ColorOS 17.0.2.300 V6-M6-RC 一键刷机工具
cd /d "%~dp0"
set "FB=%~dp0platform-tools\fastboot.exe"

echo ================================================================
echo   OPPO Reno (OP46B1 / PCAM00) ColorOS 17.0.2.300 V6-M6-RC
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
echo   [1] 全新安装 (从其他系统/官方 F.56 刷入，刷完需手动进 Recovery 格式化 Data)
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
echo ================================================================
echo   [成功] 6 个分区已全部刷入！
echo.
echo   重要提醒 (请勿直接开机):
echo   由于 OP46B1 Bootloader 不支持命令直接重启进 Recovery，
echo   请按照以下步骤手动进入 Recovery 并格式化数据分区:
echo.
echo   1. 直接在手机当前 Fastboot 界面，按【音量键】切换到 Recovery Mode，
echo      再按【电源键】确认进入。
echo      (如无法切换，可拔掉数据线长按电源键强制关机，
echo       然后按住【音量减 + 电源键】进入 Recovery)
echo   2. 进入 Recovery 后，依次选择:
echo      清除数据 / Wipe data -> 格式化数据分区 / Format data
echo   3. 格式化完成后，选择重启系统 (Reboot system now)。
echo   4. 首次开机大约需要 3-6 分钟，请耐心等待。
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
echo 校验通过，开始覆盖升级 (保留用户数据)...
"%FB%" --disable-verity --disable-verification flash vbmeta vbmeta_m5.img || goto FAIL
"%FB%" flash boot boot_m5.img || goto FAIL
"%FB%" flash system system.img || goto FAIL
"%FB%" flash vendor vendor_v6.img || goto FAIL
"%FB%" flash odm odm_v6.img || goto FAIL
echo.
echo [成功] 覆盖升级完成，正在重启系统...
echo (提示: 若从 M5.1 覆盖升级后仍看到红色 1 时钟，可执行一次:
echo   adb shell settings put system oneplus_red_one_enable 0)
"%FB%" reboot
pause
exit /b 0

:FAIL
echo.
echo [失败] 刷入过程中出现错误，请勿拔线，检查上方报错信息后重试！
pause
exit /b 1
'''

readme_text = '''================================================================
OPPO Reno (OP46B1 / PCAM00, SDM710) ColorOS 17.0.2.300 V6-M6-RC
================================================================

一、V6-M6-RC 核心修复内容
1. [Track A] 修复 VoLTE / IMS 崩溃循环 (替换为 Avium17 同源 libimsmedia_jni.so)
2. [Track A] 修复手机管家双崩溃 (恢复未修改官方签名 PhoneManager.apk，移除 flagship 潮汐引擎卡片)
3. [Track B] 修复光学屏下指纹高亮光斑 (persist.vendor.fingerprint.optical.iconnumber=1) 并补齐全部 22 个 ColorOS 17 指纹图标/按压动画包
4. [Track B] 彻底消除左上角假挖孔黑点 (Op46b1SystemUIOverlay.apk v2 覆盖透明 1x1 rounded_corner_top/bottom)
4b. [Track B] 3.5mm 有线耳机端到端核验 (event8 Headset Jack + config_useDevInputEventForAudioJack=true + AK4376 mixer_paths_mtp.xml)
5. [Track C] 根治抖音与系统预装 App 视频偏色 (仅针对 Venus/C2 解码输出禁用 UBWC，保留 UI RGBA UBWC 流畅度，并关闭 rotator UBWC)
6. [Track D] 全面去一加化 (system_ext/my_manifest/my_product/my_stock 全部切回 OPPO/OP46B1，删除写死 ro.oplus.ram/rom.size 支持 6+128/6+256/8+256 全 SKU)
7. [Track D] 恢复“关于本机”顶部 ColorOS 17 标志横幅 (保留原版签名 com.oplus.ota 并通过 component-override 禁用全部 5 个 receiver 与 14 个后台 service)
8. [Track D] 原生隐藏“口袋防误触模式”开关 (component-override XML) 并清理 5G 残留特性、售后提示、官方保修跳转与运营商遥测残留

二、刷机前准备
1. 电脑解压全部 7z 分卷 (.001/.002/...) 到同一短路径英文目录。
2. 确保手机已解锁 Bootloader，且底包为官方 ColorOS 11.1 F.56。
3. 手机关机后按住【音量减 + 电源键】进入 Fastboot 模式，连接电脑 USB。

三、刷机步骤
双击运行 一键刷机.bat:
- [1] 全新安装: 刷入 6 个分区 (含 recovery.img)，完成后请勿直接开机！
  请在手机 Fastboot 界面按音量键切换到 Recovery Mode 按电源键进入，
  执行 Wipe data -> Format data 后重启系统。
- [2] 保留数据覆盖升级: 仅从 V6 旧版升级使用，刷入 5 个分区后自动重启。
  提示: 若此前在 M5.1 开启/残留过红色“1”时钟，开机后执行一次:
  platform-tools\adb.exe shell settings put system oneplus_red_one_enable 0

四、严禁操作提醒
- 本机 Fastboot 不支持命令直接重启进入 Recovery，请务必在手机端手动按键进入 Recovery。
- 本脚本已移除危险的清空数据擦除参数，避免非 A/B 分区异常，请按提示在 Recovery 中执行 Format data。
- 刷机包内已内置精简 Windows platform-tools (adb/fastboot)。
'''

def write_gbk_crlf(path: Path, text: str):
    norm = text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\r\n")
    raw = norm.encode("cp936")
    path.write_bytes(raw)
    # Round-trip & constraint check
    chk = path.read_bytes()
    assert b"\r\n" in chk, f"{path.name}: missing CRLF"
    assert b"\n" not in chk.replace(b"\r\n", b""), f"{path.name}: bare LF found"
    dec = chk.decode("cp936")
    assert "fastboot -w" not in dec.lower(), f"{path.name}: forbidden fastboot -w"
    assert "fastboot reboot recovery" not in dec.lower(), f"{path.name}: forbidden fastboot reboot recovery"
    assert "reboot recovery" not in dec.lower(), f"{path.name}: forbidden reboot recovery"
    print(f"[GBK+CRLF OK] {path.name}: {len(chk)} bytes")

write_gbk_crlf(stage / "一键刷机.bat", bat_text)
write_gbk_crlf(stage / "README.txt", readme_text)
PY

echo "=== Validate 一键刷机.bat contains ZERO forbidden fastboot commands ==="
python3 - "$STAGE/一键刷机.bat" <<'PY'
import sys
txt = open(sys.argv[1], "rb").read().decode("cp936").lower()
assert "fastboot -w" not in txt
assert '"%fb%" -w' not in txt
assert "reboot recovery" not in txt
assert "reboot-recovery" not in txt
print("BAT_SAFETY_CHECK_PASS")
PY

echo "=== Inner SHA256SUMS.txt ==="
(cd "$STAGE" && sha256sum vbmeta_m5.img boot_m5.img recovery.img system.img vendor_v6.img odm_v6.img > SHA256SUMS.txt)

echo "=== Create 7z split archive (1400m/vol) ==="
7z a -t7z -mx=3 -v1400m "$REL/cos17_op46b1_v6_m6_rc_fastboot_f56.7z" "$STAGE/"*

echo "=== 7z test archive ==="
7z t "$REL/cos17_op46b1_v6_m6_rc_fastboot_f56.7z.001"

echo "=== Outer SHA256SUMS.txt & cleanup staging ==="
(cd "$REL" && sha256sum cos17_op46b1_v6_m6_rc_fastboot_f56.7z.* > SHA256SUMS.txt)
rm -rf "$STAGE"

ls -lh "$REL"
cat "$REL/SHA256SUMS.txt"
df -h /mnt/build
echo "=== RELEASE_M6_DONE ==="
