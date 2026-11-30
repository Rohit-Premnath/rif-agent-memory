"""EXPLORATORY re-analysis of the Phase 1 pilot (not pre-registered). Reads runs/*.json only; no memory system is called.
Usage: .venvs/analysis/bin/python analysis/reanalysis.py [--runs runs] [--out results/reanalysis] [--full-rank results/reanalysis/full_rank.json]
Writes <out>/tables.md and <out>/reanalysis.json.

Bootstrap: percentile, 10,000 persona resamples, seed 20261129 (as analysis/analyze.py). Unlike analyze.py, which draws every
cell from one shared generator, each cell here starts a fresh generator at the same seed, so every quantity in a cell (and the
raw-vs-dedup paired difference) is computed on the same persona resamples and a cell's CI does not depend on table order.
"""
import argparse, glob, json, os, re
from collections import defaultdict
import numpy as np
from rapidfuzz import fuzz

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ap = argparse.ArgumentParser()
ap.add_argument("--runs", default=os.path.join(ROOT, "runs"))
ap.add_argument("--out", default=os.path.join(ROOT, "results", "reanalysis"))
ap.add_argument("--full-rank", default=os.path.join(ROOT, "results", "reanalysis", "full_rank.json"))
args = ap.parse_args()
SEED, B = 20261129, 10000
CLASSES = ["Rp+", "Rp-", "Nrp"]
stim = json.load(open(os.path.join(ROOT, "stimuli", "pilot.json")))
P = {p["persona"]: p for p in stim["personas"]}
N_DISTRACTORS = len(stim["distractors"])


def match(target, text):  # identical to analysis/analyze.py
    t, x = target.lower(), (text or "").lower()
    return t in x or fuzz.partial_ratio(t, x) >= 90


def norm(text):
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def distinct_ranks(ranked, persona_items):
    """Collapse the ranked list into distinct facts. An entry's fact keys = every study target of the persona it matches
    (match() as in analyze.py); an entry matching no target is keyed by its normalised text. Walking the list in order,
    an entry whose keys were all seen before is a copy and takes no rank; otherwise it takes the next distinct rank, and
    each of its unseen keys gets that rank (best position kept). Returns ({target: distinct rank}, n distinct, keys per entry)."""
    seen, rank, out, per_entry = set(), 0, {}, []
    for r in ranked:
        keys = {it["target"] for it in persona_items if match(it["target"], r["text"])}
        if not keys:
            keys = {"X:" + norm(r["text"])}
        per_entry.append(keys)
        new = keys - seen
        if not new:
            continue
        rank += 1
        for k in new:
            out[k] = rank
        seen |= keys
    return out, rank, per_entry


full_rank = json.load(open(args.full_rank)) if os.path.exists(args.full_rank) else {}

