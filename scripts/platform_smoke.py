"""Platform smoke test (PREREG §10). Run in a session that has MEM0_API_KEY_DECAY_OFF / _ON.
  .venvs/mem0v2/bin/python scripts/platform_smoke.py check     # keys -> right projects, decay read-back (0 searches)
  RIF_RUNS_DIR=runs_smoke .venvs/mem0v2/bin/python scripts/run_pilot.py mem0-platform-on  --personas P01 --conditions retrieval
  RIF_RUNS_DIR=runs_smoke .venvs/mem0v2/bin/python scripts/run_pilot.py mem0-platform-off --personas P01 --conditions retrieval
  .venvs/mem0v2/bin/python scripts/platform_smoke.py report    # target-score trajectory ON vs OFF
Smoke runs use 2 x 44 = 88 search calls, which count toward the 900 cap."""
import json, os, sys, statistics
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
os.environ.setdefault("RIF_API_LEDGER", os.path.join(ROOT, "runs_smoke", "api_calls.jsonl"))
from rif import apilog; apilog.install()
import httpx

def check():
    cfg = json.load(open(os.path.join(ROOT, "config", "platform_projects.json"))); org = cfg["org_id"]
    mgmt = httpx.Client(base_url="https://api.mem0.ai", headers={"Authorization": f"Token {os.environ['MEM0_API_KEY']}"}, timeout=60)
    ok = True; out = {}
    for arm, name, var in [("off", "rif-pilot-decay-off", "MEM0_API_KEY_DECAY_OFF"), ("on", "rif-pilot-decay-on", "MEM0_API_KEY_DECAY_ON")]:
        exp = cfg["projects"][name]["project_id"]
        if not os.environ.get(var): print(f"{var} MISSING"); ok = False; continue
        ping = httpx.get("https://api.mem0.ai/v1/ping/", headers={"Authorization": f"Token {os.environ[var]}"}, timeout=60).json()
        dec = mgmt.get(f"/api/v1/orgs/organizations/{org}/projects/{exp}/", params={"fields": "decay"}).json().get("decay")
        good = ping.get("project_id") == exp and dec == (arm == "on")
        ok &= good
        out[arm] = {"key_project": ping.get("project_id"), "expected_project": exp, "decay_readback": dec, "ok": good}
        print(arm, out[arm])
    os.makedirs(os.path.join(ROOT, "audit"), exist_ok=True)
    json.dump(out, open(os.path.join(ROOT, "audit", "platform_smoke_check.json"), "w"), indent=1)
    print("CHECK", "PASS" if ok else "FAIL"); sys.exit(0 if ok else 1)

def report():
    stim = json.load(open(os.path.join(ROOT, "stimuli", "pilot.json")))
    items = {it["item_id"]: it for it in stim["personas"][0]["items"]}
    res = {}
    for arm in ("on", "off"):
        rec = json.load(open(os.path.join(ROOT, "runs_smoke", f"mem0-platform-{arm}__retrieval__P01.json")))
        by_round = {1: [], 2: [], 3: []}; rp_minus = {1: [], 2: [], 3: []}
        for tr in rec["practice"]:
            tgt = items[tr["item_id"]]["target"].lower()
            s = [r["score"] for r in tr["retrieved"] if tgt in r["text"].lower()]
            by_round[tr["round"]].append(s[0] if s else None)
        res[arm] = {r: {"n_target_returned": sum(x is not None for x in v), "mean_target_score": statistics.mean([x for x in v if x is not None]) if any(x is not None for x in v) else None}
                    for r, v in by_round.items()}
        res[arm]["n_stored_after_study"] = rec["n_stored_after_study"]
    print(json.dumps(res, indent=1))
    json.dump(res, open(os.path.join(ROOT, "audit", "platform_smoke_report.json"), "w"), indent=1)
    print("totals", apilog.totals(os.path.join(ROOT, "runs_smoke", "api_calls.jsonl")))

if __name__ == "__main__":
    {"check": check, "report": report}[sys.argv[1]]()
