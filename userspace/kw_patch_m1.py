#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""M1 kernel source patch (V6 boot-fix):
  - UTS: global release is binary-patched to 5.10.225 (same as proven V5 kernel)
         this source hook makes ONLY the Settings process (comm com.android.set*)
         see the real 4.19.325 release via uname(2) / /proc/version / osrelease.
  - msm_poweroff: download_mode default 1 -> 0 (no EDL 900E on panic).
  - zram: restore default_compressor to lzo-rle (identical to avium17 original);
          zstd capability stays enabled via CONFIG_CRYPTO_ZSTD=y.
"""
import os, sys

K = "/mnt/build/cos17_prep/v6/kernel_work/kernel"

def rf(p): return open(p, encoding="utf-8", errors="ignore").read()
def wf(p, s): open(p, "w", encoding="utf-8").write(s)

# ---------------------------------------------------------------- 1) zram default back to lzo-rle
p = K + "/drivers/block/zram/zram_drv.c"
s = rf(p)
if 'static const char *default_compressor = "zstd";' in s:
    s = s.replace('static const char *default_compressor = "zstd";',
                  'static const char *default_compressor = "lzo-rle";', 1)
    wf(p, s); print("[1] zram default_compressor -> lzo-rle (zstd 后端保留)")
else:
    print("[1] zram default_compressor already", "lzo-rle" if '"lzo-rle"' in s else "other?")

# ---------------------------------------------------------------- 2) kernel/sys.c helper + newuname hook
p = K + "/kernel/sys.c"
s = rf(p)
if "op46b1_uts_is_settings" not in s:
    anchor = "DECLARE_RWSEM(uts_sem);\n"
    assert anchor in s, "uts_sem anchor missing"
    helper = anchor + r'''
/*
 * OP46B1 V6-M1: the compiled-in release string (init_uts_ns.name.release) is
 * binary-patched to 5.10.225 exactly like the proven V5 kernel, so every
 * process (init/system_server/vintf/zygote/...) sees 5.10.225. Only the
 * Settings app process (comm "com.android.settings" -> 15 chars) gets the real
 * 4.19.325 back, so 关于本机 displays the true kernel version.
 */
bool op46b1_uts_is_settings(void)
{
	return strncmp(current->comm, "com.android.set", 15) == 0;
}

'''
    s = s.replace(anchor, helper, 1)
    old = """SYSCALL_DEFINE1(newuname, struct new_utsname __user *, name)
{
	struct new_utsname tmp;

	down_read(&uts_sem);
	memcpy(&tmp, utsname(), sizeof(tmp));
	up_read(&uts_sem);
	if (copy_to_user(name, &tmp, sizeof(tmp)))
		return -EFAULT;
"""
    new = """SYSCALL_DEFINE1(newuname, struct new_utsname __user *, name)
{
	struct new_utsname tmp;

	down_read(&uts_sem);
	memcpy(&tmp, utsname(), sizeof(tmp));
	up_read(&uts_sem);
	if (op46b1_uts_is_settings() &&
	    strncmp(tmp.release, "5.10.225", 8) == 0)
		memcpy(tmp.release, "4.19.325", 8);
	if (copy_to_user(name, &tmp, sizeof(tmp)))
		return -EFAULT;
"""
    assert s.count(old) == 1, "newuname block count=%d" % s.count(old)
    s = s.replace(old, new, 1)
    wf(p, s)
    print("[2] kernel/sys.c patched (helper + newuname)")
else:
    print("[2] kernel/sys.c already patched")

# ---------------------------------------------------------------- 3) include/linux/utsname.h decl
p = K + "/include/linux/utsname.h"
s = rf(p)
if "op46b1_uts_is_settings" not in s:
    idx = s.rfind("#endif")
    decl = "\n/* OP46B1 V6-M1: Settings-only real release override (kernel/sys.c) */\nextern bool op46b1_uts_is_settings(void);\n\n"
    s = s[:idx] + decl + s[idx:]
    wf(p, s)
    print("[3] utsname.h decl added")
else:
    print("[3] utsname.h already has decl")

# ---------------------------------------------------------------- 4) kernel/utsname_sysctl.c osrelease read
p = K + "/kernel/utsname_sysctl.c"
s = rf(p)
if "op46b1_uts_is_settings" not in s:
    old = """	down_read(&uts_sem);
	memcpy(tmp_data, get_uts(table), sizeof(tmp_data));
	up_read(&uts_sem);
	r = proc_dostring(&uts_table, write, buffer, lenp, ppos);
"""
    new = """	down_read(&uts_sem);
	memcpy(tmp_data, get_uts(table), sizeof(tmp_data));
	up_read(&uts_sem);
	if (!write && table->procname && strcmp(table->procname, "osrelease") == 0 &&
	    op46b1_uts_is_settings() &&
	    strncmp(tmp_data, "5.10.225", 8) == 0)
		memcpy(tmp_data, "4.19.325", 8);
	r = proc_dostring(&uts_table, write, buffer, lenp, ppos);
"""
    assert old in s, "utsname_sysctl pattern missing"
    s = s.replace(old, new, 1)
    wf(p, s)
    print("[4] kernel/utsname_sysctl.c patched")
else:
    print("[4] utsname_sysctl.c already patched")

# ---------------------------------------------------------------- 5) fs/proc/version.c
p = K + "/fs/proc/version.c"
s = rf(p)
if "op46b1_uts_is_settings" not in s:
    old = """static int version_proc_show(struct seq_file *m, void *v)
{
	seq_printf(m, linux_proc_banner,
		utsname()->sysname,
		utsname()->release,
		utsname()->version);
	return 0;
}"""
    new = """static int version_proc_show(struct seq_file *m, void *v)
{
	const char *rel = utsname()->release;
	char relbuf[65];

	if (op46b1_uts_is_settings() && strncmp(rel, "5.10.225", 8) == 0) {
		strncpy(relbuf, rel, sizeof(relbuf) - 1);
		relbuf[sizeof(relbuf) - 1] = '\\0';
		memcpy(relbuf, "4.19.325", 8);
		rel = relbuf;
	}
	seq_printf(m, linux_proc_banner,
		utsname()->sysname,
		rel,
		utsname()->version);
	return 0;
}"""
    assert old in s, "version.c pattern missing"
    s = s.replace(old, new, 1)
    wf(p, s)
    print("[5] fs/proc/version.c patched")
else:
    print("[5] version.c already patched")

# ---------------------------------------------------------------- 6) msm-poweroff download_mode default 0
p = K + "/drivers/power/reset/msm-poweroff.c"
s = rf(p)
if "static int download_mode = 1;" in s:
    s = s.replace("static int download_mode = 1;", "static int download_mode = 0;", 1)
    wf(p, s)
    print("[6] msm-poweroff download_mode default -> 0")
elif "static int download_mode = 0;" in s:
    print("[6] msm-poweroff download_mode already 0")
else:
    raise SystemExit("[6] download_mode declaration not found!")

# ---------------------------------------------------------------- 7) .config: VSOCKETS
cfg = "/mnt/build/cos17_prep/v6/kernel_work/out/.config"
t = open(cfg).read()
if "# CONFIG_VSOCKETS is not set" in t:
    t = t.replace("# CONFIG_VSOCKETS is not set", "CONFIG_VSOCKETS=y")
if "# CONFIG_VSOCKETS_DIAG is not set" in t:
    t = t.replace("# CONFIG_VSOCKETS_DIAG is not set", "CONFIG_VSOCKETS_DIAG=y")
if "CONFIG_VSOCKETS_DIAG" not in t:
    t = t.replace("CONFIG_VSOCKETS=y", "CONFIG_VSOCKETS=y\nCONFIG_VSOCKETS_DIAG=y")
open(cfg, "w").write(t)
print("[7] .config: VSOCKETS/VSOCKETS_DIAG set (olddefconfig will finalize)")

# verify binder_freeze / pstore / zstd exist in source/config
b = rf(K + "/drivers/android/binder.c")
print("[8] binder_freeze present:", "BINDER_FREEZE" in b, "GET_FROZEN_INFO:", "BINDER_GET_FROZEN_INFO" in b)
for k in ("CONFIG_PSTORE_RAM=y", "CONFIG_PSTORE_CONSOLE=y", "CONFIG_PSTORE_PMSG=y", "CONFIG_CRYPTO_ZSTD=y", "CONFIG_NET_SCH_FQ_CODEL=y"):
    print("    config:", k, "->", k in open(cfg).read())
print("KW_PATCH_M1_DONE")
