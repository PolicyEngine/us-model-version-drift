"""compare2.py <results> <folder>: nearer and further, by set, kind and entries; who has the lawful amount on main and not now; neighbors."""
import collections, json, sys
sys.path.insert(0, sys.argv[2]); sys.dont_write_bytecode = True
import draw2 as W
N = ("main", "before", "dc71", "new"); R = {n: json.load(open(f"{sys.argv[1]}/w2-{n}.json")) for n in N}; rows = []
for y in (2025, 2026):
    for i, h in enumerate(W.homes(y)): h.i = i; h.v = {n: R[n][str(y)]["together"][f"h{i}"][0] for n in N}; h.c = {n: round(R[n][str(y)]["together"][f"h{i}"][1] - R["main"][str(y)]["together"][f"h{i}"][1], 2) for n in N}; rows.append(h)
off = lambda h, n: abs(h.v[n] - h.law)
def score(rs, a, b): d = [off(h, a) - off(h, b) for h in rs]; u = [x for x in d if x > .5]; w = [-x for x in d if x < -.5]; return f"{a}->{b} +{len(u)} ({max(u, default=0):.2f}) -{len(w)} ({max(w, default=0):.2f})"
def right(rs, n): return sum(off(h, n) <= .5 for h in rs)
def table(title, key, rs):
    print("\n##", title); g = collections.defaultdict(list); [g[key(h)].append(h) for h in rs]
    for k in sorted(g, key=str): print(f"{str(k):75} {len(g[k]):4} | right: " + " ".join(f"{n} {right(g[k], n)}" for n in N) + " | " + " | ".join(score(g[k], a, b) for a, b in (("main", "new"), ("before", "new"), ("dc71", "new"), ("main", "dc71"))) + " | sum toward law main->new " + f"{sum(off(h, 'main') - off(h, 'new') for h in g[k]):.0f}")
O = [h for h in rows if h.set == "ordinary"]; X = [h for h in rows if h.set != "ordinary"]
table("sets", lambda h: h.set, rows); table("ordinary by year", lambda h: h.year, O); table("ordinary by kind", lambda h: h.kind, O); table("ordinary by entries", lambda h: h.mode, O); table("rarer kinds", lambda h: h.kind, X); table("rarer kinds by entries", lambda h: h.mode, X)
def line(h): return f"{h.year} {h.i} {h.kind} | {h.mode} | " + " ".join(f"{n} {h.v[n]}" for n in N) + f" law {h.law} | prize by law {h.due}, counted " + " ".join(f"{n} {h.c[n]}" for n in N[1:]) + " | " + W.text(h)
wrong = lambda h, n: h.c[n] > .01 and h.due < .01
print("\n## prize counted against the law"); [print(n, {s: sum(wrong(h, n) for h in rows if h.set == s) for s in ("ordinary", "rarer kinds")}, dict(collections.Counter((h.kind, h.mode) for h in rows if wrong(h, n)))) for n in N[1:]]
for n in ("dc71", "new"):
    for s, rs in (("ordinary", O), ("rarer kinds", X)): L = [h for h in rs if off(h, "main") <= .5 < off(h, n)]; print(f"\n## right on main, wrong at {n}, {s}: {len(L)} of {right(rs, 'main')}", dict(collections.Counter((h.kind, h.mode, "against the law" if wrong(h, n) else "counts by law") for h in L))); n == "new" and [print(line(h)) for h in L[:30]]
L = [h for h in rows if off(h, "new") - off(h, "main") > .5]; print("\n## further than on main:", len(L), dict(collections.Counter((h.set, h.kind, "against the law" if wrong(h, "new") else "counts by law") for h in L))); [print(line(h)) for h in [h for h in L if wrong(h, "new")][:30]]
print("\n## no prize and moved:", sum(h.luck == 0 and abs(h.v["main"] - h.v["new"]) > .005 for h in rows), "of", sum(h.luck == 0 for h in rows)); clean = [h for h in O if not h.luck and h.kind in ("one parent", "couple")]; print("one parent or couple without a prize, main off the law:", sum(off(h, "main") > .5 for h in clean), "of", len(clean)); [print(line(h)) for h in [h for h in clean if off(h, "main") > .5][:4]]
for n in N:
    for way in ("reversed", "beside is_parent", "alone"): d = [(y, k) for y in R[n] for k, v in R[n][y][way].items() if abs(v[0] - R[n][y]["together"][k][0]) > .01]; print("NEIGHBORS", n, way, sum(len(R[n][y][way]) for y in R[n]), "changed", len(d), d[:5])

L = [h for h in rows if abs(h.v["dc71"] - h.v["new"]) > .005]; print("\n## moved by the new commit:", len(L)); [print(line(h)) for h in L[:40]]
print("CHECKER COMPARISON done")
