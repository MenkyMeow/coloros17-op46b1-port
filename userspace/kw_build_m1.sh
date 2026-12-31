#!/usr/bin/env bash
set -euo pipefail
B=/mnt/build/cos17_prep
KW=$B/v6/kernel_work
AV=/mnt/build/avium17
LOG=$B/stage6_v6_out/logs
cd "$KW/kernel"
exec 9>/tmp/vm_build.lock
flock -x 9
export PATH="$AV/prebuilts/clang/host/linux-x86/clang-r596125/bin:$AV/prebuilts/gcc/linux-x86/aarch64/aarch64-linux-android-4.9/bin:$AV/out/host/linux-x86/bin:$PATH"
export ARCH=arm64
MAKEARGS="O=$KW/out ARCH=arm64 CC=clang CLANG_TRIPLE=aarch64-linux-android- CROSS_COMPILE=aarch64-linux-android- LD=ld.lld AR=llvm-ar NM=llvm-nm OBJCOPY=llvm-objcopy OBJDUMP=llvm-objdump STRIP=llvm-strip"
echo "=== toolchain check ==="
which clang; clang --version | head -2
echo "=== olddefconfig ==="
make $MAKEARGS olddefconfig > "$LOG/kw_m1_olddefconfig.log" 2>&1 || { tail -30 "$LOG/kw_m1_olddefconfig.log"; exit 1; }
grep -E "^CONFIG_(VSOCKETS|VSOCKETS_DIAG|NET_SCH_FQ_CODEL|CRYPTO_ZSTD|PSTORE_RAM|PSTORE_CONSOLE|PSTORE_PMSG|ZRAM|KSU|LTO_CLANG)=" "$KW/out/.config" || true
echo "=== build Image.gz + dtbs (-j4) ==="
make $MAKEARGS -j4 Image.gz dtbs > "$LOG/kw_m1_build.log" 2>&1
echo "KW_M1_BUILD_OK"
ls -la "$KW/out/arch/arm64/boot/Image.gz" "$KW/out/arch/arm64/boot/Image" "$KW/out/vmlinux" 2>/dev/null || true
find "$KW/out/arch/arm64/boot/dts" -name "*OP46B1*.dtb" -exec ls -la {} \; 2>/dev/null || true
