#!/usr/bin/env bash
# V6-M2-RC -> V6-FINAL (M3): 一键切回标准发布版 ADB 机制（默认关闭，由开发者选项控制）
# 用法（在构建机 VM 上，需 root/sudo 写 sys_root）：sudo bash /mnt/build/cos17_prep/v6/switch_to_v6_final.sh
# 注意：仅修改 sys_root 的用户态属性/init 脚本；vendor.usb.use_gadget_hal=1 保持不动（改 0 会卡第二屏且失联）。
set -euo pipefail
B=/mnt/build/cos17_prep
S=$B/v6/sys_root
V=$B/v6/ven_root
python3 - "$S" "$V" <<"PY"
import os, re, sys, shutil
S, V = sys.argv[1], sys.argv[2]
def backup(p):
    b = p + ".pre_final"
    if os.path.exists(p) and not os.path.exists(b):
        shutil.copy2(p, b)
        os.system("chmod --reference=%s %s >/dev/null 2>&1 || true" % (p, b))

# 1) system/build.prop: remove debug adb override (ro.adb.secure=0 / ro.debuggable=1)
sp = os.path.join(S, "system/build.prop")
backup(sp)
lines = open(sp, encoding="utf-8").read().splitlines(keepends=True)
out, n_removed = [], []
for l in lines:
    k = l.split("=", 1)[0].strip()
    if k in ("ro.adb.secure", "ro.debuggable"):
        n_removed.append(l.strip()); continue
    out.append(l)
open(sp, "w", encoding="utf-8").writelines(out)
print("[switch_to_v6_final] system/build.prop removed:", n_removed or "none (already final)")

# 2) product/etc/init/zz_op46b1_port.rc: drop forced persist.sys.usb.config=mtp,adb & start adbd
rp = os.path.join(S, "product/etc/init/zz_op46b1_port.rc")
backup(rp)
rl = open(rp, encoding="utf-8").read().splitlines(keepends=True)
ro, n_rm = [], []
skip_block = False
for l in rl:
    s = l.strip()
    if s.startswith("on property:sys.boot_completed=1"):
        skip_block = True; ro.append(l); continue
    if s.startswith("on ") and not s.startswith("on property:sys.boot_completed=1"):
        skip_block = False
    if s in ("setprop persist.sys.usb.config mtp,adb", "setprop sys.usb.config mtp,adb", "start adbd"):
        n_rm.append(s); continue
    ro.append(l)
# drop now-empty boot_completed block if it has no children left
txt = "".join(ro)
txt = re.sub(r"on property:sys\\.boot_completed=1\\n(?=\\S|\\Z)", "", txt)
open(rp, "w", encoding="utf-8").write(txt)
print("[switch_to_v6_final] zz_op46b1_port.rc removed:", n_rm or "none (already final)")

# 3) my_product/build.prop: keep mtp,adb only as user-facing default? standard: leave as is; ensure no debug adb hack
mp = os.path.join(S, "my_product/build.prop")
if os.path.exists(mp):
    mtxt = open(mp, encoding="utf-8").read()
    print("[switch_to_v6_final] my_product persist.sys.usb.config =", re.findall(r"^persist\\.sys\\.usb\\.config=.*$", mtxt, re.M))

# 4) verify red lines
vp = os.path.join(V, "build.prop")
vtxt = open(vp, encoding="utf-8").read() if os.path.exists(vp) else ""
m = re.findall(r"^vendor\\.usb\\.use_gadget_hal=.*$", vtxt, re.M)
print("[switch_to_v6_final] vendor.usb.use_gadget_hal =", m)
assert any(x.strip().endswith("=1") for x in m), "vendor.usb.use_gadget_hal must stay 1!"
print("[switch_to_v6_final] DONE. Re-run repack + gates (v6_repack_gates.sh) after this.")
PY
