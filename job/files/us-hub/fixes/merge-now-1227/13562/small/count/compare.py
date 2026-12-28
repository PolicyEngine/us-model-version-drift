"""Prints the comparison: compare.py <folder with the json files> <this folder>."""
import json, pathlib, sys
from collections import defaultdict

sys.dont_write_bytecode = True
F, HERE = pathlib.Path(sys.argv[1]), sys.argv[2]
sys.path.insert(0, HERE)
import homes as H  # noqa: E402
import arkansas as AR  # noqa: E402

load = lambda n: json.loads((F / n).read_text()) if (F / n).exists() else None
problems = 0
M, D, N = (load(f"count-{x}.json") for x in ("main", "earlier", "new"))
MODELS = {"main": M, "earlier": D, "new": N}
off = lambda a, b: abs(a - b) > 0.011
if all(MODELS.values()):
    for label, r in MODELS.items():
        for key, group in r.items():
            if isinstance(group, dict):
                for name, v in group.items():
                    if isinstance(v, str): print("STOP", label, key, name, v); problems += 1
    print("\n## The same home beside another one, with zeros entered, and alone (amounts over a cent apart)")
    for label, r in MODELS.items():
        b = [(k, n, i) for k in r if k + " beside" in r for n in r[k + " beside"] for i, (x, y) in enumerate(zip(r[k][n], r[k + " beside"][n])) if off(x, y)]
        seen = sum(len(v) for k in r if k.endswith(" beside") for v in r[k].values())
        z = a = zn = an = 0
        for y in AR.YEARS:
            pick = [("named", i) for i in range(12)] + [("drawn", i) for i in range(15)] + [("drawn", i) for i in range(700, 718)]
            for name, v in r[f"{y} zeros"].items():
                for (g, i), x in zip(pick, v): zn += 1; z += off(x, r[f"{y} {g}"][name][i])
            for (g, i), x in zip(pick[::3], r[f"{y} alone"]): an += 1; a += off(x[0], r[f"{y} {g}"]["ar_cdcc"][i])
        print(f"{label}: beside {len(b)} of {seen} {b[:5]}; zeros {z} of {zn}; alone {a} of {an}")
        if label == "new": problems += bool(b or z or a)
    print("\n## What the new commit changes against the earlier one, outside Arkansas's credit")
    for key in [k for k in N if isinstance(N[k], dict)]:
        for name in N[key]:
            w = [i for i in range(len(N[key][name])) if off(N[key][name][i], D[key][name][i])]
            if w and not (name.startswith("ar_") or name == "state_income_tax"): print("MOVED", key, name, len(w), w[:5]); problems += 1
            if w and key.endswith("states"):
                states = sorted({H.by_state(int(key[:4]))[i]["state"] for i in w}); print(key, name, len(w), "homes in", states); problems += states != ["AR"]
    print("(end of the list)")
    blank = sum(off(N[f"{y} {g}"][n][i], M[f"{y} {g}"][n][i]) for y in AR.YEARS for g in ("named", "drawn", "bills") for i, h in enumerate(AR.GROUPS[g](y)) if not h["q"] for n in ("ar_federal_cdcc", "ar_cdcc", "cdcc"))
    print("amounts of homes without the qualified expenses that differ from main:", blank); problems += bool(blank)
    print("\n## Named homes, Arkansas's credit before its tax limit: main, earlier commit, new commit, by law")
    for y in AR.YEARS:
        for i, h in enumerate(AR.named(y)):
            k = f"{y} named"; print(f"{y} | {h['kind']} |", *(f"{r[k]['ar_cdcc_potential'][i]:.2f} |" for r in (M, D, N)), f"{AR.credit(h, y):.2f}")
    def score(g, which):
        table, further, wrong = defaultdict(lambda: defaultdict(float)), [], []
        for y in AR.YEARS:
            for i, h in enumerate(AR.GROUPS[g](y)):
                k = f"{y} {g}"
                if g == "bills": h = dict(h, care=N[k]["tax_unit_childcare_expenses"][i])
                lawful = AR.credit(h, y)
                pot = [r[k]["ar_cdcc_potential"][i] for r in (M, D, N)]
                got = [r[k]["ar_cdcc"][i] for r in (M, D, N)]
                room = max([x for x, p in zip(got, pot) if off(x, p)], default=float("inf"))   # Arkansas's tax before this credit, where it binds
                v, law = (pot, lawful) if which == "potential" else (got, min(lawful, room))
                if which == "both": v, law = [r[k]["cdcc"][i] + x for r, x in zip((M, D, N), got)], H.law(h, y)["credit"] + law
                for period in (str(y), "all years", *(["2025 and 2026"] if y > 2024 else [])):
                    for kind in (h["kind"], "ALL"):
                        t = table[(period, kind)]; t["homes"] += 1
                        for label, a, b in (("main to earlier", v[0], v[1]), ("main to new", v[0], v[2]), ("earlier to new", v[1], v[2])):
                            if off(a, b):
                                gain = abs(a - law) - abs(b - law); side = "nearer" if gain > 0.5 else "further" if gain < -0.5 else "even"
                                t[f"{label} {side}"] += 1; t[f"{label} {side} $"] += abs(gain); t[f"{label} {side} max"] = max(t[f"{label} {side} max"], abs(gain))
                        for label, x in zip(("main", "earlier", "new"), v): t[label + " off"] += abs(x - law) > 1
                if off(v[2], v[0]) and abs(v[2] - law) > abs(v[0] - law) + 0.5: further.append((y, i, h["kind"], [(a["wages"], a["benefits"], a["farm"], a["partner"], a["student"]) for a in h["adults"]], h["kids"], h["care"], h["q"], [round(x, 2) for x in (*v, law)]))
                if h["q"] and abs(v[2] - law) > 1: wrong.append((y, i, h["kind"], [(a["wages"], a["benefits"], a["farm"], a["partner"], a["student"]) for a in h["adults"]], h["kids"], h["care"], h["q"], [round(x, 2) for x in (*v, law)]))
        print(f"\n## {g}: {dict(potential='Arkansas credit before the tax limit', received='Arkansas credit as received', both='federal and Arkansas credit as received, added up')[which]}")
        for (period, kind), t in sorted(table.items()):
            side = lambda w: ", ".join(f"{s} {t[f'{w} {s}']:.0f} (${t[f'{w} {s} $']:,.0f}, largest ${t[f'{w} {s} max']:,.2f})" for s in ("nearer", "further", "even"))
            print(f"{period} | {kind} | {t['homes']:.0f} homes | " + " | ".join(f"{w}: {side(w)}" for w in ("main to earlier", "main to new", "earlier to new")) + f" | over $1 off the law: main {t['main off']:.0f}, earlier {t['earlier off']:.0f}, new {t['new off']:.0f}")
        print("further with the new commit than on main:", len(further))
        for x in further[:60]: print("  FURTHER", x)
        print("expenses entered, new amount over $1 off the law:", len(wrong))
        for x in wrong[:20]: print("  OFF", x)
    for g in ("drawn", "bills", "reported", "adjusted"):
        for which in ("potential", "received", "both"): score(g, which)
