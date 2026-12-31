#!/usr/bin/env bash
set -euo pipefail
B=/mnt/build/cos17_prep; KW=$B/v6/kernel_work; IMG=$B/stage6_v6_out/images; LOG=$B/stage6_v6_out/logs
AV=/mnt/build/avium17; HB=$AV/out/host/linux-x86/bin
AVBKEY=$AV/external/avb/test/data/<REDACTED_KEY_FILE>
W=/tmp/bootv6
KERN=$KW/out/arch/arm64/boot/Image.gz
[ -s "$KERN" ] || { echo "missing $KERN"; exit 1; }

# preserve previous boot for reference
[ -s "$B/work/boot_v6_prev.img" ] || cp -f "$IMG/boot_v6.img" "$B/work/boot_v6_prev.img"
if [ ! -s "$W/ramdisk" ] || [ ! -s "$W/dtb" ]; then
  rm -rf "$W"; mkdir -p "$W"
  "$HB/unpack_bootimg" --boot_img "$B/work/boot_v6_prev.img" --out "$W" >/dev/null
fi

CMDLINE="androidboot.configfs=true androidboot.console=0 androidboot.hardware=qcom androidboot.usbcontroller=a600000.dwc3 ehci-hcd.park=3 kpti=off loop.max_part=7 lpm_levels.sleep_disabled=1 msm_rtb.filter=0x237 printk.devkmsg=on service_locator.enable=1 androidboot.init_fatal_reboot_target=recovery androidboot.selinux=permissive"
OUT=$W/boot_v6_new.img
"$HB/mkbootimg" --header_version 2 --os_version 17.0.0 --os_patch_level 2026-06 \
  --kernel "$KERN" --ramdisk "$W/ramdisk" --dtb "$W/dtb" \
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
cp -f "$OUT" "$IMG/boot_v6.img"
cp -f "$W/vbmeta_v6_new.img" "$IMG/vbmeta_v6.img"
ls -la "$IMG/boot_v6.img" "$IMG/vbmeta_v6.img"
echo "--- vbmeta descriptors:"
"$HB/avbtool" info_image --image "$IMG/vbmeta_v6.img" | grep -E "Image Size|Digest|Partition Name|Algorithm|Flags" | head -14
echo "--- boot avb:"
"$HB/avbtool" info_image --image "$IMG/boot_v6.img" | grep -E "Image size|Original image size|Partition Name|Digest" | head -8
echo KW_BOOT_DONE