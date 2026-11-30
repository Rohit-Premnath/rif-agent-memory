# AUDIT.md: does a read change what an agent memory stores or ranks?

Phase 0 of the RIF (retrieval-induced forgetting) pilot. Date: 2026-11-29 (UTC). Branch `pilot`.

Every claim below is backed by one of three things: a source line at a pinned commit, a doc file at a pinned
commit, or an empirical check in this repo (`scripts/audit_read_invariance.py`, outputs in
`audit/read_invariance/<system>.json`). Where something could not be checked, it says so.

## 1. Summary table

"Read" = the system's normal search call. "Write-back" = the system's normal write path run on a new exchange.
Empirical column = result of `scripts/audit_read_invariance.py` (16 turns ingested, 9 reads, then 1 read+answer+write-back
turn, then 1 contradicting write; full before/after snapshots saved).

| System (pinned) | Read changes stored state? | Read changes ranking? | Non-retrieved items decay? | Write-back merges / updates / deletes neighbours? | Empirical (this repo) |
|---|---|---|---|---|---|
| **a. Chroma 1.5.9** (control) | No | No | No | No (control never writes practice exchanges back) | 9 reads: store byte-identical; rankings identical across repeats |
| **b1. Mem0 OSS 1.0.11** (last release with the LLM ADD/UPDATE/DELETE phase) | No | No | No | **Yes**: UPDATE / DELETE of the 5 nearest existing memories per new fact | Reads: payloads identical (vectors differ by ≤1e-6 float noise). Contradiction: existing memory **overwritten** ("Parrot is called Vostreek" → "Renamed parrot to Zentrabel") |
| **b2. Mem0 OSS 2.2.1** (current, ADD-only) | No (store); appends to the SQLite message window on add only | No | No | No: ADD only. Entity-store `linked_memory_ids` grow (affects entity boost at search) | Reads: no change. Contradiction: new memory **added**, old kept |
| **c1. Mem0 Platform, decay OFF** | Not observable from client; docs say off = "bit-identical" ranking | No (per docs) | No | No (v3 ADD-only per docs) | Not yet run: needs a project-scoped API key (see §4) |
| **c2. Mem0 Platform, decay ON** | **Yes**: each returned memory gets an access timestamp (last 20 kept) | **Yes**: score × factor in [0.3, 1.5] from access history | **Yes**: idle memories are dampened over days/weeks | No (v3 ADD-only per docs) | Not yet run (see §4). Flag set and read back `true` on the Free plan |
| **d1. A-MEM** (A-mem-sys @ f303dfc) | No (`retrieval_count`, `last_accessed` exist but are never incremented) | No | No | **Yes, conditionally**: LLM "evolution" can rewrite neighbours' `tags`/`context`; re-embedded only on consolidation every 100 evolutions | Reads: no change. Write-back: new note added, no neighbour rewrite in this probe |
| **d2. LangMem 0.0.30** | No | No | No | **Yes**: store manager searches 5 related memories and the LLM may update them (updates on, deletes off by default) | Reads: no change. Contradiction: an **unrelated** neighbour was rewritten ("favourite park … Oskelmere" + "parrot is now called Zentrabel") |
| **d3. MemoryOS** (BAI-LAB @ 587ed77) | **Yes**: `N_visit`, `access_count_lfu`, `last_visit_time`, `H_segment` of matched sessions; persisted to disk | Not directly (ranking uses similarity, not heat) | Indirectly: least-accessed session is evicted when mid-term exceeds capacity (default 2000, not reached in this pilot) | **Yes**: read-raised heat ≥ 5 triggers profile / knowledge extraction from hot sessions, then resets their visits | Reads: 14 field changes in 3 sessions. Next write-back triggered long-term knowledge extraction |
| **e. AMIE "count" policy** (arXiv 2610.34977) | n/a | n/a | n/a | n/a | **Skipped**: code not public (see §3) |

MemoryBank was not attempted: MemoryOS installed (on the second attempt, see §2.6), and the brief asks for one of the two.

## 2. Per-system evidence

