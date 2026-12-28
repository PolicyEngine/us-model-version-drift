"""Prints the comparison: compare.py <folder with the json files> <this folder>."""
import json, pathlib, sys
from collections import defaultdict

sys.dont_write_bytecode = True
F, HERE = pathlib.Path(sys.argv[1]), sys.argv[2]
sys.path.insert(0, HERE)
import homes as H  # noqa: E402

load = lambda n: json.loads((F / n).read_text()) if (F / n).exists() else None
M, D, N = (load(f"count-{x}.json") for x in ("main", "earlier", "new"))
MODELS = {"main": M, "earlier": D, "new": N}
problems = 0
if all(MODELS.values()):
    # 1. A variable that stops
    for label, r in MODELS.items():
        for key, group in r.items():
            if isinstance(group, dict):
                for name, v in group.items():
                    if isinstance(v, str):
                        print("STOP", label, key, name, v); problems += 1
    for key in [k for k in N if isinstance(N[k], dict)]:   # leave out what one version can't work out
        for name in [n for n in {**M[key], **D[key], **N[key]} if any(isinstance(r[key].get(n, ""), str) for r in MODELS.values())]:
            for r in MODELS.values(): r[key].pop(name, None)
    # 2. Alone, beside another home, with the website's zeros
    print("\n## The same home alone, beside another home, and with zeros entered (differences over a cent)")
    for label, r in MODELS.items():
        pairs = [(k, r[k], r[k + " beside"]) for k in r if k + " beside" in r]
        off = sum(abs(a - b) > 0.011 for _, x, y in pairs for name in y if name in x for a, b in zip(x[name], y[name]))
        seen = sum(len(y[name]) for _, _, y in pairs for name in y)
        a, z, t = r["2026 alone"], r["2026 zeros"], r["2026 together"]
        print(f"{label}: beside {off} of {seen} amounts; alone {sum(abs(x - y) > 0.011 for x, y in zip(a, t))} of {len(a)}; zeros {sum(abs(x - y) > 0.011 for x, y in zip(a, z))} of {len(a)}")
        problems += label == "new" and bool(off + sum(abs(x - y) > 0.011 for x, y in zip(a, t)) + sum(abs(x - y) > 0.011 for x, y in zip(a, z)))
    # 3. The rule of the repair, on every output: nothing entered = main's amount; expenses entered = the earlier commit's amount
    print("\n## Blank homes keep main's amounts, homes with the expenses entered keep the earlier commit's")
    for g, make in (("named", H.named), ("drawn", H.drawn), ("bills", lambda y: H.drawn(y)[:240]), ("state", H.by_state)):
        for year in H.YEARS:
            rows, key = make(year), f"{year} {g}"
            for name in N[key]:
                blank = sum(abs(N[key][name][i] - M[key][name][i]) > 0.011 for i, h in enumerate(rows) if not h["q"])
                full = sum(abs(N[key][name][i] - D[key][name][i]) > 0.011 for i, h in enumerate(rows) if h["q"])
                moved = sum(abs(D[key][name][i] - M[key][name][i]) > 0.011 for i, h in enumerate(rows) if not h["q"])
                if blank or full or (moved and g == "state"):
                    print(f"{key} {name}: blank homes off main {blank}, entered homes off the earlier commit {full}; the earlier commit moved {moved} blank homes")
                problems += bool(blank or full)
    print("exclusion, adjusted gross income and care bill of all homes: off main",
          sum(abs(N[k][name][i] - M[k][name][i]) > 0.011 for k in N if isinstance(N[k], dict) and "adjusted" not in k for name in ("dependent_care_assistance_exclusion", "adjusted_gross_income", "tax_unit_childcare_expenses") if name in N[k] for i in range(len(N[k][name]))))
    # 4. Against the law
    print("\n## Named homes (federal credit): main, earlier commit, new commit, law")
    for year in H.YEARS:
        for i, h in enumerate(H.named(year)):
            k = f"{year} named"
            print(f"{year} | {h['kind']} | {M[k]['cdcc'][i]:.2f} | {D[k]['cdcc'][i]:.2f} | {N[k]['cdcc'][i]:.2f} | {H.law(h, year)['credit']:.2f}")
    def score(title, keys, rows_of, name="cdcc", want="credit"):
        table, losers, wrong = defaultdict(lambda: defaultdict(float)), [], []
        for year in H.YEARS:
            for g in keys:
                key = f"{year} {g}"
                for i, h in enumerate(rows_of(g, year)):
                    if g == "bills": h = dict(h, care=N[key]["tax_unit_childcare_expenses"][i])
                    lawful = H.law(h, year)[want]
                    m, d, n = (r[key][name][i] for r in (M, D, N))
                    for period in (year, "all years", *(["2025 and 2026"] if year > 2024 else [])):
                        t = table[(str(period), h["kind"])]
                        t["homes"] += 1
                        for label, a, b in (("earlier", m, d), ("new", m, n)):
                            if abs(a - b) > 0.011:
                                gain = abs(a - lawful) - abs(b - lawful)
                                side = "nearer" if gain > 0.5 else "further" if gain < -0.5 else "even"
                                t[f"{label} {side}"] += 1; t[f"{label} {side} $"] += abs(gain); t[f"{label} {side} max"] = max(t[f"{label} {side} max"], abs(gain))
                        t["new off law"] += abs(n - lawful) > 1; t["main off law"] += abs(m - lawful) > 1
                    if abs(n - m) > 0.011 and abs(n - lawful) > abs(m - lawful) + 0.5: losers.append((year, g, i, h, m, d, n, lawful))
                    if h["q"] and abs(n - lawful) > 1: wrong.append((year, g, i, h, m, d, n, lawful))
        print(f"\n## {title}")
        for (period, kind), t in sorted(table.items(), key=lambda x: (x[0][0], x[0][1])):
            side = lambda w: "; ".join(f"{s} {t[f'{w} {s}']:.0f} (${t[f'{w} {s} $']:,.0f}, largest ${t[f'{w} {s} max']:,.0f})" for s in ("nearer", "further", "even"))
            print(f"{period} | {kind} | {t['homes']:.0f} homes | main to earlier: {side('earlier')} | main to new: {side('new')} | off the law by over $1: main {t['main off law']:.0f}, new {t['new off law']:.0f}")
        print("homes that end further with the new commit:", len(losers))
        for x in losers[:200]: print("  FURTHER", x)
        print("homes with the expenses entered whose new amount is not the lawful one:", len(wrong))
        for x in wrong[:25]: print("  OFF", x)
    score("Federal credit, drawn homes", ["drawn"], lambda g, y: H.drawn(y))
    score("Federal credit, 240 homes a year with the bill entered for each child (after child care aid)", ["bills"], lambda g, y: H.drawn(y)[:240])
    score("Federal credit, adjusted_earnings entered", ["adjusted"], lambda g, y: H.entered_earnings(y))
    score("Federal credit, reported taxable benefits entered", ["reported"], lambda g, y: H.reported(y))
    score("Federal credit, 640 homes a year in 16 states", ["state"], lambda g, y: H.by_state(y))
    print("\n## Homes in runs of their own: main, earlier commit, new commit, law (federal credit)")
    for j, (title, year, name, rows) in enumerate(H.extra()):
        print(year, name, "|", title, "|", M["extra"][j], "|", D["extra"][j], "|", N["extra"][j], "|", [round(H.law(h, year)["credit"], 2) for h in rows])
    for i in (301, 621):
        for label, r in (("main", M), ("new", N)):
            for state, v in zip(("CO", "FL"), r[f"look {i}"]): print("LOOK", i, label, state, {k: x[0] if isinstance(x, list) else x for k, x in v.items()})
    # 5. States by the federal expense amount: Virginia's deduction is the federal amount; Wisconsin from 2024 has $10,000 a child
    print("\n## State amounts that move, main to earlier commit and main to new commit")
    for name in [x for x in N[f"{H.YEARS[0]} state"] if x not in ("cdcc", "cdcc_potential")]:
        for year in H.YEARS:
            k, rows = f"{year} state", H.by_state(year)
            if name not in N[k]: continue
            e = [i for i in range(len(rows)) if abs(D[k][name][i] - M[k][name][i]) > 0.011]
            n = [i for i in range(len(rows)) if abs(N[k][name][i] - M[k][name][i]) > 0.011]
            if e or n: print(f"{year} {name}: earlier {len(e)} homes (${sum(D[k][name][i] - M[k][name][i] for i in e):,.0f}), new {len(n)} homes (${sum(N[k][name][i] - M[k][name][i] for i in n):,.0f}); states {sorted({rows[i]['state'] for i in n})}")
    va = [(y, i, M[k]["va_child_dependent_care_expense_deduction"][i], N[k]["va_child_dependent_care_expense_deduction"][i], H.law(h, y)["expenses"], h["q"]) for y in H.YEARS for k in [f"{y} state"] for i, h in enumerate(H.by_state(y)) if h["state"] == "VA" and abs(N[k]["va_child_dependent_care_expense_deduction"][i] - M[k]["va_child_dependent_care_expense_deduction"][i]) > 0.011]
    print("Virginia's deduction, homes that move (year, home, main, new, by law, expenses entered):", va)
