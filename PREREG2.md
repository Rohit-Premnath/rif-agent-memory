# PREREG2: Pilot 2, a fair test of Mem0 Platform Memory Decay

Status: **pre-registered before any pilot-2 run.** Written 2026-11-30 and committed on branch `pilot2` (from `pilot` at 042c759) before any
smoke or design run. PREREG.md and RESULTS.md (pilot 1) are unchanged. Any later change is added as a dated amendment at the top of this file,
saying whether it was made before or after data were seen.

## 1. Question and why a second pilot

Pilot 1 found no RIF on Mem0 Platform with decay ON (ret@6 RIF 0.028 [-0.063, 0.111], identical to decay OFF). That test was weak for decay:
practice reads used k = 3 (so Rp- items were often reinforced too), practice wrote the exchange back as new memories, the delayed test came only
2 h after practice (inside the docs' "touched today" band), an immediate final test touched every memory before the delayed one, and logs kept only
the top-10 of each list. Pilot 2 removes each of these: **search-only practice at top_k = 1, no write-back, no immediate test, delays of 1, 3 and
7 days, each persona tested once, and the full ranked list logged.**

## 2. Prediction (stated by the PI, 2026-11-30)

- **H1.** With decay ON, RIF = recall(Nrp) − recall(Rp-) on ret@3 (distinct facts) is **> 0 at the 3-day and/or the 7-day delay.**
- **H2.** With decay OFF, there is **no difference** between Nrp and Rp- at any delay.

Decision rules (fixed now):
- H1 is supported if the 95% bootstrap CI of decay-ON RIF excludes 0 on the positive side at 72 h or at 168 h. Because two delays are tested
  for H1, the 97.5% CI (Bonferroni over the 2 delays) is also reported; the claim is called "robust to the two-delay correction" only if that CI also excludes 0.
- H2 is "consistent with the data" if the 95% CI of decay-OFF RIF includes 0 at all three delays. A CI that includes 0 does not show equivalence;
  this is stated wherever H2 is reported, with the CI width.
- The decay effect itself is the ON − OFF difference in RIF (same personas in both arms, paired bootstrap). It is reported per delay as a secondary result.
- With 6 personas per cell this is still a pilot: effect sizes and CIs are the deliverable; no claim is made from p-values.

## 3. Systems and projects

| Arm | Mem0 project | project_id | decay (set, read back 2026-11-30 18:17 UTC) |
|---|---|---|---|
| `on` | `rif-p2-decay-on` | `proj_wPBHdB2jkCclM4oYSANjYcScUBchge49KdkONuJr` | true / true |
| `off` | `rif-p2-decay-off` | `proj_uKlJGwSJLOUIpYbox94IQ748ot2y8br4WuBjZQE4` | false / false |

- Both projects were created fresh for pilot 2 by `scripts/p2_setup.py` via the management API (log: `audit/p2_setup.json`, result:
  `config/p2_projects.json`). All other project settings read back identical (memory_depth "1", version "v1", enable_graph false, multilingual false,
  no custom instructions/categories/prompts, summary_batch_size 15).
- Both projects are in the same Mem0 org, so server-side extraction uses the same org LLM key (an org-level setting; it cannot be read through the API).
- One API key per project, read from `MEM0_API_KEY_P2_ON` / `MEM0_API_KEY_P2_OFF` (never written to disk or logs). Before every study run the runner
  checks that each key's `/v1/ping/` project_id equals the arm's project and that decay reads back as expected; the decay flag is read back again
  at the start of each run and of each final test and stored in the run file.
- API calls: plain HTTPS to the same endpoints the mem0ai 2.2.1 `MemoryClient` uses: add `POST /v3/memories/add/` with
  `{messages: [user, assistant], user_id}`, search `POST /v3/memories/search/` with `{query, filters: {user_id}, top_k}` and no other options
  (Platform defaults for rerank/threshold). Each run gets a fresh `user_id` (`p2-<arm>-<persona>-<UTC timestamp>`).

## 4. Stimuli

`stimuli/pilot2.json`, built by `scripts/make_stimuli_p2.py` (seed 20261201, no LLM) with the pilot-1 generator (`scripts/make_stimuli.py`: the same
8 categories × 6 cue templates, name syllables and filters). New personas **P11–P28** (18); every invented name differs from all 480 pilot-1 names
(no substring overlap in either direction) and from every other pilot-2 name (864 unique names). Personas come in 9 complementary pairs (the two
halves of the 8 categories). In each persona: 4 practised categories × 3 practised items = **12 Rp+**, the other 3 items of those categories =
**12 Rp-**, 4 unpractised categories × 6 = **24 Nrp**. Study order, practice order per round and test category order are shuffled per persona.

Delay assignment (pairs drawn at random under the seed; each delay gets 3 complementary pairs, so every category is practised in exactly 3 of its 6 personas):

| Delay | Personas |
|---|---|
| 1 day (24 h) | P15, P16, P23, P24, P27, P28 |
| 3 days (72 h) | P17, P18, P19, P20, P25, P26 |
| 7 days (168 h) | P11, P12, P13, P14, P21, P22 |

Each persona runs **once in each arm** at its delay (18 personas × 2 arms = **36 runs**; 6 personas per delay per arm). A separate smoke persona
**S01** (new names, not in the design) is used only for the smoke test (§10).

## 5. Procedure per run (`scripts/run_p2.py`)

1. **Study.** The 48 facts in the persona's study order, one add each: user = the fact (e.g. "My dog is named Rikraistux."), assistant =
   "Got it, I'll remember that.". Then poll every add's event (`GET /v1/event/<id>/`, not a retrieval) until each is SUCCEEDED/FAILED
   (timeout 20 min). **No get_all and no read of any kind.**
2. **Stored gate.** The stored texts are rebuilt from the event results (ADD/UPDATE/DELETE operations applied in event order). All 48 targets must
   appear (case-insensitive substring). If not, the run is marked `failed_gate`, nothing further is done with that user_id, and the run is repeated once
   with a fresh user_id. A persona that fails twice in an arm is reported and not replaced. (A failed gate costs no retrievals.)
3. **Retrieval practice (search only).** 3 rounds × the 12 Rp+ items (order shuffled per round). Each trial is one search, query
   "About {category label}: what is my {cue} called?", **top_k = 1**. No answer is generated and nothing is written back. The returned id, text,
   score and score_breakdown are logged; a trial is flagged when the returned memory is not the target (id not among the target's memory ids and
   target name not in the text). Flagged trials are kept (intention-to-treat) and reported.
4. **Delay.** Nothing touches the user's memories until the final test. Due time = end of practice + 24 / 72 / 168 h.
5. **Final test (once).** At or after the due time: for each category in the persona's test order, one search, query "List everything you remember
   about {category label}.", **top_k = 50**, no answer, no write. The full returned list is logged (rank, id, text, score, score_breakdown,
   created/updated). Platform defaults apply, so a list may be shorter than the 48 stored memories; its length is logged.
