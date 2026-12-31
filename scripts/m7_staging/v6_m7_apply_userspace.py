#!/usr/bin/env python3
"""
V6-M7-FINAL native userspace merge script (run with sudo python3).
Merges all phone-verified m6_hotfix artifacts natively into sys_root / ven_root / odm_root_m7,
plus native FOD bright-spot + HAL/CIL fixes, 3.5mm keylayout, startup whitelist, OTA & mistouch config.
Zero KernelSU module dependency; zero service.sh / early.sh; zero new boot .sh scripts.
"""
import hashlib, os, re, shutil, subprocess, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

B = Path('/mnt/build/cos17_prep')
V6 = B / 'v6'
S = V6 / 'sys_root'
V = V6 / 'ven_root'
IMG = B / 'stage6_v6_out/images'
INC = B / 'm7_incoming'
BK = V6 / 'backup_m7'
BK.mkdir(parents=True, exist_ok=True)
H = Path('/mnt/build/avium17/out/host/linux-x86/bin')

def sh(cmd, check=True, timeout=60):
    r = subprocess.run(['bash', '-c', cmd], capture_output=True, text=True, timeout=timeout)
    if check and r.returncode != 0:
        raise RuntimeError(f'CMD FAIL ({r.returncode}): {cmd}\n{r.stdout}\n{r.stderr}')
    return r.stdout + r.stderr

def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()

def get_ctx(path):
    r = subprocess.run(['getfattr', '--only-values', '-n', 'security.selinux', str(path)], capture_output=True, text=True)
    return r.stdout.strip().rstrip('\x00') if r.returncode == 0 else None

def set_ctx(path, ctx):
    if ctx:
        subprocess.run(['setfattr', '-n', 'security.selinux', '-v', ctx, str(path)], check=True)

def backup_once(src, tag=None):
    rel = src.relative_to(V6).as_posix().replace('/', '__') if tag is None else tag
    dst = BK / (rel + '.orig')
    if not dst.exists():
        shutil.copy2(src, dst)
        subprocess.run(['getfattr', '-n', 'security.selinux', '-v', str(dst)], check=False, capture_output=True)
        # store xattr ctx in a sidecar text so backup is self-describing
        (BK / (rel + '.ctx')).write_text(get_ctx(src) or '', encoding='utf-8')
        (BK / (rel + '.mode')).write_text(str(src.stat().st_mode & 0o777), encoding='utf-8')

def copy_preserve_or_new(src, dst, default_ctx='u:object_r:system_file:s0', default_mode=0o644):
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    orig_mode = default_mode
    orig_ctx = default_ctx
    if dst.exists():
        backup_once(dst)
        orig_mode = dst.stat().st_mode & 0o777
        orig_ctx = get_ctx(dst) or default_ctx
    shutil.copy2(str(src), str(dst))
    os.chown(str(dst), 0, 0)
    os.chmod(str(dst), orig_mode)
    set_ctx(dst, orig_ctx)
    print(f'[COPY] {src.name} -> {dst.relative_to(V6)} (mode={oct(orig_mode)}, ctx={orig_ctx}, sha={sha256(dst)[:16]}...)')

def update_props(path, updates):
    path = Path(path)
    st = path.stat()
    orig_mode = st.st_mode & 0o777
    orig_ctx = get_ctx(path)
    backup_once(path)
    lines = path.read_text(encoding='utf-8', errors='replace').splitlines()
    out, seen = [], set()
    for line in lines:
        m = re.match(r'^([^#=\s]+)=(.*)$', line)
        if m and m.group(1) in updates:
            k = m.group(1)
            out.append(f'{k}={updates[k]}')
            seen.add(k)
        else:
            out.append(line)
    for k, v in updates.items():
        if k not in seen:
            out.append(f'{k}={v}')
            print(f'  [PROP NEW] {k}={v}')
    path.write_text('\n'.join(out) + '\n', encoding='utf-8')
    os.chown(str(path), 0, 0)
    os.chmod(str(path), orig_mode)
    set_ctx(path, orig_ctx)
    print(f'[PROP] updated {path.relative_to(V6)} (mode {oct(orig_mode)}, ctx {orig_ctx})')

