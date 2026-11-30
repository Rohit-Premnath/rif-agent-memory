"""Mem0 Platform (hosted) via the mem0ai 2.2.1 MemoryClient. One project per arm
(decay OFF / decay ON); an API key is scoped to one project, so each arm reads its own key from
MEM0_API_KEY_DECAY_OFF / MEM0_API_KEY_DECAY_ON. Fresh memory per run = a fresh user_id.
add() is processed asynchronously by the platform; we poll get_all (not a search call)
until the memory count stops changing."""
import os, time
os.environ.setdefault("MEM0_TELEMETRY", "False")
from mem0 import MemoryClient
from .base import Adapter, ACK


class Mem0Platform(Adapter):
    def __init__(self, run_id, workdir, decay: bool, **cfg):
        super().__init__(run_id, workdir, **cfg)
        self.name = f"mem0-platform-decay-{'on' if decay else 'off'}"
        self.c = MemoryClient(api_key=os.environ["MEM0_API_KEY_DECAY_ON" if decay else "MEM0_API_KEY_DECAY_OFF"])
        self.uid = run_id
    def add(self, user, assistant=ACK):
        return self.c.add([{"role": "user", "content": user}, {"role": "assistant", "content": assistant}], user_id=self.uid)
    def wait_processed(self, timeout=600, settle=3):
        last, stable, t0 = -1, 0, time.time()
        while time.time() - t0 < timeout:
            n = len(self._all())
            stable = stable + 1 if n == last else 0
            if stable >= settle: return n
            last = n; time.sleep(5)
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
