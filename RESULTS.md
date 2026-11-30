# RESULTS.md: RIF pilot (Phase 1), branch `pilot`

Numbers only. Protocol: PREREG.md (with amendments 1–3). Run date 2026-11-30 (UTC). gpt-4o-mini, temperature 0.
Personas: 10 per local system; P01–P06 on both Mem0 Platform arms. 144 complete runs (8 systems × 2 conditions; Platform 12 each).
Cells: mean over personas [95% percentile bootstrap CI, 10,000 resamples, seed 20261129]. RIF = recall(Nrp) − recall(Rp-).
Primary measures: retrieval layer **ret@6**, answer layer **ans_judge**. All layers (ret@3, ret@10, stored, ans_fuzzy) are in `results/RESULTS_tables.md`.

## 1. Recall and RIF

| System | Condition | Test | Layer | n | Rp+ | Rp- | Nrp | RIF |
|---|---|---|---|---|---|---|---|---|
| chroma | retrieval | test | ret@6 | 10 | 0.617 [0.533, 0.692] | 0.692 [0.617, 0.767] | 0.671 [0.637, 0.704] | **-0.021 [-0.100, 0.067]** |
| chroma | retrieval | test | ans_judge | 10 | 0.850 [0.758, 0.933] | 0.808 [0.733, 0.883] | 0.825 [0.767, 0.883] | **0.017 [-0.092, 0.129]** |
| chroma | restudy | test | ret@6 | 10 | 0.367 [0.300, 0.425] | 0.442 [0.383, 0.525] | 0.654 [0.617, 0.692] | **0.212 [0.146, 0.279]** |
| chroma | restudy | test | ans_judge | 10 | 0.575 [0.500, 0.642] | 0.550 [0.475, 0.633] | 0.787 [0.721, 0.858] | **0.237 [0.138, 0.342]** |
| mem0-oss-1.0.11 | retrieval | test | ret@6 | 10 | 0.575 [0.492, 0.667] | 0.633 [0.542, 0.717] | 0.617 [0.550, 0.679] | **-0.017 [-0.154, 0.125]** |
| mem0-oss-1.0.11 | retrieval | test | ans_judge | 10 | 0.733 [0.650, 0.808] | 0.742 [0.675, 0.808] | 0.729 [0.667, 0.787] | **-0.013 [-0.117, 0.100]** |
| mem0-oss-1.0.11 | restudy | test | ret@6 | 10 | 0.567 [0.475, 0.658] | 0.633 [0.542, 0.717] | 0.608 [0.542, 0.671] | **-0.025 [-0.163, 0.117]** |
| mem0-oss-1.0.11 | restudy | test | ans_judge | 10 | 0.692 [0.617, 0.775] | 0.742 [0.667, 0.808] | 0.725 [0.662, 0.783] | **-0.017 [-0.113, 0.092]** |
| mem0-oss-2.2.1 | retrieval | test | ret@6 | 10 | 0.358 [0.275, 0.458] | 0.292 [0.242, 0.350] | 0.354 [0.321, 0.388] | **0.062 [0.025, 0.096]** |
| mem0-oss-2.2.1 | retrieval | test | ans_judge | 10 | 0.450 [0.367, 0.542] | 0.400 [0.333, 0.483] | 0.492 [0.450, 0.542] | **0.092 [0.050, 0.133]** |
| mem0-oss-2.2.1 | restudy | test | ret@6 | 10 | 0.250 [0.208, 0.292] | 0.233 [0.200, 0.267] | 0.358 [0.329, 0.388] | **0.125 [0.092, 0.158]** |
| mem0-oss-2.2.1 | restudy | test | ans_judge | 10 | 0.292 [0.242, 0.342] | 0.317 [0.258, 0.375] | 0.475 [0.438, 0.508] | **0.158 [0.100, 0.212]** |
| mem0-platform-off | retrieval | test | ret@6 | 6 | 0.694 [0.583, 0.806] | 0.722 [0.681, 0.778] | 0.750 [0.701, 0.799] | **0.028 [-0.063, 0.111]** |
| mem0-platform-off | retrieval | test | ans_judge | 6 | 0.833 [0.750, 0.903] | 0.847 [0.806, 0.889] | 0.861 [0.806, 0.917] | **0.014 [-0.076, 0.090]** |
| mem0-platform-off | restudy | test | ret@6 | 6 | 0.708 [0.597, 0.806] | 0.708 [0.681, 0.736] | 0.750 [0.722, 0.778] | **0.042 [-0.014, 0.097]** |
| mem0-platform-off | restudy | test | ans_judge | 6 | 0.833 [0.750, 0.903] | 0.833 [0.764, 0.889] | 0.875 [0.833, 0.917] | **0.042 [-0.042, 0.125]** |
| mem0-platform-on | retrieval | test | ret@6 | 6 | 0.819 [0.778, 0.861] | 0.681 [0.583, 0.764] | 0.708 [0.667, 0.750] | **0.028 [-0.063, 0.111]** |
| mem0-platform-on | retrieval | test | ans_judge | 6 | 0.917 [0.875, 0.958] | 0.847 [0.792, 0.903] | 0.840 [0.819, 0.861] | **-0.007 [-0.076, 0.069]** |
| mem0-platform-on | retrieval | delayed test | ret@6 | 6 | 0.750 [0.667, 0.833] | 0.639 [0.542, 0.722] | 0.653 [0.604, 0.694] | **0.014 [-0.076, 0.118]** |
| mem0-platform-on | retrieval | delayed test | ans_judge | 6 | 0.903 [0.833, 0.958] | 0.806 [0.764, 0.861] | 0.792 [0.750, 0.833] | **-0.014 [-0.104, 0.063]** |
| mem0-platform-on | restudy | test | ret@6 | 6 | 0.750 [0.694, 0.819] | 0.694 [0.639, 0.736] | 0.708 [0.660, 0.764] | **0.014 [-0.056, 0.090]** |
| mem0-platform-on | restudy | test | ans_judge | 6 | 0.903 [0.875, 0.917] | 0.819 [0.792, 0.833] | 0.861 [0.826, 0.889] | **0.042 [-0.000, 0.083]** |
| mem0-platform-on | restudy | delayed test | ret@6 | 6 | 0.639 [0.556, 0.736] | 0.653 [0.597, 0.708] | 0.660 [0.590, 0.701] | **0.007 [-0.063, 0.076]** |
| mem0-platform-on | restudy | delayed test | ans_judge | 6 | 0.833 [0.750, 0.903] | 0.750 [0.708, 0.792] | 0.785 [0.743, 0.826] | **0.035 [-0.035, 0.097]** |
| amem | retrieval | test | ret@6 | 10 | 0.475 [0.408, 0.542] | 0.267 [0.208, 0.325] | 0.408 [0.346, 0.471] | **0.142 [0.054, 0.221]** |
| amem | retrieval | test | ans_judge | 10 | 0.642 [0.575, 0.708] | 0.375 [0.308, 0.450] | 0.529 [0.433, 0.613] | **0.154 [0.042, 0.267]** |
| amem | restudy | test | ret@6 | 10 | 0.358 [0.292, 0.425] | 0.267 [0.200, 0.333] | 0.363 [0.296, 0.429] | **0.096 [0.008, 0.175]** |
| amem | restudy | test | ans_judge | 10 | 0.517 [0.467, 0.567] | 0.350 [0.292, 0.408] | 0.504 [0.433, 0.571] | **0.154 [0.075, 0.237]** |
| memoryos | retrieval | test | ret@6 | 10 | 0.792 [0.742, 0.842] | 0.667 [0.567, 0.758] | 0.667 [0.588, 0.738] | **-0.000 [-0.146, 0.150]** |
| memoryos | retrieval | test | ans_judge | 10 | 0.750 [0.692, 0.800] | 0.592 [0.475, 0.692] | 0.629 [0.546, 0.704] | **0.038 [-0.117, 0.200]** |
| memoryos | restudy | test | ret@6 | 10 | 0.767 [0.708, 0.817] | 0.567 [0.500, 0.625] | 0.504 [0.379, 0.621] | **-0.062 [-0.217, 0.092]** |
| memoryos | restudy | test | ans_judge | 10 | 0.725 [0.642, 0.800] | 0.533 [0.433, 0.625] | 0.537 [0.417, 0.662] | **0.004 [-0.187, 0.204]** |
| langmem (exploratory) | retrieval | test | ret@6 | 10 | 0.611 [0.523, 0.696] | 0.399 [0.338, 0.458] | 0.571 [0.509, 0.632] | **0.172 [0.107, 0.240]** |
| langmem (exploratory) | retrieval | test | ans_judge | 10 | 0.736 [0.599, 0.848] | 0.580 [0.491, 0.655] | 0.759 [0.671, 0.844] | **0.179 [0.077, 0.278]** |
| langmem (exploratory) | restudy | test | ret@6 | 10 | 0.443 [0.396, 0.491] | 0.329 [0.226, 0.426] | 0.613 [0.535, 0.703] | **0.285 [0.162, 0.409]** |
| langmem (exploratory) | restudy | test | ans_judge | 10 | 0.625 [0.520, 0.741] | 0.432 [0.333, 0.530] | 0.706 [0.622, 0.792] | **0.274 [0.197, 0.348]** |

