"""compare.py <folder with main.json, before.json, now.json> <folder with homes.py>: against the hand rule."""
import json, pathlib, sys
sys.dont_write_bytecode = True
OUT, HERE = map(pathlib.Path, sys.argv[1:3]); sys.path.insert(0, str(HERE))
import homes as H
src = (HERE / "worker.py").read_text(); a = src.index("def groups():"); b = src.index("NEXT = ["); exec(src[a:b])
V = ("main", "before", "now"); got = {v: json.load(open(OUT / f"{v}.json")) for v in V}; bad = 0
rows_of = groups()
WAGES14 = "2014 from wages"
stops = [(v, g, k, x) for v in V for g, d in got[v].items() for k, x in d.items() if isinstance(x, str)]
print("STOPS:", len(stops)); seen = {}
for v, g, k, x in stops: seen.setdefault((g, x), []).append(f"{v}:{k}")
[print(" ", g, "|", x, "|", *w) for (g, x), w in list(seen.items())[:30]]
stops = [s for s in stops if not s[1].startswith(WAGES14)]
print("\nIncome and poverty line of the model against the drawn ones (homes off by more than 2 cents or by a dollar of the line), at the new commit:")
for g, (year, how, rows) in rows_of.items():
    d = got["now"][g]
    if any(isinstance(z, str) for z in d.values()): continue
    off = [i for i, h in enumerate(rows) if abs(d["aca_magi"][i] - sum(h["wages"]) / 100) > .02 + sum(h["wages"]) / 1e9 or abs(d["aca_fpg"][i] - H.line4(year, h["state"], h["size"])) > .5]
    if off: print(" ", g, len(off), "of", len(rows), [(rows[i]["ages"], rows[i]["state"], [w / 100 for w in rows[i]["wages"]], d["aca_magi"][i], d["aca_fpg"][i]) for i in off[:3]])
print("\nOther homes in the same calculation, and homes alone: values that differ")
for v in V:
    for g, d in got[v].items():
        if " | " not in g: continue
        e = got[v][g.split(" | ")[0]]
        n = sum(abs(x - y) > 1e-4 for k in d if not isinstance(d[k], str) and not isinstance(e[k], str) for x, y in zip(d[k], e[k]))
        if n: print(" ", v, g, n); bad += v == "now"
print("  end of list")


def amounts(v, g, i, h, x):
    """(percent, share, credit) of the model"""
    d = got[v][g]; pc = round(d["aca_magi_fraction"][i] * 100, 3)
    share = d["aca_magi"][i] * d["aca_required_contribution_percentage"][i]
    return pc, share, d["aca_ptc"][i] if "aca_ptc" in d and not isinstance(d["aca_ptc"], str) else None


far, total = [], {}
print("\nTABLE group, kind: homes | percent wrong on main, at 7e149d8fa7, at the new commit | percent moved from main | amount nearer (sum, largest) | further (sum, largest) || from 7e149d8fa7: nearer | further")
for g, (year, how, rows) in rows_of.items():
    if any(isinstance(x, str) for v in V for x in got[v][g].values() if x is not None): print(g, "has a STOP"); continue
    kinds = {}
    for i, h in enumerate(rows):
        x = H.law(h); r = {v: amounts(v, g, i, h, x) for v in V}
        gap = {v: abs(r[v][2] - x["credit"]) if how not in ("wages", "size") else abs(r[v][1] - x["share"]) if x["eligible"] else 0.0 for v in V}
        k = kinds.setdefault(h["kind"], dict(n=0, wrong=dict.fromkeys(V, 0), moved=0, near=[], far=[], near2=[], far2=[])); k["n"] += 1; k["moved"] += r["now"][0] != r["main"][0]
        for v in V: k["wrong"][v] += r[v][0] != x["pc"]
        for p, q, near, further in (("main", "now", "near", "far"), ("before", "now", "near2", "far2")):
            e = gap[p] - gap[q]
            if e > .02: k[near].append(e)
            if e < -.02: k[further].append(-e); far.append((p, g, i, h, r, x)) if p == "main" or len(far) < 150 else None
        if h["name"] or (gap["now"] > .02): h.setdefault("show", []).append((g, r, x, gap))
    f = lambda z: f"{len(z)} (${sum(z):,.2f}, ${max(z, default=0):,.2f})"
    for kind, k in sorted(kinds.items()):
        print(f"{g} | {kind}: {k['n']} | {k['wrong']['main']}, {k['wrong']['before']}, {k['wrong']['now']} | {k['moved']} | {f(k['near'])} | {f(k['far'])} || {f(k['near2'])} | {f(k['far2'])}")
print("\nFURTHER FROM THE LAW at the new commit (at most 200): than on main:", sum(z[0] == "main" for z in far), "| than at 7e149d8fa7:", sum(z[0] == "before" for z in far))
for p, g, i, h, r, x in sorted(far, key=lambda z: z[0] != "main")[:200]: print(" than", p, "|", g, "|", h["kind"], h["state"], h["size"], [w / 100 for w in h["wages"]], h["offer"], {v: [round(z, 2) if z is not None else None for z in r[v]] for v in V}, "law", x["pc"], round(x["share"], 2), round(x["credit"], 2))
print("\nNAMED HOMES: percent, own share, credit: main | 7e149d8fa7 | new | by law")
wrong_now = []
for g, (year, how, rows) in rows_of.items():
    for i, h in enumerate(rows):
        for gg, r, x, gap in h.get("show", []):
            if gg != g: continue
            if h["name"]: print(("ok " if gap["now"] <= .02 and r["now"][0] == x["pc"] else "!! ") + h["name"], *(f"| {r[v][0]:g}% {r[v][1]:.2f} {r[v][2]:.2f}" for v in V), f"| {x['pc']}% {x['share']:.2f} {x['credit']:.2f}")
            elif len(wrong_now) < 60 and "wide" not in g: wrong_now.append((gap["now"], g, h, r, x))
print("\nWRONG AT THE NEW COMMIT by more than 2 cents (at most 60 shown)")
for e, g, h, r, x in sorted(wrong_now, key=lambda z: -z[0]): print(f" ${e:,.2f} | {g} | {h['kind']} {h['state']} {h['size']} {[w / 100 for w in h['wages']]} offer {h['offer']}", {v: [round(z, 2) if z is not None else None for z in r[v]] for v in V}, "law", x["pc"], round(x["share"], 2), round(x["credit"], 2))
if stops: print("unexpected stops:", len(stops))
print("\nOFFERS that bar the credit wrongly or fail to: main | 7e149d8fa7 | new")
for y in H.OFFER:
    g = f"{y} offers"; rows = rows_of[g][2]
    if any(isinstance(got[v][g]["offered_aca_disqualifying_esi"], str) for v in V): print(g, "STOP"); continue
    for kind in ("offer anywhere", "offer at the limit"):
        ii = [i for i, h in enumerate(rows) if h["kind"] == kind]; print(" ", g, kind, len(ii), *(sum(bool(got[v][g]["offered_aca_disqualifying_esi"][i]) != H.law(rows[i])["barred"] for i in ii) for v in V))
sys.exit(1 if bad or stops else 0)
