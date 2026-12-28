"""compare.py <out>: main, the commit before the repair and the repair against the facts."""
import collections
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import homes as H

out = pathlib.Path(sys.argv[1])
A = {k: json.loads((out / f"{k}.json").read_text()) for k in ("main", "before", "now")}
drawn = [H.draw(i) for i in range(H.N)]
print("homes", len(drawn), dict(collections.Counter(h["kind"] for h in drawn)), "with a teenage first birth", sum(h["right"] for h in drawn))
rows, losers = collections.defaultdict(lambda: collections.Counter()), []
for website in (0, 1):
    for h in drawn:
        fits = H.settled(h, bool(website))
        key = f"{website}-{h['i']}"
        law = A["now"]["law-" + key]
        assert law[0] == h["right"]
        x = {k: A[k][key] for k in ("main", "before", "now")}
        where = "website" if website else "typed"
        for group in ((where, "settled" if fits else "open", "all"), (where, "settled" if fits else "open", h["kind"])):
            c = rows[group]
            c["homes"] += 1
            for k in x:
                c[f"factor right {k}"] += x[k][0] == h["right"]
                c[f"funding right {k}"] += abs(x[k][1] - law[1]) < 1
                c[f"funding off {k}"] += abs(x[k][1] - law[1])
            for a, b in (("main", "before"), ("main", "now"), ("before", "now")):
                was, new = x[a][0] == h["right"], x[b][0] == h["right"]
                c[f"{a}>{b} factor nearer"] += new and not was
                c[f"{a}>{b} factor further"] += was and not new
                d = abs(x[b][1] - law[1]) - abs(x[a][1] - law[1])
                c[f"{a}>{b} funding nearer"] += d < -1
                c[f"{a}>{b} funding further"] += d > 1
                c[f"{a}>{b} $ nearer"] += max(0, -d)
                c[f"{a}>{b} $ further"] += max(0, d)
        was_right = [a for a in ("main", "before") if x[a][0] == h["right"]]
        if was_right and x["now"][0] != h["right"]:
            if True:
                losers.append((was_right, where, "settled" if fits else "open", h["kind"], [(p["age"], sorted(p["of"]), e) for p, e in zip(h["people"], h["entries"])], x["now"], law))
for group in sorted(rows, key=lambda g: (g[0], g[1], g[2] != "all", g[2])):
    c = rows[group]
    print("\n==", " | ".join(group), "| homes", c["homes"])
    print("  factor right", *(f"{k} {c[f'factor right {k}']}" for k in A), "| funding right", *(f"{k} {c[f'funding right {k}']}" for k in A), "| $ off", *(f"{k} {c[f'funding off {k}']:,.0f}" for k in A))
    for step in ("main>before", "main>now", "before>now"):
        print(f"  {step}: factor {c[f'{step} factor nearer']} nearer, {c[f'{step} factor further']} further | funding {c[f'{step} funding nearer']} nearer (${c[f'{step} $ nearer']:,.0f}), {c[f'{step} funding further']} further (${c[f'{step} $ further']:,.0f})")
print("\nLOSERS: right before the repair or on main, wrong now:", len(losers))
for x in losers[:200]:
    print("  ", *x)