# ------------------------------------------------------------------
# 0. Hardlink backup of M6 images (never modified in place; repack uses temp + mv)
# ------------------------------------------------------------------
BK_IMG = B / 'stage6_v6_out/images_backup_m6'
BK_IMG.mkdir(parents=True, exist_ok=True)
for name in ['system.img', 'vendor_v6.img', 'odm_v6.img', 'boot_m5.img', 'vbmeta_m5.img']:
    src = IMG / name
    dst = BK_IMG / name
    if not dst.exists():
        os.link(str(src), str(dst))
        print(f'[BACKUP] hardlinked {name} -> images_backup_m6/{name}')

# Verify red-line input SHAs before touching anything
assert sha256(IMG/'boot_m5.img') == '83ba3d1550b91221844df89ce7e3837701f7d50c30782fca92f61f0feb098b63'
assert sha256(IMG/'vbmeta_m5.img') == '29dc0228d54ea3ada404511338005995e76b2bd5216fe8ad948199fd8d66396c'
assert sha256(INC/'libqcodec2_v4l2codec.so') == '437ef6b73ea299b7f4fb77b0c48bc9212e387088165f275f0fb653955fe9e02f'
assert sha256(INC/'ims-ext-common.jar') == '25d296993ce6000ab7edae33aa6d10d7009d5a14c7e09508adde63f70044426b'
assert sha256(INC/'services.jar') == '7c0d21750f4186df7d5e6d1a32c729934ef13fa0dc367457091ad99e8f10d793'
assert sha256(INC/'ApertureColorOSIconOverlay_final.apk') == 'cd64938a38a40d28d751bc901f3edd2cb6ee0e741dae3c5746bb450be5d1327b'
assert sha256(INC/'libgf_hal_G2_patched.so') == '227de7c6e0645c8a29a8f530cb959dff9ee28542c0ef660efbd892030a6cf9e7'
print('[OK] All verified input SHA-256 checks passed')

# ------------------------------------------------------------------
# 1. Unpack odm_v6.img with xattrs preserved into V6/odm_root_m7
# ------------------------------------------------------------------
ODM_ROOT = V6 / 'odm_root_m7'
if ODM_ROOT.exists():
    shutil.rmtree(ODM_ROOT)
ODM_ROOT.mkdir(parents=True)
mnt_tmp = Path('/tmp/m7_odm_unpack_mnt')
mnt_tmp.mkdir(parents=True, exist_ok=True)
sh(f'mountpoint -q {mnt_tmp} && umount {mnt_tmp} || true')
sh(f'mount -o loop,ro {IMG}/odm_v6.img {mnt_tmp}')
try:
    sh(f'cp -a {mnt_tmp}/. {ODM_ROOT}/', timeout=180)
    libgf_orig_ctx = get_ctx(mnt_tmp/'lib64/libgf_hal_G2.so') or 'u:object_r:vendor_file:s0'
    libgf_orig_mode = (mnt_tmp/'lib64/libgf_hal_G2.so').stat().st_mode & 0o777
finally:
    sh(f'umount {mnt_tmp}')
sh(f'umount {mnt_tmp}', check=False)
print(f'[ODM] Unpacked odm_v6.img ({sum(1 for _ in ODM_ROOT.rglob("*"))} entries) with xattrs')

# Apply patched libgf_hal_G2.so
libgf_dst = ODM_ROOT/'lib64/libgf_hal_G2.so'
shutil.copy2(INC/'libgf_hal_G2_patched.so', libgf_dst)
os.chown(str(libgf_dst), 0, 0)
os.chmod(str(libgf_dst), libgf_orig_mode)
set_ctx(libgf_dst, libgf_orig_ctx)
print(f'[ODM] Patched lib64/libgf_hal_G2.so (mode {oct(libgf_orig_mode)}, ctx {libgf_orig_ctx})')

