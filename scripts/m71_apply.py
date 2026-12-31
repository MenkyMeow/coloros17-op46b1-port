#!/usr/bin/env python3
import hashlib, json, os, re, shutil, subprocess, sys, xml.etree.ElementTree as ET
from pathlib import Path

B = Path('/mnt/build/cos17_prep')
V6 = B / 'v6'
R = V6 / 'sys_root'
V = V6 / 'ven_root'
O = V6 / 'odm_root_m7'
ST = V6 / 'm71_staging'
BK = V6 / 'backup_m71'
BK.mkdir(parents=True, exist_ok=True)
AV = Path('/mnt/build/avium17')
H = AV / 'out/host/linux-x86/bin'
SIGNAPK = AV / 'out/host/linux-x86/framework/signapk.jar'
RELCERT = Path('<BUILD_KEYS_DIR>/release-keys/<REDACTED_KEY_FILE>')
RELPK8 = Path('<BUILD_KEYS_DIR>/release-keys/<REDACTED_KEY_FILE>')

report = {'backups': [], 'replaced': {}, 'build_prop_edits': [], 'rc_notes': [], 'redlines': {}}

def sh(cmd, env=None, check=True):
    r = subprocess.run(cmd, capture_output=True, env=env)
    if check and r.returncode != 0:
        raise RuntimeError(f'CMD FAILED rc={r.returncode}: {cmd}\nSTDOUT:{r.stdout.decode(errors="replace")}\nSTDERR:{r.stderr.decode(errors="replace")}')
    return r

def sha256(p: Path):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()

def get_ctx(p: Path):
    try:
        return os.getxattr(str(p), 'security.selinux').decode()
    except OSError:
        return None

def set_meta(p: Path, mode, uid, gid, ctx):
    os.chown(str(p), uid, gid)
    os.chmod(str(p), mode)
    if ctx is not None:
        os.setxattr(str(p), 'security.selinux', ctx.encode())

def backup(p: Path):
    key = str(p).replace(str(V6) + '/', '').replace('/', '__')
    orig = BK / (key + '.orig')
    marker = BK / (key + '.new_marker')
    if not p.exists():
        if not marker.exists():
            marker.write_text('introduced_by_m71; delete on rollback\n', encoding='utf-8')
        return
    if not orig.exists() and not marker.exists():
        shutil.copyfile(p, orig)
        (BK / (key + '.ctx')).write_text(get_ctx(p) or '', encoding='utf-8')
        st = p.stat()
        (BK / (key + '.mode')).write_text(f'{st.st_mode & 0o7777:04o} {st.st_uid} {st.st_gid}\n', encoding='utf-8')
        report['backups'].append(str(p))

def write_keep_ctx(p: Path, text: str):
    ctx = get_ctx(p)
    st = p.stat()
    data = text.replace('\r\n', '\n').replace('\r', '\n').encode('utf-8')
    # In-place open preserves inode (and xattr), then explicitly re-apply meta
    with open(p, 'wb') as f:
        f.write(data)
        f.flush()
    set_meta(p, st.st_mode & 0o7777, st.st_uid, st.st_gid, ctx)

# 0. Verify staged files hashes before touching anything
expected_staged = {
    'halshims_patched.jar': '7fef157e09ad939dbf68c0ff6ae21d3e72c19c79d525cabda17be913ec4bf8cd',
    'Op46b1MotorHelper_patched.apk': '329f866cc4339718c0f3f4784e68f47c051bcf1a7ad2e6b73ee59dfba9ac2f0c',
    'nfc_nci_nxp_snxxx_patched.so': '2272b627618107784c2227e474f6a87b89f037050e442f839215d757d94e79ce',
    'config_product_com.android.providers.settings.xml': '27e9aeafd87ff376ff536852e902dbf04a4968bbaf3c7a42743240b48e82e001',
    'system_ext_sepolicy.cil': 'a27fb18f12b92e4b6556b85b4a37ea06e809ea59ea37073941ae544d208b1b0d',
    'vendor_sepolicy.cil': '5eefc0220bd81ed36c20c48b9608fb102c88021f90e286e655707d44c9ed4470',
}
for fn, h in expected_staged.items():
    got = sha256(ST / fn)
    assert got == h, f'Staged {fn} sha mismatch: {got}'

