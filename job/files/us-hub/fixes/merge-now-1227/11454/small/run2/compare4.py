"""compare4.py <results> <folder>: the three sets of homes judged by the law with the fee limit of 7% and the chart from October 2026: main to the new commit, and the same with #11520 in both."""
import collections, json, sys
sys.path.insert(0, sys.argv[2]); sys.dont_write_bytecode = True
import draw2, homes, homes3
N = ("main", "dc71", "new", "m20", "n20"); LIST = "--list" in sys.argv; first = lambda x: x[0] if isinstance(x, list) else x; ROWS = []; bad = 0
for label, W in (("w3", homes3), ("w2", draw2), ("w1", homes)):
    R = {n: json.load(open(f"{sys.argv[1]}/{label}-{n}.json")) for n in N}
    for y in (2025, 2026):
        for i, h in enumerate(W.homes(y)):
            f = (lambda k: h.get(k)) if isinstance(h, dict) else (lambda k: getattr(h, k, None))
            v = {n: first(R[n][str(y)]["together"][f"h{i}"]) for n in N}; law = f("law"); group = f("group") or f("set"); own = isinstance(h, dict); text = " ; ".join(f"{p['age']}{p['unit']}{p['role']}" + "".join(f" {k}{p[k]}" for k in ("pay", "win", "inst", "days", "own") if p[k]) for p in (h["people"] if own else h.p))
            luck = any(p["win"] or p["inst"] for p in (h["people"] if own else h.p)); ROWS.append(dict(label=label, year=y, i=i, group=group, kind=f("name") or f("kind"), mode=f("mode"), v=v, law=law, chart=f("chart"), text=text, luck=luck, due=f("due")))
off = lambda r, n: abs(r["v"][n] - r["law"]); right = lambda rs, n: sum(off(r, n) <= .5 for r in rs)
def score(rs, a, b, o=off): d = [o(r, a) - o(r, b) for r in rs]; u = [x for x in d if x > .5]; w = [-x for x in d if x < -.5]; return f"{a}->{b} nearer {len(u)} (largest {max(u, default=0):.2f}) further {len(w)} (largest {max(w, default=0):.2f}) sum {sum(d):.0f}"
def table(title, key, rs):
    print("\n##", title); g = collections.defaultdict(list); [g[key(r)].append(r) for r in rs]
    for k in sorted(g, key=str): print(f"{str(k):62} {len(g[k]):4} | at the law: " + " ".join(f"{n} {right(g[k], n)}" for n in N) + " | " + " | ".join(score(g[k], a, b) for a, b in (("main", "new"), ("dc71", "new"), ("m20", "n20"), ("main", "n20"))))
D = [r for r in ROWS if r["group"] != "fixed"]; O = [r for r in D if r["group"] == "ordinary"]; M = [r for r in O if r["label"] == "w3"]
table("LAW7 every set (w3 mine, w2 the checker's, w1 the builder's)", lambda r: (r["label"], r["group"]), D); table("LAW7 all ordinary homes together", lambda r: "ordinary", O); table("LAW7 ordinary, all three sets, by kind", lambda r: (r["label"], r["kind"]), O); table("LAW7 mine by entries", lambda r: r["mode"], M)
c = lambda r, n: abs(r["v"][n] - r["chart"]); print("\n## CHART mine, by the chart that main holds"); [print(g, score([r for r in D if r["label"] == "w3" and r["group"] == g], a, b, c)) for g in ("ordinary", "a filer claims an older adult") for a, b in (("main", "new"), ("dc71", "new"))]
line = lambda r: f"{r['label']} {r['year']} {r['i']} {r['group']} | {r['kind']} | {r['mode']} | " + " ".join(f"{n} {r['v'][n]}" for n in N) + f" law {r['law']} | " + r["text"]
for a, b in (("main", "new"), ("m20", "n20")):
    L = sorted((r for r in O if off(r, b) - off(r, a) > .5), key=lambda r: off(r, a) - off(r, b)); print(f"\n## LAW7 ordinary homes further, {a}->{b}: {len(L)}", dict(collections.Counter((r["label"], r["kind"]) for r in L).most_common(12))); print("further by more than 100:", sum(off(r, b) - off(r, a) > 100 for r in L), "more than 1,000:", sum(off(r, b) - off(r, a) > 1000 for r in L)); [print(line(r)) for r in L[:25]]
    L = [r for r in O if off(r, a) <= .5 < off(r, b)]; print(f"## LAW7 ordinary homes at the law at {a} and not at {b}: {len(L)}"); [print(line(r)) for r in L[:25]]
print("\n## LAW7 no prize and moved, main->new and m20->n20:", sum(not r["luck"] and abs(r["v"]["main"] - r["v"]["new"]) > .005 for r in D), sum(not r["luck"] and abs(r["v"]["m20"] - r["v"]["n20"]) > .005 for r in D), "of", sum(not r["luck"] for r in D)); C = [r for r in O if not r["luck"] and r["kind"] in ("one parent", "couple", "couple on one return")]; print("one parent or couple without a prize, off the law: main", sum(off(r, "main") > .5 for r in C), "with #11520", sum(off(r, "m20") > .5 for r in C), "of", len(C)); [print(line(r)) for r in [r for r in C if off(r, "m20") > .5][:6]]
print("\n## homes with amounts by hand, 2026: main, dc71, new, main+#11520, new+#11520, law"); [print(f"{r['label']} {r['kind'][:78]:78}", *(r["v"][n] for n in N), "law", r["law"]) for r in ROWS if r["group"] == "fixed" and r["year"] == 2026]
print("LAW7 COMPARISON done")
