#!/usr/bin/env bash
exec 9>/tmp/vm_build.lock; flock -x 9
set -euo pipefail
B=/mnt/build/cos17_prep
IMG=$B/stage6_v6_out/images
AV=/mnt/build/avium17
H=$AV/out/host/linux-x86/bin
REC=$AV/out/target/product/OP46B1/recovery.img
PT=$B/v6/win_platform_tools
STAGE=$B/stage6_v6_out/stage_m71_final_pkg
REL=$B/stage6_v6_out/release_v6_m7_1_final

rm -rf "$STAGE" "$REL"
mkdir -p "$STAGE/platform-tools" "$REL"

echo "=== Disk check before release ==="
df -h /mnt/build
AVAIL_KB=$(df -k /mnt/build | awk 'NR==2 {print $4}')
[ "$AVAIL_KB" -ge 15000000 ] || { echo "FAIL: /mnt/build free < 15GB ($AVAIL_KB)"; exit 1; }

echo "=== Verify boot_m5.img & vbmeta_m5.img SHA-256 ==="
BOOT_SHA=$(sha256sum "$IMG/boot_m5.img" | awk '{print $1}')
VBMETA_SHA=$(sha256sum "$IMG/vbmeta_m5.img" | awk '{print $1}')
[ "$BOOT_SHA" = "83ba3d1550b91221844df89ce7e3837701f7d50c30782fca92f61f0feb098b63" ]
[ "$VBMETA_SHA" = "29dc0228d54ea3ada404511338005995e76b2bd5216fe8ad948199fd8d66396c" ]
echo "BOOT_SHA=$BOOT_SHA"
echo "VBMETA_SHA=$VBMETA_SHA"

echo "=== img2simg system.img ==="
"$H/img2simg" "$IMG/system.img" "$STAGE/system.img"
file "$STAGE/system.img" | grep -q "Android sparse image"

echo "=== Copy images & platform-tools ==="
cp "$IMG/vendor_v6.img" "$STAGE/vendor_v6.img"
cp "$IMG/odm_v6.img" "$STAGE/odm_v6.img"
cp "$IMG/boot_m5.img" "$STAGE/boot_m5.img"
cp "$IMG/vbmeta_m5.img" "$STAGE/vbmeta_m5.img"
cp "$REC" "$STAGE/recovery.img"
cp "$PT/adb.exe" "$PT/fastboot.exe" "$PT/AdbWinApi.dll" "$PT/AdbWinUsbApi.dll" "$STAGE/platform-tools/"

python3 - "$STAGE" "$REL" <<'PY'
import sys, subprocess, json, hashlib
from pathlib import Path

stage = Path(sys.argv[1]); rel = Path(sys.argv[2])

# Verify zero forbidden scripts via Python walk
bad_scripts = [str(p) for p in stage.rglob('*') if p.name in ('service.sh', 'early.sh')]
assert not bad_scripts, f'forbidden scripts in stage: {bad_scripts}'