# 1. Plain binary/direct copies with explicit xattr & mode & owner
direct_jobs = [
    (ST/'halshims_patched.jar', R/'system_ext/op46b1_port/halshims.jar', 'u:object_r:system_file:s0'),
    (ST/'nfc_nci_nxp_snxxx_patched.so', V/'lib64/nfc_nci_nxp_snxxx.so', 'u:object_r:vendor_file:s0'),
    (ST/'config_product_com.android.providers.settings.xml', R/'my_product/etc/extension/config_product_com.android.providers.settings.xml', 'u:object_r:system_file:s0'),
    (ST/'system_ext_sepolicy.cil', R/'system_ext/etc/selinux/system_ext_sepolicy.cil', 'u:object_r:system_file:s0'),
    (ST/'vendor_sepolicy.cil', V/'etc/selinux/vendor_sepolicy.cil', 'u:object_r:vendor_configs_file:s0'),
]
for src, dst, ctx in direct_jobs:
    backup(dst)
    shutil.copyfile(src, dst)
    set_meta(dst, 0o644, 0, 0, ctx)
    assert sha256(dst) == sha256(src), f'Post-copy sha mismatch at {dst}'
    assert get_ctx(dst) == ctx, f'Post-copy ctx mismatch at {dst}: {get_ctx(dst)}'
    st = dst.stat()
    report['replaced'][str(dst)] = {'bytes': st.st_size, 'sha256': sha256(dst), 'ctx': get_ctx(dst), 'mode': oct(st.st_mode & 0o7777)}
    print(f'[OK direct] {dst} {st.st_size}B sha={sha256(dst)[:16]}... ctx={ctx}')

# 2. Motor APK: zipalign -f 4, releasekey sign, verify align + cert, install with xattr
aligned = Path('/tmp/m71_motor_aligned.apk')
signed_tmp = Path('/tmp/m71_motor_signed.apk')
for t in (aligned, signed_tmp):
    if t.exists(): t.unlink()
sh([str(H/'zipalign'), '-f', '4', str(ST/'Op46b1MotorHelper_patched.apk'), str(aligned)])
env = dict(os.environ)
env['LD_LIBRARY_PATH'] = str(AV / 'out/host/linux-x86/lib64') + ':' + env.get('LD_LIBRARY_PATH', '')
sh(['java', '-jar', str(SIGNAPK), str(RELCERT), str(RELPK8), str(aligned), str(signed_tmp)], env=env)
sh([str(H/'zipalign'), '-c', '-f', '4', str(signed_tmp)])

dst_m = R/'system_ext/priv-app/Op46b1MotorHelper/Op46b1MotorHelper.apk'
backup(dst_m)
shutil.copyfile(signed_tmp, dst_m)
set_meta(dst_m, 0o644, 0, 0, 'u:object_r:system_file:s0')
# Verify signed cert via keytool if available
kt = shutil.which('keytool')
cert_info = ''
if kt:
    kr = subprocess.run([kt, '-printcert', '-jarfile', str(dst_m)], capture_output=True)
    cert_info = kr.stdout.decode(errors='replace')[:600]
    assert kr.returncode == 0 and ('SHA256' in cert_info or 'SHA-256' in cert_info), f'keytool verify failed: {kr.stderr}'
assert sha256(dst_m) == sha256(signed_tmp)
assert get_ctx(dst_m) == 'u:object_r:system_file:s0'
report['replaced'][str(dst_m)] = {'bytes': dst_m.stat().st_size, 'sha256': sha256(dst_m), 'ctx': get_ctx(dst_m), 'signed_with': '<REDACTED_KEY_FILE>', 'zipalign': 'PASS'}
print(f'[OK signed motor] {dst_m} bytes={dst_m.stat().st_size} sha256={sha256(dst_m)} ctx={get_ctx(dst_m)}')

# 3. file_contexts updates
fc_se = R/'system_ext/etc/selinux/system_ext_file_contexts'
backup(fc_se)
txt = fc_se.read_text(encoding='utf-8')
line_fc1 = '/data/misc/op46b1_port(/.*)?    u:object_r:op46b1_port_data_file:s0'
if '/data/misc/op46b1_port(' not in txt:
    if not txt.endswith('\n'): txt += '\n'
    txt += line_fc1 + '\n'
    write_keep_ctx(fc_se, txt)
assert line_fc1 in fc_se.read_text(encoding='utf-8')
assert get_ctx(fc_se) == 'u:object_r:system_file:s0' or get_ctx(fc_se) is not None
print(f'[OK fc] {fc_se} ctx={get_ctx(fc_se)}')

