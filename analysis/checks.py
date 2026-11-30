"""Pre-specified "too clean" checks (PREREG §9) + protocol counts. Usage: python analysis/checks.py [--runs runs] [--summary results/summary.json]
Writes <out>/checks.md."""
import argparse, json, os, glob, collections, re
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ap = argparse.ArgumentParser(); ap.add_argument("--runs", default=os.path.join(ROOT, "runs")); ap.add_argument("--out", default=os.path.join(ROOT, "results"))
args = ap.parse_args()
stim = json.load(open(os.path.join(ROOT, "stimuli", "pilot.json"))); P = {p["persona"]: p for p in stim["personas"]}
L = ["# Pre-specified checks (PREREG §9)", ""]
recs = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(args.runs, "*.json")))]
recs = [r for r in recs if r.get("status") == "complete"]
# 1. Chroma retrieval: end-of-run store == study facts + distractors exactly
bad = []
for r in recs:
    if r["system"] != "chroma": continue
    p = P[r["persona"]]
    exp = collections.Counter([it["fact"] for it in p["items"]] + stim["distractors"])
    if r["condition"] == "restudy":
        for rnd in p["practice_rounds"]:
            for iid in rnd: exp[next(it["fact"] for it in p["items"] if it["item_id"] == iid)] += 1
    if collections.Counter(r["store_after_test"]) != exp: bad.append(r["run_id"])
L.append(f"1. Chroma store after test equals study + distractor (+ restudy) documents exactly: {'PASS' if not bad else 'FAIL ' + str(bad)} "
         f"({sum(r['system']=='chroma' for r in recs)} runs)")
# 2. target uniqueness
targets = collections.Counter(it["target"].lower() for p in stim["personas"] for it in p["items"])
dup = [t for t, n in targets.items() if n > 1]
in_distr = [t for t in targets if any(t in d.lower() for d in stim["distractors"])]
cross_q = []
for p in stim["personas"]:
    for it in p["items"]:
        q = stim["templates"]["retrieval_practice"].format(category_label=it["category_label"], cue=it["cue"]).lower()
        cross_q += [o["target"] for o in p["items"] if o["target"].lower() in q]
L.append(f"2. Targets unique across personas: {'PASS' if not dup else 'FAIL ' + str(dup)}; in distractors: {'PASS' if not in_distr else 'FAIL ' + str(in_distr)}; "
         f"in any practice question: {'PASS' if not cross_q else 'FAIL ' + str(cross_q)}")
# 3. protocol counts per run (records) and Platform search calls per run/phase (ledger)
badc = []
for r in recs:
    n_pr = len(r.get("practice", [])); n_t = len(r.get("test", []))
    if n_pr != 36 or n_t != 8 or (r["system"] == "mem0-platform-on" and len(r.get("delayed_test", [])) != 8): badc.append(r["run_id"])
    if r["condition"] == "retrieval" and r["system"] != "chroma" and not all(t.get("wrote_back") for t in r["practice"]): badc.append(r["run_id"] + " (write-back missing)")
L.append(f"3a. Every run has 36 practice trials, 8 test queries (+8 delayed on decay ON), write-back on every retrieval trial (except Chroma): "
         f"{'PASS' if not badc else 'FAIL ' + str(badc)}")
srch = collections.Counter()
for l in glob.glob(os.path.join(args.runs, "api_calls*.jsonl")):
    for line in open(l):
        x = json.loads(line)
        if x.get("mem0_search") and x.get("status") == 200: srch[(x["run_id"], x["phase"])] += 1
badp = []
for r in recs:
    if not r["system"].startswith("mem0-platform"): continue
    exp = {"practice": 36 if r["condition"] == "retrieval" else 0, "final_test": 8}
    if r["system"] == "mem0-platform-on": exp["delayed_test"] = 8
    for ph, n in exp.items():
        if srch[(r["run_id"], ph)] < n: badp.append(f"{r['run_id']}:{ph} {srch[(r['run_id'], ph)]}<{n}")
L.append(f"3b. Platform ledger has at least the protocol's search calls per run and phase (more = a failed earlier attempt of the same run id): "
         f"{'PASS' if not badp else 'FAIL ' + str(badp)}")
extra = {k: v for k, v in srch.items() if k[1] == "practice" and v > 36}
L.append(f"    Run ids with extra practice searches from failed attempts: {extra or 'none'}")
# 4/5 from summary
S = json.load(open(os.path.join(args.out, "summary.json")))["summary"]
flags = [k for k, e in S.items() if e["RIF"][0] is not None and abs(e["RIF"][0]) >= 0.5]
L.append(f"4a. Any arm with |RIF| >= 0.5: {flags or 'none'}")
ceil = [k for k, e in S.items() if e["Nrp"][0] >= 0.98 or e["Nrp"][0] <= 0.02]
L.append(f"5. Nrp at ceiling (>= 0.98) or floor (<= 0.02): {ceil or 'none'}")
open(os.path.join(args.out, "checks.md"), "w").write("\n".join(L) + "\n"); print("\n".join(L))
# 4b. all personas share the sign of a non-zero RIF (primary ret@6 and ans_judge)
import csv
d = collections.defaultdict(lambda: collections.defaultdict(list))
for row in csv.DictReader(open(os.path.join(args.out, "item_level.csv"))):
    for layer in ("ret@6", "ans_judge"):
        v = row[layer]
        if v in ("", "None"): continue
        d[(row["system"], row["condition"], row["test"], layer, row["persona"])][row["class"]].append(v == "True")
per = collections.defaultdict(dict)
for (s, c, t, l, p), v in d.items():
    if v["Nrp"] and v["Rp-"]: per[(s, c, t, l)][p] = sum(v["Nrp"]) / len(v["Nrp"]) - sum(v["Rp-"]) / len(v["Rp-"])
same = []
for k, v in sorted(per.items()):
    vals = list(v.values())
    if vals and (all(x > 0 for x in vals) or all(x < 0 for x in vals)): same.append(("|".join(k), [round(x, 3) for x in vals]))
L2 = ["4b. Arms where every persona has the same non-zero RIF sign (inspect 3 personas' raw retrieved lists):"] + [f"    {k}: {v}" for k, v in same] or ["    none"]
open(os.path.join(args.out, "checks.md"), "a").write("\n".join(L2) + "\n"); print("\n".join(L2))
