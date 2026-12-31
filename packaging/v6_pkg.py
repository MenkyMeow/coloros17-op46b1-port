#!/usr/bin/env python3
"""Package ColorOS 17 Stage 5 (V5) deliverables:
- Non-ZIP64 signapk -w signed system Recovery ZIPs (<= 1.55 GiB each, 32 MiB chunks, >/proc/self/fd/"$OUTFD")
- cos17_op46b1_stage6_v6_vendor_boot_vbmeta.zip
- cos17_op46b1_stage6_v6_extras_root_fastboot.zip
Uploads all packages into one GoFile folder and writes pkg_manifest.json.
"""
import hashlib
import json
import math
import os
import struct
import subprocess
import time
import urllib.request
import zipfile

BASE = "/mnt/build/cos17_prep"
V5DL = os.path.join(BASE, "v5", "downloads")
V5OUT = os.path.join(BASE, "stage6_v6_out")
IMGDIR = os.path.join(V5OUT, "images")
PKGDIR = os.path.join(V5OUT, "packages")
WORK = os.path.join(BASE, "work", "v6_gate", "pkg_tmp")

SIGNAPK_JAR = "/mnt/build/avium17/out/host/linux-x86/framework/signapk.jar"
SIGNAPK_LIB = "/mnt/build/avium17/out/host/linux-x86/lib64"
REL_CERT = "<BUILD_KEYS_DIR>/release-keys/<REDACTED_KEY_FILE>"
REL_PK8 = "<BUILD_KEYS_DIR>/release-keys/<REDACTED_KEY_FILE>"

CHUNK_BYTES = 32 * 1024 * 1024
CHUNK_MB = CHUNK_BYTES // (1024 * 1024)
MAX_ENTRY_BYTES = CHUNK_BYTES
MAX_ZIP_BYTES = int(1.55 * 1024 * 1024 * 1024)
EROFS_MAGIC = 0xE0F5E1E2
SPARSE_MAGIC = 0xED26FF3A

COMMON_SH = r'''#!/sbin/sh
API="$1"
OUTFD="$2"
ZIP="$3"

ui_print() {
  echo "ui_print $1" >/proc/self/fd/"$OUTFD"
  echo "ui_print" >/proc/self/fd/"$OUTFD"
}

die() {
  ui_print "ERROR: $1"
  exit 1
}

find_block() {
  for p in \
    "/dev/block/by-name/$1" \
    "/dev/block/bootdevice/by-name/$1" \
    "/dev/block/platform/soc/1d84000.ufshc/by-name/$1" \
    "/dev/block/mapper/$1"; do
    if [ -e "$p" ]; then
      echo "$p"
      return 0
    fi
  done
  return 1
}

dev_bytes() {
  blockdev --getsize64 "$1" 2>/dev/null
}

read_region_sha() {
  dd if="$1" bs=1048576 skip="$2" 2>/dev/null | head -c "$3" | sha256sum | cut -d' ' -f1
}

precheck_entry() {
  _label="$1"
  _entry="$2"
  _want="$3"
  rm -f /tmp/unzip_err.log
  _got=$(unzip -p "$ZIP" "$_entry" 2>/tmp/unzip_err.log | sha256sum | cut -d' ' -f1)
  _rc=$?
  if [ "$_rc" -ne 0 ] || [ -z "$_got" ]; then
    _err=$(cat /tmp/unzip_err.log 2>/dev/null | tr '\n' ' ')
    die "Pre-check failed for $_label (rc=$_rc): $_err"
  fi
  if [ "$_got" != "$_want" ]; then
    _err=$(cat /tmp/unzip_err.log 2>/dev/null | tr '\n' ' ')
    die "Pre-check SHA-256 mismatch for $_label: got=$_got want=$_want err=$_err"
  fi
}

flash_chunk_to_dev() {
  _label="$1"
  _dev="$2"
  _entry="$3"
  _sz="$4"
  _sha="$5"
  _off="$6"
  precheck_entry "$_label" "$_entry" "$_sha"
  rm -f /tmp/unzip_err.log
  unzip -p "$ZIP" "$_entry" 2>/tmp/unzip_err.log | dd of="$_dev" bs=1048576 seek="$_off" conv=notrunc 2>/dev/null
  _got=$(read_region_sha "$_dev" "$_off" "$_sz")
  if [ "$_got" != "$_sha" ]; then
    _err=$(cat /tmp/unzip_err.log 2>/dev/null | tr '\n' ' ')
    die "$_label readback SHA-256 mismatch: got=$_got want=$_sha err=$_err"
  fi
  ui_print "  OK $_label ($_sz B @ ${_off}MiB)"
}
'''

