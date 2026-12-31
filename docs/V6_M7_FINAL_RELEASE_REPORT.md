# OPPO Reno (OP46B1) ColorOS 17.0.2.300 V6-M7-FINAL Release Report

Date: 2026-12-30 (UTC)

## Base Artifacts Reused (Unmodified)
- `boot_m5.img`: SHA-256 `83ba3d1550b91221844df89ce7e3837701f7d50c30782fca92f61f0feb098b63`
- `vbmeta_m5.img`: SHA-256 `29dc0228d54ea3ada404511338005995e76b2bd5216fe8ad948199fd8d66396c`
- `vendor.qti.hardware.display.composer-service`: MD5 `f2c9a2bcafb2405dcca3508da7453a44`
- `/mnt/build/avium17/`: untouched; zero `service.sh` / `early.sh`.

## SELinux CIL Fix Applied (Gate 3)
In `/mnt/build/cos17_prep/v6/ven_root/etc/selinux/vendor_sepolicy.cil` (lines 20543-20551):
- Changed comment prefix `#` to CIL comment `;`.
- Mapped platform types to versioned attributes (`sysfs_202604`, `system_app_202604`, `surfaceflinger_202604`, `system_server_202604`).
- Changed undefined `misc_data_file` to `system_data_file_202604` (matching `/data/misc/op46b1_port/fod_state`).
- Preserved SELinux xattr `security.selinux="u:object_r:vendor_configs_file:s0"`.

## Rebuilt EROFS Images
- `system.img`: `4600184832` bytes (< 5213519872)
- `vendor_v6.img`: `264302592` bytes (< 1996488704)
- `odm_v6.img`: `13189120` bytes (< 268435456)

## 6/6 Hard Gates Summary
1. `fsck.erofs`: PASS (`system.img`, `vendor_v6.img`, `odm_v6.img` — both avium & host)
2. SELinux xattr completeness: `XATTR_MISSING=0`
3. `secilc -m -M true -G -N -v -c 31`: `SECILC_OK policy=1791992 bytes`
4. `property_info_checker`: `PROPINFO_OK`
5. `checkvintf --check-compat --kernel 5.10.225`: `CHECKVINTF_RC=0`, `COMPATIBLE`
6. `check_perm_defs_gate.py`: `PERM_SCAN files=222 unique_defs=35 parse_errors=0 orphans=0 duplicates=0`, `PERM_DEFS_GATE_PASS`

## Release Archive (`release_v6_m7_final`)
- `7z t`: `Everything is Ok` (Folders: 1, Files: 13, Size: 5023185300, Compressed: 4183387305)
- `一键刷机.bat`: 3851 bytes (GBK/cp936 + CRLF, zero forbidden fastboot commands)
- `README.txt`: 1962 bytes (GBK/cp936 + CRLF, zero forbidden fastboot commands)
- `cos17_op46b1_v6_m7_final_fastboot_f56.7z.001`: `1468006400` bytes — SHA-256 `d01d042fc6abd53bde55124757ff6dfc7be4301c6bc593d26a3a0d3c2ec2509b`
- `cos17_op46b1_v6_m7_final_fastboot_f56.7z.002`: `1468006400` bytes — SHA-256 `4b01d8e06096114e0f44fd4b1105ae5d857447524d5f61a65a8061a1649a93e1`
- `cos17_op46b1_v6_m7_final_fastboot_f56.7z.003`: `1247374505` bytes — SHA-256 `75e4c7f75fe6ec6b59976e6ead9f42df3a74f2e2883ad24819bfdfc41d897713`
