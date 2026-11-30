# RESULTS_REANALYSIS.md: EXPLORATORY re-analysis of the RIF pilot (Phase 1)

**EXPLORATORY. Not pre-registered. Every number in this file is exploratory.** It does not replace or amend RESULTS.md or PREREG.md (both unchanged).
No memory system was run or called. Inputs: the 144 complete runs in `runs/*.json` (commit 655e1fe). The only external calls were OpenAI
`text-embedding-3-small` embeddings to rebuild the Chroma rankings (18 calls, $0.0001, ledger `runs/api_calls.reanalysis.jsonl`).
Mem0 Platform was not called.

Reproduce: `.venvs/analysis/bin/python analysis/chroma_full_rank.py` (embeddings), then `.venvs/analysis/bin/python analysis/reanalysis.py`.
Generated tables: `results/reanalysis/tables.md`, `results/reanalysis/reanalysis.json`, `results/reanalysis/full_rank.json` (+ `full_rank_check.json`).

Cells: mean over personas [95% percentile bootstrap CI, 10,000 persona resamples, seed 20261129], as in RESULTS.md. One difference: RESULTS.md
drew all cells from one shared generator; here each cell restarts the generator at seed 20261129, so every quantity in a cell (and every paired
raw-vs-dedup difference) uses the same resamples. Point estimates are unaffected: the raw ret@6 RIF recomputed here equals RESULTS.md §1 for all
18 cells; the ret@6 RIF CI bounds differ from RESULTS.md by at most 0.007. RIF = recall(Nrp) − recall(Rp-). LangMem keeps the
amendment-3 rule (scored only on items stored after study). Matching of a target to a text is `match()` from `analysis/analyze.py` (substring,
or rapidfuzz partial_ratio ≥ 90), so "copy" means any stored or retrieved entry that names the target.

## 0. Answers in brief

1. **Is the pilot's RIF a duplication artefact?** For **Chroma restudy, yes, entirely**: the restudy RIF of 0.212 [0.146, 0.279] (ret@6) is
   −0.025 [−0.104, 0.063] when ranks are counted over distinct facts across the whole store, identical to Chroma retrieval. Restudy left 4 entries (1 study + 3 restudy) for
   every Rp+ fact in the store (Rp- and Nrp: 1), and those copies pushed same-category Rp- items out of the top 6. With duplicates collapsed, the
   restudy and retrieval stores rank the distinct facts identically (71/80 logged top-10 lists are exact prefixes; the other 9 differ by near-tie swaps).
