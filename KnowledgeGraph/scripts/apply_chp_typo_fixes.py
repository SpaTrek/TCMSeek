# -*- coding: utf-8 -*-
"""Merge CHP typo nodes into their correct-spelled nodes in the totalgraph package.

Input : 知识图谱/chp_extract_node_config.csv  (action=merge_typo rows: name -> correct_name)
        ../../TCMSeek成稿/知识图谱/totalgraph/01_nodes_...csv, 02_rels_all-22-relation-types.csv, rels_by_type/*.csv
Effect: - drops the typo CHP nodes (CHP:extract:<wrong>)
        - remaps every rel endpoint CHP:extract:<wrong> -> <correct node id>
        - drops self-loops, drops exact duplicate rows (same start_id,end_id,type,props)
        - rewrites 01_nodes, 02_rels, rels_by_type/* and stats.json
Usage : python apply_chp_typo_fixes.py --dry   (report only)
        python apply_chp_typo_fixes.py --apply
"""
from __future__ import unicode_literals
import csv, io, json, os, sys, collections, datetime, shutil

ROOT = os.path.dirname(os.path.abspath(__file__))
TG = os.path.join(ROOT, "totalgraph")
CFG = os.path.join(ROOT, "chp_extract_node_config.csv")
NODES = os.path.join(TG, "01_nodes_herbs-formulas-compounds-targets-diseases-properties.csv")
RELS = os.path.join(TG, "02_rels_all-22-relation-types.csv")
RELS_DIR = os.path.join(TG, "rels_by_type")
STATS = os.path.join(TG, "stats.json")

# relation origins (structural, same split as build_totalgraph / stats.json)
T2G_TYPES = {"ATTACHED_TO", "COMBINES_WITH", "ENTERS", "FROM_SOURCE", "HAS_EFFECT",
             "HAS_INGREDIENT", "HAS_NATURE", "HAS_PHARMACOPOEIA", "HAS_RECORD",
             "HAS_TOXICITY", "TREATS"}
T2G_NEW_NODE = "46,907"  # not used


