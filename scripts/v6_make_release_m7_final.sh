#!/usr/bin/env bash
exec 9>/tmp/vm_build.lock; flock -x 9
set -euo pipefail
B=/mnt/build/cos17_prep
IMG=$B/stage6_v6_out/images
AV=/mnt/build/avium17
H=$AV/out/host/linux-x86/bin
REC=$AV/out/target/product/OP46B1/recovery.img
PT=$B/v6/win_platform_tools
STAGE=$B/stage6_v6_out/stage_m7_final_pkg
REL=$B/stage6_v6_out/release_v6_m7_final

rm -rf "$STAGE" "$REL"
mkdir -p "$STAGE/platform-tools" "$REL"

echo "=== Disk check before release ==="
df -h /mnt/build
AVAIL_KB=$(df -k /mnt/build | awk 'NR==2 {print $4}')
[ "$AVAIL_KB" -ge 15728640 ] || { echo "FAIL: /mnt/build free < 15GB"; exit 1; }

echo "=== Verify boot_m5.img & vbmeta_m5.img SHA-256 ==="
BOOT_SHA=$(sha256sum "$IMG/boot_m5.img" | awk '{print $1}')
VBMETA_SHA=$(sha256sum "$IMG/vbmeta_m5.img" | awk '{print $1}')
[ "$BOOT_SHA" = "83ba3d1550b91221844df89ce7e3837701f7d50c30782fca92f61f0feb098b63" ] || { echo "FAIL: boot_m5.img SHA mismatch: $BOOT_SHA"; exit 1; }
[ "$VBMETA_SHA" = "29dc0228d54ea3ada404511338005995e76b2bd5216fe8ad948199fd8d66396c" ] || { echo "FAIL: vbmeta_m5.img SHA mismatch: $VBMETA_SHA"; exit 1; }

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

echo "=== Ensure zero service.sh / early.sh in stage ==="
! find "$STAGE" -name "service.sh" -o -name "early.sh" | grep -q . || { echo "FAIL: forbidden shell script found"; exit 1; }

echo "=== Generate GBK+CRLF 一键刷机.bat & README.txt (V6-M7-FINAL) ==="
python3 - "$STAGE" <<'PY'
import sys
from pathlib import Path

stage = Path(sys.argv[1])

bat_text = r'''@echo off
title OPPO Reno (OP46B1) ColorOS 17.0.2.300 V6-M7-FINAL 一键刷机工具
cd /d "%~dp0"
set "FB=%~dp0platform-tools\fastboot.exe"

echo ================================================================
echo   OPPO Reno (OP46B1 / PCAM00) ColorOS 17.0.2.300 V6-M7-FINAL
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
OPPO Reno (OP46B1 / PCAM00, SDM710) ColorOS 17.0.2.300 V6-M7-FINAL
================================================================

一、V6-M7-FINAL 核心修复内容 (继承全部 V6-M6-RC 修复并新增 M7 终版收尾)
1. [音视频解码] 更新 libqcodec2_v4l2codec.so，进一步完善视频编解码稳定性
2. [显示与图标] 更新 oplus.product.display_features.xml 并新增 ApertureColorOSIconOverlay.apk
3. [升降电机跌落保护] 新增 MotorFallGuard.apk 与系统策略 m6_motorfallguard.xml
4. [框架与通信] 更新 services.jar 与 ims-ext-common.ja
5. [屏下指纹终版] 更新 halshims.jar + fod_spot.png 与 libgf_hal_G2.so (odm_root_m7)，完善 FOD 光斑与解锁体验
6. [按键与桌面] 新增 sdm670-mtp-snd-card_Button_Jack.kl (system/vendor 双端对齐) 并清理桌面布局 XML
7. [SELinux 策略] 更新 vendor_sepolicy.cil 权限规则，全量通过 secilc / property_info_checker / checkvintf / perm_defs 6 道硬门禁
8. [基线保持] 原样复用 boot_m5.img 与 vbmeta_m5.img，严守 HWC composer-service MD5，零 service.sh / early.sh

二、刷机前准备
1. 电脑解压全部 7z 分卷 (.001/.002/.003) 到同一短路径英文目录。
2. 确保手机已解锁 Bootloader，且底包为官方 ColorOS 11.1 F.56。
3. 手机关机后按住【音量减 + 电源键】进入 Fastboot 模式，连接电脑 USB。

三、刷机步骤
双击运行 一键刷机.bat:
- [1] 全新安装: 刷入 6 个分区 (含 recovery.img)，完成后请勿直接开机！
  请在手机 Fastboot 界面按音量键切换到 Recovery Mode 按电源键进入，
  执行 Wipe data -> Format data 后重启系统。
- [2] 保留数据覆盖升级: 仅从 V6 旧版升级使用，刷入 5 个分区后自动重启。
  提示: 若此前在 M5.1 开启/残留过红色“1”时钟，开机后执行一次:
  platform-tools\\adb.exe shell settings put system oneplus_red_one_enable 0

四、严禁操作提醒
- 本机 Fastboot 不支持命令直接重启进入 Recovery，请务必在手机端手动按键进入 Recovery。
- 本脚本已移除危险的清空数据擦除参数，避免非 A/B 分区异常，请按提示在 Recovery 中执行 Format data。
- 刷机包内已内置精简 Windows platform-tools (adb/fastboot)。
'''

def write_gbk_crlf(path: Path, text: str):
    norm = text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\r\n")
    raw = norm.encode("cp936")
    path.write_bytes(raw)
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

echo "=== Validate 一键刷机.bat & README.txt safety ==="
python3 - "$STAGE/一键刷机.bat" "$STAGE/README.txt" <<'PY'
import sys
for p in sys.argv[1:]:
    raw = open(p, "rb").read()
    assert b"\r\n" in raw
    assert b"\n" not in raw.replace(b"\r\n", b"")
    txt = raw.decode("cp936").lower()
    assert "fastboot -w" not in txt
    assert '"%fb%" -w' not in txt
    assert "fastboot reboot recovery" not in txt
    assert "reboot recovery" not in txt
    assert "reboot-recovery" not in txt
print("BAT_README_SAFETY_CHECK_PASS")
PY

echo "=== Inner SHA256SUMS.txt ==="
(cd "$STAGE" && sha256sum vbmeta_m5.img boot_m5.img recovery.img system.img vendor_v6.img odm_v6.img > SHA256SUMS.txt)

echo "=== Create 7z split archive (1400m/vol -> 3 vols) ==="
7z a -t7z -mx=3 -v1400m "$REL/cos17_op46b1_v6_m7_final_fastboot_f56.7z" "$STAGE/"*

echo "=== 7z test archive ==="
7z t "$REL/cos17_op46b1_v6_m7_final_fastboot_f56.7z.001"

echo "=== Outer SHA256SUMS.txt & cleanup staging ==="
(cd "$REL" && sha256sum cos17_op46b1_v6_m7_final_fastboot_f56.7z.* > SHA256SUMS.txt)
rm -rf "$STAGE"

ls -la "$REL"
cat "$REL/SHA256SUMS.txt"
df -h /mnt/build
echo "=== RELEASE_M7_FINAL_DONE ==="