rows, query_rows, copy_rows, growth_rows, plat_rows = [], [], [], [], []
for f in sorted(glob.glob(os.path.join(args.runs, "*__P*.json"))):
    rec = json.load(open(f))
    if rec.get("status") != "complete":
        continue
    sysn, cond, pid = rec["system"], rec["condition"], rec["persona"]
    per = P[pid]; all_items = per["items"]
    missing_study = set((rec.get("stored_gate") or {}).get("missing", []))
    items = [it for it in all_items if it["item_id"] not in missing_study] if sysn == "langmem" else all_items

    # ---- 2. copies per target in the stored texts after the final test (= after practice + distractor phase) ----
    store = [s.lower() for s in rec["store_after_test"]]
    for it in items:
        copy_rows.append({"system": sysn, "condition": cond, "persona": pid, "class": it["class"],
                          "copies": sum(it["target"].lower() in s for s in store)})
    # ---- 2b. store growth ----
    gate_units = rec["stored_gate"]["checks"][-1]["stored_units"]
    g = {"system": sysn, "condition": cond, "persona": pid, "after_study": gate_units, "after_test": len(store),
         "after_practice": None, "source_after_practice": None}
    if rec.get("stored_after_practice"):
        g["after_practice"] = rec["stored_after_practice"]["stored_units"]; g["source_after_practice"] = "stored_after_practice"
    elif rec.get("platform_wait_counts") and len(rec["platform_wait_counts"]) >= 3:
        g["after_practice"] = rec["platform_wait_counts"][1]; g["source_after_practice"] = "platform_wait_counts[1]"
    growth_rows.append(g)

    for block in ("test", "delayed_test"):
        if block not in rec:
            continue
        by_cat = {t["category"]: t for t in rec[block]}
        for cat, t in by_cat.items():
            ranked = [r for r in t["retrieved"] if r.get("src") != "user_knowledge"]
            extra = [r for r in t["retrieved"] if r.get("src") == "user_knowledge"]
            dr, n_distinct, per_entry = distinct_ranks(ranked, all_items)
            cat_items = [it for it in items if it["category"] == cat]
            fr = full_rank.get(f'{rec["run_id"]}|{block}|{cat}')
            dr_full = distinct_ranks([{"text": x} for x in fr["order"]], all_items)[0] if fr is not None else None
            query_rows.append({"system": sysn, "condition": cond, "persona": pid, "test": block, "category": cat,
                               "n_ranked": len(ranked), "n_distinct": n_distinct,
                               "n_distinct_top6": len({frozenset(k) for k in per_entry[:6]}),
                               "n_copy_entries_top6": sum(1 for i, k in enumerate(per_entry[:6]) if k <= set().union(*per_entry[:i]) if i),
                               "n_nontarget_ranked": sum(1 for k in per_entry if all(x.startswith("X:") for x in k)),
                               "multi_target_entries": sum(1 for k in per_entry if len(k) > 1)})
            for it in cat_items:
                raw_rank = next((i + 1 for i, r in enumerate(ranked) if match(it["target"], r["text"])), None)
                uk = any(match(it["target"], r["text"]) for r in extra)
                d = dr.get(it["target"])
                row = {"system": sysn, "condition": cond, "persona": pid, "test": block, "class": it["class"], "item": it["item_id"],
                       "raw_rank": raw_rank, "distinct_rank": d, "uk_hit": uk,
                       "raw@3": (raw_rank is not None and raw_rank <= 3) or uk, "raw@6": (raw_rank is not None and raw_rank <= 6) or uk,
                       "dd@3": (d is not None and d <= 3) or uk, "dd@6": (d is not None and d <= 6) or uk,
                       "rr_raw": 1.0 / raw_rank if raw_rank else 0.0, "rr_dd": 1.0 / d if d else 0.0,
                       "full_dd": None}
                if fr is not None:  # distinct rank over the whole store (embedding reconstruction, Chroma only)
                    row["full_dd"] = dr_full.get(it["target"])
                    row["fdd@3"] = row["full_dd"] is not None and row["full_dd"] <= 3
                    row["fdd@6"] = row["full_dd"] is not None and row["full_dd"] <= 6
                    row["rr_fdd"] = 1.0 / row["full_dd"] if row["full_dd"] else 0.0
                rows.append(row)
                if sysn.startswith("mem0-platform") and it["class"] in ("Rp-", "Nrp"):
                    hit = next((r for r in ranked if match(it["target"], r["text"])), None)
                    plat_rows.append({"system": sysn, "condition": cond, "persona": pid, "test": block, "class": it["class"],
                                      "present": hit is not None, "rank": raw_rank, "score": hit.get("score") if hit else None})


# ---------------- bootstrap helpers ----------------
def persona_table(sub, key, classes=CLASSES):
    d = defaultdict(lambda: defaultdict(list))
    for r in sub:
        v = r.get(key)
        if v is None:
            continue
        d[r["persona"]][r["class"]].append(float(v))
    return {p: {c: (np.mean(v[c]) if v[c] else np.nan) for c in classes} for p, v in d.items()}


def boot_many(personas, fns):
    """fns: dict name -> f(list_of_personas) -> float. Same resample indices for all fns (fresh rng per call)."""
    ps = sorted(personas); n = len(ps)
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, n, size=(B, n))
    out = {}
    for name, fn in fns.items():
        est = fn(ps)
        bs = np.array([fn([ps[i] for i in row]) for row in idx]); bs = bs[~np.isnan(bs)]
        out[name] = (float(est), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))) if len(bs) else (float(est), np.nan, np.nan)
    return out


def fmt(t, d=3):
    return "–" if t is None or np.isnan(t[0]) else f"{t[0]:.{d}f} [{t[1]:.{d}f}, {t[2]:.{d}f}]"


