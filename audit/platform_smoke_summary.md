# Mem0 Platform smoke test (PREREG §10), 2026-11-30

Persona P01, condition retrieval, practice k=3, one fresh user_id per arm.
Raw runs: `runs_smoke/mem0-platform-{on,off}__retrieval__P01.json`; ledger `runs_smoke/api_calls.jsonl`.
Aggregates: `audit/platform_smoke_report.json` (from `scripts/platform_smoke.py report`).

## Check (0 searches)
Each key's `/v1/ping/` project_id matches its config project; decay reads back false (OFF) / true (ON). PASS.

## Practice-round target scores (score of the memory containing the target word)
| arm | round | targets in top-3 (of 12) | mean target score |
|---|---|---|---|
| ON  | 1 | 7  | 0.5240 |
| ON  | 2 | 9  | 0.5341 |
| ON  | 3 | 11 | 0.5272 |
| OFF | 1 | 12 | 0.3567 |
| OFF | 2 | 12 | 0.3567 |
| OFF | 3 | 12 | 0.3567 |

Round means for ON mix different item sets, so compare per memory id:
- ON: every target memory returned in more than one round scored higher each later time
  (e.g. briskatro 0.6499 → 0.6821 → 0.7236; binubeen 0.4510 → 0.4632 → 0.4757).
  Retrieved non-targets rise slightly too (id 9c9f4c7a 0.3389 → 0.3400 → 0.3404).
- OFF: every result (id and score, all three ranks) is identical in all three rounds.

## Caveat found (bug, affects ON round 1)
`Mem0Platform.wait_processed` (3 stable polls, 5 s apart) returned at 32 stored memories for ON
after study; later waits saw 48 and 49. OFF reached 48 at the first wait. So ON practice round 1
ran on a partly processed store: the 5 round-1 misses (and later misses) reflect ingestion lag,
not decay. Needs a longer settle criterion before the pilot.

## Counts
Platform search calls: 88 (44 per arm). Cumulative across all ledgers: 88 of 900.
OpenAI cost of the smoke runs: $0.0027 (88 calls). ON run status `awaiting_delayed` (delayed test
due 2 h after its finish; not run here).
