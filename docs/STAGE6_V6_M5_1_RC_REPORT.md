# OPPO Reno (OP46B1 / PCAM00) ColorOS 17.0.2.300 — V6-M5.1-RC Hotfix Report

- Build Date: 2026-12-30
- Kernel: Reused `boot_m5.img` / `vbmeta_m5.img` (NO kernel rebuild)
- Vendor/ODM: Reused `vendor_v6.img` / `odm_v6.img`
- System: Repacked `system.img` only (`4552732672` bytes)

## Hotfixes Applied
1. **Second-screen crash (`Duplicate permission definition for android.permission.READ_LOGS`)**:
   - Root cause: `v6_m5_apply_userspace.py`'s `prune_xml_blocks()` removed only the opening `<privapp-permissions package="com.redteamobile.roaming.deamon">` line, leaving 8 orphaned `<permission .../>` lines + closing `</privapp-permissions>` directly under `<permissions>` in:
     - `sys_root/system/etc/permissions/privapp-permissions-oplus.xml`
     - `sys_root/product/etc/permissions/privapp-permissions-oplus.xml`
     - `sys_root/system_ext/etc/permissions/privapp-permissions-oplus-common.xml`
   - Fixed all 3 files and hardened `prune_xml_blocks()`.
   - Added permanent **Gate 6 (`check_perm_defs_gate.py`)**: `PERM_SCAN files=222 unique_defs=35 parse_errors=0 orphans=0 duplicates=0` -> **`PERM_DEFS_GATE_PASS`**.
2. **Restored V6-M4 working bootanimation**:
   - Repacked stock `bootanimation.zip` (`1044807` B) & `rbootanimation.zip` (`320233` B) with M4's verified `g 1080 359 0 990 60` header and `ZIP_STORED`.
3. **Fixed `一键刷机.bat` (GBK + CRLF)**:
   - Removed `fastboot reboot recovery` from mode `[1] 全新安装` (OP46B1 Bootloader boots normally instead of entering Recovery) and replaced it with clear Chinese instructions to select **Recovery Mode** via Fastboot volume/power keys (or force power-off + `Vol- + Power`) -> `Format data`.
   - Passed hard gate: `GBK+CRLF+NO_REBOOT_RECOVERY PASS` (3841 bytes).

## Verification Gates
- Gate 1 / 1b (`fsck.erofs` 1.7.1 & 1.9.4): rc=0
- Gate 2 (`security.selinux` xattr): `XATTR_TOTAL 18114 MISSING 0`
- Gate 3 (`secilc -c 31`): `SECILC_OK policy=1791968 bytes`
- Gate 4 (`property_info_checker`): `PROPINFO_RC=0 LINES=0`
- Gate 5 (`checkvintf --check-compat --kernel 5.10.225`): `COMPATIBLE`
- Gate 6 (`check_perm_defs_gate.py`): `PERM_DEFS_GATE_PASS` (222 files, 35 unique defs, 0 errors, 0 orphans, 0 duplicates)
- `v6_m5_final_checks.sh`: `M5_STATIC_CHECKS_FAIL=0`
- `7z t cos17_op46b1_v6_m5_1_rc_fastboot_f56.7z.001`: `Everything is Ok`