bat_text = r'''@echo off
title OPPO Reno (OP46B1) ColorOS 17.0.2.300 V6-M7.1 一键刷机工具
cd /d "%~dp0"
set "FB=%~dp0platform-tools\fastboot.exe"

echo ================================================================
echo   OPPO Reno（OP46B1 / PCAM00）ColorOS 17.0.2.300 V6-M7.1
echo   一键 Fastboot 刷机工具（自动调用内置 platform-tools）
echo ================================================================
echo.
echo 提示：刷入过程中若出现 Fetching super FAILED 属非动态分区正常提示，无需理会
echo.

if not exist "%FB%" (
    echo [错误] 未找到内置工具：%FB%
    echo 请确保已完整解压所有 7z 分卷到同一英文短路径文件夹。
    pause
    exit /b 1
)

echo 正在检测 Fastboot 设备连接，请确保手机已进入 Fastboot 模式。
echo 进入方法：关机后按住【音量减 ＋ 电源键】直到出现 Fastboot 界面
echo.
"%FB%" devices > "%TEMP%\op46b1_fb.txt" 2>&1
type "%TEMP%\op46b1_fb.txt"
findstr /i "fastboot" "%TEMP%\op46b1_fb.txt" >nul
if errorlevel 1 (
    echo.
    echo [错误] 未检测到 Fastboot 设备！
    echo 请检查：1. 数据线是否插紧  2. 是否已安装 USB Fastboot 驱动  3. 手机是否在 Fastboot 模式
    del /q "%TEMP%\op46b1_fb.txt" 2>nul
    pause
    exit /b 1
)
del /q "%TEMP%\op46b1_fb.txt" 2>nul

echo.
echo 请选择刷机模式：
echo   [1] 全新安装（从其他系统或官方 F.56 刷入，刷完需手动进 Recovery 格式化 Data）
echo   [2] 保留数据覆盖升级（仅从 V6 旧版升级，刷完 5 分区直接重启）
echo   [0] 退出
echo.
set /p "MODE=请输入选项编号 [1/2/0]: "

if "%MODE%"=="0" exit /b 0
if "%MODE%"=="1" goto CLEAN_FLASH
if "%MODE%"=="2" goto DIRTY_FLASH
echo [错误] 无效选项：%MODE%
pause
exit /b 1

:CLEAN_FLASH
echo.
echo [模式 1] 正在校验 6 个镜像文件是否齐全...
for %%F in (vbmeta_m5.img boot_m5.img recovery.img system.img vendor_v6.img odm_v6.img) do (
    if not exist "%%F" (
        echo [错误] 缺少镜像文件：%%F
        pause
        exit /b 1
    )
)
echo 校验通过，开始刷入（请勿断开数据线）...
echo 提示：刷入过程中若出现 Fetching super FAILED 属非动态分区正常提示，无需理会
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
echo   重要提醒（请勿直接开机）：
echo   由于 OP46B1 Bootloader 不支持命令直接重启进 Recovery，
echo   请按照以下步骤手动进入 Recovery 并格式化数据分区：
echo.
echo   1. 直接在手机当前 Fastboot 界面，按【音量键】切换到 Recovery Mode，
echo      再按【电源键】确认进入。
echo      （如无法切换，可拔掉数据线长按电源键强制关机，
echo        然后按住【音量减 ＋ 电源键】进入 Recovery）
echo   2. 进入 Recovery 后，依次选择：
echo      清除数据 → 格式化数据分区 / Format data
echo   3. 格式化完成后，选择重启系统（Reboot system now）。
echo   4. 首次开机大约需要 3 至 6 分钟，请耐心等待。
echo ================================================================
pause
exit /b 0

:DIRTY_FLASH
echo.
echo [模式 2] 正在校验 5 个镜像文件是否齐全...
for %%F in (vbmeta_m5.img boot_m5.img system.img vendor_v6.img odm_v6.img) do (
    if not exist "%%F" (
        echo [错误] 缺少镜像文件：%%F
        pause
        exit /b 1
    )
)
echo 校验通过，开始覆盖升级（保留用户数据）...
echo 提示：刷入过程中若出现 Fetching super FAILED 属非动态分区正常提示，无需理会
"%FB%" --disable-verity --disable-verification flash vbmeta vbmeta_m5.img || goto FAIL
"%FB%" flash boot boot_m5.img || goto FAIL
"%FB%" flash system system.img || goto FAIL
"%FB%" flash vendor vendor_v6.img || goto FAIL
"%FB%" flash odm odm_v6.img || goto FAIL
echo.
echo [成功] 覆盖升级完成，正在重启系统...
echo （正式版 M7.1 默认关闭 ADB 并默认 USB MTP 模式，如需 ADB 请进开发者选项手动开启 USB 调试）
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
OPPO Reno (OP46B1 / PCAM00, SDM710) ColorOS 17.0.2.300 V6-M7.1
================================================================

一、V6-M7.1 更新内容（继承 V6-M7-FINAL 全部既有修复）
1. [后摄误升前摄电机修复] 更新 Op46b1MotorHelper.apk，已用正式 releasekey 重签。
2. [NFC 稳定性] 更新 nfc_nci_nxp_snxxx.so 补丁，针对约 254 秒周期的 SIGABRT 崩溃。
3. [原生防误触与指纹开关默认值] 新增 config_product_com.android.providers.settings.xml，
   由 SettingsProvider 原生默认值固化防误触关闭、指纹解锁开关开启及推荐应用广告关闭。
4. [显示与亮斑桥接] 更新 halshims.jar（SurfaceControl 指纹光斑，精简低干扰 HBM 写入）。
5. [SELinux 策略] 更新 system_ext_sepolicy.cil 与 vendor_sepolicy.cil，无 neverallow 检查通过，
   并在进入桌面后（boot_completed=1）原生切换 Enforcing。
6. [低端机流畅度] 动画/模糊降档至低端 1 档，最低空闲内存调整为 24576 KB，禁用工程模式 60 秒 ANR 接收器。
7. [默认关闭 ADB] 默认开启 ro.adb.secure=1、ro.debuggable=0，默认 USB 模式为 MTP。
   如需使用 ADB，请进系统后在【设置 → 关于本机 → 版本信息】连点版本号开启开发者选项，
   再进入【开发者选项 → USB 调试】手动开启。
8. [基线保持] 原样复用 boot_m5.img 与 vbmeta_m5.img（零内核重编），严守 HWC Composer MD5。

二、刷机前准备
1. 电脑解压全部 7z 分卷（.001 / .002 / .003）到同一短路径英文目录。
2. 确保手机已解锁 Bootloader，且底包为官方 ColorOS 11.1 F.56。
3. 手机关机后按住【音量减 ＋ 电源键】进入 Fastboot 模式，连接电脑 USB。

三、刷机步骤
双击运行 一键刷机.bat：
- [1] 全新安装：刷入 6 个分区（含 recovery.img），完成后请勿直接开机！
  请在手机 Fastboot 界面按音量键切换到 Recovery Mode 按电源键进入，
  执行【清除数据 → 格式化数据分区 / Format data】后重启系统。
- [2] 保留数据覆盖升级：仅从 V6 旧版升级使用，刷入 5 个分区后自动重启。
  注意：若设备此前刷过 M7.1 或已残留旧属性，默认 USB 属性为持久属性，
  全新安装或手动确认系统 USB 配置后行为最稳定。

四、Fastboot 提示说明
提示：刷入过程中若出现 Fetching super FAILED 属非动态分区正常提示，无需理会。
（OP46B1 为非动态分区机型，无 super 分区。）

五、已知未闭环说明（诚实披露）
- 屏下指纹光斑显示正常，但指纹录入在底层传感器 TA 预处理阶段仍返回错误，暂不能完成录入。
- VoLTE 通话接通无声问题仍在排查，Voice Topology Disable 绕过方案经实测不可行，未纳入。
- 建议刷机前自行备份重要数据。本脚本未包含清空数据擦除参数，请按提示在 Recovery 中手动格式化 Data。
- 刷机包内已内置精简 Windows platform-tools（adb / fastboot）。
'''

