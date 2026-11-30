"""Pilot 2 runner: Mem0 Platform Memory Decay, decay ON vs OFF. See PREREG2.md.

One run = (arm, persona) -> runs_p2/<arm>__<persona>.json. Each persona runs once in each arm.
  study    : 48 adds (fact + fixed ack), then wait on every add's event (GET /v1/event/<id>/) until terminal.
             The stored-text snapshot after study is rebuilt from the event results (ADD/UPDATE/DELETE); no get_all, no read.
  gate     : all 48 targets must be in the event-derived store, else the run fails before practice (retried once, fresh user_id).
  practice : 3 rounds x 12 Rp+ items, search only (top_k=1), no answer, no write-back. Logs the returned id/text/score;
             flags trials whose top result is not the target.
  snapshot : after practice, read-free (PREREG2 §6.4): the event log of the run is re-checked (no add was issued since study).
  test     : at practice_end + delay (24/72/168 h), one search per category, top_k=50, full ranked list logged
             (rank, id, text, score, score_breakdown). Then (after all measurement) GET /v1/memories/<id>/ for every
             event-known id = end-of-run store snapshot (not a quota call).

Commands:
  run_p2.py preflight                         key -> project mapping and decay readback (no retrieval calls)
  run_p2.py study --personas P15 P16 ...      study + practice for both arms (arms run concurrently per persona)
  run_p2.py due [--max-minutes 50]            run every final test that is due (never early); safe to call repeatedly
  run_p2.py status                            schedule and state of every run
  Smoke test: RIF_RUNS_DIR=runs_p2_smoke run_p2.py study --personas S01, then the same with `due` (delay 0; excluded from analysis)
Resumable: completed phases are never repeated; a run file is written after every phase.
"""
import argparse, datetime, glob, json, os, re, sys, threading, time, traceback
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
RUNS = os.path.abspath(os.environ.get("RIF_RUNS_DIR", os.path.join(ROOT, "runs_p2")))
os.makedirs(RUNS, exist_ok=True)
import httpx
from rif import apilog
apilog.LEDGER = os.path.join(RUNS, "api_calls.jsonl")
class _TLContext(threading.local):
    """per-thread run_id/phase for the ledger (the two arms run in parallel threads)"""
    def __init__(self): self.d = {"run_id": None, "phase": None}
    def get(self, k, default=None): return self.d.get(k, default)
    def update(self, **kw): self.d.update(kw)
apilog.CONTEXT = _TLContext()
apilog.install()

BASE = "https://api.mem0.ai"
ARMS = {"on": ("MEM0_API_KEY_P2_ON", "rif-p2-decay-on", True), "off": ("MEM0_API_KEY_P2_OFF", "rif-p2-decay-off", False)}
PRACTICE_K, TEST_K = 1, 50
RETRIEVAL_CAP, COST_CAP, QUOTA_FLOOR = 2500, 10.0, 50
WINDOW_S = 2 * 3600          # a final test must start in [due, due + 2 h] to be "in window" (PREREG2 §7)
EVENT_TIMEOUT_S = 1200
STIM = json.load(open(os.path.join(ROOT, "stimuli", "pilot2.json")))
PROJ = json.load(open(os.path.join(ROOT, "config", "p2_projects.json")))
_lock = threading.Lock()

class StopRule(Exception): pass

def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
def parse(ts): return datetime.datetime.fromisoformat(ts)

# ---------- budget (PREREG2 §9) ----------
def budget():
    tot = {"retrievals": 0, "openai_cost_usd": 0.0, "last_quota_remaining": None}
    last_ts = ""
    # every pilot-2 ledger counts (main runs and the smoke test), PREREG2 §9
    for ledger in sorted(glob.glob(os.path.join(ROOT, "runs_p2*", "api_calls.jsonl"))):
        for line in open(ledger):
            r = json.loads(line)
            if r["host"].endswith("mem0.ai"):
                tot["retrievals"] += int(bool(r.get("mem0_retrieval")))
                q = r.get("quota") or {}
                if q.get("event-type") == "SEARCH" and "remaining" in q and r["ts"] >= last_ts:
                    tot["last_quota_remaining"] = int(q["remaining"]); last_ts = r["ts"]
            elif r.get("cost_usd"):
                tot["openai_cost_usd"] += r["cost_usd"]
    return tot