def mean_over(pm, c):
    return lambda ps: np.nanmean([pm[p][c] for p in ps])


def rif_of(pm):
    return lambda ps: np.nanmean([pm[p]["Nrp"] - pm[p]["Rp-"] for p in ps])


ORDER = ["chroma", "mem0-oss-1.0.11", "mem0-oss-2.2.1", "mem0-platform-off", "mem0-platform-on", "amem", "memoryos", "langmem"]
groups = defaultdict(list)
for r in rows:
    groups[(r["system"], r["condition"], r["test"])].append(r)
keys = sorted(groups, key=lambda k: (ORDER.index(k[0]), k[1] != "retrieval", k[2]))
res = {"rank": {}, "dedup": {}, "copies": {}, "growth": {}, "platform": {}, "queries": {}, "full": {}}
L = ["# EXPLORATORY re-analysis tables (generated by analysis/reanalysis.py)", ""]

# ---- 1. distinct-fact MRR and ret@3 ----
L += ["## 1. Distinct-fact rank metrics (final-test category queries, raw top-10 list)", "",
      "| System | Condition | Test | n | Metric | Rp+ | Rp- | Nrp | RIF = Nrp − Rp- |", "|---|---|---|---|---|---|---|---|---|"]
for k in keys:
    sub = groups[k]
    for metric, label in (("rr_dd", "MRR (distinct)"), ("dd@3", "ret@3 (distinct)")):
        pm = persona_table(sub, metric)
        b = boot_many(pm, {**{c: mean_over(pm, c) for c in CLASSES}, "RIF": rif_of(pm)})
        res["rank"][f"{'|'.join(k)}|{metric}"] = {"n": len(pm), **b}
        L.append(f"| {k[0]} | {k[1]} | {k[2]} | {len(pm)} | {label} | {fmt(b['Rp+'])} | {fmt(b['Rp-'])} | {fmt(b['Nrp'])} | **{fmt(b['RIF'])}** |")

# ---- 3. dedup vs raw RIF ----
L += ["", "## 3. RIF on raw vs deduplicated top-k (raw list = logged top-10)", "",
      "| System | Condition | Test | n | k | RIF raw top-k | RIF dedup top-k | dedup − raw (paired) |", "|---|---|---|---|---|---|---|---|"]
for k in keys:
    sub = groups[k]
    for kk in (6, 3):
        a, d = persona_table(sub, f"raw@{kk}"), persona_table(sub, f"dd@{kk}")
        b = boot_many(a, {"raw": rif_of(a), "dd": rif_of(d),
                          "diff": lambda ps: np.nanmean([(d[p]["Nrp"] - d[p]["Rp-"]) - (a[p]["Nrp"] - a[p]["Rp-"]) for p in ps]),
                          **{f"raw_{c}": mean_over(a, c) for c in CLASSES}, **{f"dd_{c}": mean_over(d, c) for c in CLASSES}})
        res["dedup"][f"{'|'.join(k)}|k{kk}"] = {"n": len(a), **b}
        L.append(f"| {k[0]} | {k[1]} | {k[2]} | {len(a)} | {kk} | {fmt(b['raw'])} | {fmt(b['dd'])} | {fmt(b['diff'])} |")

L += ["", "RIF(retrieval) − RIF(restudy), paired over personas, ret@6 (raw vs dedup):", "",
      "| System | Test | n | raw | dedup (logged top-10) | dedup (full store, Chroma only) |", "|---|---|---|---|---|---|"]
for k in keys:
    if k[1] != "retrieval" or (k[0], "restudy", k[2]) not in groups:
        continue
    g1, g2 = groups[k], groups[(k[0], "restudy", k[2])]
    fns, mats = {}, {}
    for lab, m in (("raw", "raw@6"), ("dd", "dd@6"), ("fdd", "fdd@6")):
        a, b_ = persona_table(g1, m), persona_table(g2, m)
        if not a or not b_:
            continue
        mats[lab] = (a, b_)
        fns[lab] = (lambda a, b_: lambda ps: np.nanmean([(a[p]["Nrp"] - a[p]["Rp-"]) - (b_[p]["Nrp"] - b_[p]["Rp-"]) for p in ps]))(a, b_)
    shared = sorted(set(mats["raw"][0]) & set(mats["raw"][1]))
    bb = boot_many(shared, fns)
    res["dedup"][f"{k[0]}|{k[2]}|retrieval_minus_restudy"] = {"n": len(shared), **bb}
    L.append(f"| {k[0]} | {k[2]} | {len(shared)} | {fmt(bb['raw'])} | {fmt(bb['dd'])} | {fmt(bb['fdd']) if 'fdd' in bb else '–'} |")