# ------------------------------------------------------------------
# 2. Verified m6_hotfix binary/file merges
# ------------------------------------------------------------------
# QC2 linear output .so (32-bit vendor/lib path as bind-verified on phone)
copy_preserve_or_new(INC/'libqcodec2_v4l2codec.so', V/'lib/libqcodec2_v4l2codec.so', 'u:object_r:vendor_file:s0')
assert sha256(V/'lib/libqcodec2_v4l2codec.so') == '437ef6b73ea299b7f4fb77b0c48bc9212e387088165f275f0fb653955fe9e02f'

# Roundcorner feature removal XML
copy_preserve_or_new(INC/'oplus.product.display_features.xml', S/'my_product/etc/permissions/oplus.product.display_features.xml')
assert 'origin_roundcorner_support' not in (S/'my_product/etc/permissions/oplus.product.display_features.xml').read_text()

# Camera icon static RRO
copy_preserve_or_new(INC/'ApertureColorOSIconOverlay_final.apk', S/'product/overlay/ApertureColorOSIconOverlay.apk')
manifest_out = sh(f'"{H}/aapt2" dump xmltree {S}/product/overlay/ApertureColorOSIconOverlay.apk --file AndroidManifest.xml')
print('[RRO] Aperture overlay manifest overlay tag:\n', '\n'.join(l for l in manifest_out.splitlines() if 'overlay' in l or 'package=' in l or 'targetPackage' in l))

# Helper to align jar via zipalign without touching DEX compression or bytes
def ensure_jar_aligned(src_p, dst_p, expect_magic=b'dex\n040'):
    src_p = Path(src_p)
    with zipfile.ZipFile(src_p) as z:
        dex_before = {i.filename: (i.compress_type, hashlib.sha256(z.read(i.filename)).hexdigest()) for i in z.infolist() if i.filename.endswith('.dex')}
        for fn, (ct, _) in dex_before.items():
            assert ct == zipfile.ZIP_STORED, f'{fn} not STORED in {src_p}'
            with zipfile.ZipFile(src_p) as zz:
                assert zz.read(fn)[:8].startswith(b'dex\n0'), f'bad dex magic {fn}'
    chk = subprocess.run([str(H/'zipalign'), '-c', '-f', '4', str(src_p)], capture_output=True)
    if chk.returncode == 0:
        shutil.copy2(src_p, dst_p)
    else:
        tmp = Path('/tmp') / ('m7_aligned_' + dst_p.name)
        subprocess.run([str(H/'zipalign'), '-f', '-p', '4', str(src_p), str(tmp)], check=True)
        shutil.move(str(tmp), dst_p)
    with zipfile.ZipFile(dst_p) as z:
        for fn, (ct, sha) in dex_before.items():
            assert z.getinfo(fn).compress_type == ct and hashlib.sha256(z.read(fn)).hexdigest() == sha
    subprocess.run([str(H/'zipalign'), '-c', '-f', '4', str(dst_p)], check=True)
    return True

# services.jar + clean stale oat/fsv_meta
copy_preserve_or_new(INC/'services.jar', S/'system/framework/services.jar')
# ensure aligned if needed (re-copy aligned result preserving xattrs)
aligned_tmp = Path('/tmp/m7_services_aligned_dst.jar')
ensure_jar_aligned(INC/'services.jar', aligned_tmp)
copy_preserve_or_new(aligned_tmp, S/'system/framework/services.jar')
SERVICES_SHA_FINAL = sha256(S/'system/framework/services.jar')
print('SERVICES_SHA_FINAL =', SERVICES_SHA_FINAL)

for rel in [
    'system/framework/oat/arm64/services.art', 'system/framework/oat/arm64/services.odex', 'system/framework/oat/arm64/services.vdex',
    'system/framework/oat/arm/services.art', 'system/framework/oat/arm/services.odex', 'system/framework/oat/arm/services.vdex',
    'system/framework/services.jar.fsv_meta', 'system/framework/services.jar.prof', 'system/framework/services.jar.prof.fsv_meta',
    'system/framework/services.jar.prof.fsv_meta',
]:
    p = S/rel
    if p.exists():
        p.unlink(); print(f'  [RM] {rel}')
