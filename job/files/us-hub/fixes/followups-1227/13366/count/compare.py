"""Before #13366, main, the repair and the law. Prints counts, sums and at most 160 homes."""
import collections, datetime, json, sys

import homes, law

before, main, new, dated = (json.load(open(p)) for p in sys.argv[1:5])
E = 0.006


def own(R, i, h):
    return sum(sum(R[f"m{j}_{i}"]["wic"]) for j in range(len(h["mothers"])))


def table(title, rows):
    """rows: (old amount, new amount, law)"""
    c, up, down, most = collections.Counter(), 0, 0, 0
    for a, b, l in rows:
        d = abs(b - l) - abs(a - l)
        c["same amount" if abs(a - b) <= E else "nearer" if d < -E else "further" if d > E else "as far"] += 1
        c["right old"] += abs(a - l) <= 0.02
        c["right new"] += abs(b - l) <= 0.02
        c["right old, wrong new"] += abs(a - l) <= 0.02 < abs(b - l)
        up, down, most = up + max(0, -d), down + max(0, d), max(most, d)
    print(f"  {title}: {len(rows)} homes | nearer {c['nearer']} by ${up:,.0f} | further {c['further']} by ${down:,.0f}, at most ${most:,.2f} | as far {c['as far']} | same amount {c['same amount']} | right: old {c['right old']} new {c['right new']}, right before and wrong now {c['right old, wrong new']}")


H = homes.random_homes()
one_jan = datetime.date(2026, 1, 1)
days = lambda m: (one_jan - datetime.date(*m["end"])).days
WHEN = {"every home": lambda h: True,
        "under 60 days on January 1, 2026 (every mother)": lambda h: all(0 <= days(m) < 60 for m in h["mothers"]),
        "one mother, ended before November 3, 2025": lambda h: len(h["mothers"]) == 1 and days(h["mothers"][0]) >= 60,
        "one mother, ended in January or February 2026": lambda h: len(h["mothers"]) == 1 and h["mothers"][0]["end"][:2] in ((2026, 1), (2026, 2)),
        "one mother, ended from March to September 2026": lambda h: len(h["mothers"]) == 1 and h["mothers"][0]["end"] >= (2026, 3, 1),
        "one mother, all year": lambda h: len(h["mothers"]) == 1 and h["mothers"][0]["kind"] == "all year",
        "one mother, some months": lambda h: len(h["mothers"]) == 1 and h["mothers"][0]["kind"] == "some months",
        "one mother, not at all": lambda h: len(h["mothers"]) == 1 and h["mothers"][0]["kind"] == "not at all",
        "two mothers": lambda h: len(h["mothers"]) == 2}
A = {k: [own(R["random"], i, h) for i, h in enumerate(H)] for k, R in (("before", before), ("main", main), ("repair", new), ("repair, date entered", dated))}
L = {"postpartum months only": [law.home(h, False) for h in H], "with the months of pregnancy": [law.home(h, True) for h in H]}
print("HOMES", len(H), "| with any amount: before", sum(a > 0 for a in A["before"]), "main", sum(a > 0 for a in A["main"]), "repair", sum(a > 0 for a in A["repair"]))
print("SUMS", {k: round(sum(v)) for k, v in A.items()}, {k: round(sum(v)) for k, v in L.items()})
print("DISTANCE FROM THE LAW, sum", {l: {k: round(sum(abs(a - b) for a, b in zip(v, x))) for k, v in A.items()} for l, x in L.items()})
for l, x in L.items():
    for old, now in (("before", "main"), ("before", "repair"), ("main", "repair"), ("before", "repair, date entered"), ("main", "repair, date entered")):
        print(f"##### LAW: {l} | {old} -> {now}")
        for w, test in WHEN.items():
            pick = [i for i, h in enumerate(H) if test(h)]
            table(w, [(A[old][i], A[now][i], x[i]) for i in pick])
print("##### BY MONTH in which the pregnancy ended, one mother: main -> repair")
for l, x in L.items():
    for e in homes.ENDS:
        table(f"{l}, {e[0]}-{e[1]:02d}", [(A["main"][i], A["repair"][i], x[i]) for i, h in enumerate(H) if len(h["mothers"]) == 1 and h["mothers"][0]["end"][:2] == e])
print("##### HER OWN INFANT PLACED IN THE COURSE OF THE YEAR, pregnancy ended October to December 2025")
P = homes.placed()
B = {k: [own(R["placed"], i, h) for i, h in enumerate(P)] for k, R in (("before", before), ("main", main), ("repair", new), ("repair, date entered", dated))}
x = [law.home(h, False) for h in P]
for old, now in (("before", "repair"), ("main", "repair"), ("main", "repair, date entered")):
    table(f"{old} -> {now}", list(zip(B[old], B[now], x)))
print("##### CONTROLS, no date: any month's category or amount that differs between main and the repair")
C = homes.controls()
for kind in dict.fromkeys(h["control"] for h in C):
    ids = [i for i, h in enumerate(C) if h["control"] == kind]
    keep = {n for n in main["controls"] if int(n.split("_")[1]) in set(ids)}
    print(" ", kind, len(ids), "homes, people that differ:", sum(main["controls"][n] != new["controls"][n] for n in keep))
others = [n for g in ("random", "placed") for n in main[g] if not n.startswith("m") and main[g][n] != new[g][n]]
print("infants and children whose result differs:", len(others))
shown = 0
for l, x in L.items():
    for old in ("before", "main"):
        lose = sorted(((abs(A["repair"][i] - x[i]) - abs(A[old][i] - x[i]), i) for i in range(len(H))), reverse=True)
        for d, i in [v for v in lose if v[0] > E][:40]:
            h = H[i]
            shown += 1
            print("FURTHER", l, "| against", old, f"| by {d:.2f} | before {A['before'][i]:.2f} main {A['main'][i]:.2f} repair {A['repair'][i]:.2f} with date {A['repair, date entered'][i]:.2f} law {x[i]:.2f} |", h["state"], "child" if h["child"] is not None else "", [(m["age"], m["wages"], "%d-%02d-%02d" % m["end"], m["kind"], (m["months"][0], m["months"][-1]) if m["months"] else ()) for m in h["mothers"]])
print("DONE", shown)
