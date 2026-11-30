"""Phase-1 runner. One run = (system, condition, persona) -> runs/<system>__<condition>__<persona>.json.
Resumable (existing complete files are skipped), chunked (--max-minutes), and guarded by the PREREG stop rules.

Usage: <venv python> scripts/run_pilot.py <system> --personas P01 P02 ... [--conditions retrieval restudy] [--max-minutes 24]
Platform decay-ON runs are saved with status "awaiting_delayed"; re-invoking the runner after the due time runs the delayed test.
"""
import argparse, datetime, json, os, random, shutil, sys, time, traceback
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
RUNS = os.path.abspath(os.environ.get("RIF_RUNS_DIR", os.path.join(ROOT, "runs")))
os.environ.setdefault("RIF_API_LEDGER", os.path.join(RUNS, "api_calls.jsonl"))
from rif import apilog; apilog.install()
from rif.systems import make

PRACTICE_K, TEST_K = 3, 10
COST_CAP, SEARCH_CAP = 40.0, 900
DELAY_S, DELAY_TOL_S = 2 * 3600, 600
import glob as _glob
def ledgers():
    # every ledger in the repo counts toward the stop rules (parallel processes each write their own runs/api_calls*.jsonl;
    # runs_smoke holds the 88 smoke-test Platform searches)
    return sorted({os.path.abspath(os.environ["RIF_API_LEDGER"]), os.path.join(ROOT, "audit", "audit_api_calls.jsonl"),
                   *_glob.glob(os.path.join(ROOT, "runs*", "api_calls*.jsonl"))})

class StopRule(Exception): pass

def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()

def budget():
    t = [apilog.totals(l) for l in ledgers()]
    return {"openai_cost_usd": sum(x["openai_cost_usd"] for x in t), "mem0_search_calls": sum(x["mem0_search_calls"] for x in t),
            "unpriced_openai_calls": sum(x["unpriced_openai_calls"] for x in t)}

def check_budget():
    b = budget()
    if b["openai_cost_usd"] > COST_CAP: raise StopRule(f"OpenAI spend ${b['openai_cost_usd']:.2f} > ${COST_CAP}")
    if b["mem0_search_calls"] >= SEARCH_CAP: raise StopRule(f"Mem0 Platform search calls reached {b['mem0_search_calls']}")
    return b

def retry(fn, *a, tries=7, **kw):
    import httpx, openai
    transient = (openai.RateLimitError, openai.APITimeoutError, openai.APIConnectionError, openai.InternalServerError,
                 httpx.TimeoutException, httpx.NetworkError)
    for i in range(tries):
        try:
            return fn(*a, **kw)
        except Exception as e:
            msg = repr(e)
            is_transient = isinstance(e, transient) or any(s in msg for s in ("429", "Rate limit", "rate limit", " 502", " 503", " 504", "Timeout"))
            if not is_transient or i == tries - 1: raise
            time.sleep(min(60, 2 ** i) + random.random())

def run_id(system, cond, pid): return f"{system}__{cond}__{pid}"
def path(rid): return os.path.join(RUNS, f"{rid}.json")

def test_block(a, persona, stim, label):
    cats = {c["id"]: c for c in stim["categories"]}
    out = []
    for cid in persona["test_order"]:
        q = stim["templates"]["final_test"].format(category_label=cats[cid]["label"])
        check_budget()
        t = retry(a.turn, q, TEST_K, write_back=False)
        out.append({"category": cid, "query": q, "retrieved": t["retrieved"], "reply": t["reply"], "ts": now()})
    return out

GATE_TIMEOUT_S = {"platform": 900, "local": 60}
class GateFailed(Exception): pass

def stored_facts(a, persona):
    """Which of the 48 study facts are stored: the item's target name appears (case-insensitive substring) in some stored text."""
    texts = [t.lower() for t in a.texts()]
    hit = [it["item_id"] for it in persona["items"] if any(it["target"].lower() in t for t in texts)]
    return hit, len(texts)