def check_budget(need=1):
    b = budget()
    if b["retrievals"] + need > RETRIEVAL_CAP: raise StopRule(f"Platform retrievals would exceed {RETRIEVAL_CAP} ({b['retrievals']} used)")
    if b["openai_cost_usd"] > COST_CAP: raise StopRule(f"OpenAI spend ${b['openai_cost_usd']:.2f} > ${COST_CAP}")
    if b["last_quota_remaining"] is not None and b["last_quota_remaining"] < QUOTA_FLOOR:
        raise StopRule(f"Mem0 quota remaining {b['last_quota_remaining']} < {QUOTA_FLOOR}")
    return b

# ---------- Mem0 client ----------
class Mem0:
    def __init__(self, arm):
        var, self.project_name, self.decay = ARMS[arm]
        self.c = httpx.Client(base_url=BASE, headers={"Authorization": f"Token {os.environ[var]}"}, timeout=90)
    def req(self, method, path, tries=7, **kw):
        for i in range(tries):
            try:
                r = self.c.request(method, path, **kw)
                if r.status_code == 429 and "limit" in r.text.lower() and "retrieval" in r.text.lower():
                    raise StopRule(f"Mem0 quota refusal: {r.text[:200]}")
                if r.status_code in (429, 500, 502, 503, 504) and i < tries - 1:
                    time.sleep(min(60, 2 ** i)); continue
                r.raise_for_status(); return r
            except (httpx.TimeoutException, httpx.NetworkError):
                if i == tries - 1: raise
                time.sleep(min(60, 2 ** i))
    def ping(self): return self.req("GET", "/v1/ping/").json()
    def add(self, uid, user, assistant):
        b = self.req("POST", "/v3/memories/add/", json={"messages": [{"role": "user", "content": user},
                     {"role": "assistant", "content": assistant}], "user_id": uid}).json()
        b = b[0] if isinstance(b, list) else b
        return b.get("event_id")
    def event(self, ev):
        r = self.c.get(f"/v1/event/{ev}/")
        if r.status_code == 404: return {"status": "NOT_FOUND"}
        r.raise_for_status(); return r.json()
    def search(self, uid, query, k):
        check_budget()
        b = self.req("POST", "/v3/memories/search/", json={"query": query, "filters": {"user_id": uid}, "top_k": k}).json()
        res = b.get("results", b) if isinstance(b, dict) else b
        return [{"rank": i + 1, "id": x.get("id"), "text": x.get("memory"), "score": x.get("score"),
                 "score_breakdown": x.get("score_breakdown"), "created_at": x.get("created_at"), "updated_at": x.get("updated_at")}
                for i, x in enumerate(res)]
    def get_one(self, mid):
        r = self.c.get(f"/v1/memories/{mid}/")
        if r.status_code == 404: return {"id": mid, "status": "NOT_FOUND"}
        r.raise_for_status(); return r.json()

def mgmt_decay(arm):
    """Decay readback via the org-level management key (MEM0_API_KEY); not a retrieval call."""
    c = httpx.Client(base_url=BASE, headers={"Authorization": f"Token {os.environ['MEM0_API_KEY']}"}, timeout=60)
    pid = PROJ["projects"][ARMS[arm][1]]["project_id"]
    return c.get(f"/api/v1/orgs/organizations/{PROJ['org_id']}/projects/{pid}/", params={"fields": "decay"}).json().get("decay")

def preflight():
    out = {}
    for arm, (var, name, decay) in ARMS.items():
        if not os.environ.get(var): out[arm] = {"error": f"{var} not set"}; continue
        p = Mem0(arm).ping()
        exp = PROJ["projects"][name]["project_id"]
        out[arm] = {"key_project_matches": p.get("project_id") == exp, "decay_readback": mgmt_decay(arm), "decay_expected": decay}
    ok = all(v.get("key_project_matches") and v.get("decay_readback") == v.get("decay_expected") for v in out.values())
    return ok, out

# ---------- helpers ----------
def path(arm, pid): return os.path.join(RUNS, f"{arm}__{pid}.json")
def save(rec):
    with _lock:
        tmp = path(rec["arm"], rec["persona"]) + ".tmp"
        json.dump(rec, open(tmp, "w"), indent=1, ensure_ascii=False, default=str); os.replace(tmp, path(rec["arm"], rec["persona"]))
def persona(pid):
    if pid == "S01": return smoke_persona()
    return next(p for p in STIM["personas"] if p["persona"] == pid)
def smoke_persona(): return STIM["smoke_personas"][0]
def hit(text, target): return target.lower() in (text or "").lower()

def apply_events(store, results):
    for r in results or []:
        e, mid, txt = r.get("event"), r.get("id"), (r.get("data") or {}).get("memory")
        if e in ("ADD", "UPDATE"): store[mid] = txt
        elif e == "DELETE": store.pop(mid, None)