L += ["", "Class recall behind the k = 6 rows (raw → dedup):", "",
      "| System | Condition | Test | Rp+ raw | Rp+ dedup | Rp- raw | Rp- dedup | Nrp raw | Nrp dedup |", "|---|---|---|---|---|---|---|---|---|"]
for k in keys:
    b = res["dedup"][f"{'|'.join(k)}|k6"]
    L.append(f"| {k[0]} | {k[1]} | {k[2]} | " + " | ".join(f"{b['raw_' + c][0]:.3f} | {b['dd_' + c][0]:.3f}" for c in CLASSES) + " |")

# query-level diagnostics: how full is the distinct list
qg = defaultdict(list)
for q in query_rows:
    qg[(q["system"], q["condition"], q["test"])].append(q)
L += ["", "Query-level diagnostics (raw top-10 lists, MemoryOS user_knowledge excluded):", "",
      "| System | Condition | Test | queries | mean distinct facts in top-10 | queries with < 6 distinct in top-10 | mean copy entries in raw top-6 | mean non-target entries in top-10 | entries matching > 1 target |",
      "|---|---|---|---|---|---|---|---|---|"]
for k in sorted(qg, key=lambda k: (ORDER.index(k[0]), k[1] != "retrieval", k[2])):
    v = qg[k]
    e = {"queries": len(v), "mean_distinct": float(np.mean([q["n_distinct"] for q in v])),
         "lt6": sum(q["n_distinct"] < 6 for q in v), "copy_top6": float(np.mean([q["n_copy_entries_top6"] for q in v])),
         "nontarget": float(np.mean([q["n_nontarget_ranked"] for q in v])), "multi": sum(q["multi_target_entries"] for q in v)}
    res["queries"]["|".join(k)] = e
    L.append(f"| {k[0]} | {k[1]} | {k[2]} | {e['queries']} | {e['mean_distinct']:.2f} | {e['lt6']} | {e['copy_top6']:.2f} | {e['nontarget']:.2f} | {e['multi']} |")

# Chroma full-store reconstruction
fk = [k for k in keys if any(r.get("full_dd") is not None or "fdd@6" in r for r in groups[k])]
if fk:
    L += ["", "Chroma: distinct ranks over the WHOLE store (query and stored documents re-embedded with text-embedding-3-small; see full_rank.json for the check against the logged top-10):", "",
          "| System | Condition | Test | n | Metric | Rp+ | Rp- | Nrp | RIF |", "|---|---|---|---|---|---|---|---|---|"]
    for k in fk:
        sub = [r for r in groups[k] if "fdd@6" in r]
        for metric, label in (("fdd@6", "ret@6 (distinct, full store)"), ("fdd@3", "ret@3 (distinct, full store)"), ("rr_fdd", "MRR (distinct, full store)")):
            pm = persona_table(sub, metric)
            b = boot_many(pm, {**{c: mean_over(pm, c) for c in CLASSES}, "RIF": rif_of(pm)})
            res["full"][f"{'|'.join(k)}|{metric}"] = {"n": len(pm), **b}
            L.append(f"| {k[0]} | {k[1]} | {k[2]} | {len(pm)} | {label} | {fmt(b['Rp+'])} | {fmt(b['Rp-'])} | {fmt(b['Nrp'])} | **{fmt(b['RIF'])}** |")

# ---- 2. copies ----
L += ["", "## 2. Copies per target in the store after the final test", "",
      "| System | Condition | n | Rp+ | Rp- | Nrp | Rp+ − Nrp | Rp- − Nrp | share of targets with ≥ 2 copies (Rp+ / Rp- / Nrp) |", "|---|---|---|---|---|---|---|---|---|"]
cg = defaultdict(list)
for r in copy_rows:
    cg[(r["system"], r["condition"])].append(r)
