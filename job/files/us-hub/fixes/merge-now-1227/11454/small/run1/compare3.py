"""compare3.py <results> <folder>: my homes at main, dc71ccaf49 and the new commit: nearer and further by number and largest amount."""
import collections, json, sys
sys.path.insert(0, sys.argv[2]); sys.dont_write_bytecode = True
import homes3 as W
N = ("main", "dc71", "new"); R = {n: json.load(open(f"{sys.argv[1]}/w3-{n}.json")) for n in N}; rows = []; bad = 0
for y in (2025, 2026):
    for i, h in enumerate(W.homes(y)): h.year, h.i = y, i; h.v = {n: R[n][str(y)]["together"][f"h{i}"][0] for n in N}; h.c = {n: round(R[n][str(y)]["together"][f"h{i}"][1] - R["main"][str(y)]["together"][f"h{i}"][1], 2) for n in N}; rows.append(h)
off = lambda h, n: abs(h.v[n] - h.law); right = lambda rs, n: sum(off(h, n) <= .5 for h in rs)
def score(rs, a, b): d = [off(h, a) - off(h, b) for h in rs]; u = [x for x in d if x > .5]; w = [-x for x in d if x < -.5]; return f"{a}->{b} nearer {len(u)} (largest {max(u, default=0):.2f}) further {len(w)} (largest {max(w, default=0):.2f})"
def table(title, key, rs):
    print("\n##", title); g = collections.defaultdict(list); [g[key(h)].append(h) for h in rs]
    for k in sorted(g, key=str): print(f"{str(k):60} {len(g[k]):4} | at the law: " + " ".join(f"{n} {right(g[k], n)}" for n in N) + " | " + " | ".join(score(g[k], a, b) for a, b in (("main", "new"), ("dc71", "new"), ("main", "dc71"))) + f" | dollars toward the law main->new {sum(off(h, 'main') - off(h, 'new') for h in g[k]):.0f}")
D = [h for h in rows if h.group != "fixed"]; O = [h for h in D if h.group == "ordinary"]; X = [h for h in D if h.group != "ordinary"]
table("MINE sets", lambda h: h.group, D); table("MINE ordinary by year", lambda h: h.year, O); table("MINE ordinary by kind", lambda h: h.kind, O); table("MINE ordinary by entries", lambda h: h.mode, O); table("MINE older adult claimed, by kind", lambda h: h.kind, X); table("MINE older adult claimed, by entries", lambda h: h.mode, X)
wrong = lambda h, n: h.c[n] > .01 and h.due < .01
def line(h): return f"{h.year} {h.i} {h.group} | {h.kind} | {h.mode} | " + " ".join(f"{n} {h.v[n]}" for n in N) + f" law {h.law} | prize a month by law {h.due}, counted dc71 {h.c['dc71']} new {h.c['new']} | " + W.text(h)
print("\n## MINE prize counted against the law:", {n: {s: sum(wrong(h, n) for h in D if h.group == s) for s in ("ordinary", "a filer claims an older adult")} for n in N[1:]}); [print(line(h)) for h in [h for h in D if wrong(h, "new")][:40]]
L = [h for h in D if abs(h.v["dc71"] - h.v["new"]) > .005]; print("\n## MINE moved by the new commit:", len(L)); [print(line(h)) for h in L[:80]]
L = [h for h in D if off(h, "main") <= .5 < off(h, "new")]; print("\n## MINE right on main, wrong now:", len(L)); [print(line(h)) for h in L[:40]]
L = [h for h in D if off(h, "new") - off(h, "main") > .5]; print("\n## MINE further than on main:", len(L), dict(collections.Counter((h.group, h.kind, "against the law" if wrong(h, "new") else "counts by law") for h in L))); [print(line(h)) for h in L[:40]]
print("\n## MINE no prize and moved:", sum(not h.luck and abs(h.v["main"] - h.v["new"]) > .005 for h in D), "of", sum(not h.luck for h in D)); L = [h for h in O if not h.luck and h.kind in ("one parent", "couple") and off(h, "main") > .5]; print("one parent or couple without a prize, main off the law:", len(L)); [print(line(h)) for h in L[:5]]
print("\n## MINE homes with amounts by hand (2026: main, dc71, new)")
for h in rows:
    if h.group != "fixed": continue
    got = tuple(h.v[n] for n in N); ok = h.year == 2025 or not h.want or all(abs(a - b) <= .5 for a, b in zip(got, h.want)); bad += not ok; print(h.year, f"{h.kind[:74]:74}", got, "law", h.law, "" if ok else f"<<< BY HAND {h.want}")
for n in N:
    for way in ("after another home", "after a home with is_parent"): d = [(y, k, R[n][y]["together"][k][0], v[0]) for y in R[n] for k, v in R[n][y][way].items() if abs(v[0] - R[n][y]["together"][k][0]) > .01]; print("MINE NEIGHBORS", n, way, sum(len(R[n][y][way]) for y in R[n]), "changed", len(d), d[:5]); bad += n == "new" and bool(d)
print("MINE COMPARISON", "PROBLEMS" if bad else "clean", bad); sys.exit(1 if bad else 0)
