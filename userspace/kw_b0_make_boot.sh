#!/usr/bin/env bash
set -euo pipefail
B=/mnt/build/cos17_prep; BW=$B/v6/kernel_b0_work; OUTDIR=$B/stage6_v6_out/b0; LOG=$B/stage6_v6_out/logs
AV=/mnt/build/avium17; HB=$AV/out/host/linux-x86/bin; DTC=$HB/dtc; AVBKEY=$AV/external/avb/test/data/<REDACTED_KEY_FILE>
W=/tmp/b0boot; rm -rf "$W"; mkdir -p "$W" "$OUTDIR"
KERN=$BW/out/arch/arm64/boot/Image.gz
[ -s "$KERN" ] || { echo missing $KERN; exit 1; }
# boot_v5 ramdisk + dtb (proven baseline, exact same bytes as boot_v5)
"$HB/unpack_bootimg" --boot_img "$B/stage5_v5_out/images/boot_v5.img" --out "$W/v5" >/dev/null
echo "=== kernel in use ==="; ls -la "$KERN"; sha256sum "$KERN"
echo "=== v5 ramdisk/dtb md5 ==="; md5sum "$W/v5/ramdisk" "$W/v5/dtb"

CMDLINE="androidboot.configfs=true androidboot.console=0 androidboot.hardware=qcom androidboot.usbcontroller=a600000.dwc3 ehci-hcd.park=3 kpti=off loop.max_part=7 lpm_levels.sleep_disabled=1 msm_rtb.filter=0x237 printk.devkmsg=on service_locator.enable=1 androidboot.init_fatal_reboot_target=recovery androidboot.selinux=permissive"
BOOT=$W/boot_b0.img
"$HB/mkbootimg" --header_version 2 --os_version 17.0.0 --os_patch_level 2026-06 \
  --kernel "$KERN" --ramdisk "$W/v5/ramdisk" --dtb "$W/v5/dtb" \
  --pagesize 0x00001000 --base 0x00000000 --kernel_offset 0x00008000 --ramdisk_offset 0x01000000 \
  --second_offset 0x00000000 --tags_offset 0x00000100 --dtb_offset 0x0000000001f00000 --board '' \
  --cmdline "$CMDLINE" --output "$BOOT"
"$HB/avbtool" add_hash_footer --image "$BOOT" --partition_name boot --partition_size 67108864 \
  --prop com.android.build.boot.os_version:17 \
  --prop "com.android.build.boot.fingerprint:OPPO/PCAM00/OP46B1:11/RKQ1.201217.002/1736421576479:user/release-keys"
"$HB/avbtool" make_vbmeta_image --output "$W/vbmeta_b0.img" --flags 3 --padding_size 65536 \
  --algorithm SHA256_RSA4096 --key "$AVBKEY" \
  --include_descriptors_from_image "$BOOT" \
  --include_descriptors_from_image "$AV/out/target/product/OP46B1/dtbo.img"

echo "=== verify unpack ==="
"$HB/unpack_bootimg" --boot_img "$BOOT" --out "$W/verify" | grep -E "kernel_size|ramdisk size|dtb size|os version|command line|header version"
md5sum "$W/verify/ramdisk" "$W/verify/dtb"
echo "=== verify ramoops in dtb ==="
"$DTC" -I dtb -O dts -o "$W/verify_dtb.dts" "$W/verify/dtb" >/dev/null 2>&1
grep -n -A7 'ramoops@' "$W/verify_dtb.dts" | head -10
echo "=== verify kernel patch in final boot ==="
gzip -dc "$W/verify/kernel" > "$W/verify/Image"
python3 - <<PY
d=open("$W/verify/Image","rb").read()
print("5.10.225 release occurrences:", d.count(b"5.10.225-cip137-st21-perf-g85cf8d6b4972-dirty"))
print("4.19.325 release occurrences:", d.count(b"4.19.325-cip137-st21-perf-g85cf8d6b4972-dirty"))
print("linux_banner:", b"Linux version 4.19.325-cip137-st21-perf-g85cf8d6b4972-dirty" in d)
PY
echo "=== verify avb digests match ==="
"$HB/avbtool" info_image --image "$BOOT" | grep -E "Original image size|Digest|Partition Name" | head -4
"$HB/avbtool" info_image --image "$W/vbmeta_b0.img" | grep -E "Image Size|Partition Name|Digest|Algorithm|Flags" | head -14
BD=$("$HB/avbtool" info_image --image "$BOOT" | awk '/^ *Digest:/{print $2; exit}')
VD=$("$HB/avbtool" info_image --image "$W/vbmeta_b0.img" | awk '/Partition Name: *boot/{f=1} f&&/Digest:/{print $2; exit}')
echo "boot_digest=$BD vbmeta_boot_digest=$VD"
[ "$BD" = "$VD" ] && echo "AVB_BOOT_VBMETA_MATCH=yes" || { echo MISMATCH; exit 1; }

cp -f "$BOOT" "$OUTDIR/boot_b0.img"
cp -f "$W/vbmeta_b0.img" "$OUTDIR/vbmeta_b0.img"
(cd "$OUTDIR" && sha256sum boot_b0.img vbmeta_b0.img > SHA256SUMS.txt)
ls -la "$OUTDIR"; cat "$OUTDIR/SHA256SUMS.txt"
echo KW_B0_BOOT_DONE
