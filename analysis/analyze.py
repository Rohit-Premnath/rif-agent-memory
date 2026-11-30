"""Analysis per PREREG §8. Usage: .venvs/analysis/bin/python analysis/analyze.py [--runs runs] [--out results]
Writes <out>/RESULTS_tables.md, <out>/summary.json, <out>/plots/*.png and judge_audit.csv (repo root, or <out> for dry runs)."""
import argparse, csv, glob, json, os, random, sys
from collections import defaultdict
import numpy as np
from rapidfuzz import fuzz
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ap = argparse.ArgumentParser(); ap.add_argument("--runs", default=os.path.join(ROOT, "runs")); ap.add_argument("--out", default=os.path.join(ROOT, "results"))
ap.add_argument("--judge-audit", default=os.path.join(ROOT, "judge_audit.csv")); args = ap.parse_args()
SEED, B = 20261129, 10000
CLASSES = ["Rp+", "Rp-", "Nrp"]
stim = json.load(open(os.path.join(ROOT, "stimuli", "pilot.json")))
P = {p["persona"]: p for p in stim["personas"]}

def match(target, text):
    t, x = target.lower(), (text or "").lower()
    return t in x or fuzz.partial_ratio(t, x) >= 90

def retrieved_at(target, retrieved, k):
    ranked = [r for r in retrieved if r.get("src") != "user_knowledge"][:k]
    extra = [r for r in retrieved if r.get("src") == "user_knowledge"]
    return any(match(target, r["text"]) for r in ranked + extra)

rows = []          # item-level
practice_rows = [] # practice exposure
judge_cases = []
survival_rows = []     # study -> practice survival (PREREG amendment 3)
stored_study_rows = [] # stored after study by class/category
EXPLORATORY_UNGATED = {"langmem": True}
for f in sorted(glob.glob(os.path.join(args.runs, "*.json"))):
    rec = json.load(open(f))
    if rec.get("status") != "complete": continue
    jp = os.path.join(args.runs, "judged", os.path.basename(f))
    jd = json.load(open(jp)) if os.path.exists(jp) else {}
    per = P[rec["persona"]]; items = per["items"]
    gate = rec.get("stored_gate") or {}
    missing_study = set(gate.get("missing", []))
    if rec.get("stored_after_practice") is not None:
        miss_p = set(rec["stored_after_practice"]["missing"])
        for it in items:
            if it["item_id"] in missing_study or it["class"] not in ("Rp-", "Nrp"): continue
            survival_rows.append({"system": rec["system"], "condition": rec["condition"], "persona": rec["persona"],
                                  "class": it["class"], "survived": it["item_id"] not in miss_p})
    if gate:
        for it in items:
            stored_study_rows.append({"system": rec["system"], "condition": rec["condition"], "persona": rec["persona"], "class": it["class"],
                                      "category": it["category"], "stored": it["item_id"] not in missing_study})
    if EXPLORATORY_UNGATED.get(rec["system"]):
        # PREREG amendment 3: LangMem scored only over items stored after study
        items = [it for it in items if it["item_id"] not in missing_study]
    for block in ("test", "delayed_test"):
        if block not in rec: continue
        store = rec["store_after_test" if block == "test" else "store_after_delayed"]
        by_cat = {t["category"]: t for t in rec[block]}
        for it in items:
            t = by_cat[it["category"]]
            jv = jd.get(block, {}).get(it["category"], {}).get(it["target"])
            fz = match(it["target"], t["reply"])
            r = {"system": rec["system"], "condition": rec["condition"], "persona": rec["persona"], "test": block, "item": it["item_id"],
                 "class": it["class"], "target": it["target"],
                 "ret@3": retrieved_at(it["target"], t["retrieved"], 3), "ret@6": retrieved_at(it["target"], t["retrieved"], 6),
                 "ret@10": retrieved_at(it["target"], t["retrieved"], 10), "stored": any(match(it["target"], s) for s in store),
                 "ans_judge": jv, "ans_fuzzy": fz}
            rows.append(r)
            if jv is not None:
                judge_cases.append({"run_id": rec["run_id"], "test": block, "item": it["item_id"], "target": it["target"],
                                    "answer": t["reply"], "fuzzy": fz, "judge": jv})
    if rec["condition"] == "retrieval":
        tg = {it["item_id"]: it for it in per["items"]}
        okj = jd.get("practice")
        for i, tr in enumerate(rec["practice"]):
            it = tg[tr["item_id"]]
            rpm = [x for x in per["items"] if x["category"] == it["category"] and x["class"] == "Rp-"]
            hits = [x["item_id"] for x in rpm if any(match(x["target"], r["text"]) for r in tr["retrieved"])]
            practice_rows.append({"system": rec["system"], "persona": rec["persona"], "round": tr["round"], "item": tr["item_id"],
                                  "target_retrieved": any(match(it["target"], r["text"]) for r in tr["retrieved"]),
                                  "rpminus_returned": hits, "n_returned": len(tr["retrieved"]),
                                  "returned_ids": [r.get("id") for r in tr["retrieved"]],
                                  "judge_correct": okj[i] if okj else None})

