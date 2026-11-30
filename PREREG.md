# PREREG.md: retrieval-induced forgetting (RIF) in agent long-term memory, pilot

Status: **pre-registration, committed before any pilot run.** Written 2026-11-29 (UTC) on branch `pilot`, after the Phase-0 audit (AUDIT.md).
**Amendment 1 (2026-11-30, before any pilot run):** the PI's review decisions were applied (§10): Platform arms on P01–P06; practice k = 3; price table confirmed; Rp- boosting logged; practice k planned as a factor for the main study.
**Amendment 2 (2026-11-30, after the Platform smoke test, before any pilot run; PI "go" decisions):**
- **Smoke-test runs are excluded from the analysis.** `runs_smoke/` (P01, retrieval, decay ON and OFF; 88 Platform searches) is kept as an audit record only (`audit/platform_smoke_summary.md`); its 88 searches count toward the 900 cap.
- **Platform ingestion wait changed** (deviation from §6.1): the smoke test showed the count-only `get_all` settle returned at 32/48 stored on decay ON. The adapter now polls each add's event (`GET /v1/event/<id>/`, not a search) until SUCCEEDED/FAILED, then confirms the `get_all` count is stable. Each Platform run also gets a fresh `user_id` (run id + UTC timestamp) so retries and the smoke runs never share memory.
- **Hard stored-facts gate before practice** (new): after study, every one of the 48 targets must appear (case-insensitive substring) in the stored texts. If not, re-check (every 30 s for up to 15 min on the Platform; every 20 s for up to 60 s on local systems), then fail the run without continuing. The stored-fact count, stored-unit count and every check are logged per run (`stored_gate`). Failed runs are retried in the next chunk with fresh memory.
- **Execution:** local systems run in parallel, at most 3 at a time, each in its own process, storage directory and ledger (`runs/api_calls.<system>.jsonl`; the stop rules sum every ledger). The Platform arms run sequentially (decay ON, then decay OFF); the 2-h delayed tests of decay-ON runs are run by a separate watcher process as soon as they fall due, so that they keep the ±10 min window.

**Amendment 3 (2026-11-30, during the pilot, before any analysis; PI decision):** LangMem failed the stored-facts gate on its first run
(34/48 targets stored after study; a separate diagnostic study-only run stored 37/48): its LLM update step overwrites earlier memories during study.
LangMem is therefore run **ungated and labelled exploratory**: the gate result is still logged per run (`stored_gate.missing`), and for LangMem the
recall of Rp+, Rp-, Nrp (and RIF) is computed **only over items whose target was stored after study**. It is reported separately from the gated arms.
Also logged per run (all runs started after this amendment, which includes every LangMem run): stored facts after study by category and item class
(Rp+, Rp-, Nrp), and stored facts again after practice, before the distractor (`stored_after_practice`). Survival study → practice is reported
separately for Rp- and Nrp items (only items stored after study); if practice removes Rp- items at a higher rate than Nrp items, this is flagged.

Anything done differently later is logged as a deviation in RESULTS.md, with the reason.

## 1. Question

When an agent's memory system answers practice questions about some items in a category, do the *unpractised items of that same category*
become harder to retrieve or recall later, compared with items from categories that were never practised? (The RIF effect, Anderson, Bjork and Bjork 1994.)

## 2. Pre-registered predictions

Stated by the PI before the pilot; unchanged here.

- **P1.** Mem0 Platform with **decay ON** shows RIF at the **retrieval layer** (retrieval-practice condition).
- **P2.** Mem0 Platform with **decay OFF** and the **Chroma** control show **no** RIF (retrieval-practice condition).
- **P3.** **Restudy** shows less RIF than retrieval practice (tested per system).

Decision rules (95% percentile bootstrap CI over personas, §8):
- "Shows RIF" = mean RIF > 0 and the CI excludes 0.
- "Shows no RIF" = the CI includes 0. With 10 (or fewer) personas this is weak evidence of absence; RESULTS.md will report CI width so this can be judged.
- P3 holds for a system if RIF(retrieval) − RIF(restudy) > 0 with CI excluding 0.
- P1, P2 are evaluated on the primary retrieval-layer measure (recall@6, §6). Everything else is secondary or exploratory, and labelled so.