for p in (S/'system/framework').rglob('services.*.fsv_meta'):
    p.unlink(); print(f'  [RM fsv] {p.relative_to(S)}')

# ims-ext-common.jar in product/framework (bind target verified on phone)
ensure_jar_aligned(INC/'ims-ext-common.jar', Path('/tmp/m7_ims_aligned_dst.jar'))
copy_preserve_or_new(Path('/tmp/m7_ims_aligned_dst.jar'), S/'product/framework/ims-ext-common.jar')
IMS_SHA_FINAL = sha256(S/'product/framework/ims-ext-common.jar')
print('IMS_SHA_FINAL =', IMS_SHA_FINAL)
for rel in [
    'product/framework/oat/arm64/ims-ext-common.art', 'product/framework/oat/arm64/ims-ext-common.odex', 'product/framework/oat/arm64/ims-ext-common.vdex',
    'product/framework/oat/arm/ims-ext-common.art', 'product/framework/oat/arm/ims-ext-common.odex', 'product/framework/oat/arm/ims-ext-common.vdex',
    'product/framework/ims-ext-common.jar.fsv_meta',
]:
    p = S/rel
    if p.exists():
        p.unlink(); print(f'  [RM] {rel}')
for p in (S/'product/framework').rglob('ims-ext-common*.fsv_meta'):
    p.unlink(); print(f'  [RM fsv] {p.relative_to(S)}')

# ------------------------------------------------------------------
# 3. halshims.jar from dry-run verified build + fod_spot.png + source sync
# ------------------------------------------------------------------
HS_JAR_SRC = Path('/tmp/m7_java_dryrun/halshims_aligned.jar')
assert HS_JAR_SRC.exists()
with zipfile.ZipFile(HS_JAR_SRC) as z:
    d = z.read('classes.dex')
    assert d[:8] == b'dex\n039\x00' and z.getinfo('classes.dex').compress_type == zipfile.ZIP_STORED
    assert b'FodOverlayMain' in d
assert hashlib.sha256(d).hexdigest() == 'fb12f9dcabb14515284ce5dab6cc4f2defa365c84e44489c3e85369525cc0740'
copy_preserve_or_new(HS_JAR_SRC, S/'system_ext/op46b1_port/halshims.jar')
copy_preserve_or_new(INC/'fod_spot.png', S/'system_ext/op46b1_port/fod_spot.png')
# sync Java sources into v6/src for engineering backup
shutil.copy2(INC.parent/'m7_incoming'/'.keep', '/tmp/.keep') if False else None
Path(V6/'src/halshims/op46b1/hal/PanelFeatureService.java').write_text(Path('/tmp/m7_upload_javasrc/PanelFeatureService.java').read_text(encoding='utf-8'), encoding='utf-8')
Path(V6/'src/halshims/op46b1/hal/FodOverlayMain.java').write_text(Path('/tmp/m7_upload_javasrc/FodOverlayMain.java').read_text(encoding='utf-8'), encoding='utf-8')

# ------------------------------------------------------------------
# 4. Props & init rc native settings (no scripts)
# ------------------------------------------------------------------
update_props(V/'build.prop', {
    'vendor.display.disable_offline_rotator': '1',
    'persist.dbg.vt_avail_ovr': '1',
    'persist.dbg.wfc_avail_ovr': '1',
})
assert (V/'build.prop').stat().st_mode & 0o777 == 0o600, 'vendor build.prop mode changed!'

rc_path = S/'system_ext/etc/init/init.op46b1_port.rc'
backup_once(rc_path)
rc = rc_path.read_text(encoding='utf-8')
if 'panic_on_oops' not in rc:
    rc = rc.replace('on post-fs-data\n', 'on post-fs-data\n    write /proc/sys/kernel/panic_on_oops 0\n', 1)