else:
    print("a count is missing"); problems += 1

# 6. The years before 2017
Y = {x: load(f"years-{x}.json") for x in ("old", "main", "earlier", "new")}
if all(Y.values()):
    stop = lambda v: isinstance(v, str)
    print("\n## 2012 to 2016: answers of 2.276.19 that stop later")
    for label in ("main", "earlier", "new"):
        lost = [k for k in Y["old"] if not stop(Y["old"][k]) and stop(Y[label][k])]
        back = [k for k in Y["old"] if stop(Y["old"][k]) and not stop(Y[label][k])]
        print(f"{label}: {len(lost)} of {sum(not stop(v) for v in Y['old'].values())} answers stop now; {len(back)} stops answer now")
        by = defaultdict(int)
        for k in lost: by[k[:4]] += 1
        print("   by year", dict(by))
        if label == "new":
            problems += bool([k for k in lost if k[:4] < "2015"])
            for k in lost[:60]: print("   LOST", k, Y["old"][k], Y["main"][k], Y["new"][k])
        elif label == "earlier":
            for k in lost[:60]: print("   earlier commit stops:", k, Y["old"][k])
    moved = [k for k in Y["old"] if not stop(Y["old"][k]) and not stop(Y["new"][k]) and abs(Y["old"][k] - Y["new"][k]) > 0.011]
    print(f"amounts of 2.276.19 that the new commit changes: {len(moved)}")
    for k in moved[:70]: print("   ", k, "2.276.19", Y["old"][k], "main", Y["main"][k], "new", Y["new"][k])
else:
    print("a year file is missing:", [k for k, v in Y.items() if not v]); problems += 1
print("\nSUMMARY: count", "with", problems, "problem(s)" if problems else "problems")
sys.exit(1 if problems else 0)