assert '>&"$OUTFD"' not in COMMON_SH


def assert_raw_erofs(path):
    with open(path, "rb") as f:
        hdr = f.read(4)
        f.seek(1024)
        sb = f.read(4)
    m0 = struct.unpack("<I", hdr)[0]
    ms = struct.unpack("<I", sb)[0]
    assert m0 != SPARSE_MAGIC, f"ABORT: {path} is Android SPARSE!"
    assert ms == EROFS_MAGIC, f"ABORT: {path} missing raw EROFS magic (0x{ms:x})"
    print(f"  RAW EROFS OK: {os.path.basename(path)} ({os.path.getsize(path)} B)")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(blk)
    return h.hexdigest()


def split_file(src_path, prefix, out_dir, pad=3):
    os.makedirs(out_dir, exist_ok=True)
    chunks = []
    with open(src_path, "rb") as f:
        idx = 0
        while True:
            data = f.read(CHUNK_BYTES)
            if not data:
                break
            cid = f"{idx:0{pad}d}"
            cp = os.path.join(out_dir, f"{prefix}.part.{cid}")
            with open(cp, "wb") as cf:
                cf.write(data)
            sha = hashlib.sha256(data).hexdigest()
            chunks.append((cid, len(data), sha, idx * CHUNK_MB, cp))
            idx += 1
    return chunks


def add_meta_files(zf, update_binary, otacert_bytes):
    assert '>&"$OUTFD"' not in update_binary
    subprocess.run(["sh", "-n"], input=update_binary.encode("utf-8"), check=True)
    zi = zipfile.ZipInfo("META-INF/com/google/android/update-binary")
    zi.external_attr = 0o755 << 16
    zf.writestr(zi, update_binary.encode("utf-8"), compress_type=zipfile.ZIP_STORED)
    zf.writestr(
        "META-INF/com/google/android/updater-script",
        "# Dummy; update-binary executes.\n",
        compress_type=zipfile.ZIP_STORED,
    )
    zf.writestr("META-INF/com/android/otacert", otacert_bytes, compress_type=zipfile.ZIP_STORED)


