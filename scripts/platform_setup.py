"""Phase-0: create two fresh Mem0 Platform projects (decay OFF / ON), set decay via the
project PATCH endpoint, and read the flag back. Idempotent: reuses projects with the same name.
Never prints the API key; redacts emails. Writes audit/platform_setup.json and config/platform_projects.json."""
import json, os, re, sys, datetime, httpx
BASE = "https://api.mem0.ai"
c = httpx.Client(base_url=BASE, headers={"Authorization": f"Token {os.environ['MEM0_API_KEY']}"}, timeout=60)
log = []
def red(o):
    return json.loads(re.sub(r'[\w.+-]+@[\w-]+\.[\w.]+', '<redacted-email>', json.dumps(o, default=str)))
def call(method, path, **kw):
    r = c.request(method, path, **kw)
    try: body = r.json()
    except Exception: body = r.text[:500]
    log.append({"ts": datetime.datetime.utcnow().isoformat() + "Z", "method": method, "path": path,
                "params": kw.get("params"), "json": kw.get("json"), "status": r.status_code, "body": red(body)})
    print(r.status_code, method, path, json.dumps(red(body))[:400])
    return r.status_code, body
_, ping = call("GET", "/v1/ping/"); org = ping["org_id"]
_, projs = call("GET", f"/api/v1/orgs/organizations/{org}/projects/")
by_name = {p["name"]: p for p in projs}
ids = {}
for name, decay in [("rif-pilot-decay-off", False), ("rif-pilot-decay-on", True)]:
    if name in by_name: pid = by_name[name]["project_id"]
    else:
        st, b = call("POST", f"/api/v1/orgs/organizations/{org}/projects/", json={"name": name, "description": "RIF pilot (Phase 0 setup)"})
        pid = b.get("project_id") if isinstance(b, dict) else None
        if not pid:
            _, projs = call("GET", f"/api/v1/orgs/organizations/{org}/projects/")
            pid = {p["name"]: p for p in projs}[name]["project_id"]
    call("PATCH", f"/api/v1/orgs/organizations/{org}/projects/{pid}/", json={"decay": decay})
    st, b = call("GET", f"/api/v1/orgs/organizations/{org}/projects/{pid}/", params={"fields": "decay"})
    ids[name] = {"project_id": pid, "decay_requested": decay, "decay_readback": b.get("decay") if isinstance(b, dict) else None}
os.makedirs("config", exist_ok=True)
json.dump({"org_id": org, "projects": ids}, open("config/platform_projects.json", "w"), indent=2)
json.dump(log, open("audit/platform_setup.json", "w"), indent=2)
print(json.dumps(ids, indent=2))
