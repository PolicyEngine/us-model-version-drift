"""compare2.py <folder with the results> <folder with homes2.py>"""
import collections, json, sys
sys.path.insert(0, sys.argv[2]); sys.dont_write_bytecode = True
import homes2 as H
V = ("main", "before", "now"); R = {n: json.load(open(f"{sys.argv[1]}/{n}.json")) for n in V}; rows = []
for key, hs, tag in (("all", H.homes(), "h"), ("pooled", H.pooled(), "p")):
    for i, h in enumerate(hs):
        for j, y in enumerate(H.YEARS): rows.append({**h, "i": f"{tag}{i}", "year": y, "law": H.by_year(h, y), **{n: R[n][key][f"{tag}{i}"][j] for n in V}})
off = lambda r, n: abs(r[n] - r["law"])
def who(r): return "; ".join(k + " " + " ".join(f"{a}{'' if v is True else v}" for a, v in p.items() if v or a == "age") for k, p in r["people"].items()) + (f" care {r['care']} by {r['care_by']}" if r["care"] else "")
def line(r): return f"{r['year']} {r['i']:5} {r['name'][:84]:84} {r['mode']:5} {'enr' if r['enrolled'] else 'app'} main {r['main']:9} before {r['before']:9} now {r['now']:9} law {r['law']:9} " + ("FURTHER" if off(r, "now") - off(r, "main") > .5 else "nearer" if off(r, "main") - off(r, "now") > .5 else "") + (" RIGHT-ONLY-MAIN" if off(r, "main") <= .5 < off(r, "now") else "")
def score(rs):
    d = [off(r, "main") - off(r, "now") for r in rs]; up = [x for x in d if x > .5]; dn = [-x for x in d if x < -.5]
    return f"{len(rs):5} right on main {sum(off(r, 'main') <= .5 for r in rs):4} now {sum(off(r, 'now') <= .5 for r in rs):4} | nearer {len(up):4} sum {sum(up):9.0f} | further {len(dn):4} sum {sum(dn):8.0f} most {max(dn, default=0):8.2f} | right only on main {sum(off(r, 'main') <= .5 < off(r, 'now') for r in rs)}"
dr = [r for r in rows if r["kind"] == "drawn"]; g = collections.defaultdict(list); [g[r["name"]].append(r) for r in dr]
print("## drawn"); [print(f"{k:55}", score(v)) for k, v in sorted(g.items())]; print(f"{'all drawn':55}", score(dr))
bad = sorted([r for r in dr if off(r, "now") - off(r, "main") > .5], key=lambda r: off(r, "main") - off(r, "now")); print("\n## drawn homes further than on main:", len(bad)); [print(line(r), "|", who(r)) for r in bad[:90]]
print("\n## named"); [print(line(r)) for r in rows if r["kind"] == "named"]
print("\n## one total for the savings"); [print(line(r)) for r in rows if r["kind"] == "pooled"]
for n in V:
    d = [(k, R[n]["all"][k], v) for k, v in R[n]["neighbor"].items() if k in R[n]["all"] and max(abs(a - b) for a, b in zip(v, R[n]["all"][k])) > .01]; print("NEIGHBOR", n, len(R[n]["neighbor"]), "changed", len(d), d[:6])
    if "website" in R[n]: d = [(k, R[n]["all"][k][0], v[0]) for k, v in R[n]["website"].items() if abs(v[0] - R[n]["all"][k][0]) > .01]; print("WEBSITE", n, len(R[n]["website"]), "changed", len(d), d[:12])
a, b = R["main"]["years"], R["now"]["years"]; st = lambda v: isinstance(v, str); print("YEARS", len(a), "stops main", sum(map(st, a.values())), "now", sum(map(st, b.values())), "new", [k for k in a if st(b[k]) and not st(a[k])][:5], {k[:4] for k in b if st(b[k])}); names = {f"h{i}": h["name"] for i, h in enumerate(H.homes())}
moved = collections.Counter(k[:4] for k in a if a[k] != b[k]); print("moved by year", dict(moved)); [print("  ", k, names[k[5:]][:80], a[k], b[k]) for k in a if a[k] != b[k] and k[:4] in ("2018", "2024", "2025")]
print("COMPARISON done")
