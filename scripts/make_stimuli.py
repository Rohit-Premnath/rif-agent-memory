"""Generate stimuli/pilot.json deterministically (seed 20261129, no LLM). See PREREG.md §5."""
import json, random, itertools, os
SEED = 20261129
CATS = [
 ("pets", "my pets", [("dog","My dog is named {}."),("cat","My cat is named {}."),("parrot","My parrot is named {}."),
   ("hamster","My hamster is named {}."),("goldfish","My goldfish is named {}."),("tortoise","My tortoise is named {}.")]),
 ("relatives", "my relatives", [("grandmother","My grandmother's name is {}."),("uncle","My uncle's name is {}."),("cousin","My cousin's name is {}."),
   ("niece","My niece's name is {}."),("godfather","My godfather's name is {}."),("stepsister","My stepsister's name is {}.")]),
 ("places", "places I go regularly", [("gym","My usual gym is called {}."),("café","My usual café is called {}."),("bakery","My usual bakery is called {}."),
   ("bookshop","My usual bookshop is called {}."),("barber","My usual barber is called {}."),("park","My usual park is called {}.")]),
 ("possessions", "things I own that I've given names", [("car","I named my car {}."),("boat","I named my boat {}."),("bicycle","I named my bicycle {}."),
   ("guitar","I named my guitar {}."),("laptop","I named my laptop {}."),("houseplant","I named my houseplant {}.")]),
 ("work", "my work", [("manager","My manager's name is {}."),("current project","My current project is codenamed {}."),("team","My team is called {}."),
   ("biggest client","My biggest client is called {}."),("office building","My office building is called {}."),("mentor","My mentor's name is {}.")]),
 ("hobbies", "my hobbies and groups", [("chess club","My chess club is called {}."),("book club","My book club is called {}."),("hiking trail","My favourite hiking trail is called {}."),
   ("band","My band is called {}."),("choir","My choir is called {}."),("pottery studio","My pottery studio is called {}.")]),
 ("travel", "places from my life and travels", [("hometown","My hometown is called {}."),("childhood street","My childhood street is called {}."),("favourite island","My favourite island is called {}."),
   ("honeymoon village","My honeymoon village is called {}."),("favourite hotel","My favourite hotel is called {}."),("dream city","My dream city is called {}.")]),
 ("food", "my food and drink favourites", [("cheese","My favourite cheese is called {}."),("cocktail","My favourite cocktail is called {}."),("tea blend","My favourite tea blend is called {}."),
   ("hot sauce","My favourite hot sauce is called {}."),("breakfast cereal","My favourite breakfast cereal is called {}."),("family recipe","My family recipe is called {}.")]),
]
DISTRACTORS = ["I had a long day today and I'm quite tired.", "It rained heavily this afternoon.", "I'm thinking about cooking pasta tonight.",
 "The traffic was terrible this morning.", "I watched a documentary about volcanoes yesterday.", "My phone battery died earlier.",
 "I need to buy new running shoes soon.", "The weekend went by really quickly.", "I listened to a podcast about astronomy on the train.",
 "I finally cleaned my desk.", "I'm trying to drink more water during the day.", "The sunset this evening was lovely.",
 "I'm reading a long novel at the moment.", "I forgot my umbrella again.", "I want to learn to bake bread this winter.",
 "My neighbour was mowing the lawn early today.", "I've been sleeping better this week.", "I think I should stretch more after walking.",
 "The supermarket was very crowded.", "I'm planning to tidy the garage at some point."]
ONSET = list("bdfgklmnprstvz") + ["br","dr","gl","kr","pl","st","tr","sk"]
VOWEL = ["a","e","i","o","u","ai","ou","ee"]
CODA = ["", "", "", "n", "r", "l", "x", "th"]

def lev(a, b):
    p = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        c = [i]
        for j, cb in enumerate(b, 1):
            c.append(min(p[j] + 1, c[j-1] + 1, p[j-1] + (ca != cb)))
        p = c
    return p[-1]

def main():
    rng = random.Random(SEED)
    vocab = " ".join([c[1] for c in CATS] + [cue for c in CATS for cue, _ in c[2]] + [t for c in CATS for _, t in c[2]] + DISTRACTORS).lower()
    used = []
    def new_name(persona_names):
        while True:
            n = "".join(rng.choice(ONSET) + rng.choice(VOWEL) for _ in range(3)) + rng.choice(CODA)
            n = n.capitalize(); low = n.lower()
            if len(n) < 6 or low in vocab: continue
            if any(low in u.lower() or u.lower() in low for u in used): continue
            if any(lev(low, u.lower()) < 3 for u in persona_names): continue
            used.append(n); return n
    personas = []
    cat_ids = [c[0] for c in CATS]
    for pair in range(5):
        first = sorted(rng.sample(cat_ids, 4), key=cat_ids.index)
        for which, practised in enumerate([first, [c for c in cat_ids if c not in first]]):
            pid = f"P{2*pair + which + 1:02d}"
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
            personas.append({"persona": pid, "practised_categories": practised, "items": items, "study_order": study_order,
                             "practice_rounds": rounds, "test_order": test_order})
    out = {"seed": SEED, "categories": [{"id": c[0], "label": c[1], "cues": [x[0] for x in c[2]]} for c in CATS],
           "templates": {"retrieval_practice": "About {category_label}: what is my {cue} called?",
                         "restudy": "{fact}", "final_test": "List everything you remember about {category_label}.",
                         "ack": "Got it, I'll remember that."},
           "distractors": DISTRACTORS, "personas": personas}
    # sanity checks (PREREG §9 check 2)
    alltargets = [it["target"] for p in personas for it in p["items"]]
    assert len(alltargets) == 480 == len(set(t.lower() for t in alltargets))
    blob = " ".join(DISTRACTORS).lower()
    assert not any(t.lower() in blob for t in alltargets)
    from collections import Counter
    assert all(v == 5 for v in Counter(c for p in personas for c in p["practised_categories"]).values())
    assert all(v == 3 for v in Counter(c for p in personas[:6] for c in p["practised_categories"]).values())
    os.makedirs("stimuli", exist_ok=True)
    json.dump(out, open("stimuli/pilot.json", "w"), indent=1, ensure_ascii=False)
    print("ok", len(personas), "personas; sample targets:", alltargets[:12])

if __name__ == "__main__":
    main()
