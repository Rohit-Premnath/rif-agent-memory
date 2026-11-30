# rif-agent-memory

Pilot study: does retrieval-induced forgetting (RIF) show up in agent long-term memory systems?

- `AUDIT.md`: Phase 0 audit of which systems change stored state or ranking on a read.
- `PREREG.md`: pre-registered protocol, predictions and analysis (committed before any pilot run).
- `envs/*.in|*.lock.txt`: pinned Python 3.11 environments (one venv per system: `uv venv .venvs/<env> --python 3.11 && VIRTUAL_ENV=.venvs/<env> uv pip install -r envs/<env>.lock.txt`).
- `scripts/fetch_vendor.sh`: MemoryOS source at its pinned commit.
- `rif/`: adapters (one per system) and the API-call ledger.
- `audit/`: Phase-0 evidence (read-invariance snapshots, Platform project setup log).

API keys are read from the environment (`OPENAI_API_KEY`, `MEM0_API_KEY`, `MEM0_API_KEY_DECAY_OFF`, `MEM0_API_KEY_DECAY_ON`) and are never written to disk.

## Pilot 2 (branch `pilot2`): Mem0 Platform Memory Decay, ON vs OFF
- `PREREG2.md`: protocol, prediction and analysis, committed before any pilot-2 run.
- `scripts/p2_setup.py` (projects), `scripts/make_stimuli_p2.py` → `stimuli/pilot2.json`, `scripts/run_p2.py` (runner), `analysis/analyze_p2.py`.
- Keys: `MEM0_API_KEY` (org management), `MEM0_API_KEY_P2_ON`, `MEM0_API_KEY_P2_OFF`.