def gate_stored(a, persona, rec):
    """Hard gate (PI, 2026-11-30): stored fact count must be 48 before practice; wait and re-check, fail the run after a timeout."""
    kind = "platform" if hasattr(a, "wait_processed") else "local"
    t0 = time.time(); checks = []
    while True:
        hit, n_units = stored_facts(a, persona)
        checks.append({"ts": now(), "stored_facts": len(hit), "stored_units": n_units})
        if len(hit) == len(persona["items"]) or time.time() - t0 >= GATE_TIMEOUT_S[kind]: break
        time.sleep(30 if kind == "platform" else 20)
    by = {}
    for it in persona["items"]:
        b = by.setdefault(f'{it["class"]}|{it["category"]}', [0, 0]); b[1] += 1; b[0] += it["item_id"] in hit
    rec["stored_gate"] = {"stored_facts": len(hit), "required": len(persona["items"]), "checks": checks, "by_class_category": by,
                          "missing": sorted(set(it["item_id"] for it in persona["items"]) - set(hit))}
    print(rec["run_id"], "stored_facts", len(hit), "units", n_units, flush=True)
    if len(hit) != len(persona["items"]) and os.environ.get("RIF_GATE_MODE") == "record":
        rec["stored_gate"]["exempt"] = "PI decision 2026-11-30: LangMem runs ungated (exploratory); RIF scored on items stored after study"
        return
    if len(hit) != len(persona["items"]):
        raise GateFailed(f"stored fact count {len(hit)} != {len(persona['items'])} before practice; missing {rec['stored_gate']['missing']}")

def phase(rec, name, fn):
    apilog.CONTEXT["phase"] = name
    ph = {"phase": name, "start": now()}
    rec["phases"].append(ph)
    res = fn()
    ph["end"] = now()
    return res

def do_run(system, cond, persona, stim):
    rid = run_id(system, cond, persona["persona"])
    wd = f"/tmp/rif_runs/{rid}"; shutil.rmtree(wd, ignore_errors=True)
    apilog.CONTEXT.update(run_id=rid, phase="init")
    a = make(system, rid.replace(".", "_"), wd)
    items = {it["item_id"]: it for it in persona["items"]}
    cats = {c["id"]: c for c in stim["categories"]}
    ack = stim["templates"]["ack"]
    rec = {"run_id": rid, "system": system, "adapter": a.name, "condition": cond, "persona": persona["persona"],
           "practice_k": PRACTICE_K, "test_k": TEST_K, "started": now(), "phases": [], "status": "running"}
    if hasattr(a, "uid"): rec["platform_user_id"] = a.uid
    def wait():
        if hasattr(a, "wait_processed"):
            rec.setdefault("platform_wait_counts", []).append(a.wait_processed())
            rec.setdefault("platform_wait_events", []).append(a.event_log[-1])
    def study():
        for iid in persona["study_order"]:
            check_budget(); retry(a.add, items[iid]["fact"], ack)
        wait()
    phase(rec, "study", study)
    rec["n_stored_after_study"] = len(a.texts())
    gate_stored(a, persona, rec)
    trials = []
    def practice():
        for rnd, order in enumerate(persona["practice_rounds"], 1):
            for iid in order:
                it = items[iid]; check_budget()
                if cond == "retrieval":
                    q = stim["templates"]["retrieval_practice"].format(category_label=it["category_label"], cue=it["cue"])
                    t = retry(a.turn, q, PRACTICE_K, write_back=True)
                    trials.append({"round": rnd, "item_id": iid, "query": q, "retrieved": t["retrieved"], "reply": t["reply"],
                                   "wrote_back": t["write_back"] and a.name != "chroma", "ts": now()})
                else:
                    retry(a.add, it["fact"], ack)
                    trials.append({"round": rnd, "item_id": iid, "restudy": it["fact"], "ts": now()})
        wait()
    phase(rec, "practice", practice)
    rec["practice"] = trials
    # stored facts after practice, before the distractor (PI, 2026-11-30): survival study -> practice by item class
    hit_p, n_units_p = stored_facts(a, persona)
    rec["stored_after_practice"] = {"ts": now(), "stored_facts": len(hit_p), "stored_units": n_units_p,
                                    "missing": sorted(set(it["item_id"] for it in persona["items"]) - set(hit_p))}
    def distract():
        for d in stim["distractors"]:
            check_budget(); retry(a.add, d, ack)
        wait()
    phase(rec, "distractor", distract)
    rec["test"] = phase(rec, "final_test", lambda: test_block(a, persona, stim, "immediate"))
    rec["store_after_test"] = a.texts()
    if system == "mem0-platform-on":
        rec["status"] = "awaiting_delayed"
        rec["delayed_due"] = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=DELAY_S)).isoformat()
    else:
        rec["status"] = "complete"
    rec["finished"] = now()
    a.close()
    json.dump(rec, open(path(rid), "w"), indent=1, default=str, ensure_ascii=False)
    return rec["status"]