def sign_zip(unsigned_path, signed_path, expected_hashes):
    cmd = [
        "java", "-Xmx4g", f"-Djava.library.path={SIGNAPK_LIB}",
        "-jar", SIGNAPK_JAR, "-w", REL_CERT, REL_PK8,
        unsigned_path, signed_path,
    ]
    subprocess.run(cmd, check=True)
    os.remove(unsigned_path)
    sz = os.path.getsize(signed_path)
    assert sz <= MAX_ZIP_BYTES, f"ZIP exceeds 1.55 GiB limit: {signed_path} = {sz} B"

    subprocess.run(["unzip", "-tq", signed_path], check=True)
    image_entries = []
    with zipfile.ZipFile(signed_path, "r") as zf:
        for info in zf.infolist():
            assert info.file_size <= MAX_ENTRY_BYTES, (
                f"Entry {info.filename} in {signed_path} is {info.file_size} B (> {MAX_ENTRY_BYTES} B)"
            )
            if info.filename.startswith("images/"):
                image_entries.append(info.filename)

    last_entry = image_entries[-1]
    p = subprocess.run(["unzip", "-p", signed_path, last_entry], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    got = hashlib.sha256(p.stdout).hexdigest()
    want = expected_hashes[last_entry]
    assert got == want, f"unzip -p SHA mismatch for {last_entry}: got={got} want={want}"
    print(f"    unzip -p OK: {last_entry} ({len(p.stdout)} B, sha256={got[:12]}...)")

    with open(signed_path, "rb") as f:
        f.seek(-6, os.SEEK_END)
        tail = f.read(6)
    _, magic, _ = struct.unpack("<HHH", tail)
    assert magic == 0xFFFF, f"Missing signapk -w footer magic 0xffff in {signed_path}"

    digest = sha256_file(signed_path)
    print(f"  SIGNED & VERIFIED: {os.path.basename(signed_path)} ({sz} B, {sz/1024/1024:.2f} MiB, sha256={digest[:16]}...)")
    return sz, digest


def upload_gofile_folder(paths):
    srv = json.loads(urllib.request.urlopen("https://api.gofile.io/servers", timeout=30).read().decode())["data"]["servers"][0]["name"]
    url = f"https://{srv}.gofile.io/contents/uploadfile"
    folder_id = guest_token = dl_page = None
    results = []
    for p in paths:
        last_err = None
        for attempt in range(1, 5):
            try:
                cmd = ["curl", "-sS", "--max-time", "900", "-F", f"file=@{p}"]
                if folder_id:
                    cmd += ["-F", f"folderId={folder_id}"]
                if guest_token:
                    cmd += ["-H", f"Authorization: Bearer {guest_token}"]
                cmd.append(url)
                r = subprocess.run(cmd, capture_output=True, text=True)
                d = json.loads(r.stdout)
                if d.get("status") == "ok":
                    data = d["data"]
                    folder_id = folder_id or data.get("parentFolder")
                    guest_token = guest_token or data.get("guestToken")
                    dl_page = dl_page or data.get("downloadPage")
                    results.append({"file": os.path.basename(p), "ok": True, "size": os.path.getsize(p), "sha256": sha256_file(p)})
                    print(f"  UPLOADED: {os.path.basename(p)} ({os.path.getsize(p)} B) -> {dl_page}", flush=True)
                    break
                last_err = f"bad resp: {r.stdout[:200]}"
            except Exception as e:
                last_err = str(e)
            print(f"  RETRY_{attempt} for {os.path.basename(p)}: {last_err}", flush=True)
            time.sleep(5)
        else:
            raise SystemExit(f"UPLOAD_FAILED for {p}: {last_err}")
    return {"server": srv, "downloadPage": dl_page, "files": results}


def main():
    os.makedirs(PKGDIR, exist_ok=True)
    os.makedirs(WORK, exist_ok=True)

    sys_img = os.path.join(IMGDIR, "system.img")
    ven_img = os.path.join(IMGDIR, "vendor_v6.img")
    odm_img = os.path.join(IMGDIR, "odm_v6.img")
    boot_img = os.path.join(IMGDIR, "boot_v6.img")
    vbmeta_img = os.path.join(IMGDIR, "vbmeta_v6.img")
    boot_enf = os.path.join(IMGDIR, "boot_v6_enforcing.img")
    vbmeta_enf = os.path.join(IMGDIR, "vbmeta_v6_enforcing.img")

    for req in (sys_img, ven_img, odm_img, boot_img, vbmeta_img, boot_enf, vbmeta_enf):
        assert os.path.isfile(req) and os.path.getsize(req) > 0, f"Missing {req}"

    print("=== VERIFY RAW EROFS IMAGES ===")
    assert_raw_erofs(sys_img)
    assert_raw_erofs(ven_img)
    sys_sz = os.path.getsize(sys_img)
    sys_sha = sha256_file(sys_img)

    chunk_dir = os.path.join(WORK, "chunks")
    if os.path.isdir(chunk_dir):
        for old in os.listdir(chunk_dir):
            os.remove(os.path.join(chunk_dir, old))
    os.makedirs(chunk_dir, exist_ok=True)

    print(f"=== SPLIT system.img ({sys_sz} B) INTO {CHUNK_MB} MiB CHUNKS ===")
    chunks = split_file(sys_img, "system", chunk_dir, pad=3)
    n = len(chunks)
    max_chunks_per_zip = int(1.50 * 1024 * 1024 * 1024) // CHUNK_BYTES
    nparts = max(3, math.ceil(n / max_chunks_per_zip))
    per = math.ceil(n / nparts)
    groups = []
    suffixes = ["a", "b", "c", "d", "e"]
    for i in range(nparts):
        sub = chunks[i * per : (i + 1) * per]
        if not sub:
            continue
        lbl = f"part{i+1}"
        zname = f"cos17_op46b1_stage6_v6_part{i+1}_system_{suffixes[i]}.zip"
        if i + 1 < nparts:
            msg = f"PART {i+1}/{nparts} COMPLETE! Now sideload Part {i+2}/{nparts}."
        else:
            msg = f"PART {i+1}/{nparts} COMPLETE! System V6 updated. Now flash vendor_v6.img + boot_v6.img + vbmeta_v6.img via fastboot."
        groups.append((lbl, zname, sub, msg))
    print(f"Total chunks={n}, parts={len(groups)}: {[len(g[2]) for g in groups]}")

    otacert_bytes = open(REL_CERT, "rb").read()
    pkg_meta = []
    signed_paths = []
    for idx, (tag, zname, gchunks, done_msg) in enumerate(groups, 1):
        hashes = {}
        sh_lines = [
            COMMON_SH,
            'ui_print "========================================="',
            f'ui_print " ColorOS 17 OP46B1 Stage5 V5 ({idx}/{len(groups)})       "',
            f'ui_print " system.part.{gchunks[0][0]}..{gchunks[-1][0]} (SYSTEM ONLY)       "',
            'ui_print "========================================="',
            'SYSTEM_DEV=$(find_block system) || die "system partition not found"',
            'SYS_PSZ=$(dev_bytes "$SYSTEM_DEV") || die "cannot read system partition size"',
            f'[ {sys_sz} -le "$SYS_PSZ" ] || die "system.img > system partition"',
        ]
        for cid, sz, sha, off_mb, _ in gchunks:
            en = f"images/system.part.{cid}"
            hashes[en] = sha
            sh_lines.append(f'flash_chunk_to_dev "system.part.{cid}" "$SYSTEM_DEV" "{en}" "{sz}" "{sha}" "{off_mb}"')
        sh_lines.append(f'ui_print "{done_msg}"')
        sh_lines.append("exit 0")

        uns = os.path.join(WORK, f"{tag}_unsigned.zip")
        sig = os.path.join(PKGDIR, zname)
        with zipfile.ZipFile(uns, "w", allowZip64=False) as zf:
            add_meta_files(zf, "\n".join(sh_lines) + "\n", otacert_bytes)
            for cid, _, _, _, cp in gchunks:
                zf.write(cp, f"images/system.part.{cid}", compress_type=zipfile.ZIP_STORED)
        zsz, zsha = sign_zip(uns, sig, hashes)
        pkg_meta.append({"name": zname, "bytes": zsz, "sha256": zsha, "chunks": f"{gchunks[0][0]}..{gchunks[-1][0]}"})
        signed_paths.append(sig)

    # Bundle vendor/boot/vbmeta/odm fastboot zip
    vb_zip = os.path.join(PKGDIR, "cos17_op46b1_stage6_v6_vendor_boot_vbmeta.zip")
    vb_sums = []
    with zipfile.ZipFile(vb_zip, "w", allowZip64=False) as zf:
        for p in [ven_img, boot_img, vbmeta_img, odm_img]:
            fn = os.path.basename(p)
            zf.write(p, fn, compress_type=zipfile.ZIP_STORED)
            vb_sums.append(f"{sha256_file(p)}  {fn}")
        zf.writestr("SHA256SUMS.txt", "\n".join(vb_sums) + "\n")
    pkg_meta.append({"name": os.path.basename(vb_zip), "bytes": os.path.getsize(vb_zip), "sha256": sha256_file(vb_zip)})
    print(f"  PACKED: {os.path.basename(vb_zip)} ({os.path.getsize(vb_zip)} B)")

    # Bundle extras root & fastboot kit
    ex_zip = os.path.join(PKGDIR, "cos17_op46b1_stage6_v6_extras_root_fastboot.zip")
    flash_ps1 = """# OP46B1 ColorOS 17 Stage 5 (V5) Fastboot Helper (run AFTER sideloading system part zips)
$ErrorActionPreference = 'Stop'
fastboot flash vendor vendor_v6.img
fastboot flash boot boot_v6.img
fastboot --disable-verity --disable-verification flash vbmeta vbmeta_v6.img
Write-Host "V5 fastboot images flashed! Reboot with: fastboot reboot"
"""
    target_txt = """# Tricky Store template (add apps needing strong Play Integrity / attestation)
com.google.android.gms
com.google.android.gsf
com.android.vending
"""
    ex_files = [
        (boot_enf, "boot_v6_enforcing.img"),
        (vbmeta_enf, "vbmeta_v6_enforcing.img"),
    ]
    for fn in ["ReZygisk-v1.0.0-release.zip", "Tricky-Store-v1.4.1-245-72b2e84-release.zip",
               "ksu_module_susfs_1.5.2+.zip", "BakaSU_v1.0.0_35341-arm64-v8a-release.apk"]:
        p = os.path.join(V5DL, fn)
        if os.path.exists(p):
            ex_files.append((p, fn))
    ex_sums = []
    with zipfile.ZipFile(ex_zip, "w", allowZip64=False) as zf:
        for p, arc in ex_files:
            zf.write(p, arc, compress_type=zipfile.ZIP_STORED)
            ex_sums.append(f"{sha256_file(p)}  {arc}")
        zf.writestr("flash_v6_fastboot.ps1", flash_ps1)
        zf.writestr("tricky_store_template/target.txt", target_txt)
        zf.writestr("SHA256SUMS.txt", "\n".join(ex_sums) + "\n")
    pkg_meta.append({"name": os.path.basename(ex_zip), "bytes": os.path.getsize(ex_zip), "sha256": sha256_file(ex_zip)})
    print(f"  PACKED: {os.path.basename(ex_zip)} ({os.path.getsize(ex_zip)} B)")

    upload_list = signed_paths + [vb_zip, ex_zip]
    print(f"=== UPLOADING ALL {len(upload_list)} V5 DELIVERABLES TO GOFILE ===")
    gf = upload_gofile_folder(upload_list)
    print(f"GoFile result: {json.dumps(gf, ensure_ascii=False)}")

    meta = {
        "system_img": {"path": sys_img, "bytes": sys_sz, "sha256": sys_sha},
        "vendor_v6_img": {"path": ven_img, "bytes": os.path.getsize(ven_img), "sha256": sha256_file(ven_img)},
        "odm_v6_img": {"path": odm_img, "bytes": os.path.getsize(odm_img), "sha256": sha256_file(odm_img)},
        "boot_v6_img": {"path": boot_img, "bytes": os.path.getsize(boot_img), "sha256": sha256_file(boot_img)},
        "vbmeta_v6_img": {"path": vbmeta_img, "bytes": os.path.getsize(vbmeta_img), "sha256": sha256_file(vbmeta_img)},
        "chunk_bytes": CHUNK_BYTES,
        "total_chunks": n,
        "packages": pkg_meta,
        "gofile": gf,
    }
    with open(os.path.join(V5OUT, "pkg_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
