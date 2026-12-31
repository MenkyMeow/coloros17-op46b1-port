#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""V6-P2 kernel source patches (runs inside v6/kernel_work/kernel only)."""
import os, re, sys

K = "/mnt/build/cos17_prep/v6/kernel_work/kernel"

def rf(p): return open(p, encoding="utf-8", errors="ignore").read()
def wf(p, s): open(p, "w", encoding="utf-8").write(s)

# ---------------------------------------------------------------- 1) kernel/sys.c: uid-filtered UTS
p = K + "/kernel/sys.c"
s = rf(p)
if "op46b1_uts_spoof_wanted" not in s:
    # includes
    if "#include <linux/cred.h>" not in s:
        s = s.replace("#include <linux/version.h>", "#include <linux/version.h>\n#include <linux/cred.h>\n#include <linux/uidgid.h>", 1)
    helper = r'''
/*
 * OP46B1 V6-P2: UID-granular UTS release spoof (4.19.325 -> 5.10.225).
 * Android 17's checkvintf / VintfObject (running in init / system_server / vintf,
 * uid 0 or 1000) needs a 5.10.x UTS release to pass FCM 7. The Settings app
 * (com.android.settings, sharedUserId android.uid.system) and zygote (which
 * initialises Java's System.getProperty("os.version")) must keep seeing the
 * real 4.19.325 kernel.
 */
bool op46b1_uts_spoof_wanted(void)
{
	uid_t uid = (uid_t)__kuid_val(current_uid());

	if (uid != 0 && uid != 1000)
		return false;
	if (strncmp(current->comm, "com.android.set", 15) == 0)
		return false;
	if (strncmp(current->comm, "zygote", 6) == 0)
		return false;
	return true;
}

'''
    anchor = "DECLARE_RWSEM(uts_sem);\n"
    assert anchor in s
    s = s.replace(anchor, anchor + helper, 1)
    old = """	down_read(&uts_sem);
	memcpy(&tmp, utsname(), sizeof(tmp));
	up_read(&uts_sem);
	if (copy_to_user(name, &tmp, sizeof(tmp)))
		return -EFAULT;
"""
    new = """	down_read(&uts_sem);
	memcpy(&tmp, utsname(), sizeof(tmp));
	up_read(&uts_sem);
	if (op46b1_uts_spoof_wanted() &&
	    strncmp(tmp.release, "4.19.325", 8) == 0)
		memcpy(tmp.release, "5.10.225", 8);
	if (copy_to_user(name, &tmp, sizeof(tmp)))
		return -EFAULT;
"""
    assert s.count(old) >= 1, "newuname pattern not found"
    # only replace the first occurrence (SYSCALL_DEFINE1(newuname))
    s = s.replace(old, new, 1)
    wf(p, s)
    print("[1] kernel/sys.c patched")
else:
    print("[1] kernel/sys.c already patched")

# ---------------------------------------------------------------- 2) include/linux/utsname.h decl
p = K + "/include/linux/utsname.h"
s = rf(p)
if "op46b1_uts_spoof_wanted" not in s:
    idx = s.rfind("#endif")
    decl = "\n/* OP46B1 V6-P2 uid-granular UTS spoof helper (kernel/sys.c) */\nextern bool op46b1_uts_spoof_wanted(void);\n\n"
    s = s[:idx] + decl + s[idx:]
    wf(p, s)
    print("[2] include/linux/utsname.h decl added")
else:
    print("[2] utsname.h already has decl")

# ---------------------------------------------------------------- 3) kernel/utsname_sysctl.c: /proc/sys/kernel/osrelease
p = K + "/kernel/utsname_sysctl.c"
s = rf(p)
if "op46b1_uts_spoof_wanted" not in s:
    old = """	down_read(&uts_sem);
	memcpy(tmp_data, get_uts(table), sizeof(tmp_data));
	up_read(&uts_sem);
	r = proc_dostring(&uts_table, write, buffer, lenp, ppos);
"""
    new = """	down_read(&uts_sem);
	memcpy(tmp_data, get_uts(table), sizeof(tmp_data));
	up_read(&uts_sem);
	if (!write && table->procname && strcmp(table->procname, "osrelease") == 0 &&
	    op46b1_uts_spoof_wanted() &&
	    strncmp(tmp_data, "4.19.325", 8) == 0)
		memcpy(tmp_data, "5.10.225", 8);
	r = proc_dostring(&uts_table, write, buffer, lenp, ppos);
"""
    assert old in s
    s = s.replace(old, new, 1)
    wf(p, s)
    print("[3] kernel/utsname_sysctl.c patched")
else:
    print("[3] utsname_sysctl.c already patched")

# ---------------------------------------------------------------- 4) fs/proc/version.c: /proc/version
p = K + "/fs/proc/version.c"
s = rf(p)
if "op46b1_uts_spoof_wanted" not in s:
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

	if (op46b1_uts_spoof_wanted() && strncmp(rel, "4.19.325", 8) == 0) {
		strncpy(relbuf, rel, sizeof(relbuf) - 1);
		relbuf[sizeof(relbuf) - 1] = '\\0';
		memcpy(relbuf, "5.10.225", 8);
		rel = relbuf;
	}
	seq_printf(m, linux_proc_banner,
		utsname()->sysname,
		rel,
		utsname()->version);
	return 0;
}"""
    assert old in s
    s = s.replace(old, new, 1)
    wf(p, s)
    print("[4] fs/proc/version.c patched")
else:
    print("[4] fs/proc/version.c already patched")

# ---------------------------------------------------------------- 5) zram default compressor -> zstd
p = K + "/drivers/block/zram/zram_drv.c"
s = rf(p)
if 'default_compressor = "zstd"' not in s:
    s2 = s.replace('static const char *default_compressor = "lzo-rle";',
                   'static const char *default_compressor = "zstd";')
    assert s2 != s, "zram default_compressor line not found"
    wf(p, s2)
    print("[5] zram default compressor -> zstd")
else:
    print("[5] zram default already zstd")

# ---------------------------------------------------------------- 6) .config: NET_SCH_FQ_CODEL=y
cfg = "/mnt/build/cos17_prep/v6/kernel_work/out/.config"
if os.path.exists(cfg):
    t = open(cfg).read()
    t2 = t.replace("# CONFIG_NET_SCH_FQ_CODEL is not set", "CONFIG_NET_SCH_FQ_CODEL=y")
    assert "CONFIG_NET_SCH_FQ_CODEL=y" in t2
    assert "CONFIG_CRYPTO_ZSTD=y" in t2
    open(cfg, "w").write(t2)
    print("[6] .config: NET_SCH_FQ_CODEL=y (CRYPTO_ZSTD=y already)")
else:
    print("[6] WARN: .config not copied yet:", cfg)

# ---------------------------------------------------------------- verify binder_freeze present
b = rf(K + "/drivers/android/binder.c")
print("[7] binder_freeze present:", "BINDER_FREEZE" in b, "GET_FROZEN_INFO:", "BINDER_GET_FROZEN_INFO" in b)
print("KW_PATCH_DONE")