def write_gbk_crlf(path: Path, text: str):
    norm = text.replace('\r\n', '\n').replace('\r', '\n').replace('\n', '\r\n')
    raw = norm.encode('cp936')
    path.write_bytes(raw)
    chk = path.read_bytes()
    assert not chk.startswith(b'\xef\xbb\xbf'), f'{path.name}: BOM found'
    assert b'\r\n' in chk, f'{path.name}: missing CRLF'
    assert b'\n' not in chk.replace(b'\r\n', b''), f'{path.name}: bare LF found'
    dec = chk.decode('cp936')
    assert dec.encode('gbk') == chk, f'{path.name}: GBK roundtrip mismatch'
    for bad in ('fastboot -w', 'reboot recovery', 'reboot-recovery'):
        assert bad not in dec.lower(), f'{path.name}: forbidden {bad}'
    # independent iconv validation
    subprocess.run(['iconv', '-f', 'GBK', '-t', 'UTF-8', str(path)], check=True, stdout=subprocess.DEVNULL)
    print(f'[GBK+CRLF OK] {path.name}: {len(chk)} bytes')

write_gbk_crlf(stage / '一键刷机.bat', bat_text)
write_gbk_crlf(stage / 'README.txt', readme_text)

bat_dec = (stage / '一键刷机.bat').read_bytes().decode('cp936')
assert '->' not in bat_dec, 'Found -> in bat'
assert '刷入过程中若出现 Fetching super FAILED 属非动态分区正常提示，无需理会' in bat_dec
for line in bat_dec.splitlines():
    if line.lstrip().lower().startswith('echo'):
        assert '(' not in line and ')' not in line, f'ASCII parens in echo line: {line}'