Y = {x: load(f"years-{x}.json") for x in ("main", "earlier", "new")}
if all(Y.values()):
    stop = lambda v: isinstance(v, str)
    print("\n## Years 2003 to 2016: calculations, answered by main, by the earlier commit, by the new commit; answers of main that stop")
    for y in range(2003, 2017):
        ks = [k for k in Y["new"] if k.startswith(f"{y} ")]
        lost = {x: [k for k in ks if not stop(Y["main"][k]) and stop(Y[x][k])] for x in ("earlier", "new")}
        back = [k for k in ks if stop(Y["main"][k]) and not stop(Y["new"][k])]
        print(y, len(ks), *(sum(not stop(r[k]) for k in ks) for r in Y.values()), "| lost by the earlier commit", len(lost["earlier"]), "| lost by the new commit", len(lost["new"]), lost["new"][:3], "| answered only by the new commit and not by main", len(back))
        problems += bool(lost["new"])
    print("\n## Arkansas's federal amount and the exclusion by year and home: main, earlier commit, new commit (where they differ)")
    short = lambda v: "stops" if stop(v) else f"{v:.2f}"
    for k in Y["new"]:
        if k.split(" | ")[2] in ("ar_federal_cdcc",) and int(k[:4]) in (2003, 2005, 2012, 2013, 2014, 2015) and len({short(r[k]) for r in Y.values()}) > 1:
            print("  ", k, "|", *(short(r[k]) for r in Y.values()))
    late = [k for k in Y["new"] if int(k[:4]) >= 2015 and short(Y["new"][k]) != short(Y["earlier"][k]) and not k.split(" | ")[2].startswith("ar_")]
    print("from 2015 on, amounts other than Arkansas's credit that the new commit moves against the earlier one:", len(late), late[:5]); problems += bool(late)
    early = [k for k in Y["new"] if int(k[:4]) < 2015 and not stop(Y["main"][k]) and short(Y["new"][k]) != short(Y["main"][k])]
    print("before 2015, answers of main that change:", len(early))
    for k in early[:80]: print("  ", k, "|", *(short(r[k]) for r in Y.values()))
    print("reasons of the stops with the new commit before 2015:", sorted({v for k, v in Y["new"].items() if stop(v)})[:12])
print(f"\nSUMMARY: count with {problems} problems")
sys.exit(0)
