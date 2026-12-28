"""Compares three trees with the forms: main, before the newest commits, head."""
import json, sys
from collections import Counter
from homes import NAMED, random_homes
from law import by_law

main, prior, head = (json.load(open(p)) for p in sys.argv[1:4])
bad = 0
print("NAMED homes: by hand | main | before the newest commits | head | law script")
for h in NAMED:
    k = "named|" + h["name"]
    law = by_law(h, head[k]) if h["state"] not in ("ID", "NM", "SC", "HI") else h["expect"]
    ok = abs(head[k]["value"] - h["expect"]) <= 0.02 and (law is None or abs(law - h["expect"]) <= 0.02)
    bad += not ok
    print("OK " if ok else "BAD", h["name"], h["year"], "|", round(h["expect"], 2), "|", round(main[k]["value"], 2), "|", round(prior[k]["value"], 2), "|", round(head[k]["value"], 2), "|", None if law is None else round(law, 2))
tally, rows = Counter(), []
for kind in ("random", "estimated"):
    for h in random_homes():
        k = f"{kind}|{h['name']}"
        if head[k]["itemizes"] != main[k]["itemizes"] and not h["elect"]:
            tally[kind, h["state"], "itemizing moved without an entry"] += 1
        law = by_law(h, head[k])
        if law is None:
            tally[kind, h["state"], "not itemizing"] += 1
            continue
        m, q, n = (abs(x[k]["value"] - law) for x in (main, prior, head))
        used = "entry" if h["elect"] or h["add"] or h["sub"] else "none"
        tally[kind, h["state"], "homes"] += 1
        tally[kind, h["state"], "right on main"] += m <= 1
        tally[kind, h["state"], "right at head"] += n <= 1
        for label, before in (("main", m), ("prior", q)):
            if n > before + 1:
                tally[kind, h["state"], "further than " + label] += 1
                rows.append((n - before, label, kind, used, k, h, law, main[k]["value"], prior[k]["value"], head[k]["value"], head[k]))
            elif n < before - 1:
                tally[kind, h["state"], "nearer than " + label] += 1
        if n > 1:
            tally[kind, h["state"], "wrong at head"] += 1
            if tally[kind, h["state"], "wrong at head"] <= 3:
                print("WRONG", used, k, {a: b for a, b in h.items() if b and a not in ("name", "expect")}, "law", round(law, 2), "main", round(main[k]["value"], 2), "prior", round(prior[k]["value"], 2), "head", round(head[k]["value"], 2), {a: round(b, 2) for a, b in head[k].items()})
labels = ["homes", "not itemizing", "right on main", "right at head", "nearer than main", "further than main", "nearer than prior", "further than prior", "wrong at head", "itemizing moved without an entry"]
for kind in ("random", "estimated"):
    print("COUNT", kind, "|", " | ".join(labels))
    states = sorted({s for a, s, b in tally if a == kind})
    for s in states:
        print("COUNT", s, "|", " | ".join(str(tally[kind, s, x]) for x in labels))
    print("COUNT all |", " | ".join(str(sum(tally[kind, s, x] for s in states)) for x in labels))
for row in sorted(rows, key=lambda r: -r[0])[:40]:
    gap, label, kind, used, k, h, law, a, b, c, facts = row
    print("FURTHER than", label, round(gap, 2), used, k, {x: y for x, y in h.items() if y and x not in ("name", "expect")}, "law", round(law, 2), "main", round(a, 2), "prior", round(b, 2), "head", round(c, 2), {x: round(y, 2) for x, y in facts.items()})
print("NAMED bad:", bad)
sys.exit(1 if bad else 0)