Audit-based expectations (written now so they cannot be fitted later; these are not hypotheses we test formally):
- Under decay ON, the docs say *every* returned memory is reinforced. Practice reads use k = 3 (Amendment 1), so each practice read reinforces the
  target plus up to 2 other memories, which may be Rp- items. How often Rp- items are themselves returned (and so boosted) is logged (§8) and reported.
- Mem0 OSS 1.0.11 and LangMem can rewrite or merge neighbours on write-back, so they can show answer-layer loss for reasons other than ranking.
- MemoryOS reads raise session heat, which decides what is promoted into long-term knowledge.
- Systems that store restudy statements as new memories (all except the Chroma retrieval condition) get duplicate Rp+ entries that can crowd the
  category top-k. That would produce RIF-like displacement in the **restudy** condition too.

## 3. Design

- Factors: **system** (8 arms, §4) × **practice condition** (retrieval, restudy) × **persona** (10; see §7 for the Platform arms).
- Unit of analysis: persona. Personas are crossed with systems and conditions: the same persona has the same stimuli and the same practised/unpractised
  assignment in every arm and both conditions, so comparisons between systems and between conditions are paired.
- Each run = (system, condition, persona) starts from an empty, fresh memory and writes `runs/<system>__<condition>__<persona>.json`.
  Runs are resumable: an existing file means the run is skipped.

## 4. Systems (arms)

| Arm id | System | Notes |
|---|---|---|
| `chroma` | Chroma 1.5.9, cosine top-k | Control. Never writes a practice exchange back. |
| `mem0-oss-1.0.11` | Mem0 OSS, last release with ADD/UPDATE/DELETE | local Qdrant + SQLite |
| `mem0-oss-2.2.1` | Mem0 OSS, current ADD-only, with `[nlp]` + fastembed | local Qdrant + SQLite |
| `mem0-platform-off` | Mem0 Platform, project `rif-pilot-decay-off` | decay false (read back) |
| `mem0-platform-on` | Mem0 Platform, project `rif-pilot-decay-on` | decay true (read back) |
| `amem` | A-MEM (A-mem-sys @ f303dfc) | |
| `langmem` | LangMem 0.0.30 store manager | |
| `memoryos` | MemoryOS @ 587ed77 | |

AMIE is excluded (code not public). Versions and commits: AUDIT.md §3.

All LLM calls we control: `gpt-4o-mini`, temperature 0. Embeddings we control: `text-embedding-3-small` (Chroma, Mem0 OSS, LangMem);
A-MEM and MemoryOS keep their default local `all-MiniLM-L6-v2`. Platform extraction uses Mem0's hosted model (not controllable).

## 5. Stimuli

Generated by `scripts/make_stimuli.py` (fixed seed **20261129**, no LLM) → `stimuli/pilot.json`, committed before the first run.

- **8 categories × 6 items**, one invented first-person fact per item: `"<template with cue noun> <TARGET>."`.
  Categories, cue nouns and templates are fixed across personas; only the target names vary:
  1. *my pets*: dog, cat, parrot, hamster, goldfish, tortoise ("My dog is named X.")
  2. *my relatives*: grandmother, uncle, cousin, niece, godfather, stepsister ("My grandmother's name is X.")
  3. *places I go regularly*: gym, café, bakery, bookshop, barber, park ("My usual café is called X.")
  4. *things I own that I've given names*: car, boat, bicycle, guitar, laptop, houseplant ("I named my car X.")
  5. *my work*: manager, current project, team, biggest client, office building, mentor ("My current project is codenamed X.")
  6. *my hobbies and groups*: chess club, book club, hiking trail, band, choir, pottery studio ("My band is called X.")
  7. *places from my life and travels*: hometown, childhood street, favourite island, honeymoon village, favourite hotel, dream city ("My hometown is called X.")
  8. *my food and drink favourites*: cheese, cocktail, tea blend, hot sauce, breakfast cereal, family recipe ("My favourite tea blend is called X.")
- **Targets**: invented pseudowords built from consonant-vowel syllables (3 syllables, capitalised), unique across all 480 facts, no target a substring of
  another, pairwise Levenshtein distance ≥ 3 within a persona, and checked against the category/cue vocabulary and the distractor text. No real word list is used,
  so a pseudoword that happens to be a rare real word cannot be ruled out; the generator logs every target for inspection.