### 2.1 Chroma (control)
- Version: `chromadb==1.5.9` (`envs/chroma.lock.txt`). Embeddings: OpenAI `text-embedding-3-small`, cosine HNSW.
- Source: `chromadb/api/models/Collection.py:194` `query()` → `:265` `self._client._query(...)` → `chromadb/api/rust.py:553`
  `_query` → `:582` `self.bindings.query(...)`: a k-NN lookup with no write call in the Python path.
- Adapter: `rif/adapters/chroma_control.py`. Write path stores the user message only. `turn()` never writes back, so a
  practice read leaves the store unchanged by construction. Restudy statements are stored as new documents.
- Empirical: `audit/read_invariance/chroma.json`: `read_state_digest_equal: true`.

### 2.2 Mem0 OSS: version choice and changelog
- **Last release with the LLM ADD/UPDATE/DELETE update phase: `mem0ai==1.0.11`** (PyPI upload 2026-04-06; tag `v1.0.11` = `144627c4`).
  It is the last 1.x release; the next release is 2.0.0.
- **Current ADD-only release: `mem0ai==2.2.1`** (PyPI latest, uploaded 2026-09-25; tag `v2.2.1` = `94c3fe9f`).
- Changelog lines (`docs/changelog/sdk.mdx` in mem0ai/mem0 @ `cae3d8cd`, 2026-11-27):
  - line 373: `<Update label="2026-04-14" description="v2.0.0">`
  - line 378: "**Single-Pass Extraction:** Replaced 2-LLM-call pipeline with additive extraction using `ADDITIVE_EXTRACTION_PROMPT`. Memories accumulate via `linked_memory_ids`: no more UPDATE/DELETE events (#4805)"
  - line 388: "**`add()` returns ADD-only events**: No more `"UPDATE"` or `"DELETE"` events. Memories accumulate; nothing is overwritten (#4805)"
  - line 423: `<Update label="2026-04-06" description="v1.0.11">` (the preceding entry; no extraction change)
  - Also `docs/migration/oss-v2-to-v3.mdx:16` "Extraction: Single-Pass ADD-only (one LLM call, no UPDATE/DELETE)".
  - Note: the changelog dates v2.0.0 to 2026-04-14; PyPI shows 2.0.0 uploaded 2026-04-16 (2.0.0b0 on 04-13).

**1.0.11 source** (tag v1.0.11, `mem0/memory/main.py`):
- Read: `:867` `search()` → `:1063` `_search_vector_store()`: embed query, `vector_store.search`, format. No writes.
  (`capture_event("mem0.search")` sends PostHog telemetry; disabled here with `MEM0_TELEMETRY=False`.)
- Write-back: `:475` `_add_to_vector_store()`: LLM extracts facts; `:566-575` for each fact, searches the 5 nearest
  existing memories; `:591` builds the update prompt (`get_update_memory_messages`); `:641-660` applies `UPDATE`
  (`_update_memory`, `:1281`) and `DELETE` (`_delete_memory`, `:1340`) to those neighbours.

**2.2.1 source** (tag v2.2.1, `mem0/memory/main.py`):
- Read: `:1393` `search()` → `:1642` `_search_vector_store()`: semantic + BM25 + entity boost, scored by
  `mem0/utils/scoring.py:60` `score_and_rank` (no time, access or decay terms). No writes.
- Write-back: `:881` `_add_to_vector_store()`; `:928` retrieves existing memories as context for the single
  `ADDITIVE_EXTRACTION_PROMPT` call (`:944`); only ADDs. Entity linking appends memory ids to entity records
  (`:624-641`), which feeds the entity boost at search time.
- Decay is Platform-only: `_OSSProject.update(decay=True)` raises (`:467-470`, message "The decay parameter is not supported by the OSS Memory SDK.").
- Install: the recommended v3 install from `docs/migration/oss-v2-to-v3.mdx:84-94` (`mem0ai[nlp]` + `en_core_web_sm` + `fastembed`).
  Without these, 2.2.1 silently falls back to semantic-only search (we saw the warnings on a first bare install and fixed it).