assert bat_dec.count('(') == bat_dec.count(')'), f'Unbalanced batch parens: {bat_dec.count("(")} vs {bat_dec.count(")")}'
print('BAT_TEXT_AND_PAREN_CHECKS_PASS')
PY

echo "=== Inner SHA256SUMS.txt ==="
(cd "$STAGE" && sha256sum vbmeta_m5.img boot_m5.img recovery.img system.img vendor_v6.img odm_v6.img > SHA256SUMS.txt)

echo "=== Record pre-archive file sizes & sha256 (including sparse system.img and bat) ==="
python3 - "$STAGE" "$B/stage6_v6_out/logs/m71_stage_files.json" <<'PY'
import sys, json, hashlib
from pathlib import Path
def sha(p):
    h = hashlib.sha256()
    with open(p,'rb') as f:
        for c in iter(lambda: f.read(1<<20), b''): h.update(c)
    return h.hexdigest()
st = Path(sys.argv[1])
out = {}
for name in ('system.img','vendor_v6.img','odm_v6.img','boot_m5.img','vbmeta_m5.img','recovery.img','一键刷机.bat','README.txt'):
    p = st/name
    out[name] = {'bytes': p.stat().st_size, 'sha256': sha(p)}
Path(sys.argv[2]).write_text(json.dumps(out, indent=2), encoding='utf-8')
print(json.dumps(out, indent=2))
PY

echo "=== Create 7z split archive (1400m/vol -> 3 vols) ==="
7z a -t7z -mx=3 -v1400m "$REL/cos17_op46b1_v6_m7_1_final_fastboot_f56.7z" "$STAGE/"* > "$B/stage6_v6_out/logs/release_m7_1_7z.log" 2>&1
tail -n 15 "$B/stage6_v6_out/logs/release_m7_1_7z.log"

echo "=== 7z test archive ==="
7z t "$REL/cos17_op46b1_v6_m7_1_final_fastboot_f56.7z.001" | tee "$B/stage6_v6_out/logs/7z_test_m71.log"
grep -q "Everything is Ok" "$B/stage6_v6_out/logs/7z_test_m71.log"

echo "=== Outer SHA256SUMS.txt & cleanup staging ==="
(cd "$REL" && sha256sum cos17_op46b1_v6_m7_1_final_fastboot_f56.7z.* > SHA256SUMS.txt)
rm -rf "$STAGE"

python3 - "$REL" "$B/stage6_v6_out/logs/m71_release_summary.json" <<'PY'
import sys, json, hashlib
from pathlib import Path
def sha(p):
    h = hashlib.sha256()
    with open(p,'rb') as f:
        for c in iter(lambda: f.read(1<<20), b''): h.update(c)
    return h.hexdigest()
rel = Path(sys.argv[1])
out = {}
for p in sorted(rel.iterdir()):
    if p.is_file():
        out[p.name] = {'bytes': p.stat().st_size, 'sha256': sha(p)}
Path(sys.argv[2]).write_text(json.dumps(out, indent=2), encoding='utf-8')
print(json.dumps(out, indent=2))
PY

df -h /mnt/build
echo "=== RELEASE_M7_1_DONE ==="
