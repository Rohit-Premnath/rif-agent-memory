"""Phase-0 probe of Mem0 Platform: identify org/project for the key, list projects.
Never prints the API key. Writes audit/platform_probe.json."""
import json, os, sys, datetime, httpx
BASE = "https://api.mem0.ai"
H = {"Authorization": f"Token {os.environ['MEM0_API_KEY']}"}
out = {"ts": datetime.datetime.utcnow().isoformat() + "Z", "calls": []}
c = httpx.Client(base_url=BASE, headers=H, timeout=60)
def call(method, path, **kw):
    r = c.request(method, path, **kw)
    try: body = r.json()
    except Exception: body = r.text[:2000]
    out["calls"].append({"method": method, "path": path, "params": kw.get("params"), "json": kw.get("json"), "status": r.status_code, "body": body})
    return r.status_code, body
st, ping = call("GET", "/v1/ping/")
org, proj = ping.get("org_id"), ping.get("project_id")
call("GET", f"/api/v1/orgs/organizations/")
call("GET", f"/api/v1/orgs/organizations/{org}/projects/")
call("GET", f"/api/v1/orgs/organizations/{org}/projects/{proj}/")
for p in ["/api/v1/orgs/organizations/%s/subscription/" % org, "/api/v1/orgs/organizations/%s/usage/" % org, "/api/v1/billing/usage/", "/v1/usage/"]:
    call("GET", p)
json.dump(out, open(sys.argv[1], "w"), indent=2, default=str)
for x in out["calls"]:
    b = json.dumps(x["body"], default=str)
    print(x["status"], x["method"], x["path"], b[:600])