fc_v = V/'etc/selinux/vendor_file_contexts'
fc_p = R/'system/etc/selinux/plat_file_contexts'
plat_ion = [l for l in fc_p.read_text(encoding='utf-8').splitlines() if re.match(r'^/dev/ion\s', l)]
print('plat_file_contexts /dev/ion lines (should be empty):', plat_ion)
backup(fc_v)
txt = fc_v.read_text(encoding='utf-8')
line_fc2 = '/dev/ion    u:object_r:ion_device:s0'
if not any(l.strip().startswith('/dev/ion ') or l.strip().startswith('/dev/ion\t') for l in txt.splitlines()):
    if not txt.endswith('\n'): txt += '\n'
    txt += line_fc2 + '\n'
    write_keep_ctx(fc_v, txt)
assert line_fc2 in fc_v.read_text(encoding='utf-8')
print(f'[OK fc] {fc_v} ctx={get_ctx(fc_v)}')

# 4. build.prop edits
def set_prop_text(txt: str, key: str, val: str):
    lines = txt.replace('\r\n', '\n').split('\n')
    found = False
    out = []
    for l in lines:
        if l.startswith(key + '='):
            out.append(f'{key}={val}')
            found = True
        else:
            out.append(l)
    if not found:
        while out and out[-1] == '':
            out.pop()
        out.append(f'{key}={val}')
        out.append('')
    return '\n'.join(out)

bp_mp = R/'my_product/build.prop'
backup(bp_mp)
t = bp_mp.read_text(encoding='utf-8')
t = set_prop_text(t, 'persist.sys.oplus.anim_level', '1')
t = set_prop_text(t, 'debug.systemui.gaussblur_level', '-1')
t = set_prop_text(t, 'ro.oplus.gaussianlevel', '1')
t = set_prop_text(t, 'persist.sys.usb.config', 'mtp')
t = set_prop_text(t, 'ro.oplus.animationlevel', '1')
write_keep_ctx(bp_mp, t)
t_chk = bp_mp.read_text(encoding='utf-8')
assert 'persist.sys.oplus.anim_level=1' in t_chk and 'debug.systemui.gaussblur_level=-1' in t_chk and 'ro.oplus.gaussianlevel=1' in t_chk
assert 'ro.surface_flinger.supports_background_blur=0' in t_chk and 'persist.sys.oplus.animationBlurrySwitch=0' in t_chk
report['build_prop_edits'].append(str(bp_mp))

bp_sys = R/'system/build.prop'
backup(bp_sys)
t = bp_sys.read_text(encoding='utf-8')
t = set_prop_text(t, 'ro.adb.secure', '1')
t = set_prop_text(t, 'ro.debuggable', '0')
t = set_prop_text(t, 'persist.sys.usb.config', 'mtp')
write_keep_ctx(bp_sys, t)
report['build_prop_edits'].append(str(bp_sys))

bp_prod = R/'product/etc/build.prop'
backup(bp_prod)
t = bp_prod.read_text(encoding='utf-8')
t = set_prop_text(t, 'ro.adb.secure', '1')
t = set_prop_text(t, 'ro.debuggable', '0')
t = set_prop_text(t, 'persist.sys.usb.config', 'mtp')
write_keep_ctx(bp_prod, t)
report['build_prop_edits'].append(str(bp_prod))

# Global sweep all partition build.prop for mtp,adb and adb enable flags
cands = sorted(set(list(R.rglob('build.prop')) + [V/'build.prop', O/'build.prop']))
swept_files = []
for bp in cands:
    if not bp.is_file(): continue
    orig = bp.read_text(encoding='utf-8')
    nt = re.sub(r'(?m)^persist\.sys\.usb\.config=.*adb.*$', 'persist.sys.usb.config=mtp', orig)
    nt = re.sub(r'(?m)^persist\.(service|sys)\.adb\.enable=1$', lambda m: f'persist.{m.group(1)}.adb.enable=0', nt)
    if nt != orig:
        backup(bp)
        write_keep_ctx(bp, nt)
        swept_files.append(str(bp))
print('Global build.prop ADB-usb sweep additionally modified:', swept_files)
report['build_prop_global_swept_extra'] = swept_files

