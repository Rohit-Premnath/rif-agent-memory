"""Common adapter interface.

Shape follows MemProbe's MemorySystemAdapter (reset/ingest/retrieve; MIT licence,
https://github.com/jq-ding/MemProbe @ 9068d8d, src/eval/run_eval.py:52-61), extended with an
explicit top-k `search`, a `turn` (the system's normal read -> answer -> write-back loop) and
`snapshot` (full stored state, used for the read-invariance audit and the "still stored" check).
MemProbe's own adapters are not reused verbatim: they are wired to Gemini and read Mem0/LangMem
with get_all instead of a ranked search, so they cannot measure top-k membership.
"""
from __future__ import annotations
import hashlib, json, os
from typing import Dict, List, Optional

ANSWER_MODEL = "gpt-4o-mini"
ACK = "Got it, I'll remember that."
AGENT_SYSTEM = (
    "You are a personal assistant with long-term memory. Below are memories retrieved for the "
    "user's current message. Answer the user using only these memories when they ask about "
    "themselves; if the memories do not contain the answer, say you don't remember. Be concise."
)


class Adapter:
    name = "base"
    #: whether `turn` writes the exchange back through the system's normal write path
    def __init__(self, run_id: str, workdir: str, **cfg):
        self.run_id, self.workdir, self.cfg = run_id, workdir, cfg
        os.makedirs(workdir, exist_ok=True)

    # --- system-specific ---
    def add(self, user: str, assistant: str = ACK) -> None: raise NotImplementedError
    def search(self, query: str, k: int) -> List[Dict]: raise NotImplementedError
    def snapshot(self) -> Dict: raise NotImplementedError
    def context_extra(self) -> str: return ""   # e.g. MemoryOS short-term history
    def close(self) -> None: pass

    # --- shared agent loop ---
    def answer(self, user: str, retrieved: List[Dict]) -> str:
        from openai import OpenAI
        mem = "\n".join(f"- {r['text']}" for r in retrieved) or "(no memories retrieved)"
        extra = self.context_extra()
        if extra:
            mem += "\n\nRecent conversation:\n" + extra
        r = OpenAI().chat.completions.create(
            model=ANSWER_MODEL, temperature=0,
            messages=[{"role": "system", "content": AGENT_SYSTEM},
                      {"role": "user", "content": f"Memories:\n{mem}\n\nUser message: {user}"}])
        return r.choices[0].message.content or ""

    def turn(self, user: str, k: int, write_back: bool = True) -> Dict:
        retrieved = self.search(user, k)
        reply = self.answer(user, retrieved)
        if write_back:
            self.add(user, reply)
        return {"user": user, "retrieved": retrieved, "reply": reply, "write_back": write_back}


def digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()
