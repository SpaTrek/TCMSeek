# -*- coding: utf-8 -*-
"""Build totalgraph = db2graph (non-MS KG) + text2graph text supplement, merged into one package.

Input : D:/workspace/TCMSeek成稿/知识图谱/db2graph          (nodes.csv, rels.csv, rels_by_type/, stats.json)
        D:/workspace/TCMSeek成稿/知识图谱/_archive/text2graph_supplement (nodes.csv, node_enrichment.csv,
                                                                          rels.csv, rels_by_type/, stats.json)
Output: D:/workspace/TCMSeek成稿/知识图谱/totalgraph
        nodes.csv, rels.csv, rels_by_type/*.csv, stats.json, md5sums.txt (+ import.cypher/README/schema written separately)

Rules:
- untouched main nodes keep their original `props` string byte-for-byte; non-enriched nodes keep single label
- 8,189 enriched nodes: label becomes `CHP|Herb` or `CPM|Formula`; props JSON gains t2g_source/t2g_id/t2g_ids/t2g_props
- 46,907 new text2graph nodes: props JSON gains t2g_source = "text2graph"
- rels.csv = main rels.csv + supplement rels.csv (main first), duplicate-free by construction
- no MS / content fields are introduced
"""
from __future__ import unicode_literals
import csv, io, json, os, shutil, sys, collections, datetime, hashlib

# Override ROOT with env TCMSEEK_KG_ROOT; expected layout under ROOT:
#   ROOT/db2graph                          (nodes.csv, rels.csv, rels_by_type/, stats.json)
#   ROOT/_archive/text2graph_supplement   (or ROOT/db2graph/text2graph_supplement)
ROOT = os.environ.get("TCMSEEK_KG_ROOT") or r"D:\workspace\TCMSeek成稿\知识图谱"
MAIN = os.path.join(ROOT, "db2graph")
SUPP = os.path.join(ROOT, "_archive", "text2graph_supplement")
if not os.path.isdir(SUPP):
    SUPP = os.path.join(MAIN, "text2graph_supplement")  # legacy location
OUT = os.path.join(ROOT, "totalgraph")
os.makedirs(OUT, exist_ok=True)
os.makedirs(os.path.join(OUT, "rels_by_type"), exist_ok=True)

stats = {
    "generated_at": datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"),
    "description": "TCMSeek totalgraph: db2graph non-MS knowledge graph merged with text2graph textual profile supplement",
    "source_packages": {"db2graph": MAIN, "text2graph_supplement": SUPP},
    "scope": "non-MS only (no MS_Data / MS2_Fragment nodes, no HAS_MS_DATA / HAS_MS2 edges, no percentage/NormArea/RELATIVE_ABUNDANCE/FRAG_MZ fields)",
    "excluded_from_text2graph": {},
    "nodes": {},
    "rels": {},
    "checks": {},
}

# ---------------- 1. load enrichment ----------------
enrich = {}
with io.open(os.path.join(SUPP, "node_enrichment.csv"), "r", encoding="utf-8", newline="") as f:
    for row in csv.DictReader(f):
        enrich[row["id"]] = row
print("enrichment rows:", len(enrich))
enrich_label = collections.Counter(r["add_label"] for r in enrich.values())
print("enrichment add_label:", dict(enrich_label))

# ---------------- 2. nodes.csv ----------------
label_counter = collections.Counter()   # every label occurrence (multi-label nodes counted once per label)
primary_counter = collections.Counter()  # original business label only
seen_ids = set()
dup_ids = 0
empty_names = 0
n_main = 0
n_modified = 0

def parse_props(s):
    try:
        return json.loads(s) if s else {}
    except Exception:
        return None

with io.open(os.path.join(MAIN, "nodes.csv"), "r", encoding="utf-8", newline="") as fin, \
     io.open(os.path.join(OUT, "nodes.csv"), "w", encoding="utf-8", newline="") as fout:
    r = csv.reader(fin)
    w = csv.writer(fout, lineterminator="\n")
    header = next(r)
    assert header == ["id", "label", "name", "props"], header
    w.writerow(header)
    for row in r:
        nid, label, name, props = row[0], row[1], row[2], row[3]
        n_main += 1
        if nid in seen_ids:
            dup_ids += 1
        seen_ids.add(nid)
        if not (name or "").strip():
            empty_names += 1
        primary_counter[label] += 1
        for lb in label.split("|"):
            label_counter[lb] += 1
        er = enrich.get(nid)
        if er is not None:
            # sanity: the enriched target must be a CHP (Herb) or CPM (Formula)
            exp = {"Herb": "CHP", "Formula": "CPM"}[er["add_label"]]
            assert label == exp, (nid, label, er["add_label"])
            p = parse_props(props)
            assert p is not None, nid
            p["t2g_source"] = "text2graph"
            p["t2g_id"] = er["t2g_id"]
            try:
                p["t2g_ids"] = json.loads(er["t2g_ids"]) if er["t2g_ids"] else []
            except Exception:
                p["t2g_ids"] = [er["t2g_id"]]
            try:
                p["t2g_props"] = json.loads(er["props_json"]) if er["props_json"] else {}
            except Exception:
                p["t2g_props"] = {}
            new_label = label + "|" + er["add_label"]
            new_props = json.dumps(p, ensure_ascii=False, separators=(",", ":"))
            w.writerow([nid, new_label, name, new_props])
            n_modified += 1
        else:
            w.writerow(row)