def do_delayed(system, persona, stim, rec):
    due = datetime.datetime.fromisoformat(rec["delayed_due"])
    if datetime.datetime.now(datetime.timezone.utc) < due: return "not_due"
    late = (datetime.datetime.now(datetime.timezone.utc) - due).total_seconds()
    a = make(system, rec["run_id"].replace(".", "_"), f"/tmp/rif_runs/{rec['run_id']}", user_id=rec.get("platform_user_id"))
    apilog.CONTEXT.update(run_id=rec["run_id"])
    rec["delayed_test"] = phase(rec, "delayed_test", lambda: test_block(a, persona, stim, "delayed"))
    rec["store_after_delayed"] = a.texts()
    rec["delayed_lateness_s"] = late
    if late > DELAY_TOL_S: rec["delayed_deviation"] = f"delayed test ran {late/60:.1f} min after the 2 h due time (tolerance 10 min)"
    rec["status"] = "complete"; rec["finished_delayed"] = now()
    json.dump(rec, open(path(rec["run_id"]), "w"), indent=1, default=str, ensure_ascii=False)
    return "complete"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("system"); ap.add_argument("--personas", nargs="+", required=True)
    ap.add_argument("--conditions", nargs="+", default=["retrieval", "restudy"])
    ap.add_argument("--max-minutes", type=float, default=24)
    ap.add_argument("--delayed-only", action="store_true", help="only run due delayed tests; never start a new run")
    args = ap.parse_args()
    stim = json.load(open(os.path.join(ROOT, "stimuli", "pilot.json")))
    personas = {p["persona"]: p for p in stim["personas"]}
    os.makedirs(RUNS, exist_ok=True)
    t0 = time.time()
    for pid in args.personas:
        for cond in args.conditions:
            if (time.time() - t0) / 60 > args.max_minutes:
                print("CHUNK_TIME_UP"); return
            rid = run_id(args.system, cond, pid); p = path(rid)
            try:
                if os.path.exists(p):
                    rec = json.load(open(p))
                    if rec["status"] == "awaiting_delayed":
                        print(rid, do_delayed(args.system, personas[pid], stim, rec))
                    else:
                        print(rid, "skip (exists)")
                    continue
                if args.delayed_only: continue
                check_budget()
                st = do_run(args.system, cond, personas[pid], stim)
                print(rid, st, f"{(time.time()-t0)/60:.1f} min", budget())
            except StopRule as e:
                print("STOP_RULE", rid, e); sys.exit(3)
            except Exception as e:
                os.makedirs(os.path.join(RUNS, "failed"), exist_ok=True)
                with open(os.path.join(RUNS, "failed", f"{rid}.txt"), "a") as f:
                    f.write(now() + "\n" + traceback.format_exc() + "\n")
                print(rid, "FAILED", repr(e)[:300])

if __name__ == "__main__":
    main()
