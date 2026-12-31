#!/usr/bin/env bash
# V6-M3-RC release builder: unified F.56 base + Fastboot 1-click kit (sparse system.img) -> 7z split (~1.4GB/vol) + 7z t
set -euo pipefail
exec 9>/tmp/vm_build.lock; flock -x 9
B=/mnt/build/cos17_prep
IMG=$B/stage6_v6_out/images
M3B=$B/stage6_v6_out/m3_boot_vbmeta
REL=$B/stage6_v6_out/release_v6_m3_rc
ST=$B/work/release_m3_stage
LOG=$B/stage6_v6_out/logs/m3_release_pack.log
mkdir -p "$REL"
rm -rf "$ST"; mkdir -p "$ST"

echo "=== [1] inputs ==="
ls -la "$IMG/system.img" "$IMG/vendor_v6.img" "$IMG/odm_v6.img" "$M3B/boot_m3.img" "$M3B/vbmeta_m3.img"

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
cp -f "$M3B/boot_m3.img" "$ST/boot_m3.img"
cp -f "$M3B/vbmeta_m3.img" "$ST/vbmeta_m3.img"

echo "=== [3] 一键刷机.bat + README ==="
cat > "$ST/一键刷机.bat" <<"BAT"
@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
echo ==============================================
echo  OPPO Reno OP46B1 ColorOS 17 V6-M3-RC Fastboot
echo  Base: ColorOS 11 F.56 firmware + V6-M3-RC
echo ==============================================
echo [1/5] Flash system (sparse EROFS) ...
fastboot flash system system.img
if errorlevel 1 goto fail
echo [2/5] Flash vendor (V6-M3) ...
fastboot flash vendor vendor_v6.img
if errorlevel 1 goto fail
echo [3/5] Flash odm (V6-M3) ...
fastboot flash odm odm_v6.img
if errorlevel 1 goto fail
echo [4/5] Flash boot (V6-M3-RC M3-gnu kernel) ...
fastboot flash boot boot_m3.img
if errorlevel 1 goto fail
echo [5/5] Flash vbmeta (flags=3: disable verity/verification) ...
fastboot --disable-verity --disable-verification flash vbmeta vbmeta_m3.img
if errorlevel 1 goto fail
echo.
echo ALL DONE. Rebooting to system ...
fastboot reboot
echo Please verify SHA-256 of all files with SHA256SUMS.txt if needed.
pause
exit /b 0
:fail
echo.
echo FLASH FAILED. Check USB cable, fastboot driver and "fastboot devices".
pause
exit /b 1
BAT

cat > "$ST/README.txt" <<"TXT"
OPPO Reno 初代 OP46B1 (PCAM00) ColorOS 17 V6-M3-RC Fastboot Kit
==============================================================
前置要求：手机已刷好 OP46B1 官方 ColorOS 11 F.56 底包，已解锁 bootloader 并可进入 fastboot。
刷机步骤：Windows 连接 fastboot（fastboot devices 能识别）后双击 “一键刷机.bat”。
文件说明：
  system.img       V6-M3-RC system 分区（EROFS，已转 Android sparse）
  vendor_v6.img    V6-M3-RC vendor 分区（含顶层 media_codecs.xml/performance.xml、SDM710 powerhint.json、zstd ZRAM、wpa_supplicant 去 -dd）
  odm_v6.img       V6-M3-RC odm 分区（含国内高速 gps.conf/izat.conf、6GB nandswap.cfg）
  boot_m3.img      V6-M3-RC M3-gnu 内核（CLANG_TRIPLE=aarch64-linux-gnu-，含 ramoops@b7e00000 no-map + panic warm-reset + 关于本机 4.19.325 显示）
  vbmeta_m3.img    vbmeta（flags=3 已禁用 verity/verification；boot + dtbo digest 已包含）
验真：PowerShell: Get-FileHash -Algorithm SHA256 <file>   对比 SHA256SUMS.txt
TXT

( cd "$ST" && sha256sum system.img vendor_v6.img odm_v6.img boot_m3.img vbmeta_m3.img "一键刷机.bat" README.txt > SHA256SUMS.txt && cat SHA256SUMS.txt )

echo "=== [4] 7z split (~1400m per volume, fast LZMA2) ==="
rm -f "$REL"/cos17_op46b1_v6_m3_rc_fastboot_f56.7z*
7z a -t7z -mx=3 -mmt=on -v1400m "$REL/cos17_op46b1_v6_m3_rc_fastboot_f56.7z" "$ST"/* > "$LOG" 2>&1

echo "=== [5] 7z t integrity check ==="
7z t "$REL/cos17_op46b1_v6_m3_rc_fastboot_f56.7z.001" | tail -n 10

echo "=== [6] minimal m3_boot_vbmeta zip ==="
( cd "$M3B" && rm -f cos17_op46b1_v6_m3_rc_boot_vbmeta.zip && zip -0 -q cos17_op46b1_v6_m3_rc_boot_vbmeta.zip boot_m3.img vbmeta_m3.img SHA256SUMS.txt )

echo "=== [7] release SHA256SUMS & cleanup staging ==="
cp -f "$ST/SHA256SUMS.txt" "$REL/SHA256SUMS.txt"
( cd "$REL" && sha256sum cos17_op46b1_v6_m3_rc_fastboot_f56.7z.* >> SHA256SUMS.txt )
rm -rf "$ST"
ls -la "$REL" "$M3B"
df -h /mnt/build
echo "V6_M3_RELEASE_PACK_DONE"
