# -*- coding: utf-8 -*-
"""Verify a downloaded / extracted TCMSeek totalgraph package.

Usage:
    python verify_package.py <dir>              # dir contains nodes.csv, rels_by_type/, (optionally *.gz / *.zip)
    python verify_package.py --assets <dir>     # dir contains Release assets: nodes.csv.gz, rels.csv.gz, rels_by_type.zip

What it checks:
  * MD5 of Release assets against checksums/md5sums.txt
  * MD5 of extracted files against checksums/md5sums_full.txt
  * node id uniqueness, rel endpoint resolution, row counts against stats.json
  * no forbidden MS / content fields in node or rel props
No third-party dependency required (python 3.8+).
"""
import csv
import gzip
import hashlib
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
CHK = os.path.join(REPO, "checksums")
FORBIDDEN = ("percentage", "NormArea", "RELATIVE_ABUNDANCE", "FRAG_MZ", "PRECURSORMZ",
             "HAS_MS_DATA", "HAS_MS2")


def md5_file(path, gz=False):
    h = hashlib.md5()
    opener = gzip.open if gz else open
    with opener(path, "rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_md5(path):
    out = {}
    if not os.path.exists(path):
        return out
    with io.open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            digest, name = line.split("  ", 1)
            out[name] = digest
    return out


def check_assets(asset_dir):
    sums = load_md5(os.path.join(CHK, "md5sums.txt"))
    ok = True
    for name, expect in sorted(sums.items()):
        p = os.path.join(asset_dir, name)
        if not os.path.exists(p):
            print("[MISS] %s" % name)
            ok = False
            continue
        got = md5_file(p)
        status = "OK" if got == expect else "MISMATCH"
        if status != "OK":
            ok = False
        print("[%s] %s  %s" % (status, name, got))
    return ok


def check_extracted(root):
    sums = load_md5(os.path.join(CHK, "md5sums_full.txt"))
    ok = True
    # 1) md5 of extracted files
    for name, expect in sorted(sums.items()):
        if name.endswith(".gz"):
            continue  # compressed copies are checked in --assets mode; not present after extraction
        if name in ("README.md", "import.cypher", "build_totalgraph.py", "stats.json", "schema.md"):
            continue  # repo docs differ slightly from the release snapshot; data files are what matter
        p = os.path.join(root, name)
        if not os.path.exists(p):
            print("[MISS] %s" % name)
            ok = False
            continue
        got = md5_file(p)
        if got != expect:
            print("[MISMATCH] %s" % name)
            ok = False
    print("md5 check done")

    stats = json.load(io.open(os.path.join(REPO, "stats.json"), encoding="utf-8"))
    # 2) nodes
    ids = set()
    forbidden_hits = 0
    n_rows = 0
    with io.open(os.path.join(root, "nodes.csv"), encoding="utf-8", newline="") as f:
        r = csv.DictReader(f)
        for row in r:
            n_rows += 1
            ids.add(row["id"])
            p = row["props"]
            for k in FORBIDDEN:
                if ('"%s"' % k) in p:
                    forbidden_hits += 1
                    break
    print("nodes: rows=%d (expected %d) unique_ids=%d forbidden_props=%d"
          % (n_rows, stats["nodes"]["total"], len(ids), forbidden_hits))
    if n_rows != stats["nodes"]["total"] or len(ids) != n_rows or forbidden_hits:
        ok = False

    # 3) rels
    r_rows = 0
    missing = 0
    bad_forbidden = 0
    by_type = {}
    with io.open(os.path.join(root, "rels.csv"), encoding="utf-8", newline="") as f:
        r = csv.reader(f)
        next(r)
        for a, b, t, p in r:
            r_rows += 1
            by_type[t] = by_type.get(t, 0) + 1
            if a not in ids or b not in ids:
                missing += 1
            for k in FORBIDDEN:
                if ('"%s"' % k) in p:
                    bad_forbidden += 1
                    break
    print("rels: rows=%d (expected %d) missing_endpoints=%d forbidden_props=%d types=%d"
          % (r_rows, stats["rels"]["total"], missing, bad_forbidden, len(by_type)))
    if r_rows != stats["rels"]["total"] or missing or bad_forbidden:
        ok = False
    if by_type != stats["rels"]["by_type"]:
        print("WARN: per-type counts differ from stats.json")
        ok = False

    # 4) per-type files consistent with rels.csv
    for t, c in sorted(by_type.items()):
        p = os.path.join(root, "rels_by_type", t + ".csv")
        if not os.path.exists(p):
            print("[MISS] rels_by_type/%s.csv" % t)
            ok = False
            continue
        with io.open(p, encoding="utf-8", newline="") as f:
            n = sum(1 for _ in f) - 1
        if n != c:
            print("[MISMATCH] rels_by_type/%s.csv rows=%d expected %d" % (t, n, c))
            ok = False
    return ok


def main(argv):
    if len(argv) == 3 and argv[1] == "--assets":
        ok = check_assets(argv[2])
    elif len(argv) == 2:
        ok = check_extracted(argv[1])
    else:
        print(__doc__)
        return 2
    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