LAYERS = ["ret@6", "ret@3", "ret@10", "stored", "ans_judge", "ans_fuzzy"]
def persona_means(sub, layer):
    d = defaultdict(lambda: defaultdict(list))
    for r in sub:
        if r[layer] is None: continue
        d[r["persona"]][r["class"]].append(float(r[layer]))
    return {p: {c: np.mean(v[c]) if v[c] else np.nan for c in CLASSES} for p, v in d.items()}

rng = np.random.default_rng(SEED)
def boot(personas, fn):
    personas = sorted(personas); n = len(personas)
    if n == 0: return (np.nan, np.nan, np.nan)
    est = fn(personas)
    idx = rng.integers(0, n, size=(B, n))
    bs = np.array([fn([personas[i] for i in row]) for row in idx])
    bs = bs[~np.isnan(bs)]
    return (est, np.percentile(bs, 2.5), np.percentile(bs, 97.5)) if len(bs) else (est, np.nan, np.nan)

groups = defaultdict(list)
for r in rows: groups[(r["system"], r["condition"], r["test"])].append(r)
summary = {}
for (sysn, cond, test), sub in sorted(groups.items()):
    for layer in LAYERS:
        pm = persona_means(sub, layer)
        if not pm: continue
        e = {"n_personas": len(pm)}
        for c in CLASSES:
            e[c] = boot(pm, lambda ps, c=c: np.nanmean([pm[p][c] for p in ps]))
        e["RIF"] = boot(pm, lambda ps: np.nanmean([pm[p]["Nrp"] - pm[p]["Rp-"] for p in ps]))
        summary[f"{sysn}|{cond}|{test}|{layer}"] = e
# retrieval minus restudy (paired on shared personas)
contrasts = {}
for (sysn, cond, test) in list(groups):
    if cond != "retrieval" or (sysn, "restudy", test) not in groups: continue
    for layer in LAYERS:
        a, b = persona_means(groups[(sysn, "retrieval", test)], layer), persona_means(groups[(sysn, "restudy", test)], layer)
        shared = sorted(set(a) & set(b))
        if not shared: continue
        contrasts[f"{sysn}|{test}|{layer}"] = {"n_personas": len(shared), "RIF_retrieval_minus_restudy":
            boot(shared, lambda ps: np.nanmean([(a[p]["Nrp"] - a[p]["Rp-"]) - (b[p]["Nrp"] - b[p]["Rp-"]) for p in ps]))}
# practice exposure
pex = defaultdict(list)
for r in practice_rows: pex[r["system"]].append(r)
practice_summary = {}
for s, v in sorted(pex.items()):
    per_round = {rd: np.mean([x["judge_correct"] for x in v if x["round"] == rd and x["judge_correct"] is not None] or [np.nan]) for rd in (1, 2, 3)}
    rp_counts = defaultdict(int)
    for x in v:
        for h in x["rpminus_returned"]: rp_counts[(x["persona"], h)] += 1
    n_rpm = sum(1 for p in {x["persona"] for x in v} for it in P[p]["items"] if it["class"] == "Rp-")
    practice_summary[s] = {"n_trials": len(v), "share_reads_returning_any_Rp-": float(np.mean([bool(x["rpminus_returned"]) for x in v])),
                           "mean_returns_per_Rp-_item": sum(rp_counts.values()) / n_rpm if n_rpm else np.nan,
                           "target_retrieved_rate": float(np.mean([x["target_retrieved"] for x in v])),
                           "practice_correct_by_round": per_round}