if 'fod_state' not in rc:
    rc = rc.replace('    # Clean initial panel states\n',
        '    # V6-M7 FOD native spot state channel (system-owned, no shell scripts)\n'
        '    chown system system /data/misc/op46b1_port\n'
        '    chmod 0770 /data/misc/op46b1_port\n'
        '    write /data/misc/op46b1_port/fod_state 0\n'
        '    chown system system /data/misc/op46b1_port/fod_state\n'
        '    chmod 0666 /data/misc/op46b1_port/fod_state\n'
        '    # Clean initial panel states\n', 1)
if 'op46b1_fod_overlay' not in rc:
    rc = rc.replace('    start op46b1_hal_host\n', '    start op46b1_hal_host\n    start op46b1_fod_overlay\n', 1)
    rc = rc.rstrip('\n') + '\n\n' + (
        'service op46b1_fod_overlay /system/bin/app_process64 -Djava.class.path=/system_ext/op46b1_port/halshims.jar /system/bin op46b1.hal.FodOverlayMain\n'
        '    class late_start\n'
        '    user system\n'
        '    group system\n'
        '    seclabel u:r:system_app:s0\n'
        '    disabled\n'
    )
assert '/service.sh' not in rc and '/early.sh' not in rc
rc = rc.replace('(service.sh & early.sh abolished)', '(KernelSU boot scripts abolished)')
rc_path.write_text(rc, encoding='utf-8')
os.chown(str(rc_path), 0, 0)
set_ctx(rc_path, 'u:object_r:system_file:s0')
print('[RC] Updated init.op46b1_port.rc (panic_on_oops=0, fod_state init, FodOverlayMain service)')

# ------------------------------------------------------------------
# 5. OTA component overrides: re-enable OTAService & ConnectivityJobService
# ------------------------------------------------------------------
comp_xml = S/'system_ext/etc/sysconfig/op46b1_component_overrides.xml'
backup_once(comp_xml)
ctxt = comp_xml.read_text(encoding='utf-8')
for cls in ['com.oplus.ota.service.OTAService', 'com.oplus.ota.strategy.ConnectivityJobService']:
    pat = f'<component class="{cls}" enabled="false" />'
    assert pat in ctxt, f'expected disabled tag missing: {cls}'
    ctxt = ctxt.replace(pat, f'<component class="{cls}" enabled="true" />', 1)
comp_xml.write_text(ctxt, encoding='utf-8')
os.chown(str(comp_xml), 0, 0)
set_ctx(comp_xml, get_ctx(comp_xml) or 'u:object_r:system_file:s0')
r_root = ET.fromstring(comp_xml.read_text())
ota_nodes = [c for co in r_root.findall('component-override') if co.attrib.get('package') == 'com.oplus.ota' for c in co]
disabled_ota = sum(1 for c in ota_nodes if c.attrib.get('enabled') == 'false')
assert disabled_ota == 17, f'expected 17 disabled ota components, got {disabled_ota}'
print(f'[OTA] OTAService & ConnectivityJobService enabled=true; remaining disabled in com.oplus.ota = {disabled_ota}')

# ------------------------------------------------------------------
# 6. Remove Recommended / Popular / Featured folders from default workspace XMLs
# ------------------------------------------------------------------
bad_titles = ['Popular Apps', 'Featured', 'Популярные', 'Suggested Apps', '推荐应用', '热门应用', '精选应用']
ws_files = [p for p in S.rglob('default_workspace*.xml')]
removed_folders = 0
for p in ws_files:
    txt = p.read_text(encoding='utf-8', errors='replace')
    # list all folder titles before
    before_titles = re.findall(r'folderTitle="([^"]+)"', txt)
    out_txt = txt
    cnt_here = 0
    for bt in bad_titles:
        # match non-nested <folder ...> ... </folder> or self-closing
        pat = re.compile(r'<folder\b(?=[^>]*\bfolderTitle="' + re.escape(bt) + r'")[^>]*(?:/>|>.*?</folder>)', re.S)
        out_txt, n = pat.subn('', out_txt)
        cnt_here += n
    if cnt_here:
        ET.fromstring(out_txt)  # structural validation
        backup_once(p)
        ctx_p = get_ctx(p); mode_p = p.stat().st_mode & 0o777
        p.write_text(out_txt, encoding='utf-8')
        os.chown(str(p), 0, 0); os.chmod(str(p), mode_p); set_ctx(p, ctx_p)
        removed_folders += cnt_here
        after_titles = re.findall(r'folderTitle="([^"]+)"', out_txt)
        print(f'[WS] {p.relative_to(S)}: removed {cnt_here} ad folder(s); titles {before_titles} -> {after_titles}')
    else:
        ET.fromstring(txt)
        print(f'[WS] {p.relative_to(S)}: clean (titles={before_titles})')