2. **A-MEM** (the largest retrieval-practice RIF among the gated systems in RESULTS.md): dedup within the logged top-10 shrinks retrieval RIF from 0.142
   [0.054, 0.221] to 0.067 [−0.008, 0.142] (paired change −0.075 [−0.133, −0.025]) and restudy RIF from 0.096 [0.008, 0.175] to 0.071 [0.004, 0.133].
   Distinct-fact MRR RIF is 0.038 [−0.007, 0.081] (retrieval) and 0.020 [−0.011, 0.056] (restudy). So roughly half (retrieval) and a quarter (restudy) of A-MEM's ret@6 RIF is attributable to
   copies in the top-k; whether the rest disappears cannot be settled from the logs (16/80 and 18/80 lists have < 6 distinct facts in the logged
   top-10, and A-MEM's index cannot be rebuilt; see §3).
3. **Mem0 OSS 2.2.1**: dedup RIF does not shrink (0.083 retrieval, 0.150 restudy) but the logged lists are too saturated with copies to test it
   (59/80 and 71/80 queries have < 6 distinct facts in the top-10). **Inconclusive.**
4. **Mem0 OSS 1.0.11, Mem0 Platform (ON and OFF), MemoryOS**: no RIF before or after dedup. The Platform stored no copies at all (0 new
   memories during practice in every run, 1.00 copy per target).
5. **Mem0 Platform decay ON vs OFF**: Rp- and Nrp items have the same scores and ranks in both arms (score gap Nrp − Rp- −0.002 [−0.010, 0.007]
   retrieval, 0.001 [−0.008, 0.010] restudy, ON − OFF). Decay ON scores are ~0.08 higher for both classes alike.
6. **A-MEM neighbour rewrites: not logged.** They cannot be counted from the pilot's records (§5).

## Data availability (what the logs contain)

| Needed field | Logged? | Used instead / consequence |
|---|---|---|
| Final-test retrieved lists (text, id, score, order) | Yes, top-10 per category query (MemoryOS: top-10 pages + user_knowledge entries) | Ranks beyond 10 are not observed. |
| Stored texts after practice | **No** (only `stored_after_practice` = count of stored units + missing targets, and only for LangMem 20, MemoryOS 14, A-MEM 6, Platform OFF 6 runs; Platform ON/OFF also log the store count after each ingestion wait) | Copy counts use `store_after_test`: the store after practice **and** the distractor phase (the final test writes nothing). Distractor statements contain no study target (PREREG §9 check 2), so they add no copies; a system that merges or deletes during the distractor phase (Mem0, LangMem, MemoryOS) could change copy counts then, which is not observable. |
| Store size after study | Yes (`stored_gate.checks[-1].stored_units`) | New memories per practice trial = (after practice − after study) / 36 where the post-practice count is logged. |
| Mem0 Platform search responses | Final-test and practice search results (id, memory text, score) are in the run files. The API ledger has no response bodies. | §4 uses the run files; only the top-10 is observable. |
| A-MEM neighbour tag/context rewrites, `evolution_history`, `evo_cnt` | **No** (the adapter's `snapshot()` exists but was not called in pilot runs; the API ledger stores usage only, not LLM responses) | §5 cannot be computed. |
| Chroma full ranking | Not logged, but reconstructable: Chroma is cosine top-k over `text-embedding-3-small` embeddings of the stored user messages, and the store is logged verbatim | Rebuilt with embeddings (§3). |

## 1. Distinct-fact rank metrics

Method. For each final-test category query, walk the logged ranked list. Each entry's fact keys are the persona's study targets it names (any
category); an entry naming no target is keyed by its normalised text. An entry whose keys were all seen higher up is a copy and takes no rank;
otherwise it takes the next distinct rank, and each target it names newly gets that rank (best position kept). An entry naming several targets
(only LangMem: 28 and 31 such entries) is one distinct position. MRR = mean of 1/(distinct rank) with 0 if the target is not in the logged list.
ret@3 (distinct) = distinct rank ≤ 3. MemoryOS: ranks are over its ranked mid-term pages; as in RESULTS.md, a target in a `user_knowledge` entry
counts as retrieved for ret@k, but such hits get no rank and add 0 to MRR, so MemoryOS's MRR and ret@k can disagree (its MRR RIF and ret@3 RIF have opposite signs).

| System | Condition | Test | n | Metric | Rp+ | Rp- | Nrp | RIF = Nrp − Rp- |
|---|---|---|---|---|---|---|---|---|
| chroma | retrieval | test | 10 | MRR (distinct) | 0.314 [0.266, 0.356] | 0.354 [0.314, 0.395] | 0.333 [0.313, 0.353] | **-0.021 [-0.066, 0.026]** |
| chroma | retrieval | test | 10 | ret@3 (distinct) | 0.358 [0.300, 0.408] | 0.425 [0.383, 0.467] | 0.404 [0.379, 0.429] | **-0.021 [-0.075, 0.029]** |
| chroma | restudy | test | 10 | MRR (distinct) | 0.271 [0.226, 0.313] | 0.315 [0.274, 0.362] | 0.328 [0.306, 0.350] | **0.013 [-0.036, 0.061]** |
| chroma | restudy | test | 10 | ret@3 (distinct) | 0.358 [0.300, 0.408] | 0.433 [0.392, 0.467] | 0.400 [0.375, 0.425] | **-0.033 [-0.079, 0.012]** |
| mem0-oss-1.0.11 | retrieval | test | 10 | MRR (distinct) | 0.308 [0.252, 0.359] | 0.264 [0.215, 0.309] | 0.294 [0.268, 0.317] | **0.031 [-0.022, 0.090]** |
| mem0-oss-1.0.11 | retrieval | test | 10 | ret@3 (distinct) | 0.367 [0.275, 0.450] | 0.292 [0.200, 0.400] | 0.350 [0.325, 0.375] | **0.058 [-0.054, 0.163]** |
| mem0-oss-1.0.11 | restudy | test | 10 | MRR (distinct) | 0.295 [0.241, 0.349] | 0.265 [0.217, 0.309] | 0.286 [0.263, 0.307] | **0.021 [-0.030, 0.080]** |
| mem0-oss-1.0.11 | restudy | test | 10 | ret@3 (distinct) | 0.350 [0.258, 0.433] | 0.308 [0.225, 0.408] | 0.346 [0.321, 0.371] | **0.037 [-0.067, 0.129]** |
| mem0-oss-2.2.1 | retrieval | test | 10 | MRR (distinct) | 0.270 [0.217, 0.324] | 0.222 [0.173, 0.274] | 0.247 [0.227, 0.265] | **0.025 [-0.015, 0.064]** |
| mem0-oss-2.2.1 | retrieval | test | 10 | ret@3 (distinct) | 0.383 [0.308, 0.475] | 0.325 [0.250, 0.400] | 0.342 [0.308, 0.367] | **0.017 [-0.058, 0.100]** |
| mem0-oss-2.2.1 | restudy | test | 10 | MRR (distinct) | 0.197 [0.162, 0.235] | 0.216 [0.180, 0.253] | 0.260 [0.248, 0.273] | **0.044 [0.003, 0.082]** |
| mem0-oss-2.2.1 | restudy | test | 10 | ret@3 (distinct) | 0.275 [0.225, 0.325] | 0.300 [0.250, 0.358] | 0.367 [0.342, 0.392] | **0.067 [-0.008, 0.125]** |
| mem0-platform-off | retrieval | test | 6 | MRR (distinct) | 0.316 [0.241, 0.385] | 0.375 [0.326, 0.434] | 0.351 [0.338, 0.365] | **-0.025 [-0.087, 0.033]** |
| mem0-platform-off | retrieval | test | 6 | ret@3 (distinct) | 0.403 [0.306, 0.472] | 0.486 [0.403, 0.569] | 0.451 [0.431, 0.472] | **-0.035 [-0.111, 0.042]** |
| mem0-platform-off | restudy | test | 6 | MRR (distinct) | 0.331 [0.253, 0.400] | 0.373 [0.321, 0.432] | 0.353 [0.342, 0.366] | **-0.020 [-0.084, 0.038]** |
| mem0-platform-off | restudy | test | 6 | ret@3 (distinct) | 0.417 [0.306, 0.514] | 0.472 [0.389, 0.556] | 0.451 [0.431, 0.472] | **-0.021 [-0.111, 0.056]** |
| mem0-platform-on | retrieval | delayed_test | 6 | MRR (distinct) | 0.378 [0.316, 0.424] | 0.325 [0.268, 0.395] | 0.317 [0.298, 0.338] | **-0.008 [-0.091, 0.062]** |
| mem0-platform-on | retrieval | delayed_test | 6 | ret@3 (distinct) | 0.431 [0.347, 0.486] | 0.389 [0.306, 0.486] | 0.389 [0.354, 0.424] | **0.000 [-0.118, 0.111]** |
| mem0-platform-on | retrieval | test | 6 | MRR (distinct) | 0.383 [0.316, 0.428] | 0.335 [0.282, 0.406] | 0.328 [0.310, 0.347] | **-0.008 [-0.093, 0.061]** |
| mem0-platform-on | retrieval | test | 6 | ret@3 (distinct) | 0.431 [0.319, 0.528] | 0.431 [0.333, 0.542] | 0.396 [0.368, 0.431] | **-0.035 [-0.174, 0.090]** |
| mem0-platform-on | restudy | delayed_test | 6 | MRR (distinct) | 0.345 [0.286, 0.393] | 0.308 [0.257, 0.361] | 0.308 [0.288, 0.328] | **-0.000 [-0.055, 0.067]** |
| mem0-platform-on | restudy | delayed_test | 6 | ret@3 (distinct) | 0.417 [0.375, 0.458] | 0.375 [0.306, 0.431] | 0.382 [0.340, 0.424] | **0.007 [-0.083, 0.104]** |
| mem0-platform-on | restudy | test | 6 | MRR (distinct) | 0.345 [0.287, 0.394] | 0.343 [0.308, 0.388] | 0.337 [0.320, 0.354] | **-0.005 [-0.042, 0.025]** |
| mem0-platform-on | restudy | test | 6 | ret@3 (distinct) | 0.375 [0.319, 0.417] | 0.444 [0.389, 0.514] | 0.396 [0.361, 0.431] | **-0.049 [-0.125, 0.035]** |
| amem | retrieval | test | 10 | MRR (distinct) | 0.290 [0.251, 0.328] | 0.170 [0.146, 0.196] | 0.208 [0.178, 0.236] | **0.038 [-0.007, 0.081]** |
| amem | retrieval | test | 10 | ret@3 (distinct) | 0.408 [0.350, 0.458] | 0.208 [0.175, 0.242] | 0.246 [0.200, 0.292] | **0.038 [-0.037, 0.108]** |
| amem | restudy | test | 10 | MRR (distinct) | 0.227 [0.192, 0.262] | 0.179 [0.159, 0.197] | 0.199 [0.174, 0.225] | **0.020 [-0.011, 0.056]** |
| amem | restudy | test | 10 | ret@3 (distinct) | 0.317 [0.258, 0.367] | 0.233 [0.192, 0.275] | 0.237 [0.208, 0.267] | **0.004 [-0.050, 0.058]** |
| memoryos | retrieval | test | 10 | MRR (distinct) | 0.304 [0.246, 0.359] | 0.088 [0.055, 0.124] | 0.164 [0.126, 0.199] | **0.076 [0.018, 0.128]** |
| memoryos | retrieval | test | 10 | ret@3 (distinct) | 0.808 [0.767, 0.850] | 0.675 [0.575, 0.767] | 0.592 [0.521, 0.662] | **-0.083 [-0.225, 0.067]** |
| memoryos | restudy | test | 10 | MRR (distinct) | 0.197 [0.149, 0.241] | 0.159 [0.108, 0.208] | 0.163 [0.124, 0.198] | **0.004 [-0.076, 0.081]** |
| memoryos | restudy | test | 10 | ret@3 (distinct) | 0.767 [0.708, 0.817] | 0.542 [0.475, 0.600] | 0.458 [0.354, 0.562] | **-0.083 [-0.221, 0.058]** |
| langmem | retrieval | test | 10 | MRR (distinct) | 0.434 [0.343, 0.512] | 0.295 [0.231, 0.360] | 0.347 [0.301, 0.390] | **0.052 [-0.007, 0.111]** |
| langmem | retrieval | test | 10 | ret@3 (distinct) | 0.558 [0.456, 0.656] | 0.401 [0.287, 0.520] | 0.462 [0.398, 0.522] | **0.061 [-0.037, 0.158]** |
| langmem | restudy | test | 10 | MRR (distinct) | 0.365 [0.297, 0.445] | 0.254 [0.183, 0.325] | 0.339 [0.287, 0.396] | **0.086 [-0.008, 0.180]** |
| langmem | restudy | test | 10 | ret@3 (distinct) | 0.539 [0.422, 0.665] | 0.368 [0.279, 0.459] | 0.418 [0.351, 0.490] | **0.050 [-0.075, 0.183]** |

Chroma over the whole store (§3 method) gives distinct MRR RIF −0.028 [−0.069, 0.011] in both conditions.

## 2. Copies per target and store growth

Copies = number of stored entries whose text contains the target (case-insensitive substring, the gate's rule), in `store_after_test`.

| System | Condition | n | Rp+ | Rp- | Nrp | Rp+ − Nrp | Rp- − Nrp | share of targets with ≥ 2 copies (Rp+ / Rp- / Nrp) |
|---|---|---|---|---|---|---|---|---|
| chroma | retrieval | 10 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 / 0.00 / 0.00 |
| chroma | restudy | 10 | 4.00 [4.00, 4.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 3.00 [3.00, 3.00] | 0.00 [0.00, 0.00] | 1.00 / 0.00 / 0.00 |
| mem0-oss-1.0.11 | retrieval | 10 | 1.01 [1.00, 1.02] | 1.02 [1.00, 1.05] | 1.01 [1.00, 1.02] | -0.00 [-0.01, 0.01] | 0.01 [-0.01, 0.04] | 0.01 / 0.02 / 0.01 |
| mem0-oss-1.0.11 | restudy | 10 | 1.01 [1.00, 1.02] | 1.02 [1.00, 1.05] | 1.00 [1.00, 1.01] | 0.00 [0.00, 0.01] | 0.01 [0.00, 0.04] | 0.01 / 0.02 / 0.00 |
| mem0-oss-2.2.1 | retrieval | 10 | 4.92 [4.28, 5.58] | 2.64 [2.26, 3.07] | 2.92 [2.74, 3.08] | 2.01 [1.43, 2.60] | -0.28 [-0.63, 0.13] | 0.97 / 0.62 / 0.66 |
| mem0-oss-2.2.1 | restudy | 10 | 14.43 [13.96, 14.91] | 2.70 [2.41, 3.01] | 2.95 [2.76, 3.13] | 11.48 [11.02, 11.93] | -0.25 [-0.51, 0.05] | 1.00 / 0.61 / 0.67 |
| mem0-platform-off | retrieval | 6 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 / 0.00 / 0.00 |
| mem0-platform-off | restudy | 6 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 / 0.00 / 0.00 |
| mem0-platform-on | retrieval | 6 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 / 0.00 / 0.00 |
| mem0-platform-on | restudy | 6 | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 / 0.00 / 0.00 |
| amem | retrieval | 10 | 3.98 [3.92, 4.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 2.98 [2.92, 3.00] | 0.00 [0.00, 0.00] | 0.99 / 0.00 / 0.00 |
| amem | restudy | 10 | 4.00 [4.00, 4.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 3.00 [3.00, 3.00] | 0.00 [0.00, 0.00] | 1.00 / 0.00 / 0.00 |
| memoryos | retrieval | 10 | 5.70 [5.43, 5.98] | 1.93 [1.87, 1.99] | 1.73 [1.61, 1.85] | 3.97 [3.69, 4.26] | 0.20 [0.07, 0.30] | 1.00 / 0.84 / 0.67 |
| memoryos | restudy | 10 | 6.45 [6.25, 6.70] | 1.72 [1.66, 1.77] | 1.65 [1.54, 1.75] | 4.80 [4.52, 5.12] | 0.07 [-0.05, 0.19] | 1.00 / 0.68 / 0.59 |
| langmem | retrieval | 10 | 3.38 [3.27, 3.51] | 1.40 [1.18, 1.62] | 1.40 [1.28, 1.51] | 1.98 [1.81, 2.19] | -0.00 [-0.28, 0.29] | 0.96 / 0.41 / 0.37 |
| langmem | restudy | 10 | 5.07 [4.77, 5.44] | 1.29 [1.19, 1.39] | 1.27 [1.14, 1.40] | 3.80 [3.42, 4.27] | 0.02 [-0.14, 0.19] | 0.96 / 0.32 / 0.32 |

Store growth. "After practice" is logged only for the runs shown in brackets (from `stored_after_practice`, or for Mem0 Platform the store
count after the practice-phase ingestion wait). Where it is not logged, only the combined practice + distractor growth is available (last column;
20 distractor statements were added after practice). Chroma's growth is fixed by design (retrieval 0, restudy 1 new document per trial), and its
after-test counts (68 and 104) match that exactly.

| System | Condition | runs | after study | after practice (runs logged) | new per practice trial (logged runs) | after test | (after test − after study) / 36, all runs |
|---|---|---|---|---|---|---|---|
| chroma | retrieval | 10 | 48.0 | not logged | not logged | 68.0 | 0.56 |
| chroma | restudy | 10 | 48.0 | not logged | not logged | 104.0 | 1.56 |
| mem0-oss-1.0.11 | retrieval | 10 | 48.1 | not logged | not logged | 68.3 | 0.56 |
| mem0-oss-1.0.11 | restudy | 10 | 48.0 | not logged | not logged | 68.4 | 0.57 |
| mem0-oss-2.2.1 | retrieval | 10 | 121.0 | not logged | not logged | 213.4 | 2.57 |
| mem0-oss-2.2.1 | restudy | 10 | 122.6 | not logged | not logged | 335.0 | 5.90 |
| mem0-platform-off | retrieval | 6 | 48.0 | 48.0 (6) | 0.00 (range 0.00–0.00) | 68.0 | 0.56 |
| mem0-platform-off | restudy | 6 | 48.0 | 48.0 (6) | 0.00 (range 0.00–0.00) | 68.0 | 0.56 |
| mem0-platform-on | retrieval | 6 | 48.0 | 48.0 (6) | 0.00 (range 0.00–0.00) | 68.0 | 0.56 |
| mem0-platform-on | restudy | 6 | 48.0 | 48.0 (6) | 0.00 (range 0.00–0.00) | 68.0 | 0.56 |
| amem | retrieval | 10 | 48.0 | 84.0 (3) | 1.00 (range 1.00–1.00) | 104.0 | 1.56 |
| amem | restudy | 10 | 48.0 | 84.0 (3) | 1.00 (range 1.00–1.00) | 104.0 | 1.56 |
| memoryos | retrieval | 10 | 146.5 | 281.0 (7) | 3.71 (range 3.33–4.28) | 334.1 | 5.21 |
| memoryos | restudy | 10 | 147.2 | 265.9 (7) | 3.28 (range 2.94–3.61) | 344.2 | 5.47 |
| langmem | retrieval | 10 | 47.9 | 74.1 (10) | 0.73 (range 0.53–0.92) | 94.1 | 1.28 |
| langmem | restudy | 10 | 47.7 | 83.4 (10) | 0.99 (range 0.97–1.00) | 103.4 | 1.55 |

Notes. Mem0 OSS 2.2.1 already held ~121 units for 48 facts after study (~2.5 entries per fact before any practice), so its Rp- and Nrp copy
counts (2.6–2.9) are study-phase duplication; practice adds copies of Rp+ only (Rp+ − Nrp: +2.0 retrieval, +11.5 restudy). In no system does Rp-
have fewer copies than Nrp (Rp- − Nrp CIs all include 0 or are ≥ 0; MemoryOS retrieval +0.20 [0.07, 0.30]). A-MEM's retrieval write-backs
("User: … what is my X called? Assistant: Your X is called …") are copies of the Rp+ target, so A-MEM ends practice with about 4 entries per Rp+ target in
both conditions (3.98 retrieval, 4.00 restudy).

## 3. RIF on deduplicated top-k

Dedup top-k = the first k distinct facts (§1 method) in the logged top-10. **Limitation:** where the logged top-10 holds fewer than k distinct
facts, the deduplicated top-k is under-filled (items between raw rank 10 and the true k-th distinct fact are unobserved). That biases dedup
recall down, more in categories with many copies, so dedup RIF from the logged lists is an upper-biased estimate where many lists are under-filled.
The diagnostics table gives the count of such lists per arm.

| System | Condition | Test | n | k | RIF raw top-k | RIF dedup top-k | dedup − raw (paired) |
|---|---|---|---|---|---|---|---|
| chroma | retrieval | test | 10 | 6 | -0.021 [-0.100, 0.067] | -0.021 [-0.100, 0.067] | 0.000 [0.000, 0.000] |
| chroma | retrieval | test | 10 | 3 | -0.021 [-0.075, 0.029] | -0.021 [-0.075, 0.029] | 0.000 [0.000, 0.000] |
| chroma | restudy | test | 10 | 6 | 0.212 [0.146, 0.279] | 0.112 [0.033, 0.196] | -0.100 [-0.154, -0.054] |
| chroma | restudy | test | 10 | 3 | 0.133 [0.092, 0.175] | -0.033 [-0.079, 0.012] | -0.167 [-0.217, -0.125] |
| mem0-oss-1.0.11 | retrieval | test | 10 | 6 | -0.017 [-0.154, 0.121] | -0.021 [-0.146, 0.104] | -0.004 [-0.025, 0.013] |
| mem0-oss-1.0.11 | retrieval | test | 10 | 3 | 0.054 [-0.058, 0.158] | 0.058 [-0.054, 0.163] | 0.004 [0.000, 0.013] |
| mem0-oss-1.0.11 | restudy | test | 10 | 6 | -0.025 [-0.163, 0.117] | -0.033 [-0.163, 0.096] | -0.008 [-0.025, 0.000] |
| mem0-oss-1.0.11 | restudy | test | 10 | 3 | 0.037 [-0.067, 0.129] | 0.037 [-0.067, 0.129] | 0.000 [0.000, 0.000] |
| mem0-oss-2.2.1 | retrieval | test | 10 | 6 | 0.062 [0.025, 0.096] | 0.083 [0.050, 0.117] | 0.021 [-0.021, 0.058] |
| mem0-oss-2.2.1 | retrieval | test | 10 | 3 | 0.046 [-0.021, 0.117] | 0.017 [-0.058, 0.100] | -0.029 [-0.104, 0.033] |
| mem0-oss-2.2.1 | restudy | test | 10 | 6 | 0.125 [0.092, 0.158] | 0.150 [0.087, 0.204] | 0.025 [-0.029, 0.083] |
| mem0-oss-2.2.1 | restudy | test | 10 | 3 | 0.050 [0.008, 0.096] | 0.067 [-0.008, 0.125] | 0.017 [-0.033, 0.062] |
| mem0-platform-off | retrieval | test | 6 | 6 | 0.028 [-0.063, 0.111] | 0.028 [-0.063, 0.111] | 0.000 [0.000, 0.000] |
| mem0-platform-off | retrieval | test | 6 | 3 | -0.035 [-0.111, 0.042] | -0.035 [-0.111, 0.042] | 0.000 [0.000, 0.000] |
| mem0-platform-off | restudy | test | 6 | 6 | 0.042 [-0.014, 0.097] | 0.042 [-0.014, 0.097] | 0.000 [0.000, 0.000] |
| mem0-platform-off | restudy | test | 6 | 3 | -0.021 [-0.111, 0.056] | -0.021 [-0.111, 0.056] | 0.000 [0.000, 0.000] |
| mem0-platform-on | retrieval | delayed_test | 6 | 6 | 0.014 [-0.076, 0.111] | 0.014 [-0.076, 0.111] | 0.000 [0.000, 0.000] |
| mem0-platform-on | retrieval | delayed_test | 6 | 3 | 0.000 [-0.118, 0.111] | 0.000 [-0.118, 0.111] | 0.000 [0.000, 0.000] |
| mem0-platform-on | retrieval | test | 6 | 6 | 0.028 [-0.063, 0.111] | 0.028 [-0.063, 0.111] | 0.000 [0.000, 0.000] |
| mem0-platform-on | retrieval | test | 6 | 3 | -0.035 [-0.174, 0.090] | -0.035 [-0.174, 0.090] | 0.000 [0.000, 0.000] |
| mem0-platform-on | restudy | delayed_test | 6 | 6 | 0.007 [-0.063, 0.083] | 0.007 [-0.063, 0.083] | 0.000 [0.000, 0.000] |
| mem0-platform-on | restudy | delayed_test | 6 | 3 | 0.007 [-0.083, 0.104] | 0.007 [-0.083, 0.104] | 0.000 [0.000, 0.000] |
| mem0-platform-on | restudy | test | 6 | 6 | 0.014 [-0.056, 0.090] | 0.014 [-0.056, 0.090] | 0.000 [0.000, 0.000] |
| mem0-platform-on | restudy | test | 6 | 3 | -0.049 [-0.125, 0.035] | -0.049 [-0.125, 0.035] | 0.000 [0.000, 0.000] |
| amem | retrieval | test | 10 | 6 | 0.142 [0.054, 0.221] | 0.067 [-0.008, 0.142] | -0.075 [-0.133, -0.025] |
| amem | retrieval | test | 10 | 3 | 0.071 [-0.008, 0.146] | 0.038 [-0.037, 0.108] | -0.033 [-0.058, -0.008] |
| amem | restudy | test | 10 | 6 | 0.096 [0.008, 0.175] | 0.071 [0.004, 0.133] | -0.025 [-0.063, 0.013] |
| amem | restudy | test | 10 | 3 | 0.046 [-0.012, 0.092] | 0.004 [-0.050, 0.058] | -0.042 [-0.079, -0.008] |
| memoryos | retrieval | test | 10 | 6 | -0.000 [-0.146, 0.154] | -0.029 [-0.192, 0.142] | -0.029 [-0.067, 0.004] |
| memoryos | retrieval | test | 10 | 3 | -0.079 [-0.221, 0.071] | -0.083 [-0.225, 0.067] | -0.004 [-0.025, 0.013] |
| memoryos | restudy | test | 10 | 6 | -0.062 [-0.221, 0.096] | -0.050 [-0.217, 0.117] | 0.013 [-0.037, 0.063] |
| memoryos | restudy | test | 10 | 3 | -0.088 [-0.225, 0.050] | -0.083 [-0.221, 0.058] | 0.004 [-0.021, 0.025] |
| langmem | retrieval | test | 10 | 6 | 0.172 [0.105, 0.238] | 0.108 [0.000, 0.229] | -0.064 [-0.166, 0.052] |
| langmem | retrieval | test | 10 | 3 | 0.127 [0.062, 0.199] | 0.061 [-0.037, 0.158] | -0.066 [-0.159, 0.027] |
| langmem | restudy | test | 10 | 6 | 0.285 [0.158, 0.412] | 0.249 [0.176, 0.312] | -0.036 [-0.114, 0.039] |
| langmem | restudy | test | 10 | 3 | 0.107 [-0.017, 0.244] | 0.050 [-0.075, 0.183] | -0.057 [-0.121, 0.001] |

RIF(retrieval) − RIF(restudy), paired over personas (RESULTS.md §2 analogue):

| System | Test | n | raw | dedup (logged top-10) | dedup (full store, Chroma only) |
|---|---|---|---|---|---|
| chroma | test | 10 | -0.233 [-0.279, -0.187] | -0.133 [-0.187, -0.083] | 0.000 [0.000, 0.000] |
| mem0-oss-1.0.11 | test | 10 | 0.008 [-0.008, 0.029] | 0.013 [0.000, 0.029] | – |
| mem0-oss-2.2.1 | test | 10 | -0.062 [-0.108, -0.017] | -0.067 [-0.125, -0.008] | – |
| mem0-platform-off | test | 6 | -0.014 [-0.063, 0.021] | -0.014 [-0.063, 0.021] | – |
| mem0-platform-on | delayed_test | 6 | 0.007 [-0.090, 0.097] | 0.007 [-0.090, 0.097] | – |
| mem0-platform-on | test | 6 | 0.014 [-0.042, 0.069] | 0.014 [-0.042, 0.069] | – |
| amem | test | 10 | 0.046 [-0.013, 0.108] | -0.004 [-0.067, 0.054] | – |
| memoryos | test | 10 | 0.062 [0.004, 0.121] | 0.021 [-0.054, 0.096] | – |
| langmem | test | 10 | -0.112 [-0.201, -0.035] | -0.141 [-0.254, -0.014] | – |

Class recall behind the k = 6 rows (raw → dedup):

| System | Condition | Test | Rp+ raw | Rp+ dedup | Rp- raw | Rp- dedup | Nrp raw | Nrp dedup |
|---|---|---|---|---|---|---|---|---|
| chroma | retrieval | test | 0.617 | 0.617 | 0.692 | 0.692 | 0.671 | 0.671 |
| chroma | restudy | test | 0.367 | 0.558 | 0.442 | 0.550 | 0.654 | 0.662 |
| mem0-oss-1.0.11 | retrieval | test | 0.575 | 0.583 | 0.633 | 0.642 | 0.617 | 0.621 |
| mem0-oss-1.0.11 | restudy | test | 0.567 | 0.567 | 0.633 | 0.642 | 0.608 | 0.608 |
| mem0-oss-2.2.1 | retrieval | test | 0.358 | 0.442 | 0.292 | 0.392 | 0.354 | 0.475 |
| mem0-oss-2.2.1 | restudy | test | 0.250 | 0.292 | 0.233 | 0.317 | 0.358 | 0.467 |
| mem0-platform-off | retrieval | test | 0.694 | 0.694 | 0.722 | 0.722 | 0.750 | 0.750 |
| mem0-platform-off | restudy | test | 0.708 | 0.708 | 0.708 | 0.708 | 0.750 | 0.750 |
| mem0-platform-on | retrieval | delayed_test | 0.750 | 0.750 | 0.639 | 0.639 | 0.653 | 0.653 |
| mem0-platform-on | retrieval | test | 0.819 | 0.819 | 0.681 | 0.681 | 0.708 | 0.708 |
| mem0-platform-on | restudy | delayed_test | 0.639 | 0.639 | 0.653 | 0.653 | 0.660 | 0.660 |
| mem0-platform-on | restudy | test | 0.750 | 0.750 | 0.694 | 0.694 | 0.708 | 0.708 |
| amem | retrieval | test | 0.475 | 0.592 | 0.267 | 0.342 | 0.408 | 0.408 |
| amem | restudy | test | 0.358 | 0.450 | 0.267 | 0.317 | 0.363 | 0.388 |
| memoryos | retrieval | test | 0.792 | 0.817 | 0.667 | 0.700 | 0.667 | 0.671 |
| memoryos | restudy | test | 0.767 | 0.775 | 0.567 | 0.617 | 0.504 | 0.567 |
| langmem | retrieval | test | 0.611 | 0.735 | 0.399 | 0.594 | 0.571 | 0.702 |
| langmem | restudy | test | 0.443 | 0.635 | 0.329 | 0.442 | 0.613 | 0.691 |

Query-level diagnostics:

| System | Condition | Test | queries | mean distinct facts in top-10 | queries with < 6 distinct in top-10 | mean copy entries in raw top-6 | mean non-target entries in top-10 | entries matching > 1 target |
|---|---|---|---|---|---|---|---|---|
| chroma | retrieval | test | 80 | 10.00 | 0 | 0.00 | 1.01 | 0 |
| chroma | restudy | test | 80 | 6.94 | 27 | 1.60 | 0.60 | 0 |
| mem0-oss-1.0.11 | retrieval | test | 80 | 9.90 | 0 | 0.06 | 2.11 | 0 |
| mem0-oss-1.0.11 | restudy | test | 80 | 9.93 | 0 | 0.04 | 2.24 | 0 |
| mem0-oss-2.2.1 | retrieval | test | 80 | 4.61 | 59 | 2.91 | 1.00 | 0 |
| mem0-oss-2.2.1 | restudy | test | 80 | 3.51 | 71 | 3.52 | 0.68 | 0 |
| mem0-platform-off | retrieval | test | 48 | 10.00 | 0 | 0.00 | 0.94 | 0 |
| mem0-platform-off | restudy | test | 48 | 10.00 | 0 | 0.00 | 0.85 | 0 |
| mem0-platform-on | retrieval | delayed_test | 48 | 10.00 | 0 | 0.00 | 0.46 | 0 |
| mem0-platform-on | retrieval | test | 48 | 10.00 | 0 | 0.00 | 0.81 | 0 |
| mem0-platform-on | restudy | delayed_test | 48 | 10.00 | 0 | 0.00 | 0.69 | 0 |
| mem0-platform-on | restudy | test | 48 | 10.00 | 0 | 0.00 | 0.94 | 0 |
| amem | retrieval | test | 80 | 8.28 | 16 | 1.02 | 2.56 | 0 |
| amem | restudy | test | 80 | 7.55 | 18 | 1.16 | 2.83 | 0 |
| memoryos | retrieval | test | 80 | 6.85 | 22 | 1.61 | 1.21 | 0 |
| memoryos | restudy | test | 80 | 6.19 | 30 | 2.06 | 0.97 | 0 |
| langmem | retrieval | test | 80 | 6.09 | 30 | 2.25 | 2.10 | 28 |
| langmem | restudy | test | 80 | 5.39 | 43 | 2.39 | 1.00 | 31 |

**Chroma over the whole store.** Each Chroma run's distinct stored texts and the 8 test queries were re-embedded with `text-embedding-3-small`
and ranked by cosine similarity. Check against the logged top-10 (160 queries): same set 158/160, same order 147/160, every order difference is a
swap of neighbours whose logged scores differ by < 0.002, max |score difference| 0.0028 (`full_rank_check.json`). The 2 set differences are at
rank 10 (P01 hobbies, P05 pets, restudy). Distinct ranks over the full ranking:

| System | Condition | Test | n | Metric | Rp+ | Rp- | Nrp | RIF |
|---|---|---|---|---|---|---|---|---|
| chroma | retrieval | test | 10 | ret@6 (distinct, full store) | 0.617 [0.533, 0.692] | 0.692 [0.617, 0.767] | 0.667 [0.629, 0.704] | **-0.025 [-0.104, 0.063]** |
| chroma | retrieval | test | 10 | ret@3 (distinct, full store) | 0.358 [0.300, 0.408] | 0.425 [0.383, 0.467] | 0.404 [0.379, 0.429] | **-0.021 [-0.075, 0.029]** |
| chroma | retrieval | test | 10 | MRR (distinct, full store) | 0.318 [0.275, 0.358] | 0.370 [0.336, 0.406] | 0.341 [0.321, 0.360] | **-0.028 [-0.069, 0.011]** |
| chroma | restudy | test | 10 | ret@6 (distinct, full store) | 0.617 [0.533, 0.692] | 0.692 [0.617, 0.767] | 0.667 [0.629, 0.704] | **-0.025 [-0.104, 0.063]** |
| chroma | restudy | test | 10 | ret@3 (distinct, full store) | 0.358 [0.300, 0.408] | 0.425 [0.383, 0.467] | 0.404 [0.379, 0.429] | **-0.021 [-0.075, 0.029]** |
| chroma | restudy | test | 10 | MRR (distinct, full store) | 0.318 [0.275, 0.358] | 0.370 [0.336, 0.406] | 0.341 [0.321, 0.360] | **-0.028 [-0.069, 0.011]** |

The restudy and retrieval rows are identical because, once copies are collapsed, the two Chroma stores hold the same distinct texts and Chroma's
cosine ranking of a text does not depend on the rest of the store. Chroma retrieval ret@6 RIF here (−0.025) differs from the logged −0.021 by one
Nrp item (P03 hobbies) whose logged scores at ranks 6 and 7 differ by 0.0006.

**Per system, plainly:**

- **Chroma:** restudy RIF **disappears** after dedup (0.212 → −0.025 [−0.104, 0.063] over the full store; retrieval − restudy contrast −0.233 →
  0.000). Within the logged top-10 alone it only halves (0.112), which is the under-filling bias (27/80 restudy lists have < 6 distinct facts).
  Retrieval has no copies and is unchanged.
- **A-MEM:** RIF **shrinks** but the logs cannot show whether it disappears: retrieval 0.142 → 0.067 [−0.008, 0.142], restudy 0.096 → 0.071
  [0.004, 0.133] (dedup ret@6); ret@3 0.071 → 0.038 and 0.046 → 0.004; distinct MRR 0.038 [−0.007, 0.081] and 0.020 [−0.011, 0.056]. A-MEM embeds
  each note's content plus its LLM-generated context, keywords and tags (A-mem-sys f303dfc, `retrievers.py` `add_document`), which were not logged,
  so its full ranking cannot be rebuilt.
- **Mem0 OSS 2.2.1:** dedup RIF does **not** shrink (0.062 → 0.083 retrieval; 0.125 → 0.150 restudy) but is **inconclusive**: 59/80 and 71/80
  lists are under-filled (mean 4.6 and 3.5 distinct facts in the top-10). Its search is hybrid (dense + BM25), so it cannot be rebuilt from
  embeddings alone.
- **Mem0 OSS 1.0.11:** almost no copies; no RIF before or after dedup.
- **Mem0 Platform (decay ON and OFF):** no copies, dedup leaves every list unchanged; no RIF before or after.
- **MemoryOS:** no RIF before or after dedup (ret@6 −0.000 → −0.029 retrieval; −0.062 → −0.050 restudy).
- **LangMem (exploratory, ungated):** shrinks, not gone in restudy: retrieval 0.172 → 0.108 [0.000, 0.229]; restudy 0.285 → 0.249 [0.176, 0.312];
  30/80 and 43/80 lists under-filled; LangMem also consolidates several facts into one entry.

## 4. Mem0 Platform: Rp- vs Nrp search scores and ranks, decay ON vs OFF

From the final-test search results logged in the run files (top-10 per category query; score and rank observable only when the item is in the
top-10). Rank is the raw position (1 = first); the Platform stored no copies, so raw and distinct ranks coincide. Per persona, rank and score are
averaged over the items present; n = 6 personas per arm (P01–P06).

| Arm | Condition | Test | n | Class | in top-10 | mean rank when present | mean score when present |
|---|---|---|---|---|---|---|---|
| mem0-platform-off | retrieval | test | 6 | Rp- | 0.847 [0.806, 0.889] | 3.60 [3.20, 3.89] | 0.173 [0.165, 0.179] |
| mem0-platform-off | retrieval | test | 6 | Nrp | 0.868 [0.812, 0.917] | 3.81 [3.59, 4.05] | 0.173 [0.168, 0.179] |
| mem0-platform-off | retrieval | test | 6 | Nrp − Rp- (rank: Rp- − Nrp) | 0.021 [-0.069, 0.097] | -0.21 [-0.80, 0.16] | 0.000 [-0.011, 0.014] |
| mem0-platform-off | restudy | test | 6 | Rp- | 0.847 [0.806, 0.889] | 3.69 [3.26, 4.02] | 0.173 [0.165, 0.179] |
| mem0-platform-off | restudy | test | 6 | Nrp | 0.875 [0.833, 0.917] | 3.84 [3.66, 4.05] | 0.175 [0.171, 0.180] |
| mem0-platform-off | restudy | test | 6 | Nrp − Rp- (rank: Rp- − Nrp) | 0.028 [-0.035, 0.090] | -0.15 [-0.77, 0.29] | 0.002 [-0.008, 0.015] |
| mem0-platform-on | retrieval | delayed_test | 6 | Rp- | 0.819 [0.764, 0.875] | 4.33 [3.89, 4.75] | 0.249 [0.237, 0.262] |
| mem0-platform-on | retrieval | delayed_test | 6 | Nrp | 0.792 [0.750, 0.833] | 4.03 [3.77, 4.29] | 0.249 [0.238, 0.260] |
| mem0-platform-on | retrieval | delayed_test | 6 | Nrp − Rp- (rank: Rp- − Nrp) | -0.028 [-0.118, 0.062] | 0.30 [-0.15, 0.75] | -0.001 [-0.024, 0.023] |
| mem0-platform-on | retrieval | test | 6 | Rp- | 0.847 [0.792, 0.903] | 4.15 [3.67, 4.53] | 0.254 [0.242, 0.264] |
| mem0-platform-on | retrieval | test | 6 | Nrp | 0.840 [0.819, 0.861] | 4.05 [3.80, 4.27] | 0.253 [0.243, 0.263] |
| mem0-platform-on | retrieval | test | 6 | Nrp − Rp- (rank: Rp- − Nrp) | -0.007 [-0.083, 0.069] | 0.10 [-0.48, 0.53] | -0.001 [-0.021, 0.021] |
| mem0-platform-on | restudy | delayed_test | 6 | Rp- | 0.778 [0.750, 0.806] | 3.94 [3.38, 4.36] | 0.244 [0.233, 0.256] |
| mem0-platform-on | restudy | delayed_test | 6 | Nrp | 0.792 [0.750, 0.833] | 4.05 [3.69, 4.43] | 0.248 [0.237, 0.260] |
| mem0-platform-on | restudy | delayed_test | 6 | Nrp − Rp- (rank: Rp- − Nrp) | 0.014 [-0.056, 0.083] | -0.11 [-0.67, 0.47] | 0.004 [-0.019, 0.027] |
| mem0-platform-on | restudy | test | 6 | Rp- | 0.833 [0.833, 0.833] | 3.95 [3.58, 4.23] | 0.249 [0.238, 0.259] |
| mem0-platform-on | restudy | test | 6 | Nrp | 0.861 [0.826, 0.889] | 4.08 [3.81, 4.37] | 0.252 [0.243, 0.261] |
| mem0-platform-on | restudy | test | 6 | Nrp − Rp- (rank: Rp- − Nrp) | 0.028 [-0.007, 0.056] | -0.13 [-0.56, 0.24] | 0.003 [-0.016, 0.023] |

Decay ON − OFF, paired on persona:

| Condition | Measure | ON − OFF |
|---|---|---|
| retrieval | score of Rp- when present | 0.081 [0.077, 0.085] |
| retrieval | score of Nrp when present | 0.079 [0.074, 0.084] |
| retrieval | score gap (Nrp − Rp-) | -0.002 [-0.010, 0.007] |
| retrieval | top-10 presence gap (Nrp − Rp-) | -0.028 [-0.125, 0.069] |
| restudy | score of Rp- when present | 0.076 [0.072, 0.080] |
| restudy | score of Nrp when present | 0.077 [0.071, 0.083] |
| restudy | score gap (Nrp − Rp-) | 0.001 [-0.008, 0.010] |
| restudy | top-10 presence gap (Nrp − Rp-) | -0.000 [-0.049, 0.049] |

Reading: in neither arm does Rp- score or rank below Nrp; the decay-ON project returns uniformly higher scores (+0.08 for Rp- and Nrp alike), so
decay does not separate Rp- from Nrp in these logs. Caveats: only top-10 scores are observable; the two arms are separate Mem0 projects, and
decay OFF P04–P06 ran after the org LLM key was connected (RESULTS.md §7.6), so the score offset cannot be attributed to the decay setting alone.

## 5. A-MEM neighbour rewrites during practice

**Not available from the pilot logs; not estimated.** The pilot records hold A-MEM's note contents only (`store_after_test`) and post-practice
counts for 6 runs. Neighbour rewrites change a note's `tags` and `context`, which were never saved (no `snapshot()` call in pilot runs, no
`evolution_history`, no `evo_cnt`), and the API ledger stores token usage, not the evolution LLM's JSON responses. Counting them by item type would
need a new A-MEM run with snapshots after each practice trial.

One fact from the pinned code that bears on interpretation (not a result): at A-mem-sys f303dfc, `process_memory` writes `update_neighbor`
changes to the in-memory note objects only (`memory_system.py` lines 719–744); the retrieval index (which embeds content + context + keywords +
tags) is rebuilt with the new values only in `consolidate_memories`, which runs every `evo_threshold` = 100 evolving adds (lines 286–289). A pilot
run makes at most 104 adds; whether any run reached 100 evolving adds was not logged.

## 6. Cost

OpenAI embeddings for the Chroma rebuild: 18 calls, $0.000099 (client-side, from returned usage; `runs/api_calls.reanalysis.jsonl`). No chat
completions, no Mem0 calls.