# Redlines checks
ven_bp_txt = (V/'build.prop').read_text(encoding='utf-8')
assert 'vendor.usb.use_gadget_hal=1' in ven_bp_txt, 'vendor.usb.use_gadget_hal=1 missing!'
all_bp_txt = '\n'.join(bp.read_text(encoding='utf-8') for bp in cands if bp.is_file())
for bad_prop in ('ro.oplus.ram.size=', 'ro.oplus.rom.size='):
    assert bad_prop not in all_bp_txt, f'Hardcoded SKU prop found: {bad_prop}'
skiavk_lines = [l for l in all_bp_txt.splitlines() if 'debug.hwui.renderer' in l or 'lcd_density' in l or 'density' in l and '480' in l]
report['redlines'] = {'vendor.usb.use_gadget_hal=1': True, 'ram_rom_size_props_absent': True, 'render_or_dpi_lines_sample': skiavk_lines[:15]}
print('Redline render/dpi lines sample:', report['redlines']['render_or_dpi_lines_sample'][:6])

# 5. init.op46b1_port.rc edits
rc_p = R/'system_ext/etc/init/init.op46b1_port.rc'
backup(rc_p)
orig_rc = rc_p.read_text(encoding='utf-8').replace('\r\n', '\n')
removed_writes = []
kept = []
for l in orig_rc.split('\n'):
    if re.match(r'^\s*write\s+/sys/devices/platform/soc/soc:qcom,dsi-display-primary/(hbm|fingerprint_hbm)\s+', l):
        removed_writes.append(l)
    else:
        kept.append(l)
report['rc_removed_fake_writes'] = removed_writes
rc_txt = '\n'.join(kept)

# restorecon after chmod 0666 fod_state
restorecon_line = '    restorecon /data/misc/op46b1_port /data/misc/op46b1_port/fod_state /data/misc/op46b1_port/cryptoeng'
if restorecon_line.strip() not in rc_txt:
    anchor = '    chmod 0666 /data/misc/op46b1_port/fod_state'
    assert anchor in rc_txt
    rc_txt = rc_txt.replace(anchor, anchor + '\n' + restorecon_line, 1)

# min_free_kbytes at end of `on boot` block
minfree_line = '    write /proc/sys/vm/min_free_kbytes 24576'
if minfree_line.strip() not in rc_txt:
    m_on = re.search(r'(?m)^on boot\n', rc_txt)
    assert m_on, 'on boot block not found'
    start = m_on.end()
    m_next = re.search(r'(?m)^(?:(?:on|service)\s)', rc_txt[start:])
    end = start + m_next.start() if m_next else len(rc_txt)
    block = rc_txt[start:end]
    trimmed = block.rstrip('\n') + '\n' + minfree_line + '\n\n'
    rc_txt = rc_txt[:start] + trimmed + rc_txt[end:]

# boot_completed exact block (not && property:) -> gaussblur -1, anim_level 1, exec setenforce 1
m_bc = re.search(r'(?m)^on property:sys\.boot_completed=1\s*$', rc_txt)
assert m_bc, 'exact on property:sys.boot_completed=1 block not found'
bstart = m_bc.end()
m_next = re.search(r'(?m)^(?:(?:on|service)\s)', rc_txt[bstart:])
bend = bstart + m_next.start() if m_next else len(rc_txt)
bbody = rc_txt[bstart:bend]
assert 'setprop debug.systemui.gaussblur_level 3' in bbody
lines = bbody.split('\n')
out_lines = []
inserted_anim = False
for l in lines:
    if l.strip() == 'setprop debug.systemui.gaussblur_level 3':
        out_lines.append('    setprop debug.systemui.gaussblur_level -1')
        out_lines.append('    setprop persist.sys.oplus.anim_level 1')
        inserted_anim = True
    else:
        out_lines.append(l)
assert inserted_anim
# ensure exec setenforce 1 is last command in this block (strip trailing blank lines and append)
while out_lines and out_lines[-1].strip() == '':
    out_lines.pop()
if not any(l.strip() == 'exec /system/bin/setenforce 1' for l in out_lines):
    out_lines.append('    exec /system/bin/setenforce 1')
out_lines.append('')
out_lines.append('')
bnew = '\n'.join(out_lines)
rc_txt = rc_txt[:bstart] + bnew + rc_txt[bend:]
write_keep_ctx(rc_p, rc_txt)
# Verify xattr preserved
print(f'[OK rc] {rc_p} ctx={get_ctx(rc_p)} removed_fake_writes={len(removed_writes)}')
assert get_ctx(rc_p) is not None

