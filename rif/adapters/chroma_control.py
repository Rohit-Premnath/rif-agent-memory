"""CONTROL: Chroma 1.5.9, cosine top-k over raw user messages, no state change on read.
Write path stores the user message only (the assistant reply is not stored), so practice
reads leave the store untouched; restudy statements are stored as new documents."""
import uuid
import chromadb
from chromadb.utils.embedding_functions import OpenAIEmbeddingFunction
from .base import Adapter, ACK


class ChromaControl(Adapter):
    name = "chroma"
    def __init__(self, run_id, workdir, **cfg):
        super().__init__(run_id, workdir, **cfg)
        self.client = chromadb.PersistentClient(path=f"{workdir}/chroma")
        ef = OpenAIEmbeddingFunction(model_name="text-embedding-3-small", api_key_env_var="OPENAI_API_KEY")
        self.col = self.client.get_or_create_collection(f"c_{run_id}"[:60], embedding_function=ef,
                                                        metadata={"hnsw:space": "cosine"})
    def add(self, user, assistant=ACK):
        self.col.add(ids=[uuid.uuid4().hex], documents=[user])
    def search(self, query, k):
        r = self.col.query(query_texts=[query], n_results=k, include=["documents", "distances"])
        return [{"id": i, "text": d, "score": 1 - s} for i, d, s in zip(r["ids"][0], r["documents"][0], r["distances"][0])]
    def texts(self):
        return self.col.get(include=["documents"])["documents"]
    def snapshot(self):
        g = self.col.get(include=["documents", "metadatas", "embeddings"])
        return {"items": sorted([{"id": i, "text": d, "meta": m, "emb": [round(float(x), 6) for x in e]}
                                 for i, d, m, e in zip(g["ids"], g["documents"], g["metadatas"], g["embeddings"])],
                                key=lambda x: x["id"])}

    def turn(self, user, k, write_back=True):
        # Control: a read never changes the store. The practice exchange is not written back.
        return super().turn(user, k, write_back=False)
