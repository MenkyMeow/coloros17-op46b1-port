#!/usr/bin/env bash
set -euo pipefail
B=/mnt/build/cos17_prep
KW=$B/v6/kernel_work
AV=/mnt/build/avium17
KO=$AV/out/target/product/OP46B1/obj/KERNEL_OBJ
LOG=$B/stage6_v6_out/logs
cd "$KW/kernel"
export PATH="$AV/prebuilts/clang/host/linux-x86/clang-r596125/bin:$AV/prebuilts/gcc/linux-x86/aarch64/aarch64-linux-android-4.9/bin:$AV/out/host/linux-x86/bin:$PATH"
export ARCH=arm64
MAKEARGS="O=$KW/out ARCH=arm64 CC=clang CLANG_TRIPLE=aarch64-linux-android- CROSS_COMPILE=aarch64-linux-android- LD=ld.lld AR=llvm-ar NM=llvm-nm OBJCOPY=llvm-objcopy OBJDUMP=llvm-objdump STRIP=llvm-strip"

echo "=== olddefconfig ==="
make $MAKEARGS olddefconfig > "$LOG/kw_olddefconfig.log" 2>&1 || { tail -30 "$LOG/kw_olddefconfig.log"; exit 1; }
grep -E "^CONFIG_NET_SCH_FQ_CODEL|^CONFIG_CRYPTO_ZSTD|^CONFIG_ZRAM=|^CONFIG_KSU=" "$KW/out/.config"

echo "=== build Image.gz (-j4) ==="
make $MAKEARGS -j4 Image.gz > "$LOG/kw_build.log" 2>&1
echo "KW_BUILD_OK"
ls -la "$KW/out/arch/arm64/boot/Image.gz" "$KW/out/vmlinux" 2>/dev/null || true