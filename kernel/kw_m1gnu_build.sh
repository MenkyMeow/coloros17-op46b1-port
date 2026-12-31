#!/usr/bin/env bash
set -euo pipefail
B=/mnt/build/cos17_prep
KW=$B/v6/kernel_work
AV=/mnt/build/avium17
CLANG=$AV/prebuilts/clang/host/linux-x86/clang-r596125
GCC=$AV/prebuilts/gcc/linux-x86/aarch64/aarch64-linux-android-4.9/bin
ARM=$AV/prebuilts/gcc/linux-x86/arm/arm-linux-androideabi-4.9/bin
LOG=$B/stage6_v6_out/logs
exec 9>/tmp/vm_build.lock
flock -x 9

export PATH="$CLANG/bin:$GCC:$AV/out/host/linux-x86/bin:$AV/prebuilts/tools-lineage/linux-x86/bin:$AV/prebuilts/build-tools/linux-x86/bin:$ARM:$PATH"
export LD_LIBRARY_PATH="$CLANG/lib64:${LD_LIBRARY_PATH:-}"
export HIP_PATH=none PERL5LIB="$AV/prebuilts/tools-lineage/common/perl-base" BISON_PKGDATADIR="$AV/prebuilts/build-tools/common/bison"
MAKE="$AV/prebuilts/build-tools/linux-x86/bin/make"
ARGS=(DTC_EXT="$AV/out/host/linux-x86/bin/dtc" -C "$KW/kernel" O="$KW/out" ARCH=arm64 \
  CROSS_COMPILE="$GCC/aarch64-linux-android-" \
  CROSS_COMPILE_ARM32="$ARM/arm-linux-androidkernel-" \
  CROSS_COMPILE_COMPAT="$ARM/arm-linux-androidkernel-" \
  CLANG_TRIPLE=aarch64-linux-gnu- \
  CC=clang LD=ld.lld \
  HOSTCFLAGS="-I/usr/include -I/usr/include/x86_64-linux-gnu" \
  HOSTLDFLAGS="-L/usr/lib/x86_64-linux-gnu -L/usr/lib64 -fuse-ld=lld" \
  HOSTAR="$CLANG/bin/llvm-ar" HOSTCC="$CLANG/bin/clang" HOSTLD="$CLANG/bin/ld.lld" HOSTCXX="$CLANG/bin/clang++" \
  LD="$CLANG/bin/ld.lld" AR="$CLANG/bin/llvm-ar" \
  LLVM=1 LLVM_IAS=1 \
  LZ4="$AV/prebuilts/kernel-build-tools/linux-x86/bin/lz4" \
  LEX="$AV/prebuilts/build-tools/linux-x86/bin/flex" \
  YACC="$AV/prebuilts/build-tools/linux-x86/bin/bison" \
  M4="$AV/prebuilts/build-tools/linux-x86/bin/m4" \
  PAHOLE="$AV/prebuilts/kernel-build-tools/linux-x86/bin/pahole" \
  LIBCLANG_PATH="$CLANG/lib")

echo "=== path check ==="; which clang; clang --version | head -1 || true
cd "$KW/kernel"
echo "=== olddefconfig ==="
"$MAKE" "${ARGS[@]}" olddefconfig > "$LOG/kw_m1gnu_olddefconfig.log" 2>&1 || { tail -30 "$LOG/kw_m1gnu_olddefconfig.log"; exit 1; }
grep -E "^CONFIG_(VSOCKETS|VSOCKETS_DIAG|NET_SCH_FQ_CODEL|CRYPTO_ZSTD|PSTORE_RAM|PSTORE_CONSOLE|PSTORE_PMSG|ZRAM|KSU|LTO_CLANG)=" "$KW/out/.config" || true
echo "=== build Image.gz + dtbs (-j4) ==="
"$MAKE" "${ARGS[@]}" -j4 Image.gz dtbs > "$LOG/kw_m1gnu_build.log" 2>&1
echo "KW_M1GNU_BUILD_OK"
ls -la "$KW/out/arch/arm64/boot/Image.gz" "$KW/out/arch/arm64/boot/Image" "$KW/out/vmlinux"
find "$KW/out/arch/arm64/boot/dts" -name "*OP46B1*.dtb" -exec ls -la {} \; 2>/dev/null || true
