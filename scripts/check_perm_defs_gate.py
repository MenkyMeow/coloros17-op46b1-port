#!/usr/bin/env python3
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

def main():
    roots = [Path(a) for a in sys.argv[1:]]
    if not roots:
        print("Usage: check_perm_defs_gate.py <root1> [root2 ...]", file=sys.stderr)
        return 2

    perm_defs = defaultdict(list)
    parse_errors = []
    orphans = []
    scanned = 0

    for root_dir in roots:
        if not root_dir.exists():
            print(f"[FAIL] root does not exist: {root_dir}", file=sys.stderr)
            return 1
        for p in sorted(root_dir.rglob("*.xml")):
            parts = p.parts
            if "etc" not in parts or "permissions" not in parts:
                continue
            scanned += 1
            try:
                raw = p.read_text(encoding="utf-8", errors="strict")
                # Normalize stock vendor typo '<? xml' in-memory only for structural validation
                if raw.lstrip().startswith("<? xml"):
                    raw = re.sub(r"^\s*<\?\s+xml", "<?xml", raw, count=1)
                root = ET.fromstring(raw)
            except Exception as e:
                parse_errors.append((str(p), str(e)))
                continue

            if root.tag == "permissions":
                is_privapp_file = p.name.startswith("privapp-permissions")
                for child in root:
                    if child.tag == "permission":
                        nm = child.attrib.get("name", "")
                        if is_privapp_file:
                            orphans.append((str(p), nm))
                        elif nm:
                            perm_defs[nm].append(str(p))

    dups = {k: v for k, v in perm_defs.items() if len(v) > 1}
    print(f"PERM_SCAN files={scanned} unique_defs={len(perm_defs)} parse_errors={len(parse_errors)} orphans={len(orphans)} duplicates={len(dups)}")

    for p, e in parse_errors:
        print(f"  [XML_ERR] {p}: {e}", file=sys.stderr)
    for p, nm in orphans:
        print(f"  [ORPHAN] {p}: direct <permission name={nm!r}> inside privapp-permissions file", file=sys.stderr)
    for nm, files in sorted(dups.items()):
        print(f"  [DUP] {nm}: {files}", file=sys.stderr)

    if parse_errors or orphans or dups:
        print("PERM_DEFS_GATE_FAIL", file=sys.stderr)
        return 1
    print("PERM_DEFS_GATE_PASS")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