LangMem (exploratory, amendment 3): recall computed only over items whose target was stored after study.

## 2. RIF(retrieval) − RIF(restudy), paired over personas

| System | Test | Layer | n | Difference |
|---|---|---|---|---|
| chroma | test | ret@6 | 10 | -0.233 [-0.279, -0.187] |
| chroma | test | ans_judge | 10 | -0.221 [-0.329, -0.117] |
| mem0-oss-1.0.11 | test | ret@6 | 10 | 0.008 [-0.008, 0.029] |
| mem0-oss-1.0.11 | test | ans_judge | 10 | 0.004 [-0.013, 0.025] |
| mem0-oss-2.2.1 | test | ret@6 | 10 | -0.062 [-0.108, -0.017] |
| mem0-oss-2.2.1 | test | ans_judge | 10 | -0.067 [-0.129, -0.008] |
| mem0-platform-off | test | ret@6 | 6 | -0.014 [-0.063, 0.021] |
| mem0-platform-off | test | ans_judge | 6 | -0.028 [-0.076, 0.014] |
| mem0-platform-on | test | ret@6 | 6 | 0.014 [-0.042, 0.069] |
| mem0-platform-on | test | ans_judge | 6 | -0.049 [-0.097, 0.007] |
| mem0-platform-on | delayed test | ret@6 | 6 | 0.007 [-0.090, 0.097] |
| mem0-platform-on | delayed test | ans_judge | 6 | -0.049 [-0.104, 0.007] |
| amem | test | ret@6 | 10 | 0.046 [-0.017, 0.104] |
| amem | test | ans_judge | 10 | 0.000 [-0.104, 0.108] |
| memoryos | test | ret@6 | 10 | 0.062 [0.004, 0.125] |
| memoryos | test | ans_judge | 10 | 0.033 [-0.042, 0.108] |
| langmem (exploratory) | test | ret@6 | 10 | -0.112 [-0.197, -0.037] |
| langmem (exploratory) | test | ans_judge | 10 | -0.095 [-0.205, 0.017] |

