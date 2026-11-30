"""EXPLORATORY. Reconstruct each Chroma final-test ranking over the WHOLE store (not just the logged top-10).
Chroma (the control) is cosine top-k over text-embedding-3-small embeddings of the stored user messages, and its store after the
final test is logged verbatim (store_after_test). This script re-embeds every distinct stored text and each test query with the
same model, ranks the distinct texts by cosine similarity, and checks the reconstruction against the logged top-10 (order and score).
Only the OpenAI embeddings endpoint is called; every call is logged to runs/api_calls.reanalysis.jsonl (cost from returned usage).
Usage: RIF_API_LEDGER=runs/api_calls.reanalysis.jsonl .venvs/analysis/bin/python analysis/chroma_full_rank.py
Writes results/reanalysis/full_rank.json: {"<run_id>|test|<category>": {"order": [distinct texts, best first], "check": {...}}}."""
import glob, json, os, sys
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
os.environ.setdefault("RIF_API_LEDGER", os.path.join(ROOT, "runs", "api_calls.reanalysis.jsonl"))
from rif import apilog
apilog.install()
from openai import OpenAI

MAX_USD = 2.0
cli = OpenAI()
cache = {}


def embed(texts):
    todo = [t for t in dict.fromkeys(texts) if t not in cache]
    if apilog.totals(os.environ["RIF_API_LEDGER"])["openai_cost_usd"] > MAX_USD:
        raise SystemExit("OpenAI cap reached")
    for i in range(0, len(todo), 256):
        chunk = todo[i:i + 256]
        r = cli.embeddings.create(model="text-embedding-3-small", input=chunk)
        for t, d in zip(chunk, r.data):
            v = np.array(d.embedding); cache[t] = v / np.linalg.norm(v)
    return np.stack([cache[t] for t in texts])


out, checks = {}, []
for f in sorted(glob.glob(os.path.join(ROOT, "runs", "chroma__*__P*.json"))):
    rec = json.load(open(f))
    docs = list(dict.fromkeys(rec["store_after_test"]))
    D = embed(docs)
    for t in rec["test"]:
        q = embed([t["query"]])[0]
        sim = D @ q
        order = [docs[i] for i in np.argsort(-sim, kind="stable")]
        logged = list(dict.fromkeys(r["text"] for r in t["retrieved"]))
        logged_score = {r["text"]: r["score"] for r in t["retrieved"]}
        recon = order[:len(logged)]
        max_abs = max(abs(logged_score[x] - float(sim[docs.index(x)])) for x in logged)
        same_set = set(recon) == set(logged)
        # order agreement allowing swaps of near-tied neighbours (|score gap| < 0.002)
        swaps_ok = all(a == b or abs(logged_score[a] - logged_score.get(b, -9)) < 0.002 for a, b in zip(logged, recon))
        c = {"same_order": recon == logged, "same_set": same_set, "near_tie_swaps_only": swaps_ok, "max_abs_score_diff": max_abs}
        checks.append(c)
        out[f'{rec["run_id"]}|test|{t["category"]}'] = {"order": order, "check": c}
os.makedirs(os.path.join(ROOT, "results", "reanalysis"), exist_ok=True)
json.dump(out, open(os.path.join(ROOT, "results", "reanalysis", "full_rank.json"), "w"), indent=0, ensure_ascii=False)
summ = {"queries": len(checks), "same_order": sum(c["same_order"] for c in checks), "same_set": sum(c["same_set"] for c in checks),
        "near_tie_swaps_only": sum(c["near_tie_swaps_only"] for c in checks),
        "max_abs_score_diff": max(c["max_abs_score_diff"] for c in checks), "openai": apilog.totals(os.environ["RIF_API_LEDGER"])}
json.dump(summ, open(os.path.join(ROOT, "results", "reanalysis", "full_rank_check.json"), "w"), indent=1)
print(json.dumps(summ, indent=1))