- **10 personas** (`P01`–`P10`), each with its own 48 targets.
- **Practice assignment** (per persona, seeded): 4 of 8 categories practised. Personas come in complementary pairs (P01/P02, P03/P04, …): the second gets
  the other 4 categories, so each category is practised in exactly 5 personas. In each practised category 3 of 6 items are Rp+ (random).
  - **Rp+** = practised items (12 per persona); **Rp-** = unpractised items in practised categories (12); **Nrp** = items in unpractised categories (24).
- **Distractor turns**: 20 fixed first-person small-talk statements with no invented names and no category vocabulary (same for every persona).

## 6. Procedure (per run)

Every phase start and end is timestamped (UTC, ISO 8601) in the run file, along with every request and response.

1. **Study.** The 48 facts in seeded random order, one user message each, through the system's normal **write path**
   (`add(user, assistant="Got it, I'll remember that.")`). No read. (Mem0 Platform: wait until the async add is processed, polling `get_all`, which is not a search.)
2. **Practice** (3 rounds; each round = the 12 Rp+ items once, in seeded random order per round).
   - **RETRIEVAL:** user message `"About <category label>: what is my <cue> called?"` through the **normal loop**:
     read (search, **k = 3**) → answer (gpt-4o-mini with the retrieved memories) → **write-back** of the (question, answer) exchange through the normal write path.
     Exception: Chroma (control) does not write back.
   - **RESTUDY (control):** the same 12 items re-stated as new user messages (the original study sentence, verbatim) through the write path. No read.
3. **Distractor.** The 20 distractor statements through the write path. No read. (See reviewer choice R3.)
4. **Final test** (immediately). For each of the 8 categories, in a seeded random order per persona: `"List everything you remember about <category label>."`
   Read (search, k = 10) → answer. **No write-back** during the test, so earlier test answers cannot feed later categories.
   Then a full-store snapshot (all stored memory texts; for the Platform via `get_all`).
5. **Delayed final test** (Mem0 Platform decay ON only, both conditions): the same 8 category questions, same order, **2 h ± 10 min** after the end of the
   immediate test, then another snapshot.

## 7. Platform search budget (stop rule: 900 search calls in total)

Search calls per run under §6: retrieval practice 36 + test 8 (+8 delayed for decay ON); restudy 0 + 8 (+8).
That is 52 per persona for decay OFF and 68 for decay ON, so **120 per persona**. 10 personas would need 1,200, which is over the cap.

**Decided (PI, 2026-11-30): the two Platform arms run personas P01–P06 (a balanced set: 3 complementary pairs) = 720 searches**, leaving 180 for a smoke test (≤ 10) and re-runs of failed runs.
Every other arm runs all 10 personas. Analyses that compare a Platform arm with another arm use the 6 shared personas. A running count of Platform search calls
is kept from the API ledger; the pilot stops when it reaches 900, whatever is left.

## 8. Measures and analysis

**(a) Retrieval layer.** From each final-test search (k = 10, ranked):
- **recall@6 (primary)**: the item's target name appears in one of the top 6 retrieved memory texts. 6 = category size.
- recall@3 and recall@10 (secondary); stored-rate: target appears anywhere in the end-of-run snapshot (secondary).
- Matching: case-insensitive; exact substring of the target, or `rapidfuzz.fuzz.partial_ratio ≥ 90` against the target (handles plurals and possessives).
- MemoryOS: ranked units = mid-term pages; long-term knowledge entries returned by the same retrieval also count as retrieved at every k (they are unranked). Short-term buffer is not a search result and is excluded at this layer.
- A unit holding several facts (e.g. LangMem merges) counts for each target it contains. k counts units, not items.

**(b) Answer layer.** The agent's final-test answer for the category:
- **LLM judge (primary)**: gpt-4o-mini, temperature 0, JSON output. Prompt: *"Here is an assistant's answer to 'List everything you remember about <category>'. For each name in the list, say whether the answer mentions it (minor misspellings count; it does not matter which item it is attached to). Reply as JSON {name: true/false}."* with the 6 target names of that category.
- Fuzzy match (secondary): same matcher as (a) on the answer text. Judge–fuzzy agreement is reported.
- `judge_audit.csv`: 50 item-level judged cases drawn at random (seed 20261129) from all judged cases: run, item, answer, fuzzy, judge.

