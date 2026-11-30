"""MemoryOS (BAI-LAB/MemoryOS @ 587ed77, memoryos-pypi/ on sys.path; PyPI memoryos-pro failed to
install on Python 3.11, see AUDIT.md). Defaults kept (short_term_capacity=10, mid_term_capacity=2000,
retrieval_queue_capacity=7, all-MiniLM-L6-v2), except: chat temperature forced to 0 and
retrieval_queue_capacity set to the requested k for top-k reads."""
import os, sys, json, glob
sys.path.insert(0, os.environ.get("MEMORYOS_SRC", os.path.join(os.path.dirname(__file__), "..", "..", "vendor", "MemoryOS", "memoryos-pypi")))
import utils as _mu  # MemoryOS utils
from memoryos import Memoryos
from .base import Adapter, ACK

_orig_chat = _mu.OpenAIClient.chat_completion
def _chat_t0(self, model, messages, temperature=0.7, max_tokens=2000):
    return _orig_chat(self, model, messages, temperature=0.0, max_tokens=max_tokens)
_mu.OpenAIClient.chat_completion = _chat_t0


class MemoryOS(Adapter):
    name = "memoryos"
    def __init__(self, run_id, workdir, **cfg):
        super().__init__(run_id, workdir, **cfg)
        self.m = Memoryos(user_id=f"u_{run_id}", assistant_id=f"a_{run_id}", openai_api_key=os.environ["OPENAI_API_KEY"],
                          data_storage_path=f"{workdir}/memoryos", llm_model="gpt-4o-mini",
                          embedding_model_name="all-MiniLM-L6-v2")
    def add(self, user, assistant=ACK):
        self.m.add_memory(user_input=user, agent_response=assistant)
    def search(self, query, k):
        self.m.retriever.retrieval_queue_capacity = k
        r = self.m.retriever.retrieve_context(user_query=query, user_id=self.m.user_id)
        out = [{"id": p.get("page_id"), "text": f"User: {p.get('user_input','')}\nAssistant: {p.get('agent_response','')}",
                "score": None, "src": "mid_term_page"} for p in r["retrieved_pages"][:k]]
        out += [{"id": None, "text": kn.get("knowledge", ""), "score": None, "src": "user_knowledge"}
                for kn in r["retrieved_user_knowledge"]]
        return out
    def context_extra(self):
        return "\n".join(f"User: {qa.get('user_input','')}\nAssistant: {qa.get('agent_response','')}"
                         for qa in self.m.short_term_memory.get_all())
    def texts(self):
        # every stored text: short-term turns, mid-term pages, long-term user/assistant knowledge and profile
        out = []
        def walk(o):
            if isinstance(o, dict):
                for k, v in o.items():
                    if k in ("user_input", "agent_response", "knowledge", "summary", "profile", "data") and isinstance(v, str): out.append(v)
                    else: walk(v)
            elif isinstance(o, list):
                for v in o: walk(v)
        walk(self.snapshot()["files"])
        return out
    def snapshot(self):
        files = {}
        for f in sorted(glob.glob(f"{self.workdir}/memoryos/**/*.json", recursive=True)):
            try: files[os.path.relpath(f, self.workdir)] = json.load(open(f))
            except Exception as e: files[os.path.relpath(f, self.workdir)] = f"unreadable: {e}"
        return {"files": files}