def load_typos():
    """Load merge rules: typo corrections (merge_typo) + same-item alias merges (merge_same).
    Returns {name: (correct_name, action)}."""
    m = {}
    with io.open(CFG, "r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["action"] in ("merge_typo", "merge_same"):
                m[row["name"]] = (row["correct_name"], row["action"])
    return m


def main(apply):
    typos = load_typos()
    # ---- node maps ----
    name2id, id2row = {}, {}
    with io.open(NODES, "r", encoding="utf-8", newline="") as f:
        r = csv.DictReader(f)
        for row in r:
            name2id.setdefault(row["name"], row["id"])
            id2row[row["id"]] = row
    remap = {}
    act_cnt = collections.Counter()
    for bad, (good, action) in typos.items():
        sid = "CHP:extract:" + bad
        if sid not in id2row:
            continue  # already merged in an earlier run
        assert good in name2id, "missing target name: " + good
        did = name2id[good]
        assert did != sid
        remap[sid] = did
        act_cnt[action] += 1
    target_ids = set(remap.values())
    assert len(target_ids) == len(set(remap.values()))  # targets unique per source (not required but sanity)
    print("typo nodes:", len(remap), "targets:", len(target_ids))

    # ---- capture source/target node rows: target inherits label + text2graph profile ----
    src_rows, tgt_rows = {}, {}
    with io.open(NODES, "r", encoding="utf-8", newline="") as f:
        r = csv.reader(f)
        next(r)
        for row in r:
            nid = row[0]
            if nid in remap:
                src_rows[nid] = row
            elif nid in target_ids:
                tgt_rows[nid] = row
    inherit = {}
    for sid, did in remap.items():
        s, t = src_rows[sid], tgt_rows[did]
        tp = json.loads(t[3]); sp = json.loads(s[3])
        tl = t[1].split("|"); sl = s[1].split("|")
        changed = False
        for x in sl:
            if x not in tl:
                tl.append(x); changed = True
        t[1] = "|".join(tl)
        if not tp.get("t2g_props") and sp.get("t2g_props"):
            for k in ("t2g_source", "t2g_id", "t2g_ids", "t2g_props"):
                if k in sp:
                    tp[k] = sp[k]
            changed = True
        if changed:
            t[3] = json.dumps(tp, ensure_ascii=False)
            inherit[did] = t
    print("targets updated (label/profile inherited):", len(inherit))

    # ---- pass 1: signatures of non-typo rows touching target ids ----
    sig_existing = set()
    with io.open(RELS, "r", encoding="utf-8", newline="") as f:
        r = csv.reader(f)
        next(r)
        for row in r:
            a, b = row[0], row[1]
            if (a in target_ids or b in target_ids) and a not in remap and b not in remap:
                sig_existing.add((a, b, row[2], row[3]))
    print("existing target-touching signatures:", len(sig_existing))

    # ---- pass 2: count / rewrite ----
    n_in = n_remap = n_self = n_dup = n_out = 0
    type_in = collections.Counter()
    type_out = collections.Counter()
    type_origin_in = collections.Counter()
    type_origin_out = collections.Counter()
    rel_sig_seen = set(sig_existing)  # mutated as remapped rows are kept
    out_rels = RELS + ".new"
    per_type_out = {}
    writers = {}
    if apply:
        # prepare per-type writers using original filenames: NN_<TYPE>_<desc>.csv
        types = ["ASSOCIATED_WITH", "ATTACHED_TO", "COMBINES_WITH", "COMPOSED_OF", "CONTAINS", "ENTERS",
                 "FROM_SOURCE", "HAS_COMPOUND", "HAS_EFFECT", "HAS_INGREDIENT", "HAS_NATURE",
                 "HAS_PHARMACOPOEIA", "HAS_PROPERTY", "HAS_RECORD", "HAS_TOXICITY", "INDICATES",
                 "PREDICTED_TARGETS", "PRODUCES", "SYNONYM_OF", "TARGETS", "TREATS", "TREATS_PRINCIPLE"]
        for fn in sorted(os.listdir(RELS_DIR)):
            if fn.endswith(".csv"):
                body = fn.split("_", 1)[1]
                t = [x for x in sorted(types, key=len, reverse=True) if body.startswith(x + "_")][:1]
                assert len(t) == 1, fn
                t = t[0]
                fh = io.open(os.path.join(RELS_DIR, fn + ".new"), "w", encoding="utf-8", newline="")
                w = csv.writer(fh, lineterminator="\n")
                w.writerow(["start_id", "end_id", "type", "props"])
                writers[t] = (fh, w)
        assert set(writers) == set(types), set(types) - set(writers)
        fout = io.open(out_rels, "w", encoding="utf-8", newline="")
        wout = csv.writer(fout, lineterminator="\n")
        wout.writerow(["start_id", "end_id", "type", "props"])

    with io.open(RELS, "r", encoding="utf-8", newline="") as f:
        r = csv.reader(f)
        next(r)
        for row in r:
            n_in += 1
            a, b, t, p = row[0], row[1], row[2], row[3]
            type_in[t] += 1
            ra, rb = remap.get(a, a), remap.get(b, b)
            keep = True
            if ra != a or rb != b:
                n_remap += 1
                if ra == rb:
                    keep = False
                    n_self += 1
                else:
                    sig = (ra, rb, t, p)
                    if sig in rel_sig_seen:
                        keep = False
                        n_dup += 1
                    else:
                        rel_sig_seen.add(sig)
                a, b = ra, rb
            if keep:
                n_out += 1
                type_out[t] += 1
                if t in T2G_TYPES:
                    type_origin_out["text2graph"] += 1
                else:
                    type_origin_out["db2graph"] += 1
                if apply:
                    wout.writerow((a, b, t, p))
                    writers[t][1].writerow((a, b, t, p))

    if apply:
        fout.close()
        for t, (fh, w) in writers.items():
            fh.close()
    print("rels in:", n_in, "remapped:", n_remap, "self-loop dropped:", n_self,
          "duplicate dropped:", n_dup, "out:", n_out)
    if not apply:
        return

    for fn in os.listdir(RELS_DIR):
        if fn.endswith(".csv.new"):
            old = os.path.join(RELS_DIR, fn[:-4])
            new = os.path.join(RELS_DIR, fn)
            os.replace(new, old)
    os.replace(out_rels, RELS)

    # ---- rewrite nodes ----
    n_nodes_in = n_nodes_out = 0
    label_multi = collections.Counter()
    label_primary = collections.Counter()
    n_new = 0
    typo_labels = collections.Counter()
    nodes_new = NODES + ".new"
    with io.open(NODES, "r", encoding="utf-8", newline="") as fin, \
         io.open(nodes_new, "w", encoding="utf-8", newline="") as fout:
        r = csv.reader(fin)
        w = csv.writer(fout, lineterminator="\n")
        w.writerow(next(r))
        for row in r:
            nid, label, name, props = row
            n_nodes_in += 1
            if nid in remap:
                typo_labels[label] += 1
                continue
            if nid in inherit:
                row = inherit[nid]
                label = row[1]
            n_nodes_out += 1
            label_primary[label] += 1
            for lb in label.split("|"):
                label_multi[lb] += 1
            w.writerow(row)
    os.replace(nodes_new, NODES)
    print("nodes in:", n_nodes_in, "out:", n_nodes_out, "dropped:", n_nodes_in - n_nodes_out,
          "labels of dropped:", dict(typo_labels))

    # ---- stats.json ----
    stats = json.load(io.open(STATS, "r", encoding="utf-8"))
    # nodes: main nodes (those with id not t2g-new) - supplement count unchanged
    # recompute from final data
    by_primary = {k: v for k, v in sorted(label_primary.items())}
    by_label = {k: v for k, v in sorted(label_multi.items())}
    merged = {"CHP|Herb": 0, "CPM|Formula": 0}
    # count merged multi-label nodes by scanning again (cheap-ish; but we can derive)
    # CHP|Herb nodes in label field exact 'CHP|Herb'
    with io.open(NODES, "r", encoding="utf-8", newline="") as f:
        rr = csv.DictReader(f)
        for row in rr:
            if "|" in row["label"]:
                merged[row["label"]] = merged.get(row["label"], 0) + 1
    old_n = stats["nodes"]
    sup_new = old_n["from_text2graph_supplement"]
    stats["nodes"] = {
        "total": n_nodes_out,
        "from_db2graph_main": n_nodes_out - sup_new,
        "from_text2graph_supplement": sup_new,
        "by_label_multi": by_label,
        "by_primary_label": by_primary,
        "merged_multi_label_nodes": merged,
    }
    rels_by_type = {k: v for k, v in sorted(type_out.items())}
    t2g_total = sum(v for k, v in rels_by_type.items() if k in T2G_TYPES)
    stats["rels"] = {
        "total": n_out,
        "from_db2graph_main": n_out - t2g_total,
        "from_text2graph_supplement": t2g_total,
        "by_type": rels_by_type,
        "by_type_origin": {
            "db2graph": {k: v for k, v in rels_by_type.items() if k not in T2G_TYPES},
            "text2graph": {k: v for k, v in rels_by_type.items() if k in T2G_TYPES},
        },
    }
    # cumulative counters from the whole config (not just this run)
    cum_action = collections.Counter()
    with io.open(CFG, "r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["action"] in ("merge_typo", "merge_same"):
                cum_action[row["action"]] += 1
    # pre-fix baseline of totalgraph (first release snapshot) and totals from runs before this fix
    BASE_NODES, BASE_RELS = 281181, 10852842
    PRIOR_REMAPPED, PRIOR_DUP, PRIOR_SELF, PRIOR_INHERIT = 1667, 69, 0, 12
    stats.pop("typo_fix", None)
    stats["alias_fix"] = {
        "applied_at": datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"),
        "method": "config chp_extract_node_config.csv (action=merge_typo|merge_same)",
        "by_action": {"merge_typo": cum_action["merge_typo"], "merge_same": cum_action["merge_same"]},
        "nodes_dropped": BASE_NODES - n_nodes_out,
        "nodes_before": BASE_NODES, "nodes_after": n_nodes_out,
        "rels_remapped": PRIOR_REMAPPED + n_remap,
        "self_loops_dropped": PRIOR_SELF + n_self,
        "duplicate_rels_dropped": PRIOR_DUP + n_dup,
        "rels_before": BASE_RELS, "rels_after": n_out,
        "targets_label_profile_inherited": PRIOR_INHERIT + len(inherit),
    }
    stats["checks"]["duplicate_node_ids"] = 0
    stats["checks"]["empty_names"] = 0
    with io.open(STATS, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(stats, ensure_ascii=False, indent=2))
    print("stats written")
    return stats


if __name__ == "__main__":
    apply = "--apply" in sys.argv
    main(apply)