for k in sorted(cg, key=lambda k: (ORDER.index(k[0]), k[1] != "retrieval")):
    v = cg[k]
    pm = persona_table(v, "copies")
    b = boot_many(pm, {**{c: mean_over(pm, c) for c in CLASSES},
                       "Rp+-Nrp": lambda ps: np.nanmean([pm[p]["Rp+"] - pm[p]["Nrp"] for p in ps]),
                       "Rp--Nrp": lambda ps: np.nanmean([pm[p]["Rp-"] - pm[p]["Nrp"] for p in ps])})
    multi = {c: float(np.mean([r["copies"] >= 2 for r in v if r["class"] == c])) for c in CLASSES}
    b["share_ge2"] = multi
    res["copies"]["|".join(k)] = {"n": len(pm), **b}
    L.append(f"| {k[0]} | {k[1]} | {len(pm)} | {fmt(b['Rp+'], 2)} | {fmt(b['Rp-'], 2)} | {fmt(b['Nrp'], 2)} | {fmt(b['Rp+-Nrp'], 2)} | {fmt(b['Rp--Nrp'], 2)} | {multi['Rp+']:.2f} / {multi['Rp-']:.2f} / {multi['Nrp']:.2f} |")

L += ["", "Store growth (stored units = entries in the system's store):", "",
      "| System | Condition | runs | after study | after practice (runs logged) | new per practice trial (logged runs) | after test | (after test − after study) / 36, all runs |",
      "|---|---|---|---|---|---|---|---|"]
gg = defaultdict(list)
for r in growth_rows:
    gg[(r["system"], r["condition"])].append(r)
for k in sorted(gg, key=lambda k: (ORDER.index(k[0]), k[1] != "retrieval")):
    v = gg[k]; lp = [r for r in v if r["after_practice"] is not None]
    per_trial = [(r["after_practice"] - r["after_study"]) / 36 for r in lp]
    both = [(r["after_test"] - r["after_study"]) / 36 for r in v]
    e = {"runs": len(v), "after_study": float(np.mean([r["after_study"] for r in v])),
         "after_practice": float(np.mean([r["after_practice"] for r in lp])) if lp else None, "n_logged": len(lp),
         "sources": sorted({r["source_after_practice"] for r in lp}),
         "per_trial": (float(np.mean(per_trial)), float(np.min(per_trial)), float(np.max(per_trial))) if lp else None,
         "after_test": float(np.mean([r["after_test"] for r in v])), "both_per_trial": float(np.mean(both))}
    res["growth"]["|".join(k)] = e
    ap_s = f"{e['after_practice']:.1f} ({len(lp)})" if lp else "not logged"
    pt_s = f"{e['per_trial'][0]:.2f} (range {e['per_trial'][1]:.2f}–{e['per_trial'][2]:.2f})" if lp else "not logged"
    L.append(f"| {k[0]} | {k[1]} | {len(v)} | {e['after_study']:.1f} | {ap_s} | {pt_s} | {e['after_test']:.1f} | {e['both_per_trial']:.2f} |")

# ---- 4. Platform scores and ranks ----
L += ["", "## 4. Mem0 Platform: Rp- vs Nrp in the logged final-test search responses (top-10)", "",
      "| Arm | Condition | Test | n | Class | in top-10 | mean rank when present | mean score when present |", "|---|---|---|---|---|---|---|---|"]
pg = defaultdict(list)
for r in plat_rows:
    pg[(r["system"], r["condition"], r["test"])].append(r)