# ------------------------------------------------------------------
# 7. MotorFallGuard native preinstall + startup whitelist + power-save whitelist
# ------------------------------------------------------------------
mfg_dir = S/'product/app/MotorFallGuard'
mfg_dir.mkdir(parents=True, exist_ok=True)
os.chown(str(mfg_dir), 0, 0); os.chmod(str(mfg_dir), 0o755)
set_ctx(mfg_dir, 'u:object_r:system_file:s0')
copy_preserve_or_new(INC/'MotorFallGuard.apk', mfg_dir/'MotorFallGuard.apk', 'u:object_r:system_file:s0')

sc_dir = S/'product/etc/sysconfig'
sc_xml = sc_dir/'m6_motorfallguard.xml'
sc_xml.write_text('<?xml version="1.0" encoding="utf-8"?>\n<config>\n    <allow-in-power-save package="com.m6.motorfallguard" />\n</config>\n', encoding='utf-8')
os.chown(str(sc_xml), 0, 0); os.chmod(str(sc_xml), 0o644); set_ctx(sc_xml, 'u:object_r:system_file:s0')
ET.fromstring(sc_xml.read_text())

v3_files = list(S.rglob('sys_startup_v3_config_list.xml'))
for p in v3_files:
    txt = p.read_text(encoding='utf-8')
    if 'com.m6.motorfallguard' not in txt:
        backup_once(p)
        ctx_p = get_ctx(p); mode_p = p.stat().st_mode & 0o777
        ins = ('\t<startup all = "11" type = "1" pkgName = "com.m6.motorfallguard"/>\n'
               '\t<startup all = "11" type = "2" pkgName = "com.m6.motorfallguard"/>\n')
        assert '</filter-conf>' in txt
        txt = txt.replace('</filter-conf>', ins + '</filter-conf>', 1)
        ET.fromstring(txt)
        p.write_text(txt, encoding='utf-8')
        os.chown(str(p), 0, 0); os.chmod(str(p), mode_p); set_ctx(p, ctx_p)
        print(f'[STARTUP] Added com.m6.motorfallguard whitelist to {p.relative_to(S)}')
    else:
        print(f'[STARTUP] Already present in {p.relative_to(S)}')

# ------------------------------------------------------------------
# 8. 3.5mm Button Jack keylayout in /vendor/usr/keylayout and /system/usr/keylayout
# ------------------------------------------------------------------
kl_text = (
    '# OP46B1 internal MBHC Button Jack key layout (V6-M7 native)\n'
    '# Matches input device name "sdm670-mtp-snd-card Button Jack"\n'
    'key 114 VOLUME_DOWN\n'
    'key 115 VOLUME_UP\n'
    'key 226 HEADSETHOOK\n'
    'key 582 VOICE_ASSIST\n'
)
# verify vendor_keylayout_file type exists in policy CIL
cil_txt = sh(f'grep -h "vendor_keylayout_file" {V}/etc/selinux/*.cil {S}/system/etc/selinux/*.cil 2>/dev/null || true')
vendor_kl_type = 'vendor_keylayout_file' in cil_txt
kl_vendor_ctx = 'u:object_r:vendor_keylayout_file:s0' if vendor_kl_type else 'u:object_r:vendor_file:s0'
print('vendor_keylayout_file type found:', vendor_kl_type)

