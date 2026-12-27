"""Counts only: main, the published version and the change against the lawful amounts."""
import json, sys
from collections import Counter

sys.path.insert(0, sys.argv[1])
import homes  # noqa: E402

A = {k: json.load(open(f"/w/amounts-{k}.json")) for k in ("main", "published", "now")}
one = lambda v: v[0] if isinstance(v, list) else v
print("##### NAMED: name | year | published | main | now | law | both ways of building agree")
for p, m, n in zip(*(A[k]["named"] for k in ("published", "main", "now"))):
    print(" | ".join(str(x) for x in (n[0], n[1], one(p[2]), one(m[2]), one(n[2]), n[4], p[3] and m[3] and n[3])))
losers = []; entries = []; near = lambda a, b: abs(a - b) < 0.01
print("##### COUNTS: group | law | n | right in both | only now | only on main | in neither | moved | largest up | largest down | further than main (largest) | further than published (largest) | published right")
for g, (name, year, made, kind) in enumerate(homes.groups()):
    V = {k: A[k]["groups"][g][1] for k in A}
    stops = {k: sum(isinstance(x, str) for x in V[k]) for k in V}
    if any(stops.values()):
        print(name, "STOPS", stops, next(x for k in V for x in V[k] if isinstance(x, str))); continue
    entries.append((name, V["now"], [homes.lawful_fuel(h, year, 10) for h in made] if kind == "fuel" else None, V["published"]))
    laws = ({"applied in October": lambda h: homes.lawful_fuel(h, year, 10), "applied in November": lambda h: homes.lawful_fuel(h, year, 11)} if kind == "fuel" else
            {"owes the maximum": lambda h: max(homes.lawful_cooling(h, year, m, h["electricity"]) for m in (6, 7, 8)), "paid, no further bill": lambda h: 0.0})
    if kind == "fuel" and any(q.stop or q.start for h in made for q in h["people"]):
        w = [i for i, h in enumerate(made) if abs(V["now"][i] - homes.lawful_fuel(h, year, 10)) - abs(V["published"][i] - homes.lawful_fuel(h, year, 10)) >= 0.01]
        b = [i for i, h in enumerate(made) if abs(V["published"][i] - homes.lawful_fuel(h, year, 10)) - abs(V["now"][i] - homes.lawful_fuel(h, year, 10)) >= 0.01]
        print("   ", name, "against the published version: nearer", len(b), "further", len(w), "same", len(made) - len(b) - len(w))
    for how, law in laws.items():
        c = Counter(); far_main = []; far_pub = []; kinds = Counter(); lone = Counter()
        up = max([n - m for m, n in zip(V["main"], V["now"])] + [0]); down = max([m - n for m, n in zip(V["main"], V["now"])] + [0])
        for i, h in enumerate(made):
            m, p, n, l = V["main"][i], V["published"][i], V["now"][i], law(h)
            c["both" if near(m, l) and near(n, l) else "now" if near(n, l) else "main" if near(m, l) else "neither"] += 1
            c["moved"] += not near(m, n); c["published"] += near(p, l)
            dm, dp = abs(n - l) - abs(m - l), abs(n - l) - abs(p - l)
            what = ""
            if kind == "cooling":
                s = [q for q in h["people"] if q.recipient]; what = "SSI " + ", ".join(f"{q.start}-{q.stop} {q.ssi_now(year, q.start)}" for q in s) + " | " + str([(q.age, round(sum(sum(x.values()) for x in q.now), 2)) for q in h["people"]])
                monthly = [x for x in (6, 7, 8) if homes.lawful_cooling(h, year, x, 365)]
                if n and not m: lone["only August's application passes" if monthly == [8] else "June's or July's passes" if monthly else "no month passes"] += 1
                if not m and not monthly and (homes.year_passes(h, year, 6) or homes.year_passes(h, year, 7)): lone["main refuses, the year's income passes, no month passes: " + ("paid" if n else "refused") + " now"] += 1
                window = [x for x in (6, 7, 8) if any(q.start <= x <= q.stop for q in s)]; kinds[(str(window), "main gives" if m else "main 0", "now gives" if n else "now 0", "law gives" if l else "law 0")] += 1
            if dm >= 0.01: far_main.append(dm)
            if dp >= 0.01: far_pub.append(dp)
            if dp >= 0.01 and kind == "cooling": lone["further than published, SSI in " + str(window) + (", as on main" if near(m, n) else ", moved")] += 1
            if (dm >= 0.01 and i % 7 == 0) or (dp >= 0.01 and dm < 0.01 and len(losers) < 170 and i % 5 == 0):
                losers.append((name, how, i, round(p, 2), round(m, 2), round(n, 2), round(l, 2), what or [(q.age, q.recipient, sorted(q.hide), {s: round(sum(x.get(s, 0) for x in q.before) / 12, 2) for x in q.before for s in x}, q.now[0], [q.ssi_before(year - 1, k) for k in (9, 10, 11)], q.ssi_now(year, 10)) for q in h["people"]]))
        print(" | ".join(str(x) for x in (name, how, len(made), c["both"], c["now"], c["main"], c["neither"], c["moved"], round(up, 2), round(down, 2),
              f"{len(far_main)} ({round(max(far_main + [0]), 2)})", f"{len(far_pub)} ({round(max(far_pub + [0]), 2)})", c["published"])))
        diff = [abs(V["now"][i] - law(h)) for i, h in enumerate(made)]; print("   largest difference from the law now", round(max(diff), 2), "on main", round(max(abs(V["main"][i] - law(h)) for i, h in enumerate(made)), 2), "published", round(max(abs(V["published"][i] - law(h)) for i, h in enumerate(made)), 2))
        for k, v in sorted(kinds.items()): print("   ", *k, v)
        if lone: print("    paid now and not on main, or refused:", dict(lone))
        if kind == "cooling": print("    paid on main and not now:", sum(1 for m, n in zip(V["main"], V["now"]) if m and not n), "right on main and wrong now:", sum(1 for i, h in enumerate(made) if near(V["main"][i], law(h)) and not near(V["now"][i], law(h))))
print("##### FURTHER (at most 200; a sample)")
for row in losers[:200]:
    print(json.dumps(row)[:420])