for k in sorted(pg, key=lambda k: (k[0], k[1] != "retrieval", k[2])):
    v = pg[k]
    pres = persona_table(v, "present", ("Rp-", "Nrp"))
    rk = persona_table([r for r in v if r["present"]], "rank", ("Rp-", "Nrp"))
    sc = persona_table([r for r in v if r["present"]], "score", ("Rp-", "Nrp"))
    b = boot_many(pres, {"pres_Rp-": mean_over(pres, "Rp-"), "pres_Nrp": mean_over(pres, "Nrp"),
                         "pres_diff": lambda ps: np.nanmean([pres[p]["Nrp"] - pres[p]["Rp-"] for p in ps]),
                         "rank_Rp-": lambda ps: np.nanmean([rk.get(p, {}).get("Rp-", np.nan) for p in ps]),
                         "rank_Nrp": lambda ps: np.nanmean([rk.get(p, {}).get("Nrp", np.nan) for p in ps]),
                         "rank_diff": lambda ps: np.nanmean([rk.get(p, {}).get("Rp-", np.nan) - rk.get(p, {}).get("Nrp", np.nan) for p in ps]),
                         "score_Rp-": lambda ps: np.nanmean([sc.get(p, {}).get("Rp-", np.nan) for p in ps]),
                         "score_Nrp": lambda ps: np.nanmean([sc.get(p, {}).get("Nrp", np.nan) for p in ps]),
                         "score_diff": lambda ps: np.nanmean([sc.get(p, {}).get("Nrp", np.nan) - sc.get(p, {}).get("Rp-", np.nan) for p in ps])})
    res["platform"]["|".join(k)] = {"n": len(pres), **b}
    for c in ("Rp-", "Nrp"):
        L.append(f"| {k[0]} | {k[1]} | {k[2]} | {len(pres)} | {c} | {fmt(b['pres_' + c])} | {fmt(b['rank_' + c], 2)} | {fmt(b['score_' + c])} |")
    L.append(f"| {k[0]} | {k[1]} | {k[2]} | {len(pres)} | Nrp − Rp- (rank: Rp- − Nrp) | {fmt(b['pres_diff'])} | {fmt(b['rank_diff'], 2)} | {fmt(b['score_diff'])} |")

# ON vs OFF, paired on persona, immediate test
L += ["", "Decay ON − OFF (paired on personas P01–P06, immediate test):", "",
      "| Condition | Measure | ON − OFF |", "|---|---|---|"]
for cond in ("retrieval", "restudy"):
    on = [r for r in plat_rows if r["system"] == "mem0-platform-on" and r["condition"] == cond and r["test"] == "test"]
    off = [r for r in plat_rows if r["system"] == "mem0-platform-off" and r["condition"] == cond and r["test"] == "test"]
    sc_on = persona_table([r for r in on if r["present"]], "score", ("Rp-", "Nrp")); sc_off = persona_table([r for r in off if r["present"]], "score", ("Rp-", "Nrp"))
    pr_on = persona_table(on, "present", ("Rp-", "Nrp")); pr_off = persona_table(off, "present", ("Rp-", "Nrp"))
    shared = sorted(set(pr_on) & set(pr_off))
    b = boot_many(shared, {
        "score_gap": lambda ps: np.nanmean([(sc_on[p]["Nrp"] - sc_on[p]["Rp-"]) - (sc_off[p]["Nrp"] - sc_off[p]["Rp-"]) for p in ps]),
        "score_Rp-": lambda ps: np.nanmean([sc_on[p]["Rp-"] - sc_off[p]["Rp-"] for p in ps]),
        "score_Nrp": lambda ps: np.nanmean([sc_on[p]["Nrp"] - sc_off[p]["Nrp"] for p in ps]),
        "pres_gap": lambda ps: np.nanmean([(pr_on[p]["Nrp"] - pr_on[p]["Rp-"]) - (pr_off[p]["Nrp"] - pr_off[p]["Rp-"]) for p in ps])})
    res["platform"][f"on_minus_off|{cond}"] = {"n": len(shared), **b}
    L.append(f"| {cond} | score of Rp- when present | {fmt(b['score_Rp-'])} |")
    L.append(f"| {cond} | score of Nrp when present | {fmt(b['score_Nrp'])} |")
    L.append(f"| {cond} | score gap (Nrp − Rp-) | {fmt(b['score_gap'])} |")
    L.append(f"| {cond} | top-10 presence gap (Nrp − Rp-) | {fmt(b['pres_gap'])} |")

# sanity: raw ret@6 point estimates (should equal RESULTS.md section 1 point estimates)
L += ["", "Sanity check: raw ret@6 RIF point estimates recomputed here (compare RESULTS.md §1):", ""]
for k in keys:
    L.append(f"- {'|'.join(k)}: {res['dedup']['|'.join(k) + '|k6']['raw'][0]:.3f}")

os.makedirs(args.out, exist_ok=True)
json.dump(res, open(os.path.join(args.out, "reanalysis.json"), "w"), indent=1, default=float)
open(os.path.join(args.out, "tables.md"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
