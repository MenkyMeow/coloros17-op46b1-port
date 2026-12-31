#!/usr/bin/env python3
"""
Patch libqcodec2_v4l2codec.so (32-bit Thumb-2) to eliminate VENUS_UBWC (0x7fa30c06)
and TP10_UBWC (0x7fa30c09) from decoder output negotiation while leaving
PixelFormatInputHelper (encoder input for H.265 screen recording) untouched.
"""
import struct, subprocess, sys
from pathlib import Path

orig_path = Path("/mnt/build/cos17_prep/v6/backup_m6/libqcodec2_v4l2codec.so.orig")
out_path = Path("/mnt/build/cos17_prep/v6/out_m6/lib/libqcodec2_v4l2codec.so")
objdump = "/mnt/build/avium17/prebuilts/clang/host/linux-x86/clang-r547379/bin/llvm-objdump"

data = bytearray(orig_path.read_bytes())

# 1. PixelFormatOutputHelper default output format instruction at VA 0x3fcb8 (file off 0x3ecb8)
#    f640 4006 (LE bytes: 40 f6 06 40) = movw r0, #0x0c06 -> VENUS_UBWC (0x7fa30c06)
#    Replace with f640 4004 (LE bytes: 40 f6 04 40) = movw r0, #0x0c04 -> VENUS linear (0x7fa30c04)
off_insn = 0x3ecb8
expected_insn = bytes.fromhex("40f60640c7f6a370")
actual_insn = bytes(data[off_insn:off_insn+8])
assert actual_insn == expected_insn, f"Unexpected insn at {hex(off_insn)}: {actual_insn.hex()}"
data[off_insn:off_insn+4] = bytes.fromhex("40f60440")
print(f"[PATCH 1] file@{hex(off_insn)} (VA 0x3fcb8): {expected_insn[:4].hex()} -> {bytes(data[off_insn:off_insn+4]).hex()} (movw r0, #0xc04 linear VENUS)")

# 2. PixelFormatOutputHelper supported output format table at VA 0x3fe78 (file off 0x3ee78)
#    [0x7fa30c04, 0x7fa30c06, 0x7fa30c09, 0x7fa30c0a]
#    -> [0x7fa30c04, 0x7fa30c04, 0x7fa30c0a, 0x7fa30c0a] (linear VENUS & linear P010 only)
off_tbl = 0x3ee78
expected_tbl = (0x7fa30c04, 0x7fa30c06, 0x7fa30c09, 0x7fa30c0a)
actual_tbl = struct.unpack_from("<4I", data, off_tbl)
assert actual_tbl == expected_tbl, f"Unexpected table at {hex(off_tbl)}: {[hex(x) for x in actual_tbl]}"
new_tbl = (0x7fa30c04, 0x7fa30c04, 0x7fa30c0a, 0x7fa30c0a)
struct.pack_into("<4I", data, off_tbl, *new_tbl)
print(f"[PATCH 2] file@{hex(off_tbl)} (VA 0x3fe78): {[hex(x) for x in actual_tbl]} -> {[hex(x) for x in new_tbl]}")

# Verify PixelFormatInputHelper at file off 0x3cac8 (VA 0x3dac8) is UNTOUCHED
input_insn = bytes(data[0x3cac8:0x3cad0])
assert input_insn == bytes.fromhex("40f60640c7f6a370"), f"Input helper unexpectedly changed: {input_insn.hex()}"
print(f"[KEEP]    file@0x3cac8 (VA 0x3dac8) PixelFormatInputHelper untouched: {input_insn.hex()}")

out_path.parent.mkdir(parents=True, exist_ok=True)
out_path.write_bytes(data)
print(f"[OK] Wrote {out_path} ({len(data)} bytes)")

print("\n=== BEFORE disassembly (VA 0x3fcb4..0x3fcc4) ===")
subprocess.run([objdump, "-d", "--triple=thumbv7-none-linux-android", "--start-address=0x3fcb4", "--stop-address=0x3fcc4", str(orig_path)], check=True)
print("=== AFTER disassembly (VA 0x3fcb4..0x3fcc4) ===")
subprocess.run([objdump, "-d", "--triple=thumbv7-none-linux-android", "--start-address=0x3fcb4", "--stop-address=0x3fcc4", str(out_path)], check=True)
