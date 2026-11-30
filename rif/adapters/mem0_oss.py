"""Mem0 OSS adapter, used for both pinned versions (1.0.11 and 2.2.1; separate venvs).
Configured as the documented default stack (local Qdrant + SQLite history) with the LLM pinned to
gpt-4o-mini, temperature 0, and OpenAI text-embedding-3-small embeddings."""
import os, sqlite3
os.environ.setdefault("MEM0_TELEMETRY", "False")
from mem0 import Memory
from .base import Adapter, ACK



def _dense(v):
    if isinstance(v, dict):  # named vectors (2.x hybrid: dense + sparse BM25)
        v = next((x for x in v.values() if isinstance(x, list)), [])
    return [round(float(x), 6) for x in (v or [])]


class Mem0OSS(Adapter):
    def __init__(self, run_id, workdir, **cfg):
        super().__init__(run_id, workdir, **cfg)
        import importlib.metadata as md
        self.version = md.version("mem0ai")
        self.name = f"mem0-oss-{self.version}"
        self.v2 = self.version.startswith("2.")
        self.m = Memory.from_config({
            "llm": {"provider": "openai", "config": {"model": "gpt-4o-mini", "temperature": 0}},
            "embedder": {"provider": "openai", "config": {"model": "text-embedding-3-small"}},
            "vector_store": {"provider": "qdrant", "config": {"collection_name": "rif", "path": f"{workdir}/qdrant",
                                                               "on_disk": True}},
            "history_db_path": f"{workdir}/history.db",
        })
    def add(self, user, assistant=ACK):
        return self.m.add([{"role": "user", "content": user}, {"role": "assistant", "content": assistant}], user_id=self.run_id)
    def search(self, query, k):
        if self.v2:
            r = self.m.search(query, filters={"user_id": self.run_id}, top_k=k)
        else:
            r = self.m.search(query, user_id=self.run_id, limit=k)
        return [{"id": x["id"], "text": x["memory"], "score": x.get("score")} for x in r["results"]]
    def texts(self):
        vs = self.m.vector_store
        pts, _ = vs.client.scroll(collection_name=vs.collection_name, limit=100000, with_payload=True, with_vectors=False)
        return [p.payload.get("data", "") for p in pts]
    def snapshot(self):
        # raw Qdrant payloads (everything Mem0 stores per memory), not the filtered get_all view
        vs = self.m.vector_store
        pts, _ = vs.client.scroll(collection_name=vs.collection_name, limit=100000, with_payload=True, with_vectors=True)
        items = sorted([{"id": str(p.id), "payload": p.payload,
                         "vec": _dense(p.vector)} for p in pts],
                       key=lambda x: x["id"])
        con = sqlite3.connect(f"{self.workdir}/history.db")
        tables = [r[0] for r in con.execute("select name from sqlite_master where type='table'")]
        counts = {t: con.execute(f"select count(*) from {t}").fetchone()[0] for t in tables}
        return {"items": items, "sqlite_row_counts": counts}
    def close(self):
        try: self.m.close()
        except Exception: pass
