"""child_count.py MAIN NOW : counts of the drawn families and the largest amounts. By law a homeless child gets SSI without the parent's income (POMS SI 01310.140 B.1.b) and the standard for living alone from 2019: $81 a month. A housed child on SSI lives with others: $0."""
import collections, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import draw
main, now = (json.load(open(p)) for p in sys.argv[1:3]); n = collections.Counter(); far = []; big = collections.defaultdict(float)
for (y, a, sa, pa), (y2, b, sb, pb) in zip(main, now):
    assert y == y2 and max(abs(i - j) for i, j in zip(sa, sb)) < .02 and not any(pa) and not any(pb)
    for f, m, w, s in zip(draw.families(y), a, b, sb):
        law = 972 if f["homeless"] and y >= 2019 else 0
        if f["named"]:
            if y >= 2023: print("NAMED", y, "homeless" if f["homeless"] else "housed  ", "wages a month", f["wages"], "SSI a year", s, "| aid a year: main", m, "now", w, "law, homeless", law)
            continue
        r0, r1 = abs(m - law) < .6, abs(w - law) < .6; box = "both" if r0 and r1 else "only now" if r1 else "only main" if r0 else "neither"
        group = ("SSI" if s > 0 else "no SSI in the model") + (", 2019 on" if y >= 2019 else ", to 2018"); n["families"] += 1; n[box] += 1; n[group, box] += 1
        if abs(w - law) > abs(m - law) + .1: n["further"] += 1; n[group, "further"] += 1; far.append((round(abs(w - law) - abs(m - law), 2), y, f, "main", m, "now", w, "law", law))
        big[group] = max(big[group], abs(w - law))
for k, v in sorted(n.items(), key=str): print(k, v)
print("largest distance from the law now, a year", dict(big)); far.sort(key=lambda t: -t[0]); print("further:", len(far)); [print("  ", *t) for t in far[:60]]