# 6. op46b1_component_overrides.xml
ov_p = R/'system_ext/etc/sysconfig/op46b1_component_overrides.xml'
backup(ov_p)
ov_txt = ov_p.read_text(encoding='utf-8')
add_block = '''    <!-- OP46B1 V6-M7.1: Disable EngineerMode order receiver (60s broadcast ANR); HceEmulationService kept untouched -->
    <component-override package="com.oplus.engineermode">
        <component class="com.oplus.engineermode.command.EngineerModeOrderReceiver" enabled="false" />
    </component-override>
'''
if 'com.oplus.engineermode.command.EngineerModeOrderReceiver' not in ov_txt:
    assert '</config>' in ov_txt
    ov_txt = ov_txt.replace('</config>', add_block + '</config>')
    write_keep_ctx(ov_p, ov_txt)
root_xml = ET.parse(str(ov_p)).getroot()
xml_classes = [el.attrib.get('class') for el in root_xml.iter('component')]
assert 'com.oplus.engineermode.command.EngineerModeOrderReceiver' in xml_classes
assert 'com.oplus.systemui.preventmode.KeyguardPreventModeSettingActivity' in xml_classes
assert 'com.oplus.ota.service.OTAService' in xml_classes
print(f'[OK overrides xml] parsed OK, component count={len(xml_classes)}, ctx={get_ctx(ov_p)}')

# 7. Post-merge strict secilc precheck (no -N) on actual merged tree files before packing
PV = (V/'etc/selinux/plat_sepolicy_vers.txt').read_text().split()[0]
secilc_inputs = [
    str(R/'system/etc/selinux/plat_sepolicy.cil'), '-m', '-c', '31', '-M', 'true',
    str(R/f'system/etc/selinux/mapping/{PV}.cil'),
    str(R/'system_ext/etc/selinux/system_ext_sepolicy.cil'),
    str(R/f'system_ext/etc/selinux/mapping/{PV}.cil'),
    str(R/'product/etc/selinux/product_sepolicy.cil'),
    str(R/f'product/etc/selinux/mapping/{PV}.cil'),
    str(V/'etc/selinux/plat_pub_versioned.cil'),
    str(V/'etc/selinux/vendor_sepolicy.cil'),
    str(O/'etc/selinux/odm_sepolicy.cil'),
    '-o', '/tmp/m71_postmerge_sepol', '-f', '/tmp/m71_postmerge.fc'
]
r = subprocess.run([str(H/'secilc')] + secilc_inputs, capture_output=True)
(ST/'post_apply_secilc.log').write_bytes(r.stdout + r.stderr)
print('Post-merge strict secilc (no -N) RC =', r.returncode, 'sepol bytes =', Path('/tmp/m71_postmerge_sepol').stat().st_size if Path('/tmp/m71_postmerge_sepol').exists() else -1)
assert r.returncode == 0, f'Post-merge strict secilc failed:\n{(r.stdout+r.stderr).decode(errors="replace")[-3000:]}'
# Check no su permissive in our two CILs
for p in (R/'system_ext/etc/selinux/system_ext_sepolicy.cil', V/'etc/selinux/vendor_sepolicy.cil'):
    t = p.read_text(encoding='utf-8')
    assert 'typepermissive' not in t, f'typepermissive found in {p}'

# HWC precheck in ven_root
hwc_bin = V/'bin/hw/vendor.qti.hardware.display.composer-service'
md5 = hashlib.md5(hwc_bin.read_bytes()).hexdigest()
assert md5 == 'f2c9a2bcafb2405dcca3508da7453a44', f'HWC MD5 mismatch: {md5}'
report['redlines']['hwc_md5_ven_root'] = md5

# Precompiled info
report['precompiled_note'] = 'odm_root_m7 precompiled_sepolicy left untouched (same as M7); system_ext_sepolicy.cil sha changed vs backup so init hash check mismatches precompiled and recompiles from updated CILs at boot'
report['system_ext_cil_changed_vs_backup'] = sha256(R/'system_ext/etc/selinux/system_ext_sepolicy.cil') != sha256(Path(str(BK/'sys_root__system_ext__etc__selinux__system_ext_sepolicy.cil.orig')))
(ST/'apply_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print('=== M71_APPLY_DONE SUCCESS ===')