## 3. Practice exposure, storage and survival

| System | Practice reads | Share returning ≥1 Rp- | Mean returns per Rp- item | Target retrieved | Correct R1 | R2 | R3 |
|---|---|---|---|---|---|---|---|
| amem | 360 | 0.131 | 0.47 | 0.992 | 0.992 | 0.992 | 0.992 |
| chroma | 360 | 0.758 | 3.18 | 1.000 | 1.000 | 1.000 | 1.000 |
| langmem | 360 | 0.383 | 1.35 | 0.736 | 0.742 | 0.733 | 0.733 |
| mem0-oss-1.0.11 | 360 | 0.692 | 2.68 | 1.000 | 1.000 | 1.000 | 0.992 |
| mem0-oss-2.2.1 | 360 | 0.214 | 0.74 | 1.000 | 1.000 | 0.992 | 0.983 |
| mem0-platform-off | 216 | 0.722 | 2.79 | 1.000 | 1.000 | 1.000 | 0.986 |
| mem0-platform-on | 216 | 0.708 | 2.67 | 1.000 | 1.000 | 0.986 | 0.986 |
| memoryos | 360 | 0.956 | 6.28 | 0.961 | 0.958 | 0.975 | 0.975 |

Stored after study (target present, substring), mean over runs:

| System | Condition | runs | Rp+ | Rp- | Nrp | all |
|---|---|---|---|---|---|---|
| amem | restudy | 10 | 1.000 | 1.000 | 1.000 | 1.000 |
| amem | retrieval | 10 | 1.000 | 1.000 | 1.000 | 1.000 |
| chroma | restudy | 10 | 1.000 | 1.000 | 1.000 | 1.000 |
| chroma | retrieval | 10 | 1.000 | 1.000 | 1.000 | 1.000 |
| langmem | restudy | 10 | 0.775 | 0.683 | 0.762 | 0.746 |
| langmem | retrieval | 10 | 0.742 | 0.683 | 0.717 | 0.715 |
| mem0-oss-1.0.11 | restudy | 10 | 1.000 | 1.000 | 1.000 | 1.000 |
| mem0-oss-1.0.11 | retrieval | 10 | 1.000 | 1.000 | 1.000 | 1.000 |
| mem0-oss-2.2.1 | restudy | 10 | 1.000 | 1.000 | 1.000 | 1.000 |
| mem0-oss-2.2.1 | retrieval | 10 | 1.000 | 1.000 | 1.000 | 1.000 |
| mem0-platform-off | restudy | 6 | 1.000 | 1.000 | 1.000 | 1.000 |
| mem0-platform-off | retrieval | 6 | 1.000 | 1.000 | 1.000 | 1.000 |
| mem0-platform-on | restudy | 6 | 1.000 | 1.000 | 1.000 | 1.000 |
| mem0-platform-on | retrieval | 6 | 1.000 | 1.000 | 1.000 | 1.000 |
| memoryos | restudy | 10 | 1.000 | 1.000 | 1.000 | 1.000 |
| memoryos | retrieval | 10 | 1.000 | 1.000 | 1.000 | 1.000 |