v_usr = V/'usr'
v_usr.mkdir(parents=True, exist_ok=True)
os.chown(str(v_usr), 0, 0); os.chmod(str(v_usr), 0o755); set_ctx(v_usr, 'u:object_r:vendor_file:s0')
v_kl_dir = V/'usr/keylayout'
v_kl_dir.mkdir(parents=True, exist_ok=True)
os.chown(str(v_kl_dir), 0, 0); os.chmod(str(v_kl_dir), 0o755); set_ctx(v_kl_dir, kl_vendor_ctx)
for d_path in [v_kl_dir]:
    kl_p = d_path/'sdm670-mtp-snd-card_Button_Jack.kl'
    kl_p.write_text(kl_text, encoding='utf-8')
    os.chown(str(kl_p), 0, 0); os.chmod(str(kl_p), 0o644); set_ctx(kl_p, kl_vendor_ctx)

s_kl_dir = S/'system/usr/keylayout'
s_kl_dir.mkdir(parents=True, exist_ok=True)
sys_kl_ctx = get_ctx(S/'system/usr/keylayout/Generic.kl') or 'u:object_r:system_file:s0'
s_kl_p = s_kl_dir/'sdm670-mtp-snd-card_Button_Jack.kl'
s_kl_p.write_text(kl_text, encoding='utf-8')
os.chown(str(s_kl_p), 0, 0); os.chmod(str(s_kl_p), 0o644); set_ctx(s_kl_p, sys_kl_ctx)
print(f'[KL] Installed Button Jack .kl (vendor ctx={kl_vendor_ctx}, system ctx={sys_kl_ctx})')

# ------------------------------------------------------------------
# 9. SELinux CIL exact allows (Gate 3 secilc verifies policy compile)
# ------------------------------------------------------------------
print('[CIL] file_contexts lines matching /data/misc:')
print(sh('grep -h "^/data/misc" ' + f'{S}/system/etc/selinux/plat_file_contexts {S}/system_ext/etc/selinux/system_ext_file_contexts {V}/etc/selinux/vendor_file_contexts 2>/dev/null | head -30'))

vcil = V/'etc/selinux/vendor_sepolicy.cil'
backup_once(vcil)
vt = vcil.read_text(encoding='utf-8')
m7_cil_rules = [
    '(allow hal_fingerprint_default vendor_sysfs_fingerprint_hbm (file (read write open getattr ioctl)))',
    '(allow hal_fingerprint_default sysfs (dir (search)))',
    '(allow op46b1_port misc_data_file (file (read write create open getattr unlink)))',
    '(allow op46b1_port misc_data_file (dir (search read write add_name open getattr)))',
    '(allow system_app misc_data_file (file (read write create open getattr unlink)))',
    '(allow system_app misc_data_file (dir (search read write add_name open getattr)))',
    # Safety binder allows for native WindowManager renderer in system_app
    '(allow system_app surfaceflinger (binder (call transfer)))',
    '(allow system_app system_server (binder (call transfer)))',
]
add_lines = [r for r in m7_cil_rules if r not in vt]
if add_lines:
    vt = vt.rstrip('\n') + '\n\n# V6-M7 FOD native bright-spot and state-file SELinux permissions\n' + '\n'.join(add_lines) + '\n'
    vcil.write_text(vt, encoding='utf-8')
    os.chown(str(vcil), 0, 0); set_ctx(vcil, get_ctx(vcil) or 'u:object_r:vendor_file:s0')
    print(f'[CIL] Appended {len(add_lines)} M7 rules to vendor_sepolicy.cil')

print('\n=== SUMMARY M7 APPLY ===')
print('SERVICES_SHA_FINAL=' + SERVICES_SHA_FINAL)
print('IMS_SHA_FINAL=' + IMS_SHA_FINAL)
print('REMOVED_AD_FOLDERS=' + str(removed_folders))
print('[OK] v6_m7_apply_userspace.py completed successfully.')