print("main nodes written:", n_main, "modified:", n_modified, "dup ids:", dup_ids)
assert dup_ids == 0, "duplicate ids in main"
assert n_modified == len(enrich), (n_modified, len(enrich))

# supplement nodes (new)
n_new = 0
with io.open(os.path.join(SUPP, "nodes.csv"), "r", encoding="utf-8", newline="") as fin, \
     io.open(os.path.join(OUT, "nodes.csv"), "a", encoding="utf-8", newline="") as fout:
    r = csv.reader(fin)
    w = csv.writer(fout, lineterminator="\n")
    header = next(r)
    assert header == ["id", "label", "name", "props"], header
    for row in r:
        nid, label, name, props = row[0], row[1], row[2], row[3]
        assert nid not in seen_ids, "id conflict: " + nid
        assert "|" not in label and label not in ("CHP", "CPM"), label
        seen_ids.add(nid)
        n_new += 1
        if not (name or "").strip():
            empty_names += 1
        primary_counter[label] += 1
        label_counter[label] += 1
        p = parse_props(props)
        assert p is not None, nid
        p["t2g_source"] = "text2graph"
        new_props = json.dumps(p, ensure_ascii=False, separators=(",", ":"))
        w.writerow([nid, label, name, new_props])

total_nodes = n_main + n_new
print("new supplement nodes:", n_new, "total nodes:", total_nodes)

stats["nodes"] = {
    "total": total_nodes,
    "from_db2graph_main": n_main,
    "from_text2graph_supplement": n_new,
    "by_label_multi": {k: label_counter[k] for k in sorted(label_counter)},
    "by_primary_label": {k: primary_counter[k] for k in sorted(primary_counter)},
    "merged_multi_label_nodes": {
        "CHP|Herb": sum(1 for r in enrich.values() if r["add_label"] == "Herb"),
        "CPM|Formula": sum(1 for r in enrich.values() if r["add_label"] == "Formula"),
    },
}
stats["checks"]["duplicate_node_ids"] = dup_ids
stats["checks"]["empty_names"] = empty_names

# ---------------- 3. rels.csv ----------------
def copy_rels(src, dst_path, skip_header):
    n = 0
    types = collections.Counter()
    with io.open(src, "r", encoding="utf-8", newline="") as fin, \
         io.open(dst_path, "a" if skip_header else "w", encoding="utf-8", newline="") as fout:
        r = csv.reader(fin)
        header = next(r)
        assert header == ["start_id", "end_id", "type", "props"], header
        w = csv.writer(fout, lineterminator="\n")
        if not skip_header:
            w.writerow(header)
        for row in r:
            w.writerow(row)
            types[row[2]] += 1
            n += 1
    return n, types

total_rels = 0
rel_types = collections.Counter()
n1, t1 = copy_rels(os.path.join(MAIN, "rels.csv"), os.path.join(OUT, "rels.csv"), False)
print("main rels:", n1)
n2, t2 = copy_rels(os.path.join(SUPP, "rels.csv"), os.path.join(OUT, "rels.csv"), True)
print("supplement rels:", n2)
total_rels = n1 + n2
rel_types = t1 + t2

# ---------------- 4. rels_by_type ----------------
for src_dir in (os.path.join(MAIN, "rels_by_type"), os.path.join(SUPP, "rels_by_type")):
    for fn in sorted(os.listdir(src_dir)):
        if not fn.endswith(".csv"):
            continue
        dst = os.path.join(OUT, "rels_by_type", fn)
        assert not os.path.exists(dst), "rel type file collision: " + fn
        shutil.copyfile(os.path.join(src_dir, fn), dst)
print("rels_by_type files:", len(os.listdir(os.path.join(OUT, "rels_by_type"))))
assert len(os.listdir(os.path.join(OUT, "rels_by_type"))) == len(rel_types), "rel type file count mismatch"

stats["rels"] = {
    "total": total_rels,
    "from_db2graph_main": n1,
    "from_text2graph_supplement": n2,
    "by_type": {k: rel_types[k] for k in sorted(rel_types)},
    "by_type_origin": {
        "db2graph": {k: t1[k] for k in sorted(t1)},
        "text2graph": {k: t2[k] for k in sorted(t2)},
    },
}

# ---------------- 5. stats.json ----------------
with io.open(os.path.join(OUT, "stats.json"), "w", encoding="utf-8", newline="\n") as f:
    f.write(json.dumps(stats, ensure_ascii=False, indent=2))
print("stats.json written; totals:", total_nodes, "nodes,", total_rels, "rels")
print("labels:", dict(sorted(label_counter.items())))
print("rel types:", dict(sorted(rel_types.items())))
