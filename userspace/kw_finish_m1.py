#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Post-build: binary-patch init_uts_ns.name.release 4.19.325 -> 5.10.225 (proven V5 method),
then re-gzip Image.  Also asserts the target is exactly the zero-padded data array."""
import gzip, hashlib, os, subprocess, sys

KW = "/mnt/build/cos17_prep/v6/kernel_work"
img = os.path.join(KW, "out/arch/arm64/boot/Image")
vml = os.path.join(KW, "out/vmlinux")
data = bytearray(open(img, "rb").read())
REL = b"4.19.325-cip137-st21-perf-g85cf8d6b4972-dirty"
NEW = b"5.10.225-cip137-st21-perf-g85cf8d6b4972-dirty"

# locate symbol offsets from vmlinux to cross-check target location
nm = subprocess.check_output(["nm", vml]).decode()
syms = {}
for l in nm.splitlines():
    p = l.split()
    if len(p) == 3 and p[2] in ("init_uts_ns", "_text"):
        syms[p[2]] = int(p[0], 16)
exp_off = syms["init_uts_ns"] - syms["_text"] + 0x86

cands = []
i = 0
while True:
    i = data.find(REL, i)
    if i < 0:
        break
    cands.append(i)
    i += 1
print("occurrences of release literal:", [hex(x) for x in cands])
print("expected init_uts_ns.release offset:", hex(exp_off))

# select zero-padded data-array occurrence
targets = [c for c in cands if data[c-8:c] == b"\x00"*8 and data[c+len(REL):c+len(REL)+8] == b"\x00"*8]
print("zero-padded candidates:", [hex(x) for x in targets])
assert len(targets) == 1, "expected exactly one zero-padded release array"
t = targets[0]
assert t == exp_off, "target offset %x != init_uts_ns+0x86 %x" % (t, exp_off)
assert data[t:t+8] == b"4.19.325"
# 4.19.325 -> 5.10.225 : idx0 4->5, idx3 9->0, idx5 3->2 (same 3 bytes as V5 patch)
data[t+0:t+8] = b"5.10.225"
open(img, "wb").write(data)
print("patched init_uts_ns.release ->", bytes(data[t:t+len(REL)]).decode())
print("remaining 4.19.325 release occurrences:", data.count(REL), "5.10.225 occurrences:", data.count(NEW))
assert data.count(NEW) == 1, "should be exactly one patched release string (like V5)"
# also verify vermagic & linux_banner kept 4.19.325
assert b"4.19.325-cip137-st21-perf-g85cf8d6b4972-dirty SMP" in data, "vermagic literal must stay 4.19.325"
assert b"Linux version 4.19.325-cip137-st21-perf-g85cf8d6b4972-dirty" in data, "linux_banner stays 4.19.325"

# re-gzip exactly like kbuild (gzip -n -f -9)
with open(img + ".gz_new", "wb") as f:
    g = gzip.GzipFile(filename="", mode="wb", fileobj=f, compresslevel=9, mtime=0)
    g.write(data); g.close()
os.replace(img + ".gz_new", os.path.join(KW, "out/arch/arm64/boot/Image.gz"))
sz = os.path.getsize(os.path.join(KW, "out/arch/arm64/boot/Image.gz"))
print("new Image.gz size:", sz)
print("Image sha256:", hashlib.sha256(data).hexdigest())
print("Image.gz sha256:", hashlib.sha256(open(os.path.join(KW, "out/arch/arm64/boot/Image.gz"), "rb").read()).hexdigest())
print("KW_FINISH_M1_DONE")
