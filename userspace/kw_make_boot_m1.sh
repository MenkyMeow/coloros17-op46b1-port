#!/usr/bin/env bash
set -euo pipefail
B=/mnt/build/cos17_prep; KW=$B/v6/kernel_work; IMG=$B/stage6_v6_out/images; LOG=$B/stage6_v6_out/logs
AV=/mnt/build/avium17; HB=$AV/out/host/linux-x86/bin
DTC=$HB/dtc
AVBKEY=$AV/external/avb/test/data/<REDACTED_KEY_FILE>
W=/tmp/m1boot
KERN=$KW/out/arch/arm64/boot/Image.gz
DTB=$KW/out/arch/arm64/boot/dts/qcom/sdm710-OP46B1.dtb
[ -s "$KERN" ] || { echo "missing $KERN"; exit 1; }
[ -s "$DTB" ] || { echo "missing new dtb $DTB"; exit 1; }
rm -rf "$W"; mkdir -p "$W"
echo "=== unpack boot_v5 ramdisk (boot_v5 cmdline/ramdisk/proven baseline) ==="
"$HB/unpack_bootimg" --boot_img "$B/stage5_v5_out/images/boot_v5.img" --out "$W/v5" >/dev/null
ls -la "$W/v5/ramdisk" "$DTB"
echo "=== dtb compare: new build vs boot_v5 ==="
md5sum "$W/v5/dtb" "$DTB"
if cmp -s "$W/v5/dtb" "$DTB"; then echo "DTB_IDENTICAL_TO_V5=yes"; else echo "DTB_IDENTICAL_TO_V5=no"; fi
echo "=== ramoops node in new dtb (dtc decompile) ==="
"$DTC" -I dtb -O dts -o "$W/new_dtb.dts" "$DTB" >/dev/null 2>&1
grep -n -A7 'ramoops@' "$W/new_dtb.dts" | head -12

CMDLINE="androidboot.configfs=true androidboot.console=0 androidboot.hardware=qcom androidboot.usbcontroller=a600000.dwc3 ehci-hcd.park=3 kpti=off loop.max_part=7 lpm_levels.sleep_disabled=1 msm_rtb.filter=0x237 printk.devkmsg=on service_locator.enable=1 androidboot.init_fatal_reboot_target=recovery androidboot.selinux=permissive"
OUT=$W/boot_v6_new.img
"$HB/mkbootimg" --header_version 2 --os_version 17.0.0 --os_patch_level 2026-06 \
  --kernel "$KERN" --ramdisk "$W/v5/ramdisk" --dtb "$DTB" \
  --pagesize 0x00001000 --base 0x00000000 --kernel_offset 0x00008000 --ramdisk_offset 0x01000000 \
  --second_offset 0x00000000 --tags_offset 0x00000100 --dtb_offset 0x0000000001f00000 --board '' \
  --cmdline "$CMDLINE" --output "$OUT"
"$HB/avbtool" add_hash_footer --image "$OUT" --partition_name boot --partition_size 67108864 \
  --prop com.android.build.boot.os_version:17 \
  --prop "com.android.build.boot.fingerprint:OPPO/PCAM00/OP46B1:11/RKQ1.201217.002/1736421576479:user/release-keys"
"$HB/avbtool" make_vbmeta_image --output "$W/vbmeta_v6_new.img" --flags 3 --padding_size 65536 \
  --algorithm SHA256_RSA4096 --key "$AVBKEY" \
  --include_descriptors_from_image "$OUT" \
  --include_descriptors_from_image "$AV/out/target/product/OP46B1/dtbo.img"

echo "=== verify: unpack final boot & dtc ramoops (must show node) ==="
"$HB/unpack_bootimg" --boot_img "$OUT" --out "$W/verify" | grep -E "kernel_size|ramdisk size|dtb size|os version|command line|header version"
"$DTC" -I dtb -O dts -o "$W/verify_dtb.dts" "$W/verify/dtb" >/dev/null 2>&1
grep -n -A7 'ramoops@' "$W/verify_dtb.dts" | head -12
grep -q 'compatible = "ramoops"' "$W/verify_dtb.dts" && echo "FINAL_BOOT_DTB_HAS_RAMOOPS=yes"

echo "=== verify: avb digests match between boot and vbmeta ==="
"$HB/avbtool" info_image --image "$OUT" | grep -E "Image size|Original image size|Digest|Partition Name" | head -5
"$HB/avbtool" info_image --image "$W/vbmeta_v6_new.img" | grep -E "Image Size|Partition Name|Digest|Algorithm|Flags" | head -14
BD=$("$HB/avbtool" info_image --image "$OUT" | awk '/^ *Digest:/{print $2; exit}')
VD=$("$HB/avbtool" info_image --image "$W/vbmeta_v6_new.img" | awk '/Partition Name: *boot/{f=1} f&&/Digest:/{print $2; exit}')
echo "boot_digest=$BD vbmeta_boot_digest=$VD"
[ "$BD" = "$VD" ] && echo "AVB_BOOT_VBMETA_MATCH=yes" || { echo "AVB MISMATCH"; exit 1; }

echo "=== backup old hotfix boot/vbmeta and install M1 outputs ==="
[ -s "$B/work/boot_v6_hotfix_1233.img" ] || cp -f "$IMG/boot_v6.img" "$B/work/boot_v6_hotfix_1233.img"
[ -s "$B/work/vbmeta_v6_hotfix_1233.img" ] || cp -f "$IMG/vbmeta_v6.img" "$B/work/vbmeta_v6_hotfix_1233.img"
cp -f "$OUT" "$IMG/boot_v6.img"
cp -f "$W/vbmeta_v6_new.img" "$IMG/vbmeta_v6.img"
mkdir -p "$B/stage6_v6_out/m1"
cp -f "$OUT" "$B/stage6_v6_out/m1/boot_v6.img"
cp -f "$W/vbmeta_v6_new.img" "$B/stage6_v6_out/m1/vbmeta_v6.img"
sha256sum "$IMG/boot_v6.img" "$IMG/vbmeta_v6.img" | tee "$B/stage6_v6_out/m1/SHA256SUMS.txt"
ls -la "$B/stage6_v6_out/m1/"
echo KW_M1_BOOT_DONE
