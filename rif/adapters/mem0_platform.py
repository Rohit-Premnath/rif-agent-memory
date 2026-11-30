"""Mem0 Platform (hosted) via the mem0ai 2.2.1 MemoryClient. One project per arm
(decay OFF / decay ON); an API key is scoped to one project, so each arm reads its own key from
MEM0_API_KEY_DECAY_OFF / MEM0_API_KEY_DECAY_ON. Fresh memory per run = a fresh user_id.
add() is processed asynchronously by the platform and returns an event_id (status PENDING).
wait_processed() polls GET /v1/event/<id>/ (not a search call) until every add issued since the last
wait has a terminal status, then confirms the get_all count is stable. (The earlier count-only settle
returned at 32/48 stored on the decay-ON smoke run; see audit/platform_smoke_summary.md.)"""
import os, time
os.environ.setdefault("MEM0_TELEMETRY", "False")
from mem0 import MemoryClient
from .base import Adapter, ACK


class Mem0Platform(Adapter):
    def __init__(self, run_id, workdir, decay: bool, **cfg):
        super().__init__(run_id, workdir, **cfg)
        self.name = f"mem0-platform-decay-{'on' if decay else 'off'}"
        self.c = MemoryClient(api_key=os.environ["MEM0_API_KEY_DECAY_ON" if decay else "MEM0_API_KEY_DECAY_OFF"])
        # fresh memory per attempt: a retried or re-run id (incl. the smoke runs, which used the bare run_id) never reuses a user_id
        self.uid = cfg.get("user_id") or f"{run_id}__{time.strftime('%Y%m%dT%H%M%S', time.gmtime())}"
        self.pending = []          # event_ids of adds not yet confirmed processed
        self.event_log = []        # one summary dict per wait_processed() call
    def add(self, user, assistant=ACK):
        r = self.c.add([{"role": "user", "content": user}, {"role": "assistant", "content": assistant}], user_id=self.uid)
        ev = r.get("event_id") if isinstance(r, dict) else None
        if ev: self.pending.append(ev)
        else: self.pending.append(None)
        return r
    def _event_status(self, ev):
        r = self.c.client.get(f"/v1/event/{ev}/")
        if r.status_code == 404: return "NOT_FOUND"
        r.raise_for_status()
        return r.json().get("status")
    def wait_processed(self, timeout=1200, settle=3, poll=5):
        """Block until every pending add event is SUCCEEDED/FAILED, then until get_all is stable."""
        t0 = time.time(); todo = [e for e in self.pending if e]; done = {}
        missing_ids = sum(e is None for e in self.pending)
        while todo and time.time() - t0 < timeout:
            still = []
            for ev in todo:
                st = self._event_status(ev)
                if st in ("SUCCEEDED", "FAILED", "NOT_FOUND"): done[ev] = st
                else: still.append(ev)
            todo = still
            if todo: time.sleep(poll)
        last, stable = -1, 0
        while time.time() - t0 < timeout:
            n = len(self._all())
            stable = stable + 1 if n == last else 0
            if stable >= settle: break
            last = n; time.sleep(poll)
        summ = {"n_events": len(self.pending), "succeeded": sum(v == "SUCCEEDED" for v in done.values()),
                "failed": sum(v == "FAILED" for v in done.values()), "not_found": sum(v == "NOT_FOUND" for v in done.values()),
                "no_event_id": missing_ids, "timed_out_pending": len(todo), "secs": round(time.time() - t0, 1), "n_stored": last}
        self.event_log.append(summ)
        if todo: raise TimeoutError(f"{len(todo)} Mem0 add events still pending after {timeout}s")
        self.pending = []
        return last
    def _all(self):
        r = self.c.get_all(filters={"user_id": self.uid}, page_size=1000)
        return r.get("results", r) if isinstance(r, dict) else r
    def search(self, query, k):
        r = self.c.search(query, filters={"user_id": self.uid}, top_k=k)
        res = r.get("results", r) if isinstance(r, dict) else r
        return [{"id": x["id"], "text": x["memory"], "score": x.get("score")} for x in res]
    def texts(self):
        return [x.get("memory", "") for x in self._all()]
    def snapshot(self):
        return {"items": sorted([{k: x.get(k) for k in ("id", "memory", "created_at", "updated_at", "metadata", "categories")}
                                 for x in self._all()], key=lambda x: x["id"])}
