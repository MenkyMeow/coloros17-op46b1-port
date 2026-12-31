#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B0: apply the exact same 3-byte init_uts_ns.name.release patch as boot_v5, re-gzip Image."""
import gzip, hashlib, os, subprocess

BW = "/mnt/build/cos17_prep/v6/kernel_b0_work"
img = BW + "/out/arch/arm64/boot/Image"
vml = BW + "/out/vmlinux"
data = bytearray(open(img, "rb").read())
REL = b"4.19.325-cip137-st21-perf-g85cf8d6b4972-dirty"
NEW = b"5.10.225-cip137-st21-perf-g85cf8d6b4972-dirty"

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
    if i < 0: break
    cands.append(i); i += 1
print("release literal occurrences:", [hex(x) for x in cands])
print("expected init_uts_ns.release offset:", hex(exp_off))
targets = [c for c in cands if data[c-8:c] == b"\x00"*8 and data[c+len(REL):c+len(REL)+8] == b"\x00"*8]
print("zero-padded candidates:", [hex(x) for x in targets])
assert len(targets) == 1 and targets[0] == exp_off
t = targets[0]
data[t:t+8] = b"5.10.225"
open(img, "wb").write(data)
print("patched release:", bytes(data[t:t+len(REL)]).decode())
assert data.count(NEW) == 1 and data.count(REL) == 5
assert b"4.19.325-cip137-st21-perf-g85cf8d6b4972-dirty SMP" in data
with open(img + ".gz_new", "wb") as f:
    g = gzip.GzipFile(filename="", mode="wb", fileobj=f, compresslevel=9, mtime=0)
    g.write(data); g.close()
os.replace(img + ".gz_new", BW + "/out/arch/arm64/boot/Image.gz")
print("Image sha256:", hashlib.sha256(data).hexdigest())
print("Image.gz size:", os.path.getsize(BW + "/out/arch/arm64/boot/Image.gz"))
print("Image.gz sha256:", hashlib.sha256(open(BW + "/out/arch/arm64/boot/Image.gz", "rb").read()).hexdigest())
print("KW_B0_FINISH_DONE")