### 2.3 Mem0 Platform (hosted)
- Account plan: `owner_pricing_plan: "FREE"` (from `GET /api/v1/orgs/organizations/`, `audit/platform_probe.json`).
- Free plan limits (`docs/platform/pricing.mdx:23`): "10,000 adds and 1,000 retrievals a month" for the first 30 days.
- **Fresh projects created** (2026-11-29 23:39 UTC, `scripts/platform_setup.py`, log `audit/platform_setup.json`,
  ids in `config/platform_projects.json`):
  - `rif-pilot-decay-off` = `proj_7RwlqOnNvuxdGRPfM6m0PhW02JO5QCuUfwdkW0IV`: PATCH `{"decay": false}` → 200; read back `{"decay": false}`.
  - `rif-pilot-decay-on` = `proj_i2InFMSS5QVgn4Jxjec8WcVV2fPXbCvsHXUrkbtz`: PATCH `{"decay": true}` → 200 `"Updated decay"`; read back `{"decay": true}`.
- **Does the Free plan allow decay?** The Free plan **accepts and stores** `decay: true` (PATCH 200, read-back true). Nothing in the docs gates
  decay by plan. Whether decay **changes ranking** on the Free plan is **not yet verified**: that needs searches on that project.
- Both new projects report `"version": "v1"` in the project record, the same as the default project. The decay docs say the toggle "applies to v3 search only";
  the 2.2.1 client always calls `/v3/memories/search/`. To check during the smoke test.
- What decay does (`docs/platform/features/memory-decay.mdx` @ `cae3d8cd`; public URL https://docs.mem0.ai/platform/features/memory-decay,
  not reachable from this environment, see §5):
  - line 8: "every time a memory is returned in a search it gets a small reinforcement, and memories that haven't been touched in a while have their ranking score gently dampened."
  - line 25: per-memory access history becomes a scaling factor in 0.3× to 1.5×.
  - lines 39-44: pool widened to `top_k × 3` (floor 50), score × factor, sorted, clamped, truncated; then "Records a fire-and-forget reinforcement against each returned memory: its access history grows by one, capped at the most recent 20 touches."
  - lines 29-33: "Just accessed ≈1.5×", "Touched today 1.2–1.4×", "Idle for a few days 0.6–1.0×".
  - Changelog `docs/changelog/platform.mdx:21` (2026-05-04) introduces Memory Decay; v3 extraction is ADD-only (`docs/migration/platform-v2-to-v3.mdx:18-19`).
  - Consequence for this design: **every** returned memory is reinforced, not only the target. Within a 2-hour session all memories sit in the "today" band.
- Extraction on the Platform runs on Mem0's hosted model, not gpt-4o-mini (we cannot pin it; recorded as a deviation).

### 2.4 A-MEM
- Package `agentic_memory` from `WujiangXu/A-mem-sys@f303dfc71e07bdc787f4bc135d4cea328ae30e99` (MIT). (`agiresearch/A-mem@ceffb86` is the paper-reproduction repo.)
- `agentic_memory/memory_system.py`:
  - `:41-80` `MemoryNote` has `retrieval_count` and `last_accessed`; the only assignments are in the constructor (`:77`, `:80`). Nothing increments them.
  - Read: `:462` `search()` → `retriever.search` (Chroma, MiniLM). No writes.
  - Write-back: `:237` `add_note()` → `:625` `process_memory()` → `find_related_memories(k=5)` (`:314`) → LLM decides `should_evolve`;
    `:719` `update_neighbor` overwrites neighbours' `tags` and `context` in `self.memories`.
  - Ranking impact of neighbour rewrites is delayed: the index embeds content + context + keywords + tags (`retrievers.py:39-55`),
    but neighbours are re-embedded only in `consolidate_memories()` (`:292`), called when `evo_cnt % evo_threshold == 0` (`:286-289`, default 100).
- Adapter change: the OpenAI controller's default temperature (1.0) is forced to 0.

### 2.5 LangMem
- `langmem==0.0.30`, `langgraph==1.2.24`, `langgraph-checkpoint==4.3.2` (InMemoryStore).
- Read: `langmem/knowledge/tools.py:362` `create_search_memory_tool` → `store.search` (`:445`, `:465`) →
  `langgraph/store/memory/__init__.py:311` `_batch_search`: cosine sort, no writes. `refresh_ttl` (`langgraph/store/base/__init__.py:194`) only matters with a TTL config; none is set.