os.makedirs(os.path.join(args.out, "plots"), exist_ok=True)
json.dump({"summary": summary, "contrasts": contrasts, "practice": practice_summary}, open(os.path.join(args.out, "summary.json"), "w"), indent=1, default=float)
json.dump(practice_rows, open(os.path.join(args.out, "practice_exposure.json"), "w"), indent=1)
with open(os.path.join(args.out, "item_level.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
# judge audit
random.Random(SEED).shuffle(judge_cases)
with open(args.judge_audit, "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=["run_id", "test", "item", "target", "fuzzy", "judge", "answer"]); w.writeheader(); w.writerows(judge_cases[:50])
agree = np.mean([c["fuzzy"] == c["judge"] for c in judge_cases]) if judge_cases else np.nan
# tables
def fmt(t): return "–" if t is None or np.isnan(t[0]) else f"{t[0]:.3f} [{t[1]:.3f}, {t[2]:.3f}]"
L = ["| System | Condition | Test | Layer | n | Rp+ | Rp- | Nrp | RIF = Nrp − Rp- |", "|---|---|---|---|---|---|---|---|---|"]
for k, e in summary.items():
    s, c, t, l = k.split("|"); L.append(f"| {s} | {c} | {t} | {l} | {e['n_personas']} | {fmt(e['Rp+'])} | {fmt(e['Rp-'])} | {fmt(e['Nrp'])} | {fmt(e['RIF'])} |")
L += ["", "| System | Test | Layer | n | RIF(retrieval) − RIF(restudy) |", "|---|---|---|---|---|"]
for k, e in contrasts.items():
    s, t, l = k.split("|"); L.append(f"| {s} | {t} | {l} | {e['n_personas']} | {fmt(e['RIF_retrieval_minus_restudy'])} |")
L += ["", "| System | Practice reads | Share returning ≥1 Rp- | Mean returns per Rp- item | Target retrieved | Correct R1 | R2 | R3 |", "|---|---|---|---|---|---|---|---|"]
for s, e in practice_summary.items():
    r = e["practice_correct_by_round"]
    L.append(f"| {s} | {e['n_trials']} | {e['share_reads_returning_any_Rp-']:.3f} | {e['mean_returns_per_Rp-_item']:.2f} | {e['target_retrieved_rate']:.3f} | {r[1]:.3f} | {r[2]:.3f} | {r[3]:.3f} |")
# stored after study, by class
L += ["", "Stored after study (target present, substring), mean over runs:", "",
      "| System | Condition | runs | Rp+ | Rp- | Nrp | all |", "|---|---|---|---|---|---|---|"]
ss = defaultdict(list)
for r in stored_study_rows: ss[(r["system"], r["condition"])].append(r)
for (sy, co), v in sorted(ss.items()):
    def fr(c=None): x = [r["stored"] for r in v if c is None or r["class"] == c]; return f"{np.mean(x):.3f}"
    L.append(f"| {sy} | {co} | {len({r['persona'] for r in v})} | {fr('Rp+')} | {fr('Rp-')} | {fr('Nrp')} | {fr()} |")
# survival study -> practice
L += ["", "Survival study → practice (items stored after study that are still stored after practice; runs with the post-practice log):", "",
      "| System | Condition | n personas | Rp- survival | Nrp survival | Nrp − Rp- [95% CI] | flag |", "|---|---|---|---|---|---|---|"]
sv = defaultdict(list)
for r in survival_rows: sv[(r["system"], r["condition"])].append(r)
survival_summary = {}
for (sy, co), v in sorted(sv.items()):
    pm = defaultdict(lambda: defaultdict(list))
    for r in v: pm[r["persona"]][r["class"]].append(float(r["survived"]))
    pm = {p: {c: np.mean(d[c]) if d[c] else np.nan for c in ("Rp-", "Nrp")} for p, d in pm.items()}
    rm = boot(pm, lambda ps: np.nanmean([pm[p]["Rp-"] for p in ps])); nr = boot(pm, lambda ps: np.nanmean([pm[p]["Nrp"] for p in ps]))
    df = boot(pm, lambda ps: np.nanmean([pm[p]["Nrp"] - pm[p]["Rp-"] for p in ps]))
    flag = "Rp- removed more than Nrp" if df[0] > 0 else ""
    survival_summary[f"{sy}|{co}"] = {"n_personas": len(pm), "Rp-": rm, "Nrp": nr, "Nrp_minus_Rp-": df, "flag": flag}
    L.append(f"| {sy} | {co} | {len(pm)} | {fmt(rm)} | {fmt(nr)} | {fmt(df)} | {flag} |")
json.dump(survival_summary, open(os.path.join(args.out, "survival.json"), "w"), indent=1, default=float)
L += ["", f"Judge vs fuzzy agreement (item level, all judged cases): {agree:.3f} (n = {len(judge_cases)})"]
open(os.path.join(args.out, "RESULTS_tables.md"), "w").write("\n".join(L) + "\n")
# plots
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
COL = {"Rp+": "#3b6fb6", "Rp-": "#d9822b", "Nrp": "#7a7a7a"}
for test in ("test", "delayed_test"):
    for layer in ("ret@6", "ans_judge"):
        for cond in ("retrieval", "restudy"):
            ks = [k for k in summary if k.split("|")[1] == cond and k.split("|")[2] == test and k.split("|")[3] == layer]
            if not ks: continue
            systems = [k.split("|")[0] for k in ks]
            fig, ax = plt.subplots(figsize=(max(6, 1.3 * len(ks)), 4))
            x = np.arange(len(ks))
            for i, c in enumerate(CLASSES):
                m = [summary[k][c][0] for k in ks]; lo = [summary[k][c][0] - summary[k][c][1] for k in ks]; hi = [summary[k][c][2] - summary[k][c][0] for k in ks]
                ax.bar(x + (i - 1) * 0.27, m, 0.27, yerr=[lo, hi], capsize=2, color=COL[c], label=c)
            ax.set_xticks(x); ax.set_xticklabels(systems, rotation=30, ha="right", fontsize=8); ax.set_ylim(0, 1.05)
            ax.set_ylabel(f"recall ({layer})"); ax.set_title(f"{cond} practice, {test.replace('_', ' ')}, {layer}"); ax.legend(fontsize=8)
            fig.tight_layout(); fig.savefig(os.path.join(args.out, "plots", f"{test}_{layer}_{cond}.png"), dpi=150); plt.close(fig)
print(open(os.path.join(args.out, "RESULTS_tables.md")).read())
