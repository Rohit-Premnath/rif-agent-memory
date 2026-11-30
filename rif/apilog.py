"""Process-wide logging of every outbound OpenAI and Mem0-Platform HTTP call.

Patches httpx.Client.send / httpx.AsyncClient.send, so it catches every library that talks to
OpenAI through the openai SDK, langchain-openai or litellm (all use httpx). Each call is appended
as one JSON line to the ledger (default runs/api_calls.jsonl, override RIF_API_LEDGER).

Cost is computed from the `usage` block the API returns (never estimated) times PRICES below.
PRICES are USD per 1M tokens; confirmed by the PI from developers.openai.com on 2026-11-30.

Keys are never logged: only method, host, path, model, usage, status and timing are written.
"""
from __future__ import annotations
import json, os, threading, time, datetime
import httpx

PRICES = {  # USD per 1M tokens: (input, cached_input, output)
    "gpt-4o-mini": (0.15, 0.075, 0.60),
    "text-embedding-3-small": (0.02, 0.02, 0.0),
}
LEDGER = os.environ.get("RIF_API_LEDGER", os.path.join(os.path.dirname(__file__), "..", "runs", "api_calls.jsonl"))
CONTEXT = {"run_id": None, "phase": None}
_lock = threading.Lock()
_installed = False


def _price_key(model: str | None) -> str | None:
    if not model:
        return None
    for k in PRICES:
        if model == k or model.startswith(k + "-"):
            return k
    return None


def cost_of(model, usage) -> float | None:
    k = _price_key(model)
    if k is None or not usage:
        return None
    pin, pcached, pout = PRICES[k]
    prompt = usage.get("prompt_tokens", usage.get("input_tokens", 0)) or 0
    cached = ((usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
    out = usage.get("completion_tokens", usage.get("output_tokens", 0)) or 0
    return ((prompt - cached) * pin + cached * pcached + out * pout) / 1e6


def _record(request: httpx.Request, response: httpx.Response | None, t0: float, err: str | None):
    host = request.url.host
    if not (host.endswith("openai.com") or host.endswith("mem0.ai")):
        return
    rec = {"ts": datetime.datetime.utcnow().isoformat() + "Z", "run_id": CONTEXT.get("run_id"),
           "phase": CONTEXT.get("phase"), "host": host, "method": request.method, "path": request.url.path,
           "status": response.status_code if response is not None else None, "secs": round(time.time() - t0, 3)}
    if err:
        rec["error"] = err[:300]
    if host.endswith("openai.com") and response is not None:
        try:
            body = json.loads(response.content)
            rec["model"] = body.get("model")
            rec["usage"] = body.get("usage")
            rec["cost_usd"] = cost_of(body.get("model"), body.get("usage"))
        except Exception:
            pass
    if host.endswith("mem0.ai"):
        p = request.url.path
        rec["mem0_search"] = "/search" in p
        # Pilot 2: every call the Free-plan quota counts as a "retrieval" (search, get_all = POST /v3/memories/,
        # list = GET /v1|v2/memories/), and the quota headers Mem0 returns (x-quota-*), when present.
        rec["mem0_retrieval"] = ("/search" in p) or (request.method == "POST" and p.rstrip("/") == "/v3/memories") or \
                                (request.method == "GET" and p.rstrip("/") in ("/v1/memories", "/v2/memories"))
        if response is not None:
            qh = {k[8:]: v for k, v in response.headers.items() if k.lower().startswith("x-quota-")}
            if qh: rec["quota"] = qh
    os.makedirs(os.path.dirname(os.path.abspath(LEDGER)), exist_ok=True)
    with _lock, open(LEDGER, "a") as f:
        f.write(json.dumps(rec) + "\n")


def install():
    global _installed
    if _installed:
        return
    _installed = True
    orig_send, orig_asend = httpx.Client.send, httpx.AsyncClient.send

    def send(self, request, *a, **kw):
        t0 = time.time()
        try:
            r = orig_send(self, request, *a, **kw)
        except Exception as e:
            _record(request, None, t0, repr(e)); raise
        if not kw.get("stream"):
            try: r.read()
            except Exception: pass
        _record(request, r, t0, None)
        return r

    async def asend(self, request, *a, **kw):
        t0 = time.time()
        try:
            r = await orig_asend(self, request, *a, **kw)
        except Exception as e:
            _record(request, None, t0, repr(e)); raise
        if not kw.get("stream"):
            try: await r.aread()
            except Exception: pass
        _record(request, r, t0, None)
        return r

    httpx.Client.send, httpx.AsyncClient.send = send, asend


def totals(ledger: str = LEDGER) -> dict:
    t = {"openai_calls": 0, "openai_cost_usd": 0.0, "unpriced_openai_calls": 0, "mem0_calls": 0, "mem0_search_calls": 0,
         "mem0_retrieval_calls": 0}
    if not os.path.exists(ledger):
        return t
    for line in open(ledger):
        r = json.loads(line)
        if r["host"].endswith("openai.com"):
            t["openai_calls"] += 1
            if r.get("cost_usd") is None:
                t["unpriced_openai_calls"] += 1
            else:
                t["openai_cost_usd"] += r["cost_usd"]
        else:
            t["mem0_calls"] += 1
            t["mem0_search_calls"] += int(bool(r.get("mem0_search")))
            t["mem0_retrieval_calls"] += int(bool(r.get("mem0_retrieval", r.get("mem0_search"))))
    return t