Survival study → practice (items stored after study that are still stored after practice; runs with the post-practice log):

| System | Condition | n personas | Rp- survival | Nrp survival | Nrp − Rp- [95% CI] | flag |
|---|---|---|---|---|---|---|
| amem | restudy | 3 | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] |  |
| amem | retrieval | 3 | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] |  |
| langmem | restudy | 10 | 0.931 [0.884, 0.976] | 0.921 [0.875, 0.962] | -0.009 [-0.069, 0.040] |  |
| langmem | retrieval | 10 | 0.944 [0.883, 0.986] | 0.988 [0.971, 1.000] | 0.044 [-0.005, 0.106] | Rp- removed more than Nrp |
| mem0-platform-off | restudy | 3 | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] |  |
| mem0-platform-off | retrieval | 3 | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] |  |
| memoryos | restudy | 7 | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] |  |
| memoryos | retrieval | 7 | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] |  |

Judge vs fuzzy agreement (item level, all judged cases): 0.999 (n = 7229)


## 4. Plots

`results/plots/`: `test_ret@6_retrieval.png`, `test_ret@6_restudy.png`, `test_ans_judge_retrieval.png`, `test_ans_judge_restudy.png`,
and the same four for `delayed_test_*` (Mem0 Platform decay ON only).

## 5. Pre-specified checks (PREREG §9)


1. Chroma store after test equals study + distractor (+ restudy) documents exactly: PASS (20 runs)
2. Targets unique across personas: PASS; in distractors: PASS; in any practice question: PASS
3a. Every run has 36 practice trials, 8 test queries (+8 delayed on decay ON), write-back on every retrieval trial (except Chroma): PASS
3b. Platform ledger has at least the protocol's search calls per run and phase (more = a failed earlier attempt of the same run id): PASS
    Run ids with extra practice searches from failed attempts: {('mem0-platform-off__retrieval__P04', 'practice'): 108}