def phase_start(rec, name):
    apilog.CONTEXT.update(run_id=rec["run_id"], phase=name)
    ph = {"phase": name, "start": now()}; rec["phases"].append(ph); return ph

# ---------- one run: study + practice ----------
def study_practice(arm, pid, attempt_cap=2):
    p = persona(pid); fp = path(arm, pid)
    if os.path.exists(fp) and json.load(open(fp))["status"] != "failed_gate": return "exists"
    prev = json.load(open(fp)) if os.path.exists(fp) else None
    attempts = (prev or {}).get("attempts", [])
    if len(attempts) >= attempt_cap: return "gate_failed_twice"
    m = Mem0(arm); items = {it["item_id"]: it for it in p["items"]}
    uid = f"p2-{arm}-{pid}-{time.strftime('%Y%m%dT%H%M%S', time.gmtime())}"
    rec = {"run_id": f"{arm}__{pid}", "arm": arm, "project": m.project_name, "decay_expected": m.decay, "persona": pid,
           "delay_h": p["delay_h"], "user_id": uid, "practice_k": PRACTICE_K, "test_k": TEST_K, "phases": [],
           "attempts": attempts, "status": "running", "created": now()}
    rec["decay_readback_at_start"] = mgmt_decay(arm)
    if rec["decay_readback_at_start"] != m.decay: raise RuntimeError(f"decay readback {rec['decay_readback_at_start']} != {m.decay}")
    # study
    ph = phase_start(rec, "study"); evs = []
    for iid in p["study_order"]:
        evs.append({"item_id": iid, "event_id": m.add(uid, items[iid]["fact"], STIM["templates"]["ack"]), "sent": now()})
    ph["adds_end"] = now()
    pending = {e["event_id"] for e in evs if e["event_id"]}; got = {}; t0 = time.time()
    while pending and time.time() - t0 < EVENT_TIMEOUT_S:
        for ev in list(pending):
            j = m.event(ev)
            if j.get("status") in ("SUCCEEDED", "FAILED", "NOT_FOUND"): got[ev] = j; pending.discard(ev)
        if pending: time.sleep(5)
    ph["end"] = now()
    store = {}
    for e in sorted(evs, key=lambda e: (got.get(e["event_id"]) or {}).get("updated_at") or ""):
        j = got.get(e["event_id"]) or {}
        e.update(status=j.get("status", "TIMEOUT"), results=j.get("results"), updated_at=j.get("updated_at"), latency_ms=j.get("latency"))
        apply_events(store, j.get("results"))
    rec["study_events"] = evs
    rec["snapshot_after_study"] = {"ts": now(), "source": "event results", "items": [{"id": k, "text": v} for k, v in sorted(store.items())]}
    stored = [it["item_id"] for it in p["items"] if any(hit(t, it["target"]) for t in store.values())]
    rec["gate"] = {"stored_facts": len(stored), "required": 48, "n_memories": len(store),
                   "missing": sorted(set(items) - set(stored)), "event_status": {s: sum(e["status"] == s for e in evs) for s in {e["status"] for e in evs}}}
    if len(stored) != 48 or pending:
        rec["status"] = "failed_gate"; rec["attempts"] = attempts + [{"user_id": uid, "gate": rec["gate"], "ts": now()}]
        save(rec); return "failed_gate"
    # practice: search only
    ph = phase_start(rec, "practice"); trials = []
    tgt_ids = {iid: [k for k, v in store.items() if hit(v, items[iid]["target"])] for iid in items}
    for rnd, order in enumerate(p["practice_rounds"], 1):
        for iid in order:
            it = items[iid]
            q = STIM["templates"]["retrieval_practice"].format(category_label=it["category_label"], cue=it["cue"])
            ts = now(); res = m.search(uid, q, PRACTICE_K)
            top = res[0] if res else None
            trials.append({"round": rnd, "item_id": iid, "query": q, "ts": ts, "returned": res,
                           "target_is_top": bool(top and (top["id"] in tgt_ids[iid] or hit(top["text"], it["target"]))),
                           "returned_ids": [r["id"] for r in res]})
    ph["end"] = now(); rec["practice"] = trials
    rec["practice_flags"] = [{"round": t["round"], "item_id": t["item_id"], "returned_ids": t["returned_ids"]} for t in trials if not t["target_is_top"]]
    # read-free post-practice snapshot: no add was issued after study (the run issues none in practice); store == event store
    rec["snapshot_after_practice"] = {"ts": now(), "source": "event-derived store; no add issued since study (read-free, PREREG2 6.4)",
                                      "adds_since_study": 0, "items": rec["snapshot_after_study"]["items"]}
    rec["practice_end"] = ph["end"]
    rec["test_due"] = (parse(ph["end"]) + datetime.timedelta(hours=p["delay_h"])).isoformat()
    rec["status"] = "awaiting_test"; save(rec)
    return "awaiting_test"

