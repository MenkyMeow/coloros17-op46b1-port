#!/usr/bin/env bash
set -euo pipefail
B=/mnt/build/cos17_prep; KW=$B/v6/kernel_work; IMG=$B/stage6_v6_out/images; LOG=$B/stage6_v6_out/logs
AV=/mnt/build/avium17; HB=$AV/out/host/linux-x86/bin
DTC=$HB/dtc
AVBKEY=$AV/external/avb/test/data/<REDACTED_KEY_FILE>
W=/tmp/m4gnuboot
KERN=$KW/out/arch/arm64/boot/Image.gz
DTB=$KW/out/arch/arm64/boot/dts/qcom/sdm710-OP46B1.dtb
[ -s "$KERN" ] || { echo "missing $KERN"; exit 1; }
[ -s "$DTB" ] || { echo "missing new dtb $DTB"; exit 1; }
rm -rf "$W"; mkdir -p "$W"

echo "=== gate 1: .o.cmd toolchain triple ==="
for cmdf in "$KW/out/kernel/.sys.o.cmd" "$KW/out/drivers/power/reset/.msm-poweroff.o.cmd" "$KW/out/net/netfilter/.xt_HARDIDLETIMER.o.cmd" "$KW/out/techpack/display/msm/dsi/.dsi_display.o.cmd"; do
  last=$(grep -oE -- "--target=[a-zA-Z0-9_-]+" "$cmdf" | tail -1)
  echo "EFFECTIVE_TRIPLE $(basename $cmdf) => $last"
  [ "$last" = "--target=aarch64-linux-gnu" ] || { echo "BAD_TRIPLE $cmdf"; exit 1; }
done

echo "=== gate 2: vmlinux size & image_size ==="
ls -l "$KW/out/vmlinux"
stat -c "vmlinux_bytes=%s" "$KW/out/vmlinux"
python3 -c '
import struct
b = open("/mnt/build/cos17_prep/v6/kernel_work/out/arch/arm64/boot/Image", "rb").read(64)
image_size = struct.unpack_from("<Q", b, 16)[0]
print(f"image_size={hex(image_size)}")
assert 0x2000000 <= image_size <= 0x5000000, f"bad image_size {hex(image_size)}"
'

echo "=== unpack boot_v5 ramdisk baseline ==="
"$HB/unpack_bootimg" --boot_img "$B/stage5_v5_out/images/boot_v5.img" --out "$W/v5" >/dev/null

echo "=== gate 3: ramoops with no-map in new dtb & final boot dtb ==="
"$DTC" -I dtb -O dts -o "$W/new_dtb.dts" "$DTB" >/dev/null 2>&1
grep -n -A8 "ramoops@" "$W/new_dtb.dts" | head -14
grep -A8 "ramoops@" "$W/new_dtb.dts" | grep -q 'compatible = "ramoops"' || { echo "NO_RAMOOPS_IN_NEW_DTB"; exit 1; }
grep -A8 "ramoops@" "$W/new_dtb.dts" | grep -q 'no-map;' || { echo "NO_NOMAP_IN_RAMOOPS"; exit 1; }

CMDLINE="androidboot.configfs=true androidboot.console=0 androidboot.hardware=qcom androidboot.usbcontroller=a600000.dwc3 ehci-hcd.park=3 kpti=off loop.max_part=7 lpm_levels.sleep_disabled=1 msm_rtb.filter=0x237 printk.devkmsg=on service_locator.enable=1 androidboot.init_fatal_reboot_target=recovery androidboot.selinux=permissive"
OUT=$W/boot_m4.img
"$HB/mkbootimg" --header_version 2 --os_version 17.0.0 --os_patch_level 2026-06 \
  --kernel "$KERN" --ramdisk "$W/v5/ramdisk" --dtb "$DTB" \
  --pagesize 0x00001000 --base 0x00000000 --kernel_offset 0x00008000 --ramdisk_offset 0x01000000 \
  --second_offset 0x00000000 --tags_offset 0x00000100 --dtb_offset 0x0000000001f00000 --board "" \
  --cmdline "$CMDLINE" --output "$OUT"
"$HB/avbtool" add_hash_footer --image "$OUT" --partition_name boot --partition_size 67108864 \
  --prop com.android.build.boot.os_version:17 \
  --prop "com.android.build.boot.fingerprint:OPPO/PCAM00/OP46B1:11/RKQ1.201217.002/1736421576479:user/release-keys"

VBM=$W/vbmeta_m4.img
"$HB/avbtool" make_vbmeta_image --output "$VBM" --flags 3 --padding_size 65536 \
  --algorithm SHA256_RSA4096 --key "$AVBKEY" \
  --include_descriptors_from_image "$OUT" \
  --include_descriptors_from_image "$AV/out/target/product/OP46B1/dtbo.img"

echo "=== verify: unpack final boot & dtc ramoops ==="
"$HB/unpack_bootimg" --boot_img "$OUT" --out "$W/verify" | grep -E "kernel_size|ramdisk size|dtb size|os version|command line|header version"
"$DTC" -I dtb -O dts -o "$W/verify_dtb.dts" "$W/verify/dtb" >/dev/null 2>&1
grep -n -A8 "ramoops@" "$W/verify_dtb.dts" | head -14
grep -A8 "ramoops@" "$W/verify_dtb.dts" | grep -q 'no-map;' && echo "FINAL_BOOT_DTB_RAMOOPS_NOMAP=yes" || { echo "FINAL_BOOT_DTB_MISSING_NOMAP"; exit 1; }

echo "=== gate 4: AVB digest match ==="
BD=$("$HB/avbtool" info_image --image "$OUT" | awk "/^ *Digest:/{print \$2; exit}")
VD=$("$HB/avbtool" info_image --image "$VBM" | awk "/Partition Name: *boot/{f=1} f&&/Digest:/{print \$2; exit}")
echo "boot_digest=$BD vbmeta_boot_digest=$VD"
[ "$BD" = "$VD" ] && echo "AVB_BOOT_VBMETA_MATCH=yes" || { echo "AVB MISMATCH"; exit 1; }

echo "=== install outputs to stage6_v6_out/m4_boot_vbmeta and images/ ==="
mkdir -p "$B/stage6_v6_out/m4_boot_vbmeta" "$IMG"
cp -f "$OUT" "$B/stage6_v6_out/m4_boot_vbmeta/boot_m4.img"
cp -f "$VBM" "$B/stage6_v6_out/m4_boot_vbmeta/vbmeta_m4.img"
( cd "$B/stage6_v6_out/m4_boot_vbmeta" && sha256sum boot_m4.img vbmeta_m4.img > SHA256SUMS.txt && cat SHA256SUMS.txt )
cp -f "$OUT" "$IMG/boot_v6.img"
cp -f "$VBM" "$IMG/vbmeta_v6.img"
ls -la "$B/stage6_v6_out/m4_boot_vbmeta/"
echo "KW_M4GNU_BOOT_DONE"