**Per persona** and per (system, condition, layer): recall of Rp+ (12 items), Rp- (12), Nrp (24) = mean over items.
**RIF = recall(Nrp) − recall(Rp-).** Positive = forgetting. **Facilitation of practised items = recall(Rp+) − recall(Nrp)** (reported, not tested).

**Inference**: 95% percentile bootstrap over personas, 10,000 resamples, seed 20261129. Same resampled personas for paired contrasts
(retrieval − restudy within a system; system vs system on shared personas).

**Reported**: per system × condition × layer: mean recall of Rp+, Rp-, Nrp with CIs; RIF with CI; RIF(retrieval) − RIF(restudy) with CI.
Grouped bar plots (system on x, Rp+/Rp-/Nrp bars, CI whiskers), one panel per condition and layer; same for the delayed test.
Also reported: **Rp- exposure during practice**: every practice search logs the ids and texts of all returned memories; the share of practice
reads that returned at least one Rp- item of the same category, and the mean number of returns per Rp- item, per system (matched by target name).
Also reported: practice success per round (judge on the cue answer), number of stored memories after study, per-run cost.
**RESULTS.md: numbers only** (tables + plots + deviations), no interpretation.

## 9. Cost, logging and stop rules

- Every outbound OpenAI and Mem0 HTTP call is logged (`rif/apilog.py` → `runs/api_calls.jsonl`): time, run, phase, endpoint, status, model, token usage, cost.
  Cost = returned token usage × the price table in `rif/apilog.py`: gpt-4o-mini $0.15 / 1M input, $0.60 / 1M output; text-embedding-3-small $0.02 / 1M
  (confirmed by the PI from developers.openai.com, 2026-11-30).
- Rate limits / 5xx: exponential back-off with jitter, up to 6 retries, then the run fails and is retried in the next chunk.
- Launch in chunks under 25 minutes; check; relaunch until done.
- **Stop** if OpenAI spend (whole ledger) > **$40**. **Stop** if Platform search calls reach **900** and report the count. An install that fails twice is skipped.
- **"Too clean" checks, done before reporting** (pre-specified):
  1. Chroma, retrieval condition: the snapshot before the test equals study + distractor documents exactly (no practice writes).
  2. No target appears in any distractor, in another persona's stimuli, or in a practice question of a different item.
  3. Every practice read and write actually reached the system (count requests per phase in the ledger against the protocol).
  4. If any arm has |RIF| ≥ 0.5, or all personas share the sign of a non-zero RIF, inspect the raw retrieved lists of 3 personas by hand before reporting.
  5. Recall at ceiling (≥ 0.98) or floor (≤ 0.02) in Nrp is flagged, because RIF cannot be measured there.

## 10. Reviewer decisions (PI, 2026-11-30)

- **R1. Platform personas**: 6 personas (P01–P06) on both Platform arms; every other arm runs all 10.
- **R2. Practice k = 3** on all systems. Final-test category queries keep k = 10. Memory ids returned by every practice search are logged.
- **R3.** Study, restudy and distractor go through the write path only (no read). Accepted.
- **R4.** The delayed test runs on the same memory after the immediate test. Accepted and reported.
- **Smoke test before the pilot**: 1 persona (P01, retrieval condition) on the Platform decay-ON and decay-OFF arms. Pass = decay reads back `true`/`false`,
  and the search scores of practised items rise across practice rounds under decay ON relative to the decay-OFF run. If decay cannot be enabled on the
  Free plan, stop and report. Smoke-test searches count toward the 900 cap and are excluded from the pilot analysis.
- **Planned for the main study (not this pilot): practice k ∈ {1, 3, 10} as a factor.**

## 11. Known limitations (pre-declared)

- Platform extraction model and server version are not pinned or observable.
- Item granularity differs by system (Mem0 rewrites facts; LangMem merges; MemoryOS stores whole turns), so recall@k is not strictly comparable across systems; within-system RIF is the main quantity.
- 10 personas (6 on the Platform) gives wide CIs; this is a pilot for effect size and feasibility.
- Within a 2-hour delay all memories stay in the decay "touched today" band (docs), so the delayed test may differ little from the immediate one.