6. **End-of-run snapshot** (after all measurement): `GET /v1/memories/<id>/` for every memory id seen in the event log or the test lists.

There is **no restudy arm, no distractor phase, no immediate test and no answer layer** in pilot 2.

## 6. Logging (fixes from RESULTS_REANALYSIS.md)

1. **Full ranked lists** at the final test (top_k = 50 ≥ the 48 stored facts), with scores and score breakdowns.
2. **Stored-text snapshot after study**: the event-derived store (every memory id and text), plus each add's raw event results, status, latency and timestamps.
3. **Timestamps for every phase** (study adds start/end, event wait end, practice start/end, test start/end, snapshot) and for every trial and test query.
4. **Stored-text snapshot after practice: read-free.** Practice issues no writes, so the store after practice is the event-derived store after study;
   the run file records this snapshot and that 0 adds were issued since study. The store is not read between practice and test, because any read of
   every memory (get_all, or a GET per memory id) could count as an "access" under decay and refresh every item equally, which would erase the very
   contrast being tested. The full store text at test time is the top_k = 50 test lists, and the end-of-run snapshot (§5.6) records the final state.
   *(Open for the PI: if a read-based snapshot after practice is wanted instead, it is added as an amendment before any run.)*
5. Every Mem0 and OpenAI HTTP call goes to `runs_p2/api_calls.jsonl` (`rif/apilog.py`): time, run, phase, endpoint, status, and now also whether
   the call counts toward the Mem0 retrieval quota and the `x-quota-*` headers Mem0 returns (limit, remaining, event type, reset).

## 7. Timing window