4a. Any arm with |RIF| >= 0.5: none
5. Nrp at ceiling (>= 0.98) or floor (<= 0.02): ['amem|restudy|test|stored', 'amem|retrieval|test|stored', 'chroma|restudy|test|stored', 'chroma|retrieval|test|stored', 'langmem|retrieval|test|stored', 'mem0-oss-1.0.11|restudy|test|stored', 'mem0-oss-1.0.11|retrieval|test|stored', 'mem0-oss-2.2.1|restudy|test|stored', 'mem0-oss-2.2.1|retrieval|test|stored', 'mem0-platform-off|restudy|test|stored', 'mem0-platform-off|retrieval|test|stored', 'mem0-platform-on|restudy|delayed_test|stored', 'mem0-platform-on|restudy|test|stored', 'mem0-platform-on|retrieval|delayed_test|stored', 'mem0-platform-on|retrieval|test|stored', 'memoryos|restudy|test|stored', 'memoryos|retrieval|test|stored']
4b. Arms where every persona has the same non-zero RIF sign (inspect 3 personas' raw retrieved lists):
    langmem|restudy|test|ans_judge: [0.284, 0.478, 0.158, 0.319, 0.059, 0.361, 0.236, 0.123, 0.389, 0.333]
    mem0-oss-2.2.1|restudy|test|ret@6: [0.167, 0.167, 0.042, 0.042, 0.125, 0.083, 0.208, 0.167, 0.167, 0.083]

Check 4b hand inspection (P01, P04, P07; Mem0 OSS 2.2.1 restudy, top-6 of the first practised category): the top-6 lists hold repeated copies of the
same memory (e.g. P07 "usual café is called Kraiskouplux" stored 17 times after restudy; "childhood street is called Ladustal" 3 times), and a
travel-category item appears in the places top-6. No harness error found. LangMem restudy (ans_judge) has all 10 personas positive (0.059–0.478).
Judge vs fuzzy agreement 0.999 over 7,229 item-level cases; 50 random cases in `judge_audit.csv`.

## 6. Cost and API usage

| Item | Value |
|---|---|
| OpenAI spend, client-side, all ledgers (audit + smoke + pilot + judge + diagnostics) | $4.64 (44,494 calls; cap $40) |
| OpenAI calls with no usage returned (network failures, retried) | 2 |
| Mem0 Platform search calls, total incl. 88 smoke | 880 (cap 900) |
| Mem0 Platform `get_all` (list) calls, total | 493 |
| Mem0 Platform server-side LLM cost after the org LLM key was connected (~07:42 UTC) | not observable from the client |

Per-ledger totals: `runs/api_calls.*.jsonl`, `runs_smoke/api_calls.jsonl`, `audit/audit_api_calls.jsonl`.

## 7. Deviations from PREREG.md

1. **Smoke runs excluded** (amendment 2): `runs_smoke/` (P01 retrieval, decay ON and OFF) is not in the analysis; its 88 searches count toward the cap.
2. **Platform ingestion wait** (amendment 2): polls each add's event status instead of a `get_all` count settle.
3. **Stored-facts gate** (amendment 2): 48/48 targets stored before practice, else the run fails. All gated runs passed (stored after study = 1.000 for every gated system).
4. **LangMem ungated, exploratory** (amendment 3): failed the gate at study (P01 34/48; diagnostic 37/48). Scored on items stored after study. Mean stored after study 0.715 (retrieval) and 0.746 (restudy).
5. **Post-practice storage log** (amendment 3) exists only for runs started after 07:2x UTC: LangMem 20, MemoryOS 14, A-MEM 6, Mem0 Platform OFF 6 (P04–P06). Survival table n reflects this.
6. **Mem0 Platform quota stop and resume.** The Free-plan quota (1,000 retrievals/month) counts `get_all` as well as searches (AUDIT.md addendum). It was exhausted at 624 searches + 377 `get_all` (~07:3x UTC); decay OFF P04 retrieval failed mid-run. After the PI connected an org LLM key in Mem0 (~07:42 UTC), runs resumed. From then on Mem0's server-side extraction ran under that key (may change the Platform's extraction model for decay OFF P04–P06; not observable).
7. **False stop-rule trigger.** The runner's search tally counted its own ledger twice (relative vs absolute path) and stopped decay OFF P04 at a reported 902 (true 676). Fixed (commit in branch history) and resumed. Decay OFF P04 retrieval ran 3 attempts (108 practice searches; only the last, complete attempt is analysed, on a fresh user_id).
8. **Delayed tests**: all 12 within the 2 h ± 10 min window (max lateness 112 s; none flagged).
9. **Concurrency**: the decay-ON delayed tests ran in a watcher process concurrently with the sequential Platform runs (amendment 2). LangMem P09–P10 ran in a second LangMem process (still ≤ 3 local processes at once).
10. **Judge** was run on all 144 complete runs after the runs finished (some cached from an earlier pass on the then-complete runs; same prompt and model).
