"""Pilot 2 setup: create two fresh Mem0 Platform projects (rif-p2-decay-on / rif-p2-decay-off) with
identical settings except decay, set decay via PATCH, read back every setting, and compare them.
Idempotent (reuses projects with the same name). Makes no retrieval calls. Never prints API keys;
redacts emails. Writes audit/p2_setup.json and config/p2_projects.json."""
import json, os, re, datetime, httpx
BASE = "https://api.mem0.ai"
c = httpx.Client(base_url=BASE, headers={"Authorization": f"Token {os.environ['MEM0_API_KEY']}"}, timeout=60)
log = []
def red(o): return json.loads(re.sub(r'[\w.+-]+@[\w-]+\.[\w.]+', '<redacted-email>', json.dumps(o, default=str)))
def call(method, path, **kw):
    r = c.request(method, path, **kw)
    try: body = r.json()
    except Exception: body = r.text[:300]
    log.append({"ts": datetime.datetime.now(datetime.timezone.utc).isoformat(), "method": method, "path": path,
                "params": kw.get("params"), "json": kw.get("json"), "status": r.status_code, "body": red(body)})
    print(r.status_code, method, path)
    return r.status_code, body
_, ping = call("GET", "/v1/ping/"); org = ping["org_id"]
_, projs = call("GET", f"/api/v1/orgs/organizations/{org}/projects/")
by_name = {p["name"]: p for p in projs}
out = {}
for name, decay in [("rif-p2-decay-off", False), ("rif-p2-decay-on", True)]:
    if name in by_name: pid = by_name[name]["project_id"]; created = False
    else:
        st, b = call("POST", f"/api/v1/orgs/organizations/{org}/projects/", json={"name": name, "description": "RIF pilot 2"})
        pid = b.get("project_id") if isinstance(b, dict) else None; created = True
        if not pid:
            _, projs = call("GET", f"/api/v1/orgs/organizations/{org}/projects/")
            pid = {p["name"]: p for p in projs}[name]["project_id"]
    call("PATCH", f"/api/v1/orgs/organizations/{org}/projects/{pid}/", json={"decay": decay})
    st, full = call("GET", f"/api/v1/orgs/organizations/{org}/projects/{pid}/")
    _, dec = call("GET", f"/api/v1/orgs/organizations/{org}/projects/{pid}/", params={"fields": "decay"})
    full = red(full); full.pop("members", None)
    out[name] = {"project_id": pid, "created_now": created, "decay_requested": decay,
                 "decay_readback": dec.get("decay") if isinstance(dec, dict) else None, "settings": full}
skip = {"project_id", "name", "created_at", "updated_at", "decay"}
a, b = out["rif-p2-decay-off"]["settings"], out["rif-p2-decay-on"]["settings"]
diffs = {k: (a.get(k), b.get(k)) for k in sorted(set(a) | set(b)) if k not in skip and a.get(k) != b.get(k)}
res = {"org_id": org, "checked_at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "projects": out,
       "settings_differences_other_than_decay": diffs}
os.makedirs("config", exist_ok=True)
json.dump(res, open("config/p2_projects.json", "w"), indent=2)
json.dump(log, open("audit/p2_setup.json", "w"), indent=2)
print(json.dumps({k: {x: v[x] for x in ("project_id", "created_now", "decay_requested", "decay_readback")} for k, v in out.items()}, indent=2))
print("differences other than decay:", diffs)
