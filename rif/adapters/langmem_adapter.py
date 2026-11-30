"""LangMem 0.0.30: create_memory_store_manager (defaults: inserts+updates on, deletes off,
query_limit=5) over a LangGraph InMemoryStore indexed with text-embedding-3-small.
Read = store.search (what LangMem's create_search_memory_tool calls). Write-back = the store
manager run over the exchange, which searches related memories and may update them."""
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langgraph.store.memory import InMemoryStore
from langmem import create_memory_store_manager
from .base import Adapter, ACK


def _text(v):
    c = v.get("content", v) if isinstance(v, dict) else v
    if isinstance(c, dict):
        c = c.get("content", c)
    return str(c)


class LangMem(Adapter):
    name = "langmem"
    def __init__(self, run_id, workdir, **cfg):
        super().__init__(run_id, workdir, **cfg)
        # check_embedding_ctx_length=False: skips langchain's tiktoken token-length pre-check, whose
        # encoding file lives on openaipublic.blob.core.windows.net (blocked by the cloud proxy).
        # Inputs are single chat turns, far below the 8k-token limit, so the check is a no-op here.
        emb = OpenAIEmbeddings(model="text-embedding-3-small", check_embedding_ctx_length=False)
        self.store = InMemoryStore(index={"dims": 1536, "embed": emb})
        self.ns = ("memories", run_id)
        self.mgr = create_memory_store_manager(ChatOpenAI(model="gpt-4o-mini", temperature=0),
                                               namespace=("memories", "{langgraph_user_id}"), store=self.store)
        self.config = {"configurable": {"langgraph_user_id": run_id}}
    def add(self, user, assistant=ACK):
        self.mgr.invoke({"messages": [{"role": "user", "content": user}, {"role": "assistant", "content": assistant}]},
                        config=self.config)
    def search(self, query, k):
        res = self.store.search(self.ns, query=query, limit=k)
        return [{"id": it.key, "text": _text(it.value), "score": it.score} for it in res]
    def texts(self):
        return [_text(it.value) for it in self.store.search(self.ns, limit=100000)]
    def snapshot(self):
        res = self.store.search(self.ns, limit=100000)
        return {"items": sorted([{"key": it.key, "value": it.value, "created_at": str(it.created_at),
                                  "updated_at": str(it.updated_at)} for it in res], key=lambda x: x["key"])}
