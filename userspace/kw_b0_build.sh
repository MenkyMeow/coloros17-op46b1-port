#!/usr/bin/env bash
set -euo pipefail
B=/mnt/build/cos17_prep
BW=$B/v6/kernel_b0_work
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

echo "=== path check ==="; which clang; clang --version | head -1 || true
echo "=== make version ==="; "$AV/prebuilts/build-tools/linux-x86/bin/make" --version | head -1 || true

cd "$BW/kernel"
"$AV/prebuilts/build-tools/linux-x86/bin/make" -j4 \
  DTC_EXT="$AV/out/host/linux-x86/bin/dtc" \
  -C "$BW/kernel" O="$BW/out" ARCH=arm64 \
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
  LIBCLANG_PATH="$CLANG/lib" \
  Image.gz > "$LOG/kw_b0_build.log" 2>&1
echo "KW_B0_BUILD_OK"
ls -la "$BW/out/arch/arm64/boot/Image.gz" "$BW/out/arch/arm64/boot/Image" "$BW/out/vmlinux"
