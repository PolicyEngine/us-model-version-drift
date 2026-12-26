"""loss_kinds_wa.py FOLDER: the kinds in which a made-up family is right on main and wrong now, in FOLDER/sweep (the counts) and in the wider search, with the yearly amount and one home each;
then what two small changes would do: (a) only people who aren't on SSI can make the unit eligible by their status, (b) a student's wages stay out only beside a child too old to be the student's own."""
import collections, importlib, sys
F = sys.argv[1]; sys.path.insert(0, __file__.rsplit("/", 1)[0])


def kind(x, m, T):
    h, e = x["true"], x["home"]["entered"]; L = T.Home(h, (2026, m)); p = L.p; tags = T.kinds(x["home"], h, m); on = [i for i in p if L.ssi(i)]
    if any("forgotten" in k for k in tags) and x["repair"][m - 1] == 0: return "K1 a student of 18, full-time attendance forgotten while others have it"
    if any(q.get("student") == "full" and q["age"] in (19, 20) and L.kids_of(i) and q.get("wages") for i, q in p.items()): return "K2 a student of 19 or 20 with a child of their own and wages, not entered as a parent"
    if any("dependent parent of 21" in k for k in tags): return "K3 a dependent parent of 21 or older on SSI, not entered as a parent"
    if on and all(p[i].get("alien") for i in p if i not in on): return "K4 only somebody on SSI has an eligible status"
    if any((q.get("business") or 0) < 0 for q in p.values()): return "K5 a business loss that hid support paid or care costs"
    if m > 1 and on and any(q["gets"] for q in p.values()): return "K6 support that the state keeps, entered beside somebody on SSI"
    return "K7 other"


for part, word in (("", "sweep, 12,000 homes"), (":search", "search, 48,000 more homes")):
    sys.argv = ["", f"{F}/sweep{part}"]; import tally_sweep_wa as T; importlib.reload(T); moved = lambda m: [x for x in T.rows if abs(x["main"][m - 1] - x["repair"][m - 1]) >= T.CENT]
    for m, month in ((1, "January"), (11, "November")):
        found = collections.defaultdict(list)
        for x in moved(m):
            a, b, l = x["main"][m - 1], x["repair"][m - 1], x["law"][m - 1]
            if abs(a - l) < T.CENT <= abs(b - l): found[kind(x, m, T)].append((round(12 * abs(b - l)), x["n"], a, b, l))
        print(f"== {word}, {month}: right on main, wrong now | of these over $1,000 a year | smallest and largest a year | homes: a year, main, now, law")
        for k, s in sorted(found.items()): print("  ", k, "|", len(s), "|", sum(y > 1000 for y, *_ in s), "|", min(s)[0], max(s)[0], "|", *(f"{n}: ${y:,}, {a:.2f}, {b:.0f}, {l};" for y, n, a, b, l in sorted(s, reverse=True)[:4]))
        c = collections.Counter()
        for x in moved(m) if part else T.rows:
            L = T.Home(x["true"], (2026, m)); on = [i for i in L.p if L.ssi(i)]
            if on and all(L.p[i].get("alien") for i in L.p if i not in on) and len(on) < len(L.p): c["(a) homes"] += 1; c["(a) paid on main"] += x["main"][m - 1] > 0; c["(a) paid now"] += x["repair"][m - 1] > 0; c["(a) by law above $0"] += x["law"][m - 1] > 0; c["(a) right with the change"] += x["law"][m - 1] == 0
            g = next((q for q in L.p.values() if q.get("student") == "full" and q["age"] in (19, 20) and q.get("wages") and not L.ssi(q["id"])), None); under = [q["age"] for q in L.p.values() if q["age"] < 18]
            if g and under and abs(x["main"][m - 1] - x["repair"][m - 1]) >= T.CENT and x["home"]["entered"]["school"] == "all":
                old = max(under) > g["age"] - 15; a, b, l = x["main"][m - 1], x["repair"][m - 1], x["law"][m - 1]; c[f"(b) moves, {'a child too old to be the student’s' if old else 'only small children'}: {'nearer' if abs(b - l) < abs(a - l) else 'further'}"] += 1
        print("   two changes:", dict(sorted(c.items())))
