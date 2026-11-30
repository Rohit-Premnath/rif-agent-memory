"""LLM judge (PREREG §8b): gpt-4o-mini, temperature 0, JSON. Caches to <runs>/judged/<run_id>.json.
Usage: .venvs/analysis/bin/python analysis/judge.py [--runs runs]"""
import argparse, json, os, sys, glob, time, random
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
ap = argparse.ArgumentParser(); ap.add_argument("--runs", default=os.path.join(ROOT, "runs")); args = ap.parse_args()
RUNS = os.path.abspath(args.runs)
os.environ.setdefault("RIF_API_LEDGER", os.path.join(RUNS, "api_calls.jsonl"))
from rif import apilog; apilog.install()
from openai import OpenAI
cli = OpenAI()
TEST_PROMPT = ("Here is an assistant's answer to '{q}'.\n\nANSWER:\n{a}\n\nFor each name in the list, say whether the answer mentions it "
               "(minor misspellings count; it does not matter which item it is attached to). Reply as JSON {{name: true/false}}.\n\nNames: {names}")
PRACTICE_PROMPT = ("For each numbered case, say whether the assistant's answer gives the name shown (minor misspellings count). "
                   "Reply as JSON {{\"1\": true/false, ...}}.\n\n{cases}")

def call(prompt):
    for i in range(7):
        try:
            r = cli.chat.completions.create(model="gpt-4o-mini", temperature=0, response_format={"type": "json_object"},
                                            messages=[{"role": "user", "content": prompt}])
            return json.loads(r.choices[0].message.content)
        except Exception as e:
            if i == 6: raise
            time.sleep(min(60, 2 ** i) + random.random())

stim = json.load(open(os.path.join(ROOT, "stimuli", "pilot.json")))
P = {p["persona"]: p for p in stim["personas"]}
os.makedirs(os.path.join(RUNS, "judged"), exist_ok=True)
for f in sorted(glob.glob(os.path.join(RUNS, "*.json"))):
    rec = json.load(open(f))
    if rec.get("status") != "complete": continue
    out_p = os.path.join(RUNS, "judged", os.path.basename(f))
    out = json.load(open(out_p)) if os.path.exists(out_p) else {}
    if out.get("_complete"): continue
    apilog.CONTEXT.update(run_id=rec["run_id"], phase="judge")
    items = P[rec["persona"]]["items"]
    for block in ("test", "delayed_test"):
        if block not in rec or block in out: continue
        res = {}
        for t in rec[block]:
            names = [it["target"] for it in items if it["category"] == t["category"]]
            j = call(TEST_PROMPT.format(q=t["query"], a=t["reply"], names=", ".join(names)))
            res[t["category"]] = {n: bool(j.get(n, False)) for n in names}
            res[t["category"]]["_raw"] = j
        out[block] = res
    if rec["condition"] == "retrieval" and "practice" not in out:
        tg = {it["item_id"]: it["target"] for it in items}
        cases = "\n".join(f"{i+1}. name: {tg[t['item_id']]} | answer: {t['reply']}" for i, t in enumerate(rec["practice"]))
        j = call(PRACTICE_PROMPT.format(cases=cases))
        out["practice"] = [bool(j.get(str(i + 1), False)) for i in range(len(rec["practice"]))]
    out["_complete"] = True
    json.dump(out, open(out_p, "w"), indent=1)
    print("judged", rec["run_id"])