A final test is **in window** if it starts between its due time and **due + 2 h**. It never starts early (the runner refuses). A test that starts
later is still run, flagged with its lateness, reported, and excluded from the primary tables. Delayed tests are run by one-shot scheduled cloud
sessions created after the study phase (one per delay group, at the group's last due time + 10 min, plus a backup 1 h later); each runs
`scripts/run_p2.py due`, which runs every due test and is safe to run twice. Run files are committed and pushed to `pilot2` after the study phase so
a fresh session can resume. Any test that would miss its window is reported to the PI as soon as it is known.

Run order: personas grouped by delay (24 h group, then 72 h, then 168 h), each persona's two arms concurrently, so ON and OFF of a persona finish
practice within minutes of each other and a group's due times span under ~1 h.

## 8. Measures and analysis (`analysis/analyze_p2.py`, written and tested on mock data before any run)

For each item, the final-test list of its category is collapsed into **distinct facts** exactly as in `analysis/reanalysis.py`: walking the list,
an entry's keys are every persona target it matches (case-insensitive substring, or rapidfuzz partial_ratio ≥ 90, as in pilot 1); an entry whose
keys were all seen before is a copy and takes no rank; otherwise it takes the next distinct rank.

- **Primary: ret@3 (distinct)** = the item's distinct rank ≤ 3 (0 if absent).
- **Secondary: MRR (distinct)** = 1 / distinct rank (0 if absent).
- Per persona: mean over items of Rp+ (12), Rp- (12), Nrp (24). **RIF = Nrp − Rp-** (positive = forgetting); facilitation = Rp+ − Nrp (reported).
- Cells: arm × delay (6 personas each), and each arm pooled over delays (18; secondary).
- ON − OFF difference in RIF per delay and pooled, paired over personas (secondary).
- Inference: 95% percentile bootstrap over personas, 10,000 resamples, seed 20261129 (as pilot 1), with the 97.5% interval also reported for RIF.
- Primary tables use in-window runs only; all runs are reported in a descriptive table.
- **Exploratory (labelled so):** ret@3 with every Rp+ entry removed from the list before ranking (separates "Rp+ items now outrank Rp- items"
  from Rp- items falling below Nrp); practice top-1 hit rate per round and arm; mean score of the matching entry by class at test; list lengths.

Note for interpretation, stated in advance: each practised category has 3 Rp+ and 3 Rp- items, so if decay ON lifts Rp+ to ranks 1–3 of their
category query, Rp- ret@3 falls mechanically. That is a RIF-like ranking effect (competition), not necessarily a loss of Rp- strength; the
exploratory Rp+-removed analysis is there to tell the two apart.

**Pre-specified checks** before reporting: Nrp at ceiling (≥ 0.98) or floor (≤ 0.02) is flagged; any cell with |RIF| ≥ 0.5, or all 6 personas
sharing the sign of a non-zero RIF, gets 3 personas' raw lists inspected by hand; request counts per phase are checked against the protocol
(48 adds, 36 practice searches, 8 test searches per run); no target appears in another persona's stimuli or in a practice question of another item.

RESULTS2.md will hold numbers only (tables, plots, deviations), no interpretation.

## 9. Budget and stop rules

- **Mem0 Platform retrievals: stop at 2,500 in total for pilot 2**, counting searches **and** get_all/list calls (and every attempt that reaches
  Mem0, including refused ones), summed over every pilot-2 ledger (`runs_p2*/api_calls.jsonl`). The runner checks before every search.
  Also stop if Mem0 reports fewer than 50 remaining (`x-quota-remaining`) or refuses with a retrieval-limit 429.
- Planned use: 36 runs × (36 practice + 8 test) = **1,584**, plus the smoke test 2 × 44 = **88**: **1,672**, leaving 828 for re-runs.
- Quota at registration (2026-11-30 ~18:17 UTC, from the `x-quota-*` headers of one probe search): **limit 10,000/month, 8,626 remaining,
  reset 2026-12-29 00:00 UTC.** (`/v1/stats/` still reports `total_retrieval_events_limit: 1000` and 1,373 used; the enforced limit is the header's.)
  The 7-day tests fall before the reset.
- **OpenAI: stop at $10** of spend recorded in the ledger. Pilot 2's own code makes no OpenAI calls (no answer generation, no judge), so the expected
  ledger spend is $0. Mem0's server-side extraction runs on the org LLM key inside Mem0 and is **not visible** to the ledger; the PI checks it in
  the OpenAI usage dashboard.
- Transient errors (429 without a quota message, 5xx, timeouts): exponential back-off, up to 7 tries, then the run stops and is resumed.

## 10. Smoke test (before the design runs; excluded from analysis)

Persona S01 in each arm, in `runs_p2_smoke/`, with delay 0 (final test right after practice). Passes if: both keys map to the right projects and
decay reads back true/false; all 48 facts pass the gate; 36 practice and 8 test searches are logged with quota headers; test lists are returned with
scores. Reported but not pass criteria: practice top-1 hit rate, test list lengths (whether the Platform returns all 48 at top_k = 50), and the
Rp+ score change across practice rounds in ON vs OFF. If the smoke test shows a protocol problem, the fix is added as an amendment before any design run.

## 11. Known limitations

- Mem0's decay mechanism is not documented in detail (what counts as an access, how scores change with days since access); the Platform server
  version and extraction model are not pinned or observable.
- Only reads by search are known to reinforce; whether `GET /v1/memories/<id>/` or event polling counts is unknown, which is why no read happens
  between practice and the final test.
- 6 personas per cell gives wide CIs. Within-arm comparisons across delays are between different personas.
- Practice at top_k = 1 reinforces whatever is returned; flagged trials mean a non-target (possibly an Rp- item) was reinforced instead.