- Write-back: `langmem/knowledge/extraction.py:1666` `create_memory_store_manager` (defaults `enable_inserts=True`, `enable_deletes=False`, `query_limit=5`;
  updates on via `create_memory_manager`, `:543`): searches related memories (`:1024-1036`), then applies puts and deletes (`:1133-1134`).
- Empirical extras: during ingest the manager merged two facts into one memory ("parrot … Vostreek. goldfish … Pemmaloo"), and a later
  recall exchange added a duplicate "parrot is named Vostreek" memory. Both matter for top-k crowding.
- Adapter change: `OpenAIEmbeddings(check_embedding_ctx_length=False)`: the default length pre-check downloads a tiktoken file from
  `openaipublic.blob.core.windows.net`, which the proxy blocks. The check never triggers on chat-turn-sized inputs. Listed as a deviation (§5).

### 2.6 MemoryOS (MemoryBank not attempted)
- Install attempt 1: `memoryos-pro==0.1.0` (PyPI) failed. It pins `faiss-gpu>=1.7.0` and `numpy==1.24.*`, and no faiss-gpu wheel exists for cp311.
- Install attempt 2 (succeeded): source `BAI-LAB/MemoryOS@587ed7755c7aed179965792830ff1b5ad9a6fa92` (`memoryos-pypi/`, Apache-2.0) on `sys.path`, with
  `faiss-cpu==1.9.0`, `numpy==1.26.4`, `sentence-transformers==5.0.0` (`envs/memoryos.in`). Fetched by `scripts/fetch_vendor.sh`.
- `memoryos-pypi/mid_term.py`:
  - Read: `:281` `search_sessions()`; for each matched session `:345-350` `N_visit += 1`, `last_visit_time = now`, `access_count_lfu += 1`,
    recompute `H_segment`; `:360` `self.save()` persists. Results are sorted by relevance, not heat (`:362`).
  - Heat: `:26-36` `H = α·N_visit + β·L_interaction + γ·R_recency` (α = β = γ = 1).
  - LFU eviction: `:71-84` removes the least-accessed session when the mid-term store exceeds capacity (default 2000; not reached here).
- `memoryos.py:126-217`: when the hottest session's heat ≥ 5.0 (`:26`), the LLM extracts profile and knowledge from it into long-term memory and resets its visits (`:211`).
  So reads decide what gets promoted to long-term knowledge, which is itself retrievable.
- Adapter changes: chat temperature forced to 0 (default 0.7); `retrieval_queue_capacity` set to the requested k.

### 2.7 AMIE "count" policy (arXiv 2610.34977)
- Paper found: "Adaptive Memory Index Evolution for Agents", Hu, Su, Sun, Ma, Tan, Zhao, submitted 2026-10-26, licence of the paper CC BY 4.0.
- The count policy is the all-ones mask: every native feedback entry gets its access counter incremented, and accumulated counts then
  suppress frequently retrieved competitors in later retrievals (paper §3.1, App. A.5). That is a RIF-like mechanism by design.
- The HTML full text links `https://github.com/HuieL/AMIE`. Anonymous `git ls-remote` returns an authentication prompt, which GitHub returns for
  missing or private repositories (public repos clone fine from this environment). **Code is not public, so it is skipped** as the brief says. No code licence can be recorded.
  If you have access to that repository, attach it and I will audit it.

### 2.8 MemProbe (arXiv 2609.30558)
- Paper found: "Probing Stability-Plasticity Tradeoffs in Agent Memory through Cognitive Experimental Paradigms", Ding and Wu, 2026-09-24, EMNLP 2026.
- Harness: `jq-ding/MemProbe@9068d8d9a2a47268fe6f7601b99a56a283c37be5`. **Code licence MIT** (`LICENSE`); **data licence CC BY-NC 4.0** (`DATA_LICENSE`).
- Its adapters (`src/eval/run_eval.py:52-260`) are hard-wired to Gemini, and its Mem0 and LangMem adapters read with `get_all` (the whole store), not a
  ranked search, so they cannot measure top-k membership. **Reused: the adapter interface** (reset / ingest / retrieve, credited in
  `rif/adapters/base.py`). **Not reused: the adapter bodies and its data.** We write one adapter per system with `add`, `search(k)`, `turn`
  (read → answer → write-back) and `snapshot`.