# ---------- final test ----------
def final_test(rec):
    p = persona(rec["persona"]); m = Mem0(rec["arm"]); cats = {c["id"]: c for c in STIM["categories"]}
    due = parse(rec["test_due"]); n = datetime.datetime.now(datetime.timezone.utc)
    if n < due: return "not_due"
    rec["decay_readback_at_test"] = mgmt_decay(rec["arm"])
    ph = phase_start(rec, "final_test"); out = []
    for cid in p["test_order"]:
        q = STIM["templates"]["final_test"].format(category_label=cats[cid]["label"])
        out.append({"category": cid, "query": q, "ts": now(), "ranked": m.search(rec["user_id"], q, TEST_K)})
    ph["end"] = now(); rec["test"] = out
    late = (parse(ph["start"]) - due).total_seconds()
    rec["test_lateness_s"] = late; rec["test_in_window"] = 0 <= late <= WINDOW_S
    ph2 = phase_start(rec, "end_snapshot")
    ids = sorted({x["id"] for x in rec["snapshot_after_study"]["items"]} | {r["id"] for t in out for r in t["ranked"]})
    rec["snapshot_end"] = {"ts": now(), "source": "GET /v1/memories/<id>/ after all measurement", "items": [m.get_one(i) for i in ids]}
    ph2["end"] = now(); rec["status"] = "complete"; save(rec)
    return "complete" + ("" if rec["test_in_window"] else f" (LATE {late/60:.0f} min)")

# ---------- commands ----------
def cmd_study(pids):
    smoke_dir = os.path.basename(RUNS).startswith("runs_p2_smoke")
    if any((pid == "S01") != smoke_dir for pid in pids):
        sys.exit("S01 runs only in runs_p2_smoke/, design personas only in runs_p2/ (set RIF_RUNS_DIR)")
    ok, pf = preflight(); print("preflight", ok, pf, flush=True)
    if not ok: sys.exit(2)
    for pid in pids:
        for attempt in range(2):
            res = {}
            def go(arm):
                try: res[arm] = study_practice(arm, pid)
                except StopRule as e: res[arm] = f"STOP_RULE {e}"
                except Exception as e:
                    res[arm] = f"ERROR {e!r}"[:300]
                    with open(os.path.join(RUNS, "errors.log"), "a") as f: f.write(f"{now()} {arm} {pid}\n{traceback.format_exc()}\n")
            th = [threading.Thread(target=go, args=(a,)) for a in ARMS]
            [t.start() for t in th]; [t.join() for t in th]
            print(now(), pid, res, budget(), flush=True)
            if any(str(v).startswith("STOP_RULE") for v in res.values()): sys.exit(3)
            if "failed_gate" not in res.values(): break

def cmd_due(max_minutes):
    t0 = time.time(); results = []
    for f in sorted(os.listdir(RUNS)):
        if not f.endswith(".json") or "__" not in f: continue
        rec = json.load(open(os.path.join(RUNS, f)))
        if rec.get("status") != "awaiting_test": continue
        if (time.time() - t0) / 60 > max_minutes: print("TIME_UP"); break
        try: r = final_test(rec)
        except StopRule as e: print("STOP_RULE", e); sys.exit(3)
        if r != "not_due": results.append((rec["run_id"], r)); print(now(), rec["run_id"], r, flush=True)
    print("done", results, budget())

def cmd_status():
    for f in sorted(os.listdir(RUNS)):
        if not f.endswith(".json") or "__" not in f: continue
        r = json.load(open(os.path.join(RUNS, f)))
        print(f"{r['run_id']:12s} {r['status']:14s} delay={r['delay_h']:>3}h due={r.get('test_due','-')} "
              f"gate={r.get('gate',{}).get('stored_facts')} flags={len(r.get('practice_flags',[]))} late_s={r.get('test_lateness_s')}")
    print(budget())

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["preflight", "study", "due", "status"])
    ap.add_argument("--personas", nargs="*", default=[]); ap.add_argument("--max-minutes", type=float, default=50)
    a = ap.parse_args()
    if a.cmd == "preflight": print(preflight())
    elif a.cmd == "study": cmd_study(a.personas)
    elif a.cmd == "due": cmd_due(a.max_minutes)
    elif a.cmd == "status": cmd_status()
