"""Pilot 2 stimuli: stimuli/pilot2.json, deterministic (seed 20261201, no LLM). See PREREG2.md §4.
Same generator as pilot 1 (scripts/make_stimuli.py: categories, cue templates, name syllables, filters);
new personas P11-P28 whose invented names differ from every pilot-1 name (no substring overlap either way).
18 personas = 9 complementary pairs (pair = the two halves of the 8 categories). Pairs are assigned to delays
(1 d / 3 d / 7 d) 3 pairs per delay, at random under the seed. Practice: 4 categories x 3 items (Rp+), 3 rounds."""
import json, os, random, sys
from collections import Counter
sys.path.insert(0, os.path.dirname(__file__))
from make_stimuli import CATS, ONSET, VOWEL, CODA, DISTRACTORS, lev
SEED = 20261201
DELAYS_H = [24, 72, 168]

def main():
    rng = random.Random(SEED)
    pilot1 = json.load(open("stimuli/pilot.json"))
    used = [it["target"] for p in pilot1["personas"] for it in p["items"]]
    vocab = " ".join([c[1] for c in CATS] + [cue for c in CATS for cue, _ in c[2]] + [t for c in CATS for _, t in c[2]] + DISTRACTORS).lower()
    def new_name(persona_names):
        while True:
            n = "".join(rng.choice(ONSET) + rng.choice(VOWEL) for _ in range(3)) + rng.choice(CODA)
            n = n.capitalize(); low = n.lower()
            if len(n) < 6 or low in vocab: continue
            if any(low in u.lower() or u.lower() in low for u in used): continue
            if any(lev(low, u.lower()) < 3 for u in persona_names): continue
            used.append(n); return n
    cat_ids = [c[0] for c in CATS]
    pair_delays = [d for d in DELAYS_H for _ in range(3)]; rng.shuffle(pair_delays)
    personas = []
    for pair in range(9):
        first = sorted(rng.sample(cat_ids, 4), key=cat_ids.index)
        for which, practised in enumerate([first, [c for c in cat_ids if c not in first]]):
            pid = f"P{11 + 2*pair + which:02d}"
            names, items = [], []
            for cid, label, cues in CATS:
                rp = sorted(rng.sample(range(6), 3)) if cid in practised else []
                for idx, (cue, tmpl) in enumerate(cues):
                    t = new_name(names); names.append(t)
                    cls = ("Rp+" if idx in rp else "Rp-") if cid in practised else "Nrp"
                    items.append({"item_id": f"{pid}_{cid}_{idx}", "category": cid, "category_label": label, "cue": cue,
                                  "target": t, "fact": tmpl.format(t), "class": cls})
            study_order = [it["item_id"] for it in items]; rng.shuffle(study_order)
            rpp = [it["item_id"] for it in items if it["class"] == "Rp+"]
            rounds = []
            for _ in range(3):
                r = rpp[:]; rng.shuffle(r); rounds.append(r)
            test_order = cat_ids[:]; rng.shuffle(test_order)
            personas.append({"persona": pid, "pair": pair + 1, "delay_h": pair_delays[pair], "practised_categories": practised,
                             "items": items, "study_order": study_order, "practice_rounds": rounds, "test_order": test_order})
    # smoke-test persona S01 (excluded from analysis): drawn after the 18 design personas so they are unaffected
    first = sorted(rng.sample(cat_ids, 4), key=cat_ids.index); names, items = [], []
    for cid, label, cues in CATS:
        rp = sorted(rng.sample(range(6), 3)) if cid in first else []
        for idx, (cue, tmpl) in enumerate(cues):
            t = new_name(names); names.append(t)
            items.append({"item_id": f"S01_{cid}_{idx}", "category": cid, "category_label": label, "cue": cue, "target": t,
                          "fact": tmpl.format(t), "class": ("Rp+" if idx in rp else "Rp-") if cid in first else "Nrp"})
    so = [it["item_id"] for it in items]; rng.shuffle(so); rpp = [it["item_id"] for it in items if it["class"] == "Rp+"]
    rounds = [rng.sample(rpp, len(rpp)) for _ in range(3)]; to = cat_ids[:]; rng.shuffle(to)
    smoke = {"persona": "S01", "pair": 0, "delay_h": 0, "practised_categories": first, "items": items, "study_order": so,
             "practice_rounds": rounds, "test_order": to}
    out = {"seed": SEED, "generator": "scripts/make_stimuli_p2.py (pilot-1 generator scripts/make_stimuli.py, new seed and personas)",
           "categories": [{"id": c[0], "label": c[1], "cues": [x[0] for x in c[2]]} for c in CATS],
           "templates": {"retrieval_practice": "About {category_label}: what is my {cue} called?",
                         "final_test": "List everything you remember about {category_label}.", "ack": "Got it, I'll remember that."},
           "personas": personas, "smoke_personas": [smoke]}
    allt = [it["target"] for p in personas + [smoke] for it in p["items"]]
    p1 = [it["target"].lower() for p in pilot1["personas"] for it in p["items"]]
    assert len(allt) == 912 == len({t.lower() for t in allt})
    assert not any(a.lower() in b or b in a.lower() for a in allt for b in p1)
    for d in DELAYS_H:
        ps = [p for p in personas if p["delay_h"] == d]
        assert len(ps) == 6 and all(v == 3 for v in Counter(c for p in ps for c in p["practised_categories"]).values())
    for p in personas:
        assert Counter(it["class"] for it in p["items"]) == {"Rp+": 12, "Rp-": 12, "Nrp": 24}
        assert len(p["study_order"]) == 48 and all(len(r) == 12 for r in p["practice_rounds"])
    json.dump(out, open("stimuli/pilot2.json", "w"), indent=1, ensure_ascii=False)
    for d in DELAYS_H: print(d, "h:", [p["persona"] for p in personas if p["delay_h"] == d])
    print("ok; sample targets:", allt[:8])

if __name__ == "__main__":
    main()