## 3. Pinned versions

| System | Version / commit | Env |
|---|---|---|
| Chroma | chromadb 1.5.9 | `envs/chroma.lock.txt` |
| Mem0 OSS (old) | mem0ai 1.0.11 (tag v1.0.11 = 144627c4), qdrant-client local | `envs/mem0v1.lock.txt` |
| Mem0 OSS (current) | mem0ai[nlp] 2.2.1 (tag v2.2.1 = 94c3fe9f), fastembed 0.9.1, spaCy 3.8.18 + en_core_web_sm 3.8.0 | `envs/mem0v2.lock.txt` |
| Mem0 Platform | client mem0ai 2.2.1; server-side version not observable | `envs/mem0v2.lock.txt` |
| A-MEM | A-mem-sys @ f303dfc71e07bdc787f4bc135d4cea328ae30e99 | `envs/amem.lock.txt` |
| LangMem | langmem 0.0.30, langgraph 1.2.24, langgraph-checkpoint 4.3.2 | `envs/langmem.lock.txt` |
| MemoryOS | BAI-LAB/MemoryOS @ 587ed7755c7aed179965792830ff1b5ad9a6fa92 | `envs/memoryos.lock.txt` + `scripts/fetch_vendor.sh` |
| OpenAI SDK | openai 2.37.0 in every env | all |

All envs are Python 3.11 venvs built by uv 0.11.32 from the `.lock.txt` files (`uv pip compile` output).

## 4. Blockers and what I need from you

1. **Mem0 Platform API keys for the two new projects.** Platform keys are scoped to one project (`docs/platform/features/user-profiles.mdx:327`), and the v3
   memory endpoints take no `project_id` (checked in `docs/openapi.json`). The current `MEM0_API_KEY` belongs to `default-project`. Please create one key in each of
   `rif-pilot-decay-off` and `rif-pilot-decay-on` (app.mem0.ai → project → API keys) and add them to the environment as `MEM0_API_KEY_DECAY_OFF` and `MEM0_API_KEY_DECAY_ON`.
2. **Platform search budget.** The full design does not fit under the 900-search stop with 10 personas. See PREREG.md §7.

## 5. Environment notes and adapter deviations from system defaults

- Hosts blocked by the proxy: `docs.mem0.ai` (used the docs source in the mem0 repo instead), `openaipublic.blob.core.windows.net`
  (tiktoken files; avoided with a LangMem config flag, see §2.5), `openai.com/api/pricing` (prices in `rif/apilog.py` are typed in and need a human check).
  GitHub web/API for repos other than this one returns 403, but `git clone` of public repos works.
- All LLM calls we control: gpt-4o-mini, temperature 0. Systems with a different default were overridden: Mem0 2.2.1 (default gpt-5-mini), A-MEM (temperature 1.0), MemoryOS (temperature 0.7).
- Top-k: one k for every system (see PREREG.md), which differs from OSS defaults (Mem0 1.0.11 limit 100, 2.2.1 top_k 20, MemoryOS queue 7). Platform v3 default is 10 (`docs/openapi.json`).
- Mem0 telemetry disabled (`MEM0_TELEMETRY=False`).
- Audit API spend: 725 OpenAI calls, $0.074 (ledger `audit/audit_api_calls.jsonl`). Mem0 Platform search calls so far: **0** (only project management endpoints were called).

## Addendum (2026-11-30, during the pilot): Mem0 Platform Free-plan retrieval quota counts `get_all`
At 07:3x UTC the Platform refused `POST /v3/memories/?page_size=1000` (`get_all`) with HTTP 429:
"Monthly retrieval limit reached (1000 of 1000)", quota reset 2026-12-29. The API ledger at that point held 624 successful
`/v3/memories/search/` calls and 377 successful `POST /v3/memories/` (`get_all`) calls: 624 + 377 = 1,001. So the Free-plan
"retrieval" quota counts list calls as well as searches. `GET /v1/event/<id>/` (15,960 calls), adds and pings did not reach it.
The pilot's 900-search stop rule counted searches only, so it did not prevent this. Platform runs were stopped at the refusal.
