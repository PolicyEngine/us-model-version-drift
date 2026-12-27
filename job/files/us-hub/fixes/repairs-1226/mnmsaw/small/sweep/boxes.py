"""boxes.py MAIN BEFORE NOW : counts by group and kind, and at most 200 losers. Main, the pull request before this step, and this commit."""
import collections, json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import hand

main, before, now = (json.load(open(p)) for p in sys.argv[1:4])
for a, b, c in zip(main["named"], before["named"], now["named"]):
    print("NAMED", a[1], a[0], "| year: main", a[2], "before", b[2], "now", c[2], "| persons now", c[3], "ssi", c[4])
data = [{(y, e): (aid, ssi) for y, e, aid, ssi in d["sweep"]} for d in (main, before, now)]
GROUPS = {"first": (0, 1), "ssi": (2, 3), "shared": (4, 5), "late": (6, 7), "twins": (8,)}
losers, step, total = [], [], collections.Counter()
for name, es in GROUPS.items():
    n = collections.Counter(); kinds = collections.defaultdict(collections.Counter); most = collections.defaultdict(lambda: [0.0, 0.0])
    for (y, e), (aid, ssi) in sorted(data[2].items()):
        if e not in es: continue
        old, was = data[0][y, e], data[1][y, e]; at = 0
        assert max(abs(a - b) for a, b in zip(old[1], ssi)) < .02 and was[1] == ssi, (y, e)
        for kind, people in hand.homes_of(y, e):
            k = len(people); a, h, b = (sum(d[at:at + k]) for d in (old[0], was[0], aid)); x = ssi[at:at + k]; at += k
            if e == 5 and y < 2018 and "own lease" in kind: n["false entry before 2018, left out"] += 1; continue
            L = hand.law(kind, people, y, x); key = kind + (" (entered)" if e in (1, 3, 5, 7) else ""); t = kinds[key]
            n["households"] += 1; t["n"] += 1
            if L is None or L == "gross": n["not compared"] += 1; t["not compared"] += 1; n["not compared, aid now"] += b > 0; continue
            d0, dh, d1 = abs(a - L), abs(h - L), abs(b - L); r0, r1 = d0 < .6, d1 < .6
            box = "both" if r0 and r1 else "only now" if r1 else "only main" if r0 else "neither"
            far = d1 > d0 + .1; n[box] += 1; t[box] += 1; n["further"] += far; t["further"] += far; n["moved"] += abs(a - b) > .1
            most[key][0] = max(most[key][0], d1 - d0); most[key][1] = max(most[key][1], d1)
            if far: losers.append((key, y, round(a, 2), round(b, 2), round(L, 2), people))
            if abs(h - b) > .1: n["moved by this step"] += 1; t["step"] += 1; t["step nearer"] += d1 < dh - .1; t["step further"] += d1 > dh + .1; step.append((key, y, round(a, 2), round(h, 2), round(b, 2), round(L, 2)))
    print(f"\n#### {name}:", dict(n)); total.update(n if name != "twins" else {})
    for key, t in kinds.items():
        print(f"  {key:62} n {t['n']:4} both {t['both']:4} only now {t['only now']:4} only main {t['only main']:3} neither {t['neither']:4} further {t['further']:3} (max {most[key][0]:8.2f}) off now {most[key][1]:8.2f} not compared {t['not compared']:3} | this step {t['step']:3} nearer {t['step nearer']:3} further {t['step further']:3}")
print("\nALL WITHOUT TWINS:", dict(total))
other = [l for l in losers if not l[0].startswith("twin")]; print("losers outside the twins:", len(other)); [print("  ", l) for l in other[:100]]
twin = sorted((l for l in losers if l[0].startswith("twin")), key=lambda l: -(abs(l[3] - l[4]) - abs(l[2] - l[4]))); print("losers among the twins:", len(twin)); [print("  ", l) for l in twin[:40]]
print("moved by this step:", len(step)); [print("  ", l) for l in step[:50]]
