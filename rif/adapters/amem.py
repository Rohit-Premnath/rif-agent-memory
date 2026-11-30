"""A-MEM (WujiangXu/A-mem-sys @ f303dfc, package agentic_memory). Default retriever
(all-MiniLM-L6-v2 + in-process ChromaDB) and default evo_threshold=100. The only change from
defaults: the OpenAI controller's sampling temperature is forced to 0 (its default is 1.0 /
0.7, which would violate the pre-registered temperature 0)."""
import os
from agentic_memory import llm_controller as lc
from agentic_memory.memory_system import AgenticMemorySystem
from .base import Adapter, ACK

for _cls in [getattr(lc, n) for n in dir(lc) if n.endswith("Controller") and isinstance(getattr(lc, n), type)]:
    if "get_completion" in _cls.__dict__:
        _orig = _cls.__dict__["get_completion"]
        def _t0(self, prompt, *a, _orig=_orig, **kw):
            kw["temperature"] = 0.0
            if len(a) >= 2: a = a[:1]  # drop positional temperature
            return _orig(self, prompt, *a, **kw)
        setattr(_cls, "get_completion", _t0)


class AMem(Adapter):
    name = "amem"
    def __init__(self, run_id, workdir, **cfg):
        super().__init__(run_id, workdir, **cfg)
        self.m = AgenticMemorySystem(model_name="all-MiniLM-L6-v2", llm_backend="openai", llm_model="gpt-4o-mini",
                                     api_key=os.environ["OPENAI_API_KEY"])
    def add(self, user, assistant=ACK):
        self.m.add_note(content=f"User: {user}\nAssistant: {assistant}")
    def search(self, query, k):
        return [{"id": r["id"], "text": r["content"], "score": r.get("score")} for r in self.m.search(query, k)]
    def texts(self):
        return [n.content for n in self.m.memories.values()]
    def snapshot(self):
        notes = sorted([{"id": i, "content": n.content, "context": n.context, "keywords": list(n.keywords),
                         "tags": list(n.tags), "links": list(n.links), "retrieval_count": n.retrieval_count,
                         "last_accessed": n.last_accessed, "evolution_history": list(n.evolution_history)}
                        for i, n in self.m.memories.items()], key=lambda x: x["id"])
        g = self.m.retriever.collection.get(include=["documents", "metadatas", "embeddings"])
        idx = sorted([{"id": i, "doc": d, "meta": m, "emb": [round(float(x), 6) for x in e]}
                      for i, d, m, e in zip(g["ids"], g["documents"], g["metadatas"], g["embeddings"])], key=lambda x: x["id"])
        return {"notes": notes, "index": idx, "evo_cnt": self.m.evo_cnt}
