"""Phase-0 empirical audit: does a READ change stored state or ranking? Does write-back touch neighbours?
Usage: <venv python> scripts/audit_read_invariance.py <system>
Fixture is invented and disjoint from the pilot stimuli. Writes audit/read_invariance/<system>.json."""
import json, os, sys, shutil, time, datetime
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("RIF_API_LEDGER", os.path.join(os.path.dirname(__file__), "..", "audit", "audit_api_calls.jsonl"))
from rif import apilog; apilog.install()
from rif.systems import make
from rif.adapters.base import digest

FACTS = ["My hamster is called Quillibar.", "My parrot is called Vostreek.", "My goldfish is called Pemmaloo.",
         "My favourite bakery is called Trundlewick.", "My favourite park is called Oskelmere.", "My favourite cafe is called Brindlethorpe."]
FILLER = ["I had a long day at work today.", "It rained a lot this afternoon.", "I'm thinking about cooking pasta tonight.",
          "The traffic was heavy this morning.", "I watched a documentary yesterday.", "My phone battery died earlier.",
          "I need to buy new running shoes.", "The weekend went by quickly.", "I tried a new podcast on the train.", "I cleaned my desk."]
QUERIES = ["What are my pets called?", "Which places do I like?", "What is my parrot called?"]
K = 3
VEC_TOL = 1e-5  # local Qdrant returns float32 vectors that differ by <=1e-6 between reads (rounding noise)

def diff(a, b, path=""):
    out = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a: out.append(f"{path}/{k}: added")
            elif k not in b: out.append(f"{path}/{k}: removed")
            else: out += diff(a[k], b[k], f"{path}/{k}")
    elif isinstance(a, list) and isinstance(b, list) and all(isinstance(x, dict) for x in a + b) and a + b and \
            any(i in (a + b)[0] for i in ("id", "key")):
        key = "id" if "id" in (a + b)[0] else "key"
        da, db = {x.get(key): x for x in a}, {x.get(key): x for x in b}
        for k in sorted(set(da) | set(db), key=str):
            if k not in da: out.append(f"{path}[{k}]: added")
            elif k not in db: out.append(f"{path}[{k}]: removed")
            else: out += diff(da[k], db[k], f"{path}[{k}]")
    elif isinstance(a, list) and isinstance(b, list) and path.endswith(("/vec", "/emb")) and len(a) == len(b):
        d = max((abs(x - y) for x, y in zip(a, b)), default=0.0)
        if d > VEC_TOL: out.append(f"{path}: embedding changed, max |diff|={d:.2e}")
    elif a != b:
        out.append(f"{path}: {json.dumps(a, default=str)[:120]} -> {json.dumps(b, default=str)[:120]}")
    return out

def main(system):
    run_id = f"audit_{system.replace('.', '_').replace('-', '_')}_{int(time.time())}"
    wd = f"/tmp/rif_audit/{run_id}"; shutil.rmtree(wd, ignore_errors=True)
    apilog.CONTEXT.update(run_id=run_id)
    a = make(system, run_id, wd)
    rep = {"system": system, "run_id": run_id, "started": datetime.datetime.utcnow().isoformat() + "Z", "k": K}
    apilog.CONTEXT["phase"] = "ingest"
    for t in FACTS + FILLER: a.add(t)
    if hasattr(a, "wait_processed"): a.wait_processed()
    s0 = a.snapshot()
    apilog.CONTEXT["phase"] = "reads"
    rankings = {q: [] for q in QUERIES}
    for rep_i in range(3):
        for q in QUERIES:
            rankings[q].append([r["text"] for r in a.search(q, K)])
    s1 = a.snapshot()
    rep["read_state_changes"] = diff(s0, s1)
    rep["read_state_digest_equal"] = digest(s0) == digest(s1)
    rep["ranking_stable_across_repeats"] = {q: all(r == v[0] for r in v) for q, v in rankings.items()}
    rep["rankings"] = rankings
    apilog.CONTEXT["phase"] = "writeback_turn"
    t = a.turn("Remind me, what is my parrot called?", K, write_back=True)
    if hasattr(a, "wait_processed"): a.wait_processed()
    s2 = a.snapshot()
    rep["writeback_turn"] = {"reply": t["reply"], "retrieved": [r["text"] for r in t["retrieved"]]}
    rep["writeback_state_changes"] = diff(s1, s2)
    # neighbour-update probe: a write that contradicts one stored fact
    apilog.CONTEXT["phase"] = "contradiction_write"
    a.add("Actually, I renamed my parrot: it is now called Zentrabel.")
    if hasattr(a, "wait_processed"): a.wait_processed()
    s3 = a.snapshot()
    rep["contradiction_write_changes"] = diff(s2, s3)
    rep["n_items"] = {"after_ingest": len(next(iter(s0.values()))) if s0 else None}
    rep["snapshots"] = {"after_ingest": s0, "after_reads": s1, "after_writeback": s2, "after_contradiction": s3}
    a.close()
    rep["finished"] = datetime.datetime.utcnow().isoformat() + "Z"
    os.makedirs("audit/read_invariance", exist_ok=True)
    json.dump(rep, open(f"audit/read_invariance/{system}.json", "w"), indent=1, default=str)
    print(system, "read_state_digest_equal=", rep["read_state_digest_equal"], "n_read_changes=", len(rep["read_state_changes"]),
          "ranking_stable=", rep["ranking_stable_across_repeats"], "n_writeback_changes=", len(rep["writeback_state_changes"]))
    for line in rep["read_state_changes"][:15]: print("  READ:", line)
    for line in rep["writeback_state_changes"][:25]: print("  WB:", line)
    for line in rep["contradiction_write_changes"][:25]: print("  CONTRA:", line)

def rediff(system):
    """Recompute diffs from a saved report (after changing the comparison rule)."""
    p = f"audit/read_invariance/{system}.json"; rep = json.load(open(p)); sn = rep["snapshots"]
    rep["read_state_changes"] = diff(sn["after_ingest"], sn["after_reads"])
    rep["writeback_state_changes"] = diff(sn["after_reads"], sn["after_writeback"])
    if "after_contradiction" in sn: rep["contradiction_write_changes"] = diff(sn["after_writeback"], sn["after_contradiction"])
    json.dump(rep, open(p, "w"), indent=1, default=str)
    print(system, "read changes:", rep["read_state_changes"][:5], "| writeback changes:", len(rep["writeback_state_changes"]))

if __name__ == "__main__":
    rediff(sys.argv[2]) if sys.argv[1] == "--rediff" else main(sys.argv[1])
